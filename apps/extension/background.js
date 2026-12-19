// 愛翻譯（AI 翻譯） — background
// 通訊邊界：插件不能直接連 Muse 對話或空間版內建模型（空間無公開 API）。
// 後端只有使用者自備的 OpenAI 相容端點，或 Windows 本地版區網位址。
"use strict";
const api = (typeof browser !== "undefined") ? browser : chrome;

const DEFAULTS = {
  enabled: true,
  targetLang: "zh-TW",
  sourceLang: "auto",
  bilingual: true,
  fontSize: 20,
  bgOpacity: 0.65,
  mode: "auto",            // auto | captionsOnly
  backend: "none",         // none | openai | local
  sttEndpoint: "https://api.openai.com/v1",
  sttModel: "whisper-1",
  sttKey: "",
  translateEndpoint: "https://api.openai.com/v1",
  translateModel: "gpt-4o-mini",
  translateKey: "",
  localUrl: "http://192.168.1.10:8772",
  localToken: "",
  fallback: "auto",        // auto | none：主後端失敗時改用另一個已設定後端
  voiceLangA: "zh-TW", voiceLangB: "ja", tts: false
};


// ---------- 簡→繁（與 App/本地版共用規格：目標繁體時轉換，台灣用語優先） ----------
const S2T_PHRASES = [["软件", "軟體"], ["硬件", "硬體"], ["网络", "網路"], ["互联网", "網際網路"], ["视频", "影片"], ["信息", "資訊"], ["数据", "資料"], ["数据库", "資料庫"], ["质量", "品質"], ["项目", "專案"], ["程序", "程式"], ["默认", "預設"], ["设置", "設定"], ["打印", "列印"], ["鼠标", "滑鼠"], ["屏幕", "螢幕"], ["内存", "記憶體"], ["硬盘", "硬碟"], ["服务器", "伺服器"], ["用户", "使用者"], ["登录", "登入"], ["账号", "帳號"], ["密码", "密碼"], ["差异", "差異"], ["认为", "認為"], ["觉得", "覺得"], ["问题", "問題"], ["时间", "時間"], ["现在", "現在"], ["已经", "已經"], ["这个", "這個"], ["什么", "什麼"], ["我们", "我們"], ["他们", "他們"], ["没有", "沒有"], ["应该", "應該"], ["因为", "因為"], ["然后", "然後"], ["还有", "還有"], ["还是", "還是"], ["手机", "手機"], ["电脑", "電腦"], ["电话", "電話"], ["电视", "電視"], ["新闻", "新聞"], ["直播", "直播"], ["会议", "會議"], ["听证", "聽證"], ["总统", "總統"], ["政府", "政府"], ["国家", "國家"], ["经济", "經濟"], ["市场", "市場"], ["公司", "公司"], ["工作", "工作"], ["学习", "學習"], ["学生", "學生"], ["老师", "老師"], ["朋友", "朋友"], ["家庭", "家庭"], ["孩子", "孩子"], ["生活", "生活"], ["发展", "發展"], ["社会", "社會"], ["历史", "歷史"], ["文化", "文化"], ["教育", "教育"], ["健康", "健康"], ["医院", "醫院"], ["医生", "醫生"], ["法律", "法律"], ["政治", "政治"], ["军事", "軍事"], ["战争", "戰爭"], ["和平", "和平"], ["安全", "安全"], ["环境", "環境"], ["技术", "技術"], ["科学", "科學"], ["研究", "研究"], ["报告", "報告"], ["调查", "調查"], ["决定", "決定"], ["选择", "選擇"], ["机会", "機會"], ["开始", "開始"], ["结束", "結束"], ["继续", "繼續"], ["重要", "重要"], ["主要", "主要"], ["特别", "特別"], ["非常", "非常"], ["可能", "可能"], ["需要", "需要"], ["希望", "希望"], ["知道", "知道"], ["了解", "了解"], ["发现", "發現"], ["出现", "出現"], ["发生", "發生"], ["变化", "變化"], ["关系", "關係"], ["影响", "影響"], ["结果", "結果"], ["原因", "原因"], ["情况", "情況"], ["方式", "方式"], ["方法", "方法"], ["方面", "方面"], ["部分", "部分"], ["全部", "全部"], ["所有", "所有"], ["其他", "其他"], ["自己", "自己"], ["大家", "大家"], ["人们", "人們"], ["世界", "世界"], ["中国", "中國"], ["美国", "美國"], ["日本", "日本"], ["台湾", "台灣"], ["香港", "香港"], ["国际", "國際"], ["国内", "國內"], ["国外", "國外"], ["地区", "地區"], ["城市", "城市"], ["农村", "農村"], ["农业", "農業"], ["工业", "工業"], ["商业", "商業"], ["贸易", "貿易"], ["金融", "金融"], ["银行", "銀行"], ["价格", "價格"], ["产品", "產品"], ["生产", "生產"], ["消费", "消費"], ["投资", "投資"], ["增长", "成長"], ["减少", "減少"], ["增加", "增加"], ["提高", "提高"], ["降低", "降低"], ["支持", "支持"], ["反对", "反對"], ["同意", "同意"], ["不同", "不同"], ["相同", "相同"], ["一样", "一樣"], ["一起", "一起"], ["一直", "一直"], ["一定", "一定"], ["一般", "一般"], ["第一", "第一"], ["最后", "最後"], ["最近", "最近"], ["今天", "今天"], ["明天", "明天"], ["昨天", "昨天"], ["今年", "今年"], ["去年", "去年"], ["以后", "以後"], ["以前", "以前"], ["时候", "時候"], ["小时", "小時"], ["分钟", "分鐘"], ["个月", "個月"], ["个", "個"], ["这", "這"], ["为", "為"], ["认", "認"]];
const S2T_PAIRS = "爱愛碍礙袄襖坝壩罢罷摆擺败敗颁頒办辦帮幫绑綁宝寶报報贝貝备備辈輩笔筆闭閉边邊变變标標别別宾賓并並补補参參残殘蚕蠶仓倉层層产產长長尝嘗肠腸厂廠畅暢车車彻徹尘塵陈陳衬襯称稱惩懲迟遲齿齒冲衝虫蟲宠寵筹籌丑醜础礎处處触觸传傳创創词詞辞辭聪聰从從达達带帶贷貸单單担擔胆膽当當挡擋党黨导導岛島祷禱灯燈邓鄧敌敵递遞点點电電垫墊调調叠疊订訂东東动動冻凍栋棟斗鬥独獨读讀赌賭断斷锻鍛队隊对對兑兌钝鈍夺奪堕墮恶惡饿餓尔爾发發罚罰阀閥范範饭飯访訪飞飛费費纷紛奋奮粪糞丰豐风風锋鋒冯馮凤鳳肤膚妇婦复復负負赋賦赶趕个個给給根根巩鞏贡貢钩鉤构構购購够夠顾顧刮刮挂掛关關观觀馆館广廣归歸规規龟龜国國过過还還韩韓汉漢号號合合后後壶壺护護华華画畫话話怀懷坏壞欢歡环環缓緩换換黄黃汇匯会會毁毀惠惠昏昏获獲祸禍击擊鸡雞积積极極际際继繼纪紀记記际際价價驾駕坚堅间間艰艱监監拣揀简簡见見建建剑劍荐薦鉴鑑将將浆漿奖獎讲講酱醬骄驕胶膠脚腳搅攪轿轎阶階节節洁潔结結届屆借借紧緊仅僅进進经經惊驚竞競净淨径徑纠糾旧舊举舉据據惧懼剧劇绝絕军軍开開凯凱刊刊壳殼颗顆课課恳懇垦墾坑坑空空夸誇块塊宽寬矿礦亏虧困困扩擴阔闊蜡蠟来來赖賴兰蘭拦攔栏欄烂爛劳勞乐樂类類泪淚离離礼禮历歷厉厲丽麗联聯练練炼煉粮糧两兩辆輛疗療辽遼聊聊猎獵临臨邻鄰灵靈龄齡领領刘劉龙龍楼樓录錄陆陸虑慮绿綠乱亂伦倫轮輪罗羅萝蘿逻邏骆駱码碼骂罵买買卖賣迈邁麦麥满滿么麼没沒门門们們梦夢弥彌谜謎绵綿面面庙廟灭滅鸣鳴铭銘谋謀亩畝纳納难難恼惱脑腦内內拟擬鸟鳥聂聶宁寧钮鈕农農浓濃诺諾欧歐盘盤庞龐抛拋赔賠喷噴贫貧频頻苹蘋凭憑评評泼潑颇頗扑撲铺鋪朴樸齐齊骑騎棋棋气氣弃棄牵牽签簽钱錢潜潛浅淺枪槍强強墙牆抢搶桥橋乔喬窃竊亲親轻輕倾傾庆慶穷窮琼瓊秋秋区區驱驅权權劝勸却卻确確让讓扰擾热熱认認荣榮绒絨软軟锐銳润潤洒灑萨薩赛賽伞傘丧喪扫掃涩澀杀殺纱紗筛篩晒曬伤傷赏賞烧燒绍紹设設摄攝审審肾腎渗滲声聲胜勝圣聖师師诗詩湿濕时時识識实實蚀蝕驶駛势勢视視试試饰飾适適释釋寿壽兽獸书書输輸术術树樹竖豎数數帅帥双雙谁誰顺順说說硕碩丝絲饲飼松鬆讼訟诉訴肃肅虽雖随隨岁歲孙孫损損缩縮锁鎖态態摊攤贪貪谈談叹嘆汤湯唐唐烫燙涛濤讨討腾騰体體条條调調贴貼铁鐵听聽厅廳图圖涂塗团團推推颓頹蜕蛻脱脫驮馱湾灣弯彎万萬网網为為围圍违違伟偉伪偽纬緯卫衛温溫闻聞稳穩问問卧臥乌烏无無吴吳务務误誤雾霧牺犧习習袭襲戏戲细細虾蝦峡峽狭狹吓嚇鲜鮮闲閒贤賢显顯险險现現宪憲献獻乡鄉详詳响響项項萧蕭销銷晓曉协協胁脅写寫谢謝兴興绪緒续續轩軒悬懸选選学學寻尋讯訊压壓亚亞严嚴岩巖盐鹽颜顏厌厭验驗扬揚阳陽养養样樣瑶瑤药藥爷爺业業叶葉页頁医醫仪儀遗遺艺藝忆憶议議异異译譯阴陰银銀隐隱应應营營赢贏影影拥擁优優邮郵犹猶游遊诱誘于於鱼魚渔漁与與语語狱獄预預远遠愿願约約跃躍云雲运運杂雜灾災载載暂暫赞贊脏髒则則择擇泽澤责責贼賊赠贈扎紮闸閘诈詐斋齋债債战戰张張涨漲账賬赵趙这這针針诊診阵陣争爭征徵证證郑鄭织織职職执執直直纸紙质質滞滯钟鐘种種众眾昼晝皱皺猪豬诸諸术術烛燭嘱囑著著注注筑築专專砖磚转轉赚賺桩樁装裝壮壯状狀坠墜准準资資踪蹤总總纵縱组組钻鑽嘴嘴边邊际際应應当當国國时時过過进進远遠运運还還这這么麼为為么麼们們个個来來对對开開关關门門问問间間闻聞阅閱队隊阳陽阴陰阵陣阶階际際陆陸陈陳随隨隐隱难難双雙难難称稱种種积積称稱秘祕称稱称稱称稱称稱称稱称稱称稱称稱称稱称稱称稱称稱称稱称稱称稱";
const S2T_CHAR = {};
for (let i = 0; i + 1 < S2T_PAIRS.length; i += 2) S2T_CHAR[S2T_PAIRS[i]] = S2T_PAIRS[i + 1];
function toTraditional(text) {
  if (!text) return text;
  let out = String(text);
  for (const [a, b] of [...S2T_PHRASES].sort((x, y) => y[0].length - x[0].length)) {
    if (out.includes(a)) out = out.split(a).join(b);
  }
  return [...out].map((c) => S2T_CHAR[c] || c).join("");
}
function maybeTraditional(text, targetLang) {
  return targetLang === "zh-TW" ? toTraditional(text) : text;
}

