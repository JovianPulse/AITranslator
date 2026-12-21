package com.ailivetranslate.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import org.json.JSONObject;
import org.junit.Test;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.zip.DeflaterOutputStream;

// v1.6.19 Bilibili＋Index-Translate 純邏輯測試。fixture 依 2026-12-21
// 沙盒實連結構修剪：WBI 搜尋 video 20 筆/live_room 40 筆/media_bangumi
// 0 筆、wbi/view 多 P、player/v2 need_login_subtitle=true subtitles=[]、
// pgc season、getDanmuInfo 簽名 code=0（未簽名 -352）。
public class BilibiliCoreTest {

    @Test public void parseLinks() {
        BilibiliCore.Ref r = BilibiliCore.parse(
                "https://www.bilibili.com/video/BV1JGCQzMECs?p=3&t=90");
        assertEquals(BilibiliCore.KIND_VIDEO, r.kind);
        assertEquals("BV1JGCQzMECs", r.bvid);
        assertEquals(3, r.p); assertEquals(90, r.tSec);
        assertEquals("BV1JGCQzMECs",
                BilibiliCore.parse("BV1JGCQzMECs").bvid);
        assertEquals("123", BilibiliCore.parse(
                "https://m.bilibili.com/video/av123").aid);
        assertEquals("267851", BilibiliCore.parse(
                "https://www.bilibili.com/bangumi/play/ep267851").epId);
        assertEquals("26801", BilibiliCore.parse(
                "https://www.bilibili.com/bangumi/play/ss26801").ssId);
        assertEquals("28229711", BilibiliCore.parse(
                "https://www.bilibili.com/bangumi/media/md28229711").mdId);
        BilibiliCore.Ref live = BilibiliCore.parse(
                "https://live.bilibili.com/4898018");
        assertEquals(BilibiliCore.KIND_LIVE, live.kind);
        assertEquals("4898018", live.roomId);
        assertEquals("123", BilibiliCore.parse(
                "https://live.bilibili.com/blanc/123").roomId);
        assertEquals(BilibiliCore.KIND_SHORT, BilibiliCore.parse(
                "【分享】https://b23.tv/abcXYZ 快看").kind);
        // 分享文字夾帶連結
        assertEquals("BV1JGCQzMECs", BilibiliCore.parse(
                "快看這個 https://www.bilibili.com/video/BV1JGCQzMECs 好看")
                .bvid);
        assertNull(BilibiliCore.parse("https://www.youtube.com/watch?v=x"));
        assertNull(BilibiliCore.parse(""));
    }

    @Test public void embedUrlsDanmakuOffByDefault() {
        BilibiliCore.Ref r = BilibiliCore.parse(
                "https://www.bilibili.com/video/BV1JGCQzMECs?p=2");
        String u = BilibiliCore.embedUrl(r, false, true);
        assertTrue(u.startsWith("https://player.bilibili.com/player.html?"));
        assertTrue(u.contains("bvid=BV1JGCQzMECs"));
        assertTrue(u.contains("p=2"));
        assertTrue(u.contains("danmaku=0"));
        r.cid = "44434917132";
        u = BilibiliCore.embedUrl(r, true, true);
        assertTrue(u.contains("cid=44434917132"));
        // v1.6.20 官方分享格式：isOutside/aid/bvid/cid/p 齊全
        assertTrue(u.contains("isOutside=true"));
        assertTrue(u.contains("p=2"));
        assertTrue(u.contains("danmaku=1"));
        BilibiliCore.Ref live = BilibiliCore.parse("https://live.bilibili.com/1");
        assertTrue(BilibiliCore.embedUrl(live, false, true)
                .contains("live-activity-h5-player.html?cid=1"));
        assertTrue(BilibiliCore.embedUrl(live, false, false)
                .contains("live-activity-player.html?cid=1"));
    }

    @Test public void allowedHostGuard() {
        assertTrue(BilibiliCore.allowedHost("https://www.bilibili.com/video/BV1"));
        assertTrue(BilibiliCore.allowedHost("https://live.bilibili.com/1"));
        assertFalse(BilibiliCore.allowedHost("https://evil.com/bilibili.com"));
        assertFalse(BilibiliCore.allowedHost("https://bilibili.com.evil.com/"));
    }

