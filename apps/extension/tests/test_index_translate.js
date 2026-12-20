// node tests/test_index_translate.js — v0.7.1 Bilibili Index-Translate 範本 fixture
"use strict";
const assert = require("assert");
let listener = null;
const store = { settings: { backend: "local", targetLang: "zh-TW", sourceLang: "auto",
  localUrl: "http://192.168.1.10:8772", localToken: "tok",
  translateEndpoint: "https://index-translate.bilibili.com/v1",
  translateModel: "Index-Translate-35B-A3B", translateKey: "",
  visionEndpoint: "https://index-translate.bilibili.com/v1", visionModel: "Index-Translate-35B-A3B",
  sttEndpoint: "https://api.openai.com/v1", sttModel: "whisper-1", indexTranslateEnabled: true,
  indexVisionEnabled: true } };
global.chrome = { storage: { local: {
    get: async (k) => typeof k === "string" ? { [k]: store[k] } : Object.assign({}, store),
    set: async (o) => Object.assign(store, o), remove: async () => {} } },
  runtime: { onMessage: { addListener: (fn) => { listener = fn; } } } };
const m = require("../background.js");
const send = (msg) => new Promise((res) => listener(msg, {}, res));
const jsonRes = (obj) => ({ ok: true, text: async () => JSON.stringify(obj) });

