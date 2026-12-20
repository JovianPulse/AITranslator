package com.ailivetranslate.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import org.json.JSONObject;
import org.junit.Test;

// v1.6.11 登入發言純邏輯測試：PKCE、OAuth URL/body、送出請求組裝、錯誤分類。
// 真帳號登入與真發言需使用者自建 Client ID 後真機實測，此處不宣稱已驗證。
public class ChatAuthTest {

    @Test public void pkceChallengeKnownVector() {
        // RFC 7636 附錄 B 測試向量
        assertEquals("E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM",
                ChatAuth.codeChallenge(
                        "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"));
        String v = ChatAuth.newCodeVerifier();
        assertTrue(v.length() >= 43 && v.length() <= 128);
        assertTrue(!v.contains("=") && !v.contains("+") && !v.contains("/"));
    }

    @Test public void googleAuthUrlAndTokenBody() {
        String url = ChatAuth.googleAuthUrl("cid.apps.googleusercontent.com",
                "CHAL", "STATE");
        assertTrue(url.startsWith("https://accounts.google.com/o/oauth2/v2/auth?"));
        assertTrue(url.contains("client_id=cid.apps.googleusercontent.com"));
        assertTrue(url.contains("redirect_uri=http%3A%2F%2F127.0.0.1%3A8765"
                + "%2Foauth2callback"));
        assertTrue(url.contains("code_challenge=CHAL"));
        assertTrue(url.contains("code_challenge_method=S256"));
        assertTrue(url.contains("state=STATE"));
        assertTrue(url.contains("youtube.force-ssl"));
        String body = ChatAuth.googleTokenBody("cid", "sec", "code1", "ver1");
        assertTrue(body.contains("grant_type=authorization_code"));
        assertTrue(body.contains("code_verifier=ver1"));
        assertTrue(body.contains("client_secret=sec"));
    }

    @Test public void loopbackParse() {
        String[] p = ChatAuth.parseLoopbackRequest(
                "GET /oauth2callback?code=abc%2F123&state=xyz HTTP/1.1");
        assertEquals("abc/123", p[0]);
        assertEquals("xyz", p[1]);
        assertEquals("", p[2]);
        String[] e = ChatAuth.parseLoopbackRequest(
                "GET /oauth2callback?error=access_denied&state=xyz HTTP/1.1");
        assertEquals("access_denied", e[2]);
        assertNull(ChatAuth.parseLoopbackRequest("GET /favicon.ico HTTP/1.1"));
    }

    @Test public void twitchDeviceBodies() {
        assertTrue(ChatAuth.twitchDeviceBody("tid")
                .contains("scopes=user")
                && ChatAuth.twitchDeviceBody("tid").contains("write")
                && ChatAuth.twitchDeviceBody("tid").contains("chat"));
        String body = ChatAuth.twitchDeviceTokenBody("tid", "devcode");
        assertTrue(body.contains("device_code=devcode"));
        assertTrue(body.contains("grant_type=") && body.contains("device_code"));
    }

    @Test public void sendBodiesAndParsing() throws Exception {
        JSONObject yt = ChatAuth.youtubeInsertBody("chat123", "こんにちは");
        JSONObject snippet = yt.getJSONObject("snippet");
        assertEquals("chat123", snippet.getString("liveChatId"));
        assertEquals("textMessageEvent", snippet.getString("type"));
        assertEquals("こんにちは", snippet.getJSONObject("textMessageDetails")
                .getString("messageText"));

        JSONObject videos = new JSONObject("{\"items\":[{\"liveStreamingDetails\":"
                + "{\"activeLiveChatId\":\"LC1\"}}]}");
        assertEquals("LC1", ChatAuth.activeLiveChatId(videos));
        assertNull(ChatAuth.activeLiveChatId(new JSONObject("{\"items\":[]}")));
        assertNull(ChatAuth.activeLiveChatId(new JSONObject(
                "{\"items\":[{\"liveStreamingDetails\":{}}]}")));

        JSONObject tw = ChatAuth.twitchSendBody("111", "222", "hello");
        assertEquals("111", tw.getString("broadcaster_id"));
        assertEquals("222", tw.getString("sender_id"));
        assertEquals("hello", tw.getString("message"));
        assertEquals("999", ChatAuth.helixUserId(new JSONObject(
                "{\"data\":[{\"id\":\"999\"}]}")));
        assertNull(ChatAuth.twitchDropReason(new JSONObject(
                "{\"data\":[{\"is_sent\":true}]}")));
        assertTrue(ChatAuth.twitchDropReason(new JSONObject(
                "{\"data\":[{\"is_sent\":false,\"drop_reason\":"
                        + "{\"message\":\"slow mode\"}}]}")).contains("slow"));
    }

    @Test public void errorClassification() {
        assertTrue(ChatAuth.classifySendError("YouTube", 401, "")
                .contains("重新登入"));
        assertTrue(ChatAuth.classifySendError("YouTube", 403,
                "{\"error\":{\"errors\":[{\"reason\":\"quotaExceeded\"}]}}")
                .contains("配額"));
        assertTrue(ChatAuth.classifySendError("YouTube", 403,
                "liveChatDisabled").contains("已關閉"));
        assertTrue(ChatAuth.classifySendError("Twitch", 403, "forbidden")
                .contains("會員限定"));
        assertTrue(ChatAuth.classifySendError("Twitch", 500, "")
                .contains("伺服器錯誤"));
        assertEquals("（未設定）", ChatAuth.mask(""));
        assertTrue(!ChatAuth.mask("abcdefghij").contains("defg"));
    }
}
