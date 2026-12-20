package com.ailivetranslate.app;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;

// v1.6.13 App 免金鑰搜尋（自寫最小 Innertube search 解析）。
// 不引入 NewPipeExtractor 或任何 GPL 程式碼；只解析公開搜尋結果頁
// ytInitialData 的 videoRenderer 與 Innertube search continuation。
// Twitch 免金鑰：searchFor 已被 integrity check 擋下（真機+沙盒實測），
// 改公開目錄 GraphQL（精確頻道/分類/熱門與各語言目錄首頁過濾，
// 非全站搜尋、呼叫端明講）；完整搜尋走官方 Helix（自建 Client ID 登入）。
// 純邏輯（org.json 以外無 Android 相依），可用 JVM 單元測試 fixture 驗證。
public final class SearchCore {
    private SearchCore() {}

    public static final class Result {
        public String platform = "";   // youtube / twitch
        public String id = "";         // YouTube videoId / Twitch login
        public String title = "";
        public String channel = "";
        public String meta = "";       // 收看人數/觀看次數/時間/長度等顯示文字
        public String desc = "";       // v1.6.19 簡介（Bilibili 搜尋翻譯用）
        public String directUrl = "";  // v1.6.19 直接播放連結（Bilibili）
        public boolean live = false;
        public long viewers = -1;      // 解析出的收看/觀看數（排序用，-1 未知）
        public long ageMinutes = -1;   // 發布距今約略分鐘（排序用，-1 未知/直播）
        public String url() {
            if (!directUrl.isEmpty()) return directUrl;
            return "twitch".equals(platform)
                    ? "https://www.twitch.tv/" + id
                    : "https://www.youtube.com/watch?v=" + id;
        }
    }

    public static final class Page {
        public final List<Result> results = new ArrayList<>();
        public String continuation = null; // 下一頁 token（YouTube）/ cursor（Twitch Helix）
    }

    // YouTube 搜尋篩選/排序參數（sp）：2026-12-20 真連線驗證
    // EgJAAQ== 只看直播（兩組查詢皆 20/20 直播徽章）、CAM= 觀看次數排序。
    public static String youtubeSp(boolean liveOnly, int sortIdx) {
        if (liveOnly) return "EgJAAQ==";
        if (sortIdx == 1) return "CAM="; // 觀看次數（非直播時伺服器排序）
        return null;
    }

    // ---------- YouTube 解析 ----------
    // 從搜尋結果頁 ytInitialData 或 Innertube search 回應遞迴收集
    // videoRenderer 與 continuationItemRenderer token。
    public static Page parseYouTube(JSONObject root) {
        Page page = new Page();
        LinkedHashSet<String> seen = new LinkedHashSet<>();
        collectYouTube(root, page, seen);
        return page;
    }

    private static void collectYouTube(Object o, Page page,
                                       LinkedHashSet<String> seen) {
        if (o instanceof JSONObject) {
            JSONObject j = (JSONObject) o;
            JSONObject vr = j.optJSONObject("videoRenderer");
            if (vr != null) {
                Result r = parseVideoRenderer(vr);
                if (r != null && seen.add(r.id)) page.results.add(r);
            }
            JSONObject cir = j.optJSONObject("continuationItemRenderer");
            if (cir != null && page.continuation == null) {
                JSONObject ep = cir.optJSONObject("continuationEndpoint");
                JSONObject cmd = ep == null ? null
                        : ep.optJSONObject("continuationCommand");
                String token = cmd == null ? "" : cmd.optString("token", "");
                if (!token.isEmpty()) page.continuation = token;
            }
            JSONArray names = j.names();
            if (names != null) {
                for (int i = 0; i < names.length(); i++)
                    collectYouTube(j.opt(names.optString(i)), page, seen);
            }
        } else if (o instanceof JSONArray) {
            JSONArray a = (JSONArray) o;
            for (int i = 0; i < a.length(); i++)
                collectYouTube(a.opt(i), page, seen);
        }
    }

