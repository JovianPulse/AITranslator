package com.ailivetranslate.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import org.json.JSONObject;
import org.junit.Test;

import java.util.ArrayList;
import java.util.List;

// v1.6.13 免金鑰搜尋解析測試。YouTube fixture 依 2026-12-20 真連線
// 搜尋結果頁（新聞 直播 sp=EgJAAQ== 20/20 直播、lofi music）與
// Innertube search 下一頁（20 則）錄製結構修剪；Twitch fixture 依
// GraphQL searchFor / Helix search/channels 格式，沙盒 GQL 被
// integrity check 擋下（真連線回 IntegrityCheckFailed），以 fixture
// 補解析、真機再驗。
public class SearchCoreTest {

@Test public void parseYouTubeSearchPage() throws Exception {
String json = "{\"contents\":{\"sectionListRenderer\":{\"contents\":["
+ "{\"itemSectionRenderer\":{\"contents\":["
+ "{\"videoRenderer\":{\"videoId\":\"arsugW4DEBw\","
+ "\"title\":{\"runs\":[{\"text\":\"🔴12/20TVBS NEWS晚間整點新聞\"}]},"
+ "\"ownerText\":{\"runs\":[{\"text\":\"TVBS NEWS\"}]},"
+ "\"viewCountText\":{\"simpleText\":\"9,169 人正在收看\"},"
+ "\"badges\":[{\"metadataBadgeRenderer\":{\"label\":\"直播\"}}],"
+ "\"thumbnailOverlays\":[{\"thumbnailOverlayTimeStatusRenderer\":"
+ "{\"style\":\"LIVE\"}}]}},"
+ "{\"videoRenderer\":{\"videoId\":\"inmtIsvuLQ0\","
+ "\"title\":{\"runs\":[{\"text\":\"cozy winter music\"}]},"
+ "\"ownerText\":{\"runs\":[{\"text\":\"Lofi Girl\"}]},"
+ "\"viewCountText\":{\"simpleText\":\"觀看次數：466,899次\"},"
+ "\"publishedTimeText\":{\"simpleText\":\"5 天前\"},"
+ "\"lengthText\":{\"simpleText\":\"1:05:48\"}}},"
+ "{\"videoRenderer\":{\"videoId\":\"arsugW4DEBw\","
+ "\"title\":{\"runs\":[{\"text\":\"重複應去重\"}]}}},"
+ "{\"continuationItemRenderer\":{\"continuationEndpoint\":"
+ "{\"continuationCommand\":{\"token\":\"NEXTTOKEN\"}}}}"
+ "]}}]}}}";
SearchCore.Page page = SearchCore.parseYouTube(new JSONObject(json));
assertEquals(2, page.results.size());
assertEquals("NEXTTOKEN", page.continuation);
SearchCore.Result live = page.results.get(0);
assertTrue(live.live);
assertEquals("TVBS NEWS", live.channel);
assertEquals(9169L, live.viewers);
assertEquals("https://www.youtube.com/watch?v=arsugW4DEBw", live.url());
SearchCore.Result vod = page.results.get(1);
assertFalse(vod.live);
assertEquals(466899L, vod.viewers);
assertEquals(5L * 1440, vod.ageMinutes);
}

@Test public void youtubeSpAndSort() {
assertEquals("EgJAAQ==", SearchCore.youtubeSp(true, 0));
assertEquals("EgJAAQ==", SearchCore.youtubeSp(true, 1));
assertEquals("CAM=", SearchCore.youtubeSp(false, 1));
assertNull(SearchCore.youtubeSp(false, 0));
assertNull(SearchCore.youtubeSp(false, 2));

List<SearchCore.Result> list = new ArrayList<>();
list.add(result("a", false, 100, 60));
list.add(result("b", true, 50, -1));
list.add(result("c", false, 9999, 10));
SearchCore.sortResults(list, 1);
assertEquals("c", list.get(0).id);
SearchCore.sortResults(list, 2);
assertEquals("b", list.get(0).id); // 直播優先
assertEquals("c", list.get(1).id); // 其次最新
}

private SearchCore.Result result(String id, boolean live, long viewers, long age) {
SearchCore.Result r = new SearchCore.Result();
r.platform = "youtube"; r.id = id; r.live = live;
r.viewers = viewers; r.ageMinutes = age;
return r;
}

@Test public void parseCountAndAge() {
assertEquals(6910L, SearchCore.parseCount("6,910 人正在收看"));
assertEquals(12000L, SearchCore.parseCount("1.2萬 人正在收看"));
assertEquals(3400000L, SearchCore.parseCount("3.4M views"));
assertEquals(-1L, SearchCore.parseCount(""));
assertEquals(240L, SearchCore.parseAgeMinutes("4 小時前"));
assertEquals(3L * 43200, SearchCore.parseAgeMinutes("3 個月前"));
assertEquals(-1L, SearchCore.parseAgeMinutes(""));
}

@Test public void parseTwitchGqlAndBlocked() throws Exception {
String blocked = "{\"errors\":[{\"message\":\"failed integrity check\","
+ "\"extensions\":{\"code\":\"IntegrityCheckFailed\"}}],"
+ "\"data\":{\"searchFor\":null}}";
assertTrue(SearchCore.twitchGqlBlocked(new JSONObject(blocked)));

String json = "{\"data\":{\"searchFor\":{\"channels\":{\"items\":["
+ "{\"login\":\"somechannel\",\"displayName\":\"SomeChannel\","
+ "\"stream\":{\"id\":\"1\",\"viewersCount\":1234,"
+ "\"title\":\"Ranked grind\",\"game\":{\"displayName\":\"VALORANT\"}}},"
+ "{\"login\":\"offlinech\",\"displayName\":\"OfflineCh\",\"stream\":null}"
+ "]}}}}";
SearchCore.Page liveOnly = SearchCore.parseTwitchGql(new JSONObject(json), true);
assertEquals(1, liveOnly.results.size());
assertTrue(liveOnly.results.get(0).live);
assertEquals(1234L, liveOnly.results.get(0).viewers);
assertEquals("https://www.twitch.tv/somechannel",
liveOnly.results.get(0).url());
SearchCore.Page all = SearchCore.parseTwitchGql(new JSONObject(json), false);
assertEquals(2, all.results.size());
assertFalse(SearchCore.twitchGqlBlocked(new JSONObject(json)));
}

@Test public void parseTwitchHelixAndDataApi() throws Exception {
String helix = "{\"data\":[{\"broadcaster_login\":\"chan1\","
+ "\"display_name\":\"Chan1\",\"title\":\"Live now\","
+ "\"game_name\":\"VALORANT\",\"is_live\":true}],"
+ "\"pagination\":{\"cursor\":\"CURSOR1\"}}";
SearchCore.Page page = SearchCore.parseTwitchHelix(new JSONObject(helix), true);
assertEquals(1, page.results.size());
assertEquals("CURSOR1", page.continuation);
assertTrue(page.results.get(0).live);

String api = "{\"nextPageToken\":\"TOKEN2\",\"items\":["
+ "{\"id\":{\"videoId\":\"abc123\"},\"snippet\":{"
+ "\"title\":\"Live title\",\"channelTitle\":\"News\","
+ "\"liveBroadcastContent\":\"live\"}}]}";
SearchCore.Page yt = SearchCore.parseYouTubeDataApi(new JSONObject(api));
assertEquals(1, yt.results.size());
assertEquals("TOKEN2", yt.continuation);
assertTrue(yt.results.get(0).live);
}

@Test public void mergeHistoryDedup() {
List<String> history = new ArrayList<>();
history.add("新聞");
history.add("lofi");
List<String> merged = SearchCore.mergeHistory(history, "lofi");
assertEquals(2, merged.size());
assertEquals("lofi", merged.get(0));
assertEquals("新聞", merged.get(1));
List<String> merged2 = SearchCore.mergeHistory(merged, " 歌回 ");
assertEquals("歌回", merged2.get(0));
assertEquals(3, merged2.size());
}
}
// v1.6.15 Twitch 公開目錄備援 fixture（2026-12-20 沙盒真連線結構）
class SearchCoreTwitchDirectoryTest {
@org.junit.Test public void parseDirectoryAndUser() throws Exception {
String dir = "{\"data\":{\"streams\":{\"edges\":["
+ "{\"node\":{\"title\":\"新聞直播中\",\"viewersCount\":500,"
+ "\"broadcaster\":{\"login\":\"newschan\",\"displayName\":\"新聞台\"},"
+ "\"game\":{\"displayName\":\"Just Chatting\"}}},"
+ "{\"node\":{\"title\":\"Ranked\",\"viewersCount\":900,"
+ "\"broadcaster\":{\"login\":\"prochan\",\"displayName\":\"Pro\"},"
+ "\"game\":{\"displayName\":\"VALORANT\"}}}]}}}";
org.junit.Assert.assertEquals(1,
SearchCore.parseTwitchDirectory(new JSONObject(dir), "新聞").results.size());
org.junit.Assert.assertEquals(2,
SearchCore.parseTwitchDirectory(new JSONObject(dir), null).results.size());
String game = "{\"data\":{\"game\":{\"streams\":{\"edges\":["
+ "{\"node\":{\"title\":\"match\",\"viewersCount\":10,"
+ "\"broadcaster\":{\"login\":\"g1\",\"displayName\":\"G1\"},"
+ "\"game\":{\"displayName\":\"VALORANT\"}}}]}}}}";
org.junit.Assert.assertEquals("g1",
SearchCore.parseTwitchDirectory(new JSONObject(game), null).results.get(0).id);
String user = "{\"data\":{\"user\":{\"login\":\"xqc\",\"displayName\":\"xQc\","
+ "\"stream\":null}}}";
org.junit.Assert.assertEquals(0,
SearchCore.parseTwitchUser(new JSONObject(user), true).results.size());
org.junit.Assert.assertEquals(1,
SearchCore.parseTwitchUser(new JSONObject(user), false).results.size());
}
}
