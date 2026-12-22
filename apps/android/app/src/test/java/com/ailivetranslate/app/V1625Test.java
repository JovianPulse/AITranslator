package com.ailivetranslate.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import org.json.JSONArray;
import org.junit.Test;

// v1.6.25 更新檢查判定測試：版號數字比較、前綴過濾、同版/較低不提示、
// 查不到狀態、ABI 資產選擇、大小驗證。真實下載/安裝/授權引導需真機實測。
public class V1625Test {

    private static JSONArray releases(String... tags) throws Exception {
        JSONArray arr = new JSONArray();
        for (String tag : tags) {
            org.json.JSONObject r = new org.json.JSONObject();
            r.put("tag_name", tag);
            r.put("prerelease", true);
            r.put("body", "說明 " + tag);
            r.put("html_url", "https://example.invalid/" + tag);
            JSONArray assets = new JSONArray();
            for (String abi : new String[]{"arm64-v8a", "armeabi-v7a",
                    "x86_64", "x86"}) {
                org.json.JSONObject a = new org.json.JSONObject();
                a.put("name", "AITranslator-" + tag + "-" + abi + ".apk");
                a.put("size", 12345);
                a.put("browser_download_url",
                        "https://example.invalid/" + tag + "-" + abi);
                assets.put(a);
            }
            r.put("assets", assets);
            arr.put(r);
        }
        return arr;
    }

    @Test public void numericVersionCompareNotLexicographic() {
        assertTrue(UpdateCore.compareVersions("1.6.25", "1.6.9") > 0);
        assertTrue(UpdateCore.compareVersions("1.6.9", "1.6.25") < 0);
        assertEquals(0, UpdateCore.compareVersions("1.6.25", "1.6.25"));
        assertTrue(UpdateCore.compareVersions("1.7.0", "1.6.99") > 0);
        assertEquals(0, UpdateCore.compareVersions("1.6", "1.6.0"));
    }

    @Test public void prefixFilterIgnoresOtherPlatforms() throws Exception {
        // windows 版號再高也不能誤判成 Android 新版
        UpdateCore.ReleaseInfo latest = UpdateCore.pickLatestAndroid(
                releases("windows-v9.9.9", "macos-v9.9.9", "ios-v9.9.9",
                        "extension-v9.9.9", "android-v1.6.24",
                        "android-v1.6.23"));
        assertNotNull(latest);
        assertEquals("1.6.24", latest.version);
        assertNull(UpdateCore.versionFromTag("windows-v1.6.25"));
        assertNull(UpdateCore.versionFromTag("android-1.6.25"));
        assertNull(UpdateCore.versionFromTag("android-v1.6.x"));
        assertNull(UpdateCore.versionFromTag(null));
    }

    @Test public void sameOrLowerVersionDoesNotPrompt() throws Exception {
        UpdateCore.ReleaseInfo latest = UpdateCore.pickLatestAndroid(
                releases("android-v1.6.24"));
        assertEquals(UpdateCore.Decision.UP_TO_DATE,
                UpdateCore.decide("1.6.24", latest));
        assertEquals(UpdateCore.Decision.UP_TO_DATE,
                UpdateCore.decide("1.6.25", latest));
        assertEquals(UpdateCore.Decision.UPDATE_AVAILABLE,
                UpdateCore.decide("1.6.23", latest));
    }

    @Test public void unknownWhenNothingFound() throws Exception {
        assertNull(UpdateCore.pickLatestAndroid(new JSONArray()));
        assertNull(UpdateCore.pickLatestAndroid(
                releases("windows-v1.6.18")));
        assertNull(UpdateCore.pickLatestAndroid(null));
        assertEquals(UpdateCore.Decision.UNKNOWN,
                UpdateCore.decide("1.6.24", null));
        assertEquals(UpdateCore.Decision.UNKNOWN,
                UpdateCore.decide("not-a-version",
                        UpdateCore.pickLatestAndroid(
                                releases("android-v1.6.25"))));
        // 配額/限流屬查不到，不是已是最新
        assertTrue(UpdateCore.isRateLimited(403));
        assertTrue(UpdateCore.isRateLimited(429));
        assertFalse(UpdateCore.isRateLimited(200));
        assertFalse(UpdateCore.isRateLimited(304));
    }

