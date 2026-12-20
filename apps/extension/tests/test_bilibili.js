// node tests/test_bilibili.js — Bilibili fixture 測試（不連網）
"use strict";
const assert = require("assert");
const crypto = require("crypto");
const b = require("../bilibili.js");

// MD5 對照 Node crypto（含中文與長字串）
for (const s of ["", "abc", "初音ミク keyword=1&wts=2", "x".repeat(200),
"search_type=video&keyword=test&page=1"]) {
assert.strictEqual(b.md5(s), crypto.createHash("md5").update(s).digest("hex"));
}
// WBI 簽名：參數排序、特殊字元去除、w_rid 可重算驗證
const img = "7cd084941338484aae1ad9425b84077c";
const sub = "4932caff0ff746eab6f01bf08b70ac45";
assert.strictEqual(b.wbiKeyFromUrl("https://i0.hdslb.com/bfs/wbi/" + img + ".png"), img);
assert.strictEqual(b.getMixinKey(img, sub).length, 32);
const qs = b.encWbi({ search_type: "video", keyword: "a'b(c)*!", page: 1, order: "totalrank"},
img, sub, 1702204169);
assert.ok(qs.includes("keyword=abc"), qs);
assert.ok(qs.includes("wts=1702204169"), qs);
const unsigned = qs.replace(/&w_rid=[0-9a-f]{32}$/, "");
assert.strictEqual(qs.slice(-32), b.md5(unsigned + b.getMixinKey(img, sub)));

// 連結解析 BV/av/多P/ep/ss/md/直播/b23
assert.deepStrictEqual(
(({ kind, id, page, url}) => ({ kind, id, page, url}))(
b.parseBilibiliUrl("https://www.bilibili.com/video/BV1GJ411x7h7?p=3")),
{ kind: "video", id: "BV1GJ411x7h7", page: 3,
url: "https://www.bilibili.com/video/BV1GJ411x7h7?p=3"});
assert.strictEqual(b.parseBilibiliUrl("BV1GJ411x7h7").kind, "video");
assert.strictEqual(b.parseBilibiliUrl("https://www.bilibili.com/video/av170001").id, "av170001");
assert.strictEqual(b.parseBilibiliUrl("https://www.bilibili.com/bangumi/play/ep12345").kind, "ep");
assert.strictEqual(b.parseBilibiliUrl("https://www.bilibili.com/bangumi/play/ss6789").kind, "ss");
assert.strictEqual(b.parseBilibiliUrl("https://www.bilibili.com/bangumi/media/md28229857").kind, "md");
assert.strictEqual(b.parseBilibiliUrl("https://live.bilibili.com/8558226").kind, "live");
assert.strictEqual(b.parseBilibiliUrl("https://b23.tv/abc123").kind, "short");
assert.strictEqual(b.parseBilibiliUrl("https://example.com/video/BV1GJ411x7h7").kind, "video");
assert.strictEqual(b.parseBilibiliUrl("not a link"), null);
assert.ok(b.isBilibiliHost("live.bilibili.com"));
assert.ok(!b.isBilibiliHost("evilbilibili.com"));

// 搜尋結果解析（fixture 仿真實 API 欄位）
const vids = b.parseSearchResults("video", { result: [
{ title: '<em class="keyword">初音ミク</em> 投稿', bvid: "BV1omUGzBEZG",
author: "佐倉流星_official", play: 42182, duration: "3:45", cate_name: "音樂"},
{ title: "付費影片", bvid: "BV1xxxxxxxxx", is_pay: 1},
{ title: "無連結應略過"}]});
assert.strictEqual(vids.length, 2);
assert.strictEqual(vids[0].title, "初音ミク 投稿");
assert.strictEqual(vids[0].url, "https://www.bilibili.com/video/BV1omUGzBEZG");
assert.ok(vids[0].meta.includes("播放 4.2 萬"));
assert.ok(vids[1].meta.includes("付費內容（不繞過）"));
const lives = b.parseSearchResults("live_room", { result: [
{ title: "直播標題", roomid: 8558226, uname: "主播", live_status: 1, online: 1234, cate_name: "原神"},
{ title: "未開播", roomid: 111, live_status: 0, online: 0}]});
assert.strictEqual(lives[0].url, "https://live.bilibili.com/8558226");
assert.ok(lives[0].meta.includes("🔴直播中"));
assert.ok(lives[1].meta.includes("未開播"));
const bangumi = b.parseSearchResults("media_bangumi", { result: [
{ title: "葬送的芙莉蓮", season_id: 12345, url: "//www.bilibili.com/bangumi/play/ss12345",
areas: "日本", styles: "奇幻", index_show: "全28話"}]});
assert.strictEqual(bangumi[0].kind, "ss");
assert.strictEqual(bangumi[0].url, "https://www.bilibili.com/bangumi/play/ss12345");