    @Test public void wbiSignDeterministic() {
        String img = "7cd084941338484aae1ad9425b84077c";
        String sub = "4932caff0ff746eab6f01bf08b70ac45";
        String mixin = BilibiliCore.mixinKey(img, sub);
        assertEquals(32, mixin.length());
        LinkedHashMap<String, String> p = new LinkedHashMap<>();
        p.put("search_type", "video"); p.put("keyword", "原神");
        p.put("page", "1"); p.put("order", "totalrank");
        String q = BilibiliCore.signQuery(p, mixin, 1700000000L);
        assertTrue(q.contains("keyword=%E5%8E%9F%E7%A5%9E"));
        assertTrue(q.contains("wts=1700000000"));
        assertTrue(q.matches(".*&w_rid=[0-9a-f]{32}$"));
        // 參數順序不影響簽名（排序後簽）
        LinkedHashMap<String, String> p2 = new LinkedHashMap<>();
        p2.put("page", "1"); p2.put("order", "totalrank");
        p2.put("keyword", "原神"); p2.put("search_type", "video");
        assertEquals(q, BilibiliCore.signQuery(p2, mixin, 1700000000L));
        // !'()* 須剝除
        LinkedHashMap<String, String> p3 = new LinkedHashMap<>();
        p3.put("keyword", "a!b'c(d)e*f");
        assertTrue(BilibiliCore.signQuery(p3, mixin, 1L)
                .contains("keyword=abcdef"));
    }

    @Test public void navKeysFromAnonymous() throws Exception {
        JSONObject nav = new JSONObject("{\"code\":-101,\"data\":{\"wbi_img\":{"
                + "\"img_url\":\"https://i0.hdslb.com/bfs/wbi/abc123.png\","
                + "\"sub_url\":\"https://i0.hdslb.com/bfs/wbi/def456.png\"}}}");
        String[] k = BilibiliCore.navKeys(nav);
        assertEquals("abc123", k[0]); assertEquals("def456", k[1]);
    }

    @Test public void parseSearchVideoLiveBangumi() throws Exception {
        JSONObject video = new JSONObject("{\"code\":0,\"data\":{\"numResults\":1000,"
                + "\"numPages\":50,\"result\":[{\"bvid\":\"BV1JGCQzMECs\","
                + "\"title\":\"《<em class=\\\"keyword\\\">原神</em>》角色預告\","
                + "\"author\":\"原神\",\"description\":\"簡介文字\","
                + "\"duration\":\"1:23\",\"play\":12345,\"danmaku\":67}]}}");
        BilibiliCore.BiliPage page = BilibiliCore.parseSearch(video, "video");
        assertEquals(1, page.results.size());
        assertEquals("《原神》角色預告", page.results.get(0).title);
        assertEquals("簡介文字", page.results.get(0).desc);
        assertEquals("https://www.bilibili.com/video/BV1JGCQzMECs",
                page.results.get(0).url());

        JSONObject live = new JSONObject("{\"code\":0,\"data\":{\"result\":[{"
                + "\"roomid\":4898018,\"uname\":\"主播\",\"title\":\"直播標題\","
                + "\"live_status\":1,\"online\":182995,\"cate_name\":\"原神\"}]}}");
        page = BilibiliCore.parseSearch(live, "live_room");
        assertTrue(page.results.get(0).live);
        assertEquals("https://live.bilibili.com/4898018",
                page.results.get(0).url());

        JSONObject bangumi0 = new JSONObject(
                "{\"code\":0,\"data\":{\"numResults\":0,\"result\":[]}}");
        assertEquals(0, BilibiliCore.parseSearch(bangumi0, "media_bangumi")
                .results.size());
        JSONObject bangumi = new JSONObject("{\"code\":0,\"data\":{\"result\":[{"
                + "\"season_id\":26801,\"title\":\"鬼滅之刃\",\"areas\":\"日本\"}]}}");
        assertEquals("https://www.bilibili.com/bangumi/play/ss26801",
                BilibiliCore.parseSearch(bangumi, "media_bangumi")
                        .results.get(0).url());
    }

