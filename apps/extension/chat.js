// 愛翻譯（AI 翻譯） — 公開直播聊天室／彈幕翻譯（YouTube / Twitch / Bilibili 彈幕 v0.7.2）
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
    const tsEl = q(el, "#timestamp") || q(el, '[id="timestamp"]');
    return {
      id: attr(el, "id") || "",
      platform: "youtube",
      timeLabel: extractRuns(tsEl), // 直播時鐘或重播影片時間戳（DOM 有才顯示）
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
    const tsEl = q(el, ".chat-line__timestamp") || q(el, '[data-a-target="chat-timestamp"]');
    return {
      id: attr(el, "data-id") || attr(el, "id") || "",
      platform: "twitch",
      timeLabel: extractRuns(tsEl), // 直播時鐘或 VOD 重播影片時間戳（DOM 有才顯示）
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
    let timeLabel = "";
    const sentTs = Number(tags["tmi-sent-ts"]);
    if (sentTs > 0) { const d = new Date(sentTs); timeLabel = String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0"); }
    return {
      id: tags.id || "",
      platform: "twitch",
      timeLabel,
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


  // ---------- v0.5.0：聊天三狀態 / 搜尋 / 發言填框（純函式，fixture 可測） ----------

  // 三狀態判定：live（直播中）/ replay（已結束存檔聊天重播）/ none（無聊天室）/ unknown（訊號不足）
  // signals 由瀏覽器端從頁面 DOM 蒐集；本函式只做判定，不猜測不存在的聊天。
  function detectChatState(s) {
    s = s || {};
    const platform = s.platform || "";
    const path = s.pathname || "";
    const mk = (state, label, hint) => ({
      state, label, hint,
      canIrcFallback: platform === "twitch" && state === "live",
      canSend: state === "live"
    });
    if (s.chatDisabled) return mk("none", "無聊天室", "此頁聊天已關閉，讀不到訊息，也不能發言。");
    if (s.membersOnly && !s.hasChat) return mk("none", "無聊天室（會員限定）", "聊天可能為會員限定，公開 DOM 讀不到；不會繞過限制。");
    if (platform === "bilibili") {
      if (s.isBilibiliLive)
        return s.hasDanmaku
          ? mk("live", "Bilibili 直播彈幕", "讀取頁面彈幕 DOM（聊天列表優先、浮動彈幕備援），依聊天預設語言偵測/去重/抽樣翻譯；Index 精修俚語經本地版代理。讀不到彈幕照實降級，不讀 Cookie、不連彈幕伺服器。")
          : mk("unknown", "Bilibili 直播（未讀到彈幕）", "尚未讀到彈幕 DOM：請確認彈幕/聊天欄已開啟且有人發言；若頁面改版或彈幕關閉，插件照實降級、不產生假彈幕，也不讀 Cookie。");
      if (s.hasDanmaku) return mk("replay", "Bilibili 彈幕（影片）", "讀取頁面彈幕 DOM 跟隨播放呈現翻譯；影片彈幕不能發言，發言請到直播頁。");
      return mk("none", "無彈幕", "此 Bilibili 頁面未讀到彈幕 DOM（可能彈幕關閉、無人發言或頁面改版）；插件照實降級，不讀 Cookie、不連彈幕伺服器。");
    }
    if (platform === "twitch" && /^\/videos\/\d+/.test(path)) {
      return s.hasChat
        ? mk("replay", "存檔聊天重播", "跟隨影片進度讀取頁面聊天重播 DOM；seek 後重新對齊。Twitch IRC 不適用重播。")
        : mk("none", "無聊天室", "此存檔沒有聊天重播（可能未開啟或已過期）。");
    }
    if (platform === "youtube") {
      if (s.hasReplay) return mk("replay", "存檔聊天重播", "跟隨影片進度讀取聊天重播 DOM；seek 後重新對齊。YouTube 無 Innertube 備援。");
      if (s.isLive) return mk("live", "直播中", "讀取頁面公開聊天 DOM。");
      if (s.isWatchPage && s.hasChat) return mk("replay", "存檔聊天重播", "已結束直播的聊天重播，跟隨影片進度呈現；seek 後重新對齊。");
      if (s.isWatchPage) return mk("none", "無聊天室", "一般影片或聊天未開啟／已關閉，沒有聊天室可翻譯。");
      return mk("none", "無聊天室", "不在播放頁；請先開啟直播或存檔影片頁。");
    }
    if (platform === "twitch") {
      if (s.isLive) return mk("live", "直播中", "讀取頁面聊天 DOM，讀不到時匿名 IRC 備援。");
      if (s.hasChat) return mk("unknown", "聊天室（未確認直播中）", "讀到聊天欄但未偵測到直播標記；仍嘗試讀取 DOM，不啟動 IRC 備援。");
      if (s.isChannelPage) return mk("none", "無聊天室", "頻道目前未直播或聊天欄未開啟。");
      return mk("none", "無聊天室", "不在頻道／存檔頁；請先開啟直播頻道或存檔頁。");
    }
    return mk("none", "無聊天室", "不支援的頁面。");
  }

  // 免金鑰搜尋：只組平台自己的搜尋頁網址，不假裝全平台彙整。
  function buildSearchUrl(platform, query, liveOnly) {
    const q = encodeURIComponent(String(query || "").trim());
    if (!q) return "";
    if (platform === "twitch") {
      // Twitch 無公開直播篩選參數：開搜尋頁後由使用者點「直播」分頁，或用面板「讀本頁結果」篩直播徽章。
      return "https://www.twitch.tv/search?term=" + q;
    }
    if (platform === "bilibili") return "https://search.bilibili.com/video?keyword=" + q;
    // YouTube sp=EgJAAQ== 為平台搜尋的直播篩選參數；實際結果以平台搜尋頁為準。
    return "https://www.youtube.com/results?search_query=" + q + (liveOnly ? "&sp=EgJAAQ%3D%3D" : "");
  }

  // 解析搜尋頁 DOM 擷取的候選項（瀏覽器端只負責蒐集 href/title/badge 文字）。
  function parseSearchItems(platform, items, liveOnly) {
    const seen = new Set(); const out = [];
    for (const it of items || []) {
      if (!it || !it.href || !it.title) continue;
      let href = String(it.href);
      try { href = new URL(href, platform === "twitch" ? "https://www.twitch.tv" : platform === "bilibili" ? "https://www.bilibili.com" : "https://www.youtube.com").href; } catch (e) { continue; }
      const badge = String(it.badge || "");
      let kind = "video";
      if (/直播中|live now|^\s*live\s*$/i.test(badge)) kind = "live";
      else if (/\/videos\/\d+/.test(href) || /存檔|vod|重播/i.test(badge)) kind = "vod";
      else if (platform === "twitch" && /^https:\/\/www\.twitch\.tv\/[A-Za-z0-9_]+\/?$/.test(href)) kind = "channel";
      if (liveOnly && kind !== "live") continue;
      if (seen.has(href)) continue;
      seen.add(href);
      out.push({ href, title: String(it.title).trim().slice(0, 120), kind,
                 kindLabel: kind === "live" ? "直播中" : kind === "vod" ? "存檔（聊天重播）" : kind === "channel" ? "頻道" : "影片" });
      if (out.length >= 20) break;
    }
    return out;
  }

  // 發言填框：借瀏覽器已登入的頁面聊天輸入框，不需 OAuth、不內建共用 Client ID。
  const SEND_INPUT_SEL = {
    youtube: ['yt-live-chat-message-input-renderer #input[contenteditable]',
              'yt-live-chat-message-input-renderer div[contenteditable="true"]',
              '#chat-input #input[contenteditable]',
              'yt-live-chat-message-input-renderer [contenteditable]'],
    bilibili: ['textarea.chat-input', '.chat-input textarea',
               'textarea[placeholder*="彈幕"]', 'textarea[placeholder*="弹幕"]',
               'input[placeholder*="彈幕"]', 'input[placeholder*="弹幕"]',
               '.danmaku-input textarea', '[class*="danmaku"] textarea'],
    twitch: ['textarea[data-a-target="chat-input"]',
             '[data-a-target="chat-input"]',
             'textarea[placeholder*="傳送訊息"]',
             'textarea[placeholder*="Send a message"]']
  };
  const SEND_BUTTON_SEL = {
    youtube: ['yt-live-chat-message-input-renderer #send-button button',
              '#send-button button',
              'button[aria-label*="傳送"]',
              'button[aria-label*="Send"]'],
    bilibili: ['.chat-send-button', 'button[class*="send"]'],
    twitch: ['button[data-a-target="chat-send-button"]',
             '[data-a-target="chat-send-button"]']
  };
  function trySelectors(root, list) {
    if (!root || !root.querySelector) return null;
    for (const sel of list || []) {
      try { const el = root.querySelector(sel); if (el) return el; } catch (e) { /* 選擇器不支援就跳過 */ }
    }
    return null;
  }
  function setInputValue(el, text) {
    if (!el) return false;
    try { if (el.focus) el.focus(); } catch (e) { /* ignore */ }
    const tag = (el.tagName || "").toUpperCase();
    if (tag === "TEXTAREA" || tag === "INPUT") {
      // 用原生 setter 讓 React 等框架感知變更（Twitch）；失敗退回直接賦值。
      let done = false;
      try {
        const proto = tag === "TEXTAREA" ? (typeof HTMLTextAreaElement !== "undefined" && HTMLTextAreaElement.prototype)
                                         : (typeof HTMLInputElement !== "undefined" && HTMLInputElement.prototype);
        const desc = proto && Object.getOwnPropertyDescriptor(proto, "value");
        if (desc && desc.set) { desc.set.call(el, text); done = true; }
      } catch (e) { /* ignore */ }
      if (!done) el.value = text;
    } else {
      el.textContent = text; // contenteditable（YouTube 聊天輸入框）
    }
    for (const type of ["input", "change"]) {
      try {
        const ev = typeof Event !== "undefined" ? new Event(type, { bubbles: true }) : { type, bubbles: true };
        if (el.dispatchEvent) el.dispatchEvent(ev);
      } catch (e) { /* ignore */ }
    }
    const now = (tag === "TEXTAREA" || tag === "INPUT") ? el.value : el.textContent;
    return String(now || "").includes(text);
  }
  // 只在使用者預覽確認後呼叫；sendIt=false 只填入不送出。
  function fillAndMaybeSend(root, platform, text, sendIt) {
    const clean = String(text || "").trim();
    if (!clean) return { ok: false, stage: "empty", error: "沒有可送出的譯文，請先翻譯預覽。" };
    const input = trySelectors(root, SEND_INPUT_SEL[platform]);
    if (!input) return { ok: false, stage: "no-input",
      error: "找不到頁面聊天輸入框：可能尚未登入、聊天欄未開啟、聊天已關閉，或平台改版。下一步：先在頁面登入並開啟聊天欄，再重試；或用「複製譯文」手動貼上。" };
    if (!setInputValue(input, clean)) return { ok: false, stage: "fill-failed",
      error: "填入輸入框失敗（平台可能改版）。請用「複製譯文」手動貼上。" };
    if (!sendIt) return { ok: true, stage: "filled", error: "" };
    const btn = trySelectors(root, SEND_BUTTON_SEL[platform]);
    if (!btn || btn.disabled) return { ok: false, stage: "no-send-button",
      error: "已填入輸入框，但找不到可用的送出按鈕（可能未登入或平台改版）；請在頁面聊天欄自行按送出，或複製譯文手動貼上。" };
    try { btn.click(); } catch (e) {
      return { ok: false, stage: "send-failed", error: "按下送出按鈕失敗：" + (e && e.message || e) + "；譯文已填入，請自行按送出。" };
    }
    return { ok: true, stage: "sent", error: "" };
  }

  const core = { extractRuns, parseYouTubeMessage, parseTwitchMessage, parseTwitchIrcLine,
                 protectTokens, restoreTokens, isTranslatable, createPipeline, detectLang, shouldTranslate, createTranslationCache, normalizeRepeatKey, LANG_LABELS,
                 detectChatState, buildSearchUrl, parseSearchItems, fillAndMaybeSend, setInputValue, SEND_INPUT_SEL, SEND_BUTTON_SEL };
  if (typeof module !== "undefined" && module.exports) { module.exports = core; return; }
  if (typeof document === "undefined") return;

  // ---------- 瀏覽器端 ----------
  const api = (typeof browser !== "undefined") ? browser : chrome;
  const isTop = window.top === window.self;
  const host = location.hostname;
  const platform = host.includes("youtube") ? "youtube" : host.includes("twitch") ? "twitch" : /(^|\.)bilibili\.com$/i.test(host) ? "bilibili" : "";
  if (!platform) return;

  const YT_SEL = "yt-live-chat-text-message-renderer,yt-live-chat-paid-message-renderer,yt-live-chat-membership-item-renderer,yt-live-chat-banner-renderer";
  const TW_SEL = '.chat-line__message,[data-a-target="chat-line-message"],[data-a-target="pinned-chat-message"]';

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

  // ----- YouTube 聊天 iframe：解析回傳頂層；接收 seek 重置與發言填框 -----
  if (!isTop) {
    if (platform !== "youtube") return;
    const isReplayFrame = /live_chat_replay/.test(location.pathname + location.search);
    let seenEls = new Set();
    let primed = false;
    const scan = () => {
      const nodes = Array.from(document.querySelectorAll(YT_SEL));
      let fresh = [];
      if (!primed) {
        // 直播：第一批歷史只標記；重播：顯示目前進度附近最新 15 則
        nodes.forEach((el) => seenEls.add(el));
        if (isReplayFrame) fresh = nodes.slice(-15).map(parseYouTubeMessage).filter(Boolean);
        primed = true;
      } else {
        nodes.forEach((el) => {
          if (seenEls.has(el)) return;
          seenEls.add(el);
          const m = parseYouTubeMessage(el); if (m) fresh.push(m);
        });
      }
      if (seenEls.size > 4000) seenEls = new Set(nodes);
      if (fresh.length) {
        try { window.parent.postMessage({ ailtChat: 1, messages: fresh, replay: isReplayFrame }, location.origin); } catch (e) { /* ignore */ }
      }
    };
    window.addEventListener("message", (ev) => {
      if (ev.origin !== location.origin) return;
      const d = ev.data || {};
      if (d.ailtReset === 1) { seenEls = new Set(); primed = false; scan(); }
      if (d.ailtSend === 1) {
        const r = fillAndMaybeSend(document, "youtube", d.text, !!d.sendIt);
        try { window.parent.postMessage({ ailtSendResult: 1, reqId: d.reqId, result: r }, location.origin); } catch (e) { /* ignore */ }
      }
    });
    new MutationObserver(scan).observe(document.documentElement, { childList: true, subtree: true });
    setInterval(scan, 1500);
    scan();
    return;
  }

  // ----- 頂層頁面：UI + 管線 -----
  let settings = null;
  let panel, listEl, statusEl, emptyEl, chatBtn, pauseBtn, onlyBtn, latestBtn, stateBadge;
  let composeEl, sendLangEl, previewEl, sendBtn, fillBtn, composeNote, searchResultsEl;
  let enabled = false, onlyTranslated = false, collapsed = false;
  let source = "尚未連線";
  let connState = "未啟動";
  let lastError = "";
  let domSeenAt = 0, startedAt = 0;
  let irc = null, ircChannel = "";
  let chatState = detectChatState({ platform, pathname: location.pathname });
  let follow = true, pendingNew = 0, replayPrimed = false, lastVideoTime = -1;
  const pipeline = createPipeline({ queueMax: 60, perMinute: 60 });
  const rowsByMsg = new Map();
  let seenEls = new Set();
  let primedTop = false;
  let batchTimer = null, translating = false;
  let previewText = "", sendReqSeq = 0;
  const sendWaiters = new Map();

  const SEND_LANGS = [["ja", "日本語"], ["en", "English"], ["ko", "한국어"], ["zh-CN", "簡體中文"], ["zh-TW", "繁體中文"], ["es", "español"], ["fr", "français"], ["de", "Deutsch"], ["vi", "Tiếng Việt"], ["th", "ไทย"], ["id", "Bahasa Indonesia"]];

  function buildUI() {
    if (document.getElementById("ailt-chat-btn")) return;
    chatBtn = document.createElement("button");
    chatBtn.id = "ailt-chat-btn"; chatBtn.type = "button";
    chatBtn.textContent = "聊";
    chatBtn.title = platform === "bilibili" ? "Bilibili 彈幕翻譯開關（彈幕／發言草稿填框／搜尋）" : "聊天室翻譯開關（直播／存檔重播／發言／搜尋）";
    chatBtn.addEventListener("click", () => setEnabled(!enabled, true));
    document.documentElement.appendChild(chatBtn);

    panel = document.createElement("div");
    panel.id = "ailt-chat-panel";
    panel.style.display = "none";
    panel.innerHTML =
      '<div id="ailt-chat-head"><strong>聊天室翻譯</strong><span id="ailt-chat-state"></span>' +
      '<button type="button" id="ailt-chat-pause">暫停</button>' +
      '<button type="button" id="ailt-chat-only">只看譯文</button>' +
      '<button type="button" id="ailt-chat-collapse">收合</button>' +
      '<button type="button" id="ailt-chat-close">關閉</button></div>' +
      '<div id="ailt-chat-body">' +
      '<div id="ailt-chat-status">尚未啟動</div>' +
      '<details id="ailt-chat-stats"><summary>聊天統計</summary><div id="ailt-chat-stats-body"></div></details>' +
      '<div id="ailt-chat-empty"></div>' +
      '<div id="ailt-chat-list"></div>' +
      '<button type="button" id="ailt-chat-latest" style="display:none">↓ 回到底部</button>' +
      '<div id="ailt-chat-controls">' +
      '<button type="button" id="ailt-font-dec">字體－</button><button type="button" id="ailt-font-inc">字體＋</button>' +
      '<button type="button" id="ailt-height">面板高度</button>' +
      '<label><input type="checkbox" id="ailt-overlay"> 全螢幕疊加</label>' +
      '<label>透明度 <input type="range" id="ailt-opacity" min="0.35" max="1" step="0.05"></label></div>' +
      '<details id="ailt-search-box"><summary>搜尋直播（DOM／Twitch 目錄備援／Helix）</summary>' +
      '<div class="ailt-row"><input id="ailt-search-q" type="text" placeholder="關鍵字（頻道／主題）">' +
      '<label><input type="checkbox" id="ailt-search-live" checked> 只看直播</label></div>' +
      '<div class="ailt-row"><button type="button" id="ailt-search-open">開啟平台搜尋頁</button>' +
      '<button type="button" id="ailt-search-read">讀本頁搜尋結果</button></div>' +
      '<div class="ailt-row"><button type="button" id="ailt-search-twitch">Twitch 目錄備援／Helix 搜尋</button>' +
      '<button type="button" id="ailt-search-next" style="display:none">下一頁（Helix）</button></div>' +
      '<div class="ailt-note">搜尋三路、來源明講：①頁面 DOM（主路徑）：開啟平台自己的搜尋頁（YouTube 帶直播篩選參數；Twitch 請點「直播」分頁），再用「讀本頁搜尋結果」讀該頁 DOM，點結果開頁並自動開聊天翻譯（含存檔重播）。②Twitch 免金鑰公開目錄備援：精確頻道／分類＋熱門與中・日・英・韓目錄過濾，非全站搜尋。③Twitch 官方登入後走 Helix 完整搜尋（插件設定頁照 5 步自建 Client ID 登入；未設定時下方會給引導）。</div>' +
      '<div id="ailt-search-results"></div></details>' +
      '<details id="ailt-compose-box"><summary>發言翻譯（填入頁面聊天框）</summary>' +
      '<textarea id="ailt-compose" rows="2" placeholder="輸入中文，譯成直播語言後預覽確認再送出"></textarea>' +
      '<div class="ailt-row"><label>譯成 <select id="ailt-send-lang"></select></label>' +
      '<label>語氣 <select id="ailt-compose-tone"><option value="polite">禮貌</option><option value="casual" selected>口語</option><option value="fan">粉絲語氣</option></select></label>' +
      '<button type="button" id="ailt-preview-btn">翻譯預覽</button></div>' +
      '<div id="ailt-preview"></div>' +
      '<div class="ailt-row"><button type="button" id="ailt-send-btn">確認送出</button>' +
      '<button type="button" id="ailt-fill-btn">只填入不送</button>' +
      '<button type="button" id="ailt-copy-btn">複製譯文</button></div>' +
      '<div class="ailt-note">借你已登入的頁面聊天輸入框送出，不需 OAuth、不內建共用 Client ID；Client ID 登入發言是 App／本地／空間版的進階路，插件不需要。未經你預覽確認不會送出；重播／無聊天室不能發言。</div>' +
      '<div id="ailt-compose-note"></div></details>' +
      '</div>';
    document.documentElement.appendChild(panel);
    const $ = (id) => panel.querySelector(id);
    listEl = $("#ailt-chat-list"); statusEl = $("#ailt-chat-status"); emptyEl = $("#ailt-chat-empty");
    pauseBtn = $("#ailt-chat-pause"); onlyBtn = $("#ailt-chat-only"); latestBtn = $("#ailt-chat-latest");
    stateBadge = $("#ailt-chat-state"); composeEl = $("#ailt-compose"); sendLangEl = $("#ailt-send-lang");
    previewEl = $("#ailt-preview"); sendBtn = $("#ailt-send-btn"); fillBtn = $("#ailt-fill-btn");
    composeNote = $("#ailt-compose-note"); searchResultsEl = $("#ailt-search-results");
    for (const [v, t] of SEND_LANGS) { const o = document.createElement("option"); o.value = v; o.textContent = t; sendLangEl.appendChild(o); }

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
    $("#ailt-chat-collapse").addEventListener("click", (e) => {
      collapsed = !collapsed;
      $("#ailt-chat-body").style.display = collapsed ? "none" : "";
      e.target.textContent = collapsed ? "展開" : "收合";
    });
    $("#ailt-chat-close").addEventListener("click", () => setEnabled(false, true));
    listEl.addEventListener("scroll", () => {
      const nearBottom = listEl.scrollHeight - listEl.scrollTop - listEl.clientHeight < 40;
      follow = nearBottom;
      if (follow) pendingNew = 0;
      updateLatestBtn();
    });
    latestBtn.addEventListener("click", () => {
      follow = true; pendingNew = 0; updateLatestBtn();
      listEl.scrollTop = listEl.scrollHeight;
    });
    const applyPrefs = () => {
      const s = settings || {};
      panel.style.fontSize = (s.chatFontSize || 14) + "px";
      listEl.style.maxHeight = (s.chatPanelHeight || 38) + "vh";
      $("#ailt-overlay").checked = s.chatOverlay !== false;
      $("#ailt-opacity").value = s.chatOverlayOpacity != null ? s.chatOverlayOpacity : 0.82;
      panel.style.setProperty("--ailt-op", String($("#ailt-opacity").value));
      sendLangEl.value = platform === "bilibili" && !panel._sendLangTouched ? "zh-CN"
        : (s.chatSendLang || (s.sourceLang && s.sourceLang !== "auto" ? s.sourceLang : "ja"));
      const toneEl = panel.querySelector("#ailt-compose-tone");
      if (toneEl && s.composeTone) toneEl.value = s.composeTone;
      $("#ailt-search-live").checked = s.searchLiveOnly !== false;
    };
    panel._applyPrefs = applyPrefs;
    const bumpFont = (d) => {
      const cur = Math.min(20, Math.max(12, ((settings && settings.chatFontSize) || 14) + d));
      if (settings) settings.chatFontSize = cur;
      panel.style.fontSize = cur + "px";
      send({ type: "setChatPrefs", chatFontSize: cur });
    };
    $("#ailt-font-dec").addEventListener("click", () => bumpFont(-1));
    $("#ailt-font-inc").addEventListener("click", () => bumpFont(1));
    $("#ailt-height").addEventListener("click", () => {
      const heights = [26, 38, 55];
      const cur = (settings && settings.chatPanelHeight) || 38;
      const next = heights[(heights.indexOf(cur) + 1) % heights.length] || 38;
      if (settings) settings.chatPanelHeight = next;
      listEl.style.maxHeight = next + "vh";
      send({ type: "setChatPrefs", chatPanelHeight: next });
    });
    $("#ailt-overlay").addEventListener("change", (e) => {
      if (settings) settings.chatOverlay = e.target.checked;
      send({ type: "setChatPrefs", chatOverlay: e.target.checked });
      applyFullscreen();
    });
    $("#ailt-opacity").addEventListener("input", (e) => {
      panel.style.setProperty("--ailt-op", e.target.value);
      if (settings) settings.chatOverlayOpacity = Number(e.target.value);
      send({ type: "setChatPrefs", chatOverlayOpacity: Number(e.target.value) });
    });
    // 搜尋
    $("#ailt-search-open").addEventListener("click", () => {
      const q = $("#ailt-search-q").value.trim();
      const liveOnly = $("#ailt-search-live").checked;
      send({ type: "setChatPrefs", searchLiveOnly: liveOnly });
      if (!q) { searchResultsEl.textContent = "請先輸入關鍵字。"; return; }
      window.open(buildSearchUrl(platform, q, liveOnly), "_blank");
      searchResultsEl.textContent = "已開啟平台搜尋頁；在該頁點「聊」→「搜尋直播」→「讀本頁搜尋結果」，點結果即可開頁並自動開聊天翻譯。";
    });
    $("#ailt-search-read").addEventListener("click", readSearchResults);
    $("#ailt-search-twitch").addEventListener("click", () => runTwitchSearch(false, false));
    $("#ailt-search-next").addEventListener("click", () => runTwitchSearch(false, true));
    // 發言
    const invalidatePreview = () => {
      previewText = ""; previewEl.textContent = "";
      /* 不 disabled：無預覽時點擊由 doSend/複製處理給白話說明，避免死按鈕 */
    };
    composeEl.addEventListener("input", invalidatePreview);
    panel.querySelector("#ailt-compose-tone").addEventListener("change", (e) => {
      invalidatePreview();
      if (settings) settings.composeTone = e.target.value;
      send({ type: "setChatPrefs", composeTone: e.target.value });
    });
    sendLangEl.addEventListener("change", () => {
      panel._sendLangTouched = true;
      invalidatePreview();
      if (settings) settings.chatSendLang = sendLangEl.value;
      send({ type: "setChatPrefs", chatSendLang: sendLangEl.value });
    });
    $("#ailt-preview-btn").addEventListener("click", async () => {
      const text = composeEl.value.trim();
      if (!text) { composeNote.textContent = "請先輸入要發言的中文。"; return; }
      if (chatState.state === "replay") { composeNote.textContent = "存檔重播不能發言（聊天已結束）；可複製譯文到其他地方。"; }
      else if (chatState.state === "none") { composeNote.textContent = "此頁無聊天室，不能發言；請先開啟直播頁。"; }
      if (!settings || !settings.backendReady) {
        composeNote.textContent = "尚未設定後端，無法翻譯預覽。點插件圖示→後端設定；或直接在頁面聊天框輸入。";
        return;
      }
      composeNote.textContent = "翻譯中…";
      const tone = panel.querySelector("#ailt-compose-tone").value;
      const r = await send({ type: "composeDraft", text, targetLang: sendLangEl.value, tone });
      if (r.ok && r.translated) {
        previewText = r.translated.trim();
        previewEl.textContent = "預覽（" + ({ polite: "禮貌", casual: "口語", fan: "粉絲語氣" }[tone] || tone) +
          "・" + (r.backend || "既有後端") + "，確認無誤再填入）：" + previewText;
        /* 預覽狀態由 previewText 判定，按鈕保持可按並給說明 */
        composeNote.textContent = "";
      } else {
        composeNote.textContent = "翻譯失敗：" + (r.error || "後端無回應") + "；下一步：檢查後端設定與連線測試。";
      }
    });
    $("#ailt-copy-btn").addEventListener("click", async () => {
      if (!previewText) { composeNote.textContent = "請先輸入中文並按「翻譯預覽」，確認譯文後再複製。"; return; }
      try { await navigator.clipboard.writeText(previewText); composeNote.textContent = "已複製譯文，可手動貼到聊天框。"; }
      catch (e) { composeNote.textContent = "複製失敗，請手動選取預覽文字複製。"; }
    });
    sendBtn.addEventListener("click", () => doSend(true));
    fillBtn.addEventListener("click", () => doSend(false));
    document.addEventListener("fullscreenchange", applyFullscreen);
    applyPrefs();
  }

  async function doSend(sendIt) {
    if (!previewText) { composeNote.textContent = "請先翻譯預覽，確認後再送出。"; return; }
    if (platform === "bilibili") sendIt = false; // Bilibili 只填框/複製，不自動送出、不擷取 Cookie
    if (!chatState.canSend && chatState.state !== "unknown") {
      composeNote.textContent = chatState.state === "replay"
        ? "存檔重播不能發言；譯文可複製備用。"
        : "此頁無聊天室，不能發言；請先開啟直播頁並登入。";
      return;
    }
    composeNote.textContent = sendIt ? "送出中…" : "填入中…";
    let r = null;
    if (platform === "bilibili" || platform === "twitch") {
      r = fillAndMaybeSend(document, platform, previewText, sendIt);
    } else {
      // YouTube：先試同源聊天 iframe 文件，再試頂層（行動版內嵌），最後 postMessage 給 iframe 內插件
      const frame = document.querySelector("iframe#chatframe, iframe[src*='live_chat']");
      try {
        if (frame && frame.contentDocument) r = fillAndMaybeSend(frame.contentDocument, "youtube", previewText, sendIt);
      } catch (e) { r = null; }
      if (!r || r.stage === "no-input") {
        const top = fillAndMaybeSend(document, "youtube", previewText, sendIt);
        if (top.ok || top.stage !== "no-input") r = top;
      }
      if ((!r || r.stage === "no-input") && frame && frame.contentWindow) {
        r = await new Promise((resolve) => {
          const reqId = ++sendReqSeq;
          sendWaiters.set(reqId, resolve);
          try { frame.contentWindow.postMessage({ ailtSend: 1, reqId, text: previewText, sendIt }, location.origin); }
          catch (e) { resolve(null); }
          setTimeout(() => { if (sendWaiters.has(reqId)) { sendWaiters.delete(reqId); resolve(null); } }, 2500);
        }) || r;
      }
    }
    if (r && r.ok) {
      composeNote.textContent = r.stage === "sent" ? "已送出到頁面聊天室。" : "已填入頁面聊天輸入框，請自行確認後按送出。";
      if (r.stage === "sent") { composeEl.value = ""; previewText = ""; previewEl.textContent = ""; }
    } else {
      composeNote.textContent = (r && r.error) || "找不到聊天輸入框：請確認已登入且聊天欄已開啟，或用「複製譯文」手動貼上。";
    }
  }

  let twitchCursor = "";
  async function runTwitchSearch(forceDirectory, useCursor) {
    const q = panel.querySelector("#ailt-search-q").value.trim();
    const liveOnly = panel.querySelector("#ailt-search-live").checked;
    send({ type: "setChatPrefs", searchLiveOnly: liveOnly });
    if (platform !== "twitch") {
      searchResultsEl.textContent = "目錄備援／Helix 只適用 Twitch；YouTube 請用「開啟平台搜尋頁」→「讀本頁搜尋結果」。";
      return;
    }
    if (!q) { searchResultsEl.textContent = "請先輸入關鍵字。"; return; }
    searchResultsEl.textContent = "搜尋中…（未登入走公開目錄備援，已登入走 Helix）";
    const r = await send({ type: "twitchSearch", query: q, liveOnly,
                           forceDirectory: !!forceDirectory, cursor: useCursor ? twitchCursor : "" });
    twitchCursor = (r && r.nextCursor) || "";
    const nextBtn = panel.querySelector("#ailt-search-next");
    if (nextBtn) nextBtn.style.display = twitchCursor ? "" : "none";
    searchResultsEl.innerHTML = "";
    if (!r || !r.ok) {
      const d = document.createElement("div");
      d.textContent = "搜尋失敗：" + ((r && r.error) || "插件背景無回應") +
        (r && r.guidance ? "\n" + r.guidance : "");
      searchResultsEl.appendChild(d);
      if (r && r.canDirectory) {
        const b = document.createElement("button");
        b.type = "button"; b.className = "ailt-search-item";
        b.textContent = "改用免金鑰公開目錄備援搜尋（非全站）";
        b.addEventListener("click", () => runTwitchSearch(true, false));
        searchResultsEl.appendChild(b);
      }
      return;
    }
    const head = document.createElement("div");
    head.textContent = "來源：" + r.sourceLabel + "。" + r.note + (r.guidance ? " " + r.guidance : "");
    searchResultsEl.appendChild(head);
    if (!r.results || !r.results.length) {
      const d = document.createElement("div");
      d.textContent = r.source === "directory"
        ? "目錄備援沒找到符合的直播（非全站搜尋，找不到不代表沒開播）。下一步：換關鍵字、取消「只看直播」、用「讀本頁搜尋結果」，或到插件設定頁官方登入走 Helix。"
        : "Helix 沒找到符合的頻道。下一步：換關鍵字或取消「只看直播」再搜。";
      searchResultsEl.appendChild(d);
      return;
    }
    for (const it of r.results) {
      const b = document.createElement("button");
      b.type = "button"; b.className = "ailt-search-item";
      b.textContent = it.channel + "（" + it.login + "）" + it.title + "｜" + it.meta;
      b.addEventListener("click", async () => {
        await send({ type: "setChatPrefs", chatEnabled: true });
        location.href = it.url;
      });
      searchResultsEl.appendChild(b);
    }
  }

  function readSearchResults() {
    const liveOnly = panel.querySelector("#ailt-search-live").checked;
    const items = [];
    if (platform === "youtube") {
      document.querySelectorAll("ytd-video-renderer, ytd-rich-item-renderer, ytm-video-with-context-renderer").forEach((card) => {
        const a = card.querySelector("a#video-title, a[href*='/watch'], a[href*='/live/']");
        if (!a) return;
        const badgeEl = card.querySelector(".badge-style-type-live-now, [class*='live-badge'], ytd-badge-supported-renderer");
        items.push({ href: a.href, title: (a.textContent || a.getAttribute("title") || "").trim(),
                     badge: badgeEl ? badgeEl.textContent.trim() : "" });
      });
    } else if (platform === "bilibili") {
      document.querySelectorAll("a[href*='bilibili.com/video/'], a[href*='live.bilibili.com/'], a[href*='/bangumi/play/']").forEach((a) => {
        const title = (a.getAttribute("title") || a.textContent || "").trim();
        if (title.length < 2) return;
        items.push({ href: a.href, title, badge: /live\.bilibili/.test(a.href) ? "直播中" : "" });
      });
    } else {
      document.querySelectorAll("a[href]").forEach((a) => {
        const card = a.closest ? a.closest("[data-a-target='preview-card'], article, div") : null;
        const badgeEl = card && card.querySelector ? card.querySelector("[class*='live'], [data-a-target='preview-card-game-link']") : null;
        const title = (a.getAttribute("aria-label") || a.textContent || "").trim();
        if (title.length < 2) return;
        items.push({ href: a.href, title, badge: badgeEl ? badgeEl.textContent.trim() : "" });
      });
    }
    const results = parseSearchItems(platform, items, liveOnly);
    searchResultsEl.innerHTML = "";
    if (!results.length) {
      searchResultsEl.textContent = liveOnly
        ? "本頁未讀到直播結果：請確認在平台搜尋頁、已點「直播」分頁（Twitch）或取消「只看直播」再讀；插件只讀本頁 DOM，不彙整全平台。"
        : "本頁未讀到搜尋結果：請先用「開啟平台搜尋頁」到搜尋結果頁再讀。";
      return;
    }
    for (const r of results) {
      const b = document.createElement("button");
      b.type = "button"; b.className = "ailt-search-item";
      b.textContent = "［" + r.kindLabel + "］" + r.title;
      b.addEventListener("click", async () => {
        await send({ type: "setChatPrefs", chatEnabled: true }); // 開頁後自動開聊天翻譯（含重播）
        location.href = r.href;
      });
      searchResultsEl.appendChild(b);
    }
  }

  // 全螢幕疊加：面板移入全螢幕元素內才看得到；半透明、右側但上留 72px 避開 CC/齒輪、下避控制列
  function applyFullscreen() {
    if (!panel) return;
    const fsEl = document.fullscreenElement;
    const overlayOn = !settings || settings.chatOverlay !== false;
    if (chatBtn) {  // 「聊」按鈕跟著進/出全螢幕，不然全螢幕內切不了聊天
      const host = (fsEl && fsEl.tagName !== "VIDEO") ? fsEl
        : document.documentElement;
      if (chatBtn.parentElement !== host) host.appendChild(chatBtn);
    }
    if (fsEl && enabled && overlayOn) {
      if (panel.parentElement !== fsEl) fsEl.appendChild(panel);
      panel.classList.add("ailt-fs");
      panel.style.display = "";
    } else if (fsEl && enabled && !overlayOn) {
      panel.style.display = "none"; // 使用者關閉疊加：全螢幕不顯示（退出後恢復）
    } else {
      if (panel.parentElement !== document.documentElement) document.documentElement.appendChild(panel);
      panel.classList.remove("ailt-fs");
      panel.style.display = enabled ? "" : "none";
    }
  }

  function gatherSignals() {
    const bodyText = (document.body && document.body.innerText || "").slice(0, 30000);
    if (platform === "bilibili") {
      const isLive = host === "live.bilibili.com" || /\/live\//.test(location.pathname);
      const hasDanmaku = !!(document.querySelector("#chat-items .chat-item, .chat-item.danmaku-item, .danmaku-item, .bpx-player-dm, .bilibili-danmaku"));
      return { platform, pathname: location.pathname, hasChat: hasDanmaku, hasReplay: false,
               isLive, isBilibiliLive: isLive, hasDanmaku,
               isWatchPage: false, isChannelPage: false, chatDisabled: false, membersOnly: false };
    }
    const chatFrame = platform === "youtube" ? document.querySelector("iframe#chatframe, iframe[src*='live_chat']") : null;
    const hasReplay = !!(chatFrame && /live_chat_replay/.test(chatFrame.src || "")) ||
      /聊天室重播|chat replay/i.test(bodyText);
    const hasChat = platform === "youtube"
      ? !!(chatFrame || document.querySelector(YT_SEL) || document.querySelector("yt-live-chat-renderer"))
      : !!(document.querySelector(TW_SEL) || document.querySelector('[data-a-target="chat-shell"], .chat-shell, section[data-test-selector="chat-room-component-layout"]'));
    const isLive = platform === "youtube"
      ? !!(document.querySelector(".ytp-live-badge:not([disabled]), .badge-style-type-live-now") ||
           (hasChat && !hasReplay && /直播中|live now/i.test(bodyText.slice(0, 8000))))
      : !!(document.querySelector('[data-a-target="channel-status-indicator"], .live-indicator, [class*="live-indicator"]') ||
           /^\s*live\s*$/im.test(bodyText.slice(0, 4000)));
    const parts = location.pathname.split("/").filter(Boolean);
    return {
      platform, pathname: location.pathname, hasChat, hasReplay, isLive,
      isWatchPage: platform === "youtube" && (location.pathname === "/watch" || location.pathname.startsWith("/live/")),
      isChannelPage: platform === "twitch" && parts.length === 1,
      chatDisabled: /chat is disabled|聊天室已關閉|聊天已停用|chat.*turned off/i.test(bodyText),
      membersOnly: /members.only|會員專屬|僅限會員/i.test(bodyText)
    };
  }

  function refreshState() {
    const prev = chatState.state;
    chatState = detectChatState(gatherSignals());
    if (stateBadge) stateBadge.textContent = chatState.label;
    if (chatState.state === "replay" && prev !== "replay" && enabled && !replayPrimed) {
      replayPrimed = true;
      resetForSeek(); // 剛確認是重播：顯示目前進度附近訊息
    }
    updateEmpty();
    return chatState;
  }

  function updateEmpty() {
    if (!emptyEl) return;
    const hasRows = listEl && listEl.children.length > 0;
    if (hasRows && chatState.state !== "none") { emptyEl.style.display = "none"; return; }
    emptyEl.style.display = "";
    if (chatState.state === "none") {
      emptyEl.textContent = chatState.label + "：" + chatState.hint + " 下一步：用下方「搜尋直播」找直播，或開啟直播／存檔頁。";
    } else if (chatState.state === "replay") {
      emptyEl.textContent = "存檔聊天重播：跟隨影片進度顯示當時聊天；若一直空白，請確認播放中且聊天重播欄已開啟（YouTube 無 Innertube 備援、Twitch IRC 不適用重播）。";
    } else if (!settings || !settings.backendReady) {
      emptyEl.textContent = "等待聊天訊息（只顯示原文）：尚未設定後端，點插件圖示→後端設定後才有譯文。";
    } else {
      emptyEl.textContent = "等待聊天訊息…請確認聊天欄已開啟；熱門台會抽樣翻譯，丟棄數見狀態列。";
    }
  }

  function updateLatestBtn() {
    if (!latestBtn) return;
    latestBtn.style.display = follow ? "none" : "";
    latestBtn.textContent = pendingNew > 0
      ? "↓ 回到底部（" + pendingNew + "則新訊息）" : "↓ 回到底部";
  }
  function updateStatus(extra) {
    if (!statusEl) return;
    const s = pipeline.stats;
    // v0.7.7 減雜：狀態列只留一行摘要，統計進「聊天統計」收合區
    statusEl.textContent =
      "狀態：" + chatState.label + "｜來源：" + source + "｜連線：" + connState +
      "｜近一分鐘 " + pipeline.perMinuteReceived() + " 則" +
      (pipeline.isPaused() ? "｜已暫停" : "") + (extra ? "｜" + extra : "");
    const statsBody = panel && panel.querySelector("#ailt-chat-stats-body");
    if (statsBody) statsBody.textContent =
      "狀態：" + chatState.label + "｜來源：" + source + "｜連線：" + connState +
      "｜近一分鐘 " + pipeline.perMinuteReceived() + " 則｜已譯 " + s.translated +
      "｜丟棄 " + pipeline.droppedTotal() + "（佇列滿 " + s.droppedQueue +
      "／抽樣 " + s.droppedSample + "／暫停 " + s.pausedSkipped + "）" +
      "｜重複合併 " + s.repeats + "｜語系略過 " + s.skippedLang + "｜快取命中 " + s.cacheHits +
      "｜模式：" + ((settings && settings.chatLangMode) === "all" ? "全翻"
        : (settings && settings.chatLangMode) === "only-selected" ? "只翻選定語系" : "已是目標語言不翻") +
      (pipeline.isPaused() ? "｜已暫停（新訊息不處理）" : "") +
      (lastError ? "｜最近錯誤：" + lastError : "") +
      (extra ? "｜" + extra : "");
    updateEmpty();
  }

  function addRow(msg, note) {
    const row = document.createElement("div");
    row.className = "ailt-chat-row" + (msg.priority ? " ailt-priority" : "");
    const head = document.createElement("div");
    head.className = "ailt-chat-author";
    head.textContent = (msg.timeLabel ? msg.timeLabel + " " : "") + msg.author +
      (msg.priorityLabel ? "（" + msg.priorityLabel + "）" : "");
    const orig = document.createElement("div");
    orig.className = "ailt-chat-orig";
    orig.textContent = msg.text;
    const trans = document.createElement("div");
    trans.className = "ailt-chat-trans";
    trans.textContent = note || "翻譯中…（原文如上）";
    row.appendChild(head); row.appendChild(orig); row.appendChild(trans);
    listEl.appendChild(row);
    while (listEl.children.length > 150) listEl.removeChild(listEl.firstChild);
    if (follow) listEl.scrollTop = listEl.scrollHeight;
    else { pendingNew += 1; updateLatestBtn(); }
    rowsByMsg.set(msg, { trans, head, baseHead: head.textContent });
    updateEmpty();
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
    const wantTranslate = backendReady && (decision.translate || (msg.priority && isTranslatable(msg.text)));
    const r = pipeline.enqueue(msg, { queue: wantTranslate });
    if (r.status === "repeat") {
      setRowRepeat(r.msg, r.count);
    } else if (r.status === "accepted") {
      if (!backendReady) {
        addRow(msg, "[" + decision.label + "] 未翻譯：尚未設定後端。點插件圖示→後端設定；插件本身不含模型、不能連 Muse。");
      } else if (!wantTranslate) {
        pipeline.stats.skippedLang += 1;
        addRow(msg, "[" + decision.label + "] " + decision.reason);
      } else {
        addRow(msg, "[" + decision.label + "] 翻譯中…（原文如上）");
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
      const r = await send({ type: "translateBatch", texts: protectedList.map((p) => p.text), purpose: platform === "bilibili" ? "danmaku" : "chat" });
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

  const dmTextByEl = new WeakMap();
  function scanBilibiliDanmaku() {
    if (typeof AiltRefine === "undefined") {
      connState = "彈幕模組未載入"; updateStatus("彈幕精修模組未載入，請重新載入插件；照實降級、不產生假彈幕。");
      return;
    }
    // 聊天列表優先；列表無訊息才讀浮動彈幕（浮動元素會重用，以文字變化判定新彈幕）
    let nodes = [];
    for (const sel of AiltRefine.DANMAKU_ITEM_SELECTORS) {
      nodes = Array.from(document.querySelectorAll(sel));
      if (nodes.length) break;
    }
    const floating = !nodes.length;
    if (floating) {
      for (const sel of AiltRefine.DANMAKU_FLOAT_SELECTORS) {
        nodes = Array.from(document.querySelectorAll(sel));
        if (nodes.length) break;
      }
    }
    if (!primedTop) {
      nodes.forEach((el) => { seenEls.add(el); dmTextByEl.set(el, (el.textContent || "").trim()); });
      if (nodes.length) primedTop = true;
      return;
    }
    let fresh = 0;
    nodes.forEach((el) => {
      const cur = (el.textContent || "").trim();
      const isNew = floating ? dmTextByEl.get(el) !== cur : !seenEls.has(el);
      if (!isNew || !cur) return;
      seenEls.add(el); dmTextByEl.set(el, cur);
      const m = AiltRefine.parseBilibiliDanmaku(el);
      if (m) { fresh += 1; ingest(m, floating ? "Bilibili 浮動彈幕 DOM" : "Bilibili 直播彈幕 DOM"); }
    });
    if (seenEls.size > 4000) seenEls = new Set(nodes);
    if (fresh) updateStatus();
  }
  function scanDOM() {
    if (!enabled) return;
    refreshState();
    if (platform === "bilibili") { scanBilibiliDanmaku(); return; }
    const sel = platform === "youtube" ? YT_SEL : TW_SEL;
    const nodes = Array.from(document.querySelectorAll(sel));
    if (!primedTop) {
      nodes.forEach((el) => seenEls.add(el));
      if (chatState.state === "replay") {
        nodes.slice(-15).forEach((el) => {
          const m = platform === "youtube" ? parseYouTubeMessage(el) : parseTwitchMessage(el);
          if (m) ingest(m, "聊天重播 DOM");
        });
      }
      if (nodes.length) primedTop = true;
      return;
    }
    let fresh = 0;
    nodes.forEach((el) => {
      if (seenEls.has(el)) return;
      seenEls.add(el);
      const m = platform === "youtube" ? parseYouTubeMessage(el) : parseTwitchMessage(el);
      if (m) { fresh += 1; ingest(m, chatState.state === "replay" ? "聊天重播 DOM" : "頁面聊天 DOM"); }
    });
    if (seenEls.size > 4000) seenEls = new Set(nodes);
    if (fresh) updateStatus();
  }

  // seek 後重新對齊：清列表與已見標記，重新讀目前進度附近訊息
  function resetForSeek() {
    if (listEl) listEl.innerHTML = "";
    rowsByMsg.clear();
    seenEls = new Set();
    primedTop = false;
    // v0.7.7 重播 seek 重新對齊不強制跳底：上滑看歷史時保留手動捲動
    pendingNew = 0; updateLatestBtn();
    const frame = platform === "youtube" ? document.querySelector("iframe#chatframe, iframe[src*='live_chat']") : null;
    if (frame && frame.contentWindow) {
      try { frame.contentWindow.postMessage({ ailtReset: 1 }, location.origin); } catch (e) { /* ignore */ }
    }
    scanDOM();
    updateStatus("已依影片進度重新對齊聊天重播");
  }

  function watchVideoSeek() {
    const v = document.querySelector("video");
    if (!v || v._ailtSeekWatched) return;
    v._ailtSeekWatched = true;
    v.addEventListener("seeked", () => {
      if (enabled && chatState.state === "replay") resetForSeek();
    });
  }

  function chatUnavailableHint() {
    refreshState();
    if (chatState.state === "none") return chatState.hint;
    if (chatState.state === "replay")
      return "重播尚未讀到訊息：請確認播放中且聊天重播欄已開啟；備援不適用（Twitch IRC 只讀直播、YouTube 無 Innertube 備援）。";
    if (platform === "bilibili")
      return "尚未讀到彈幕 DOM：請確認在 Bilibili 直播頁、彈幕/聊天欄已開啟且有人發言。讀不到照實降級：不讀 Cookie、不連彈幕伺服器、不產生假彈幕。";
    if (platform === "youtube")
      return "尚未讀到聊天訊息：請先開啟播放頁的聊天室欄位；會員限定或聊天關閉時讀不到，不會繞過限制。";
    return "尚未讀到聊天訊息：請確認在直播頻道頁且聊天欄已開啟；將嘗試匿名 IRC 備援。";
  }

  // ----- Twitch 匿名 IRC 備援（只適用直播中） -----
  function twitchChannel() {
    const parts = location.pathname.split("/").filter(Boolean);
    if (!parts.length) return "";
    const reserved = ["videos", "directory", "settings", "subscriptions", "following", "search", "downloads", "jobs", "turbo", "prime", "wallet", "drops", "inventory"];
    const c = parts[0].toLowerCase();
    return reserved.includes(c) ? "" : c;
  }
  function startIrcFallback() {
    if (irc || platform !== "twitch") return;
    refreshState();
    if (!chatState.canIrcFallback) { updateStatus(chatUnavailableHint()); return; }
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
    if (panel._applyPrefs) panel._applyPrefs();
    panel.style.display = enabled ? "" : "none";
    chatBtn.classList.toggle("ailt-on", enabled);
    if (persist) send({ type: "setChatPrefs", chatEnabled: enabled });
    if (enabled) {
      startedAt = Date.now(); domSeenAt = 0; primedTop = false; replayPrimed = false; lastError = "";
      source = "頁面聊天 DOM（偵測中）"; connState = "偵測中";
      refreshState();
      if (!settings || !settings.backendReady)
        updateStatus("尚未設定後端：只會顯示原文。點插件圖示→後端設定。");
      else updateStatus();
      scanDOM();
      watchVideoSeek();
      domObserver = new MutationObserver(scanDOM);
      domObserver.observe(document.documentElement, { childList: true, subtree: true });
      scanTimer = setInterval(() => {
        scanDOM(); watchVideoSeek();
        // 無 seeked 事件時的進度跳變偵測（重播）
        const v = document.querySelector("video");
        if (v && chatState.state === "replay") {
          if (lastVideoTime >= 0 && Math.abs(v.currentTime - lastVideoTime) > 12 && !v.paused) resetForSeek();
          lastVideoTime = v.currentTime;
        }
      }, 1500);
      hintTimer = setTimeout(() => {
        if (!enabled || domSeenAt) return;
        refreshState();
        if (platform === "twitch" && chatState.canIrcFallback) startIrcFallback();
        else { connState = chatState.state === "none" ? "無聊天室" : "未讀到訊息"; updateStatus(chatUnavailableHint()); }
      }, 8000);
      applyFullscreen();
    } else {
      if (domObserver) { domObserver.disconnect(); domObserver = null; }
      if (scanTimer) { clearInterval(scanTimer); scanTimer = null; }
      if (hintTimer) { clearTimeout(hintTimer); hintTimer = null; }
      if (batchTimer) { clearTimeout(batchTimer); batchTimer = null; }
      stopIrc();
      connState = "未啟動";
      applyFullscreen();
    }
  }

  window.addEventListener("message", (ev) => {
    if (ev.origin !== location.origin) return;
    const d = ev.data;
    if (!d) return;
    if (d.ailtSendResult === 1 && sendWaiters.has(d.reqId)) {
      sendWaiters.get(d.reqId)(d.result); sendWaiters.delete(d.reqId); return;
    }
    if (!enabled || d.ailtChat !== 1 || !Array.isArray(d.messages)) return;
    for (const m of d.messages) {
      if (m && m.text) ingest({ id: m.id || "", platform: "youtube", author: m.author || "（未知作者）", text: m.text, kind: m.kind || "text", priority: !!m.priority, priorityLabel: m.priorityLabel || "", timeLabel: m.timeLabel || "" },
        d.replay ? "聊天重播 DOM（聊天欄）" : "頁面聊天 DOM（聊天欄）");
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
    if (panel._applyPrefs) panel._applyPrefs();
    refreshState();
    if (settings.chatEnabled) setEnabled(true, false);
    api.storage.onChanged.addListener(async () => {
      const r2 = await send({ type: "getSettings" });
      if (r2.ok) { settings = r2.settings; if (panel._applyPrefs) panel._applyPrefs(); if (enabled) updateStatus(); }
    });
    let lastPath = location.pathname + location.search;
    setInterval(() => {
      const now = location.pathname + location.search;
      if (now === lastPath) return;
      lastPath = now;
      primedTop = false; replayPrimed = false; domSeenAt = 0;
      if (listEl) listEl.innerHTML = "";
      rowsByMsg.clear(); seenEls = new Set();
      refreshState();
      if (enabled && platform === "twitch" && irc && twitchChannel() !== ircChannel) {
        stopIrc();
        setTimeout(() => { if (enabled && !domSeenAt) startIrcFallback(); }, 8000);
      }
      if (enabled) scanDOM();
    }, 2000);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
