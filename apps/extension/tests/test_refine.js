// node tests/test_refine.js — v0.7.2 三項精修 fixture
// 1) 雙軌精修字幕 2) 搜尋結果翻譯 3) Bilibili 彈幕/發言
"use strict";
const assert = require("assert");
const R = require("../refine.js");
const B = require("../bilibili.js");

// --- refine.js 純函式 ---
const dd = R.dedupeTexts(["甲", "乙", "甲", "甲", "丙"]);
assert.deepStrictEqual(dd.unique, ["甲", "乙", "丙"]);
assert.deepStrictEqual(dd.index, [0, 1, 0, 0, 2]);
assert.strictEqual(dd.saved, 2);
let t = 1000;
const cache = R.createTextCache({ ttlMs: 100, now: () => t });
cache.set("k", "v"); assert.strictEqual(cache.get("k"), "v");
t += 200; assert.strictEqual(cache.get("k"), null);
assert.strictEqual(cache.stats.hits, 1);

const payload = R.buildRefinePayload(
  [{ id: "s1", orig: "推しのライブ", fast: "推的演唱會" }, { id: "s2", orig: "行こう", fast: "走吧" }],
  { targetLabel: "繁體中文（台灣用語）", context: ["前の文"], glossary: "推し=我推" });
assert.ok(payload.includes("s1\t推しのライブ\t推的演唱會"));
assert.ok(payload.includes("推し=我推") && payload.includes("前の文"));
assert.ok(/行數/.test(payload));
let m = R.parseRefineOutput("s1\t我推的演唱會\ns2\t一起去吧", ["s1", "s2"]);
assert.strictEqual(m.get("s2"), "一起去吧");
assert.strictEqual(R.parseRefineOutput("s1\t只有一行", ["s1", "s2"]), null); // 行數不一致
assert.strictEqual(R.parseRefineOutput("s1\t甲\ns1\t乙", ["s1", "s2"]), null); // 重複 ID
assert.strictEqual(R.parseRefineOutput("s1\t甲\ns9\t乙", ["s1", "s2"]), null); // 多出 ID
assert.strictEqual(R.parseRefineOutput("甲\n乙", ["s1", "s2"]), null);
assert.ok(R.refineCooldownMs(new Error("HTTP 429"), 1) >= 15000);
assert.ok(R.refineCooldownMs(new Error("HTTP 412"), 3) > R.refineCooldownMs(new Error("HTTP 412"), 1));
assert.strictEqual(R.refineCooldownMs(new Error("格式不符"), 1), 0);
assert.ok(R.buildComposePayload("謝謝主播", "fan", "簡體中文").includes("粉絲"));
assert.ok(R.buildComposePayload("謝謝主播", "polite", "日本語").includes("禮貌"));

// --- Bilibili 搜尋結果含簡介/UP主 ---
const vids = B.parseSearchResults("video", { result: [
  { bvid: "BV1xx411c7mD", title: "原神<em>直播</em>", author: "某UP主", description: "簡介文字", play: 12345, duration: "10:00" }] });
assert.strictEqual(vids[0].desc, "簡介文字");
assert.strictEqual(vids[0].author, "某UP主");
const lives = B.parseSearchResults("live_room", { result: [
  { roomid: 123, title: "直播間", uname: "主播甲", description: "房間簡介", live_status: 1, online: 999 }] });
assert.strictEqual(lives[0].desc, "房間簡介");

// --- 彈幕解析 fixture（假 DOM） ---
function fakeEl(text, attrs, kids) {
  return { textContent: text, getAttribute: (n) => (attrs || {})[n] || "",
    querySelector: (sel) => (kids || {})[sel] || null };
}
let dm = R.parseBilibiliDanmaku(fakeEl("主播甲: すごい！", { "data-uname": "主播甲", "data-ts": "111" },
  { ".danmaku-content": fakeEl("すごい！") }));
assert.strictEqual(dm.text, "すごい！");
assert.strictEqual(dm.author, "主播甲");
assert.strictEqual(dm.platform, "bilibili");
dm = R.parseBilibiliDanmaku(fakeEl("浮動彈幕文字", {}));
assert.strictEqual(dm.text, "浮動彈幕文字");
assert.strictEqual(R.parseBilibiliDanmaku(fakeEl("  ", {})), null);

// --- background：精修批次/搜尋快取/發言（mock 本地代理，不直連 Index） ---
let listener = null;
const store = { settings: { backend: "local", targetLang: "zh-TW", sourceLang: "auto",
  localUrl: "http://192.168.1.10:8772", localToken: "tok",
  translateEndpoint: "https://index-translate.bilibili.com/v1",
  translateModel: "Index-Translate-35B-A3B", translateKey: "",
  sttEndpoint: "https://api.openai.com/v1", sttModel: "whisper-1",
  indexTranslateEnabled: true, refineEnabled: true, refineGlossary: "推し=我推" } };
global.chrome = { storage: { local: {
    get: async (k) => typeof k === "string" ? { [k]: store[k] } : Object.assign({}, store),
    set: async (o) => Object.assign(store, o), remove: async () => {} } },
  runtime: { onMessage: { addListener: (fn) => { listener = fn; } } } };
const bg = require("../background.js");
const send = (msg) => new Promise((res) => listener(msg, {}, res));
const jsonRes = (obj) => ({ ok: true, text: async () => JSON.stringify(obj) });

