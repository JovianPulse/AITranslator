package com.ailivetranslate.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import org.json.JSONObject;
import org.junit.Test;

import java.util.List;

// v1.6.9 聊天解析單元測試。YouTube fixture 依 2026-12-20 公開直播
// （Al Jazeera English／三立新聞 24 小時直播）真連線錄製的 get_live_chat
// 結構修剪；Twitch fixture 依匿名 IRC（tags）格式錄製。沙盒直連 TCP 被擋，
// Twitch 真連線未在此驗證，以 fixture 補齊解析、真機再驗。
public class LiveChatTest {

    @Test public void youtubeIdAndTwitchChannel() {
        assertEquals("gCNeDWCI0vo",
                LiveChat.youtubeId("https://www.youtube.com/watch?v=gCNeDWCI0vo"));
        assertEquals("yeYC0mbSIOo",
                LiveChat.youtubeId("https://youtube.com/live/yeYC0mbSIOo?si=x"));
        assertEquals("abc123XYZ_-", LiveChat.youtubeId("https://youtu.be/abc123XYZ_-"));
        assertNull(LiveChat.youtubeId("https://example.com/watch?v=gCNeDWCI0vo"));
        assertEquals("riotgames", LiveChat.twitchChannel("https://www.twitch.tv/riotgames"));
        assertEquals("some_channel",
                LiveChat.twitchChannel("https://m.twitch.tv/Some_Channel?x=1"));
        assertNull(LiveChat.twitchChannel("https://www.twitch.tv/videos/123456"));
    }

    @Test public void parseYouTubeActionsRecorded() throws Exception {
        String json = "{\"continuationContents\":{\"liveChatContinuation\":{"
                + "\"continuations\":[{\"invalidationContinuationData\":{"
                + "\"timeoutMs\":10000,\"continuation\":\"CONT2\"}}],"
                + "\"actions\":["
                + "{\"addChatItemAction\":{\"item\":{\"liveChatTextMessageRenderer\":{"
                + "\"id\":\"m1\",\"timestampUsec\":\"1797732595575450\","
                + "\"authorName\":{\"simpleText\":\"@AnaMae69\"},"
                + "\"message\":{\"runs\":[{\"text\":\"Felipe\"},"
                + "{\"emoji\":{\"emojiId\":\"♾\",\"shortcuts\":[\":infinity:\"]}},"
                + "{\"text\":\"Jade\"}]}}}}},"
                + "{\"addChatItemAction\":{\"item\":{\"liveChatPlaceholderItemRenderer\":"
                + "{\"id\":\"p1\"}}}},"
                + "{\"addChatItemAction\":{\"item\":{\"liveChatTextMessageRenderer\":{"
                + "\"id\":\"m2\",\"authorName\":{\"simpleText\":\"@mod\"},"
                + "\"authorBadges\":[{\"liveChatAuthorBadgeRenderer\":"
                + "{\"tooltip\":\"Moderator\"}}],"
                + "\"message\":{\"runs\":[{\"text\":\"こんにちは\"},"
                + "{\"emoji\":{\"emojiId\":\"UCabc/custom1\","
                + "\"shortcuts\":[\":_wave:\"]}}]}}}}},"
                + "{\"addChatItemAction\":{\"item\":{\"liveChatPaidMessageRenderer\":{"
                + "\"id\":\"m3\",\"authorName\":{\"simpleText\":\"@fan\"},"
                + "\"purchaseAmountText\":{\"simpleText\":\"NT$75.00\"},"
                + "\"message\":{\"runs\":[{\"text\":\"応援しています！\"}]}}}}},"
                + "{\"addBannerToLiveChatCommand\":{\"bannerRenderer\":{"
                + "\"liveChatBannerRenderer\":{\"contents\":{"
                + "\"liveChatTextMessageRenderer\":{\"id\":\"m4\","
                + "\"authorName\":{\"simpleText\":\"@owner\"},"
                + "\"message\":{\"runs\":[{\"text\":\"置頂公告 hello\"}]}}}}}}}"
                + "]}}}";
        JSONObject resp = new JSONObject(json);
        List<LiveChat.Msg> msgs = LiveChat.parseYouTubeActions(resp);
        assertEquals(4, msgs.size());
        assertEquals("@AnaMae69", msgs.get(0).author);
        assertEquals("Felipe♾Jade", msgs.get(0).text);
        assertEquals(1797732595575L, msgs.get(0).timestampMs);
        assertFalse(msgs.get(0).priority);
        assertTrue(msgs.get(1).priority);
        assertEquals("版主", msgs.get(1).badge);
        assertEquals("こんにちは:_wave:", msgs.get(1).text);
        assertTrue(msgs.get(2).priority);
        assertEquals("Super Chat NT$75.00", msgs.get(2).badge);
        assertTrue(msgs.get(3).priority);
        assertTrue(msgs.get(3).badge.contains("置頂"));
        assertEquals("CONT2", LiveChat.nextContinuation(resp));
        assertEquals(10000L, LiveChat.nextTimeoutMs(resp));
    }

