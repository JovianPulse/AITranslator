package com.ailivetranslate.app;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.UnsupportedEncodingException;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

// v1.6.11 登入發聊天訊息（App 版先行）：Google/YouTube 與 Twitch 官方 OAuth。
// 純邏輯（無 Android 相依）可 JVM 單元測試：PKCE、授權 URL、token 交換
// body、送出請求組裝、錯誤分類。憑證由使用者自建 OAuth 用戶端填入設定，
// token 由 MainActivity 以 Android Keystore 加密保存，不進 repo/匯出。
//
// Google：桌面應用程式（Desktop app）類型用戶端＋loopback redirect
// （http://127.0.0.1:<port>/oauth2callback）＋PKCE，瀏覽器（Custom Tab /
// 系統瀏覽器）開啟授權頁，不用 WebView 登入。scope 最小化只取
// youtube.force-ssl（liveChatMessages.insert 必需）。
// Twitch：官方 device code flow（twitch.tv/activate 輸入代碼），免 redirect
// URI、免 client secret；scope 只取 user:write:chat，發言走 Helix
// Send Chat Message。
public final class ChatAuth {
    private ChatAuth() {}

    public static final String GOOGLE_SCOPE =
            "https://www.googleapis.com/auth/youtube.force-ssl";
    public static final String TWITCH_SCOPE = "user:write:chat";
    public static final int LOOPBACK_PORT = 8765;
    public static final String GOOGLE_REDIRECT =
            "http://127.0.0.1:" + LOOPBACK_PORT + "/oauth2callback";

    // ---------- PKCE ----------
    public static String newCodeVerifier() {
        byte[] b = new byte[48];
        new SecureRandom().nextBytes(b);
        return b64url(b);
    }

    public static String codeChallenge(String verifier) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            return b64url(md.digest(verifier.getBytes(StandardCharsets.US_ASCII)));
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    public static String newState() {
        byte[] b = new byte[16];
        new SecureRandom().nextBytes(b);
        return b64url(b);
    }

    private static String b64url(byte[] b) {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(b);
    }

    private static String enc(String s) {
        try {
            return URLEncoder.encode(s == null ? "" : s, "UTF-8");
        } catch (UnsupportedEncodingException e) {
            return "";
        }
    }

    // ---------- Google OAuth ----------
    public static String googleAuthUrl(String clientId, String challenge, String state) {
        return "https://accounts.google.com/o/oauth2/v2/auth"
                + "?client_id=" + enc(clientId)
                + "&redirect_uri=" + enc(GOOGLE_REDIRECT)
                + "&response_type=code"
                + "&scope=" + enc(GOOGLE_SCOPE)
                + "&code_challenge=" + enc(challenge)
                + "&code_challenge_method=S256"
                + "&state=" + enc(state)
                + "&access_type=offline"
                + "&prompt=consent";
    }

    public static String googleTokenBody(String clientId, String clientSecret,
                                         String code, String verifier) {
        return "client_id=" + enc(clientId)
                + "&client_secret=" + enc(clientSecret)
                + "&code=" + enc(code)
                + "&code_verifier=" + enc(verifier)
                + "&grant_type=authorization_code"
                + "&redirect_uri=" + enc(GOOGLE_REDIRECT);
    }

    public static String googleRefreshBody(String clientId, String clientSecret,
                                           String refreshToken) {
        return "client_id=" + enc(clientId)
                + "&client_secret=" + enc(clientSecret)
                + "&refresh_token=" + enc(refreshToken)
                + "&grant_type=refresh_token";
    }

    // loopback redirect 的請求行解析：GET /oauth2callback?code=..&state=.. HTTP/1.1
    // 回傳 [code, state, error]，缺項為空字串；非 callback 路徑回 null。
    public static String[] parseLoopbackRequest(String requestLine) {
        if (requestLine == null) return null;
        String[] parts = requestLine.trim().split(" ");
        if (parts.length < 2 || !parts[1].startsWith("/oauth2callback")) return null;
        String code = "", state = "", error = "";
        int q = parts[1].indexOf('?');
        if (q >= 0) {
            for (String kv : parts[1].substring(q + 1).split("&")) {
                int eq = kv.indexOf('=');
                if (eq < 0) continue;
                String k = kv.substring(0, eq);
                String v = urlDecode(kv.substring(eq + 1));
                if (k.equals("code")) code = v;
                else if (k.equals("state")) state = v;
                else if (k.equals("error")) error = v;
            }
        }
        return new String[]{code, state, error};
    }

    private static String urlDecode(String s) {
        try {
            return java.net.URLDecoder.decode(s, "UTF-8");
        } catch (Exception e) {
            return s;
        }
    }

    // ---------- Twitch device code flow ----------
    public static String twitchDeviceBody(String clientId) {
        return "client_id=" + enc(clientId) + "&scopes=" + enc(TWITCH_SCOPE);
    }

    public static String twitchDeviceTokenBody(String clientId, String deviceCode) {
        return "client_id=" + enc(clientId)
                + "&device_code=" + enc(deviceCode)
                + "&grant_type=urn:ietf:params:oauth:grant-type:device_code";
    }