    @Test public void parseViewSeasonSubtitleState() throws Exception {
        JSONObject view = new JSONObject("{\"code\":0,\"data\":{\"title\":\"標題\","
                + "\"bvid\":\"BV1mT411e7Am\",\"aid\":482622519,\"cid\":1027675403,"
                + "\"rights\":{\"pay\":0},\"pages\":[{\"page\":1,\"cid\":111,"
                + "\"part\":\"第一集\"},{\"page\":2,\"cid\":222,\"part\":\"第二集\"}]}}");
        BilibiliCore.ViewInfo v = BilibiliCore.parseView(view);
        assertEquals(2, v.parts.size());
        assertEquals("222", v.parts.get(1).cid);
        assertFalse(v.pay);

        JSONObject season = new JSONObject("{\"code\":0,\"result\":{\"title\":\"鬼滅之刃\","
                + "\"rights\":{\"can_watch\":1,\"is_preview\":1,\"area_limit\":328},"
                + "\"episodes\":[{\"id\":267851,\"cid\":999,\"title\":\"1\","
                + "\"long_title\":\"殘酷\",\"badge\":\"会员\"}]}}");
        v = BilibiliCore.parseSeason(season);
        assertEquals(1, v.parts.size());
        assertTrue(v.parts.get(0).badgeVip);
        assertTrue(v.pay); // 預覽/地區限制如實標示

        JSONObject sub = new JSONObject("{\"code\":0,\"data\":{"
                + "\"need_login_subtitle\":true,\"subtitle\":{\"subtitles\":[]}}}");
        assertEquals("need_login", BilibiliCore.subtitleState(sub));
    }

    @Test public void danmuPacketAndJson() throws Exception {
        String json = "{\"cmd\":\"DANMU_MSG:4:0:2:2:2:0\",\"info\":[[0,1,25],"
                + "\"前方高能\",\"[123,\"用***戶\",0],[[5,\"牌子\"]],0,0,0,2]}";
        // 上面 fixture 刻意修正為合法 JSON 再測
        json = "{\"cmd\":\"DANMU_MSG\",\"info\":[[0,1,25],\"前方高能\","
                + "[123,\"用***戶\",0],[[5,\"牌子\",\"主播\"]],0,0,0,2]}";
        BilibiliCore.DanmuMsg m = BilibiliCore.parseDanmuJson(json);
        assertNotNull(m);
        assertEquals("前方高能", m.text);
        assertTrue(m.priority); // 大航海等級 2
        assertNull(BilibiliCore.parseDanmuJson("{\"cmd\":\"SEND_GIFT\"}"));

        // op5 明文包＋op8 認證包
        ByteArrayOutputStream all = new ByteArrayOutputStream();
        all.write(BilibiliCore.danmuPacket(8,
                "{\"code\":0}".getBytes(StandardCharsets.UTF_8)));
        all.write(BilibiliCore.danmuPacket(5,
                json.getBytes(StandardCharsets.UTF_8)));
        boolean[] auth = {false};
        List<BilibiliCore.DanmuMsg> msgs =
                BilibiliCore.parseDanmuPayload(all.toByteArray(), auth);
        assertTrue(auth[0]);
        assertEquals(1, msgs.size());

        // zlib 壓縮 op5（protover=2）：內層再包一個 op5
        ByteArrayOutputStream comp = new ByteArrayOutputStream();
        try (DeflaterOutputStream dz = new DeflaterOutputStream(comp)) {
            dz.write(BilibiliCore.danmuPacket(5,
                    json.getBytes(StandardCharsets.UTF_8)));
        }
        byte[] inner = comp.toByteArray();
        ByteArrayOutputStream pkt = new ByteArrayOutputStream();
        int len = 16 + inner.length;
        pkt.write((len >>> 24) & 0xff); pkt.write((len >>> 16) & 0xff);
        pkt.write((len >>> 8) & 0xff); pkt.write(len & 0xff);
        pkt.write(0); pkt.write(16); pkt.write(0); pkt.write(2); // ver=2
        pkt.write(0); pkt.write(0); pkt.write(0); pkt.write(5);  // op=5
        pkt.write(0); pkt.write(0); pkt.write(0); pkt.write(1);
        pkt.write(inner);
        msgs = BilibiliCore.parseDanmuPayload(pkt.toByteArray(), null);
        assertEquals(1, msgs.size());
        assertEquals("前方高能", msgs.get(0).text);
    }

