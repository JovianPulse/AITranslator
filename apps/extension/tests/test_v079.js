// node tests/test_v079.js — v0.7.9 PLaMo 3 Translate＋Hy-MT3 fixture（mock，無真金鑰不宣稱真 API 通）
"use strict";
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const read = (f) => fs.readFileSync(path.join(__dirname, "..", f), "utf8");
let listener = null;
const store = { settings: { backend: "openai", targetLang: "zh-TW", sourceLang: "auto",
  sttEndpoint: "https://api.openai.com/v1", sttModel: "whisper-1", sttKey: "stt-k",
  translateEndpoint: "https://api.platform.preferredai.jp/v1",
  translateModel: "plamo-3.0-translate", translateKey: "k",
  localUrl: "http://192.168.1.10:8772", localToken: "tok",
  refineGlossary: "配信=直播", providerPreset: "plamo" } };
global.chrome = { storage: { local: {
    get: async (k) => typeof k === "string" ? { [k]: store[k] } : Object.assign({}, store),
    set: async (o) => Object.assign(store, o), remove: async () => {} } },
  runtime: { onMessage: { addListener: (fn) => { listener = fn; } } } };
const m = require("../background.js");
const send = (msg) => new Promise((res) => listener(msg, {}, res));
const jsonRes = (obj, status) => ({ ok: !status || status < 300, status: status || 200,
  text: async () => JSON.stringify(obj) });

