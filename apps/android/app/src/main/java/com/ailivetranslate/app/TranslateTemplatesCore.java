package com.ailivetranslate.app;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

// v1.6.27 PLaMo 3 Translate＋Hy-MT3 純邏輯（org.json 以外無 Android
// 相依，JVM 單元測試以 mock/fixture 驗證，不宣稱真 API 已通）。
// 官方規格 2026-12-24 查證：PLaMo 雲端翻譯參數放 chat_template_kwargs、
// 不可 system role；本地 GGUF 用 [plamo-translate] leading system。
// Hy-MT3 用官方中文 prompt、語言寫全稱。兩者純文字，無圖片/OCR/語音。
public final class TranslateTemplatesCore {
    private TranslateTemplatesCore() {}

    public static final int KIND_GENERIC = 0;
    public static final int KIND_PLAMO_CLOUD = 1;
    public static final int KIND_HYMT_CLOUD = 2;
    public static final int KIND_PLAMO_LOCAL = 3;
    public static final int KIND_HYMT_LOCAL = 4;

    public static final String PLAMO_ENDPOINT =
            "https://api.platform.preferredai.jp/v1";
    public static final String PLAMO_MODEL = "plamo-3.0-translate";
    public static final String PLAMO_TRIAL_MODEL =
            "plamo-3.0-translate-trial";
    public static final String HYMT_ENDPOINT_GZ =
            "https://tokenhub.tencentmaas.com/v1";
    public static final String HYMT_ENDPOINT_SG =
            "https://tokenhub-intl.tencentmaas.com/v1";
    public static final String HYMT_MODEL = "hy-mt3-pro";
    public static final String HYMT_PLUS_MODEL = "hy-mt3-plus";
    public static final String HYMT_LITE_MODEL = "hy-mt3-lite";

    public static final String TEMPLATE_PLAMO = "plamo-cloud";
    public static final String TEMPLATE_HYMT = "hymt-cloud";
    public static final String TEMPLATE_PLAMO_LOCAL = "plamo-local";
    public static final String TEMPLATE_HYMT_LOCAL = "hymt-local";

    // 說明精簡：價格/授權/資料送出各一句（2026-12-24 查證）。
    public static final String PLAMO_PRICE_NOTE =
            "價格（2026-12-24 查證）：正式版輸入 66、輸出 275 日圓/百萬 token（含稅）；試用版至 2027-01-31 免費，之後價格未公布。";
    public static final String PLAMO_LICENSE_NOTE =
            "授權：PLaMo Community License，個人/非商用免費免登記，商用依營收登記或另簽約。";
    public static final String PLAMO_DATA_NOTE =
            "資料：翻譯文字送 Preferred Networks，失敗退回 ML Kit。";
    public static final String HYMT_PRICE_NOTE =
            "價格（2026-12-24 查證）：pro/plus 輸入 0.5、輸出 2 元人民幣/百萬 token，lite 輸入 0.3、輸出 1.2 元。";
    public static final String HYMT_LICENSE_NOTE =
            "授權：Apache-2.0 可商用再散布（保留授權聲明）；需騰訊雲帳號開通，台灣註冊/付款請以官方為準。";
    public static final String HYMT_DATA_NOTE =
            "資料：翻譯文字送騰訊混元 TokenHub，失敗退回 ML Kit。";
    public static final String TEXT_ONLY_NOTE =
            "純文字模型：只翻文字，圖片先經 OCR。";

    private static String norm(String endpoint) {
        return endpoint == null ? ""
                : endpoint.trim().replaceAll("/+$", "");
    }

    public static boolean isPlamoEndpoint(String endpoint) {
        return norm(endpoint).equalsIgnoreCase(PLAMO_ENDPOINT);
    }

    public static boolean isHyMtEndpoint(String endpoint) {
        String e = norm(endpoint);
        return e.equalsIgnoreCase(HYMT_ENDPOINT_GZ)
                || e.equalsIgnoreCase(HYMT_ENDPOINT_SG);
    }

