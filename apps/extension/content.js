// 愛翻譯（AI 翻譯） — content script（YouTube / Twitch / Bilibili）
// 來源優先序：1) 頁面既有字幕 DOM 文字 → 翻譯；2) 無字幕且模式 auto →
// video.captureStream() 擷取播放音訊，MediaRecorder 以停頓切塊（最短約 2 秒、
// 靜音約 0.8 秒切、最大約 7 秒）送後端辨識+翻譯；碎片由後端/背景合併定稿。
// 只處理使用者正在播放的公開影片；不自動化登入、不繞 DRM/付費牆、不讀帳號資料。
"use strict";
(function () {
  const host = location.hostname;
  const isBilibili = /(^|\.)bilibili\.com$/i.test(host);
  const bili = (typeof AiltBilibili !== "undefined") ? AiltBilibili : null;
  // 聊天 iframe 只跑 chat.js 解析，不疊字幕 UI；Bilibili 官方播放器嵌入
  // （player.bilibili.com）例外，允許在嵌入播放器內疊字幕。
  if (window.top !== window.self && host !== "player.bilibili.com") return;
  let biliParsed = isBilibili && bili ? bili.parseBilibiliUrl(location.href) : null;
  let lastHref = location.href;
  const api = (typeof browser !== "undefined") ? browser : chrome;
  let settings = null;
  let overlay, lineOrig, lineTrans, statusEl, toggleBtn, historyBtn, historyPanel;
  let playbackBtn, playbackPanel;
  // v0.7.2 雙軌精修：快速軌即時顯示；Index 精修批次回來只替換對應句（同元素換字不跳動），
  // 原文/快速譯文/精修譯文/引擎/狀態保留在歷史面板可查。
  let entries = [], entrySeq = 0, currentEntryId = null, refineQueue = [], refineTimer = null;
  let refineNoteShown = "";
  let lastCaption = "", captionSeenAt = 0, startedAt = Date.now();
  let recorder = null, recording = false, chunkTimer = null, translating = false;
  let pendingCaption = "", inFlightChunks = 0, chunkSeq = 0, shownSeq = 0;
  let audioCtx = null, analyser = null, rmsTimer = null, recordStartedAt = 0;
  let segmentSession = "", chunkStartedAt = 0, lastSpeechAt = 0, chunkHadSpeech = false;
  let chunkSpeechFrames = 0, playbackBlocked = false;
  let pendingFinal = false, lastShownAt = 0, pendingLines = null, pendingLinesTimer = null;
  function stripTerminalPeriod(text) {
    const t = String(text || "").replace(/\s+$/, "");
    if (!t) return t;
    if (/[。．]$/.test(t)) return t.slice(0, -1).replace(/\s+$/, "");
    if (t.endsWith(".") && !t.endsWith("...")) {
      if (/\d\.\d$/.test(t) || /(?:^|\s)(?:[A-Za-z]\.){2,}$/.test(t) ||
          /\b[A-Za-z]\.$/.test(t)) return t;
      return t.slice(0, -1).replace(/\s+$/, "");
    }
    return t;
  }
  // 共用診斷欄位（與 App/本地版同名同文案）
  const diag = {
    capture_rms: 0, capture_rms_max: 0, captured_seconds: 0, speech_seconds: 0,
    chunks_sent: 0, chunks_dropped: 0, chunks_skipped_silence: 0,
    last_chars: 0, total_chars: 0, last_segments: 0,
    stt_status: "未啟動", translate_status: "未啟動", model_status: "未啟動",
    last_error: "", translate_timeouts: 0, stt_timeouts: 0,
    last_latency_ms: 0, last_latency_s: 0,
    segment_reason: "", segment_wait_s: 0, segments_merged: 0,
    s2t_detected: 0, s2t_retries: 0, s2t_residual: 0
  };
  function diagSummary() {
    return "診斷｜擷取音量 RMS " + diag.capture_rms + "（最高 " + diag.capture_rms_max + "）" +
      "｜已擷取 " + Math.round(diag.captured_seconds) + " 秒（語音 " + Math.round(diag.speech_seconds) + " 秒）" +
      "｜送辨識 " + diag.chunks_sent + " 塊（丟舊 " + diag.chunks_dropped + "、靜音略過 " + diag.chunks_skipped_silence + "）" +
      "｜辨識回傳 " + diag.last_chars + " 字（累計 " + diag.total_chars + " 字）" +
      "｜STT：" + diag.stt_status + "｜翻譯：" + diag.translate_status +
      "｜後端處理延遲約 " + diag.last_latency_s + " 秒（不含切塊等待）" +
      "｜翻譯逾時跳句 " + diag.translate_timeouts + " 次｜辨識逾時 " + diag.stt_timeouts + " 次" +
      (diag.segment_reason ? "｜斷句：" + diag.segment_reason + "（等待約 " + diag.segment_wait_s +
        " 秒、合併碎片 " + diag.segments_merged + "）" : "") +
      (diag.s2t_detected ? "｜簡體殘留偵測 " + diag.s2t_detected + "、重試 " + diag.s2t_retries +
        "、仍殘留 " + diag.s2t_residual : "") +
      "｜最近錯誤：" + (diag.last_error || "無");
  }
  function mergeDiag(d) {
    if (!d) return;
    for (const k of ["chunks_sent","last_chars","total_chars","last_segments",
                     "translate_timeouts","stt_timeouts","last_latency_ms","last_latency_s",
                     "stt_status","translate_status","model_status",
                     "segment_reason","segment_wait_s","segments_merged",
                     "s2t_detected","s2t_retries","s2t_residual"]) {
      if (d[k] != null) diag[k] = d[k];
    }
    if (d.last_error) diag.last_error = d.last_error;
  }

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

  // 全螢幕整合：字幕疊加與浮動按鈕移入全螢幕元素內才看得到（與 chat.js
  // 聊天面板同作法）；全螢幕元素是 <video> 本身時無法掛子元素，照實在
  // 狀態列明示並在退出後恢復。真頁面 DOM 未驗證，待真瀏覽器實測。
  function applyFullscreen() {
    if (!overlay) return;
    const fsEl = document.fullscreenElement;
    const els = [overlay, toggleBtn, historyBtn, playbackBtn, playbackPanel].filter(Boolean);
    if (fsEl && fsEl.tagName !== "VIDEO") {
      for (const el of els) if (el.parentElement !== fsEl) fsEl.appendChild(el);
    } else {
      for (const el of els)
        if (el.parentElement !== document.documentElement)
          document.documentElement.appendChild(el);
      if (fsEl && fsEl.tagName === "VIDEO")
        setStatus("目前是影片本身全螢幕，翻譯字幕疊加無法顯示；" +
          "請退出全螢幕，或改用播放器容器的全螢幕（字幕會跟著進全螢幕）。");
    }
  }

  function buildUI() {
    if (document.getElementById("ailt-overlay")) return;
    overlay = document.createElement("div");
    overlay.id = "ailt-overlay";
    overlay.innerHTML =
      '<div id="ailt-status">AI 翻譯字幕準備中…</div>' +
      '<div id="ailt-trans"></div>' +
      '<div id="ailt-orig"></div>' +
      '<div id="ailt-history" style="display:none"></div>';
    document.documentElement.appendChild(overlay);
    statusEl = overlay.querySelector("#ailt-status");
    historyPanel = overlay.querySelector("#ailt-history");
    lineTrans = overlay.querySelector("#ailt-trans");
    lineOrig = overlay.querySelector("#ailt-orig");

    toggleBtn = document.createElement("button");
    toggleBtn.id = "ailt-toggle";
    toggleBtn.type = "button";
    toggleBtn.textContent = "譯";
    toggleBtn.title = "AI 翻譯字幕開關" + (isBilibili && bili ? "｜" + bili.LOGIN_BOUNDARY : "");
    toggleBtn.addEventListener("click", () => toggleSubtitleOverlay());
    document.documentElement.appendChild(toggleBtn);
    historyBtn = document.createElement("button");
    historyBtn.id = "ailt-history-btn"; historyBtn.type = "button";
    historyBtn.textContent = "史"; historyBtn.title = "字幕歷史：原文／快速譯文／Index 精修與引擎狀態";
    historyBtn.addEventListener("click", () => {
      const show = historyPanel.style.display === "none";
      historyPanel.style.display = show ? "" : "none";
      overlay.style.pointerEvents = show ? "auto" : "none";
      if (show) renderHistory();
    });
    document.documentElement.appendChild(historyBtn);
    buildPlaybackUI();
  }

  // v0.7.7 播放設定面板：官方頁面可直接控制 <video> 速度/音量；
  // 官方 CC 與畫質在播放器齒輪/CC（我方按鈕已移右側中段不擋），程式無法
  // 鎖定畫質（自動畫質依網速降檔），讀得到解析度才顯示、不假造。
  function toggleSubtitleOverlay() {
    const on = overlay.style.display !== "none";
    overlay.style.display = on ? "none" : "";
    if (on) stopRecording(); else maybeStartAudio();
    refreshPlaybackPanel();
  }
  function pageVideo() { return document.querySelector("video"); }
  function refreshPlaybackPanel() {
    if (!playbackPanel) return;
    const v = pageVideo();
    const rate = playbackPanel.querySelector("#ailt-pb-rate");
    const vol = playbackPanel.querySelector("#ailt-pb-volume");
    const mute = playbackPanel.querySelector("#ailt-pb-mute");
    const cap = playbackPanel.querySelector("#ailt-pb-cap");
    const sub = playbackPanel.querySelector("#ailt-pb-subtitle");
    const quality = playbackPanel.querySelector("#ailt-pb-quality-now");
    const cc = playbackPanel.querySelector("#ailt-pb-cc");
    const ok = !!v;
    rate.disabled = vol.disabled = mute.disabled = !ok;
    cap.textContent = ok
      ? "你已在官方頁面：速度與音量可直接控制下方影片（直播速度依平台支援，設定後以播放器實際為準）。"
      : "目前頁面找不到可控制的影片元素，速度/音量不能調（不假裝能調）；請用播放器自己的設定。";
    if (v) {
      rate.value = String(v.playbackRate);
      vol.value = String(Math.round(v.volume * 100));
      mute.textContent = v.muted ? "取消靜音" : "靜音";
    }
    sub.textContent = "翻譯字幕：" + (overlay.style.display === "none" ? "關" : "開");
    quality.textContent = (v && v.videoWidth)
      ? "目前影片解析度：" + v.videoWidth + "×" + v.videoHeight + "（自動畫質會依網速變動）"
      : "目前畫質/解析度讀不到，不假造數字；以播放器齒輪顯示為準。";
    const ccBtn = document.querySelector(".ytp-subtitles-button");
    cc.textContent = "官方字幕（CC）：開/關請按播放器自己的 CC 按鈕（我方按鈕已移開、不會擋住）" +
      (ccBtn ? "；目前 CC 狀態（播放器回報）：" +
        (ccBtn.getAttribute("aria-pressed") === "true" ? "開" : "關") : "") + "。";
  }
  function buildPlaybackUI() {
    if (document.getElementById("ailt-playback-btn")) return;
    playbackBtn = document.createElement("button");
    playbackBtn.id = "ailt-playback-btn"; playbackBtn.type = "button";
    playbackBtn.textContent = "播";
    playbackBtn.title = "播放設定（速度/音量/翻譯字幕/CC 與畫質說明/全螢幕）";
    playbackBtn.addEventListener("click", () => {
      const show = playbackPanel.style.display === "none";
      playbackPanel.style.display = show ? "" : "none";
      if (show) refreshPlaybackPanel();
    });
    document.documentElement.appendChild(playbackBtn);
    playbackPanel = document.createElement("div");
    playbackPanel.id = "ailt-playback-panel";
    playbackPanel.style.display = "none";
    playbackPanel.innerHTML =
      '<h3>播放設定</h3><div class="ailt-note" id="ailt-pb-cap"></div>' +
      '<div class="ailt-pb-row"><label for="ailt-pb-rate">播放速度</label>' +
      '<select id="ailt-pb-rate"><option value="0.5">0.5×</option>' +
      '<option value="0.75">0.75×</option><option value="1" selected>1×（正常）</option>' +
      '<option value="1.25">1.25×</option><option value="1.5">1.5×</option>' +
      '<option value="2">2×</option></select></div>' +
      '<div class="ailt-pb-row"><label for="ailt-pb-volume">音量</label>' +
      '<input id="ailt-pb-volume" type="range" min="0" max="100" value="100">' +
      '<button type="button" id="ailt-pb-mute">靜音</button></div>' +
      '<div class="ailt-pb-row"><button type="button" id="ailt-pb-subtitle">翻譯字幕：開</button></div>' +
      '<div class="ailt-note" id="ailt-pb-cc"></div>' +
      '<div class="ailt-note">畫質：播放到一半畫質突然變差，多半是自動畫質依即時網速降檔（網路變慢先降畫質保播放不中斷）。你已在官方頁面，可按播放器設定齒輪手動選較高畫質；網路不穩仍可能緩衝或再降檔，程式無法強制鎖定畫質（指定畫質 API 已棄用不生效）。</div>' +
      '<div class="ailt-note" id="ailt-pb-quality-now"></div>' +
      '<div class="ailt-note">翻面：插件在官方頁面不提供翻面（不假裝）；直式/橫式請用裝置方向，穩定高畫質與完整控制可用官方 App。</div>' +
      '<div class="ailt-pb-row"><button type="button" id="ailt-pb-fs">⛶ 全螢幕</button>' +
      '<button type="button" id="ailt-pb-close">關閉</button></div>';
    document.documentElement.appendChild(playbackPanel);
    const $ = (id) => playbackPanel.querySelector(id);
    $("#ailt-pb-rate").addEventListener("change", (e) => {
      const v = pageVideo(); if (v) v.playbackRate = parseFloat(e.target.value);
      setTimeout(refreshPlaybackPanel, 200);
    });
    $("#ailt-pb-volume").addEventListener("input", (e) => {
      const v = pageVideo();
      if (v) { v.volume = (parseInt(e.target.value, 10) || 0) / 100;
               if (v.volume > 0) v.muted = false; }
    });
    $("#ailt-pb-mute").addEventListener("click", () => {
      const v = pageVideo(); if (v) v.muted = !v.muted;
      refreshPlaybackPanel();
    });
    $("#ailt-pb-subtitle").addEventListener("click", () => toggleSubtitleOverlay());
    $("#ailt-pb-close").addEventListener("click", () => {
      playbackPanel.style.display = "none";
    });
    $("#ailt-pb-fs").addEventListener("click", () => {
      const v = pageVideo();
      const host = v && (v.closest(".html5-video-player") ||
        v.closest("[class*=player]") || v.parentElement);
      const target = host || v;
      if (target && target.requestFullscreen) target.requestFullscreen();
      else if (v && v.requestFullscreen) v.requestFullscreen();
      playbackPanel.style.display = "none";
    });
  }
  function entryLabel(e) {
    return e.status === "refined" || e.status === "refined-retry" ? "✓精修（Index）"
      : e.status === "pending" ? "快速譯文・精修中…"
      : e.status === "unavailable" ? "快速譯文・精修不可用"
      : e.status === "degraded" ? "快速譯文・精修降載保留"
      : e.status === "kept-fast" ? "快速譯文・精修失敗保留"
      : "快速譯文";
  }
  function renderHistory() {
    if (!historyPanel) return;
    historyPanel.innerHTML = "";
    const head = document.createElement("div");
    head.textContent = "字幕歷史（點一列看原文／快速／精修）" + (refineNoteShown ? "｜" + refineNoteShown : "");
    historyPanel.appendChild(head);
    for (const e of entries.slice(-15).reverse()) {
      const row = document.createElement("div");
      row.className = "ailt-hist-row";
      row.textContent = "[" + entryLabel(e) + "・" + e.engine + "] " + (e.refined || e.fast || e.orig);
      row.title = "原文：" + e.orig + "\n快速譯文（" + e.engine + "）：" + e.fast +
        (e.refined ? "\n精修譯文（Index）：" + e.refined : "") + "\n狀態：" + entryLabel(e);
      row.addEventListener("click", () => {
        row.textContent = "原文：" + e.orig + "｜快速：" + e.fast +
          (e.refined ? "｜精修：" + e.refined : "") + "｜" + entryLabel(e) + "・" + e.engine;
      });
      historyPanel.appendChild(row);
    }
    if (!entries.length) historyPanel.appendChild(document.createTextNode("尚無字幕紀錄。"));
  }
  function addEntry(orig, fast, engine, source) {
    const e = { id: "s" + (++entrySeq), orig, fast, refined: "", engine: engine || "?",
                source, status: "fast", ts: Date.now() };
    entries.push(e); if (entries.length > 40) entries.shift();
    currentEntryId = e.id;
    showLines(orig, fast);
    queueRefine(e);
    if (historyPanel && historyPanel.style.display !== "none") renderHistory();
    return e;
  }
  function queueRefine(e) {
    if (!settings || settings.refineEnabled === false) { e.status = "fast"; return; }
    if (!settings.indexTranslateEnabled || !settings.localUrl) {
      e.status = "unavailable";
      refineNoteShown = !settings.indexTranslateEnabled
        ? "精修不可用：尚未啟用 Index 範本（設定頁套用並啟用），只顯示快速軌。"
        : "精修不可用：未連 Windows 本地版（直連 Index 會被 WAF 412），只顯示快速軌。";
      return;
    }
    e.status = "pending";
    refineQueue.push(e);
    if (refineQueue.length >= 6) flushRefine();
    else if (!refineTimer) refineTimer = setTimeout(flushRefine, 4000);
  }
  async function flushRefine() {
    if (refineTimer) { clearTimeout(refineTimer); refineTimer = null; }
    const batch = refineQueue.splice(0, refineQueue.length);
    if (!batch.length) return;
    const ctx = entries.filter((x) => !batch.includes(x)).slice(-3).map((x) => x.orig);
    const r = await send({ type: "refineBatch",
      items: batch.map((e) => ({ id: e.id, orig: e.orig, fast: e.fast })), context: ctx });
    if (r.refine && r.refine.reason) refineNoteShown = r.refine.reason;
    if (!r.results) {
      for (const e of batch) e.status = r.unavailable ? "unavailable" : "kept-fast";
      if (r.error) refineNoteShown = r.error;
    } else {
      for (const res of r.results) {
        const e = entries.find((x) => x.id === res.id);
        if (!e) continue;
        if (res.ok && res.refined) {
          e.refined = res.refined; e.status = res.status || "refined";
          // 只替換對應句：仍是目前顯示句才換字（同元素，不跳動）；已過句只更新歷史
          if (currentEntryId === e.id) {
            lineTrans.textContent = stripTerminalPeriod(e.refined);
            setStatus("✓精修（Index，經本地版代理）・快速軌引擎 " + e.engine + "｜" + diagSummary());
          }
        } else {
          e.status = res.status || "kept-fast";
          if (r.error) refineNoteShown = r.error;
        }
      }
    }
    if (historyPanel && historyPanel.style.display !== "none") renderHistory();
  }

  function applyStyle() {
    if (!settings || !overlay) return;
    overlay.style.fontSize = (settings.fontSize || 20) + "px";
    overlay.style.background = "rgba(0,0,0," + (settings.bgOpacity != null ? settings.bgOpacity : 0.65) + ")";
    lineOrig.style.display = settings.bilingual ? "" : "none";
    overlay.style.display = settings.enabled ? "" : "none";
  }

  function setStatus(t) { if (statusEl) statusEl.textContent = t; }
  function showLines(orig, trans) {
    // 顯示去強制句尾句點（歷史/逐字稿保留完整標點）；最短停留約 1.2 秒，
    // 只保留最新一句待顯示，不排隊落後。
    const now = Date.now(), wait = 1200 - (now - lastShownAt);
    if (wait > 0 && lastShownAt && trans) {
      pendingLines = [orig, trans];
      clearTimeout(pendingLinesTimer);
      pendingLinesTimer = setTimeout(() => {
        if (pendingLines) { const p = pendingLines; pendingLines = null; showLinesNow(p[0], p[1]); }
      }, wait);
      return;
    }
    showLinesNow(orig, trans);
  }
  function showLinesNow(orig, trans) {
    lastShownAt = Date.now();
    if (lineOrig) lineOrig.textContent = stripTerminalPeriod(orig || "");
    if (lineTrans) lineTrans.textContent = stripTerminalPeriod(trans || "");
  }

  async function translateCaption(text) {
    if (!text || text === lastCaption) return;
    lastCaption = text;
    if (translating) { pendingCaption = text; return; }  // 只留最新一句，不排隊卡住
    translating = true;
    let current = text;
    while (current) {
      const r = await send({ type: "translate", text: current, fastTrack: true, purpose: "subtitle" });
      mergeDiag(r.diagnostics);
      if (r.ok) {
        addEntry(current, r.translated, r.backend, "caption");
        diag.last_latency_ms = r.ms; diag.last_latency_s = Math.round(r.ms / 100) / 10;
        setStatus((isBilibili ? "Bilibili 官方字幕（CC/AI）翻譯" : "字幕軌翻譯") + "・快速軌後端 " + r.backend + "・延遲約 " + diag.last_latency_s + " 秒" + (refineNoteShown ? "｜" + refineNoteShown : "") + "｜" + diagSummary());
      } else {
        if (r.timeout) diag.translate_timeouts += 1;
        diag.last_error = r.error;
        showLines(current, "");
        setStatus("無法翻譯（已跳句繼續）：" + r.error + "｜" + diagSummary());
      }
      current = pendingCaption; pendingCaption = "";
      if (current) lastCaption = current;
    }
    translating = false;
  }

  function readCaptionDOM() {
    if (isBilibili) {
      // Bilibili 官方 CC/AI 字幕 DOM 優先；彈幕（danmaku/dm）絕不誤認字幕。
      if (!bili) return "";
      const candidates = [];
      for (const sel of bili.CAPTION_SELECTORS) {
        for (const n of document.querySelectorAll(sel)) {
          candidates.push({ text: n.textContent || "",
            className: n.className || "",
            inDanmaku: !!(n.closest && n.closest(bili.DANMAKU_SELECTORS.join(","))) });
        }
        const t = bili.pickCaptionText(candidates);
        if (t) return t;
      }
      return "";
    }
    // YouTube 播放器字幕；Twitch 字幕覆蓋層（class 名可能隨改版變動，抓不到就走音訊）
    const sels = [
      ".ytp-caption-segment",
      ".caption-window .captions-text",
      '[data-a-target="video-player"] [class*="caption"]',
      '[class*="player-captions"]'
    ];
    for (const sel of sels) {
      const nodes = document.querySelectorAll(sel);
      if (nodes.length) {
        const text = Array.from(nodes).map((n) => n.textContent.trim()).filter(Boolean).join(" ");
        if (text) return text;
      }
    }
    return "";
  }

  function blobToBase64(blob) {
    return new Promise((resolve, reject) => {
      const fr = new FileReader();
      fr.onload = () => resolve(String(fr.result).split(",")[1] || "");
      fr.onerror = reject;
      fr.readAsDataURL(blob);
    });
  }

  async function sendChunk(blob, meta) {
    meta = meta || {};
    if (!blob || blob.size < 2000 || meta.silence) { diag.chunks_skipped_silence += 1; return; }
    if (inFlightChunks >= 2) {  // 平行上限 2 塊，落後就丟塊保延遲並計次
      diag.chunks_dropped += 1;
      setStatus("辨識落後已丟棄音訊塊保延遲｜" + diagSummary());
      return;
    }
    const seq = ++chunkSeq;
    inFlightChunks += 1;
    try {
      const b64 = await blobToBase64(blob);
      const r = await send({ type: "transcribe", audioBase64: b64, mime: blob.type || "audio/webm",
        segment: { session: segmentSession, duration_s: meta.duration_s || 5,
                   pause_after_s: meta.pause_after_s, final: !!meta.final } });
      mergeDiag(r.diagnostics);
      if (r.ok) {
        if (r.partial && r.text && seq >= shownSeq) {
          // partial 原文先顯示（不加句點），定稿句回來替換
          shownSeq = seq; pendingLines = null; clearTimeout(pendingLinesTimer);
          showLinesNow(r.text, "");
          setStatus("未完句合併中（partial 原文先顯示，定稿後替換）｜" + diagSummary());
        } else if (r.text && seq >= shownSeq) { shownSeq = seq; addEntry(r.text, r.translated, r.backend, "asr"); }
        diag.last_latency_ms = r.ms; diag.last_latency_s = Math.round(r.ms / 100) / 10;
        setStatus("音訊辨識翻譯・後端 " + r.backend + "・延遲約 " + diag.last_latency_s + " 秒" +
                  (r.text ? "" : "（本塊回傳 0 字）") + "｜" + diagSummary());
      } else {
        if (r.timeout) { if (/辨識/.test(r.error)) diag.stt_timeouts += 1; else diag.translate_timeouts += 1; }
        diag.last_error = r.error;
        setStatus("辨識失敗（已跳句繼續）：" + r.error + "｜" + diagSummary());
      }
    } finally { inFlightChunks -= 1; }
  }
  function startRmsMeter(stream) {
    try {
      audioCtx = new (window.AudioContext || window.webkitAudioContext)();
      const src = audioCtx.createMediaStreamSource(stream);
      analyser = audioCtx.createAnalyser(); analyser.fftSize = 2048;
      src.connect(analyser);
      const buf = new Uint8Array(analyser.fftSize);
      rmsTimer = setInterval(() => {
        if (!recording || !analyser) return;
        analyser.getByteTimeDomainData(buf);
        let sum = 0;
        for (let i = 0; i < buf.length; i++) { const v = (buf[i] - 128) / 128; sum += v * v; }
        const rms = Math.round(Math.sqrt(sum / buf.length) * 32768);
        diag.capture_rms = rms;
        diag.capture_rms_max = Math.max(diag.capture_rms_max, rms);
        diag.captured_seconds = (Date.now() - recordStartedAt) / 1000;
        if (rms > 350) { diag.speech_seconds += 0.25; lastSpeechAt = Date.now(); chunkHadSpeech = true; chunkSpeechFrames += 1; }
      }, 250);
    } catch (e) {
      diag.last_error = "音量量測不可用：" + e.message;
    }
  }

  function startRecording(video) {
    if (recording) return;
    let stream = null;
    try {
      if (video.captureStream) stream = video.captureStream();
      else if (video.mozCaptureStream) stream = video.mozCaptureStream();
    } catch (e) {
      setStatus("無法擷取播放音訊：" + e.message + "。此站可能禁止擷取，請改用有字幕軌的直播或 Windows 本地版。");
      return;
    }
    if (!stream || !stream.getAudioTracks().length) {
      setStatus("擷取不到音訊軌（可能受 DRM 或瀏覽器限制），無法辨識。不會產生假字幕。");
      return;
    }
    const audioOnly = new MediaStream(stream.getAudioTracks());
    try {
      recorder = new MediaRecorder(audioOnly);
    } catch (e) {
      setStatus("MediaRecorder 不支援：" + e.message);
      return;
    }
    recording = true;
    segmentSession = "ext-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 8);
    recordStartedAt = Date.now();
    diag.stt_status = diag.model_status = "擷取音訊辨識中";
    startRmsMeter(audioOnly);
    setStatus((isBilibili ? "Bilibili 無官方字幕，改擷取播放音訊辨識中" : "無字幕軌，改擷取播放音訊辨識中") + "（停頓約 0.8 秒切句、最大累積約 7 秒，碎片合併定稿）…｜" + diagSummary());
    let chunkMeta = null;
    recorder.ondataavailable = (ev) => {
      if (ev.data && ev.data.size) sendChunk(ev.data, chunkMeta || {});
      chunkMeta = null;
    };
    recorder.onerror = (ev) => setStatus("錄音錯誤：" + (ev.error && ev.error.message || "未知"));
    // 停頓切塊：最短約 2 秒、有語音且靜音約 0.8 秒切、最大約 7 秒上限；
    // 每塊停錄再重啟，確保是完整可解碼的檔案。
    const cycle = () => {
      if (!recording) return;
      chunkStartedAt = Date.now(); lastSpeechAt = 0; chunkHadSpeech = false; chunkSpeechFrames = 0;
      try { recorder.start(); } catch (e) { setStatus("錄音啟動失敗：" + e.message); recording = false; return; }
      const check = () => {
        if (!recording) return;
        const now = Date.now(), dur = now - chunkStartedAt;
        const silence = lastSpeechAt ? now - lastSpeechAt : dur;
        const cut = dur >= 7000 || (dur >= 2000 && chunkHadSpeech && silence >= 800);
        if (!cut) { chunkTimer = setTimeout(check, 250); return; }
        // 無聲幻覺把關：語音不足約 0.5 秒（2 幀）整塊略過不送辨識
        const hasSpeech = bili ? bili.chunkHasSpeech(chunkSpeechFrames)
          : chunkSpeechFrames >= 2;
        chunkMeta = { duration_s: Math.round(dur / 100) / 10,
          pause_after_s: chunkHadSpeech ? Math.round(silence / 100) / 10 : null,
          silence: !hasSpeech, speech_frames: chunkSpeechFrames,
          final: pendingFinal };
        pendingFinal = false;
        try { recorder.stop(); } catch (e) { /* ignore */ }
        setTimeout(cycle, 50);
      };
      chunkTimer = setTimeout(check, 250);
    };
    cycle();
  }

  function stopRecording() {
    pendingFinal = true;  // 最後一塊定稿，合併中的碎片一起送出
    recording = false;
    if (chunkTimer) clearTimeout(chunkTimer);
    if (rmsTimer) { clearInterval(rmsTimer); rmsTimer = null; }
    if (audioCtx) { try { audioCtx.close(); } catch (e) { /* ignore */ } audioCtx = null; analyser = null; }
    if (recorder && recorder.state !== "inactive") { try { recorder.stop(); } catch (e) { /* ignore */ } }
  }

  function checkPlaybackError() {
    if (!isBilibili || !bili || playbackBlocked) return playbackBlocked;
    const text = document.body ? document.body.innerText : "";
    if (bili.detectPlaybackErrorText(text)) {
      playbackBlocked = true;
      if (recording) stopRecording();
      setStatus("Bilibili 官方播放器顯示無法播放（連結失效/內容限制/已刪除等）：" +
        "已停止字幕管線，不產生幻覺字幕。下一步：確認連結，或在 Bilibili 官方頁/App 開啟確認；" +
        "若官方頁能播，重新整理本頁再試。");
      return true;
    }
    return false;
  }
  function maybeStartAudio() {
    if (!settings || !settings.enabled) return;
    if (checkPlaybackError()) return;
    if (settings.mode === "captionsOnly") { setStatus("只翻既有字幕軌模式：等待頁面字幕出現（請先在播放器開啟 CC" + (isBilibili ? "／AI 字幕" : "") + "）。"); return; }
    if (!settings.backendReady) { setStatus("尚未設定後端：點插件圖示→設定，填 OpenAI 相容端點金鑰或 Windows 本地版位址。未設定前不會產生字幕。"); return; }
    const video = document.querySelector("video");
    if (!video) { setStatus(isBilibili
      ? "Bilibili：" + (biliParsed ? "已辨識 " + biliParsed.label + "，" : "尚未辨識影片（支援 BV/av/多P/ep/ss/直播房間），") +
        "找不到播放器，請開影片／直播／番劇頁並開始播放。" + (bili ? bili.LOGIN_BOUNDARY : "")
      : "找不到播放器，請先開始播放。"); return; }
    // 先給字幕軌 8 秒機會；有字幕就不用擷取音訊
    if (Date.now() - startedAt < 8000 && !captionSeenAt) {
      setStatus(isBilibili
        ? "Bilibili" + (biliParsed ? " " + biliParsed.label : "") +
          "：偵測官方字幕中…（請確認播放器 CC／AI 字幕已開啟；無字幕將改擷取播放音訊辨識，彈幕不會被當字幕）"
        : "偵測字幕軌中…（請確認播放器 CC 已開啟）");
      setTimeout(maybeStartAudio, 2000);
      return;
    }
    if (!captionSeenAt) startRecording(video);
  }

  async function init() {
    buildUI();
    document.addEventListener("fullscreenchange", applyFullscreen);
    const r = await send({ type: "getSettings" });
    settings = r.ok ? r.settings : { enabled: true, bilingual: true, fontSize: 20, bgOpacity: 0.65, mode: "auto", backendReady: false };
    applyStyle();
    if (!settings.enabled) return;
    maybeStartAudio();

    const observer = new MutationObserver(() => {
      const text = readCaptionDOM();
      if (text) {
        captionSeenAt = Date.now();
        if (recording) { stopRecording(); setStatus(isBilibili ? "偵測到 Bilibili 官方字幕，改用字幕翻譯（停止音訊擷取）。" : "偵測到字幕軌，改用字幕翻譯。"); }
        translateCaption(text);
      }
    });
    observer.observe(document.documentElement, { childList: true, subtree: true, characterData: true });

    if (isBilibili) {
      // Bilibili 為 SPA：換影片/分P/直播房間時重置字幕與音訊擷取。
      setInterval(() => {
        if (checkPlaybackError()) return;
        if (location.href === lastHref) return;
        lastHref = location.href; playbackBlocked = false;
        biliParsed = bili ? bili.parseBilibiliUrl(location.href) : null;
        lastCaption = ""; pendingCaption = ""; captionSeenAt = 0;
        startedAt = Date.now(); showLines("", ""); entries = []; refineQueue = []; currentEntryId = null;
        stopRecording(); maybeStartAudio();
      }, 1000);
    }

    api.storage.onChanged.addListener(async () => {
      const r2 = await send({ type: "getSettings" });
      if (r2.ok) { settings = r2.settings; applyStyle(); }
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
