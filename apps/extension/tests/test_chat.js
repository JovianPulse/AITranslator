// node tests/test_chat.js — 聊天解析／管線測試（fixture DOM 為真實聊天結構樣本，未真頁面驗證）
"use strict";
const assert = require("assert");

// --- 最小假 DOM（只實作 chat.js 用到的介面） ---
class El {
  constructor(tag, attrs, children) {
    this.tagName = tag.toUpperCase(); this.nodeType = 1;
    this.attrs = attrs || {}; this.childNodes = children || [];
    this.className = this.attrs.class || "";
  }
  getAttribute(n) { return this.attrs[n] != null ? this.attrs[n] : null; }
  get textContent() {
    return this.childNodes.map((c) => c.nodeType === 3 ? c.textContent : c.textContent).join("");
  }
  matches(sel) {
    return sel.split(",").some((one) => {
      one = one.trim();
      if (one.startsWith("#")) return this.attrs.id === one.slice(1);
      if (one.startsWith(".")) return (this.attrs.class || "").split(/\s+/).includes(one.slice(1));
      const m = one.match(/^\[([\w-]+)="([^"]+)"\]$/);
      if (m) return this.attrs[m[1]] === m[2];
      return this.tagName === one.toUpperCase();
    });
  }
  querySelectorAll(sel) {
    const out = [];
    const walk = (n) => {
      for (const c of n.childNodes) {
        if (c.nodeType !== 1) continue;
        if (c.matches(sel)) out.push(c);
        walk(c);
      }
    };
    walk(this);
    return out;
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}
const txt = (t) => ({ nodeType: 3, textContent: t });
const el = (tag, attrs, children) => new El(tag, attrs, children);

const chat = require("../chat.js");

// --- YouTube fixture：一般訊息（含表情圖 alt）、Super Chat、版主 ---
const ytMsg = el("yt-live-chat-text-message-renderer", { id: "msg1" }, [
  el("yt-live-chat-author-chip", {}, [
    el("span", { id: "author-name", type: "moderator" }, [txt("@mod_user")])
  ]),
  el("span", { id: "message" }, [
    txt("すごい！"),
    el("img", { alt: ":_party:", class: "emoji" }, []),
    txt(" https://example.com/live")
  ])
]);
let m = chat.parseYouTubeMessage(ytMsg);
assert.strictEqual(m.author, "@mod_user");
assert.strictEqual(m.text, "すごい！ :_party: https://example.com/live");
assert.strictEqual(m.id, "msg1");
assert.strictEqual(m.priority, true);
assert.strictEqual(m.priorityLabel, "版主");

const ytPaid = el("yt-live-chat-paid-message-renderer", { id: "msg2" }, [
  el("span", { id: "author-name" }, [txt("@fan")]),
  el("span", { id: "message" }, [txt("応援しています")])
]);
m = chat.parseYouTubeMessage(ytPaid);
assert.strictEqual(m.kind, "paid");
assert.strictEqual(m.priorityLabel, "Super Chat");
assert.strictEqual(chat.parseYouTubeMessage(el("yt-live-chat-text-message-renderer", {}, [])), null);

// --- Twitch fixture：chat line + 訂閱徽章 ---
const twMsg = el("div", { class: "chat-line__message", "data-id": "tw1" }, [
  el("span", { class: "chat-line__username" }, [
    el("img", { alt: "Subscriber", class: "chat-badge" }, []),
    el("span", { "data-a-target": "chat-message-username", class: "chat-author__display-name" }, [txt("viewer01")])
  ]),
  el("span", { "data-a-target": "chat-line-message-body" }, [
    el("span", { class: "text-fragment" }, [txt("that was amazing ")]),
    el("img", { alt: "PogChamp" }, [])
  ])
]);
m = chat.parseTwitchMessage(twMsg);
assert.strictEqual(m.author, "viewer01");
assert.strictEqual(m.text, "that was amazing PogChamp");
assert.strictEqual(m.priorityLabel, "訂閱者");

// Twitch 無 body 容器：逐段 text-fragment
const twMsg2 = el("div", { class: "chat-line__message" }, [
  el("span", { class: "chat-author__display-name" }, [txt("bob")]),
  el("span", { class: "text-fragment" }, [txt("hello ")]),
  el("span", { class: "text-fragment" }, [txt("world")])
]);
m = chat.parseTwitchMessage(twMsg2);
assert.strictEqual(m.text, "hello world");
assert.strictEqual(m.priority, false);

// --- Twitch 匿名 IRC 行 ---
m = chat.parseTwitchIrcLine("@badges=moderator/1,subscriber/12;display-name=ModUser;id=abc-123;mod=1 :moduser!moduser@moduser.tmi.twitch.tv PRIVMSG #somechannel :hello chat :wave:");
assert.strictEqual(m.author, "ModUser");
assert.strictEqual(m.text, "hello chat :wave:");
assert.strictEqual(m.id, "abc-123");
assert.strictEqual(m.priorityLabel, "版主");
assert.strictEqual(chat.parseTwitchIrcLine(":tmi.twitch.tv 001 justinfan12345 :Welcome"), null);
assert.strictEqual(chat.parseTwitchIrcLine("PING :tmi.twitch.tv"), null);

// --- 表情／連結保護 ---
const p = chat.protectTokens("見て https://example.com/a?b=1 :_party: 😀 @someone すごい");
assert.ok(!p.text.includes("https://"));
assert.ok(!p.text.includes("😀"));
assert.strictEqual(chat.restoreTokens(p.text, p.tokens), "見て https://example.com/a?b=1 :_party: 😀 @someone すごい");
assert.strictEqual(chat.isTranslatable("😀😀😀"), false);
assert.strictEqual(chat.isTranslatable("https://example.com"), false);
assert.strictEqual(chat.isTranslatable("12345"), false);   // 純數字
assert.strictEqual(chat.isTranslatable("www"), false);     // 刷屏語
assert.strictEqual(chat.isTranslatable("すごい"), true);

// --- 語系偵測與四版統一預設 ---
assert.strictEqual(chat.detectLang("這場直播太精彩了"), "zh-TW");
assert.strictEqual(chat.detectLang("这个直播太精彩了"), "zh-CN");
assert.strictEqual(chat.detectLang("すごい！ありがとう"), "ja");
assert.strictEqual(chat.detectLang("정말 재미있어요"), "ko");
assert.strictEqual(chat.detectLang("that was amazing, thank you"), "en");
assert.strictEqual(chat.detectLang("muchas gracias, es muy bueno"), "es");
assert.strictEqual(chat.detectLang("12345"), "unknown");
// 預設：已是繁中不翻、其他翻
assert.strictEqual(chat.shouldTranslate("這場直播太精彩了", { targetLang: "zh-TW" }).translate, false);
assert.strictEqual(chat.shouldTranslate("すごい！", { targetLang: "zh-TW" }).translate, true);
assert.strictEqual(chat.shouldTranslate("这个直播太精彩了", { targetLang: "zh-TW" }).translate, true); // 簡中翻繁中
assert.strictEqual(chat.shouldTranslate("hello everyone", { targetLang: "en" }).translate, false);
// 只翻選定語系
assert.strictEqual(chat.shouldTranslate("すごい！", { chatLangMode: "only-selected", chatLangs: ["en"] }).translate, false);
assert.strictEqual(chat.shouldTranslate("hello everyone", { chatLangMode: "only-selected", chatLangs: ["en"] }).translate, true);
// 全翻
assert.strictEqual(chat.shouldTranslate("這場直播太精彩了", { chatLangMode: "all" }).translate, true);
// 語系標籤
assert.strictEqual(chat.shouldTranslate("すごい！", {}).label, "日文");

// --- 管線：去重、重複合併計數、暫停 ---
let t = 1000000;
const pipe = chat.createPipeline({ queueMax: 5, perMinute: 3, now: () => t });
assert.strictEqual(pipe.enqueue({ id: "1", author: "a", text: "hello" }).status, "accepted");
assert.strictEqual(pipe.enqueue({ id: "1", author: "a", text: "hello" }).status, "duplicate");
let r = pipe.enqueue({ id: "2", author: "b", text: "hello" });
assert.strictEqual(r.status, "repeat"); assert.strictEqual(r.count, 2);
r = pipe.enqueue({ id: "3", author: "c", text: "HELLO" });
assert.strictEqual(r.status, "repeat"); assert.strictEqual(r.count, 3);
assert.strictEqual(pipe.stats.repeats, 2);
t += 31000; // 超過重複窗，同句視為新訊息
assert.strictEqual(pipe.enqueue({ id: "4", author: "d", text: "hello" }).status, "accepted");
pipe.setPaused(true);
assert.strictEqual(pipe.enqueue({ id: "5", author: "e", text: "paused msg" }).status, "paused");
assert.strictEqual(pipe.enqueue({ id: "6", author: "mod", text: "pinned info", priority: true }).status, "accepted"); // 優先訊息暫停時仍收
pipe.setPaused(false);

// --- 管線：佇列上限與優先擠掉 ---
const pipe2 = chat.createPipeline({ queueMax: 3, perMinute: 60, now: () => t });
pipe2.enqueue({ id: "a1", author: "a", text: "one" });
pipe2.enqueue({ id: "a2", author: "a", text: "two" });
pipe2.enqueue({ id: "a3", author: "a", text: "three" });
assert.strictEqual(pipe2.enqueue({ id: "a4", author: "a", text: "four" }).status, "dropped-queue");
assert.strictEqual(pipe2.enqueue({ id: "a5", author: "mod", text: "important", priority: true }).status, "accepted");
assert.strictEqual(pipe2.stats.droppedQueue, 2);

// --- 管線：熱門抽樣只翻最新、優先先行、預算 ---
const pipe3 = chat.createPipeline({ queueMax: 100, perMinute: 60, now: () => t });
for (let i = 0; i < 20; i++) pipe3.enqueue({ id: "h" + i, author: "u" + i, text: "msg number " + i });
pipe3.enqueue({ id: "hp", author: "mod", text: "mod announcement", priority: true });
let batch = pipe3.takeBatch(6);
assert.strictEqual(batch[0].text, "mod announcement");           // 優先先行
assert.strictEqual(batch.length, 6);
assert.strictEqual(batch[5].text, "msg number 19");              // 最新幾則
assert.strictEqual(batch.droppedSample.length, 15);              // 較舊抽樣丟棄
assert.strictEqual(pipe3.stats.droppedSample, 15);
assert.strictEqual(pipe3.queueLength(), 0);

// 冷門台：訊息少全翻、FIFO
const pipe4 = chat.createPipeline({ queueMax: 60, perMinute: 60, now: () => t });
pipe4.enqueue({ id: "c1", author: "a", text: "first" });
pipe4.enqueue({ id: "c2", author: "b", text: "second" });
batch = pipe4.takeBatch(6);
assert.deepStrictEqual(batch.map((x) => x.text), ["first", "second"]);
assert.strictEqual(batch.droppedSample.length, 0);

// 每分鐘預算：非優先受限、優先不受限
const pipe5 = chat.createPipeline({ queueMax: 60, perMinute: 2, now: () => t });
for (let i = 0; i < 4; i++) pipe5.enqueue({ id: "b" + i, author: "a", text: "budget " + i });
batch = pipe5.takeBatch(6);
assert.strictEqual(batch.length, 2);
pipe5.enqueue({ id: "bp", author: "mod", text: "urgent", priority: true });
batch = pipe5.takeBatch(6);
assert.ok(batch.some((x) => x.text === "urgent"));

// --- 翻譯快取 ---
let ct = 0;
const cache = chat.createTranslationCache({ ttlMs: 1000, now: () => ct });
cache.set("すごい", "好厲害");
assert.strictEqual(cache.get("すごい"), "好厲害");
ct = 2000;
assert.strictEqual(cache.get("すごい"), null);


// --- v0.5.0：時間戳解析（直播時鐘／重播影片時間戳） ---
const ytReplay = el("yt-live-chat-text-message-renderer", { id: "r1" }, [
  el("span", { id: "timestamp" }, [txt("1:23:45")]),
  el("span", { id: "author-name" }, [txt("@fan")]),
  el("span", { id: "message" }, [txt("ここ好き")])
]);
m = chat.parseYouTubeMessage(ytReplay);
assert.strictEqual(m.timeLabel, "1:23:45");
const twVod = el("div", { class: "chat-line__message" }, [
  el("span", { class: "chat-line__timestamp" }, [txt("0:12:34")]),
  el("span", { "data-a-target": "chat-message-username" }, [txt("viewer02")]),
  el("span", { "data-a-target": "chat-line-message-body" }, [txt("nice play")])
]);
m = chat.parseTwitchMessage(twVod);
assert.strictEqual(m.timeLabel, "0:12:34");
m = chat.parseTwitchIrcLine("@display-name=A;tmi-sent-ts=1734700000000 :a!a@a.tmi.twitch.tv PRIVMSG #c :hi there");
assert.ok(/^\d{2}:\d{2}$/.test(m.timeLabel));

// --- v0.5.0：聊天三狀態判定 ---
let st = chat.detectChatState({ platform: "youtube", pathname: "/watch", isWatchPage: true, isLive: true, hasChat: true });
assert.strictEqual(st.state, "live"); assert.strictEqual(st.canSend, true);
st = chat.detectChatState({ platform: "youtube", pathname: "/watch", isWatchPage: true, hasReplay: true, hasChat: true });
assert.strictEqual(st.state, "replay"); assert.strictEqual(st.canSend, false); assert.strictEqual(st.canIrcFallback, false);
st = chat.detectChatState({ platform: "youtube", pathname: "/watch", isWatchPage: true, hasChat: true });
assert.strictEqual(st.state, "replay"); // 已結束直播仍有聊天欄 = 重播
st = chat.detectChatState({ platform: "youtube", pathname: "/watch", isWatchPage: true });
assert.strictEqual(st.state, "none");
st = chat.detectChatState({ platform: "youtube", pathname: "/watch", isWatchPage: true, chatDisabled: true, hasChat: true });
assert.strictEqual(st.state, "none");
st = chat.detectChatState({ platform: "twitch", pathname: "/somechannel", isChannelPage: true, isLive: true, hasChat: true });
assert.strictEqual(st.state, "live"); assert.strictEqual(st.canIrcFallback, true);
st = chat.detectChatState({ platform: "twitch", pathname: "/videos/123456", hasChat: true });
assert.strictEqual(st.state, "replay"); assert.strictEqual(st.canIrcFallback, false); // IRC 不適用重播
st = chat.detectChatState({ platform: "twitch", pathname: "/videos/123456" });
assert.strictEqual(st.state, "none");
st = chat.detectChatState({ platform: "twitch", pathname: "/somechannel", isChannelPage: true });
assert.strictEqual(st.state, "none");

// --- v0.5.0：免金鑰搜尋網址與結果解析 ---
assert.ok(chat.buildSearchUrl("youtube", "歌枠", true).includes("sp=EgJAAQ%3D%3D"));
assert.ok(!chat.buildSearchUrl("youtube", "歌枠", false).includes("sp="));
assert.strictEqual(chat.buildSearchUrl("twitch", "valorant", true), "https://www.twitch.tv/search?term=valorant");
assert.strictEqual(chat.buildSearchUrl("youtube", "  ", true), "");
let results = chat.parseSearchItems("youtube", [
  { href: "/watch?v=live1", title: "直播中歌枠", badge: "直播中" },
  { href: "/watch?v=vod1", title: "昨天的存檔", badge: "" },
  { href: "/watch?v=live1", title: "重複", badge: "LIVE" },
  { href: "", title: "無連結", badge: "直播中" },
  { href: "/watch?v=x", title: "", badge: "直播中" }
], true);
assert.strictEqual(results.length, 1);
assert.strictEqual(results[0].kind, "live");
results = chat.parseSearchItems("twitch", [
  { href: "/videos/999", title: "VOD 存檔", badge: "" },
  { href: "/somechannel", title: "頻道頁", badge: "LIVE" }
], false);
assert.strictEqual(results[0].kind, "vod");
assert.strictEqual(results[0].kindLabel, "存檔（聊天重播）");
assert.strictEqual(results[1].kind, "live");

// --- v0.5.0：發言填框（fixture 根物件，選擇器對照表） ---
function fakeRoot(map) {
  return { querySelector: (sel) => map[sel] || null };
}
let clicked = 0;
const twInput = { tagName: "TEXTAREA", value: "", focus() {}, dispatchEvent() { return true; } };
const twBtn = { tagName: "BUTTON", disabled: false, click() { clicked += 1; } };
let fr = chat.fillAndMaybeSend(fakeRoot({
  'textarea[data-a-target="chat-input"]': twInput,
  'button[data-a-target="chat-send-button"]': twBtn
}), "twitch", "こんばんは！", true);
assert.strictEqual(fr.ok, true); assert.strictEqual(fr.stage, "sent");
assert.strictEqual(twInput.value, "こんばんは！"); assert.strictEqual(clicked, 1);
// 只填入不送
fr = chat.fillAndMaybeSend(fakeRoot({
  'textarea[data-a-target="chat-input"]': twInput,
  'button[data-a-target="chat-send-button"]': twBtn
}), "twitch", "ありがとう", false);
assert.strictEqual(fr.stage, "filled"); assert.strictEqual(clicked, 1);
// YouTube contenteditable
const ytInput = { tagName: "DIV", textContent: "", focus() {}, dispatchEvent() { return true; } };
const ytBtn = { tagName: "BUTTON", disabled: false, click() { clicked += 1; } };
fr = chat.fillAndMaybeSend(fakeRoot({
  'yt-live-chat-message-input-renderer #input[contenteditable]': ytInput,
  'yt-live-chat-message-input-renderer #send-button button': ytBtn
}), "youtube", "すごい！", true);
assert.strictEqual(fr.ok, true); assert.strictEqual(ytInput.textContent, "すごい！");
// 找不到輸入框（未登入／聊天未開）：明講下一步、不假裝送出
fr = chat.fillAndMaybeSend(fakeRoot({}), "youtube", "hello", true);
assert.strictEqual(fr.ok, false); assert.strictEqual(fr.stage, "no-input");
assert.ok(fr.error.includes("登入"));
// 有輸入框無送出按鈕：已填入但明講自行送出
fr = chat.fillAndMaybeSend(fakeRoot({
  'textarea[data-a-target="chat-input"]': { tagName: "TEXTAREA", value: "", focus() {}, dispatchEvent() { return true; } }
}), "twitch", "hi", true);
assert.strictEqual(fr.ok, false); assert.strictEqual(fr.stage, "no-send-button");
// 空譯文不送
fr = chat.fillAndMaybeSend(fakeRoot({}), "twitch", "  ", true);
assert.strictEqual(fr.stage, "empty");

console.log("extension chat tests OK");