(async () => {
  // 精修可用狀態 + 未啟用明示
  assert.strictEqual(bg.refineStatus(store.settings).available, true);
  assert.ok(/精修不可用/.test(bg.refineStatus({ indexTranslateEnabled: false }).reason));
  assert.ok(/未連 Windows 本地版/.test(bg.refineStatus({ indexTranslateEnabled: true, localUrl: "" }).reason));
  assert.ok(/已關閉/.test(bg.refineStatus({ refineEnabled: false, indexTranslateEnabled: true, localUrl: "x" }).reason));

  // 精修批次：一次代理請求、ID 對齊、附術語表/前後文、purpose=refine
  let calls = [];
  global.fetch = async (url, opts) => {
    assert.ok(!String(url).includes("index-translate.bilibili.com"), "精修不得直連 Index");
    const body = JSON.parse(opts.body); calls.push(body);
    assert.strictEqual(body.provider, "bilibili-index");
    assert.strictEqual(body.purpose, "refine");
    assert.ok(body.text.includes("推し=我推") && body.text.includes("前文一句"));
    return jsonRes({ ok: true, translated: "s1\t我推的演唱會\ns2\t一起去吧" });
  };
  let r = await send({ type: "refineBatch", context: ["前文一句"], items: [
    { id: "s1", orig: "推しのライブ", fast: "推的演唱會" },
    { id: "s2", orig: "行こう", fast: "走吧" }] });
  assert.strictEqual(r.ok, true);
  assert.strictEqual(calls.length, 1);
  assert.deepStrictEqual(r.results.map((x) => x.refined), ["我推的演唱會", "一起去吧"]);
  assert.ok(r.results.every((x) => x.status === "refined"));

  // 對齊不一致 → 逐句重試
  let n = 0;
  global.fetch = async (url, opts) => {
    n++; const body = JSON.parse(opts.body);
    if (body.text.includes("s1\t") && body.text.includes("s2\t")) return jsonRes({ ok: true, translated: "s1\t只有一行" });
    const id = body.text.match(/(s\d)\t/)[1];
    return jsonRes({ ok: true, translated: id + "\t逐句精修" + id });
  };
  r = await send({ type: "refineBatch", items: [
    { id: "s1", orig: "a", fast: "甲" }, { id: "s2", orig: "b", fast: "乙" }] });
  assert.strictEqual(n, 3);
  assert.ok(r.results.every((x) => x.ok && x.status === "refined-retry"));

  // 未啟用 Index：不送請求、明示不可用、保留快速
  store.settings = Object.assign({}, store.settings, { indexTranslateEnabled: false });
  global.fetch = async () => { throw new Error("不應發出請求"); };
  r = await send({ type: "refineBatch", items: [{ id: "s1", orig: "a", fast: "甲" }] });
  assert.strictEqual(r.ok, false); assert.strictEqual(r.unavailable, true);
  assert.ok(/精修不可用/.test(r.error));
  store.settings = Object.assign({}, store.settings, { indexTranslateEnabled: true });

  // 搜尋翻譯：去重（同標題只送一次）+ 第二次快取命中不送
  let sentTexts = [];
  global.fetch = async (url, opts) => {
    const body = JSON.parse(opts.body);
    sentTexts.push(body.text);
    const lines = body.text.split("\n").map((l, i) => (i + 1) + ". 譯:" + l.replace(/^\d+\. /, ""));
    return jsonRes({ ok: true, translated: lines.join("\n") });
  };
  r = await send({ type: "translateSearch", texts: ["原神直播", "簡介", "原神直播", "UP主甲"] });
  assert.strictEqual(r.ok, true);
  assert.strictEqual(r.stats.total, 4);
  assert.strictEqual(r.stats.unique, 3);
  assert.strictEqual(r.stats.dedupSaved, 1);
  assert.strictEqual(r.stats.sent, 3);
  assert.strictEqual(r.results[0].translated, r.results[2].translated);
  const before = sentTexts.length;
  r = await send({ type: "translateSearch", texts: ["原神直播", "簡介"] });
  assert.strictEqual(r.stats.cacheHits, 2);
  assert.strictEqual(r.stats.sent, 0);
  assert.strictEqual(sentTexts.length, before); // 全快取命中，未再送後端

  // 發言草稿：語氣進 payload、purpose=compose-fan、只回預覽
  global.fetch = async (url, opts) => {
    const body = JSON.parse(opts.body);
    assert.strictEqual(body.purpose, "compose-fan");
    assert.ok(body.text.includes("粉絲") && body.text.includes("謝謝主播"));
    return jsonRes({ ok: true, translated: "谢谢主播！太棒了！" });
  };
  r = await send({ type: "composeDraft", text: "謝謝主播", tone: "fan", targetLang: "zh-CN" });
  assert.strictEqual(r.ok, true);
  assert.strictEqual(r.tone, "fan");

  // 限流降載：429 後冷卻，下一批不送、保留快速
  global.fetch = async () => ({ ok: false, status: 429,
    text: async () => JSON.stringify({ error: { message: "HTTP 429 rate limit" } }) });
  r = await send({ type: "refineBatch", items: [{ id: "s9", orig: "x", fast: "快" }] });
  assert.ok(r.results[0].status === "degraded" || r.degraded, JSON.stringify(r));
  let fetched = false;
  global.fetch = async () => { fetched = true; return jsonRes({ ok: true, translated: "s9\t精" }); };
  r = await send({ type: "refineBatch", items: [{ id: "s9", orig: "x", fast: "快" }] });
  assert.strictEqual(fetched, false);
  assert.strictEqual(r.degraded, true);
  assert.ok(/降載/.test(r.error));

  console.log("test_refine: all passed");
})().catch((e) => { console.error(e); process.exit(1); });
