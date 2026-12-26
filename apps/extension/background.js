// 愛翻譯（AI 翻譯） — background
// 通訊邊界：插件不能直接連 Muse 對話或空間版內建模型（空間無公開 API）。
// 後端只有使用者自備的 OpenAI 相容端點，或 Windows 本地版區網位址。
"use strict";
const api = (typeof browser !== "undefined") ? browser : chrome;
// v0.7.0 Bilibili 共用模組：Firefox background scripts 已先載入 bilibili.js；
// Chrome service worker 用 importScripts；Node 測試用 require。
try {
  if (typeof importScripts === "function") {
    if (typeof AiltBilibili === "undefined") importScripts("bilibili.js");
    if (typeof AiltRefine === "undefined") importScripts("refine.js");
  }
} catch (e) { /* 下方 require/明示錯誤處理 */ }
if (typeof require === "function") {
  try { if (typeof AiltBilibili === "undefined") require("./bilibili.js"); } catch (e) { /* bilibiliSearch 會明示 */ }
  try { if (typeof AiltRefine === "undefined") require("./refine.js"); } catch (e) { /* 精修會明示不可用 */ }
}

const DEFAULTS = {
  enabled: true,
  targetLang: "zh-TW",
  sourceLang: "auto",
  bilingual: true,
  fontSize: 20,
  bgOpacity: 0.65,
  mode: "auto",            // auto | captionsOnly
  backend: "none",         // none | openai | local
  sttEndpoint: "https://api.openai.com/v1",
  sttModel: "whisper-1",
  sttKey: "",
  translateEndpoint: "https://api.openai.com/v1",
  translateModel: "gpt-4o-mini",
  translateKey: "",
  localUrl: "http://192.168.1.10:8772",
  localToken: "",
  fallback: "auto",        // 舊欄位（相容）：auto | none
  fallbackOrder: "primary-first", // primary-first | local-first | cloud-first | none
  providerPreset: "openai",       // openai | openrouter | ollama | lmstudio | custom
  visionEndpoint: "",      // 空 = 沿用翻譯端點
  visionModel: "",         // 空 = 沿用翻譯模型（OCR 視覺）
  visionKey: "",           // 空 = 沿用翻譯金鑰
  translateTimeoutSec: 10,
  sttTimeoutSec: 30,
  retryCount: 0,           // 非逾時失敗重試次數（0–3）；逾時跳句不重試
  temperature: 0.2,
  streamEnabled: false,    // 串流回應（SSE）；字幕仍整句顯示，僅相容性選項
  voiceLangA: "zh-TW", voiceLangB: "ja", tts: false,
  chatEnabled: false,      // 公開直播聊天室翻譯（頁面「聊」按鈕開關，預設關避免額外費用）
  chatOnlyTranslated: false,
  chatLangMode: "skip-target", // skip-target（已是目標語言不翻）| only-selected | all（全翻）
  chatLangs: ["ja", "en", "ko"], // only-selected 時要翻的語系
  chatFontSize: 14,        // 聊天面板字體（12–20）
  chatPanelHeight: 38,     // 聊天列表高度 vh（26/38/55）
  chatOverlay: true,       // 全螢幕半透明聊天疊加
  chatOverlayOpacity: 0.82,
  chatSendLang: "ja",      // 發言譯成語言（直播語言，使用者可改）
  indexTranslateEnabled: false, // Bilibili Index-Translate 範本啟用（預設關；經 Windows 本地版代理）
  indexVisionEnabled: false,    // 同步套用到 OCR/圖文視覺（經本地版 /api/ocr 代理）
  refineEnabled: true,          // v0.7.2 雙軌精修開關（只有啟用 Index 範本+連本地版才真的送）
  refineGlossary: "",           // 術語表/角色名（每行 原文=譯名），精修批次附上
  searchTranslateEnabled: true, // popup Bilibili 搜尋結果批次翻譯（可關，失敗保留原文）
  composeTone: "casual",        // 發言草稿語氣 polite|casual|fan
  searchLiveOnly: true,    // 搜尋入口只看直播（預設開）
  twitchClientId: ""       // 使用者自建 Twitch Client ID（公開識別碼；token 另存 twitchAuth、不匯出）
};


// ---------- 供應商預設範本（只填位址/模型範例，不含金鑰；套用不覆寫已填金鑰） ----------
const PROVIDER_PRESETS = {
  openai: { label: "OpenAI 相容（官方範本）", endpoint: "https://api.openai.com/v1",
    sttModel: "whisper-1", translateModel: "gpt-4o-mini", visionModel: "gpt-4o-mini",
    needsKey: true, note: "雲端服務：音訊/文字/圖片會送出，可能產生費用，請確認隱私政策。" },
  openrouter: { label: "OpenRouter", endpoint: "https://openrouter.ai/api/v1",
    sttModel: "", translateModel: "openai/gpt-4o-mini", visionModel: "openai/gpt-4o-mini",
    needsKey: true, note: "雲端服務，會收費；辨識依模型支援。" },
  ollama: { label: "Ollama（本機）", endpoint: "http://localhost:11434/v1",
    sttModel: "", translateModel: "qwen2.5:7b", visionModel: "llava",
    needsKey: false, note: "本機服務免雲端費；無語音辨識，模型需先 pull。" },
  lmstudio: { label: "LM Studio（本機）", endpoint: "http://localhost:1234/v1",
    sttModel: "", translateModel: "", visionModel: "",
    needsKey: false, note: "本機服務免雲端費；先載入模型並啟動 Local Server，無語音辨識。" },
  custom: { label: "自訂 OpenAI 相容端點", endpoint: "", sttModel: "", translateModel: "", visionModel: "",
    needsKey: true, note: "自填位址/模型/金鑰；費用與隱私依該服務政策。" },
  // v0.7.1：免金鑰公開端點正式支援（不要求假金鑰）；sttModel=null 表示套用時不改 STT。
  // 插件 Origin 直連會被 Bilibili WAF 回 412，不移除 Origin 繞風控，改經 Windows 本地版代理。
  // v0.7.9 PLaMo/Hy-MT3：只改②文字翻譯（sttModel=null 不改①辨識），非預設、套用才用；
  // 插件背景直連（套用時申請 host 權限，比照既有雲端範本），不經本地代理。
  plamo: { label: "PLaMo 3 Translate（Preferred Networks，雲端）",
    endpoint: "https://api.platform.preferredai.jp/v1", sttModel: null,
    translateModel: "plamo-3.0-translate", visionModel: "",
    needsKey: true, translateOnly: true, kind: "plamo-cloud",
    variants: [{ value: "plamo-3.0-translate", label: "正式版 plamo-3.0-translate（預設）" },
               { value: "plamo-3.0-translate-trial", label: "試用版 plamo-3.0-translate-trial（至 2027-01-31 免費）" }],
    note: "價格（2026-12-24 查證）：正式版輸入 66、輸出 275 日圓/百萬 token（含稅），試用版至 2027-01-31 免費、之後價格未公布。授權：PLaMo Community License，個人/非商用免費免登記，商用依營收登記或另簽約。資料：翻譯文字直送 Preferred Networks，失敗退回原引擎/原文；純文字，只翻文字、圖片先經 OCR。" },
  hymt: { label: "Hy-MT3（騰訊混元 TokenHub，雲端）",
    endpoint: "https://tokenhub-intl.tencentmaas.com/v1", sttModel: null,
    translateModel: "hy-mt3-pro", visionModel: "",
    needsKey: true, translateOnly: true, kind: "hymt-cloud",
    variants: [{ value: "hy-mt3-pro", label: "hy-mt3-pro（預設）" },
               { value: "hy-mt3-plus", label: "hy-mt3-plus" },
               { value: "hy-mt3-lite", label: "hy-mt3-lite" }],
    nodes: [{ value: "https://tokenhub-intl.tencentmaas.com/v1", label: "新加坡節點（優先）" },
            { value: "https://tokenhub.tencentmaas.com/v1", label: "廣州節點" }],
    note: "價格（2026-12-24 查證）：pro/plus 輸入 0.5、輸出 2 元人民幣/百萬 token，lite 輸入 0.3、輸出 1.2 元。授權：Apache-2.0 可商用再散布（保留授權聲明）；需騰訊雲帳號開通，台灣註冊/付款請以官方為準，兩站金鑰不互通。資料：翻譯文字直送騰訊混元 TokenHub，失敗退回原引擎/原文；純文字，只翻文字、圖片先經 OCR。" },
  "plamo-local": { label: "本地 PLaMo（電腦 llama.cpp/Ollama，區網）",
    endpoint: "http://192.168.1.10:8080/v1", sttModel: null,
    translateModel: "plamo-3-translate-8b", visionModel: "",
    needsKey: false, translateOnly: true, kind: "plamo-local",
    note: "本地模型需連電腦本地後端（插件不含模型）；文字只送你的電腦，失敗退回原引擎/原文。純文字，只翻文字、圖片先經 OCR。" },
  "hymt-local": { label: "本地 Hy-MT3（電腦 llama.cpp/Ollama，區網）",
    endpoint: "http://192.168.1.10:8080/v1", sttModel: null,
    translateModel: "hy-mt3-7b", visionModel: "",
    needsKey: false, translateOnly: true, kind: "hymt-local",
    note: "本地模型需連電腦本地後端（插件不含模型，Ollama 未實機驗證）；文字只送你的電腦，失敗退回原引擎/原文。純文字，只翻文字、圖片先經 OCR。" },
  "bilibili-index": { label: "Bilibili Index-Translate（免費公開 API，免申請）",
    endpoint: "https://index-translate.bilibili.com/v1", sttModel: null,
    translateModel: "Index-Translate-35B-A3B", visionModel: "Index-Translate-35B-A3B",
    needsKey: false, viaLocalProxy: true,
    note: "免費免金鑰、非預設；文字／圖片送到 Bilibili，無可用性保證，須經 Windows 本地版代理（直連被擋 412）。" },
};
const INDEX_TRANSLATE = { endpoint: "https://index-translate.bilibili.com/v1",
  host: "index-translate.bilibili.com", model: "Index-Translate-35B-A3B",
  label: "Bilibili Index-Translate（免費公開 API，免申請）" };
function isIndexEndpoint(url) {
  try { return new URL(String(url || "")).hostname.toLowerCase() === INDEX_TRANSLATE.host; }
  catch (e) { return false; }
}
// ---------- v0.7.9 PLaMo 3 Translate＋Hy-MT3（規格 2026-12-24 查證，對齊 Android v1.6.27） ----------
// 雲端由插件背景直連：MV3 背景 fetch 在使用者授權 host 權限後不受頁面 CORS 限制，
// 比照既有 OpenAI/OpenRouter 範本；不像 Index 有 WAF 412 實測紀錄，故不走本地代理。
// 若直連被 CORS/WAF/網路擋下，錯誤白話明示並退回原引擎/原文（見 friendlyTranslateError）。
const PLAMO_ENDPOINT = "https://api.platform.preferredai.jp/v1";
const HYMT_ENDPOINT_SG = "https://tokenhub-intl.tencentmaas.com/v1";
const HYMT_ENDPOINT_GZ = "https://tokenhub.tencentmaas.com/v1";
const TEXT_ONLY_NOTE = "純文字模型：只翻文字，圖片先經 OCR（請另設視覺 OCR 端點/模型）。";
const LOCAL_CATALOG = [
  "快速｜PLaMo 3 Translate 0.8B｜0.57GB｜PLaMo Community License｜低階電腦/短句備選｜推估 RAM 約 1.2–1.8GB",
  "快速｜Hy-MT3 1.8B｜1.35GB｜Apache-2.0｜低階電腦/短句｜推估 RAM 約 2–2.8GB",
  "平衡｜PLaMo 3 Translate 2B｜1.81GB｜PLaMo Community License｜記憶體不足時降級｜推估 RAM 約 2.4–3.2GB",
  "品質（推薦）｜PLaMo 3 Translate 8B｜5.28GB｜PLaMo Community License｜日常字幕/聊天｜推估 RAM 約 6–7GB，建議 16GB",
  "品質（推薦）｜Hy-MT3 7B｜5.15GB｜Apache-2.0｜日常字幕/聊天｜推估 RAM 約 5.8–6.8GB，建議 16GB",
  "旗艦｜PLaMo 3 Translate 31B｜19.53GB｜PLaMo Community License｜進階可選｜推估 RAM 約 21–23GB，建議 32GB",
  "旗艦｜Hy-MT3 30B-A3B｜19.50GB｜Apache-2.0｜進階可選｜推估 RAM 約 20–22GB，建議 32GB"];
const LOCAL_TEMPLATES = [
  { label: "PLaMo 8B（llama.cpp，電腦）", port: "8080", model: "plamo-3-translate-8b", preset: "plamo-local" },
  { label: "PLaMo 8B（Ollama，電腦）", port: "11434", model: "hf.co/pfnet/plamo-3-translate-8b-GGUF:Q4_K_M", preset: "plamo-local" },
  { label: "Hy-MT3 7B（llama.cpp，電腦）", port: "8080", model: "hy-mt3-7b", preset: "hymt-local" },
  { label: "Hy-MT3 7B（Ollama，電腦，未實機驗證）", port: "11434", model: "hf.co/tencent/Hy-MT3-7B-GGUF:Q4_K_M", preset: "hymt-local" }];
function normEndpoint(u) { return String(u || "").trim().replace(/\/+$/, ""); }
function isLocalEndpoint(url) {
  const u = String(url || "").toLowerCase();
  return u.includes("://localhost") || u.includes("://127.") || u.includes("://192.168.") ||
    u.includes("://10.") || /:\/\/172\.(1[6-9]|2[0-9]|3[01])\./.test(u);
}
// 依端點＋模型辨識翻譯格式；本地靠模型名含 plamo/hy-mt 辨識。
function kindOfTranslate(endpoint, model) {
  const e = normEndpoint(endpoint).toLowerCase();
  if (e === PLAMO_ENDPOINT) return "plamo-cloud";
  if (e === HYMT_ENDPOINT_SG || e === HYMT_ENDPOINT_GZ) return "hymt-cloud";
  if (isLocalEndpoint(endpoint)) {
    const m = String(model || "").toLowerCase();
    if (m.includes("plamo")) return "plamo-local";
    if (m.includes("hy-mt")) return "hymt-local";
  }
  return "generic";
}
function isTextOnlyKind(kind) { return kind !== "generic"; }
function hostOfUrl(url) { try { return new URL(String(url || "")).host.toLowerCase(); } catch (e) { return ""; } }
// 同主機才保留舊金鑰，換供應商不把別家金鑰送過去。
function keepKeyFor(currentEndpoint, newEndpoint) {
  const a = hostOfUrl(currentEndpoint), b = hostOfUrl(newEndpoint);
  return !!a && a === b;
}
function plamoLang(code) {
  if (code === "zh-TW") return "zh-hant"; // 不可 zh-TW
  if (code === "zh-CN") return "zh-hans";
  return code || "zh-hant";
}
function hyMtLangName(code) {
  return { "zh-TW": "繁体中文", "zh-CN": "简体中文", ja: "日语", en: "英语", ko: "韩语",
    es: "西班牙语", fr: "法语", de: "德语", vi: "越南语", th: "泰语",
    id: "印度尼西亚语", ar: "阿拉伯语", ru: "俄语", yue: "粤语" }[code] || "繁体中文";
}
function parseGlossaryPairs(glossary) {
  const out = [];
  for (const part of String(glossary || "").split(/[,，;；\n]/)) {
    const p = part.trim(); if (!p) continue;
    let i = p.indexOf("=>"), len = 2;
    if (i < 0) { i = p.indexOf("="); len = 1; }
    if (i <= 0 || i + len >= p.length) continue;
    const a = p.slice(0, i).trim(), b = p.slice(i + len).trim();
    if (a && b) out.push([a, b]);
  }
  return out;
}
function hyMtPrompt(text, targetCode, terms, context) {
  const target = hyMtLangName(targetCode);
  let sb = "";
  if (terms && terms.length) {
    sb += "参考下面的翻译：\n";
    for (const [a, b] of terms) sb += a + " 翻译成 " + b + "\n";
  }
  const ctx = String(context || "").trim();
  if (ctx) sb += "【背景信息】\n" + ctx + "\n请结合背景信息将以下文本翻译为 " + target + "。\n【待翻译文本】\n" + text;
  else sb += "将以下文本翻译为 " + target + "，注意只需要输出翻译后的结果，不要额外解释：\n" + text;
  return sb;
}
// 組官方格式 request body。context 只供理解、不重翻；來源省略=自動偵測。
function buildTranslateBody(kind, model, text, targetCode, glossary, context) {
  const terms = parseGlossaryPairs(glossary);
  const ctx = String(context || "").trim();
  // PLaMo 官方預設 temperature 0；Hy-MT3 官方建議 0.7，字幕穩定採 0（非官方建議值）。
  const body = { model: String(model || "").trim(), temperature: 0, messages: [] };
  if (kind === "plamo-cloud") {
    const kwargs = { target_lang: plamoLang(targetCode) }; // 無 system、省略 source_lang
    if (ctx) kwargs.context = ctx;
    if (terms.length) kwargs.glossary = terms.map(([a, b]) => ({ source: a, target: b }));
    body.chat_template_kwargs = kwargs;
    body.messages.push({ role: "user", content: String(text || "") });
  } else if (kind === "plamo-local") {
    let sys = "[plamo-translate]\ntarget_lang=" + plamoLang(targetCode) + "\n";
    for (const [a, b] of terms) sys += "glossary=" + a + " => " + b + "\n";
    if (ctx) sys += "---\n" + ctx;
    body.messages.push({ role: "system", content: sys.trim() });
    body.messages.push({ role: "user", content: String(text || "") });
  } else { // Hy-MT3 官方中文 prompt（雲端/本地相同，語言全稱）
    body.messages.push({ role: "user", content: hyMtPrompt(String(text || ""), targetCode, terms, ctx) });
  }
  return body;
}
function contextText(opts) {
  if (!opts) return "";
  if (typeof opts.contextText === "string") return opts.contextText;
  if (Array.isArray(opts.context))
    return opts.context.map((x) => Array.isArray(x) ? x[0] : x).filter(Boolean).join("\n").slice(-600);
  return "";
}
// 實際②翻譯引擎白話名稱（設定狀態/字幕引擎/退回明示共用同一真相）。
function translateEngineLabel(s) {
  s = normalizeSettings(s);
  if (s.indexTranslateEnabled) return "Bilibili Index-Translate（經 Windows 本地版代理）";
  const kind = kindOfTranslate(s.translateEndpoint, s.translateModel);
  const m = s.translateModel || "";
  if (kind === "plamo-cloud")
    return s.translateKey ? "PLaMo 3 Translate（" + m + "）" : "PLaMo 範本已套用，未填金鑰（不會送出）";
  if (kind === "hymt-cloud")
    return s.translateKey ? "Hy-MT3（" + m + "／" + (normEndpoint(s.translateEndpoint).toLowerCase() === HYMT_ENDPOINT_SG ? "新加坡" : "廣州") + "）"
      : "Hy-MT3 範本已套用，未填金鑰（不會送出）";
  if (kind === "plamo-local") return "本地 PLaMo（電腦後端／" + m + "）";
  if (kind === "hymt-local") return "本地 Hy-MT3（電腦後端／" + m + "）";
  if (s.backend === "local") return "Windows 本地版";
  return m ? "雲端/本機 OpenAI 相容（" + m + "）" : "尚未設定";
}
function fallbackNoteFor(kind, backendLabel) {
  const who = kind.startsWith("plamo") ? "PLaMo" : kind.startsWith("hymt") ? "Hy-MT3" : "主翻譯引擎";
  return who + " 失敗，已退回" + (backendLabel || "原引擎") + "。";
}
// HTTP/直連錯誤白話化（不含金鑰、不顯示整段 HTML）；逾時旗標保留。
function friendlyTranslateError(kind, e) {
  if (e && e.timeout) return e;
  const msg = String(e && e.message || e);
  const who = kind.startsWith("plamo") ? "PLaMo" : kind.startsWith("hymt") ? "Hy-MT3" : "雲端翻譯";
  const code = Number((msg.match(/HTTP (\d{3})/) || [])[1] || 0);
  let out = "";
  if (code === 402 && kind.startsWith("hymt"))
    out = "HTTP 402：Hy-MT3 模型尚未在騰訊雲控制台開通（或額度不足），已退回原引擎/原文。";
  else if (code === 401 || code === 403)
    out = "HTTP " + code + "：" + who + " 金鑰無效或無權限，請檢查金鑰（遮罩欄位）與節點是否對應，已退回原引擎/原文。";
  else if (code === 404)
    out = "HTTP 404：" + who + " 端點或模型名不存在，請檢查模型名，已退回原引擎/原文。";
  else if (code === 429)
    out = "HTTP 429：" + who + " 請求太頻繁/額度受限，已退回原引擎/原文，稍後再試。";
  else if (code === 400)
    out = "HTTP 400：" + who + " 請求參數或模型不支援，請檢查模型名，已退回原引擎/原文。";
  else if (code >= 500)
    out = "HTTP " + code + "：" + who + " 服務暫時異常，已退回原引擎/原文，稍後再試。";
  else if (/failed to fetch|networkerror|load failed/i.test(msg))
    out = who + " 直連失敗（網路/CORS/WAF 或端點未授權）：請確認已允許插件存取該端點、網路正常，已退回原引擎/原文。";
  if (!out) return e instanceof Error ? e : new Error(msg);
  const err = new Error(out); err.friendly = true; return err;
}
function indexProxyError(what) {
  return new Error((what || "Bilibili Index-Translate") +
    "不能由插件直連（插件 Origin 會被 Bilibili WAF 回 412，不繞風控），" +
    "需經 Windows 本地版代理：請開啟本地版（區網模式）、在本地版設定套用「Bilibili Index-Translate」範本，" +
    "並在插件填本地版區網位址/token 後再試；未連本地版時此範本不可用。");
}
// 用途分開的 prompt（字幕/聊天彈幕/圖文）；經代理時隨請求附 prompt_hint，
// 本地版現行以其內建台灣用語 prompt 翻譯，未來版可直接採用此提示。
function indexPrompt(purpose, targetLang) {
  const target = targetLang === "zh-TW"
    ? "繁體中文（台灣）——使用台灣慣用詞彙與標點，不要使用簡體字或中國大陸用語"
    : (LANG_NAMES[targetLang] || targetLang || "繁體中文（台灣）");
  if (purpose === "chat")
    return "你是直播聊天室/彈幕翻譯。把每則聊天翻成" + target +
      "，只輸出譯文，不要解釋；保留行數、順序與專有名詞，口語、網路用語與梗照原意自然翻譯，⟦數字⟧ 佔位符原樣保留。";
  if (purpose === "refine")
    return "你是字幕精修翻譯。依前後文、角色名與術語表把每句精修成" + target +
      "，只輸出精修結果，每行 ID 與譯文以 Tab 分隔，行數與 ID 與輸入完全一致，不要解釋、不要合併省略，專有名詞照術語表。" +
      "字幕句尾不要加句號「。」或「.」；未完句不要補成完整句。";
  if (purpose === "danmaku")
    return "你是 Bilibili 直播彈幕翻譯。把每則彈幕翻成" + target +
      "，只輸出譯文，不要解釋；保留行數、順序與專有名詞，俚語、梗與社群表達照原意自然翻譯，⟦數字⟧ 佔位符原樣保留。";
  if (purpose === "comment")
    return "你是影片留言翻譯。把每則留言翻成" + target +
      "，只輸出譯文，不要解釋；保留行數、順序與專有名詞，口語、網路用語與梗照原意自然翻譯，⟦數字⟧ 佔位符原樣保留。";
  if (purpose === "search")
    return "你是搜尋結果翻譯。把標題、簡介與作者名逐則翻成" + target +
      "，只輸出譯文，不要解釋；保留行數、順序、專有名詞與數字。";
  if (purpose === "keyword")
    return "把搜尋關鍵字翻成" + target + "，只輸出譯後的關鍵字，不要解釋、不要加引號。";
  if (String(purpose || "").startsWith("compose"))
    return "把中文發言草稿翻成" + target + "，依指定語氣（禮貌/口語/粉絲）自然表達，只輸出譯文，不要解釋、不要加引號，保留專有名詞與表情符號。";
  if (purpose === "vision")
    return "辨識圖片中的文字並翻成" + target +
      "，只輸出譯文，不要解釋；保留原本行數、順序、專有名詞、數字與版面分行。";
  return "你是即時字幕翻譯。把字幕翻成" + target +
    "，只輸出譯文，不要解釋、不要加引號；保留行數、順序與專有名詞，編號格式原樣保留。" +
    "字幕句尾不要加句號「。」或「.」；問號、驚嘆號、省略號可保留；" +
    "原文未完句不要補成完整句、不要自行補句尾句點；小數點與縮寫照原文保留。" +
    "附上的前文只供理解，只翻最後一句，不要輸出前文譯文。";
}
// 編號批次解析：行數/編號/順序全對才接受，否則回 null 由呼叫端逐句重試。
function parseNumberedBatch(out, expected) {
  if (!out) return null;
  const lines = String(out).trim().split(/\r?\n/).map((x) => x.trim()).filter(Boolean);
  if (lines.length !== expected) return null;
  const arr = [];
  for (let i = 0; i < lines.length; i++) {
    const m = lines[i].match(/^(\d+)[.、)]\s*(.+)$/);
    if (!m || Number(m[1]) !== i + 1 || !m[2].trim()) return null;
    arr.push(m[2].trim());
  }
  return arr;
}
const SECRET_FIELDS = ["sttKey", "translateKey", "visionKey", "localToken",
  "twitchAccessToken", "twitchRefreshToken", "twitchAuth", "twitchDevicePending"];
