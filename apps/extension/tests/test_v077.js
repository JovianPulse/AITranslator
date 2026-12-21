// node tests/test_v077.js — v0.7.7 疊加不壓四角＋聊天捲動＋播放設定＋減雜
"use strict";
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const read = (f) => fs.readFileSync(path.join(__dirname, "..", f), "utf8");
const manifest = JSON.parse(read("manifest.json"));
assert.strictEqual(manifest.version, "0.7.7");

const css = read("content.css");
const content = read("content.js");
const chat = read("chat.js");
const comments = read("comments.js");
const popup = read("popup.html");

// 浮動按鈕右側中段、44px 一致，不再右下直排壓角落
for (const bad of ["bottom:22%", "bottom:calc(22%", "width:52px;height:52px",
                   "top:12px;bottom:auto"]) {
  assert.ok(!css.includes(bad), "old corner positioning remains: " + bad);
}
for (const k of ["#ailt-toggle{bottom:calc(50% - 126px)",
                 "#ailt-chat-btn{bottom:calc(50% - 74px)",
                 "#ailt-history-btn{bottom:calc(50% - 22px)",
                 "#ailt-comments-btn{bottom:calc(50% + 30px)",
                 "#ailt-playback-btn{bottom:calc(50% + 82px)",
                 "width:44px;height:44px",
                 "@media(max-height:440px)",
                 "bottom:max(12%,72px)",
                 "#ailt-chat-panel.ailt-fs{position:fixed;right:64px;top:72px",
                 "#ailt-comments-panel.ailt-fs{position:fixed;right:64px;top:72px",
                 "overscroll-behavior:contain"]) {
  assert.ok(css.includes(k), "css missing " + k);
}

// 播放設定面板：能控制才啟用、CC/畫質誠實說明
for (const k of ['playbackBtn.id = "ailt-playback-btn"',
                 'playbackPanel.id = "ailt-playback-panel"',
                 "buildPlaybackUI", "refreshPlaybackPanel",
                 "v.playbackRate = parseFloat", "v.volume =",
                 "v.muted = !v.muted", "toggleSubtitleOverlay",
                 "找不到可控制的影片元素", "不假裝能調",
                 "官方字幕（CC）", "aria-pressed",
                 "自動畫質依即時網速降檔", "設定齒輪手動選較高畫質",
                 "程式無法強制鎖定畫質", "指定畫質 API 已棄用",
                 "目前影片解析度：", "讀不到，不假造數字",
                 "翻面：插件在官方頁面不提供翻面",
                 "requestFullscreen"]) {
  assert.ok(content.includes(k), "content missing " + k);
}
// 播放鈕/面板跟著進全螢幕
assert.ok(content.includes("playbackBtn, playbackPanel"));
// 插件無自家全螢幕/翻面按鈕（只有播放設定面板的全螢幕入口）
assert.ok(!content.includes("fsFlip") && !chat.includes("fsFlip"));

// 聊天捲動：新訊息計數、不強制跳底、歷史保留、統計收合
for (const k of ["pendingNew", "updateLatestBtn",
                 "回到底部（\" + pendingNew + \"則新訊息）",
                 "children.length > 150",
                 "重播 seek 重新對齊不強制跳底",
                 'id="ailt-chat-stats"', "聊天統計",
                 "狀態列只留一行摘要"]) {
  assert.ok(chat.includes(k), "chat missing " + k);
}
assert.ok(!chat.includes("回到最新"));
// seek reset 不再強制 follow=true（該函式段內）
const seekSeg = chat.slice(chat.indexOf("function resetForSeek"),
                           chat.indexOf("function watchVideoSeek"));
assert.ok(!seekSeg.includes("follow = true"), "resetForSeek forces follow");

// 留言按鈕/面板跟著進全螢幕
assert.ok(comments.includes("applyFullscreen"));
assert.ok(comments.includes("ailt-fs"));

// popup 減雜：長說明收合
assert.ok(popup.includes("<summary>搜尋三路說明</summary>"));
assert.ok(popup.includes("<summary>Bilibili 搜尋/字幕說明</summary>"));

console.log("test_v077: all passed");
