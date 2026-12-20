package com.ailivetranslate.app;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

// v1.6.9 公開直播聊天室解析（YouTube Innertube＋Twitch 匿名 IRC），自寫最小實作。
// 不引入 NewPipeExtractor 或任何 GPL 程式碼；只讀公開聊天，不登入、不用金鑰，
// 不繞過會員限定／私人／地區／年齡限制。純邏輯（org.json 以外無 Android 相依），
// 可用 JVM 單元測試以錄製 fixture 驗證解析。
public final class LiveChat {
    private LiveChat() {}

    public static final class Msg {
        public String id = "";
        public String author = "";
        public String text = "";
        public long timestampMs = 0;
        public boolean priority = false;   // Super Chat／會員／版主／置頂，永遠翻譯、不抽樣丟棄
        public String badge = "";          // 顯示標籤，如「Super Chat NT$75」「版主」「會員」「置頂」
        public long videoOffsetMs = -1;    // 聊天重播：訊息在影片中的時間點（毫秒）；-1＝非重播
        public Msg() {}
        public Msg(String id, String author, String text) {
            this.id = id; this.author = author; this.text = text;
        }
    }

    public static final class YtInfo {
        public String continuation = null;
        public boolean isReplay = false;
        public boolean hasRenderer = false;
        public java.util.List<Msg> initialActions = new ArrayList<>();
    }

    // v1.6.12 三種狀態（狀態列明示，不再把重播/一般影片都寫成等待中）：
    // 直播中聊天、直播存檔聊天重播、一般影片無聊天室。
    public static final int KIND_UNKNOWN = 0;
    public static final int KIND_LIVE = 1;
    public static final int KIND_REPLAY = 2;
    public static final int KIND_NONE = 3;
    public static final int KIND_TWITCH = 4;
    public static final int KIND_BILIBILI = 5; // v1.6.19 Bilibili 直播彈幕唯讀

    public static int classify(YtInfo info) {
        if (info == null || !info.hasRenderer || info.continuation == null
                || info.continuation.isEmpty()) return KIND_NONE;
        return info.isReplay ? KIND_REPLAY : KIND_LIVE;
    }

    public static String kindLabel(int kind) {
        switch (kind) {
            case KIND_LIVE: return "直播中聊天";
            case KIND_REPLAY: return "直播存檔・聊天重播";
            case KIND_NONE: return "此影片沒有聊天室";
            case KIND_TWITCH: return "Twitch 直播聊天";
            case KIND_BILIBILI: return "Bilibili 直播彈幕（唯讀）";
            default: return "聊天狀態確認中";
        }
    }

    // ---------- 連結辨識 ----------
    // v1.6.11：真機回報讀不到聊天。舊 pattern 只認 watch?v=（v 必須是第一個
    // 參數），分享連結常見 watch?si=…&v=…、watch?feature=share&v=… 會擷取
    // 失敗、聊天直接判「不是 YouTube 連結」。改為：路徑型（live/shorts/embed/
    // v/clip 不含）與查詢參數 v=（任意位置）都認，含 m./music./nocookie 網域
    // 與分享文字中夾帶的連結。
    private static final Pattern YT_PATH_ID = Pattern.compile(
            "(?:youtube(?:-nocookie)?\\.com/(?:live/|shorts/|embed/|v/)|youtu\\.be/)"
                    + "([A-Za-z0-9_-]{6,})");
    private static final Pattern YT_QUERY_ID = Pattern.compile(
            "youtube(?:-nocookie)?\\.com/watch\\?[^\\s#]*[?&]v=([A-Za-z0-9_-]{6,})"
                    + "|youtube(?:-nocookie)?\\.com/watch\\?v=([A-Za-z0-9_-]{6,})");
    private static final Pattern TW_CH = Pattern.compile(
            "twitch\\.tv/([A-Za-z0-9_]{2,25})(?:[/?#]|$)");

    public static String youtubeId(String url) {
        if (url == null) return null;
        Matcher m = YT_PATH_ID.matcher(url);
        if (m.find()) return m.group(1);
        m = YT_QUERY_ID.matcher(url);
        if (m.find()) return m.group(1) != null ? m.group(1) : m.group(2);
        return null;
    }

