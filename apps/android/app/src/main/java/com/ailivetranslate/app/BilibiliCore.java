package com.ailivetranslate.app;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.InflaterInputStream;

// Bilibili 支援＋Index-Translate 精修純邏輯（org.json 以外無 Android
// 相依，JVM 單元測試可驗）。原則：官方嵌入播放器播放；搜尋/影片資訊走自寫
// 最小 WBI 簽名（演算法為公開事實，不複製 GPL bilibili-api-python）；
// 不下載影音流、不取官方字幕軌（匿名 need_login_subtitle=true）、不冒充
// 登入、不收集 SESSDATA/Cookie。直播彈幕唯讀：getDanmuInfo 匿名 token
// （uid=0）＋WebSocket，封包解析在此、連線在 MainActivity。
// v1.6.20：嵌入參數補齊官方分享格式（isOutside/aid/bvid/cid/p、番劇
// episodeId/seasonId）；播放前以 view API 查狀態，UP 主禁止轉載
// （rights.no_reprint=1，如 BV19AngzXEaF）主站可播但外鏈嵌入拒絕，
// 改載 Bilibili 官方影片頁（非嵌入、非串流擷取）＋字幕疊加嘗試，
// 仍不行明示降級「在 Bilibili 開啟」，不繞禁止轉載/地區/會員/付費。
public final class BilibiliCore {
    private BilibiliCore() {}

    // ---------- 連結解析 ----------
    public static final int KIND_VIDEO = 1, KIND_EP = 2, KIND_SS = 3,
            KIND_MD = 4, KIND_LIVE = 5, KIND_SHORT = 6;

    public static final class Ref {
        public int kind = 0;
        public String bvid = "", aid = "", cid = "";
        public String epId = "", ssId = "", mdId = "", roomId = "";
        public int p = 0;          // 多 P（1 起，0 未指定）
        public long tSec = 0;      // 起始秒
        public String shortUrl = "";
        public boolean isLive() { return kind == KIND_LIVE; }
        public String canonicalUrl() {
            switch (kind) {
                case KIND_VIDEO:
                    return !bvid.isEmpty() ? "https://www.bilibili.com/video/" + bvid
                            : "https://www.bilibili.com/video/av" + aid;
                case KIND_EP: return "https://www.bilibili.com/bangumi/play/ep" + epId;
                case KIND_SS: return "https://www.bilibili.com/bangumi/play/ss" + ssId;
                case KIND_MD: return "https://www.bilibili.com/bangumi/media/md" + mdId;
                case KIND_LIVE: return "https://live.bilibili.com/" + roomId;
                default: return shortUrl;
            }
        }
    }

    private static final Pattern URL_RE = Pattern.compile(
            "https?://[^\\s<>\"'，。、；）)】]+", Pattern.CASE_INSENSITIVE);

    /** 從分享文字抽出第一個 URL（無則回傳原字串 trim）。 */
    public static String extractUrl(String input) {
        if (input == null) return "";
        Matcher m = URL_RE.matcher(input);
        if (m.find()) return m.group().replaceAll("[.,;]+$", "");
        return input.trim();
    }

    private static String queryParam(String url, String key) {
        Matcher m = Pattern.compile("[?&]" + key + "=([^&#]+)").matcher(url);
        return m.find() ? m.group(1) : "";
    }

    /** 解析 Bilibili 連結/裸 ID/分享文字；非 Bilibili 回傳 null。 */
    public static Ref parse(String input) {
        if (input == null) return null;
        String s = extractUrl(input);
        if (s.isEmpty()) return null;
        Ref r = new Ref();
        String low = s.toLowerCase(Locale.ROOT);
        // b23.tv 短連結（需跟隨重定向後再 parse）
        if (low.contains("b23.tv/")) {
            r.kind = KIND_SHORT;
            r.shortUrl = s.startsWith("http") ? s : "https://" + s;
            return r;
        }
        Matcher m;
        // 官方嵌入播放器 URL
        if (low.contains("player.bilibili.com/player.html")) {
            r.bvid = queryParam(s, "bvid"); r.aid = queryParam(s, "aid");
            r.cid = queryParam(s, "cid"); r.epId = queryParam(s, "episodeId");
            r.ssId = queryParam(s, "seasonId");
            r.p = parseInt(queryParam(s, "p"), 0);
            r.tSec = parseLong(queryParam(s, "t"), 0);
            r.kind = !r.epId.isEmpty() ? KIND_EP : !r.ssId.isEmpty() ? KIND_SS
                    : KIND_VIDEO;
            return (r.kind == KIND_VIDEO && r.bvid.isEmpty() && r.aid.isEmpty())
                    ? null : r;
        }
        if ((m = Pattern.compile("live\\.bilibili\\.com/(?:blanc/)?(\\d+)")
                .matcher(low)).find()) {
            r.kind = KIND_LIVE; r.roomId = m.group(1); return r;
        }
        if ((m = Pattern.compile("bangumi/play/ep(\\d+)").matcher(low)).find()) {
            r.kind = KIND_EP; r.epId = m.group(1); return r;
        }
        if ((m = Pattern.compile("bangumi/play/ss(\\d+)").matcher(low)).find()) {
            r.kind = KIND_SS; r.ssId = m.group(1); return r;
        }
        if ((m = Pattern.compile("bangumi/media/md(\\d+)").matcher(low)).find()) {
            r.kind = KIND_MD; r.mdId = m.group(1); return r;
        }
        // BV 大小寫敏感，必須在原字串上比對
        if ((m = Pattern.compile("video/(BV[0-9A-Za-z]{10})").matcher(s)).find()
                || (m = Pattern.compile("^(BV[0-9A-Za-z]{10})$").matcher(s)).find()) {
            r.kind = KIND_VIDEO; r.bvid = m.group(1);
            r.p = parseInt(queryParam(s, "p"), 0);
            r.tSec = parseLong(queryParam(s, "t"), 0);
            return r;
        }
        if ((m = Pattern.compile("video/av(\\d+)").matcher(low)).find()
                || (m = Pattern.compile("^av(\\d+)$").matcher(low)).find()) {
            r.kind = KIND_VIDEO; r.aid = m.group(1);
            r.p = parseInt(queryParam(s, "p"), 0);
            r.tSec = parseLong(queryParam(s, "t"), 0);
            return r;
        }
        // 分享文字夾帶裸 BV
        if ((m = Pattern.compile("(BV[0-9A-Za-z]{10})").matcher(input)).find()
                && low.contains("bilibili")) {
            r.kind = KIND_VIDEO; r.bvid = m.group(1); return r;
        }
        return null;
    }

