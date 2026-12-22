package com.ailivetranslate.app;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

// v1.6.25 更新檢查純邏輯（無 Android 相依，可 JVM 單元測試）。
// 判定規則（六版共用規格 2026-12-22）：
// - 不能用 /releases/latest（全 prerelease 查不到且不分平台）；
//   打 releases 列表，依 android-v 前綴過濾、版號數字逐段比取最高。
// - 同版/較低不提示；查不到（無 android release/解析失敗/配額/逾時）
//   一律 UNKNOWN，不假裝已是最新。
// - 不內建任何 token，未登入查公開 repo。
public final class UpdateCore {
    private UpdateCore() {}

    public static final String TAG_PREFIX = "android-v";
    public static final String RELEASES_URL =
            "https://api.github.com/repos/JovianPulse/AITranslator/releases?per_page=30";

    public enum Decision { UPDATE_AVAILABLE, UP_TO_DATE, UNKNOWN }

    public static final class Asset {
        public final String name;
        public final long size;
        public final String downloadUrl;
        public Asset(String name, long size, String downloadUrl) {
            this.name = name == null ? "" : name;
            this.size = size;
            this.downloadUrl = downloadUrl == null ? "" : downloadUrl;
        }
    }

    public static final class ReleaseInfo {
        public final String tag;
        public final String version;
        public final String name;
        public final String body;
        public final String htmlUrl;
        public final boolean prerelease;
        public final List<Asset> assets;
        public ReleaseInfo(String tag, String version, String name,
                           String body, String htmlUrl, List<Asset> assets) {
            this(tag, version, name, body, htmlUrl, assets, true);
        }
        public ReleaseInfo(String tag, String version, String name,
                           String body, String htmlUrl, List<Asset> assets,
                           boolean prerelease) {
            this.tag = tag == null ? "" : tag;
            this.version = version == null ? "" : version;
            this.name = name == null ? "" : name;
            this.body = body == null ? "" : body;
            this.htmlUrl = htmlUrl == null ? "" : htmlUrl;
            this.prerelease = prerelease;
            this.assets = assets == null ? new ArrayList<>() : assets;
        }
    }

    /** tag 必須是 android-v<數字版號>，其他平台前綴/格式不對回 null。 */
    public static String versionFromTag(String tag) {
        if (tag == null || !tag.startsWith(TAG_PREFIX)) return null;
        String v = tag.substring(TAG_PREFIX.length()).trim();
        return parseVersion(v) == null ? null : v;
    }

    /** 解析 "1.6.25" 為數字段；任一段非數字或空回 null。不比字串。 */
    public static int[] parseVersion(String v) {
        if (v == null) return null;
        String s = v.trim();
        if (s.startsWith("v") || s.startsWith("V")) s = s.substring(1);
        // 去掉 -beta / +build 後綴再比主版號
        int cut = s.length();
        int dash = s.indexOf('-'); if (dash >= 0) cut = Math.min(cut, dash);
        int plus = s.indexOf('+'); if (plus >= 0) cut = Math.min(cut, plus);
        s = s.substring(0, cut);
        if (s.isEmpty()) return null;
        String[] parts = s.split("\\.");
        int[] out = new int[parts.length];
        for (int i = 0; i < parts.length; i++) {
            if (parts[i].isEmpty()) return null;
            for (int j = 0; j < parts[i].length(); j++)
                if (!Character.isDigit(parts[i].charAt(j))) return null;
            try { out[i] = Integer.parseInt(parts[i]); }
            catch (NumberFormatException e) { return null; }
        }
        return out;
    }

    /** 數字逐段比較（1.6.25 > 1.6.9）；任一解析失敗回 0 並由呼叫端判 UNKNOWN。 */
    public static int compareVersions(String a, String b) {
        int[] x = parseVersion(a), y = parseVersion(b);
        if (x == null || y == null) return 0;
        int n = Math.max(x.length, y.length);
        for (int i = 0; i < n; i++) {
            int xi = i < x.length ? x[i] : 0;
            int yi = i < y.length ? y[i] : 0;
            if (xi != yi) return xi < yi ? -1 : 1;
        }
        return 0;
    }

    /** 從 releases 列表 JSON 取 android 最高版（跳過 draft 與其他平台）。
     *  測試版頻道：正式版＋測試版都認，取版號最高。 */
    public static ReleaseInfo pickLatestAndroid(JSONArray releases) {
        return pickLatestAndroid(releases, true);
    }

