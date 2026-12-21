// 愛翻譯（AI 翻譯） — 影片留言讀取＋翻譯（v0.7.6，YouTube／Bilibili）
// 主路徑：讀官方頁面留言 DOM（作者、時間、按讚數、置頂、回覆數），
//   面板列表顯示原文＋繁中譯文，原文可切換；捲動載入的新留言以
//   MutationObserver 節流掃描、去重快取後自動補翻。熱門/最新跟隨頁面
//   排序並明示（插件不改頁面排序）。
// 備援：DOM 抓不到（留言區未捲到/未載入、平台改版、B站 shadow DOM）時，
//   請背景抓取：YouTube 自寫最小 Innertube（不碰 GPL）、Bilibili 公開
//   評論介面經 Windows 本地版代理（比照 Index 412 處理，插件不直連繞風控）。
// 翻譯走既有後端（Windows 本地版／雲端設定）；無後端只顯示原文並明示，不假造。
// 留言關閉明示；Twitch 無影片留言區，明示不適用。不讀 Cookie、不自動發言。
"use strict";
(function () {

  // ---------- 純函式核心（Node 測試可 require） ----------
  function extractRuns(el) {
    if (!el) return "";
    let out = "";
    const walk = (node) => {
      if (!node) return;
      if (node.nodeType === 3) { out += node.textContent || ""; return; }
      if (node.nodeType !== 1) return;
      const tag = (node.tagName || "").toUpperCase();
      if (tag === "IMG") {
        const alt = (node.getAttribute && (node.getAttribute("alt") || node.getAttribute("aria-label"))) || "";
        if (alt) out += " " + alt + " ";
        return;
      }
      if (tag === "BR") { out += "\n"; return; }
      const kids = node.childNodes || [];
      for (let i = 0; i < kids.length; i++) walk(kids[i]);
    };
    walk(el);
    return out.replace(/[ \t]+/g, " ").replace(/\n{3,}/g, "\n\n").trim();
  }
  function q(el, sel) {
    try { return el && el.querySelector ? el.querySelector(sel) : null; } catch (e) { return null; }
  }
  function qa(el, sel) {
    try { return el && el.querySelectorAll ? Array.from(el.querySelectorAll(sel)) : []; } catch (e) { return []; }
  }
  function attr(el, name) {
    return (el && el.getAttribute && el.getAttribute(name)) || "";
  }
  function firstText(el, sels) {
    for (const sel of sels) {
      const t = extractRuns(q(el, sel));
      if (t) return t;
    }
    return "";
  }

  // YouTube：ytd-comment-thread-renderer（內含 ytd-comment-view-model 或舊
  // ytd-comment-renderer）；回覆串在 #replies，只取主留言本體避免重複。
  function parseYouTubeComment(el) {
    if (!el) return null;
    const body = q(el, "ytd-comment-view-model") || q(el, "ytd-comment-renderer") || el;
    const author = firstText(body, ["#author-text", "a#author-text", ".author-text"]);
    const text = firstText(body, ["#content-text", ".comment-text", "yt-attributed-string#content-text"]);
    if (!text) return null;
    const timeLabel = firstText(body, [".published-time-text", "#published-time-text", "a.published-time-text"]);
    let likeLabel = firstText(body, ["#vote-count-middle", ".vote-count"]);
    if (!likeLabel) {
      const likeBtn = q(body, "#like-button button") || q(body, 'button[aria-label*="like" i]');
      const m = attr(likeBtn, "aria-label").match(/([\d,.]+[KMB萬億]?)/);
      if (m) likeLabel = m[1];
    }
    const pinnedText = firstText(body, ["#pinned-comment-badge", "ytd-pinned-comment-badge-renderer", ".pinned-comment-badge"]);
    const pinned = !!pinnedText || /置頂|pinned/i.test(attr(body, "class"));
    let replyLabel = "";
    const replyBtns = ["#more-replies button", "#replies button", "ytd-button-renderer#more-replies"]
      .flatMap((sel) => qa(el, sel));
    for (const b of replyBtns) {
      const t = extractRuns(b) || attr(b, "aria-label");
      const m = t.match(/([\d,.]+[KMB萬億]?)\s*(則回覆|replies|reply|回覆)/i);
      if (m) { replyLabel = m[1] + " 則回覆"; break; }
    }
    return {
      id: attr(el, "data-comment-id") || attr(body, "data-comment-id") || "",
      platform: "youtube",
      author: author || "（未知作者）",
      text, timeLabel, likeLabel, replyLabel, pinned
    };
  }

  // Bilibili：新版評論是 bili-comments web component（shadow DOM），舊版
  // .reply-item；掃描時會遞迴進 shadowRoot，這裡只負責單則解析。
  function parseBilibiliComment(el) {
    if (!el) return null;
    const author = firstText(el, [".user-name", ".reply-user-name", ".name", "a.user-name", "[class*='user-name']"]);
    const text = firstText(el, [".reply-content", ".root-reply-content", ".comment-content",
                                 ".content", "[class*='reply-content']", "p.text"]);
    if (!text) return null;
    const timeLabel = firstText(el, [".reply-time", ".time", "[class*='reply-time']", ".publish-time"]);
    let likeLabel = firstText(el, [".like-count", ".reply-like .like-text", "[class*='like-count']"]);
    if (!likeLabel) {
      const likeEl = q(el, ".reply-like") || q(el, "[class*='like']");
      const m = extractRuns(likeEl).match(/([\d,.]+[萬億wW]?)/);
      if (m) likeLabel = m[1];
    }
    const pinned = !!q(el, ".top-icon, .pinned, [class*='top-tag']") ||
      /置頂|置顶/.test(firstText(el, [".reply-tag", ".tag", "[class*='tag']"]));
    let replyLabel = "";
    const subs = qa(el, ".sub-reply-item, .reply-item .reply-item");
    if (subs.length) replyLabel = subs.length + " 則回覆（已展開）";
    else {
      const more = firstText(el, [".view-more", ".sub-reply-entry", "[class*='view-more']"]);
      const m = more.match(/([\d,.]+[萬億wW]?)\s*(條回覆|条回复|則回覆|回复|回覆)/);
      if (m) replyLabel = m[1] + " 則回覆";
    }
    return {
      id: attr(el, "data-id") || attr(el, "data-rpid") || "",
      platform: "bilibili",
      author: author || "（未知作者）",
      text, timeLabel, likeLabel, replyLabel, pinned
    };
  }

  const COMMENT_SELECTORS = {
    youtube: ["ytd-comment-thread-renderer", "ytd-comment-view-model", "ytd-comment-renderer"],
    bilibili: [".reply-item", ".comment-item", "[class*='reply-item']", "bili-comment-thread-renderer",
               "bili-comment-renderer"]
  };

  // 頁面排序偵測：只讀頁面顯示文字明示，不改排序。
  function detectSortLabel(platform, pageText) {
    const t = String(pageText || "");
    if (platform === "youtube") {
      if (/最新留言|最新评论|Newest first|Sort by.*newest/i.test(t)) return "最新（跟隨頁面排序）";
      if (/熱門留言|热门评论|Top comments|Sort by.*top/i.test(t)) return "熱門（跟隨頁面排序）";
    }
    if (platform === "bilibili") {
      if (/最新|按时间|按時間/.test(t) && !/最熱|最热|熱門|热门/.test(t)) return "最新（跟隨頁面排序）";
      if (/最熱|最热|熱門|热门|按熱度|按热度/.test(t)) return "熱門（跟隨頁面排序）";
    }
    return "跟隨頁面排序（未偵測到熱門/最新標示）";
  }

  // 留言區狀態：applicable / closed / not-applicable / not-video
  function detectCommentsState(s) {
    const platform = s.platform || "";
    const path = s.pathname || "";
    const text = String(s.pageText || "");
    if (platform === "twitch")
      return { state: "not-applicable", label: "Twitch 不適用",
               hint: "Twitch 沒有影片留言區；直播聊天與 VOD 重播聊天請用「聊」面板翻譯。" };
    const isVideo = platform === "youtube"
      ? /^\/(watch|shorts\/|live\/)/.test(path)
      : platform === "bilibili" ? /^\/(video\/|bangumi\/play\/|festival\/)/.test(path) : false;
    if (!isVideo)
      return { state: "not-video", label: "非影片頁",
               hint: "請先開啟 YouTube／Bilibili 影片頁，再按「評」讀取留言。" };
    if (/留言已關閉|留言功能已關閉|評論已關閉|评论已关闭|已關閉評論|已关闭评论|Comments are turned off|comments are disabled/i.test(text))
      return { state: "closed", label: "留言已關閉",
               hint: "此影片的留言功能已被創作者關閉，沒有留言可讀。" };
    return { state: "applicable", label: "留言翻譯", hint: "" };
  }

  function commentKey(c) {
    return [c.platform, c.author, c.timeLabel || "", String(c.text || "").slice(0, 120)].join("|");
  }
  function dedupeComments(list, seenKeys) {
    const fresh = [];
    for (const c of list || []) {
      if (!c || !c.text) continue;
      const k = commentKey(c);
      if (seenKeys.has(k)) continue;
      seenKeys.add(k);
      fresh.push(c);
    }
    return fresh;
  }
  // 已是繁中/目標語言的留言不送翻譯（簡中仍送，轉繁中台灣用語）。
  const SIMPLIFIED_HINT = /[爱碍坝罢摆败办帮绑宝报贝备笔边变标别宾补参残仓层产长尝肠厂畅车彻尘陈衬称惩迟齿冲虫宠筹丑础处触传创词辞聪从达带贷单担胆当挡党导岛灯邓敌递点电垫调叠订东动冻栋斗读赌断锻队对兑钝夺堕恶饿尔发罚阀范饭访飞费纷奋粪丰风锋冯凤肤妇复负赋赶个给根巩贡钩构购够顾刮挂关观馆广归规龟国过还韩汉号合后壶护华画话怀坏欢环缓换黄汇会毁惠昏获祸击鸡积极际继纪记价驾坚间艰监拣简见建剑荐鉴将浆奖讲酱骄胶脚搅轿阶节洁结届借紧仅进经惊竞净径纠旧举据惧剧绝军开凯刊壳颗课恳垦坑夸块宽矿亏困扩阔蜡来赖兰拦栏烂劳乐类泪离礼历厉丽联练炼粮两辆疗辽聊猎临邻灵龄领刘龙楼录陆虑绿乱伦轮罗萝逻骆码骂买卖迈麦满么没门们梦弥谜绵庙灭鸣铭谋亩纳难恼脑内拟鸟聂宁钮农浓诺欧盘庞抛赔喷贫频苹凭评泼颇扑铺朴齐骑棋气弃牵签钱潜浅枪强墙抢桥乔窃亲轻倾庆穷琼秋区驱权劝却确让扰热认荣绒软锐润洒萨赛伞丧扫涩杀纱筛晒伤赏烧绍设摄审肾渗声胜圣师诗湿时识实蚀驶势视试饰适释寿兽书输术树竖数帅双谁顺说硕丝饲松讼诉肃虽随岁孙损缩锁态贪谈叹汤烫涛讨腾体条调贴铁听厅图涂团推颓蜕脱驮湾弯万网为围违伟伪纬卫温闻稳问卧乌无吴务误雾牺习袭戏细虾峡狭吓鲜闲贤显险现宪献乡详响项萧销晓协胁写谢兴绪续轩悬选学寻讯压亚严岩盐颜厌验扬阳养样瑶药爷业叶页医仪遗艺忆议异译阴银隐应营赢拥优邮犹游诱于鱼渔与语狱预远愿约跃云运杂灾载暂赞脏则择泽责贼赠扎闸诈斋债战张涨账赵这针诊阵争征证郑织职执纸质滞钟种众昼皱猪诸烛嘱著筑专砖转赚桩装壮坠准资踪总纵组钻]/;
  function needsTranslation(text, targetLang) {
    const t = String(text || "").trim();
    if (!t) return false;
    if ((targetLang || "zh-TW") !== "zh-TW") return true;
    if (/[\u3040-\u30FF\u31F0-\u31FF\uAC00-\uD7A3]/.test(t)) return true; // 日/韓
    if (SIMPLIFIED_HINT.test(t)) return true; // 簡中 → 轉繁中
    const han = (t.match(/[\u4E00-\u9FFF]/g) || []).length;
    const latin = (t.match(/[A-Za-z]/g) || []).length;
    if (han >= 2 && latin <= han) return false; // 已是繁中為主
    return latin >= 3 || han === 0;
  }

  const core = { extractRuns, parseYouTubeComment, parseBilibiliComment, COMMENT_SELECTORS,
                 detectSortLabel, detectCommentsState, commentKey, dedupeComments, needsTranslation };
  if (typeof module !== "undefined" && module.exports) { module.exports = core; return; }
  if (typeof document === "undefined") return;

  // ---------- 瀏覽器端 ----------
  const api = (typeof browser !== "undefined") ? browser : chrome;
  if (window.top !== window.self) return;
  const host = location.hostname;
  const platform = host.includes("youtube") ? "youtube" : host.includes("twitch") ? "twitch"
    : /(^|\.)bilibili\.com$/i.test(host) ? "bilibili" : "";
  if (!platform) return;

  function send(msg) {
    return new Promise((resolve) => {
      try {
        let done = false;
        const fin = (r) => { if (!done) { done = true; resolve(r || { ok: false, error: "插件背景無回應" }); } };
        const timer = setTimeout(() => fin({ ok: false, error: "插件背景逾時無回應（65 秒）。下一步：重新整理頁面；仍不行請重新載入插件。" }), 65000);
        const wrap = (r) => { clearTimeout(timer); fin(r); };
        const p = api.runtime.sendMessage(msg, wrap);
        if (p && p.then) p.then(wrap, (e) => wrap({ ok: false, error: String(e) }));
      } catch (e) { resolve({ ok: false, error: String(e) }); }
    });
  }

  let settings = null, enabled = false, onlyTranslated = false;
  let btn, panel, listEl, statusEl, sortEl;
  const seenKeys = new Set();
  const cache = new Map(); // 原文 -> 譯文（去重快取，上限 500）
  let observer = null, scanTimer = null, translating = false;
  const pending = []; // {comment, noteEl}
  let lastHref = location.href, fallbackTriedFor = "";

  function buildUI() {
    if (document.getElementById("ailt-comments-btn")) return;
    btn = document.createElement("button");
    btn.id = "ailt-comments-btn"; btn.type = "button";
    btn.textContent = "評";
    btn.title = "影片留言讀取＋翻譯（YouTube／Bilibili；Twitch 不適用）";
    btn.addEventListener("click", () => setEnabled(!enabled));
    document.documentElement.appendChild(btn);

    panel = document.createElement("div");
    panel.id = "ailt-comments-panel";
    panel.style.display = "none";
    panel.innerHTML =
      '<div id="ailt-comments-head"><strong>留言翻譯</strong><span id="ailt-comments-sort"></span>' +
      '<button type="button" id="ailt-comments-only">只看譯文</button>' +
      '<button type="button" id="ailt-comments-rescan">重新讀取</button>' +
      '<button type="button" id="ailt-comments-close">關閉</button></div>' +
      '<div id="ailt-comments-status">尚未啟動</div>' +
      '<div id="ailt-comments-list"></div>' +
      '<div class="ailt-note">讀官方頁面留言 DOM，捲動載入的新留言自動補翻；排序跟隨頁面（熱門/最新在頁面留言區切換）。DOM 抓不到時改走備援抓取（YouTube Innertube／B站公開評論經 Windows 本地版代理）。不讀 Cookie、不自動發言。</div>';
    document.documentElement.appendChild(panel);
    listEl = panel.querySelector("#ailt-comments-list");
    statusEl = panel.querySelector("#ailt-comments-status");
    sortEl = panel.querySelector("#ailt-comments-sort");
    panel.querySelector("#ailt-comments-close").addEventListener("click", () => setEnabled(false));
    panel.querySelector("#ailt-comments-only").addEventListener("click", (e) => {
      onlyTranslated = !onlyTranslated;
      panel.classList.toggle("ailt-only-translated", onlyTranslated);
      e.target.textContent = onlyTranslated ? "顯示原文" : "只看譯文";
    });
    panel.querySelector("#ailt-comments-rescan").addEventListener("click", () => {
      fallbackTriedFor = "";
      scan(true);
    });
    document.addEventListener("fullscreenchange", applyFullscreen);
  }
  // v0.7.7 「評」按鈕跟著進/出全螢幕（右側中段，不壓四角）；面板上留 72px 避開 CC/齒輪
  function applyFullscreen() {
    if (!btn || !panel) return;
    const fsEl = document.fullscreenElement;
    const host = (fsEl && fsEl.tagName !== "VIDEO") ? fsEl
      : document.documentElement;
    if (btn.parentElement !== host) host.appendChild(btn);
    if (panel.parentElement !== host) host.appendChild(panel);
    panel.classList.toggle("ailt-fs", !!fsEl && fsEl.tagName !== "VIDEO");
  }

  function setStatus(t) { if (statusEl) statusEl.textContent = t; }

  async function setEnabled(on) {
    buildUI();
    enabled = on;
    btn.classList.toggle("ailt-on", on);
    panel.style.display = on ? "" : "none";
    if (!on) { stopObserver(); return; }
    if (!settings) {
      const r = await send({ type: "getSettings" });
      if (r.ok) settings = r.settings;
    }
    scan(true);
    startObserver();
  }

  function pageState() {
    return detectCommentsState({ platform, pathname: location.pathname,
      pageText: (document.body && document.body.innerText || "").slice(0, 20000) });
  }

  // 遞迴收集（含 shadowRoot，B站新版評論 web component）
  function collectElements(root, sels, out, depth) {
    if (!root || depth > 6 || out.length > 300) return out;
    for (const sel of sels) {
      try { root.querySelectorAll(sel).forEach((el) => { if (!out.includes(el)) out.push(el); }); }
      catch (e) { /* 選擇器不支援就跳過 */ }
    }
    let all = [];
    try { all = root.querySelectorAll("*"); } catch (e) { /* ignore */ }
    for (const el of all) {
      if (el.shadowRoot) collectElements(el.shadowRoot, sels, out, depth + 1);
      if (out.length > 300) break;
    }
    return out;
  }

  function scanDom() {
    const sels = COMMENT_SELECTORS[platform] || [];
    const els = collectElements(document, sels, [], 0);
    const parse = platform === "youtube" ? parseYouTubeComment : parseBilibiliComment;
    // YouTube thread 與內層 view-model 會同時命中：以 thread 為準去重，
    // parse 結果再以 commentKey 去重，雙保險。
    return els.map(parse).filter(Boolean);
  }

  function addRows(comments, sourceLabel) {
    const fresh = dedupeComments(comments, seenKeys);
    for (const c of fresh) {
      const row = document.createElement("div");
      row.className = "ailt-comment-row" + (c.pinned ? " ailt-priority" : "");
      const meta = [c.pinned ? "置頂" : "", c.author, c.timeLabel,
                    c.likeLabel ? "👍 " + c.likeLabel : "", c.replyLabel].filter(Boolean).join("｜");
      const head = document.createElement("div");
      head.className = "ailt-chat-author"; head.textContent = meta;
      const orig = document.createElement("div");
      orig.className = "ailt-chat-orig"; orig.textContent = c.text;
      const note = document.createElement("div");
      note.className = "ailt-chat-trans";
      row.appendChild(head); row.appendChild(orig); row.appendChild(note);
      listEl.appendChild(row);
      const target = (settings && settings.targetLang) || "zh-TW";
      if (!needsTranslation(c.text, target)) {
        note.textContent = "（已是目標語言，不需翻譯）";
      } else if (cache.has(c.text)) {
        note.textContent = cache.get(c.text);
      } else {
        note.textContent = "翻譯中…";
        pending.push({ comment: c, noteEl: note });
      }
    }
    if (fresh.length) {
      setStatus("已讀取 " + seenKeys.size + " 則留言（來源：" + sourceLabel + "）；捲動頁面載入更多留言會自動補翻。");
      scheduleTranslate();
    }
    return fresh.length;
  }

  function scheduleTranslate() {
    if (translating || !pending.length) return;
    setTimeout(runTranslate, 400);
  }
  async function runTranslate() {
    if (translating || !pending.length) return;
    if (!settings || !settings.backendReady) {
      pending.splice(0).forEach((p) =>
        p.noteEl.textContent = "（尚未設定翻譯後端，只顯示原文；點插件圖示→後端設定，選 Windows 本地版或填雲端端點與金鑰）");
      setStatus("尚未設定後端：留言只顯示原文，未假造譯文。設定後按「重新讀取」補翻。");
      return;
    }
    translating = true;
    const batch = pending.splice(0, 8);
    try {
      const r = await send({ type: "translateBatch",
        texts: batch.map((p) => p.comment.text), purpose: "comment" });
      if (r.ok && Array.isArray(r.results)) {
        batch.forEach((p, i) => {
          const res = r.results[i] || { ok: false, error: "後端未回傳此則" };
          if (res.ok) {
            if (cache.size > 500) cache.clear();
            cache.set(p.comment.text, res.translated);
            p.noteEl.textContent = res.translated;
          } else {
            p.noteEl.textContent = "翻譯失敗（原文如上）：" + (res.error || "未知錯誤");
          }
        });
      } else {
        batch.forEach((p) =>
          p.noteEl.textContent = "翻譯失敗（原文如上）：" + (r.error || "後端無回應") +
            "；下一步：檢查後端設定與連線測試。");
      }
    } finally {
      translating = false;
      if (pending.length) scheduleTranslate();
    }
  }

  async function fallbackFetch() {
    const key = location.href;
    if (fallbackTriedFor === key) return;
    fallbackTriedFor = key;
    setStatus(platform === "youtube"
      ? "頁面留言 DOM 抓不到（可能尚未捲到留言區），改走 Innertube 備援抓取…"
      : "頁面留言 DOM 抓不到（B站評論可能是 shadow DOM 未載入），改走公開評論介面經 Windows 本地版代理…");
    const r = await send({ type: "commentsFetch", platform, url: location.href });
    if (!enabled || location.href !== key) return;
    if (r.ok && Array.isArray(r.comments) && r.comments.length) {
      if (r.sortLabel) sortEl.textContent = r.sortLabel;
      addRows(r.comments, r.source || "備援抓取");
    } else if (r.ok && r.closed) {
      setStatus("此影片的留言功能已被創作者關閉，沒有留言可讀。");
    } else {
      setStatus("留言讀取失敗：" + (r.error || "備援抓取無結果") +
        "。下一步：捲動頁面到留言區讓留言載入後按「重新讀取」" +
        (platform === "bilibili" ? "；B站備援需 Windows 本地版開啟並連上（插件不直連繞 412 風控）。" : "。"));
    }
  }

  function scan(manual) {
    if (!enabled) return;
    if (location.href !== lastHref) { // SPA 換片重置
      lastHref = location.href;
      seenKeys.clear(); pending.length = 0; fallbackTriedFor = "";
      if (listEl) listEl.innerHTML = "";
    }
    const st = pageState();
    if (st.state !== "applicable") { setStatus(st.hint); return; }
    sortEl.textContent = detectSortLabel(platform,
      (document.body && document.body.innerText || "").slice(0, 20000));
    const found = scanDom();
    const added = addRows(found, "頁面留言 DOM");
    if (!seenKeys.size) {
      setStatus("尚未讀到留言：請捲動頁面到留言區讓留言載入，或等備援抓取…");
      fallbackFetch();
    } else if (manual && !added) {
      setStatus("已讀取 " + seenKeys.size + " 則留言（來源：頁面留言 DOM）；捲動載入更多會自動補翻。");
    }
  }

  function startObserver() {
    stopObserver();
    observer = new MutationObserver(() => {
      if (scanTimer) return;
      scanTimer = setTimeout(() => { scanTimer = null; scan(false); }, 800); // 節流
    });
    observer.observe(document.documentElement, { childList: true, subtree: true });
  }
  function stopObserver() {
    if (observer) { observer.disconnect(); observer = null; }
    if (scanTimer) { clearTimeout(scanTimer); scanTimer = null; }
  }

  // Bilibili 頁面登入狀態偵測：供設定頁 QR 登入先判斷已登入不重複掃碼。
  // 只存是否登入與顯示名（本機），不讀 Cookie。
  function detectBiliPageLogin() {
    if (platform !== "bilibili") return;
    try {
      const avatar = document.querySelector(
        ".header-avatar-wrap img, .bili-avatar img, .mini-avatar img, a.header-avatar-wrap");
      const nameEl = document.querySelector(".header-avatar-wrap .nickname, .user-name, .mini-avatar .name");
      const loginBtn = document.querySelector(".header-login-entry, .login-btn, a[href*='passport.bilibili.com/login']");
      const name = nameEl ? nameEl.textContent.trim() : "";
      const loggedIn = !!avatar && !loginBtn;
      api.storage.local.set({ biliPageLogin: { loggedIn, name, at: Date.now() } });
    } catch (e) { /* 偵測失敗不影響留言功能 */ }
  }
  detectBiliPageLogin();
  setInterval(detectBiliPageLogin, 15000);

  buildUI();
  // SPA 換片時更新按鈕提示（不自動開啟，避免額外費用）
  setInterval(() => { if (enabled && location.href !== lastHref) scan(false); }, 2000);
})();
