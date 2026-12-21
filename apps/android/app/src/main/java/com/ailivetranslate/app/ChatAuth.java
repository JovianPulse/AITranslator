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


    // ---------- v1.6.23 登入按鈕決策（防死按鈕） ----------
    // 每顆登入按鈕按下必須有可見結果。決策純邏輯在此，UI 依結果：
    // NEED_SETUP→開引導精靈；BAD_FORMAT→白話對話框（繼續/去修正）；
    // IN_PROGRESS→即時提示進行中（可重開授權頁）；START→開授權流程
    // 並立即顯示進行中。失敗一律白話對話框＋重試，不只寫隱藏狀態列。
    public static final int LOGIN_NEED_SETUP = 1;
    public static final int LOGIN_BAD_FORMAT = 2;
    public static final int LOGIN_IN_PROGRESS = 3;
    public static final int LOGIN_START = 4;

    public static boolean googleClientIdFormatOk(String clientId) {
        return clientId != null
                && clientId.trim().endsWith(".apps.googleusercontent.com")
                && clientId.trim().length() > 30;
    }

    public static boolean twitchClientIdFormatOk(String clientId) {
        return clientId != null
                && clientId.trim().matches("[A-Za-z0-9]{20,40}");
    }

    public static int loginDecision(String platform, String clientId,
                                    boolean secretPresent,
                                    boolean inProgress) {
        if (inProgress) return LOGIN_IN_PROGRESS;
        String id = clientId == null ? "" : clientId.trim();
        if ("google".equals(platform)) {
            if (id.isEmpty() || !secretPresent) return LOGIN_NEED_SETUP;
            if (!googleClientIdFormatOk(id)) return LOGIN_BAD_FORMAT;
            return LOGIN_START;
        }
        if ("twitch".equals(platform)) {
            if (id.isEmpty()) return LOGIN_NEED_SETUP;
            if (!twitchClientIdFormatOk(id)) return LOGIN_BAD_FORMAT;
            return LOGIN_START;
        }
        return LOGIN_NEED_SETUP;
    }

    public static String loginBadFormatText(String platform) {
        return "google".equals(platform)
                ? "Client ID 格式看起來不對：Google 桌面應用程式用戶端 ID "
                        + "通常以 .apps.googleusercontent.com 結尾。"
                        + "可能貼錯欄位或選錯用戶端類型（要選「桌面應用程式」）。"
                        + "下一步：開引導精靈核對。"
                : "Client ID 格式看起來不對：Twitch Client ID 通常是約 30 個"
                        + "英數字。請核對是否貼到 Client Secret 或其他值。"
                        + "下一步：開引導精靈核對。";
    }

    /** 登入失敗白話化（取消/逾時/連接埠占用/網路/授權錯誤）。 */
    public static String friendlyLoginError(String platform, String raw) {
        String name = "google".equals(platform) ? "Google" : "Twitch";
        String m = raw == null ? "" : raw;
        String low = m.toLowerCase(java.util.Locale.ROOT);
        if (low.contains("access_denied") || m.contains("授權被取消")
                || low.contains("cancel"))
            return name + " 授權被取消：你在瀏覽器按了取消或未完成授權。"
                    + "下一步：按「重新登入」再授權一次。";
        if (low.contains("bind") || low.contains("address already in use")
                || m.contains("EADDRINUSE"))
            return name + " 登入等待埠被占用：上一次登入可能還在等授權，"
                    + "或有其他 App 占用本機埠 " + LOOPBACK_PORT + "。"
                    + "下一步：先按「取消本次登入」再重新登入。";
        if (low.contains("timed out") || low.contains("timeout")
                || m.contains("逾時") || m.contains("過期"))
            return name + " 登入逾時：授權太久未完成。"
                    + "下一步：按「重新登入」，在瀏覽器完成授權後回到 App。";
        if (low.contains("unknownhost") || low.contains("unable to resolve")
                || low.contains("failed to connect")
                || low.contains("network"))
            return name + " 登入連不上伺服器：確認網路後按「重新登入」。";
        if (low.contains("invalid_client") || low.contains("unauthorized_client")
                || low.contains("redirect_uri"))
            return name + " 用戶端設定有誤（Client ID/Secret 或類型不對）。"
                    + "下一步：開引導精靈核對（Google 要選「桌面應用程式」、"
                    + "同意畫面加自己為測試使用者），修正後重新登入。";
        return name + " 登入失敗：" + (m.isEmpty() ? "未知錯誤" : m)
                + "。下一步：按「重新登入」重試，或開引導精靈核對設定。";
    }

    public static String mask(String secret) {
        if (secret == null || secret.isEmpty()) return "（未設定）";
        if (secret.length() <= 6) return "••••••";
        return secret.substring(0, 3) + "••••" + secret.substring(secret.length() - 2);
    }
}
