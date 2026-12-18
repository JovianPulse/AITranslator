// whisper.cpp JNI bridge：模型載入 + 16kHz float 音訊辨識。
// 依 whisper.cpp v1.7.5 公開 C API（whisper.h）撰寫。
// v1.6.0：新增 Vulkan probe 與 use_gpu 參數（實驗引擎）。
// ggml-vulkan 需要 Vulkan 1.2；probe 不通過就維持 CPU，不讓
// 不支援的裝置（例 Mali-G57 原廠驅動僅 1.1）走到 GPU 初始化。
#include <jni.h>
#include <mutex>
#include <string>
#include "whisper.h"
#if defined(__ANDROID__)
#include <vulkan/vulkan.h>
#else
#define VK_VERSION_MAJOR(v) (((v) >> 22) & 0x7FU)
#define VK_VERSION_MINOR(v) (((v) >> 12) & 0x3FFU)
#define VK_VERSION_PATCH(v) ((v) & 0xFFFU)
#endif

static whisper_context *g_ctx = nullptr;
static std::string g_model_path;
static bool g_use_gpu = false;
static std::mutex g_mutex;

struct VkProbe {
    bool supported = false;
    uint32_t instance_version = 0;
    uint32_t device_version = 0;
    std::string device_name;
    std::string reason;
};

static VkProbe probe_vulkan() {
    VkProbe r;
#if defined(__ANDROID__)
    uint32_t inst = 0;
    if (vkEnumerateInstanceVersion(&inst) != VK_SUCCESS) {
        r.reason = "vkEnumerateInstanceVersion 失敗";
        return r;
    }
    r.instance_version = inst;
    if (inst < VK_API_VERSION_1_2) {
        r.reason = "Vulkan instance 版本低於 1.2";
        return r;
    }
    VkApplicationInfo app{};
    app.sType = VK_STRUCTURE_TYPE_APPLICATION_INFO;
    app.pApplicationName = "aitranslate-probe";
    app.apiVersion = VK_API_VERSION_1_2;
    VkInstanceCreateInfo ci{};
    ci.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO;
    ci.pApplicationInfo = &app;
    VkInstance instance = VK_NULL_HANDLE;
    if (vkCreateInstance(&ci, nullptr, &instance) != VK_SUCCESS || !instance) {
        r.reason = "vkCreateInstance 失敗";
        return r;
    }
    uint32_t count = 0;
    vkEnumeratePhysicalDevices(instance, &count, nullptr);
    if (count == 0) {
        vkDestroyInstance(instance, nullptr);
        r.reason = "無 Vulkan 實體裝置";
        return r;
    }
    VkPhysicalDevice dev = VK_NULL_HANDLE;
    uint32_t one = 1;
    vkEnumeratePhysicalDevices(instance, &one, &dev);
    VkPhysicalDeviceProperties props{};
    vkGetPhysicalDeviceProperties(dev, &props);
    r.device_version = props.apiVersion;
    r.device_name = props.deviceName;
    VkPhysicalDeviceVulkan11Features f11{};
    f11.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_1_FEATURES;
    VkPhysicalDeviceFeatures2 f2{};
    f2.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2;
    f2.pNext = &f11;
    vkGetPhysicalDeviceFeatures2(dev, &f2);
    vkDestroyInstance(instance, nullptr);
    if (r.device_version < VK_API_VERSION_1_2) {
        r.reason = "GPU 裝置 Vulkan 版本低於 1.2";
        return r;
    }
    if (!f11.storageBuffer16BitAccess) {
        r.reason = "GPU 不支援 16-bit storage（ggml-vulkan 必要）";
        return r;
    }
    r.supported = true;
    r.reason = "支援";
    return r;
#else
    r.reason = "非 Android 平台";
    return r;
#endif
}

static std::string version_str(uint32_t v) {
    return std::to_string(VK_VERSION_MAJOR(v)) + "." + std::to_string(VK_VERSION_MINOR(v))
            + "." + std::to_string(VK_VERSION_PATCH(v));
}

extern "C" JNIEXPORT jstring JNICALL
Java_com_ailivetranslate_app_WhisperNative_vulkanProbe(JNIEnv *env, jclass) {
    VkProbe r = probe_vulkan();
    std::string out = std::string(r.supported ? "supported=1" : "supported=0")
            + " instance=" + version_str(r.instance_version)
            + " device=" + version_str(r.device_version)
            + " name=" + (r.device_name.empty() ? "-" : r.device_name)
            + " reason=" + r.reason;
    return env->NewStringUTF(out.c_str());
}