    static int parseInt(String s, int def) {
        try { return Integer.parseInt(s.trim()); } catch (Exception e) { return def; }
    }
    static long parseLong(String s, long def) {
        try { return Long.parseLong(s.trim()); } catch (Exception e) { return def; }
    }

    /** 重定向最終 host 是否在允許清單（SSRF 防護）。 */
    public static boolean allowedHost(String url) {
        if (url == null) return false;
        Matcher m = Pattern.compile("^https?://([^/:?#]+)", Pattern.CASE_INSENSITIVE)
                .matcher(url.trim());
        if (!m.find()) return false;
        String host = m.group(1).toLowerCase(Locale.ROOT);
        return host.equals("bilibili.com") || host.endsWith(".bilibili.com");
    }

    /**
     * 官方字幕檔網域放行（v1.6.28）：player/v2 回的 subtitle_url 在
     * aisubtitle.hdslb.com 等 hdslb CDN，舊版只准 bilibili.com 把
     * 字幕檔擋下。只准 https＋hdslb.com/bilibili.com 網域；呼叫端
     * 不得把 session cookie 送到 hdslb（只送 bilibili.com）。
     */
    public static boolean subtitleFileAllowedHost(String url) {
        if (url == null) return false;
        Matcher m = Pattern.compile("^https://([^/:?#]+)",
                Pattern.CASE_INSENSITIVE).matcher(url.trim());
        if (!m.find()) return false;
        String host = m.group(1).toLowerCase(Locale.ROOT);
        return host.equals("hdslb.com") || host.endsWith(".hdslb.com")
                || host.equals("bilibili.com")
                || host.endsWith(".bilibili.com");
    }

    /** 官方嵌入播放器 URL（官方分享碼格式：isOutside＋aid＋bvid＋cid＋p
     *  已知多少帶多少；只帶 bvid 部分影片會顯示「視頻連結失效」錯誤頁，
     *  cid 必須是該分 P 的 cid）。彈幕預設關（不遮翻譯字幕）。 */
    public static String embedUrl(Ref r, boolean danmakuOn, boolean liveH5) {
        if (r == null) return "";
        if (r.kind == KIND_LIVE) {
            return liveH5
                    ? "https://www.bilibili.com/blackboard/live/live-activity-h5-player.html?cid="
                            + r.roomId + "&type=room"
                    : "https://www.bilibili.com/blackboard/live/live-activity-player.html?cid="
                            + r.roomId + "&danmaku=" + (danmakuOn ? 1 : 0)
                            + "&recommend=0";
        }
        StringBuilder u = new StringBuilder(
                "https://player.bilibili.com/player.html?isOutside=true");
        if (!r.aid.isEmpty() && !"0".equals(r.aid))
            u.append("&aid=").append(r.aid);
        if (!r.bvid.isEmpty()) u.append("&bvid=").append(r.bvid);
        if (!r.cid.isEmpty() && !"0".equals(r.cid))
            u.append("&cid=").append(r.cid);
        u.append("&p=").append(Math.max(1, r.p));
        if (!r.epId.isEmpty()) u.append("&episodeId=").append(r.epId);
        if (!r.ssId.isEmpty()) u.append("&seasonId=").append(r.ssId);
        if (r.tSec > 0) u.append("&t=").append(r.tSec);
        u.append("&danmaku=").append(danmakuOn ? 1 : 0)
                .append("&autoplay=0");
        return u.toString();
    }

