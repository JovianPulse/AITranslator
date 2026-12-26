// node tests/test_v073.js — v0.7.3 下載分清/斷句合併/簡轉繁/句尾句點
"use strict";
const assert = require("assert");
const fs = require("fs");
const path = require("path");
global.chrome = {
  storage: { local: {
    get: async () => ({}), set: async () => {}, remove: async () => {}
  } },
  runtime: { onMessage: { addListener: () => {} } }
};
const m = require("../background.js");
const R = require("../refine.js");

// A 插件無本地模型下載，設定頁分清①辨識/②翻譯
const options = fs.readFileSync(path.join(__dirname, "..", "options.html"), "utf8");
assert.ok(options.includes("不下載任何模型"));
assert.ok(options.includes("① 語音轉文字（辨識）"));
assert.ok(options.includes("② 文字翻譯"));
assert.ok(options.includes("雲端翻譯不需下載模型"));
const manifest = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "manifest.json"), "utf8"));
assert.strictEqual(manifest.version, "0.7.10");

// B 斷句：日文助詞/中文連接詞延續、partial→final、停頓、最大等待
const seg = new m.SentenceSegmenter();
assert.deepStrictEqual(seg.feed("今日は", { start: 0, end: 2000, pauseAfterMs: 900 }), []);
assert.strictEqual(seg.partial, "今日は");
let out = seg.feed("いい天気ですね。", { start: 2000, end: 4000, pauseAfterMs: 900 });
assert.strictEqual(out[0].text, "今日はいい天気ですね。");
assert.strictEqual(out[0].reason, "句末標點");
const seg2 = new m.SentenceSegmenter();
assert.deepStrictEqual(seg2.feed("因為", { start: 0, end: 1000, pauseAfterMs: 900 }), []);
assert.deepStrictEqual(seg2.feed("今天下雨，所以", { start: 1000, end: 3000, pauseAfterMs: 900 }), []);
out = seg2.feed("我們在家看影片", { start: 3000, end: 5000, pauseAfterMs: 900 });
assert.strictEqual(out[0].text, "因為今天下雨，所以我們在家看影片");
assert.strictEqual(out[0].reason, "停頓");
const seg3 = new m.SentenceSegmenter();
assert.deepStrictEqual(seg3.feed("I think that", { start: 0, end: 3000, pauseAfterMs: 900 }), []);
out = seg3.feed("this is a very long sentence without ending",
  { start: 3000, end: 7200, pauseAfterMs: 0 });
assert.strictEqual(out[0].reason, "最大等待上限");
assert.strictEqual(seg3.diagnostics().segment_pause_s, 0.8);
assert.strictEqual(seg3.diagnostics().segment_max_s, 7);

// C 簡轉繁台灣詞彙、zh-CN 不誤轉、殘留重試、prompt
(async () => {
  assert.strictEqual(await m.finalizeTraditional("软件视频网络维护识别下载链接", "zh-TW"),
    "軟體影片網路維護辨識下載連結");
  assert.strictEqual(await m.finalizeTraditional("软件视频", "zh-CN"), "软件视频");
  assert.deepStrictEqual(m.simplifiedResidual("軟體影片網路"), []);
  let calls = 0;
  const fixed = await m.finalizeTraditional("软件镋", "zh-TW", async () => { calls++; return "這是軟體影片"; });
  assert.ok(m.simplifiedResidual("軟體镋").length);
  assert.strictEqual(calls, 1);
  assert.strictEqual(fixed, "這是軟體影片");
  const prompt = m.indexPrompt("subtitle", "zh-TW");
  assert.ok(prompt.includes("繁體中文（台灣）") && prompt.includes("不要使用簡體字"));
  assert.ok(prompt.includes("句尾不要加句號") && prompt.includes("未完句不要補成完整句"));
  const payload = R.buildRefinePayload([{ id: "s1", orig: "a", fast: "b" }],
    { targetLabel: "繁體中文（台灣）" });
  assert.ok(payload.includes("不要使用簡體字") && payload.includes("句尾不要加句號"));

  // D 句尾句點顯示移除、問號/小數/縮寫保留
  assert.strictEqual(m.stripTerminalPeriod("你好。"), "你好");
  assert.strictEqual(m.stripTerminalPeriod("Hello."), "Hello");
  assert.strictEqual(m.stripTerminalPeriod("真的嗎？"), "真的嗎？");
  assert.strictEqual(m.stripTerminalPeriod("太棒了！"), "太棒了！");
  assert.strictEqual(m.stripTerminalPeriod("等一下…"), "等一下…");
  assert.strictEqual(m.stripTerminalPeriod("價格是 3.5"), "價格是 3.5");
  assert.strictEqual(m.stripTerminalPeriod("U.S."), "U.S.");

  // 直連雲端翻譯 prompt 含上下文只翻新句；殘留簡體重試一次
  const bodies = [];
  let n = 0;
  global.fetch = async (url, opts) => {
    bodies.push(JSON.parse(opts.body));
    n++;
    const content = n === 1 ? "软件镋" : "這是軟體影片";
    return { ok: true, status: 200,
      text: async () => JSON.stringify({ choices: [{ message: { content } }] }) };
  };
  const s = Object.assign({}, m.DEFAULTS, {
    backend: "openai", targetLang: "zh-TW",
    translateEndpoint: "https://example.invalid/v1", translateModel: "m", translateKey: "k"
  });
  const translated = await m.translateOpenAI(s, "これはテストです", "zh-TW",
    { purpose: "subtitle", context: [["前", "前文"], ["前2", "前文2"], ["前3", "前文3"]] });
  assert.strictEqual(translated, "這是軟體影片");
  assert.ok(bodies[0].messages[0].content.includes("繁體中文（台灣）"));
  assert.ok(bodies[0].messages[0].content.includes("只翻最後一句"));
  // 上下文只帶前 2 句（system + 2*2 + user）
  assert.strictEqual(bodies[0].messages.length, 6);
  console.log("test_v073: all passed");
})().catch((e) => { console.error(e); process.exit(1); });