// 回傳：0=載入失敗，1=CPU，2=Vulkan GPU。
// useGpu=true 但 probe 不通過或 GPU 初始化失敗時自動 fallback CPU。
extern "C" JNIEXPORT jint JNICALL
Java_com_ailivetranslate_app_WhisperNative_init(JNIEnv *env, jclass,
        jstring modelPath, jboolean useGpu) {
    const char *path = env->GetStringUTFChars(modelPath, nullptr);
    if (!path) return 0;
    std::string p(path);
    env->ReleaseStringUTFChars(modelPath, path);
    std::lock_guard<std::mutex> lock(g_mutex);
    bool want_gpu = useGpu == JNI_TRUE && probe_vulkan().supported;
    if (g_ctx && g_model_path == p && g_use_gpu == want_gpu) return want_gpu ? 2 : 1;
    if (g_ctx) { whisper_free(g_ctx); g_ctx = nullptr; g_model_path.clear(); g_use_gpu = false; }
    whisper_context_params cparams = whisper_context_default_params();
    cparams.use_gpu = want_gpu;
    cparams.gpu_device = 0;
    cparams.flash_attn = false;
    g_ctx = whisper_init_from_file_with_params(p.c_str(), cparams);
    if (!g_ctx && want_gpu) {
        // GPU 初始化失敗：退回 CPU 再試一次，不讓實驗引擎變成無字幕
        cparams.use_gpu = false;
        want_gpu = false;
        g_ctx = whisper_init_from_file_with_params(p.c_str(), cparams);
    }
    if (!g_ctx) return 0;
    g_model_path = p;
    g_use_gpu = want_gpu;
    return want_gpu ? 2 : 1;
}

extern "C" JNIEXPORT jstring JNICALL
Java_com_ailivetranslate_app_WhisperNative_transcribe(JNIEnv *env, jclass,
        jfloatArray samples, jstring language, jint nThreads) {
    std::lock_guard<std::mutex> lock(g_mutex);
    if (!g_ctx) return nullptr;
    jsize n = env->GetArrayLength(samples);
    if (n <= 0) return nullptr;
    jfloat *data = env->GetFloatArrayElements(samples, nullptr);
    if (!data) return nullptr;
    const char *lang = env->GetStringUTFChars(language, nullptr);
    std::string langStr = lang ? lang : "auto";
    if (lang) env->ReleaseStringUTFChars(language, lang);

    whisper_full_params params = whisper_full_default_params(WHISPER_SAMPLING_GREEDY);
    params.n_threads = nThreads > 0 ? nThreads : 4;
    params.translate = false;
    params.no_timestamps = true;
    params.single_segment = false;
    params.print_progress = false;
    params.print_realtime = false;
    params.print_timestamps = false;
    params.print_special = false;
    params.suppress_blank = true;
    params.suppress_nst = true;
    params.temperature = 0.0f;
    // 即時字幕延遲優化：關閉 temperature fallback（預設 0.2 會在低信心時
    // 以多個溫度重跑解碼，是單塊逾時 >15 秒的主因之一），只跑一次 greedy。
    params.temperature_inc = 0.0f;
    // v1.5.12 幻覺門檻（OpenAI Whisper 預設值）：無語音/低信心段落不輸出，
    // 避免音樂與停頓段產生重複迴圈文；max_tokens 限制單塊失控生成長度。
    params.no_speech_thold = 0.6f;
    params.logprob_thold = -1.0f;
    params.entropy_thold = 2.4f;
    params.max_tokens = 80;
    // Whisper encoder 預設處理完整 30 秒 mel（audio_ctx=1500），短音訊塊也
    // 付全額成本；依實際塊長縮小 audio_ctx（50/秒，加 1 秒餘裕、上限 1500），
    // 4.5 秒塊約降到 275，encoder 成本大幅下降。
    int audioCtx = (int) (n / 16000.0 * 50) + 50;
    if (audioCtx < 128) audioCtx = 128;
    if (audioCtx > 1500) audioCtx = 1500;
    params.audio_ctx = audioCtx;
    params.language = langStr.c_str();
    // v1.5.4 修正根因：detect_language=true 在 whisper.cpp 是「只偵測語言就
    // return 0、不轉錄」（src/whisper.cpp），auto 預設下每塊回傳 0 段 0 字。
    // language="auto" 本身就會自動偵測後繼續轉錄，detect_language 必須 false。
    params.detect_language = false;
    params.no_context = true; // 每塊獨立，避免跨塊上下文污染

    int rc = whisper_full(g_ctx, params, data, (int)n);
    env->ReleaseFloatArrayElements(samples, data, JNI_ABORT);
    if (rc != 0) return nullptr;

    std::string text;
    int nseg = whisper_full_n_segments(g_ctx);
    int kept = 0;
    for (int i = 0; i < nseg; i++) {
        // 無語音機率過高的段落多半是幻覺，直接丟棄不送翻譯
        if (whisper_full_get_segment_no_speech_prob(g_ctx, i) > 0.6f) continue;
        const char *seg = whisper_full_get_segment_text(g_ctx, i);
        if (seg) { text += seg; kept++; }
    }
    nseg = kept;
    int langId = whisper_full_lang_id(g_ctx);
    const char *langCode = langId >= 0 ? whisper_lang_str(langId) : "";
    std::string out = std::string(langCode ? langCode : "") + "\t"
            + std::to_string(nseg) + "\t" + text;
    return env->NewStringUTF(out.c_str());
}

extern "C" JNIEXPORT void JNICALL
Java_com_ailivetranslate_app_WhisperNative_release(JNIEnv *, jclass) {
    std::lock_guard<std::mutex> lock(g_mutex);
    if (g_ctx) { whisper_free(g_ctx); g_ctx = nullptr; g_model_path.clear(); g_use_gpu = false; }
}