function clampNum(v, lo, hi, dflt) { const n = Number(v); return isNaN(n) ? dflt : Math.min(hi, Math.max(lo, n)); }
function normalizeSettings(s) {
  const out = Object.assign({}, DEFAULTS, s || {});
  if (!(s && s.fallbackOrder) || out.fallbackOrder === "auto")
    out.fallbackOrder = out.fallback === "none" ? "none" : "primary-first";
  out.fallback = out.fallbackOrder === "none" ? "none" : "auto";
  out.translateTimeoutSec = clampNum(out.translateTimeoutSec, 3, 60, 10);
  out.sttTimeoutSec = clampNum(out.sttTimeoutSec, 5, 120, 30);
  out.retryCount = Math.round(clampNum(out.retryCount, 0, 3, 0));
  out.temperature = clampNum(out.temperature, 0, 1, 0.2);
  out.streamEnabled = !!out.streamEnabled;
  if (!["skip-target", "only-selected", "all"].includes(out.chatLangMode)) out.chatLangMode = "skip-target";
  if (!Array.isArray(out.chatLangs)) out.chatLangs = ["ja", "en", "ko"];
  out.chatLangs = out.chatLangs.filter((x) => typeof x === "string").slice(0, 12);
  out.chatFontSize = Math.round(clampNum(out.chatFontSize, 12, 20, 14));
  out.chatPanelHeight = [26, 38, 55].includes(Number(out.chatPanelHeight)) ? Number(out.chatPanelHeight) : 38;
  out.chatOverlay = out.chatOverlay !== false;
  out.chatOverlayOpacity = clampNum(out.chatOverlayOpacity, 0.35, 1, 0.82);
  if (typeof out.chatSendLang !== "string" || !out.chatSendLang) out.chatSendLang = "ja";
  out.searchLiveOnly = out.searchLiveOnly !== false;
  out.indexTranslateEnabled = out.indexTranslateEnabled === true;
  out.indexVisionEnabled = out.indexVisionEnabled === true;
  out.refineEnabled = out.refineEnabled !== false;
  out.refineGlossary = typeof out.refineGlossary === "string" ? out.refineGlossary.slice(0, 4000) : "";
  out.searchTranslateEnabled = out.searchTranslateEnabled !== false;
  if (!["polite", "casual", "fan"].includes(out.composeTone)) out.composeTone = "casual";
  out.twitchClientId = typeof out.twitchClientId === "string" ? out.twitchClientId.trim() : "";
  return out;
}
function sanitizeExport(s) {
  const out = normalizeSettings(s);
  for (const k of SECRET_FIELDS) delete out[k];
  return { app: "AITranslator-extension", settingsVersion: 1, exportedAt: new Date().toISOString(), settings: out };
}
function mergeImport(current, payload) {
  const incoming = payload && payload.settings ? payload.settings : payload;
  if (!incoming || typeof incoming !== "object" || Array.isArray(incoming))
    throw new Error("匯入檔格式不符：找不到 settings 物件");
  const merged = Object.assign({}, current || {});
  const applied = [];
  for (const k of Object.keys(DEFAULTS)) {
    if (SECRET_FIELDS.includes(k)) continue; // 匯入永不覆寫金鑰/token
    if (k in incoming) { merged[k] = incoming[k]; applied.push(k); }
  }
  if (!applied.length) throw new Error("匯入檔沒有可套用的設定欄位");
  return { settings: normalizeSettings(merged), applied };
}
function backendStatus(s) {
  s = normalizeSettings(s);
  return {
    primary: s.backend,
    order: backendOrder(s),
    fallbackOrder: s.fallbackOrder,
    local: { configured: backendReadyFor(s, "local"), url: s.localUrl || "", hasToken: !!s.localToken },
    openai: { configured: backendReadyFor(s, "openai"), endpoint: s.translateEndpoint || "",
      translateModel: s.translateModel || "", sttModel: s.sttModel || "",
      visionModel: s.visionModel || s.translateModel || "", hasKey: !!(s.translateKey || s.sttKey),
      preset: s.providerPreset || "custom" },
    index: { enabled: !!s.indexTranslateEnabled, visionEnabled: !!s.indexVisionEnabled,
      endpoint: INDEX_TRANSLATE.endpoint, model: INDEX_TRANSLATE.model,
      via: "Windows 本地版代理（/api/extension/translate、/api/ocr）" },
    translateEngine: translateEngineLabel(s),
    translateKind: kindOfTranslate(s.translateEndpoint, s.translateModel),
    refine: refineStatus(s) };
}

// v0.7.2 雙軌精修狀態：只有啟用 Index 範本且連上本地版才可用，否則明示不可用。
function refineStatus(s) {
  s = normalizeSettings(s);
  const enabled = s.refineEnabled !== false;
  const kind = kindOfTranslate(s.translateEndpoint, s.translateModel);
  const tplReady = !s.indexTranslateEnabled && isTextOnlyKind(kind) &&
    backendReadyFor(s, "openai") && (kind.endsWith("-local") || !!s.translateKey);
  const available = enabled && ((s.indexTranslateEnabled === true && !!s.localUrl) || tplReady);
  return { enabled, available,
    reason: !enabled ? "雙軌精修已關閉（設定或 popup 可開啟），只顯示快速軌譯文。"
      : s.indexTranslateEnabled === true && !s.localUrl ? "精修不可用：未連 Windows 本地版，只顯示快速軌。"
      : s.indexTranslateEnabled === true ? "雙軌精修開啟（文字送 Bilibili）。"
      : tplReady ? "雙軌精修開啟（" + translateEngineLabel(s) + "，帶上下文/術語）。"
      : isTextOnlyKind(kind) && !kind.endsWith("-local") && !s.translateKey
        ? "精修不可用：" + translateEngineLabel(s) + "，只顯示快速軌。"
      : "精修不可用：未啟用 Index 範本，只顯示快速軌。" };
}

