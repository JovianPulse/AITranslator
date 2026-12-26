// node tests/test_comments.js — v0.7.6 影片留言讀取＋翻譯 fixture
"use strict";
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const read = (f) => fs.readFileSync(path.join(__dirname, "..", f), "utf8");

const manifest = JSON.parse(read("manifest.json"));
assert.strictEqual(manifest.version, "0.7.10");
assert.ok(manifest.content_scripts[0].js.includes("comments.js"));
assert.ok(manifest.description.includes("影片留言讀取＋翻譯"));

// 最小 DOM stub：selector -> 元素映射
function el(text, map, attrs) {
  return {
    nodeType: 1, tagName: "DIV",
    childNodes: text ? [{ nodeType: 3, textContent: text }] : [],
    _map: map || {}, _attrs: attrs || {},
    querySelector(sel) { return this._map[sel] || null; },
    querySelectorAll(sel) {
      const v = this._map[sel];
      return v ? (Array.isArray(v) ? v : [v]) : [];
    },
    getAttribute(name) { return this._attrs[name] || ""; }
  };
}

const c = require("../comments.js");

// YouTube DOM 解析：作者/時間/按讚/置頂/回覆數
const ytBody = el("", {
  "#author-text": el("@taro"),
  "#content-text": el("すごい動画でした！"),
  ".published-time-text": el("2 days ago"),
  "#vote-count-middle": el("1.2K"),
  "#pinned-comment-badge": el("Pinned by channel")
});
const ytThread = el("", {
  "ytd-comment-view-model": ytBody,
  "#more-replies button": el("34 replies")
});
const yt = c.parseYouTubeComment(ytThread);
assert.strictEqual(yt.author, "@taro");
assert.strictEqual(yt.text, "すごい動画でした！");
assert.strictEqual(yt.timeLabel, "2 days ago");
assert.strictEqual(yt.likeLabel, "1.2K");
assert.strictEqual(yt.pinned, true);
assert.strictEqual(yt.replyLabel, "34 則回覆");
assert.strictEqual(c.parseYouTubeComment(el("", {})), null);

// Bilibili DOM 解析
const biliEl = el("", {
  ".user-name": el("小明"),
  ".reply-content": el("这个视频太好了"),
  ".reply-time": el("2026-12-20"),
  ".like-count": el("128"),
  ".view-more": el("共 5 条回复")
});
const bili = c.parseBilibiliComment(biliEl);
assert.strictEqual(bili.author, "小明");
assert.strictEqual(bili.text, "这个视频太好了");
assert.strictEqual(bili.likeLabel, "128");
assert.strictEqual(bili.replyLabel, "5 則回覆");

// 狀態：Twitch 不適用 / 留言關閉 / 非影片頁 / 正常
assert.strictEqual(c.detectCommentsState({ platform: "twitch", pathname: "/videos/1" }).state, "not-applicable");
assert.strictEqual(c.detectCommentsState({ platform: "youtube", pathname: "/watch", pageText: "Comments are turned off" }).state, "closed");
assert.strictEqual(c.detectCommentsState({ platform: "bilibili", pathname: "/video/BV1xx", pageText: "评论已关闭" }).state, "closed");
assert.strictEqual(c.detectCommentsState({ platform: "youtube", pathname: "/" }).state, "not-video");
assert.strictEqual(c.detectCommentsState({ platform: "bilibili", pathname: "/video/BV1xx", pageText: "" }).state, "applicable");

// 排序明示跟隨頁面
assert.ok(c.detectSortLabel("youtube", "熱門留言").includes("熱門"));
assert.ok(c.detectSortLabel("youtube", "最新留言").includes("最新"));
assert.ok(c.detectSortLabel("bilibili", "最热").includes("熱門"));
assert.ok(c.detectSortLabel("bilibili", "").includes("跟隨頁面排序"));

// 去重
const seen = new Set();
const fresh = c.dedupeComments([yt, yt, bili], seen);
assert.strictEqual(fresh.length, 2);
assert.strictEqual(c.dedupeComments([yt], seen).length, 0);

// 是否需翻譯：繁中不翻、簡中/日文/英文翻
assert.strictEqual(c.needsTranslation("這個影片太好了，謝謝分享", "zh-TW"), false);
assert.strictEqual(c.needsTranslation("这个视频太好了", "zh-TW"), true);
assert.strictEqual(c.needsTranslation("すごい動画でした", "zh-TW"), true);
assert.strictEqual(c.needsTranslation("Great video, thanks!", "zh-TW"), true);

// 背景備援解析（Innertube entity + 舊 renderer + B站 reply API）
global.chrome = {
  storage: { local: { get: async () => ({}), set: async () => {}, remove: async () => {} } },
  runtime: { onMessage: { addListener: () => {} } }
};
const bg = require("../background.js");
const inner = bg.parseInnertubeComments({ frameworkUpdates: { entityBatchUpdate: { mutations: [
  { payload: { commentEntityPayload: {
      properties: { commentId: "c1", content: { content: "Nice video" }, publishedTime: "1 day ago" },
      author: { displayName: "@ann" }, toolbar: { likeCountNotliked: "42", replyCount: "3" } } } },
  { commentRenderer: { commentId: "c2", authorText: { simpleText: "@bob" },
      contentText: { runs: [{ text: "ありがとう" }] },
      publishedTimeText: { simpleText: "2 days ago" }, voteCount: { simpleText: "7" },
      replyCount: 0, pinnedCommentBadge: {} } }
] } } });
assert.strictEqual(inner.length, 2);
assert.strictEqual(inner[0].author, "@ann");
assert.strictEqual(inner[0].likeLabel, "42");
assert.strictEqual(inner[1].pinned, true);

const initial = bg.extractYtInitialData(
  'var ytInitialData = {"a":"} not end","contents":[]}; var x=1;');
assert.strictEqual(initial.a, "} not end");
const token = bg.findCommentsContinuation({ contents: [
  { itemSectionRenderer: { targetId: "comments-section",
      contents: [{ continuationItemRenderer: { continuationEndpoint:
        { continuationCommand: { token: "TOK123" } } } }] } } ] });
assert.strictEqual(token, "TOK123");

const replies = bg.parseBiliReplyApi({ data: {
  top: { upper: { rpid: 1, member: { uname: "UP主" },
    content: { message: "置顶评论" }, ctime: 1766000000, like: 99, rcount: 2 } },
  replies: [{ rpid: 2, member: { uname: "小红" },
    content: { message: "好看" }, ctime: 1766100000, like: 5, rcount: 0 }]
} });
assert.strictEqual(replies.length, 2);
assert.strictEqual(replies[0].pinned, true);
assert.strictEqual(replies[0].author, "UP主");
assert.strictEqual(replies[1].likeLabel, "5");

// 介面接線：面板/節流/備援/不自動發言文案
const src = read("comments.js");
assert.ok(src.includes("MutationObserver"));
assert.ok(src.includes("commentsFetch"));
assert.ok(src.includes("不讀 Cookie、不自動發言"));
assert.ok(src.includes("只顯示原文"));
const bgSrc = read("background.js");
assert.ok(bgSrc.includes("/api/extension/comments"));
assert.ok(bgSrc.includes("youtubei/v1/next"));
assert.ok(bgSrc.includes('purpose === "comment"'));

console.log("test_comments: all passed");