// 412/風控分類明示不繞過
assert.ok(/風控/.test(b.classifyBilibiliError(412, null, "")));
assert.ok(/不偽造指紋、不繞風控/.test(b.classifyBilibiliError(200, -352, "")));
assert.ok(/放慢/.test(b.classifyBilibiliError(200, -799, "")));
assert.strictEqual(b.searchPageUrl("live_room", "原神"),
"https://search.bilibili.com/live?keyword=" + encodeURIComponent("原神"));

// 彈幕不誤認字幕
assert.strictEqual(b.pickCaptionText([
{ text: "彈幕內容", className: "bpx-player-dm", inDanmaku: true},
{ text: "另一條彈幕", className: "danmaku-item"},
{ text: "官方字幕一句", className: "bpx-player-subtitle-panel-text"}]),
"官方字幕一句");
assert.strictEqual(b.pickCaptionText([
{ text: "只有彈幕", className: "bilibili-player-video-danmaku"}]), "");
assert.ok(b.isDanmakuClass("bpx-player-row-dm-wrap"));
assert.ok(!b.isDanmakuClass("bpx-player-subtitle-panel-text"));
assert.ok(/SESSDATA/.test(b.LOGIN_BOUNDARY));

// background bilibiliSearch（mock fetch：nav + 搜尋 + 412 + 連結辨識）
let listener = null;
const store = { settings: { backend: "none"}};
global.chrome = {
storage: { local: {
get: async (key) => typeof key === "string"? { [key]: store[key]}: Object.assign({}, store),
set: async (obj) => { Object.assign(store, obj);},
remove: async (keys) => { for (const k of [].concat(keys)) delete store[k];}
}},
runtime: { onMessage: { addListener: (fn) => { listener = fn;}}}
};
require("../background.js");
function send(msg) { return new Promise((resolve) => listener(msg, {}, resolve));}
(async () => {
const seen = [];
global.fetch = async (url, opts) => {
seen.push({ url: String(url), credentials: opts && opts.credentials});
if (String(url).includes("/x/web-interface/nav"))
return { ok: true, status: 200, text: async () => JSON.stringify(
{ code: -101, message: "账号未登录", data: { isLogin: false, wbi_img: {
img_url: "https://i0.hdslb.com/bfs/wbi/" + img + ".png",
sub_url: "https://i0.hdslb.com/bfs/wbi/" + sub + ".png"}}})};
if (String(url).includes("keyword=blocked"))
return { ok: false, status: 412, text: async () => "<html>412</html>"};
if (String(url).includes("/wbi/search/type"))
return { ok: true, status: 200, text: async () => JSON.stringify(
{ code: 0, data: { page: 1, numPages: 3, result: [
{ title: "結果一", bvid: "BV1GJ411x7h7", author: "UP", play: 100}]}})};
throw new Error("unexpected fetch " + url);
};
let r = await send({ type: "bilibiliSearch", keyword: "初音ミク",
searchType: "video", order: "click", page: 1});
assert.strictEqual(r.ok, true);
assert.strictEqual(r.results[0].id, "BV1GJ411x7h7");
assert.strictEqual(r.hasNext, true);
assert.ok(seen.every((x) => x.credentials === "omit"), "不得帶 Cookie");
assert.ok(seen.some((x) => x.url.includes("w_rid=")), "須 WBI 簽名");
// 412 明示 + 備援，不假結果
r = await send({ type: "bilibiliSearch", keyword: "blocked", searchType: "video"});
assert.strictEqual(r.ok, false);
assert.ok(/風控/.test(r.error));
assert.strictEqual(r.canFallback, true);
assert.ok(r.fallbackUrl.startsWith("https://search.bilibili.com/video"));
assert.ok(!r.results);
// 貼連結直接辨識，不送搜尋
const before = seen.length;
r = await send({ type: "bilibiliSearch", keyword: "https://www.bilibili.com/video/BV1GJ411x7h7?p=2"});
assert.strictEqual(r.ok, true);
assert.strictEqual(r.source, "link");
assert.strictEqual(seen.length, before);
// b23 解析（mock redirect 後 url）
global.fetch = async () => ({ url: "https://www.bilibili.com/video/BV1GJ411x7h7/"});
r = await send({ type: "bilibiliResolve", url: "https://b23.tv/abc123"});
assert.strictEqual(r.ok, true);
assert.strictEqual(r.parsed.id, "BV1GJ411x7h7");

console.log("extension bilibili tests OK");
process.exit(0);
})().catch((e) => { console.error(e); process.exit(1);});