    public static String twitchChannel(String url) {
        if (url == null) return null;
        Matcher m = TW_CH.matcher(url);
        if (!m.find()) return null;
        String ch = m.group(1).toLowerCase(Locale.ROOT);
        // 保留路徑不是頻道
        if (ch.equals("videos") || ch.equals("directory") || ch.equals("settings")
                || ch.equals("subscriptions") || ch.equals("search")) return null;
        return ch;
    }

    // ---------- YouTube Innertube ----------
    // 從 /next 回應遞迴找 liveChatRenderer 的 continuation 與 isReplay。
    public static YtInfo findYtChatInfo(JSONObject nextResponse) {
        YtInfo info = new YtInfo();
        findYtChatInfo(nextResponse, info);
        return info;
    }

    private static boolean findYtChatInfo(Object o, YtInfo info) {
        if (o instanceof JSONObject) {
            JSONObject j = (JSONObject) o;
            JSONObject r = j.optJSONObject("liveChatRenderer");
            if (r != null) {
                info.hasRenderer = true;
                info.isReplay = r.optBoolean("isReplay", false);
                info.continuation = firstContinuation(r.optJSONArray("continuations"));
                JSONArray acts = r.optJSONArray("actions");
                if (acts != null) info.initialActions = parseActionsArray(acts);
                return true;
            }
            JSONArray names = j.names();
            if (names != null) {
                for (int i = 0; i < names.length(); i++) {
                    if (findYtChatInfo(j.opt(names.optString(i)), info)) return true;
                }
            }
        } else if (o instanceof JSONArray) {
            JSONArray a = (JSONArray) o;
            for (int i = 0; i < a.length(); i++) {
                if (findYtChatInfo(a.opt(i), info)) return true;
            }
        }
        return false;
    }

    private static String firstContinuation(JSONArray conts) {
        if (conts == null) return null;
        for (int i = 0; i < conts.length(); i++) {
            JSONObject c = conts.optJSONObject(i);
            if (c == null) continue;
            JSONArray names = c.names();
            if (names == null) continue;
            for (int k = 0; k < names.length(); k++) {
                JSONObject v = c.optJSONObject(names.optString(k));
                if (v != null && !v.optString("continuation", "").isEmpty())
                    return v.optString("continuation");
            }
        }
        return null;
    }

    // get_live_chat 回應的下一段 continuation 與建議輪詢間隔（毫秒，0＝未知）。
    // v1.6.12：依類型挑選，避免重播回應誤拿 playerSeekContinuationData 當下一頁。
    public static String nextContinuation(JSONObject resp) {
        String c = typedContinuation(resp, "invalidationContinuationData");
        if (c == null) c = typedContinuation(resp, "liveChatReplayContinuationData");
        if (c == null) c = typedContinuation(resp, "reloadContinuationData");
        if (c == null) {
            JSONObject cc = liveChatContinuation(resp);
            c = cc == null ? null : firstContinuation(cc.optJSONArray("continuations"));
        }
        return c;
    }

    // 聊天重播逐頁載入的下一段 continuation（liveChatReplayContinuationData）。
    public static String replayNextContinuation(JSONObject resp) {
        return typedContinuation(resp, "liveChatReplayContinuationData");
    }

    // 聊天重播 seek 用的 continuation（playerSeekContinuationData），
    // 搭配 currentPlayerState.playerOffsetMs 跳到指定影片時間附近。
    public static String replaySeekContinuation(JSONObject resp) {
        return typedContinuation(resp, "playerSeekContinuationData");
    }

    public static String typedContinuation(JSONObject resp, String type) {
        JSONObject cc = liveChatContinuation(resp);
        if (cc == null) return null;
        JSONArray conts = cc.optJSONArray("continuations");
        if (conts == null) return null;
        for (int i = 0; i < conts.length(); i++) {
            JSONObject c = conts.optJSONObject(i);
            JSONObject v = c == null ? null : c.optJSONObject(type);
            if (v != null && !v.optString("continuation", "").isEmpty())
                return v.optString("continuation");
        }
        return null;
    }

    public static long nextTimeoutMs(JSONObject resp) {
        JSONObject cc = liveChatContinuation(resp);
        if (cc == null) return 0;
        JSONArray conts = cc.optJSONArray("continuations");
        if (conts == null) return 0;
        for (int i = 0; i < conts.length(); i++) {
            JSONObject c = conts.optJSONObject(i);
            if (c == null) continue;
            JSONArray names = c.names();
            if (names == null) continue;
            for (int k = 0; k < names.length(); k++) {
                JSONObject v = c.optJSONObject(names.optString(k));
                if (v != null && v.has("timeoutMs")) return v.optLong("timeoutMs", 0);
            }
        }
        return 0;
    }

