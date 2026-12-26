package com.ailivetranslate.app;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

// v1.6.23 影片留言讀取純邏輯（org.json 以外無 Android 相依，JVM 測試可驗）。
// YouTube：自寫最小 Innertube 解析（觀看頁 ytInitialData 取留言
// continuation → /youtubei/v1/next 逐頁；排序 token 來自留言表頭
// sortMenu；回覆串 continuation 來自 commentRepliesRenderer）。
// 不碰 GPL、不複製 NewPipeExtractor。現行格式為 commentViewModel＋
// frameworkUpdates entity payload（2026-12-21 真連線樣本驗證），
// 同時相容舊 commentRenderer。
// Bilibili：公開評論介面 x/v2/reply/main（oid=aid、mode=3 熱門/
// mode=2 最新、pagination_reply.next_offset 分頁、top_replies 置頂）
// 與 x/v2/reply/reply（root=rpid 回覆串）。匿名唯讀，不讀 Cookie/
// SESSDATA；412/風控由呼叫端白話退路。
public final class CommentsCore {
    private CommentsCore() {}

    public static final class Comment {
        public String id = "";
        public String author = "";
        public String timeText = "";      // YouTube 相對時間原文
        public long ctimeSec = 0;          // Bilibili 絕對時間（秒）
        public String likeText = "";
        public long likeCount = -1;
        public String text = "";
        public boolean pinned = false;
        public boolean creator = false;
        public String replyCountText = "";
        public long replyCount = 0;
        public String replyContinuation = ""; // YouTube 回覆串 token
        public long rpid = 0;                  // Bilibili 主留言 id
        public final List<Comment> previewReplies = new ArrayList<>();
    }

    public static final class Page {
        public final List<Comment> comments = new ArrayList<>();
        public String nextContinuation = "";   // YouTube 下一頁 token
        public String sortHotToken = "";
        public String sortNewToken = "";
        public String countText = "";
        public boolean disabled = false;       // 留言關閉/不可見
        public String disabledReason = "";
        public String nextOffset = "";         // Bilibili 分頁 offset
        public boolean isEnd = false;
        public long totalCount = -1;
        public int apiCode = 0;
        public String apiMessage = "";
    }

    // ---------- YouTube ----------

    /** 觀看頁 ytInitialData → 第一頁 continuation；找不到留言區＝關閉/不可見。 */
    public static Page parseYouTubeWatch(JSONObject initial) {
        Page page = new Page();
        String token = findCommentSectionToken(initial);
        if (token == null || token.isEmpty()) {
            page.disabled = true;
            page.disabledReason = "這支影片沒有公開留言區：留言可能已關閉、"
                    + "僅限會員/私人影片，或 YouTube 未提供留言入口。"
                    + "愛翻譯不繞過登入/會員限制；可按「在 YouTube 開啟」確認。";
            return page;
        }
        page.nextContinuation = token;
        return page;
    }

    private static String findCommentSectionToken(Object o) {
        if (o instanceof JSONObject) {
            JSONObject obj = (JSONObject) o;
            JSONObject section = obj.optJSONObject("itemSectionRenderer");
            if (section != null
                    && "comment-item-section".equals(
                            section.optString("sectionIdentifier", ""))
                    && "comments-section".equals(
                            section.optString("targetId", ""))) {
                String t = continuationTokenIn(section);
                if (t != null) return t;
            }
            JSONArray names = obj.names();
            if (names != null) {
                for (int i = 0; i < names.length(); i++) {
                    String t = findCommentSectionToken(
                            obj.opt(names.optString(i)));
                    if (t != null) return t;
                }
            }
        } else if (o instanceof JSONArray) {
            JSONArray arr = (JSONArray) o;
            for (int i = 0; i < arr.length(); i++) {
                String t = findCommentSectionToken(arr.opt(i));
                if (t != null) return t;
            }
        }
        return null;
    }

    private static String continuationTokenIn(Object o) {
        if (o instanceof JSONObject) {
            JSONObject obj = (JSONObject) o;
            JSONObject cmd = obj.optJSONObject("continuationCommand");
            if (cmd != null && !cmd.optString("token", "").isEmpty())
                return cmd.optString("token", "");
            JSONArray names = obj.names();
            if (names != null) {
                for (int i = 0; i < names.length(); i++) {
                    String t = continuationTokenIn(obj.opt(names.optString(i)));
                    if (t != null) return t;
                }
            }
        } else if (o instanceof JSONArray) {
            JSONArray arr = (JSONArray) o;
            for (int i = 0; i < arr.length(); i++) {
                String t = continuationTokenIn(arr.opt(i));
                if (t != null) return t;
            }
        }
        return null;
    }