    public static boolean isLocalEndpoint(String url) {
        if (url == null) return false;
        String u = url.toLowerCase(Locale.ROOT);
        return u.contains("://localhost") || u.contains("://127.")
                || u.contains("://192.168.") || u.contains("://10.")
                || u.matches(".*://172\\.(1[6-9]|2[0-9]|3[01])\\..*");
    }

    /** 依端點＋模型辨識翻譯格式；本地靠模型名含 plamo/hy-mt 辨識。 */
    public static int kindOf(String endpoint, String model) {
        if (isPlamoEndpoint(endpoint)) return KIND_PLAMO_CLOUD;
        if (isHyMtEndpoint(endpoint)) return KIND_HYMT_CLOUD;
        if (isLocalEndpoint(endpoint) && model != null) {
            String m = model.toLowerCase(Locale.ROOT);
            if (m.contains("plamo")) return KIND_PLAMO_LOCAL;
            if (m.contains("hy-mt")) return KIND_HYMT_LOCAL;
        }
        return KIND_GENERIC;
    }

    public static boolean isTextOnlyKind(int kind) {
        return kind == KIND_PLAMO_CLOUD || kind == KIND_HYMT_CLOUD
                || kind == KIND_PLAMO_LOCAL || kind == KIND_HYMT_LOCAL;
    }

    /** 範本旗標是否仍對應目前端點/模型（手改走自動失效）。 */
    public static boolean templateMatches(String templateId,
                                          String endpoint, String model) {
        int kind = kindOf(endpoint, model);
        if (TEMPLATE_PLAMO.equals(templateId))
            return kind == KIND_PLAMO_CLOUD;
        if (TEMPLATE_HYMT.equals(templateId))
            return kind == KIND_HYMT_CLOUD;
        if (TEMPLATE_PLAMO_LOCAL.equals(templateId))
            return kind == KIND_PLAMO_LOCAL;
        if (TEMPLATE_HYMT_LOCAL.equals(templateId))
            return kind == KIND_HYMT_LOCAL;
        return false;
    }

    public static String templateIdForKind(int kind) {
        switch (kind) {
            case KIND_PLAMO_CLOUD: return TEMPLATE_PLAMO;
            case KIND_HYMT_CLOUD: return TEMPLATE_HYMT;
            case KIND_PLAMO_LOCAL: return TEMPLATE_PLAMO_LOCAL;
            case KIND_HYMT_LOCAL: return TEMPLATE_HYMT_LOCAL;
            default: return "";
        }
    }

    /** 同主機才保留舊金鑰，換供應商不把別家金鑰送過去。 */
    public static boolean keepKeyFor(String currentEndpoint,
                                     String newEndpoint) {
        String a = hostOf(currentEndpoint), b = hostOf(newEndpoint);
        return !a.isEmpty() && a.equalsIgnoreCase(b);
    }

    public static String hostOf(String url) {
        if (url == null) return "";
        String u = url.trim();
        int i = u.indexOf("://");
        if (i >= 0) u = u.substring(i + 3);
        int slash = u.indexOf('/');
        if (slash >= 0) u = u.substring(0, slash);
        int colon = u.indexOf(':');
        if (colon >= 0) u = u.substring(0, colon);
        return u;
    }

    /** PLaMo target_lang：繁中 zh-hant（不可 zh-TW）、簡中 zh-hans。 */
    public static String plamoTargetLang(String targetCode) {
        if (targetCode == null) return "zh-hant";
        switch (targetCode) {
            case "zh-TW": return "zh-hant";
            case "zh-CN": return "zh-hans";
            case "yue": return "yue";
            default:
                return targetCode.trim().isEmpty() ? "zh-hant"
                        : targetCode.trim();
        }
    }

    /** Hy-MT3 語言全稱（不用代碼）：繁中寫繁体中文、日文寫日语。 */
    public static String hyMtTargetName(String targetCode) {
        if (targetCode == null) return "繁体中文";
        switch (targetCode) {
            case "zh-TW": return "繁体中文";
            case "zh-CN": return "简体中文";
            case "ja": return "日语";
            case "en": return "英语";
            case "ko": return "韩语";
            case "es": return "西班牙语";
            case "fr": return "法语";
            case "de": return "德语";
            case "vi": return "越南语";
            case "th": return "泰语";
            case "id": return "印度尼西亚语";
            case "ar": return "阿拉伯语";
            case "ru": return "俄语";
            case "yue": return "粤语";
            default: return "繁体中文";
        }
    }