    private static JSONObject liveChatContinuation(JSONObject resp) {
        if (resp == null) return null;
        JSONObject cc = resp.optJSONObject("continuationContents");
        return cc == null ? null : cc.optJSONObject("liveChatContinuation");
    }

    // 解析 get_live_chat 的 actions：一般訊息、Super Chat、Super Sticker、
    // 會員里程碑、置頂橫幅。佔位／系統提示等非聊天項目略過，不產生假訊息。
    public static List<Msg> parseYouTubeActions(JSONObject resp) {
        List<Msg> out = new ArrayList<>();
        JSONObject cc = liveChatContinuation(resp);
        if (cc == null) return out;
        JSONArray actions = cc.optJSONArray("actions");
        if (actions == null) return out;
        return parseActionsArray(actions);
    }

    // actions 陣列解析（get_live_chat 與 liveChatRenderer 初始 actions 共用）。
    // v1.6.11 補 replayChatItemAction／replaceChatItemAction 變體，避免整批漏訊息。
    public static List<Msg> parseActionsArray(JSONArray actions) {
        List<Msg> out = new ArrayList<>();
        if (actions == null) return out;
        for (int i = 0; i < actions.length(); i++) {
            JSONObject a = actions.optJSONObject(i);
            if (a == null) continue;
            JSONObject add = a.optJSONObject("addChatItemAction");
            if (add != null) {
                Msg m = parseYtItem(add.optJSONObject("item"));
                if (m != null) out.add(m);
                continue;
            }
            JSONObject replay = a.optJSONObject("replayChatItemAction");
            if (replay != null) {
                JSONArray inner = replay.optJSONArray("actions");
                if (inner != null) {
                    // v1.6.12：videoOffsetTimeMsec 是訊息在影片中的時間點，
                    // 跟隨播放進度顯示/seek 對齊都靠它（真連線驗證欄位為字串）。
                    long offset = parseOffsetMs(replay.opt("videoOffsetTimeMsec"));
                    for (Msg m : parseActionsArray(inner)) {
                        if (m.videoOffsetMs < 0) m.videoOffsetMs = offset;
                        out.add(m);
                    }
                }
                continue;
            }
            JSONObject replace = a.optJSONObject("replaceChatItemAction");
            if (replace != null) {
                Msg m = parseYtItem(replace.optJSONObject("replacementItem"));
                if (m != null) out.add(m);
                continue;
            }
            JSONObject banner = a.optJSONObject("addBannerToLiveChatCommand");
            if (banner != null) {
                JSONObject br = banner.optJSONObject("bannerRenderer");
                JSONObject inner = br == null ? null
                        : br.optJSONObject("liveChatBannerRenderer");
                JSONObject contents = inner == null ? null : inner.optJSONObject("contents");
                Msg m = contents == null ? null : parseYtRenderer(
                        contents.optJSONObject("liveChatTextMessageRenderer"));
                if (m != null) {
                    m.priority = true;
                    m.badge = m.badge.isEmpty() ? "置頂" : "置頂・" + m.badge;
                    out.add(m);
                }
            }
        }
        return out;
    }

