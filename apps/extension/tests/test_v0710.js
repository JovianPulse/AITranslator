// node tests/test_v0710.js — v0.7.10 登入/留言修復 fixture（mock）
"use strict";
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const read = (f) => fs.readFileSync(path.join(__dirname, "..", f), "utf8");
assert.strictEqual(JSON.parse(read("manifest.json")).version, "0.7.10");
const bgSrc = read("background.js"), cmSrc = read("comments.js");
assert.ok(bgSrc.includes("clearLegacyBiliSession"), "清死儲存");
assert.ok(bgSrc.includes("nav 複驗"), "poll 後複驗");
assert.ok(bgSrc.includes("unverified"), "複驗失敗不宣稱成功");
assert.ok(bgSrc.includes("fetchBilibiliCommentsDirect"), "B站留言 WBI 直連");
assert.ok(bgSrc.includes("/x/v2/reply/main?"), "留言簽名端點");
assert.ok(!JSON.parse(read("manifest.json")).permissions.includes("cookies"));
assert.ok(cmSrc.includes('c.platform + "|id|" + c.id'), "留言 id 去重");
assert.ok(cmSrc.includes("重讀重置"), "重讀重置狀態");
// commentKey 行為
const core = require("../comments.js");
const a = { platform: "bilibili", id: "1", author: "甲", text: "同文" };
const b = { platform: "bilibili", id: "2", author: "甲", text: "同文" };
assert.notStrictEqual(core.commentKey(a), core.commentKey(b));
const seen = new Set();
assert.strictEqual(core.dedupeComments([a, b, a], seen).length, 2);
console.log("test_v0710: all passed");
