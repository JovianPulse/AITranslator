package com.ailivetranslate.app;

import org.json.JSONObject;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

// v1.6.23 Bilibili QR 掃碼登入純邏輯（無 Android 相依，JVM 測試可驗）。
// 端點為 Bilibili 網頁版 passport 非官方文件介面（generate/poll），
// 可能因 B站調整失效，介面明示。session（SESSDATA 等）只由
// MainActivity 以 Android Keystore AES-GCM 加密存本機，不進匯出/
// log/診斷；本檔只做狀態機、倒數、cookie 欄位擷取與網域檢查，
// 不保存、不輸出任何 session 值。
public final class BiliQrCore {
    private BiliQrCore() {}

    public static final String GENERATE_URL =
            "https://passport.bilibili.com/x/passport-login/web/qrcode/generate";
    public static final String POLL_URL =
            "https://passport.bilibili.com/x/passport-login/web/qrcode/poll";
    public static final int QR_TTL_SEC = 180;
    public static final int POLL_INTERVAL_MS = 2000;

    public static final int STATE_WAIT_SCAN = 86101;    // 未掃碼
    public static final int STATE_WAIT_CONFIRM = 86090; // 已掃待手機確認
    public static final int STATE_SUCCESS = 0;
    public static final int STATE_EXPIRED = 86038;

    public static String stateText(int code) {
        switch (code) {
            case STATE_WAIT_SCAN:
                return "等待掃碼：用 Bilibili App「掃一掃」掃描 QR Code，"
                        + "或用下方同機三路（跳 B站 App／存相簿掃描／"
                        + "另一裝置掃碼）。";
            case STATE_WAIT_CONFIRM:
                return "已掃碼，等待你在手機 Bilibili App 按「確認登入」…";
            case STATE_SUCCESS:
                return "登入成功。";
            case STATE_EXPIRED:
                return "QR Code 已過期，按「重新產生」再掃一次。";
            default:
                return "Bilibili 回應未知狀態（code " + code
                        + "），可按「重新產生」重試；介面為非官方文件端點，"
                        + "可能因 B站調整失效。";
        }
    }

    public static boolean isTerminal(int code) {
        return code == STATE_SUCCESS || code == STATE_EXPIRED;
    }

    /** 倒數剩餘秒（不為負）；0＝過期應重新產生。 */
    public static int remainingSec(long generatedAtMs, long nowMs) {
        long elapsed = (nowMs - generatedAtMs) / 1000L;
        long left = QR_TTL_SEC - elapsed;
        return left <= 0 ? 0 : (int) left;
    }

    /** generate 回應 → [url, qrcode_key]；格式不符回 null。 */
    public static String[] parseGenerate(JSONObject root) {
        if (root == null || root.optInt("code", -1) != 0) return null;
        JSONObject data = root.optJSONObject("data");
        if (data == null) return null;
        String url = data.optString("url", "");
        String key = data.optString("qrcode_key", "");
        if (url.isEmpty() || key.isEmpty()) return null;
        return new String[]{url, key};
    }

    /** poll 回應 → data.code；格式不符回 -999。 */
    public static int parsePollCode(JSONObject root) {
        if (root == null) return -999;
        JSONObject data = root.optJSONObject("data");
        if (data == null) return -999;
        return data.optInt("code", -999);
    }

    /**
     * 從 Set-Cookie 標頭擷取登入 session 欄位（只取需要的名稱）。
     * 回傳 map 可能為空；值只交給加密儲存，呼叫端不得 log/顯示。
     */
    public static Map<String, String> parseSessionCookies(
            List<String> setCookieHeaders) {
        Map<String, String> out = new LinkedHashMap<>();
        if (setCookieHeaders == null) return out;
        String[] wanted = {"SESSDATA", "bili_jct", "DedeUserID",
                "DedeUserID__ckMd5", "sid"};
        for (String header : setCookieHeaders) {
            if (header == null) continue;
            String first = header.split(";", 2)[0].trim();
            int eq = first.indexOf('=');
            if (eq <= 0) continue;
            String name = first.substring(0, eq).trim();
            String value = first.substring(eq + 1).trim();
            for (String w : wanted) {
                if (w.equals(name) && !value.isEmpty()
                        && !"deleted".equals(value))
                    out.put(name, value);
            }
        }
        return out;
    }

    public static boolean hasSession(Map<String, String> cookies) {
        return cookies != null
                && cookies.getOrDefault("SESSDATA", "").length() > 0
                && cookies.getOrDefault("bili_jct", "").length() > 0;
    }

    /** session 只准送 bilibili.com 官方網域（SSRF/外洩防護）。 */
    public static boolean sessionAllowedHost(String url) {
        return BilibiliCore.allowedHost(url);
    }

    /** 組 Cookie 標頭（只在送往 bilibili.com 時呼叫）。 */
    public static String cookieHeader(Map<String, String> cookies) {
        if (cookies == null || cookies.isEmpty()) return "";
        StringBuilder sb = new StringBuilder();
        for (Map.Entry<String, String> e : cookies.entrySet()) {
            if (sb.length() > 0) sb.append("; ");
            sb.append(e.getKey()).append('=').append(e.getValue());
        }
        return sb.toString();
    }