// ---------- 共用診斷欄位（與 App/本地版同名；content 另計擷取端欄位） ----------
const DIAG = {
  capture_rms: 0, capture_rms_max: 0, captured_seconds: 0, speech_seconds: 0,
  chunks_sent: 0, chunks_dropped: 0, chunks_skipped_silence: 0,
  last_chars: 0, total_chars: 0, last_segments: 0,
  stt_status: "未啟動", translate_status: "未啟動", model_status: "未啟動",
  last_error: "", translate_timeouts: 0, stt_timeouts: 0,
  last_latency_ms: 0, last_latency_s: 0
};
function diagSnapshot() { return Object.assign({}, DIAG); }
const TRANSLATE_TIMEOUT_MS = 10000;  // 與 App 一致：逾時跳句
const STT_TIMEOUT_MS = 30000;        // 雲端/本地辨識含傳輸，逾時跳句

async function getSettings() {
  const got = await api.storage.local.get("settings");
  return Object.assign({}, DEFAULTS, got.settings || {});
}

function backendReadyFor(s, backend) {
  if (backend === "openai") return !!(s.translateEndpoint && s.translateModel);
  if (backend === "local") return !!s.localUrl;
  return false;
}
function backendReady(s) { return backendReadyFor(s, s.backend); }
function backendOrder(s) {
  const order = [];
  if (backendReadyFor(s, s.backend)) order.push(s.backend);
  if (s.fallback !== "none") {
    for (const b of ["local", "openai"]) {
      if (b !== s.backend && backendReadyFor(s, b) && !order.includes(b)) order.push(b);
    }
  }
  return order;
}
// 只推薦一條路徑：字幕軌優先（免辨識）→ 已設定本地後端（免雲端費用）→ 雲端。
function recommendPath(s, hasCaptions) {
  if (hasCaptions) return { path: "captions", label: "字幕軌翻譯", reason: "影片已有字幕軌，只需翻譯、不需辨識，最快也最省。" };
  if (backendReadyFor(s, "local")) return { path: "local", label: "Windows 本地後端", reason: "已設定本地版位址，音訊不送雲端、無雲端費用。" };
  if (backendReadyFor(s, "openai")) return { path: "openai", label: "雲端 OpenAI 相容服務", reason: "已設定雲端端點；會產生費用，音訊／文字會送到該服務。" };
  return { path: "none", label: "尚未設定後端", reason: "請先選一條：有電腦選 Windows 本地版，沒電腦選雲端並填金鑰。插件不能連 Muse、本身不含模型。" };
}