    /** Bilibili 官方影片頁 URL（禁止轉載影片改載主站頁面，非嵌入播放器、
     *  非串流擷取；多 P 帶 p 參數）。 */
    public static String officialPageUrl(Ref r) {
        if (r == null) return "";
        String url = r.canonicalUrl();
        if (r.kind == KIND_VIDEO && r.p > 1)
            url += "?p=" + r.p;
        return url;
    }

    // ---------- 播放前狀態判定 ----------
    // 官方外鏈播放器錯誤頁在嵌入頁 JS 內渲染、HTTP 一律 200，無法靠
    // 嵌入回應偵測。故播放前先以公開 view API 查狀態：禁止轉載改官方
    // 頁面、影片本身不可播明示不載入、查不到（風控/網路）可試嵌入。
    public static final int VERDICT_EMBED = 1, VERDICT_OFFICIAL_PAGE = 2,
            VERDICT_BLOCKED = 3, VERDICT_UNKNOWN = 4;
    public static final class Verdict {
        public int kind = VERDICT_UNKNOWN;
        public String message = "";
        public Verdict() {}
        public Verdict(int kind, String message) {
            this.kind = kind; this.message = message;
        }
    }
    public static Verdict verdict(int apiCode, String apiMessage,
                                  ViewInfo info) {
        Verdict v = new Verdict();
        if (apiCode != 0) {
            switch (apiCode) {
                case -404: case 62002:
                    v.kind = VERDICT_BLOCKED;
                    v.message = "這支影片在 Bilibili 已不存在或不可見（code "
                            + apiCode + "）：可能已被 UP 主刪除、下架或設為"
                            + "僅自己可見。下一步：確認連結，或按「在 Bilibili"
                            + " 開啟」到官方頁面確認；App 不載入官方錯誤頁、"
                            + "字幕辨識不啟動，避免無聲幻覺字幕。";
                    return v;
                case -400:
                    v.kind = VERDICT_BLOCKED;
                    v.message = "這個 Bilibili 連結格式或編號不正確（code "
                            + "-400）。下一步：重新複製完整連結（BV／av／"
                            + "b23）再貼，或按「在 Bilibili 開啟」確認。";
                    return v;
                case -10403:
                    v.kind = VERDICT_BLOCKED;
                    v.message = "這支影片有地區限制（code -10403），你所在"
                            + "地區無法播放，App 不繞地區限制。下一步：按"
                            + "「在 Bilibili 開啟」看官方說明，或換一支影片。";
                    return v;
                case -101: case -403:
                    v.kind = VERDICT_BLOCKED;
                    v.message = "這支影片需要登入或權限（code " + apiCode
                            + "），可能為會員／付費／私人內容。App 不實作"
                            + "主站 Cookie 登入、不要求貼 SESSDATA、不繞付費。"
                            + "下一步：按「在 Bilibili 開啟」在官方 App／"
                            + "網頁登入觀看。";
                    return v;
                case 62004:
                    v.kind = VERDICT_BLOCKED;
                    v.message = "這支影片還在審核中（code 62004），目前無法"
                            + "播放。下一步：稍後再試，或按「在 Bilibili"
                            + " 開啟」確認。";
                    return v;
                default:
                    v.kind = VERDICT_UNKNOWN;
                    v.message = "Bilibili 狀態查詢回應錯誤（code " + apiCode
                            + "），無法先確認可否播放。仍載入官方播放器"
                            + "嘗試；若顯示錯誤頁，請按「在 Bilibili 開啟」"
                            + "確認，並停止字幕辨識避免無聲幻覺。";
                    return v;
            }
        }
        if (info == null) {
            v.kind = VERDICT_UNKNOWN;
            v.message = "查不到這支影片的公開資訊（格式可能已變或被風控），"
                    + "無法先確認可否播放。仍載入官方播放器嘗試；若顯示"
                    + "錯誤頁，請按「在 Bilibili 開啟」確認，並停止字幕"
                    + "辨識避免無聲幻覺。";
            return v;
        }
        if (info.state < 0) {
            v.kind = VERDICT_BLOCKED;
            v.message = "這支影片目前不可播放（狀態 state=" + info.state
                    + "，可能審核中、被鎖定或已進回收站）。下一步：稍後"
                    + "再試，或按「在 Bilibili 開啟」到官方頁面確認；"
                    + "App 不載入官方錯誤頁、字幕辨識不啟動。";
            return v;
        }
        if (info.noReprint) {
            // 複現 BV19AngzXEaF：view code 0/state 0 主站可播，但
            // rights.no_reprint=1，外鏈嵌入回「視頻連結失效」錯誤頁。
            v.kind = VERDICT_OFFICIAL_PAGE;
            v.message = "這支影片在 Bilibili 主站可正常播放，但 UP 主設定"
                    + "禁止轉載（no_reprint），官方嵌入播放器無法播放，"
                    + "硬載只會顯示「視頻連結失效」錯誤頁。改在 App 內"
                    + "載入 Bilibili 官方影片頁播放（非嵌入、非串流擷取，"
                    + "桌面 UA 相容模式僅用於 Bilibili 頁面），翻譯字幕"
                    + "疊加與內部音訊辨識照常；請在官方頁按播放。若官方"
                    + "頁要求登入或無法播放，按「在 Bilibili 開啟」到"
                    + "官方 App／網頁觀看（該處無翻譯字幕）。App 不繞"
                    + "禁止轉載設定。";
            return v;
        }
        if (info.parts.isEmpty()
                && (info.cid.isEmpty() || "0".equals(info.cid))) {
            v.kind = VERDICT_BLOCKED;
            v.message = "這支影片查不到可播放的分 P（cid），官方播放器"
                    + "多半會顯示錯誤頁，故不載入。下一步：按「在 "
                    + "Bilibili 開啟」到官方頁面確認是否需登入／地區／付費。";
            return v;
        }
        v.kind = VERDICT_EMBED;
        v.message = info.pay
                ? "此內容可能需會員／付費／受地區限制，官方播放器會"
                        + "如實顯示，App 不繞過。"
                : "";
        return v;
    }

