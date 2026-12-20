// 愛翻譯（AI 翻譯） — 公開直播聊天室翻譯（YouTube / Twitch，v0.4.0）
// 主路徑：讀頁面公開聊天 DOM（YouTube yt-live-chat 訊息元素、Twitch chat line）。
//   YouTube 桌面版聊天在同源 iframe（live_chat）內，本檔以 all_frames 注入，
//   iframe 內只解析並 postMessage 回頂層頁面顯示；頂層也直接掃描 DOM（行動版內嵌聊天）。
// 備援：Twitch DOM 讀不到訊息時，改用 Twitch 匿名 IRC（justinfan 唯讀，不需登入、不能發言）。
//   YouTube 無 Innertube 備援：DOM 讀不到就明講（聊天未開啟／會員限定／聊天關閉），不繞限制。
// 翻譯走既有後端（雲端 OpenAI 相容／Windows 本地版），插件本身無模型、不能連 Muse。
// 只讀公開聊天，不讀帳號資料、不產生假訊息；表情與連結不送翻譯（佔位符保護後還原）。
"use strict";
(function () {

  // ---------- 純函式核心（Node 測試可 require） ----------

  // 從訊息元素抽文字：文字節點照收，表情圖片用 alt（:emote: 或 emoji），連結收顯示文字。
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
      if (tag === "BR") { out += " "; return; }
      const kids = node.childNodes || [];
      for (let i = 0; i < kids.length; i++) walk(kids[i]);
    };
    walk(el);
    return out.replace(/\s+/g, " ").trim();
  }
  function q(el, sel) {
    try { return el && el.querySelector ? el.querySelector(sel) : null; } catch (e) { return null; }
  }
  function attr(el, name) {
    return (el && el.getAttribute && el.getAttribute(name)) || "";
  }

  // YouTube：yt-live-chat-text-message-renderer / -paid-message-renderer / -membership-item-renderer
  function parseYouTubeMessage(el) {
    if (!el) return null;
    const authorEl = q(el, "#author-name") || q(el, '[id="author-name"]');
    const msgEl = q(el, "#message") || q(el, '[id="message"]');
    const author = extractRuns(authorEl);
    const text = extractRuns(msgEl);
    if (!text) return null;
    const tag = (el.tagName || "").toLowerCase();
    const kind = tag.includes("paid") ? "paid" : tag.includes("membership") ? "membership"
      : tag.includes("banner") ? "pinned" : "text";
    // 優先標記：Super Chat／會員／置頂／版主／頻道主（author-name 的 type 屬性）
    const authorType = attr(authorEl, "type");
    let priorityLabel = "";
    if (kind === "paid") priorityLabel = "Super Chat";
    else if (kind === "membership") priorityLabel = "會員";
    else if (kind === "pinned") priorityLabel = "置頂";
    else if (authorType === "moderator") priorityLabel = "版主";
    else if (authorType === "owner") priorityLabel = "頻道主";
    else if (authorType === "member") priorityLabel = "會員";
    return {
      id: attr(el, "id") || "",
      platform: "youtube",
      author: author || (kind === "pinned" ? "置頂訊息" : "（未知作者）"),
      text, kind,
      priority: !!priorityLabel, priorityLabel
    };
  }

  // Twitch：.chat-line__message / [data-a-target="chat-line-message"]
  function parseTwitchMessage(el) {
    if (!el) return null;
    const authorEl = q(el, '[data-a-target="chat-message-username"]') ||
                     q(el, ".chat-author__display-name") ||
                     q(el, ".chat-line__username");
    const bodyEl = q(el, '[data-a-target="chat-line-message-body"]') ||
                   q(el, ".chat-line__message-body") || el;
    let text = "";
    if (bodyEl === el) {
      // 無 body 容器時逐段收 .text-fragment 與表情圖，避免把作者名混進訊息
      const frags = el.querySelectorAll ? el.querySelectorAll(".text-fragment") : [];
      const parts = [];
      for (let i = 0; i < frags.length; i++) parts.push(extractRuns(frags[i]));
      text = parts.filter(Boolean).join(" ").trim();
      if (!text) return null;
    } else {
      text = extractRuns(bodyEl);
    }
    if (!text) return null;
    const author = extractRuns(authorEl);
    // 優先標記：徽章圖 alt/aria-label（版主／實況主／訂閱者／VIP）或置頂容器
    let priorityLabel = "";
    const cls = String(el.className || "") + " " + attr(el, "data-a-target");
    if (/pinned/i.test(cls)) priorityLabel = "置頂";
    if (!priorityLabel && el.querySelectorAll) {
      const imgs = el.querySelectorAll("img");
      for (let i = 0; i < imgs.length && !priorityLabel; i++) {
        const label = attr(imgs[i], "alt") + " " + attr(imgs[i], "aria-label");
        if (/moderator|版主/i.test(label)) priorityLabel = "版主";
        else if (/broadcaster|實況主|主播/i.test(label)) priorityLabel = "實況主";
        else if (/subscriber|訂閱/i.test(label)) priorityLabel = "訂閱者";
        else if (/\bvip\b/i.test(label)) priorityLabel = "VIP";
      }
    }
    return {
      id: attr(el, "data-id") || attr(el, "id") || "",
      platform: "twitch",
      author: author || "（未知作者）",
      text,
      kind: priorityLabel === "置頂" ? "pinned" : "text",
      priority: !!priorityLabel, priorityLabel
    };
  }

  // Twitch 匿名 IRC 行解析：@tags :nick!nick@nick.tmi.twitch.tv PRIVMSG #channel :text
  function parseTwitchIrcLine(line) {
    if (!line) return null;
    let rest = String(line).trim();
    let tags = {};
    if (rest.startsWith("@")) {
      const sp = rest.indexOf(" ");
      if (sp < 0) return null;
      for (const kv of rest.slice(1, sp).split(";")) {
        const eq = kv.indexOf("=");
        if (eq > 0) tags[kv.slice(0, eq)] = kv.slice(eq + 1);
      }
      rest = rest.slice(sp + 1);
    }
    const m = rest.match(/^:([^! ]+)![^ ]+ PRIVMSG #([^ ]+) :(.*)$/);
    if (!m) return null;
    const text = m[3].trim();
    if (!text) return null;
    const badges = tags.badges || "";
    let priorityLabel = "";
    if (/moderator\//.test(badges) || tags.mod === "1") priorityLabel = "版主";
    else if (/broadcaster\//.test(badges)) priorityLabel = "實況主";
    else if (/subscriber\//.test(badges) || tags.subscriber === "1") priorityLabel = "訂閱者";
    else if (/vip\//.test(badges)) priorityLabel = "VIP";
    return {
      id: tags.id || "",
      platform: "twitch",
      author: tags["display-name"] || m[1],
      text,
      kind: "text",
      channel: m[2],
      priority: !!priorityLabel, priorityLabel
    };
  }

  // 表情／連結不翻：送翻譯前換成佔位符 ⟦n⟧，譯文回來後還原。
  const PROTECT_RE = /(https?:\/\/[^\s]+|www\.[^\s]+|:[A-Za-z0-9_+-]{2,}:|@[A-Za-z0-9_]{2,}|[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}](?:\uFE0F|\u200D[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}]\uFE0F?)*)/gu;
  function protectTokens(text) {
    const tokens = [];
    const protectedText = String(text || "").replace(PROTECT_RE, (m) => {
      tokens.push(m);
      return "⟦" + (tokens.length - 1) + "⟧";
    });
    return { text: protectedText, tokens };
  }
  function restoreTokens(text, tokens) {
    return String(text || "").replace(/⟦(\d+)⟧/g, (m, i) =>
      tokens && tokens[Number(i)] != null ? tokens[Number(i)] : m);
  }
  // 拿掉佔位符後還有沒有值得翻的文字（純表情／連結訊息不送後端）
  const SLANG_ONLY = /^(www+|ww|gg|lol|lmao|kekw|pog|pogchamp|草|w{3,}|[0-9]+|[!?.,~\s]+)$/i;
  function isTranslatable(text) {
    const p = protectTokens(text).text.replace(/⟦\d+⟧/g, " ").trim();
    if (!/[\p{L}]/u.test(p)) return false; // 純表情／連結／數字／符號不送翻譯
    if (SLANG_ONLY.test(p.replace(/\s+/g, ""))) return false;
    return true;
  }

  // ---------- 語系偵測（四版統一預設） ----------
  // 已是目標語言只顯示原文；其他語系才翻。設定可改「只翻選定語系」或「全翻」。
  const LANG_LABELS = { "zh-TW": "繁中", "zh-CN": "簡中", ja: "日文", ko: "韓文", en: "英文",
    es: "西文", fr: "法文", de: "德文", pt: "葡文", it: "義文", ru: "俄文", ar: "阿拉伯文",
    th: "泰文", hi: "印地文", vi: "越文", id: "印尼文", unknown: "未知語系" };
  const SIMPLIFIED_ONLY = "爱碍袄坝罢摆败颁办帮绑宝报贝备辈笔闭边变标别宾并补参残蚕仓层产长尝肠厂畅车彻尘陈衬称惩迟齿冲虫宠筹丑础处触传创词辞聪从达带贷单担胆当挡党导岛祷灯邓敌递点电垫调叠订东动冻栋斗独读赌断锻队对兑钝夺堕恶饿尔发罚阀范饭访飞费纷奋粪丰风锋冯凤肤妇复负赋赶个给根巩贡钩构购够顾刮挂关观馆广归规龟国过还韩汉号合后壶护华画话怀坏欢环缓换黄汇会毁惠昏获祸击鸡积极际继纪记际价驾坚间艰监拣简见建剑荐鉴将浆奖讲酱骄胶脚搅轿阶节洁结届借紧仅进经惊竞净径纠旧举据惧剧绝军开凯刊壳颗课恳垦坑夸块宽矿亏困扩阔蜡来赖兰拦栏烂劳乐类泪离礼历厉丽联练炼粮两辆疗辽聊猎临邻灵龄领刘龙楼录陆虑绿乱伦轮罗萝逻骆码骂买卖迈麦满么没门们梦弥谜绵庙灭鸣铭谋亩纳难恼脑内拟鸟聂宁钮农浓诺欧盘庞抛赔喷贫频苹凭评泼颇扑铺朴齐骑棋气弃牵签钱潜浅枪强墙抢桥乔窃亲轻倾庆穷琼秋区驱权劝却确让扰热认荣绒软锐润洒萨赛伞丧扫涩杀纱筛晒伤赏烧绍设摄审肾渗声胜圣师诗湿时识实蚀驶势视试饰适释寿兽书输术树竖数帅双谁顺说硕丝饲松讼诉肃虽随岁孙损缩锁态摊贪谈叹汤烫涛讨腾体条调贴铁听厅图涂团推颓蜕脱驮湾弯万网为围违伟伪纬卫温闻稳问卧乌无吴务误雾牺习袭戏细虾峡狭吓鲜闲贤显险现宪献乡详响项萧销晓协胁写谢兴绪续轩悬选学寻讯压亚严岩盐颜厌验扬阳养样瑶药爷业叶页医仪遗艺忆议异译阴银隐应营赢影拥优邮犹游诱于鱼渔与语狱预远愿约跃云运杂灾载暂赞脏则择泽责贼赠扎闸诈斋债战张涨账赵这针诊阵争征证郑织职执纸质滞钟种众昼皱猪诸烛嘱著筑专砖转赚桩装壮坠准资踪总纵组钻";
  function detectLang(text) {
    const p = protectTokens(text).text.replace(/⟦\d+⟧/g, " ");
    const count = (re) => (p.match(re) || []).length;
    const kana = count(/[\u3040-\u30FF\u31F0-\u31FF]/g);
    const hangul = count(/[\uAC00-\uD7A3]/g);
    const han = count(/[\u4E00-\u9FFF]/g);
    const cyrillic = count(/[\u0400-\u04FF]/g);
    const arabic = count(/[\u0600-\u06FF]/g);
    const thai = count(/[\u0E00-\u0E7F]/g);
    const devanagari = count(/[\u0900-\u097F]/g);
    const latin = count(/[A-Za-zÀ-ÖØ-öø-ÿ]/g);
    const scripts = [["ja", kana], ["ko", hangul], ["zh", han], ["ru", cyrillic],
                     ["ar", arabic], ["th", thai], ["hi", devanagari], ["latin", latin]];
    scripts.sort((a, b) => b[1] - a[1]);
    if (!scripts[0][1]) return "unknown";
    const top = scripts[0][0];
    if (top === "zh") {
      // 有簡體專用字 → 簡中（翻成繁中）；無 → 視為繁中（純漢字日文短句可能誤判，誠實限制）
      for (const c of p) if (SIMPLIFIED_ONLY.includes(c)) return "zh-CN";
      return "zh-TW";
    }
    if (top !== "latin") return top;
    const lower = " " + p.toLowerCase().replace(/[^a-zà-öø-ÿ ]/g, " ") + " ";
    const hits = (words) => words.reduce((n, w) => n + (lower.includes(" " + w + " ") ? 1 : 0), 0);
    const cand = [
      ["es", hits(["el","la","los","las","una","que","es","muy","gracias","hola","por","con"]) + count(/[ñ¡¿]/g) * 2],
      ["fr", hits(["le","la","les","des","est","merci","bonjour","je","tu","avec","pour"]) + count(/[àâçéèêëîïôûù]/g)],
      ["de", hits(["der","die","das","und","ist","ich","danke","nicht","mit","für"]) + count(/[äöüß]/g) * 2],
      ["pt", hits(["o","a","os","as","obrigado","muito","não","com","para"]) + count(/[ãõç]/g)],
      ["it", hits(["il","lo","gli","che","grazie","ciao","non","con","per"])],
      ["vi", count(/[ăâđêôơưàảãạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]/g)],
      ["id", hits(["yang","dan","ini","itu","terima","kasih","tidak","dengan","untuk"])],
      ["en", hits(["the","is","are","you","this","that","thanks","hello","with","for","and"])]
    ].sort((a, b) => b[1] - a[1]);
    return cand[0][1] > 0 ? cand[0][0] : "en";
  }
  // 回傳 {translate, lang, label, reason}
  function shouldTranslate(text, opts) {
    opts = opts || {};
    const target = opts.targetLang || "zh-TW";
    const mode = opts.chatLangMode || "skip-target"; // skip-target | only-selected | all
    const lang = detectLang(text);
    const label = LANG_LABELS[lang] || lang;
    if (!isTranslatable(text)) return { translate: false, lang, label, reason: "純表情／連結／數字／刷屏語，不送翻譯" };
    if (mode === "all") return { translate: true, lang, label, reason: "全翻模式" };
    if (mode === "only-selected") {
      const sel = opts.chatLangs || ["ja", "en", "ko"];
      return sel.includes(lang)
        ? { translate: true, lang, label, reason: "選定語系" }
        : { translate: false, lang, label, reason: "未選定此語系，只顯示原文" };
    }
    if (lang === target) return { translate: false, lang, label, reason: "已是目標語言，只顯示原文" };
    return { translate: true, lang, label, reason: "非目標語言" };
  }

  // 同句短時間重複用翻譯快取（5 分鐘、300 則）
  function createTranslationCache(opts) {
    opts = opts || {};
    const ttl = opts.ttlMs || 5 * 60 * 1000, max = opts.max || 300;
    const now = opts.now || (() => Date.now());
    const map = new Map();
    return {
      get(key) {
        const e = map.get(key);
        if (!e) return null;
        if (now() - e.ts > ttl) { map.delete(key); return null; }
        return e.value;
      },
      set(key, value) {
        map.set(key, { value, ts: now() });
        if (map.size > max) map.delete(map.keys().next().value);
      },
      size() { return map.size; }
    };
  }
  function normalizeRepeatKey(text) {
    return String(text || "").toLowerCase().replace(/\s+/g, " ").trim();
  }

  // 共用聊天管線：去重（id）、重複刷屏合併計數、佇列上限、每分鐘翻譯預算抽樣。
  // 冷門台（訊息少）全翻；熱門台積壓時只翻最新幾則、丟棄較舊並計數。
  // 優先訊息（Super Chat／會員／置頂／版主等）永遠翻譯：不受預算與抽樣丟棄，佇列滿時擠掉最舊非優先。
  function createPipeline(opts) {
    opts = opts || {};
    const queueMax = opts.queueMax || 60;
    const perMinute = opts.perMinute || 60;
    const repeatWindowMs = opts.repeatWindowMs || 30000;
    const now = opts.now || (() => Date.now());
    const seenIds = new Map();
    const repeats = new Map();      // normalizeRepeatKey -> {msg, count, ts}
    const queue = [];
    const sentAt = [];
    const receivedAt = [];
    const stats = { received: 0, duplicates: 0, repeats: 0, droppedQueue: 0, droppedSample: 0,
                    pausedSkipped: 0, translated: 0, errors: 0, skippedLang: 0, cacheHits: 0 };
    let paused = false;
    function prune(arr, t) { while (arr.length && t - arr[0] > 60000) arr.shift(); }
    return {
      stats,
      setPaused(v) { paused = !!v; },
      isPaused() { return paused; },
      queueLength() { return queue.length; },
      perMinuteReceived() { prune(receivedAt, now()); return receivedAt.length; },
      droppedTotal() { return stats.droppedQueue + stats.droppedSample + stats.pausedSkipped; },
      // opts.queue=false：只顯示不翻譯（已是目標語言等），仍參與去重與重複合併
      // 回傳 {status: accepted|repeat|duplicate|dropped-queue|paused|empty, msg, count}
      enqueue(msg, opts2) {
        if (!msg || !msg.text) return { status: "empty" };
        const t = now();
        stats.received += 1; receivedAt.push(t); prune(receivedAt, t);
        if (paused && !msg.priority) { stats.pausedSkipped += 1; return { status: "paused" }; }
        if (msg.id) {
          if (seenIds.has(msg.id)) { stats.duplicates += 1; return { status: "duplicate" }; }
          seenIds.set(msg.id, t);
          if (seenIds.size > 1000) seenIds.delete(seenIds.keys().next().value);
        }
        const key = normalizeRepeatKey(msg.text);
        const prev = repeats.get(key);
        if (prev && t - prev.ts < repeatWindowMs && !msg.priority) {
          prev.count += 1; prev.ts = t; stats.repeats += 1;
          return { status: "repeat", msg: prev.msg, count: prev.count };
        }
        repeats.set(key, { msg, count: 1, ts: t });
        if (repeats.size > 500) repeats.delete(repeats.keys().next().value);
        if (opts2 && opts2.queue === false) return { status: "accepted", msg, count: 1 };
        if (queue.length >= queueMax) {
          if (msg.priority) {
            const idx = queue.findIndex((m) => !m.priority);
            if (idx >= 0) { queue.splice(idx, 1); stats.droppedQueue += 1; }
            else { stats.droppedQueue += 1; return { status: "dropped-queue", msg }; }
          } else { stats.droppedQueue += 1; return { status: "dropped-queue", msg }; }
        }
        queue.push(msg);
        return { status: "accepted", msg, count: 1 };
      },
      // 取一批：優先訊息先行且不受預算限制；非優先受每分鐘預算，積壓時只留最新、丟較舊（計抽樣）
      takeBatch(maxBatch) {
        maxBatch = maxBatch || 6;
        const t = now(); prune(sentAt, t);
        const budget = Math.max(0, perMinute - sentAt.length);
        const batch = [];
        const dropped = [];
        // 優先訊息
        for (let i = 0; i < queue.length && batch.length < maxBatch;) {
          if (queue[i].priority) batch.push(queue.splice(i, 1)[0]);
          else i += 1;
        }
        const slots = Math.min(maxBatch - batch.length, budget);
        const nonPri = queue.filter((m) => !m.priority);
        if (slots > 0 && nonPri.length) {
          let chosen;
          if (nonPri.length > slots * 2) {
            // 熱門台積壓：只翻最新 slots 則，其餘較舊抽樣丟棄
            chosen = nonPri.slice(nonPri.length - slots);
            dropped.push.apply(dropped, nonPri.slice(0, nonPri.length - slots));
          } else {
            chosen = nonPri.slice(0, slots);
          }
          const chosenSet = new Set(chosen);
          const droppedSet = new Set(dropped);
          for (let i = queue.length - 1; i >= 0; i--) {
            if (chosenSet.has(queue[i]) || droppedSet.has(queue[i])) queue.splice(i, 1);
          }
          batch.push.apply(batch, chosen);
          for (let i = 0; i < chosen.length; i++) sentAt.push(t);
        } else if (nonPri.length > maxBatch) {
          // 預算耗盡：只留最新一批等下一分鐘，較舊丟棄計數（優先訊息保留）
          const excess = nonPri.slice(0, nonPri.length - maxBatch);
          dropped.push.apply(dropped, excess);
          const exSet = new Set(excess);
          for (let i = queue.length - 1; i >= 0; i--) if (exSet.has(queue[i])) queue.splice(i, 1);
        }
        stats.droppedSample += dropped.length;
        batch.droppedSample = dropped;
        return batch;
      }
    };
  }

  const core = { extractRuns, parseYouTubeMessage, parseTwitchMessage, parseTwitchIrcLine,
                 protectTokens, restoreTokens, isTranslatable, createPipeline, detectLang, shouldTranslate, createTranslationCache, normalizeRepeatKey, LANG_LABELS };
  if (typeof module !== "undefined" && module.exports) { module.exports = core; return; }
  if (typeof document === "undefined") return;

  // ---------- 瀏覽器端 ----------
  const api = (typeof browser !== "undefined") ? browser : chrome;
  const isTop = window.top === window.self;
  const host = location.hostname;
  const platform = host.includes("youtube") ? "youtube" : host.includes("twitch") ? "twitch" : "";
  if (!platform) return;

  const YT_SEL = "yt-live-chat-text-message-renderer,yt-live-chat-paid-message-renderer,yt-live-chat-membership-item-renderer,yt-live-chat-banner-renderer";
  const TW_SEL = '.chat-line__message,[data-a-target="chat-line-message"],[data-a-target="pinned-chat-message"]';

  function send(msg) {
    return new Promise((resolve) => {
      try {
        const p = api.runtime.sendMessage(msg, (r) => resolve(r || { ok: false, error: "插件背景無回應" }));
        if (p && p.catch) p.catch((e) => resolve({ ok: false, error: String(e) }));
      } catch (e) { resolve({ ok: false, error: String(e) }); }
    });
  }

  // ----- YouTube 聊天 iframe：只解析、回傳頂層 -----
  if (!isTop) {
    if (platform !== "youtube") return;
    const seenEls = new WeakSet();
    let primed = false;
    const scan = () => {
      const nodes = document.querySelectorAll(YT_SEL);
      const fresh = [];
      nodes.forEach((el) => {
        if (seenEls.has(el)) return;
        seenEls.add(el);
        if (primed) { const m = parseYouTubeMessage(el); if (m) fresh.push(m); }
      });
      primed = true; // 第一批是歷史訊息，只標記不送，避免開啟瞬間洪水
      if (fresh.length) {
        try { window.parent.postMessage({ ailtChat: 1, messages: fresh }, location.origin); } catch (e) { /* ignore */ }
      }
    };
    new MutationObserver(scan).observe(document.documentElement, { childList: true, subtree: true });
    setInterval(scan, 1500);
    scan();
    return;
  }

  // ----- 頂層頁面：UI + 管線 -----
  let settings = null;
  let panel, listEl, statusEl, chatBtn, pauseBtn, onlyBtn;
  let enabled = false, onlyTranslated = false;
  let source = "尚未連線";       // 頁面聊天 DOM / Twitch 匿名 IRC（備援）/ 未讀到
  let connState = "未啟動";
  let lastError = "";
  let domSeenAt = 0, startedAt = 0;
  let irc = null, ircChannel = "";
  const pipeline = createPipeline({ queueMax: 60, perMinute: 60 });
  const rowsByMsg = new Map();   // msg 物件 -> row 元素
  const seenEls = new WeakSet();
  let primedTop = false;
  let batchTimer = null, translating = false;

  function buildUI() {
    if (document.getElementById("ailt-chat-btn")) return;
    chatBtn = document.createElement("button");
    chatBtn.id = "ailt-chat-btn";
    chatBtn.type = "button";
    chatBtn.textContent = "聊";
    chatBtn.title = "公開聊天室翻譯開關（YouTube／Twitch）";
    chatBtn.addEventListener("click", () => setEnabled(!enabled, true));
    document.documentElement.appendChild(chatBtn);

    panel = document.createElement("div");
    panel.id = "ailt-chat-panel";
    panel.style.display = "none";
    panel.innerHTML =
      '<div id="ailt-chat-head"><strong>聊天室翻譯</strong>' +
      '<button type="button" id="ailt-chat-pause">暫停</button>' +
      '<button type="button" id="ailt-chat-only">只看譯文</button>' +
      '<button type="button" id="ailt-chat-close">關閉</button></div>' +
      '<div id="ailt-chat-status">尚未啟動</div>' +
      '<div id="ailt-chat-list"></div>';
    document.documentElement.appendChild(panel);
    listEl = panel.querySelector("#ailt-chat-list");
    statusEl = panel.querySelector("#ailt-chat-status");
    pauseBtn = panel.querySelector("#ailt-chat-pause");
    onlyBtn = panel.querySelector("#ailt-chat-only");
    pauseBtn.addEventListener("click", () => {
      pipeline.setPaused(!pipeline.isPaused());
      pauseBtn.textContent = pipeline.isPaused() ? "繼續" : "暫停";
      updateStatus();
    });
    onlyBtn.addEventListener("click", () => {
      onlyTranslated = !onlyTranslated;
      panel.classList.toggle("ailt-only-translated", onlyTranslated);
      onlyBtn.textContent = onlyTranslated ? "顯示原文" : "只看譯文";
      send({ type: "setChatPrefs", chatOnlyTranslated: onlyTranslated });
    });
    panel.querySelector("#ailt-chat-close").addEventListener("click", () => setEnabled(false, true));
  }

  function updateStatus(extra) {
    if (!statusEl) return;
    const s = pipeline.stats;
    statusEl.textContent =
      "來源：" + source + "｜連線：" + connState +
      "｜近一分鐘 " + pipeline.perMinuteReceived() + " 則｜已譯 " + s.translated +
      "｜丟棄 " + pipeline.droppedTotal() + "（佇列滿 " + s.droppedQueue +
      "／抽樣 " + s.droppedSample + "／暫停 " + s.pausedSkipped + "）" +
      "｜重複合併 " + s.repeats + "｜語系略過 " + s.skippedLang + "｜快取命中 " + s.cacheHits +
      "｜模式：" + ((settings && settings.chatLangMode) === "all" ? "全翻"
        : (settings && settings.chatLangMode) === "only-selected" ? "只翻選定語系" : "已是目標語言不翻") +
      (pipeline.isPaused() ? "｜已暫停（新訊息不處理）" : "") +
      (lastError ? "｜最近錯誤：" + lastError : "") +
      (extra ? "｜" + extra : "");
  }

  function addRow(msg, note) {
    const row = document.createElement("div");
    row.className = "ailt-chat-row";
    const head = document.createElement("div");
    head.className = "ailt-chat-author";
    head.textContent = msg.author + (msg.priorityLabel ? "（" + msg.priorityLabel + "）" : "");
    const orig = document.createElement("div");
    orig.className = "ailt-chat-orig";
    orig.textContent = msg.text;
    const trans = document.createElement("div");
    trans.className = "ailt-chat-trans";
    trans.textContent = note || "翻譯中…";
    row.appendChild(head); row.appendChild(orig); row.appendChild(trans);
    listEl.appendChild(row);
    while (listEl.children.length > 50) listEl.removeChild(listEl.firstChild);
    listEl.scrollTop = listEl.scrollHeight;
    rowsByMsg.set(msg, { trans, head, baseHead: head.textContent });
    return trans;
  }

  function setRowNote(msg, text) {
    const r = rowsByMsg.get(msg);
    if (r) r.trans.textContent = text;
  }
  function setRowRepeat(msg, count) {
    const r = rowsByMsg.get(msg);
    if (r) r.head.textContent = r.baseHead + " ×" + count;
  }
  const translationCache = createTranslationCache({});

  function ingest(msg, fromSource) {
    if (!enabled) return;
    domSeenAt = Date.now();
    if (fromSource) source = fromSource;
    connState = "讀取中";
    const decision = shouldTranslate(msg.text, settings || {});
    msg.lang = decision.lang; msg.langLabel = decision.label;
    const backendReady = !!(settings && settings.backendReady);
    // 優先訊息永遠翻譯（即使已是目標語言也顯示譯文/原文對照，不受語系略過）
    const wantTranslate = backendReady && (decision.translate || (msg.priority && isTranslatable(msg.text)));
    const r = pipeline.enqueue(msg, { queue: wantTranslate });
    if (r.status === "repeat") {
      setRowRepeat(r.msg, r.count);
    } else if (r.status === "accepted") {
      if (!backendReady) {
        addRow(msg, "[" + decision.label + "] 未翻譯：尚未設定後端。點插件圖示→後端設定，填雲端端點金鑰或 Windows 本地版位址；插件本身不含模型、不能連 Muse。");
      } else if (!wantTranslate) {
        pipeline.stats.skippedLang += 1;
        addRow(msg, "[" + decision.label + "] " + decision.reason);
      } else {
        addRow(msg, "[" + decision.label + "] 翻譯中…");
        scheduleBatch();
      }
    } else if (r.status === "dropped-queue") {
      addRow(msg, "[" + decision.label + "]（訊息太快，佇列已滿已丟棄翻譯；原文如上）");
    }
    updateStatus();
  }

  function scheduleBatch() {
    if (batchTimer || translating) return;
    batchTimer = setTimeout(runBatch, 1200);
  }

  async function runBatch() {
    batchTimer = null;
    if (!enabled || translating) return;
    if (!settings || !settings.backendReady) {
      // 無後端：清掉佇列（原文已顯示並明講缺後端），不假裝翻譯
      let b; do { b = pipeline.takeBatch(60); } while (b.length);
      updateStatus("尚未設定後端：點插件圖示→後端設定。未設定前只顯示原文。");
      return;
    }
    const batch = pipeline.takeBatch(6);
    if (batch.droppedSample) {
      for (const m of batch.droppedSample) setRowNote(m, "（訊息太快，已抽樣略過翻譯；原文如上）");
    }
    const todoAll = batch.filter((m) => isTranslatable(m.text));
    const todo = [];
    for (const m of todoAll) {
      const cached = translationCache.get(normalizeRepeatKey(m.text));
      if (cached) {
        setRowNote(m, "[" + (m.langLabel || "?") + "] " + cached);
        pipeline.stats.translated += 1; pipeline.stats.cacheHits += 1;
      } else todo.push(m);
    }
    if (!todo.length) { if (pipeline.queueLength()) scheduleBatch(); updateStatus(); return; }
    translating = true;
    const protectedList = todo.map((m) => protectTokens(m.text));
    try {
      const r = await send({ type: "translateBatch", texts: protectedList.map((p) => p.text) });
      if (r.ok && Array.isArray(r.results)) {
        todo.forEach((m, i) => {
          const res = r.results[i] || { ok: false, error: "後端未回傳此則" };
          if (res.ok) {
            const restored = restoreTokens(res.translated, protectedList[i].tokens);
            translationCache.set(normalizeRepeatKey(m.text), restored);
            setRowNote(m, "[" + (m.langLabel || "?") + "] " + restored);
            pipeline.stats.translated += 1;
          } else {
            setRowNote(m, "翻譯失敗（原文如上）：" + (res.error || "未知錯誤"));
            pipeline.stats.errors += 1;
            lastError = res.error || "翻譯失敗";
          }
        });
        connState = "讀取中（後端 " + (r.backend || "?") + "）";
      } else {
        todo.forEach((m) => setRowNote(m, "翻譯失敗（原文如上）：" + (r.error || "後端無回應")));
        pipeline.stats.errors += todo.length;
        lastError = (r.error || "後端無回應") + "；下一步：檢查後端設定與連線測試";
      }
    } finally {
      translating = false;
      updateStatus();
      if (pipeline.queueLength()) scheduleBatch();
    }
  }

  // ----- DOM 掃描（頂層；YouTube 行動版內嵌聊天、Twitch 聊天欄） -----
  function scanDOM() {
    if (!enabled) return;
    const sel = platform === "youtube" ? YT_SEL : TW_SEL;
    const nodes = document.querySelectorAll(sel);
    let fresh = 0;
    nodes.forEach((el) => {
      if (seenEls.has(el)) return;
      seenEls.add(el);
      if (!primedTop) return; // 第一批歷史訊息只標記
      const m = platform === "youtube" ? parseYouTubeMessage(el) : parseTwitchMessage(el);
      if (m) { fresh += 1; ingest(m, "頁面聊天 DOM"); }
    });
    if (!primedTop && nodes.length) primedTop = true;
    if (fresh) updateStatus();
  }

  function chatUnavailableHint() {
    const bodyText = (document.body && document.body.innerText || "").slice(0, 20000);
    if (/members.only|會員專屬|仅限会员|僅限會員/i.test(bodyText))
      return "此直播聊天可能為會員限定，公開 DOM 讀不到訊息；不會繞過限制。";
    if (/chat is disabled|聊天室已關閉|聊天已停用|chat.*turned off/i.test(bodyText))
      return "此直播聊天已關閉，讀不到訊息。";
    if (platform === "youtube")
      return "尚未讀到聊天訊息：請先開啟播放頁的聊天室欄位（直播中才有）；會員限定或聊天關閉時讀不到，不會繞過限制。";
    return "尚未讀到聊天訊息：請確認在直播頻道頁且聊天欄已開啟；將嘗試匿名 IRC 備援。";
  }

  // ----- Twitch 匿名 IRC 備援 -----
  function twitchChannel() {
    const parts = location.pathname.split("/").filter(Boolean);
    if (!parts.length) return "";
    const reserved = ["videos", "directory", "settings", "subscriptions", "following", "search", "downloads", "jobs", "turbo", "prime", "wallet", "drops", "inventory"];
    const c = parts[0].toLowerCase();
    return reserved.includes(c) ? "" : c;
  }
  function startIrcFallback() {
    if (irc || platform !== "twitch") return;
    const channel = twitchChannel();
    if (!channel) { updateStatus("目前頁面不是頻道頁，無法用 IRC 備援；請到直播頻道頁。"); return; }
    ircChannel = channel;
    connState = "IRC 備援連線中（#" + channel + "）";
    updateStatus();
    try {
      irc = new WebSocket("wss://irc-ws.chat.twitch.tv:443");
    } catch (e) {
      lastError = "IRC 備援無法建立：" + e.message;
      connState = "未連線";
      updateStatus(chatUnavailableHint());
      return;
    }
    irc.onopen = () => {
      // 匿名唯讀：justinfan 隨機編號 + 公開的匿名密碼慣例，不需登入、不能發言
      irc.send("PASS SCHMOOPIIE");
      irc.send("NICK justinfan" + Math.floor(10000 + Math.random() * 89999));
      irc.send("CAP REQ :twitch.tv/tags");
      irc.send("JOIN #" + channel);
      connState = "IRC 備援已連線（#" + channel + "，等待訊息）";
      source = "Twitch 匿名 IRC（備援，DOM 未讀到）";
      updateStatus();
    };
    irc.onmessage = (ev) => {
      for (const line of String(ev.data).split("\r\n")) {
        if (line.startsWith("PING")) { try { irc.send("PONG :tmi.twitch.tv"); } catch (e) { /* ignore */ } continue; }
        const m = parseTwitchIrcLine(line);
        if (m) ingest(m, "Twitch 匿名 IRC（備援）");
      }
    };
    irc.onerror = () => { lastError = "IRC 備援連線錯誤（網路或 Twitch 拒絕匿名連線）"; updateStatus(); };
    irc.onclose = () => {
      irc = null;
      if (enabled) { connState = "IRC 備援已斷線"; updateStatus("可關閉再開啟聊天翻譯重連；DOM 路徑仍會繼續嘗試。"); }
    };
  }
  function stopIrc() {
    if (irc) { try { irc.close(); } catch (e) { /* ignore */ } irc = null; }
  }

  let domObserver = null, scanTimer = null, hintTimer = null;
  function setEnabled(on, persist) {
    enabled = !!on;
    buildUI();
    panel.style.display = enabled ? "" : "none";
    chatBtn.classList.toggle("ailt-on", enabled);
    if (persist) send({ type: "setChatPrefs", chatEnabled: enabled });
    if (enabled) {
      startedAt = Date.now(); domSeenAt = 0; primedTop = false; lastError = "";
      source = "頁面聊天 DOM（偵測中）"; connState = "偵測中";
      if (!settings || !settings.backendReady)
        updateStatus("尚未設定後端：只會顯示原文。點插件圖示→後端設定，填雲端端點金鑰或 Windows 本地版位址。");
      else updateStatus();
      scanDOM();
      domObserver = new MutationObserver(scanDOM);
      domObserver.observe(document.documentElement, { childList: true, subtree: true });
      scanTimer = setInterval(scanDOM, 1500);
      hintTimer = setTimeout(() => {
        if (!enabled || domSeenAt) return;
        if (platform === "twitch") startIrcFallback();
        else { connState = "未讀到訊息"; updateStatus(chatUnavailableHint()); }
      }, 8000);
    } else {
      if (domObserver) { domObserver.disconnect(); domObserver = null; }
      if (scanTimer) { clearInterval(scanTimer); scanTimer = null; }
      if (hintTimer) { clearTimeout(hintTimer); hintTimer = null; }
      if (batchTimer) { clearTimeout(batchTimer); batchTimer = null; }
      stopIrc();
      connState = "未啟動";
    }
  }

  // YouTube 聊天 iframe 回傳
  window.addEventListener("message", (ev) => {
    if (!enabled || ev.origin !== location.origin) return;
    const d = ev.data;
    if (!d || d.ailtChat !== 1 || !Array.isArray(d.messages)) return;
    for (const m of d.messages) {
      if (m && m.text) ingest({ id: m.id || "", platform: "youtube", author: m.author || "（未知作者）", text: m.text, kind: m.kind || "text", priority: !!m.priority, priorityLabel: m.priorityLabel || "" }, "頁面聊天 DOM（聊天欄）");
    }
  });

  async function init() {
    buildUI();
    const r = await send({ type: "getSettings" });
    settings = r.ok ? r.settings : { backendReady: false, chatEnabled: false, chatOnlyTranslated: false };
    onlyTranslated = !!settings.chatOnlyTranslated;
    if (onlyTranslated) {
      panel.classList.add("ailt-only-translated");
      onlyBtn.textContent = "顯示原文";
    }
    if (settings.chatEnabled) setEnabled(true, false);
    api.storage.onChanged.addListener(async () => {
      const r2 = await send({ type: "getSettings" });
      if (r2.ok) { settings = r2.settings; if (enabled) updateStatus(); }
    });
    // SPA 換頁（換直播）時重置 DOM 標記與 IRC 頻道
    let lastPath = location.pathname;
    setInterval(() => {
      if (location.pathname === lastPath) return;
      lastPath = location.pathname;
      primedTop = false;
      if (enabled && platform === "twitch" && irc && twitchChannel() !== ircChannel) {
        stopIrc(); domSeenAt = 0;
        setTimeout(() => { if (enabled && !domSeenAt) startIrcFallback(); }, 8000);
      }
    }, 2000);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