    @Test public void findYtChatInfoAndReplay() throws Exception {
        String live = "{\"contents\":{\"x\":{\"liveChatRenderer\":{"
                + "\"isReplay\":false,\"continuations\":[{\"invalidationContinuationData\":"
                + "{\"continuation\":\"ABC\",\"timeoutMs\":5000}}]}}}}";
        LiveChat.YtInfo info = LiveChat.findYtChatInfo(new JSONObject(live));
        assertTrue(info.hasRenderer);
        assertFalse(info.isReplay);
        assertEquals("ABC", info.continuation);

        String replay = "{\"contents\":{\"liveChatRenderer\":{\"isReplay\":true,"
                + "\"continuations\":[{\"reloadContinuationData\":"
                + "{\"continuation\":\"XYZ\"}}]}}}";
        LiveChat.YtInfo r = LiveChat.findYtChatInfo(new JSONObject(replay));
        assertTrue(r.isReplay);

        LiveChat.YtInfo none = LiveChat.findYtChatInfo(new JSONObject("{\"a\":1}"));
        assertFalse(none.hasRenderer);
        assertNull(none.continuation);
    }

    @Test public void parseTwitchLines() {
        String line = "@badge-info=subscriber/12;badges=moderator/1,subscriber/12;"
                + "display-name=ModUser;id=abc-123;tmi-sent-ts=1797732595575 "
                + ":moduser!moduser@moduser.tmi.twitch.tv PRIVMSG #somechannel "
                + ":こんにちは Kappa こんにちは";
        LiveChat.Msg m = LiveChat.parseTwitchLine(line);
        assertNotNull(m);
        assertEquals("abc-123", m.id);
        assertEquals("ModUser", m.author);
        assertEquals("こんにちは Kappa こんにちは", m.text);
        assertTrue(m.priority);
        assertEquals("版主", m.badge);
        assertEquals(1797732595575L, m.timestampMs);

        LiveChat.Msg sub = LiveChat.parseTwitchLine(
                "@badges=subscriber/3;display-name=Fan;id=x1 "
                        + ":fan!fan@fan.tmi.twitch.tv PRIVMSG #ch :hola gracias");
        assertNotNull(sub);
        assertTrue(sub.priority);
        assertEquals("訂閱者", sub.badge);

        LiveChat.Msg plain = LiveChat.parseTwitchLine(
                ":viewer!viewer@viewer.tmi.twitch.tv PRIVMSG #ch :hello world");
        assertNotNull(plain);
        assertFalse(plain.priority);
        assertEquals("viewer", plain.author);

        assertNull(LiveChat.parseTwitchLine(
                ":tmi.twitch.tv ROOMSTATE #ch"));
        assertNull(LiveChat.parseTwitchLine(
                ":justinfan123!justinfan123@justinfan123.tmi.twitch.tv JOIN #ch"));
        assertTrue(LiveChat.isTwitchPing("PING :tmi.twitch.tv"));
        assertFalse(LiveChat.isTwitchPing(":x PRIVMSG #ch :PING"));
    }