    /** /next 留言回應（第一頁/排序/下一頁/回覆串共用）。 */
    public static Page parseYouTubeNext(JSONObject resp) {
        Page page = new Page();
        if (resp == null) return page;
        Map<String, JSONObject> entities = entityMap(resp);
        JSONArray endpoints = resp.optJSONArray("onResponseReceivedEndpoints");
        if (endpoints != null) {
            for (int i = 0; i < endpoints.length(); i++) {
                JSONObject ep = endpoints.optJSONObject(i);
                if (ep == null) continue;
                JSONObject reload = ep.optJSONObject(
                        "reloadContinuationItemsCommand");
                JSONObject append = ep.optJSONObject(
                        "appendContinuationItemsAction");
                JSONObject holder = reload != null ? reload : append;
                if (holder == null) continue;
                JSONArray items = holder.optJSONArray("continuationItems");
                if (items == null) continue;
                for (int j = 0; j < items.length(); j++) {
                    JSONObject item = items.optJSONObject(j);
                    if (item == null) continue;
                    parseYouTubeItem(item, entities, page);
                }
            }
        }
        // 留言關閉訊息（messageRenderer 等）
        if (page.comments.isEmpty() && page.nextContinuation.isEmpty()) {
            String msg = findDisabledMessage(resp);
            if (msg != null) {
                page.disabled = true;
                page.disabledReason = msg;
            }
        }
        return page;
    }

    private static Map<String, JSONObject> entityMap(JSONObject resp) {
        Map<String, JSONObject> map = new HashMap<>();
        JSONObject fw = resp.optJSONObject("frameworkUpdates");
        JSONObject batch = fw == null ? null
                : fw.optJSONObject("entityBatchUpdate");
        JSONArray muts = batch == null ? null : batch.optJSONArray("mutations");
        if (muts == null) return map;
        for (int i = 0; i < muts.length(); i++) {
            JSONObject m = muts.optJSONObject(i);
            JSONObject payload = m == null ? null : m.optJSONObject("payload");
            JSONObject entity = payload == null ? null
                    : payload.optJSONObject("commentEntityPayload");
            if (entity != null) {
                String key = entity.optString("key", "");
                if (key.isEmpty() && m != null)
                    key = m.optString("entityKey", "");
                if (!key.isEmpty()) map.put(key, entity);
            }
        }
        return map;
    }

    private static void parseYouTubeItem(JSONObject item,
            Map<String, JSONObject> entities, Page page) {
        JSONObject header = item.optJSONObject("commentsHeaderRenderer");
        if (header != null) {
            page.countText = textOf(header.optJSONObject("countText"));
            String digits = page.countText.replaceAll("[^0-9,]", "");
            if (!digits.isEmpty()) page.totalCount = parseCount(digits);
            JSONObject sort = header.optJSONObject("sortMenu");
            JSONObject menu = sort == null ? null
                    : sort.optJSONObject("sortFilterSubMenuRenderer");
            JSONArray subs = menu == null ? null
                    : menu.optJSONArray("subMenuItems");
            if (subs != null) {
                for (int i = 0; i < subs.length(); i++) {
                    JSONObject sub = subs.optJSONObject(i);
                    if (sub == null) continue;
                    String title = sub.optString("title", "");
                    String token = continuationTokenIn(
                            sub.optJSONObject("serviceEndpoint"));
                    if (token == null) continue;
                    if (title.contains("最新") || title.equalsIgnoreCase("Newest")
                            || title.contains("New"))
                        page.sortNewToken = token;
                    else if (page.sortHotToken.isEmpty())
                        page.sortHotToken = token;
                    else if (page.sortNewToken.isEmpty())
                        page.sortNewToken = token;
                }
            }
            return;
        }
        JSONObject cont = item.optJSONObject("continuationItemRenderer");
        if (cont != null) {
            String token = continuationTokenIn(
                    cont.optJSONObject("continuationEndpoint"));
            if (token != null) page.nextContinuation = token;
            return;
        }
        JSONObject thread = item.optJSONObject("commentThreadRenderer");
        if (thread != null) {
            Comment c = commentFromThread(thread, entities);
            if (c != null && !c.text.isEmpty()) page.comments.add(c);
            return;
        }
        // 回覆串回應：commentViewModel 直接列在 continuationItems
        JSONObject vm = item.optJSONObject("commentViewModel");
        if (vm != null) {
            Comment c = commentFromViewModel(vm, entities);
            if (c != null && !c.text.isEmpty()) page.comments.add(c);
            return;
        }
        JSONObject legacy = item.optJSONObject("commentRenderer");
        if (legacy != null) {
            Comment c = commentFromLegacy(legacy);
            if (c != null && !c.text.isEmpty()) page.comments.add(c);
        }
    }

