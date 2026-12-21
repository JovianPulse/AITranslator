// 愛翻譯（AI 翻譯） — Bilibili 共用模組（v0.7.5 全螢幕字幕疊加/登入提示明示）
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
    const cidM = raw.match(/[?&]cid=(\d+)/);
    const cid = cidM ? cidM[1] : "";
    if (/player\.bilibili\.com\/player\.html/i.test(raw)) {
      const epM = raw.match(/[?&]episodeId=(\d+)/);
      const ssM = raw.match(/[?&]seasonId=(\d+)/);
      if (epM) return { kind: "ep", id: epM[1], page: 1, cid,
        seasonId: ssM ? ssM[1] : "",
        url: "https://www.bilibili.com/bangumi/play/ep" + epM[1],
        label: "番劇單集 ep" + epM[1] };
      if (ssM && !/[?&]bvid=BV/.test(raw)) return { kind: "ss", id: ssM[1],
        page: 1, cid, url: "https://www.bilibili.com/bangumi/play/ss" + ssM[1],
        label: "番劇 ss" + ssM[1] };
      const bvM = raw.match(/[?&]bvid=(BV[0-9A-Za-z]{10})/);
      const aidM = raw.match(/[?&]aid=(\d+)/);
      if (bvM || aidM) {
        const id = bvM ? bvM[1] : "av" + aidM[1];
        return { kind: "video", id, page, cid,
          aid: aidM ? aidM[1] : "",
          url: "https://www.bilibili.com/video/" + id +
               (page > 1 ? "?p=" + page : ""),
          label: id + (page > 1 ? " 第 " + page + " P" : "") };
      }
    }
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
    if (m) return { kind: "video", id: m[1], page, cid,
                    url: "https://www.bilibili.com/video/" + m[1] + (page > 1 ? "?p=" + page : ""),
                    label: m[1] + (page > 1 ? " 第 " + page + " P" : "") };
    m = raw.match(/video\/av(\d+)/i) || raw.match(/(?:^|[\/\s])av(\d+)(?:[/?#\s]|$)/i);
    if (m) return { kind: "video", id: "av" + m[1], page, cid,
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

  // ---------- 官方嵌入 URL（分享嵌入碼格式） ----------
  // 實證：只給 bvid（缺 aid/cid）嵌入會進官方錯誤頁；官方分享碼為
  // isOutside=true&aid=&bvid=&cid=&p=。番劇 episodeId 必填，
  // seasonId 單獨嵌入同樣進錯誤頁。插件本身開官方頁播放，
  // 此組法供 player 嵌入情境與狀態查證對照。
  function embedUrl(info, opts) {
    info = info || {}; opts = opts || {};
    const danmaku = opts.danmaku ? "1" : "0";
    const autoplay = opts.autoplay ? "1" : "0";
    if (info.kind === "live")
      return "https://live.bilibili.com/blanc/" + info.id + "?liteVersion=true";
    const q = ["isOutside=true"];
    if (info.kind === "ep" || info.kind === "ss" || info.episodeId) {
      if (info.episodeId || info.kind === "ep")
        q.push("episodeId=" + (info.episodeId || info.id));
      if (info.seasonId || info.kind === "ss")
        q.push("seasonId=" + (info.seasonId || info.id));
    } else {
      if (info.aid) q.push("aid=" + info.aid);
      if (info.bvid || /^BV/.test(info.id || ""))
        q.push("bvid=" + (info.bvid || info.id));
      else if (!info.aid && /^av\d+$/.test(info.id || ""))
        q.push("aid=" + info.id.slice(2));
      if (info.cid) q.push("cid=" + info.cid);
      q.push("p=" + Math.max(1, parseInt(info.page || info.p, 10) || 1));
    }
    q.push("danmaku=" + danmaku, "autoplay=" + autoplay);
    return "https://player.bilibili.com/player.html?" + q.join("&");
  }

  // ---------- 播放前狀態判定（公開 view/season/live API） ----------
  function playbackStatus(o) {
    o = o || {};
    const code = o.code, msg = o.message || "";
    const out = (level, category, message, nextStep) => ({
      level, category, message, next_step: nextStep,
      can_embed: level !== "blocked",
      can_start_subtitles: level !== "blocked", code, api_message: msg });
    if (code === -404 || code === 62002 || code === 62004)
      return out("blocked", "not_found",
        "這支影片不存在、已下架或連結失效（Bilibili code " + code +
        "：" + (msg || "啥都木有") + "）。已停止字幕管線，不產生幻覺字幕。",
        "確認連結是否正確/是否已被 UP 主刪除；可按「在 Bilibili 開啟」到官方頁確認，或換一支影片。");
    if (code === -403)
      return out("blocked", "region_or_pay",
        "這支內容在目前地區/帳號狀態下無法公開播放（Bilibili code -403：" +
        msg + "），可能是地區版權、大會員或付費限制。已停止字幕管線，插件不繞限制。",
        "按「在 Bilibili 開啟」到官方頁看限制說明；若你有大會員/已購買，請在官方頁登入觀看。");
    if (code === -352 || code === -412 || code === -509 || code === -799)
      return out("warn", "risk",
        "Bilibili 暫時風控攔截查詢（code " + code + "）；插件不偽造指紋、不繞風控。",
        "稍等幾分鐘再試，或按「在 Bilibili 開啟」到官方頁觀看。");
    if (code != null && code !== 0)
      return out("warn", "api_error",
        "Bilibili 公開查詢回 code " + code + "：" + msg + "，以官方頁顯示為準。",
        "若官方頁顯示錯誤，換一支影片或稍後再試。");
    if ((o.kind === "ep" || o.kind === "ss") && o.hasEpisode === false)
      return out("blocked", "no_episode",
        "這部番劇/影視查不到可播放集數（可能已下架或目前地區不提供）。已停止字幕管線。",
        "按「在 Bilibili 開啟」到官方頁確認，或換一部作品。");
    if (o.kind === "live" && o.live === false)
      return out("warn", "live_offline",
        "直播間目前未開播；無聲音時字幕管線不會產生字幕。",
        "等開播後重新整理，或按「在 Bilibili 開啟」確認。");
    const rights = o.rights || {}, warns = [];
    if (rights.no_reprint && o.embed)
      return out("blocked", "no_reprint",
        "這支影片本身正常，但 UP 主設定禁止轉載（rights.no_reprint=1），" +
        "官方外鏈嵌入播放器會顯示錯誤頁。已停止字幕管線。",
        "按「在 Bilibili 開啟」到官方頁/App 觀看（主站可正常播放）。");
    if (rights.no_reprint)
      warns.push("UP 主禁止轉載（外鏈嵌入會錯誤，官方頁可播）");
    if (rights.pay || rights.ugc_pay || rights.arc_pay ||
        /会员|會員/.test(o.badge || "")) warns.push("標示大會員/付費");
    if (rights.area_limit || rights.ban_area_show || rights.can_watch === 0)
      warns.push("標示地區限制");
    if (o.state != null && Number(o.state) !== 0)
      warns.push("狀態非正常公開（可能審核中/受限）");
    if (warns.length)
      return out("warn", "restricted_flag",
        "此內容" + warns.join("、") + "：以官方頁能否播放為準，插件不繞地區/會員/付費。" +
        "若頁面顯示錯誤，無聲音訊會被略過，不產生幻覺字幕。",
        "官方頁能播再用字幕；不能播請確認限制說明。");
    return out("ok", "ok", "公開查詢正常（code 0）。", "開啟頁面播放即可。");
  }

  // 官方錯誤頁偵測（頁面文字）：命中即停字幕管線。
  function detectPlaybackErrorText(text) {
    const t = String(text || "");
    return /非常抱歉[，,]?本视频可能由于以下原因导致无法正常播放/.test(t) ||
      /视频链接失效|视频内容不和谐|UP主自主删除|侵犯他人著作权/.test(t) && /无法正常播放/.test(t) ||
      /本[视频影片].{0,12}(无法|無法)(正常)?播放/.test(t);
  }

  // 無聲幻覺把關：語音幀（250ms/幀 RMS>門檻）累積不足 0.5 秒不送辨識。
  const MIN_SPEECH_FRAMES = 2;
  function chunkHasSpeech(speechFrames) {
    return Number(speechFrames || 0) >= MIN_SPEECH_FRAMES;
  }

  const LOGIN_BOUNDARY = "登入邊界：插件不讀取/外傳 SESSDATA Cookie、不要求貼 Cookie；" +
    "Bilibili 頁面本身已登入時，只用頁面顯示內容（字幕 DOM／播放音訊）。" +
    "若 Bilibili 跳出登入提示，可關閉提示繼續匿名觀看（畫質／官方字幕可能受限）；" +
    "插件不代登入，要登入請在官方頁自行登入。" +
    "地區／會員／付費內容不繞過，看不到的內容插件也看不到。";

  const apiObj = { md5, wbiKeyFromUrl, getMixinKey, encWbi, parseBilibiliUrl,
    isBilibiliHost, SEARCH_TYPES, searchPageUrl, stripTags, fmtCount,
    parseSearchResults, classifyBilibiliError, CAPTION_SELECTORS,
    DANMAKU_SELECTORS, isDanmakuClass, pickCaptionText, embedUrl,
    playbackStatus, detectPlaybackErrorText, chunkHasSpeech,
    MIN_SPEECH_FRAMES, LOGIN_BOUNDARY };
  root.AiltBilibili = apiObj;
  if (typeof module !== "undefined" && module.exports) module.exports = apiObj;
})(typeof globalThis !== "undefined" ? globalThis : this);
