// node tests/test_login.js — v0.7.6 登入入口不死按鈕 fixture
"use strict";
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const read = (f) => fs.readFileSync(path.join(__dirname, "..", f), "utf8");

// Firefox browser.* sendMessage 回 promise 不觸發 callback：所有 send 包裝
// 都必須同時接 promise 與 callback，並有逾時，避免按鈕永遠等待看似沒反應。
for (const f of ["options.js", "popup.js", "app.js", "chat.js", "content.js", "comments.js"]) {
  const src = read(f);
  assert.ok(src.includes("p.then(wrap"), f + " send 需接 promise 回應");
  assert.ok(src.includes("插件背景逾時無回應"), f + " send 需有逾時說明");
  assert.ok(!/sendMessage\(msg,res\)/.test(src), f + " 不可只靠 callback");
}

const optionsHtml = read("options.html");
const optionsJs = read("options.js");
// Twitch 裝置碼登入：未填 Client ID 先白話引導、授權連結可點、登出不 disabled
assert.ok(optionsHtml.includes('id="twitchLogin"'));
assert.ok(optionsJs.includes("還不能登入：Client ID 未填或格式不對"));
assert.ok(optionsJs.includes("點此開啟 Twitch 授權頁"));
assert.ok(optionsJs.includes("瀏覽器擋下自動開頁"));
assert.ok(!optionsJs.includes('$("twitchLogout").disabled=!st.loggedIn'));
assert.ok(optionsJs.includes("目前尚未官方登入 Twitch，沒有可登出的 token"));
// YouTube/Bilibili 未實作明示＋開官方頁備援
assert.ok(optionsHtml.includes('id="ytLoginBtn"'));
assert.ok(optionsHtml.includes('id="biliLoginBtn"'));
assert.ok(optionsHtml.includes("未實作"));
assert.ok(optionsJs.includes("插件未實作 Google OAuth 登入"));
assert.ok(optionsJs.includes("https://passport.bilibili.com/login"));
assert.ok(optionsJs.includes("不讀取/外傳 SESSDATA Cookie"));

// popup 直達 Twitch 登入設定
assert.ok(read("popup.html").includes('id="twitchLoginSettings"'));
assert.ok(read("popup.js").includes("options.html\")+\"#twitch\""));

// 聊天填框發言：按鈕不 disabled，無預覽點擊給說明
const chat = read("chat.js");
assert.ok(!chat.includes('id="ailt-send-btn" disabled'));
assert.ok(!chat.includes('id="ailt-fill-btn" disabled'));
assert.ok(!chat.includes('id="ailt-copy-btn" disabled'));
assert.ok(chat.includes("請先翻譯預覽，確認後再送出"));
assert.ok(chat.includes("請先輸入中文並按「翻譯預覽」"));

console.log("test_login: all passed");