// ---------- 簡→繁（與 App/本地版共用規格：目標繁體時轉換，台灣用語優先） ----------
const S2T_PHRASES = [["软件", "軟體"], ["硬件", "硬體"], ["网络", "網路"], ["互联网", "網際網路"], ["视频", "影片"], ["信息", "資訊"], ["数据", "資料"], ["数据库", "資料庫"], ["质量", "品質"], ["项目", "專案"], ["程序", "程式"], ["默认", "預設"], ["设置", "設定"], ["打印", "列印"], ["鼠标", "滑鼠"], ["屏幕", "螢幕"], ["内存", "記憶體"], ["硬盘", "硬碟"], ["服务器", "伺服器"], ["用户", "使用者"], ["登录", "登入"], ["账号", "帳號"], ["密码", "密碼"], ["差异", "差異"], ["认为", "認為"], ["觉得", "覺得"], ["问题", "問題"], ["时间", "時間"], ["现在", "現在"], ["已经", "已經"], ["这个", "這個"], ["什么", "什麼"], ["我们", "我們"], ["他们", "他們"], ["没有", "沒有"], ["应该", "應該"], ["因为", "因為"], ["然后", "然後"], ["还有", "還有"], ["还是", "還是"], ["手机", "手機"], ["电脑", "電腦"], ["电话", "電話"], ["电视", "電視"], ["新闻", "新聞"], ["直播", "直播"], ["会议", "會議"], ["听证", "聽證"], ["总统", "總統"], ["政府", "政府"], ["国家", "國家"], ["经济", "經濟"], ["市场", "市場"], ["公司", "公司"], ["工作", "工作"], ["学习", "學習"], ["学生", "學生"], ["老师", "老師"], ["朋友", "朋友"], ["家庭", "家庭"], ["孩子", "孩子"], ["生活", "生活"], ["发展", "發展"], ["社会", "社會"], ["历史", "歷史"], ["文化", "文化"], ["教育", "教育"], ["健康", "健康"], ["医院", "醫院"], ["医生", "醫生"], ["法律", "法律"], ["政治", "政治"], ["军事", "軍事"], ["战争", "戰爭"], ["和平", "和平"], ["安全", "安全"], ["环境", "環境"], ["技术", "技術"], ["科学", "科學"], ["研究", "研究"], ["报告", "報告"], ["调查", "調查"], ["决定", "決定"], ["选择", "選擇"], ["机会", "機會"], ["开始", "開始"], ["结束", "結束"], ["继续", "繼續"], ["重要", "重要"], ["主要", "主要"], ["特别", "特別"], ["非常", "非常"], ["可能", "可能"], ["需要", "需要"], ["希望", "希望"], ["知道", "知道"], ["了解", "了解"], ["发现", "發現"], ["出现", "出現"], ["发生", "發生"], ["变化", "變化"], ["关系", "關係"], ["影响", "影響"], ["结果", "結果"], ["原因", "原因"], ["情况", "情況"], ["方式", "方式"], ["方法", "方法"], ["方面", "方面"], ["部分", "部分"], ["全部", "全部"], ["所有", "所有"], ["其他", "其他"], ["自己", "自己"], ["大家", "大家"], ["人们", "人們"], ["世界", "世界"], ["中国", "中國"], ["美国", "美國"], ["日本", "日本"], ["台湾", "台灣"], ["香港", "香港"], ["国际", "國際"], ["国内", "國內"], ["国外", "國外"], ["地区", "地區"], ["城市", "城市"], ["农村", "農村"], ["农业", "農業"], ["工业", "工業"], ["商业", "商業"], ["贸易", "貿易"], ["金融", "金融"], ["银行", "銀行"], ["价格", "價格"], ["产品", "產品"], ["生产", "生產"], ["消费", "消費"], ["投资", "投資"], ["增长", "成長"], ["减少", "減少"], ["增加", "增加"], ["提高", "提高"], ["降低", "降低"], ["支持", "支持"], ["反对", "反對"], ["同意", "同意"], ["不同", "不同"], ["相同", "相同"], ["一样", "一樣"], ["一起", "一起"], ["一直", "一直"], ["一定", "一定"], ["一般", "一般"], ["第一", "第一"], ["最后", "最後"], ["最近", "最近"], ["今天", "今天"], ["明天", "明天"], ["昨天", "昨天"], ["今年", "今年"], ["去年", "去年"], ["以后", "以後"], ["以前", "以前"], ["时候", "時候"], ["小时", "小時"], ["分钟", "分鐘"], ["个月", "個月"], ["个", "個"], ["这", "這"], ["为", "為"], ["认", "認"]];
const S2T_PAIRS = "爱愛碍礙袄襖坝壩罢罷摆擺败敗颁頒办辦帮幫绑綁宝寶报報贝貝备備辈輩笔筆闭閉边邊变變标標别別宾賓并並补補参參残殘蚕蠶仓倉层層产產长長尝嘗肠腸厂廠畅暢车車彻徹尘塵陈陳衬襯称稱惩懲迟遲齿齒冲衝虫蟲宠寵筹籌丑醜础礎处處触觸传傳创創词詞辞辭聪聰从從达達带帶贷貸单單担擔胆膽当當挡擋党黨导導岛島祷禱灯燈邓鄧敌敵递遞点點电電垫墊调調叠疊订訂东東动動冻凍栋棟斗鬥独獨读讀赌賭断斷锻鍛队隊对對兑兌钝鈍夺奪堕墮恶惡饿餓尔爾发發罚罰阀閥范範饭飯访訪飞飛费費纷紛奋奮粪糞丰豐风風锋鋒冯馮凤鳳肤膚妇婦复復负負赋賦赶趕个個给給根根巩鞏贡貢钩鉤构構购購够夠顾顧刮刮挂掛关關观觀馆館广廣归歸规規龟龜国國过過还還韩韓汉漢号號合合后後壶壺护護华華画畫话話怀懷坏壞欢歡环環缓緩换換黄黃汇匯会會毁毀惠惠昏昏获獲祸禍击擊鸡雞积積极極际際继繼纪紀记記际際价價驾駕坚堅间間艰艱监監拣揀简簡见見建建剑劍荐薦鉴鑑将將浆漿奖獎讲講酱醬骄驕胶膠脚腳搅攪轿轎阶階节節洁潔结結届屆借借紧緊仅僅进進经經惊驚竞競净淨径徑纠糾旧舊举舉据據惧懼剧劇绝絕军軍开開凯凱刊刊壳殼颗顆课課恳懇垦墾坑坑空空夸誇块塊宽寬矿礦亏虧困困扩擴阔闊蜡蠟来來赖賴兰蘭拦攔栏欄烂爛劳勞乐樂类類泪淚离離礼禮历歷厉厲丽麗联聯练練炼煉粮糧两兩辆輛疗療辽遼聊聊猎獵临臨邻鄰灵靈龄齡领領刘劉龙龍楼樓录錄陆陸虑慮绿綠乱亂伦倫轮輪罗羅萝蘿逻邏骆駱码碼骂罵买買卖賣迈邁麦麥满滿么麼没沒门門们們梦夢弥彌谜謎绵綿面面庙廟灭滅鸣鳴铭銘谋謀亩畝纳納难難恼惱脑腦内內拟擬鸟鳥聂聶宁寧钮鈕农農浓濃诺諾欧歐盘盤庞龐抛拋赔賠喷噴贫貧频頻苹蘋凭憑评評泼潑颇頗扑撲铺鋪朴樸齐齊骑騎棋棋气氣弃棄牵牽签簽钱錢潜潛浅淺枪槍强強墙牆抢搶桥橋乔喬窃竊亲親轻輕倾傾庆慶穷窮琼瓊秋秋区區驱驅权權劝勸却卻确確让讓扰擾热熱认認荣榮绒絨软軟锐銳润潤洒灑萨薩赛賽伞傘丧喪扫掃涩澀杀殺纱紗筛篩晒曬伤傷赏賞烧燒绍紹设設摄攝审審肾腎渗滲声聲胜勝圣聖师師诗詩湿濕时時识識实實蚀蝕驶駛势勢视視试試饰飾适適释釋寿壽兽獸书書输輸术術树樹竖豎数數帅帥双雙谁誰顺順说說硕碩丝絲饲飼松鬆讼訟诉訴肃肅虽雖随隨岁歲孙孫损損缩縮锁鎖态態摊攤贪貪谈談叹嘆汤湯唐唐烫燙涛濤讨討腾騰体體条條调調贴貼铁鐵听聽厅廳图圖涂塗团團推推颓頹蜕蛻脱脫驮馱湾灣弯彎万萬网網为為围圍违違伟偉伪偽纬緯卫衛温溫闻聞稳穩问問卧臥乌烏无無吴吳务務误誤雾霧牺犧习習袭襲戏戲细細虾蝦峡峽狭狹吓嚇鲜鮮闲閒贤賢显顯险險现現宪憲献獻乡鄉详詳响響项項萧蕭销銷晓曉协協胁脅写寫谢謝兴興绪緒续續轩軒悬懸选選学學寻尋讯訊压壓亚亞严嚴岩巖盐鹽颜顏厌厭验驗扬揚阳陽养養样樣瑶瑤药藥爷爺业業叶葉页頁医醫仪儀遗遺艺藝忆憶议議异異译譯阴陰银銀隐隱应應营營赢贏影影拥擁优優邮郵犹猶游遊诱誘于於鱼魚渔漁与與语語狱獄预預远遠愿願约約跃躍云雲运運杂雜灾災载載暂暫赞贊脏髒则則择擇泽澤责責贼賊赠贈扎紮闸閘诈詐斋齋债債战戰张張涨漲账賬赵趙这這针針诊診阵陣争爭征徵证證郑鄭织織职職执執直直纸紙质質滞滯钟鐘种種众眾昼晝皱皺猪豬诸諸术術烛燭嘱囑著著注注筑築专專砖磚转轉赚賺桩樁装裝壮壯状狀坠墜准準资資踪蹤总總纵縱组組钻鑽嘴嘴边邊际際应應当當国國时時过過进進远遠运運还還这這么麼为為么麼们們个個来來对對开開关關门門问問间間闻聞阅閱队隊阳陽阴陰阵陣阶階际際陆陸陈陳随隨隐隱难難双雙难難称稱种種积積称稱秘祕称稱称稱称稱称稱称稱称稱称稱称稱称稱称稱称稱称稱称稱称稱称稱";
const S2T_CHAR = {};
for (let i = 0; i + 1 < S2T_PAIRS.length; i += 2) S2T_CHAR[S2T_PAIRS[i]] = S2T_PAIRS[i + 1];
function toTraditional(text) {
  if (!text) return text;
  let out = String(text);
  for (const [a, b] of [...S2T_PHRASES].sort((x, y) => y[0].length - x[0].length)) {
    if (out.includes(a)) out = out.split(a).join(b);
  }
  return [...out].map((c) => S2T_CHAR[c] || c).join("");
}
function maybeTraditional(text, targetLang) {
  return targetLang === "zh-TW" ? toTraditional(text) : text;
}
// v0.7.3 簡轉繁擴充（與 Windows 版共用同一套對照表；自建表，非 OpenCC 資料檔。
// OpenCC 為 Apache-2.0，本版不內嵌其字典，改擴充既有表＋殘留偵測重試）。
S2T_PHRASES.push(...[["头发", "頭髮"], ["复制", "複製"], ["粘贴", "貼上"], ["剪切", "剪下"], ["撤销", "復原"], ["文件夹", "資料夾"], ["浏览器", "瀏覽器"], ["应用程序", "應用程式"], ["操作系统", "作業系統"], ["人工智能", "人工智慧"], ["机器学习", "機器學習"], ["深度学习", "深度學習"], ["云端", "雲端"], ["在线", "線上"], ["离线", "離線"], ["实时", "即時"], ["弹幕", "彈幕"], ["粉丝", "粉絲"], ["点赞", "按讚"], ["转发", "轉發"], ["下载", "下載"], ["上传", "上傳"], ["链接", "連結"], ["网址", "網址"], ["网页", "網頁"], ["网站", "網站"], ["注册", "註冊"], ["验证码", "驗證碼"], ["显卡", "顯示卡"], ["主板", "主機板"], ["固态硬盘", "固態硬碟"], ["移动硬盘", "行動硬碟"], ["摄像头", "攝影機"], ["麦克风", "麥克風"], ["耳机", "耳機"], ["扬声器", "喇叭"], ["打印机", "印表機"], ["复印", "影印"], ["扫描", "掃描"], ["充电宝", "行動電源"], ["充电器", "充電器"], ["数据线", "傳輸線"], ["信号", "訊號"], ["直播间", "直播間"], ["观众", "觀眾"], ["翻译", "翻譯"], ["识别", "辨識"], ["语音", "語音"], ["录音", "錄音"], ["录像", "錄影"], ["截图", "截圖"], ["画质", "畫質"], ["音质", "音質"], ["延迟", "延遲"], ["卡顿", "卡頓"], ["流畅", "流暢"], ["选项", "選項"], ["菜单", "選單"], ["按钮", "按鈕"], ["键盘", "鍵盤"], ["触摸", "觸控"], ["滑动", "滑動"], ["滚动", "捲動"], ["点击", "點擊"], ["双击", "雙擊"], ["长按", "長按"], ["确认", "確認"], ["保存", "儲存"], ["删除", "刪除"], ["添加", "新增"], ["编辑", "編輯"], ["搜索", "搜尋"], ["查找", "尋找"], ["筛选", "篩選"], ["导入", "匯入"], ["导出", "匯出"], ["打开", "開啟"], ["关闭", "關閉"], ["启动", "啟動"], ["暂停", "暫停"], ["失败", "失敗"], ["错误", "錯誤"], ["消息", "訊息"], ["状态", "狀態"], ["进度", "進度"], ["连接", "連線"], ["断开", "中斷"], ["宽带", "寬頻"], ["账单", "帳單"], ["支付", "付款"], ["余额", "餘額"], ["优惠券", "優惠券"], ["积分", "點數"], ["等级", "等級"], ["会员", "會員"], ["权限", "權限"], ["访问", "存取"], ["拒绝", "拒絕"], ["允许", "允許"], ["隐私", "隱私"], ["验证", "驗證"], ["绑定", "綁定"], ["解绑", "解除綁定"], ["身份证", "身分證"], ["护照", "護照"], ["签证", "簽證"], ["机票", "機票"], ["酒店", "飯店"], ["餐厅", "餐廳"], ["外卖", "外送"], ["快递", "快遞"], ["邮编", "郵遞區號"], ["地铁", "捷運"], ["公交", "公車"], ["出租车", "計程車"], ["飞机", "飛機"], ["火车", "火車"], ["高铁", "高鐵"], ["汽车", "汽車"], ["自行车", "腳踏車"], ["摩托车", "機車"], ["电动车", "電動車"], ["充电桩", "充電樁"], ["停车场", "停車場"], ["皇后", "皇后"], ["太后", "太后"], ["以后", "以後"]]);
for (let i = 0; i + 1 < "维維觉覺汇彙键鍵滚滾删刪辑輯筛篩滤濾启啟暂暫错錯静靜麦麥摄攝缆纜蓝藍连連红紅级級册冊侣侶侨僑俭儉偿償储儲刚剛剂劑勋勳匮匱厕廁厨廚县縣叙敘呕嘔呜嗚咏詠咸鹹哑啞哗嘩唠嘮唤喚啧嘖啰囉啸嘯喽嘍嘘噓园園圆圓场場坛壇坞塢坟墳垄壟堑塹妆妝妈媽娄婁娅婭娇嬌娱娛娴嫻婶嬸孪孿寝寢对對尧堯尴尷尽盡属屬屡屢屿嶼岂豈岗崗岖嶇岚嵐岭嶺峄嶧峡峽峥崢峦巒崭嶄嵘嶸巅巔币幣庄莊庐廬库庫废廢张張弹彈归歸录錄彦彥径徑忏懺忧憂怂慫怃憮怄慪怅悵怆愴怜憐怼懟怿懌恳懇恶惡恸慟恹懨恺愷恻惻恼惱悬懸悭慳悯憫惊驚惧懼惨慘惩懲惫憊惬愜惭慚惮憚惯慣愠慍愦憒愤憤愿願慑懾懑懣懒懶戏戲戗戧战戰览覽讯訊询詢诚誠诞誕诂詁诃訶诅詛诈詐诛誅诞誕诟詬诠詮诡詭诣詣诤諍该該诧詫诨諢诩詡诫誡诬誣诮誚诰誥诲誨诳誆诶誒请請诹諏诼諑诽誹诿諉谀諛谂諗谄諂谅諒谆諄谇誶谊誼谌諶谍諜谎謊谏諫谐諧谑謔谒謁谓謂谔諤谕諭谖諼谗讒谘諮谙諳谚諺谛諦谝諞谞諝谟謨谠讜谡謖谣謠谤謗谥諡谦謙谧謐谨謹谩謾谪謫谫譾谬謬谭譚谮譖谯譙谰讕谱譜谲譎谳讞谴譴谵譫谶讖财財责責贤賢账賬货貨贩販贪貪贫貧贬貶贮貯贯貫贰貳贱賤贲賁贳貰贶貺贸貿贺賀贻貽贽贄贾賈贿賄赀貲赁賃赂賂赃贓赅賅赆贐赇賕赈賑赉賚赊賒赋賦赍齎赎贖赏賞赐賜赑贔赒賙赓賡赔賠赕賧赖賴赗賵赘贅赙賻赛賽赜賾赝贗赞贊赟贇赡贍赣贛贝貝贞貞负負贡貢贫貧货貨贩販贪貪贯貫贱賤贴貼贷貸贸貿费費贺賀贼賊贾賈资資赋賦赌賭赏賞赔賠赖賴赚賺赛賽赞贊赠贈钅釒钆釓钇釔针針钉釘钊釗钋釙钌釕钍釷钎釺钏釧钐釤钒釩钓釣钔鍆钕釹钖鍚钗釵钙鈣钚鈈钛鈦钜鉅钝鈍钞鈔钟鐘钠鈉钡鋇钢鋼钣鈑钤鈐钥鑰钦欽钧鈞钨鎢钩鉤钪鈧钫鈁钬鈥钭鈄钮鈕钯鈀钰鈺钱錢钲鉦钳鉗钴鈷钵缽钶鈳钷鉕钸鈸钹鈹钺鉞钻鑽钼鉬钽鉭钾鉀钿鈿铀鈾铁鐵铂鉑铃鈴铄鑠铅鉛铆鉚铇鉋铈鈰铉鉉铊鉈铋鉍铌鈮铍鈹铎鐸铏鉶铐銬铑銠铒鉺铓鋩铕銪铖鋮铗鋏铘鋣铙鐃铚銍铛鐺铜銅铝鋁铞銱铟銦铠鎧铡鍘铢銖铣銑铤鋌铥銩铦銛铧鏵铨銓铩鎩铪鉿铫銚铬鉻铮錚铯銫铰鉸铱銥铲鏟铳銃铴鐋铵銨银銀铷銣铸鑄铹鐒铺鋪铻鋙铼錸铽鋱链鏈铿鏗销銷锁鎖锂鋰锄鋤锅鍋锆鋯锇鋨锉銼锊鋝锋鋒锌鋅锍鋶锎鐦锏鐧锐銳锑銻锒鋃锔鋦锕錒锖錆锗鍺锘鍩错錯锚錨锜錡锝鍀锞錁锟錕锠錩锡錫锢錮锣鑼锤錘锥錐锦錦锧鑕锨鍁锩錈锪鍃锫錇锬錟锭錠键鍵锯鋸锰錳锱錙锲鍥锳鍈锴鍇锵鏘锶鍶锷鍔锸鍤锹鍬锺鍾锻鍛锼鎪锽鍠锾鍰锿鎄镀鍍镁鎂镂鏤镃鎡镄鐨镆鏌镇鎮镈鎛镉鎘镊鑷镌鐫镍鎳镎鎿镏鎦镐鎬镑鎊镒鎰镓鎵镔鑌镕鎔镖鏢镗鏜镘鏝镙鏍镚鏰镛鏞镜鏡镝鏑镞鏃镟鏇镠鎦镡鐔镢鐝镣鐐镤鏷镥鑥镦鐓镧鑭镨鐠镩鑹镪鏹镫鐙镬鑊镭鐳镮鐶镯鐲镰鐮镱鐿镲鑔镳鏢镴鑞镵鑱镶鑲".length; i += 2) {
  const _p = "维維觉覺汇彙键鍵滚滾删刪辑輯筛篩滤濾启啟暂暫错錯静靜麦麥摄攝缆纜蓝藍连連红紅级級册冊侣侶侨僑俭儉偿償储儲刚剛剂劑勋勳匮匱厕廁厨廚县縣叙敘呕嘔呜嗚咏詠咸鹹哑啞哗嘩唠嘮唤喚啧嘖啰囉啸嘯喽嘍嘘噓园園圆圓场場坛壇坞塢坟墳垄壟堑塹妆妝妈媽娄婁娅婭娇嬌娱娛娴嫻婶嬸孪孿寝寢对對尧堯尴尷尽盡属屬屡屢屿嶼岂豈岗崗岖嶇岚嵐岭嶺峄嶧峡峽峥崢峦巒崭嶄嵘嶸巅巔币幣庄莊庐廬库庫废廢张張弹彈归歸录錄彦彥径徑忏懺忧憂怂慫怃憮怄慪怅悵怆愴怜憐怼懟怿懌恳懇恶惡恸慟恹懨恺愷恻惻恼惱悬懸悭慳悯憫惊驚惧懼惨慘惩懲惫憊惬愜惭慚惮憚惯慣愠慍愦憒愤憤愿願慑懾懑懣懒懶戏戲戗戧战戰览覽讯訊询詢诚誠诞誕诂詁诃訶诅詛诈詐诛誅诞誕诟詬诠詮诡詭诣詣诤諍该該诧詫诨諢诩詡诫誡诬誣诮誚诰誥诲誨诳誆诶誒请請诹諏诼諑诽誹诿諉谀諛谂諗谄諂谅諒谆諄谇誶谊誼谌諶谍諜谎謊谏諫谐諧谑謔谒謁谓謂谔諤谕諭谖諼谗讒谘諮谙諳谚諺谛諦谝諞谞諝谟謨谠讜谡謖谣謠谤謗谥諡谦謙谧謐谨謹谩謾谪謫谫譾谬謬谭譚谮譖谯譙谰讕谱譜谲譎谳讞谴譴谵譫谶讖财財责責贤賢账賬货貨贩販贪貪贫貧贬貶贮貯贯貫贰貳贱賤贲賁贳貰贶貺贸貿贺賀贻貽贽贄贾賈贿賄赀貲赁賃赂賂赃贓赅賅赆贐赇賕赈賑赉賚赊賒赋賦赍齎赎贖赏賞赐賜赑贔赒賙赓賡赔賠赕賧赖賴赗賵赘贅赙賻赛賽赜賾赝贗赞贊赟贇赡贍赣贛贝貝贞貞负負贡貢贫貧货貨贩販贪貪贯貫贱賤贴貼贷貸贸貿费費贺賀贼賊贾賈资資赋賦赌賭赏賞赔賠赖賴赚賺赛賽赞贊赠贈钅釒钆釓钇釔针針钉釘钊釗钋釙钌釕钍釷钎釺钏釧钐釤钒釩钓釣钔鍆钕釹钖鍚钗釵钙鈣钚鈈钛鈦钜鉅钝鈍钞鈔钟鐘钠鈉钡鋇钢鋼钣鈑钤鈐钥鑰钦欽钧鈞钨鎢钩鉤钪鈧钫鈁钬鈥钭鈄钮鈕钯鈀钰鈺钱錢钲鉦钳鉗钴鈷钵缽钶鈳钷鉕钸鈸钹鈹钺鉞钻鑽钼鉬钽鉭钾鉀钿鈿铀鈾铁鐵铂鉑铃鈴铄鑠铅鉛铆鉚铇鉋铈鈰铉鉉铊鉈铋鉍铌鈮铍鈹铎鐸铏鉶铐銬铑銠铒鉺铓鋩铕銪铖鋮铗鋏铘鋣铙鐃铚銍铛鐺铜銅铝鋁铞銱铟銦铠鎧铡鍘铢銖铣銑铤鋌铥銩铦銛铧鏵铨銓铩鎩铪鉿铫銚铬鉻铮錚铯銫铰鉸铱銥铲鏟铳銃铴鐋铵銨银銀铷銣铸鑄铹鐒铺鋪铻鋙铼錸铽鋱链鏈铿鏗销銷锁鎖锂鋰锄鋤锅鍋锆鋯锇鋨锉銼锊鋝锋鋒锌鋅锍鋶锎鐦锏鐧锐銳锑銻锒鋃锔鋦锕錒锖錆锗鍺锘鍩错錯锚錨锜錡锝鍀锞錁锟錕锠錩锡錫锢錮锣鑼锤錘锥錐锦錦锧鑕锨鍁锩錈锪鍃锫錇锬錟锭錠键鍵锯鋸锰錳锱錙锲鍥锳鍈锴鍇锵鏘锶鍶锷鍔锸鍤锹鍬锺鍾锻鍛锼鎪锽鍠锾鍰锿鎄镀鍍镁鎂镂鏤镃鎡镄鐨镆鏌镇鎮镈鎛镉鎘镊鑷镌鐫镍鎳镎鎿镏鎦镐鎬镑鎊镒鎰镓鎵镔鑌镕鎔镖鏢镗鏜镘鏝镙鏍镚鏰镛鏞镜鏡镝鏑镞鏃镟鏇镠鎦镡鐔镢鐝镣鐐镤鏷镥鑥镦鐓镧鑭镨鐠镩鑹镪鏹镫鐙镬鑊镭鐳镮鐶镯鐲镰鐮镱鐿镲鑔镳鏢镴鑞镵鑱镶鑲";
  if (_p[i] !== _p[i + 1]) S2T_CHAR[_p[i]] = _p[i + 1];
}
const SIMPLIFIED_ONLY = new Set("维觉汇键滚删辑筛滤启暂错静麦摄缆蓝连红级册侣侨俭偿储刚剂勋匮厕厨县叙呕呜咏咸哑哗唠唤啧啰啸喽嘘园圆场坛坞坟垄堑妆妈娄娅娇娱娴婶孪寝对尧尴尽属屡屿岂岗岖岚岭峄峡峥峦崭嵘巅币庄庐库废张弹归录彦径忏忧怂怃怄怅怆怜怼怿恳恶恸恹恺恻恼悬悭悯惊惧惨惩惫惬惭惮惯愠愦愤愿慑懑懒戏戗战览讯询诚诞诂诃诅诈诛诟诠诡诣诤该诧诨诩诫诬诮诰诲诳诶请诹诼诽诿谀谂谄谅谆谇谊谌谍谎谏谐谑谒谓谔谕谖谗谘谙谚谛谝谞谟谠谡谣谤谥谦谧谨谩谪谫谬谭谮谯谰谱谲谳谴谵谶财责贤账货贩贪贫贬贮贯贰贱贲贳贶贸贺贻贽贾贿赀赁赂赃赅赆赇赈赉赊赋赍赎赏赐赑赒赓赔赕赖赗赘赙赛赜赝赞赟赡赣钅针钉钊钋钌钍钎钏钐钒钓钔钕钗钙钚钛钜钝钞钟钠钡钢钣钤钥钦钧钨钩钪钫钬钭钮钯钰钱钲钳钴钵钶钷钸钹钺钻钼钽钾钿铀铁铂铃铄铅铆铇铈铉铊铋铌铍铎铏铐铑铒铓铕铖铗铘铙铚铛铜铝铞铟铠铡铢铣铤铥铦铧铨铩铪铫铬铮铯铰铱铲铳铴铵银铷铸铹铺铻铼铽链铿销锁锂锄锅锆锇锉锊锋锌锍锎锏锐锑锒锔锕锖锗锘错锚锜锝锞锟锠锡锢锣锤锥锦锧锨锩锪锫锬锭键锯锰锱锲锳锴锵锶锷锸锹锺锻锼锽锾锿镀镁镂镃镄镆镇镈镉镊镋镌镍镎镏镐镑镒镓镔镕镖镗镘镙镚镛镜镝镞镟镠镡镢镣镤镥镦镧镨镩镪镫镬镭镮镯镰镱镲镳镴镵镶爱碍袄坝罢摆败颁办帮绑宝报贝备辈笔闭边变标别宾并补参残蚕仓层产长尝肠厂畅车彻尘陈衬称惩迟齿冲虫宠筹丑础处触传创词辞聪从达带贷单担胆当挡党导岛祷灯邓敌递点电垫调叠订东动冻栋斗独读赌断锻队对兑钝夺堕恶饿尔发罚阀范饭访飞费纷奋粪丰风锋冯凤肤妇复负赋赶个给巩贡钩构购够顾挂关观馆广归规龟国过还韩汉号后壶护华画话怀坏欢环缓换黄汇会毁获祸击鸡积积极际继纪记价驾坚间艰监拣简见剑荐鉴将浆奖讲酱骄胶脚搅轿阶节洁结届紧仅进经惊竞净径纠旧举据惧剧绝军开凯刊壳颗课恳垦块矿亏困扩阔蜡来赖兰拦栏烂劳乐类泪离礼历厉丽联练炼粮两辆疗辽猎临邻灵龄领刘龙楼录陆虑绿乱伦轮罗萝逻骆码骂买买卖迈麦满么没门们梦弥谜绵庙灭鸣铭谋亩纳难恼脑内拟鸟聂宁钮农浓诺欧盘庞赔喷贫频苹凭评泼颇扑铺朴齐骑气弃牵签钱潜浅枪强墙抢桥乔窃亲轻倾庆穷琼区驱权劝却确让扰热认荣绒软锐润洒萨赛伞丧扫涩杀纱筛晒伤赏烧绍设摄审肾渗声胜圣师诗湿时识实蚀驶势视试饰适释寿兽书输术树竖数帅双谁顺说硕丝饲松讼诉肃虽随岁孙损缩锁态摊贪谈叹汤涛讨腾体条贴铁听厅图涂团脱驮湾弯万网为围违伟伪纬卫温闻稳问卧乌无吴务误雾牺习袭戏细虾峡狭吓鲜闲贤显险现宪献乡详响项萧销晓协胁写谢兴绪续轩悬选学寻讯压亚严岩盐颜厌验扬阳养样瑶药爷业叶页医仪遗艺忆议异译阴银隐应营赢影拥优邮犹游诱于鱼渔与语狱预远愿约跃云运杂灾载暂赞脏则择泽责贼赠扎闸诈斋债战张涨账赵这针诊阵争征证郑织职执纸质滞钟种众昼皱猪诸烛嘱专砖转赚桩装壮状坠准资踪总纵组钻边际应当时过进远运还这么为们个来对开关门问间闻阅队阳阴阵阶际陆陈随隐难双称种积称");
for (const c of "影后斗复松面干里只台借余准范姜板表征制致志周朱注筑著秘朴郁咸淀涂涌游划刮券剩剪副割占卜尸宫岩岳巫差市布平年幸幻庶康庸廉廊弦御德徽")
  SIMPLIFIED_ONLY.delete(c);
const S2T_DIAG = { detected: 0, retries: 0, residual: 0 };
function simplifiedResidual(text) {
  return [...new Set([...String(text || "")].filter((c) => SIMPLIFIED_ONLY.has(c)))].sort();
}
async function finalizeTraditional(text, targetLang, retryFn) {
  if (targetLang !== "zh-TW" || !text) return text;
  let out = toTraditional(text);
  let residual = simplifiedResidual(out);
  if (!residual.length) return out;
  S2T_DIAG.detected += 1;
  if (retryFn) {
    S2T_DIAG.retries += 1;
    try {
      const again = toTraditional(await retryFn() || "");
      if (again && simplifiedResidual(again).length < residual.length) {
        out = again; residual = simplifiedResidual(out);
      }
    } catch (e) { /* 重試失敗保留已轉換版 */ }
  }
  if (residual.length) S2T_DIAG.residual += 1;
  return out;
}
function stripTerminalPeriod(text) {
  const t = String(text || "").replace(/\s+$/, "");
  if (!t) return t;
  if (/[。．]$/.test(t)) return t.slice(0, -1).replace(/\s+$/, "");
  if (t.endsWith(".") && !t.endsWith("...")) {
    if (/\d\.\d$/.test(t) || /(?:^|\s)(?:[A-Za-z]\.){2,}$/.test(t) ||
        /\b[A-Za-z]\.$/.test(t)) return t;
    return t.slice(0, -1).replace(/\s+$/, "");
  }
  return t;
}
// ---------- v0.7.3 斷句（停頓＋句末標點＋最大等待，固定切塊只作上限） ----------
// 參數與 Windows 版一致：停頓約 0.8 秒、最大累積約 7 秒/60 字。
const SEG_PAUSE_MS = 800, SEG_MAX_MS = 7000, SEG_MAX_CHARS = 60, SEG_MIN_CHARS = 4;
const JA_CONT = ["は","が","を","に","へ","と","で","も","や","、","て","し","けど","けれど","から","ので","のに","ながら","たり","ば","たら","ても","でも"];
const JA_FINAL = ["です","ます","でした","ました","ください","でしょう","ですね","ですよ","ますね","ますよ","だよ","だね","かな","かも","じゃない","ではない","ありがとう","すごい","やばい"];
const ZH_CONT = ["因為","但是","所以","而且","然後","如果","雖然","不過","就是","還是","或者","以及","還有","接著","覺得","認為","知道","希望","想要","應該","可以","會","要","想","是","有","在","把","被","和","與","的","地","得"];
const EN_CONT = [" and"," but"," so"," because"," if"," when"," that"," the"," a"," an"," to"," of"," in"," on"," with"," for"," or"," then"," which"," who"];
function segCore(text) { return String(text || "").trim().replace(/[。．.!！?？…、,，;；:：\s]+$/, ""); }
function endsContinuation(text) {
  const t = segCore(text);
  if (!t) return false;
  if (/(嗎|呢|吧|啊|呀|喔|哦)$/.test(t)) return false;
  if (ZH_CONT.some((w) => t.endsWith(w))) return true;
  if (/[\u3040-\u30ff]/.test(t) && JA_CONT.some((w) => t.endsWith(w))) return true;
  const low = " " + t.toLowerCase();
  return EN_CONT.some((w) => low.endsWith(w));
}
function endsComplete(text) {
  const t = String(text || "").trim();
  if (/[。！？!?…]$/.test(t) || t.endsWith("...")) return true;
  if (t.endsWith(".") && stripTerminalPeriod(t) !== t) return true;
  const core = segCore(t);
  if (/(嗎|呢|吧|啊|呀|喔|哦)$/.test(core)) return true;
  if (/[\u3040-\u30ff]/.test(core) && JA_FINAL.some((w) => core.endsWith(w))) return true;
  return false;
}
function joinFragments(a, b) {
  a = stripTerminalPeriod(String(a || "").trim());
  b = String(b || "").trim();
  if (!a) return b;
  if (!b) return a;
  if (/[\u3040-\u30ff\u3400-\u9fff]$/.test(a) ||
      /^[\u3040-\u30ff\u3400-\u9fff，。！？、；：,.!?;:]/.test(b)) return a + b;
  return a + " " + b;
}
function splitSentencePieces(text) {
  const t = String(text || "").trim();
  if (!t) return [];
  const pieces = t.match(/[^。！？!?…]+(?:[。！？!?]|\.\.\.|…)?/g) || [t];
  const out = [];
  for (const pc0 of pieces) {
    const pc = pc0.trim();
    if (!pc) continue;
    const sub = pc.split(/(?<=[a-zA-Z])\.(?=\s+[A-Z])/);
    sub.forEach((sp, i) => { const v = sp.trim(); if (v) out.push(v + (i < sub.length - 1 ? "." : "")); });
  }
  return out.length ? out : [t];
}
class SentenceSegmenter {
  constructor() { this.reset(); }
  reset() { this.buffer = ""; this.bufferStart = null; this.bufferEnd = null;
    this.merged = 0; this.emitted = 0; this.lastReason = ""; this.lastWaitMs = 0;
    this.history = []; }
  get partial() { return stripTerminalPeriod(this.buffer); }
  _emit(reason) {
    const text = this.buffer.trim();
    const start = this.bufferStart == null ? 0 : this.bufferStart;
    const end = this.bufferEnd == null ? start : this.bufferEnd;
    this.lastReason = reason; this.lastWaitMs = Math.max(0, end - start);
    this.emitted += 1; this.buffer = ""; this.bufferStart = null; this.bufferEnd = null;
    return { text, start, end, reason, waitMs: this.lastWaitMs };
  }
  _shouldEmit(pauseAfterMs, final) {
    if (!this.buffer) return "";
    const core = segCore(this.buffer);
    const duration = (this.bufferStart != null && this.bufferEnd != null)
      ? this.bufferEnd - this.bufferStart : 0;
    if (final) return "結束定稿";
    const short = core.length < SEG_MIN_CHARS && !/[！？!?]$/.test(this.buffer.trim());
    if (endsComplete(this.buffer) && !short && !endsContinuation(this.buffer))
      return "句末標點";
    if (duration >= SEG_MAX_MS || core.length >= SEG_MAX_CHARS) return "最大等待上限";
    if (pauseAfterMs != null && pauseAfterMs >= SEG_PAUSE_MS && !short &&
        !endsContinuation(this.buffer)) return "停頓";
    return "";
  }
  feed(text, opts) {
    opts = opts || {};
    const out = [];
    const pieces = splitSentencePieces(text);
    if (!pieces.length && opts.final && this.buffer) { out.push(this._emit("結束定稿")); return out; }
    pieces.forEach((piece, i) => {
      if (this.buffer) this.merged += 1;
      this.buffer = joinFragments(this.buffer, piece);
      if (this.bufferStart == null) this.bufferStart = opts.start != null ? opts.start : Date.now();
      if (opts.end != null) this.bufferEnd = opts.end;
      const isLast = i === pieces.length - 1;
      let reason = this._shouldEmit(isLast ? opts.pauseAfterMs : null,
                                     !!(opts.final && isLast));
      if (!reason && !isLast && endsComplete(piece) && !endsContinuation(this.buffer))
        reason = "句末標點";
      if (reason) out.push(this._emit(reason));
    });
    return out;
  }
  notePause(pauseMs, end) {
    if (end != null && this.buffer) this.bufferEnd = end;
    const reason = this._shouldEmit(pauseMs, false);
    return reason ? [this._emit(reason)] : [];
  }
  diagnostics() {
    const wait = (this.buffer && this.bufferStart != null && this.bufferEnd != null)
      ? Math.max(0, this.bufferEnd - this.bufferStart) : this.lastWaitMs;
    return { segment_reason: this.lastReason, segment_wait_s: Math.round(wait / 100) / 10,
      segment_buffer_chars: this.buffer.length, segments_merged: this.merged,
      segments_emitted: this.emitted, segment_pause_s: SEG_PAUSE_MS / 1000,
      segment_max_s: SEG_MAX_MS / 1000 };
  }
}
const _segmenters = new Map();
function extSegmenter(sessionId) {
  if (!_segmenters.has(sessionId)) {
    if (_segmenters.size > 20) _segmenters.delete(_segmenters.keys().next().value);
    _segmenters.set(sessionId, new SentenceSegmenter());
  }
  return _segmenters.get(sessionId);
}

