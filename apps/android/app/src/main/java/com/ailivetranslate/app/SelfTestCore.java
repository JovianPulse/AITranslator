package com.ailivetranslate.app;

import java.util.Locale;

// v1.6.23 一鍵本地模型自我測試純邏輯（無 Android 相依，JVM 測試可驗）。
// 測試音為自製合成語音（Piper TTS；日文 kokoro 語音資料集 CC0、
// 中文 chaowen 語音資料集 CC0），16kHz 單聲道 s16le PCM 內建 assets，
// 已知答案如下。建置環境以 sherpa-onnx 實跑 SenseVoice 驗證兩句皆
// 逐字辨識正確；真機判定仍以使用者裝置結果為準。
public final class SelfTestCore {
    private SelfTestCore() {}

    public static final String JA_EXPECTED = "こんにちは、今日はいい天気ですね。";
    public static final String ZH_EXPECTED = "你好，今天天气很好，我们一起去公园吧。";
    public static final String EXPECTED_JA = JA_EXPECTED;
    public static final String EXPECTED_ZH = ZH_EXPECTED;
    public static final int TRANSLATE_UNSET = 0;
    public static final int TRANSLATE_OK = 1;
    public static final int TRANSLATE_FAIL = 2;
    public static final int TRANSLATE_NOT_RUN = 0;
    public static final String JA_ASSET = "selftest_ja.pcm";
    public static final String ZH_ASSET = "selftest_zh.pcm";
    public static final int SAMPLE_RATE = 16000;
    // 辨識通過門檻：正規化後編輯距離相似度。建置環境實跑三引擎：
    // SenseVoice 日/中逐字正確、Moonshine 日文近逐字（きょう/今日）、
    // Zipformer 中文逐字、日文部分辨識（相似度約 0.53，串流模型較弱）。
    // 自我測試驗的是管線通不通而非準確率排名，故門檻 0.50 並逐句顯示
    // 相似度；整句聽錯/空白/幻覺文相似度遠低於此。
    public static final double PASS_SIMILARITY = 0.50;

    public static final int VERDICT_ALL_PASS = 1;
    public static final int VERDICT_RECOGNIZE_PASS_TRANSLATE_FAIL = 2;
    public static final int VERDICT_RECOGNIZE_FAIL = 3;
    public static final int VERDICT_NOT_READY = 4;
    public static final int VERDICT_CANCELLED = 5;
    public static final int VERDICT_BUSY = 6;
    // 翻譯未設定不誤判模型故障：辨識通過但翻譯步驟跳過明示。
    public static final int VERDICT_RECOGNIZE_PASS_TRANSLATE_UNSET = 7;

    /** 正規化：去 sherpa 標籤、標點、空白、全半形差異，只留文字本體比對。 */
    public static String normalize(String text) {
        if (text == null) return "";
        String t = text.replaceAll("<\\|[^|]*\\|>", "")
                .replaceAll("<[^>]*>", "")
                .toLowerCase(Locale.ROOT);
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < t.length(); i++) {
            char c = t.charAt(i);
            if (Character.isLetterOrDigit(c)) sb.append(c);
        }
        return sb.toString();
    }

    /** 編輯距離相似度 0..1（1＝正規化後完全相同）。 */
    public static double similarity(String expected, String actual) {
        String a = normalize(expected), b = normalize(actual);
        if (a.isEmpty() && b.isEmpty()) return 1.0;
        if (a.isEmpty() || b.isEmpty()) return 0.0;
        int[][] dp = new int[a.length() + 1][b.length() + 1];
        for (int i = 0; i <= a.length(); i++) dp[i][0] = i;
        for (int j = 0; j <= b.length(); j++) dp[0][j] = j;
        for (int i = 1; i <= a.length(); i++) {
            for (int j = 1; j <= b.length(); j++) {
                int cost = a.charAt(i - 1) == b.charAt(j - 1) ? 0 : 1;
                dp[i][j] = Math.min(Math.min(dp[i - 1][j] + 1,
                        dp[i][j - 1] + 1), dp[i - 1][j - 1] + cost);
            }
        }
        int dist = dp[a.length()][b.length()];
        return 1.0 - (double) dist / Math.max(a.length(), b.length());
    }

    public static boolean recognizePass(String expected, String actual) {
        if (actual == null || normalize(actual).isEmpty()) return false;
        return similarity(expected, actual) >= PASS_SIMILARITY;
    }

    /**
     * 總判定。translateState：0 未執行/未設定、1 通過、2 失敗。
     * 模型未就緒優先於一切（引導下載，不判故障）。
     */
    public static int verdict(boolean modelReady, boolean recognizePass,
                              int translateState) {
        if (!modelReady) return VERDICT_NOT_READY;
        if (!recognizePass) return VERDICT_RECOGNIZE_FAIL;
        if (translateState == 1) return VERDICT_ALL_PASS;
        if (translateState == 2)
            return VERDICT_RECOGNIZE_PASS_TRANSLATE_FAIL;
        return VERDICT_RECOGNIZE_PASS_TRANSLATE_UNSET;
    }

    public static String verdictText(int verdict) {
        switch (verdict) {
            case VERDICT_ALL_PASS:
                return "全部通過：本地模型辨識與翻譯都正常。";
            case VERDICT_RECOGNIZE_PASS_TRANSLATE_FAIL:
                return "辨識通過、翻譯失敗：本地語音模型正常，問題在翻譯步驟"
                        + "（見下方翻譯步驟說明），不是模型故障。";
            case VERDICT_RECOGNIZE_FAIL:
                return "辨識失敗：本地模型載入或辨識結果與已知答案不符，"
                        + "見下方步驟說明。";
            case VERDICT_NOT_READY:
                return "模型未就緒：尚未下載完成，先下載後再測試"
                        + "（這不是故障）。";
            case VERDICT_CANCELLED:
                return "已取消自我測試。";
            case VERDICT_BUSY:
                return "辨識進行中：先停止目前翻譯再做自我測試，"
                        + "避免兩個辨識互相干擾。";
            case VERDICT_RECOGNIZE_PASS_TRANSLATE_UNSET:
                return "辨識通過：本地語音模型正常。翻譯未設定/未執行，"
                        + "不判定翻譯（不是模型故障）。";
            default:
                return "自我測試未完成。";
        }
    }
}
