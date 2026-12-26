// node tests/test_v078.js — v0.7.8 說明文案精簡（功能/入口不刪、浮動鈕位置不回退）
"use strict";
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const read = (f) => fs.readFileSync(path.join(__dirname, "..", f), "utf8");
const manifest = JSON.parse(read("manifest.json"));
assert.strictEqual(manifest.version, "0.7.10");
assert.ok(manifest.description.length < 120, "manifest description too long");
assert.ok(manifest.description.includes("不能連 Muse"));
assert.ok(manifest.description.includes("非官方文件端點"));

const popup = read("popup.html");
const options = read("options.html");
const chat = read("chat.js");
const comments = read("comments.js");
const content = read("content.js");
const css = read("content.css");

// 精簡後一句白話，必要邊界各一句保留
for (const k of ["雙軌精修（需 Index 範本＋Windows 本地版",
                 "不讀 Cookie、不繞地區／會員限制"]) {
  assert.ok(popup.includes(k), "popup missing " + k);
}
for (const k of ["不能連 Muse", "未實作 OAuth", "非官方文件端點",
                 "官方登入 5 步", "Windows 本地版"]) {
  assert.ok(options.includes(k), "options missing " + k);
}
assert.ok(chat.includes("預覽確認後填入頁面聊天框送出"));
assert.ok(comments.includes("不讀 Cookie、不自動發言"));
assert.ok(content.includes("程式無法鎖定畫質"));

// 舊長文不再出現
for (const bad of ["搜尋三路、來源明講", "借你已登入的頁面聊天輸入框送出，不需 OAuth",
                   "讀官方頁面留言 DOM，捲動載入的新留言自動補翻；排序跟隨頁面",
                   "畫質：播放到一半畫質突然變差"]) {
  assert.ok(!chat.includes(bad) && !comments.includes(bad) && !content.includes(bad),
            "long copy remains: " + bad);
}

// 入口與浮動鈕右側中段不回退擋四角
for (const k of ["#ailt-toggle{bottom:calc(50% - 126px)",
                 "#ailt-playback-btn{bottom:calc(50% + 82px)"]) {
  assert.ok(css.includes(k), "css missing " + k);
}
for (const k of ['id="ailt-search-q"', 'id="ailt-compose"', "聊天統計"]) {
  assert.ok(chat.includes(k), "chat entry missing " + k);
}
console.log("test_v078: all passed");