    private static Result parseVideoRenderer(JSONObject vr) {
        String id = vr.optString("videoId", "");
        if (id.isEmpty()) return null;
        Result r = new Result();
        r.platform = "youtube";
        r.id = id;
        r.title = runsText(vr.optJSONObject("title"));
        r.channel = runsText(vr.optJSONObject("ownerText"));
        if (r.channel.isEmpty()) r.channel = runsText(vr.optJSONObject("shortBylineText"));
        String views = textOf(vr.optJSONObject("viewCountText"));
        String published = textOf(vr.optJSONObject("publishedTimeText"));
        String length = textOf(vr.optJSONObject("lengthText"));
        String badges = String.valueOf(vr.optJSONArray("badges"))
                + String.valueOf(vr.optJSONArray("thumbnailOverlays"));
        r.live = badges.contains("LIVE") || badges.contains("直播")
                || views.contains("正在收看") || views.contains("watching");
        r.viewers = parseCount(views);
        r.ageMinutes = r.live ? -1 : parseAgeMinutes(published);
        StringBuilder meta = new StringBuilder();
        if (r.live) meta.append("🔴直播中");
        if (!views.isEmpty()) appendMeta(meta, views);
        if (!published.isEmpty()) appendMeta(meta, published);
        if (!length.isEmpty() && !r.live) appendMeta(meta, length);
        r.meta = meta.toString();
        if (r.title.isEmpty()) r.title = "（無標題）";
        return r;
    }

    private static void appendMeta(StringBuilder sb, String part) {
        if (sb.length() > 0) sb.append("・");
        sb.append(part);
    }

    private static String textOf(JSONObject o) {
        if (o == null) return "";
        String simple = o.optString("simpleText", "");
        return !simple.isEmpty() ? simple : runsText(o);
    }