    // ---------- WBI 簽名（自寫最小實作） ----------
    private static final int[] MIXIN_TAB = {
            46,47,18,2,53,8,23,32,15,50,10,31,58,3,45,35,27,43,5,49,33,9,42,
            19,29,28,14,39,12,38,41,13,37,48,7,16,24,55,40,61,26,17,0,1,60,
            51,30,4,22,25,54,21,56,59,6,63,57,62,11,36,20,34,44,52};

    public static String mixinKey(String imgKey, String subKey) {
        String raw = (imgKey == null ? "" : imgKey) + (subKey == null ? "" : subKey);
        if (raw.length() < 64) return "";
        StringBuilder sb = new StringBuilder();
        for (int i : MIXIN_TAB) sb.append(raw.charAt(i));
        return sb.substring(0, 32);
    }

    /** nav 回應取 img/sub key（code=-101 未登入仍正常回 wbi_img）。 */
    public static String[] navKeys(JSONObject nav) {
        JSONObject w = nav == null ? null
                : nav.optJSONObject("data") == null ? null
                : nav.optJSONObject("data").optJSONObject("wbi_img");
        if (w == null) return null;
        return new String[]{fileStem(w.optString("img_url", "")),
                fileStem(w.optString("sub_url", ""))};
    }
    private static String fileStem(String url) {
        int slash = url.lastIndexOf('/');
        String f = slash >= 0 ? url.substring(slash + 1) : url;
        int dot = f.indexOf('.');
        return dot > 0 ? f.substring(0, dot) : f;
    }

    /**
     * finger/spi 回應取匿名 buvid3/buvid4（v1.6.28）：留言介面
     * 除 WBI 簽名外還檢查此官方發給瀏覽器的裝置 cookie，缺了回
     * -352（2026-12-26 真連線驗證：未簽名 -352、簽名 -352、
     * 簽名＋buvid code 0）。非登入憑證、不偽造 session。
     */
    public static String[] parseBuvid(JSONObject spi) {
        JSONObject d = spi == null ? null : spi.optJSONObject("data");
        if (d == null) return null;
        String b3 = d.optString("b_3", ""), b4 = d.optString("b_4", "");
        if (b3.isEmpty() || b3.contains(";") || b3.contains(" "))
            return null;
        if (b4.contains(";") || b4.contains(" ")) b4 = "";
        return new String[]{b3, b4};
    }

    public static String buvidCookieHeader(String b3, String b4) {
        if (b3 == null || b3.isEmpty()) return "";
        String h = "buvid3=" + b3;
        if (b4 != null && !b4.isEmpty()) h += "; buvid4=" + b4;
        return h;
    }

    /** 簽名 query（原樣送出，不要讓 HTTP 函式庫重新編碼）。 */
    public static String signQuery(Map<String, String> params, String mixin,
                                   long wtsSec) {
        LinkedHashMap<String, String> p = new LinkedHashMap<>(params);
        p.put("wts", String.valueOf(wtsSec));
        List<String> keys = new ArrayList<>(p.keySet());
        Collections.sort(keys);
        StringBuilder q = new StringBuilder();
        for (String k : keys) {
            String v = p.get(k) == null ? "" : p.get(k).replaceAll("[!'()*]", "");
            if (q.length() > 0) q.append('&');
            q.append(k).append('=').append(urlEncode(v));
        }
        return q + "&w_rid=" + md5(q.toString() + mixin);
    }

    static String urlEncode(String v) {
        try {
            return URLEncoder.encode(v, "UTF-8")
                    .replace("+", "%20").replace("%7E", "~");
        } catch (Exception e) { return v; }
    }

