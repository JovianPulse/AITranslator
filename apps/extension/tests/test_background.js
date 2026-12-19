// node tests/test_background.js
"use strict";
const assert = require("assert");
let listener = null;
global.chrome = {
  storage: { local: { get: async () => ({ settings: {
    backend: "openai", targetLang: "zh-TW", sourceLang: "auto",
    translateEndpoint: "https://example.invalid/v1", translateModel: "m", translateKey: "",
    sttEndpoint: "https://example.invalid/v1", sttModel: "whisper-1", sttKey: ""
  } }) } },
  runtime: { onMessage: { addListener: (fn) => { listener = fn; } } }
};
const m = require("../AILiveTranslate-Extension/background.js");

assert.strictEqual(
  m.toTraditional("我认为这是一个四个月的差异，但它是一个重要的，四个月的差异。"),
  "我認為這是一個四個月的差異，但它是一個重要的，四個月的差異。");
assert.strictEqual(m.toTraditional("软件网络视频"), "軟體網路影片");
assert.strictEqual(m.maybeTraditional("软件", "zh-CN"), "软件");
assert.strictEqual(m.TRANSLATE_TIMEOUT_MS, 10000);
assert.ok(m.STT_TIMEOUT_MS >= 15000);
for (const k of ["capture_rms","captured_seconds","chunks_sent","chunks_dropped",
                 "last_chars","total_chars","stt_status","translate_status",
                 "last_error","translate_timeouts","stt_timeouts","last_latency_s"]) {
  assert.ok(k in m.diagSnapshot(), "missing diag field " + k);
}

function send(msg) {
  return new Promise((resolve) => listener(msg, {}, resolve));
}
(async () => {
  // 翻譯供應商回簡體 → 目標繁體必須轉繁體，且回應帶 diagnostics
  global.fetch = async () => ({ ok: true, text: async () => JSON.stringify({
    choices: [{ message: { content: "我认为这是软件的差异" } }] }) });
  let r = await send({ type: "translate", text: "hello" });
  assert.strictEqual(r.ok, true);
  assert.strictEqual(r.translated, "我認為這是軟體的差異");
  assert.ok(r.diagnostics && "translate_timeouts" in r.diagnostics);

  // 翻譯逾時看門狗：短逾時直接驗證 fetchJson abort → timeout 旗標與跳句文案
  global.fetch = (url, opts) => new Promise((_, reject) => {
    opts.signal.addEventListener("abort", () => {
      const e = new Error("aborted"); e.name = "AbortError"; reject(e);
    });
  });
  await assert.rejects(
    m.fetchJson("https://example.invalid/x", {}, 50, "翻譯"),
    (e) => e.timeout === true && /翻譯逾時.*跳過該句/.test(e.message));
  // v0.3.0 推薦路徑：只推薦一條，字幕軌>本地>雲端>未設定
  assert.strictEqual(m.recommendPath({backend:"openai",translateEndpoint:"x",translateModel:"m",localUrl:"http://a"},true).path,"captions");
  assert.strictEqual(m.recommendPath({backend:"openai",translateEndpoint:"x",translateModel:"m",localUrl:"http://a"},false).path,"local");
  assert.strictEqual(m.recommendPath({backend:"openai",translateEndpoint:"x",translateModel:"m",localUrl:""},false).path,"openai");
  assert.strictEqual(m.recommendPath({backend:"none"},false).path,"none");
  // 備援順序：主後端在前，另一個已設定後端在後；fallback none 只留主後端
  assert.deepStrictEqual(m.backendOrder({backend:"openai",fallback:"auto",translateEndpoint:"x",translateModel:"m",localUrl:"http://a"}),["openai","local"]);
  assert.deepStrictEqual(m.backendOrder({backend:"openai",fallback:"none",translateEndpoint:"x",translateModel:"m",localUrl:"http://a"}),["openai"]);
  console.log("extension background tests OK");
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