async function fetchJson(url, opts, timeoutMs, label) {
  const ctrl = new AbortController();
  const limit = timeoutMs || 30000;
  const t = setTimeout(() => ctrl.abort(), limit);
  try {
    const r = await fetch(url, Object.assign({}, opts, { signal: ctrl.signal }));
    const text = await r.text();
    let data = null;
    try { data = JSON.parse(text); } catch (e) { /* 非 JSON */ }
    if (!r.ok) {
      const err = new Error("HTTP " + r.status + (data && data.error ? "：" + (data.error.message || data.error) : "：" + text.slice(0, 200)));
      if (data && data.timeout) err.timeout = true;
      throw err;
    }
    return data;
  } catch (e) {
    if (e && e.name === "AbortError") {
      const err = new Error((label || "請求") + "逾時（" + Math.round(limit / 1000) + " 秒）已跳過該句，繼續下一塊");
      err.timeout = true;
      throw err;
    }
    throw e;
  } finally { clearTimeout(t); }
}

const LANG_NAMES = {
  "zh-TW": "繁體中文", "zh-CN": "簡體中文", "en": "English", "ja": "日本語",
  "ko": "한국어", "es": "español", "fr": "français", "de": "Deutsch",
  "vi": "tiếng Việt", "th": "ภาษาไทย", "id": "Bahasa Indonesia"
};

