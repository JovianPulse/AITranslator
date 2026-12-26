// node tests/test_v075.js — v0.7.5 全螢幕字幕疊加/登入提示/延遲標示
"use strict";
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const read = (f) => fs.readFileSync(path.join(__dirname, "..", f), "utf8");
const manifest = JSON.parse(read("manifest.json"));
assert.strictEqual(manifest.version, "0.7.10");

const content = read("content.js");
// 字幕疊加+浮動按鈕進全螢幕元素（先前只有聊天面板有，字幕全螢幕消失）
assert.ok(content.includes("fullscreenchange"));
assert.ok(content.includes("applyFullscreen"));
assert.ok(content.includes("fsEl.appendChild(el)"));
assert.ok(content.includes('tagName !== "VIDEO"'));
assert.ok(content.includes("影片本身全螢幕，翻譯字幕疊加無法顯示"));
// 延遲標示誠實：後端處理延遲不含切塊等待
assert.ok(content.includes("後端處理延遲約"));
assert.ok(content.includes("不含切塊等待"));

const chat = read("chat.js");
assert.ok(chat.includes("chatBtn.parentElement !== host")); // 聊按鈕跟著進全螢幕

const bili = require("../bilibili.js");
assert.ok(bili.LOGIN_BOUNDARY.includes("登入提示"));
assert.ok(bili.LOGIN_BOUNDARY.includes("關閉提示繼續匿名觀看"));
assert.ok(bili.LOGIN_BOUNDARY.includes("不代登入"));
console.log("test_v075: all passed");