    /** 術語表解析：原神=Genshin，逗號/分號/換行分隔，也支援 =>。 */
    public static List<String[]> parseGlossary(String glossary) {
        List<String[]> out = new ArrayList<>();
        if (glossary == null || glossary.trim().isEmpty()) return out;
        for (String part : glossary.split("[,，;；\\n]")) {
            String p = part.trim();
            if (p.isEmpty()) continue;
            int i = p.indexOf("=>");
            int sepLen = 2;
            if (i < 0) { i = p.indexOf('='); sepLen = 1; }
            if (i <= 0 || i + sepLen >= p.length()) continue;
            String src = p.substring(0, i).trim();
            String dst = p.substring(i + sepLen).trim();
            if (!src.isEmpty() && !dst.isEmpty())
                out.add(new String[]{src, dst});
        }
        return out;
    }

    private static String clean(String s) {
        return s == null ? "" : s.trim();
    }

    /** 組官方格式 request body。context 只供理解、不重翻。 */
    public static JSONObject buildBody(int kind, String model, String text,
                                       String targetCode, String glossary,
                                       String context) throws Exception {
        JSONObject body = new JSONObject();
        body.put("model", clean(model));
        // PLaMo 官方預設 temperature 0；Hy-MT3 官方建議 0.7，
        // 字幕穩定採 0（非官方建議值）。
        body.put("temperature", 0);
        List<String[]> terms = parseGlossary(glossary);
        String ctx = clean(context);
        JSONArray msgs = new JSONArray();
        if (kind == KIND_PLAMO_CLOUD) {
            // 不可 system role；省略 source_lang=自動偵測。
            JSONObject kwargs = new JSONObject();
            kwargs.put("target_lang", plamoTargetLang(targetCode));
            if (!ctx.isEmpty()) kwargs.put("context", ctx);
            if (!terms.isEmpty()) {
                JSONArray g = new JSONArray();
                for (String[] t : terms)
                    g.put(new JSONObject().put("source", t[0])
                            .put("target", t[1]));
                kwargs.put("glossary", g);
            }
            body.put("chat_template_kwargs", kwargs);
            msgs.put(new JSONObject().put("role", "user")
                    .put("content", text == null ? "" : text));
        } else if (kind == KIND_PLAMO_LOCAL) {
            // 本地 GGUF 無法傳 chat_template_kwargs，用 leading system。
            StringBuilder sys = new StringBuilder("[plamo-translate]\n");
            sys.append("target_lang=")
                    .append(plamoTargetLang(targetCode)).append('\n');
            for (String[] t : terms)
                sys.append("glossary=").append(t[0]).append(" => ")
                        .append(t[1]).append('\n');
            if (!ctx.isEmpty())
                sys.append("---\n").append(ctx);
            msgs.put(new JSONObject().put("role", "system")
                    .put("content", sys.toString().trim()));
            msgs.put(new JSONObject().put("role", "user")
                    .put("content", text == null ? "" : text));
        } else {
            // Hy-MT3 官方中文 prompt（雲端/本地相同）。
            msgs.put(new JSONObject().put("role", "user")
                    .put("content", hyMtPrompt(text, targetCode, terms, ctx)));
        }
        body.put("messages", msgs);
        return body;
    }

