package com.ailivetranslate.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;

import java.util.List;

// v1.6.27 PLaMo 3 Translate＋Hy-MT3：mock/fixture 驗範本套用條件、
// 官方 prompt 組裝（術語/上下文）、退回與錯誤白話。無真金鑰，
// 不宣稱真 API 已通。
public class V1627Test {

    @Test public void templateDefaultsAndKindDetection() {
        assertEquals("https://api.platform.preferredai.jp/v1",
                TranslateTemplatesCore.PLAMO_ENDPOINT);
        assertEquals("plamo-3.0-translate",
                TranslateTemplatesCore.PLAMO_MODEL);
        assertEquals("plamo-3.0-translate-trial",
                TranslateTemplatesCore.PLAMO_TRIAL_MODEL);
        assertEquals("hy-mt3-pro", TranslateTemplatesCore.HYMT_MODEL);
        assertEquals(TranslateTemplatesCore.KIND_PLAMO_CLOUD,
                TranslateTemplatesCore.kindOf(
                        TranslateTemplatesCore.PLAMO_ENDPOINT,
                        TranslateTemplatesCore.PLAMO_TRIAL_MODEL));
        assertEquals(TranslateTemplatesCore.KIND_HYMT_CLOUD,
                TranslateTemplatesCore.kindOf(
                        TranslateTemplatesCore.HYMT_ENDPOINT_SG,
                        TranslateTemplatesCore.HYMT_LITE_MODEL));
        assertEquals(TranslateTemplatesCore.KIND_HYMT_CLOUD,
                TranslateTemplatesCore.kindOf(
                        TranslateTemplatesCore.HYMT_ENDPOINT_GZ,
                        TranslateTemplatesCore.HYMT_PLUS_MODEL));
        assertEquals(TranslateTemplatesCore.KIND_PLAMO_LOCAL,
                TranslateTemplatesCore.kindOf(
                        "http://192.168.1.10:8080/v1",
                        "plamo-3-translate-8b"));
        assertEquals(TranslateTemplatesCore.KIND_HYMT_LOCAL,
                TranslateTemplatesCore.kindOf(
                        "http://192.168.1.10:11434/v1", "hy-mt3-7b"));
        assertEquals(TranslateTemplatesCore.KIND_GENERIC,
                TranslateTemplatesCore.kindOf(
                        "https://api.openai.com/v1", "gpt-4o-mini"));
    }

    @Test public void templateApplyMatchAndKeyKeep() {
        assertTrue(TranslateTemplatesCore.templateMatches(
                TranslateTemplatesCore.TEMPLATE_PLAMO,
                TranslateTemplatesCore.PLAMO_ENDPOINT,
                TranslateTemplatesCore.PLAMO_MODEL));
        assertFalse(TranslateTemplatesCore.templateMatches(
                TranslateTemplatesCore.TEMPLATE_PLAMO,
                "https://api.openai.com/v1", "gpt-4o-mini"));
        assertTrue(TranslateTemplatesCore.templateMatches(
                TranslateTemplatesCore.TEMPLATE_HYMT_LOCAL,
                "http://192.168.1.10:8080/v1", "hy-mt3-7b"));
        // 換供應商不保留別家金鑰，同主機才保留
        assertFalse(TranslateTemplatesCore.keepKeyFor(
                "https://api.openai.com/v1",
                TranslateTemplatesCore.PLAMO_ENDPOINT));
        assertTrue(TranslateTemplatesCore.keepKeyFor(
                TranslateTemplatesCore.PLAMO_ENDPOINT,
                TranslateTemplatesCore.PLAMO_ENDPOINT));
        assertFalse(TranslateTemplatesCore.keepKeyFor(
                TranslateTemplatesCore.HYMT_ENDPOINT_SG,
                TranslateTemplatesCore.HYMT_ENDPOINT_GZ));
    }