// ---------- 共用診斷欄位（與 App/本地版同名；content 另計擷取端欄位） ----------
const DIAG = {
  capture_rms: 0, capture_rms_max: 0, captured_seconds: 0, speech_seconds: 0,
  chunks_sent: 0, chunks_dropped: 0, chunks_skipped_silence: 0,
  last_chars: 0, total_chars: 0, last_segments: 0,
  stt_status: "未啟動", translate_status: "未啟動", model_status: "未啟動",
  last_error: "", translate_timeouts: 0, stt_timeouts: 0,
  last_latency_ms: 0, last_latency_s: 0,
  segment_reason: "", segment_wait_s: 0, segments_merged: 0,
  s2t_detected: 0, s2t_retries: 0, s2t_residual: 0
};
function diagSnapshot() {
  return Object.assign({}, DIAG, { s2t_detected: S2T_DIAG.detected,
    s2t_retries: S2T_DIAG.retries, s2t_residual: S2T_DIAG.residual });
}
const TRANSLATE_TIMEOUT_MS = 10000;  // 與 App 一致：逾時跳句
const STT_TIMEOUT_MS = 30000;        // 雲端/本地辨識含傳輸，逾時跳句

async function getSettings() {
  const got = await api.storage.local.get("settings");
  return normalizeSettings(got.settings || {});
}

function backendReadyFor(s, backend) {
  if (backend === "openai") return !!(s.translateEndpoint && s.translateModel);
  if (backend === "local") return !!s.localUrl;
  return false;
}
function backendReady(s) { return backendReadyFor(s, s.backend); }
function backendOrder(s) {
  s = normalizeSettings(s);
  const ready = (b) => backendReadyFor(s, b);
  if (s.fallbackOrder === "none") return ready(s.backend) ? [s.backend] : [];
  if (s.fallbackOrder === "local-first") return ["local", "openai"].filter(ready);
  if (s.fallbackOrder === "cloud-first") return ["openai", "local"].filter(ready);
  const order = [];
  if (ready(s.backend)) order.push(s.backend);
  for (const b of ["local", "openai"]) if (b !== s.backend && ready(b)) order.push(b);
  return order;
}
// 只推薦一條路徑：字幕軌優先（免辨識）→ 已設定本地後端（免雲端費用）→ 雲端。
function recommendPath(s, hasCaptions) {
  s = s || {};
  if (s.indexTranslateEnabled === true)
    return { path: "index-proxy", label: "Bilibili Index-Translate（經 Windows 本地版代理）",
      reason: backendReadyFor(s, "local")
        ? "已啟用 Index 範本（免金鑰、送 Bilibili、無保證；需本地版代理）。"
        : "已啟用範本但未連 Windows 本地版，此範本不可用。" };
  const tplKind = kindOfTranslate(s.translateEndpoint, s.translateModel);
  if (isTextOnlyKind(tplKind) && s.backend === "openai" && backendReadyFor(s, "openai"))
    return { path: tplKind, label: translateEngineLabel(s),
      reason: tplKind.endsWith("-local") ? "本地模型經電腦後端翻譯，文字只送你的電腦。"
        : s.translateKey ? "②文字翻譯直連雲端（非預設、你套用才用），失敗退回原引擎/原文。"
        : "範本已套用但未填金鑰，填金鑰並連線測試後才會送出。" };
  if (hasCaptions) return { path: "captions", label: "字幕軌翻譯", reason: "影片已有字幕軌，只需翻譯、不需辨識，最快也最省。" };
  if (backendReadyFor(s, "local")) return { path: "local", label: "Windows 本地後端", reason: "已設定本地版位址，音訊不送雲端、無雲端費用。" };
  if (backendReadyFor(s, "openai")) return { path: "openai", label: "雲端 OpenAI 相容服務", reason: "已設定雲端端點；會產生費用，音訊／文字會送到該服務。" };
  return { path: "none", label: "尚未設定後端", reason: "有電腦選 Windows 本地版，沒電腦選雲端；插件不能連 Muse。" };
}

async function fetchJson(url, opts, timeoutMs, label) {
  const ctrl = new AbortController();
  const limit = timeoutMs || 30000;
  const t = setTimeout(() => ctrl.abort(), limit);
  try {
    const r = await fetch(url, Object.assign({}, opts, { signal: ctrl.signal }));
    const text = await r.text();
    let data = null;
    try { data = JSON.parse(text); } catch (e) { /* 非 JSON */ }
    if (!r.ok) {
      const err = new Error("HTTP " + r.status + (data && data.error ? "：" + (data.error.message || data.error) : "：" + text.slice(0, 200)));
      if (data && data.timeout) err.timeout = true;
      throw err;
    }
    return data;
  } catch (e) {
    if (e && e.name === "AbortError") {
      const err = new Error((label || "請求") + "逾時（" + Math.round(limit / 1000) + " 秒）已跳過該句，繼續下一塊");
      err.timeout = true;
      throw err;
    }
    throw e;
  } finally { clearTimeout(t); }
}

function parseStreamText(raw) {
  let out = "";
  for (const line of String(raw || "").split(/\r?\n/)) {
    const t = line.trim();
    if (!t.startsWith("data:")) continue;
    const data = t.slice(5).trim();
    if (!data || data === "[DONE]") continue;
    try {
      const j = JSON.parse(data);
      const c = j.choices && j.choices[0];
      out += (c && ((c.delta && c.delta.content) || (c.message && c.message.content) || c.text)) || "";
    } catch (e) { /* 略過非 JSON 行 */ }
  }
  return out;
}
async function fetchChat(s, endpoint, key, body, timeoutMs, label) {
  const headers = { "Content-Type": "application/json" };
  if (key) headers["Authorization"] = "Bearer " + key;
  const url = endpoint.replace(/\/$/, "") + "/chat/completions";
  if (!s.streamEnabled) {
    const d = await fetchJson(url, { method: "POST", headers, body: JSON.stringify(body) }, timeoutMs, label);
    const out = d && d.choices && d.choices[0] && d.choices[0].message && d.choices[0].message.content;
    if (!out) throw new Error((label || "請求") + "端點回傳格式不符");
    return out;
  }
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const r = await fetch(url, { method: "POST", headers, signal: ctrl.signal,
      body: JSON.stringify(Object.assign({}, body, { stream: true })) });
    const text = await r.text();
    if (!r.ok) throw new Error("HTTP " + r.status + "：" + text.slice(0, 200));
    const streamed = parseStreamText(text);
    if (streamed) return streamed;
    try { const d = JSON.parse(text);
      const out = d.choices && d.choices[0] && d.choices[0].message && d.choices[0].message.content;
      if (out) return out;
    } catch (e) { /* 非 JSON */ }
    throw new Error((label || "請求") + "串流回傳格式不符");
  } catch (e) {
    if (e && e.name === "AbortError") {
      const err = new Error((label || "請求") + "逾時（" + Math.round(timeoutMs / 1000) + " 秒）已跳過該句，繼續下一塊");
      err.timeout = true; throw err;
    }
    throw e;
  } finally { clearTimeout(t); }
}
async function listModels(endpoint, key) {
  if (!endpoint) throw new Error("尚未填端點位址");
  if (isIndexEndpoint(endpoint)) throw indexProxyError("Bilibili Index-Translate 模型清單");
  const headers = {};
  if (key) headers["Authorization"] = "Bearer " + key;
  const d = await fetchJson(endpoint.replace(/\/$/, "") + "/models", { headers }, 15000, "模型清單");
  const arr = (d && (d.data || d.models)) || [];
  const ids = arr.map((m) => (typeof m === "string" ? m : (m.id || m.name))).filter(Boolean);
  return [...new Set(ids)].sort();
}

const LANG_NAMES = {
  "zh-TW": "繁體中文（台灣）——使用台灣慣用詞彙與標點，不要使用簡體字或中國大陸用語",
  "zh-CN": "简体中文", "en": "English", "ja": "日本語",
  "ko": "한국어", "es": "español", "fr": "français", "de": "Deutsch",
  "vi": "tiếng Việt", "th": "ภาษาไทย", "id": "Bahasa Indonesia"
};

async function translateOpenAI(s, text, targetLang, opts) {
  opts = opts || {};
  if (isIndexEndpoint(s.translateEndpoint)) throw indexProxyError();
  const tplKind = kindOfTranslate(s.translateEndpoint, s.translateModel);
  if (isTextOnlyKind(tplKind)) {
    const tl2 = targetLang || s.targetLang;
    if (tplKind.endsWith("-cloud") && !s.translateKey)
      throw new Error(translateEngineLabel(s) + "：請在設定填自己的金鑰（遮罩保存、不匯出），已退回原引擎/原文。");
    const callTpl = async () => {
      try {
        const out = await fetchChat(s, s.translateEndpoint, s.translateKey,
          buildTranslateBody(tplKind, s.translateModel, text, tl2,
            opts.glossary != null ? opts.glossary : s.refineGlossary, contextText(opts)),
          Math.max(s.translateTimeoutSec, 15) * 1000, "翻譯");
        return String(out || "").trim();
      } catch (e) { throw friendlyTranslateError(tplKind, e); }
    };
    // 簡轉繁把關保留；殘留重送一次官方格式（不強制句尾句點，顯示層 stripTerminalPeriod 處理）
    return finalizeTraditional(await callTpl(), tl2, callTpl);
  }
  const tl = targetLang || s.targetLang;
  const target = LANG_NAMES[tl] || tl;
  const purpose = opts.purpose || "subtitle";
  const context = Array.isArray(opts.context) ? opts.context.slice(-2) : [];
  const call = async (extraRule) => {
    let system = "你是即時字幕翻譯。把使用者給的直播字幕翻成" + target +
      "，只輸出譯文，不要解釋、不要加引號。";
    if (purpose === "subtitle")
      system += "字幕句尾不要加句號「。」或「.」；問號、驚嘆號、省略號可保留；" +
        "原文未完句不要補成完整句、不要自行補句尾句點；小數點與縮寫照原文保留。";
    if (context.length)
      system += "前面的對話只供理解代名詞與語氣，只翻最後一句，不要輸出前文譯文。";
    if (extraRule) system += extraRule;
    const messages = [{ role: "system", content: system }];
    for (const pair of context) {
      if (pair && pair[0]) messages.push({ role: "user", content: String(pair[0]) });
      if (pair && pair[1]) messages.push({ role: "assistant", content: String(pair[1]) });
    }
    messages.push({ role: "user", content: text });
    const out = await fetchChat(s, s.translateEndpoint, s.translateKey, {
      model: s.translateModel, temperature: s.temperature, messages
    }, s.translateTimeoutSec * 1000, "翻譯");
    return String(out || "").trim();
  };
  const out = await call("");
  return finalizeTraditional(out, tl, () =>
    call("上一版譯文仍含簡體字，請全部改為繁體中文（台灣）台灣用語，不要使用簡體字。"));
}

async function translateLocalFull(s, text, targetLang, sourceLang, opts) {
  // 端點：POST {localUrl}/api/extension/translate {text,target_lang,source_lang}
  // Windows 本地版已實作（--lan 需 X-Lan-Token）；失敗會明講，不假裝成功。
  // Index-Translate 範本經此代理：附 provider/purpose/prompt_hint，本地版以其
  // 已套用的供應商設定呼叫 Bilibili（插件不直連、不送假金鑰）。
  opts = opts || {};
  if (!s.localUrl) throw indexProxyError();
  const headers = { "Content-Type": "application/json" };
  if (s.localToken) headers["X-Lan-Token"] = s.localToken;
  const body = { text, target_lang: targetLang || s.targetLang, source_lang: sourceLang || s.sourceLang };
  if (opts.provider) {
    body.provider = opts.provider;
    body.purpose = opts.purpose || "subtitle";
    body.prompt_hint = indexPrompt(body.purpose, body.target_lang);
    body.model = INDEX_TRANSLATE.model;
  }
  const d = await fetchJson(s.localUrl.replace(/\/$/, "") + "/api/extension/translate", {
    method: "POST", headers, body: JSON.stringify(body)
  }, Math.max(s.translateTimeoutSec, opts.provider ? 15 : 0) * 1000, "翻譯");
  const out = d && (d.translated || d.translation || d.text);
  if (!out) throw new Error("本地版回傳格式不符");
  // 後處理層級：Windows 代理端已做簡轉繁＋殘留重試；這裡再轉一次為冪等，
  // 仍有殘留只計診斷，不經代理盲目重送。
  return { text: await finalizeTraditional(String(out).trim(), targetLang || s.targetLang),
           provider: (d && (d.translate_provider || d.provider)) || "", via: (d && d.via) || "" };
}
async function translateLocal(s, text, targetLang, sourceLang) {
  return (await translateLocalFull(s, text, targetLang, sourceLang)).text;
}
async function translateIndexProxy(s, text, targetLang, sourceLang, purpose) {
  return translateLocalFull(s, text, targetLang, sourceLang,
    { provider: "bilibili-index", purpose: purpose || "subtitle" });
}

async function translate(s, text, opts) {
  opts = opts || {};
  s = normalizeSettings(s);
  // Index-Translate 啟用時先經本地版代理，失敗退回既有後端（直連 Index 端點不算既有後端）
  // v0.7.2 快速軌：精修開啟時先用既有後端即時顯示（不搶 Index 批次額度）；
  // 無既有後端才用 Index 單句當快速軌，狀態列會明示引擎。
  let order;
  if (opts.fastTrack && s.indexTranslateEnabled && s.refineEnabled !== false) {
    const existing = backendOrder(s).filter((b) =>
      !(b === "openai" && isIndexEndpoint(s.translateEndpoint)));
    order = existing.length ? existing.concat(["index-proxy"]) : ["index-proxy"];
  } else {
    order = s.indexTranslateEnabled
      ? ["index-proxy"].concat(backendOrder(s).filter((b) =>
          b !== "local" && !(b === "openai" && isIndexEndpoint(s.translateEndpoint))))
      : backendOrder(s);
  }
  if (!order.length) throw new Error("尚未設定後端，請開啟設定選本地版或雲端。插件不能連 Muse。");
  const t0 = Date.now(); let lastErr = null, firstErr = null;
  const tplKind = kindOfTranslate(s.translateEndpoint, s.translateModel);
  for (let i = 0; i < order.length; i++) {
    const backend = order[i];
    DIAG.translate_status = backend + (i ? "（備援）" : "");
    try {
      let out = null, attemptErr = null;
      for (let attempt = 0; attempt <= s.retryCount; attempt++) {
        try {
          out = backend === "index-proxy"
            ? (await translateIndexProxy(s, text, opts.targetLang, opts.sourceLang, opts.purpose || "subtitle")).text
            : backend === "local"
            ? await translateLocal(s, text, opts.targetLang, opts.sourceLang)
            : await translateOpenAI(s, text, opts.targetLang,
              { purpose: opts.purpose || "subtitle", context: opts.context,
                contextText: opts.contextText, glossary: opts.glossary });
          attemptErr = null; break;
        } catch (e) {
          attemptErr = e;
          if ((e && e.timeout) || attempt >= s.retryCount) break;
          await new Promise((res) => setTimeout(res, 300 * (attempt + 1)));
        }
      }
      if (attemptErr) throw attemptErr;
      DIAG.last_latency_ms = Date.now() - t0;
      DIAG.last_latency_s = Math.round((Date.now() - t0) / 100) / 10;
      const label = backend === "index-proxy" ? "index-proxy（Windows 本地版→Bilibili）"
        : backend === "openai" && isTextOnlyKind(tplKind) ? translateEngineLabel(s) : backend;
      return { text: out, backend: label, engine: label, fallbackUsed: i > 0,
               fallbackNote: i > 0 ? fallbackNoteFor(tplKind, label) +
                 (firstErr ? "（" + String(firstErr.message || firstErr) + "）" : "") : "" };
    } catch (e) {
      lastErr = e; if (!firstErr) firstErr = e;
      if (e && e.timeout) DIAG.translate_timeouts += 1;
      DIAG.last_error = String(e && e.message || e);
      // 逾時跳句不換後端重送，避免字幕更落後；其他失敗才備援
      if (e && e.timeout) break;
    }
  }
  throw lastErr;
}


// ---------- 聊天批次翻譯（v0.4.0） ----------
// 雲端：多則合併成一次請求，要求回 JSON 字串陣列；解析失敗或則數不符就退回逐則，
// 單則失敗只標該則、不卡整批。本地版無批次端點：逐則送 /api/extension/translate，
// 同樣逐則捕捉錯誤。目標語言沿用設定（預設繁體中文，簡轉繁沿用 maybeTraditional）。
function parseBatchJson(out, expected) {
  if (!out) return null;
  let t = String(out).trim().replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/, "");
  const start = t.indexOf("["), end = t.lastIndexOf("]");
  if (start < 0 || end <= start) return null;
  let arr;
  try { arr = JSON.parse(t.slice(start, end + 1)); } catch (e) { return null; }
  if (!Array.isArray(arr) || arr.length !== expected) return null;
  if (!arr.every((x) => typeof x === "string" && x.trim())) return null;
  return arr.map((x) => x.trim());
}
async function translateBatchOpenAI(s, texts, targetLang) {
  if (isIndexEndpoint(s.translateEndpoint)) throw indexProxyError();
  const tl = targetLang || s.targetLang;
  const target = LANG_NAMES[tl] || tl;
  const call = async (extraRule) => {
    const out = await fetchChat(s, s.translateEndpoint, s.translateKey, {
      model: s.translateModel, temperature: s.temperature,
      messages: [
        { role: "system", content: "你是直播聊天室翻譯。把使用者給的 JSON 字串陣列逐則翻成" + target +
          "，只輸出 JSON 字串陣列（則數與順序與輸入相同），不要解釋。⟦數字⟧ 是表情/連結佔位符，原樣保留。" + (extraRule || "") },
        { role: "user", content: JSON.stringify(texts) }
      ]
    }, Math.max(s.translateTimeoutSec, 15) * 1000, "聊天翻譯");
    const arr = parseBatchJson(out, texts.length);
    if (!arr) throw new Error("批次翻譯回傳格式不符（非等長 JSON 陣列）");
    return arr;
  };
  let arr = await call("");
  if (tl === "zh-TW") {
    arr = arr.map((x) => toTraditional(x));
    if (arr.some((x) => simplifiedResidual(x).length)) {
      S2T_DIAG.detected += 1; S2T_DIAG.retries += 1;
      try {
        const again = (await call("上一版仍含簡體字，請全部改為繁體中文（台灣）台灣用語，不要使用簡體字。"))
          .map((x) => toTraditional(x));
        const bad = (a) => a.reduce((n, x) => n + simplifiedResidual(x).length, 0);
        if (bad(again) < bad(arr)) arr = again;
      } catch (e) { /* 保留已轉換版 */ }
      if (arr.some((x) => simplifiedResidual(x).length)) S2T_DIAG.residual += 1;
    }
  }
  return arr;
}
async function translateBatchIndexProxy(s, list, opts) {
  const purpose = opts.purpose || "chat";
  // 編號批次（每批 15 則）經本地版代理一次送；行數/編號不符逐句重試，單則失敗只標該則。
  const results = [];
  for (let i = 0; i < list.length; i += 15) {
    const chunk = list.slice(i, i + 15);
    let arr = null;
    if (chunk.length > 1) {
      const numbered = chunk.map((t, j) => (j + 1) + ". " + t.replace(/\s*\n\s*/g, " ")).join("\n");
      const out = (await translateIndexProxy(s, numbered, opts.targetLang, opts.sourceLang, purpose)).text;
      arr = parseNumberedBatch(out, chunk.length);
    }
    if (arr) { for (const t of arr) results.push({ ok: true, translated: await finalizeTraditional(t, opts.targetLang || s.targetLang) }); continue; }
    for (const text of chunk) {
      try {
        const out = (await translateIndexProxy(s, text, opts.targetLang, opts.sourceLang, purpose)).text;
        results.push({ ok: true, translated: out });
      } catch (e) { results.push({ ok: false, error: String(e && e.message || e) }); }
    }
  }
  return results;
}
async function translateBatch(s, texts, opts) {
  opts = opts || {};
  s = normalizeSettings(s);
  const list = (texts || []).map((t) => String(t || "")).filter((t) => t.trim());
  if (!list.length) return { results: [], backend: "" };
  if (s.indexTranslateEnabled) {
    try {
      const results = await translateBatchIndexProxy(s, list, opts);
      if (results.some((r) => r.ok))
        return { results, backend: "index-proxy（Windows 本地版→Bilibili）", fallbackUsed: false };
      throw new Error((results[0] && results[0].error) || "Index-Translate 代理翻譯全部失敗");
    } catch (e) {
      if (e && e.timeout) { DIAG.translate_timeouts += 1; throw e; }
      DIAG.last_error = String(e && e.message || e);
      // 代理失敗退回既有後端（下方 order 排除直連 Index 與已用過的本地代理）
      const fb = backendOrder(s).filter((b) => b !== "local" &&
        !(b === "openai" && isIndexEndpoint(s.translateEndpoint)));
      if (!fb.length) throw new Error(DIAG.last_error + "；且無既有後端可退回。" + indexProxyError().message);
      const r = await translateBatchExisting(s, list, opts, fb);
      r.fallbackUsed = true;
      return r;
    }
  }
  return translateBatchExisting(s, list, opts, backendOrder(s));
}
async function translateBatchExisting(s, list, opts, order) {
  if (!order.length) throw new Error("尚未設定後端，請開啟設定選本地版或雲端。插件不能連 Muse。");
  let lastErr = null;
  for (let i = 0; i < order.length; i++) {
    const backend = order[i];
    DIAG.translate_status = backend + (i ? "（備援）" : "") + "聊天批次";
    try {
      const tplKind = kindOfTranslate(s.translateEndpoint, s.translateModel);
      if (backend === "openai" && list.length > 1 && !isTextOnlyKind(tplKind)) {
        try {
          const arr = await translateBatchOpenAI(s, list, opts.targetLang);
          return { results: arr.map((t) => ({ ok: true, translated: t })), backend, fallbackUsed: i > 0 };
        } catch (e) {
          if (e && e.timeout) throw e; // 逾時不逐則重送，避免聊天更落後
          lastErr = e; // 格式不符等：退回下方逐則，單則失敗不卡整體
        }
      }
      const results = [];
      for (const text of list) {
        try {
          const out = backend === "local"
            ? await translateLocal(s, text, opts.targetLang, opts.sourceLang)
            : await translateOpenAI(s, text, opts.targetLang,
                { purpose: opts.purpose || "chat", contextText: opts.contextText,
                  glossary: opts.glossary });
          results.push({ ok: true, translated: out });
        } catch (e) {
          results.push({ ok: false, error: String(e && e.message || e) });
          lastErr = e;
        }
      }
      if (results.some((r) => r.ok)) {
        const label = backend === "openai" && isTextOnlyKind(tplKind) ? translateEngineLabel(s) : backend;
        const failed = results.filter((r) => !r.ok).length;
        return { results, backend: label, engine: label, fallbackUsed: i > 0 || failed > 0,
          fallbackNote: failed ? fallbackNoteFor(tplKind, "原文") + "（" + failed + " 則保留原文）"
            : i > 0 ? fallbackNoteFor(tplKind, label) : "" };
      }
      throw lastErr || new Error("聊天翻譯全部失敗");
    } catch (e) {
      lastErr = e;
      if (e && e.timeout) { DIAG.translate_timeouts += 1; break; }
      DIAG.last_error = String(e && e.message || e);
    }
  }
  throw lastErr;
}