    private static Msg parseYtItem(JSONObject item) {
        if (item == null) return null;
        Msg m = parseYtRenderer(item.optJSONObject("liveChatTextMessageRenderer"));
        if (m != null) return m;
        JSONObject paid = item.optJSONObject("liveChatPaidMessageRenderer");
        if (paid != null) {
            m = parseYtRenderer(paid);
            if (m != null) {
                String amount = paid.optJSONObject("purchaseAmountText") == null ? ""
                        : paid.optJSONObject("purchaseAmountText").optString("simpleText", "");
                m.priority = true;
                m.badge = "Super Chat" + (amount.isEmpty() ? "" : " " + amount);
                if (m.text.trim().isEmpty()) m.text = "（Super Chat，無留言）";
            }
            return m;
        }
        JSONObject sticker = item.optJSONObject("liveChatPaidStickerRenderer");
        if (sticker != null) {
            m = new Msg();
            m.id = sticker.optString("id", "");
            m.author = simpleText(sticker.optJSONObject("authorName"));
            String amount = sticker.optJSONObject("purchaseAmountText") == null ? ""
                    : sticker.optJSONObject("purchaseAmountText").optString("simpleText", "");
            m.text = "（Super Sticker）";
            m.priority = true;
            m.badge = "Super Sticker" + (amount.isEmpty() ? "" : " " + amount);
            m.timestampMs = usecToMs(sticker.optString("timestampUsec", ""));
            return m.author.isEmpty() ? null : m;
        }
        JSONObject member = item.optJSONObject("liveChatMembershipItemRenderer");
        if (member != null) {
            m = new Msg();
            m.id = member.optString("id", "");
            m.author = simpleText(member.optJSONObject("authorName"));
            String head = runsToText(member.optJSONObject("headerSubtext") == null ? null
                    : member.optJSONObject("headerSubtext").optJSONArray("runs"));
            String body = runsToText(member.optJSONObject("message") == null ? null
                    : member.optJSONObject("message").optJSONArray("runs"));
            m.text = (head + (body.isEmpty() ? "" : "：" + body)).trim();
            if (m.text.isEmpty()) m.text = "（會員里程碑）";
            m.priority = true;
            m.badge = "會員";
            m.timestampMs = usecToMs(member.optString("timestampUsec", ""));
            return m.author.isEmpty() ? null : m;
        }
        // v1.6.12 真連線重播常見：會員贈禮公告（購買/領取），屬重要訊息。
        JSONObject gift = item.optJSONObject(
                "liveChatSponsorshipsGiftPurchaseAnnouncementRenderer");
        if (gift != null) {
            JSONObject header = gift.optJSONObject("header");
            JSONObject hr = header == null ? null
                    : header.optJSONObject("liveChatSponsorshipsHeaderRenderer");
            m = new Msg();
            m.id = gift.optString("id", "");
            m.author = hr == null ? "" : simpleText(hr.optJSONObject("authorName"));
            m.text = hr == null ? "" : runsToText(hr.optJSONObject("primaryText") == null
                    ? null : hr.optJSONObject("primaryText").optJSONArray("runs"));
            if (m.text.trim().isEmpty()) m.text = "（贈送會員）";
            m.priority = true;
            m.badge = "會員贈禮";
            m.timestampMs = usecToMs(gift.optString("timestampUsec", ""));
            return m.author.isEmpty() ? null : m;
        }
        JSONObject redeem = item.optJSONObject(
                "liveChatSponsorshipsGiftRedemptionAnnouncementRenderer");
        if (redeem != null) {
            m = new Msg();
            m.id = redeem.optString("id", "");
            m.author = simpleText(redeem.optJSONObject("authorName"));
            JSONObject msgObj = redeem.optJSONObject("message");
            m.text = runsToText(msgObj == null ? null : msgObj.optJSONArray("runs"));
            if (m.text.trim().isEmpty()) m.text = "（領取贈送會員）";
            m.priority = true;
            m.badge = "會員贈禮";
            m.timestampMs = usecToMs(redeem.optString("timestampUsec", ""));
            return m.author.isEmpty() ? null : m;
        }
        return null;
    }

    static long parseOffsetMs(Object v) {
        if (v instanceof Number) return ((Number) v).longValue();
        try { return Long.parseLong(String.valueOf(v).trim()); }
        catch (Exception e) { return -1; }
    }

    // ---------- 聊天重播對齊（純邏輯，單元測試覆蓋） ----------
    // 影片時間戳顯示：59:59 以內 mm:ss，超過 h:mm:ss。
    public static String formatVideoTime(long ms) {
        if (ms < 0) ms = 0;
        long sec = ms / 1000;
        long h = sec / 3600, m = (sec % 3600) / 60, s = sec % 60;
        if (h > 0) return String.format(Locale.ROOT, "%d:%02d:%02d", h, m, s);
        return String.format(Locale.ROOT, "%d:%02d", m, s);
    }

    // 已依 videoOffsetMs 排序的清單中，offset <= timeMs 的訊息數（upper bound）。
    public static int countUpToOffset(List<Msg> sorted, long timeMs) {
        int lo = 0, hi = sorted == null ? 0 : sorted.size();
        while (lo < hi) {
            int mid = (lo + hi) / 2;
            long off = sorted.get(mid).videoOffsetMs;
            if (off >= 0 && off <= timeMs) lo = mid + 1; else hi = mid;
        }
        return lo;
    }