    @Test public void detectLangAndTarget() {
        assertEquals("ja", LiveChat.detectLang("こんにちは、元気ですか"));
        assertEquals("ko", LiveChat.detectLang("안녕하세요"));
        assertEquals("zh-TW", LiveChat.detectLang("這個直播真的很好看，我們一起看"));
        assertEquals("zh-CN", LiveChat.detectLang("这个直播真的很好看，我们一起看"));
        assertEquals("en", LiveChat.detectLang("hello everyone, great stream"));
        assertEquals("es", LiveChat.detectLang("hola, muchas gracias"));
        assertEquals("th", LiveChat.detectLang("สวัสดีครับ"));
        assertEquals("ru", LiveChat.detectLang("привет всем"));
        assertTrue(LiveChat.isTargetLang("zh-TW", "zh-TW"));
        assertTrue(LiveChat.isTargetLang("zh", "zh-TW"));
        assertFalse(LiveChat.isTargetLang("zh-CN", "zh-TW"));
        assertFalse(LiveChat.isTargetLang("ja", "zh-TW"));
        assertEquals("日文", LiveChat.langLabel("ja"));
    }

    @Test public void skippableAndRepeat() {
        assertTrue(LiveChat.isSkippable("😂😂😂"));
        assertTrue(LiveChat.isSkippable("https://example.com/abc"));
        assertTrue(LiveChat.isSkippable("12345"));
        assertTrue(LiveChat.isSkippable(":_wave: :_wave:"));
        assertTrue(LiveChat.isSkippable("@someone"));
        assertFalse(LiveChat.isSkippable("hello 😂"));
        assertFalse(LiveChat.isSkippable("好看 https://example.com"));
        assertEquals(LiveChat.normalizeRepeat("GG！ GG"),
                LiveChat.normalizeRepeat("gg gg"));
        assertEquals("草草草", LiveChat.normalizeRepeat("草 草 草！"));
    }

    // v1.6.11：分享連結格式（v 非第一參數等）與 replay/replace actions
    @Test public void youtubeIdShareFormats() {
        assertEquals("gCNeDWCI0vo", LiveChat.youtubeId(
                "https://www.youtube.com/watch?si=abc123&v=gCNeDWCI0vo"));
        assertEquals("gCNeDWCI0vo", LiveChat.youtubeId(
                "https://youtube.com/watch?feature=share&v=gCNeDWCI0vo&t=10"));
        assertEquals("yeYC0mbSIOo", LiveChat.youtubeId(
                "https://m.youtube.com/live/yeYC0mbSIOo?si=x"));
        assertEquals("abc123XYZ_-", LiveChat.youtubeId(
                "快看這個直播 https://youtu.be/abc123XYZ_-?si=zzz"));
        assertEquals("gCNeDWCI0vo", LiveChat.youtubeId(
                "https://www.youtube-nocookie.com/embed/gCNeDWCI0vo"));
        assertNull(LiveChat.youtubeId("https://www.youtube.com/@somechannel/live"));
    }

