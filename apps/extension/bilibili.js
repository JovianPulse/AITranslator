// 愛翻譯（AI 翻譯） — Bilibili 共用模組（v0.7.0）
// 自寫最小 WBI 簽名（不用 GPL 函式庫）；不讀取/外傳 SESSDATA Cookie、
// 不要求使用者貼 Cookie、不繞 DRM/地區/會員/付費/風控、不偽造指紋。
// 搜尋關鍵字會送到 Bilibili（api.bilibili.com），UI 須明示。
// 頁面本身已登入時，只用頁面顯示內容（字幕 DOM／播放音訊）。
"use strict";
(function (root) {
  // ---------- MD5（自寫標準演算法實作，供 WBI w_rid） ----------
  function md5(input) {
    const S = [7,12,17,22,7,12,17,22,7,12,17,22,7,12,17,22,
               5,9,14,20,5,9,14,20,5,9,14,20,5,9,14,20,
               4,11,16,23,4,11,16,23,4,11,16,23,4,11,16,23,
               6,10,15,21,6,10,15,21,6,10,15,21,6,10,15,21];
    const K = [];
    for (let i = 0; i < 64; i++) K[i] = Math.floor(Math.abs(Math.sin(i + 1)) * 4294967296);
    const bytes = [];
    const utf8 = unescape(encodeURIComponent(String(input)));
    for (let i = 0; i < utf8.length; i++) bytes.push(utf8.charCodeAt(i) & 0xff);
    const bitLen = bytes.length * 8;
    bytes.push(0x80);
    while (bytes.length % 64 !== 56) bytes.push(0);
    for (let i = 0; i < 8; i++) bytes.push(Math.floor(bitLen / Math.pow(2, 8 * i)) & 0xff);
    let a0 = 0x67452301, b0 = 0xefcdab89, c0 = 0x98badcfe, d0 = 0x10325476;
    const leftRotate = (x, c) => ((x << c) | (x >>> (32 - c))) >>> 0;
    for (let off = 0; off < bytes.length; off += 64) {
      const M = [];
      for (let i = 0; i < 16; i++)
        M[i] = (bytes[off + i * 4] | (bytes[off + i * 4 + 1] << 8) |
                (bytes[off + i * 4 + 2] << 16) | (bytes[off + i * 4 + 3] << 24)) >>> 0;
      let A = a0, B = b0, C = c0, D = d0;
      for (let i = 0; i < 64; i++) {
        let F, g;
        if (i < 16) { F = (B & C) | (~B & D); g = i; }
        else if (i < 32) { F = (D & B) | (~D & C); g = (5 * i + 1) % 16; }
        else if (i < 48) { F = B ^ C ^ D; g = (3 * i + 5) % 16; }
        else { F = C ^ (B | ~D); g = (7 * i) % 16; }
        F = (F + A + K[i] + M[g]) >>> 0;
        A = D; D = C; C = B;
        B = (B + leftRotate(F, S[i])) >>> 0;
      }
      a0 = (a0 + A) >>> 0; b0 = (b0 + B) >>> 0;
      c0 = (c0 + C) >>> 0; d0 = (d0 + D) >>> 0;
    }
    return [a0, b0, c0, d0].map((n) => {
      let hex = "";
      for (let i = 0; i < 4; i++) hex += ("0" + ((n >>> (8 * i)) & 0xff).toString(16)).slice(-2);
      return hex;
    }).join("");
  }

  // ---------- WBI 簽名 ----------
  const MIXIN_KEY_ENC_TAB = [46,47,18,2,53,8,23,32,15,50,10,31,58,3,45,35,27,43,5,49,33,9,42,19,29,28,14,39,12,38,41,13,37,48,7,16,24,55,40,61,26,17,0,1,60,51,30,4,22,25,54,21,56,59,6,63,57,62,11,36,20,34,44,52];
  function wbiKeyFromUrl(url) {
    const m = String(url || "").match(/\/([0-9a-fA-F]{32})\.(?:png|jpg|jpeg|webp)/);
    return m ? m[1] : "";
  }
  function getMixinKey(imgKey, subKey) {
    const s = String(imgKey || "") + String(subKey || "");
    return MIXIN_KEY_ENC_TAB.map((i) => s[i] || "").join("").slice(0, 32);
  }
  // 回傳已簽名的 query string（含 wts 與 w_rid）。nowSec 可注入供測試。
  function encWbi(params, imgKey, subKey, nowSec) {
    const p = {};
    for (const k of Object.keys(params || {}))
      p[k] = String(params[k]).replace(/[!'()*]/g, "");
    p.wts = String(nowSec != null ? nowSec : Math.floor(Date.now() / 1000));
    const query = Object.keys(p).sort()
      .map((k) => encodeURIComponent(k) + "=" + encodeURIComponent(p[k])).join("&");
    return query + "&w_rid=" + md5(query + getMixinKey(imgKey, subKey));
  }

  // ---------- 連結解析：BV/av/b23/多P/ep/ss/md/直播房間 ----------
  function parseBilibiliUrl(input) {
    const raw = String(input || "").trim();
    if (!raw) return null;
    let page = 1;
    const pm = raw.match(/[?&]p=(\d+)/);
    if (pm) page = Math.max(1, parseInt(pm[1], 10) || 1);
    let m = raw.match(/b23\.tv\/([A-Za-z0-9]+)/i);
    if (m) return { kind: "short", id: m[1], page, url: "https://b23.tv/" + m[1],
                    label: "b23 短連結 " + m[1] + "（需連線解析才知道目標）" };
    m = raw.match(/live\.bilibili\.com\/(?:blanc\/)?(\d+)/i);
    if (m) return { kind: "live", id: m[1], page: 1,
                    url: "https://live.bilibili.com/" + m[1], label: "直播房間 " + m[1] };
    m = raw.match(/bangumi\/play\/ep(\d+)/i) || raw.match(/(?:^|[\/\s])ep(\d+)(?:[/?#\s]|$)/i);
    if (m) return { kind: "ep", id: m[1], page: 1,
                    url: "https://www.bilibili.com/bangumi/play/ep" + m[1],
                    label: "番劇單集 ep" + m[1] };
    m = raw.match(/bangumi\/play\/ss(\d+)/i) || raw.match(/(?:^|[\/\s])ss(\d+)(?:[/?#\s]|$)/i);
    if (m) return { kind: "ss", id: m[1], page: 1,
                    url: "https://www.bilibili.com/bangumi/play/ss" + m[1],
                    label: "番劇 ss" + m[1] };
    m = raw.match(/bangumi\/media\/md(\d+)/i);
    if (m) return { kind: "md", id: m[1], page: 1,
                    url: "https://www.bilibili.com/bangumi/media/md" + m[1],
                    label: "番劇 md" + m[1] };
    m = raw.match(/\b(BV[0-9A-Za-z]{10})\b/);
    if (m) return { kind: "video", id: m[1], page,
                    url: "https://www.bilibili.com/video/" + m[1] + (page > 1 ? "?p=" + page : ""),
                    label: m[1] + (page > 1 ? " 第 " + page + " P" : "") };
    m = raw.match(/video\/av(\d+)/i) || raw.match(/(?:^|[\/\s])av(\d+)(?:[/?#\s]|$)/i);
    if (m) return { kind: "video", id: "av" + m[1], page,
                    url: "https://www.bilibili.com/video/av" + m[1] + (page > 1 ? "?p=" + page : ""),
                    label: "av" + m[1] + (page > 1 ? " 第 " + page + " P" : "") };
    return null;
  }
  function isBilibiliHost(host) {
    return /(^|\.)bilibili\.com$/i.test(String(host || ""));
  }

  // ---------- 搜尋 ----------
  const SEARCH_TYPES = {
    video: { label: "影片", orders: [["totalrank", "綜合排序"], ["click", "最多播放"],
             ["pubdate", "最新發布"], ["dm", "最多彈幕"], ["stow", "最多收藏"]] },
    live_room: { label: "直播", orders: [["online", "人氣（觀看人數）"], ["live_time", "最新開播"]] },
    media_bangumi: { label: "番劇", orders: [["totalrank", "綜合排序"], ["click", "最多播放"]] }
  };
  function searchPageUrl(type, keyword) {
    const q = encodeURIComponent(String(keyword || "").trim());
    const path = type === "live_room" ? "live" : type === "media_bangumi" ? "bangumi" : "video";
    return "https://search.bilibili.com/" + path + "?keyword=" + q;
  }
  function stripTags(s) {
    return String(s || "").replace(/<[^>]*>/g, "")
      .replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">")
      .replace(/&quot;/g, '"').replace(/&#39;/g, "'").trim();
  }
  function fmtCount(n) {
    n = Number(n);
    if (!isFinite(n) || n < 0) return "";
    if (n >= 10000) return (Math.round(n / 1000) / 10) + " 萬";
    return String(n);
  }
  function parseSearchResults(type, data) {
    const list = data && Array.isArray(data.result) ? data.result : [];
    const out = [];
    for (const it of list) {
      if (!it) continue;
      const title = stripTags(it.title);
      if (!title) continue;
      if (type === "live_room") {
        const roomid = it.roomid || it.id;
        if (!roomid) continue;
        const live = Number(it.live_status) === 1;
        out.push({ kind: "live", id: String(roomid), title,
          author: stripTags(it.uname || ""),
          desc: stripTags(it.description || it.desc || ""),
          meta: [live ? "🔴直播中" : "未開播",
                 live && it.online != null ? fmtCount(it.online) + " 人正在收看" : "",
                 stripTags(it.cate_name || ""), stripTags(it.area || "")]
                .filter(Boolean).join("・"),
          url: "https://live.bilibili.com/" + roomid });
      } else if (type === "media_bangumi") {
        const sid = it.season_id;
        const url = it.url ? (String(it.url).startsWith("//") ? "https:" + it.url : String(it.url))
                  : sid ? "https://www.bilibili.com/bangumi/play/ss" + sid : "";
        if (!url) continue;
        const parsed = parseBilibiliUrl(url);
        out.push({ kind: parsed ? parsed.kind : "ss",
          id: parsed ? parsed.id : String(sid || ""), title,
          author: stripTags(it.areas || ""),
          desc: stripTags(it.desc || it.description || it.evaluate || ""),
          meta: [stripTags(it.styles || ""), stripTags(it.index_show || ""),
                 it.pubtime ? String(it.pubtime).slice(0, 10) : ""]
                .filter(Boolean).join("・"),
          url });
      } else {
        const bvid = it.bvid || "";
        const url = bvid ? "https://www.bilibili.com/video/" + bvid
                  : it.aid ? "https://www.bilibili.com/video/av" + it.aid : "";
        if (!url) continue;
        out.push({ kind: "video", id: bvid || ("av" + it.aid), title,
          author: stripTags(it.author || ""),
          desc: stripTags(it.description || it.desc || ""),
          meta: [it.play != null ? "播放 " + fmtCount(it.play) : "",
                 it.duration ? "時長 " + it.duration : "",
                 stripTags(it.cate_name || ""),
                 it.is_pay ? "付費內容（不繞過）" : ""].filter(Boolean).join("・"),
          url });
      }
    }
    return out;
  }
  // 412/風控/頻率限制分類：明示且不繞過，給搜尋頁備援。
  function classifyBilibiliError(httpStatus, code, message) {
    const msg = String(message || "");
    if (httpStatus === 412 || code === -412 || code === -352)
      return "Bilibili 風控攔截（HTTP " + httpStatus + (code != null ? "／code " + code : "") +
        "）：插件不偽造指紋、不繞風控。下一步：稍等幾分鐘再搜，或用下方按鈕開 Bilibili 搜尋頁看結果（頁面已登入時只用頁面顯示內容）。";
    if (code === -799 || httpStatus === 429)
      return "Bilibili 要求放慢請求頻率（code " + code + "）。下一步：稍等一分鐘再搜，或開 Bilibili 搜尋頁。";
    if (code === -509 || code === -400)
      return "Bilibili 搜尋參數被拒（code " + code + (msg ? "：" + msg : "") +
        "）。下一步：換關鍵字再試，或開 Bilibili 搜尋頁。";
    if (httpStatus >= 500)
      return "Bilibili 伺服器錯誤（HTTP " + httpStatus + "）。下一步：稍後再試，或開 Bilibili 搜尋頁。";
    if (code != null && code !== 0)
      return "Bilibili 搜尋失敗（code " + code + (msg ? "：" + msg : "") +
        "）。下一步：稍後再試，或開 Bilibili 搜尋頁。";
    return "Bilibili 搜尋失敗（HTTP " + httpStatus + "）。下一步：確認網路後再試，或開 Bilibili 搜尋頁。";
  }

  // ---------- 字幕 DOM（官方 CC/AI 字幕；彈幕絕不誤認） ----------
  const CAPTION_SELECTORS = [
    ".bpx-player-subtitle-panel-text",
    ".bpx-player-subtitle-wrap .bpx-player-subtitle-panel-text",
    ".bilibili-player-video-subtitle-text",
    ".bilibili-player-video-subtitle .subtitle-item-text",
    ".squirtle-subtitle-wrap .squirtle-subtitle-item",
    "[class*='subtitle-panel'] [class*='text']"
  ];
  const DANMAKU_SELECTORS = [
    ".bpx-player-dm-wrap", ".bpx-player-row-dm-wrap", ".bpx-player-dm",
    ".bilibili-player-video-danmaku", ".danmaku-item", "[class*='danmaku']",
    ".bpx-player-dm-area", ".dm-area"
  ];
  function isDanmakuClass(className) {
    const c = String(className || "");
    return /danmaku/i.test(c) || /(^|[\s_-])dm([\s_-]|$)/i.test(c) ||
           /bpx-player-dm/i.test(c) || /player-video-danmaku/i.test(c);
  }
  // candidates: [{text, className, inDanmaku}] → 第一筆非彈幕字幕文字。
  function pickCaptionText(candidates) {
    for (const c of candidates || []) {
      if (!c || c.inDanmaku || isDanmakuClass(c.className)) continue;
      const t = String(c.text || "").trim();
      if (t) return t;
    }
    return "";
  }

  const LOGIN_BOUNDARY = "登入邊界：插件不讀取/外傳 SESSDATA Cookie、不要求貼 Cookie；" +
    "Bilibili 頁面本身已登入時，只用頁面顯示內容（字幕 DOM／播放音訊）。" +
    "地區／會員／付費內容不繞過，看不到的內容插件也看不到。";

  const apiObj = { md5, wbiKeyFromUrl, getMixinKey, encWbi, parseBilibiliUrl,
    isBilibiliHost, SEARCH_TYPES, searchPageUrl, stripTags, fmtCount,
    parseSearchResults, classifyBilibiliError, CAPTION_SELECTORS,
    DANMAKU_SELECTORS, isDanmakuClass, pickCaptionText, LOGIN_BOUNDARY };
  root.AiltBilibili = apiObj;
  if (typeof module !== "undefined" && module.exports) module.exports = apiObj;
})(typeof globalThis !== "undefined" ? globalThis : this);