    // 播放進度跳動判定：與上次時間差超過門檻視為 seek（暫停/緩衝不算，
    // 因為暫停時時間不動、正常播放每秒約前進 1 秒）。
    public static boolean isSeekJump(long prevMs, long nowMs) {
        return prevMs >= 0 && nowMs >= 0 && Math.abs(nowMs - prevMs) > 10000;
    }

    // 重播抽樣密度：以訊息在影片時間軸前 60 秒內的則數計算，
    // 不以載入當下的到達速度計算（整頁載入不應被誤判熱門刷屏）。
    public static int densityPerMinute(List<Msg> sorted, long offsetMs) {
        if (sorted == null || offsetMs < 0) return 0;
        return countUpToOffset(sorted, offsetMs)
                - countUpToOffset(sorted, offsetMs - 60001);
    }

    private static Msg parseYtRenderer(JSONObject r) {
        if (r == null) return null;
        Msg m = new Msg();
        m.id = r.optString("id", "");
        m.author = simpleText(r.optJSONObject("authorName"));
        JSONObject message = r.optJSONObject("message");
        m.text = runsToText(message == null ? null : message.optJSONArray("runs"));
        m.timestampMs = usecToMs(r.optString("timestampUsec", ""));
        JSONArray badges = r.optJSONArray("authorBadges");
        if (badges != null) {
            for (int i = 0; i < badges.length(); i++) {
                JSONObject b = badges.optJSONObject(i);
                JSONObject br = b == null ? null
                        : b.optJSONObject("liveChatAuthorBadgeRenderer");
                if (br == null) continue;
                String tip = br.optString("tooltip", "");
                String low = tip.toLowerCase(Locale.ROOT);
                if (low.contains("moderator") || tip.contains("版主") || tip.contains("管理員")) {
                    m.priority = true; m.badge = "版主";
                } else if (low.contains("owner") || tip.contains("擁有者") || tip.contains("頻道主")) {
                    m.priority = true; m.badge = "頻道主";
                } else if (low.contains("member") || tip.contains("會員")) {
                    m.priority = true;
                    if (m.badge.isEmpty()) m.badge = "會員";
                }
            }
        }
        if (m.author.isEmpty() && m.text.trim().isEmpty()) return null;
        return m;
    }

    private static String simpleText(JSONObject o) {
        return o == null ? "" : o.optString("simpleText", "");
    }

    private static long usecToMs(String usec) {
        try { return Long.parseLong(usec) / 1000L; } catch (Exception e) { return 0; }
    }