    static String md5(String s) {
        try {
            byte[] d = MessageDigest.getInstance("MD5")
                    .digest(s.getBytes(StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder();
            for (byte b : d) sb.append(String.format(Locale.ROOT, "%02x", b));
            return sb.toString();
        } catch (Exception e) { return ""; }
    }

    // ---------- 搜尋/資訊解析 ----------
    public static String stripEm(String s) {
        if (s == null) return "";
        return s.replaceAll("<[^>]+>", "")
                .replace("&quot;", "\"").replace("&amp;", "&")
                .replace("&lt;", "<").replace("&gt;", ">").trim();
    }

    public static final class BiliPage {
        public final List<SearchCore.Result> results = new ArrayList<>();
        public int numPages = 0, numResults = 0;
    }

    /** type: video / live_room / media_bangumi。 */
    public static BiliPage parseSearch(JSONObject root, String type) {
        BiliPage page = new BiliPage();
        JSONObject data = root == null ? null : root.optJSONObject("data");
        if (data == null) return page;
        page.numPages = data.optInt("numPages", 0);
        page.numResults = data.optInt("numResults", 0);
        JSONArray arr = data.optJSONArray("result");
        if (arr == null) return page;
        for (int i = 0; i < arr.length(); i++) {
            JSONObject o = arr.optJSONObject(i);
            if (o == null) continue;
            SearchCore.Result r = new SearchCore.Result();
            r.platform = "bilibili";
            r.title = stripEm(o.optString("title", ""));
            if (r.title.isEmpty()) r.title = "（無標題）";
            r.desc = stripEm(o.optString("description",
                    o.optString("desc", "")));
            if ("live_room".equals(type)) {
                r.id = String.valueOf(o.optLong("roomid", 0));
                if ("0".equals(r.id)) continue;
                r.channel = stripEm(o.optString("uname", ""));
                r.live = o.optInt("live_status", 0) == 1;
                r.viewers = o.optLong("online", -1);
                r.meta = (r.live ? "🔴直播中・" : "未開播・")
                        + "人氣 " + r.viewers + "・"
                        + stripEm(o.optString("cate_name", ""));
                r.directUrl = "https://live.bilibili.com/" + r.id;
            } else if ("media_bangumi".equals(type)) {
                long ss = o.optLong("season_id", 0);
                long ep = o.optLong("ep_id", 0);
                if (ss == 0 && ep == 0) continue;
                r.id = ss > 0 ? "ss" + ss : "ep" + ep;
                r.channel = stripEm(o.optString("areas",
                        o.optString("season_type_name", "番劇")));
                r.meta = stripEm(o.optString("index_show",
                        o.optString("pubtime", "")));
                r.directUrl = ss > 0
                        ? "https://www.bilibili.com/bangumi/play/ss" + ss
                        : "https://www.bilibili.com/bangumi/play/ep" + ep;
            } else {
                r.id = o.optString("bvid", "");
                if (r.id.isEmpty()) {
                    long aid = o.optLong("aid", 0);
                    if (aid == 0) continue;
                    r.id = "av" + aid;
                }
                r.channel = stripEm(o.optString("author", ""));
                r.viewers = o.optLong("play", -1);
                r.meta = o.optString("duration", "") + "・播放 " + r.viewers
                        + "・彈幕 " + o.optLong("danmaku", 0);
                JSONObject sRights = o.optJSONObject("rights");
                if ((sRights != null && sRights.optInt("no_reprint", 0) == 1)
                        || o.optInt("no_reprint", 0) == 1)
                    r.meta += "・🚫禁止轉載（改官方頁面播放）";
                r.directUrl = "https://www.bilibili.com/video/" + r.id;
            }
            page.results.add(r);
        }
        return page;
    }

    public static final class Part {
        public String label = "", cid = "", bvid = "", epId = "", aid = "";
        public int page = 0;
        public boolean badgeVip = false;
    }
    public static final class ViewInfo {
        public String title = "", bvid = "", aid = "", cid = "";
        public final List<Part> parts = new ArrayList<>();
        public boolean pay = false;
        public boolean noReprint = false; // rights.no_reprint=1 禁止轉載
        public long state = 0;            // data.state：0 正常、<0 不可播
    }

    public static ViewInfo parseView(JSONObject root) {
        ViewInfo v = new ViewInfo();
        JSONObject d = root == null ? null : root.optJSONObject("data");
        if (d == null) return v;
        v.title = d.optString("title", "");
        v.bvid = d.optString("bvid", "");
        v.aid = String.valueOf(d.optLong("aid", 0));
        v.cid = String.valueOf(d.optLong("cid", 0));
        v.state = d.optLong("state", 0);
        JSONObject rights = d.optJSONObject("rights");
        if (rights != null) {
            v.pay = rights.optInt("pay", 0) == 1
                    || rights.optInt("ugc_pay", 0) == 1
                    || rights.optInt("arc_pay", 0) == 1;
            v.noReprint = rights.optInt("no_reprint", 0) == 1;
        }
        JSONArray pages = d.optJSONArray("pages");
        if (pages != null) for (int i = 0; i < pages.length(); i++) {
            JSONObject p = pages.optJSONObject(i);
            if (p == null) continue;
            Part part = new Part();
            part.label = "P" + p.optInt("page", i + 1) + " "
                    + p.optString("part", "");
            part.cid = String.valueOf(p.optLong("cid", 0));
            part.bvid = v.bvid;
            part.aid = v.aid;
            part.page = p.optInt("page", i + 1);
            v.parts.add(part);
        }
        return v;
    }

    public static ViewInfo parseSeason(JSONObject root) {
        ViewInfo v = new ViewInfo();
        JSONObject d = root == null ? null : root.optJSONObject("result");
        if (d == null) return v;
        v.title = d.optString("title", "");
        JSONObject rights = d.optJSONObject("rights");
        if (rights != null) v.pay = rights.optInt("can_watch", 1) == 0
                || rights.optInt("is_preview", 0) == 1
                || rights.optInt("area_limit", 0) != 0;
        JSONArray eps = d.optJSONArray("episodes");
        if (eps != null) for (int i = 0; i < eps.length(); i++) {
            JSONObject e = eps.optJSONObject(i);
            if (e == null) continue;
            Part part = new Part();
            part.epId = String.valueOf(e.optLong("id", 0));
            part.cid = String.valueOf(e.optLong("cid", 0));
            part.bvid = e.optString("bvid", "");
            part.aid = String.valueOf(e.optLong("aid", 0));
            part.page = i + 1;
            String badge = e.optString("badge", "");
            part.badgeVip = badge.contains("会员") || badge.contains("會員");
            part.label = e.optString("title", String.valueOf(i + 1)) + " "
                    + e.optString("long_title", "")
                    + (badge.isEmpty() ? "" : "（" + badge + "）");
            v.parts.add(part);
        }
        return v;
    }

    /** 官方字幕狀態：回傳 need_login / has_tracks / none。只查狀態不取軌。 */
    public static String subtitleState(JSONObject playerV2) {
        JSONObject d = playerV2 == null ? null : playerV2.optJSONObject("data");
        if (d == null) return "none";
        JSONObject sub = d.optJSONObject("subtitle");
        JSONArray tracks = sub == null ? null : sub.optJSONArray("subtitles");
        if (tracks != null && tracks.length() > 0) return "has_tracks";
        if (d.optBoolean("need_login_subtitle", false)) return "need_login";
        return "none";
    }

    // ---------- 直播彈幕封包 ----------
    public static byte[] danmuPacket(int op, byte[] body) {
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        int len = 16 + body.length;
        writeIntBE(o, len); writeShortBE(o, 16); writeShortBE(o, 1);
        writeIntBE(o, op); writeIntBE(o, 1);
        o.write(body, 0, body.length);
        return o.toByteArray();
    }
    private static void writeIntBE(ByteArrayOutputStream o, int v) {
        o.write((v >>> 24) & 0xff); o.write((v >>> 16) & 0xff);
        o.write((v >>> 8) & 0xff); o.write(v & 0xff);
    }
    private static void writeShortBE(ByteArrayOutputStream o, int v) {
        o.write((v >>> 8) & 0xff); o.write(v & 0xff);
    }
    static int readIntBE(byte[] b, int off) {
        return ((b[off] & 0xff) << 24) | ((b[off + 1] & 0xff) << 16)
                | ((b[off + 2] & 0xff) << 8) | (b[off + 3] & 0xff);
    }

    public static final class DanmuMsg {
        public String text = "", author = "", badge = "";
        public boolean priority = false;
    }

    /** 解析一包 WS binary payload（可含多個封包、zlib 壓縮 op5）→ 彈幕列表。
     *  authOk[0] 會被設為是否收到 op8 認證回覆。 */
    public static List<DanmuMsg> parseDanmuPayload(byte[] payload,
                                                   boolean[] authOk) {
        List<DanmuMsg> out = new ArrayList<>();
        parsePackets(payload, out, authOk, 0);
        return out;
    }
    private static void parsePackets(byte[] b, List<DanmuMsg> out,
                                     boolean[] authOk, int depth) {
        if (b == null || depth > 3) return;
        int off = 0;
        while (off + 16 <= b.length) {
            int len = readIntBE(b, off);
            int ver = ((b[off + 6] & 0xff) << 8) | (b[off + 7] & 0xff);
            int op = readIntBE(b, off + 8);
            if (len < 16 || off + len > b.length) break;
            byte[] body = new byte[len - 16];
            System.arraycopy(b, off + 16, body, 0, body.length);
            if (op == 8 && authOk != null) authOk[0] = true;
            else if (op == 5) {
                if (ver == 2) parsePackets(inflate(body), out, authOk, depth + 1);
                else {
                    DanmuMsg m = parseDanmuJson(new String(body, StandardCharsets.UTF_8));
                    if (m != null) out.add(m);
                }
            }
            off += len;
        }
    }
    static byte[] inflate(byte[] body) {
        try (InflaterInputStream in = new InflaterInputStream(
                new ByteArrayInputStream(body));
             ByteArrayOutputStream o = new ByteArrayOutputStream()) {
            byte[] buf = new byte[8192]; int n;
            while ((n = in.read(buf)) > 0) o.write(buf, 0, n);
            return o.toByteArray();
        } catch (Exception e) { return new byte[0]; }
    }

    /** DANMU_MSG：info[1] 文字、info[2][1] 暱稱（匿名多為遮罩）、
     *  info[3] 粉絲牌、info[7] 大航海等級（>0 視為重要優先）。 */
    public static DanmuMsg parseDanmuJson(String json) {
        try {
            JSONObject j = new JSONObject(json);
            String cmd = j.optString("cmd", "");
            if (!cmd.startsWith("DANMU_MSG")) return null;
            JSONArray info = j.optJSONArray("info");
            if (info == null || info.length() < 3) return null;
            DanmuMsg m = new DanmuMsg();
            m.text = info.optString(1, "").trim();
            if (m.text.isEmpty()) return null;
            JSONArray user = info.optJSONArray(2);
            if (user != null) m.author = user.optString(1, "");
            JSONArray medal = info.optJSONArray(3);
            if (medal != null && medal.length() > 1)
                m.badge = medal.optString(1, "");
            int guard = info.optInt(7, 0);
            m.priority = guard > 0;
            if (guard > 0) m.badge = (m.badge.isEmpty() ? "" : m.badge + "・")
                    + "大航海";
            return m;
        } catch (Exception e) { return null; }
    }

    /** getDanmuInfo 回應 → [token, host, wssPort]，失敗回 null。 */
    public static String[] danmuInfo(JSONObject root) {
        JSONObject d = root == null ? null : root.optJSONObject("data");
        if (d == null || root.optInt("code", -1) != 0) return null;
        String token = d.optString("token", "");
        JSONArray hosts = d.optJSONArray("host_list");
        if (token.isEmpty() || hosts == null || hosts.length() == 0) return null;
        JSONObject h = hosts.optJSONObject(0);
        if (h == null) return null;
        return new String[]{token, h.optString("host", ""),
                String.valueOf(h.optInt("wss_port", 443))};
    }

    // ---------- Index-Translate 範本 ----------
    public static final String INDEX_ENDPOINT =
            "https://index-translate.bilibili.com/v1";
    public static final String INDEX_MODEL = "Index-Translate-35B-A3B";
    // v1.6.22 WAF：非瀏覽器身分請求回 HTTP 412（實測預設 UA 412、
    // 瀏覽器 UA＋Referer/Origin 200）。Index 請求一律帶瀏覽器身分，
    // 含 /models 清單/分項測試，不只 chat/completions。
    public static final String INDEX_UA =
            "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
            + "(KHTML, like Gecko) Chrome/120.0.6099.43 Mobile Safari/537.36";
    public static final String INDEX_REFERER = "https://www.bilibili.com/";
    public static final String INDEX_ORIGIN = "https://www.bilibili.com";
    public static final String INDEX_TEMPLATE_NAME =
            "Bilibili Index-Translate（免費公開 API，免申請）";

    public static boolean isIndexEndpoint(String endpoint) {
        if (endpoint == null) return false;
        return endpoint.trim().replaceAll("/+$", "")
                .equalsIgnoreCase(INDEX_ENDPOINT);
    }

    /** 目標語言指令：全中文 prompt。v1.6.22：語言名一律中文寫法，
     *  不把 English/日本語等原文語言名混入 prompt（空間版實測會誘發
     *  粵語書面語）；繁中明寫台灣用語＋禁簡體/大陸用語/粵語書面語。 */
    public static String targetInstruction(String targetCode, String targetName) {
        if (targetCode == null) targetCode = "";
        switch (targetCode) {
            case "zh-TW":
                return "繁體中文（台灣用語，使用台灣慣用詞彙與標點，"
                        + "不要使用簡體字、中國大陸用語或粵語書面語，"
                        + "不要出現「唔、嘅、咗、喺、冇、佢哋」等粵語字）";
            case "zh-CN": return "簡體中文（中國大陸用語）";
            case "en": return "英文";
            case "ja": return "日文";
            case "ko": return "韓文";
            case "es": return "西班牙文";
            case "fr": return "法文";
            case "de": return "德文";
            case "vi": return "越南文";
            case "th": return "泰文";
            case "id": return "印尼文";
            case "ar": return "阿拉伯文";
            case "ru": return "俄文";
            case "yue": return "粵語（香港口語用字）";
            default:
                return targetName == null || targetName.trim().isEmpty()
                        ? "繁體中文（台灣用語）" : targetName.trim();
        }
    }

    /** HTTP 錯誤白話化：412 是 Bilibili 網站防護擋下非瀏覽器請求，
     *  不是金鑰問題；明示退回、不無限重試。HTML 錯誤頁不整段顯示。 */
    public static String friendlyHttpError(int code, String body,
                                           boolean index) {
        if (code == 412)
            return "HTTP 412：B站 AI 翻譯被 Bilibili 網站防護擋下"
                    + "（非瀏覽器請求被攔，不是金鑰問題）。已退回本地/"
                    + "快速譯文，不會一直重試；稍後再試，或改用其他雲端翻譯";
        if (code == 429)
            return "HTTP 429：雲端翻譯請求太頻繁/額度受限，已退回本地/"
                    + "快速譯文，稍後再試";
        if (code == 401 || code == 403)
            return "HTTP " + code + "：雲端金鑰無效或無權限"
                    + (index ? "（Index 免金鑰，可能是公開端點暫時限制，"
                            + "已退回本地/快速譯文）"
                            : "，請檢查金鑰（遮罩欄位）");
        if (code >= 500)
            return "HTTP " + code + "：雲端翻譯服務暫時異常，已退回本地/"
                    + "快速譯文，稍後再試";
        String b = body == null ? "" : body.trim();
        if (b.startsWith("<")) b = "";
        if (b.length() > 160) b = b.substring(0, 160);
        return "HTTP " + code + (b.isEmpty() ? "：雲端翻譯請求失敗" : "：" + b);
    }

    /** 412/401/403/400 重試不會變好，不重試（避免無限/浪費重試）。 */
    public static boolean shouldRetryHttp(int code) {
        return code != 412 && code != 401 && code != 403 && code != 400
                && code != 402 && code != 404;
    }

    /** 從例外訊息解析 HTTP 碼（friendlyHttpError 格式），無則 -1。 */
    public static int httpCodeOf(String message) {
        if (message == null) return -1;
        java.util.regex.Matcher m = java.util.regex.Pattern
                .compile("HTTP (\\d{3})").matcher(message);
        return m.find() ? parseInt(m.group(1), -1) : -1;
    }

    /** kind: subtitle / chat / search / draft / image / plain。 */
    public static String indexPrompt(String kind, String targetCode,
                                     String targetName, String glossary,
                                     String tone) {
        String tgt = targetInstruction(targetCode, targetName);
        StringBuilder sb = new StringBuilder();
        switch (kind == null ? "plain" : kind) {
            case "subtitle":
                sb.append("你是即時字幕翻譯。把口語字幕翻成").append(tgt)
                  .append("，保留語氣與專有名詞，譯文簡潔適合字幕閱讀。")
                  .append("未完句不要補成完整句、不要加句尾句點（。或 .），")
                  .append("保留原語氣與問號／驚嘆。");
                break;
            case "chat":
                sb.append("你是直播聊天/彈幕翻譯。把彈幕口語、俚語、梗翻成")
                  .append(tgt).append("，保留表情符號與 @提及原樣。");
                break;
            case "search":
                sb.append("把影片標題/簡介/頻道名翻成").append(tgt)
                  .append("，專有名詞保留原文或通用譯名。");
                break;
            case "draft":
                sb.append("把使用者想在直播聊天室發的中文訊息翻成").append(tgt);
                if ("polite".equals(tone)) sb.append("，語氣禮貌客氣");
                else if ("casual".equals(tone)) sb.append("，語氣口語自然");
                else if ("fan".equals(tone))
                    sb.append("，語氣像粉絲應援，活潑但不失禮");
                sb.append("。只輸出譯文。");
                break;
            case "image":
                sb.append("辨識圖片中的全部文字並翻成").append(tgt)
                  .append("，逐行輸出，不要解釋。");
                break;
            default:
                sb.append("把文字翻成").append(tgt).append("。");
        }
        if (glossary != null && !glossary.trim().isEmpty())
            sb.append("術語/角色名對照（必須照用）：").append(glossary.trim()).append("。");
        sb.append("直接輸出翻譯結果，不要進行任何解釋，不要加引號。");
        return sb.toString();
    }

    /** 編號批次輸入（1. …逐行）。 */
    public static String numberedInput(List<String> lines) {
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < lines.size(); i++) {
            if (i > 0) sb.append('\n');
            sb.append(i + 1).append(". ")
              .append(lines.get(i).replace('\n', ' ').trim());
        }
        return sb.toString();
    }

    /** 解析編號批次輸出：行數/編號完全對齊才回傳，否則 null（呼叫端逐句重試）。 */
    public static List<String> parseNumbered(String out, int expected) {
        if (out == null || expected <= 0) return null;
        String[] rows = out.trim().split("\n");
        List<String> res = new ArrayList<>();
        Pattern p = Pattern.compile("^\\s*(\\d+)\\s*[.、:：)]\\s*(.*)$");
        for (String row : rows) {
            if (row.trim().isEmpty()) continue;
            Matcher m = p.matcher(row.trim());
            if (!m.find()) return null;
            int idx = parseInt(m.group(1), -1);
            if (idx != res.size() + 1) return null;
            res.add(m.group(2).trim());
        }
        return res.size() == expected ? res : null;
    }

    /** 去掉模型可能輸出的 think 標籤。 */
    public static String stripThink(String s) {
        if (s == null) return "";
        return s.replaceAll("(?s)<think>.*?</think>", "").trim();
    }
}