    @Test public void channelFilterFormalVsPrerelease() throws Exception {
        // 混合：正式版 1.6.20、測試版 1.6.25/1.6.24
        JSONArray arr = releases("android-v1.6.25", "android-v1.6.20",
                "android-v1.6.24");
        arr.getJSONObject(1).put("prerelease", false);
        // 測試版頻道：兩者都認，取最高 1.6.25
        UpdateCore.ReleaseInfo testCh =
                UpdateCore.pickLatestAndroid(arr, true);
        assertNotNull(testCh);
        assertEquals("1.6.25", testCh.version);
        assertTrue(testCh.prerelease);
        // 正式版頻道：忽略 prerelease，只認正式版 1.6.20
        UpdateCore.ReleaseInfo formalCh =
                UpdateCore.pickLatestAndroid(arr, false);
        assertNotNull(formalCh);
        assertEquals("1.6.20", formalCh.version);
        assertFalse(formalCh.prerelease);
        // 目前全是測試版時，正式版頻道查不到（null，不假裝已是最新）
        assertNull(UpdateCore.pickLatestAndroid(
                releases("android-v1.6.25"), false));
        // 正式版比測試版新時，測試版頻道也取正式版
        JSONArray arr2 = releases("android-v1.6.25", "android-v1.7.0");
        arr2.getJSONObject(1).put("prerelease", false);
        UpdateCore.ReleaseInfo latest2 =
                UpdateCore.pickLatestAndroid(arr2, true);
        assertNotNull(latest2);
        assertEquals("1.7.0", latest2.version);
        assertFalse(latest2.prerelease);
    }

    @Test public void draftReleasesSkipped() throws Exception {
        JSONArray arr = releases("android-v1.6.24", "android-v9.9.9");
        arr.getJSONObject(1).put("draft", true);
        UpdateCore.ReleaseInfo latest =
                UpdateCore.pickLatestAndroid(arr);
        assertNotNull(latest);
        assertEquals("1.6.24", latest.version);
    }

    @Test public void pickAssetByDeviceAbiOrder() throws Exception {
        UpdateCore.ReleaseInfo latest = UpdateCore.pickLatestAndroid(
                releases("android-v1.6.25"));
        UpdateCore.Asset arm = UpdateCore.pickAssetForAbis(latest,
                new String[]{"arm64-v8a", "armeabi-v7a"});
        assertNotNull(arm);
        assertTrue(arm.name.endsWith("-arm64-v8a.apk"));
        // x86 不能誤配 x86_64 包，反之亦然
        UpdateCore.Asset x86 = UpdateCore.pickAssetForAbis(latest,
                new String[]{"x86"});
        assertNotNull(x86);
        assertTrue(x86.name.endsWith("-x86.apk"));
        assertFalse(x86.name.endsWith("-x86_64.apk"));
        assertNull(UpdateCore.pickAssetForAbis(latest,
                new String[]{"mips"}));
        assertNull(UpdateCore.pickAssetForAbis(null,
                new String[]{"arm64-v8a"}));
    }

    @Test public void sizeMustMatchExactly() {
        assertTrue(UpdateCore.sizeMatches(29858381L, 29858381L));
        assertFalse(UpdateCore.sizeMatches(29858381L, 29858380L));
        assertFalse(UpdateCore.sizeMatches(-1, 0));
        assertFalse(UpdateCore.sizeMatches(0, 0));
    }

    @Test public void cacheRoundTripForEtag304() throws Exception {
        UpdateCore.ReleaseInfo latest = UpdateCore.pickLatestAndroid(
                releases("android-v1.6.25"));
        UpdateCore.ReleaseInfo back = UpdateCore.releaseFromJson(
                UpdateCore.releaseToJson(latest));
        assertNotNull(back);
        assertEquals("1.6.25", back.version);
        assertEquals(4, back.assets.size());
        assertNull(UpdateCore.releaseFromJson(""));
        assertNull(UpdateCore.releaseFromJson("{broken"));
    }

    @Test public void summaryAndBytes() {
        String s = UpdateCore.summarize(
                "## 標題\n\n- 第一項 **重點**\n- 第二項", 100);
        assertTrue(s.contains("標題"));
        assertFalse(s.contains("##"));
        assertFalse(s.contains("**"));
        assertTrue(UpdateCore.summarize(
                "0123456789".repeat(20), 10).endsWith("…"));
        assertEquals("29.8 MB", UpdateCore.formatBytes(31247565L));
        assertEquals("大小未知", UpdateCore.formatBytes(-1));
    }
}