    // runs：文字原樣；標準表情 emojiId 即 Unicode 字元；自訂表情（emojiId 含 /）
    // 用 :shortcut: 保留，不翻。連結 run 的文字保留原文。
    public static String runsToText(JSONArray runs) {
        if (runs == null) return "";
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < runs.length(); i++) {
            JSONObject run = runs.optJSONObject(i);
            if (run == null) continue;
            if (run.has("text")) {
                sb.append(run.optString("text", ""));
            } else {
                JSONObject emoji = run.optJSONObject("emoji");
                if (emoji != null) {
                    String id = emoji.optString("emojiId", "");
                    if (!id.isEmpty() && !id.contains("/")) {
                        sb.append(id);
                    } else {
                        JSONArray sc = emoji.optJSONArray("shortcuts");
                        if (sc != null && sc.length() > 0) sb.append(sc.optString(0, ""));
                        else if (!id.isEmpty()) sb.append(":").append(id).append(":");
                    }
                }
            }
        }
        return sb.toString();
    }

    // ---------- Twitch 匿名 IRC ----------
    public static boolean isTwitchPing(String line) {
        return line != null && line.startsWith("PING");
    }

    // 解析一行 IRC（可含 @tags）：只回 PRIVMSG，其餘（JOIN/NOTICE/ROOMSTATE…）回 null。
    public static Msg parseTwitchLine(String line) {
        if (line == null) return null;
        String rest = line.trim();
        String tags = "";
        if (rest.startsWith("@")) {
            int sp = rest.indexOf(' ');
            if (sp < 0) return null;
            tags = rest.substring(1, sp);
            rest = rest.substring(sp + 1);
        }
        // :nick!nick@nick.tmi.twitch.tv PRIVMSG #channel :text
        if (!rest.startsWith(":")) return null;
        int sp1 = rest.indexOf(' ');
        if (sp1 < 0) return null;
        String prefix = rest.substring(1, sp1);
        String after = rest.substring(sp1 + 1);
        if (!after.startsWith("PRIVMSG ")) return null;
        int colon = after.indexOf(" :");
        if (colon < 0) return null;
        String text = after.substring(colon + 2);
        String nick = prefix;
        int bang = prefix.indexOf('!');
        if (bang > 0) nick = prefix.substring(0, bang);

        Msg m = new Msg();
        m.author = nick;
        m.text = text;
        for (String kv : tags.split(";")) {
            int eq = kv.indexOf('=');
            if (eq < 0) continue;
            String k = kv.substring(0, eq), v = kv.substring(eq + 1);
            switch (k) {
                case "id": m.id = v; break;
                case "display-name":
                    if (!v.isEmpty()) m.author = unescapeTag(v);
                    break;
                case "tmi-sent-ts":
                    try { m.timestampMs = Long.parseLong(v); } catch (Exception ignored) {}
                    break;
                case "badges": {
                    String b = v.toLowerCase(Locale.ROOT);
                    if (b.contains("broadcaster/")) { m.priority = true; m.badge = "頻道主"; }
                    else if (b.contains("moderator/")) { m.priority = true; m.badge = "版主"; }
                    else if (b.contains("subscriber/") || b.contains("founder/")) {
                        m.priority = true; m.badge = "訂閱者";
                    } else if (b.contains("vip/")) { m.priority = true; m.badge = "VIP"; }
                    break;
                }
                default: break;
            }
        }
        if (m.text.isEmpty()) return null;
        return m;
    }

    private static String unescapeTag(String v) {
        return v.replace("\\s", " ").replace("\\:", ";").replace("\\\\", "\\");
    }

    // ---------- 語系偵測與不翻規則（四版統一預設） ----------
    private static final String SIMP_ONLY = "这们国个为来时过还进远运达选边连迟适让认讲谢识记论设访证评词试诚话语说读谁课调谈请诸诺谋谣谢谦谨变贝负贡财责贤败账货质贩贪贫购贴贵贷贸费贺贾资贼宾赏赐赔赖赚赛赞赠赢赵赶趋跃践车轨转轮软轰轴轻载较辅辆辉辈辑输辖辔边辽达迁过迈运还这进远违连迟适选逊递逻遗邓邹郑邻郁郏郎郑";
    private static final String TRAD_ONLY = "這們國個為來時過還進遠運達選邊連遲適讓認講謝識記論設訪證評詞試誠話語說讀誰課調談請諸諾謀謠謙謹變貝負貢財責賢敗賬貨質販貪貧購貼貴貸貿費賀賈資賊賓賞賜賠賴賺賽贊贈贏趙趕趨躍踐車軌轉輪軟轟軸輕載較輔輛輝輩輯輸轄轡遼遷邁違遜遞邏遺鄧鄒鄭鄰鬱郟鄭麼麼麼裡裡裡裡";

    // 回傳語系代碼：ja/ko/th/ar/ru/he/hi/zh-TW/zh-CN/zh（漢字但簡繁不明）/
    // en/es/fr/de/id/vi/unknown。短句偵測僅供「是否需要翻譯」判斷，不宣稱精確。
    public static String detectLang(String text) {
        if (text == null) return "unknown";
        int kana = 0, hangul = 0, han = 0, thai = 0, arabic = 0, cyrillic = 0,
                hebrew = 0, deva = 0, latin = 0, simp = 0, trad = 0;
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if ((c >= 0x3040 && c <= 0x30FF) || (c >= 0x31F0 && c <= 0x31FF)) kana++;
            else if (c >= 0xAC00 && c <= 0xD7AF) hangul++;
            else if (c >= 0x0E00 && c <= 0x0E7F) thai++;
            else if (c >= 0x0600 && c <= 0x06FF) arabic++;
            else if (c >= 0x0400 && c <= 0x04FF) cyrillic++;
            else if (c >= 0x0590 && c <= 0x05FF) hebrew++;
            else if (c >= 0x0900 && c <= 0x097F) deva++;
            else if (c >= 0x4E00 && c <= 0x9FFF) {
                han++;
                if (SIMP_ONLY.indexOf(c) >= 0) simp++;
                if (TRAD_ONLY.indexOf(c) >= 0) trad++;
            } else if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z')
                    || (c >= 0x00C0 && c <= 0x024F) || (c >= 0x1E00 && c <= 0x1EFF)) latin++;
        }
        if (kana > 0) return "ja";
        if (hangul > 0) return "ko";
        if (thai > 0) return "th";
        if (arabic > 0) return "ar";
        if (cyrillic > 0) return "ru";
        if (hebrew > 0) return "he";
        if (deva > 0) return "hi";
        if (han > 0 && han >= latin) {
            if (simp > trad) return "zh-CN";
            if (trad > simp) return "zh-TW";
            return "zh";
        }
        if (latin == 0) return "unknown";
        return detectLatin(text.toLowerCase(Locale.ROOT));
    }

    private static String detectLatin(String t) {
        // 越南文聲調字母很具鑑別度
        int viMarks = 0;
        for (int i = 0; i < t.length(); i++) {
            char c = t.charAt(i);
            if (c >= 0x1EA0 && c <= 0x1EF9) viMarks++;
        }
        if (viMarks >= 1) return "vi";
        if (containsWord(t, "yang", "dan", "tidak", "ini", "itu", "dengan", "untuk",
                "saya", "kamu", "banget", "wkwk", "mantap", "terima kasih")) return "id";
        if (containsWord(t, "hola", "gracias", "bueno", "muy", "porque", "también",
                "feliz", "vamos", "jaja", "qué", "está")) return "es";
        if (containsWord(t, "bonjour", "merci", "très", "avec", "pour", "c'est",
                "oui", "salut", "bonsoir", "mdr")) return "fr";
        if (containsWord(t, "und", "ist", "nicht", "danke", "hallo", "gut",
                "ich", "das", "auch", "sehr")) return "de";
        return "en";
    }

    private static boolean containsWord(String t, String... words) {
        for (String w : words) {
            if (Pattern.compile("(^|[^a-zà-ÿ])" + Pattern.quote(w) + "([^a-zà-ÿ]|$)")
                    .matcher(t).find()) return true;
        }
        return false;
    }

    public static String langLabel(String code) {
        if (code == null) return "未知";
        switch (code) {
            case "ja": return "日文";
            case "ko": return "韓文";
            case "en": return "英文";
            case "zh-TW": return "繁體中文";
            case "zh-CN": return "簡體中文";
            case "zh": return "中文";
            case "yue": return "粵語";
            case "es": return "西班牙文";
            case "fr": return "法文";
            case "de": return "德文";
            case "vi": return "越南文";
            case "th": return "泰文";
            case "id": return "印尼文";
            case "ar": return "阿拉伯文";
            case "ru": return "俄文";
            case "he": return "希伯來文";
            case "hi": return "印地文";
            default: return code;
        }
    }

    // 已是目標語言（不需送翻譯）。漢字簡繁不明（zh）對中文目標視為已是目標；
    // zh-CN 對 zh-TW 不算（需簡→繁轉換，由呼叫端處理、不送 ML）。
    public static boolean isTargetLang(String detected, String target) {
        if (detected == null || target == null) return false;
        if (detected.equals(target)) return true;
        if ("zh".equals(detected) && target.startsWith("zh")) return true;
        if (detected.startsWith("zh") && "zh".equals(target)) return true;
        return false;
    }

    private static final Pattern URL_RE = Pattern.compile(
            "(https?://|www\\.)\\S+", Pattern.CASE_INSENSITIVE);
    private static final Pattern EMOTE_RE = Pattern.compile(":[A-Za-z0-9_]{2,}:");
    private static final Pattern MENTION_RE = Pattern.compile("@\\S+");

    // 純表情／純連結／純數字／純符號不送翻譯。
    public static boolean isSkippable(String text) {
        if (text == null) return true;
        String t = URL_RE.matcher(text).replaceAll(" ");
        t = EMOTE_RE.matcher(t).replaceAll(" ");
        t = MENTION_RE.matcher(t).replaceAll(" ");
        for (int i = 0; i < t.length(); i++) {
            int cp = t.codePointAt(i);
            if (Character.isLetter(cp)) return false;
            if (cp > 0xFFFF) i++;
        }
        return true;
    }

    // 重複刷屏合併鍵：去空白/標點/表情後的小寫文字。
    public static String normalizeRepeat(String text) {
        if (text == null) return "";
        String t = EMOTE_RE.matcher(text.toLowerCase(Locale.ROOT)).replaceAll("");
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < t.length(); i++) {
            char c = t.charAt(i);
            if (Character.isLetterOrDigit(c)) sb.append(c);
        }
        return sb.toString();
    }
}