    @Test public void parseReplayAndReplaceActions() throws Exception {
        String json = "{\"continuationContents\":{\"liveChatContinuation\":{"
                + "\"actions\":["
                + "{\"replayChatItemAction\":{\"actions\":["
                + "{\"addChatItemAction\":{\"item\":{"
                + "\"liveChatTextMessageRenderer\":{\"id\":\"r1\","
                + "\"authorName\":{\"simpleText\":\"@a\"},"
                + "\"message\":{\"runs\":[{\"text\":\"replay hi\"}]}}}}}] }},"
                + "{\"replaceChatItemAction\":{\"replacementItem\":{"
                + "\"liveChatTextMessageRenderer\":{\"id\":\"r2\","
                + "\"authorName\":{\"simpleText\":\"@b\"},"
                + "\"message\":{\"runs\":[{\"text\":\"replaced\"}]}}}}}"
                + "]}}}";
        java.util.List<LiveChat.Msg> msgs =
                LiveChat.parseYouTubeActions(new JSONObject(json));
        assertEquals(2, msgs.size());
        assertEquals("replay hi", msgs.get(0).text);
        assertEquals("replaced", msgs.get(1).text);
    }

    // v1.6.12 聊天重播：fixture 依 2026-12-20 真連線 get_live_chat_replay
    // （已結束歌回存檔 tS-wyFWtbd0）錄製結構修剪：replayChatItemAction
    // 含 videoOffsetTimeMsec（字串）、liveChatReplayContinuationData 逐頁、
    // playerSeekContinuationData seek、會員贈禮公告 renderer。
    @Test public void parseReplayOffsetsAndContinuations() throws Exception {
        String json = "{\"continuationContents\":{\"liveChatContinuation\":{"
                + "\"continuations\":["
                + "{\"liveChatReplayContinuationData\":{\"continuation\":\"NEXTPAGE\"}},"
                + "{\"playerSeekContinuationData\":{\"continuation\":\"SEEKCONT\"}}],"
                + "\"actions\":["
                + "{\"replayChatItemAction\":{\"videoOffsetTimeMsec\":\"16726\","
                + "\"actions\":[{\"addChatItemAction\":{\"item\":{"
                + "\"liveChatTextMessageRenderer\":{\"id\":\"r1\","
                + "\"authorName\":{\"simpleText\":\"@a\"},"
                + "\"message\":{\"runs\":[{\"text\":\"安安\"}]}}}}}] }},"
                + "{\"replayChatItemAction\":{\"videoOffsetTimeMsec\":\"600000\","
                + "\"actions\":[{\"addChatItemAction\":{\"item\":{"
                + "\"liveChatPaidMessageRenderer\":{\"id\":\"r2\","
                + "\"authorName\":{\"simpleText\":\"@fan\"},"
                + "\"purchaseAmountText\":{\"simpleText\":\"NT$150\"},"
                + "\"message\":{\"runs\":[{\"text\":\"応援！\"}]}}}}}] }},"
                + "{\"replayChatItemAction\":{\"videoOffsetTimeMsec\":\"953446\","
                + "\"actions\":[{\"addChatItemAction\":{\"item\":{"
                + "\"liveChatSponsorshipsGiftPurchaseAnnouncementRenderer\":{"
                + "\"id\":\"g1\",\"header\":{\"liveChatSponsorshipsHeaderRenderer\":{"
                + "\"authorName\":{\"simpleText\":\"@owner\"},"
                + "\"primaryText\":{\"runs\":[{\"text\":\"贈送了 5 個會籍\"}]}}}}}}}] }},"
                + "{\"replayChatItemAction\":{\"videoOffsetTimeMsec\":\"960000\","
                + "\"actions\":[{\"addChatItemAction\":{\"item\":{"
                + "\"liveChatViewerEngagementMessageRenderer\":{\"id\":\"e1\"}}}}] }}"
                + "]}}}";
        JSONObject resp = new JSONObject(json);
        java.util.List<LiveChat.Msg> msgs = LiveChat.parseYouTubeActions(resp);
        assertEquals(3, msgs.size()); // engagement 系統訊息略過
        assertEquals(16726L, msgs.get(0).videoOffsetMs);
        assertEquals(600000L, msgs.get(1).videoOffsetMs);
        assertTrue(msgs.get(1).priority);
        assertEquals(953446L, msgs.get(2).videoOffsetMs);
        assertTrue(msgs.get(2).priority);
        assertEquals("會員贈禮", msgs.get(2).badge);
        assertEquals("贈送了 5 個會籍", msgs.get(2).text);
        // 逐頁與 seek continuation 分開取，不互相誤用
        assertEquals("NEXTPAGE", LiveChat.replayNextContinuation(resp));
        assertEquals("SEEKCONT", LiveChat.replaySeekContinuation(resp));
        assertEquals("NEXTPAGE", LiveChat.nextContinuation(resp));
    }