    @Test public void danmuInfoParse() throws Exception {
        JSONObject ok = new JSONObject("{\"code\":0,\"data\":{\"token\":\"tok\","
                + "\"host_list\":[{\"host\":\"broadcastlv.chat.bilibili.com\","
                + "\"wss_port\":443}]}}");
        String[] info = BilibiliCore.danmuInfo(ok);
        assertEquals("tok", info[0]);
        assertEquals("443", info[2]);
        assertNull(BilibiliCore.danmuInfo(
                new JSONObject("{\"code\":-352,\"data\":null}")));
    }

    @Test public void indexTemplateAndPrompts() {
        assertTrue(BilibiliCore.isIndexEndpoint(
                "https://index-translate.bilibili.com/v1/"));
        assertFalse(BilibiliCore.isIndexEndpoint("https://api.openai.com/v1"));
        String p = BilibiliCore.indexPrompt("subtitle", "zh-TW", "繁體中文",
                "原神=Genshin", null);
        assertTrue(p.contains("繁體中文（台灣用語"));
        assertTrue(p.contains("原神=Genshin"));
        assertTrue(BilibiliCore.indexPrompt("draft", "ja", "日本語", null,
                "fan").contains("粉絲應援"));
        assertTrue(BilibiliCore.indexPrompt("chat", "zh-TW", "繁體中文",
                null, null).contains("彈幕"));
    }

    // v1.6.22：全中文 prompt（不混 English/日本語）、瀏覽器身分、412 白話不重試
    @Test public void indexPromptChineseOnlyAndWaf() {
        String en = BilibiliCore.indexPrompt("plain", "en", "English",
                null, null);
        assertTrue(en.contains("翻成英文"));
        assertFalse(en.contains("English"));
        String ja = BilibiliCore.indexPrompt("draft", "ja", "日本語",
                null, "polite");
        assertTrue(ja.contains("翻成日文"));
        assertFalse(ja.contains("日本語"));
        assertTrue(BilibiliCore.targetInstruction("zh-TW", "繁體中文")
                .contains("粵語書面語"));
        assertTrue(BilibiliCore.INDEX_UA.startsWith("Mozilla/5.0"));
        assertTrue(BilibiliCore.INDEX_REFERER.contains("bilibili.com"));
        String e412 = BilibiliCore.friendlyHttpError(412,
                "<!DOCTYPE html><html>blocked</html>", true);
        assertTrue(e412.contains("412"));
        assertTrue(e412.contains("退回"));
        assertFalse(e412.contains("<html>"));
        assertFalse(BilibiliCore.shouldRetryHttp(412));
        assertFalse(BilibiliCore.shouldRetryHttp(401));
        assertTrue(BilibiliCore.shouldRetryHttp(429));
        assertTrue(BilibiliCore.shouldRetryHttp(503));
        assertEquals(412, BilibiliCore.httpCodeOf(e412));
        assertEquals(-1, BilibiliCore.httpCodeOf("連線逾時"));
    }

    @Test public void numberedBatchAlignment() {
        List<String> lines = Arrays.asList("こんばんは", "草", "ナイス");
        assertEquals("1. こんばんは\n2. 草\n3. ナイス",
                BilibiliCore.numberedInput(lines));
        assertEquals(Arrays.asList("晚安", "笑死", "漂亮"),
                BilibiliCore.parseNumbered("1. 晚安\n2. 笑死\n3. 漂亮", 3));
        assertNull(BilibiliCore.parseNumbered("1. 晚安\n3. 漂亮", 3));
        assertNull(BilibiliCore.parseNumbered("晚安\n笑死\n漂亮", 3));
        assertNull(BilibiliCore.parseNumbered("1. 晚安\n2. 笑死", 3));
        assertEquals("譯文", BilibiliCore.stripThink(
                "<think>思考</think>譯文"));
    }