async function translateOpenAI(s, text, targetLang) {
  const headers = { "Content-Type": "application/json" };
  if (s.translateKey) headers["Authorization"] = "Bearer " + s.translateKey;
  const target = LANG_NAMES[targetLang || s.targetLang] || targetLang || s.targetLang;
  const d = await fetchJson(s.translateEndpoint.replace(/\/$/, "") + "/chat/completions", {
    method: "POST", headers,
    body: JSON.stringify({
      model: s.translateModel, temperature: 0.2,
      messages: [
        { role: "system", content: "你是即時字幕翻譯。把使用者給的直播字幕翻成" + target + "，只輸出譯文，不要解釋、不要加引號。" },
        { role: "user", content: text }
      ]
    })
  }, TRANSLATE_TIMEOUT_MS, "翻譯");
  const out = d && d.choices && d.choices[0] && d.choices[0].message && d.choices[0].message.content;
  if (!out) throw new Error("翻譯端點回傳格式不符");
  return maybeTraditional(out.trim(), targetLang || s.targetLang);
}

async function translateLocal(s, text, targetLang, sourceLang) {
  // 端點：POST {localUrl}/api/extension/translate {text,target_lang,source_lang}
  // Windows 本地版已實作（--lan 需 X-Lan-Token）；失敗會明講，不假裝成功。
  const headers = { "Content-Type": "application/json" };
  if (s.localToken) headers["X-Lan-Token"] = s.localToken;
  const d = await fetchJson(s.localUrl.replace(/\/$/, "") + "/api/extension/translate", {
    method: "POST", headers,
    body: JSON.stringify({ text, target_lang: targetLang || s.targetLang, source_lang: sourceLang || s.sourceLang })
  }, TRANSLATE_TIMEOUT_MS, "翻譯");
  const out = d && (d.translated || d.translation || d.text);
  if (!out) throw new Error("本地版回傳格式不符");
  return maybeTraditional(String(out).trim(), targetLang || s.targetLang);
}

