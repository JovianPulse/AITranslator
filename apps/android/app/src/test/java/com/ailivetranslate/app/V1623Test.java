package com.ailivetranslate.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;

import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.Map;

// v1.6.23 純邏輯測試：自我測試判定、留言解析、登入決策、B站 QR 狀態機。
// 真機模型辨識/真帳號登入/真 QR 掃碼需使用者實測，此處不宣稱已驗證。
public class V1623Test {

    // ---------- 一鍵本地模型自我測試 ----------
    @Test public void selfTestSimilarityAndVerdicts() {
        assertEquals(1.0, SelfTestCore.similarity(
                "こんにちは、今日はいい天気ですね。",
                "こんにちは今日はいい天気ですね"), 0.001);
        // Moonshine 實測輸出（きょう vs 今日）應通過
        assertTrue(SelfTestCore.recognizePass(
                SelfTestCore.EXPECTED_JA, "こんにちは、きょうはいい天気ですね。"));
        // Zipformer 日文實測輸出（部分正確）應通過管線判定
        assertTrue(SelfTestCore.recognizePass(
                SelfTestCore.EXPECTED_JA, "こんに天気ですね"));
        assertFalse(SelfTestCore.recognizePass(
                SelfTestCore.EXPECTED_JA, ""));
        assertFalse(SelfTestCore.recognizePass(
                SelfTestCore.EXPECTED_JA, "まったく違う文章ですこれは"));
        assertEquals(SelfTestCore.VERDICT_NOT_READY,
                SelfTestCore.verdict(false, false,
                        SelfTestCore.TRANSLATE_NOT_RUN));
        assertEquals(SelfTestCore.VERDICT_RECOGNIZE_FAIL,
                SelfTestCore.verdict(true, false,
                        SelfTestCore.TRANSLATE_NOT_RUN));
        assertEquals(SelfTestCore.VERDICT_ALL_PASS,
                SelfTestCore.verdict(true, true, SelfTestCore.TRANSLATE_OK));
        assertEquals(SelfTestCore.VERDICT_RECOGNIZE_PASS_TRANSLATE_FAIL,
                SelfTestCore.verdict(true, true, SelfTestCore.TRANSLATE_FAIL));
        assertEquals(SelfTestCore.VERDICT_RECOGNIZE_PASS_TRANSLATE_UNSET,
                SelfTestCore.verdict(true, true,
                        SelfTestCore.TRANSLATE_UNSET));
        assertTrue(SelfTestCore.verdictText(SelfTestCore.VERDICT_ALL_PASS)
                .contains("全部通過"));
        assertTrue(SelfTestCore.verdictText(SelfTestCore.VERDICT_NOT_READY)
                .contains("下載"));
    }

    // ---------- 登入按鈕決策（空/已設定/格式錯/進行中） ----------
    @Test public void loginDecisionPaths() {
        assertEquals(ChatAuth.LOGIN_NEED_SETUP,
                ChatAuth.loginDecision("google", "", false, false));
        assertEquals(ChatAuth.LOGIN_NEED_SETUP,
                ChatAuth.loginDecision("twitch", "  ", false, false));
        assertEquals(ChatAuth.LOGIN_BAD_FORMAT,
                ChatAuth.loginDecision("twitch", "abcdefghij", true, false));
        assertEquals(ChatAuth.LOGIN_START,
                ChatAuth.loginDecision("google",
                        "123456789012-abc123.apps.googleusercontent.com",
                        true, false));
        assertEquals(ChatAuth.LOGIN_START,
                ChatAuth.loginDecision("twitch", "abcdefghijklmnopqrstuvwxyz1234", true, false));
        assertEquals(ChatAuth.LOGIN_BAD_FORMAT,
                ChatAuth.loginDecision("google", "not a client id!!",
                        true, false));
        assertEquals(ChatAuth.LOGIN_BAD_FORMAT,
                ChatAuth.loginDecision("twitch", "short", true, false));
        assertEquals(ChatAuth.LOGIN_IN_PROGRESS,
                ChatAuth.loginDecision("google",
                        "123456789012-abc123.apps.googleusercontent.com",
                        false, true));
        assertTrue(ChatAuth.friendlyLoginError("google",
                "BindException: Address already in use").contains("8765"));
        assertTrue(ChatAuth.friendlyLoginError("google",
                "SocketTimeoutException").contains("逾時"));
        assertTrue(ChatAuth.friendlyLoginError("twitch",
                "invalid_client").contains("Client"));
        assertTrue(ChatAuth.loginBadFormatText("google").contains("精靈"));
        assertTrue(ChatAuth.loginBadFormatText("twitch").contains("精靈"));
    }

