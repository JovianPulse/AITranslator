// whisper.cpp JNI bridge：模型載入 + 16kHz float 音訊辨識。
// 依 whisper.cpp v1.7.x 公開 C API（whisper.h）撰寫。
#include <jni.h>
#include <mutex>
#include <string>
#include "whisper.h"

static whisper_context *g_ctx = nullptr;
static std::string g_model_path;
static std::mutex g_mutex;

extern "C" JNIEXPORT jboolean JNICALL
Java_com_ailivetranslate_app_WhisperNative_init(JNIEnv *env, jclass, jstring modelPath) {
    const char *path = env->GetStringUTFChars(modelPath, nullptr);
    if (!path) return JNI_FALSE;
    std::string p(path);
    env->ReleaseStringUTFChars(modelPath, path);
    std::lock_guard<std::mutex> lock(g_mutex);
    if (g_ctx && g_model_path == p) return JNI_TRUE;
    if (g_ctx) { whisper_free(g_ctx); g_ctx = nullptr; g_model_path.clear(); }
    whisper_context_params cparams = whisper_context_default_params();
    cparams.use_gpu = false;
    cparams.flash_attn = false;
    g_ctx = whisper_init_from_file_with_params(p.c_str(), cparams);
    if (!g_ctx) return JNI_FALSE;
    g_model_path = p;
    return JNI_TRUE;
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
    if (g_ctx) { whisper_free(g_ctx); g_ctx = nullptr; g_model_path.clear(); }
}