async function translate(s, text, opts) {
  opts = opts || {};
  const order = backendOrder(s);
  if (!order.length) throw new Error("尚未設定翻譯後端：請開啟設定，選 Windows 本地版或填雲端端點與金鑰。插件不能連 Muse。");
  const t0 = Date.now(); let lastErr = null;
  for (let i = 0; i < order.length; i++) {
    const backend = order[i];
    DIAG.translate_status = backend + (i ? "（備援）" : "");
    try {
      const out = backend === "local"
        ? await translateLocal(s, text, opts.targetLang, opts.sourceLang)
        : await translateOpenAI(s, text, opts.targetLang);
      DIAG.last_latency_ms = Date.now() - t0;
      DIAG.last_latency_s = Math.round((Date.now() - t0) / 100) / 10;
      return { text: out, backend, fallbackUsed: i > 0 };
    } catch (e) {
      lastErr = e;
      if (e && e.timeout) DIAG.translate_timeouts += 1;
      DIAG.last_error = String(e && e.message || e);
      // 逾時跳句不換後端重送，避免字幕更落後；其他失敗才備援
      if (e && e.timeout) break;
    }
  }
  throw lastErr;
}

function base64ToBlob(b64, mime) {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Blob([bytes], { type: mime || "audio/webm" });
}