    /** 更新頻道過濾：includePrerelease=false（正式版頻道）只認
     *  prerelease=false 的 android-v tag；true（測試版頻道）兩者都認。
     *  目前全是測試版時，正式版頻道回 null（查不到新版，非已是最新）。 */
    public static ReleaseInfo pickLatestAndroid(JSONArray releases,
                                                boolean includePrerelease) {
        if (releases == null) return null;
        ReleaseInfo best = null;
        for (int i = 0; i < releases.length(); i++) {
            JSONObject r = releases.optJSONObject(i);
            if (r == null || r.optBoolean("draft", false)) continue;
            if (!includePrerelease && r.optBoolean("prerelease", false))
                continue;
            String version = versionFromTag(r.optString("tag_name", ""));
            if (version == null) continue;
            List<Asset> assets = new ArrayList<>();
            JSONArray arr = r.optJSONArray("assets");
            if (arr != null) {
                for (int j = 0; j < arr.length(); j++) {
                    JSONObject a = arr.optJSONObject(j);
                    if (a == null) continue;
                    assets.add(new Asset(a.optString("name", ""),
                            a.optLong("size", -1),
                            a.optString("browser_download_url", "")));
                }
            }
            ReleaseInfo info = new ReleaseInfo(r.optString("tag_name", ""),
                    version, r.optString("name", ""), r.optString("body", ""),
                    r.optString("html_url", ""), assets,
                    r.optBoolean("prerelease", false));
            if (best == null
                    || compareVersions(info.version, best.version) > 0)
                best = info;
        }
        return best;
    }

    public static Decision decide(String currentVersion, ReleaseInfo latest) {
        if (latest == null || parseVersion(currentVersion) == null
                || parseVersion(latest.version) == null)
            return Decision.UNKNOWN;
        return compareVersions(latest.version, currentVersion) > 0
                ? Decision.UPDATE_AVAILABLE : Decision.UP_TO_DATE;
    }

    /** 依裝置 ABI 優先序選對應 split APK（檔名以 -<abi>.apk 結尾）。 */
    public static Asset pickAssetForAbis(ReleaseInfo release, String[] abis) {
        if (release == null || abis == null) return null;
        for (String abi : abis) {
            if (abi == null || abi.isEmpty()) continue;
            String suffix = "-" + abi + ".apk";
            for (Asset a : release.assets)
                if (a.name.endsWith(suffix) && !a.downloadUrl.isEmpty())
                    return a;
        }
        return null;
    }

    /** 下載後檔案大小必須與 Release 資產 size 完全一致才進安裝。 */
    public static boolean sizeMatches(long expected, long actual) {
        return expected > 0 && actual == expected;
    }

    /** 403/429 視為配額或限流（查不到，不假裝最新）。 */
    public static boolean isRateLimited(int httpCode) {
        return httpCode == 403 || httpCode == 429;
    }

    /** Release 說明摘要：去 markdown 標記、壓空白、截斷。 */
    public static String summarize(String body, int maxChars) {
        if (body == null) return "";
        String s = body.replaceAll("(?m)^#{1,6}\\s*", "")
                .replaceAll("(?m)^[-*]\\s+", "・")
                .replace("**", "").replace("`", "")
                .replaceAll("\\r\\n?", "\n")
                .replaceAll("\n{3,}", "\n\n").trim();
        if (maxChars > 0 && s.length() > maxChars)
            s = s.substring(0, maxChars).trim() + "…";
        return s;
    }

    public static String formatBytes(long bytes) {
        if (bytes < 0) return "大小未知";
        if (bytes < 1024) return bytes + " B";
        double kb = bytes / 1024.0;
        if (kb < 1024) return String.format(Locale.US, "%.1f KB", kb);
        double mb = kb / 1024.0;
        if (mb < 1024) return String.format(Locale.US, "%.1f MB", mb);
        return String.format(Locale.US, "%.2f GB", mb / 1024.0);
    }

    // ---- ETag 304 快取：只存解析後的最新版資訊（小），不存整份列表 ----
    public static String releaseToJson(ReleaseInfo r) {
        if (r == null) return "";
        try {
            JSONObject o = new JSONObject();
            o.put("tag", r.tag); o.put("version", r.version);
            o.put("name", r.name); o.put("body", summarize(r.body, 2000));
            o.put("htmlUrl", r.htmlUrl);
            o.put("prerelease", r.prerelease);
            JSONArray arr = new JSONArray();
            for (Asset a : r.assets) {
                JSONObject ao = new JSONObject();
                ao.put("name", a.name); ao.put("size", a.size);
                ao.put("url", a.downloadUrl);
                arr.put(ao);
            }
            o.put("assets", arr);
            return o.toString();
        } catch (Exception e) { return ""; }
    }

    public static ReleaseInfo releaseFromJson(String json) {
        if (json == null || json.isEmpty()) return null;
        try {
            JSONObject o = new JSONObject(json);
            List<Asset> assets = new ArrayList<>();
            JSONArray arr = o.optJSONArray("assets");
            if (arr != null) {
                for (int i = 0; i < arr.length(); i++) {
                    JSONObject a = arr.optJSONObject(i);
                    if (a == null) continue;
                    assets.add(new Asset(a.optString("name", ""),
                            a.optLong("size", -1), a.optString("url", "")));
                }
            }
            ReleaseInfo r = new ReleaseInfo(o.optString("tag", ""),
                    o.optString("version", ""), o.optString("name", ""),
                    o.optString("body", ""), o.optString("htmlUrl", ""),
                    assets, o.optBoolean("prerelease", true));
            return parseVersion(r.version) == null ? null : r;
        } catch (Exception e) { return null; }
    }
}
