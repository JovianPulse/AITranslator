package com.ailivetranslate.app;

// whisper.cpp JNI 介面（原生庫 libwhisper_jni.so，含 whisper.cpp + ggml）。
// 模型檔（ggml-tiny/base/small.bin）由 App 首次使用時下載到私有目錄，不打包進 APK。
public final class WhisperNative {
    private static boolean loaded = false;
    private static String loadError = "";

    static {
        try {
            System.loadLibrary("whisper_jni");
            loaded = true;
        } catch (Throwable t) {
            loadError = String.valueOf(t.getMessage());
        }
    }

    private WhisperNative() {}

    public static boolean isLoaded() { return loaded; }
    public static String loadError() { return loadError; }

    // 載入模型（同模型重複呼叫直接成功；換模型會釋放舊 context 重新載入）。
    // useGpu=true 為 Vulkan 實驗路徑：probe 不通過或 GPU 初始化失敗
    // 自動 fallback CPU。回傳 0=失敗、1=CPU、2=Vulkan GPU。
    public static native int init(String modelPath, boolean useGpu);
    // Vulkan 支援探測：回傳 supported=0/1 instance=x.y.z device=x.y.z
    // name=... reason=...（ggml-vulkan 需要 Vulkan 1.2）
    public static native String vulkanProbe();
    // 辨識 16kHz mono float 音訊；language 為 whisper 代碼（en/ja/ko/zh…）或 "auto"。
    // 回傳 "偵測語言代碼\t段數\t辨識文字"；失敗回傳 null。
    public static native String transcribe(float[] samples, String language, int nThreads);
    public static native void release();
}