    private static String runsText(JSONObject o) {
        if (o == null) return "";
        JSONArray runs = o.optJSONArray("runs");
        if (runs == null) return o.optString("simpleText", "");
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < runs.length(); i++) {
            JSONObject run = runs.optJSONObject(i);
            if (run != null) sb.append(run.optString("text", ""));
        }
        return sb.toString().trim();
    }

    // "6,910 人正在收看" / "觀看次數：466,899次" / "1.2萬" / "3.4M" -> 數字
    public static long parseCount(String text) {
        if (text == null) return -1;
        String t = text.replace(",", "").replace("，", "");
        java.util.regex.Matcher m = java.util.regex.Pattern
                .compile("([0-9]+(?:\\.[0-9]+)?)\\s*([萬万億亿KMBkmb]?)")
                .matcher(t);
        if (!m.find()) return -1;
        try {
            double v = Double.parseDouble(m.group(1));
            String unit = m.group(2);
            if ("萬".equals(unit) || "万".equals(unit)) v *= 10000;
            else if ("億".equals(unit) || "亿".equals(unit)) v *= 100000000;
            else if ("K".equalsIgnoreCase(unit)) v *= 1000;
            else if ("M".equalsIgnoreCase(unit)) v *= 1000000;
            else if ("B".equalsIgnoreCase(unit)) v *= 1000000000L;
            return (long) v;
        } catch (Exception e) {
            return -1;
        }
    }

    // "4 小時前" / "5 天前" / "3 個月前" / "2 年前" -> 約略分鐘
    public static long parseAgeMinutes(String text) {
        if (text == null || text.isEmpty()) return -1;
        java.util.regex.Matcher m = java.util.regex.Pattern
                .compile("([0-9]+)\\s*(分鐘|分|小時|天|週|星期|個月|月|年|"
                        + "minute|hour|day|week|month|year)")
                .matcher(text.toLowerCase(Locale.ROOT));
        if (!m.find()) return -1;
        long n;
        try { n = Long.parseLong(m.group(1)); } catch (Exception e) { return -1; }
        String unit = m.group(2);
        if (unit.startsWith("分") || unit.startsWith("minute")) return n;
        if (unit.startsWith("小時") || unit.startsWith("hour")) return n * 60;
        if (unit.startsWith("天") || unit.startsWith("day")) return n * 1440;
        if (unit.startsWith("週") || unit.startsWith("星期") || unit.startsWith("week"))
            return n * 10080;
        if (unit.contains("月") || unit.startsWith("month")) return n * 43200;
        return n * 525600; // 年
    }

    // 排序：0 相關性（伺服器順序）1 收看/觀看人數多→少 2 最新（直播優先）
    public static void sortResults(List<Result> results, int sortIdx) {
        if (results == null || sortIdx == 0) return;
        if (sortIdx == 1) {
            Collections.sort(results, new Comparator<Result>() {
                @Override public int compare(Result a, Result b) {
                    return Long.compare(b.viewers, a.viewers);
                }
            });
        } else if (sortIdx == 2) {
            Collections.sort(results, new Comparator<Result>() {
                @Override public int compare(Result a, Result b) {
                    if (a.live != b.live) return a.live ? -1 : 1;
                    long av = a.ageMinutes < 0 ? Long.MAX_VALUE : a.ageMinutes;
                    long bv = b.ageMinutes < 0 ? Long.MAX_VALUE : b.ageMinutes;
                    return Long.compare(av, bv);
                }
            });
        }
    }

    // ---------- Twitch 解析 ----------
    // 免金鑰 GraphQL searchFor 回應；integrity check 被擋時回傳 null
    // 並由呼叫端以 twitchGqlBlocked 判定明講，不假裝無結果。
    public static boolean twitchGqlBlocked(JSONObject resp) {
        if (resp == null) return true;
        JSONArray errors = resp.optJSONArray("errors");
        if (errors == null) return false;
        for (int i = 0; i < errors.length(); i++) {
            JSONObject e = errors.optJSONObject(i);
            String msg = e == null ? "" : e.optString("message", "");
            JSONObject ext = e == null ? null : e.optJSONObject("extensions");
            String code = ext == null ? "" : ext.optString("code", "");
            if (msg.contains("integrity") || code.contains("Integrity")) return true;
        }
        return false;
    }

    public static Page parseTwitchGql(JSONObject resp, boolean liveOnly) {
        Page page = new Page();
        JSONObject data = resp == null ? null : resp.optJSONObject("data");
        JSONObject searchFor = data == null ? null : data.optJSONObject("searchFor");
        JSONObject channels = searchFor == null ? null
                : searchFor.optJSONObject("channels");
        JSONArray items = channels == null ? null : channels.optJSONArray("items");
        if (items == null) return page;
        for (int i = 0; i < items.length(); i++) {
            JSONObject item = items.optJSONObject(i);
            if (item == null) continue;
            String login = item.optString("login", "");
            if (login.isEmpty()) continue;
            JSONObject stream = item.optJSONObject("stream");
            boolean live = stream != null;
            if (liveOnly && !live) continue;
            Result r = new Result();
            r.platform = "twitch";
            r.id = login;
            r.channel = item.optString("displayName", login);
            r.live = live;
            if (live) {
                r.title = stream.optString("title", "");
                r.viewers = stream.optLong("viewersCount", -1);
                JSONObject game = stream.optJSONObject("game");
                String gameName = game == null ? "" : game.optString("displayName", "");
                StringBuilder meta = new StringBuilder("🔴直播中");
                if (r.viewers >= 0) appendMeta(meta, r.viewers + " 人正在收看");
                if (!gameName.isEmpty()) appendMeta(meta, gameName);
                r.meta = meta.toString();
            } else {
                r.title = r.channel;
                r.meta = "未開播";
            }
            if (r.title.isEmpty()) r.title = r.channel;
            page.results.add(r);
        }
        return page;
    }


    // v1.6.15 Twitch 公開目錄解析（免金鑰備援）：streams/game streams
    // edges{node{title viewersCount broadcaster{login displayName}
    // game{displayName}}}。filterKw 非空時只留標題/頻道/login/分類
    // 含關鍵字者（目錄首頁過濾，非全站搜尋）。
    public static Page parseTwitchDirectory(JSONObject resp, String filterKw) {
        Page page = new Page();
        JSONObject data = resp == null ? null : resp.optJSONObject("data");
        JSONObject holder = data == null ? null : data.optJSONObject("streams");
        if (holder == null && data != null) {
            JSONObject game = data.optJSONObject("game");
            holder = game == null ? null : game.optJSONObject("streams");
        }
        JSONArray edges = holder == null ? null : holder.optJSONArray("edges");
        if (edges == null) return page;
        String kw = filterKw == null ? "" : filterKw.trim().toLowerCase(Locale.ROOT);
        LinkedHashSet<String> seen = new LinkedHashSet<>();
        for (int i = 0; i < edges.length(); i++) {
            JSONObject edge = edges.optJSONObject(i);
            JSONObject node = edge == null ? null : edge.optJSONObject("node");
            if (node == null) continue;
            JSONObject bc = node.optJSONObject("broadcaster");
            String login = bc == null ? "" : bc.optString("login", "");
            if (login.isEmpty() || !seen.add(login)) continue;
            String channel = bc.optString("displayName", login);
            String title = node.optString("title", "");
            JSONObject game = node.optJSONObject("game");
            String gameName = game == null ? "" : game.optString("displayName", "");
            if (!kw.isEmpty()) {
                String hay = (title + " " + channel + " " + login + " " + gameName)
                        .toLowerCase(Locale.ROOT);
                if (!hay.contains(kw)) continue;
            }
            Result r = new Result();
            r.platform = "twitch"; r.id = login; r.channel = channel;
            r.title = title.isEmpty() ? channel : title;
            r.live = true;
            r.viewers = node.optLong("viewersCount", -1);
            StringBuilder meta = new StringBuilder("🔴直播中");
            if (r.viewers >= 0) appendMeta(meta, r.viewers + " 人正在收看");
            if (!gameName.isEmpty()) appendMeta(meta, gameName);
            r.meta = meta.toString();
            page.results.add(r);
        }
        return page;
    }

    // 精確頻道查詢 user(login:)：關鍵字剛好是頻道 login 時命中。
    public static Page parseTwitchUser(JSONObject resp, boolean liveOnly) {
        Page page = new Page();
        JSONObject data = resp == null ? null : resp.optJSONObject("data");
        JSONObject user = data == null ? null : data.optJSONObject("user");
        if (user == null) return page;
        String login = user.optString("login", "");
        if (login.isEmpty()) return page;
        JSONObject stream = user.optJSONObject("stream");
        boolean live = stream != null;
        if (liveOnly && !live) return page;
        Result r = new Result();
        r.platform = "twitch"; r.id = login;
        r.channel = user.optString("displayName", login);
        r.live = live;
        if (live) {
            r.title = stream.optString("title", "");
            r.viewers = stream.optLong("viewersCount", -1);
            JSONObject game = stream.optJSONObject("game");
            String gameName = game == null ? "" : game.optString("displayName", "");
            StringBuilder meta = new StringBuilder("🔴直播中");
            if (r.viewers >= 0) appendMeta(meta, r.viewers + " 人正在收看");
            if (!gameName.isEmpty()) appendMeta(meta, gameName);
            r.meta = meta.toString();
        } else { r.title = r.channel; r.meta = "未開播"; }
        if (r.title.isEmpty()) r.title = r.channel;
        page.results.add(r);
        return page;
    }

    // 官方 Helix search/channels 回應（使用者自建 Client ID＋登入 token）
    public static Page parseTwitchHelix(JSONObject resp, boolean liveOnly) {
        Page page = new Page();
        JSONArray data = resp == null ? null : resp.optJSONArray("data");
        if (data != null) {
            for (int i = 0; i < data.length(); i++) {
                JSONObject item = data.optJSONObject(i);
                if (item == null) continue;
                String login = item.optString("broadcaster_login", "");
                if (login.isEmpty()) continue;
                boolean live = item.optBoolean("is_live", false);
                if (liveOnly && !live) continue;
                Result r = new Result();
                r.platform = "twitch";
                r.id = login;
                r.channel = item.optString("display_name", login);
                r.title = item.optString("title", "");
                if (r.title.isEmpty()) r.title = r.channel;
                r.live = live;
                String game = item.optString("game_name", "");
                StringBuilder meta = new StringBuilder(live ? "🔴直播中" : "未開播");
                if (!game.isEmpty()) appendMeta(meta, game);
                r.meta = meta.toString();
                page.results.add(r);
            }
        }
        JSONObject pagination = resp == null ? null : resp.optJSONObject("pagination");
        String cursor = pagination == null ? "" : pagination.optString("cursor", "");
        if (!cursor.isEmpty()) page.continuation = cursor;
        return page;
    }

    // 官方 YouTube Data API search.list 回應（使用者選填 API 金鑰備援）
    public static Page parseYouTubeDataApi(JSONObject resp) {
        Page page = new Page();
        JSONArray items = resp == null ? null : resp.optJSONArray("items");
        if (items != null) {
            for (int i = 0; i < items.length(); i++) {
                JSONObject item = items.optJSONObject(i);
                JSONObject idObj = item == null ? null : item.optJSONObject("id");
                String videoId = idObj == null ? "" : idObj.optString("videoId", "");
                if (videoId.isEmpty()) continue;
                JSONObject snippet = item.optJSONObject("snippet");
                Result r = new Result();
                r.platform = "youtube";
                r.id = videoId;
                r.title = snippet == null ? "" : snippet.optString("title", "");
                r.channel = snippet == null ? "" : snippet.optString("channelTitle", "");
                String liveState = snippet == null ? ""
                        : snippet.optString("liveBroadcastContent", "");
                r.live = "live".equals(liveState);
                r.meta = r.live ? "🔴直播中" : "upcoming".equals(liveState) ? "即將直播" : "";
                if (r.title.isEmpty()) r.title = "（無標題）";
                page.results.add(r);
            }
        }
        String next = resp == null ? "" : resp.optString("nextPageToken", "");
        if (!next.isEmpty()) page.continuation = next;
        return page;
    }

    // 搜尋歷史：新關鍵字放最前、去重、上限 10。
    public static List<String> mergeHistory(List<String> history, String keyword) {
        List<String> out = new ArrayList<>();
        String kw = keyword == null ? "" : keyword.trim();
        if (!kw.isEmpty()) out.add(kw);
        if (history != null) {
            for (String h : history) {
                if (h != null && !h.trim().isEmpty() && !out.contains(h.trim())
                        && out.size() < 10)
                    out.add(h.trim());
            }
        }
        return out;
    }
}