    @Test public void classifyThreeStates() throws Exception {
        String live = "{\"x\":{\"liveChatRenderer\":{"
                + "\"continuations\":[{\"reloadContinuationData\":"
                + "{\"continuation\":\"ABC\"}}]}}}";
        // 直播中真連線 isReplay 欄位缺席，須判直播中
        assertEquals(LiveChat.KIND_LIVE,
                LiveChat.classify(LiveChat.findYtChatInfo(new JSONObject(live))));
        String replay = "{\"x\":{\"liveChatRenderer\":{\"isReplay\":true,"
                + "\"continuations\":[{\"reloadContinuationData\":"
                + "{\"continuation\":\"XYZ\"}}]}}}";
        assertEquals(LiveChat.KIND_REPLAY,
                LiveChat.classify(LiveChat.findYtChatInfo(new JSONObject(replay))));
        // 一般影片無 liveChatRenderer
        assertEquals(LiveChat.KIND_NONE,
                LiveChat.classify(LiveChat.findYtChatInfo(new JSONObject("{\"a\":1}"))));
        // 有 renderer 但無 continuation（聊天關閉）也判無聊天室，不假裝等待
        String closed = "{\"x\":{\"liveChatRenderer\":{\"isReplay\":true}}}";
        assertEquals(LiveChat.KIND_NONE,
                LiveChat.classify(LiveChat.findYtChatInfo(new JSONObject(closed))));
        assertEquals("直播存檔・聊天重播", LiveChat.kindLabel(LiveChat.KIND_REPLAY));
        assertEquals("此影片沒有聊天室", LiveChat.kindLabel(LiveChat.KIND_NONE));
    }

    @Test public void replayOffsetAlignmentAndSeek() {
        java.util.List<LiveChat.Msg> msgs = new java.util.ArrayList<>();
        for (long off : new long[]{0, 16726, 600000, 953446, 3600000}) {
            LiveChat.Msg m = new LiveChat.Msg("id" + off, "@a", "t");
            m.videoOffsetMs = off;
            msgs.add(m);
        }
        // 播放到 10 分鐘：顯示 offset <= 600000 的 3 則
        assertEquals(3, LiveChat.countUpToOffset(msgs, 600000));
        assertEquals(1, LiveChat.countUpToOffset(msgs, 0));
        assertEquals(0, LiveChat.countUpToOffset(msgs, -1));
        assertEquals(5, LiveChat.countUpToOffset(msgs, 7200000));
        // seek 判定：正常播放 +1 秒不算跳，跳 50 分鐘算 seek
        assertFalse(LiveChat.isSeekJump(600000, 601000));
        assertFalse(LiveChat.isSeekJump(600000, 600000)); // 暫停
        assertTrue(LiveChat.isSeekJump(600000, 3600000));
        assertTrue(LiveChat.isSeekJump(3600000, 60000)); // 往回跳
        assertFalse(LiveChat.isSeekJump(-1, 60000)); // 尚未取得播放進度
        assertEquals("0:16", LiveChat.formatVideoTime(16726));
        assertEquals("10:00", LiveChat.formatVideoTime(600000));
        assertEquals("1:00:00", LiveChat.formatVideoTime(3600000));
        // 密度以影片時間軸計算
        assertEquals(2, LiveChat.densityPerMinute(msgs, 16726));
        assertEquals(1, LiveChat.densityPerMinute(msgs, 600000));
    }
}