    public static String hyMtPrompt(String text, String targetCode,
                                    List<String[]> terms, String context) {
        String target = hyMtTargetName(targetCode);
        String src = text == null ? "" : text;
        StringBuilder sb = new StringBuilder();
        if (terms != null && !terms.isEmpty()) {
            sb.append("参考下面的翻译：\n");
            for (String[] t : terms)
                sb.append(t[0]).append(" 翻译成 ").append(t[1]).append('\n');
        }
        String ctx = clean(context);
        if (!ctx.isEmpty()) {
            sb.append("【背景信息】\n").append(ctx).append('\n')
                    .append("请结合背景信息将以下文本翻译为 ")
                    .append(target).append("。\n【待翻译文本】\n")
                    .append(src);
        } else {
            sb.append("将以下文本翻译为 ").append(target)
                    .append("，注意只需要输出翻译后的结果，不要额外解释：\n")
                    .append(src);
        }
        return sb.toString();
    }

    /** 實際引擎白話名稱（設定卡/診斷/狀態共用同一真相）。 */
    public static String engineName(int kind, String endpoint, String model,
                                    boolean keyPresent, boolean cloudOn) {
        String m = clean(model);
        switch (kind) {
            case KIND_PLAMO_CLOUD:
                if (!cloudOn) return "ML Kit 裝置端（PLaMo 範本已套用，雲端未開啟）";
                if (!keyPresent)
                    return "ML Kit 裝置端（PLaMo 範本已套用，未填金鑰）";
                return "PLaMo 3 Translate（" + m + "）";
            case KIND_HYMT_CLOUD:
                if (!cloudOn) return "ML Kit 裝置端（Hy-MT3 範本已套用，雲端未開啟）";
                if (!keyPresent)
                    return "ML Kit 裝置端（Hy-MT3 範本已套用，未填金鑰）";
                return "Hy-MT3（" + m + "／"
                        + (norm(endpoint).equalsIgnoreCase(HYMT_ENDPOINT_SG)
                                ? "新加坡" : "廣州") + "）";
            case KIND_PLAMO_LOCAL:
                return cloudOn ? "本地 PLaMo（電腦後端／" + m + "）"
                        : "ML Kit 裝置端（本地 PLaMo 範本已套用，雲端未開啟）";
            case KIND_HYMT_LOCAL:
                return cloudOn ? "本地 Hy-MT3（電腦後端／" + m + "）"
                        : "ML Kit 裝置端（本地 Hy-MT3 範本已套用，雲端未開啟）";
            default:
                return "";
        }
    }

    /** 備援設定是否退回本地（fallbackIdx 2=只用雲端不退回）。 */
    public static boolean shouldFallbackLocal(int fallbackIdx) {
        return fallbackIdx != 2;
    }

    public static String fallbackNote(int kind, int fallbackIdx) {
        String who = kind == KIND_PLAMO_CLOUD || kind == KIND_PLAMO_LOCAL
                ? "PLaMo" : kind == KIND_HYMT_CLOUD || kind == KIND_HYMT_LOCAL
                ? "Hy-MT3" : "雲端翻譯";
        return shouldFallbackLocal(fallbackIdx)
                ? who + " 失敗，已退回 ML Kit 裝置端。"
                : who + " 失敗，備援設定為不退回本地。";
    }

    /** HTTP 錯誤白話化（不顯示整段 HTML、不含金鑰）。 */
    public static String friendlyHttpError(int kind, int code, String body) {
        boolean hy = kind == KIND_HYMT_CLOUD || kind == KIND_HYMT_LOCAL;
        boolean plamo = kind == KIND_PLAMO_CLOUD || kind == KIND_PLAMO_LOCAL;
        String who = plamo ? "PLaMo" : hy ? "Hy-MT3" : "雲端翻譯";
        if (code == 402 && hy)
            return "HTTP 402：Hy-MT3 模型尚未在騰訊雲控制台開通"
                    + "（或額度不足），已退回 ML Kit。";
        if (code == 401 || code == 403)
            return "HTTP " + code + "：" + who
                    + " 金鑰無效或無權限，請檢查金鑰（遮罩欄位）與節點是否對應，已退回 ML Kit。";
        if (code == 404)
            return "HTTP 404：" + who
                    + " 端點或模型名不存在，請檢查模型名，已退回 ML Kit。";
        if (code == 429)
            return "HTTP 429：" + who
                    + " 請求太頻繁/額度受限，已退回 ML Kit，稍後再試。";
        if (code == 400)
            return "HTTP 400：" + who
                    + " 請求參數或模型不支援，請檢查模型名，已退回 ML Kit。";
        if (code >= 500)
            return "HTTP " + code + "：" + who
                    + " 服務暫時異常，已退回 ML Kit，稍後再試。";
        String b = body == null ? "" : body.trim();
        if (b.startsWith("<")) b = "";
        if (b.length() > 160) b = b.substring(0, 160);
        return "HTTP " + code + (b.isEmpty()
                ? "：" + who + " 請求失敗，已退回 ML Kit。" : "：" + b);
    }

