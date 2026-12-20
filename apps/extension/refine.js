// 愛翻譯（AI 翻譯） — v0.7.2 精修共用模組（雙軌字幕／搜尋翻譯／彈幕發言）
// 純函式核心：批次 ID 對齊驗證、去重快取、精修 payload、發言語氣、Bilibili 彈幕解析。
// 精修只經 Windows 本地版代理送 Bilibili Index-Translate（插件 Origin 直連 WAF 412，不繞）。
"use strict";
(function (root) {
// ---------- 去重 + 快取（搜尋結果／彈幕同句不重送） ----------
function dedupeTexts(texts) {
const unique = [], index = [], seen = new Map();
for (const t of texts || []) {
const s = String(t == null? "": t);
if (!seen.has(s)) { seen.set(s, unique.length); unique.push(s);}
index.push(seen.get(s));
}
return { unique, index, saved: (texts || []).length - unique.length};
}
function createTextCache(opts) {
opts = opts || {};
const ttl = opts.ttlMs || 30 * 60 * 1000, max = opts.max || 500;
const now = opts.now || (() => Date.now());
const map = new Map();
const stats = { hits: 0, misses: 0, sets: 0};
return {
stats,
get(key) {
const e = map.get(key);
if (!e || now() - e.ts > ttl) { if (e) map.delete(key); stats.misses++; return null;}
stats.hits++; return e.value;
},
set(key, value) {
map.set(key, { value, ts: now()}); stats.sets++;
if (map.size > max) map.delete(map.keys().next().value);
},
size() { return map.size;},
clear() { map.clear();}
};
}
function cacheKey(targetLang, purpose, text) {
return (targetLang || "") + "|" + (purpose || "") + "|" + String(text || "").trim();
}

// ---------- 雙軌精修批次：ID 對齊 ----------
// items: [{id, orig, fast}]；context: 前後文原文陣列（只供理解，不輸出）；
// glossary: 術語表/角色名文字（每行「原文=譯名」）。
// 輸出格式要求每行「ID<TAB>精修譯文」，程式驗證 ID 集合完全一致才接受。
function buildRefinePayload(items, opts) {
opts = opts || {};
const lines = [];
lines.push("你是字幕精修翻譯。把下列每一句原文精修翻成" + (opts.targetLabel || "繁體中文（台灣）") +
"，參考前後文、角色名與術語表，修正快速譯文的誤譯與不自然處；口語照原意，不要加解釋、不要合併或省略任何一句。" +
"若目標為繁體中文（台灣），使用台灣慣用詞彙，不要使用簡體字或中國大陸用語。" +
"字幕句尾不要加句號「。」或「.」；問號、驚嘆號、省略號可保留；未完句不要補成完整句、不要自行補句尾句點。");
if (opts.context && opts.context.length)
lines.push("\n" + opts.context.map((c) => "・" + String(c).replace(/\s*\n\s*/g, " ")).join("\n"));
if (opts.glossary && String(opts.glossary).trim())
lines.push("\n" + String(opts.glossary).trim().slice(0, 2000));
lines.push("每句格式：ID<TAB>原文<TAB>快速譯文");
for (const it of items || [])
lines.push(String(it.id) + "\t" + String(it.orig || "").replace(/\s*\n\s*/g, " ") +
"\t" + String(it.fast || "").replace(/\s*\n\s*/g, " "));
lines.push("只輸出精修結果，每行格式：ID<TAB>精修譯文；ID 與行數必須與待精修完全一致，不要輸出其他文字。");
return lines.join("\n");
}
// 回傳 Map(id->譯文)；行數/ID 不一致、重複、缺漏、多出、空譯文一律回 null（呼叫端逐句重試或保留快速）。
function parseRefineOutput(out, ids) {
if (!out ||!ids ||!ids.length) return null;
const want = new Set(ids.map(String));
const map = new Map();
const lines = String(out).trim().split(/\r?\n/).map((x) => x.trim()).filter(Boolean);
if (lines.length!== ids.length) return null;
for (const line of lines) {
const m = line.match(/^([A-Za-z0-9_-]+)[\t|：:]\s*(.+)$/) ||
line.match(/^\[([A-Za-z0-9_-]+)\]\s*(.+)$/);
if (!m) return null;
const id = m[1], text = m[2].trim();
if (!want.has(id) || map.has(id) ||!text) return null;
map.set(id, text);
}
if (map.size!== want.size) return null;
return map;
}
// 降載判定：429/412/逾時/5xx → 冷卻（毫秒），連續失敗指數增加，上限 5 分鐘。
function refineCooldownMs(error, failStreak) {
const msg = String((error && error.message) || error || "");
const rate = /429|412|逾時|timeout|HTTP 5\d\d|ECONNREFUSED|Failed to fetch/i.test(msg) ||
!!(error && error.timeout);
if (!rate) return 0;
return Math.min(5 * 60 * 1000, 15000 * Math.pow(2, Math.min(4, Math.max(0, (failStreak || 1) - 1))));
}

// ---------- 發言草稿語氣 ----------
const COMPOSE_TONES = {
polite: { label: "禮貌", hint: "禮貌客氣、適合對主播與不熟觀眾的語氣"},
casual: { label: "口語", hint: "自然口語、像一般聊天留言"},
fan: { label: "粉絲語氣", hint: "粉絲應援語氣、帶直播社群常用表達與梗，但不誇張洗版"}
};
function buildComposePayload(text, tone, targetLabel) {
const t = COMPOSE_TONES[tone] || COMPOSE_TONES.casual;
return "把下列中文發言草稿翻成" + (targetLabel || "直播語言") + "，" + t.hint +
"；只輸出譯文，不要解釋、不要加引號，保留專有名詞與表情符號：\n" + String(text || "").trim();
}

// ---------- Bilibili 彈幕 DOM 解析（純函式，fixture 可測） ----------
// 直播聊天列表：.chat-item.danmaku-item（data-uname /.danmaku-content 等）；
// 浮動彈幕：.bpx-player-dm 等只有文字。讀不到就回 null，呼叫端照實降級，
// 不讀 Cookie、不連彈幕伺服器、不偽造訊息。
const DANMAKU_ITEM_SELECTORS = [
"#chat-items.chat-item.danmaku-item",
".chat-item.danmaku-item",
".danmaku-item",
"#chat-items.chat-item"
];
const DANMAKU_FLOAT_SELECTORS = [
".bpx-player-dm", ".bilibili-danmaku", ".bpx-player-row-dm-wrap.bpx-player-dm"
];
function elText(el) {
return String((el && el.textContent) || "").replace(/\s+/g, " ").trim();
}
function parseBilibiliDanmaku(el) {
if (!el) return null;
const attr = (n) => (el.getAttribute && el.getAttribute(n)) || "";
const q = (sel) => { try { return el.querySelector? el.querySelector(sel): null;} catch (e) { return null;}};
const contentEl = q(".danmaku-content") || q("[class*='danmaku-content']") || q(".chat-content");
let text = contentEl? elText(contentEl): "";
let author = attr("data-uname") || attr("data-user-name") || "";
if (!author) {
const aEl = q(".user-name") || q("[class*='user-name']") || q(".uname");
author = aEl? elText(aEl).replace(/[:：]$/, ""): "";
}
if (!text) {
text = elText(el);
// 列表項整段含作者名時去掉開頭作者與冒號
if (author && text.startsWith(author)) text = text.slice(author.length).replace(/^[:：\s]+/, "").trim();
}
if (!text) return null;
const ts = attr("data-ts") || attr("data-timestamp") || "";
return {
id: attr("data-id") || attr("data-ct") || (ts? "dm-" + ts + "-" + text.slice(0, 24): ""),
platform: "bilibili",
timeLabel: "",
author: author || "（彈幕）",
text,
kind: "danmaku",
priority: false, priorityLabel: ""
};
}

const apiObj = { dedupeTexts, createTextCache, cacheKey, buildRefinePayload,
parseRefineOutput, refineCooldownMs, COMPOSE_TONES, buildComposePayload,
DANMAKU_ITEM_SELECTORS, DANMAKU_FLOAT_SELECTORS, parseBilibiliDanmaku};
root.AiltRefine = apiObj;
if (typeof module!== "undefined" && module.exports) module.exports = apiObj;
})(typeof globalThis!== "undefined"? globalThis: this);