    // ---------- Bilibili QR 狀態機 ----------
    @Test public void biliQrStateMachine() throws Exception {
        assertTrue(BiliQrCore.stateText(86101).contains("等待掃碼"));
        assertTrue(BiliQrCore.stateText(86090).contains("確認"));
        assertTrue(BiliQrCore.stateText(0).contains("成功"));
        assertTrue(BiliQrCore.stateText(86038).contains("過期"));
        assertTrue(BiliQrCore.isTerminal(0));
        assertTrue(BiliQrCore.isTerminal(86038));
        assertFalse(BiliQrCore.isTerminal(86101));
        long t0 = 1_000_000L;
        assertEquals(180, BiliQrCore.remainingSec(t0, t0));
        assertEquals(90, BiliQrCore.remainingSec(t0, t0 + 90_000));
        assertEquals(0, BiliQrCore.remainingSec(t0, t0 + 180_000));
        assertEquals(0, BiliQrCore.remainingSec(t0, t0 + 999_000));
        JSONObject gen = new JSONObject(
                "{\"code\":0,\"data\":{\"url\":\"https://account.bilibili.com/x?qrcode_key=K\",\"qrcode_key\":\"K\"}}");
        String[] parsed = BiliQrCore.parseGenerate(gen);
        assertEquals("K", parsed[1]);
        assertNull(BiliQrCore.parseGenerate(
                new JSONObject("{\"code\":-1}")));
        assertEquals(86090, BiliQrCore.parsePollCode(new JSONObject(
                "{\"code\":0,\"data\":{\"code\":86090}}")));
        assertEquals(-999, BiliQrCore.parsePollCode(new JSONObject("{}")));
    }

    @Test public void biliSessionCookiesAndHost() throws Exception {
        Map<String, String> cookies = BiliQrCore.parseSessionCookies(
                Arrays.asList(
                        "SESSDATA=abc%2C123; Expires=Wed, 01 Jan 2030 00:00:00 GMT; Path=/; Domain=.bilibili.com",
                        "bili_jct=csrfvalue; Path=/",
                        "DedeUserID=12345; Path=/",
                        "evil=1; Path=/",
                        "buvid3=xyz; Path=/"));
        assertEquals("abc%2C123", cookies.get("SESSDATA"));
        assertEquals("csrfvalue", cookies.get("bili_jct"));
        assertFalse(cookies.containsKey("evil"));
        assertTrue(BiliQrCore.hasSession(cookies));
        assertFalse(BiliQrCore.hasSession(new LinkedHashMap<>()));
        assertTrue(BiliQrCore.cookieHeader(cookies)
                .contains("SESSDATA=abc%2C123"));
        assertTrue(BiliQrCore.sessionAllowedHost(
                "https://api.bilibili.com/x/v2/reply/add"));
        assertTrue(BiliQrCore.sessionAllowedHost(
                "https://api.live.bilibili.com/msg/send"));
        assertFalse(BiliQrCore.sessionAllowedHost(
                "https://evil.example.com/bilibili.com"));
        assertFalse(BiliQrCore.sessionAllowedHost(
                "https://bilibili.com.evil.example.com/"));
        assertEquals("測試帳號", BiliQrCore.parseNavUname(new JSONObject(
                "{\"code\":0,\"data\":{\"isLogin\":true,\"uname\":\"測試帳號\"}}")));
        assertNull(BiliQrCore.parseNavUname(new JSONObject(
                "{\"code\":-101,\"data\":{\"isLogin\":false}}")));
    }

    // ---------- 留言解析 ----------
    @Test public void bilibiliCommentsParse() throws Exception {
        JSONObject root = new JSONObject("{"
                + "\"code\":0,\"data\":{"
                + "\"cursor\":{\"all_count\":3,\"is_end\":false,"
                + "\"pagination_reply\":{\"next_offset\":\"OFF2\"}},"
                + "\"top_replies\":[{\"rpid\":1,\"member\":{\"uname\":\"置頂者\"},"
                + "\"ctime\":1700000000,\"like\":99,\"rcount\":1,"
                + "\"content\":{\"message\":\"置頂留言\"}}],"
                + "\"replies\":["
                + "{\"rpid\":1,\"member\":{\"uname\":\"置頂者\"},"
                + "\"ctime\":1700000000,\"like\":99,\"rcount\":1,"
                + "\"content\":{\"message\":\"置頂留言\"}},"
                + "{\"rpid\":2,\"member\":{\"uname\":\"路人\"},"
                + "\"ctime\":1700000100,\"like\":5,\"rcount\":0,"
                + "\"content\":{\"message\":\"大家好\"}}]}}");
        CommentsCore.Page page = CommentsCore.parseBilibiliMain(root);
        assertEquals(2, page.comments.size()); // 置頂去重
        assertTrue(page.comments.get(0).pinned);
        assertEquals("置頂者", page.comments.get(0).author);
        assertEquals(99, page.comments.get(0).likeCount);
        assertEquals("OFF2", page.nextOffset);
        assertEquals(3, page.totalCount);
        assertTrue(CommentsCore.bilibiliErrorText(412, 0, "")
                .contains("412"));
        assertTrue(CommentsCore.bilibiliErrorText(200, -101, "")
                .contains("登入"));
        assertTrue(CommentsCore.bilibiliErrorText(200, 12002, "")
                .contains("關閉"));
    }