(async () => {
  // 範本：免金鑰、不改 STT、標代理與隱私/無保證
  const p = m.PROVIDER_PRESETS["bilibili-index"];
  assert.strictEqual(p.label, "Bilibili Index-Translate（免費公開 API，免申請）");
  assert.strictEqual(p.endpoint, "https://index-translate.bilibili.com/v1");
  assert.strictEqual(p.translateModel, "Index-Translate-35B-A3B");
  assert.strictEqual(p.visionModel, "Index-Translate-35B-A3B");
  assert.strictEqual(p.sttModel, null);
  assert.strictEqual(p.needsKey, false);
  assert.strictEqual(p.viaLocalProxy, true);
  assert.ok(/送到 Bilibili/.test(p.note) && /可用性保證/.test(p.note) && /412/.test(p.note) && /非預設/.test(p.note));
  assert.strictEqual(m.DEFAULTS.indexTranslateEnabled, false);
  assert.strictEqual(m.normalizeSettings({}).indexTranslateEnabled, false);
  assert.ok(m.isIndexEndpoint(p.endpoint) && !m.isIndexEndpoint("https://api.openai.com/v1"));

  // prompt 分用途：字幕/聊天/圖文皆繁中台灣用語、只輸出譯文、保留行數順序專名
  for (const purpose of ["subtitle", "chat", "vision"]) {
    const pr = m.indexPrompt(purpose, "zh-TW");
    assert.ok(/繁體中文（台灣用語/.test(pr) && /只輸出譯文/.test(pr) && /專有名詞/.test(pr), purpose);
  }
  assert.ok(/彈幕/.test(m.indexPrompt("chat", "zh-TW")));
  assert.ok(/圖片/.test(m.indexPrompt("vision", "zh-TW")));

  // 編號批次解析：全對接受、行數/編號不符拒絕
  assert.deepStrictEqual(m.parseNumberedBatch("1. 甲\n2. 乙", 2), ["甲", "乙"]);
  assert.strictEqual(m.parseNumberedBatch("1. 甲", 2), null);
  assert.strictEqual(m.parseNumberedBatch("2. 乙\n1. 甲", 2), null);
  assert.strictEqual(m.parseNumberedBatch("甲\n乙", 2), null);

  // 翻譯經本地代理：不直連 index host、帶 provider/purpose、不帶假金鑰
  const calls = [];
  global.fetch = async (url, opts) => {
    calls.push({ url, opts });
    assert.ok(!String(url).includes("index-translate.bilibili.com"), "不得直連 Index: " + url);
    const body = JSON.parse(opts.body);
    assert.strictEqual(body.provider, "bilibili-index");
    assert.strictEqual(body.purpose, "subtitle");
    assert.ok(!("Authorization" in (opts.headers || {})));
    return jsonRes({ ok: true, translated: "你好，今天的直播也很期待。", translate_provider: "bilibili-index" });
  };
  let r = await send({ type: "translate", text: "こんにちは" });
  assert.strictEqual(r.ok, true);
  assert.ok(/index-proxy/.test(r.backend));
  assert.strictEqual(calls[0].url, "http://192.168.1.10:8772/api/extension/translate");

  // 聊天批次：編號一次送、解析成功
  global.fetch = async (url, opts) => {
    assert.ok(!String(url).includes("index-translate.bilibili.com"));
    const body = JSON.parse(opts.body);
    assert.strictEqual(body.purpose, "chat");
    assert.ok(/^1\. /.test(body.text) && /\n2\. /.test(body.text));
    return jsonRes({ ok: true, translated: "1. 太棒了\n2. 謝謝" });
  };
  r = await send({ type: "translateBatch", texts: ["すごい", "ありがとう"] });
  assert.deepStrictEqual(r.results.map((x) => x.translated), ["太棒了", "謝謝"]);

  // 批次行數不一致 → 逐句重試
  let n = 0;
  global.fetch = async (url, opts) => {
    n++;
    const body = JSON.parse(opts.body);
    if (/^1\. /.test(body.text)) return jsonRes({ ok: true, translated: "1. 只有一行" });
    return jsonRes({ ok: true, translated: "逐句:" + body.text });
  };
  r = await send({ type: "translateBatch", texts: ["a", "b"] });
  assert.deepStrictEqual(r.results.map((x) => x.translated), ["逐句:a", "逐句:b"]);
  assert.strictEqual(n, 3);

  // 代理失敗退回既有後端（雲端非 Index）
  store.settings = Object.assign({}, store.settings,
    { translateEndpoint: "https://example.invalid/v1", translateModel: "m", backend: "local" });
  global.fetch = async (url) => {
    if (String(url).includes("/api/extension/translate")) throw new Error("connect ECONNREFUSED");
    return jsonRes({ choices: [{ message: { content: "備援譯文" } }] });
  };
  r = await send({ type: "translate", text: "hello" });
  assert.strictEqual(r.ok, true);
  assert.strictEqual(r.translated, "備援譯文");
  assert.strictEqual(r.fallbackUsed, true);

  // 未啟用 + 端點為 Index：不直連、明示需代理
  store.settings = Object.assign({}, store.settings,
    { indexTranslateEnabled: false, backend: "openai",
      translateEndpoint: "https://index-translate.bilibili.com/v1", fallbackOrder: "none" });
  global.fetch = async (url) => { throw new Error("不應發出請求: " + url); };
  r = await send({ type: "translate", text: "hello" });
  assert.strictEqual(r.ok, false);
  assert.ok(/412/.test(r.error) && /Windows 本地版代理/.test(r.error));

  // 圖文經 /api/ocr 代理
  store.settings = Object.assign({}, store.settings, { indexTranslateEnabled: true, indexVisionEnabled: true });
  global.fetch = async (url, opts) => {
    assert.strictEqual(url, "http://192.168.1.10:8772/api/ocr");
    const body = JSON.parse(opts.body);
    assert.strictEqual(body.provider, "bilibili-index");
    assert.strictEqual(body.purpose, "vision");
    assert.strictEqual(body.mime, "image/png");
    return jsonRes({ ok: true, text: "出口", translated: "出口", route: "cloud" });
  };
  r = await send({ type: "ocr", dataUrl: "data:image/png;base64,iVBORw0KGgo=" });
  assert.strictEqual(r.ok, true);
  assert.ok(/index-proxy/.test(r.backend));

  // 連線測試：經代理實翻 + 圖文狀態，不直連 Index
  global.fetch = async (url, opts) => {
    assert.ok(!String(url).includes("index-translate.bilibili.com"), "測試不得直連");
    if (String(url).endsWith("/api/status"))
      return jsonRes({ version: "x", config: { cloud_provider: "bilibili-index",
        cloud_endpoint: "https://index-translate.bilibili.com/v1", cloud_vision_model: "Index-Translate-35B-A3B" } });
    return jsonRes({ ok: true, translated: "你好，今天的直播也很期待。" });
  };
  r = await send({ type: "testConnection", settings: store.settings });
  assert.ok(r.detail.includes("Index實翻") && r.detail.includes("經代理實翻成功"), r.detail);
  assert.ok(r.detail.includes("Index圖文狀態") && r.detail.includes("未送圖片"), r.detail);
  assert.ok(r.detail.includes("免金鑰"), r.detail);

  console.log("test_index_translate: all passed");
})().catch((e) => { console.error(e); process.exit(1); });