    public static String twitchRefreshBody(String clientId, String refreshToken) {
        return "client_id=" + enc(clientId)
                + "&refresh_token=" + enc(refreshToken)
                + "&grant_type=refresh_token";
    }

    // ---------- 送出請求組裝 ----------
    // YouTube Data API v3 liveChatMessages.insert（part=snippet）
    public static JSONObject youtubeInsertBody(String liveChatId, String text)
            throws Exception {
        JSONObject snippet = new JSONObject()
                .put("liveChatId", liveChatId)
                .put("type", "textMessageEvent")
                .put("textMessageDetails",
                        new JSONObject().put("messageText", text));
        return new JSONObject().put("snippet", snippet);
    }

    // videos.list 回應取 activeLiveChatId（無直播聊天回 null）
    public static String activeLiveChatId(JSONObject videosList) {
        if (videosList == null) return null;
        JSONArray items = videosList.optJSONArray("items");
        if (items == null || items.length() == 0) return null;
        JSONObject details = items.optJSONObject(0) == null ? null
                : items.optJSONObject(0).optJSONObject("liveStreamingDetails");
        if (details == null) return null;
        String id = details.optString("activeLiveChatId", "");
        return id.isEmpty() ? null : id;
    }

    // Twitch Helix Send Chat Message
    public static JSONObject twitchSendBody(String broadcasterId, String senderId,
                                            String message) throws Exception {
        return new JSONObject()
                .put("broadcaster_id", broadcasterId)
                .put("sender_id", senderId)
                .put("message", message);
    }

    // Helix users 回應取第一筆 id
    public static String helixUserId(JSONObject users) {
        if (users == null) return null;
        JSONArray data = users.optJSONArray("data");
        if (data == null || data.length() == 0 || data.optJSONObject(0) == null)
            return null;
        String id = data.optJSONObject(0).optString("id", "");
        return id.isEmpty() ? null : id;
    }

    // Helix send 回應：data[0].is_sent / drop_reason
    public static String twitchDropReason(JSONObject resp) {
        if (resp == null) return "無回應";
        JSONArray data = resp.optJSONArray("data");
        if (data == null || data.length() == 0 || data.optJSONObject(0) == null)
            return "回應格式異常";
        JSONObject d = data.optJSONObject(0);
        if (d.optBoolean("is_sent", false)) return null;
        JSONObject drop = d.optJSONObject("drop_reason");
        String msg = drop == null ? "" : drop.optString("message", "");
        return msg.isEmpty() ? "訊息被 Twitch 丟棄（慢速模式/追隨者限定/封鎖詞等）" : msg;
    }

    // ---------- 錯誤分類（白話原因＋下一步） ----------
    public static String classifySendError(String platform, int httpCode, String body) {
        String b = body == null ? "" : body;
        String low = b.toLowerCase(java.util.Locale.ROOT);
        if (httpCode == 401 || low.contains("invalid_grant")
                || low.contains("unauthorized") || low.contains("invalid token"))
            return "登入已失效或權限不足（HTTP " + httpCode
                    + "）。下一步：到進階設定重新登入" + platform + "。";
        if (low.contains("quota") || low.contains("ratelimitexceeded")
                || low.contains("rate limit") || httpCode == 429)
            return platform + " 配額/速率限制（HTTP " + httpCode
                    + "）。下一步：稍等再送；YouTube Data API 每日配額用完需等重置"
                    + "或到 Google Cloud 申請提高配額。";
        if (low.contains("livechatdisabled") || low.contains("chat is disabled")
                || low.contains("live chat is disabled"))
            return "這場直播聊天室已關閉，無法發言。下一步：換一場聊天開啟的直播。";
        if (low.contains("livechatnotfound") || low.contains("livechatended")
                || low.contains("not found"))
            return "找不到進行中的聊天室（直播可能已結束）。下一步：確認直播進行中後重送。";
        if (low.contains("forbidden") || httpCode == 403)
            return "被拒絕（HTTP 403）：可能會員限定聊天、慢速模式、需訂閱/追隨"
                    + "一段時間、或帳號被禁言。下一步：確認聊天室發言資格後再送。";
        if (low.contains("slow") || low.contains("follower") || low.contains("subscriber"))
            return "聊天室有限制（慢速模式/追隨者或訂閱者限定）。下一步：等冷卻時間"
                    + "或符合資格後再送。";
        if (httpCode >= 500)
            return platform + " 伺服器錯誤（HTTP " + httpCode + "）。下一步：稍後重送。";
        return platform + " 發送失敗（HTTP " + httpCode + "）"
                + (b.isEmpty() ? "" : "：" + b.substring(0, Math.min(160, b.length())))
                + "。下一步：確認登入狀態與直播進行中後重送。";
    }

    public static String mask(String secret) {
        if (secret == null || secret.isEmpty()) return "（未設定）";
        if (secret.length() <= 6) return "••••••";
        return secret.substring(0, 3) + "••••" + secret.substring(secret.length() - 2);
    }
}