// ---------- v0.7.2 雙軌精修（Index 批次，經本地版代理） ----------
// 併發 1 序列化、批次 ≤10 句、最小間隔節流；ID/行數對齊驗證不一致逐句重試，
// 仍失敗保留快速譯文（status 明示）；429/412/逾時/5xx 冷卻降載，不無限重試。
const refineState = { chain: Promise.resolve(), lastAt: 0, cooldownUntil: 0,
  failStreak: 0, sentBatches: 0, sentItems: 0, refinedItems: 0, keptFast: 0 };
async function refineBatchInner(s, items, opts) {
  const st = refineStatus(s);
  if (!st.available)
    return { ok: false, unavailable: true, error: st.reason, results: items.map((it) => ({ id: it.id, ok: false, status: "unavailable", refined: "" })) };
  if (typeof AiltRefine === "undefined")
    return { ok: false, unavailable: true, error: "精修模組未載入，請重新載入插件；目前只顯示快速軌譯文。", results: [] };
  const tplKind = kindOfTranslate(s.translateEndpoint, s.translateModel);
  if (!s.indexTranslateEnabled && isTextOnlyKind(tplKind)) {
    // PLaMo/Hy-MT3 精修：逐句官方格式＋上下文/術語；失敗保留快速譯文。
    const results = [];
    for (let i = 0; i < items.length; i++) {
      const it = items[i];
      const ctx = (opts.context || []).concat(items.slice(Math.max(0, i - 2), i).map((x) => x.orig))
        .filter(Boolean).join("\n");
      try {
        refineState.sentBatches++; refineState.sentItems++;
        const out = await translateOpenAI(s, it.orig, opts.targetLang,
          { purpose: "refine", contextText: ctx, glossary: s.refineGlossary || "" });
        results.push({ id: it.id, ok: true, status: "refined", refined: out });
        refineState.refinedItems++;
      } catch (e) {
        results.push({ id: it.id, ok: false, status: "kept-fast", refined: "",
          error: String(e && e.message || e) });
        refineState.keptFast++;
      }
    }
    return { ok: results.some((r) => r.ok), results,
      backend: translateEngineLabel(s) + " 精修",
      stats: { sentBatches: refineState.sentBatches, sentItems: refineState.sentItems,
               refinedItems: refineState.refinedItems, keptFast: refineState.keptFast,
               failStreak: refineState.failStreak, cooldownUntil: refineState.cooldownUntil } };
  }
  const now = Date.now();
  if (now < refineState.cooldownUntil)
    return { ok: false, degraded: true,
      error: "精修降載中（限流/逾時冷卻至 " + new Date(refineState.cooldownUntil).toLocaleTimeString("zh-TW", { hour12: false }) + "），保留快速譯文，稍後自動恢復。",
      results: items.map((it) => ({ id: it.id, ok: false, status: "degraded", refined: "" })) };
  const wait = Math.max(0, refineState.lastAt + 1200 - now);
  if (wait) await new Promise((res) => setTimeout(res, wait));
  const results = [];
  const batchSize = refineState.failStreak >= 2 ? 5 : 10; // 連續失敗降載縮批
  for (let i = 0; i < items.length; i += batchSize) {
    const chunk = items.slice(i, i + batchSize);
    const payload = AiltRefine.buildRefinePayload(chunk, {
      targetLabel: (opts.targetLang || s.targetLang) === "zh-TW" ? "繁體中文（台灣）" : (LANG_NAMES[opts.targetLang || s.targetLang] || opts.targetLang || s.targetLang),
      context: opts.context || [], glossary: s.refineGlossary || "" });
    let map = null, batchErr = null;
    try {
      refineState.lastAt = Date.now(); refineState.sentBatches++; refineState.sentItems += chunk.length;
      const out = (await translateIndexProxy(s, payload, opts.targetLang, opts.sourceLang, "refine")).text;
      map = AiltRefine.parseRefineOutput(out, chunk.map((c) => c.id));
      if (!map) batchErr = new Error("精修批次 ID/行數對齊不一致");
    } catch (e) { batchErr = e; }
    if (map) {
      refineState.failStreak = 0;
      for (const it of chunk) {
        results.push({ id: it.id, ok: true, status: "refined",
          refined: await finalizeTraditional(map.get(String(it.id)), opts.targetLang || s.targetLang) });
        refineState.refinedItems++;
      }
      continue;
    }
    // 不一致/失敗：逐句重試一次；限流類錯誤直接降載保留快速，不逐句轟炸
    const cool = AiltRefine.refineCooldownMs(batchErr, refineState.failStreak + 1);
    if (cool) {
      refineState.failStreak++;
      refineState.cooldownUntil = Date.now() + cool;
      for (const it of chunk) { results.push({ id: it.id, ok: false, status: "degraded", refined: "", error: String(batchErr.message || batchErr) }); refineState.keptFast++; }
      continue;
    }
    for (const it of chunk) {
      try {
        const single = AiltRefine.buildRefinePayload([it], {
          targetLabel: (opts.targetLang || s.targetLang) === "zh-TW" ? "繁體中文（台灣）" : (LANG_NAMES[opts.targetLang || s.targetLang] || opts.targetLang || s.targetLang),
          context: opts.context || [], glossary: s.refineGlossary || "" });
        const out = (await translateIndexProxy(s, single, opts.targetLang, opts.sourceLang, "refine")).text;
        const m2 = AiltRefine.parseRefineOutput(out, [it.id]);
        if (!m2) throw new Error("逐句精修對齊不一致");
        results.push({ id: it.id, ok: true, status: "refined-retry",
          refined: await finalizeTraditional(m2.get(String(it.id)), opts.targetLang || s.targetLang) });
        refineState.refinedItems++;
      } catch (e) {
        results.push({ id: it.id, ok: false, status: "kept-fast", refined: "", error: String(e && e.message || e) });
        refineState.keptFast++;
      }
    }
  }
  return { ok: results.some((r) => r.ok), results,
    backend: "index-proxy（Windows 本地版→Bilibili Index-Translate 精修）",
    stats: { sentBatches: refineState.sentBatches, sentItems: refineState.sentItems,
             refinedItems: refineState.refinedItems, keptFast: refineState.keptFast,
             failStreak: refineState.failStreak, cooldownUntil: refineState.cooldownUntil } };
}
function refineBatch(s, items, opts) {
  opts = opts || {};
  const list = (items || []).filter((it) => it && it.id != null && String(it.orig || "").trim()).slice(0, 30);
  const run = () => refineBatchInner(normalizeSettings(s), list, opts);
  const p = refineState.chain.then(run, run);
  refineState.chain = p.catch(() => {});
  return p;
}

// ---------- v0.7.2 搜尋結果批次翻譯（去重+快取，失敗保留原文由呼叫端處理） ----------
const searchCache = (typeof AiltRefine !== "undefined") ? AiltRefine.createTextCache({}) : null;
async function translateSearchTexts(s, texts, opts) {
  opts = opts || {};
  const list = (texts || []).map((t) => String(t || ""));
  if (typeof AiltRefine === "undefined") throw new Error("精修模組未載入，請重新載入插件。");
  const { unique, index, saved } = AiltRefine.dedupeTexts(list.map((t) => t.trim()));
  const results = new Array(unique.length);
  const todo = [], todoIdx = [];
  let cacheHits = 0;
  unique.forEach((t, i) => {
    if (!t) { results[i] = { ok: true, translated: "" }; return; }
    const hit = searchCache.get(AiltRefine.cacheKey(opts.targetLang || s.targetLang, "search", t));
    if (hit != null) { results[i] = { ok: true, translated: hit, cached: true }; cacheHits++; }
    else { todo.push(t); todoIdx.push(i); }
  });
  let backend = "";
  if (todo.length) {
    const r = await translateBatch(s, todo, { targetLang: opts.targetLang, sourceLang: opts.sourceLang, purpose: "search" });
    backend = r.backend || "";
    r.results.forEach((res, j) => {
      results[todoIdx[j]] = res;
      if (res.ok) searchCache.set(AiltRefine.cacheKey(opts.targetLang || s.targetLang, "search", todo[j]), res.translated);
    });
  }
  return { results: index.map((i) => results[i]), backend,
    stats: { total: list.length, unique: unique.length, dedupSaved: saved,
             cacheHits, sent: todo.length, cacheSize: searchCache.size() } };
}

// ---------- v0.7.2 發言草稿（中文→直播語言，語氣三選；只產生預覽，不送出） ----------
async function composeDraft(s, text, opts) {
  opts = opts || {};
  s = normalizeSettings(s);
  const tone = ["polite", "casual", "fan"].includes(opts.tone) ? opts.tone : s.composeTone;
  const targetLang = opts.targetLang || s.chatSendLang || "ja";
  if (typeof AiltRefine === "undefined") throw new Error("精修模組未載入，請重新載入插件。");
  const tplKind = kindOfTranslate(s.translateEndpoint, s.translateModel);
  if (!s.indexTranslateEnabled && isTextOnlyKind(tplKind)) {
    // 純文字翻譯模型只翻原文，語氣放 context/背景，不把指令當原文翻。
    const toneLabel = { polite: "禮貌", casual: "口語", fan: "粉絲" }[tone] || tone;
    const r = await translate(s, text, { targetLang, sourceLang: "zh-TW",
      purpose: "compose-" + tone, contextText: "直播發言，語氣：" + toneLabel });
    return { text: r.text.trim(), backend: r.backend, tone, targetLang };
  }
  const payload = AiltRefine.buildComposePayload(text, tone,
    targetLang === "zh-CN" ? "簡體中文" : (LANG_NAMES[targetLang] || targetLang));
  const r = await translate(s, payload, { targetLang, sourceLang: "zh-TW", purpose: "compose-" + tone });
  return { text: r.text.trim(), backend: r.backend, tone, targetLang };
}

function base64ToBlob(b64, mime) {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Blob([bytes], { type: mime || "audio/webm" });
}

async function transcribeOpenAI(s, b64, mime, sourceLang) {
  if (!s.sttEndpoint || !s.sttModel) throw new Error("尚未設定 STT 端點/模型");
  const form = new FormData();
  form.append("file", base64ToBlob(b64, mime), "chunk.webm");
  form.append("model", s.sttModel);
  const src = sourceLang || s.sourceLang;
  if (src && src !== "auto") form.append("language", src.split("-")[0]);
  const headers = {};
  if (s.sttKey) headers["Authorization"] = "Bearer " + s.sttKey;
  const d = await fetchJson(s.sttEndpoint.replace(/\/$/, "") + "/audio/transcriptions", {
    method: "POST", headers, body: form
  }, s.sttTimeoutSec * 1000, "辨識");
  return (d && d.text || "").trim();
}

async function transcribeLocal(s, b64, mime, sourceLang, targetLang, segment) {
  // 端點：POST {localUrl}/api/extension/transcribe {audio_base64,mime,target_lang}
  // Windows 本地版已實作（--lan 需 X-Lan-Token）；失敗明講。
  const headers = { "Content-Type": "application/json" };
  if (s.localToken) headers["X-Lan-Token"] = s.localToken;
  const d = await fetchJson(s.localUrl.replace(/\/$/, "") + "/api/extension/transcribe", {
    method: "POST", headers,
    body: JSON.stringify({ audio_base64: b64, mime, target_lang: targetLang || s.targetLang, source_lang: sourceLang || s.sourceLang,
      segment: segment || undefined })
  }, s.sttTimeoutSec * 1000, "辨識");
  return { text: (d && d.text || "").trim(),
           partial: !!(d && d.partial),
           segment: (d && d.segment) || null,
           segment_reason: (d && d.segment_reason) || "",
           translated: await finalizeTraditional((d && (d.translated || d.translation) || "").trim(), targetLang || s.targetLang) };
}

async function testTemplateChecks(s, kind) {
  // 分項：端點/金鑰/模型/實際翻譯一句日文→繁中（雲端會產生少量費用）。
  const checks = [];
  const who = kind.startsWith("plamo") ? "PLaMo" : "Hy-MT3";
  const local = kind.endsWith("-local");
  checks.push({ name: who + "端點", ok: !!s.translateEndpoint,
    detail: s.translateEndpoint + (local ? "（電腦本地後端，區網）" : "（插件背景直連）") });
  checks.push({ name: who + "金鑰", ok: local || !!s.translateKey,
    detail: local ? "本地端點免金鑰（不送雲端金鑰）"
      : s.translateKey ? "金鑰已填（遮罩保存、不匯出）" : "未填金鑰：填自己的金鑰後再測，不會送出" });
  const allowed = kind === "plamo-cloud" ? ["plamo-3.0-translate", "plamo-3.0-translate-trial"]
    : kind === "hymt-cloud" ? ["hy-mt3-pro", "hy-mt3-plus", "hy-mt3-lite"] : null;
  checks.push({ name: who + "模型",
    ok: allowed ? allowed.includes(s.translateModel) : !!s.translateModel,
    detail: s.translateModel + (allowed && !allowed.includes(s.translateModel)
      ? "（不在範本模型清單：" + allowed.join("／") + "）" : "（範本模型）") });
  if (!local && !s.translateKey) {
    checks.push({ name: who + "實翻", ok: false, detail: "未填金鑰，未實際翻譯（不假裝已通）" });
    return checks;
  }
  try {
    const out = await translateOpenAI(s, "こんにちは、今日の配信も楽しみです。", "zh-TW",
      { purpose: "subtitle" });
    checks.push({ name: who + "實翻", ok: !!out,
      detail: "實翻成功：「" + out + "」" + (local ? "（文字只送你的電腦）" : "（文字已送雲端，少量費用）") });
  } catch (e) {
    checks.push({ name: who + "實翻", ok: false,
      detail: "實翻失敗：" + String(e && e.message || e) });
  }
  return checks;
}
async function testCloudChecks(s) {
  const checks = [];
  const groups = [
    { name: "翻譯", endpoint: s.translateEndpoint, key: s.translateKey, model: s.translateModel },
    { name: "辨識", endpoint: s.sttEndpoint, key: s.sttKey, model: s.sttModel },
    { name: "視覺OCR", endpoint: s.visionEndpoint || s.translateEndpoint,
      key: s.visionKey || s.translateKey, model: s.visionModel || s.translateModel }
  ];
  const cache = {};
  const tplKind = kindOfTranslate(s.translateEndpoint, s.translateModel);
  for (const g of groups) {
    if (g.name === "翻譯" && isTextOnlyKind(tplKind)) {
      checks.push(...await testTemplateChecks(s, tplKind)); continue;
    }
    if (g.name === "視覺OCR" && !s.visionEndpoint && !s.visionModel && isTextOnlyKind(tplKind)) {
      checks.push({ name: "視覺OCR位址", ok: false,
        detail: TEXT_ONLY_NOTE + "目前未另設視覺端點，圖文不可用（不把圖片送翻譯模型）。" });
      continue;
    }
    if (!g.endpoint) { checks.push({ name: g.name + "位址", ok: false, detail: "未填端點" }); continue; }
    if (isIndexEndpoint(g.endpoint)) {
      checks.push({ name: g.name + "位址", ok: !!s.indexTranslateEnabled,
        detail: "Bilibili Index-Translate 免金鑰公開端點；插件不直連（WAF 412），經 Windows 本地版代理" +
          (s.indexTranslateEnabled ? "（已啟用，見下方代理實測）" : "（範本未啟用，按範本並啟用後才會使用）") });
      checks.push({ name: g.name + "金鑰", ok: true, detail: "免金鑰，不需也不應填假金鑰" });
      checks.push({ name: g.name + "模型", ok: g.model === INDEX_TRANSLATE.model,
        detail: g.model === INDEX_TRANSLATE.model ? g.model + "（範本模型）" : "模型應為 " + INDEX_TRANSLATE.model });
      continue;
    }
    const ck = g.endpoint + "|" + (g.key ? "key" : "nokey");
    if (!(ck in cache)) {
      try { cache[ck] = { ids: await listModels(g.endpoint, g.key) }; }
      catch (e) { cache[ck] = { error: String(e && e.message || e) }; }
    }
    const r = cache[ck];
    if (r.error) {
      const auth = /HTTP 40[13]/.test(r.error);
      checks.push({ name: g.name + "位址", ok: auth, detail: auth ? "位址可連通" : "連不上或路徑不符：" + r.error });
      checks.push({ name: g.name + "金鑰", ok: false, detail: auth ? "金鑰被拒（401/403），請確認金鑰與供應商" : "無法驗證（位址先失敗）" });
      checks.push({ name: g.name + "模型", ok: false, detail: "無法驗證（清單取得失敗），可手填模型名稱" });
    } else {
      checks.push({ name: g.name + "位址", ok: true, detail: g.endpoint + " /models 可連通（" + r.ids.length + " 個模型）" });
      checks.push({ name: g.name + "金鑰", ok: true, detail: g.key ? "金鑰已接受" : "未填金鑰且服務未拒絕（本機服務常見）" });
      if (!g.model) checks.push({ name: g.name + "模型", ok: false, detail: "未填模型，可用「取得模型清單」選或手填" });
      else if (r.ids.includes(g.model)) checks.push({ name: g.name + "模型", ok: true, detail: g.model + " 在清單中" });
      else checks.push({ name: g.name + "模型", ok: false, detail: g.model + " 不在清單中（可能不存在或為別名），請核對或手填正確名稱" });
    }
  }
  return checks;
}
async function testLocalChecks(s) {
  const checks = [];
  const headers = {};
  if (s.localToken) headers["X-Lan-Token"] = s.localToken;
  try {
    const d = await fetchJson(s.localUrl.replace(/\/$/, "") + "/api/status", { headers }, 10000, "本地連線");
    checks.push({ name: "本地位址", ok: true, detail: s.localUrl + " /api/status 回應正常" });
    checks.push({ name: "區網token", ok: true, detail: s.localToken ? "token 已接受" : "未填 token 且服務未拒絕（本機模式常見）" });
    checks.push({ name: "本地模型", ok: !!(d && d.config),
      detail: d && d.config ? "STT：" + (d.config.stt_provider || "?") + "／翻譯：" + (d.config.translate_provider || "?")
                             : "狀態回應未含模型設定，請確認本地版已啟動完成" });
  } catch (e) {
    const msg = String(e && e.message || e);
    const auth = /HTTP 40[13]/.test(msg);
    checks.push({ name: "本地位址", ok: auth, detail: auth ? "位址可連通" : "連不上：" + msg + "（確認本地版已啟動、同一區網、IP/埠正確）" });
    checks.push({ name: "區網token", ok: false, detail: auth ? "token 被拒，請核對本地版區網 token" : "無法驗證（位址先失敗）" });
    checks.push({ name: "本地模型", ok: false, detail: "無法驗證" });
  }
  return checks;
}
async function testIndexChecks(s) {
  // 一鍵驗證經代理實翻一句；圖文只查狀態（不送圖片），明示用途與限制。
  const checks = [];
  if (!s.localUrl) {
    checks.push({ name: "Index代理", ok: false, detail: indexProxyError().message });
    return checks;
  }
  const headers = {};
  if (s.localToken) headers["X-Lan-Token"] = s.localToken;
  let cfg = null;
  try {
    const d = await fetchJson(s.localUrl.replace(/\/$/, "") + "/api/status", { headers }, 10000, "本地連線");
    cfg = (d && d.config) || {};
    const isIdx = cfg.cloud_provider === "bilibili-index" || isIndexEndpoint(cfg.cloud_endpoint);
    checks.push({ name: "Index代理位址", ok: true, detail: s.localUrl + " /api/status 回應正常（Windows 本地版已開啟）" });
    checks.push({ name: "Index本地版範本", ok: isIdx,
      detail: isIdx ? "本地版已套用 Bilibili Index-Translate 範本（免金鑰）"
        : "本地版目前供應商為 " + (cfg.cloud_provider || cfg.translate_provider || "未設定") +
          "，尚未套用 Index 範本：代理翻譯會用本地版現有供應商，請在本地版設定套用同一範本後再測" });
  } catch (e) {
    checks.push({ name: "Index代理位址", ok: false,
      detail: "連不上 Windows 本地版：" + String(e && e.message || e) + "。" + indexProxyError().message });
    checks.push({ name: "Index實翻", ok: false, detail: "代理未連通，無法實測；未連本地版時此範本不可用" });
    return checks;
  }
  try {
    const r = await translateIndexProxy(s, "こんにちは、今日の配信も楽しみです。", "zh-TW", "ja", "subtitle");
    checks.push({ name: "Index實翻", ok: !!r.text,
      detail: "經代理實翻成功：「" + r.text + "」（文字已送 Bilibili；免費公開服務無額度/可用性保證）" });
  } catch (e) {
    checks.push({ name: "Index實翻", ok: false,
      detail: "經代理實翻失敗：" + String(e && e.message || e) + "；失敗時會退回既有後端" });
  }
  checks.push({ name: "Index圖文狀態", ok: !!s.indexVisionEnabled,
    detail: s.indexVisionEnabled
      ? "OCR/圖文視覺已同步套用 " + INDEX_TRANSLATE.model + "，經本地版 /api/ocr 代理（圖片會送 Bilibili）；本次只查狀態、未送圖片，本地版視覺模型：" +
        ((cfg && (cfg.cloud_vision_model || cfg.cloud_translate_model)) || "未設定（請在本地版確認）")
      : "OCR/圖文視覺未同步套用（可在設定勾選同步，圖片會送 Bilibili）" });
  return checks;
}
async function testConnection(s, only) {
  s = normalizeSettings(s);
  const t0 = Date.now();
  let checks = [];
  if ((!only || only === "local") && backendReadyFor(s, "local")) checks = checks.concat(await testLocalChecks(s));
  if ((!only || only === "openai") && backendReadyFor(s, "openai")) checks = checks.concat(await testCloudChecks(s));
  if (!only && s.indexTranslateEnabled) checks = checks.concat(await testIndexChecks(s));
  if (!checks.length) throw new Error("尚未設定任何後端：請先填本地版位址或雲端端點/模型");
  const addrOk = checks.filter((c) => /(位址|端點)$/.test(c.name)).some((c) => c.ok);
  const tplKind = kindOfTranslate(s.translateEndpoint, s.translateModel);
  const detail = checks.map((c) => (c.ok ? "✓ " : "✗ ") + c.name + "：" + c.detail).join("\n")
    + (isTextOnlyKind(tplKind)
      ? "\n（PLaMo/Hy-MT3 分項含實翻一句日文→繁中；其餘雲端只查 /models 清單。）"
      : "\n（雲端只查 /models 清單、不實際翻譯，避免測試產生費用；模型不在清單可能是別名。）")
    + "\n實際②翻譯引擎：" + translateEngineLabel(s);
  return { ok: addrOk, ms: Date.now() - t0, checks, detail, status: backendStatus(s) };
}
async function testOllama(url) {
  const base = (url || "http://localhost:11434").replace(/\/v1\/?$/, "").replace(/\/$/, "");
  const d = await fetchJson(base + "/api/tags", {}, 8000, "Ollama 連線");
  const names = ((d && d.models) || []).map((m) => m.name).filter(Boolean);
  return { ok: true, models: names, detail: "Ollama 可連通，已安裝模型 " + names.length + " 個" + (names.length ? "：" + names.join("、") : "（請先 ollama pull 模型）") };
}