    // ---------- v1.6.28 session 套用播放器＋失效判定 ----------
    public static final int NAV_LOGGED_IN = 1;
    public static final int NAV_EXPIRED = 2;   // 明確未登入/失效
    public static final int NAV_UNKNOWN = 3;   // 網路/風控等，不能判失效

    /** nav 回應判定：只有明確 -101/未登入才算失效，其餘未知不誤殺。 */
    public static int navState(JSONObject root) {
        if (root == null) return NAV_UNKNOWN;
        int code = root.optInt("code", -999);
        JSONObject data = root.optJSONObject("data");
        if (code == 0 && data != null
                && data.optBoolean("isLogin", false))
            return NAV_LOGGED_IN;
        if (code == -101) return NAV_EXPIRED;
        if (code == 0 && data != null
                && data.has("isLogin")
                && !data.optBoolean("isLogin", true))
            return NAV_EXPIRED;
        return NAV_UNKNOWN;
    }

    private static final String[] SESSION_NAMES = {"SESSDATA", "bili_jct",
            "DedeUserID", "DedeUserID__ckMd5", "sid"};

    /**
     * session → WebView CookieManager 字串（只限 .bilibili.com）。
     * 只輸出已知欄位，uname 等非 cookie 欄位不外送；值含分號/空白
     * 者略過（防 cookie 注入）。
     */
    public static java.util.List<String> webViewCookieStrings(
            Map<String, String> cookies) {
        java.util.List<String> out = new java.util.ArrayList<>();
        if (cookies == null) return out;
        for (String name : SESSION_NAMES) {
            String v = cookies.get(name);
            if (v == null || v.isEmpty()) continue;
            if (v.contains(";") || v.contains(" ") || v.contains("\n"))
                continue;
            out.add(name + "=" + v
                    + "; Domain=.bilibili.com; Path=/; Secure");
        }
        return out;
    }

    /** 登出/失效時清除 WebView 內 B站 cookie 的過期字串。 */
    public static java.util.List<String> webViewCookieClearStrings() {
        java.util.List<String> out = new java.util.ArrayList<>();
        for (String name : SESSION_NAMES)
            out.add(name + "=; Domain=.bilibili.com; Path=/; Secure"
                    + "; Expires=Thu, 01 Jan 1970 00:00:00 GMT");
        return out;
    }

    /**
     * 解析 Cookie 標頭字串（官方登入頁 WebView 登入後由
     * CookieManager 取回）→ session 欄位。只取已知名稱。
     */
    public static Map<String, String> parseCookieHeader(String header) {
        Map<String, String> out = new LinkedHashMap<>();
        if (header == null) return out;
        for (String part : header.split(";")) {
            String p = part.trim();
            int eq = p.indexOf('=');
            if (eq <= 0) continue;
            String name = p.substring(0, eq).trim();
            String value = p.substring(eq + 1).trim();
            for (String w : SESSION_NAMES)
                if (w.equals(name) && !value.isEmpty()
                        && !"deleted".equals(value))
                    out.put(name, value);
        }
        return out;
    }

    /** 同機跳 B站 App 的 QR 連結檢查：只准 passport.bilibili.com。 */
    public static boolean isPassportQrUrl(String url) {
        if (url == null) return false;
        java.util.regex.Matcher m = java.util.regex.Pattern.compile(
                "^https://([^/:?#]+)", java.util.regex.Pattern.CASE_INSENSITIVE)
                .matcher(url.trim());
        return m.find()
                && "passport.bilibili.com".equalsIgnoreCase(m.group(1));
    }

    /** 登入狀態一行文案（未登入/已登入帳號/已失效需重登），無假成功。 */
    public static String statusText(boolean loggedIn, boolean expired,
                                    String uname) {
        String name = uname == null ? "" : uname.trim();
        if (loggedIn)
            return "Bilibili 已登入"
                    + (name.isEmpty() ? "" : "（帳號 " + name + "）")
                    + "：播放器/官方字幕/留言發言用你的帳號權限。";
        if (expired)
            return "Bilibili 登入已失效"
                    + (name.isEmpty() ? "" : "（帳號 " + name + "）")
                    + "，需重新登入：按「Bilibili QR 登入」同機確認，"
                    + "未登入播 B站影片可能只試看 30 秒。";
        return "Bilibili 未登入：登入後播放器解除試看限制、"
                + "可用官方字幕與留言發言；不登入也能看公開留言。";
    }

    /** nav 回應是否已登入＋帳號名稱；未登入回 null。 */
    public static String parseNavUname(JSONObject root) {
        if (root == null || root.optInt("code", -1) != 0) return null;
        JSONObject data = root.optJSONObject("data");
        if (data == null || !data.optBoolean("isLogin", false)) return null;
        String uname = data.optString("uname", "");
        return uname.isEmpty() ? "（已登入）" : uname;
    }
}