    @Test public void plamoCloudBodyOfficialFormat() throws Exception {
        JSONObject body = TranslateTemplatesCore.buildBody(
                TranslateTemplatesCore.KIND_PLAMO_CLOUD,
                TranslateTemplatesCore.PLAMO_MODEL,
                "昨日の配信めっちゃ面白かった", "zh-TW",
                "配信=直播,原神=Genshin", "前の文脈です");
        assertEquals("plamo-3.0-translate", body.getString("model"));
        JSONArray msgs = body.getJSONArray("messages");
        assertEquals(1, msgs.length());
        assertEquals("user", msgs.getJSONObject(0).getString("role"));
        assertEquals("昨日の配信めっちゃ面白かった",
                msgs.getJSONObject(0).getString("content"));
        JSONObject kwargs = body.getJSONObject("chat_template_kwargs");
        assertEquals("zh-hant", kwargs.getString("target_lang"));
        assertFalse(kwargs.has("source_lang")); // 省略=自動偵測
        assertEquals("前の文脈です", kwargs.getString("context"));
        JSONArray g = kwargs.getJSONArray("glossary");
        assertEquals(2, g.length());
        assertEquals("配信", g.getJSONObject(0).getString("source"));
        assertEquals("直播", g.getJSONObject(0).getString("target"));
        assertEquals("zh-hans",
                TranslateTemplatesCore.plamoTargetLang("zh-CN"));
    }

    @Test public void plamoLocalSystemFormat() throws Exception {
        JSONObject body = TranslateTemplatesCore.buildBody(
                TranslateTemplatesCore.KIND_PLAMO_LOCAL,
                "plamo-3-translate-8b", "こんにちは", "zh-TW",
                "原神=Genshin", "背景です");
        JSONArray msgs = body.getJSONArray("messages");
        assertEquals("system", msgs.getJSONObject(0).getString("role"));
        String sys = msgs.getJSONObject(0).getString("content");
        assertTrue(sys.startsWith("[plamo-translate]\ntarget_lang=zh-hant"));
        assertTrue(sys.contains("glossary=原神 => Genshin"));
        assertTrue(sys.contains("---\n背景です"));
        assertFalse(body.has("chat_template_kwargs"));
    }

    @Test public void hyMtPromptOfficialFormat() throws Exception {
        JSONObject body = TranslateTemplatesCore.buildBody(
                TranslateTemplatesCore.KIND_HYMT_CLOUD,
                TranslateTemplatesCore.HYMT_MODEL,
                "昨日の配信めっちゃ面白かった", "zh-TW",
                "配信=直播", "");
        String prompt = body.getJSONArray("messages").getJSONObject(0)
                .getString("content");
        assertTrue(prompt.startsWith("参考下面的翻译：\n配信 翻译成 直播\n"));
        assertTrue(prompt.contains(
                "将以下文本翻译为 繁体中文，注意只需要输出翻译后的结果，不要额外解释：\n"
                        + "昨日の配信めっちゃ面白かった"));
        // 背景格式
        String withBg = TranslateTemplatesCore.hyMtPrompt("原文", "ja",
                TranslateTemplatesCore.parseGlossary(""), "背景情報");
        assertEquals("【背景信息】\n背景情報\n"
                + "请结合背景信息将以下文本翻译为 日语。\n"
                + "【待翻译文本】\n原文", withBg);
        assertEquals("繁体中文",
                TranslateTemplatesCore.hyMtTargetName("zh-TW"));
        assertEquals("日语", TranslateTemplatesCore.hyMtTargetName("ja"));
    }

    @Test public void glossaryParse() {
        List<String[]> terms = TranslateTemplatesCore.parseGlossary(
                "原神=Genshin；配信 => 直播\n壞格式");
        assertEquals(2, terms.size());
        assertEquals("Genshin", terms.get(0)[1]);
        assertEquals("直播", terms.get(1)[1]);
        assertTrue(TranslateTemplatesCore.parseGlossary("").isEmpty());
    }