async function ocrViaLocalProxy(s, dataUrl, targetLang, sourceLang) {
  // 圖文經 Windows 本地版 POST /api/ocr 代理（插件 Origin CORS 已開放、區網需 token）；
  // 本地版以其視覺設定呼叫 Index-Translate，圖片會送 Bilibili。回傳原文+譯文。
  if (!s.localUrl) throw indexProxyError("Bilibili Index-Translate 圖文");
  const m = String(dataUrl || "").match(/^data:([^;,]+);base64,(.+)$/);
  if (!m) throw new Error("圖片格式不符：需要 PNG/JPEG/WebP 的 data URL");
  const headers = { "Content-Type": "application/json" };
  if (s.localToken) headers["X-Lan-Token"] = s.localToken;
  const d = await fetchJson(s.localUrl.replace(/\/$/, "") + "/api/ocr", {
    method: "POST", headers,
    body: JSON.stringify({ image_base64: m[2], mime: m[1], mode: "cloud", translate: true,
      target_lang: targetLang || s.targetLang, source_lang: sourceLang || s.sourceLang,
      provider: "bilibili-index", purpose: "vision",
      prompt_hint: indexPrompt("vision", targetLang || s.targetLang), model: INDEX_TRANSLATE.model })
  }, 60000, "圖片辨識");
  if (!d || d.ok === false) throw new Error((d && d.error) || "本地版圖片代理回傳格式不符");
  return { text: (d.text || "").trim(),
           translated: await finalizeTraditional((d.translated || "").trim(), targetLang || s.targetLang),
           route: d.route || "", warning: d.warning || "" };
}
async function ocrImage(s, dataUrl) {
  // 插件不內建 OCR 模型。視覺端點/模型/金鑰可分開設定，留空沿用翻譯設定。
  const endpoint = s.visionEndpoint || s.translateEndpoint;
  if (isIndexEndpoint(endpoint)) throw indexProxyError("Bilibili Index-Translate 圖文");
  if (!s.visionEndpoint && !s.visionModel &&
      isTextOnlyKind(kindOfTranslate(s.translateEndpoint, s.translateModel)))
    throw new Error(TEXT_ONLY_NOTE);
  const model = s.visionModel || s.translateModel;
  const key = s.visionKey || s.translateKey;
  if (!endpoint || !model) {
    throw new Error("圖片需雲端視覺模型，請在設定填端點／模型／金鑰。");
  }
  const out = await fetchChat(s, endpoint, key, { model, temperature: 0, messages: [
    { role: "user", content: [
      { type: "text", text: "辨識圖片中的所有文字，只輸出原文，不要翻譯、不要解釋。" },
      { type: "image_url", image_url: { url: dataUrl } } ] } ] }, 60000, "圖片辨識");
  return out.trim();
}


// ---------- v0.6.0 Twitch 搜尋＋官方登入（同步 Android v1.6.15 語意） ----------
// 搜尋三路，來源永遠明講、不假裝：
// 1) 頁面 DOM（主路徑，既有）：開平台搜尋頁後讀本頁結果（chat.js）。
// 2) 免金鑰公開目錄備援：精確頻道 user(login)／精確分類 game(name)／
//    熱門與中・日・英・韓目錄首頁關鍵字過濾。非全站搜尋，只涵蓋目錄首頁。
//    免金鑰 searchFor 已被 Twitch integrity check 擋下（實測），不偽造
//    integrity、不冒充登入、不繞過；目錄查詢只用公開網頁 Client ID 讀公開資料。
// 3) 官方登入 Helix 完整搜尋：使用者自建 Client ID＋device code 登入
//    （scope 只 user:write:chat，與 Android 共用語意；不需 Client Secret、
//    不內建共用 Client ID），token 只存本機插件儲存、遮罩顯示、不匯出，
//    登出撤銷並清除。Helix search/channels 支援 live_only 與分頁 cursor。
const TWITCH_PUBLIC_CLIENT_ID = "kimne78kx3ncx6brgo4mv6wki5h1ko"; // twitch.tv 公開網頁用戶端 ID，只讀公開目錄
const TWITCH_SCOPE = "user:write:chat";
const TWITCH_GQL_URL = "https://gql.twitch.tv/gql";
const TWITCH_HELIX_URL = "https://api.twitch.tv/helix";
const TWITCH_ID_URL = "https://id.twitch.tv/oauth2";
const TWITCH_DIRECTORY_LANGS = ["ZH", "JA", "EN", "KO"];
const TWITCH_LOGIN_STEPS = [
  "1. 開 dev.twitch.tv/console/apps，用你的 Twitch 帳號登入，按「註冊您的應用程式」。",
  "2. 名稱自取（例如愛翻譯搜尋）；OAuth 重新導向 URL 表單必填時填 http://localhost（device code 登入實際不用它）；類別選 Application Integration。",
  "3. 建立後複製 Client ID。不要複製／填入 Client Secret，插件不需要、也不會要你填。",
  "4. 把 Client ID 貼到插件設定頁「Twitch 官方登入搜尋」，按「官方登入（device code）」，再開 twitch.tv/activate 輸入畫面代碼授權（權限只 user:write:chat）。",
  "5. 授權完成回插件搜尋 Twitch，即走官方 Helix 完整搜尋（只看直播＋下一頁）。未登入仍可用免金鑰公開目錄備援與平台搜尋頁 DOM。"
];
function maskSecret(secret) {
  const s = String(secret || "");
  if (!s) return "（未設定）";
  if (s.length <= 6) return "••••••";
  return s.slice(0, 3) + "••••" + s.slice(-2);
}
function twitchResult(login, channel, title, live, viewers, game, tag) {
  const meta = [live ? "🔴直播中" : "未開播"];
  if (live && viewers >= 0) meta.push(viewers + " 人正在收看");
  if (game) meta.push(game);
  if (tag) meta.push(tag);
  return { login, channel: channel || login, title: title || channel || login,
           live: !!live, viewers: (typeof viewers === "number" ? viewers : -1),
           game: game || "", meta: meta.join("・"),
           url: "https://www.twitch.tv/" + login };
}
function twitchGqlBlocked(resp) {
  const errors = resp && resp.errors;
  if (!Array.isArray(errors)) return false;
  return errors.some((e) => /integrity/i.test((e && e.message) || "") ||
    /integrity/i.test(((e && e.extensions) || {}).code || ""));
}
// 公開目錄 streams／分類 streams 解析；filterKw 非空只留含關鍵字者（目錄過濾，非全站）。
function parseTwitchDirectory(resp, filterKw, tag) {
  const data = resp && resp.data;
  let holder = data && data.streams;
  if (!holder && data && data.game) holder = data.game.streams;
  const edges = holder && holder.edges;
  if (!Array.isArray(edges)) return [];
  const kw = String(filterKw || "").trim().toLowerCase();
  const seen = new Set(); const out = [];
  for (const edge of edges) {
    const node = edge && edge.node;
    const bc = node && node.broadcaster;
    const login = bc && bc.login;
    if (!login || seen.has(login)) continue;
    const channel = bc.displayName || login;
    const title = node.title || "";
    const game = (node.game && node.game.displayName) || "";
    if (kw && !(title + " " + channel + " " + login + " " + game).toLowerCase().includes(kw)) continue;
    seen.add(login);
    out.push(twitchResult(login, channel, title, true,
      typeof node.viewersCount === "number" ? node.viewersCount : -1, game, tag || "目錄"));
  }
  return out;
}
function parseTwitchUser(resp, liveOnly) {
  const user = resp && resp.data && resp.data.user;
  if (!user || !user.login) return [];
  const stream = user.stream || null;
  if (liveOnly && !stream) return [];
  return [twitchResult(user.login, user.displayName || user.login,
    stream ? stream.title : "", !!stream,
    stream && typeof stream.viewersCount === "number" ? stream.viewersCount : -1,
    stream && stream.game ? stream.game.displayName : "", "精確頻道")];
}
function parseTwitchHelix(resp, liveOnly) {
  const out = [];
  const data = resp && resp.data;
  if (Array.isArray(data)) {
    for (const item of data) {
      if (!item || !item.broadcaster_login) continue;
      const live = !!item.is_live;
      if (liveOnly && !live) continue;
      out.push(twitchResult(item.broadcaster_login, item.display_name || item.broadcaster_login,
        item.title || "", live, -1, item.game_name || "", "Helix"));
    }
  }
  const cursor = resp && resp.pagination && resp.pagination.cursor;
  return { results: out, nextCursor: cursor || "" };
}
// 合併多組結果：依組別優先序去重（精確頻道→精確分類→目錄），組內照原序。
function mergeTwitchResults(groups, cap) {
  const seen = new Set(); const out = [];
  for (const group of groups || []) {
    for (const r of group || []) {
      if (!r || !r.login || seen.has(r.login)) continue;
      seen.add(r.login); out.push(r);
      if (out.length >= (cap || 30)) return out;
    }
  }
  return out;
}
function twitchDeviceBody(clientId) {
  return "client_id=" + encodeURIComponent(clientId) + "&scopes=" + encodeURIComponent(TWITCH_SCOPE);
}
function twitchDeviceTokenBody(clientId, deviceCode) {
  return "client_id=" + encodeURIComponent(clientId) +
    "&device_code=" + encodeURIComponent(deviceCode) +
    "&grant_type=" + encodeURIComponent("urn:ietf:params:oauth:grant-type:device_code");
}
function twitchRefreshBody(clientId, refreshToken) {
  return "client_id=" + encodeURIComponent(clientId) +
    "&refresh_token=" + encodeURIComponent(refreshToken) +
    "&grant_type=refresh_token";
}
function classifyTwitchError(httpCode, body) {
  const b = String(body || "");
  const low = b.toLowerCase();
  if (low.includes("authorization_pending")) return "尚未授權：請在 twitch.tv/activate 輸入代碼完成授權，插件會自動繼續。";
  if (low.includes("slow_down")) return "Twitch 要求放慢輪詢，插件已自動拉長間隔。";
  if (low.includes("expired_token") || low.includes("device code") && low.includes("expired"))
    return "登入代碼已過期。下一步：重新按「官方登入」取得新代碼。";
  if (low.includes("access_denied") || low.includes("authorization_denied"))
    return "授權被拒絕或取消。下一步：重新按「官方登入」並在 activate 頁按授權。";
  if (low.includes("invalid client") || low.includes("invalid_client"))
    return "Client ID 無效（HTTP " + httpCode + "）。下一步：到 dev.twitch.tv/console/apps 確認複製的是 Client ID（不是 Client Secret），重新貼上。";
  if (httpCode === 401 || low.includes("invalid token") || low.includes("invalid_grant"))
    return "Twitch 登入已失效（HTTP " + httpCode + "）。下一步：到設定頁重新官方登入；或先用免金鑰公開目錄備援搜尋。";
  if (httpCode === 429 || low.includes("rate limit"))
    return "Twitch 速率限制（HTTP 429）。下一步：稍等一分鐘再搜尋。";
  if (httpCode >= 500) return "Twitch 伺服器錯誤（HTTP " + httpCode + "）。下一步：稍後再試，或開平台搜尋頁用 DOM 結果。";
  return "Twitch 請求失敗（HTTP " + httpCode + "）" + (b ? "：" + b.slice(0, 160) : "") +
    "。下一步：確認網路與 Client ID 後再試，或用免金鑰目錄備援。";
}
// 未設定／未登入時的搜尋入口引導（搜尋入口直接給，不讓使用者猜）。
function twitchSearchGuidance(status) {
  const st = status || {};
  if (st.loggedIn) return "已官方登入" + (st.login ? "（" + st.login + "）" : "") +
    "：搜尋走官方 Helix 完整搜尋。登出在設定頁，登出會撤銷並清除 token。";
  if (st.hasClientId) return "已填 Client ID 但尚未登入：目前搜尋走免金鑰公開目錄備援（非全站）。" +
    "到設定頁按「官方登入（device code）」授權後，即可走 Helix 完整搜尋。";
  return "尚未設定官方登入：目前搜尋走免金鑰公開目錄備援（精確頻道／分類＋目錄過濾，非全站搜尋），" +
    "也可開平台搜尋頁讀 DOM 結果。想要完整搜尋，照設定頁 5 步自建 Client ID 並官方登入。";
}

async function fetchRawJson(url, opts, timeoutMs, label) {
  const ctrl = new AbortController();
  const limit = timeoutMs || 15000;
  const t = setTimeout(() => ctrl.abort(), limit);
  try {
    const r = await fetch(url, Object.assign({}, opts, { signal: ctrl.signal }));
    const text = await r.text();
    let data = null;
    try { data = JSON.parse(text); } catch (e) { /* 非 JSON */ }
    return { status: r.status, ok: r.ok, data, text };
  } catch (e) {
    if (e && e.name === "AbortError") {
      const err = new Error((label || "Twitch 請求") + "逾時（" + Math.round(limit / 1000) + " 秒）。下一步：確認網路後再試。");
      err.timeout = true; throw err;
    }
    throw new Error((label || "Twitch 請求") + "連不上：" + String(e && e.message || e) +
      "。下一步：確認網路與插件網站存取權限（Twitch：gql/api/id.twitch.tv；Bilibili：api.bilibili.com）。");
  } finally { clearTimeout(t); }
}
async function twitchGql(query, variables) {
  const r = await fetchRawJson(TWITCH_GQL_URL, {
    method: "POST",
    headers: { "Client-ID": TWITCH_PUBLIC_CLIENT_ID, "Content-Type": "application/json" },
    body: JSON.stringify({ query, variables: variables || {} })
  }, 15000, "Twitch 公開目錄");
  if (!r.ok) throw new Error(classifyTwitchError(r.status, r.text));
  if (twitchGqlBlocked(r.data))
    throw new Error("Twitch 公開目錄查詢被 integrity check 擋下，插件不會偽造或繞過。下一步：改用官方登入 Helix 搜尋，或開平台搜尋頁讀 DOM 結果。");
  if (r.data && Array.isArray(r.data.errors) && r.data.errors.length && !r.data.data)
    throw new Error("Twitch 公開目錄查詢失敗：" + String(r.data.errors[0].message || "").slice(0, 160) +
      "。下一步：改用官方登入 Helix 搜尋，或開平台搜尋頁讀 DOM 結果。");
  return r.data;
}
const TW_STREAM_FIELDS = "title viewersCount broadcaster{login displayName} game{displayName}";
async function twitchDirectorySearch(query, liveOnly) {
  const q = String(query || "").trim();
  if (!q) throw new Error("請先輸入關鍵字。");
  const jobs = [];
  const labels = [];
  if (/^[A-Za-z0-9_]{3,25}$/.test(q)) {
    labels.push("精確頻道");
    jobs.push(twitchGql("query($login:String!){user(login:$login){login displayName stream{title viewersCount game{displayName}}}}",
      { login: q.toLowerCase() }).then((d) => parseTwitchUser(d, liveOnly)));
  }
  labels.push("精確分類");
  jobs.push(twitchGql("query($name:String!){game(name:$name){displayName streams(first:20){edges{node{" + TW_STREAM_FIELDS + "}}}}}",
    { name: q }).then((d) => parseTwitchDirectory(d, "", "精確分類")
      .sort((a, b) => b.viewers - a.viewers)));
  labels.push("熱門目錄");
  jobs.push(twitchGql("{streams(first:30){edges{node{" + TW_STREAM_FIELDS + "}}}}")
    .then((d) => parseTwitchDirectory(d, q, "熱門目錄")));
  for (const lang of TWITCH_DIRECTORY_LANGS) {
    labels.push(lang + " 目錄");
    jobs.push(twitchGql("query($lang:[Language!]){streams(first:30,options:{broadcasterLanguages:$lang}){edges{node{" + TW_STREAM_FIELDS + "}}}}",
      { lang: [lang] }).then((d) => parseTwitchDirectory(d, q, lang + " 目錄")));
  }
  const settled = await Promise.allSettled(jobs);
  const groups = []; const warnings = [];
  settled.forEach((r, i) => {
    if (r.status === "fulfilled") groups.push(r.value);
    else warnings.push(labels[i] + "：" + String(r.reason && r.reason.message || r.reason));
  });
  if (!groups.length)
    throw new Error("免金鑰公開目錄備援全部失敗。" + warnings.join("；") +
      " 下一步：官方登入走 Helix 完整搜尋，或開平台搜尋頁讀 DOM 結果。");
  // 目錄組（熱門＋各語言）合併後依收看人數排序；精確頻道／分類維持優先。
  const exactCount = /^[A-Za-z0-9_]{3,25}$/.test(q) ? 2 : 1;
  const exact = groups.slice(0, exactCount);
  const directory = mergeTwitchResults(groups.slice(exactCount), 60)
    .sort((a, b) => b.viewers - a.viewers);
  const results = mergeTwitchResults([...exact, directory], 30);
  return { source: "directory",
    sourceLabel: "免金鑰公開目錄備援（非全站搜尋）",
    note: "來源：精確頻道／精確分類＋熱門與中・日・英・韓目錄首頁關鍵字過濾，只涵蓋目錄首頁、不是全站搜尋；" +
      "找不到不代表沒開播。完整搜尋請官方登入走 Helix，或開平台搜尋頁讀 DOM 結果。" +
      (warnings.length ? "（部分目錄查詢失敗：" + warnings.join("；") + "）" : ""),
    results, nextCursor: "" };
}

// token 與 pending device code 存在 settings 以外的獨立鍵，匯出設定永遠不含。
async function getTwitchAuth() {
  const got = await api.storage.local.get("twitchAuth");
  return (got && got.twitchAuth) || null;
}
async function saveTwitchAuth(auth) { await api.storage.local.set({ twitchAuth: auth }); }
async function clearTwitchAuth() {
  if (api.storage.local.remove) await api.storage.local.remove(["twitchAuth", "twitchDevicePending"]);
  else await api.storage.local.set({ twitchAuth: null, twitchDevicePending: null });
}
async function twitchAuthStatus(s) {
  const auth = await getTwitchAuth();
  const clientId = String((s && s.twitchClientId) || "").trim();
  return { hasClientId: !!clientId, clientIdMasked: maskSecret(clientId),
    loggedIn: !!(auth && auth.accessToken),
    login: (auth && auth.login) || "", displayName: (auth && auth.displayName) || "",
    tokenMasked: maskSecret(auth && auth.accessToken),
    expiresAt: (auth && auth.expiresAt) || 0,
    expired: !!(auth && auth.accessToken && auth.expiresAt && auth.expiresAt < Date.now()),
    scope: TWITCH_SCOPE, steps: TWITCH_LOGIN_STEPS };
}
async function twitchHelixGet(s, auth, path) {
  return fetchRawJson(TWITCH_HELIX_URL + path, {
    headers: { "Client-Id": String(s.twitchClientId || "").trim(),
               "Authorization": "Bearer " + auth.accessToken }
  }, 15000, "Twitch Helix");
}
async function twitchRefreshAuth(s, auth) {
  if (!auth || !auth.refreshToken) return null;
  const r = await fetchRawJson(TWITCH_ID_URL + "/token", {
    method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: twitchRefreshBody(String(s.twitchClientId || "").trim(), auth.refreshToken)
  }, 15000, "Twitch 登入更新");
  if (!r.ok || !r.data || !r.data.access_token) return null;
  const next = Object.assign({}, auth, {
    accessToken: r.data.access_token,
    refreshToken: r.data.refresh_token || auth.refreshToken,
    expiresAt: Date.now() + (Number(r.data.expires_in) || 3600) * 1000 });
  await saveTwitchAuth(next);
  return next;
}
async function twitchHelixSearch(s, query, liveOnly, cursor) {
  let auth = await getTwitchAuth();
  if (!auth || !auth.accessToken) throw new Error("尚未官方登入 Twitch。下一步：到設定頁照 5 步登入，或用免金鑰目錄備援。");
  if (auth.expiresAt && auth.expiresAt < Date.now()) {
    const refreshed = await twitchRefreshAuth(s, auth);
    if (refreshed) auth = refreshed;
  }
  const params = new URLSearchParams({ query: String(query || "").trim(),
    live_only: liveOnly ? "true" : "false", first: "20" });
  if (cursor) params.set("after", cursor);
  let r = await twitchHelixGet(s, auth, "/search/channels?" + params.toString());
  if (r.status === 401) {
    const refreshed = await twitchRefreshAuth(s, auth);
    if (refreshed) { auth = refreshed; r = await twitchHelixGet(s, auth, "/search/channels?" + params.toString()); }
  }
  if (!r.ok) throw new Error(classifyTwitchError(r.status, r.text));
  const parsed = parseTwitchHelix(r.data, liveOnly);
  return { source: "helix", sourceLabel: "官方 Helix 完整搜尋（已登入）",
    note: "來源：Twitch 官方 Helix search/channels" + (liveOnly ? "（只看直播）" : "") +
      "，用你自建 Client ID 的登入 token。" + (parsed.nextCursor ? "可按「下一頁」繼續。" : ""),
    results: parsed.results, nextCursor: parsed.nextCursor };
}
async function twitchSearch(s, msg) {
  const query = String((msg && msg.query) || "").trim();
  if (!query) throw new Error("請先輸入關鍵字。");
  const liveOnly = !msg || msg.liveOnly !== false;
  const status = await twitchAuthStatus(s);
  const guidance = twitchSearchGuidance(status);
  if (!msg.forceDirectory && status.hasClientId && status.loggedIn) {
    try {
      const r = await twitchHelixSearch(s, query, liveOnly, msg.cursor || "");
      return Object.assign({ ok: true, guidance, status }, r);
    } catch (e) {
      // Helix 失敗明講並給目錄備援選項，不 silently 換來源假裝完整搜尋。
      return { ok: false, error: String(e && e.message || e), canDirectory: true,
               guidance, status, results: [], nextCursor: "" };
    }
  }
  const r = await twitchDirectorySearch(query, liveOnly);
  return Object.assign({ ok: true, guidance, status }, r);
}
async function twitchDeviceStart(s, clientIdInput) {
  const clientId = String(clientIdInput || (s && s.twitchClientId) || "").trim();
  if (!/^[A-Za-z0-9]{20,40}$/.test(clientId))
    throw new Error("Client ID 格式不對（應為 20–40 碼英數字）。下一步：照設定頁 5 步到 dev.twitch.tv/console/apps 建立應用程式，複製 Client ID 貼上（不要填 Client Secret）。");
  // 保存 Client ID 到 settings（公開識別碼，非秘密；token 另存且不匯出）。
  const cur = await api.storage.local.get("settings");
  await api.storage.local.set({ settings: normalizeSettings(
    Object.assign({}, cur.settings || {}, { twitchClientId: clientId })) });
  const r = await fetchRawJson(TWITCH_ID_URL + "/device", {
    method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: twitchDeviceBody(clientId)
  }, 15000, "Twitch 官方登入");
  if (!r.ok || !r.data || !r.data.device_code)
    throw new Error(classifyTwitchError(r.status, r.text));
  const pending = { deviceCode: r.data.device_code, clientId,
    interval: Math.max(1, Number(r.data.interval) || 5),
    expiresAt: Date.now() + (Number(r.data.expires_in) || 1800) * 1000 };
  await api.storage.local.set({ twitchDevicePending: pending });
  return { ok: true, state: "pending", userCode: r.data.user_code || "",
    verificationUri: r.data.verification_uri_complete || r.data.verification_uri || "https://www.twitch.tv/activate",
    interval: pending.interval, expiresIn: Number(r.data.expires_in) || 1800,
    note: "開 twitch.tv/activate 輸入代碼 " + (r.data.user_code || "") +
      " 授權（權限只 " + TWITCH_SCOPE + "）；授權完成插件自動完成登入，不要關閉設定頁。" };
}
async function twitchDevicePoll(s) {
  const got = await api.storage.local.get("twitchDevicePending");
  const pending = got && got.twitchDevicePending;
  if (!pending || !pending.deviceCode)
    return { ok: true, state: "none", error: "沒有進行中的登入。下一步：按「官方登入」取得代碼。" };
  if (pending.expiresAt && pending.expiresAt < Date.now()) {
    await clearTwitchAuth();
    return { ok: false, state: "expired", error: "登入代碼已過期。下一步：重新按「官方登入」取得新代碼。" };
  }
  const r = await fetchRawJson(TWITCH_ID_URL + "/token", {
    method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: twitchDeviceTokenBody(pending.clientId, pending.deviceCode)
  }, 15000, "Twitch 官方登入");
  if (!r.ok) {
    const msg = String((r.data && r.data.message) || r.text || "");
    if (/authorization_pending/i.test(msg))
      return { ok: true, state: "pending", interval: pending.interval, note: classifyTwitchError(r.status, msg) };
    if (/slow_down/i.test(msg)) {
      pending.interval = Math.min(30, (pending.interval || 5) + 5);
      await api.storage.local.set({ twitchDevicePending: pending });
      return { ok: true, state: "pending", interval: pending.interval, note: classifyTwitchError(r.status, msg) };
    }
    if (api.storage.local.remove) await api.storage.local.remove("twitchDevicePending");
    return { ok: false, state: "error", error: classifyTwitchError(r.status, msg) };
  }
  const auth = { accessToken: r.data.access_token, refreshToken: r.data.refresh_token || "",
    expiresAt: Date.now() + (Number(r.data.expires_in) || 3600) * 1000,
    scope: Array.isArray(r.data.scope) ? r.data.scope.join(" ") : TWITCH_SCOPE,
    login: "", displayName: "", userId: "" };
  // 取登入身分顯示（失敗不擋登入，搜尋仍可用）。
  try {
    const me = await twitchHelixGet({ twitchClientId: pending.clientId }, auth, "/users");
    const u = me.ok && me.data && Array.isArray(me.data.data) && me.data.data[0];
    if (u) { auth.login = u.login || ""; auth.displayName = u.display_name || ""; auth.userId = u.id || ""; }
  } catch (e) { /* 身分查詢失敗不擋登入 */ }
  await saveTwitchAuth(auth);
  if (api.storage.local.remove) await api.storage.local.remove("twitchDevicePending");
  const status = await twitchAuthStatus(Object.assign({}, s, { twitchClientId: pending.clientId }));
  return { ok: true, state: "done", status,
    note: "官方登入完成" + (auth.login ? "（" + auth.login + "）" : "") +
      "，token 只存本機、遮罩顯示、不匯出。現在搜尋 Twitch 走 Helix 完整搜尋。" };
}
async function twitchLogout(s) {
  const auth = await getTwitchAuth();
  let revoked = false;
  if (auth && auth.accessToken && s && s.twitchClientId) {
    try {
      const r = await fetchRawJson(TWITCH_ID_URL + "/revoke", {
        method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: "client_id=" + encodeURIComponent(String(s.twitchClientId).trim()) +
          "&token=" + encodeURIComponent(auth.accessToken)
      }, 10000, "Twitch 登出");
      revoked = r.ok;
    } catch (e) { revoked = false; }
  }
  await clearTwitchAuth();
  return { ok: true, revoked,
    note: "已登出並清除本機 token" + (revoked ? "，並已向 Twitch 撤銷授權" : "（撤銷請求未成功，token 已在本機清除）") +
      "。Client ID 保留在設定，搜尋回到免金鑰公開目錄備援。" };
}