async function transcribeOpenAI(s, b64, mime, sourceLang) {
  if (!s.sttEndpoint || !s.sttModel) throw new Error("尚未設定 STT 端點/模型");
  const form = new FormData();
  form.append("file", base64ToBlob(b64, mime), "chunk.webm");
  form.append("model", s.sttModel);
  const src = sourceLang || s.sourceLang;
  if (src && src !== "auto") form.append("language", src.split("-")[0]);
  const headers = {};
  if (s.sttKey) headers["Authorization"] = "Bearer " + s.sttKey;
  const d = await fetchJson(s.sttEndpoint.replace(/\/$/, "") + "/audio/transcriptions", {
    method: "POST", headers, body: form
  }, STT_TIMEOUT_MS, "辨識");
  return (d && d.text || "").trim();
}

async function transcribeLocal(s, b64, mime, sourceLang, targetLang) {
  // 端點：POST {localUrl}/api/extension/transcribe {audio_base64,mime,target_lang}
  // Windows 本地版已實作（--lan 需 X-Lan-Token）；失敗明講。
  const headers = { "Content-Type": "application/json" };
  if (s.localToken) headers["X-Lan-Token"] = s.localToken;
  const d = await fetchJson(s.localUrl.replace(/\/$/, "") + "/api/extension/transcribe", {
    method: "POST", headers,
    body: JSON.stringify({ audio_base64: b64, mime, target_lang: targetLang || s.targetLang, source_lang: sourceLang || s.sourceLang })
  }, STT_TIMEOUT_MS, "辨識");
  return { text: (d && d.text || "").trim(),
           translated: maybeTraditional((d && (d.translated || d.translation) || "").trim(), targetLang || s.targetLang) };
}

async function testConnection(s) {
  const t0 = Date.now();
  if (s.backend === "local") {
    const headers = {};
    if (s.localToken) headers["X-Lan-Token"] = s.localToken;
    const d = await fetchJson(s.localUrl.replace(/\/$/, "") + "/api/status", { headers }, 10000);
    return { ok: true, ms: Date.now() - t0, detail: "本地版 /api/status 回應正常" + (d && d.config ? "（STT：" + (d.config.stt_provider || "?") + "／翻譯：" + (d.config.translate_provider || "?") + "）" : "") + "。插件端點 /api/extension/* 已由本地版支援，失敗會明講原因。" };
  }
  if (s.backend === "openai") {
    const out = await translateOpenAI(s, "Hello, this is a connection test.");
    return { ok: true, ms: Date.now() - t0, detail: "翻譯端點測試譯文：" + out };
  }
  throw new Error("尚未選擇後端");
}

async function ocrImage(s, dataUrl) {
  // 插件不內建 OCR 模型（Tesseract.js 需打包大型 worker/語言包，未內建不假裝）。
  // 已設定雲端視覺模型時用 chat completions image_url 辨識；否則明示。
  if (!backendReadyFor(s, "openai")) {
    throw new Error("圖片 OCR 需要雲端視覺模型：請在設定填 OpenAI 相容端點、支援圖片的翻譯模型與金鑰；或改用 Android App 的 ML Kit 離線 OCR。插件本身不含 OCR 模型。");
  }
  const headers = { "Content-Type": "application/json" };
  if (s.translateKey) headers["Authorization"] = "Bearer " + s.translateKey;
  const d = await fetchJson(s.translateEndpoint.replace(/\/$/, "") + "/chat/completions", {
    method: "POST", headers,
    body: JSON.stringify({ model: s.translateModel, temperature: 0, messages: [
      { role: "user", content: [
        { type: "text", text: "辨識圖片中的所有文字，只輸出原文，不要翻譯、不要解釋。" },
        { type: "image_url", image_url: { url: dataUrl } } ] } ] })
  }, 60000, "圖片辨識");
  const out = d && d.choices && d.choices[0] && d.choices[0].message && d.choices[0].message.content;
  if (!out) throw new Error("雲端模型未回傳辨識文字（模型可能不支援圖片）");
  return out.trim();
}