    @Test public void fallbackAndEngineName() {
        assertTrue(TranslateTemplatesCore.shouldFallbackLocal(0));
        assertTrue(TranslateTemplatesCore.shouldFallbackLocal(1));
        assertFalse(TranslateTemplatesCore.shouldFallbackLocal(2));
        assertTrue(TranslateTemplatesCore.fallbackNote(
                TranslateTemplatesCore.KIND_PLAMO_CLOUD, 0)
                .contains("退回 ML Kit"));
        assertTrue(TranslateTemplatesCore.fallbackNote(
                TranslateTemplatesCore.KIND_HYMT_CLOUD, 2)
                .contains("不退回"));
        assertTrue(TranslateTemplatesCore.engineName(
                TranslateTemplatesCore.KIND_PLAMO_CLOUD,
                TranslateTemplatesCore.PLAMO_ENDPOINT,
                TranslateTemplatesCore.PLAMO_MODEL, false, true)
                .contains("未填金鑰"));
        assertEquals("Hy-MT3（hy-mt3-pro／新加坡）",
                TranslateTemplatesCore.engineName(
                        TranslateTemplatesCore.KIND_HYMT_CLOUD,
                        TranslateTemplatesCore.HYMT_ENDPOINT_SG,
                        TranslateTemplatesCore.HYMT_MODEL, true, true));
    }

    @Test public void friendlyErrors() {
        assertTrue(TranslateTemplatesCore.friendlyHttpError(
                TranslateTemplatesCore.KIND_HYMT_CLOUD, 402, "")
                .contains("未"));
        assertTrue(TranslateTemplatesCore.friendlyHttpError(
                TranslateTemplatesCore.KIND_PLAMO_CLOUD, 401, "")
                .contains("金鑰"));
        assertTrue(TranslateTemplatesCore.friendlyHttpError(
                TranslateTemplatesCore.KIND_HYMT_CLOUD, 429, "")
                .contains("退回 ML Kit"));
        assertFalse(BilibiliCore.shouldRetryHttp(402));
        assertFalse(BilibiliCore.shouldRetryHttp(404));
        assertTrue(BilibiliCore.shouldRetryHttp(500));
    }

    @Test public void localCatalogTiers() {
        String catalog = TranslateTemplatesCore.localCatalogText();
        for (String tier : new String[]{"快速", "平衡", "品質", "旗艦"})
            assertTrue(catalog.contains(tier));
        for (String size : new String[]{"0.57GB", "1.35GB", "1.81GB",
                "5.28GB", "5.15GB", "19.53GB", "19.50GB"})
            assertTrue(catalog.contains(size));
        assertTrue(catalog.contains("Apache-2.0"));
        assertTrue(catalog.contains("PLaMo Community License"));
        assertTrue(catalog.contains("手機裝置端不塞 LLM 翻譯"));
        assertTrue(catalog.contains("推估 RAM"));
        assertEquals("http://192.168.1.10:8080/v1",
                TranslateTemplatesCore.localEndpoint("192.168.1.10", "8080"));
        assertEquals("http://192.168.1.10:11434/v1",
                TranslateTemplatesCore.localEndpoint(
                        "http://192.168.1.10:9999/v1", "11434"));
    }

    @Test public void notesShortAndComplete() {
        assertTrue(TranslateTemplatesCore.PLAMO_PRICE_NOTE
                .contains("2027-01-31"));
        assertTrue(TranslateTemplatesCore.PLAMO_PRICE_NOTE.contains("66"));
        assertTrue(TranslateTemplatesCore.HYMT_PRICE_NOTE.contains("0.5"));
        assertTrue(TranslateTemplatesCore.HYMT_LICENSE_NOTE
                .contains("台灣註冊/付款請以官方為準"));
        assertTrue(TranslateTemplatesCore.TEXT_ONLY_NOTE
                .contains("只翻文字，圖片先經 OCR"));
    }
}