// ---------- v0.7.0 Bilibili 搜尋（自寫最小 WBI 簽名） ----------
// 關鍵字會送到 Bilibili（api.bilibili.com）。請求一律 credentials:"omit"，
// 不讀取/外傳 SESSDATA Cookie、不要求貼 Cookie、不偽造指紋；
// 412/風控明示並給 Bilibili 搜尋頁備援，不產生假結果。
const BILI_API = "https://api.bilibili.com";
let biliWbiCache = null; // {imgKey, subKey, at}
async function biliWbiKeys() {
  if (biliWbiCache && Date.now() - biliWbiCache.at < 10 * 60 * 1000) return biliWbiCache;
  const r = await fetchRawJson(BILI_API + "/x/web-interface/nav",
    { credentials: "omit" }, 15000, "Bilibili WBI 金鑰");
  const img = r.data && r.data.data && r.data.data.wbi_img;
  const imgKey = AiltBilibili.wbiKeyFromUrl(img && img.img_url);
  const subKey = AiltBilibili.wbiKeyFromUrl(img && img.sub_url);
  if (!imgKey || !subKey)
    throw new Error(AiltBilibili.classifyBilibiliError(r.status,
      r.data && r.data.code, r.data && r.data.message) +
      "（取不到 WBI 簽名金鑰，未登入 nav 回 -101 屬正常，但應含 wbi_img）");
  biliWbiCache = { imgKey, subKey, at: Date.now() };
  return biliWbiCache;
}
async function bilibiliSearch(msg) {
  if (typeof AiltBilibili === "undefined")
    return { ok: false, error: "Bilibili 模組未載入。下一步：重新載入插件後再試，或開 Bilibili 搜尋頁。" };
  const keyword = String((msg && msg.keyword) || "").trim();
  const type = AiltBilibili.SEARCH_TYPES[msg && msg.searchType] ? msg.searchType : "video";
  const orders = AiltBilibili.SEARCH_TYPES[type].orders.map((o) => o[0]);
  const order = orders.includes(msg && msg.order) ? msg.order : orders[0];
  const page = Math.max(1, parseInt(msg && msg.page, 10) || 1);
  const fallbackUrl = AiltBilibili.searchPageUrl(type, keyword);
  if (!keyword)
    return { ok: false, error: "請先輸入關鍵字。", fallbackUrl, canFallback: false };
  // 貼上 BV/av/ep/ss/直播/b23 連結時直接辨識，不送搜尋。
  const parsed = AiltBilibili.parseBilibiliUrl(keyword);
  if (parsed && parsed.kind !== "short" && /^(https?:\/\/|BV|av\d|ep\d|ss\d)/i.test(keyword)) {
    return { ok: true, source: "link", sourceLabel: "連結辨識（未送搜尋）",
      note: "已辨識：" + parsed.label + "。點結果開啟頁面，字幕翻譯會在播放頁自動啟動（有官方字幕請先開 CC）。",
      results: [{ kind: parsed.kind, id: parsed.id, title: parsed.label,
                  author: "", meta: parsed.url, url: parsed.url }],
      page: 1, numPages: 1, hasNext: false, fallbackUrl };
  }
  try {
    const keys = await biliWbiKeys();
    const qs = AiltBilibili.encWbi(
      { search_type: type, keyword, page, order }, keys.imgKey, keys.subKey);
    const r = await fetchRawJson(
      BILI_API + "/x/web-interface/wbi/search/type?" + qs,
      { credentials: "omit" }, 15000, "Bilibili 搜尋");
    const code = r.data && typeof r.data.code === "number" ? r.data.code : null;
    if (!r.ok || code !== 0) {
      if (r.status === 412 || code === -412 || code === -352) biliWbiCache = null;
      return { ok: false,
        error: AiltBilibili.classifyBilibiliError(r.status, code, r.data && r.data.message),
        fallbackUrl, canFallback: true };
    }
    const data = r.data.data || {};
    const results = AiltBilibili.parseSearchResults(type, data);
    const numPages = Number(data.numPages) || (results.length ? page : 0);
    return { ok: true, source: "bilibili-wbi",
      sourceLabel: "Bilibili " + AiltBilibili.SEARCH_TYPES[type].label + "搜尋（WBI 簽名，未登入）",
      note: "關鍵字已送到 Bilibili 搜尋（不帶登入 Cookie）。第 " + page + " 頁" +
        (numPages ? "／共 " + numPages + " 頁" : "") +
        "。點結果開啟頁面；地區／會員／付費內容以頁面顯示為準，插件不繞過。" +
        (results.length ? "" : " 本頁無結果（番劇可能受地區限制回 0 筆，不代表不存在）；可換關鍵字或開 Bilibili 搜尋頁確認。"),
      results, page, numPages, hasNext: page < numPages, fallbackUrl };
  } catch (e) {
    return { ok: false,
      error: String(e && e.message || e) + " 下一步：確認網路後再試，或開 Bilibili 搜尋頁。",
      fallbackUrl, canFallback: true };
  }
}
// 播放前狀態查證：公開 view/season/live API（credentials omit、不讀
// Cookie、不偽造指紋）。blocked 時 popup 不直接開錯誤頁、先明示原因
// ＋下一步＋「在 Bilibili 開啟」備援；查證失敗（風控/網路）不擋開啟。
async function bilibiliStatus(msg) {
  if (typeof AiltBilibili === "undefined")
    return { ok: false, error: "Bilibili 模組未載入。" };
  const parsed = AiltBilibili.parseBilibiliUrl(msg && (msg.url || msg.id));
  if (!parsed) return { ok: false, error: "無法辨識此連結。" };
  if (parsed.kind === "short") {
    const r = await bilibiliResolve({ url: parsed.url });
    if (!r.ok) return r;
    return bilibiliStatus({ url: r.parsed.url });
  }
  try {
    let apiUrl, kind = parsed.kind;
    if (kind === "video") {
      const q = /^BV/.test(parsed.id) ? "bvid=" + parsed.id
        : "aid=" + parsed.id.replace(/^av/, "");
      apiUrl = BILI_API + "/x/web-interface/view?" + q;
    } else if (kind === "ep" || kind === "ss") {
      apiUrl = BILI_API + "/pgc/view/web/season?" +
        (kind === "ep" ? "ep_id=" : "season_id=") + parsed.id;
    } else if (kind === "live") {
      apiUrl = "https://api.live.bilibili.com/room/v1/Room/get_info?room_id=" +
        parsed.id;
    } else {
      return { ok: true, parsed, playback: AiltBilibili.playbackStatus(
        { kind, code: 0 }) };
    }
    const r = await fetchRawJson(apiUrl, { credentials: "omit" }, 15000,
      "Bilibili 播放狀態");
    const code = r.data && typeof r.data.code === "number" ? r.data.code : null;
    const d = (r.data && (r.data.data || r.data.result)) || {};
    const eps = Array.isArray(d.episodes) ? d.episodes : [];
    const sel = eps.find((e) => String(e.id) === String(parsed.id)) || eps[0];
    const playback = AiltBilibili.playbackStatus({
      kind, code: code == null ? (r.ok ? 0 : -412) : code,
      message: (r.data && r.data.message) || "",
      state: d.state, rights: d.rights || {},
      badge: sel ? sel.badge : "",
      live: kind === "live" ? Number(d.live_status) === 1 : undefined,
      hasEpisode: (kind === "ep" || kind === "ss") ? eps.length > 0 : undefined
    });
    return { ok: true, parsed, playback,
      title: d.title || "", aid: d.aid || (sel && sel.aid) || "",
      bvid: d.bvid || (sel && sel.bvid) || "",
      cid: d.cid || (sel && sel.cid) || parsed.cid || "",
      episodeId: sel ? sel.id : (kind === "ep" ? parsed.id : ""),
      seasonId: d.season_id || (kind === "ss" ? parsed.id : "") };
  } catch (e) {
    // 查證失敗不假裝影片有問題：warn 放行開啟官方頁確認
    return { ok: true, parsed, playback: AiltBilibili.playbackStatus(
      { kind: parsed.kind, code: -412,
        message: String(e && e.message || e) }) };
  }
}

async function bilibiliResolve(msg) {
  if (typeof AiltBilibili === "undefined")
    return { ok: false, error: "Bilibili 模組未載入。" };
  const parsed = AiltBilibili.parseBilibiliUrl(msg && msg.url);
  if (!parsed) return { ok: false, error: "無法辨識此連結（支援 BV/av/b23/多P/ep/ss/直播房間）。" };
  if (parsed.kind !== "short") return { ok: true, parsed };
  try {
    const r = await fetch(parsed.url, { credentials: "omit", redirect: "follow" });
    const target = AiltBilibili.parseBilibiliUrl(r.url);
    if (!target || target.kind === "short")
      return { ok: false, error: "b23 短連結解析後仍無法辨識目標（" + r.url + "）。下一步：直接在瀏覽器開啟該連結。" };
    return { ok: true, parsed: target };
  } catch (e) {
    return { ok: false, error: "b23 短連結解析失敗：" + String(e && e.message || e) +
      "。下一步：直接在瀏覽器開啟該連結，播放頁會自動辨識。" };
  }
}



// ---------- 影片留言備援抓取（v0.7.6） ----------
// 主路徑是 content script 讀頁面留言 DOM；DOM 抓不到才走這裡：
// YouTube 自寫最小 Innertube（不碰 GPL、credentials omit、不讀 Cookie）；
// Bilibili 公開評論介面經 Windows 本地版代理（比照 Index 412 處理，
// 插件不直連繞風控）。失敗白話明示，不假造留言。
function ytRunsText(runs) {
  if (!runs) return "";
  if (typeof runs === "string") return runs;
  if (Array.isArray(runs.runs)) return runs.runs.map((r) => r.text || "").join("");
  if (runs.simpleText) return runs.simpleText;
  if (runs.content) return String(runs.content);
  return "";
}
function parseInnertubeComments(data) {
  const out = [];
  const seen = new Set();
  const push = (c) => {
    if (!c || !c.text) return;
    const k = c.author + "|" + c.text.slice(0, 120);
    if (seen.has(k)) return;
    seen.add(k); out.push(c);
  };
  const walk = (node, depth) => {
    if (!node || depth > 14 || out.length >= 60) return;
    if (Array.isArray(node)) { node.forEach((n) => walk(n, depth + 1)); return; }
    if (typeof node !== "object") return;
    // 新版 entity payload
    const p = node.commentEntityPayload;
    if (p && p.properties) {
      const props = p.properties;
      const author = (p.author && (p.author.displayName || "")) || "";
      const toolbar = p.toolbar || {};
      push({ id: props.commentId || "", platform: "youtube",
        author: author || "（未知作者）",
        text: ytRunsText(props.content).trim(),
        timeLabel: props.publishedTime || "",
        likeLabel: toolbar.likeCountNotliked || toolbar.likeCountLiked || "",
        replyLabel: toolbar.replyCount ? toolbar.replyCount + " 則回覆" : "",
        pinned: !!props.isPinned || /pinned/i.test(String(props.pinnedText || "")) });
    }
    // 舊版 commentRenderer
    const cr = node.commentRenderer;
    if (cr) {
      const replyCount = cr.replyCount || 0;
      push({ id: cr.commentId || "", platform: "youtube",
        author: ytRunsText(cr.authorText) || "（未知作者）",
        text: ytRunsText(cr.contentText).trim(),
        timeLabel: ytRunsText(cr.publishedTimeText),
        likeLabel: ytRunsText(cr.voteCount),
        replyLabel: replyCount ? replyCount + " 則回覆" : "",
        pinned: !!cr.pinnedCommentBadge });
    }
    for (const k of Object.keys(node)) walk(node[k], depth + 1);
  };
  walk(data, 0);
  return out;
}
function extractYtInitialData(html) {
  const m = String(html || "").match(/var ytInitialData\s*=\s*/);
  if (!m) return null;
  let i = m.index + m[0].length;
  if (html[i] !== "{") return null;
  let depth = 0, inStr = false, esc = false;
  for (let j = i; j < html.length; j++) {
    const ch = html[j];
    if (inStr) {
      if (esc) esc = false;
      else if (ch === "\\") esc = true;
      else if (ch === '"') inStr = false;
      continue;
    }
    if (ch === '"') inStr = true;
    else if (ch === "{") depth++;
    else if (ch === "}") { depth--; if (!depth) {
      try { return JSON.parse(html.slice(i, j + 1)); } catch (e) { return null; }
    } }
  }
  return null;
}
function findCommentsContinuation(data) {
  let found = "";
  const walk = (node, depth) => {
    if (!node || depth > 14 || found) return;
    if (Array.isArray(node)) { node.forEach((n) => walk(n, depth + 1)); return; }
    if (typeof node !== "object") return;
    if (node.targetId === "comments-section" || node.sectionIdentifier === "comment-item-section") {
      const inner = JSON.stringify(node);
      const m = inner.match(/"continuationCommand":\{"token":"([^"]+)"/);
      if (m) { found = m[1]; return; }
    }
    for (const k of Object.keys(node)) walk(node[k], depth + 1);
  };
  walk(data, 0);
  return found;
}
async function fetchYouTubeComments(url) {
  const u = new URL(url);
  const videoId = u.searchParams.get("v") ||
    (u.pathname.match(/^\/(?:shorts|live)\/([\w-]{6,})/) || [])[1] || "";
  if (!videoId) return { ok: false, error: "無法從連結辨識 YouTube 影片 ID。" };
  const page = await fetch("https://www.youtube.com/watch?v=" + videoId,
    { credentials: "omit" });
  const html = await page.text();
  if (!page.ok) return { ok: false, error: "YouTube 影片頁抓取失敗（HTTP " + page.status + "）。" };
  if (/Comments are turned off|留言已關閉|留言功能已關閉/.test(html))
    return { ok: true, closed: true, comments: [] };
  const keyMatch = html.match(/"INNERTUBE_API_KEY":"([^"]+)"/);
  const initial = extractYtInitialData(html);
  const token = initial && findCommentsContinuation(initial);
  if (!keyMatch || !token)
    return { ok: false, error: "Innertube 留言續載參數抓不到（平台可能改版或留言未開放）。" };
  const d = await fetchJson(
    "https://www.youtube.com/youtubei/v1/next?key=" + encodeURIComponent(keyMatch[1]),
    { method: "POST", credentials: "omit",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        context: { client: { clientName: "WEB", clientVersion: "2.20250101.00.00", hl: "zh-TW" } },
        continuation: token }) },
    20000, "YouTube 留言");
  const comments = parseInnertubeComments(d);
  if (!comments.length) {
    const raw = JSON.stringify(d || {});
    if (/Comments are turned off|留言已關閉/.test(raw))
      return { ok: true, closed: true, comments: [] };
    return { ok: false, error: "Innertube 回傳沒有可解析的留言（可能無留言或平台改版）。" };
  }
  return { ok: true, comments, source: "Innertube 備援抓取",
           sortLabel: "熱門（Innertube 預設；頁面排序以留言區為準）" };
}
function parseBiliReplyApi(data) {
  const replies = (data && data.data && (data.data.replies || data.data.top_replies)) || [];
  const top = (data && data.data && data.data.top && data.data.top.upper) || null;
  const list = top ? [Object.assign({}, top, { _pinned: true })].concat(replies) : replies;
  const fmtTime = (ts) => {
    if (!ts) return "";
    const d = new Date(Number(ts) * 1000);
    return isNaN(d) ? "" : d.toLocaleDateString("zh-TW");
  };
  return list.filter((r) => r && r.content && r.content.message).map((r) => ({
    id: String(r.rpid || ""), platform: "bilibili",
    author: (r.member && (r.member.uname || r.member.name)) || "（未知作者）",
    text: String(r.content.message).trim(),
    timeLabel: fmtTime(r.ctime),
    likeLabel: r.like ? String(r.like) : "",
    replyLabel: r.rcount ? r.rcount + " 則回覆" : "",
    pinned: !!r._pinned
  }));
}
// B站留言備援（v0.7.10）：先 WBI 簽名直連（credentials include 用瀏覽器
// 既有登入/buvid cookie，插件不讀 cookie 值、不申請 cookies 權限）；
// 412/-352 風控明示，再退 Windows 本地版代理；都失敗白話明示不假造。
async function fetchBilibiliCommentsDirect(url) {
  const parsed = typeof AiltBilibili !== "undefined" ? AiltBilibili.parseBilibiliUrl(url) : null;
  if (!parsed || parsed.kind !== "video")
    return { ok: false, error: "無法從連結辨識 Bilibili 影片。" };
  let aid = /^BV/.test(parsed.id) ? "" : parsed.id.replace(/^av/, "");
  if (!aid) {
    const v = await fetchRawJson(BILI_API + "/x/web-interface/view?bvid=" +
      encodeURIComponent(parsed.id), { credentials: "include" }, 15000, "Bilibili 影片資訊");
    aid = v.data && v.data.data && v.data.data.aid;
    if (!aid) return { ok: false, error: "查不到影片 aid（HTTP " + v.status +
      "／code " + (v.data && v.data.code) + "），留言備援無法進行。" };
  }
  // 官方匿名 buvid：spi 回應由瀏覽器存 cookie，插件不讀值。
  try { await fetchRawJson(BILI_API + "/x/frontend/finger/spi",
    { credentials: "include" }, 10000, "Bilibili buvid"); } catch (e) { /* 失敗不擋 */ }
  const keys = await biliWbiKeys();
  const qs = AiltBilibili.encWbi(
    { type: 1, oid: aid, mode: 3, next: 0, ps: 20, plat: 1 },
    keys.imgKey, keys.subKey);
  const r = await fetchRawJson(BILI_API + "/x/v2/reply/main?" + qs,
    { credentials: "include" }, 15000, "Bilibili 留言");
  const code = r.data && typeof r.data.code === "number" ? r.data.code : null;
  if (!r.ok || code !== 0) {
    if (r.status === 412 || code === -412 || code === -352) biliWbiCache = null;
    return { ok: false, risk: r.status === 412 || code === -412 || code === -352,
      error: AiltBilibili.classifyBilibiliError(r.status, code, r.data && r.data.message) };
  }
  const comments = parseBiliReplyApi(r.data);
  if (!comments.length)
    return { ok: false, error: "B站留言介面回傳沒有可解析的留言（可能無留言或評論關閉）。" };
  return { ok: true, comments, source: "B站留言 WBI 簽名直連（瀏覽器登入狀態）",
           sortLabel: "熱門（公開評論介面預設；頁面排序以評論區為準）" };
}
async function fetchBilibiliComments(s, url) {
  let directError = "";
  try {
    const direct = await fetchBilibiliCommentsDirect(url);
    if (direct.ok) return direct;
    directError = direct.error || "";
  } catch (e) { directError = String(e && e.message || e); }
  if (!s.localUrl)
    return { ok: false, error: "B站留言直連失敗：" + directError +
      " 下一步：捲動頁面到評論區讀 DOM，或開啟 Windows 本地版代理再試。" };
  const parsed = typeof AiltBilibili !== "undefined" ? AiltBilibili.parseBilibiliUrl(url) : null;
  let aid = "", bvid = "";
  if (parsed && parsed.kind === "video") {
    if (/^BV/.test(parsed.id)) bvid = parsed.id; else aid = parsed.id.replace(/^av/, "");
  }
  const headers = { "Content-Type": "application/json" };
  if (s.localToken) headers["X-Lan-Token"] = s.localToken;
  let d;
  try {
    d = await fetchJson(s.localUrl.replace(/\/$/, "") + "/api/extension/comments", {
      method: "POST", headers,
      body: JSON.stringify({ platform: "bilibili", url, bvid, aid, sort: "hot" })
    }, 20000, "Bilibili 留言代理");
  } catch (e) {
    return { ok: false, error: "B站留言直連失敗（" + directError + "）；Windows 本地版留言代理也失敗：" +
      String(e && e.message || e) + "。下一步：捲動頁面到評論區讀 DOM，或確認本地版已開啟。" };
  }
  if (d && d.closed) return { ok: true, closed: true, comments: [] };
  const comments = d && Array.isArray(d.comments) ? d.comments : parseBiliReplyApi(d);
  if (!comments.length)
    return { ok: false, error: "B站留言直連失敗（" + directError + "）；本地版代理回傳也沒有可解析的留言（可能無留言、評論關閉或介面改版）。" };
  return { ok: true, comments, source: "B站公開評論經 Windows 本地版代理",
           sortLabel: "熱門（公開評論介面預設；頁面排序以評論區為準）" };
}
async function commentsFetch(s, msg) {
  try {
    if (msg.platform === "youtube") return await fetchYouTubeComments(String(msg.url || ""));
    if (msg.platform === "bilibili") return await fetchBilibiliComments(s, String(msg.url || ""));
    return { ok: false, error: "Twitch 沒有影片留言區，不適用留言翻譯；直播聊天請用「聊」面板。" };
  } catch (e) {
    return { ok: false, error: String(e && e.message || e) };
  }
}