    private static Comment commentFromThread(JSONObject thread,
            Map<String, JSONObject> entities) {
        Comment c = null;
        JSONObject vm = thread.optJSONObject("commentViewModel");
        if (vm != null) c = commentFromViewModel(vm, entities);
        if (c == null) {
            JSONObject legacyWrap = thread.optJSONObject("comment");
            JSONObject legacy = legacyWrap == null ? null
                    : legacyWrap.optJSONObject("commentRenderer");
            if (legacy != null) c = commentFromLegacy(legacy);
        }
        if (c == null) return null;
        JSONObject replies = thread.optJSONObject("replies");
        JSONObject rr = replies == null ? null
                : replies.optJSONObject("commentRepliesRenderer");
        if (rr != null) {
            String token = continuationTokenIn(rr.optJSONArray("contents"));
            if (token != null) c.replyContinuation = token;
            if (c.replyCountText.isEmpty()) {
                JSONObject view = rr.optJSONObject("viewReplies");
                JSONObject btn = view == null ? null
                        : view.optJSONObject("buttonRenderer");
                if (btn != null)
                    c.replyCountText = textOf(btn.optJSONObject("text"));
            }
        }
        return c;
    }

    private static Comment commentFromViewModel(JSONObject vmWrap,
            Map<String, JSONObject> entities) {
        JSONObject vm = vmWrap.optJSONObject("commentViewModel");
        if (vm == null) vm = vmWrap;
        String key = vm.optString("commentKey", "");
        JSONObject entity = entities.get(key);
        if (entity == null) return null;
        JSONObject props = entity.optJSONObject("properties");
        JSONObject author = entity.optJSONObject("author");
        JSONObject toolbar = entity.optJSONObject("toolbar");
        if (props == null) return null;
        Comment c = new Comment();
        c.id = props.optString("commentId", vm.optString("commentId", ""));
        JSONObject content = props.optJSONObject("content");
        c.text = content == null ? "" : content.optString("content", "");
        c.timeText = props.optString("publishedTime", "");
        if (author != null) {
            c.author = author.optString("displayName", "");
            c.creator = author.optBoolean("isCreator", false);
        }
        if (toolbar != null) {
            c.likeText = toolbar.optString("likeCountNotliked", "");
            c.likeCount = parseCount(c.likeText);
            c.replyCountText = toolbar.optString("replyCount", "");
            c.replyCount = parseCount(c.replyCountText);
        }
        // 置頂標記（新舊欄位都查；查不到不假造）
        c.pinned = props.has("pinnedText")
                || entity.has("pinnedText")
                || props.optBoolean("isPinned", false);
        if (c.pinned && c.timeText.isEmpty()) c.timeText = "";
        return c;
    }

    private static Comment commentFromLegacy(JSONObject r) {
        Comment c = new Comment();
        c.id = r.optString("commentId", "");
        c.author = textOf(r.optJSONObject("authorText"));
        c.timeText = textOf(r.optJSONObject("publishedTimeText"));
        c.likeText = textOf(r.optJSONObject("voteCount"));
        c.likeCount = parseCount(c.likeText);
        c.text = textOf(r.optJSONObject("contentText"));
        c.replyCount = r.optLong("replyCount", 0);
        if (c.replyCount > 0) c.replyCountText = String.valueOf(c.replyCount);
        c.pinned = r.has("pinnedCommentBadgeRenderer");
        c.creator = r.optBoolean("authorIsChannelOwner", false);
        return c;
    }

    private static String findDisabledMessage(Object o) {
        if (o instanceof JSONObject) {
            JSONObject obj = (JSONObject) o;
            JSONObject msg = obj.optJSONObject("messageRenderer");
            if (msg != null) {
                String t = textOf(msg.optJSONObject("text"));
                if (!t.isEmpty()) return "YouTube 顯示：" + t
                        + "。留言可能已關閉或需登入，愛翻譯不繞過限制；"
                        + "可按「在 YouTube 開啟」確認。";
            }
            JSONArray names = obj.names();
            if (names != null) {
                for (int i = 0; i < names.length(); i++) {
                    String t = findDisabledMessage(obj.opt(names.optString(i)));
                    if (t != null) return t;
                }
            }
        } else if (o instanceof JSONArray) {
            JSONArray arr = (JSONArray) o;
            for (int i = 0; i < arr.length(); i++) {
                String t = findDisabledMessage(arr.opt(i));
                if (t != null) return t;
            }
        }
        return null;
    }