api.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  (async () => {
    try {
      const s = await getSettings();
      if (msg.type === "getSettings") {
        const pub = Object.assign({}, s);
        delete pub.sttKey; delete pub.translateKey; delete pub.localToken;
        pub.backendReady = backendReady(s);
        sendResponse({ ok: true, settings: pub });
      } else if (msg.type === "translate") {
        const t0 = Date.now();
        const r = await translate(s, msg.text, { targetLang: msg.targetLang, sourceLang: msg.sourceLang });
        sendResponse({ ok: true, translated: r.text, ms: Date.now() - t0, backend: r.backend, fallbackUsed: r.fallbackUsed, diagnostics: diagSnapshot() });
      } else if (msg.type === "recommend") {
        sendResponse({ ok: true, recommend: recommendPath(s, !!msg.hasCaptions), order: backendOrder(s) });
      } else if (msg.type === "ocr") {
        const t0 = Date.now();
        const text = await ocrImage(s, msg.dataUrl);
        const r = await translate(s, text, { targetLang: msg.targetLang, sourceLang: msg.sourceLang });
        sendResponse({ ok: true, text, translated: r.text, ms: Date.now() - t0, backend: r.backend });
      } else if (msg.type === "transcribe") {
        const t0 = Date.now();
        const order = backendOrder(s);
        if (!order.length) throw new Error("尚未設定後端，無法辨識。請開啟插件設定頁。");
        let text = "", translated = "", usedBackend = order[0], lastErr = null;
        DIAG.chunks_sent += 1;
        try {
          for (let i = 0; i < order.length && !text; i++) {
            usedBackend = order[i];
            DIAG.stt_status = DIAG.model_status = usedBackend + (i ? "（備援）" : "");
            try {
              if (usedBackend === "local") {
                const r = await transcribeLocal(s, msg.audioBase64, msg.mime, msg.sourceLang, msg.targetLang);
                text = r.text; translated = r.translated;
              } else {
                text = await transcribeOpenAI(s, msg.audioBase64, msg.mime, msg.sourceLang);
              }
            } catch (e) { lastErr = e; if (e && e.timeout) break; }
          }
          if (!text && lastErr) throw lastErr;
          if (text && !translated) {
            const r = await translate(s, text, { targetLang: msg.targetLang, sourceLang: msg.sourceLang });
            translated = r.text;
          }
        } catch (e) {
          if (e && e.timeout && /辨識/.test(e.message)) DIAG.stt_timeouts += 1;
          DIAG.last_error = String(e && e.message || e);
          throw e;
        }
        DIAG.last_chars = text.length; DIAG.total_chars += text.length;
        DIAG.last_segments = text ? 1 : 0;
        DIAG.last_latency_ms = Date.now() - t0;
        DIAG.last_latency_s = Math.round((Date.now() - t0) / 100) / 10;
        sendResponse({ ok: true, text, translated, ms: Date.now() - t0, backend: usedBackend, diagnostics: diagSnapshot() });
      } else if (msg.type === "testConnection") {
        const merged = Object.assign({}, s, msg.settings || {});
        sendResponse(Object.assign({ ok: true }, await testConnection(merged)));
      } else {
        sendResponse({ ok: false, error: "未知訊息" });
      }
    } catch (e) {
      sendResponse({ ok: false, error: String(e && e.message || e), timeout: !!(e && e.timeout), diagnostics: diagSnapshot() });
    }
  })();
  return true; // 非同步回應
});

if (typeof module !== "undefined" && module.exports) {
  module.exports = { toTraditional, maybeTraditional, DIAG, diagSnapshot, fetchJson, TRANSLATE_TIMEOUT_MS, STT_TIMEOUT_MS, recommendPath, backendOrder, backendReadyFor };
}