    // ---------- 本地模型目錄（手機不塞 LLM 翻譯，連電腦後端） ----------
    public static final String[] LOCAL_CATALOG = {
        "快速｜PLaMo 3 Translate 0.8B｜0.57GB｜PLaMo Community License｜低階電腦/短句備選｜推估 RAM 約 1.2–1.8GB",
        "快速｜Hy-MT3 1.8B｜1.35GB｜Apache-2.0｜低階電腦/短句｜推估 RAM 約 2–2.8GB",
        "平衡｜PLaMo 3 Translate 2B｜1.81GB｜PLaMo Community License｜記憶體不足時降級｜推估 RAM 約 2.4–3.2GB",
        "品質（推薦）｜PLaMo 3 Translate 8B｜5.28GB｜PLaMo Community License｜日常字幕/聊天｜推估 RAM 約 6–7GB，建議 16GB",
        "品質（推薦）｜Hy-MT3 7B｜5.15GB｜Apache-2.0｜日常字幕/聊天｜推估 RAM 約 5.8–6.8GB，建議 16GB",
        "旗艦｜PLaMo 3 Translate 31B｜19.53GB｜PLaMo Community License｜進階可選｜推估 RAM 約 21–23GB，建議 32GB",
        "旗艦｜Hy-MT3 30B-A3B｜19.50GB｜Apache-2.0｜進階可選｜推估 RAM 約 20–22GB，建議 32GB",
    };
    public static final String LOCAL_CATALOG_NOTE =
            "手機裝置端不塞 LLM 翻譯，本地模型需連電腦本地後端（同 Wi-Fi 區網）。";
    public static final String LOCAL_CATALOG_HINT =
            "小模型短句夠用，但俚語/上下文/專有名詞弱於 8B；權重在電腦下載，App 不打包。";

    public static String localCatalogText() {
        StringBuilder sb = new StringBuilder(LOCAL_CATALOG_NOTE).append('\n');
        for (String row : LOCAL_CATALOG) sb.append(row).append('\n');
        sb.append(LOCAL_CATALOG_HINT);
        return sb.toString();
    }

    /** 本地端點範本：[名稱, 埠, 建議模型名, 範本 id]。IP 使用者填。 */
    public static final String[][] LOCAL_TEMPLATES = {
        {"PLaMo 8B（llama.cpp，電腦）", "8080",
                "plamo-3-translate-8b", TEMPLATE_PLAMO_LOCAL},
        {"PLaMo 8B（Ollama，電腦）", "11434",
                "hf.co/pfnet/plamo-3-translate-8b-GGUF:Q4_K_M",
                TEMPLATE_PLAMO_LOCAL},
        {"Hy-MT3 7B（llama.cpp，電腦）", "8080",
                "hy-mt3-7b", TEMPLATE_HYMT_LOCAL},
        {"Hy-MT3 7B（Ollama，電腦，未實機驗證）", "11434",
                "hf.co/tencent/Hy-MT3-7B-GGUF:Q4_K_M",
                TEMPLATE_HYMT_LOCAL},
    };

    public static String localEndpoint(String host, String port) {
        String h = clean(host);
        if (h.startsWith("http://")) h = h.substring(7);
        if (h.startsWith("https://")) h = h.substring(8);
        int slash = h.indexOf('/');
        if (slash >= 0) h = h.substring(0, slash);
        int colon = h.indexOf(':');
        if (colon >= 0) h = h.substring(0, colon);
        return "http://" + h + ":" + clean(port) + "/v1";
    }
}
