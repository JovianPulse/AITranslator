package com.ailivetranslate.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.json.JSONObject;
import org.junit.Test;

import java.util.Arrays;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

// v1.6.28 B站登入套用播放器＋留言修復：mock/fixture 驗 cookie 字串
// 網域限制、失效判定、hdslb 字幕檔放行、-352 文案、留言去重。
// 真帳號掃碼/同機跳 App/登入後播放待使用者實測，不在此宣稱。
public class V1628Test {

    private Map<String, String> session() {
        Map<String, String> m = new LinkedHashMap<>();
        m.put("SESSDATA", "abc%2C123");
        m.put("bili_jct", "csrf456");
        m.put("DedeUserID", "10001");
        m.put("uname", "測試帳號");
        return m;
    }

    @Test public void webViewCookiesOnlyBilibiliDomain() {
        List<String> cookies =
                BiliQrCore.webViewCookieStrings(session());
        assertEquals(3, cookies.size());
        for (String c : cookies) {
            assertTrue(c.contains("Domain=.bilibili.com"));
            assertTrue(c.contains("Path=/"));
            assertTrue(c.contains("Secure"));
            assertFalse(c.contains("uname"));
            assertFalse(c.contains("測試帳號"));
        }
        assertTrue(cookies.get(0).startsWith("SESSDATA="));
    }

    @Test public void webViewCookiesRejectInjection() {
        Map<String, String> m = session();
        m.put("SESSDATA", "x; Domain=evil.example");
        List<String> cookies = BiliQrCore.webViewCookieStrings(m);
        for (String c : cookies)
            assertFalse(c.contains("evil.example"));
        assertEquals(2, cookies.size());
    }

    @Test public void clearCookiesExpireAllSessionNames() {
        List<String> clear = BiliQrCore.webViewCookieClearStrings();
        assertEquals(5, clear.size());
        for (String c : clear) {
            assertTrue(c.contains("Domain=.bilibili.com"));
            assertTrue(c.contains("1970"));
        }
    }

    @Test public void parseCookieHeaderFromOfficialLogin() {
        Map<String, String> m = BiliQrCore.parseCookieHeader(
                "buvid3=xyz; SESSDATA=abc%2C123; bili_jct=csrf456; "
                        + "DedeUserID=10001; theme=dark");
        assertTrue(BiliQrCore.hasSession(m));
        assertEquals("10001", m.get("DedeUserID"));
        assertFalse(m.containsKey("buvid3"));
        assertFalse(m.containsKey("theme"));
        assertFalse(BiliQrCore.hasSession(
                BiliQrCore.parseCookieHeader("buvid3=xyz")));
        assertFalse(BiliQrCore.hasSession(
                BiliQrCore.parseCookieHeader(null)));
    }

    @Test public void navStateOnlyExplicitExpiry() throws Exception {
        assertEquals(BiliQrCore.NAV_LOGGED_IN, BiliQrCore.navState(
                new JSONObject("{\"code\":0,\"data\":"
                        + "{\"isLogin\":true,\"uname\":\"甲\"}}")));
        assertEquals(BiliQrCore.NAV_EXPIRED, BiliQrCore.navState(
                new JSONObject("{\"code\":-101,\"data\":"
                        + "{\"isLogin\":false}}")));
        assertEquals(BiliQrCore.NAV_EXPIRED, BiliQrCore.navState(
                new JSONObject("{\"code\":0,\"data\":"
                        + "{\"isLogin\":false}}")));
        // 風控/未知 code 不得誤判失效（不誤清 session）
        assertEquals(BiliQrCore.NAV_UNKNOWN, BiliQrCore.navState(
                new JSONObject("{\"code\":-412,\"data\":{}}")));
        assertEquals(BiliQrCore.NAV_UNKNOWN,
                BiliQrCore.navState(null));
        assertEquals(BiliQrCore.NAV_UNKNOWN, BiliQrCore.navState(
                new JSONObject("{\"code\":0,\"data\":{}}")));
    }