(async () => {
  assert.strictEqual(JSON.parse(read("manifest.json")).version, "0.7.10");
  // 範本：非預設、只改②、價格/授權/資料各一句標查證日、變體齊
  assert.strictEqual(m.DEFAULTS.providerPreset, "openai");
  const pl = m.PROVIDER_PRESETS.plamo, hy = m.PROVIDER_PRESETS.hymt;
  assert.strictEqual(pl.translateOnly, true); assert.strictEqual(pl.sttModel, null);
  assert.strictEqual(pl.translateModel, "plamo-3.0-translate");
  assert.deepStrictEqual(pl.variants.map((v) => v.value),
    ["plamo-3.0-translate", "plamo-3.0-translate-trial"]);
  assert.ok(/2027-01-31/.test(pl.variants[1].label) && /2026-12-24 查證/.test(pl.note));
  assert.ok(/Community License/.test(pl.note) && /送 Preferred Networks/.test(pl.note));
  assert.strictEqual(hy.endpoint, "https://tokenhub-intl.tencentmaas.com/v1"); // 新加坡優先
  assert.strictEqual(hy.translateModel, "hy-mt3-pro");
  assert.deepStrictEqual(hy.variants.map((v) => v.value), ["hy-mt3-pro", "hy-mt3-plus", "hy-mt3-lite"]);
  assert.strictEqual(hy.nodes.length, 2);
  assert.ok(/Apache-2.0/.test(hy.note) && /台灣註冊\/付款請以官方為準/.test(hy.note));
  assert.ok(/只翻文字、圖片先經 OCR/.test(pl.note) && /只翻文字、圖片先經 OCR/.test(hy.note));
  // 匯出不含金鑰
  const exp = JSON.stringify(m.sanitizeExport(store.settings));
  assert.ok(!exp.includes('"k"') && !exp.includes("stt-k") && !exp.includes("tok"));
  // 金鑰不跨主機沿用
  assert.strictEqual(m.keepKeyFor(pl.endpoint, pl.endpoint), true);
  assert.strictEqual(m.keepKeyFor(pl.endpoint, hy.endpoint), false);

  // PLaMo 官方 body：chat_template_kwargs zh-hant、省略 source、無 system、context/glossary
  let body = m.buildTranslateBody("plamo-cloud", "plamo-3.0-translate", "配信です", "zh-TW",
    "配信=直播", "前文");
  assert.strictEqual(body.chat_template_kwargs.target_lang, "zh-hant");
  assert.ok(!("source_lang" in body.chat_template_kwargs));
  assert.strictEqual(body.chat_template_kwargs.context, "前文");
  assert.deepStrictEqual(body.chat_template_kwargs.glossary, [{ source: "配信", target: "直播" }]);
  assert.deepStrictEqual(body.messages, [{ role: "user", content: "配信です" }]);
  assert.strictEqual(body.temperature, 0);
  // 本地 PLaMo：[plamo-translate] system
  body = m.buildTranslateBody("plamo-local", "plamo-3-translate-8b", "配信です", "zh-TW", "配信=直播", "前文");
  assert.ok(body.messages[0].content.startsWith("[plamo-translate]\ntarget_lang=zh-hant"));
  assert.ok(body.messages[0].content.includes("glossary=配信 => 直播"));
  assert.ok(body.messages[0].content.includes("---\n前文"));
  // Hy-MT3 官方中文 prompt：繁体中文全稱、術語/背景
  body = m.buildTranslateBody("hymt-cloud", "hy-mt3-pro", "配信です", "zh-TW", "", "");
  assert.strictEqual(body.messages[0].content,
    "将以下文本翻译为 繁体中文，注意只需要输出翻译后的结果，不要额外解释：\n配信です");
  const hp = m.hyMtPrompt("配信です", "ja", [["配信", "直播"]], "背景");
  assert.ok(hp.includes("参考下面的翻译：\n配信 翻译成 直播") && hp.includes("【背景信息】") && hp.includes("日语"));
  // kind 辨識
  assert.strictEqual(m.kindOfTranslate(pl.endpoint, "x"), "plamo-cloud");
  assert.strictEqual(m.kindOfTranslate("https://tokenhub.tencentmaas.com/v1", "hy-mt3-lite"), "hymt-cloud");
  assert.strictEqual(m.kindOfTranslate("http://192.168.1.10:8080/v1", "plamo-3-translate-8b"), "plamo-local");
  assert.strictEqual(m.kindOfTranslate("http://192.168.1.10:11434/v1", "hf.co/tencent/Hy-MT3-7B-GGUF:Q4_K_M"), "hymt-local");
  assert.strictEqual(m.kindOfTranslate("https://api.openai.com/v1", "gpt-4o-mini"), "generic");

  // 字幕翻譯直連 PLaMo：實際引擎顯示、簡轉繁把關、不強制句點（顯示層另處理）
  let calls = [];
  global.fetch = async (url, opts) => { calls.push({ url, opts });
    return jsonRes({ choices: [{ message: { content: "这是直播" } }] }); };
  let r = await send({ type: "translate", text: "これは配信です" });
  assert.strictEqual(r.ok, true);
  assert.strictEqual(r.translated, "這是直播");
  assert.ok(/PLaMo 3 Translate（plamo-3.0-translate）/.test(r.backend), r.backend);
  assert.strictEqual(calls[0].url, "https://api.platform.preferredai.jp/v1/chat/completions");
  assert.strictEqual(calls[0].opts.headers.Authorization, "Bearer k");

  // 聊天批次逐則官方 prompt（不用 JSON 批次格式）
  store.settings = Object.assign({}, store.settings,
    { translateEndpoint: hy.endpoint, translateModel: "hy-mt3-pro", providerPreset: "hymt" });
  calls = [];
  global.fetch = async (url, opts) => { calls.push(JSON.parse(opts.body));
    return jsonRes({ choices: [{ message: { content: "譯文" } }] }); };
  r = await send({ type: "translateBatch", texts: ["すごい", "ありがとう"], purpose: "chat" });
  assert.deepStrictEqual(r.results.map((x) => x.translated), ["譯文", "譯文"]);
  assert.strictEqual(calls.length, 2);
  assert.ok(calls[0].messages[0].content.includes("繁体中文"));
  assert.ok(/Hy-MT3（hy-mt3-pro／新加坡）/.test(r.backend), r.backend);

  // 失敗退回原引擎（本地版）＋明示；402 白話
  global.fetch = async (url) => {
    if (String(url).includes("tokenhub")) return jsonRes({ error: { message: "not opened" } }, 402);
    return jsonRes({ ok: true, translated: "本地譯文" });
  };
  r = await send({ type: "translate", text: "hello" });
  assert.strictEqual(r.ok, true); assert.strictEqual(r.translated, "本地譯文");
  assert.strictEqual(r.fallbackUsed, true);
  assert.ok(/Hy-MT3 失敗，已退回/.test(r.fallbackNote) && /402/.test(r.fallbackNote), r.fallbackNote);
  // 無備援：錯誤白話、保留原文由呼叫端
  store.settings = Object.assign({}, store.settings, { fallbackOrder: "none" });
  r = await send({ type: "translate", text: "hello" });
  assert.strictEqual(r.ok, false);
  assert.ok(/尚未在騰訊雲控制台開通/.test(r.error), r.error);
  // 未填金鑰不送出
  store.settings = Object.assign({}, store.settings, { translateKey: "", fallbackOrder: "primary-first" });
  global.fetch = async (url) => {
    assert.ok(!String(url).includes("tokenhub"), "未填金鑰不得送雲端");
    return jsonRes({ ok: true, translated: "本地譯文" });
  };
  r = await send({ type: "translate", text: "hello" });
  assert.strictEqual(r.translated, "本地譯文");
  assert.ok(/未填金鑰/.test(r.fallbackNote), r.fallbackNote);
  assert.ok(/未填金鑰/.test(m.translateEngineLabel(store.settings)));

  // 連線測試分項：端點/金鑰/模型/實翻（mock）
  store.settings = Object.assign({}, store.settings, { translateKey: "k" });
  global.fetch = async (url) => {
    if (String(url).includes("/api/status")) return jsonRes({ config: { stt_provider: "x", translate_provider: "y" } });
    if (String(url).includes("/models")) return jsonRes({ data: [{ id: "whisper-1" }] });
    return jsonRes({ choices: [{ message: { content: "你好，今天的直播也很期待" } }] });
  };
  r = await send({ type: "testConnection", settings: store.settings });
  for (const k of ["Hy-MT3端點", "Hy-MT3金鑰", "Hy-MT3模型", "Hy-MT3實翻", "實翻成功", "實際②翻譯引擎"])
    assert.ok(r.detail.includes(k), k + " missing:\n" + r.detail);

  // 圖文：純文字範本未另設視覺 → 明示只翻文字，不送圖片
  r = await send({ type: "ocr", dataUrl: "data:image/png;base64,iVBORw0KGgo=" });
  assert.strictEqual(r.ok, false);
  assert.ok(/只翻文字，圖片先經 OCR/.test(r.error), r.error);

  // 精修：範本帶 context/glossary 逐句
  calls = [];
  global.fetch = async (url, opts) => { calls.push(JSON.parse(opts.body));
    return jsonRes({ choices: [{ message: { content: "精修譯文" } }] }); };
  assert.strictEqual(m.refineStatus(store.settings).available, true);
  r = await send({ type: "refineBatch", context: ["前文一句"],
    items: [{ id: "s1", orig: "配信です", fast: "是直播" }] });
  assert.strictEqual(r.results[0].refined, "精修譯文");
  assert.ok(calls[0].messages[0].content.includes("【背景信息】") &&
            calls[0].messages[0].content.includes("配信 翻译成 直播"));

  // 本地目錄四級＋範本
  const cat = m.LOCAL_CATALOG.join("\n");
  for (const k of ["快速", "平衡", "品質（推薦）", "旗艦", "0.8B", "1.8B", "2B", "8B", "7B",
                   "31B", "30B-A3B", "Apache-2.0", "推估 RAM"])
    assert.ok(cat.includes(k), "catalog " + k);
  assert.strictEqual(m.LOCAL_TEMPLATES.length, 4);
  assert.ok(m.LOCAL_TEMPLATES.some((x) => x.port === "8080") &&
            m.LOCAL_TEMPLATES.some((x) => x.port === "11434" && /未實機驗證/.test(x.label)));

  // 設定頁/圖文入口文案精簡保留
  const options = read("options.html");
  for (const k of ["PLaMo 3 Translate（雲端，只改②翻譯）", "Hy-MT3（騰訊混元雲端，只改②翻譯）",
                   "本地模型目錄", "電腦區網 IP", "未實機驗證"])
    assert.ok(options.includes(k), "options " + k);
  assert.ok(read("app.html").includes("只翻文字，圖片先經 OCR"));
  console.log("test_v079: all passed");
})().catch((e) => { console.error(e); process.exit(1); });