// ---------- Bilibili QR 掃碼登入（v0.7.6，非官方文件端點） ----------
// passport generate/poll 為非官方文件端點，Bilibili 改版可能失效，UI 明示風險。
// 先偵測瀏覽器是否已登入（nav isLogin＋頁面狀態），已登入不重複登入。
// session 只存插件本機儲存（獨立鍵 biliSession，遮罩顯示、不進匯出/log），
// 只送 bilibili.com（瀏覽器 cookie 同步），不送 Windows 本地版或第三方。
// 不申請 cookies 權限；只加 passport.bilibili.com host 權限（manifest 明示）。
function classifyBiliQrPoll(data) {
  const d = (data && data.data) || {};
  const code = typeof d.code === "number" ? d.code : null;
  if (code === 0) return { state: "done", code, label: "登入成功" };
  if (code === 86101) return { state: "waiting", code, label: "等待掃碼：請用 Bilibili App 掃描 QR" };
  if (code === 86090) return { state: "scanned", code, label: "已掃碼，請在手機上確認登入" };
  if (code === 86038) return { state: "expired", code, label: "QR 已過期，請重新產生" };
  return { state: "error", code,
    label: "掃碼登入狀態異常（code " + (code == null ? "未知" : code) + "）：" +
      String(d.message || (data && data.message) || "") + "。下一步：重新產生 QR 再試。" };
}
function parseBiliSessionUrl(url) {
  try {
    const u = new URL(String(url || ""));
    if (!/(^|\.)bilibili\.com$/i.test(u.hostname)) return null;
    const get = (k) => u.searchParams.get(k) || "";
    const sess = get("SESSDATA");
    if (!sess) return null;
    return { sessdata: sess, biliJct: get("bili_jct"), dedeUserId: get("DedeUserID"),
             dedeUserIdCkMd5: get("DedeUserID__ckMd5"), sid: get("sid") };
  } catch (e) { return null; }
}
function maskBiliSession(sess) {
  if (!sess || !sess.sessdata) return "";
  return sess.sessdata.slice(0, 4) + "…" + sess.sessdata.slice(-4) + "（遮罩）";
}
async function getBiliSession() {
  const got = await api.storage.local.get("biliSession");
  return (got && got.biliSession) || null;
}
async function clearLegacyBiliSession() {
  // v0.7.10 清死儲存：舊版 biliSession 存了無任何請求使用，與瀏覽器
  // 登入態可不一致；登入一律以瀏覽器 cookie（nav 複驗）為準。
  try {
    if (api.storage.local.remove) await api.storage.local.remove("biliSession");
    else await api.storage.local.set({ biliSession: null });
  } catch (err) { /* 清除失敗不擋狀態顯示 */ }
}
async function biliNavStatus() {
  const r = await fetchRawJson(BILI_API + "/x/web-interface/nav",
    { credentials: "include" }, 15000, "Bilibili 登入狀態");
  return { nav: r.data && r.data.data, status: r.status, ok: r.ok };
}
async function biliLoginStatus() {
  await clearLegacyBiliSession();
  let nav = null, navError = "";
  try {
    const r = await biliNavStatus();
    nav = r.nav;
    if (!r.ok) navError = "HTTP " + r.status;
  } catch (e) { navError = String(e && e.message || e); }
  const got = await api.storage.local.get(["biliPageLogin"]);
  const page = got && got.biliPageLogin;
  const pageFresh = page && page.at && (Date.now() - page.at < 10 * 60 * 1000);
  if (nav && nav.isLogin) {
    return { ok: true, loggedIn: true, source: "browser",
      account: nav.uname || "", mid: nav.mid || "", sessionMasked: "",
      note: "瀏覽器已登入 Bilibili" + (nav.uname ? "（" + nav.uname + "）" : "") +
        "，不需重複掃碼。官方字幕/留言/彈幕以頁面登入狀態為準。" };
  }
  if (pageFresh && page.loggedIn && !navError) {
    return { ok: true, loggedIn: true, source: "page",
      account: page.name || "", mid: "", sessionMasked: "",
      note: "Bilibili 頁面顯示已登入" + (page.name ? "（" + page.name + "）" : "") +
        "，不需重複掃碼。" };
  }
  if (navError) {
    return { ok: true, loggedIn: false, source: "unknown", account: "", mid: "",
      sessionMasked: "",
      note: "登入狀態偵測失敗（" + navError + "），無法確認是否已登入；下一步：開 Bilibili 頁確認，或稍後重新整理狀態。" };
  }
  return { ok: true, loggedIn: false, source: "none", account: "", mid: "",
    sessionMasked: "",
    note: "尚未登入 Bilibili（瀏覽器未登入）。可掃碼登入，或開官方登入頁自行登入；未登入也可匿名觀看/搜尋。" };
}
async function biliQrGenerate() {
  const r = await fetchRawJson(
    "https://passport.bilibili.com/x/passport-login/web/qrcode/generate",
    { credentials: "include" }, 15000, "Bilibili QR 產生");
  const d = r.data && r.data.data;
  if (!r.ok || !d || !d.url || !d.qrcode_key)
    return { ok: false, error: "QR 產生失敗（HTTP " + r.status + "）。非官方文件端點可能已改版；下一步：重新產生，或開官方登入頁自行登入。" };
  return { ok: true, url: d.url, qrcodeKey: d.qrcode_key, expiresIn: 180,
    note: "請用 Bilibili App 掃碼並在手機確認（180 秒內有效）。非官方文件端點，Bilibili 改版可能失效。" };
}
async function biliQrPoll(qrcodeKey) {
  if (!qrcodeKey) return { ok: false, state: "error", error: "沒有進行中的掃碼登入。下一步：按「掃碼登入」產生 QR。" };
  const r = await fetchRawJson(
    "https://passport.bilibili.com/x/passport-login/web/qrcode/poll?qrcode_key=" +
      encodeURIComponent(qrcodeKey),
    { credentials: "include" }, 15000, "Bilibili QR 輪詢");
  if (!r.ok)
    return { ok: false, state: "error",
      error: "掃碼狀態查詢失敗（HTTP " + r.status + "）。非官方文件端點可能已改版；下一步：重新產生 QR，或開官方登入頁自行登入。" };
  const cls = classifyBiliQrPoll(r.data);
  if (cls.state !== "done")
    return { ok: cls.state !== "error", state: cls.state, code: cls.code, note: cls.label,
             error: cls.state === "error" ? cls.label : "" };
  // poll 成功不算登入：nav 複驗瀏覽器真的登入才宣稱成功（防假成功）。
  // 不保存 session（死儲存已清）；登入靠瀏覽器 cookie 同步。
  await clearLegacyBiliSession();
  let nav = null;
  try { nav = (await biliNavStatus()).nav; } catch (e) { nav = null; }
  if (!nav || !nav.isLogin) {
    return { ok: false, state: "unverified", code: 0,
      error: "掃碼已確認，但瀏覽器登入狀態複驗未通過（nav 未顯示登入），不宣稱登入成功。下一步：重新產生 QR 再掃一次，或開官方登入頁自行登入後重新整理狀態。" };
  }
  return { ok: true, state: "done", code: 0, account: nav.uname || "",
    sessionMasked: "",
    note: "掃碼登入成功" + (nav.uname ? "（" + nav.uname + "）" : "") +
      "（已複驗瀏覽器登入狀態）。插件不保存 session、不讀 cookie 值；官方字幕/留言/彈幕以登入狀態為準。" };
}
async function biliLogout() {
  // 登出帶 csrf（bili_jct 由瀏覽器 cookie 自動帶，插件不讀值；
  // csrf 參數取自頁面狀態不可得時送空，官方可能拒絕，複驗為準）。
  let exited = false;
  try {
    const r = await fetchRawJson("https://passport.bilibili.com/login/exit/v2",
      { method: "POST", credentials: "include",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: "biliCSRF=" },
      10000, "Bilibili 登出");
    exited = r.ok && r.data && r.data.code === 0;
  } catch (e) { exited = false; }
  if (api.storage.local.remove) await api.storage.local.remove(["biliSession", "biliPageLogin"]);
  else await api.storage.local.set({ biliSession: null, biliPageLogin: null });
  // 複驗：nav 仍顯示登入就不宣稱登出成功。
  let stillLoggedIn = false, verifyError = "";
  try {
    const nav = (await biliNavStatus()).nav;
    stillLoggedIn = !!(nav && nav.isLogin);
  } catch (e) { verifyError = String(e && e.message || e); }
  if (stillLoggedIn) {
    return { ok: false, exited: false,
      error: "官方登出未生效，瀏覽器仍顯示已登入（登出需 csrf，插件不讀 cookie 值無法代填）。下一步：到 Bilibili 官方頁自行登出，再回來重新整理狀態。" };
  }
  return { ok: true, exited,
    note: "已登出 Bilibili 並清除插件本機登入狀態" +
      (verifyError ? "（複驗請求失敗：" + verifyError + "，以官方頁顯示為準）。" : "（已複驗未登入）。") };
}

api.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  (async () => {
    try {
      const s = await getSettings();
      if (msg.type === "getSettings") {
        const pub = Object.assign({}, s);
        for (const k of SECRET_FIELDS) delete pub[k];
        pub.backendReady = backendReady(s);
        pub.translateEngine = translateEngineLabel(s);
        const rs = refineStatus(s);
        pub.refineAvailable = rs.available; pub.refineReason = rs.reason;
        sendResponse({ ok: true, settings: pub });
      } else if (msg.type === "translate") {
        const t0 = Date.now();
        const r = await translate(s, msg.text, { targetLang: msg.targetLang, sourceLang: msg.sourceLang, purpose: msg.purpose, fastTrack: !!msg.fastTrack });
        sendResponse({ ok: true, translated: r.text, ms: Date.now() - t0, backend: r.backend, engine: r.engine || r.backend, fallbackUsed: r.fallbackUsed, fallbackNote: r.fallbackNote || "", diagnostics: diagSnapshot() });
      } else if (msg.type === "translateBatch") {
        const t0 = Date.now();
        const r = await translateBatch(s, msg.texts || [], { targetLang: msg.targetLang, sourceLang: msg.sourceLang, purpose: msg.purpose });
        sendResponse({ ok: true, results: r.results, ms: Date.now() - t0, backend: r.backend, engine: r.engine || r.backend, fallbackUsed: r.fallbackUsed, fallbackNote: r.fallbackNote || "", diagnostics: diagSnapshot() });
      } else if (msg.type === "refineBatch") {
        const t0 = Date.now();
        const r = await refineBatch(s, msg.items || [], { targetLang: msg.targetLang, sourceLang: msg.sourceLang, context: msg.context || [] });
        sendResponse(Object.assign({ ms: Date.now() - t0, refine: refineStatus(s) }, r));
      } else if (msg.type === "translateSearch") {
        const t0 = Date.now();
        const r = await translateSearchTexts(s, msg.texts || [], { targetLang: msg.targetLang, sourceLang: msg.sourceLang });
        sendResponse({ ok: true, results: r.results, backend: r.backend, stats: r.stats, ms: Date.now() - t0 });
      } else if (msg.type === "composeDraft") {
        const r = await composeDraft(s, msg.text, { tone: msg.tone, targetLang: msg.targetLang });
        sendResponse({ ok: true, translated: r.text, backend: r.backend, tone: r.tone, targetLang: r.targetLang });
      } else if (msg.type === "setChatPrefs") {
        const cur = await api.storage.local.get("settings");
        const merged = normalizeSettings(Object.assign({}, cur.settings || {}));
        if (typeof msg.chatEnabled === "boolean") merged.chatEnabled = msg.chatEnabled;
        if (typeof msg.chatOnlyTranslated === "boolean") merged.chatOnlyTranslated = msg.chatOnlyTranslated;
        for (const k of ["chatFontSize", "chatPanelHeight", "chatOverlay", "chatOverlayOpacity", "chatSendLang", "searchLiveOnly", "refineEnabled", "searchTranslateEnabled", "composeTone"])
          if (k in msg) merged[k] = msg[k];
        const norm = normalizeSettings(merged);
        await api.storage.local.set({ settings: norm });
        sendResponse({ ok: true, chatEnabled: norm.chatEnabled, chatOnlyTranslated: norm.chatOnlyTranslated });
      } else if (msg.type === "recommend") {
        sendResponse({ ok: true, recommend: recommendPath(s, !!msg.hasCaptions), order: backendOrder(s), status: backendStatus(s) });
      } else if (msg.type === "providerPresets") {
        sendResponse({ ok: true, presets: PROVIDER_PRESETS, localCatalog: LOCAL_CATALOG, localTemplates: LOCAL_TEMPLATES });
      } else if (msg.type === "listModels") {
        sendResponse({ ok: true, models: await listModels(msg.endpoint, msg.key || "") });
      } else if (msg.type === "testOllama") {
        sendResponse(Object.assign({ ok: true }, await testOllama(msg.url)));
      } else if (msg.type === "exportSettings") {
        sendResponse({ ok: true, payload: sanitizeExport(s) });
      } else if (msg.type === "importSettings") {
        const r = mergeImport(s, msg.payload);
        await api.storage.local.set({ settings: r.settings });
        sendResponse({ ok: true, applied: r.applied, status: backendStatus(r.settings) });
      } else if (msg.type === "ocr") {
        const t0 = Date.now();
        if (s.indexTranslateEnabled && s.indexVisionEnabled) {
          const r = await ocrViaLocalProxy(s, msg.dataUrl, msg.targetLang, msg.sourceLang);
          if (!r.text) throw new Error("圖片中沒有辨識到文字：請換一張較清晰、文字較大的截圖。");
          sendResponse({ ok: true, text: r.text, translated: r.translated, ms: Date.now() - t0,
                         backend: "index-proxy（Windows 本地版→Bilibili）", warning: r.warning });
        } else {
          const text = await ocrImage(s, msg.dataUrl);
          const r = await translate(s, text, { targetLang: msg.targetLang, sourceLang: msg.sourceLang, purpose: "vision" });
          sendResponse({ ok: true, text, translated: r.text, ms: Date.now() - t0, backend: r.backend });
        }
      } else if (msg.type === "transcribe") {
        const t0 = Date.now();
        const order = backendOrder(s);
        if (!order.length) throw new Error("尚未設定後端，無法辨識。請開啟插件設定頁。");
        let text = "", translated = "", usedBackend = order[0], lastErr = null;
        let partial = false, segDiag = null, segReason = "";
        const segment = msg.segment || null;
        DIAG.chunks_sent += 1;
        try {
          for (let i = 0; i < order.length && !text && !partial; i++) {
            usedBackend = order[i];
            DIAG.stt_status = DIAG.model_status = usedBackend + (i ? "（備援）" : "");
            try {
              if (usedBackend === "local") {
                // 斷句在 Windows 後端層：碎片合併後 partial 先回原文，定稿才翻譯
                const r = await transcribeLocal(s, msg.audioBase64, msg.mime, msg.sourceLang, msg.targetLang, segment);
                text = r.text; translated = r.translated;
                partial = !!r.partial; segDiag = r.segment; segReason = r.segment_reason || "";
              } else {
                const raw = await transcribeOpenAI(s, msg.audioBase64, msg.mime, msg.sourceLang);
                if (segment && segment.session) {
                  // 斷句在插件背景層（雲端 STT 直連時）：同參數合併碎片
                  const seg = extSegmenter(String(segment.session).slice(0, 64));
                  const now = Date.now();
                  const emitted = seg.feed(raw, {
                    start: now - Math.round((segment.duration_s || 5) * 1000),
                    end: now,
                    pauseAfterMs: segment.pause_after_s != null
                      ? Math.round(segment.pause_after_s * 1000) : null,
                    final: !!segment.final });
                  segDiag = seg.diagnostics();
                  if (!emitted.length) {
                    partial = true; text = seg.partial;
                  } else {
                    text = emitted.map((d) => d.text).join(" ");
                    segReason = emitted[emitted.length - 1].reason;
                    seg._pendingHistory = seg.history.slice(-2);
                  }
                } else {
                  text = raw; segReason = "整塊定稿";
                }
              }
            } catch (e) { lastErr = e; if (e && e.timeout) break; }
          }
          if (!text && !partial && lastErr) throw lastErr;
          if (segDiag) {
            DIAG.segment_reason = segDiag.segment_reason || segReason;
            DIAG.segment_wait_s = segDiag.segment_wait_s || 0;
            DIAG.segments_merged = segDiag.segments_merged || 0;
          }
          if (text && !translated && !partial) {
            let context = [];
            if (segment && segment.session) {
              const seg = extSegmenter(String(segment.session).slice(0, 64));
              context = (seg._pendingHistory || seg.history.slice(-2));
            }
            const r = await translate(s, text, { targetLang: msg.targetLang,
              sourceLang: msg.sourceLang, purpose: "subtitle", context });
            translated = r.text;
            if (segment && segment.session) {
              const seg = extSegmenter(String(segment.session).slice(0, 64));
              seg.history.push([text, translated]);
              seg.history = seg.history.slice(-4);
            }
          }
        } catch (e) {
          if (e && e.timeout && /辨識/.test(e.message)) DIAG.stt_timeouts += 1;
          DIAG.last_error = String(e && e.message || e);
          throw e;
        }
        DIAG.last_chars = text.length; DIAG.total_chars += text.length;
        DIAG.last_segments = text ? 1 : 0;
        DIAG.last_latency_ms = Date.now() - t0;
        DIAG.last_latency_s = Math.round((Date.now() - t0) / 100) / 10;
        sendResponse({ ok: true, text, translated, partial,
          translated_display: stripTerminalPeriod(translated),
          segment: segDiag, segment_reason: segReason,
          ms: Date.now() - t0, backend: usedBackend, diagnostics: diagSnapshot() });
      } else if (msg.type === "biliLoginStatus") {
        sendResponse(await biliLoginStatus());
      } else if (msg.type === "biliQrGenerate") {
        sendResponse(await biliQrGenerate());
      } else if (msg.type === "biliQrPoll") {
        sendResponse(await biliQrPoll(msg.qrcodeKey));
      } else if (msg.type === "biliLogout") {
        sendResponse(await biliLogout());
      } else if (msg.type === "commentsFetch") {
        sendResponse(await commentsFetch(s, msg));
      } else if (msg.type === "bilibiliSearch") {
        sendResponse(await bilibiliSearch(msg));
      } else if (msg.type === "bilibiliResolve") {
        sendResponse(await bilibiliResolve(msg));
      } else if (msg.type === "bilibiliStatus") {
        sendResponse(await bilibiliStatus(msg));
      } else if (msg.type === "twitchSearch") {
        sendResponse(await twitchSearch(s, msg));
      } else if (msg.type === "twitchAuthStatus") {
        const status = await twitchAuthStatus(s);
        sendResponse({ ok: true, status, guidance: twitchSearchGuidance(status) });
      } else if (msg.type === "twitchDeviceStart") {
        sendResponse(await twitchDeviceStart(s, msg.clientId));
      } else if (msg.type === "twitchDevicePoll") {
        sendResponse(await twitchDevicePoll(s));
      } else if (msg.type === "twitchLogout") {
        sendResponse(await twitchLogout(s));
      } else if (msg.type === "testConnection") {
        const merged = Object.assign({}, s, msg.settings || {});
        sendResponse(Object.assign({ ok: true }, await testConnection(merged, msg.only)));
      } else {
        sendResponse({ ok: false, error: "未知訊息" });
      }
    } catch (e) {
      sendResponse({ ok: false, error: String(e && e.message || e), timeout: !!(e && e.timeout), diagnostics: diagSnapshot() });
    }
  })();
  return true; // 非同步回應
});

if (typeof module !== "undefined" && module.exports) {
  module.exports = { PLAMO_ENDPOINT, HYMT_ENDPOINT_SG, HYMT_ENDPOINT_GZ, TEXT_ONLY_NOTE,
    LOCAL_CATALOG, LOCAL_TEMPLATES, kindOfTranslate, isTextOnlyKind, isLocalEndpoint,
    keepKeyFor, plamoLang, hyMtLangName, parseGlossaryPairs, hyMtPrompt, buildTranslateBody,
    translateEngineLabel, fallbackNoteFor, friendlyTranslateError, testTemplateChecks, ocrImage,
    INDEX_TRANSLATE, isIndexEndpoint, indexPrompt, parseNumberedBatch, translate, translateOpenAI, translateBatchOpenAI, ocrViaLocalProxy, toTraditional, maybeTraditional, finalizeTraditional, simplifiedResidual, stripTerminalPeriod, SentenceSegmenter, extSegmenter, S2T_DIAG, DIAG, diagSnapshot, fetchJson, TRANSLATE_TIMEOUT_MS, STT_TIMEOUT_MS, recommendPath, backendOrder, backendReadyFor, DEFAULTS, PROVIDER_PRESETS, normalizeSettings, sanitizeExport, mergeImport, backendStatus, parseStreamText, listModels, testConnection, parseBatchJson, translateBatch, TWITCH_PUBLIC_CLIENT_ID, TWITCH_SCOPE, TWITCH_LOGIN_STEPS, maskSecret, twitchGqlBlocked, parseTwitchDirectory, parseTwitchUser, parseTwitchHelix, mergeTwitchResults, twitchDeviceBody, twitchDeviceTokenBody, twitchRefreshBody, classifyTwitchError, twitchSearchGuidance, twitchDirectorySearch, twitchSearch, bilibiliSearch, bilibiliResolve, bilibiliStatus, refineStatus, refineBatch, translateSearchTexts, composeDraft, refineState, biliLoginStatus, biliQrGenerate, biliQrPoll, biliLogout, classifyBiliQrPoll, parseBiliSessionUrl, maskBiliSession, commentsFetch, parseInnertubeComments, parseBiliReplyApi, extractYtInitialData, findCommentsContinuation, twitchAuthStatus, twitchDeviceStart, twitchDevicePoll, twitchLogout };
}