    @Test public void officialEmbedFormatAndVerdict() throws Exception {
        BilibiliCore.Ref r = BilibiliCore.parse(
                "https://www.bilibili.com/video/BV19AngzXEaF/");
        r.aid = "12345"; r.cid = "67890"; r.p = 1;
        String u = BilibiliCore.embedUrl(r, false, true);
        assertTrue(u.contains("isOutside=true"));
        assertTrue(u.contains("aid=12345"));
        assertTrue(u.contains("bvid=BV19AngzXEaF"));
        assertTrue(u.contains("cid=67890"));
        assertTrue(u.contains("p=1"));
        // 番劇帶 episodeId/seasonId
        BilibiliCore.Ref ep = BilibiliCore.parse(
                "https://www.bilibili.com/bangumi/play/ep267851");
        ep.ssId = "26801"; ep.cid = "999";
        String eu = BilibiliCore.embedUrl(ep, false, true);
        assertTrue(eu.contains("episodeId=267851"));
        assertTrue(eu.contains("seasonId=26801"));
        // 禁止轉載 → 官方頁面；官方頁 URL 多 P
        JSONObject view = new JSONObject("{\"code\":0,\"data\":{"
                + "\"bvid\":\"BV19AngzXEaF\",\"aid\":12345,\"cid\":67890,"
                + "\"state\":0,\"title\":\"t\","
                + "\"rights\":{\"no_reprint\":1},"
                + "\"pages\":[{\"cid\":67890,\"page\":1,\"part\":\"P1\"}]}}");
        BilibiliCore.ViewInfo info = BilibiliCore.parseView(view);
        assertTrue(info.noReprint);
        BilibiliCore.Verdict v = BilibiliCore.verdict(0, "", info);
        assertEquals(BilibiliCore.VERDICT_OFFICIAL_PAGE, v.kind);
        assertTrue(v.message.contains("禁止轉載"));
        assertTrue(v.message.contains("在 Bilibili 開啟"));
        r.p = 2;
        assertEquals("https://www.bilibili.com/video/BV19AngzXEaF?p=2",
                BilibiliCore.officialPageUrl(r));
        // 允許轉載 → 嵌入
        JSONObject ok = new JSONObject("{\"code\":0,\"data\":{"
                + "\"bvid\":\"BV1\",\"aid\":1,\"cid\":2,\"state\":0,"
                + "\"rights\":{\"no_reprint\":0},"
                + "\"pages\":[{\"cid\":2,\"page\":1,\"part\":\"P1\"}]}}");
        assertEquals(BilibiliCore.VERDICT_EMBED,
                BilibiliCore.verdict(0, "",
                        BilibiliCore.parseView(ok)).kind);
        // 刪除/地區/登入 → 不可播明示
        assertEquals(BilibiliCore.VERDICT_BLOCKED,
                BilibiliCore.verdict(-404, "啥都木有", null).kind);
        assertEquals(BilibiliCore.VERDICT_BLOCKED,
                BilibiliCore.verdict(-10403, "", null).kind);
        assertEquals(BilibiliCore.VERDICT_BLOCKED,
                BilibiliCore.verdict(-101, "", null).kind);
        assertTrue(BilibiliCore.verdict(-10403, "", null)
                .message.contains("地區"));
        // 無 cid → 不可播；查不到 → unknown 照常嘗試
        JSONObject noCid = new JSONObject("{\"code\":0,\"data\":{"
                + "\"bvid\":\"BV1\",\"aid\":1,\"cid\":0,\"state\":0,"
                + "\"rights\":{\"no_reprint\":0},\"pages\":[]}}");
        assertEquals(BilibiliCore.VERDICT_BLOCKED,
                BilibiliCore.verdict(0, "",
                        BilibiliCore.parseView(noCid)).kind);
        assertEquals(BilibiliCore.VERDICT_UNKNOWN,
                BilibiliCore.verdict(0, "", null).kind);
        // 字幕 prompt 不補句尾句點
        assertTrue(BilibiliCore.indexPrompt("subtitle", "zh-TW", "繁體中文",
                null, null).contains("不要加句尾句點"));
    }
}