// v0.7.4 播放狀態/嵌入組法/錯誤頁/無聲把關（複現 BV19AngzXEaF：
// 官方頁可播、view 正常，缺 aid/cid/isOutside/p 的嵌入進錯誤頁）
assert.strictEqual(
  b.embedUrl({ kind: "video", id: "BV19AngzXEaF", aid: 115270228117861,
               cid: 32650169373, page: 1 }, { danmaku: false }),
  "https://player.bilibili.com/player.html?isOutside=true" +
  "&aid=115270228117861&bvid=BV19AngzXEaF&cid=32650169373&p=1" +
  "&danmaku=0&autoplay=0");
assert.ok(b.embedUrl({ kind: "ss", id: "2161", episodeId: 47079 })
  .includes("episodeId=47079&seasonId=2161"));
const parsedPlayer = b.parseBilibiliUrl(
  "https://player.bilibili.com/player.html?isOutside=true&aid=115270228117861" +
  "&bvid=BV19AngzXEaF&cid=32650169373&p=1");
assert.strictEqual(parsedPlayer.id, "BV19AngzXEaF");
assert.strictEqual(parsedPlayer.cid, "32650169373");
assert.strictEqual(parsedPlayer.aid, "115270228117861");
assert.strictEqual(b.playbackStatus({ kind: "video", code: 0,
  state: 0, rights: { pay: 0 } }).level, "ok");
assert.strictEqual(b.playbackStatus({ code: -404, message: "啥都木有" }).level,
  "blocked");
assert.strictEqual(b.playbackStatus({ code: -403 }).category, "region_or_pay");
assert.strictEqual(b.playbackStatus({ kind: "ss", code: 0,
  hasEpisode: false }).level, "blocked");
assert.strictEqual(b.playbackStatus({ kind: "bangumi", code: 0,
  rights: { area_limit: 1 }, badge: "会员", hasEpisode: true }).level, "warn");
assert.ok(b.detectPlaybackErrorText(
  "非常抱歉，本视频可能由于以下原因导致无法正常播放：视频链接失效"));
assert.ok(!b.detectPlaybackErrorText("我玩了最有趣的解谜益智游戏！结果！？"));
assert.strictEqual(b.chunkHasSpeech(0), false);
assert.strictEqual(b.chunkHasSpeech(1), false);
assert.strictEqual(b.chunkHasSpeech(2), true);
console.log("extension bilibili v0.7.4 tests OK");
assert.strictEqual(b.playbackStatus({ kind: "video", code: 0, embed: true,
  rights: { no_reprint: 1 } }).category, "no_reprint");
assert.strictEqual(b.playbackStatus({ kind: "video", code: 0,
  rights: { no_reprint: 1 } }).level, "warn"); // 開官方頁可播不擋