    static String textOf(JSONObject o) {
        if (o == null) return "";
        String simple = o.optString("simpleText", "");
        if (!simple.isEmpty()) return simple;
        JSONArray runs = o.optJSONArray("runs");
        if (runs == null) return "";
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < runs.length(); i++) {
            JSONObject run = runs.optJSONObject(i);
            if (run != null) sb.append(run.optString("text", ""));
        }
        return sb.toString();
    }

    /** "7.7萬" / "1.2K" / "791" → 數字（解析不到回 0）。 */
    public static long parseCount(String text) {
        if (text == null) return 0;
        String t = text.trim().replace(",", "");
        if (t.isEmpty()) return 0;
        try {
            double mult = 1;
            if (t.endsWith("萬") || t.endsWith("万")) {
                mult = 10000; t = t.substring(0, t.length() - 1);
            } else if (t.endsWith("億") || t.endsWith("亿")) {
                mult = 100000000; t = t.substring(0, t.length() - 1);
            } else if (t.endsWith("K") || t.endsWith("k")) {
                mult = 1000; t = t.substring(0, t.length() - 1);
            } else if (t.endsWith("M")) {
                mult = 1000000; t = t.substring(0, t.length() - 1);
            }
            return Math.round(Double.parseDouble(t.trim()) * mult);
        } catch (Exception e) {
            return 0;
        }
    }

    public static String formatCount(long n) {
        if (n < 0) return "";
        if (n >= 100000000) return trimNum(n / 100000000.0) + "億";
        if (n >= 10000) return trimNum(n / 10000.0) + "萬";
        return String.valueOf(n);
    }

    private static String trimNum(double v) {
        String s = String.format(java.util.Locale.ROOT, "%.1f", v);
        return s.endsWith(".0") ? s.substring(0, s.length() - 2) : s;
    }

    // ---------- Bilibili ----------

    /** x/v2/reply/main 回應。top_replies 置頂在前（去重）。 */
    public static Page parseBilibiliMain(JSONObject root) {
        Page page = new Page();
        if (root == null) return page;
        page.apiCode = root.optInt("code", 0);
        page.apiMessage = root.optString("message", "");
        JSONObject data = root.optJSONObject("data");
        if (data == null) return page;
        JSONObject cursor = data.optJSONObject("cursor");
        if (cursor != null) {
            page.totalCount = cursor.optLong("all_count", -1);
            page.isEnd = cursor.optBoolean("is_end", false);
            JSONObject pr = cursor.optJSONObject("pagination_reply");
            if (pr != null) page.nextOffset = pr.optString("next_offset", "");
        }
        java.util.HashSet<Long> seen = new java.util.HashSet<>();
        JSONArray top = data.optJSONArray("top_replies");
        if (top != null) {
            for (int i = 0; i < top.length(); i++) {
                Comment c = biliComment(top.optJSONObject(i), true);
                if (c != null && seen.add(c.rpid)) page.comments.add(c);
            }
        }
        JSONArray replies = data.optJSONArray("replies");
        if (replies != null) {
            for (int i = 0; i < replies.length(); i++) {
                Comment c = biliComment(replies.optJSONObject(i), false);
                if (c != null && seen.add(c.rpid)) page.comments.add(c);
            }
        }
        if (page.apiCode == 0 && page.comments.isEmpty()
                && page.totalCount == 0) {
            page.disabled = true;
            page.disabledReason = "這支影片目前沒有留言（或留言已關閉）。"
                    + "可按「在 Bilibili 開啟」到官方頁確認。";
        }
        return page;
    }

    /** x/v2/reply/reply 回覆串回應。 */
    public static Page parseBilibiliReplies(JSONObject root) {
        Page page = new Page();
        if (root == null) return page;
        page.apiCode = root.optInt("code", 0);
        page.apiMessage = root.optString("message", "");
        JSONObject data = root.optJSONObject("data");
        if (data == null) return page;
        JSONObject pg = data.optJSONObject("page");
        if (pg != null) {
            page.totalCount = pg.optLong("count", -1);
            long num = pg.optLong("num", 1), size = pg.optLong("size", 20);
            page.isEnd = num * size >= page.totalCount;
        }
        JSONArray replies = data.optJSONArray("replies");
        if (replies != null) {
            for (int i = 0; i < replies.length(); i++) {
                Comment c = biliComment(replies.optJSONObject(i), false);
                if (c != null) page.comments.add(c);
            }
        }
        return page;
    }

    private static Comment biliComment(JSONObject r, boolean pinned) {
        if (r == null) return null;
        JSONObject content = r.optJSONObject("content");
        String text = content == null ? "" : content.optString("message", "");
        if (text.isEmpty()) return null;
        Comment c = new Comment();
        c.rpid = r.optLong("rpid", 0);
        c.id = String.valueOf(c.rpid);
        JSONObject member = r.optJSONObject("member");
        c.author = member == null ? "" : member.optString("uname", "");
        c.ctimeSec = r.optLong("ctime", 0);
        c.likeCount = r.optLong("like", 0);
        c.likeText = formatCount(c.likeCount);
        c.text = text;
        c.pinned = pinned;
        c.replyCount = r.optLong("rcount", 0);
        if (c.replyCount > 0) c.replyCountText = String.valueOf(c.replyCount);
        JSONArray nested = r.optJSONArray("replies");
        if (nested != null) {
            for (int i = 0; i < nested.length(); i++) {
                Comment sub = biliComment(nested.optJSONObject(i), false);
                if (sub != null) c.previewReplies.add(sub);
            }
        }
        return c;
    }

    /**
     * 留言去重（v1.6.28）：分頁/置頂重複回傳時只留第一次。
     * seenIds 由呼叫端跨頁持有；回傳實際新增清單（原順序）。
     */
    public static List<Comment> dedupe(List<Comment> incoming,
                                       java.util.Set<String> seenIds) {
        List<Comment> out = new ArrayList<>();
        if (incoming == null) return out;
        for (Comment c : incoming) {
            if (c == null) continue;
            String id = c.id == null ? "" : c.id;
            if (!id.isEmpty() && seenIds != null && !seenIds.add(id))
                continue;
            out.add(c);
        }
        return out;
    }

    /** 空頁（非關閉）白話原因，避免留言區空白無說明。 */
    public static String emptyReason(String platform, long totalCount) {
        if (totalCount > 0)
            return platform + " 顯示有 " + formatCount(totalCount)
                    + " 則留言，但這次未回傳內容（可能需登入或暫時限制）。"
                    + "下一步：重新整理，或按「在官方開啟」確認。";
        return platform + " 這次沒有回傳留言（可能已關閉、僅限會員，"
                + "或暫時限制）。下一步：重新整理，或按「在官方開啟」確認。";
    }

    /** Bilibili 評論 API 錯誤白話（412 風控/需登入/關閉）。 */
    public static String bilibiliErrorText(int httpCode, int apiCode,
                                           String apiMessage) {
        if (httpCode == 412 || apiCode == -412)
            return "Bilibili 暫時限制查詢（412 風控）：留言讀取被擋，"
                    + "播放與字幕不受影響。下一步：稍後再按重新整理，"
                    + "或按「在 Bilibili 開啟」到官方頁看留言。"
                    + "愛翻譯不讀 Cookie、不偽造身分繞風控。";
        if (apiCode == -352)
            return "Bilibili 留言驗證未通過（code -352）：已自動更新簽名"
                    + "重試仍失敗，可能是暫時風控。下一步：稍後重新整理，"
                    + "或按「在 Bilibili 開啟」看留言；播放與字幕不受影響。";
        if (apiCode == -101)
            return "Bilibili 回應需登入才能看這支影片的留言（code -101）。"
                    + "下一步：按「B站 QR 登入」掃碼登入後再讀，"
                    + "或按「在 Bilibili 開啟」到官方 App 觀看。";
        if (apiCode == 12002 || apiCode == 12009)
            return "這支影片留言已關閉（code " + apiCode + "）。"
                    + "可按「在 Bilibili 開啟」確認。";
        if (httpCode != 0 && httpCode != 200)
            return "Bilibili 留言讀取失敗（HTTP " + httpCode
                    + "），播放與字幕不受影響。下一步：確認網路後重新整理，"
                    + "或按「在 Bilibili 開啟」看留言。";
        return "Bilibili 留言讀取失敗（code " + apiCode
                + (apiMessage == null || apiMessage.isEmpty()
                        ? "" : "：" + apiMessage)
                + "），播放與字幕不受影響。下一步：稍後重新整理，"
                + "或按「在 Bilibili 開啟」看留言。";
    }
}