    @Test public void youtubeCommentsParseModern() throws Exception {
        JSONObject watch = new JSONObject("{\"contents\":{"
                + "\"twoColumnWatchNextResults\":{\"results\":{\"results\":{"
                + "\"contents\":[{\"itemSectionRenderer\":{"
                + "\"sectionIdentifier\":\"comment-item-section\","
                + "\"targetId\":\"comments-section\","
                + "\"contents\":[{\"continuationItemRenderer\":{"
                + "\"continuationEndpoint\":{\"continuationCommand\":"
                + "{\"token\":\"TOK1\"}}}}]}}]}}}}}");
        CommentsCore.Page first = CommentsCore.parseYouTubeWatch(watch);
        assertEquals("TOK1", first.nextContinuation);
        assertFalse(first.disabled);

        JSONObject resp = new JSONObject("{"
                + "\"onResponseReceivedEndpoints\":["
                + "{\"reloadContinuationItemsCommand\":{\"slot\":"
                + "\"RELOAD_CONTINUATION_SLOT_HEADER\",\"continuationItems\":["
                + "{\"commentsHeaderRenderer\":{\"countText\":{"
                + "\"runs\":[{\"text\":\"1,234\"},{\"text\":\" 則留言\"}]},"
                + "\"sortMenu\":{\"sortFilterSubMenuRenderer\":"
                + "{\"subMenuItems\":["
                + "{\"title\":\"熱門\",\"serviceEndpoint\":"
                + "{\"continuationCommand\":{\"token\":\"HOT\"}}},"
                + "{\"title\":\"最新\",\"serviceEndpoint\":"
                + "{\"continuationCommand\":{\"token\":\"NEW\"}}}]}}}}]}},"
                + "{\"reloadContinuationItemsCommand\":{\"slot\":"
                + "\"RELOAD_CONTINUATION_SLOT_BODY\",\"continuationItems\":["
                + "{\"commentThreadRenderer\":{"
                + "\"commentViewModel\":{\"commentViewModel\":"
                + "{\"commentKey\":\"KEY1\"}},"
                + "\"replies\":{\"commentRepliesRenderer\":{\"contents\":["
                + "{\"continuationItemRenderer\":{\"continuationEndpoint\":"
                + "{\"continuationCommand\":{\"token\":\"REPLIES1\"}}}}]}}}},"
                + "{\"continuationItemRenderer\":{\"continuationEndpoint\":"
                + "{\"continuationCommand\":{\"token\":\"NEXT1\"}}}}]}}],"
                + "\"frameworkUpdates\":{\"entityBatchUpdate\":{\"mutations\":["
                + "{\"entityKey\":\"KEY1\",\"payload\":"
                + "{\"commentEntityPayload\":{"
                + "\"properties\":{\"commentId\":\"c1\","
                + "\"content\":{\"content\":\"こんにちは\"},"
                + "\"publishedTime\":\"2 天前\"},"
                + "\"author\":{\"displayName\":\"@tester\","
                + "\"isCreator\":true},"
                + "\"toolbar\":{\"likeCountNotliked\":\"1.2萬\","
                + "\"replyCount\":\"3\"}}}}}]}}}");
        CommentsCore.Page page = CommentsCore.parseYouTubeNext(resp);
        assertEquals(1, page.comments.size());
        CommentsCore.Comment c = page.comments.get(0);
        assertEquals("@tester", c.author);
        assertEquals("こんにちは", c.text);
        assertTrue(c.creator);
        assertEquals(12000, c.likeCount);
        assertEquals(3, c.replyCount);
        assertEquals("REPLIES1", c.replyContinuation);
        assertEquals("NEXT1", page.nextContinuation);
        assertEquals("HOT", page.sortHotToken);
        assertEquals("NEW", page.sortNewToken);
        assertEquals(1234, page.totalCount);
        assertEquals(12000, CommentsCore.parseCount("1.2萬"));
        assertEquals(3400, CommentsCore.parseCount("3.4K"));
        assertEquals("1.2萬", CommentsCore.formatCount(12000));
    }

    @Test public void youtubeCommentsDisabled() throws Exception {
        CommentsCore.Page page = CommentsCore.parseYouTubeWatch(
                new JSONObject("{\"contents\":{}}"));
        assertTrue(page.disabled);
        assertTrue(page.disabledReason.contains("關閉"));
    }
}