    @Test public void passportQrUrlCheck() {
        assertTrue(BiliQrCore.isPassportQrUrl(
                "https://passport.bilibili.com/h5-app/passport/login"
                        + "?qrcode_key=abc"));
        assertFalse(BiliQrCore.isPassportQrUrl(
                "https://evil.example/passport"));
        assertFalse(BiliQrCore.isPassportQrUrl(
                "http://passport.bilibili.com/x"));
        assertFalse(BiliQrCore.isPassportQrUrl(""));
        assertFalse(BiliQrCore.isPassportQrUrl(null));
    }

    @Test public void statusTextThreeStates() {
        assertTrue(BiliQrCore.statusText(true, false, "甲")
                .contains("已登入（帳號 甲）"));
        String expired = BiliQrCore.statusText(false, true, "甲");
        assertTrue(expired.contains("已失效"));
        assertTrue(expired.contains("重新登入"));
        assertTrue(BiliQrCore.statusText(false, false, "")
                .contains("未登入"));
    }

    @Test public void subtitleFileHostAllowlist() {
        assertTrue(BilibiliCore.subtitleFileAllowedHost(
                "https://aisubtitle.hdslb.com/bfs/subtitle/abc.json"));
        assertTrue(BilibiliCore.subtitleFileAllowedHost(
                "https://i0.hdslb.com/bfs/subtitle/abc.json"));
        assertTrue(BilibiliCore.subtitleFileAllowedHost(
                "https://api.bilibili.com/x/player/v2"));
        assertFalse(BilibiliCore.subtitleFileAllowedHost(
                "https://evil-hdslb.com/x.json"));
        assertFalse(BilibiliCore.subtitleFileAllowedHost(
                "https://hdslb.com.evil.example/x.json"));
        assertFalse(BilibiliCore.subtitleFileAllowedHost(
                "http://aisubtitle.hdslb.com/x.json"));
        assertFalse(BilibiliCore.subtitleFileAllowedHost(null));
    }

    @Test public void bilibili352ErrorText() {
        String t = CommentsCore.bilibiliErrorText(200, -352, "x");
        assertTrue(t.contains("-352"));
        assertTrue(t.contains("重新整理"));
    }

    @Test public void commentsDedupeAcrossPages() {
        CommentsCore.Comment a = new CommentsCore.Comment();
        a.id = "1"; a.text = "一";
        CommentsCore.Comment b = new CommentsCore.Comment();
        b.id = "2"; b.text = "二";
        CommentsCore.Comment a2 = new CommentsCore.Comment();
        a2.id = "1"; a2.text = "一（重複）";
        HashSet<String> seen = new HashSet<>();
        assertEquals(2, CommentsCore.dedupe(
                Arrays.asList(a, b), seen).size());
        List<CommentsCore.Comment> page2 = CommentsCore.dedupe(
                Arrays.asList(a2), seen);
        assertEquals(0, page2.size());
    }

    @Test public void parseBuvidFromSpi() throws Exception {
        String[] b = BilibiliCore.parseBuvid(new JSONObject(
                "{\"code\":0,\"data\":{\"b_3\":\"abc-123\","
                        + "\"b_4\":\"def-456\"}}"));
        assertEquals("abc-123", b[0]);
        assertEquals("buvid3=abc-123; buvid4=def-456",
                BilibiliCore.buvidCookieHeader(b[0], b[1]));
        assertEquals("", BilibiliCore.buvidCookieHeader("", ""));
        org.junit.Assert.assertNull(BilibiliCore.parseBuvid(
                new JSONObject("{\"code\":0,\"data\":{}}")));
    }

    @Test public void emptyReasonNotBlank() {
        assertTrue(CommentsCore.emptyReason("Bilibili", 1234)
                .contains("未回傳"));
        assertTrue(CommentsCore.emptyReason("YouTube", 0)
                .contains("在官方開啟"));
    }
}
