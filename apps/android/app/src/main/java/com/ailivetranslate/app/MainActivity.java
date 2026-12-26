package com.ailivetranslate.app;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.ActivityManager;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.provider.MediaStore;
import android.provider.Settings;
import android.content.ContentValues;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.MediaPlayer;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import android.media.AudioPlaybackCaptureConfiguration;
import android.media.projection.MediaProjection;
import android.media.projection.MediaProjectionManager;
import android.os.Build;
import android.os.StatFs;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.speech.RecognitionListener;
import android.speech.tts.TextToSpeech;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.text.Editable;
import android.text.InputType;
import android.text.Layout;
import android.text.Spannable;
import android.text.SpannableStringBuilder;
import android.text.style.ForegroundColorSpan;
import android.text.style.RelativeSizeSpan;
import android.text.style.StyleSpan;
import android.text.TextWatcher;
import android.util.Base64;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.AdapterView;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import android.widget.Toast;
import android.widget.VideoView;

import androidx.core.content.FileProvider;

import com.google.mlkit.common.model.DownloadConditions;
import com.google.mlkit.vision.common.InputImage;
import com.google.mlkit.vision.text.TextRecognition;
import com.google.mlkit.vision.text.TextRecognizer;
import com.google.mlkit.vision.text.chinese.ChineseTextRecognizerOptions;
import com.google.mlkit.vision.text.japanese.JapaneseTextRecognizerOptions;
import com.google.mlkit.vision.text.korean.KoreanTextRecognizerOptions;
import com.google.mlkit.vision.text.latin.TextRecognizerOptions;
import com.k2fsa.sherpa.onnx.EndpointConfig;
import com.k2fsa.sherpa.onnx.EndpointRule;
import com.k2fsa.sherpa.onnx.FeatureConfig;
import com.k2fsa.sherpa.onnx.OfflineModelConfig;
import com.k2fsa.sherpa.onnx.OfflineMoonshineModelConfig;
import com.k2fsa.sherpa.onnx.OfflineRecognizer;
import com.k2fsa.sherpa.onnx.OfflineRecognizerConfig;
import com.k2fsa.sherpa.onnx.OfflineRecognizerResult;
import com.k2fsa.sherpa.onnx.OfflineSenseVoiceModelConfig;
import com.k2fsa.sherpa.onnx.OfflineStream;
import com.k2fsa.sherpa.onnx.OnlineModelConfig;
import com.k2fsa.sherpa.onnx.OnlineRecognizer;
import com.k2fsa.sherpa.onnx.OnlineRecognizerConfig;
import com.k2fsa.sherpa.onnx.OnlineRecognizerResult;
import com.k2fsa.sherpa.onnx.OnlineStream;
import com.k2fsa.sherpa.onnx.OnlineTransducerModelConfig;
import com.google.mlkit.nl.translate.TranslateLanguage;
import com.google.mlkit.nl.translate.Translation;
import com.google.mlkit.nl.translate.Translator;
import com.google.mlkit.nl.translate.TranslatorOptions;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.RandomAccessFile;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

// 愛翻譯（AI 翻譯）Android App（原 AI 直播自動翻譯，v1.5.9 改名，功能邏輯不變）
// v1.5 新模式「內部音訊（推薦）」設為預設：MediaProjection 擷取本 App 播放音訊
//   （AudioPlaybackCaptureConfiguration，USAGE_MEDIA/GAME/UNKNOWN，前景服務
//   mediaProjection 類型），不用麥克風、不搶音訊焦點，解決 v1.4 辨識服務搶焦點
//   中斷播放問題。v1.6.3 起裝置辨識只用 sherpa-onnx 三引擎（SenseVoice
//   預設／Moonshine Base JA／Streaming Zipformer 八語，皆 CPU）；Whisper 與
//   Vulkan 已移除（Vulkan 僅 whisper.cpp 可用、裝置多不支援），舊模型檔
//   一次性清理。
//   16kHz 切塊＋VAD 跳靜音，原文→ML Kit 翻譯繁中疊加。狀態列顯示每塊
//   辨識耗時與是否落後（耗時>音訊長度）。效能模式省電/平衡/效能
//   對應辨識執行緒 2/4/6（不超過裝置核心數）。
// 三種模式：
//  1) 裝置端（預設，免後端免金鑰）：Android 原生 SpeechRecognizer 麥克風辨識
//     （辨識服務由裝置提供，可能走網路如 Google 服務，不宣稱完全離線）
//     + ML Kit Translate 裝置端翻譯（語言模型首次使用需下載，約 30MB/語言，
//     下載後在裝置上翻譯）。目標繁中對應 ML Kit 代碼 "zh"（中文模型，
//     輸出可能偏簡體用字）。
//  2) 本地版串流（不用麥克風）：呼叫 Windows 本地版
//     /api/extension/stream/* 端點，本地版抓串流音訊辨識翻譯，App 輪詢字幕。
//  3) 麥克風→後端（既有）：麥克風切塊送使用者自備後端（本地版區網或
//     OpenAI 相容端點）。
// v1.4：修復裝置端辨識時播放被中斷——App 先以 MAY_DUCK 取得音訊焦點且
//   willPauseWhenDucked=false，焦點變化不暫停播放；WebView/HLS 播放守護
//   每秒檢查，非使用者暫停時自動 play() 恢復並計數顯示；辨識重啟間隔拉長
//   減少頻繁搶焦點。仍反覆中斷時引導改用本地版串流（不用麥克風）。
// 誠實邊界：本 App 不能直接連 Muse（空間無公開 API）；不能擷取其他 App 的音訊。
public class MainActivity extends Activity {
    private static final String[] LANG_CODES = {"zh-TW","zh-CN","en","ja","ko","es","fr","de","vi","th","id","ar","ru","yue"};
    private static final String[] LANG_NAMES = {"繁體中文","簡體中文","English","日本語","한국어","español","français","Deutsch","tiếng Việt","ภาษาไทย","Bahasa Indonesia","العربية","Русский","粵語"};
    private static final String[] BACKENDS = {"未設定（不會產生字幕）","Windows 本地版（區網）","OpenAI 相容端點（自備金鑰）"};
    // v1.6.3 模式分三種：內部音訊／麥克風／本地後端串流。麥克風再分
    // 裝置端辨識與後端 STT 兩種收音翻譯方式（micSub）。內部常數沿用舊值
    // 相容既有啟停邏輯，mode() 由 modeGroup+micSub 推導。
    private static final String[] MODE_GROUPS = {"內部音訊（推薦）","麥克風","本地後端串流"};
    private static final String[] MIC_SUBS = {"裝置端辨識（免設定）","後端 STT（自備後端）"};
    private static final String[] MODES = {"內部音訊（推薦）","麥克風・裝置端辨識","本地後端串流","麥克風・後端 STT"};
    private static final int MODE_INTERNAL = 0, MODE_DEVICE = 1, MODE_STREAM = 2, MODE_BACKEND = 3;
    // v1.6.3：Whisper（CPU/Vulkan）全部移除，只留三個 CPU ONNX 引擎，
    // 預設 SenseVoice。舊 engineIdx（0 Whisper CPU、1 Vulkan、2 SenseVoice、
    // 3 Moonshine、4 Zipformer）在 onCreate 一次性遷移到新索引。
    private static final String[] ENGINE_NAMES = {
        "SenseVoice（預設，中/英/日/韓/粵）",
        "Moonshine（僅日文）",
        "Zipformer 八語（串流）"};
    private static final int ENGINE_SENSEVOICE = 0, ENGINE_MOONSHINE = 1, ENGINE_ZIPFORMER = 2;
    private static final String[] MIC_SENS_NAMES = {"低（吵雜環境，少誤觸）","標準（預設）","高（小聲也收）"};
    private static final double[] MIC_SENS_RMS = {900, 450, 180};

    // ONNX 模型目錄（sherpa-onnx）：模型不進 APK/repo，App 內逐檔下載，
    // 逐檔驗 exact bytes＋SHA-256。來源一律釘 HF revision，避免上游更新
    // 造成 hash 不符。SenseVoice 本機檔名維持 v1.6.0 初版，已下載者免重下。
    private static final class ModelFile {
        final String remote, local, sha256; final long bytes;
        ModelFile(String remote, String local, long bytes, String sha256) {
            this.remote = remote; this.local = local; this.bytes = bytes; this.sha256 = sha256;
        }
    }
    private static final class ModelPack {
        final int engine; final String id, name, shortName, baseUrl, langs, license, note;
        final ModelFile[] files;
        ModelPack(int engine, String id, String name, String shortName, String baseUrl,
                  String langs, String license, String note, ModelFile... files) {
            this.engine = engine; this.id = id; this.name = name; this.shortName = shortName;
            this.baseUrl = baseUrl; this.langs = langs; this.license = license;
            this.note = note; this.files = files;
        }
        long totalBytes() { long t = 0; for (ModelFile f : files) t += f.bytes; return t; }
        String sizeText() { return String.format("%.1fMiB", totalBytes() / 1048576.0); }
    }
    private static final ModelPack[] ONNX_PACKS = {
        new ModelPack(ENGINE_SENSEVOICE, "sensevoice", "SenseVoiceSmall int8", "SenseVoice",
            "https://huggingface.co/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17"
                + "/resolve/2365baeacb507f821a0c8120fcee3d484dba7a07/",
            "中/英/日/韓/粵（可自動偵測）",
            "模型 SenseVoiceSmall by FunASR/FunAudioLLM（FunASR Model Open Source License）",
            "整句辨識。",
            new ModelFile("model.int8.onnx", "sensevoice-model.int8.onnx", 239233841L,
                "c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51"),
            new ModelFile("tokens.txt", "sensevoice-tokens.txt", 315894L,
                "f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc")),
        new ModelPack(ENGINE_MOONSHINE, "moonshine-base-ja", "Moonshine Base JA（quantized）",
            "Moonshine",
            "https://huggingface.co/csukuangfj2/sherpa-onnx-moonshine-base-ja-quantized-2026-02-27"
                + "/resolve/cf95fc9c3a55a240892c80c501e80b35603d20bc/",
            "僅日文（來源選自動時假設日文）",
            "Powered by Moonshine AI。Moonshine 非英文模型為 Moonshine Community License（非商業授權，不是 MIT），LICENSE 隨模型下載保存",
            "僅日文。",
            new ModelFile("encoder_model.ort", "moonshine-base-ja-encoder.ort", 31326816L,
                "3230cafb84d5f08800e60de6f932aad7c69c649a37fa6997fe04fe25f808b56b"),
            new ModelFile("decoder_model_merged.ort", "moonshine-base-ja-decoder-merged.ort",
                109424424L,
                "35a522052d2d8695d0dd2870666f088d633111e08cfbed0418f61c4122b4ba25"),
            new ModelFile("tokens.txt", "moonshine-base-ja-tokens.txt", 549350L,
                "2870d843e14c1e187bf1913a521562a63b53933814bd7f2145120468f494a049"),
            new ModelFile("LICENSE", "moonshine-base-ja-LICENSE.txt", 13344L,
                "6148d7574a6554b7379b633cfd4c4fe5840c3f548d13bc83e00b52dc6fa00abd")),
        new ModelPack(ENGINE_ZIPFORMER, "zipformer8", "Streaming Zipformer 八語 int8",
            "Zipformer",
            "https://huggingface.co/csukuangfj/sherpa-onnx-streaming-zipformer-ar_en_id_ja_ru_th_vi_zh-2025-02-10"
                + "/resolve/c6726c1147387ad2a11148b33973135d92a55e6c/",
            "阿/英/印尼/日/俄/泰/越/中（須明確選來源語言，不自動切換）",
            "模型 PengChengStarling（Apache-2.0），套件 sherpa-onnx（Apache-2.0）",
            "真串流字幕，模型較大。",
            new ModelFile("encoder-epoch-75-avg-11-chunk-16-left-128.int8.onnx",
                "zipformer8-encoder.int8.onnx", 296583597L,
                "f9001ed7a9e46d0294438c1a30cd7c72d1cc4bdd4e7880edbcda36f67081e32e"),
            new ModelFile("decoder-epoch-75-avg-11-chunk-16-left-128.onnx",
                "zipformer8-decoder.onnx", 33837085L,
                "7ebc63f34b21c8efb4a41a5a2eee7fe1448829ce0230ecc5369e67fc14d90d48"),
            new ModelFile("joiner-epoch-75-avg-11-chunk-16-left-128.int8.onnx",
                "zipformer8-joiner.int8.onnx", 8257421L,
                "db88e3172323551abaa99b91b18fb422a27ea4a834fd0db10389f9478816f917"),
            new ModelFile("tokens.txt", "zipformer8-tokens.txt", 195244L,
                "784f24950f6bcce1b0021035632dd60fd4617ecd8ca0581ab57d7b39d77ba5ab")),
    };
    // Zipformer decoder 語言標籤修補：sherpa-onnx 無 lang API，decoder 初始
    // context 硬編 blank(0)。原 decoder 圖中 Clip(min=0) 把 -1/0 夾到 0 再
    // Gather embedding；把該 int64 常數（offset 159，hash 鎖定下位置固定）
    // 改為語言 token id，即等效注入語言標籤（-1 仍被遮罩歸零）。修補前驗
    // 原檔 SHA-256，修補後驗下表 SHA-256，不符絕不使用。索引＝語言 token id。
    private static final long ZIPFORMER_DECODER_CLIP_OFFSET = 159L;
    private static final String[] ZIPFORMER_PATCHED_DECODER_SHA256 = {
        "", "",
        "23d59480b57345d1015a183d861321cde4826d3e48d10f777166a992dc2f6b70", // zh=2
        "9ad590e5e16b44dbf5900c139b18b925f5bf5cdbfe1f4c2a4a4ccad3f1da2235", // en=3
        "e347e81d7792b04f0b46c05f7a05db7019f00ae10b07a2fb4fb011278618daf7", // vi=4
        "53bd2e9d2815e7b1413512eaf4bdebd769e96992f36cce1922049464bc4a2e1c", // ru=5
        "6be848e628dd93a0bb3de722023a18b1a7943597ae609e7b8aee22c4329670d4", // ja=6
        "fb591a0073127e09d881f772b81c2cfdedc979dc9d8115e923a75c78297c1b1a", // ar=7
        "35a8257966c5f7774c397ea3313d5229131ecadf875240f734f9b8073baec6b9", // th=8
        "92bd3380b091c0e6d487b00edb4454cf6af97ed739a7e8835927905c91c52151", // id=9
    };
    private static final String[] PERF_NAMES = {"省電（2 執行緒）","平衡（4 執行緒）","效能（6 執行緒）"};
    private static final int[] PERF_THREADS = {2, 4, 6};
    // v1.6.7 雲端/本地模型設定：供應商範本只填位址，不填金鑰、不改模型名。
    // Ollama/LM Studio 的 192.168.1.10 是範例電腦 IP，須改成自己電腦的區網 IP
    // （手機的 localhost 是手機自己，不是電腦）。
    private static final String[] PROVIDER_NAMES = {
        "OpenAI 相容通用（api.openai.com）","OpenRouter（openrouter.ai）",
        "Ollama 本地端點（電腦區網，免金鑰）","LM Studio 本地端點（電腦區網，免金鑰）",
        // v1.6.19 一鍵範本（非預設、使用者主動套用才啟用）：只設翻譯端點與
        // 模型，OCR/圖文視覺可選同步，不改 STT，免金鑰不填假金鑰。
        BilibiliCore.INDEX_TEMPLATE_NAME,
        // v1.6.27 一鍵範本（非預設）：只設②文字翻譯，不改①辨識/OCR，
        // 金鑰使用者自填遮罩保存，純文字模型圖文只翻 OCR 後文字。
        "PLaMo 3 Translate（雲端，需金鑰）",
        "Hy-MT3 騰訊混元（雲端，需金鑰）",
        "本地翻譯模型（電腦 llama.cpp/Ollama，區網）"};
    private static final String[] PROVIDER_URLS = {
        "https://api.openai.com/v1","https://openrouter.ai/api/v1",
        "http://192.168.1.10:11434/v1","http://192.168.1.10:1234/v1",
        BilibiliCore.INDEX_ENDPOINT,
        TranslateTemplatesCore.PLAMO_ENDPOINT,
        TranslateTemplatesCore.HYMT_ENDPOINT_SG,
        "http://192.168.1.10:8080/v1"};
    private static final int PROVIDER_INDEX = 4;
    private static final int PROVIDER_PLAMO = 5;
    private static final int PROVIDER_HYMT = 6;
    private static final int PROVIDER_LOCAL_TR = 7;
    private static final String[] FALLBACK_NAMES = {
        "雲端優先，失敗→本地（預設）","本地優先，失敗→雲端","只用雲端，失敗顯示錯誤（不退回本地）"};
    private static final String[] TIMEOUT_NAMES = {"逾時 10 秒","逾時 30 秒（預設）","逾時 60 秒","逾時 120 秒"};
    private static final int[] TIMEOUT_SECS = {10,30,60,120};
    private static final String[] RETRY_NAMES = {"不重試","失敗重試 1 次（預設）","失敗重試 2 次","失敗重試 3 次"};
    private static final String[] TEMP_NAMES = {"溫度 0（最穩定）","溫度 0.2（預設，翻譯推薦）","溫度 0.5","溫度 0.8（較活潑）"};
    private static final double[] TEMP_VALS = {0.0,0.2,0.5,0.8};
    private static final int REQ_PROJECTION = 2;
    // 來源語言：辨識用 BCP-47 標籤（"" = 自動/裝置預設），BASE 為翻譯/後端用代碼
    private static final String[] SRC_TAGS = {"","en-US","ja-JP","ko-KR","zh-TW","zh-CN","es-ES","fr-FR","de-DE","vi-VN","th-TH","id-ID","ar-SA","ru-RU","yue-HK"};
    private static final String[] SRC_BASE = {"auto","en","ja","ko","zh-TW","zh-CN","es","fr","de","vi","th","id","ar","ru","yue"};
    private static final String[] SRC_NAMES = {"自動（裝置預設語言）","English","日本語","한국어","中文（繁體）","中文（簡體）","español","français","Deutsch","tiếng Việt","ภาษาไทย","Bahasa Indonesia","العربية","Русский","粵語"};

    private SharedPreferences prefs;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final ExecutorService net = Executors.newFixedThreadPool(2);
    private boolean uiReady = false;

    private WebView web;
    // v1.5.8 全螢幕：自製容器搬移整個播放舞台（播放器+字幕一起放大）
    private FrameLayout stage;
    private LinearLayout stageParent;
    private int stageIndex = -1;
    private ViewGroup.LayoutParams stageLpSaved;
    private Button fullscreenBtn;
    private Button flipBtn; // v1.6.23 全螢幕翻面
    private Button subtitleToggleBtn, subtitleToggleBtn2, subtitleToggleBtn3;
    // v1.6.24 我方控制移出播放器四角：一般態在播放器下方控制列，
    // 全螢幕集中頂部中央列，播放器 CC/齒輪/標題/底部控制都不被壓住。
    private LinearLayout playerControlRow, playerSettingsPanel,
            fullscreenControlBar, playerSpeedRow;
    private Button playerSettingsBtn, playerCcBtn, playerMuteBtn,
            playerQualityOpenBtn;
    private TextView playerSettingsStatus, playerVolumeLabel,
            playerQualityLabel;
    private MediaPlayer hlsPlayer;
    private boolean playerCcOn = true;
    private boolean subtitleVisible = true;
    private FrameLayout fullscreenContainer;
    private View customView;
    private WebChromeClient.CustomViewCallback customCallback;
    private boolean isFullscreen = false;
    private int prevOrientation = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED;
    private String currentUrl = "";
    private VideoView video;
    private TextView subtitle, status, micInfo;
    private ProgressBar volumeBar;
    private EditText urlInput;
    private Spinner modeSpinner, micSubSpinner, sourceSpinner, langSpinner, backendSpinner;
    private Spinner micSensSpinner;
    private LinearLayout internalSection, micSection, streamSection, sharedSection;
    private TextView modeHint, micPermInfo, streamInfo, hardwareInfo, readyInfo, diagSummary, recInfo;
    private TextView onnxSummary, stepsView;
    // v1.6.23 一鍵本地模型自我測試
    private Button selfTestBtn, selfTestCancelBtn;
    private TextView selfTestResult;
    private volatile boolean selfTestRunning = false;
    private volatile boolean selfTestCancel = false;
    // v1.6.23 登入進行中狀態（防死按鈕：重複按有即時回饋）
    private volatile boolean googleLoginInProgress = false;
    private volatile boolean twitchLoginInProgress = false;
    private volatile String googleLoginUrl = "";
    private volatile java.net.ServerSocket googleLoginServer;
    private TextView biliQrStatus;
    // v1.6.25 更新檢查＋下載（GitHub Releases，免帳號免金鑰）
    private TextView updateInfo;
    private Button updateCheckBtn, updateInstallBtn;
    private Spinner updateChannelSpinner;
    private volatile boolean updateChecking = false;
    private volatile boolean updateRecheckPending = false;
    private volatile boolean updateDownloading = false;
    private volatile boolean updateDownloadCancel = false;
    private Button[] featureBtns;
    private Button recBtn;
    private LinearLayout voiceSection, textSection;
    // v1.6.8：影片專屬欄位（直播連結/播放器/翻譯方式/主按鈕等）只在影片功能顯示，
    // 對話/語音/畫面文字不需直播連結，進入時不應看到連結欄位或貼連結步驟。
    private final ArrayList<View> videoOnlyViews = new ArrayList<>();
    // v1.6.17：語音辨識模型相關 UI（推薦卡/下載/音量/診斷）只供影片/對話/語音；
    // 畫面/截圖/文字走 OCR＋翻譯，不顯示，避免誤以為圖文用語音模型。
    private final ArrayList<View> speechModelViews = new ArrayList<>();
    private TextView voiceResult, textResult;
    // v1.6.18：圖文 OCR 引擎選擇（ML Kit 預設／PP-OCRv6 small 進階／雲端視覺）
    private Spinner ocrEngineSpinner;
    private TextView ocrEngineInfo, ocrDiagInfo;
    private Button ocrDownloadBtn, ocrDeleteBtn;
    private ProgressBar ocrProgressBar;
    private volatile boolean ocrDownloading = false;
    private volatile boolean ocrDownloadCancel = false;
    private Uri pendingOcrUri = null;
    private static final String[] OCR_ENGINE_NAMES = {
            "ML Kit OCR（預設，離線，免下載）",
            "PP-OCRv6 small（進階離線，約 30MB）",
            "雲端視覺模型（需設定，圖片送雲端）"};
    // v1.6.6 對話翻譯（雙語面對面）：上下兩區、各自按鈕說話
    private LinearLayout convSection, convTopPanel, convBottomPanel;
    private Spinner convLangA, convLangB;
    private Button convBtnA, convBtnB, voiceSingleBtn, voiceConvBtn;
    private TextView convTitleA, convTitleB, convResultA, convResultB, convHistory, convInfo;
    private CheckBox convTtsBox, convRotateBox;
    private volatile int convRecordingSide = -1; // 0=A 1=B
    private volatile boolean convStop = false;
    private int convPendingSide = -1;
    private OfflineRecognizer convRecognizer;
    private String convRecognizerLang = "";
    private final HashMap<String, Translator> convTranslators = new HashMap<>();
    private TextToSpeech convTts;
    private boolean convTtsReady = false;
    private EditText textInput;
    private int featureIdx = 0;
    private LinearLayout advancedSection;
    private ScrollView mainScroll;
    private int subtitleBgIdx = 1; private boolean subtitleTop = false;
    private Spinner perfSpinner, engineSpinner;
    private final TextView[] onnxInfoViews = new TextView[ONNX_PACKS.length];
    private CheckBox bilingualBox;
    private EditText fLocalUrl, fLocalToken, fSttEndpoint, fSttModel, fSttKey,
            fTrEndpoint, fTrModel, fTrKey, fOcrEndpoint, fOcrModel, fOcrKey, fSettingsJson;
    private Spinner providerSpinner, fallbackSpinner, timeoutSpinner, retrySpinner, tempSpinner;
    private CheckBox cloudBox, cloudStreamBox;
    private final CheckBox[] cloudFeatBoxes = new CheckBox[4];
    private TextView cloudDiagInfo, localSvcInfo, settingsInfo;
    // v1.6.22 ②文字翻譯 B站 AI 翻譯卡片（設定區直接可見，不藏進階）
    private TextView indexCardInfo;
    private Button indexEnableBtn, indexDisableBtn;
    // v1.6.27 PLaMo/Hy-MT3/本地目錄卡（②文字翻譯）
    private TextView translateTemplateInfo;
    private Button translateTemplateDisableBtn;
    private EditText fGlossary;
    private CheckBox refineBox;
    private Button unusedDeleteBtn;
    private boolean loadingSettings = false;
    private Button micBtn;
    private float fontSize = 20f;

    // 麥克風→後端模式狀態
    private volatile boolean recording = false;
    private Thread recThread;
    private int chunkCount = 0;
    private long lastChunkMs = 0;

    // 裝置端模式狀態
    private SpeechRecognizer recognizer;
    private volatile boolean deviceActive = false;
    private int deviceErrorStreak = 0;
    private int deviceFinalCount = 0;
    private Translator translator;
    private String translatorPair = "";   // 目前 Translator 的 src->tgt（ML Kit 代碼）
    private String modelReadyPair = "";   // 已確認模型下載完成的 pair
    private String modelDownloadingPair = "";
    private String pendingFinalText = null; // 模型下載中先排隊的最新一句
    private long pendingFinalAt = 0;

    // 本地版串流模式狀態
    private volatile boolean streamActive = false;
    private String streamSessionId = "";
    private long streamSince = 0;
    private int streamGeneration = 0;
    private int streamFailures = 0;
    private int streamLineCount = 0;

    // 播放守護（v1.4）：辨識服務搶音訊焦點時自動恢復播放
    private AudioManager audioManager;
    private AudioFocusRequest focusRequest;
    private boolean focusHeld = false;
    private int playbackResumeCount = 0;
    private boolean hlsStarted = false;
    private boolean guardRunning = false;
    private final Runnable playbackGuardRunnable = new Runnable() {
        @Override public void run() {
            if (!deviceActive && !recording && !internalActive) { guardRunning = false; return; }
            checkPlaybackOnce();
            ui.postDelayed(this, 1000);
        }
    };

    private int pendingStartMode = -1; // 等麥克風權限核准後要啟動的模式

    // 內部音訊模式狀態
    private volatile boolean internalActive = false;
    private volatile boolean modelDownloading = false;
    private MediaProjection projection;
    private AudioRecord captureRecord;
    private Thread captureThread;
    private final LinkedBlockingQueue<float[]> chunkQueue = new LinkedBlockingQueue<>(1);
    private final LinkedBlockingQueue<long[]> chunkTimeQueue = new LinkedBlockingQueue<>(1); // 每塊 [語音開始, 切塊送出] 時間，算總延遲
    // Streaming Zipformer 真串流幀佇列（100ms/幀，容量 80 幀＝8 秒緩衝）
    private static final class AudioFrame {
        final float[] samples; final long capturedAt; final boolean speech, reset;
        AudioFrame(float[] samples, long capturedAt, boolean speech, boolean reset) {
            this.samples = samples; this.capturedAt = capturedAt;
            this.speech = speech; this.reset = reset;
        }
    }
    private final LinkedBlockingQueue<AudioFrame> streamQueue = new LinkedBlockingQueue<>(80);
    private volatile int sessionGeneration = 0; // 擷取管線世代
    private volatile int recognizeGeneration = 0; // 辨識管線世代（設定變更自動重啟用）
    private volatile String sessionSourceBase = "auto";
    private Runnable pendingDownloadReady = null;
    private volatile String downloadingPackId = "";
    private Thread recognizeThread;
    private int internalChunkCount = 0;
    private int internalLagStreak = 0;
    private int sessionThreads = 2;
    private String sessionModel = "";
    private String migrationNotice = "";
    private int sessionEngine = ENGINE_SENSEVOICE;
    private volatile boolean sessionCloudStt = false; // 雲端辨識（免下載本地模型）
    private volatile long diagLastChunkMs = -1; // 最近一塊/批辨識耗時（A/B 對照）
    private volatile double diagLastRtf = -1; // 辨識耗時/音訊長度，>1 跟不上直播
    private volatile int diagPartialCount = 0, diagFinalCount = 0, diagDroppedFrames = 0;
    // v1.5.3 診斷與降載狀態（字幕零產出/播放卡住排查，狀態列即時顯示）
    private volatile double diagRms = 0, diagMaxRms = 0, diagCapturedSec = 0, diagSpeechSec = 0;
    private volatile int diagSentChunks = 0, diagDroppedChunks = 0, diagSkippedChunks = 0;
    private volatile int diagLastChars = -1, diagTotalChars = 0;
    private volatile boolean diagDegraded = false;
    private volatile String diagEngineState = "未啟動";
    private volatile String diagMlkitState = "未啟動";
    private volatile String diagLastError = "無";
    private volatile boolean diagSilenceWarned = false;
    private volatile int diagCaptureRate = 0, diagCaptureChannels = 0, diagLastSegments = -1;
    private volatile int diagTranslateTimeouts = 0, diagRecognizeTimeouts = 0;
    private volatile int diagFilteredChunks = 0; // v1.5.12 重複/幻覺過濾塊數
    private volatile long chunkStartedAt = 0;
    private volatile double chunkAudioSec = 0;
    private volatile boolean chunkTimedOut = false;
    private volatile long diagLastLatencyMs = -1; // 語音開始擷取→譯文字幕顯示
    // v1.6.20 斷句管線：停頓 0.8 秒/最大 7 秒定稿、碎片合併、partial 先顯示
    private final SubtitlePipeline.Segmenter segmenter =
            new SubtitlePipeline.Segmenter();
    private volatile String diagSegmentInfo = "斷句：等待語音";
    private volatile boolean segmentTickScheduled = false;
    private volatile int segmentTickGen = 0;
    // v1.6.21 管線各段耗時診斷（毫秒，-1 尚無）：切塊等待（語音
    // 開始→切塊送出）／佇列等待（送出→辨識開始）／辨識／斷句等待
    // ／翻譯／顯示等待（最短停留排隊）。截圖即可定位延遲在哪一段。
    private volatile long diagStageChunkMs = -1, diagStageQueueMs = -1;
    private volatile long diagStageSegmentMs = -1;
    private volatile long diagStageTranslateMs = -1;
    private volatile long diagStageDisplayMs = -1;
    // v1.6.21 翻譯快取（ML Kit 重複句/partial 與定稿同文直接命中）
    private final java.util.LinkedHashMap<String, String> translateCache =
            new java.util.LinkedHashMap<String, String>(64, 0.75f, true) {
                @Override protected boolean removeEldestEntry(
                        java.util.Map.Entry<String, String> e) {
                    return size() > 200;
                }
            };
    private long lastProvisionalAt = 0;
    private String lastProvisionalText = "";
    private volatile boolean lastShownPartial = false;
    // 字幕雲端翻譯專用單執行緒：依句序翻譯，且不被聊天/搜尋/精修
    // 批次占用的 net 執行緒池擋住；精修維持 net 背景跑不擋快速軌。
    private final ExecutorService subtitleNet =
            Executors.newSingleThreadExecutor();
    private long lastSubtitleShownAt = 0;
    private int subtitleShowSeq = 0;
    private String pendingSubtitleText = null;
    private int hlsLastPos = -1, hlsStallChecks = 0;

    private static String stageMs(long ms) {
        return ms < 0 ? "尚無" : ms + "ms";
    }
    private String diagLine() {
        return "診斷｜擷取音量 RMS " + (int) diagRms + "（最高 " + (int) diagMaxRms + "）"
                + "｜已擷取 " + String.format("%.0f", diagCapturedSec) + " 秒（語音 "
                + String.format("%.0f", diagSpeechSec) + " 秒）"
                + "｜送辨識 " + diagSentChunks + (sessionEngine == ENGINE_ZIPFORMER ? " 幀" : " 塊")
                + "（丟舊 " + diagDroppedChunks
                + "、降載跳過 " + diagSkippedChunks + "）"
                + "｜格式 " + (diagCaptureRate > 0
                        ? diagCaptureRate + "Hz/" + diagCaptureChannels + "ch→16000Hz/1ch" : "未擷取")
                + "｜辨識回傳 " + (diagLastChars < 0 ? "尚無" : diagLastChars + " 字")
                + "（最近 " + (diagLastSegments < 0 ? "尚無" : diagLastSegments + " 段") + "）"
                + "（累計 " + diagTotalChars + " 字）"
                + "｜分類：CPU（ONNX）"
                + "｜引擎：" + ENGINE_NAMES[sessionEngine]
                + "｜模型：" + sessionModel
                + "｜來源 " + sessionSourceBase
                + "｜每塊/批辨識 " + (diagLastChunkMs < 0 ? "尚無" : diagLastChunkMs + "ms")
                + "（RTF " + (diagLastRtf < 0 ? "尚無" : String.format("%.2f", diagLastRtf)) + "）"
                + (sessionEngine == ENGINE_ZIPFORMER
                        ? "｜partial " + diagPartialCount + " 次｜final " + diagFinalCount
                                + " 句｜丟幀 " + diagDroppedFrames : "")
                + "｜引擎狀態：" + diagEngineState
                + "｜ML Kit：" + diagMlkitState
                + "｜翻譯逾時跳句 " + diagTranslateTimeouts + " 次"
                + "｜辨識逾時 " + diagRecognizeTimeouts + " 次"
                + "｜過濾重複/幻覺 " + diagFilteredChunks + " 塊"
                + "｜" + diagSegmentInfo
                + "｜管線耗時 切塊等待 " + stageMs(diagStageChunkMs)
                + "／佇列 " + stageMs(diagStageQueueMs)
                + "／辨識 " + stageMs(diagLastChunkMs)
                + "／斷句等待 " + stageMs(diagStageSegmentMs)
                + "／翻譯 " + stageMs(diagStageTranslateMs)
                + "／顯示等待 " + stageMs(diagStageDisplayMs)
                + "｜總延遲估計 " + (diagLastLatencyMs < 0 ? "尚無" : String.format("%.1f", diagLastLatencyMs / 1000.0) + " 秒")
                + "｜播放恢復 " + playbackResumeCount + " 次"
                + (diagDegraded ? "｜已降載保播放" : "")
                + "｜最近錯誤：" + diagLastError;
    }
    private final Runnable deviceRestartRunnable = () -> { if (deviceActive) beginListening(); };

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        prefs = getSharedPreferences("settings", MODE_PRIVATE);
        fontSize = prefs.getFloat("fontSize", 20f);
        subtitleVisible = prefs.getBoolean("subtitleVisible", true);
        // v1.5 模式遷移：舊版 mode 0/1/2（裝置/串流/後端）對應新版 1/2/3，
        // 並把預設切到新模式「內部音訊（推薦）」（只做一次）
        // v1.5.3：播放卡住修復，效能預設改省電 2 執行緒（只強制一次，之後尊重使用者選擇）
        if (!prefs.getBoolean("v153PerfMigrated", false)) {
            prefs.edit().putInt("perfIdx", 0)
                    .putBoolean("v153PerfMigrated", true).apply();
        }
        if (!prefs.getBoolean("v15ModeMigrated", false)) {
            prefs.edit().putInt("mode", MODE_INTERNAL)
                    .putBoolean("v15ModeMigrated", true).apply();
        }
        // v1.6.3：Whisper 全部移除。舊引擎設定遷移（Whisper CPU/Vulkan 與
        // 舊 SenseVoice 索引 -> SenseVoice，Moonshine/Zipformer 對應新索引）
        // 並明示；舊 Whisper 模型檔（tiny/base/small）一次性清理顯示容量。
        if (!prefs.getBoolean("v163WhisperRemoved", false)) {
            int oldEngine = prefs.getInt("engineIdx", 0);
            int srcIdx0 = prefs.getInt("sourceLangIdx", 0);
            String srcBase0 = srcIdx0 >= 0 && srcIdx0 < SRC_BASE.length
                    ? SRC_BASE[srcIdx0] : "auto";
            int byLang = recommendedEngineFor(srcBase0);
            int newEngine = oldEngine == 3 ? ENGINE_MOONSHINE
                    : oldEngine == 4 ? ENGINE_ZIPFORMER
                    : byLang >= 0 ? byLang : ENGINE_SENSEVOICE;
            long freed = 0;
            for (String old : new String[]{"ggml-tiny-q5_1.bin", "ggml-base-q5_1.bin",
                    "ggml-small-q5_1.bin", "ggml-tiny-q5_1.bin.part",
                    "ggml-base-q5_1.bin.part", "ggml-small-q5_1.bin.part"}) {
                File f = new File(getFilesDir(), old);
                if (f.exists()) { freed += f.length(); f.delete(); }
            }
            prefs.edit().putInt("engineIdx", newEngine)
                    .remove("whisperModelIdx")
                    .putBoolean("v163WhisperRemoved", true).apply();
            if (oldEngine <= 1 || freed > 0) {
                migrationNotice = "Whisper 與 Vulkan 已移除（Vulkan 僅 Whisper 可用、"
                        + "多數裝置不支援），依來源語言辨識引擎已改為 "
                        + ENGINE_NAMES[newEngine]
                        + (byLang < 0 && oldEngine <= 1
                                ? "（目前來源語言手機端無引擎，建議改本地後端串流）" : "")
                        + (freed > 0 ? "，已清理舊 Whisper 模型檔約 "
                                + (freed / 1024 / 1024) + "MB" : "") + "。";
            }
        }
        // v1.6.3 模式分組遷移：舊 mode 0/1/2/3 -> modeGroup/micSub
        if (!prefs.getBoolean("v163ModeGroups", false)) {
            int oldMode = prefs.getInt("mode", MODE_INTERNAL);
            int group = oldMode == MODE_STREAM ? 2 : (oldMode == MODE_INTERNAL ? 0 : 1);
            int sub = oldMode == MODE_BACKEND ? 1 : 0;
            prefs.edit().putInt("modeGroup", group).putInt("micSub", sub)
                    .putBoolean("v163ModeGroups", true)
                            .putBoolean("v167VideoInternal", true).apply();
        }
        // v1.6.7：影片翻譯預設內部音訊。麥克風會搶音訊焦點干擾影片播放，
        // 只用於語音/對話翻譯；舊設定若停在麥克風，遷移回內部音訊並明示。
        // 之後使用者在影片功能手動選麥克風會記錄意圖（videoMicIntentional）
        // 並警告，不再被自動改掉。
        if (!prefs.getBoolean("v167VideoInternal", false)) {
            boolean wasMic = prefs.getInt("modeGroup", 0) == 1;
            prefs.edit().putBoolean("v167VideoInternal", true)
                    .putBoolean("videoMicIntentional", false)
                    .putInt("modeGroup", wasMic ? 0 : prefs.getInt("modeGroup", 0))
                    .apply();
            if (wasMic) migrationNotice += "影片翻譯已由麥克風改回內部音訊"
                    + "（麥克風會干擾影片播放，只用於語音/對話翻譯）。";
        }
        buildUi();
        loadSettingsIntoUi();
        updateMainButton();
        ui.post(() -> uiReady = true);
        // v1.6.25 啟動查一次更新：背景執行、不擋首屏；只有有新版才提示，
        // 查不到/已是最新不彈窗（設定區「版本與更新」可看狀態與手動檢查）。
        checkForUpdates(false);
        if (featureIdx != 0) {
            // 還原到對話/語音/畫面文字時不顯示貼連結指示（selectFeature 已設好狀態）
            if (!SpeechRecognizer.isRecognitionAvailable(this)) {
                micInfo.setText("此裝置無辨識服務，請改本地串流或後端模式。");
            }
            return;
        }
        int m = mode();
        if (m == MODE_INTERNAL) {
            setStatus("內部音訊（推薦）：貼連結播放後按開始翻譯，允許擷取授權即可。"
                    + migrationNotice);
        } else if (m == MODE_DEVICE) {
            setStatus("裝置端：不要戴耳機、音量開大，貼連結播放後按開始翻譯。");
        } else if (m == MODE_STREAM) {
            setStatus("本地串流：填電腦位址/token 後按開始翻譯。" + migrationNotice);
        } else {
            setStatus("麥克風→後端模式：貼上直播連結播放；麥克風翻譯需先在下方設定後端。");
        }
        if (!SpeechRecognizer.isRecognitionAvailable(this)) {
            micInfo.setText("此裝置無辨識服務，請改本地串流或後端模式。");
        }
    }

    private static final String MOBILE_UA =
            "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
            + "(KHTML, like Gecko) Chrome/120.0.6099.43 Mobile Safari/537.36";
    // 桌面 UA 相容模式（使用者 2026-12-21 同意）：僅用於 Bilibili 官方
    // 嵌入播放器/官方影片頁載入（Mobile UA 載桌面 player.html 會回錯誤
    // 片、官方頁會被導向行動版/App 牆）。YouTube/Twitch/HLS 一律行動 UA。
    private static final String DESKTOP_UA =
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            + "(KHTML, like Gecko) Chrome/120.0.6099.43 Safari/537.36";
    private void setWebDesktopUa(boolean desktop) {
        if (web != null)
            web.getSettings().setUserAgentString(desktop ? DESKTOP_UA : MOBILE_UA);
    }

    private int modeGroup() {
        int g = prefs.getInt("modeGroup", 0);
        return (g >= 0 && g <= 2) ? g : 0;
    }
    private int micSub() { return prefs.getInt("micSub", 0) == 1 ? 1 : 0; }
    private int mode() {
        int g = modeGroup();
        if (g == 0) return MODE_INTERNAL;
        if (g == 2) return MODE_STREAM;
        return micSub() == 1 ? MODE_BACKEND : MODE_DEVICE;
    }
    private int perfIdx() {
        int i = prefs.getInt("perfIdx", 0);
        return (i >= 0 && i < PERF_NAMES.length) ? i : 0;
    }
    private int engineIdx() {
        int i = prefs.getInt("engineIdx", ENGINE_SENSEVOICE);
        return (i >= 0 && i < ENGINE_NAMES.length) ? i : ENGINE_SENSEVOICE;
    }
    // SenseVoice 支援語言對應；null = 不支援（西/法/德/越/泰/印尼）
    private String senseVoiceLang() {
        String base = sourceBase();
        if ("auto".equals(base)) return "auto";
        if (base.startsWith("zh")) return "zh";
        if ("en".equals(base) || "ja".equals(base) || "ko".equals(base) || "yue".equals(base)) return base;
        return null;
    }
    private ModelPack packForEngine(int engine) {
        for (ModelPack pack : ONNX_PACKS) if (pack.engine == engine) return pack;
        return null;
    }
    private File onnxLocalFile(ModelFile f) { return new File(getFilesDir(), f.local); }
    private File onnxLocalFile(ModelPack pack, String local) {
        for (ModelFile f : pack.files) if (f.local.equals(local)) return onnxLocalFile(f);
        return new File(getFilesDir(), local);
    }
    private boolean modelPackReady(ModelPack pack) {
        for (ModelFile f : pack.files) {
            File local = onnxLocalFile(f);
            if (!local.exists() || local.length() != f.bytes) return false;
        }
        return true;
    }
    private boolean deleteModelPack(ModelPack pack) {
        boolean ok = true;
        for (ModelFile f : pack.files) {
            File local = onnxLocalFile(f);
            File part = new File(getFilesDir(), f.local + ".part");
            if (local.exists() && !local.delete()) ok = false;
            if (part.exists() && !part.delete()) ok = false;
        }
        if (pack.engine == ENGINE_ZIPFORMER) {
            for (int id = 2; id <= 9; id++) {
                File patched = zipformerPatchedDecoderFile(id);
                if (patched.exists() && !patched.delete()) ok = false;
            }
        }
        return ok;
    }
    // Zipformer 語言 token id（tokens.txt：<ZH>2 <EN>3 <VI>4 <RU>5 <JA>6
    // <AR>7 <TH>8 <ID>9）；-1 = 不支援或 auto（須明確選來源語言）
    private int zipformerLangId(String base) {
        if (base.startsWith("zh")) return 2;
        switch (base) {
            case "en": return 3;
            case "vi": return 4;
            case "ru": return 5;
            case "ja": return 6;
            case "ar": return 7;
            case "th": return 8;
            case "id": return 9;
            default: return -1;
        }
    }
    private File zipformerPatchedDecoderFile(int langId) {
        return new File(getFilesDir(), "zipformer8-decoder-lang" + langId + ".onnx");
    }
    // 引擎語言閘門：null = 可啟動，否則回傳誠實拒絕訊息
    // 語系×引擎支援矩陣（單一真相來源，推薦/閘門/對話共用）：
    // SenseVoice=中/英/日/韓/粵(+auto)；Moonshine=僅日文；
    // Zipformer=阿/英/印尼/日/俄/泰/越/中（須明確語言）。其餘無引擎。
    private boolean engineSupports(int engine, String base) {
        if (engine == ENGINE_SENSEVOICE)
            return "auto".equals(base) || base.startsWith("zh") || "en".equals(base)
                    || "ja".equals(base) || "ko".equals(base) || "yue".equals(base);
        if (engine == ENGINE_MOONSHINE) return "ja".equals(base);
        if (engine == ENGINE_ZIPFORMER) return zipformerLangId(base) >= 0;
        return false;
    }
    // 語系→建議引擎：必須完全適用；-1=手機端無引擎，引導本地後端。
    // 日文：Moonshine 日文專用且較小優先；若 SenseVoice 已下載而 Moonshine
    // 未下載，用已下載的 SenseVoice 免再下載；都不選較重的 Zipformer。
    // 英/中：SenseVoice 優先於較重的 Zipformer。阿/俄/泰/越/印尼僅 Zipformer。
    private int[] engineCandidatesFor(String base) {
        switch (base) {
            case "ja": return new int[]{ENGINE_MOONSHINE, ENGINE_SENSEVOICE};
            case "ar": case "ru": case "th": case "vi": case "id":
                return new int[]{ENGINE_ZIPFORMER};
            case "auto": case "ko": case "yue":
                return new int[]{ENGINE_SENSEVOICE};
            case "en": return new int[]{ENGINE_SENSEVOICE, ENGINE_ZIPFORMER};
            default:
                return base.startsWith("zh")
                    ? new int[]{ENGINE_SENSEVOICE, ENGINE_ZIPFORMER} : new int[0];
        }
    }
    private int recommendedEngineFor(String base) {
        int[] cand = engineCandidatesFor(base);
        if (cand.length == 0) return -1;
        // 已下載的完全適用模型優先沿用，不讓使用者默默再下載第二個
        for (int e : cand) if (modelPackReady(packForEngine(e))) return e;
        return cand[0];
    }
    private String recommendationReason(String base) {
        int rec = recommendedEngineFor(base);
        if (rec < 0) return "此語系手機無引擎，改本地後端。";
        String name = packForEngine(rec).shortName;
        if ("ja".equals(base))
            return rec == ENGINE_MOONSHINE
                ? "日文推薦 Moonshine（較小）。"
                : "日文用已下載的 SenseVoice。";
        if (rec == ENGINE_ZIPFORMER)
            return "此語系僅 Zipformer（較重）。";
        if ("auto".equals(base))
            return "自動偵測用 SenseVoice。";
        return "推薦 " + name + "。";
    }
    private String engineLanguageError(int engine) {
        String base = sourceBase();
        if (engineSupports(engine, base)) return null;
        int rec = recommendedEngineFor(base);
        return packForEngine(engine).shortName + " 不支援此語言。"
                + (rec >= 0 ? "改用 " + packForEngine(rec).shortName + "。" : "改本地後端。");
    }
    private String modeName() { return MODES[mode()]; }
    private String sourceTag() { return SRC_TAGS[sourceSpinner.getSelectedItemPosition()]; }
    private String sourceBase() { return SRC_BASE[sourceSpinner.getSelectedItemPosition()]; }

    // v1.5.2 介面美化：現代深色風配色（與 Icon 深藍底＋亮青前景一致）
    private static final int C_BG = 0xFF0B1226;        // 主背景深藍
    private static final int C_CARD = 0xFF16233F;      // 卡片/輸入框
    private static final int C_CARD2 = 0xFF1E2F52;     // 次要按鈕
    private static final int C_STROKE = 0xFF2A3E66;    // 邊框
    private static final int C_TEXT = 0xFFF1F5F9;      // 主文字
    private static final int C_MUTED = 0xFF9FB0CC;     // 次要文字
    private static final int C_ACCENT = 0xFF14B8A6;    // 亮青主色
    private static final int C_ACCENT_D = 0xFF0F766E;

    private GradientDrawable rounded(int fill, int radiusDp, int stroke, int strokeDp) {
        GradientDrawable g = new GradientDrawable();
        g.setShape(GradientDrawable.RECTANGLE);
        g.setColor(fill);
        g.setCornerRadius(dp(radiusDp));
        if (strokeDp > 0) g.setStroke(dp(strokeDp), stroke);
        return g;
    }
    private void stylePrimary(Button b) {
        GradientDrawable g = new GradientDrawable(
                GradientDrawable.Orientation.LEFT_RIGHT,
                new int[]{C_ACCENT, C_ACCENT_D});
        g.setCornerRadius(dp(14));
        b.setBackground(g);
        b.setTextColor(Color.WHITE);
        b.setTypeface(Typeface.DEFAULT_BOLD);
    }
    private TextView label(String s) {
        TextView t = new TextView(this); t.setText(s); t.setTextSize(13);
        t.setTextColor(C_ACCENT); t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setPadding(dp(2), dp(18), 0, dp(6)); return t;
    }
    private EditText field(String hint, boolean secret) {
        EditText e = new EditText(this); e.setHint(hint); e.setSingleLine(true);
        e.setTextSize(15); e.setTextColor(C_TEXT); e.setHintTextColor(C_MUTED);
        e.setBackground(rounded(C_CARD, 14, C_STROKE, 1));
        e.setPadding(dp(14), dp(12), dp(14), dp(12));
        e.setMinHeight(dp(52));
        if (secret) e.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        return e;
    }
    private Button btn(String s) {
        Button x = new Button(this); x.setText(s); x.setTextSize(14);
        x.setTextColor(C_TEXT); x.setAllCaps(false);
        x.setBackground(rounded(C_CARD2, 14, C_STROKE, 1));
        x.setPadding(dp(14), dp(10), dp(14), dp(10));
        x.setMinHeight(dp(52));
        x.setStateListAnimator(null);
        return x;
    }
    private Spinner spinner(String[] items) {
        Spinner s = new Spinner(this);
        s.setBackground(rounded(C_CARD, 14, C_STROKE, 1));
        s.setPadding(dp(6), dp(4), dp(6), dp(4));
        s.setMinimumHeight(dp(52));
        s.setAdapter(new ArrayAdapter<String>(this,
                android.R.layout.simple_spinner_dropdown_item, items) {
            private TextView style(TextView t, boolean drop) {
                t.setTextColor(C_TEXT); t.setTextSize(15);
                t.setPadding(dp(12), dp(drop ? 14 : 10), dp(12), dp(drop ? 14 : 10));
                if (drop) t.setBackgroundColor(C_CARD);
                return t;
            }
            @Override public View getView(int pos, View cv, ViewGroup parent) {
                return style((TextView) super.getView(pos, cv, parent), false);
            }
            @Override public View getDropDownView(int pos, View cv, ViewGroup parent) {
                return style((TextView) super.getDropDownView(pos, cv, parent), true);
            }
        });
        return s;
    }

    private TextView infoText() {
        TextView t = new TextView(this); t.setTextSize(14);
        t.setTextColor(C_MUTED); t.setLineSpacing(0, 1.35f);
        t.setPadding(dp(2), dp(6), dp(2), dp(4)); return t;
    }
    private LinearLayout section(LinearLayout root) {
        LinearLayout sec = new LinearLayout(this);
        sec.setOrientation(LinearLayout.VERTICAL);
        root.addView(sec);
        return sec;
    }
    private String modeNextStep() {
        int g = modeGroup();
        if (g == 0) return "下一步：確認引擎模型已下載，貼連結播放後按開始，允許擷取授權。";
        if (g == 2) return "下一步：填本地版位址與 token，按測試連線，成功後按開始。";
        return micSub() == 1
                ? "下一步：選後端並填位址/金鑰，測試連線後按開始，允許麥克風權限。"
                : "下一步：不要戴耳機、音量開大，按開始並允許麥克風權限。";
    }
    private void updateModeSections() {
        if (internalSection == null) return;
        int g = modeGroup();
        internalSection.setVisibility(g == 0 ? View.VISIBLE : View.GONE);
        micSection.setVisibility(g == 1 ? View.VISIBLE : View.GONE);
        streamSection.setVisibility(g == 2 || (g == 1 && micSub() == 1
                && prefs.getInt("backend", 0) == 1) ? View.VISIBLE : View.GONE);
        boolean micBackend = g == 1 && micSub() == 1;
        // micSection 子項：6 後端標題、7 後端選單（v1.6.7 起雲端欄位獨立成區）
        for (int i = 6; i < micSection.getChildCount(); i++)
            micSection.getChildAt(i).setVisibility(micBackend ? View.VISIBLE : View.GONE);
        modeHint.setText(g == 0
                ? "擷取播放聲音辨識，不用麥克風。"
                : g == 2
                ? "電腦辨識翻譯，手機看字幕。"
                : micSub() == 1
                ? "麥克風送後端辨識（需先設定）。"
                : "麥克風＋裝置辨識，免設定。"
                + (g == 1 && featureIdx == 0
                    ? "\n⚠ 麥克風會干擾播放，建議改內部音訊。"
                    : g == 0
                    ? ""
                    : ""));
        boolean micGranted = checkSelfPermission(Manifest.permission.RECORD_AUDIO)
                == PackageManager.PERMISSION_GRANTED;
        micPermInfo.setText("麥克風權限：" + (micGranted ? "已允許" : "未允許（按開始時會跳出詢問）")
                + "｜辨識服務：" + (SpeechRecognizer.isRecognitionAvailable(this)
                        ? "可用" : "此裝置不可用，請改後端方式或本地串流"));
        updateHardwareInfo();
    }
    // 硬體檢測：實際查詢裝置規格與 Vulkan 版本，不寫死型號結論
    private int vulkanVersionCode() {
        PackageManager pm = getPackageManager();
        int[] vers = {0x403000, 0x402000, 0x401000, 0x400000};
        for (int v : vers)
            if (pm.hasSystemFeature("android.hardware.vulkan.version", v)) return v;
        return 0;
    }
    private String vulkanVersionText() {
        switch (vulkanVersionCode()) {
            case 0x403000: return "1.3";
            case 0x402000: return "1.2";
            case 0x401000: return "1.1";
            case 0x400000: return "1.0";
            default: return "不支援";
        }
    }
    private long totalRamMb() {
        ActivityManager am = (ActivityManager) getSystemService(Context.ACTIVITY_SERVICE);
        ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
        if (am != null) am.getMemoryInfo(mi);
        return mi.totalMem / 1048576;
    }
    // 裝置分級：預設路徑以大部分裝置能跑的 CPU ONNX int8 為準，
    // 不依賴 Vulkan/NPU/旗艦晶片；Dimensity 700 級為入門/主流基準。
    private String deviceTier() {
        long ram = totalRamMb();
        int cores = Runtime.getRuntime().availableProcessors();
        if (ram < 4096 || cores < 6) return "入門";
        if (ram >= 8192 && cores >= 8) return "旗艦";
        return "主流";
    }
    private int suggestedPerfIdx() {
        int cores = Runtime.getRuntime().availableProcessors();
        return (cores >= 8 && totalRamMb() >= 6144) ? 1 : 0;
    }
    private int suggestedEngine() { return recommendedEngineFor(sourceBase()); }
    private void updateHardwareInfo() {
        if (hardwareInfo == null) return;
        int cores = Runtime.getRuntime().availableProcessors();
        long ramMb = totalRamMb();
        long freeMb = 0;
        try { freeMb = new StatFs(getFilesDir().getAbsolutePath()).getAvailableBytes() / 1048576; }
        catch (Exception ignored) {}
        int vk = vulkanVersionCode();
        String txt = "裝置：" + Build.MANUFACTURER + " " + Build.MODEL
                + "｜Android " + Build.VERSION.RELEASE + "（API " + Build.VERSION.SDK_INT + "）"
                + "\nCPU 核心：" + cores + "｜RAM 約 " + ramMb + "MB｜可用儲存約 " + freeMb + "MB"
                + "｜裝置分級：" + deviceTier()
                + "（CPU 辨識）"
                + ("旗艦".equals(deviceTier())
                        ? ""
                        : "\nZipformer 較重，建議先用 SenseVoice/Moonshine。")
                + "\nGPU／Vulkan：" + vulkanVersionText()
                + (vk >= 0x402000
                        ? "（不使用 GPU）"
                        : "（不使用 GPU）")
                + (suggestedEngine() >= 0
                        ? "\n建議：引擎 " + ENGINE_NAMES[suggestedEngine()]
                        : "\n建議：改本地後端")
                + "；執行緒 " + PERF_THREADS[suggestedPerfIdx()];
        hardwareInfo.setText(txt);
    }
    private void applyHardwareSuggestion() {
        int engine = suggestedEngine();
        int perf = suggestedPerfIdx();
        if (engine < 0) {
            prefs.edit().putInt("perfIdx", perf).apply();
            perfSpinner.setSelection(perf);
            setStatus("此語言手機無引擎，改本地後端。");
            return;
        }
        prefs.edit().putInt("engineIdx", engine).putInt("perfIdx", perf).apply();
        engineSpinner.setSelection(engine);
        perfSpinner.setSelection(perf);
        updateOnnxInfo(); updateHardwareInfo();
        if (internalActive) restartInternalRecognizer("硬體建議已套用");
        else setStatus("已套用建議：" + ENGINE_NAMES[engine] + "。");
    }

    private void updateReadyInfo() {
        if (readyInfo == null) return;
        ui.post(() -> {
            String url = urlInput == null ? "" : urlInput.getText().toString().trim();
            boolean hasUrl = !url.isEmpty() || !currentUrl.isEmpty();
            StringBuilder sb = new StringBuilder();
            if (featureIdx != 0) {
                // 對話/語音/畫面文字不用直播連結，不顯示貼連結步驟
                readyInfo.setText("");
            } else {
            sb.append(hasUrl ? "✓ 連結已貼上" : "先貼上直播連結（或按「貼上」）");
            int m = mode();
            if (m == MODE_INTERNAL) {
                ModelPack pack = packForEngine(engineIdx());
                // v1.6.20 分清兩步：①語音轉文字 ②文字翻譯
                sb.append("\n① 語音轉文字（辨識）：");
                if (modelPackReady(pack))
                    sb.append(pack.shortName).append(" 本地模型已就緒");
                else if (cloudSttReady())
                    sb.append("雲端辨識 STT（")
                            .append(hostOf(prefs.getString("sttEndpoint", "")))
                            .append("），不需下載本地模型");
                else
                    sb.append(pack.shortName).append(" 模型未下載（約 ")
                            .append(pack.sizeText())
                            .append("）");
                sb.append("\n② 文字翻譯：")
                        .append(currentTranslateEngineName());
                String err = engineLanguageError(engineIdx());
                if (err != null && !cloudSttReady())
                    sb.append("\n⚠ ").append(err);
            } else if (m == MODE_STREAM) {
                sb.append(prefs.getString("localUrl","").isEmpty() ? "　② 尚未填電腦位址（進階設定）" : "　✓ 電腦位址已填");
            } else {
                boolean mic = checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED;
                sb.append(mic ? "　✓ 麥克風已允許" : "　② 按開始時會詢問麥克風權限");
            }
            sb.append(hasUrl ? "\n按開始翻譯" : "");
            readyInfo.setText(sb.toString());
            }
            if (recInfo != null && recBtn != null) {
                int rec = recommendedEngineFor(sourceBase());
                if (rec < 0) {
                    recInfo.setText("① 此語言手機無辨識模型，請改雲端 STT 或本地串流（進階設定）。");
                    recBtn.setVisibility(View.GONE);
                } else {
                    ModelPack rp = packForEngine(rec);
                    recInfo.setText("① 推薦辨識模型："
                        + rp.shortName + "，約 " + rp.sizeText()
                        + (modelPackReady(rp) ? "，已下載 ✓"
                                : cloudSttReady()
                                        ? "，未下載（雲端可用）"
                                        : "，尚未下載")
                        + "\n" + recommendationReason(sourceBase())
                        + "\n② 文字翻譯："
                        + (cloudEnabledFor("video")
                                ? "雲端翻譯，不需下載模型"
                                : "ML Kit 裝置端"));
                    recBtn.setVisibility(featureIdx != 3 ? View.VISIBLE : View.GONE);
                    recBtn.setText(modelPackReady(rp)
                            ? "✓ 語音辨識模型已就緒"
                            : "⬇ 下載語音辨識模型（" + rp.sizeText() + "）");
                }
            }
            if (diagSummary != null) {
                String lat = diagLastLatencyMs < 0 ? "尚無" : String.format("%.1f 秒", diagLastLatencyMs/1000.0);
                String health = diagLastRtf < 0 ? "未啟動" : diagLastRtf <= 1 ? "跟得上直播" : "跟不上，建議換較輕引擎";
                diagSummary.setText("延遲 " + lat + "｜" + health
                    + (diagDroppedChunks+diagSkippedChunks+diagDroppedFrames > 0 ? "｜有丟棄（降載保播放）" : "")
                    + ("無".equals(diagLastError) ? "" : "｜最近問題：" + diagLastError));
            }
        });
    }
    // v1.6.12 字幕預覽重疊/截斷修正：舊預覽文案長、字體放大時在固定高度
    // 舞台內換行超過可視區被裁切、與播放器控制重疊。改短文案，並依字體
    // 大小限制行數（字越大行數越少），實際字幕長度也依字體縮短。
    private int subtitleMaxLines() {
        return fontSize >= 30 ? 2 : fontSize >= 24 ? 3 : 4;
    }
    // v1.6.14 翻譯字幕顯示/隱藏：播放器左上明顯開關＋字幕樣式列同步按鈕，
    // 偏好記住；隱藏只藏字幕疊加，辨識/翻譯與聊天疊加照常運作。
    private void applySubtitleVisibility() {
        if (subtitle != null)
            subtitle.setVisibility(subtitleVisible ? View.VISIBLE : View.GONE);
        String label = subtitleVisible ? "字幕：開" : "字幕：關";
        if (subtitleToggleBtn != null) {
            subtitleToggleBtn.setText(label);
            subtitleToggleBtn.setContentDescription(
                    subtitleVisible ? "隱藏翻譯字幕" : "顯示翻譯字幕");
        }
        if (subtitleToggleBtn2 != null) subtitleToggleBtn2.setText(label);
        if (subtitleToggleBtn3 != null) subtitleToggleBtn3.setText("我方翻譯字幕：" + (subtitleVisible ? "開" : "關"));
    }
    private void toggleSubtitleVisible() {
        subtitleVisible = !subtitleVisible;
        prefs.edit().putBoolean("subtitleVisible", subtitleVisible).apply();
        applySubtitleVisibility();
        if (subtitleVisible) showSubtitlePreview();
        toast(subtitleVisible ? "翻譯字幕已顯示" : "翻譯字幕已隱藏（聊天不受影響）");
    }
    private void showSubtitlePreview() {
        if (subtitle == null) return;
        subtitle.setMaxLines(subtitleMaxLines());
        if (subtitle.getText().toString().trim().isEmpty())
            subtitle.setText(bilingualBox != null && bilingualBox.isChecked()
                ? "字幕預覽\nSubtitle preview" : "字幕預覽");
    }
    private void applySubtitleStyle() { applySubtitleStyle(true); }
    private void applySubtitleStyle(boolean showToast) {
        int[] alphas = {0, 110, 178, 230};
        String[] names = {"透明","淡","中","深"};
        if (subtitle == null) return;
        subtitle.setBackground(rounded(Color.argb(alphas[subtitleBgIdx], 5, 10, 24), 12, 0, 0));
        // v1.6.24 一般態我方按鈕在播放器下方，上方字幕不用再避右上按鈕；
        // 全螢幕上方字幕避開頂部中央控制列（64dp），不重疊不裁切。
        FrameLayout.LayoutParams lp = (FrameLayout.LayoutParams) subtitle.getLayoutParams();
        if (lp != null) { lp.gravity = (subtitleTop ? Gravity.TOP : Gravity.BOTTOM)
                    | Gravity.CENTER_HORIZONTAL;
            lp.setMargins(dp(10), subtitleTop ? (isFullscreen ? dp(64) : dp(10)) : 0,
                    dp(10), subtitleTop ? 0 : dp(10));
            subtitle.setLayoutParams(lp); }
        prefs.edit().putInt("subtitleBgIdx", subtitleBgIdx).putBoolean("subtitleTop", subtitleTop).apply();
        showSubtitlePreview();
        if (showToast)
            toast("字幕背景：" + names[subtitleBgIdx] + "，位置：" + (subtitleTop ? "上方" : "下方"));
    }
    // 四大功能入口（定案順序）：影片即時翻譯→對話翻譯→語音翻譯→畫面/截圖/文字
    private void selectFeature(int idx) {
        if (idx < 0 || idx > 3) idx = 0;
        featureIdx = idx;
        prefs.edit().putInt("featureIdx", idx).apply();
        if (featureBtns != null) for (int i = 0; i < featureBtns.length; i++)
            if (featureBtns[i] != null) {
                if (i == idx) stylePrimary(featureBtns[i]);
                else { featureBtns[i].setBackground(rounded(C_CARD2, 14, C_STROKE, 1));
                       featureBtns[i].setTextColor(C_TEXT); }
            }
        if (stepsView != null) stepsView.setText(idx == 0
            ? "只要三步：① 貼連結　② 按開始翻譯　③ 看字幕"
            : idx == 1 ? "對話：① 選兩種語言　② 各按自己按鈕說話　③ 看譯文"
            : idx == 2 ? "語音：① 按大按鈕說話　② 看原文與譯文"
            : "文字/截圖：① 貼文字或選圖片　② 按翻譯　③ 複製結果");
        if (voiceSection != null)
            voiceSection.setVisibility(idx == 1 || idx == 2 ? View.VISIBLE : View.GONE);
        if (textSection != null) textSection.setVisibility(idx == 3 ? View.VISIBLE : View.GONE);
        for (View v : videoOnlyViews) v.setVisibility(idx == 0 ? View.VISIBLE : View.GONE);
        if (biliBar != null) biliBar.setVisibility(
                idx == 0 && biliRef != null ? View.VISIBLE : View.GONE);
        for (View v : speechModelViews) v.setVisibility(idx != 3 ? View.VISIBLE : View.GONE);
        if (idx == 3 && micInfo != null) micInfo.setVisibility(View.GONE);
        if (idx == 1 || idx == 2) setConvMode(idx == 1);
        if (idx == 0) {
            // 影片功能預設內部音訊：語音功能留下的麥克風設定不帶進影片，
            // 除非使用者曾在影片功能手動選麥克風（此時警告但尊重選擇）
            if (modeGroup() == 1 && !prefs.getBoolean("videoMicIntentional", false)) {
                prefs.edit().putInt("modeGroup", 0).apply();
                if (modeSpinner != null) modeSpinner.setSelection(0);
                updateModeSections(); updateMainButton();
                setStatus("影片已改回內部音訊，貼連結按開始翻譯。");
            } else if (modeGroup() == 1) {
                setStatus("⚠ 麥克風會干擾播放，建議改內部音訊。");
            } else {
                setStatus("貼連結，按開始翻譯看字幕。");
            }
        }
        else if (idx == 1) setStatus("選語言，各按按鈕說話。");
        else if (idx == 2) {
            prefs.edit().putInt("modeGroup", 1).putInt("micSub", 0).apply();
            if (modeSpinner != null) modeSpinner.setSelection(1);
            if (micSubSpinner != null) micSubSpinner.setSelection(0);
            updateModeSections(); updateMainButton();
            setStatus("按大按鈕說話看譯文。");
        } else setStatus("貼文字或選圖片即可翻譯。");
        updateReadyInfo();
    }
    // ---------- 雲端/本地模型設定（v1.6.7，OpenAI 相容） ----------
    // 預設本地：雲端未開啟或未填金鑰（本地端點免金鑰）時一律本地。
    // 金鑰只存裝置 SharedPreferences、欄位遮罩，不進匯出 JSON。
    private int prefIdx(String key, int def, int len) {
        int i = prefs.getInt(key, def);
        return (i >= 0 && i < len) ? i : def;
    }
    private int fallbackIdx() { return prefIdx("fallbackIdx", 0, FALLBACK_NAMES.length); }
    private int cloudTimeoutMs() { return TIMEOUT_SECS[prefIdx("cloudTimeoutIdx", 1, TIMEOUT_SECS.length)] * 1000; }
    private int cloudRetries() { return prefIdx("cloudRetryIdx", 1, RETRY_NAMES.length); }
    private double cloudTemp() { return TEMP_VALS[prefIdx("cloudTempIdx", 1, TEMP_VALS.length)]; }
    private boolean isLocalEndpoint(String url) {
        if (url == null) return false;
        String u = url.toLowerCase(Locale.ROOT);
        return u.contains("://localhost") || u.contains("://127.")
                || u.contains("://192.168.") || u.contains("://10.")
                || u.matches(".*://172\\.(1[6-9]|2[0-9]|3[01])\\..*");
    }
    private boolean cloudReady(String endpoint, String key) {
        return endpoint != null && !endpoint.trim().isEmpty()
                && (key != null && !key.trim().isEmpty() || isLocalEndpoint(endpoint)
                        // v1.6.19 Index-Translate 免費公開 API 免金鑰，
                        // 不要求假金鑰（公開端點、額度限流無保證）。
                        || BilibiliCore.isIndexEndpoint(endpoint));
    }
    /** Index 範本是否啟用（套用範本才開；端點被改走自動失效）。 */
    private boolean indexTemplateEnabled() {
        return prefs.getBoolean("indexTemplateEnabled", false)
                && BilibiliCore.isIndexEndpoint(prefs.getString("trEndpoint", ""));
    }
    /** v1.6.27 PLaMo/Hy-MT3/本地範本 id（未套用回空字串）。 */
    private String translateTemplateId() {
        String id = prefs.getString("translateTemplateId", "");
        return TranslateTemplatesCore.templateMatches(id,
                prefs.getString("trEndpoint", ""),
                prefs.getString("trModel", "")) ? id : "";
    }
    private boolean translateTemplateEnabled() {
        return !translateTemplateId().isEmpty();
    }
    private int translateKind() {
        return TranslateTemplatesCore.kindOf(
                prefs.getString("trEndpoint", ""),
                prefs.getString("trModel", ""));
    }
    private boolean refineEnabled() {
        if (!prefs.getBoolean("indexRefineEnabled", true)
                || System.currentTimeMillis() < refineDisabledUntil)
            return false;
        if (indexTemplateEnabled()) return true;
        // PLaMo/Hy-MT3/本地：快速軌 ML Kit＋範本批次精修（需金鑰就緒）
        return translateTemplateEnabled() && cloudEnabledFor("video");
    }
    /** 雙軌模式（不含降載冷卻）：字幕/聊天先 ML Kit 快速軌。 */
    private boolean refineTemplateActive() {
        return prefs.getBoolean("indexRefineEnabled", true)
                && (indexTemplateEnabled()
                        || (translateTemplateEnabled()
                                && cloudEnabledFor("video")));
    }
    private boolean cloudEnabledFor(String feature) {
        return prefs.getBoolean("cloudEnabled", false)
            && prefs.getBoolean("cloud_" + feature, true)
            && cloudReady(prefs.getString("trEndpoint", ""), prefs.getString("trKey", ""));
    }
    /** 雲端辨識 STT 是否已設定（端點＋模型＋金鑰，本地端點免金鑰）。
     *  v1.6.20：已設定時影片內部音訊直接送雲端辨識，不要求下載本地
     *  語音辨識模型；雲端翻譯本身更不需下載任何模型。 */
    private boolean cloudSttReady() {
        String ep = prefs.getString("sttEndpoint", "");
        return prefs.getBoolean("cloudEnabled", false)
                && !ep.trim().isEmpty()
                && !prefs.getString("sttModel", "").trim().isEmpty()
                && cloudReady(ep, prefs.getString("sttKey", ""));
    }
    private void recordCloudUsage(int chars, boolean ok) {
        prefs.edit().putInt("cloudCalls", prefs.getInt("cloudCalls", 0) + 1)
                .putInt("cloudChars", prefs.getInt("cloudChars", 0) + Math.max(0, chars))
                .putInt("cloudFailures", prefs.getInt("cloudFailures", 0) + (ok ? 0 : 1))
                .apply();
        updateSettingsDiag();
    }
    private interface CloudCall { String run() throws Exception; }
    private String cloudWithRetry(CloudCall call, int chars) throws Exception {
        Exception last = null;
        for (int attempt = 0; attempt <= cloudRetries(); attempt++) {
            try {
                String out = call.run();
                recordCloudUsage(chars, true);
                return out;
            } catch (Exception e) {
                last = e;
                recordCloudUsage(chars, false);
                // v1.6.22：412 防護擋下/金鑰錯誤重試不會變好，立即退回
                if (!BilibiliCore.shouldRetryHttp(
                        BilibiliCore.httpCodeOf(e.getMessage()))) break;
                if (attempt < cloudRetries()) Thread.sleep(600L * (attempt + 1));
            }
        }
        throw last != null ? last : new Exception("雲端呼叫失敗");
    }
    // OpenAI 相容 chat/completions；串流開啟時解析 SSE delta，否則一般 JSON。
    // 部分供應商不支援串流/溫度，失敗訊息會明示，可關閉串流再試。
    // v1.6.19 Index 公開端點自我節流：併發 1，避免打爆免費服務被封鎖。
    private final java.util.concurrent.Semaphore indexSemaphore =
            new java.util.concurrent.Semaphore(1);
    private String sendChat(String base, String key, JSONObject body, boolean allowStream)
            throws Exception {
        boolean index = BilibiliCore.isIndexEndpoint(base);
        if (index) {
            // 固定參數：temperature 0、關思考、原生直連自訂 UA、免金鑰
            body.put("temperature", 0);
            body.put("chat_template_kwargs",
                    new JSONObject().put("enable_thinking", false));
            indexSemaphore.acquire();
            try { return sendChatInner(base, null, body, allowStream, true); }
            finally { indexSemaphore.release(); }
        }
        return sendChatInner(base, key, body, allowStream, false);
    }
    private String sendChatInner(String base, String key, JSONObject body,
                                 boolean allowStream, boolean index)
            throws Exception {
        boolean stream = allowStream && prefs.getBoolean("cloudStream", false);
        if (stream) body.put("stream", true);
        HttpURLConnection c = open(base.replaceAll("/+$", "") + "/chat/completions",
                "POST", cloudTimeoutMs());
        if (index) {
            // v1.6.22 WAF：瀏覽器 UA＋Referer/Origin，否則 HTTP 412
            c.setRequestProperty("User-Agent", BilibiliCore.INDEX_UA);
            c.setRequestProperty("Referer", BilibiliCore.INDEX_REFERER);
            c.setRequestProperty("Origin", BilibiliCore.INDEX_ORIGIN);
            c.setRequestProperty("Accept-Language", "zh-TW,zh;q=0.9");
        }
        if (key != null && !key.trim().isEmpty())
            c.setRequestProperty("Authorization", "Bearer " + key.trim());
        c.setRequestProperty("Content-Type", "application/json");
        try (OutputStream os = c.getOutputStream()) {
            os.write(body.toString().getBytes(StandardCharsets.UTF_8));
        }
        int code = c.getResponseCode();
        InputStream in = code >= 200 && code < 300 ? c.getInputStream() : c.getErrorStream();
        StringBuilder all = new StringBuilder();
        if (in != null) {
            java.io.BufferedReader br = new java.io.BufferedReader(
                    new java.io.InputStreamReader(in, StandardCharsets.UTF_8));
            String line;
            while ((line = br.readLine()) != null) all.append(line).append('\n');
        }
        String text = all.toString();
        if (code < 200 || code >= 300) {
            int tk = TranslateTemplatesCore.kindOf(base,
                    body.optString("model", ""));
            throw new Exception(index
                    ? BilibiliCore.friendlyHttpError(code, text, true)
                    : TranslateTemplatesCore.friendlyHttpError(tk, code,
                            text));
        }
        if (stream && text.contains("data:")) {
            StringBuilder out = new StringBuilder();
            for (String line : text.split("\n")) {
                line = line.trim();
                if (!line.startsWith("data:")) continue;
                String payload = line.substring(5).trim();
                if (payload.equals("[DONE]") || payload.isEmpty()) continue;
                try {
                    JSONArray ch = new JSONObject(payload).optJSONArray("choices");
                    if (ch != null && ch.length() > 0) {
                        JSONObject delta = ch.getJSONObject(0).optJSONObject("delta");
                        if (delta != null) out.append(delta.optString("content", ""));
                    }
                } catch (Exception ignored) {}
            }
            if (out.length() == 0) throw new Exception("串流回傳無內容（供應商可能不支援串流，請關閉串流開關）");
            return BilibiliCore.stripThink(out.toString());
        }
        JSONArray choices = new JSONObject(text).optJSONArray("choices");
        if (choices == null || choices.length() == 0)
            throw new Exception("雲端回傳格式不符");
        return BilibiliCore.stripThink(choices.getJSONObject(0)
                .getJSONObject("message").optString("content", ""));
    }
    private String cloudTranslate(String text, String targetName) throws Exception {
        return cloudTranslateKind(text, targetLang(), targetName, "plain", null);
    }
    /** kind 分開 prompt（字幕/聊天彈幕/搜尋/發言草稿）；繁中一律台灣
     *  用語 prompt（只寫中文會出簡體）。v1.6.20：所有雲端譯文集中後
     *  處理——目標 zh-TW 必經簡→繁（台灣詞彙）轉換，轉換後仍殘留
     *  明顯簡體字時以強 prompt 重試一次再轉換，不直接顯示簡體；
     *  zh-CN 不誤轉、原文不轉。context 為前文（只供理解不重翻）。 */
    private String cloudTranslateKind(String text, String targetCode,
            String targetName, String kind, String tone) throws Exception {
        return cloudTranslateKind(text, targetCode, targetName, kind, tone,
                null);
    }
    private String cloudTranslateKind(String text, String targetCode,
            String targetName, String kind, String tone,
            java.util.List<String> context) throws Exception {
        String out = cloudTranslateOnce(text, targetCode, targetName, kind,
                tone, context, false);
        out = TraditionalChinese.normalize(out == null ? "" : out.trim(),
                targetCode);
        if ("zh-TW".equals(targetCode)
                && translateKind() == TranslateTemplatesCore.KIND_GENERIC
                && (TraditionalChinese.containsSimplifiedOnly(out)
                        || TraditionalChinese.containsCantoneseWritten(out))) {
            diagLastError = "雲端譯文殘留簡體/粵語書面語，已以繁體台灣強 prompt 重試";
            try {
                String retry = cloudTranslateOnce(text, targetCode,
                        targetName, kind, tone, context, true);
                retry = TraditionalChinese.normalize(
                        retry == null ? "" : retry.trim(), targetCode);
                if (!retry.isEmpty()) out = retry;
            } catch (Exception ignored) {
                // 重試失敗保留已轉換譯文，不讓字幕中斷
            }
        }
        return out;
    }
    private String cloudTranslateOnce(String text, String targetCode,
            String targetName, String kind, String tone,
            java.util.List<String> context, boolean strongTraditional)
            throws Exception {
        return cloudWithRetry(() -> {
            String base = prefs.getString("trEndpoint", "https://api.openai.com/v1");
            int tk = TranslateTemplatesCore.kindOf(base,
                    prefs.getString("trModel", ""));
            if (tk != TranslateTemplatesCore.KIND_GENERIC) {
                // v1.6.27 官方格式：PLaMo chat_template_kwargs／本地
                // [plamo-translate] system；Hy-MT3 官方中文 prompt。
                // 術語/上下文接此路徑，簡轉繁在 cloudTranslateKind 把關，
                // 字幕句尾句點由顯示層移除、不強制。串流不開（未驗證）。
                String ctx = context == null || context.isEmpty() ? ""
                        : String.join("\n", context);
                JSONObject tbody = TranslateTemplatesCore.buildBody(tk,
                        prefs.getString("trModel", ""), text, targetCode,
                        prefs.getString("glossary", ""), ctx);
                return sendChat(base, prefs.getString("trKey", ""), tbody,
                        false);
            }
            JSONObject body = new JSONObject();
            body.put("model", prefs.getString("trModel", "gpt-4o-mini"));
            body.put("temperature", cloudTemp());
            String prompt = BilibiliCore.isIndexEndpoint(base)
                    ? BilibiliCore.indexPrompt(kind, targetCode, targetName,
                            prefs.getString("glossary", ""), tone)
                    : "你是翻譯。把文字翻成"
                            + BilibiliCore.targetInstruction(targetCode,
                                    targetName)
                            + "，只輸出譯文，不要解釋、不要加引號。"
                            + ("subtitle".equals(kind)
                                    ? "未完句不要補成完整句、不要加句尾句點"
                                            + "（。或 .），保留問號／驚嘆。"
                                    : "");
            if (context != null && !context.isEmpty())
                prompt += SubtitlePipeline.Segmenter
                        .contextInstruction(context);
            if (strongTraditional)
                prompt += "重要：必須使用繁體中文（台灣）輸出，嚴禁任何"
                        + "簡體字、中國大陸用語（软件→軟體、视频→影片、"
                        + "网络→網路）與粵語書面語（唔、嘅、咗、喺、冇）。";
            JSONArray msgs = new JSONArray();
            msgs.put(new JSONObject().put("role", "system").put("content", prompt));
            msgs.put(new JSONObject().put("role", "user").put("content", text));
            body.put("messages", msgs);
            return sendChat(base, prefs.getString("trKey", ""), body, true);
        }, text.length());
    }
    /** 範本批次翻譯：Index 編號批次；PLaMo/Hy-MT3/本地逐句官方
     *  prompt（帶前文上下文），任一句失敗整批拋出讓呼叫端退回。 */
    private java.util.List<String> templateBatchTranslate(
            java.util.List<String> lines, String kind, String context)
            throws Exception {
        return templateBatchTranslate(lines, kind, context, targetLang(),
                LANG_NAMES[langSpinner.getSelectedItemPosition()]);
    }
    private java.util.List<String> templateBatchTranslate(
            java.util.List<String> lines, String kind, String context,
            String targetCode, String targetName) throws Exception {
        if (indexTemplateEnabled())
            return indexBatchTranslate(lines, kind, context, targetCode,
                    targetName);
        java.util.List<String> outs = new ArrayList<>();
        java.util.List<String> ctx = new ArrayList<>();
        if (context != null && !context.trim().isEmpty())
            ctx.add(context.trim());
        for (String line : lines) {
            String out = cloudTranslateKind(line, targetCode, targetName,
                    kind, null, new ArrayList<>(ctx));
            if (out == null || out.trim().isEmpty())
                throw new Exception("範本批次翻譯無結果");
            outs.add(out.trim());
            ctx.add(line);
            while (ctx.size() > 3) ctx.remove(0);
        }
        return outs;
    }
    /** Index 編號批次翻譯（精修/搜尋結果共用）：對齊失敗逐句重試，
     *  仍失敗回傳 null 讓呼叫端保留快速譯文/原文。 */
    private java.util.List<String> indexBatchTranslate(
            java.util.List<String> lines, String kind) throws Exception {
        return indexBatchTranslate(lines, kind, "");
    }
    private java.util.List<String> indexBatchTranslate(
            java.util.List<String> lines, String kind, String context)
            throws Exception {
        return indexBatchTranslate(lines, kind, context, targetLang(),
                LANG_NAMES[langSpinner.getSelectedItemPosition()]);
    }
    private java.util.List<String> indexBatchTranslate(
            java.util.List<String> lines, String kind, String context,
            String targetCode, String targetName) throws Exception {
        String prompt = BilibiliCore.indexPrompt(kind, targetCode,
                targetName, prefs.getString("glossary", ""), null)
                + (context == null || context.isEmpty() ? ""
                        : "前文（僅供理解上下文，不要輸出）：「" + context + "」。")
                + "輸入是編號逐行文字，只輸出相同編號與行數的譯文，"
                + "每行格式「編號. 譯文」，不要合併或省略任何一行。";
        JSONObject body = new JSONObject();
        body.put("model", BilibiliCore.INDEX_MODEL);
        body.put("messages", new JSONArray()
                .put(new JSONObject().put("role", "system").put("content", prompt))
                .put(new JSONObject().put("role", "user")
                        .put("content", BilibiliCore.numberedInput(lines))));
        String out = sendChat(BilibiliCore.INDEX_ENDPOINT, null, body, false);
        recordCloudUsage(BilibiliCore.numberedInput(lines).length(), true);
        java.util.List<String> parsed =
                BilibiliCore.parseNumbered(out, lines.size());
        if (parsed != null) {
            // v1.6.20 批次譯文逐行簡→繁後處理；殘留簡體該行強重試一次
            java.util.List<String> normalized = new ArrayList<>();
            for (int i = 0; i < parsed.size(); i++) {
                String line = TraditionalChinese.normalize(
                        parsed.get(i) == null ? "" : parsed.get(i).trim(),
                        targetCode);
                if ("zh-TW".equals(targetCode)
                        && (TraditionalChinese.containsSimplifiedOnly(line)
                                || TraditionalChinese
                                        .containsCantoneseWritten(line))) {
                    try {
                        line = cloudTranslateKind(lines.get(i), targetCode,
                                targetName,
                                kind, null);
                    } catch (Exception ignored) {}
                }
                normalized.add(line);
            }
            return normalized;
        }
        // 行數/編號不一致：逐句重試（併發仍 1），任一句失敗整批退回
        java.util.List<String> retry = new ArrayList<>();
        for (String line : lines) {
            String one = cloudTranslateKind(line, targetCode,
                    targetName, kind, null);
            if (one == null || one.trim().isEmpty()) return null;
            retry.add(one.trim());
        }
        return retry;
    }
    // OCR 視覺模型（選用）：填了 OCR 模型且雲端文字功能開啟才用；
    // 端點/金鑰留空沿用翻譯端點/金鑰。圖片會送到該服務，注意隱私/費用。
    private String cloudOcrVision(Bitmap bmp) throws Exception {
        String model = prefs.getString("ocrModel", "").trim();
        String base = prefs.getString("ocrEndpoint", "").trim();
        if (base.isEmpty()) base = prefs.getString("trEndpoint", "https://api.openai.com/v1");
        String key = prefs.getString("ocrKey", "").trim();
        if (key.isEmpty()) key = prefs.getString("trKey", "");
        // v1.6.27 PLaMo/Hy-MT3 純文字：圖片不送過去，退回本地 OCR
        // 後再翻文字（呼叫端備援鏈處理）。
        if (TranslateTemplatesCore.isTextOnlyKind(
                TranslateTemplatesCore.kindOf(base, model)))
            throw new Exception(TranslateTemplatesCore.TEXT_ONLY_NOTE);
        Bitmap scaled = bmp;
        int max = Math.max(bmp.getWidth(), bmp.getHeight());
        if (max > 1600) {
            float r = 1600f / max;
            scaled = Bitmap.createScaledBitmap(bmp,
                    Math.max(1, (int) (bmp.getWidth() * r)),
                    Math.max(1, (int) (bmp.getHeight() * r)), true);
        }
        ByteArrayOutputStream jpg = new ByteArrayOutputStream();
        scaled.compress(Bitmap.CompressFormat.JPEG, 80, jpg);
        String dataUrl = "data:image/jpeg;base64,"
                + Base64.encodeToString(jpg.toByteArray(), Base64.NO_WRAP);
        JSONObject body = new JSONObject();
        body.put("model", model);
        body.put("temperature", 0);
        JSONArray content = new JSONArray();
        content.put(new JSONObject().put("type", "text").put("text",
                BilibiliCore.isIndexEndpoint(base)
                        // Index 圖文視覺用途：辨識＋翻成目標語言（圖片送 Bilibili）
                        ? BilibiliCore.indexPrompt("image", targetLang(),
                                LANG_NAMES[langSpinner.getSelectedItemPosition()],
                                prefs.getString("glossary", ""), null)
                        : "辨識圖片中的全部文字，只輸出原文，不要解釋。"));
        content.put(new JSONObject().put("type", "image_url").put("image_url",
                new JSONObject().put("url", dataUrl)));
        body.put("messages", new JSONArray().put(new JSONObject()
                .put("role", "user").put("content", content)));
        final String fBase = base, fKey = key;
        String out = cloudWithRetry(
                () -> sendChat(fBase, fKey, body, false), 0);
        // Index 圖文視覺輸出已是譯文：目標繁體必經簡→繁後處理；
        // 非 Index 只辨識原文，之後翻譯路徑再處理，不轉原文。
        if (BilibiliCore.isIndexEndpoint(base))
            out = TraditionalChinese.normalize(out, targetLang());
        return out;
    }
    private String[] httpGetRaw(String url, String key) throws Exception {
        HttpURLConnection c = open(url, "GET", cloudTimeoutMs());
        boolean index = url != null && url.startsWith(BilibiliCore.INDEX_ENDPOINT);
        if (index) {
            // v1.6.22：/models 清單/分項測試同樣帶瀏覽器身分，避免 412
            // （舊版未設 UA，Dalvik 預設 UA 會被防護擋下）；免金鑰不送假金鑰
            c.setRequestProperty("User-Agent", BilibiliCore.INDEX_UA);
            c.setRequestProperty("Referer", BilibiliCore.INDEX_REFERER);
            c.setRequestProperty("Origin", BilibiliCore.INDEX_ORIGIN);
            c.setRequestProperty("Accept-Language", "zh-TW,zh;q=0.9");
        } else if (key != null && !key.trim().isEmpty())
            c.setRequestProperty("Authorization", "Bearer " + key.trim());
        int code = c.getResponseCode();
        InputStream in = code >= 200 && code < 300 ? c.getInputStream() : c.getErrorStream();
        String text = "";
        if (in != null) {
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] b = new byte[8192]; int n;
            while ((n = in.read(b)) > 0) o.write(b, 0, n);
            text = new String(o.toByteArray(), StandardCharsets.UTF_8);
        }
        return new String[]{String.valueOf(code), text};
    }
    private ArrayList<String> parseModelIds(String body) {
        ArrayList<String> ids = new ArrayList<>();
        try {
            JSONArray data = new JSONObject(body).optJSONArray("data");
            if (data != null) for (int i = 0; i < data.length(); i++) {
                String id = data.getJSONObject(i).optString("id", "");
                if (!id.isEmpty()) ids.add(id);
            }
        } catch (Exception ignored) {}
        return ids;
    }
    // 連線測試分項：位址可達 / 金鑰有效 / 模型存在（GET /models，不送翻譯內容）
    private String probeEndpoint(String label, String endpoint, String key, String model) {
        if (endpoint == null || endpoint.trim().isEmpty())
            return label + "：✗ 未填位址";
        String base = endpoint.trim().replaceAll("/+$", "");
        try {
            long t0 = System.currentTimeMillis();
            String[] r = httpGetRaw(base + "/models", key);
            long ms = System.currentTimeMillis() - t0;
            int code = Integer.parseInt(r[0]);
            boolean index = BilibiliCore.isIndexEndpoint(base);
            String reach = code == 412
                    ? "✗ " + BilibiliCore.friendlyHttpError(412, "", true)
                    : "✓ 位址可達（HTTP " + code + "，" + ms + "ms）";
            String keyPart;
            if (code == 412) keyPart = "免金鑰（不是金鑰問題）";
            else if (code == 402) keyPart = "✗ 模型未開通或額度不足（HTTP 402）";
            else if (code == 401 || code == 403) keyPart = "✗ 金鑰無效或無權限";
            else if (code >= 200 && code < 300)
                keyPart = index ? "✓ 免金鑰可存取（B站 AI 翻譯）"
                        : (key == null || key.trim().isEmpty())
                        ? "✓ 免金鑰可存取（本地端點）" : "✓ 金鑰有效";
            else keyPart = "? 金鑰無法確認（供應商回 HTTP " + code + "）";
            String modelPart;
            if (model == null || model.trim().isEmpty()) modelPart = "? 未填模型名";
            else if (code >= 200 && code < 300) {
                ArrayList<String> ids = parseModelIds(r[1]);
                if (ids.isEmpty()) modelPart = "? 模型清單為空或格式不同，無法確認「"
                        + model.trim() + "」（可手填）";
                else modelPart = ids.contains(model.trim())
                        ? "✓ 模型存在：" + model.trim()
                        : "✗ 清單中找不到模型：" + model.trim() + "（共 " + ids.size() + " 個，可按取得清單選）";
            } else modelPart = "? 模型無法確認";
            return label + "：" + reach + "｜" + keyPart + "｜" + modelPart;
        } catch (Exception e) {
            return label + "：✗ 位址不可達（" + e.getMessage() + "）｜金鑰/模型無法確認";
        }
    }
    /** 目前文字翻譯引擎白話名稱（影片頁/設定卡/診斷共用，同一真相）。 */
    private String currentTranslateEngineName() {
        if (indexTemplateEnabled() && cloudEnabledFor("video"))
            return "B站 AI 翻譯（Index-Translate，免費免金鑰）";
        if (translateTemplateEnabled()) {
            String name = TranslateTemplatesCore.engineName(translateKind(),
                    prefs.getString("trEndpoint", ""),
                    prefs.getString("trModel", ""),
                    !prefs.getString("trKey", "").trim().isEmpty(),
                    prefs.getBoolean("cloudEnabled", false));
            if (!name.isEmpty()) return name;
        }
        if (cloudEnabledFor("video"))
            return "雲端翻譯（" + hostOf(prefs.getString("trEndpoint", ""))
                    + "／" + prefs.getString("trModel", "") + "）";
        if (prefs.getBoolean("cloudEnabled", false))
            return "ML Kit 裝置端（雲端已開但未設定完成，未填前用本地）";
        return "ML Kit 裝置端（預設，免金鑰）";
    }

    /** v1.6.22 重新整理②文字翻譯卡片：目前引擎＋啟用/停用狀態。 */
    private void refreshIndexCard() {
        ui.post(() -> {
            if (indexCardInfo != null)
                indexCardInfo.setText("B站 AI 翻譯（免費免金鑰）"
                        + "\n狀態：" + (indexTemplateEnabled()
                                ? "已啟用" : "未啟用")
                        + "\n目前翻譯引擎：" + currentTranslateEngineName()
                        + "\n文字/圖片送 Bilibili 翻譯，失敗退回 ML Kit。");
            if (indexEnableBtn != null)
                indexEnableBtn.setEnabled(!indexTemplateEnabled());
            if (indexDisableBtn != null)
                indexDisableBtn.setEnabled(indexTemplateEnabled());
            if (translateTemplateInfo != null)
                translateTemplateInfo.setText(
                        "PLaMo 3 Translate／Hy-MT3（雲端需自填金鑰，非預設）"
                        + "\n狀態：" + (translateTemplateEnabled()
                                ? "已套用 " + translateTemplateId()
                                : "未套用")
                        + "\n目前翻譯引擎：" + currentTranslateEngineName()
                        + "\n" + TranslateTemplatesCore.TEXT_ONLY_NOTE
                        + "失敗退回 ML Kit。");
            if (translateTemplateDisableBtn != null)
                translateTemplateDisableBtn.setEnabled(
                        translateTemplateEnabled());
        });
    }

    /** 保存套用範本前的②翻譯設定（已在任一範本則不覆蓋原設定）。 */
    private void savePrevTranslateSettings() {
        if (indexTemplateEnabled() || translateTemplateEnabled()) return;
        prefs.edit()
                .putString("prevTrEndpoint", prefs.getString("trEndpoint", ""))
                .putString("prevTrModel", prefs.getString("trModel", ""))
                .putString("prevTrKey", prefs.getString("trKey", ""))
                .putInt("prevProviderIdx", prefs.getInt("providerIdx", 0))
                .putBoolean("prevCloudEnabled",
                        prefs.getBoolean("cloudEnabled", false))
                .apply();
    }

    /** 停用翻譯範本：還原套用前設定（無紀錄回預設並關雲端），
     *  寫入後讀回驗證，失敗明示不假裝已停用。 */
    private void disableTranslateTemplate(String label) {
        String prevEp = prefs.getString("prevTrEndpoint", "");
        String prevModel = prefs.getString("prevTrModel", "");
        String prevKey = prefs.getString("prevTrKey", "");
        boolean hasPrev = !prevEp.isEmpty()
                && !BilibiliCore.isIndexEndpoint(prevEp)
                && TranslateTemplatesCore.kindOf(prevEp, prevModel)
                        == TranslateTemplatesCore.KIND_GENERIC;
        String ep = hasPrev ? prevEp : "https://api.openai.com/v1";
        String model = hasPrev && !prevModel.isEmpty() ? prevModel : "gpt-4o-mini";
        String key = hasPrev ? prevKey : "";
        int provider = hasPrev
                ? prefIdx("prevProviderIdx", 0, PROVIDER_NAMES.length) : 0;
        if (provider >= PROVIDER_INDEX) provider = 0;
        // 先清範本旗標再寫欄位，避免 saveSettings 依舊旗標判讀
        prefs.edit().putBoolean("indexTemplateEnabled", false)
                .putString("translateTemplateId", "").apply();
        if (providerSpinner != null) providerSpinner.setSelection(provider);
        fTrEndpoint.setText(ep); fTrModel.setText(model); fTrKey.setText(key);
        if (BilibiliCore.isIndexEndpoint(prefs.getString("ocrEndpoint", ""))) {
            fOcrEndpoint.setText(""); fOcrModel.setText(""); fOcrKey.setText("");
        }
        prefs.edit().putBoolean("indexTemplateEnabled", false)
                .putString("translateTemplateId", "")
                .putInt("providerIdx", provider)
                .putBoolean("cloudEnabled", hasPrev
                        && prefs.getBoolean("prevCloudEnabled", false)
                        && cloudReady(ep, key))
                .apply();
        saveSettings(); refreshCloudBoxes(); updateSettingsDiag();
        boolean ok = !prefs.getBoolean("indexTemplateEnabled", true)
                && prefs.getString("translateTemplateId", "x").isEmpty()
                && ep.equals(prefs.getString("trEndpoint", ""))
                && model.equals(prefs.getString("trModel", ""));
        if (ok) {
            setStatus("已停用" + label + "，翻譯設定已還原並保存。"
                    + "目前翻譯引擎：" + currentTranslateEngineName() + "。");
            toast(label + "已停用");
        } else {
            setStatus("⚠ 停用失敗，請到進階設定確認。");
            toast("停用保存失敗，請看狀態說明");
        }
        refreshIndexCard();
    }
    private void disableIndexTemplate() {
        disableTranslateTemplate("B站 AI 翻譯");
    }

    /** 一鍵套用 Index 範本：只設翻譯端點與模型（OCR 可選同步標用途），
     *  不改 STT、不填假金鑰、不自動預設（使用者按了才啟用）。
     *  v1.6.22：先切範本選單再寫欄位（舊版 saveSettings 會用選單舊值
     *  蓋掉 providerIdx），寫入後讀回驗證，失敗明示不假裝已啟用。 */
    private void confirmApplyIndexTemplate() {
        final CheckBox ocrSync = new CheckBox(this);
        ocrSync.setText("同時套用到圖文 OCR");
        ocrSync.setChecked(true);
        ocrSync.setTextColor(C_TEXT); ocrSync.setMinHeight(dp(52));
        new AlertDialog.Builder(this)
                .setTitle(BilibiliCore.INDEX_TEMPLATE_NAME)
                .setMessage("文字/圖片送 Bilibili 翻譯（免費免金鑰），失敗退回 ML Kit；不能取得站內字幕/音訊。")
                .setView(ocrSync)
                .setPositiveButton("套用並啟用", (d, w) -> {
                    savePrevTranslateSettings();
                    prefs.edit().putString("translateTemplateId", "")
                            .apply();
                    if (providerSpinner != null)
                        providerSpinner.setSelection(PROVIDER_INDEX);
                    fTrEndpoint.setText(BilibiliCore.INDEX_ENDPOINT);
                    fTrModel.setText(BilibiliCore.INDEX_MODEL);
                    fTrKey.setText("");
                    if (ocrSync.isChecked()) {
                        fOcrEndpoint.setText(BilibiliCore.INDEX_ENDPOINT);
                        fOcrModel.setText(BilibiliCore.INDEX_MODEL);
                        fOcrKey.setText("");
                    }
                    prefs.edit().putInt("providerIdx", PROVIDER_INDEX)
                            .putBoolean("indexTemplateEnabled", true)
                            .putBoolean("cloudEnabled", true).apply();
                    saveSettings(); refreshCloudBoxes(); updateSettingsDiag();
                    // 讀回驗證：真的寫入保存才宣稱啟用
                    boolean ok = indexTemplateEnabled()
                            && BilibiliCore.INDEX_MODEL.equals(
                                    prefs.getString("trModel", ""))
                            && prefs.getBoolean("cloudEnabled", false)
                            && prefs.getInt("providerIdx", -1) == PROVIDER_INDEX;
                    if (ok) {
                        setStatus("已啟用 B站 AI 翻譯。目前引擎：" + currentTranslateEngineName() + "。");
                        toast("B站 AI 翻譯已啟用（免金鑰）");
                    } else {
                        setStatus("⚠ 啟用失敗，請再按一次啟用。");
                        toast("套用保存失敗，請看狀態說明");
                    }
                    refreshIndexCard();
                })
                .setNegativeButton("取消", null)
                .show();
    }

    /** 連線測試：一鍵驗證文字翻譯；圖文測端點狀態（/models 含視覺模型）。 */
    private void testIndexTemplate() {
        setStatus("B站 AI 翻譯測試中…");
        net.execute(() -> {
            StringBuilder sb = new StringBuilder();
            try {
                long t0 = System.currentTimeMillis();
                JSONObject body = new JSONObject();
                body.put("model", BilibiliCore.INDEX_MODEL);
                body.put("messages", new JSONArray()
                        .put(new JSONObject().put("role", "system").put("content",
                                BilibiliCore.indexPrompt("subtitle", "zh-TW",
                                        "繁體中文", "", null)))
                        .put(new JSONObject().put("role", "user").put("content",
                                "えっ、マジで？昨日の配信めっちゃ面白かったのに、途中で寝落ちしちゃった")));
                String out = sendChat(BilibiliCore.INDEX_ENDPOINT, null, body, false);
                sb.append("文字翻譯：✓ ").append(System.currentTimeMillis() - t0)
                        .append("ms\n測試句譯文：")
                        .append(TraditionalChinese.normalize(out.trim(), "zh-TW"));
            } catch (Exception e) {
                sb.append("文字翻譯：✗ ").append(e.getMessage())
                        .append("（公開端點可能限流/暫時不可用，翻譯會退回 ML Kit）");
            }
            sb.append('\n').append(probeEndpoint("圖文視覺端點",
                    BilibiliCore.INDEX_ENDPOINT, "", BilibiliCore.INDEX_MODEL));
            sb.append("\n免金鑰公開端點：額度/限流無保證，文字/圖片送 Bilibili；"
                    + "不能取得站內 AI 字幕/音訊。");
            String result = sb.toString();
            setStatus("Index-Translate 連線測試結果：\n" + result);
            ui.post(() -> { if (cloudDiagInfo != null) cloudDiagInfo.setText(result); });
        });
    }

    /** v1.6.27 套用 PLaMo/Hy-MT3/本地範本：只設②文字翻譯端點/模型，
     *  不改①辨識與 OCR、不設預設；金鑰遮罩保存、寫入後讀回驗證。 */
    private void applyTranslateTemplate(String templateId, int providerIdx,
                                        String endpoint, String model,
                                        String key, String label) {
        savePrevTranslateSettings();
        prefs.edit().putString("translateTemplateId", templateId)
                .putBoolean("indexTemplateEnabled", false).apply();
        if (providerSpinner != null)
            providerSpinner.setSelection(providerIdx);
        fTrEndpoint.setText(endpoint);
        fTrModel.setText(model);
        fTrKey.setText(key == null ? "" : key.trim());
        prefs.edit().putInt("providerIdx", providerIdx)
                .putString("translateTemplateId", templateId)
                .putBoolean("indexTemplateEnabled", false)
                .putBoolean("cloudEnabled", true).apply();
        saveSettings(); refreshCloudBoxes(); updateSettingsDiag();
        boolean ok = templateId.equals(translateTemplateId())
                && endpoint.equals(prefs.getString("trEndpoint", ""))
                && model.equals(prefs.getString("trModel", ""))
                && (key == null ? "" : key.trim())
                        .equals(prefs.getString("trKey", ""))
                && prefs.getBoolean("cloudEnabled", false)
                && prefs.getInt("providerIdx", -1) == providerIdx;
        if (ok) {
            boolean needKey = TranslateTemplatesCore.kindOf(endpoint, model)
                    == TranslateTemplatesCore.KIND_PLAMO_CLOUD
                    || TranslateTemplatesCore.kindOf(endpoint, model)
                    == TranslateTemplatesCore.KIND_HYMT_CLOUD;
            setStatus("已套用" + label + "。目前引擎："
                    + currentTranslateEngineName() + "。"
                    + (needKey && prefs.getString("trKey", "").trim().isEmpty()
                            ? "尚未填金鑰，先用 ML Kit；填金鑰後按連線測試。"
                            : "可按連線測試驗證。"));
            toast(label + "已套用");
        } else {
            setStatus("⚠ " + label + "套用失敗，請再試一次。");
            toast("套用保存失敗，請看狀態說明");
        }
        refreshIndexCard();
    }

    private void confirmApplyPlamoTemplate() {
        String[] options = {
            "正式版 plamo-3.0-translate（預設）",
            "試用版 plamo-3.0-translate-trial（免費至 2027-01-31）"};
        new AlertDialog.Builder(this)
                .setTitle("PLaMo 3 Translate")
                .setItems(options, (d, w) -> {
                    String model = w == 1
                            ? TranslateTemplatesCore.PLAMO_TRIAL_MODEL
                            : TranslateTemplatesCore.PLAMO_MODEL;
                    EditText keyField = field("貼上 PLaMo 金鑰（遮罩保存）", true);
                    if (TranslateTemplatesCore.keepKeyFor(
                            prefs.getString("trEndpoint", ""),
                            TranslateTemplatesCore.PLAMO_ENDPOINT))
                        keyField.setText(prefs.getString("trKey", ""));
                    new AlertDialog.Builder(this)
                            .setTitle("套用 PLaMo 3 Translate")
                            .setMessage(TranslateTemplatesCore.PLAMO_PRICE_NOTE
                                    + "\n" + TranslateTemplatesCore.PLAMO_LICENSE_NOTE
                                    + "\n" + TranslateTemplatesCore.PLAMO_DATA_NOTE
                                    + "\n" + TranslateTemplatesCore.TEXT_ONLY_NOTE)
                            .setView(keyField)
                            .setPositiveButton("套用並啟用", (d2, w2) ->
                                    applyTranslateTemplate(
                                            TranslateTemplatesCore.TEMPLATE_PLAMO,
                                            PROVIDER_PLAMO,
                                            TranslateTemplatesCore.PLAMO_ENDPOINT,
                                            model,
                                            keyField.getText().toString(),
                                            "PLaMo 3 Translate"))
                            .setNegativeButton("取消", null).show();
                })
                .setNegativeButton("取消", null).show();
    }

    private void confirmApplyHyMtTemplate() {
        String[][] options = {
            {"hy-mt3-pro（預設）／新加坡節點",
                    TranslateTemplatesCore.HYMT_MODEL,
                    TranslateTemplatesCore.HYMT_ENDPOINT_SG},
            {"hy-mt3-pro／廣州節點", TranslateTemplatesCore.HYMT_MODEL,
                    TranslateTemplatesCore.HYMT_ENDPOINT_GZ},
            {"hy-mt3-plus／新加坡節點",
                    TranslateTemplatesCore.HYMT_PLUS_MODEL,
                    TranslateTemplatesCore.HYMT_ENDPOINT_SG},
            {"hy-mt3-plus／廣州節點",
                    TranslateTemplatesCore.HYMT_PLUS_MODEL,
                    TranslateTemplatesCore.HYMT_ENDPOINT_GZ},
            {"hy-mt3-lite／新加坡節點",
                    TranslateTemplatesCore.HYMT_LITE_MODEL,
                    TranslateTemplatesCore.HYMT_ENDPOINT_SG},
            {"hy-mt3-lite／廣州節點",
                    TranslateTemplatesCore.HYMT_LITE_MODEL,
                    TranslateTemplatesCore.HYMT_ENDPOINT_GZ}};
        String[] labels = new String[options.length];
        for (int i = 0; i < options.length; i++) labels[i] = options[i][0];
        new AlertDialog.Builder(this)
                .setTitle("Hy-MT3 騰訊混元")
                .setItems(labels, (d, w) -> {
                    EditText keyField = field("貼上 TokenHub 金鑰（遮罩保存）",
                            true);
                    if (TranslateTemplatesCore.keepKeyFor(
                            prefs.getString("trEndpoint", ""), options[w][2]))
                        keyField.setText(prefs.getString("trKey", ""));
                    new AlertDialog.Builder(this)
                            .setTitle("套用 Hy-MT3")
                            .setMessage(TranslateTemplatesCore.HYMT_PRICE_NOTE
                                    + "\n" + TranslateTemplatesCore.HYMT_LICENSE_NOTE
                                    + "\n" + TranslateTemplatesCore.HYMT_DATA_NOTE
                                    + "\n" + TranslateTemplatesCore.TEXT_ONLY_NOTE
                                    + "\n兩站金鑰不互通，以控制台顯示為準。")
                            .setView(keyField)
                            .setPositiveButton("套用並啟用", (d2, w2) ->
                                    applyTranslateTemplate(
                                            TranslateTemplatesCore.TEMPLATE_HYMT,
                                            PROVIDER_HYMT, options[w][2],
                                            options[w][1],
                                            keyField.getText().toString(),
                                            "Hy-MT3"))
                            .setNegativeButton("取消", null).show();
                })
                .setNegativeButton("取消", null).show();
    }

    private void showLocalCatalog() {
        new AlertDialog.Builder(this)
                .setTitle("本地翻譯模型目錄")
                .setMessage(TranslateTemplatesCore.localCatalogText())
                .setPositiveButton("套用本地端點", (d, w) -> {
                    String[] labels = new String[
                            TranslateTemplatesCore.LOCAL_TEMPLATES.length];
                    for (int i = 0; i < labels.length; i++)
                        labels[i] = TranslateTemplatesCore.LOCAL_TEMPLATES[i][0];
                    new AlertDialog.Builder(this)
                            .setTitle("選本地後端（電腦先開服務）")
                            .setItems(labels, (d2, w2) -> {
                                String[] t = TranslateTemplatesCore
                                        .LOCAL_TEMPLATES[w2];
                                LinearLayout box = new LinearLayout(this);
                                box.setOrientation(LinearLayout.VERTICAL);
                                EditText ipField = field(
                                        "電腦區網 IP（例 192.168.1.10）", false);
                                ipField.setText("192.168.1.10");
                                EditText modelField = field(
                                        "模型名（須與電腦一致）", false);
                                modelField.setText(t[2]);
                                box.addView(ipField);
                                box.addView(modelField);
                                new AlertDialog.Builder(this)
                                        .setTitle(t[0])
                                        .setMessage("手機與電腦同 Wi-Fi；模型名須含 plamo/hy-mt 供辨識格式，失敗退回 ML Kit。")
                                        .setView(box)
                                        .setPositiveButton("套用並啟用",
                                                (d3, w3) -> {
                                                    String host = ipField
                                                            .getText()
                                                            .toString().trim();
                                                    String model = modelField
                                                            .getText()
                                                            .toString().trim();
                                                    if (host.isEmpty()
                                                            || model.isEmpty()) {
                                                        toast("先填電腦 IP 與模型名");
                                                        return;
                                                    }
                                                    applyTranslateTemplate(
                                                            t[3],
                                                            PROVIDER_LOCAL_TR,
                                                            TranslateTemplatesCore
                                                                    .localEndpoint(
                                                                            host,
                                                                            t[1]),
                                                            model, "",
                                                            "本地翻譯模型");
                                                })
                                        .setNegativeButton("取消", null)
                                        .show();
                            })
                            .setNegativeButton("取消", null).show();
                })
                .setNegativeButton("關閉", null).show();
    }

    /** 範本連線測試分項：端點/金鑰/模型＋日文→繁中實際翻譯一句。 */
    private void testTranslateTemplate() {
        if (!translateTemplateEnabled()) {
            toast("先套用 PLaMo／Hy-MT3／本地範本");
            setStatus("尚未套用 PLaMo／Hy-MT3／本地範本，先按套用。");
            return;
        }
        saveSettings();
        setStatus("範本連線測試中（端點/金鑰/模型/翻譯一句）…");
        net.execute(() -> {
            StringBuilder sb = new StringBuilder();
            sb.append(probeEndpoint("翻譯範本",
                    prefs.getString("trEndpoint", ""),
                    prefs.getString("trKey", ""),
                    prefs.getString("trModel", "")));
            int kind = translateKind();
            boolean cloud = kind == TranslateTemplatesCore.KIND_PLAMO_CLOUD
                    || kind == TranslateTemplatesCore.KIND_HYMT_CLOUD;
            if (cloud && prefs.getString("trKey", "").trim().isEmpty()) {
                sb.append("\n實際翻譯：✗ 未填金鑰，先用 ML Kit。");
            } else {
                try {
                    long t0 = System.currentTimeMillis();
                    String out = cloudTranslateKind(
                            "えっ、マジで？昨日の配信めっちゃ面白かったのに、途中で寝落ちしちゃった",
                            "zh-TW", "繁體中文", "subtitle", null);
                    sb.append("\n實際翻譯（日文→繁中）：✓ ")
                            .append(System.currentTimeMillis() - t0)
                            .append("ms\n測試句譯文：").append(out.trim());
                } catch (Exception e) {
                    sb.append("\n實際翻譯：✗ ").append(e.getMessage())
                            .append("（")
                            .append(TranslateTemplatesCore.fallbackNote(kind,
                                    fallbackIdx()))
                            .append("）");
                }
            }
            sb.append("\n目前翻譯引擎：").append(currentTranslateEngineName());
            String result = sb.toString();
            setStatus("範本連線測試結果：\n" + result);
            ui.post(() -> {
                if (cloudDiagInfo != null) cloudDiagInfo.setText(result);
            });
        });
    }

    private void testCloudDetailed() {
        saveSettings();
        setStatus("分項測試雲端連線中（GET /models，不送翻譯內容）…");
        net.execute(() -> {
            StringBuilder sb = new StringBuilder();
            sb.append(probeEndpoint("翻譯", prefs.getString("trEndpoint", ""),
                    prefs.getString("trKey", ""), prefs.getString("trModel", "")));
            sb.append('\n').append(probeEndpoint("辨識STT", prefs.getString("sttEndpoint", ""),
                    prefs.getString("sttKey", ""), prefs.getString("sttModel", "")));
            String ocrModel = prefs.getString("ocrModel", "").trim();
            String ocrBase = prefs.getString("ocrEndpoint", "").trim();
            if (!ocrModel.isEmpty() || !ocrBase.isEmpty()) {
                String ocrKey = prefs.getString("ocrKey", "").trim();
                sb.append('\n').append(probeEndpoint("OCR視覺",
                        ocrBase.isEmpty() ? prefs.getString("trEndpoint", "") : ocrBase,
                        ocrKey.isEmpty() ? prefs.getString("trKey", "") : ocrKey, ocrModel));
            } else sb.append("\nOCR視覺：未設定（用本地 ML Kit OCR）");
            String out = sb.toString();
            setStatus("雲端分項測試結果：\n" + out);
            ui.post(() -> { if (cloudDiagInfo != null) cloudDiagInfo.setText(out); });
        });
    }
    private void testLocalServices() {
        saveSettings();
        setStatus("測試本地服務中（Windows 本地版 / Ollama / LM Studio）…");
        net.execute(() -> {
            StringBuilder sb = new StringBuilder();
            String local = prefs.getString("localUrl", "").trim();
            if (!local.isEmpty()) {
                try {
                    long t0 = System.currentTimeMillis();
                    HttpURLConnection c = open(localBase() + "/api/status", "GET", cloudTimeoutMs());
                    addLocalToken(c);
                    readJson(c);
                    sb.append("Windows 本地版：✓ 可達（").append(System.currentTimeMillis() - t0)
                            .append("ms）");
                } catch (Exception e) {
                    sb.append("Windows 本地版：✗ ").append(e.getMessage())
                            .append("（確認電腦已開本地版、手機同 Wi-Fi、IP/token 正確）");
                }
            } else sb.append("Windows 本地版：未填位址");
            String[][] eps = {{"翻譯端點", "trEndpoint", "trKey", "trModel"},
                    {"辨識端點", "sttEndpoint", "sttKey", "sttModel"},
                    {"OCR端點", "ocrEndpoint", "ocrKey", "ocrModel"}};
            boolean anyLocal = false;
            for (String[] e : eps) {
                String ep = prefs.getString(e[1], "");
                if (isLocalEndpoint(ep)) {
                    anyLocal = true;
                    sb.append('\n').append(probeEndpoint(e[0] + "（本地）", ep,
                            prefs.getString(e[2], ""), prefs.getString(e[3], "")));
                }
            }
            if (!anyLocal) sb.append("\nOllama/LM Studio：目前端點不是本地位址"
                    + "（在供應商範本選 Ollama/LM Studio 套用後，把 IP 改成電腦區網 IP 再測）");
            String out = sb.toString();
            setStatus("本地服務測試結果：\n" + out);
            ui.post(() -> { if (localSvcInfo != null) localSvcInfo.setText(out); });
        });
    }
    private void fetchModelList(String label, EditText endpointF, EditText keyF, EditText modelF) {
        saveSettings();
        String base = endpointF.getText().toString().trim().replaceAll("/+$", "");
        if (base.isEmpty()) { toast("先填" + label + "端點位址"); return; }
        setStatus("取得" + label + "模型清單中（GET /models）…");
        net.execute(() -> {
            try {
                String[] r = httpGetRaw(base + "/models", keyF.getText().toString());
                int code = Integer.parseInt(r[0]);
                if (code < 200 || code >= 300)
                    throw new Exception(BilibiliCore.friendlyHttpError(code,
                            r[1], base.startsWith(BilibiliCore.INDEX_ENDPOINT))
                            + "（仍可直接手填模型名）");
                ArrayList<String> ids = parseModelIds(r[1]);
                if (ids.isEmpty()) throw new Exception("清單為空或格式不同，請手填模型名");
                String[] arr = ids.toArray(new String[0]);
                ui.post(() -> new AlertDialog.Builder(this)
                        .setTitle("選" + label + "模型（" + arr.length + " 個）")
                        .setItems(arr, (d, w) -> {
                            modelF.setText(arr[w]);
                            saveSettings(); updateSettingsDiag();
                            setStatus(label + "模型已設為 " + arr[w] + "（自動套用）");
                        }).setNegativeButton("取消（手填）", null).show());
            } catch (Exception e) {
                setStatus("取得" + label + "模型清單失敗：" + e.getMessage()
                        + "。仍可直接手填模型名。");
            }
        });
    }
    private String hostOf(String url) {
        try {
            String h = Uri.parse(url == null ? "" : url).getHost();
            return h != null ? h : "(未填)";
        } catch (Exception e) { return "(位址格式異常)"; }
    }
    private String effectiveSettingsText() {
        boolean cloudOn = prefs.getBoolean("cloudEnabled", false);
        return "目前設定：\n"
            + "① 語音轉文字（辨識）：" + (cloudSttReady()
                    && !modelPackReady(packForEngine(engineIdx()))
                    ? "雲端辨識 STT，不需下載本地模型｜"
                    : "本地模型｜")
            + ENGINE_NAMES[engineIdx()] + "｜執行緒 "
            + PERF_THREADS[perfIdx()] + "｜裝置分級 " + deviceTier()
            + "（CPU ONNX int8 預設）\n"
            + "雲端：" + (cloudOn ? "開啟" : "關閉（本地）") + "｜備援 "
            + FALLBACK_NAMES[fallbackIdx()] + "\n"
            + "② 文字翻譯：" + (cloudEnabledFor("video")
                    ? "雲端翻譯，不需下載模型｜" : "ML Kit 裝置端｜")
            + hostOf(prefs.getString("trEndpoint", "")) + "／"
            + prefs.getString("trModel", "(未填)") + "／金鑰"
            + (BilibiliCore.isIndexEndpoint(prefs.getString("trEndpoint", ""))
                    ? "免金鑰（B站 AI）"
                    : prefs.getString("trKey", "").isEmpty() ? "未填" : "已填（遮罩）")
            + "\n"
            + "目前翻譯引擎：" + currentTranslateEngineName() + "\n"
            + "B站 AI 翻譯（Index-Translate）："
            + (indexTemplateEnabled() ? "已啟用" : "未啟用（非預設）")
            + "｜PLaMo/Hy-MT3/本地範本："
            + (translateTemplateEnabled() ? translateTemplateId()
                    : "未套用（非預設）")
            + "｜精修：" + (refineEnabled() ? "開" : "關")
            + "｜實際快速引擎：" + (cloudEnabledFor("video")
                    ? hostOf(prefs.getString("trEndpoint", "")) + "／"
                            + prefs.getString("trModel", "")
                    : "ML Kit 裝置端") + "\n"
            + "辨識STT：" + hostOf(prefs.getString("sttEndpoint", "")) + "／"
            + (prefs.getString("sttModel", "").isEmpty() ? "(未填)" : prefs.getString("sttModel", ""))
            + "／金鑰" + (prefs.getString("sttKey", "").isEmpty() ? "未填" : "已填（遮罩）") + "\n"
            + "圖文OCR引擎：" + OCR_ENGINE_NAMES[ocrEngineIdx()]
            + "（PP-OCRv6 模型" + (PpOcrEngine.isReady(getFilesDir()) ? "已下載" : "未下載") + "）"
            + "／OCR視覺模型：" + (prefs.getString("ocrModel", "").trim().isEmpty()
                    ? "未設定" : prefs.getString("ocrModel", ""))
            + "\n逾時 " + TIMEOUT_SECS[prefIdx("cloudTimeoutIdx", 1, TIMEOUT_SECS.length)]
            + " 秒｜" + RETRY_NAMES[cloudRetries()] + "｜溫度 " + cloudTemp()
            + "｜串流 " + (prefs.getBoolean("cloudStream", false) ? "開" : "關") + "\n"
            + "雲端用量：呼叫 " + prefs.getInt("cloudCalls", 0) + " 次、送出約 "
            + prefs.getInt("cloudChars", 0) + " 字、失敗 " + prefs.getInt("cloudFailures", 0)
            + " 次（費用依供應商計）。";
    }
    private void updateSettingsDiag() {
        ui.post(() -> {
            if (settingsInfo != null) settingsInfo.setText(effectiveSettingsText());
            if (cloudDiagInfo != null && cloudDiagInfo.getText().toString().isEmpty())
                cloudDiagInfo.setText(effectiveSettingsText());
        });
        refreshIndexCard();
    }
    private void refreshCloudBoxes() {
        if (cloudBox != null) cloudBox.setChecked(prefs.getBoolean("cloudEnabled", false));
        String[] keys = {"cloud_video", "cloud_conv", "cloud_voice", "cloud_text"};
        for (int i = 0; i < keys.length; i++)
            if (cloudFeatBoxes[i] != null)
                cloudFeatBoxes[i].setChecked(prefs.getBoolean(keys[i], true));
        if (cloudStreamBox != null)
            cloudStreamBox.setChecked(prefs.getBoolean("cloudStream", false));
    }
    // 設定匯出/匯入 JSON：白名單欄位，絕不含金鑰/token
    private static final String[] EXPORT_STR = {"targetLang", "localUrl", "sttEndpoint",
            "sttModel", "trEndpoint", "trModel", "ocrEndpoint", "ocrModel", "recentUrl",
            "glossary", "translateTemplateId"};
    private static final String[] EXPORT_INT = {"modeGroup", "micSub", "micSensIdx",
            "sourceLangIdx", "backend", "engineIdx", "perfIdx", "featureIdx",
            "subtitleBgIdx", "convLangA", "convLangB", "providerIdx", "fallbackIdx",
            "cloudTimeoutIdx", "cloudRetryIdx", "cloudTempIdx", "chatMode", "chatLangIdx",
            "ocrEngineIdx"};
    private static final String[] EXPORT_BOOL = {"bilingual", "subtitleTop", "subtitleVisible", "convTts",
            "convRotate", "cloudEnabled", "cloud_video", "cloud_conv", "cloud_voice",
            "cloud_text", "cloudStream", "chatEnabled", "chatOnlyTranslated",
            "indexTemplateEnabled", "indexRefineEnabled", "biliDanmakuOn"};
    private void exportSettings() {
        saveSettings();
        try {
            JSONObject o = new JSONObject();
            o.put("app", "AITranslator-settings");
            o.put("version", "1.6.27");
            o.put("note", "不含任何金鑰/token，匯入後需重新填金鑰");
            for (String k : EXPORT_STR) o.put(k, prefs.getString(k, ""));
            for (String k : EXPORT_INT) o.put(k, prefs.getInt(k, 0));
            for (String k : EXPORT_BOOL) o.put(k, prefs.getBoolean(k, false));
            o.put("fontSize", (double) prefs.getFloat("fontSize", 20f));
            String json = o.toString(2);
            if (fSettingsJson != null) fSettingsJson.setText(json);
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("settings", json));
            setStatus("設定已匯出到下方欄位並複製（不含金鑰/token）。");
        } catch (Exception e) { setStatus("匯出失敗：" + e.getMessage()); }
    }
    private void importSettings() {
        if (fSettingsJson == null) return;
        String raw = fSettingsJson.getText().toString().trim();
        if (raw.isEmpty()) { toast("先貼上設定 JSON"); return; }
        try {
            JSONObject o = new JSONObject(raw);
            boolean hadSecret = o.has("trKey") || o.has("sttKey") || o.has("ocrKey")
                    || o.has("localToken");
            SharedPreferences.Editor ed = prefs.edit();
            for (String k : EXPORT_STR) if (o.has(k)) ed.putString(k, o.optString(k, ""));
            for (String k : EXPORT_INT) if (o.has(k)) ed.putInt(k, o.optInt(k, 0));
            for (String k : EXPORT_BOOL) if (o.has(k)) ed.putBoolean(k, o.optBoolean(k, false));
            if (o.has("fontSize")) ed.putFloat("fontSize", (float) o.optDouble("fontSize", 20));
            ed.apply();
            loadSettingsIntoUi(); refreshCloudBoxes(); updateSettingsDiag(); updateOnnxInfo();
            setStatus("設定已匯入（金鑰不匯入"
                    + (hadSecret ? "，JSON 內的金鑰欄位已忽略" : "") + "，請重新確認金鑰）。");
        } catch (Exception e) {
            setStatus("匯入失敗：JSON 格式不對（" + e.getMessage() + "），設定未變更。");
        }
    }
    private void resetSettings() {
        new AlertDialog.Builder(this)
                .setTitle("恢復預設設定？")
                .setMessage("清除設定與金鑰，模型檔保留。")
                .setPositiveButton("恢復預設", (d, w) -> {
                    prefs.edit().clear()
                            .putBoolean("v15ModeMigrated", true)
                            .putBoolean("v153PerfMigrated", true)
                            .putBoolean("v163WhisperRemoved", true)
                            .putBoolean("v163ModeGroups", true).apply();
                    fontSize = 20f;
                    loadSettingsIntoUi(); refreshCloudBoxes();
                    updateSettingsDiag(); updateOnnxInfo();
                    setStatus("已恢復預設：本地辨識/翻譯、雲端關閉。模型檔保留。");
                }).setNegativeButton("取消", null).show();
    }
    private void bindSpinner(Spinner sp, String key) {
        sp.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> p, View v, int pos, long id) {
                if (!uiReady || loadingSettings) return;
                prefs.edit().putInt(key, pos).apply();
                updateSettingsDiag();
            }
            @Override public void onNothingSelected(AdapterView<?> p) {}
        });
    }
    private void autoSaveField(EditText f) {
        f.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int a, int b, int c) {}
            @Override public void onTextChanged(CharSequence s, int a, int b, int c) {}
            @Override public void afterTextChanged(Editable s) {
                if (!uiReady || loadingSettings) return;
                saveSettings(); updateSettingsDiag();
            }
        });
    }
    private void translatePlainText(String text) {
        if (text == null || text.trim().isEmpty()) { toast("先貼上或辨識出文字"); return; }
        String t = text.trim();
        boolean cloud = cloudEnabledFor("text");
        if (cloud && fallbackIdx() != 1) {
            cloudTranslatePlain(t, fallbackIdx() != 2);
            return;
        }
        textResult.setText("本地翻譯中…（首次需下載語言模型）");
        translatePlainLocal(t, () -> {
            if (cloud && fallbackIdx() == 1) {
                textResult.setText("本地翻譯失敗，改用雲端（文字會送雲端服務）…");
                cloudTranslatePlain(t, false);
            }
        });
    }
    private void cloudTranslatePlain(String t, boolean fallbackLocal) {
        textResult.setText("雲端翻譯中（文字會送雲端服務）…");
        net.execute(() -> {
            try {
                String out = cloudTranslate(t,
                        LANG_NAMES[langSpinner.getSelectedItemPosition()]);
                if ("zh-TW".equals(targetLang())) out = TraditionalChinese.convert(out);
                String f = out;
                ui.post(() -> textResult.setText(f));
            } catch (Exception e) {
                ui.post(() -> {
                    if (fallbackLocal) {
                        textResult.setText("雲端翻譯失敗（" + e.getMessage()
                                + "），自動退回本地翻譯…");
                        translatePlainLocal(t, null);
                    } else {
                        textResult.setText("雲端翻譯失敗：" + e.getMessage()
                                + "（備援設定為不退回本地，可在進階設定改備援順序）");
                    }
                });
            }
        });
    }
    private void translatePlainLocal(String t, Runnable onFail) {
        String base = sourceBase();
        if ("auto".equals(base)) base = detectSourceBase(t);
        String srcMl = mlLang(base), tgtMl = mlLang(targetLang());
        if (srcMl.equals(tgtMl)) {
            textResult.setText("zh-TW".equals(targetLang())
                    ? TraditionalChinese.convert(t) : t);
            return;
        }
        Translator tr = translatorFor(srcMl, tgtMl);
        tr.downloadModelIfNeeded(new DownloadConditions.Builder().build())
            .addOnSuccessListener(v -> tr.translate(t)
                .addOnSuccessListener(out -> {
                    String o = out.trim();
                    if ("zh-TW".equals(targetLang()) && "zh".equals(tgtMl))
                        o = TraditionalChinese.convert(o);
                    textResult.setText(o);
                })
                .addOnFailureListener(e -> {
                    textResult.setText("本地翻譯失敗：" + e.getMessage());
                    if (onFail != null) onFail.run();
                }))
            .addOnFailureListener(e -> {
                textResult.setText("本地語言模型下載失敗：" + e.getMessage()
                        + "（請確認網路）");
                if (onFail != null) onFail.run();
            });
    }
    // ---------- v1.6.18 圖文 OCR 引擎（ML Kit 預設／PP-OCRv6 small／雲端視覺） ----------
    private boolean cloudOcrConfigured() {
        return cloudEnabledFor("text")
                && !prefs.getString("ocrModel", "").trim().isEmpty();
    }
    /** 目前生效的 OCR 引擎：0 ML Kit、1 PP-OCRv6、2 雲端視覺。
     *  舊設定無 ocrEngineIdx 時保留舊行為（已設定雲端視覺就用雲端，否則 ML Kit）。 */
    private int ocrEngineIdx() {
        if (prefs.contains("ocrEngineIdx")) {
            int i = prefs.getInt("ocrEngineIdx", 0);
            return (i >= 0 && i < OCR_ENGINE_NAMES.length) ? i : 0;
        }
        return cloudOcrConfigured() && fallbackIdx() != 1 ? 2 : 0;
    }
    private void updateOcrEngineUi() {
        if (ocrEngineInfo == null) return;
        int idx = ocrEngineIdx();
        boolean ppReady = PpOcrEngine.isReady(getFilesDir());
        StringBuilder sb = new StringBuilder();
        sb.append("目前引擎：").append(OCR_ENGINE_NAMES[idx]).append("。");
        if (idx == 0) sb.append("離線免下載。");
        else if (idx == 1) {
            sb.append(ppReady ? "模型已下載，離線 CPU 辨識。"
                    : "模型尚未下載（約 " + PpOcrEngine.sizeText() + "），下載前會先確認。");
            sb.append("不支援語系自動退回 ML Kit。");
        } else {
            sb.append(cloudOcrConfigured()
                    ? "圖片送雲端辨識（注意隱私/費用）。"
                    : "未設定雲端視覺，先用 ML Kit。");
        }
        if (translateTemplateEnabled())
            sb.append("\n").append(TranslateTemplatesCore.TEXT_ONLY_NOTE);
        sb.append("\nPP-OCRv6 模型：").append(ppReady
                ? "已下載（" + PpOcrEngine.sizeText() + "，Apache-2.0）"
                : "未下載（約 " + PpOcrEngine.sizeText() + "，確認後才下載）");
        ocrEngineInfo.setText(sb.toString());
        if (ocrDownloadBtn != null) {
            ocrDownloadBtn.setText(ocrDownloading ? "取消下載" : "下載 PP-OCRv6 模型");
            ocrDownloadBtn.setVisibility(ppReady && !ocrDownloading ? View.GONE : View.VISIBLE);
        }
        if (ocrDeleteBtn != null)
            ocrDeleteBtn.setVisibility(ppReady ? View.VISIBLE : View.GONE);
    }
    private void confirmPpOcrDownload(Uri afterReady) {
        if (ocrDownloading) { ocrDownloadCancel = true; return; }
        if (PpOcrEngine.isReady(getFilesDir())) {
            if (afterReady != null) runOcr(afterReady);
            return;
        }
        new AlertDialog.Builder(this)
                .setTitle("下載 PP-OCRv6 模型？")
                .setMessage("約 " + PpOcrEngine.sizeText()
                        + "，離線辨識（Apache-2.0）；不支援語系退回 ML Kit。建議 Wi-Fi。")
                .setPositiveButton("下載", (d, w) -> startPpOcrDownload(afterReady))
                .setNegativeButton("先用 ML Kit", (d, w) -> {
                    if (afterReady != null) {
                        setOcrDiag("先用 ML Kit 辨識。");
                        runOcrWithEngine(afterReady, 0);
                    }
                }).show();
    }
    private void startPpOcrDownload(Uri afterReady) {
        ocrDownloading = true;
        ocrDownloadCancel = false;
        pendingOcrUri = afterReady;
        ui.post(() -> {
            if (ocrProgressBar != null) {
                ocrProgressBar.setVisibility(View.VISIBLE);
                ocrProgressBar.setProgress(0);
            }
            updateOcrEngineUi();
            setOcrDiag("PP-OCRv6 模型下載中（約 " + PpOcrEngine.sizeText() + "）…");
        });
        net.execute(() -> {
            try {
                PpOcrEngine.download(getFilesDir(), (done, total, name) -> ui.post(() -> {
                    int pct = total > 0 ? (int) (done * 100 / total) : 0;
                    if (ocrProgressBar != null) ocrProgressBar.setProgress(pct);
                    setOcrDiag("PP-OCRv6 模型下載中 " + pct + "%（"
                            + (done / 1048576) + "/" + (total / 1048576)
                            + "MiB，" + name + "），可按「取消下載」停止。");
                }), () -> ocrDownloadCancel);
                ui.post(() -> {
                    ocrDownloading = false;
                    if (ocrProgressBar != null) ocrProgressBar.setVisibility(View.GONE);
                    updateOcrEngineUi();
                    setOcrDiag("PP-OCRv6 模型下載完成並通過 SHA-256 驗證，可離線辨識。");
                    Uri pending = pendingOcrUri;
                    pendingOcrUri = null;
                    if (pending != null) runOcr(pending);
                });
            } catch (Exception e) {
                ui.post(() -> {
                    ocrDownloading = false;
                    if (ocrProgressBar != null) ocrProgressBar.setVisibility(View.GONE);
                    updateOcrEngineUi();
                    setOcrDiag("PP-OCRv6 模型下載未完成：" + e.getMessage()
                            + "。未啟用半套模型，OCR 退回 ML Kit。");
                    Uri pending = pendingOcrUri;
                    pendingOcrUri = null;
                    if (pending != null) runOcrWithEngine(pending, 0);
                });
            }
        });
    }
    private void confirmDeletePpOcr() {
        new AlertDialog.Builder(this)
                .setTitle("刪除 PP-OCRv6 模型？")
                .setMessage("刪除後需重新下載，ML Kit 不受影響。")
                .setPositiveButton("刪除", (d, w) -> {
                    boolean ok = PpOcrEngine.deleteAll(getFilesDir());
                    updateOcrEngineUi();
                    setOcrDiag(ok ? "PP-OCRv6 模型已刪除，OCR 退回 ML Kit（預設）。"
                            : "PP-OCRv6 模型刪除未完全成功，請稍後再試。");
                }).setNegativeButton("取消", null).show();
    }
    private void setOcrDiag(String msg) {
        if (ocrDiagInfo != null) ocrDiagInfo.setText("OCR 診斷：" + msg);
    }
    private void runOcr(Uri uri) { runOcrWithEngine(uri, ocrEngineIdx()); }
    private void runOcrWithEngine(Uri uri, int engine) {
        try {
            Bitmap bmp;
            try (java.io.InputStream in = getContentResolver().openInputStream(uri)) {
                bmp = BitmapFactory.decodeStream(in);
            }
            if (bmp == null) { textResult.setText("圖片讀取失敗，請換一張圖片或截圖。"); return; }
            if (engine == 2) {
                if (!cloudOcrConfigured()) {
                    setOcrDiag("雲端視覺未設定，這張改用 ML Kit。");
                    startMlKitOcr(bmp, "");
                    return;
                }
                long t0 = System.currentTimeMillis();
                textResult.setText("雲端 OCR 視覺辨識中（圖片會送雲端服務）…");
                net.execute(() -> {
                    try {
                        String t = cloudOcrVision(bmp).trim();
                        long ms = System.currentTimeMillis() - t0;
                        ui.post(() -> {
                            if (t.isEmpty()) {
                                if (fallbackIdx() == 2) {
                                    setOcrDiag("雲端視覺沒有辨識到文字（耗時 " + ms
                                            + "ms），備援設定為不退回本地。請換更清晰截圖。");
                                    textResult.setText("雲端 OCR 沒有辨識到文字。請換更清晰截圖再試。");
                                    return;
                                }
                                setOcrDiag("雲端視覺沒有辨識到文字（耗時 " + ms
                                        + "ms），改用本地 OCR…");
                                startLocalOcr(bmp, "雲端無文字退回：");
                                return;
                            }
                            setOcrDiag("實際引擎：雲端視覺模型，耗時 " + ms + "ms，"
                                    + t.split("\\n").length + " 行。");
                            textInput.setText(t);
                            translatePlainText(t);
                        });
                    } catch (Exception e) {
                        ui.post(() -> {
                            if (fallbackIdx() == 2) {
                                setOcrDiag("雲端視覺失敗：" + e.getMessage()
                                        + "（備援設定為不退回本地）");
                                textResult.setText("雲端 OCR 失敗：" + e.getMessage()
                                        + "（備援設定為不退回本地）");
                            } else {
                                setOcrDiag("雲端視覺失敗（" + e.getMessage()
                                        + "），自動退回本地 OCR…");
                                startLocalOcr(bmp, "雲端失敗退回：");
                            }
                        });
                    }
                });
                return;
            }
            if (engine == 1) {
                if (!PpOcrEngine.isReady(getFilesDir())) {
                    confirmPpOcrDownload(uri);
                    return;
                }
                if (!PpOcrCore.supportsSource(sourceBase())) {
                    setOcrDiag("PP-OCRv6 small 不支援目前來源語系（" + sourceBase()
                            + "，如韓文），這張圖退回 ML Kit 對應語系模型。");
                    startMlKitOcr(bmp, "PP-OCRv6 不支援此語系退回：");
                    return;
                }
                startPpOcr(bmp, "");
                return;
            }
            startMlKitOcr(bmp, "");
        } catch (Exception e) {
            textResult.setText("圖片開啟失敗：" + e.getMessage());
        }
    }
    /** 本地退回鏈：PP-OCRv6 已下載且語系支援就用它，否則 ML Kit。 */
    private void startLocalOcr(Bitmap bmp, String note) {
        if (PpOcrEngine.isReady(getFilesDir())
                && PpOcrCore.supportsSource(sourceBase())) startPpOcr(bmp, note);
        else startMlKitOcr(bmp, note);
    }
    private void startPpOcr(Bitmap bmp, String note) {
        textResult.setText("PP-OCRv6 small 離線辨識中（CPU）…");
        int threads = perfIdx() == 0 ? 2 : 4;
        net.execute(() -> {
            try {
                PpOcrEngine.Result r = PpOcrEngine.recognize(getFilesDir(), bmp, threads);
                ui.post(() -> {
                    if (r.text.trim().isEmpty()) {
                        setOcrDiag(note + "PP-OCRv6 沒有辨識到文字（耗時 " + r.elapsedMs
                                + "ms），自動改用 ML Kit 再試…");
                        startMlKitOcr(bmp, "PP-OCRv6 無文字退回：");
                        return;
                    }
                    String conf = String.format(java.util.Locale.US, "%.0f%%", r.confidence * 100);
                    setOcrDiag(note + "實際引擎：PP-OCRv6 small（離線 CPU），耗時 "
                            + r.elapsedMs + "ms，" + r.lines + " 行，平均信心 " + conf + "。"
                            + (r.confidence < 0.60f
                                ? "信心偏低，結果可能有誤；可改選 ML Kit/雲端視覺或換更清晰截圖。"
                                : ""));
                    textInput.setText(r.text);
                    translatePlainText(r.text);
                });
            } catch (Exception e) {
                ui.post(() -> {
                    setOcrDiag(note + "PP-OCRv6 辨識失敗（" + e.getMessage()
                            + "），自動退回 ML Kit…");
                    startMlKitOcr(bmp, "PP-OCRv6 失敗退回：");
                });
            }
        });
    }
    private void startMlKitOcr(Bitmap bmp, String note) {
        String base = sourceBase();
        TextRecognizer recognizer;
        String script;
        if (base.startsWith("zh") || "yue".equals(base)) {
            recognizer = TextRecognition.getClient(new ChineseTextRecognizerOptions.Builder().build());
            script = "中文";
        } else if ("ja".equals(base)) {
            recognizer = TextRecognition.getClient(new JapaneseTextRecognizerOptions.Builder().build());
            script = "日文";
        } else if ("ko".equals(base)) {
            recognizer = TextRecognition.getClient(new KoreanTextRecognizerOptions.Builder().build());
            script = "韓文";
        } else {
            recognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS);
            script = "拉丁字母（英/西/法/德等）";
        }
        long t0 = System.currentTimeMillis();
        textResult.setText("ML Kit OCR 辨識中（" + script + "，離線）…");
        recognizer.process(InputImage.fromBitmap(bmp, 0))
            .addOnSuccessListener(result -> {
                String t = result.getText().trim();
                recognizer.close();
                long ms = System.currentTimeMillis() - t0;
                if (t.isEmpty()) {
                    setOcrDiag(note + "ML Kit（" + script + "）沒有辨識到文字（耗時 "
                            + ms + "ms）。請確認圖片清晰、來源語言正確，"
                            + "或改選 PP-OCRv6/雲端視覺、換截圖再試。");
                    textResult.setText("沒有辨識到文字。請確認圖片清晰、來源語言正確（目前 " + script + "），或換截圖再試。");
                    return;
                }
                setOcrDiag(note + "實際引擎：ML Kit OCR（" + script + "，離線），耗時 "
                        + ms + "ms，" + t.split("\\n").length + " 行。");
                textInput.setText(t);
                translatePlainText(t);
            })
            .addOnFailureListener(e -> {
                recognizer.close();
                setOcrDiag(note + "ML Kit OCR 失敗：" + e.getMessage()
                        + "。可改選其他 OCR 引擎或貼文字直接翻譯。");
                textResult.setText("OCR 失敗：" + e.getMessage() + "。可改貼文字直接翻譯。");
            });
    }

    // ---------- v1.6.6 對話翻譯（雙語面對面） ----------
    private void buildConversationUi() {
        LinearLayout row = new LinearLayout(this);
        voiceSingleBtn = btn("單向翻譯");
        voiceConvBtn = btn("💬 對話翻譯（雙語）");
        for (Button b : new Button[]{voiceSingleBtn, voiceConvBtn}) {
            b.setMinWidth(0);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0,
                    ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(10); b.setLayoutParams(lp);
            row.addView(b);
        }
        voiceSection.addView(row);
        convSection = new LinearLayout(this);
        convSection.setOrientation(LinearLayout.VERTICAL);
        voiceSection.addView(convSection);
        TextView hint = infoText();
        hint.setText("上下各按按鈕說話，說完再按一次停止。");
        convSection.addView(hint);
        LinearLayout langRow = new LinearLayout(this);
        convLangA = spinner(LANG_NAMES); convLangB = spinner(LANG_NAMES);
        convLangA.setSelection(prefs.getInt("convLangA", 0));
        convLangB.setSelection(prefs.getInt("convLangB", 3));
        Button swap = btn("⇄ 交換");
        for (View v : new View[]{convLangA, swap, convLangB}) {
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0,
                    ViewGroup.LayoutParams.WRAP_CONTENT, v == swap ? 0.6f : 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(8); v.setLayoutParams(lp);
            langRow.addView(v);
        }
        convSection.addView(langRow);
        AdapterView.OnItemSelectedListener langL = new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> p, View v, int pos, long id) {
                if (!uiReady) return;
                prefs.edit().putInt("convLangA", convLangA.getSelectedItemPosition())
                        .putInt("convLangB", convLangB.getSelectedItemPosition()).apply();
                updateConvTitles();
            }
            @Override public void onNothingSelected(AdapterView<?> p) {}
        };
        convLangA.setOnItemSelectedListener(langL);
        convLangB.setOnItemSelectedListener(langL);
        swap.setOnClickListener(v -> {
            int a = convLangA.getSelectedItemPosition(), b = convLangB.getSelectedItemPosition();
            convLangA.setSelection(b); convLangB.setSelection(a);
            prefs.edit().putInt("convLangA", b).putInt("convLangB", a).apply();
            updateConvTitles();
        });
        LinearLayout optRow = new LinearLayout(this);
        convRotateBox = new CheckBox(this);
        convRotateBox.setText("對方區旋轉180°");
        convRotateBox.setTextColor(C_TEXT);
        convRotateBox.setChecked(prefs.getBoolean("convRotate", true));
        convTtsBox = new CheckBox(this);
        convTtsBox.setText("朗讀譯文（TTS）");
        convTtsBox.setTextColor(C_TEXT);
        convTtsBox.setChecked(prefs.getBoolean("convTts", false));
        optRow.addView(convRotateBox); optRow.addView(convTtsBox);
        convSection.addView(optRow);
        convRotateBox.setOnCheckedChangeListener((b, c) -> {
            prefs.edit().putBoolean("convRotate", c).apply(); applyConvRotation();
        });
        convTtsBox.setOnCheckedChangeListener((b, c) ->
            prefs.edit().putBoolean("convTts", c).apply());
        // 上區＝對方（B），下區＝自己（A）
        convTopPanel = new LinearLayout(this); convTopPanel.setOrientation(LinearLayout.VERTICAL);
        convTopPanel.setBackground(rounded(C_CARD, 14, C_STROKE, 1));
        convTopPanel.setPadding(dp(14), dp(12), dp(14), dp(12));
        convTitleB = label("對方"); convTopPanel.addView(convTitleB);
        convResultB = infoText(); convResultB.setTextSize(20); convResultB.setTextColor(C_TEXT);
        convResultB.setText("譯文會顯示在這裡"); convTopPanel.addView(convResultB);
        convBtnB = btn("🎙 按一下開始說話"); stylePrimary(convBtnB);
        convBtnB.setMinHeight(dp(64)); convBtnB.setTextSize(18);
        convBtnB.setOnClickListener(v -> toggleConvRecording(1));
        convTopPanel.addView(convBtnB);
        LinearLayout.LayoutParams topLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        topLp.topMargin = dp(10); convTopPanel.setLayoutParams(topLp);
        convSection.addView(convTopPanel);
        convBottomPanel = new LinearLayout(this); convBottomPanel.setOrientation(LinearLayout.VERTICAL);
        convBottomPanel.setBackground(rounded(C_CARD, 14, C_STROKE, 1));
        convBottomPanel.setPadding(dp(14), dp(12), dp(14), dp(12));
        convTitleA = label("我"); convBottomPanel.addView(convTitleA);
        convResultA = infoText(); convResultA.setTextSize(20); convResultA.setTextColor(C_TEXT);
        convResultA.setText("譯文會顯示在這裡"); convBottomPanel.addView(convResultA);
        convBtnA = btn("🎙 按一下開始說話"); stylePrimary(convBtnA);
        convBtnA.setMinHeight(dp(64)); convBtnA.setTextSize(18);
        convBtnA.setOnClickListener(v -> toggleConvRecording(0));
        convBottomPanel.addView(convBtnA);
        LinearLayout.LayoutParams botLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        botLp.topMargin = dp(10); convBottomPanel.setLayoutParams(botLp);
        convSection.addView(convBottomPanel);
        convInfo = infoText(); convInfo.setTextColor(C_TEXT);
        convSection.addView(convInfo);
        convSection.addView(label("對話紀錄"));
        convHistory = infoText(); convHistory.setTextSize(15); convHistory.setTextColor(C_TEXT);
        convHistory.setText("（尚無紀錄）");
        convSection.addView(convHistory);
        LinearLayout histRow = new LinearLayout(this);
        Button copyH = btn("複製紀錄"), clearH = btn("清除紀錄");
        copyH.setOnClickListener(v -> {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("conversation", convHistory.getText()));
            toast("已複製對話紀錄");
        });
        clearH.setOnClickListener(v -> convHistory.setText("（尚無紀錄）"));
        for (Button b : new Button[]{copyH, clearH}) {
            b.setMinWidth(0);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0,
                    ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(8); b.setLayoutParams(lp);
            histRow.addView(b);
        }
        convSection.addView(histRow);
        voiceSingleBtn.setOnClickListener(v -> setConvMode(false));
        voiceConvBtn.setOnClickListener(v -> setConvMode(true));
        updateConvTitles(); applyConvRotation();
        setConvMode(prefs.getBoolean("convMode", false));
    }
    private void setConvMode(boolean conv) {
        prefs.edit().putBoolean("convMode", conv).apply();
        if (convSection != null) convSection.setVisibility(conv ? View.VISIBLE : View.GONE);
        if (voiceResult != null) voiceResult.setVisibility(conv ? View.GONE : View.VISIBLE);
        if (conv) convSetInfo("選好兩種語言，任一區按按鈕開始說話，說完再按一次。");
    }
    private void applyConvRotation() {
        if (convTopPanel != null)
            convTopPanel.setRotation(convRotateBox != null && convRotateBox.isChecked() ? 180f : 0f);
    }
    private String convLangCode(int side) {
        Spinner sp = side == 0 ? convLangA : convLangB;
        return LANG_CODES[sp.getSelectedItemPosition()];
    }
    private String convLangName(int side) {
        Spinner sp = side == 0 ? convLangA : convLangB;
        return LANG_NAMES[sp.getSelectedItemPosition()];
    }
    private void updateConvTitles() {
        if (convTitleA == null) return;
        convTitleA.setText("我（" + convLangName(0) + " → " + convLangName(1) + "）");
        convTitleB.setText("對方（" + convLangName(1) + " → " + convLangName(0) + "）");
        int ra = recommendedEngineFor(convLangCode(0)), rb = recommendedEngineFor(convLangCode(1));
        if (ra < 0 || rb < 0)
            convSetInfo("注意：目前選的語言有一邊手機端無適用引擎，"
                + "請改選支援語系（中/英/日/韓/粵/阿/印尼/俄/泰/越），或用電腦本地版後端。");
        else convSetInfo("我：" + recommendationReason(convLangCode(0))
                + " 對方：" + recommendationReason(convLangCode(1)));
    }
    private String senseVoiceLangFor(String code) {
        if (code.startsWith("zh")) return "zh";
        if ("en".equals(code) || "ja".equals(code) || "ko".equals(code) || "yue".equals(code))
            return code;
        return null;
    }
    private void convSetInfo(String s) { ui.post(() -> { if (convInfo != null) convInfo.setText(s); }); }
    private void toggleConvRecording(int side) {
        if (convRecordingSide == side) { convStop = true; return; }
        if (convRecordingSide >= 0) { toast("另一邊正在錄音，先按停止"); return; }
        String src = convLangCode(side);
        int rec = recommendedEngineFor(src);
        if (rec < 0) {
            convSetInfo("「" + convLangName(side) + "」手機端三引擎都不支援。"
                + "請改選支援語系（中/英/日/韓/粵/阿/印尼/俄/泰/越），或改用電腦本地版後端。");
            toast("此語系不支援手機端辨識");
            return;
        }
        ModelPack pack = packForEngine(rec);
        if (!modelPackReady(pack)) {
            convSetInfo(pack.shortName + " 模型尚未下載（約 " + pack.sizeText()
                + "）。" + recommendationReason(src) + "下載完成後再按說話按鈕。");
            downloadOnnxModel(pack, () -> convSetInfo("模型下載完成，按說話按鈕開始對話。"));
            return;
        }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO)
                != PackageManager.PERMISSION_GRANTED) {
            convPendingSide = side;
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, 2);
            convSetInfo("需要麥克風權限，請允許後自動開始錄音。");
            return;
        }
        startConvRecording(side);
    }
    private void startConvRecording(int side) {
        convRecordingSide = side; convStop = false;
        Button btnSide = side == 0 ? convBtnA : convBtnB;
        ui.post(() -> btnSide.setText("⏹ 說完按此停止"));
        convSetInfo((side == 0 ? "我" : "對方") + "錄音中（" + convLangName(side)
            + "），說完再按一次停止，最長 15 秒自動停止。");
        new Thread(() -> {
            int rate = 16000;
            int minBuf = AudioRecord.getMinBufferSize(rate,
                    AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
            AudioRecord rec = null;
            ArrayList<Float> samples = new ArrayList<>();
            try {
                rec = new AudioRecord(MediaRecorder.AudioSource.MIC, rate,
                        AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT,
                        Math.max(minBuf, rate));
                if (rec.getState() != AudioRecord.STATE_INITIALIZED)
                    throw new Exception("麥克風初始化失敗，可能被其他 App 占用");
                rec.startRecording();
                short[] buf = new short[1600];
                long deadline = System.currentTimeMillis() + 15000;
                while (!convStop && System.currentTimeMillis() < deadline) {
                    int n = rec.read(buf, 0, buf.length);
                    if (n > 0) for (int i = 0; i < n; i++) samples.add(buf[i] / 32768f);
                }
            } catch (Exception e) {
                convSetInfo("錄音失敗：" + e.getMessage() + "。請確認麥克風權限與未被其他 App 占用。");
            } finally {
                if (rec != null) {
                    try { rec.stop(); } catch (Exception ignored) {}
                    rec.release();
                }
            }
            convRecordingSide = -1;
            ui.post(() -> btnSide.setText("🎙 按一下開始說話"));
            if (samples.size() < rate / 2) {
                convSetInfo("錄音太短或沒有聲音，請靠近麥克風再說一次。");
                return;
            }
            float[] arr = new float[samples.size()];
            for (int i = 0; i < arr.length; i++) arr[i] = samples.get(i);
            recognizeConversation(side, arr);
        }).start();
    }
    private void recognizeConversation(int side, float[] samples) {
        String srcCode = convLangCode(side), tgtCode = convLangCode(1 - side);
        int engine = recommendedEngineFor(srcCode);
        if (engine < 0) {
            convSetInfo("此語系手機端無適用引擎，請改選語系或用電腦本地版後端。");
            return;
        }
        ModelPack pack = packForEngine(engine);
        convSetInfo("辨識中（" + pack.shortName + "，" + convLangName(side) + "）…");
        try {
            String text;
            if (engine == ENGINE_ZIPFORMER) {
                text = recognizeConvZipformer(srcCode, samples);
            } else {
                synchronized (this) {
                    String key = engine + ":" + srcCode;
                    if (convRecognizer == null || !key.equals(convRecognizerLang)) {
                        if (convRecognizer != null) {
                            try { convRecognizer.release(); } catch (Throwable ignored) {}
                        }
                        OfflineModelConfig mc = new OfflineModelConfig();
                        if (engine == ENGINE_SENSEVOICE) {
                            OfflineSenseVoiceModelConfig sv = new OfflineSenseVoiceModelConfig();
                            sv.setModel(onnxLocalFile(pack, "sensevoice-model.int8.onnx").getAbsolutePath());
                            sv.setLanguage(senseVoiceLangFor(srcCode));
                            sv.setUseInverseTextNormalization(true);
                            mc.setSenseVoice(sv);
                            mc.setTokens(onnxLocalFile(pack, "sensevoice-tokens.txt").getAbsolutePath());
                        } else {
                            OfflineMoonshineModelConfig ms = new OfflineMoonshineModelConfig();
                            ms.setEncoder(onnxLocalFile(pack, "moonshine-base-ja-encoder.ort").getAbsolutePath());
                            ms.setMergedDecoder(onnxLocalFile(pack, "moonshine-base-ja-decoder-merged.ort").getAbsolutePath());
                            mc.setMoonshine(ms);
                            mc.setTokens(onnxLocalFile(pack, "moonshine-base-ja-tokens.txt").getAbsolutePath());
                        }
                        mc.setNumThreads(PERF_THREADS[perfIdx()]);
                        mc.setProvider("cpu"); mc.setDebug(false);
                        OfflineRecognizerConfig cfg = new OfflineRecognizerConfig();
                        cfg.setModelConfig(mc);
                        convRecognizer = new OfflineRecognizer(null, cfg);
                        convRecognizerLang = key;
                    }
                    OfflineStream stream = convRecognizer.createStream();
                    try {
                        stream.acceptWaveform(samples, 16000);
                        convRecognizer.decode(stream);
                        OfflineRecognizerResult r = convRecognizer.getResult(stream);
                        text = r.getText() == null ? "" : r.getText().trim();
                    } finally {
                        try { stream.release(); } catch (Throwable ignored) {}
                    }
                }
            }
            text = text.replaceAll("<\\|[^|]*\\|>", "").trim();
            text = cleanRepetition(text);
            if (text.isEmpty()) {
                convSetInfo("沒有辨識到語音，請靠近麥克風、講清楚一點再試。");
                return;
            }
            translateConversation(side, text, srcCode, tgtCode);
        } catch (Throwable t) {
            convSetInfo("辨識失敗：" + t.getMessage()
                + "。模型可能不完整，請在進階設定刪除 " + pack.shortName + " 後重新下載。");
        }
    }
    private String recognizeConvZipformer(String srcCode, float[] samples) throws Exception {
        ModelPack pack = packForEngine(ENGINE_ZIPFORMER);
        int langId = zipformerLangId(srcCode);
        File decoder = prepareZipformerDecoder(langId);
        OnlineTransducerModelConfig transducer = new OnlineTransducerModelConfig();
        transducer.setEncoder(onnxLocalFile(pack, "zipformer8-encoder.int8.onnx").getAbsolutePath());
        transducer.setDecoder(decoder.getAbsolutePath());
        transducer.setJoiner(onnxLocalFile(pack, "zipformer8-joiner.int8.onnx").getAbsolutePath());
        OnlineModelConfig mc = new OnlineModelConfig();
        mc.setTransducer(transducer);
        mc.setTokens(onnxLocalFile(pack, "zipformer8-tokens.txt").getAbsolutePath());
        mc.setNumThreads(PERF_THREADS[perfIdx()]);
        mc.setProvider("cpu"); mc.setDebug(false);
        FeatureConfig feat = new FeatureConfig();
        feat.setSampleRate(16000); feat.setFeatureDim(80);
        OnlineRecognizerConfig cfg = new OnlineRecognizerConfig();
        cfg.setFeatConfig(feat); cfg.setModelConfig(mc);
        cfg.setEnableEndpoint(false);
        cfg.setDecodingMethod("greedy_search");
        OnlineRecognizer recognizer = new OnlineRecognizer(null, cfg);
        OnlineStream stream = recognizer.createStream("");
        try {
            stream.acceptWaveform(samples, 16000);
            float[] tail = new float[16000];
            stream.acceptWaveform(tail, 16000);
            while (recognizer.isReady(stream)) recognizer.decode(stream);
            OnlineRecognizerResult r = recognizer.getResult(stream);
            return stripZipformerTags(r == null ? "" : r.getText());
        } finally {
            try { stream.release(); } catch (Throwable ignored) {}
            try { recognizer.release(); } catch (Throwable ignored) {}
        }
    }
    private void translateConversation(int side, String original, String srcCode, String tgtCode) {
        if (cloudEnabledFor("conv") && fallbackIdx() != 1) {
            convSetInfo("雲端翻譯中（文字會送雲端服務）…");
            net.execute(() -> {
                try {
                    String out = cloudTranslate(original, convLangName(1 - side));
                    if ("zh-TW".equals(tgtCode)) out = TraditionalChinese.convert(out);
                    showConversation(side, original, out, tgtCode);
                } catch (Exception e) {
                    if (fallbackIdx() == 2) {
                        convSetInfo("雲端翻譯失敗：" + e.getMessage() + "（備援設定為不退回本地）");
                        showConversation(side, original, original, tgtCode);
                    } else {
                        convSetInfo("雲端翻譯失敗（" + e.getMessage() + "），自動退回本地 ML Kit。");
                        ui.post(() -> translateConversationLocal(side, original, srcCode, tgtCode, false));
                    }
                }
            });
            return;
        }
        translateConversationLocal(side, original, srcCode, tgtCode,
                cloudEnabledFor("conv") && fallbackIdx() == 1);
    }
    private void cloudConversation(int side, String original, String tgtCode) {
        net.execute(() -> {
            try {
                String out = cloudTranslate(original, convLangName(1 - side));
                if ("zh-TW".equals(tgtCode)) out = TraditionalChinese.convert(out);
                showConversation(side, original, out, tgtCode);
            } catch (Exception e) {
                convSetInfo("雲端翻譯也失敗：" + e.getMessage() + "，先顯示原文。");
                showConversation(side, original, original, tgtCode);
            }
        });
    }
    private void translateConversationLocal(int side, String original, String srcCode, String tgtCode,
            boolean cloudFallback) {
        String srcMl = mlLang(srcCode), tgtMl = mlLang(tgtCode);
        if (srcMl.equals(tgtMl)) {
            String out = "zh-TW".equals(tgtCode) ? TraditionalChinese.convert(original) : original;
            showConversation(side, original, out, tgtCode);
            return;
        }
        convSetInfo("翻譯中（" + convLangName(side) + " → " + convLangName(1 - side)
            + "，首次需下載語言模型）…");
        String pair = srcMl + "->" + tgtMl;
        Translator tr = convTranslators.get(pair);
        if (tr == null) {
            tr = Translation.getClient(new TranslatorOptions.Builder()
                    .setSourceLanguage(srcMl).setTargetLanguage(tgtMl).build());
            convTranslators.put(pair, tr);
        }
        final Translator ftr = tr;
        ftr.downloadModelIfNeeded(new DownloadConditions.Builder().build())
            .addOnSuccessListener(v -> ftr.translate(original)
                .addOnSuccessListener(translated -> {
                    String out = translated.trim();
                    if ("zh-TW".equals(tgtCode) && "zh".equals(tgtMl))
                        out = TraditionalChinese.convert(out);
                    showConversation(side, original, out, tgtCode);
                })
                .addOnFailureListener(e -> {
                    if (cloudFallback) {
                        convSetInfo("本地翻譯失敗，改用雲端（文字會送雲端服務）…");
                        cloudConversation(side, original, tgtCode);
                    } else {
                        convSetInfo("翻譯失敗：" + e.getMessage() + "，先顯示原文。");
                        showConversation(side, original, original, tgtCode);
                    }
                }))
            .addOnFailureListener(e -> {
                if (cloudFallback) {
                    convSetInfo("本地語言模型下載失敗，改用雲端（文字會送雲端服務）…");
                    cloudConversation(side, original, tgtCode);
                } else {
                    convSetInfo("語言模型下載失敗：" + e.getMessage()
                        + "。請確認網路後再試，先顯示原文。");
                    showConversation(side, original, original, tgtCode);
                }
            });
    }
    private void showConversation(int side, String original, String translated, String tgtCode) {
        ui.post(() -> {
            TextView rv = side == 0 ? convResultA : convResultB;
            rv.setText(original + "\n→ " + translated);
            String line = (side == 0 ? "我" : "對方") + "（" + convLangName(side) + "）："
                + original + "\n　→（" + convLangName(1 - side) + "）" + translated;
            String hist = convHistory.getText().toString();
            convHistory.setText("（尚無紀錄）".equals(hist) ? line : hist + "\n" + line);
            convSetInfo("完成。換另一邊按按鈕說話即可繼續對話。");
        });
        if (convTtsBox != null && convTtsBox.isChecked()) speakConversation(translated, tgtCode);
    }
    private void speakConversation(String text, String langCode) {
        ui.post(() -> {
            try {
                if (convTts == null) {
                    convTts = new TextToSpeech(this, status -> {
                        convTtsReady = status == TextToSpeech.SUCCESS;
                        if (convTtsReady) speakConversation(text, langCode);
                        else convSetInfo("裝置 TTS 初始化失敗，無法朗讀；譯文仍正常顯示。");
                    });
                    return;
                }
                if (!convTtsReady) return;
                Locale loc = "yue".equals(langCode) ? new Locale("yue", "HK")
                        : Locale.forLanguageTag(langCode);
                int r = convTts.setLanguage(loc);
                if (r == TextToSpeech.LANG_MISSING_DATA || r == TextToSpeech.LANG_NOT_SUPPORTED) {
                    convSetInfo("裝置沒有「" + langCode + "」TTS 語音包，無法朗讀；譯文仍正常顯示。");
                    return;
                }
                convTts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "conv");
            } catch (Exception e) {
                convSetInfo("朗讀失敗：" + e.getMessage());
            }
        });
    }


    // ---------- v1.6.25 更新檢查＋下載 ----------
    // 查公開 repo Releases 列表（不用 /releases/latest：全 prerelease
    // 查不到且不分平台），依 android-v 前綴過濾、版號數字逐段比。
    // 未登入每 IP 每小時 60 次，ETag 快取 304 不計配額；不內建 token。
    // 查不到一律明示「暫時查不到」，不假裝已是最新。確認才下載，
    // 不背景偷下載；下載後驗大小與 Release 資產一致才進安裝。
    private String currentVersionName() {
        try {
            String v = getPackageManager()
                    .getPackageInfo(getPackageName(), 0).versionName;
            return v == null ? "" : v;
        } catch (Exception e) { return ""; }
    }

    private boolean updateChannelIsFormal() {
        return "release".equals(prefs.getString("updateChannel",
                "prerelease"));
    }

    private String updateLastSuccessText() {
        long t = prefs.getLong("updateLastSuccessMs", 0);
        if (t <= 0) return "尚無成功檢查紀錄";
        return new java.text.SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.TAIWAN)
                .format(new java.util.Date(t));
    }

    private void refreshUpdateInfo(String state) {
        if (updateInfo == null) return;
        StringBuilder sb = new StringBuilder();
        sb.append("目前版本：v").append(currentVersionName());
        sb.append("\n更新頻道：").append(updateChannelIsFormal()
                ? "正式版"
                : "測試版");
        sb.append("\n目前只有測試版，選正式版查不到新版。");
        sb.append("\n上次成功檢查：").append(updateLastSuccessText());
        String pending = prefs.getString("updatePendingApkName", "");
        if (!pending.isEmpty())
            sb.append("\n已下載待安裝：").append(pending);
        if (state != null && !state.isEmpty()) sb.append("\n").append(state);
        sb.append("\ndebug 簽章：更新須先解除安裝舊版（設定/模型重置）。");
        updateInfo.setText(sb.toString());
        if (updateInstallBtn != null)
            updateInstallBtn.setVisibility(pending.isEmpty()
                    ? View.GONE : View.VISIBLE);
    }

    private void checkForUpdates(boolean manual) {
        if (updateChecking) {
            // 切換頻道時若正在查，排隊在本次完成後立即重查新頻道
            if (manual) updateRecheckPending = true;
            return;
        }
        updateChecking = true;
        ui.post(() -> {
            refreshUpdateInfo("檢查中…（連 GitHub Releases）");
            if (updateCheckBtn != null) updateCheckBtn.setEnabled(false);
        });
        new Thread(() -> {
            String unknownReason = null;
            UpdateCore.ReleaseInfo latest = null;
            boolean success = false;
            boolean noFormal = false;
            final boolean formalChannel = updateChannelIsFormal();
            HttpURLConnection c = null;
            try {
                c = (HttpURLConnection) new URL(UpdateCore.RELEASES_URL)
                        .openConnection();
                c.setConnectTimeout(10000);
                c.setReadTimeout(15000);
                c.setRequestProperty("Accept", "application/vnd.github+json");
                c.setRequestProperty("X-GitHub-Api-Version", "2022-11-28");
                c.setRequestProperty("User-Agent",
                        "AITranslator-Android/" + currentVersionName());
                String etag = prefs.getString("updateEtag", "");
                // 快取的最新版是依當時頻道判定的；頻道不同不能用 304
                // 快取，改送完整查詢重新判定
                boolean cacheChannelMatches = (formalChannel ? "release"
                        : "prerelease").equals(prefs.getString(
                        "updateCachedChannel", ""));
                if (!etag.isEmpty() && cacheChannelMatches)
                    c.setRequestProperty("If-None-Match", etag);
                int code = c.getResponseCode();
                if (code == 304) {
                    // 沒變：用上次解析的最新版資訊重新判定，不計配額
                    latest = UpdateCore.releaseFromJson(
                            prefs.getString("updateCachedLatest", ""));
                    if (latest != null) success = true;
                    else unknownReason = "快取失效";
                } else if (code == 200) {
                    StringBuilder body = new StringBuilder();
                    try (InputStream in = c.getInputStream()) {
                        byte[] buf = new byte[16384]; int n;
                        while ((n = in.read(buf)) > 0)
                            body.append(new String(buf, 0, n,
                                    StandardCharsets.UTF_8));
                    }
                    latest = UpdateCore.pickLatestAndroid(
                            new JSONArray(body.toString()), !formalChannel);
                    if (latest != null) {
                        success = true;
                        String newEtag = c.getHeaderField("ETag");
                        prefs.edit()
                                .putString("updateEtag",
                                        newEtag == null ? "" : newEtag)
                                .putString("updateCachedLatest",
                                        UpdateCore.releaseToJson(latest))
                                .putString("updateCachedChannel",
                                        formalChannel ? "release"
                                                : "prerelease")
                                .apply();
                    } else if (formalChannel) {
                        // 查得到列表、但沒有正式版：這是確定結果，
                        // 不是暫時查不到，也不是已是最新
                        noFormal = true;
                        success = true;
                        prefs.edit().remove("updateEtag")
                                .remove("updateCachedLatest")
                                .remove("updateCachedChannel").apply();
                    } else unknownReason = "列表中沒有 Android 版";
                } else if (UpdateCore.isRateLimited(code)) {
                    unknownReason = "GitHub 查詢配額暫時用完（HTTP " + code + "）";
                } else {
                    unknownReason = "GitHub 回應 HTTP " + code;
                }
            } catch (Exception e) {
                unknownReason = "連線失敗或逾時";
            } finally {
                if (c != null) c.disconnect();
            }
            updateChecking = false;
            if (updateRecheckPending) {
                updateRecheckPending = false;
                ui.post(() -> checkForUpdates(true));
            }
            if (success) {
                prefs.edit().putLong("updateLastSuccessMs",
                        System.currentTimeMillis()).apply();
            }
            final UpdateCore.ReleaseInfo found = latest;
            final String reason = unknownReason;
            final boolean ok = success;
            final boolean noFormalFound = noFormal;
            ui.post(() -> {
                if (updateCheckBtn != null) updateCheckBtn.setEnabled(true);
                if (isFinishing() || isDestroyed()) return;
                if (noFormalFound) {
                    String msg = "正式版頻道：目前沒有正式版可更新"
                            + "（發布的全部是測試版），選正式版會查不到新版，"
                            + "直到有正式版發布為止。想收到新版請切回測試版頻道。";
                    refreshUpdateInfo(msg);
                    if (manual) toast(msg);
                    return;
                }
                if (!ok || found == null) {
                    String msg = "暫時查不到，稍後再試"
                            + (reason == null ? "" : "（" + reason + "）")
                            + "。這不代表已是最新版；上次成功檢查："
                            + updateLastSuccessText() + "。";
                    refreshUpdateInfo(msg);
                    if (manual) toast(msg);
                    return;
                }
                UpdateCore.Decision d = UpdateCore.decide(
                        currentVersionName(), found);
                if (d == UpdateCore.Decision.UPDATE_AVAILABLE) {
                    refreshUpdateInfo("有新版 v" + found.version + " 可下載。");
                    showUpdateDialog(found);
                } else if (d == UpdateCore.Decision.UP_TO_DATE) {
                    refreshUpdateInfo("已是最新版（" + (formalChannel
                            ? "正式版" : "測試版") + "頻道最新為 v"
                            + found.version + "）。");
                    if (manual) toast("已是最新版 v" + currentVersionName());
                } else {
                    refreshUpdateInfo("暫時查不到，稍後再試（版號無法判定）。"
                            + "上次成功檢查：" + updateLastSuccessText() + "。");
                    if (manual) toast("暫時查不到，稍後再試");
                }
            });
        }, "update-check").start();
    }

    private void showUpdateDialog(UpdateCore.ReleaseInfo latest) {
        if (isFinishing() || isDestroyed()) return;
        UpdateCore.Asset asset = UpdateCore.pickAssetForAbis(
                latest, Build.SUPPORTED_ABIS);
        String abi = Build.SUPPORTED_ABIS.length > 0
                ? Build.SUPPORTED_ABIS[0] : "未知";
        StringBuilder msg = new StringBuilder();
        msg.append("目前 v").append(currentVersionName())
                .append(" → 新版 v").append(latest.version)
                .append(latest.prerelease ? "（測試版）" : "（正式版）")
                .append("\n\n");
        String summary = UpdateCore.summarize(latest.body, 300);
        if (!summary.isEmpty()) msg.append(summary).append("\n\n");
        if (asset != null) {
            msg.append("ABI：").append(abi).append("\n安裝包：")
                    .append(asset.name).append("（")
                    .append(UpdateCore.formatBytes(asset.size)).append("）\n\n");
        } else {
            msg.append("找不到對應 ABI 安裝包，請到 Release 頁手動選。\n\n");
        }
        msg.append("debug 簽章須先解除安裝舊版（設定/模型重置）；APK 在「下載/AITranslator」。");
        AlertDialog.Builder b = new AlertDialog.Builder(this)
                .setTitle("有新版 v" + latest.version)
                .setMessage(msg.toString())
                .setNegativeButton("稍後", null);
        if (asset != null) {
            b.setPositiveButton("下載更新",
                    (d, w) -> downloadUpdate(latest, asset));
        } else if (!latest.htmlUrl.isEmpty()) {
            b.setPositiveButton("開啟 Release 頁", (d, w) -> {
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW,
                            Uri.parse(latest.htmlUrl)));
                } catch (Exception e) { toast("無法開啟瀏覽器"); }
            });
        }
        b.show();
    }

    private void downloadUpdate(UpdateCore.ReleaseInfo latest,
                                UpdateCore.Asset asset) {
        if (updateDownloading) { toast("更新下載進行中"); return; }
        updateDownloading = true;
        updateDownloadCancel = false;
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(20), dp(16), dp(20), dp(8));
        TextView progText = new TextView(this);
        progText.setText("下載 " + asset.name + "（"
                + UpdateCore.formatBytes(asset.size) + "）… 0%");
        box.addView(progText);
        ProgressBar bar = new ProgressBar(this, null,
                android.R.attr.progressBarStyleHorizontal);
        bar.setMax(100);
        box.addView(bar);
        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle("下載更新 v" + latest.version)
                .setView(box)
                .setCancelable(false)
                .setNegativeButton("取消下載",
                        (d, w) -> updateDownloadCancel = true)
                .create();
        dialog.show();
        new Thread(() -> {
            long written = 0;
            Uri savedUri = null;
            File savedFile = null;
            String error = null;
            HttpURLConnection c = null;
            try {
                c = (HttpURLConnection) new URL(asset.downloadUrl)
                        .openConnection();
                c.setConnectTimeout(15000);
                c.setReadTimeout(30000);
                c.setRequestProperty("User-Agent",
                        "AITranslator-Android/" + currentVersionName());
                int code = c.getResponseCode();
                if (code != 200) throw new Exception("HTTP " + code);
                OutputStream out;
                if (Build.VERSION.SDK_INT >= 29) {
                    // 公開「下載」資料夾：解除安裝舊版後檔案還在，
                    // 點它就能裝新版（App 專屬資料夾會隨解除安裝刪除）
                    try {
                        getContentResolver().delete(
                                MediaStore.Downloads.EXTERNAL_CONTENT_URI,
                                MediaStore.Downloads.DISPLAY_NAME + "=? AND "
                                        + MediaStore.Downloads.RELATIVE_PATH
                                        + " LIKE ?",
                                new String[]{asset.name,
                                        "%Download/AITranslator%"});
                    } catch (Exception ignored) {}
                    ContentValues values = new ContentValues();
                    values.put(MediaStore.Downloads.DISPLAY_NAME, asset.name);
                    values.put(MediaStore.Downloads.MIME_TYPE,
                            "application/vnd.android.package-archive");
                    values.put(MediaStore.Downloads.RELATIVE_PATH,
                            android.os.Environment.DIRECTORY_DOWNLOADS
                                    + "/AITranslator");
                    values.put(MediaStore.Downloads.IS_PENDING, 1);
                    savedUri = getContentResolver().insert(
                            MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
                    if (savedUri == null)
                        throw new Exception("無法建立下載檔案");
                    out = getContentResolver().openOutputStream(savedUri);
                    if (out == null) throw new Exception("無法寫入下載檔案");
                } else {
                    File dir = new File(getExternalFilesDir(null), "updates");
                    if (!dir.exists()) dir.mkdirs();
                    savedFile = new File(dir, asset.name);
                    out = new FileOutputStream(savedFile);
                }
                try (InputStream in = c.getInputStream();
                     OutputStream o = out) {
                    byte[] buf = new byte[65536]; int n; int lastPct = -1;
                    while ((n = in.read(buf)) > 0) {
                        if (updateDownloadCancel)
                            throw new Exception("__cancelled__");
                        o.write(buf, 0, n);
                        written += n;
                        int pct = asset.size > 0
                                ? (int) (written * 100 / asset.size) : 0;
                        if (pct != lastPct) {
                            lastPct = pct;
                            final int p = pct;
                            ui.post(() -> {
                                bar.setProgress(p);
                                progText.setText("下載 " + asset.name + "（"
                                        + UpdateCore.formatBytes(asset.size)
                                        + "）… " + p + "%");
                            });
                        }
                    }
                }
                if (savedUri != null && Build.VERSION.SDK_INT >= 29) {
                    ContentValues done = new ContentValues();
                    done.put(MediaStore.Downloads.IS_PENDING, 0);
                    getContentResolver().update(savedUri, done, null, null);
                }
                if (savedFile != null) {
                    savedUri = FileProvider.getUriForFile(this,
                            getPackageName() + ".fileprovider", savedFile);
                }
            } catch (Exception e) {
                error = e.getMessage();
                // 失敗/取消不留半成品
                try {
                    if (savedUri != null && Build.VERSION.SDK_INT >= 29)
                        getContentResolver().delete(savedUri, null, null);
                } catch (Exception ignored) {}
                if (savedFile != null && savedFile.exists())
                    savedFile.delete();
                savedUri = null;
            } finally {
                if (c != null) c.disconnect();
            }
            updateDownloading = false;
            final long finalWritten = written;
            final Uri finalUri = savedUri;
            final String finalError = error;
            ui.post(() -> {
                dialog.dismiss();
                if (isFinishing() || isDestroyed()) return;
                if (finalError != null) {
                    if ("__cancelled__".equals(finalError)) {
                        refreshUpdateInfo("已取消下載更新。");
                        toast("已取消下載");
                    } else {
                        String msg = "下載失敗（" + finalError
                                + "），請檢查網路後再試。";
                        refreshUpdateInfo(msg);
                        new AlertDialog.Builder(this)
                                .setTitle("下載失敗").setMessage(msg)
                                .setPositiveButton("重新下載",
                                        (d, w) -> downloadUpdate(latest, asset))
                                .setNegativeButton("取消", null).show();
                    }
                    return;
                }
                if (!UpdateCore.sizeMatches(asset.size, finalWritten)) {
                    // 大小不一致停下、不進安裝，並刪掉不可信的檔案
                    try {
                        if (Build.VERSION.SDK_INT >= 29 && finalUri != null)
                            getContentResolver().delete(finalUri, null, null);
                    } catch (Exception ignored) {}
                    String msg = "下載檔案大小與 Release 資產不一致，已停止安裝"
                            + "並刪除該檔。預期 " + asset.size + " bytes，"
                            + "實際 " + finalWritten + " bytes。"
                            + "可能是下載中斷，請重新下載。";
                    refreshUpdateInfo(msg);
                    new AlertDialog.Builder(this)
                            .setTitle("檔案大小不一致").setMessage(msg)
                            .setPositiveButton("重新下載",
                                    (d, w) -> downloadUpdate(latest, asset))
                            .setNegativeButton("取消", null).show();
                    return;
                }
                prefs.edit()
                        .putString("updatePendingApkUri", finalUri.toString())
                        .putString("updatePendingApkName", asset.name)
                        .apply();
                String where = Build.VERSION.SDK_INT >= 29
                        ? "檔案在「下載/AITranslator/" + asset.name + "」。"
                        : "檔案在 App 資料夾（此 Android 版本解除安裝舊版"
                                + "會一併刪除，請先開啟安裝畫面；若系統因簽章"
                                + "不符拒絕，需解除安裝後重新下載）。";
                refreshUpdateInfo("新版 v" + latest.version
                        + " 已下載並驗證大小一致（" + finalWritten
                        + " bytes）。" + where);
                new AlertDialog.Builder(this)
                        .setTitle("下載完成 v" + latest.version)
                        .setMessage("下載完成（" + finalWritten + " bytes）。" + where + "\n\n"
                                + "debug 簽章須先解除安裝舊版（設定/模型重置），再到「下載/AITranslator」點 APK 安裝。")
                        .setPositiveButton("開啟安裝畫面",
                                (d, w) -> installDownloadedApk(finalUri,
                                        asset.name))
                        .setNegativeButton("稍後", null).show();
            });
        }, "update-download").start();
    }

    private void installDownloadedApk(Uri uri, String name) {
        if (uri == null) { toast("尚無已下載的更新"); return; }
        if (Build.VERSION.SDK_INT >= 26
                && !getPackageManager().canRequestPackageInstalls()) {
            // 未授權「安裝未知來源」：白話引導去設定，授權後回來繼續
            prefs.edit()
                    .putString("updatePendingApkUri", uri.toString())
                    .putString("updatePendingApkName", name == null ? "" : name)
                    .apply();
            new AlertDialog.Builder(this)
                    .setTitle("需要授權安裝")
                    .setMessage("請允許愛翻譯「安裝未知應用程式」，授權後回 App 繼續安裝。")
                    .setPositiveButton("前往設定授權", (d, w) -> {
                        prefs.edit().putBoolean(
                                "updateAwaitingInstallPerm", true).apply();
                        try {
                            Intent i = new Intent(
                                    Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                                    Uri.parse("package:" + getPackageName()));
                            startActivity(i);
                        } catch (Exception e) {
                            try {
                                startActivity(new Intent(
                                        Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES));
                            } catch (Exception e2) {
                                toast("無法開啟設定，請手動到系統設定搜尋"
                                        + "「安裝未知應用程式」並允許愛翻譯");
                            }
                        }
                    })
                    .setNegativeButton("取消", null).show();
            return;
        }
        try {
            Intent i = new Intent(Intent.ACTION_VIEW);
            i.setDataAndType(uri,
                    "application/vnd.android.package-archive");
            i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION
                    | Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(i);
        } catch (Exception e) {
            toast("無法開啟安裝畫面：" + e.getMessage()
                    + "。可到「下載/AITranslator」手動點 APK 安裝");
        }
    }

    @Override protected void onResume() {
        super.onResume();
        // v1.6.28：回 App 時把 B站登入套用到播放器並驗證是否失效
        // （同機跳 B站 App 確認後回來，QR 輪詢自動完成登入）。
        if (prefs != null && biliLoggedIn()) {
            applyBiliCookiesToWebView();
            verifyBiliSession(false, null);
        }
        // 從「安裝未知來源」授權設定回來：已授權就提示繼續安裝
        if (prefs != null
                && prefs.getBoolean("updateAwaitingInstallPerm", false)) {
            prefs.edit().putBoolean("updateAwaitingInstallPerm", false)
                    .apply();
            String uri = prefs.getString("updatePendingApkUri", "");
            String name = prefs.getString("updatePendingApkName", "");
            if (!uri.isEmpty() && (Build.VERSION.SDK_INT < 26
                    || getPackageManager().canRequestPackageInstalls())) {
                new AlertDialog.Builder(this)
                        .setTitle("授權完成，繼續安裝？")
                        .setMessage("已下載的更新包：" + name + "\n\n"
                                + "debug 簽章須先解除安裝舊版（設定/模型重置）。")
                        .setPositiveButton("開啟安裝畫面",
                                (d, w) -> installDownloadedApk(
                                        Uri.parse(uri), name))
                        .setNegativeButton("稍後", null).show();
            } else if (!uri.isEmpty()) {
                refreshUpdateInfo("尚未授權「安裝未知應用程式」，"
                        + "更新包已保留，可按「安裝已下載的更新」再試。");
            }
        }
    }

    private void buildUi() {
        getWindow().setStatusBarColor(C_BG);
        getWindow().setNavigationBarColor(C_BG);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(C_BG);
        int widthDp = (int) (getResources().getDisplayMetrics().widthPixels
                / getResources().getDisplayMetrics().density);
        // v1.6.14 依裝置：平板/大螢幕內容限寬約 640dp 置中，不拉太寬難讀；
        // 手機直向維持 16dp 邊距，常用按鈕在播放器下方拇指可及。
        int sidePad = widthDp > 700 ? (widthDp - 640) / 2 : 16;
        root.setPadding(dp(sidePad), dp(18), dp(sidePad), dp(28));

        TextView title = new TextView(this);
        title.setText("愛翻譯（AI 翻譯）"); title.setTextSize(24);
        title.setTextColor(C_TEXT); title.setTypeface(Typeface.DEFAULT_BOLD);
        root.addView(title);
        TextView subtitleHint = new TextView(this);
        String versionName = "";
        try {
            versionName = getPackageManager()
                    .getPackageInfo(getPackageName(), 0).versionName;
        } catch (Exception ignored) {}
        subtitleHint.setText("即時翻譯字幕（預設繁中）"
                + (versionName == null || versionName.isEmpty()
                        ? "" : "｜v" + versionName));
        subtitleHint.setTextSize(13); subtitleHint.setTextColor(C_MUTED);
        subtitleHint.setPadding(dp(2), dp(2), 0, dp(14));
        root.addView(subtitleHint);
        stepsView = infoText();
        stepsView.setText("① 貼連結　② 開始翻譯　③ 看字幕");
        stepsView.setTextColor(C_TEXT); stepsView.setTextSize(14);
        stepsView.setBackground(rounded(C_CARD, 14, C_STROKE, 1));
        stepsView.setPadding(dp(14), dp(12), dp(14), dp(12));
        root.addView(stepsView);
        LinearLayout featRow = new LinearLayout(this);
        featureBtns = new Button[4];
        String[] featNames = {"🎬 影片翻譯", "💬 對話翻譯", "🎙 語音翻譯", "🖼 畫面/文字"};
        for (int i = 0; i < 4; i++) {
            final int idx = i;
            Button fb = btn(featNames[i]);
            if (i == 0) stylePrimary(fb);
            fb.setMinWidth(0); fb.setSingleLine(false); fb.setMinHeight(dp(56)); fb.setTextSize(14);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(12); fb.setLayoutParams(lp);
            featureBtns[i] = fb;
            fb.setOnClickListener(v -> selectFeature(idx));
            featRow.addView(fb);
        }
        root.addView(featRow);
        // 語音翻譯簡化區
        voiceSection = section(root); voiceSection.setVisibility(View.GONE);
        voiceSection.addView(label("語音翻譯（說話即翻譯）"));
        Button voiceBtn = btn("🎙 開始說話翻譯");
        stylePrimary(voiceBtn);
        voiceBtn.setMinHeight(dp(64)); voiceBtn.setTextSize(18);
        voiceBtn.setOnClickListener(v -> { selectFeature(2); toggleMain(); });
        voiceSection.addView(voiceBtn);
        voiceResult = infoText(); voiceResult.setTextSize(20); voiceResult.setTextColor(C_TEXT);
        voiceResult.setText("譯文顯示在這裡（語言在下方設定）");
        voiceSection.addView(voiceResult);
        buildConversationUi();
        // 畫面/截圖/文字翻譯區
        textSection = section(root); textSection.setVisibility(View.GONE);
        textSection.addView(label("畫面／截圖／文字翻譯"));
        TextView textHint = infoText();
        textHint.setText("選圖片辨識後翻譯；純文字貼上直接翻。畫面請先截圖。");
        textSection.addView(textHint);
        textSection.addView(label("圖片 OCR 引擎"));
        ocrEngineSpinner = spinner(OCR_ENGINE_NAMES);
        ocrEngineSpinner.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> parent, View view, int pos, long id) {
                if (!uiReady || loadingSettings) return;
                prefs.edit().putInt("ocrEngineIdx", pos).apply();
                updateOcrEngineUi();
                if (pos == 1 && !PpOcrEngine.isReady(getFilesDir()))
                    confirmPpOcrDownload(null);
                else if (pos == 2 && !cloudOcrConfigured())
                    toast("雲端視覺未設定，先用 ML Kit");
            }
            @Override public void onNothingSelected(AdapterView<?> parent) {}
        });
        textSection.addView(ocrEngineSpinner);
        ocrEngineInfo = infoText();
        textSection.addView(ocrEngineInfo);
        LinearLayout ocrBtnRow = new LinearLayout(this);
        ocrDownloadBtn = btn("下載 PP-OCRv6 模型");
        ocrDownloadBtn.setOnClickListener(v -> confirmPpOcrDownload(null));
        ocrDeleteBtn = btn("刪除 PP-OCRv6 模型");
        ocrDeleteBtn.setOnClickListener(v -> confirmDeletePpOcr());
        for (Button b : new Button[]{ocrDownloadBtn, ocrDeleteBtn}) {
            b.setMinWidth(0); b.setSingleLine(true);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(8); b.setLayoutParams(lp);
            ocrBtnRow.addView(b);
        }
        textSection.addView(ocrBtnRow);
        ocrProgressBar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        ocrProgressBar.setMax(100);
        ocrProgressBar.setVisibility(View.GONE);
        textSection.addView(ocrProgressBar);
        ocrDiagInfo = infoText();
        ocrDiagInfo.setText("OCR：尚未選圖");
        textSection.addView(ocrDiagInfo);
        updateOcrEngineUi();
        textInput = field("貼上要翻譯的文字", false);
        textInput.setSingleLine(false); textInput.setMinLines(3);
        textSection.addView(textInput);
        LinearLayout textRow = new LinearLayout(this);
        Button textTr = btn("翻譯文字"), pickImg = btn("選圖片/截圖"), copyBtn = btn("複製結果");
        stylePrimary(textTr);
        textTr.setOnClickListener(v -> translatePlainText(textInput.getText().toString()));
        pickImg.setOnClickListener(v -> {
            Intent it = new Intent(Intent.ACTION_GET_CONTENT);
            it.setType("image/*");
            startActivityForResult(Intent.createChooser(it, "選圖片或截圖"), 77);
        });
        copyBtn.setOnClickListener(v -> {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("translation", textResult.getText()));
            toast("已複製結果");
        });
        for (Button b : new Button[]{textTr, pickImg, copyBtn}) {
            b.setMinWidth(0); b.setSingleLine(true);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(8); b.setLayoutParams(lp); textRow.addView(b);
        }
        textSection.addView(textRow);
        textResult = infoText(); textResult.setTextSize(18); textResult.setTextColor(C_TEXT);
        textResult.setText("結果顯示在這裡");
        textSection.addView(textResult);
        TextView urlLabel = label("① 直播連結（影片翻譯）");
        root.addView(urlLabel); videoOnlyViews.add(urlLabel);

        LinearLayout urlRow = new LinearLayout(this);
        urlInput = field("貼上 YouTube / Twitch / Bilibili / HLS(.m3u8) 連結", false);
        LinearLayout.LayoutParams urlLp = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        urlLp.setMarginEnd(dp(8));
        urlInput.setLayoutParams(urlLp);
        Button play = btn("▶ 播放"); play.setMinHeight(dp(56));
        play.setOnClickListener(v -> playUrl(urlInput.getText().toString().trim()));
        urlRow.addView(urlInput); urlRow.addView(play);
        // v1.6.11：貼上/輸入連結即自動連聊天，不需先按播放或啟動字幕翻譯
        // （舊版只在 playUrl 啟動，使用者貼連結看面板會一直沒訊息）。
        urlInput.addTextChangedListener(new TextWatcher() {
            private Runnable pending;
            @Override public void beforeTextChanged(CharSequence c, int a, int b, int d) {}
            @Override public void onTextChanged(CharSequence c, int a, int b, int d) {}
            @Override public void afterTextChanged(Editable e) {
                if (pending != null) ui.removeCallbacks(pending);
                final String u = e.toString().trim();
                if (u.isEmpty()) return;
                // 只在辨識得出平台時連線，避免輸入一半就停掉既有聊天
                if (LiveChat.youtubeId(u) == null
                        && LiveChat.twitchChannel(u) == null
                        && BilibiliCore.parse(u) == null) return;
                pending = () -> chatOnUrl(u);
                ui.postDelayed(pending, 900);
            }
        });
        urlInput.setOnFocusChangeListener((v, has) -> {
            if (has && mainScroll != null)
                mainScroll.postDelayed(() -> mainScroll.smoothScrollTo(
                        0, Math.max(0, v.getTop() - dp(80))), 250);
        });
        root.addView(urlRow); videoOnlyViews.add(urlRow);
        LinearLayout urlTools = new LinearLayout(this);
        Button pasteBtn = btn("📋 貼上連結"), recentBtn = btn("最近連結"), clearBtn = btn("清除");
        pasteBtn.setOnClickListener(v -> {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            ClipData cd = cm == null ? null : cm.getPrimaryClip();
            if (cd != null && cd.getItemCount() > 0 && cd.getItemAt(0).getText() != null) {
                urlInput.setText(cd.getItemAt(0).getText().toString().trim());
                updateReadyInfo(); toast("已貼上，聊天自動連線中；按開始翻譯看字幕");
                chatOnUrl(urlInput.getText().toString().trim());
            } else toast("剪貼簿沒有文字，先到 YouTube/Twitch/Bilibili 複製連結");
        });
        recentBtn.setOnClickListener(v -> {
            String r = prefs.getString("recentUrl", "");
            if (r.isEmpty()) toast("還沒有最近連結，播放過一次就會記住");
            else { urlInput.setText(r); updateReadyInfo(); chatOnUrl(r); }
        });
        clearBtn.setOnClickListener(v -> { urlInput.setText(""); currentUrl = ""; playingYtId = null; biliRef = null; if (biliBar != null) biliBar.setVisibility(View.GONE); chatStop("已清除連結，聊天翻譯停止"); chatSourceLabel = "尚未連線"; commentsOnUrl(""); setWebDesktopUa(false); clearChatDisplay(); chatRefreshStatus(); updateReadyInfo(); });
        for (Button b : new Button[]{pasteBtn, recentBtn, clearBtn}) {
            b.setMinWidth(0); b.setSingleLine(true);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(8); b.setLayoutParams(lp); urlTools.addView(b);
        }
        root.addView(urlTools); videoOnlyViews.add(urlTools);
        buildSearchUi(root); // v1.6.13 免金鑰搜尋（影片入口專屬）
        readyInfo = infoText(); readyInfo.setTextColor(C_TEXT); readyInfo.setTextSize(14);
        root.addView(readyInfo); videoOnlyViews.add(readyInfo);
        recInfo = infoText(); recInfo.setTextColor(C_TEXT); recInfo.setTextSize(14);
        root.addView(recInfo); speechModelViews.add(recInfo);
        recBtn = btn("⬇ 下載推薦模型");
        recBtn.setOnClickListener(v -> {
            int rec = recommendedEngineFor(sourceBase());
            if (rec < 0) { toast("此語言請改用電腦本地版串流"); return; }
            prefs.edit().putInt("engineIdx", rec).apply();
            if (engineSpinner != null) engineSpinner.setSelection(rec);
            ModelPack rp = packForEngine(rec);
            if (modelPackReady(rp)) toast("推薦模型已就緒，按開始翻譯即可");
            else downloadOnnxModel(rp, null);
            updateReadyInfo();
        });
        LinearLayout.LayoutParams recLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        recLp.topMargin = dp(8); recBtn.setLayoutParams(recLp);
        root.addView(recBtn); speechModelViews.add(recBtn);
        // v1.6.23 一鍵本地模型自我測試（①語音轉文字區，不藏進階設定）：
        // 內建已知答案合成音走完整管線，不需麥克風、不改設定、可取消。
        selfTestBtn = btn("🧪 測試本地模型");
        stylePrimary(selfTestBtn);
        selfTestBtn.setMinHeight(dp(56));
        selfTestBtn.setOnClickListener(v -> startSelfTest());
        LinearLayout.LayoutParams selfTestLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        selfTestLp.topMargin = dp(8); selfTestBtn.setLayoutParams(selfTestLp);
        root.addView(selfTestBtn); speechModelViews.add(selfTestBtn);
        selfTestCancelBtn = btn("取消自我測試");
        selfTestCancelBtn.setVisibility(View.GONE);
        selfTestCancelBtn.setOnClickListener(v -> {
            selfTestCancel = true;
            selfTestResult.setText("取消中…（目前步驟結束後停止）");
        });
        root.addView(selfTestCancelBtn); speechModelViews.add(selfTestCancelBtn);
        selfTestResult = infoText(); selfTestResult.setTextColor(C_TEXT);
        selfTestResult.setText("用內建測試音檢查模型，不需麥克風。");
        root.addView(selfTestResult); speechModelViews.add(selfTestResult);

        // 播放器 + 字幕疊加
        stage = new FrameLayout(this);
        stage.setBackground(rounded(Color.BLACK, 16, C_STROKE, 1));
        stage.setClipToOutline(true);
        // v1.6.12：舞台高度依螢幕寬度 16:9 計算（舊固定 240dp 在窄手機
        // 留大片黑邊、字幕預覽易與黑邊/控制重疊），上下限保護平板/橫向。
        int screenWDp = (int) (getResources().getDisplayMetrics().widthPixels
                / getResources().getDisplayMetrics().density);
        int stageHDp = Math.max(180, Math.min(300, (screenWDp - 32) * 9 / 16));
        LinearLayout.LayoutParams stageLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(stageHDp));
        stageLp.topMargin = dp(12);
        stage.setLayoutParams(stageLp);
        web = new WebView(this);
        web.setLayerType(View.LAYER_TYPE_HARDWARE, null); // v1.5.3 硬體加速解碼
        WebSettings ws = web.getSettings();
        ws.setJavaScriptEnabled(true); ws.setDomStorageEnabled(true);
        ws.setMediaPlaybackRequiresUserGesture(false);
        ws.setLoadWithOverviewMode(true); ws.setUseWideViewPort(true);
        ws.setAllowFileAccess(true); ws.setAllowContentAccess(true);
        ws.setJavaScriptCanOpenWindowsAutomatically(true);
        // 避免 WebView UA（含 "; wv"）被 YouTube 嵌入擋下（錯誤 153）
        ws.setUserAgentString(MOBILE_UA);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(
                    WebView view, android.webkit.WebResourceRequest request) {
                String url = request.getUrl() == null ? ""
                        : request.getUrl().toString();
                // Bilibili 官方頁可能嘗試跳轉官方 App（bilibili:// 等）：
                // 攔下留在 App 內播放＋字幕疊加，不讀 Cookie、不偽造指紋。
                if (biliRef != null && !url.startsWith("http://")
                        && !url.startsWith("https://")
                        && !url.startsWith("about:")) {
                    setStatus("已留在本 App 播放；播不了請按「在 Bilibili 開啟」。");
                    return true;
                }
                return false;
            }
            @Override public void onPageFinished(WebView view, String url) {
                super.onPageFinished(view, url);
                injectPlaybackGuardScript();
                // v1.6.21 Bilibili 官方頁登入提示自動關閉（記住偏好）；
                // 嵌入 iframe 跨來源無法注入，改由 biliBar 切官方頁。
                if (BilibiliCore.allowedHost(url)) injectBiliLoginPrompt();
                if (subtitle != null) subtitle.bringToFront();
                if (fullscreenControlBar != null
                        && fullscreenControlBar.getParent() != null)
                    fullscreenControlBar.bringToFront();
            }
        });
        // v1.5.8：先前空的 WebChromeClient 未實作 onShowCustomView，
        // YouTube/Twitch 播放器的全螢幕按鈕按了沒反應（HTML5 全螢幕請求
        // 無人接手）。現在接手 custom view 並把字幕疊加層一併移入全螢幕容器。
        web.setWebChromeClient(new WebChromeClient() {
            @Override public void onShowCustomView(View view, CustomViewCallback callback) {
                enterFullscreen(view, callback);
            }
            @Override public void onHideCustomView() {
                exitFullscreen(false);
            }
        });
        video = new VideoView(this); video.setVisibility(View.GONE);
        subtitle = new TextView(this);
        subtitle.setTextColor(Color.WHITE); subtitle.setTextSize(fontSize);
        subtitle.setTypeface(Typeface.DEFAULT_BOLD);
        subtitle.setGravity(Gravity.CENTER);
        subtitle.setBackground(rounded(Color.argb(178, 5, 10, 24), 12, 0, 0));
        subtitle.setShadowLayer(4f, 0f, 1f, Color.BLACK);
        subtitle.setPadding(dp(14), dp(8), dp(14), dp(8));
        subtitle.setLineSpacing(0, 1.15f);
        subtitle.setBreakStrategy(Layout.BREAK_STRATEGY_SIMPLE);
        subtitle.setMaxLines(subtitleMaxLines()); // 依字體限制行數，不蓋住影片
        subtitle.setEllipsize(android.text.TextUtils.TruncateAt.END);
        FrameLayout.LayoutParams sp = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        sp.gravity = Gravity.BOTTOM; sp.setMargins(dp(10), 0, dp(10), dp(10));
        stage.addView(web, new FrameLayout.LayoutParams(-1, -1));
        stage.addView(video, new FrameLayout.LayoutParams(-1, -1));
        stage.addView(subtitle, sp);
        // v1.6.24 我方按鈕移出播放器四角（使用者截圖：右上全螢幕鈕壓住
        // YouTube 嵌入 CC/設定齒輪、左上字幕鈕壓住頻道頭像/標題）。
        // 一般態放在播放器下方控制列；全螢幕時搬到頂部中央列（見
        // attachFullscreenControlBar），四角與底部控制區全空出來。
        fullscreenBtn = new Button(this);
        fullscreenBtn.setText("⛶ 全螢幕");
        fullscreenBtn.setTextSize(13); fullscreenBtn.setAllCaps(false);
        fullscreenBtn.setTextColor(Color.WHITE);
        fullscreenBtn.setBackground(rounded(Color.argb(200, 20, 32, 56), 10, C_STROKE, 1));
        fullscreenBtn.setMinWidth(0); fullscreenBtn.setMinHeight(dp(48));
        fullscreenBtn.setContentDescription("全螢幕");
        fullscreenBtn.setPadding(dp(8), dp(6), dp(8), dp(6));
        fullscreenBtn.setStateListAnimator(null);
        fullscreenBtn.setOnClickListener(v -> toggleFullscreen());
        subtitleToggleBtn = new Button(this);
        subtitleToggleBtn.setTextSize(13); subtitleToggleBtn.setAllCaps(false);
        subtitleToggleBtn.setTextColor(Color.WHITE);
        subtitleToggleBtn.setBackground(rounded(Color.argb(200, 20, 32, 56), 10, C_STROKE, 1));
        subtitleToggleBtn.setMinWidth(0); subtitleToggleBtn.setMinHeight(dp(48));
        subtitleToggleBtn.setPadding(dp(8), dp(6), dp(8), dp(6));
        subtitleToggleBtn.setStateListAnimator(null);
        subtitleToggleBtn.setOnClickListener(v -> toggleSubtitleVisible());
        playerSettingsBtn = new Button(this);
        playerSettingsBtn.setText("⚙ 播放設定");
        playerSettingsBtn.setTextSize(13); playerSettingsBtn.setAllCaps(false);
        playerSettingsBtn.setTextColor(Color.WHITE);
        playerSettingsBtn.setBackground(rounded(Color.argb(200, 20, 32, 56), 10, C_STROKE, 1));
        playerSettingsBtn.setMinWidth(0); playerSettingsBtn.setMinHeight(dp(48));
        playerSettingsBtn.setPadding(dp(8), dp(6), dp(8), dp(6));
        playerSettingsBtn.setStateListAnimator(null);
        playerSettingsBtn.setContentDescription("播放設定");
        playerSettingsBtn.setOnClickListener(v -> togglePlayerSettingsPanel());
        playerControlRow = new LinearLayout(this);
        playerControlRow.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams pcrLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        pcrLp.topMargin = dp(6);
        playerControlRow.setLayoutParams(pcrLp);
        for (Button b : new Button[]{subtitleToggleBtn, playerSettingsBtn,
                fullscreenBtn}) {
            LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            blp.setMarginEnd(dp(8));
            b.setLayoutParams(blp);
            playerControlRow.addView(b);
        }
        applySubtitleVisibility();
        root.addView(stage); videoOnlyViews.add(stage);
        root.addView(playerControlRow); videoOnlyViews.add(playerControlRow);
        buildPlayerSettingsPanel(root);
        // v1.6.19 精修狀態＋紀錄（Bilibili 控制列在下方 biliBar）
        // v1.6.24 減雜：引擎狀態一行摘要（點按看全文），按鈕等寬一列，
        // 不再多行說明擠壓按鈕（截圖問題）。詳細說明在②文字翻譯卡。
        LinearLayout refineRow = new LinearLayout(this);
        refineRow.setOrientation(LinearLayout.VERTICAL);
        refineStatusView = infoText(); refineStatusView.setTextSize(12);
        refineStatusView.setSingleLine(true);
        refineStatusView.setEllipsize(android.text.TextUtils.TruncateAt.END);
        refineStatusView.setText("翻譯引擎：ML Kit 裝置端（免金鑰）");
        refineStatusView.setOnClickListener(v -> toast(
                refineStatusView.getText().toString()
                + "｜精修需啟用 B站 AI 翻譯"));
        refineStatusView.setLayoutParams(new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT));
        Button refineHistBtn = btn("精修紀錄");
        refineHistBtn.setMinWidth(0); refineHistBtn.setMinHeight(dp(48));
        refineHistBtn.setSingleLine(true);
        refineHistBtn.setOnClickListener(v -> showRefineHistory());
        // v1.6.22 播放器附近顯示目前翻譯引擎＋切換入口（捲到②文字翻譯卡）
        Button engineSwitchBtn = btn("切換翻譯引擎");
        engineSwitchBtn.setMinWidth(0); engineSwitchBtn.setMinHeight(dp(48));
        engineSwitchBtn.setSingleLine(true);
        engineSwitchBtn.setOnClickListener(v -> {
            setStatus("目前翻譯引擎：" + currentTranslateEngineName() + "（下方②可切換）");
            if (mainScroll != null && sharedSection != null)
                mainScroll.post(() -> mainScroll.smoothScrollTo(0,
                        Math.max(0, sharedSection.getTop() - dp(60))));
        });
        refineRow.addView(refineStatusView);
        LinearLayout refineBtnRow = new LinearLayout(this);
        refineBtnRow.setGravity(Gravity.CENTER_VERTICAL);
        for (Button b : new Button[]{engineSwitchBtn, refineHistBtn}) {
            LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            blp.setMarginEnd(dp(8)); blp.topMargin = dp(4);
            b.setLayoutParams(blp);
            refineBtnRow.addView(b);
        }
        refineRow.addView(refineBtnRow);
        LinearLayout.LayoutParams rrLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        rrLp.topMargin = dp(6); refineRow.setLayoutParams(rrLp);
        root.addView(refineRow); videoOnlyViews.add(refineRow);
        buildBiliBar(root);

        buildChatUi(root); // v1.6.9 聊天室翻譯面板（影片入口專屬，不擋字幕/播放）
        buildCommentsUi(root); // v1.6.23 影片留言讀取＋翻譯（摺疊，不擋播放器首屏）

        status = new TextView(this); status.setTextSize(14);
        status.setTextColor(0xFFC7D2E8); status.setLineSpacing(0, 1.25f);
        status.setBackground(rounded(C_CARD, 14, C_STROKE, 1));
        status.setPadding(dp(14), dp(12), dp(14), dp(12));
        LinearLayout.LayoutParams statusLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        statusLp.topMargin = dp(12);
        status.setLayoutParams(statusLp);
        root.addView(status);

        TextView modeLabel = label("② 翻譯方式（預設即可）");
        root.addView(modeLabel); videoOnlyViews.add(modeLabel);
        modeSpinner = spinner(MODE_GROUPS);
        modeSpinner.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> p, View v, int pos, long id) {
                if (!uiReady) return;
                if (pos == modeGroup()) { updateModeSections(); return; }
                stopAllModes();
                prefs.edit().putInt("modeGroup", pos)
                        .putBoolean("videoMicIntentional", pos == 1 && featureIdx == 0)
                        .apply();
                updateMainButton(); updateModeSections(); updateReadyInfo();
                setStatus("已切換到「" + MODE_GROUPS[pos] + "」模式。" + modeNextStep()
                        + (pos == 1 && featureIdx == 0
                            ? "\n⚠ 麥克風會干擾播放，建議改內部音訊。"
                            : ""));
            }
            @Override public void onNothingSelected(AdapterView<?> p) {}
        });
        root.addView(modeSpinner); videoOnlyViews.add(modeSpinner);
        modeHint = infoText();
        root.addView(modeHint); videoOnlyViews.add(modeHint);

        // 主按鈕獨佔整行，避免手機上被次要按鈕擠壓裁切
        micBtn = btn("▶ 開始翻譯");
        stylePrimary(micBtn);
        micBtn.setMinWidth(0); micBtn.setSingleLine(true);
        micBtn.setMinHeight(dp(64)); micBtn.setTextSize(18);
        LinearLayout.LayoutParams micLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        micLp.topMargin = dp(12);
        micBtn.setLayoutParams(micLp);
        micBtn.setOnClickListener(v -> toggleMain());
        root.addView(micBtn); videoOnlyViews.add(micBtn);
        LinearLayout row1 = new LinearLayout(this);
        row1.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams row1Lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        row1Lp.topMargin = dp(8);
        row1.setLayoutParams(row1Lp);
        bilingualBox = new CheckBox(this); bilingualBox.setText("雙語");
        bilingualBox.setTextColor(C_TEXT); bilingualBox.setTextSize(14);
        bilingualBox.setButtonTintList(ColorStateList.valueOf(C_ACCENT));
        bilingualBox.setMinHeight(dp(52));
        bilingualBox.setChecked(prefs.getBoolean("bilingual", true));
        bilingualBox.setOnCheckedChangeListener((v, checked) -> {
            if (uiReady) { prefs.edit().putBoolean("bilingual", checked).apply(); subtitle.setText(""); showSubtitlePreview(); }
        });
        Button smaller = btn("字-"), bigger = btn("字+");
        smaller.setOnClickListener(v -> setFont(fontSize - 2));
        bigger.setOnClickListener(v -> setFont(fontSize + 2));
        Button extBtn = btn("外部開啟");
        extBtn.setOnClickListener(v -> {
            String u = currentUrl.isEmpty() ? urlInput.getText().toString().trim() : currentUrl;
            if (u.isEmpty()) { toast("先貼上連結"); return; }
            if (!u.startsWith("http")) u = "https://" + u;
            try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(u))); }
            catch (Exception e) { toast("無法外部開啟：" + e.getMessage()); }
        });
        for (Button b : new Button[]{extBtn, smaller, bigger}) {
            b.setMinWidth(0); b.setSingleLine(true);
            b.setPadding(dp(6), dp(10), dp(6), dp(10));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); b.setLayoutParams(lp);
        }
        bilingualBox.setMinWidth(0);
        bilingualBox.setLayoutParams(new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        row1.addView(extBtn); row1.addView(bilingualBox);
        row1.addView(smaller); row1.addView(bigger);
        root.addView(row1); videoOnlyViews.add(row1);
        LinearLayout rowStyle = new LinearLayout(this);
        subtitleToggleBtn2 = btn("字幕：開");
        subtitleToggleBtn2.setOnClickListener(v -> toggleSubtitleVisible());
        Button bgBtn = btn("字幕背景"), posBtn = btn("字幕位置 上/下");
        bgBtn.setOnClickListener(v -> { subtitleBgIdx = (subtitleBgIdx + 1) % 4; applySubtitleStyle(); });
        posBtn.setOnClickListener(v -> { subtitleTop = !subtitleTop; applySubtitleStyle(); });
        for (Button b : new Button[]{subtitleToggleBtn2, bgBtn, posBtn}) {
            b.setMinWidth(0); b.setSingleLine(true);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(8); b.setLayoutParams(lp); rowStyle.addView(b);
        }
        root.addView(rowStyle); videoOnlyViews.add(rowStyle);
        applySubtitleVisibility();

        volumeBar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        volumeBar.setMax(100); volumeBar.setProgress(0);
        volumeBar.setProgressTintList(ColorStateList.valueOf(C_ACCENT));
        volumeBar.setProgressBackgroundTintList(ColorStateList.valueOf(C_CARD2));
        LinearLayout.LayoutParams volLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(10));
        volLp.topMargin = dp(12); volLp.bottomMargin = dp(6);
        volumeBar.setLayoutParams(volLp);
        root.addView(volumeBar); speechModelViews.add(volumeBar);
        diagSummary = infoText(); diagSummary.setTextColor(C_TEXT);
        root.addView(diagSummary); speechModelViews.add(diagSummary);
        Button diagToggle = btn("詳細診斷 ▾");
        micInfo = infoText();
        micInfo.setText("未啟動");
        micInfo.setVisibility(View.GONE);
        diagToggle.setOnClickListener(v -> {
            boolean show = micInfo.getVisibility() != View.VISIBLE;
            micInfo.setVisibility(show ? View.VISIBLE : View.GONE);
            diagToggle.setText(show ? "詳細診斷 ▴" : "詳細診斷 ▾");
        });
        root.addView(diagToggle); speechModelViews.add(diagToggle);
        root.addView(micInfo);

        // ---- 共用設定 ----
        sharedSection = section(root);
        // v1.6.25 版本與更新（常駐顯示目前版號/上次成功檢查/手動檢查）
        sharedSection.addView(label("版本與更新"));
        updateInfo = infoText(); updateInfo.setTextColor(C_TEXT);
        sharedSection.addView(updateInfo);
        // 更新頻道：預設測試版（目前全是測試版）；選正式版只認
        // prerelease=false，查不到新版直到有正式版發布。切換立即重查。
        sharedSection.addView(label("更新頻道"));
        updateChannelSpinner = spinner(new String[]{
                "測試版（預設）", "正式版"});
        updateChannelSpinner.setSelection(
                "release".equals(prefs.getString("updateChannel",
                        "prerelease")) ? 1 : 0);
        updateChannelSpinner.setOnItemSelectedListener(
                new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> p, View v,
                                                 int pos, long id) {
                if (!uiReady) return;
                String ch = pos == 1 ? "release" : "prerelease";
                if (ch.equals(prefs.getString("updateChannel",
                        "prerelease"))) return;
                prefs.edit().putString("updateChannel", ch).apply();
                refreshUpdateInfo("");
                checkForUpdates(true);
            }
            @Override public void onNothingSelected(AdapterView<?> p) {}
        });
        sharedSection.addView(updateChannelSpinner);
        LinearLayout updateBtnRow = new LinearLayout(this);
        updateCheckBtn = btn("檢查更新");
        updateCheckBtn.setOnClickListener(v -> checkForUpdates(true));
        updateInstallBtn = btn("安裝已下載的更新");
        updateInstallBtn.setOnClickListener(v -> {
            String uri = prefs.getString("updatePendingApkUri", "");
            if (uri.isEmpty()) { toast("尚無已下載的更新"); return; }
            installDownloadedApk(Uri.parse(uri),
                    prefs.getString("updatePendingApkName", ""));
        });
        for (Button b : new Button[]{updateCheckBtn, updateInstallBtn}) {
            b.setMinWidth(0); b.setSingleLine(true); b.setMinHeight(dp(52));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(8);
            b.setLayoutParams(lp); updateBtnRow.addView(b);
        }
        sharedSection.addView(updateBtnRow);
        refreshUpdateInfo("");
        sharedSection.addView(label("語言"));
        sharedSection.addView(label("來源語言"));
        sourceSpinner = spinner(SRC_NAMES);
        sourceSpinner.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> p, View v, int pos, long id) {
                if (!uiReady) return;
                prefs.edit().putInt("sourceLangIdx", pos).apply();
                // 語系變更時若目前引擎不適用，自動切到完全適用的推薦引擎
                String newBase = SRC_BASE[pos];
                int rec = recommendedEngineFor(newBase);
                if (rec >= 0 && !engineSupports(engineIdx(), newBase)) {
                    prefs.edit().putInt("engineIdx", rec).apply();
                    if (engineSpinner != null) engineSpinner.setSelection(rec);
                    if (featureIdx != 3) setStatus("來源語言已變更，原語音引擎不適用，已自動改用推薦引擎 "
                            + packForEngine(rec).shortName + "。" + recommendationReason(newBase));
                } else if (rec < 0) {
                    if (featureIdx != 3) setStatus("此來源語言手機端無適用語音辨識引擎。"
                            + recommendationReason(newBase));
                }
                updateHardwareInfo(); updateReadyInfo(); updateOcrEngineUi();
                if (internalActive) restartInternalRecognizer("來源語言已變更");
                if (deviceActive) {
                    cancelRecognizer();
                    scheduleDeviceRestart(300);
                    preloadModelIfExplicit();
                }
            }
            @Override public void onNothingSelected(AdapterView<?> p) {}
        });
        sharedSection.addView(sourceSpinner);
        sharedSection.addView(label("目標語言"));
        langSpinner = spinner(LANG_NAMES);
        langSpinner.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> p, View v, int pos, long id) {
                if (!uiReady) return;
                prefs.edit().putString("targetLang", LANG_CODES[pos]).apply();
                preloadModelIfExplicit();
                if (internalActive || deviceActive || recording || streamActive)
                    setStatus("目標語言已改為 " + LANG_NAMES[pos] + "，下一句字幕起生效。");
            }
            @Override public void onNothingSelected(AdapterView<?> p) {}
        });
        sharedSection.addView(langSpinner);
        sharedSection.addView(label("② 文字翻譯"));
        TextView cloudHint = infoText();
        cloudHint.setText("預設本地免金鑰；雲端會送出文字（可能收費），失敗退回本地。");
        sharedSection.addView(cloudHint);
        // v1.6.22 B站 AI 翻譯卡片直接放在②文字翻譯，不藏進階設定範本選單
        indexCardInfo = infoText();
        indexCardInfo.setTextColor(C_TEXT);
        indexCardInfo.setBackground(rounded(C_CARD, 14, C_STROKE, 1));
        indexCardInfo.setPadding(dp(14), dp(12), dp(14), dp(12));
        sharedSection.addView(indexCardInfo);
        LinearLayout indexBtnRow = new LinearLayout(this);
        indexEnableBtn = btn("啟用 B站 AI 翻譯");
        stylePrimary(indexEnableBtn);
        indexEnableBtn.setOnClickListener(v -> confirmApplyIndexTemplate());
        indexDisableBtn = btn("停用");
        indexDisableBtn.setOnClickListener(v -> disableIndexTemplate());
        Button indexTestBtn = btn("連線測試");
        indexTestBtn.setOnClickListener(v -> testIndexTemplate());
        for (Button b : new Button[]{indexEnableBtn, indexDisableBtn,
                indexTestBtn}) {
            b.setMinWidth(0); b.setSingleLine(true); b.setMinHeight(dp(52));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(8);
            b.setLayoutParams(lp); indexBtnRow.addView(b);
        }
        sharedSection.addView(indexBtnRow);
        // v1.6.27 PLaMo/Hy-MT3/本地目錄卡（②文字翻譯，非預設）
        translateTemplateInfo = infoText();
        translateTemplateInfo.setTextColor(C_TEXT);
        translateTemplateInfo.setBackground(rounded(C_CARD, 14, C_STROKE, 1));
        translateTemplateInfo.setPadding(dp(14), dp(12), dp(14), dp(12));
        LinearLayout.LayoutParams ttLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        ttLp.topMargin = dp(10);
        translateTemplateInfo.setLayoutParams(ttLp);
        sharedSection.addView(translateTemplateInfo);
        LinearLayout ttRow1 = new LinearLayout(this);
        Button plamoBtn = btn("套用 PLaMo 3");
        plamoBtn.setOnClickListener(v -> confirmApplyPlamoTemplate());
        Button hymtBtn = btn("套用 Hy-MT3");
        hymtBtn.setOnClickListener(v -> confirmApplyHyMtTemplate());
        Button localCatalogBtn = btn("本地模型目錄");
        localCatalogBtn.setOnClickListener(v -> showLocalCatalog());
        for (Button b : new Button[]{plamoBtn, hymtBtn, localCatalogBtn}) {
            b.setMinWidth(0); b.setSingleLine(true); b.setMinHeight(dp(52));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(8);
            b.setLayoutParams(lp); ttRow1.addView(b);
        }
        sharedSection.addView(ttRow1);
        LinearLayout ttRow2 = new LinearLayout(this);
        Button ttTestBtn = btn("範本連線測試");
        ttTestBtn.setOnClickListener(v -> testTranslateTemplate());
        translateTemplateDisableBtn = btn("停用範本");
        translateTemplateDisableBtn.setOnClickListener(
                v -> disableTranslateTemplate("翻譯範本"));
        for (Button b : new Button[]{ttTestBtn,
                translateTemplateDisableBtn}) {
            b.setMinWidth(0); b.setSingleLine(true); b.setMinHeight(dp(52));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(8);
            b.setLayoutParams(lp); ttRow2.addView(b);
        }
        sharedSection.addView(ttRow2);
        refreshIndexCard();
        cloudBox = new CheckBox(this);
        cloudBox.setText("啟用雲端翻譯");
        cloudBox.setTextColor(C_TEXT);
        cloudBox.setMinHeight(dp(48));
        cloudBox.setChecked(prefs.getBoolean("cloudEnabled", false));
        cloudBox.setOnCheckedChangeListener((b, c) -> {
            prefs.edit().putBoolean("cloudEnabled", c).apply();
            updateSettingsDiag();
            if (!uiReady || loadingSettings) return;
            setStatus(c ? (cloudReady(prefs.getString("trEndpoint", ""),
                    prefs.getString("trKey", ""))
                ? "雲端翻譯已啟用，備援順序：" + FALLBACK_NAMES[fallbackIdx()] + "。"
                : "雲端未填金鑰，先用本地（進階設定填）。")
                : "雲端已關閉，使用本地模型。");
        });
        sharedSection.addView(cloudBox);
        LinearLayout cloudFeatRow = new LinearLayout(this);
        String[][] cloudFeats = {{"cloud_video","影片"},{"cloud_conv","對話"},
                {"cloud_voice","語音"},{"cloud_text","文字"}};
        for (int i = 0; i < cloudFeats.length; i++) {
            String[] cf = cloudFeats[i];
            CheckBox cb = new CheckBox(this);
            cloudFeatBoxes[i] = cb;
            cb.setText(cf[1]); cb.setTextColor(C_TEXT);
            cb.setChecked(prefs.getBoolean(cf[0], true));
            final String key = cf[0];
            cb.setOnCheckedChangeListener((b, c) -> {
                prefs.edit().putBoolean(key, c).apply(); updateSettingsDiag();
            });
            cloudFeatRow.addView(cb);
        }
        sharedSection.addView(cloudFeatRow);
        Button cloudTest = btn("測試雲端連線");
        cloudTest.setOnClickListener(v -> testCloudDetailed());
        sharedSection.addView(cloudTest);
        Button advToggle = btn("進階設定 ▾");
        LinearLayout.LayoutParams advLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        advLp.topMargin = dp(18); advToggle.setLayoutParams(advLp);
        root.addView(advToggle);
        advancedSection = section(root);
        advancedSection.setVisibility(View.GONE);
        advToggle.setOnClickListener(v -> {
            boolean show = advancedSection.getVisibility() != View.VISIBLE;
            advancedSection.setVisibility(show ? View.VISIBLE : View.GONE);
            advToggle.setText(show ? "進階設定 ▴"
                    : "進階設定 ▾");
        });


        // ---- 內部音訊區 ----
        internalSection = section(advancedSection);
        internalSection.addView(label("① 語音辨識引擎"));
        TextView engineGuide = infoText();
        engineGuide.setText("供影片/對話/語音；圖文不用。SenseVoice 中/英/日/韓/粵，Moonshine 僅日文，Zipformer 八語較重；其他語系改本地後端。");
        internalSection.addView(engineGuide);
        engineSpinner = spinner(ENGINE_NAMES);
        engineSpinner.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> p, View v, int pos, long id) {
                if (!uiReady) return;
                prefs.edit().putInt("engineIdx", pos).apply();
                updateOnnxInfo();
                if (internalActive) restartInternalRecognizer("辨識引擎已變更");
                ModelPack pack = packForEngine(pos);
                String langErr = engineLanguageError(pos);
                setStatus("辨識引擎：" + pack.name + (modelPackReady(pack) ? "（已下載）" : "（約 " + pack.sizeText() + "，啟動時下載）") + "。" + (langErr != null ? langErr : ""));
            }
            @Override public void onNothingSelected(AdapterView<?> p) {}
        });
        internalSection.addView(engineSpinner);
        internalSection.addView(label("模型（下載後離線）"));
        onnxSummary = infoText(); onnxSummary.setTextColor(C_TEXT);
        internalSection.addView(onnxSummary);
        unusedDeleteBtn = btn("刪除未使用模型（釋放空間）");
        unusedDeleteBtn.setOnClickListener(v -> {
            if (internalActive) { toast("辨識進行中，先停止再刪除模型"); return; }
            int rec = recommendedEngineFor(sourceBase());
            StringBuilder names = new StringBuilder(); long bytes = 0;
            for (ModelPack pk : ONNX_PACKS)
                if (modelPackReady(pk) && pk.engine != rec && pk.engine != engineIdx()) {
                    names.append(pk.shortName).append(" "); bytes += pk.totalBytes();
                }
            if (bytes == 0) { toast("沒有未使用的已下載模型"); return; }
            String msg = "刪除 " + names.toString().trim() + "，釋放約 "
                    + String.format("%.1fMiB", bytes / 1048576.0)
                    + "？之後需要可重新下載。";
            new AlertDialog.Builder(this).setTitle("刪除未使用模型？").setMessage(msg)
                    .setPositiveButton("刪除", (d, w) -> {
                        for (ModelPack pk : ONNX_PACKS)
                            if (modelPackReady(pk) && pk.engine != rec
                                    && pk.engine != engineIdx()) deleteModelPack(pk);
                        updateOnnxInfo(); toast("已刪除未使用模型");
                    }).setNegativeButton("取消", null).show();
        });
        internalSection.addView(unusedDeleteBtn);
        for (int i = 0; i < ONNX_PACKS.length; i++) {
            final ModelPack pack = ONNX_PACKS[i];
            TextView info = infoText();
            onnxInfoViews[i] = info;
            internalSection.addView(info);
            LinearLayout row = new LinearLayout(this);
            Button dl = btn("下載 " + pack.shortName);
            dl.setOnClickListener(v -> {
                if (modelPackReady(pack)) { toast(pack.shortName + " 模型已下載"); updateOnnxInfo(); }
                else downloadOnnxModel(pack, null);
            });
            Button del = btn("刪除 " + pack.shortName);
            del.setOnClickListener(v -> {
                if (internalActive) { toast("辨識進行中，先停止再刪除模型"); return; }
                if (modelDownloading && pack.id.equals(downloadingPackId)) {
                    toast("模型下載中，先取消下載再刪除"); return;
                }
                boolean ok = deleteModelPack(pack);
                toast(ok ? "已刪除 " + pack.shortName + " 模型，可重新下載" : "刪除失敗");
                updateOnnxInfo();
            });
            for (Button b : new Button[]{dl, del}) {
                b.setMinWidth(0); b.setSingleLine(true);
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                        0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
                lp.setMarginEnd(dp(8)); b.setLayoutParams(lp);
            }
            row.addView(dl); row.addView(del);
            internalSection.addView(row);
        }
        internalSection.addView(label("辨識效能"));
        perfSpinner = spinner(PERF_NAMES);
        perfSpinner.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> p, View v, int pos, long id) {
                if (!uiReady) return;
                prefs.edit().putInt("perfIdx", pos).apply();
                if (internalActive) restartInternalRecognizer("效能模式已變更");
                else setStatus("效能模式已改為「" + PERF_NAMES[pos] + "」，按開始時生效。");
            }
            @Override public void onNothingSelected(AdapterView<?> p) {}
        });
        internalSection.addView(perfSpinner);

        // ---- 硬體檢測卡 ----
        LinearLayout hwSection = section(advancedSection);
        hwSection.addView(label("裝置檢測"));
        hardwareInfo = infoText();
        hardwareInfo.setBackground(rounded(C_CARD, 14, C_STROKE, 1));
        hardwareInfo.setPadding(dp(14), dp(12), dp(14), dp(12));
        hwSection.addView(hardwareInfo);
        Button applyHw = btn("套用建議");
        stylePrimary(applyHw);
        LinearLayout.LayoutParams hwLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        hwLp.topMargin = dp(10);
        applyHw.setLayoutParams(hwLp);
        applyHw.setOnClickListener(v -> applyHardwareSuggestion());
        hwSection.addView(applyHw);

        // ---- 雲端/本地模型設定區（v1.6.7，進階收合內，常用開關在上方）----
        LinearLayout cloudSection = section(advancedSection);
        cloudSection.addView(label("雲端/本地模型"));
        TextView cloudGuide = infoText();
        cloudGuide.setText("分開填辨識/翻譯/OCR；金鑰只存本機，雲端可能收費，變更自動套用。");
        cloudSection.addView(cloudGuide);
        cloudSection.addView(label("供應商範本"));
        providerSpinner = spinner(PROVIDER_NAMES);
        bindSpinner(providerSpinner, "providerIdx");
        cloudSection.addView(providerSpinner);
        Button applyProvider = btn("套用範本");
        applyProvider.setOnClickListener(v -> {
            int idx = providerSpinner.getSelectedItemPosition();
            if (idx == PROVIDER_INDEX) { confirmApplyIndexTemplate(); return; }
            if (idx == PROVIDER_PLAMO) { confirmApplyPlamoTemplate(); return; }
            if (idx == PROVIDER_HYMT) { confirmApplyHyMtTemplate(); return; }
            if (idx == PROVIDER_LOCAL_TR) { showLocalCatalog(); return; }
            String url = PROVIDER_URLS[idx];
            fSttEndpoint.setText(url); fTrEndpoint.setText(url); fOcrEndpoint.setText(url);
            prefs.edit().putInt("providerIdx", idx)
                    .putString("translateTemplateId", "")
                    .putBoolean("indexTemplateEnabled", false).apply();
            saveSettings(); updateSettingsDiag(); refreshIndexCard();
            boolean ok = url.equals(prefs.getString("trEndpoint", ""))
                    && prefs.getInt("providerIdx", -1) == idx
                    && !indexTemplateEnabled();
            setStatus(ok ? "已套用範本：" + PROVIDER_NAMES[idx] + "。"
                    + (idx >= 2 ? "請把 IP 改成電腦區網 IP。" : "請填金鑰與模型。")
                    : "⚠ 範本套用失敗，請再試一次。");
        });
        cloudSection.addView(applyProvider);
        cloudSection.addView(label("辨識 STT 端點"));
        fSttEndpoint = field("https://api.openai.com/v1", false); cloudSection.addView(fSttEndpoint);
        cloudSection.addView(label("辨識 STT 模型"));
        fSttModel = field("例如 whisper-1", false); cloudSection.addView(fSttModel);
        Button sttList = btn("取得辨識模型清單");
        sttList.setOnClickListener(v -> fetchModelList("辨識", fSttEndpoint, fSttKey, fSttModel));
        cloudSection.addView(sttList);
        cloudSection.addView(label("辨識 STT 金鑰"));
        fSttKey = field("sk-...", true); cloudSection.addView(fSttKey);
        cloudSection.addView(label("翻譯端點"));
        fTrEndpoint = field("https://api.openai.com/v1", false); cloudSection.addView(fTrEndpoint);
        cloudSection.addView(label("翻譯模型"));
        fTrModel = field("gpt-4o-mini", false); cloudSection.addView(fTrModel);
        Button trList = btn("取得翻譯模型清單");
        trList.setOnClickListener(v -> fetchModelList("翻譯", fTrEndpoint, fTrKey, fTrModel));
        cloudSection.addView(trList);
        cloudSection.addView(label("翻譯金鑰"));
        fTrKey = field("sk-...", true); cloudSection.addView(fTrKey);
        cloudSection.addView(label("OCR 視覺端點（留空沿用翻譯端點）"));
        fOcrEndpoint = field("留空沿用翻譯端點", false); cloudSection.addView(fOcrEndpoint);
        cloudSection.addView(label("OCR 視覺模型（留空用 ML Kit）"));
        fOcrModel = field("例如支援圖片的視覺模型名", false); cloudSection.addView(fOcrModel);
        Button ocrList = btn("取得 OCR 模型清單");
        ocrList.setOnClickListener(v -> fetchModelList("OCR",
                fOcrEndpoint.getText().toString().trim().isEmpty() ? fTrEndpoint : fOcrEndpoint,
                fOcrKey.getText().toString().trim().isEmpty() ? fTrKey : fOcrKey, fOcrModel));
        cloudSection.addView(ocrList);
        cloudSection.addView(label("OCR 金鑰（留空沿用翻譯）"));
        fOcrKey = field("留空沿用翻譯金鑰", true); cloudSection.addView(fOcrKey);
        cloudSection.addView(label("備援順序"));
        fallbackSpinner = spinner(FALLBACK_NAMES);
        bindSpinner(fallbackSpinner, "fallbackIdx");
        cloudSection.addView(fallbackSpinner);
        cloudSection.addView(label("逾時 / 重試 / 翻譯溫度"));
        timeoutSpinner = spinner(TIMEOUT_NAMES); bindSpinner(timeoutSpinner, "cloudTimeoutIdx");
        cloudSection.addView(timeoutSpinner);
        retrySpinner = spinner(RETRY_NAMES); bindSpinner(retrySpinner, "cloudRetryIdx");
        cloudSection.addView(retrySpinner);
        tempSpinner = spinner(TEMP_NAMES); bindSpinner(tempSpinner, "cloudTempIdx");
        cloudSection.addView(tempSpinner);
        cloudStreamBox = new CheckBox(this);
        cloudStreamBox.setText("串流回應");
        cloudStreamBox.setTextColor(C_TEXT);
        cloudStreamBox.setChecked(prefs.getBoolean("cloudStream", false));
        cloudStreamBox.setOnCheckedChangeListener((b, c) -> {
            prefs.edit().putBoolean("cloudStream", c).apply(); updateSettingsDiag();
        });
        cloudSection.addView(cloudStreamBox);
        Button cloudTest2 = btn("測試雲端連線");
        cloudTest2.setOnClickListener(v -> testCloudDetailed());
        cloudSection.addView(cloudTest2);
        Button usageReset = btn("清除雲端用量估算");
        usageReset.setOnClickListener(v -> {
            prefs.edit().putInt("cloudCalls", 0).putInt("cloudChars", 0)
                    .putInt("cloudFailures", 0).apply();
            updateSettingsDiag(); toast("用量估算已清除");
        });
        cloudSection.addView(usageReset);
        cloudDiagInfo = infoText(); cloudDiagInfo.setTextColor(C_TEXT);
        cloudSection.addView(cloudDiagInfo);
        // v1.6.19 Index-Translate：連線測試、術語表、雙軌精修開關
        Button indexTest = btn("測試 B站 AI 翻譯");
        indexTest.setOnClickListener(v -> testIndexTemplate());
        LinearLayout.LayoutParams itLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        itLp.topMargin = dp(8); indexTest.setLayoutParams(itLp);
        cloudSection.addView(indexTest);
        cloudSection.addView(label("術語對照（例：原神=Genshin）"));
        fGlossary = field("術語對照（選填）", false);
        cloudSection.addView(fGlossary);
        autoSaveField(fGlossary);
        refineBox = new CheckBox(this);
        refineBox.setText("雙軌精修字幕（需 B站 AI／PLaMo／Hy-MT3 範本）");
        refineBox.setTextColor(C_TEXT); refineBox.setTextSize(14);
        refineBox.setButtonTintList(ColorStateList.valueOf(C_ACCENT));
        refineBox.setMinHeight(dp(52));
        refineBox.setChecked(prefs.getBoolean("indexRefineEnabled", true));
        refineBox.setOnCheckedChangeListener((b, c) -> {
            prefs.edit().putBoolean("indexRefineEnabled", c).apply();
            updateSettingsDiag();
            toast(c ? "精修已開（需啟用翻譯範本才會送）" : "精修已關，只用快速軌");
        });
        cloudSection.addView(refineBox);
        TextView indexNote = infoText();
        indexNote.setText("B站 AI 翻譯免費免金鑰，文字/圖片送 Bilibili，失敗退回 ML Kit。");
        cloudSection.addView(indexNote);
        for (EditText f : new EditText[]{fSttEndpoint, fSttModel, fSttKey, fTrEndpoint,
                fTrModel, fTrKey, fOcrEndpoint, fOcrModel, fOcrKey}) autoSaveField(f);

        // ---- 麥克風區 ----
        micSection = section(advancedSection);
        micSection.addView(label("麥克風設定"));
        micPermInfo = infoText();
        micSection.addView(micPermInfo);
        micSection.addView(label("收音翻譯方式"));
        micSubSpinner = spinner(MIC_SUBS);
        micSubSpinner.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> p, View v, int pos, long id) {
                if (!uiReady) return;
                if (pos == micSub()) { updateModeSections(); return; }
                stopAllModes();
                prefs.edit().putInt("micSub", pos).apply();
                updateMainButton(); updateModeSections();
                setStatus("麥克風方式已改為「" + MIC_SUBS[pos] + "」。" + modeNextStep());
            }
            @Override public void onNothingSelected(AdapterView<?> p) {}
        });
        micSection.addView(micSubSpinner);
        micSection.addView(label("麥克風靈敏度"));
        micSensSpinner = spinner(MIC_SENS_NAMES);
        micSensSpinner.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> p, View v, int pos, long id) {
                if (uiReady) prefs.edit().putInt("micSensIdx", pos).apply();
            }
            @Override public void onNothingSelected(AdapterView<?> p) {}
        });
        micSection.addView(micSensSpinner);
        micSection.addView(label("後端服務"));
        backendSpinner = spinner(BACKENDS);
        backendSpinner.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> p, View v, int pos, long id) {
                if (!uiReady) return;
                prefs.edit().putInt("backend", pos).apply();
                updateModeSections();
            }
            @Override public void onNothingSelected(AdapterView<?> p) {}
        });
        micSection.addView(backendSpinner);
        // ---- 本地後端串流區（與麥克風後端共用本地版位址/token）----
        streamSection = section(advancedSection);
        streamSection.addView(label("電腦本地版串流設定"));
        streamInfo = infoText();
        streamInfo.setText("電腦開本地版，手機填位址/token 後測試連線。");
        streamSection.addView(streamInfo);
        streamSection.addView(label("本地版位址"));
        fLocalUrl = field("http://192.168.1.10:8772", false); streamSection.addView(fLocalUrl);
        streamSection.addView(label("本地版 token"));
        fLocalToken = field("token", true); streamSection.addView(fLocalToken);
        autoSaveField(fLocalUrl); autoSaveField(fLocalToken);
        Button localTest = btn("測試本地服務");
        localTest.setOnClickListener(v -> testLocalServices());
        streamSection.addView(localTest);
        localSvcInfo = infoText(); localSvcInfo.setTextColor(C_TEXT);
        streamSection.addView(localSvcInfo);

        // ---- v1.6.11 聊天登入發言（官方 OAuth，憑證自建）----
        LinearLayout oauthSection = section(advancedSection);
        oauthSection.addView(label("聊天登入發言"));
        TextView oauthGuide = infoText();
        oauthGuide.setText("讀聊天免登入；直接發言需自建 Client ID（下方引導），或免登入複製貼上。");
        oauthSection.addView(oauthGuide);
        Button gWizard = btn("引導設定 Google 登入");
        stylePrimary(gWizard);
        gWizard.setOnClickListener(v -> openChatAuthWizard("google"));
        Button tWizard = btn("引導設定 Twitch 登入");
        stylePrimary(tWizard);
        tWizard.setOnClickListener(v -> openChatAuthWizard("twitch"));
        for (Button b : new Button[]{gWizard, tWizard}) {
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.topMargin = dp(8); b.setLayoutParams(lp);
            oauthSection.addView(b);
        }
        oauthSection.addView(label("已有 Client ID 可直接填"));
        fGoogleClientId = field("Google OAuth Client ID（桌面應用程式）", false);
        fGoogleClientSecret = field("Google OAuth Client Secret（遮罩保存）", true);
        fTwitchClientId = field("Twitch Client ID", false);
        oauthSection.addView(fGoogleClientId);
        oauthSection.addView(fGoogleClientSecret);
        oauthSection.addView(fTwitchClientId);
        LinearLayout oauthRow = new LinearLayout(this);
        Button gLogin = btn("登入 Google/YouTube");
        gLogin.setOnClickListener(v -> googleLogin());
        Button tLogin = btn("登入 Twitch");
        tLogin.setOnClickListener(v -> twitchLogin());
        Button oauthSave = btn("儲存 OAuth 設定");
        oauthSave.setOnClickListener(v -> { saveOauthSettings(); toast("已儲存"); });
        for (Button b : new Button[]{gLogin, tLogin, oauthSave}) {
            b.setMinWidth(0);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(8); b.setLayoutParams(lp);
            oauthRow.addView(b);
        }
        oauthSection.addView(oauthRow);
        LinearLayout oauthRow2 = new LinearLayout(this);
        Button gLogout = btn("登出 Google");
        gLogout.setOnClickListener(v -> logoutPlatform("google"));
        Button tLogout = btn("登出 Twitch");
        tLogout.setOnClickListener(v -> logoutPlatform("twitch"));
        Button gConsole = btn("開 Google Cloud Console");
        gConsole.setOnClickListener(v -> openUrl(
                "https://console.cloud.google.com/apis/credentials"));
        Button tConsole = btn("開 Twitch 開發者主控台");
        tConsole.setOnClickListener(v -> openUrl("https://dev.twitch.tv/console/apps"));
        for (Button b : new Button[]{gLogout, tLogout, gConsole, tConsole}) {
            b.setMinWidth(0);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(8); b.setLayoutParams(lp);
            oauthRow2.addView(b);
        }
        oauthSection.addView(oauthRow2);
        oauthStatus = infoText(); oauthStatus.setTextColor(C_TEXT);
        oauthSection.addView(oauthStatus);
        // v1.6.23 Bilibili QR 掃碼登入（非官方文件端點明示；session
        // Keystore 加密存本機，不進匯出/log/診斷）
        oauthSection.addView(label("Bilibili 登入（QR 掃碼）"));
        TextView biliQrGuide = infoText();
        biliQrGuide.setText("登入後播放器解除 30 秒試看、可用官方字幕與發言（只用你的帳號權限）。同機按「用 B站 App 確認登入」即可，不用掃自己螢幕。");
        oauthSection.addView(biliQrGuide);
        LinearLayout biliQrRow = new LinearLayout(this);
        Button biliQrLogin = btn("Bilibili QR 掃碼登入");
        stylePrimary(biliQrLogin);
        biliQrLogin.setOnClickListener(v -> startBiliQrLogin());
        Button biliQrLogout = btn("登出 Bilibili");
        biliQrLogout.setOnClickListener(v -> logoutBili());
        for (Button b : new Button[]{biliQrLogin, biliQrLogout}) {
            b.setMinWidth(0);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(8); b.setLayoutParams(lp);
            biliQrRow.addView(b);
        }
        oauthSection.addView(biliQrRow);
        biliQrStatus = infoText(); biliQrStatus.setTextColor(C_TEXT);
        oauthSection.addView(biliQrStatus);
        refreshBiliQrStatus();

        // ---- 設定匯出/匯入/恢復預設/實際生效診斷（v1.6.7）----
        LinearLayout settingsSection = section(advancedSection);
        settingsSection.addView(label("設定管理"));
        settingsInfo = infoText(); settingsInfo.setTextColor(C_TEXT);
        settingsSection.addView(settingsInfo);
        fSettingsJson = field("設定 JSON（匯出會填入這裡，也可貼上後匯入）", false);
        fSettingsJson.setSingleLine(false);
        fSettingsJson.setMinLines(4);
        settingsSection.addView(fSettingsJson);
        LinearLayout setRow = new LinearLayout(this);
        Button exportBtn = btn("匯出設定 JSON");
        exportBtn.setOnClickListener(v -> exportSettings());
        Button importBtn = btn("匯入設定 JSON");
        importBtn.setOnClickListener(v -> importSettings());
        Button resetBtn = btn("恢復預設");
        resetBtn.setOnClickListener(v -> resetSettings());
        for (Button b : new Button[]{exportBtn, importBtn, resetBtn}) {
            b.setMinWidth(0); b.setSingleLine(true);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(8); b.setLayoutParams(lp);
            setRow.addView(b);
        }
        settingsSection.addView(setRow);

        TextView boundary = infoText();
        boundary.setText("不能連 Muse，也不能擷取其他 App 音訊；麥克風請勿戴耳機。");
        boundary.setPadding(dp(2), dp(14), dp(2), 0);
        advancedSection.addView(boundary);

        LinearLayout row2 = new LinearLayout(this);
        Button save = btn("儲存設定");
        save.setOnClickListener(v -> { saveSettings(); toast("已儲存"); });
        Button test = btn("測試連線");
        test.setOnClickListener(v -> { saveSettings(); testConnection(); });
        stylePrimary(save);
        LinearLayout.LayoutParams saveLp = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        saveLp.setMarginEnd(dp(8)); saveLp.topMargin = dp(16);
        save.setLayoutParams(saveLp);
        LinearLayout.LayoutParams testLp = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        testLp.topMargin = dp(16);
        test.setLayoutParams(testLp);
        row2.addView(save); row2.addView(test);
        advancedSection.addView(row2);

        // v1.6.14 頁面順序（上到下）重排：舊順序搜尋大區塊在播放器之前，
        // 播放畫面被推到首屏外要捲很久。新順序以觀看體感為準：
        // 標題→四入口→(語音/文字區，影片時隱藏)→直播連結→貼上工具→
        // 播放器→開始翻譯→字幕控制→聊天→狀態→就緒/模型→翻譯方式→
        // 搜尋（預設收合）→三步說明→音量/診斷→語言設定→進階設定。
        // 四入口順序維持影片→對話→語音→畫面截圖文字（定案不改）。
        if (root.getChildCount() == 29) {
            int[] order = {0,1,3,4,5,6,7,8,13,19,20,21,14,15,10,11,12,
                    16,17,18,9,2,22,23,24,25,26,27,28};
            java.util.List<View> kids = new ArrayList<>();
            for (int i = 0; i < root.getChildCount(); i++) kids.add(root.getChildAt(i));
            root.removeAllViews();
            for (int idx : order) root.addView(kids.get(idx));
        }
        root.setLayoutParams(new ScrollView.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        ScrollView scroll = new ScrollView(this);
        mainScroll = scroll;
        scroll.setBackgroundColor(C_BG);
        scroll.setFillViewport(true);
        scroll.addView(root);
        setContentView(scroll);
    }

    private int dp(int v) { return (int) (v * getResources().getDisplayMetrics().density); }
    private void toast(String s) { Toast.makeText(this, s, Toast.LENGTH_LONG).show(); }
    private void setFont(float f) {
        fontSize = Math.max(12f, Math.min(40f, f));
        subtitle.setTextSize(fontSize);
        subtitle.setMaxLines(subtitleMaxLines());
        prefs.edit().putFloat("fontSize", fontSize).apply();
        showSubtitlePreview();
    }
    private void setStatus(String s) { ui.post(() -> status.setText(s)); }
    private void setMicInfo(String s) { ui.post(() -> micInfo.setText(s)); }
    private String targetLang() { return LANG_CODES[langSpinner.getSelectedItemPosition()]; }

    private static String capSubtitle(String t) {
        if (t == null) return "";
        t = t.trim();
        // 超長只顯示最新部分（尾端），避免迴圈文整屏覆蓋影片與全螢幕按鈕
        return t.length() > 90 ? "…" + t.substring(t.length() - 90) : t;
    }

    private String capSubtitleForFont(String t) {
        if (t == null) return "";
        t = t.trim();
        int cap = fontSize >= 30 ? 42 : fontSize >= 24 ? 60 : 90;
        return t.length() > cap ? "…" + t.substring(t.length() - cap) : t;
    }
    private void showSubtitle(String translated, String original) {
        showSubtitle(translated, original, false);
    }
    /** provisional=true 為未完句 partial 先行譯文（v1.6.21）：立即
     *  顯示不排隊、不送精修；定稿句替換 partial 也不等最短停留
     *  （同一句完成，不算閃爍）。定稿句之間維持約 1.2 秒防閃爍。 */
    private void showSubtitle(String translated, String original,
                              boolean provisional) {
        // 雙軌精修：快速軌照常即時顯示不等待，精修批次在背景跑，
        // 回來只替換對應句（仍在顯示才換，不跳動）。
        if (!provisional && featureIdx == 0 && translated != null && original != null
                && !original.trim().isEmpty() && !translated.trim().isEmpty()
                && !original.trim().equals(translated.trim()))
            enqueueRefineCue(original.trim(), translated.trim());
        // v1.6.20 字幕顯示層：移除強制句尾句點（？！…保留）、語意斷行
        // 最多兩行；逐字稿/精修紀錄保留完整標點。
        int perLine = fontSize >= 30 ? 14 : fontSize >= 24 ? 18 : 22;
        String tr = SubtitlePipeline.SubtitleWrap.wrap(
                SubtitlePipeline.SubtitlePunctuation.display(
                        capSubtitleForFont(translated)), perLine);
        String og = SubtitlePipeline.SubtitlePunctuation.display(
                capSubtitleForFont(original));
        ui.post(() -> {
            String shown = bilingualBox.isChecked() && !og.isEmpty() && !og.equals(tr)
                    ? tr + "\n" + og : tr;
            // 最短停留約 1.2 秒避免字幕閃爍；期間新句只留最新一句排隊。
            // partial 先行譯文與「定稿替換 partial」立即顯示（v1.6.21
            // 延遲修正：先前 partial 與其定稿也被停留擋住最多 1.2 秒）。
            long now = System.currentTimeMillis();
            long wait = (provisional || lastShownPartial)
                    ? 0 : lastSubtitleShownAt + 1200 - now;
            diagStageDisplayMs = Math.max(0, wait);
            int seq = ++subtitleShowSeq;
            if (wait > 0 && lastSubtitleShownAt > 0
                    && !shown.equals(pendingSubtitleText)) {
                pendingSubtitleText = shown;
                ui.postDelayed(() -> {
                    if (seq != subtitleShowSeq) return;
                    pendingSubtitleText = null;
                    lastSubtitleShownAt = System.currentTimeMillis();
                    lastShownPartial = provisional;
                    applySubtitleText(shown);
                }, wait);
                return;
            }
            pendingSubtitleText = null;
            lastSubtitleShownAt = now;
            lastShownPartial = provisional;
            applySubtitleText(shown);
        });
    }
    private void applySubtitleText(String shown) {
        subtitle.setText(shown);
        if (voiceResult != null && featureIdx == 1) voiceResult.setText(shown);
        if (textResult != null && (featureIdx == 2 || featureIdx == 3))
            textResult.setText(shown);
    }

    // 重複幻覺後處理：辨識模型遇音樂/停頓/聽不清時會輸出
    // 「asaasaasa…」「Lily Lily Lily…」「同句重複多次」的迴圈文，ML Kit 照翻
    // 就整屏垃圾。偵測連續重複子字串/詞/句，截斷為一次；短單位大量重複
    // （整塊幾乎都是迴圈）直接移除該段。正常重複兩次保留，不誤殺。
    static String cleanRepetition(String text) {
        if (text == null) return "";
        String t = text.replaceAll("\\s+", " ").trim();
        if (t.length() < 12) return t;
        // 1) 連續重複子字串（涵蓋 CJK 無空格與拉丁詞迴圈）
        for (int iter = 0; iter < 4; iter++) {
            int bestStart = -1, bestPeriod = 0, bestCount = 0, bestCover = 0;
            for (int period = 1; period <= 40 && period * 3 <= t.length(); period++) {
                for (int i = 0; i + period * 3 <= t.length(); i++) {
                    String unit = t.substring(i, i + period);
                    if (unit.trim().isEmpty()) continue;
                    int count = 1;
                    while (i + period * (count + 1) <= t.length()
                            && t.substring(i + period * count, i + period * (count + 1)).equals(unit))
                        count++;
                    int cover = period * count;
                    if (count >= 3 && cover >= 12 && cover > bestCover) {
                        bestStart = i; bestPeriod = period; bestCount = count; bestCover = cover;
                    }
                }
            }
            if (bestStart < 0) break;
            String unit = t.substring(bestStart, bestStart + bestPeriod);
            // 短單位（<=3 字）大量重複多半是純幻覺（asaasa…、百合百合…），整段移除；
            // 較長單位保留一次（同句重複多次只留一句）
            String keep = (bestPeriod <= 3 && bestCount >= 4) ? "" : unit;
            t = (t.substring(0, bestStart) + keep
                    + t.substring(bestStart + bestCover)).replaceAll("\\s+", " ").trim();
            if (t.length() < 12) break;
        }
        // 2) 空格分隔的詞連續重複 >=3 次只留一次（Lily Lily Lily）
        String[] words = t.split(" ");
        if (words.length >= 3) {
            StringBuilder sb = new StringBuilder();
            int run = 1;
            for (int i = 0; i < words.length; i++) {
                if (i > 0 && words[i].equalsIgnoreCase(words[i - 1])) run++; else run = 1;
                if (run <= 2) { if (sb.length() > 0) sb.append(' '); sb.append(words[i]); }
            }
            t = sb.toString().trim();
        }
        return t;
    }

    // ---------- v1.6.19 雙軌精修字幕（快速軌＋Index 批次精修） ----------
    // 適用 YouTube/Twitch/Bilibili 字幕與 ASR 原文。只有啟用 Index 範本
    // 才送原文；批次 10 句或 6 秒、編號對齊驗證、不一致逐句重試（在
    // indexBatchTranslate）、限流/逾時降載停 120 秒並保留快速譯文。
    private static final class RefineCue {
        long id; String original, fast, refined, state = "精修中";
    }
    private final ArrayDeque<RefineCue> refineQueue = new ArrayDeque<>();
    private final ArrayList<RefineCue> refineHistory = new ArrayList<>();
    private final ArrayDeque<ChatRow> chatRefineQueue = new ArrayDeque<>();
    private long refineCueSeq = 0, currentCueId = 0;
    private volatile long refineDisabledUntil = 0;
    private boolean refineTimerScheduled = false;
    private String lastRefineKey = "";
    private TextView refineStatusView;

    private void enqueueRefineCue(String original, String fast) {
        if (!refineEnabled()) return;
        String key = original + "|" + fast;
        synchronized (refineQueue) {
            if (key.equals(lastRefineKey)) return; // 串流重複顯示同一句不重送
            lastRefineKey = key;
            RefineCue cue = new RefineCue();
            cue.id = ++refineCueSeq; currentCueId = cue.id;
            cue.original = original; cue.fast = fast;
            refineQueue.addLast(cue);
            refineHistory.add(cue);
            while (refineHistory.size() > 30) refineHistory.remove(0);
            // v1.6.21 精修批次提前：滿 6 句或 3 秒送出（原 10 句/6 秒，
            // 精修替換等太久）；快速軌照常先顯示，精修不擋快速軌，
            // Index 併發仍 1 自我節流。
            if (refineQueue.size() >= 6) { flushRefineQueue(); return; }
            if (!refineTimerScheduled) {
                refineTimerScheduled = true;
                ui.postDelayed(() -> {
                    synchronized (refineQueue) { refineTimerScheduled = false; }
                    flushRefineQueue();
                }, 3000);
            }
        }
    }

    private void flushRefineQueue() {
        java.util.List<RefineCue> batch = new ArrayList<>();
        synchronized (refineQueue) {
            while (!refineQueue.isEmpty() && batch.size() < 10)
                batch.add(refineQueue.pollFirst());
        }
        if (batch.isEmpty() || !refineEnabled()) {
            for (RefineCue c : batch) c.state = "未精修（範本未啟用/降載中）";
            return;
        }
        net.execute(() -> {
            try {
                java.util.List<String> lines = new ArrayList<>();
                for (RefineCue c : batch) lines.add(c.original);
                // 前後文：取歷史中本批之前兩句原文供理解
                String context = "";
                synchronized (refineQueue) {
                    int idx = refineHistory.indexOf(batch.get(0));
                    StringBuilder cb = new StringBuilder();
                    for (int i = Math.max(0, idx - 2); i < idx; i++)
                        cb.append(refineHistory.get(i).original).append(' ');
                    context = cb.toString().trim();
                }
                java.util.List<String> outs =
                        templateBatchTranslate(lines, "subtitle", context);
                if (outs == null) throw new Exception("精修批次對齊失敗");
                for (int i = 0; i < batch.size(); i++) {
                    RefineCue cue = batch.get(i);
                    String out = outs.get(i) == null ? "" : outs.get(i).trim();
                    if ("zh-TW".equals(targetLang()))
                        out = TraditionalChinese.convert(out);
                    if (out.isEmpty()) { cue.state = "精修無結果，保留快速譯文"; continue; }
                    cue.refined = out;
                    cue.state = "已精修（" + currentTranslateEngineName() + "）";
                    if (cue.id == currentCueId) {
                        final String shown = SubtitlePipeline
                                .SubtitlePunctuation.display(
                                        capSubtitleForFont(out));
                        final String og = capSubtitleForFont(cue.original);
                        ui.post(() -> {
                            if (cue.id != currentCueId) return;
                            subtitle.setText(bilingualBox.isChecked()
                                    && !og.equals(shown) ? shown + "\n" + og : shown);
                        });
                    }
                }
                setRefineStatus("精修完成 " + batch.size()
                        + " 句（快速譯文保留在精修紀錄）");
            } catch (Exception e) {
                // 限流/逾時/412 降載：停 120 秒，快速軌不受影響
                refineDisabledUntil = System.currentTimeMillis() + 120000;
                for (RefineCue c : batch) c.state = "精修失敗，保留快速譯文";
                setRefineStatus("精修暫停 120 秒（" + e.getMessage()
                        + "），字幕維持快速軌，不中斷。");
            }
        });
    }

    private void setRefineStatus(String msg) {
        ui.post(() -> {
            if (refineStatusView != null)
                refineStatusView.setText("翻譯引擎："
                        + currentTranslateEngineName() + "｜" + msg);
        });
    }

    private void showRefineHistory() {
        StringBuilder sb = new StringBuilder();
        synchronized (refineQueue) {
            if (refineHistory.isEmpty())
                sb.append("尚無精修紀錄。啟用翻譯範本並開啟雙軌精修後，"
                        + "字幕快速譯文會在背景批次精修。");
            for (RefineCue c : refineHistory) {
                sb.append("原文：").append(c.original)
                        .append("\n快速：").append(c.fast)
                        .append("\n精修：").append(c.refined == null ? "—" : c.refined)
                        .append("\n狀態：").append(c.state).append("\n\n");
            }
        }
        new AlertDialog.Builder(this)
                .setTitle("精修紀錄（原文/快速譯文/精修譯文）")
                .setMessage(sb.toString())
                .setPositiveButton("關閉", null).show();
    }

    /** 聊天/彈幕精修：快速軌 ML Kit 先顯示，Index 批次精修俚語後替換。 */
    private void enqueueChatRefine(ChatRow row) {
        if (!refineEnabled() || row.fromCloud || row.refined) return;
        if (row.translated == null || row.msg.text.trim().isEmpty()) return;
        synchronized (chatRefineQueue) {
            chatRefineQueue.addLast(row);
            if (chatRefineQueue.size() >= 8) { flushChatRefine(); return; }
            ui.postDelayed(this::flushChatRefine, 6000);
        }
    }
    private void flushChatRefine() {
        java.util.List<ChatRow> batch = new ArrayList<>();
        synchronized (chatRefineQueue) {
            while (!chatRefineQueue.isEmpty() && batch.size() < 8)
                batch.add(chatRefineQueue.pollFirst());
        }
        if (batch.isEmpty() || !refineEnabled()) return;
        net.execute(() -> {
            try {
                java.util.List<String> lines = new ArrayList<>();
                for (ChatRow r : batch) lines.add(r.msg.text);
                java.util.List<String> outs = templateBatchTranslate(lines, "chat", "");
                if (outs == null) throw new Exception("彈幕精修對齊失敗");
                for (int i = 0; i < batch.size(); i++) {
                    ChatRow row = batch.get(i);
                    String out = outs.get(i) == null ? "" : outs.get(i).trim();
                    if ("zh-TW".equals(targetLang()))
                        out = TraditionalChinese.convert(out);
                    if (out.isEmpty() || out.equals(row.translated)) continue;
                    row.fastTranslated = row.translated;
                    row.translated = out;
                    row.refined = true;
                    row.note = "範本精修（快速譯文：" + row.fastTranslated + "）";
                    ui.post(() -> { renderChatRow(row); renderOverlayChat(); });
                }
            } catch (Exception e) {
                refineDisabledUntil = System.currentTimeMillis() + 120000;
                setRefineStatus("彈幕精修暫停 120 秒（" + e.getMessage()
                        + "），聊天維持快速譯文。");
            }
        });
    }

    private void updateMainButton() {
        ui.post(() -> {
            if (internalActive) micBtn.setText("⏹ 停止內部音訊翻譯");
            else if (modelDownloading) micBtn.setText("模型下載中…（點此取消）");
            else if (deviceActive) micBtn.setText("⏹ 停止裝置端辨識");
            else if (streamActive) micBtn.setText("⏹ 停止串流翻譯");
            else if (recording) micBtn.setText("⏹ 停止麥克風翻譯");
            else if (mode() == MODE_INTERNAL) micBtn.setText("▶ 開始翻譯（推薦）");
            else if (mode() == MODE_DEVICE) micBtn.setText("🎙 裝置端辨識翻譯");
            else if (mode() == MODE_STREAM) micBtn.setText("▶ 本地版串流翻譯");
            else micBtn.setText("🎙 麥克風翻譯");
            updateReadyInfo();
        });
    }

    private void loadSettingsIntoUi() {
        loadingSettings = true;
        modeSpinner.setSelection(modeGroup());
        micSubSpinner.setSelection(micSub());
        int sens = prefs.getInt("micSensIdx", 1);
        micSensSpinner.setSelection(sens >= 0 && sens < MIC_SENS_NAMES.length ? sens : 1);
        int srcIdx = prefs.getInt("sourceLangIdx", 0);
        if (srcIdx < 0 || srcIdx >= SRC_NAMES.length) srcIdx = 0;
        sourceSpinner.setSelection(srcIdx);
        String lang = prefs.getString("targetLang", "zh-TW");
        for (int i = 0; i < LANG_CODES.length; i++)
            if (LANG_CODES[i].equals(lang)) langSpinner.setSelection(i);
        backendSpinner.setSelection(prefs.getInt("backend", 0));
        engineSpinner.setSelection(engineIdx());
        perfSpinner.setSelection(perfIdx());
        updateOnnxInfo();
        fLocalUrl.setText(prefs.getString("localUrl", ""));
        fLocalToken.setText(prefs.getString("localToken", ""));
        fSttEndpoint.setText(prefs.getString("sttEndpoint", "https://api.openai.com/v1"));
        fSttModel.setText(prefs.getString("sttModel", ""));
        fSttKey.setText(prefs.getString("sttKey", ""));
        fTrEndpoint.setText(prefs.getString("trEndpoint", "https://api.openai.com/v1"));
        fTrModel.setText(prefs.getString("trModel", "gpt-4o-mini"));
        fTrKey.setText(prefs.getString("trKey", ""));
        if (fOcrEndpoint != null) fOcrEndpoint.setText(prefs.getString("ocrEndpoint", ""));
        if (fOcrModel != null) fOcrModel.setText(prefs.getString("ocrModel", ""));
        if (fOcrKey != null) fOcrKey.setText(prefs.getString("ocrKey", ""));
        if (fGlossary != null) fGlossary.setText(prefs.getString("glossary", ""));
        if (refineBox != null) refineBox.setChecked(
                prefs.getBoolean("indexRefineEnabled", true));
        if (ocrEngineSpinner != null) ocrEngineSpinner.setSelection(ocrEngineIdx());
        updateOcrEngineUi();
        if (providerSpinner != null)
            providerSpinner.setSelection(prefIdx("providerIdx", 0, PROVIDER_NAMES.length));
        if (fallbackSpinner != null) fallbackSpinner.setSelection(fallbackIdx());
        if (timeoutSpinner != null)
            timeoutSpinner.setSelection(prefIdx("cloudTimeoutIdx", 1, TIMEOUT_NAMES.length));
        if (retrySpinner != null)
            retrySpinner.setSelection(prefIdx("cloudRetryIdx", 1, RETRY_NAMES.length));
        if (tempSpinner != null)
            tempSpinner.setSelection(prefIdx("cloudTempIdx", 1, TEMP_NAMES.length));
        refreshCloudBoxes();
        if (convLangA != null) convLangA.setSelection(prefs.getInt("convLangA", 0));
        if (convLangB != null) convLangB.setSelection(prefs.getInt("convLangB", 3));
        subtitleBgIdx = prefs.getInt("subtitleBgIdx", 1);
        if (subtitleBgIdx < 0 || subtitleBgIdx > 3) subtitleBgIdx = 1;
        subtitleTop = prefs.getBoolean("subtitleTop", false);
        subtitleVisible = prefs.getBoolean("subtitleVisible", true);
        // v1.6.16：還原偏好只套用樣式、不跳 Toast（舊版開啟 App 就彈
        // 「字幕背景：淡，位置：下方」）；Toast 只在使用者按按鈕時顯示。
        if (subtitle != null) { applySubtitleStyle(false); applySubtitleVisibility(); }
        String recent = prefs.getString("recentUrl", "");
        if (!recent.isEmpty() && urlInput.getText().toString().trim().isEmpty()) urlInput.setText(recent);
        updateModeSections();
        loadingSettings = false;
        refreshChatUiFromPrefs();
        refreshOauthUi();
        // v1.6.11：開啟 App 若有最近連結，聊天直接自動連線（舊版只填欄位不連）
        String recentChat = prefs.getString("recentUrl", "");
        if (!recentChat.isEmpty()) chatOnUrl(recentChat);
        selectFeature(prefs.getInt("featureIdx", 0));
        updateReadyInfo();
        updateSettingsDiag();
    }

    private void saveSettings() {
        prefs.edit()
            .putInt("modeGroup", modeSpinner.getSelectedItemPosition())
            .putInt("micSub", micSubSpinner.getSelectedItemPosition())
            .putInt("micSensIdx", micSensSpinner.getSelectedItemPosition())
            .putInt("sourceLangIdx", sourceSpinner.getSelectedItemPosition())
            .putString("targetLang", targetLang())
            .putInt("backend", backendSpinner.getSelectedItemPosition())
            .putInt("engineIdx", engineSpinner.getSelectedItemPosition())
            .putInt("perfIdx", perfSpinner.getSelectedItemPosition())
            .putBoolean("bilingual", bilingualBox.isChecked())
            .putString("localUrl", fLocalUrl.getText().toString().trim())
            .putString("localToken", fLocalToken.getText().toString().trim())
            .putString("sttEndpoint", fSttEndpoint.getText().toString().trim())
            .putString("sttModel", fSttModel.getText().toString().trim())
            .putString("sttKey", fSttKey.getText().toString().trim())
            .putString("trEndpoint", fTrEndpoint.getText().toString().trim())
            .putString("trModel", fTrModel.getText().toString().trim())
            .putString("trKey", fTrKey.getText().toString().trim())
            .putString("ocrEndpoint", fOcrEndpoint == null ? ""
                    : fOcrEndpoint.getText().toString().trim())
            .putString("ocrModel", fOcrModel == null ? ""
                    : fOcrModel.getText().toString().trim())
            .putString("ocrKey", fOcrKey == null ? ""
                    : fOcrKey.getText().toString().trim())
            .putString("glossary", fGlossary == null ? prefs.getString("glossary", "")
                    : fGlossary.getText().toString().trim())
            .putInt("providerIdx", providerSpinner == null ? 0
                    : providerSpinner.getSelectedItemPosition())
            .putInt("fallbackIdx", fallbackSpinner == null ? 0
                    : fallbackSpinner.getSelectedItemPosition())
            .putInt("cloudTimeoutIdx", timeoutSpinner == null ? 1
                    : timeoutSpinner.getSelectedItemPosition())
            .putInt("cloudRetryIdx", retrySpinner == null ? 1
                    : retrySpinner.getSelectedItemPosition())
            .putInt("cloudTempIdx", tempSpinner == null ? 1
                    : tempSpinner.getSelectedItemPosition())
            .putInt("ocrEngineIdx", ocrEngineSpinner == null ? ocrEngineIdx()
                    : ocrEngineSpinner.getSelectedItemPosition())
            // v1.6.22：翻譯端點改離 Index 就清啟用旗標，避免之後手填
            // Index 端點在未經同意下默默重新啟用送文字到 Bilibili
            .putBoolean("indexTemplateEnabled",
                    prefs.getBoolean("indexTemplateEnabled", false)
                            && BilibiliCore.isIndexEndpoint(
                                    fTrEndpoint.getText().toString().trim()))
            // v1.6.27：端點/模型改離範本就清旗標，不默默重新啟用
            .putString("translateTemplateId",
                    TranslateTemplatesCore.templateMatches(
                            prefs.getString("translateTemplateId", ""),
                            fTrEndpoint.getText().toString().trim(),
                            fTrModel.getText().toString().trim())
                            ? prefs.getString("translateTemplateId", "")
                            : "")
            .apply();
        updateSettingsDiag();
    }

    private boolean backendReady() {
        int b = prefs.getInt("backend", 0);
        if (b == 1) return !prefs.getString("localUrl", "").isEmpty();
        if (b == 2) return !prefs.getString("sttEndpoint", "").isEmpty()
                && !prefs.getString("trEndpoint", "").isEmpty();
        return false;
    }
    private String backendName() {
        int b = prefs.getInt("backend", 0);
        return b == 1 ? "Windows 本地版" : b == 2 ? "OpenAI 相容端點" : "未設定";
    }



    // ---------- v1.6.24 播放設定面板＋全螢幕中央控制列 ----------
    // 面板在播放器下方控制列展開，不疊在播放器上，不擋齒輪/CC。
    // 依路徑能力實作：YouTube 嵌入走 IFrame API postMessage
    // （setPlaybackRate/mute/captions 模組）；HLS 走 MediaPlayer
    // 播放參數；Twitch/Bilibili 官方頁與一般網頁嘗試頁面 <video>
    // 並讀回實際值；Bilibili 嵌入 iframe 跨來源不可控，明示改用
    // 播放器自身控制（已不再被我方按鈕壓住）或官方 App。
    // 畫質：嵌入播放器多為自動畫質、依即時網速降檔（播到一半變差
    // 多半是自動降檔）；程式指定畫質 API 已棄用、不生效，無法強制
    // 鎖定；目前畫質只顯示讀得到的，讀不到明示不假造。
    private void buildPlayerSettingsPanel(LinearLayout root) {
        playerCcOn = prefs.getBoolean("playerCcOn", true);
        playerSettingsPanel = new LinearLayout(this);
        playerSettingsPanel.setOrientation(LinearLayout.VERTICAL);
        playerSettingsPanel.setBackground(rounded(C_CARD, 14, C_STROKE, 1));
        playerSettingsPanel.setPadding(dp(12), dp(10), dp(12), dp(10));
        LinearLayout.LayoutParams ppLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        ppLp.topMargin = dp(6);
        playerSettingsPanel.setLayoutParams(ppLp);
        playerSettingsPanel.setVisibility(View.GONE);
        TextView title = new TextView(this);
        title.setText("⚙ 播放設定");
        title.setTextSize(15); title.setTextColor(C_TEXT);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        playerSettingsPanel.addView(title);
        playerSettingsStatus = infoText();
        playerSettingsStatus.setTextSize(13);
        playerSettingsPanel.addView(playerSettingsStatus);
        // 播放速度
        playerSpeedRow = new LinearLayout(this);
        playerSpeedRow.setGravity(Gravity.CENTER_VERTICAL);
        TextView speedLabel = infoText(); speedLabel.setText("速度");
        playerSpeedRow.addView(speedLabel);
        for (float r : new float[]{0.75f, 1f, 1.25f, 1.5f, 2f}) {
            Button b = btn(r == 1f ? "1x" : (r + "x"));
            b.setMinWidth(0); b.setMinHeight(dp(48));
            LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            blp.setMarginStart(dp(6)); blp.topMargin = dp(4);
            b.setLayoutParams(blp);
            final float rate = r;
            b.setOnClickListener(v -> applyPlaybackRate(rate));
            playerSpeedRow.addView(b);
        }
        playerSettingsPanel.addView(playerSpeedRow);
        // 系統媒體音量（所有路徑都真的有效；播放器自身音量是另一層）
        LinearLayout volRow = new LinearLayout(this);
        volRow.setGravity(Gravity.CENTER_VERTICAL);
        playerVolumeLabel = infoText();
        playerVolumeLabel.setLayoutParams(new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        Button volMinus = btn("音量－"), volPlus = btn("音量＋");
        playerMuteBtn = btn("靜音");
        volMinus.setOnClickListener(v -> adjustPlayerVolume(-1));
        volPlus.setOnClickListener(v -> adjustPlayerVolume(1));
        playerMuteBtn.setOnClickListener(v -> togglePlayerMute());
        volRow.addView(playerVolumeLabel);
        for (Button b : new Button[]{volMinus, volPlus, playerMuteBtn}) {
            b.setMinWidth(0); b.setMinHeight(dp(48));
            LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT);
            blp.setMarginStart(dp(6)); blp.topMargin = dp(4);
            b.setLayoutParams(blp);
            volRow.addView(b);
        }
        playerSettingsPanel.addView(volRow);
        // 我方翻譯字幕＋官方 CC
        LinearLayout ccRow = new LinearLayout(this);
        ccRow.setGravity(Gravity.CENTER_VERTICAL);
        subtitleToggleBtn3 = btn("我方翻譯字幕：開");
        subtitleToggleBtn3.setOnClickListener(v -> toggleSubtitleVisible());
        playerCcBtn = btn("官方字幕 CC");
        playerCcBtn.setOnClickListener(v -> togglePlayerCc());
        for (Button b : new Button[]{subtitleToggleBtn3, playerCcBtn}) {
            b.setMinWidth(0); b.setMinHeight(dp(48));
            LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            blp.setMarginEnd(dp(8)); blp.topMargin = dp(4);
            b.setLayoutParams(blp);
            ccRow.addView(b);
        }
        playerSettingsPanel.addView(ccRow);
        // 畫質說明＋目前畫質（讀得到才顯示）＋官方入口
        playerQualityLabel = infoText();
        playerQualityLabel.setTextSize(13);
        playerSettingsPanel.addView(playerQualityLabel);
        LinearLayout qRow = new LinearLayout(this);
        qRow.setGravity(Gravity.CENTER_VERTICAL);
        playerQualityOpenBtn = btn("官方 App 調畫質");
        playerQualityOpenBtn.setOnClickListener(v -> openOfficialForQuality());
        Button fsBtn2 = btn("⛶ 全螢幕");
        fsBtn2.setOnClickListener(v -> toggleFullscreen());
        for (Button b : new Button[]{playerQualityOpenBtn, fsBtn2}) {
            b.setMinWidth(0); b.setMinHeight(dp(48));
            LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            blp.setMarginEnd(dp(8)); blp.topMargin = dp(4);
            b.setLayoutParams(blp);
            qRow.addView(b);
        }
        playerSettingsPanel.addView(qRow);
        TextView hint = infoText(); hint.setTextSize(12);
        hint.setText("全螢幕翻面在上方中央列。");
        playerSettingsPanel.addView(hint);
        root.addView(playerSettingsPanel);
        videoOnlyViews.add(playerSettingsPanel);
        applySubtitleVisibility();
    }

    private void togglePlayerSettingsPanel() {
        if (playerSettingsPanel == null) return;
        boolean show = playerSettingsPanel.getVisibility() != View.VISIBLE;
        playerSettingsPanel.setVisibility(show ? View.VISIBLE : View.GONE);
        if (show) refreshPlayerSettingsPanel();
    }

    private int playerSourceKind() {
        if (video != null && video.getVisibility() == View.VISIBLE)
            return PlayerUiCore.SRC_HLS;
        if (playingYtId != null) return PlayerUiCore.SRC_YOUTUBE;
        if (biliRef != null) return "official".equals(biliMode)
                ? PlayerUiCore.SRC_BILI_OFFICIAL
                : PlayerUiCore.SRC_BILI_EMBED;
        String u = currentUrl == null ? "" : currentUrl;
        if (u.contains("twitch.tv")) return PlayerUiCore.SRC_TWITCH;
        if (!u.isEmpty()) return PlayerUiCore.SRC_WEB;
        return PlayerUiCore.SRC_NONE;
    }

    private void refreshPlayerSettingsPanel() {
        if (playerSettingsPanel == null) return;
        int src = playerSourceKind();
        playerSettingsStatus.setText(PlayerUiCore.sourceCapabilityText(src));
        if (playerSpeedRow != null)
            playerSpeedRow.setVisibility(
                    PlayerUiCore.canControlRate(src) ? View.VISIBLE : View.GONE);
        if (playerCcBtn != null) {
            boolean cc = PlayerUiCore.canControlCc(src);
            playerCcBtn.setEnabled(cc);
            playerCcBtn.setText(cc
                    ? "官方字幕 CC：" + (playerCcOn ? "開" : "關")
                    : "官方字幕 CC：請用播放器 CC");
        }
        playerQualityLabel.setText(PlayerUiCore.qualityHintText(src)
                + "\n目前畫質：查詢中…");
        refreshPlayerVolumeLabel();
        queryCurrentQuality(src);
    }

    private void queryCurrentQuality(int src) {
        if (src == PlayerUiCore.SRC_HLS) {
            String q = (hlsPlayer != null && hlsPlayer.getVideoWidth() > 0)
                    ? hlsPlayer.getVideoWidth() + "×"
                            + hlsPlayer.getVideoHeight() + "（HLS 目前解析度）"
                    : "讀不到（HLS 尚未準備好或播放器未回報）";
            setQualityLine(src, q);
            return;
        }
        if (src == PlayerUiCore.SRC_BILI_EMBED
                || src == PlayerUiCore.SRC_NONE || web == null) {
            setQualityLine(src, "讀不到");
            return;
        }
        String js = "(function(){var v=document.querySelector('video');"
                + "if(v&&v.videoWidth)return v.videoWidth+'x'+v.videoHeight;"
                + "var y=window.__ailiveYt;"
                + "if(y&&y.quality)return 'yt:'+y.quality;"
                + "return 'unknown';})()";
        try {
            web.evaluateJavascript(js, value -> {
                String v = value == null ? "" : value.replace("\"", "");
                setQualityLine(src, (v.isEmpty() || "unknown".equals(v)
                        || "null".equals(v))
                        ? "讀不到（播放器未回報，不假造）"
                        : v.startsWith("yt:")
                                ? v.substring(3) + "（YouTube 回報）"
                                : v.replace("x", "×") + "（目前解析度）");
            });
        } catch (Exception e) {
            setQualityLine(src, "讀不到（查詢失敗）");
        }
    }

    private void setQualityLine(int src, String current) {
        if (playerQualityLabel != null)
            playerQualityLabel.setText(PlayerUiCore.qualityHintText(src)
                    + "\n目前畫質：" + current);
    }

    private void applyPlaybackRate(float rate) {
        int src = playerSourceKind();
        if (src == PlayerUiCore.SRC_HLS) {
            if (hlsPlayer == null) {
                toast("HLS 尚未準備好，稍後再調速度"); return;
            }
            try {
                hlsPlayer.setPlaybackParams(
                        hlsPlayer.getPlaybackParams().setSpeed(rate));
                float actual = hlsPlayer.getPlaybackParams().getSpeed();
                toast("播放速度：" + actual + "x（HLS 原生播放器）");
            } catch (Exception e) {
                toast("此 HLS 串流不支援調速：" + e.getMessage());
            }
            return;
        }
        if (src == PlayerUiCore.SRC_YOUTUBE) {
            ytCommand("setPlaybackRate", "[" + rate + "]");
            toast("已送出速度 " + rate + "x（YouTube 嵌入 API；"
                    + "直播可能只支援 1x，以播放器實際為準）");
            return;
        }
        if (!PlayerUiCore.canControlRate(src) || web == null) {
            toast("此播放方式無法由愛翻譯調速，請用播放器齒輪設定");
            return;
        }
        String js = "(function(){var v=document.querySelector('video');"
                + "if(!v)return 'novideo';v.playbackRate=" + rate + ";"
                + "return ''+v.playbackRate;})()";
        try {
            web.evaluateJavascript(js, value -> {
                String v = value == null ? "" : value.replace("\"", "");
                toast("novideo".equals(v) || v.isEmpty() || "null".equals(v)
                        ? "找不到可控制的播放器（嵌入跨來源），請用播放器齒輪調速"
                        : "播放速度：" + v + "x（已讀回播放器實際值；"
                                + "直播播放器可能自行拉回 1x）");
            });
        } catch (Exception e) {
            toast("調速失敗，請用播放器齒輪設定");
        }
    }

    private void ytCommand(String func, String argsJson) {
        if (web == null) return;
        String js = "(function(){var f=document.getElementById('yt');"
                + "if(f&&f.contentWindow)f.contentWindow.postMessage("
                + "JSON.stringify({event:'command',func:'" + func
                + "',args:" + argsJson + "}),'*');return 'sent';})()";
        try { web.evaluateJavascript(js, null); } catch (Exception ignored) {}
    }

    private void togglePlayerCc() {
        int src = playerSourceKind();
        if (!PlayerUiCore.canControlCc(src)) {
            toast("此播放方式的官方字幕請按播放器上的 CC（已不被我方按鈕壓住）");
            return;
        }
        playerCcOn = !playerCcOn;
        prefs.edit().putBoolean("playerCcOn", playerCcOn).apply();
        if (playerCcOn) {
            ytCommand("loadModule", "[\"captions\"]");
            String tgt = "zh-TW";
            try { tgt = targetLang(); } catch (Exception ignored) {}
            ytCommand("setOption",
                    "[\"captions\",\"track\",{\"languageCode\":\""
                            + tgt + "\"}]");
        } else {
            ytCommand("unloadModule", "[\"captions\"]");
        }
        toast(playerCcOn
                ? "官方字幕 CC：開（視影片有無字幕軌；無軌道時不會顯示）"
                : "官方字幕 CC：關（我方翻譯字幕不受影響）");
        refreshPlayerSettingsPanel();
    }

    private AudioManager playerAudioManager() {
        if (audioManager == null)
            audioManager = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
        return audioManager;
    }

    private void refreshPlayerVolumeLabel() {
        if (playerVolumeLabel == null) return;
        try {
            AudioManager am = playerAudioManager();
            int cur = am.getStreamVolume(AudioManager.STREAM_MUSIC);
            int max = Math.max(1, am.getStreamMaxVolume(AudioManager.STREAM_MUSIC));
            boolean muted = am.isStreamMute(AudioManager.STREAM_MUSIC);
            playerVolumeLabel.setText("系統媒體音量：" + (cur * 100 / max)
                    + "%" + (muted ? "（靜音中）" : ""));
            if (playerMuteBtn != null)
                playerMuteBtn.setText(muted ? "取消靜音" : "靜音");
        } catch (Exception e) {
            playerVolumeLabel.setText("系統媒體音量：讀不到");
        }
    }

    private void adjustPlayerVolume(int deltaSteps) {
        try {
            AudioManager am = playerAudioManager();
            int max = am.getStreamMaxVolume(AudioManager.STREAM_MUSIC);
            int cur = am.getStreamVolume(AudioManager.STREAM_MUSIC);
            int next = Math.max(0, Math.min(max, cur + deltaSteps));
            am.setStreamVolume(AudioManager.STREAM_MUSIC, next, 0);
        } catch (Exception e) {
            toast("音量調整失敗：" + e.getMessage());
        }
        refreshPlayerVolumeLabel();
    }

    private void togglePlayerMute() {
        try {
            AudioManager am = playerAudioManager();
            boolean muted = am.isStreamMute(AudioManager.STREAM_MUSIC);
            am.adjustStreamVolume(AudioManager.STREAM_MUSIC,
                    muted ? AudioManager.ADJUST_UNMUTE
                            : AudioManager.ADJUST_MUTE, 0);
            toast(muted ? "已取消靜音（系統媒體音量）"
                    : "已靜音（系統媒體音量；翻譯字幕不受影響）");
        } catch (Exception e) {
            toast("靜音切換失敗：" + e.getMessage());
        }
        refreshPlayerVolumeLabel();
    }

    private void openOfficialForQuality() {
        String u = biliRef != null ? biliRef.canonicalUrl()
                : (currentUrl == null || currentUrl.isEmpty()
                        ? urlInput.getText().toString().trim() : currentUrl);
        if (u == null || u.isEmpty()) { toast("先貼上連結"); return; }
        if (!u.startsWith("http")) u = "https://" + u;
        openUrl(u);
        toast("已開啟官方頁面（無翻譯字幕疊加）");
    }

    /** 全螢幕中央控制列：字幕開關＋翻面＋退出，頂部置中，
     *  不壓播放器左上標題、右上 CC/齒輪與底部控制區。 */
    private void attachFullscreenControlBar() {
        if (fullscreenContainer == null) return;
        if (fullscreenControlBar == null) {
            fullscreenControlBar = new LinearLayout(this);
            fullscreenControlBar.setGravity(Gravity.CENTER_VERTICAL);
            fullscreenControlBar.setBackground(
                    rounded(Color.argb(150, 5, 10, 24), 12, 0, 0));
            fullscreenControlBar.setPadding(dp(4), dp(2), dp(4), dp(2));
            fullscreenControlBar.setElevation(dp(24));
        }
        ensureFlipBtn();
        for (Button b : new Button[]{subtitleToggleBtn, flipBtn,
                fullscreenBtn}) {
            if (b == null) continue;
            if (b.getParent() != null)
                ((ViewGroup) b.getParent()).removeView(b);
            LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT);
            blp.setMarginEnd(dp(4));
            b.setLayoutParams(blp);
            fullscreenControlBar.addView(b);
        }
        if (fullscreenControlBar.getParent() != null)
            ((ViewGroup) fullscreenControlBar.getParent())
                    .removeView(fullscreenControlBar);
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.gravity = Gravity.TOP | Gravity.CENTER_HORIZONTAL;
        lp.setMargins(dp(8), dp(8), dp(8), 0);
        fullscreenContainer.addView(fullscreenControlBar, lp);
        fullscreenControlBar.bringToFront();
    }

    /** 退出全螢幕：字幕/全螢幕按鈕回播放器下方控制列（原順序）。 */
    private void detachFullscreenControlBar() {
        if (fullscreenControlBar != null
                && fullscreenControlBar.getParent() != null)
            ((ViewGroup) fullscreenControlBar.getParent())
                    .removeView(fullscreenControlBar);
        if (playerControlRow == null) return;
        for (Button b : new Button[]{subtitleToggleBtn, fullscreenBtn}) {
            if (b == null) continue;
            if (b.getParent() != null)
                ((ViewGroup) b.getParent()).removeView(b);
        }
        // playerControlRow 現有 [播放設定]，重排為 [字幕][播放設定][全螢幕]
        if (playerSettingsBtn != null
                && playerSettingsBtn.getParent() != null)
            ((ViewGroup) playerSettingsBtn.getParent())
                    .removeView(playerSettingsBtn);
        for (Button b : new Button[]{subtitleToggleBtn, playerSettingsBtn,
                fullscreenBtn}) {
            if (b == null) continue;
            LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            blp.setMarginEnd(dp(8));
            b.setLayoutParams(blp);
            playerControlRow.addView(b);
        }
    }

    private void ensureFlipBtn() {
        if (flipBtn == null) {
            flipBtn = new Button(this);
            flipBtn.setText("⇋ 翻面");
            flipBtn.setTextSize(13); flipBtn.setAllCaps(false);
            flipBtn.setTextColor(Color.WHITE);
            flipBtn.setBackground(rounded(Color.argb(200, 20, 32, 56), 10, C_STROKE, 1));
            flipBtn.setMinWidth(0); flipBtn.setMinHeight(dp(48));
            flipBtn.setContentDescription("翻面（切換橫向方向）");
            flipBtn.setPadding(dp(8), dp(6), dp(8), dp(6));
            flipBtn.setStateListAnimator(null);
            flipBtn.setOnClickListener(v -> toggleFullscreenFlip());
        }
    }

    // ---------- v1.5.8 全螢幕 ----------
    // 兩條進入路徑，擇可靠者：自製按鈕搬移整個 stage（web/video/subtitle
    // 一起放大，字幕保證可見、內部音訊擷取不受影響）；播放器內建全螢幕
    // 按鈕走 onShowCustomView，接手 custom view 後把 subtitle 與退出按鈕
    // 移到其上方，避免字幕被全螢幕畫面蓋掉。
    // ---------- v1.6.13 全螢幕聊天疊加 ----------
    private void setOverlayFontSize(float f) {
        float size = Math.max(11f, Math.min(18f, f));
        prefs.edit().putFloat("chatOverlayFontSize", size).apply();
        renderOverlayChat();
        toast("全螢幕聊天疊加字體：" + (int) size);
    }

    private boolean overlayEnabled() {
        return prefs.getBoolean("chatOverlayEnabled", true)
                && chatKind != LiveChat.KIND_NONE
                && chatKind != LiveChat.KIND_UNKNOWN;
    }

    // 疊加層內容：最近 8 則，作者＋譯文（只看譯文沿用；無譯文顯示原文）。
    // 純 TextView 不可點、不攔截觸控，不擋播放器控制。
    private void renderOverlayChat() {
        if (overlayChatView == null) return;
        ui.post(() -> {
            if (overlayChatView == null) return;
            java.util.List<ChatRow> rows;
            synchronized (chatRecentRows) { rows = new ArrayList<>(chatRecentRows); }
            if (!overlayEnabled() || rows.isEmpty()) {
                overlayChatView.setVisibility(View.GONE);
                return;
            }
            int[] alphas = {90, 150, 210};
            overlayChatView.setBackground(rounded(
                    Color.argb(alphas[prefIdx("chatOverlayAlphaIdx", 1, 3)], 5, 10, 24),
                    12, 0, 0));
            overlayChatView.setTextSize(prefs.getFloat("chatOverlayFontSize", 13f));
            boolean onlyTr = chatOnlyTrBox != null && chatOnlyTrBox.isChecked();
            SpannableStringBuilder sb = new SpannableStringBuilder();
            int from = Math.max(0, rows.size() - 8);
            for (int i = from; i < rows.size(); i++) {
                ChatRow row = rows.get(i);
                if (sb.length() > 0) sb.append("\n");
                int headStart = sb.length();
                if (!row.msg.badge.isEmpty())
                    sb.append("⭐[").append(row.msg.badge).append("] ");
                sb.append(row.msg.author.isEmpty() ? "（匿名）" : row.msg.author)
                        .append("：");
                sb.setSpan(new StyleSpan(Typeface.BOLD), headStart, sb.length(),
                        Spannable.SPAN_EXCLUSIVE_EXCLUSIVE);
                sb.setSpan(new ForegroundColorSpan(
                        row.msg.priority ? 0xFFFBBF24 : 0xFF7DD3FC),
                        headStart, sb.length(), Spannable.SPAN_EXCLUSIVE_EXCLUSIVE);
                if (row.translated != null) {
                    int trStart = sb.length();
                    sb.append(row.translated);
                    sb.setSpan(new ForegroundColorSpan(0xFFA7F3D0),
                            trStart, sb.length(), Spannable.SPAN_EXCLUSIVE_EXCLUSIVE);
                    if (!onlyTr) {
                        int origStart = sb.length();
                        sb.append("（").append(row.msg.text).append("）");
                        sb.setSpan(new RelativeSizeSpan(0.85f), origStart, sb.length(),
                                Spannable.SPAN_EXCLUSIVE_EXCLUSIVE);
                        sb.setSpan(new ForegroundColorSpan(C_MUTED),
                                origStart, sb.length(),
                                Spannable.SPAN_EXCLUSIVE_EXCLUSIVE);
                    }
                } else {
                    sb.append(row.msg.text);
                }
            }
            overlayChatView.setText(sb);
            overlayChatView.setVisibility(View.VISIBLE);
        });
    }

    // 進入全螢幕時掛上疊加層（右側，避開退出按鈕），字幕縮到左側不重疊。
    private void attachOverlayChat() {
        if (fullscreenContainer == null || !overlayEnabled()) return;
        if (overlayChatView == null) {
            overlayChatView = new TextView(this);
            overlayChatView.setTextColor(Color.WHITE);
            overlayChatView.setLineSpacing(0, 1.25f);
            overlayChatView.setPadding(dp(10), dp(8), dp(10), dp(8));
            overlayChatView.setMaxLines(10);
            overlayChatView.setGravity(Gravity.BOTTOM | Gravity.START);
            overlayChatView.setEllipsize(android.text.TextUtils.TruncateAt.START);
            overlayChatView.setClickable(false);
            overlayChatView.setFocusable(false);
            overlayChatView.setOnTouchListener((v, e) -> false);
        }
        if (overlayChatView.getParent() != null)
            ((ViewGroup) overlayChatView.getParent()).removeView(overlayChatView);
        int screenW = getResources().getDisplayMetrics().widthPixels;
        int screenH = getResources().getDisplayMetrics().heightPixels;
        int landscapeW = Math.max(screenW, screenH);
        int landscapeH = Math.min(screenW, screenH);
        // v1.6.24 疊加高度封頂（畫面 60%），底部留給播放器控制與字幕，
        // 右上齒輪/CC 區（頂部 60dp）也不被蓋；文字靠底、舊訊息裁上。
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(
                PlayerUiCore.overlayChatWidthPx(landscapeW),
                PlayerUiCore.overlayChatHeightPx(landscapeH));
        lp.gravity = Gravity.TOP | Gravity.END;
        lp.setMargins(0, dp(60), dp(10), 0);
        fullscreenContainer.addView(overlayChatView, lp);
        // 字幕改左側寬度，與右側聊天疊加不重疊
        if (subtitle != null && subtitle.getLayoutParams()
                instanceof FrameLayout.LayoutParams) {
            FrameLayout.LayoutParams sp =
                    (FrameLayout.LayoutParams) subtitle.getLayoutParams();
            sp.width = PlayerUiCore.fullscreenSubtitleWidthPx(landscapeW, true);
            sp.gravity = (subtitleTop ? Gravity.TOP : Gravity.BOTTOM) | Gravity.START;
            sp.setMargins(dp(10), subtitleTop ? dp(60) : 0, 0,
                    subtitleTop ? 0 : dp(10));
            subtitle.setLayoutParams(sp);
        }
        if (fullscreenControlBar != null
                && fullscreenControlBar.getParent() != null)
            fullscreenControlBar.bringToFront();
        renderOverlayChat();
    }

    private void detachOverlayChat() {
        if (overlayChatView != null && overlayChatView.getParent() != null)
            ((ViewGroup) overlayChatView.getParent()).removeView(overlayChatView);
        if (subtitle != null && subtitle.getLayoutParams()
                instanceof FrameLayout.LayoutParams) {
            FrameLayout.LayoutParams sp =
                    (FrameLayout.LayoutParams) subtitle.getLayoutParams();
            sp.width = ViewGroup.LayoutParams.MATCH_PARENT;
            subtitle.setLayoutParams(sp);
        }
    }

    /** 我方全螢幕按鈕（舞台右上＋Bilibili 控制列）：直接進全螢幕，
     *  不需找官方播放器選項。橫向＋沉浸＋字幕疊加保留；官方頁/
     *  Twitch 頁另注入網頁全屏排版讓播放器鋪滿（v1.6.21）。 */
    private void toggleFullscreen() {
        if (isFullscreen) exitFullscreen(true);
        else enterFullscreen(null, null);
    }
    private void injectWebFullscreen(boolean on) {
        if (web == null || web.getVisibility() != View.VISIBLE) return;
        try {
            web.evaluateJavascript(
                    PlayerScripts.webFullscreenScript(on), null);
        } catch (Exception ignored) {}
    }
    private void enterFullscreen(View cv, WebChromeClient.CustomViewCallback cb) {
        if (isFullscreen) { if (cb != null) cb.onCustomViewHidden(); return; }
        isFullscreen = true;
        customView = cv; customCallback = cb;
        prevOrientation = getRequestedOrientation();
        // v1.6.23 翻面：記住橫向方向（LANDSCAPE/REVERSE_LANDSCAPE），
        // 退出還原 prevOrientation；configChanges 已含 orientation，
        // 翻面不重建 Activity、不重載播放器。
        setRequestedOrientation(prefs.getBoolean("fullscreenReverse", false)
                ? ActivityInfo.SCREEN_ORIENTATION_REVERSE_LANDSCAPE
                : ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE);
        fullscreenContainer = new FrameLayout(this);
        fullscreenContainer.setBackgroundColor(Color.BLACK);
        ViewGroup decor = (ViewGroup) getWindow().getDecorView();
        decor.addView(fullscreenContainer, new FrameLayout.LayoutParams(-1, -1));
        if (cv != null) {
            if (cv.getParent() != null) ((ViewGroup) cv.getParent()).removeView(cv);
            fullscreenContainer.addView(cv, new FrameLayout.LayoutParams(-1, -1));
            // 字幕與退出按鈕移到 custom view 上方
            stage.removeView(subtitle);
            FrameLayout.LayoutParams sp = new FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            sp.gravity = Gravity.BOTTOM; sp.setMargins(dp(10), 0, dp(10), dp(10));
            fullscreenContainer.addView(subtitle, sp);
        } else {
            // HLS VideoView 搬移會重建 surface，先記位置/播放狀態，搬完恢復
            final int hlsPos = (video.getVisibility() == View.VISIBLE)
                    ? video.getCurrentPosition() : -1;
            final boolean hlsPlaying = hlsPos >= 0 && video.isPlaying();
            stageParent = (LinearLayout) stage.getParent();
            stageIndex = stageParent.indexOfChild(stage);
            stageLpSaved = stage.getLayoutParams();
            stageParent.removeView(stage);
            fullscreenContainer.addView(stage, new FrameLayout.LayoutParams(-1, -1));
            if (hlsPos >= 0) {
                video.postDelayed(() -> {
                    try {
                        if (hlsPos > 0) video.seekTo(hlsPos);
                        if (hlsPlaying) video.start();
                    } catch (Exception ignored) {}
                }, 300);
            }
        }
        // v1.6.24 字幕寬度收至中央 72%（有聊天疊加時改左側 56%），
        // 不壓播放器底部兩角控制；我方按鈕集中頂部中央列。
        if (subtitle != null && subtitle.getLayoutParams()
                instanceof FrameLayout.LayoutParams) {
            int lw = Math.max(getResources().getDisplayMetrics().widthPixels,
                    getResources().getDisplayMetrics().heightPixels);
            FrameLayout.LayoutParams sp2 =
                    (FrameLayout.LayoutParams) subtitle.getLayoutParams();
            sp2.width = PlayerUiCore.fullscreenSubtitleWidthPx(
                    lw, overlayEnabled());
            subtitle.setLayoutParams(sp2);
        }
        applySubtitleStyle(false);
        attachOverlayChat();
        attachFullscreenControlBar();
        fullscreenBtn.setText("✕ 退出全螢幕");
        applyImmersive(true);
        if (cv == null) {
            // 舞台全螢幕：官方頁播放器只占頁面一部分，注入網頁全屏
            // 排版鋪滿；嵌入 iframe 已鋪滿舞台，套用無害。延遲等
            // 橫向重排後再套，避免尺寸以直向計算。
            ui.postDelayed(() -> { if (isFullscreen) injectWebFullscreen(true); }, 120);
            ui.postDelayed(() -> { if (isFullscreen) injectWebFullscreen(true); }, 600);
        }
    }

    private void exitFullscreen(boolean notifyCallback) {
        if (!isFullscreen) return;
        isFullscreen = false;
        if (customView == null) injectWebFullscreen(false);
        detachOverlayChat();
        WebChromeClient.CustomViewCallback cb = customCallback;
        customCallback = null;
        if (customView != null) {
            // 字幕與按鈕搬回 stage
            fullscreenContainer.removeView(subtitle);
            FrameLayout.LayoutParams sp = new FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            sp.gravity = Gravity.BOTTOM; sp.setMargins(dp(10), 0, dp(10), dp(10));
            stage.addView(subtitle, sp);
            fullscreenContainer.removeView(customView);
            customView = null;
        } else if (stageParent != null) {
            final int hlsPos = (video.getVisibility() == View.VISIBLE)
                    ? video.getCurrentPosition() : -1;
            final boolean hlsPlaying = hlsPos >= 0 && video.isPlaying();
            fullscreenContainer.removeView(stage);
            stageParent.addView(stage, stageIndex, stageLpSaved);
            stageParent = null;
            if (hlsPos >= 0) {
                video.postDelayed(() -> {
                    try {
                        if (hlsPos > 0) video.seekTo(hlsPos);
                        if (hlsPlaying) video.start();
                    } catch (Exception ignored) {}
                }, 300);
            }
        }
        detachFullscreenControlBar();
        ViewGroup decor = (ViewGroup) getWindow().getDecorView();
        if (fullscreenContainer != null) decor.removeView(fullscreenContainer);
        fullscreenContainer = null;
        applySubtitleStyle(false); // 還原字幕上/下位置（舊版退出全螢幕一律回下方）
        fullscreenBtn.setText("⛶ 全螢幕");
        setRequestedOrientation(prevOrientation);
        applyImmersive(false);
        if (notifyCallback && cb != null) cb.onCustomViewHidden();
    }

    private void applyImmersive(boolean on) {
        View decor = getWindow().getDecorView();
        if (Build.VERSION.SDK_INT >= 28) {
            WindowManager.LayoutParams lp = getWindow().getAttributes();
            lp.layoutInDisplayCutoutMode = on
                    ? WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES
                    : WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_DEFAULT;
            getWindow().setAttributes(lp);
        }
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController c = getWindow().getInsetsController();
            if (c != null) {
                if (on) {
                    c.setSystemBarsBehavior(
                            WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                    c.hide(WindowInsets.Type.systemBars());
                } else {
                    c.show(WindowInsets.Type.systemBars());
                }
            }
        }
        // 舊版相容（API 26-29）與雙保險
        decor.setSystemUiVisibility(on
                ? View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                        | View.SYSTEM_UI_FLAG_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                : View.SYSTEM_UI_FLAG_LAYOUT_STABLE);
    }

    @Override public void onBackPressed() {
        if (isFullscreen) { exitFullscreen(true); return; }
        super.onBackPressed();
    }

    @Override public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (keyCode == KeyEvent.KEYCODE_BACK && isFullscreen) {
            exitFullscreen(true); return true;
        }
        return super.onKeyDown(keyCode, event);
    }

    // ---------- v1.6.13 免金鑰搜尋（YouTube＋Twitch） ----------
    // 自寫最小 Innertube search 解析（SearchCore），不碰 GPL/NewPipeExtractor。
    // YouTube：搜尋結果頁 ytInitialData＋continuation 下一頁；只看直播預設開
    // （sp=EgJAAQ== 真連線驗證 20/20 直播）。Twitch：已設定 Client ID＋登入
    // 走官方 Helix；未設定嘗試免金鑰 GraphQL searchFor，被 integrity check
    // 擋下就明講並給平台搜尋/設定引導備援，不假裝結果。官方 API 金鑰選填
    // 備援（YouTube Data API key 填搜尋進階設定，遮罩保存）。
    private LinearLayout searchSection, searchBody, searchResultsList, searchHistoryRow;
    private EditText searchInput, fYtApiKey;
    private Spinner searchPlatformSpinner, searchSortSpinner;
    private CheckBox searchLiveOnlyBox;
    private TextView searchStatus;
    private Button searchNextBtn, searchCollapseBtn;
    private static final String[] SEARCH_PLATFORMS = {"YouTube", "Twitch", "Bilibili"};
    private static final String[] SEARCH_SORTS = {"排序：相關性", "排序：收看/觀看人數", "排序：最新（直播優先）"};
    private final ArrayList<SearchCore.Result> searchResults = new ArrayList<>();
    private String searchContinuation = null, searchKeyword = "";
    private String searchYtKey = "", searchYtVer = "";
    private boolean searchUsingDataApi = false;
    private volatile int searchGen = 0;
    // v1.6.19 Bilibili 搜尋：類型/關鍵字翻譯預覽/結果翻譯/快取
    private LinearLayout biliSearchRow, kwTrRow;
    private Spinner biliTypeSpinner, kwTrSpinner;
    private EditText kwPreviewInput;
    private Button searchTrBtn;
    private boolean searchTrOn = false;
    private final LinkedHashMap<String, Object[]> biliSearchCache =
            new LinkedHashMap<>();
    private final LinkedHashMap<String, String[]> searchTrCache =
            new LinkedHashMap<>();

    private void buildSearchUi(LinearLayout root) {
        searchSection = new LinearLayout(this);
        searchSection.setOrientation(LinearLayout.VERTICAL);
        searchSection.setBackground(rounded(C_CARD, 14, C_STROKE, 1));
        searchSection.setPadding(dp(12), dp(10), dp(12), dp(10));
        LinearLayout.LayoutParams secLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        secLp.topMargin = dp(12);
        searchSection.setLayoutParams(secLp);

        LinearLayout head = new LinearLayout(this);
        head.setGravity(Gravity.CENTER_VERTICAL);
        TextView title = new TextView(this);
        title.setText("🔍 搜尋直播");
        title.setTextSize(15); title.setTextColor(C_TEXT);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setLayoutParams(new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        searchCollapseBtn = btn(prefs.getBoolean("searchCollapsed", true) ? "展開" : "收合");
        searchCollapseBtn.setMinWidth(0); searchCollapseBtn.setMinHeight(dp(48));
        searchCollapseBtn.setPadding(dp(10), dp(6), dp(10), dp(6));
        searchCollapseBtn.setOnClickListener(v -> {
            boolean collapsed = searchBody.getVisibility() == View.VISIBLE;
            prefs.edit().putBoolean("searchCollapsed", collapsed).apply();
            searchBody.setVisibility(collapsed ? View.GONE : View.VISIBLE);
            searchCollapseBtn.setText(collapsed ? "展開" : "收合");
        });
        head.addView(title); head.addView(searchCollapseBtn);
        searchSection.addView(head);

        searchBody = new LinearLayout(this);
        searchBody.setOrientation(LinearLayout.VERTICAL);
        searchBody.setVisibility(prefs.getBoolean("searchCollapsed", true)
                ? View.GONE : View.VISIBLE);
        searchSection.addView(searchBody);

        LinearLayout kwRow = new LinearLayout(this);
        kwRow.setGravity(Gravity.CENTER_VERTICAL);
        searchInput = field("輸入關鍵字，例：新聞直播、歌回、VALORANT", false);
        searchInput.setOnFocusChangeListener((v, has) -> {
            if (has && mainScroll != null && searchSection != null)
                mainScroll.postDelayed(() -> mainScroll.smoothScrollTo(
                        0, Math.max(0, searchSection.getTop() - dp(12))), 250);
        });
        searchInput.setImeOptions(android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH);
        searchInput.setOnEditorActionListener((v, actionId, event) -> {
            if (actionId == android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH) {
                doSearch(searchInput.getText().toString(), false);
                return true;
            }
            return false;
        });
        LinearLayout.LayoutParams kwLp = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        kwLp.setMarginEnd(dp(8)); kwLp.topMargin = dp(8);
        searchInput.setLayoutParams(kwLp);
        Button searchBtn = btn("搜尋");
        stylePrimary(searchBtn);
        searchBtn.setMinWidth(dp(76));
        LinearLayout.LayoutParams sbLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        sbLp.topMargin = dp(8); searchBtn.setLayoutParams(sbLp);
        searchBtn.setOnClickListener(v ->
                doSearch(searchInput.getText().toString(), false));
        kwRow.addView(searchInput); kwRow.addView(searchBtn);
        searchBody.addView(kwRow);

        LinearLayout ctrlRow = new LinearLayout(this);
        ctrlRow.setGravity(Gravity.CENTER_VERTICAL);
        searchPlatformSpinner = spinner(SEARCH_PLATFORMS);
        searchPlatformSpinner.setSelection(prefIdx("searchPlatformIdx", 0, 3));
        searchPlatformSpinner.setOnItemSelectedListener(
                new AdapterView.OnItemSelectedListener() {
                    @Override public void onItemSelected(AdapterView<?> p, View v,
                                                         int pos, long id) {
                        if (!uiReady || loadingSettings) return;
                        prefs.edit().putInt("searchPlatformIdx", pos).apply();
                        updateBiliSearchUi();
                    }
                    @Override public void onNothingSelected(AdapterView<?> p) {}
                });
        LinearLayout.LayoutParams platLp = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.2f);
        platLp.setMarginEnd(dp(8)); platLp.topMargin = dp(6);
        searchPlatformSpinner.setLayoutParams(platLp);
        searchLiveOnlyBox = new CheckBox(this);
        searchLiveOnlyBox.setText("只看直播");
        searchLiveOnlyBox.setTextColor(C_TEXT); searchLiveOnlyBox.setTextSize(14);
        searchLiveOnlyBox.setMinHeight(dp(48));
        searchLiveOnlyBox.setButtonTintList(ColorStateList.valueOf(C_ACCENT));
        searchLiveOnlyBox.setMinHeight(dp(52));
        searchLiveOnlyBox.setChecked(prefs.getBoolean("searchLiveOnly", true));
        searchLiveOnlyBox.setOnCheckedChangeListener((b, c) ->
                prefs.edit().putBoolean("searchLiveOnly", c).apply());
        searchLiveOnlyBox.setLayoutParams(new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        ctrlRow.addView(searchPlatformSpinner); ctrlRow.addView(searchLiveOnlyBox);
        searchBody.addView(ctrlRow);

        LinearLayout sortRow = new LinearLayout(this);
        sortRow.setGravity(Gravity.CENTER_VERTICAL);
        searchSortSpinner = spinner(SEARCH_SORTS);
        searchSortSpinner.setSelection(prefIdx("searchSortIdx", 0, SEARCH_SORTS.length));
        searchSortSpinner.setOnItemSelectedListener(
                new AdapterView.OnItemSelectedListener() {
                    @Override public void onItemSelected(AdapterView<?> p, View v,
                                                         int pos, long id) {
                        if (!uiReady || loadingSettings) return;
                        prefs.edit().putInt("searchSortIdx", pos).apply();
                        renderSearchResults();
                    }
                    @Override public void onNothingSelected(AdapterView<?> p) {}
                });
        LinearLayout.LayoutParams sortLp = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.4f);
        sortLp.setMarginEnd(dp(8)); sortLp.topMargin = dp(6);
        searchSortSpinner.setLayoutParams(sortLp);
        Button platformBtn = btn("開平台搜尋");
        platformBtn.setMinWidth(0);
        platformBtn.setOnClickListener(v -> openPlatformSearch());
        LinearLayout.LayoutParams platBtnLp = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        platBtnLp.topMargin = dp(6); platformBtn.setLayoutParams(platBtnLp);
        sortRow.addView(searchSortSpinner); sortRow.addView(platformBtn);
        searchBody.addView(sortRow);

        // v1.6.19 Bilibili 類型分段（影片/直播/番劇）
        biliSearchRow = new LinearLayout(this);
        biliSearchRow.setGravity(Gravity.CENTER_VERTICAL);
        biliTypeSpinner = spinner(new String[]{
                "Bilibili 影片", "Bilibili 直播", "Bilibili 番劇"});
        biliTypeSpinner.setSelection(prefIdx("biliSearchTypeIdx", 0, 3));
        biliTypeSpinner.setOnItemSelectedListener(
                new AdapterView.OnItemSelectedListener() {
                    @Override public void onItemSelected(AdapterView<?> p, View v,
                                                         int pos, long id) {
                        if (uiReady) prefs.edit()
                                .putInt("biliSearchTypeIdx", pos).apply();
                    }
                    @Override public void onNothingSelected(AdapterView<?> p) {}
                });
        LinearLayout.LayoutParams btLp = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.2f);
        btLp.setMarginEnd(dp(8)); btLp.topMargin = dp(6);
        biliTypeSpinner.setLayoutParams(btLp);
        searchTrBtn = btn("翻譯搜尋結果");
        searchTrBtn.setMinWidth(0);
        searchTrBtn.setOnClickListener(v -> toggleSearchTranslation());
        LinearLayout.LayoutParams stLp = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        stLp.topMargin = dp(6); searchTrBtn.setLayoutParams(stLp);
        biliSearchRow.addView(biliTypeSpinner); biliSearchRow.addView(searchTrBtn);
        searchBody.addView(biliSearchRow);

        // 關鍵字可選翻譯再搜尋（預覽可見可改，不偷偷改寫）
        kwTrRow = new LinearLayout(this);
        kwTrRow.setGravity(Gravity.CENTER_VERTICAL);
        kwTrSpinner = spinner(new String[]{
                "關鍵字不翻譯", "關鍵字翻簡中", "關鍵字翻日文", "關鍵字翻英文"});
        kwTrSpinner.setSelection(prefIdx("kwTrIdx", 0, 4));
        kwTrSpinner.setOnItemSelectedListener(
                new AdapterView.OnItemSelectedListener() {
                    @Override public void onItemSelected(AdapterView<?> p, View v,
                                                         int pos, long id) {
                        if (uiReady) prefs.edit().putInt("kwTrIdx", pos).apply();
                    }
                    @Override public void onNothingSelected(AdapterView<?> p) {}
                });
        LinearLayout.LayoutParams ktLp = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.1f);
        ktLp.setMarginEnd(dp(8)); ktLp.topMargin = dp(6);
        kwTrSpinner.setLayoutParams(ktLp);
        kwPreviewInput = field("翻譯後關鍵字預覽（可改，搜尋用這個）", false);
        LinearLayout.LayoutParams kpLp = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.4f);
        kpLp.setMarginEnd(dp(8)); kpLp.topMargin = dp(6);
        kwPreviewInput.setLayoutParams(kpLp);
        Button kwTrBtn = btn("翻譯關鍵字");
        kwTrBtn.setMinWidth(0);
        kwTrBtn.setOnClickListener(v -> translateSearchKeyword());
        LinearLayout.LayoutParams kbLp = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 0.9f);
        kbLp.topMargin = dp(6); kwTrBtn.setLayoutParams(kbLp);
        kwTrRow.addView(kwTrSpinner); kwTrRow.addView(kwPreviewInput);
        kwTrRow.addView(kwTrBtn);
        searchBody.addView(kwTrRow);
        updateBiliSearchUi();

        searchHistoryRow = new LinearLayout(this);
        searchHistoryRow.setOrientation(LinearLayout.VERTICAL);
        searchBody.addView(searchHistoryRow);
        renderSearchHistory();

        searchStatus = infoText(); searchStatus.setTextColor(C_TEXT);
        searchStatus.setText("輸入關鍵字搜尋，點結果播放。");
        searchBody.addView(searchStatus);
        Button twitchLoginBtn = btn("Twitch 登入搜尋");
        twitchLoginBtn.setOnClickListener(v -> openChatAuthWizard("twitch"));
        LinearLayout.LayoutParams twLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        twLp.topMargin = dp(8); twitchLoginBtn.setLayoutParams(twLp);
        searchBody.addView(twitchLoginBtn);

        searchResultsList = new LinearLayout(this);
        searchResultsList.setOrientation(LinearLayout.VERTICAL);
        searchBody.addView(searchResultsList);

        searchNextBtn = btn("下一頁");
        searchNextBtn.setVisibility(View.GONE);
        searchNextBtn.setOnClickListener(v -> doSearch(searchKeyword, true));
        LinearLayout.LayoutParams nextLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        nextLp.topMargin = dp(8); searchNextBtn.setLayoutParams(nextLp);
        searchBody.addView(searchNextBtn);

        Button advBtn = btn("搜尋進階設定 ▾");
        LinearLayout advBox = new LinearLayout(this);
        advBox.setOrientation(LinearLayout.VERTICAL);
        advBox.setVisibility(View.GONE);
        advBtn.setOnClickListener(v -> {
            boolean show = advBox.getVisibility() != View.VISIBLE;
            advBox.setVisibility(show ? View.VISIBLE : View.GONE);
            advBtn.setText(show ? "搜尋進階設定 ▴"
                    : "搜尋進階設定 ▾");
        });
        LinearLayout.LayoutParams advLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        advLp.topMargin = dp(8); advBtn.setLayoutParams(advLp);
        searchBody.addView(advBtn);
        TextView advHint = infoText();
        advHint.setText("YouTube 搜尋被擋時可填 API 金鑰備援（選填）。");
        advBox.addView(advHint);
        fYtApiKey = field("YouTube API 金鑰（選填）", true);
        String savedKey = secureGet("ytApiKey");
        if (savedKey != null) fYtApiKey.setText(savedKey);
        advBox.addView(fYtApiKey);
        Button saveKey = btn("儲存 API 金鑰");
        saveKey.setOnClickListener(v -> {
            String k = fYtApiKey.getText().toString().trim();
            if (k.isEmpty()) prefs.edit().remove("secure_ytApiKey").apply();
            else securePut("ytApiKey", k);
            toast(k.isEmpty() ? "已清除 API 金鑰（維持免金鑰搜尋）" : "已儲存 API 金鑰備援");
        });
        Button clearHistory = btn("清除搜尋歷史");
        clearHistory.setOnClickListener(v -> {
            prefs.edit().remove("searchHistory").apply();
            renderSearchHistory();
            toast("已清除搜尋歷史");
        });
        for (Button b : new Button[]{saveKey, clearHistory}) {
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.topMargin = dp(8); b.setLayoutParams(lp);
            advBox.addView(b);
        }
        searchBody.addView(advBox);

        root.addView(searchSection);
        videoOnlyViews.add(searchSection);
    }

    private java.util.List<String> searchHistory() {
        java.util.List<String> out = new ArrayList<>();
        try {
            JSONArray arr = new JSONArray(prefs.getString("searchHistory", "[]"));
            for (int i = 0; i < arr.length(); i++) out.add(arr.optString(i, ""));
        } catch (Exception ignored) {}
        return out;
    }

    private void renderSearchHistory() {
        if (searchHistoryRow == null) return;
        searchHistoryRow.removeAllViews();
        java.util.List<String> history = searchHistory();
        if (history.isEmpty()) return;
        TextView label = infoText();
        label.setText("搜尋歷史（點按重搜）：");
        searchHistoryRow.addView(label);
        LinearLayout row = null;
        for (int i = 0; i < history.size(); i++) {
            if (i % 3 == 0) {
                row = new LinearLayout(this);
                searchHistoryRow.addView(row);
            }
            final String kw = history.get(i);
            Button chip = btn(kw);
            chip.setMinWidth(0); chip.setMinHeight(dp(48));
            chip.setPadding(dp(8), dp(6), dp(8), dp(6));
            chip.setOnClickListener(v -> {
                if (searchInput != null) searchInput.setText(kw);
                doSearch(kw, false);
            });
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(4);
            chip.setLayoutParams(lp);
            row.addView(chip);
        }
    }

    private void openPlatformSearch() {
        String kw = searchInput == null ? ""
                : searchInput.getText().toString().trim();
        int plat = searchPlatformSpinner == null ? 0
                : searchPlatformSpinner.getSelectedItemPosition();
        try {
            String enc = URLEncoder.encode(kw, "UTF-8");
            openUrl(plat == 2 ? "https://search.bilibili.com/all?keyword=" + enc
                    : plat == 1 ? "https://www.twitch.tv/search?term=" + enc
                    : "https://www.youtube.com/results?search_query=" + enc);
        } catch (Exception e) {
            toast("無法開啟平台搜尋：" + e.getMessage());
        }
    }

    private void doSearch(String keyword, boolean append) {
        String kw = keyword == null ? "" : keyword.trim();
        if (kw.isEmpty()) { toast("先輸入搜尋關鍵字"); return; }
        int platIdx = searchPlatformSpinner == null ? 0
                : searchPlatformSpinner.getSelectedItemPosition();
        boolean twitch = platIdx == 1;
        boolean bili = platIdx == 2;
        // Bilibili：關鍵字翻譯預覽非空時用預覽搜尋（可見可改）
        if (bili && !append && kwPreviewInput != null
                && !kwPreviewInput.getText().toString().trim().isEmpty())
            kw = kwPreviewInput.getText().toString().trim();
        final String fkw = kw;
        final int biliType = biliTypeSpinner == null ? 0
                : biliTypeSpinner.getSelectedItemPosition();
        boolean liveOnly = searchLiveOnlyBox == null || searchLiveOnlyBox.isChecked();
        int sortIdx = searchSortSpinner == null ? 0
                : searchSortSpinner.getSelectedItemPosition();
        if (!append) {
            searchKeyword = kw;
            searchContinuation = null;
            searchUsingDataApi = false;
            synchronized (searchResults) { searchResults.clear(); }
            java.util.List<String> merged =
                    SearchCore.mergeHistory(searchHistory(), kw);
            JSONArray arr = new JSONArray();
            for (String h : merged) arr.put(h);
            prefs.edit().putString("searchHistory", arr.toString()).apply();
            renderSearchHistory();
            renderSearchResults();
        }
        final int gen = ++searchGen;
        final String continuation = append ? searchContinuation : null;
        searchStatus.setText("搜尋中（" + (bili ? "Bilibili"
                : twitch ? "Twitch" : "YouTube")
                + (liveOnly ? "・只看直播" : "") + "）：「" + kw + "」…");
        if (searchNextBtn != null) searchNextBtn.setEnabled(false);
        new Thread(() -> {
            try {
                Object[] out = bili
                        ? searchBilibili(fkw, biliType, sortIdx, continuation)
                        : twitch ? searchTwitch(fkw, liveOnly, continuation)
                        : searchYouTube(fkw, liveOnly, sortIdx, continuation);
                SearchCore.Page page = (SearchCore.Page) out[0];
                String source = (String) out[1];
                if (gen != searchGen) return;
                synchronized (searchResults) {
                    LinkedHashSet<String> seen = new LinkedHashSet<>();
                    for (SearchCore.Result r : searchResults)
                        seen.add(r.platform + ":" + r.id);
                    for (SearchCore.Result r : page.results)
                        if (seen.add(r.platform + ":" + r.id)) searchResults.add(r);
                }
                searchContinuation = page.continuation;
                final String fsource = source;
                ui.post(() -> {
                    if (gen != searchGen) return;
                    renderSearchResults();
                    int total;
                    synchronized (searchResults) { total = searchResults.size(); }
                    searchStatus.setText(total == 0
                            ? (bili && biliType == 2
                                    ? "番劇搜尋在此網路環境沒有結果（可能受地區限制，"
                                            + "待台灣 IP 實測）。可改貼番劇連結（ep/ss）"
                                            + "直接播放，或按「開平台搜尋」。"
                                    : "沒有找到" + (liveOnly && !bili ? "直播" : "")
                                            + "結果：「" + fkw + "」。下一步：換關鍵字"
                                            + (liveOnly && !bili ? "、關閉「只看直播」" : "")
                                            + "，或按「開平台搜尋」。")
                            : "找到 " + total + " 個結果（" + fsource + "），點結果直接播放並連聊天。");
                    if (searchNextBtn != null) {
                        searchNextBtn.setEnabled(true);
                        searchNextBtn.setVisibility(searchContinuation != null
                                ? View.VISIBLE : View.GONE);
                    }
                });
            } catch (Exception e) {
                if (gen != searchGen) return;
                final String msg = e.getMessage() == null
                        ? e.getClass().getSimpleName() : e.getMessage();
                ui.post(() -> {
                    if (gen != searchGen) return;
                    searchStatus.setText("搜尋失敗：" + msg + "。請按「開平台搜尋」或貼連結播放。");
                    if (searchNextBtn != null) {
                        searchNextBtn.setEnabled(true);
                        searchNextBtn.setVisibility(View.GONE);
                    }
                });
            }
        }, "search").start();
    }

    // 回傳 [SearchCore.Page, 來源說明]
    private Object[] searchYouTube(String kw, boolean liveOnly, int sortIdx,
                                   String continuation) throws Exception {
        String apiKey = secureGet("ytApiKey");
        if (continuation != null && searchUsingDataApi) {
            return new Object[]{searchYouTubeDataApi(kw, liveOnly, sortIdx,
                    continuation, apiKey), "官方 Data API（金鑰備援）"};
        }
        try {
            if (continuation != null) {
                JSONObject ctx = new JSONObject().put("client", new JSONObject()
                        .put("clientName", "WEB").put("clientVersion", searchYtVer)
                        .put("hl", "zh-TW").put("gl", "TW"));
                JSONObject req = new JSONObject().put("context", ctx)
                        .put("continuation", continuation);
                String[] r = chatHttp("https://www.youtube.com/youtubei/v1/search?key="
                        + searchYtKey, "POST", req);
                if (!"200".equals(r[0]))
                    throw new Exception("Innertube search HTTP " + r[0]);
                SearchCore.Page page = SearchCore.parseYouTube(new JSONObject(r[1]));
                if (page.results.isEmpty())
                    throw new Exception("下一頁沒有解析到結果（格式可能已變）");
                return new Object[]{page, "免金鑰 Innertube"};
            }
            String sp = SearchCore.youtubeSp(liveOnly, sortIdx);
            String url = "https://www.youtube.com/results?search_query="
                    + URLEncoder.encode(kw, "UTF-8")
                    + (sp == null ? "" : "&sp=" + URLEncoder.encode(sp, "UTF-8"));
            String[] r = chatHttp(url, "GET", null);
            if (!"200".equals(r[0]))
                throw new Exception("搜尋頁 HTTP " + r[0]
                        + ("429".equals(r[0]) ? "（YouTube 要求放慢請求，稍後再試）" : ""));
            String key = regexGroup(r[1], "\"INNERTUBE_API_KEY\":\"([^\"]+)\"");
            String ver = regexGroup(r[1], "\"INNERTUBE_CLIENT_VERSION\":\"([^\"]+)\"");
            JSONObject initial = extractYtInitialData(r[1]);
            if (initial == null)
                throw new Exception("搜尋頁解析失敗（可能被 consent/機器人檢查擋下）");
            if (key != null) searchYtKey = key;
            searchYtVer = ver == null ? "2.20240101.00.00" : ver;
            SearchCore.Page page = SearchCore.parseYouTube(initial);
            if (liveOnly) {
                // 伺服器已用直播篩選，再保險只留直播徽章結果
                java.util.Iterator<SearchCore.Result> it = page.results.iterator();
                while (it.hasNext()) if (!it.next().live) it.remove();
            }
            return new Object[]{page, "免金鑰 Innertube"};
        } catch (Exception e) {
            if (apiKey != null && !apiKey.isEmpty() && continuation == null) {
                searchUsingDataApi = true;
                return new Object[]{searchYouTubeDataApi(kw, liveOnly, sortIdx,
                        null, apiKey), "官方 Data API（金鑰備援，免金鑰失敗："
                        + e.getMessage() + "）"};
            }
            throw e;
        }
    }

    private SearchCore.Page searchYouTubeDataApi(String kw, boolean liveOnly,
                                                 int sortIdx, String pageToken,
                                                 String apiKey) throws Exception {
        if (apiKey == null || apiKey.isEmpty())
            throw new Exception("尚未填 YouTube Data API 金鑰備援");
        String order = sortIdx == 1 ? "viewCount" : sortIdx == 2 ? "date" : "relevance";
        String url = "https://www.googleapis.com/youtube/v3/search"
                + "?part=snippet&type=video&maxResults=20"
                + "&q=" + URLEncoder.encode(kw, "UTF-8")
                + (liveOnly ? "&eventType=live" : "")
                + "&order=" + order
                + (pageToken == null ? "" : "&pageToken="
                        + URLEncoder.encode(pageToken, "UTF-8"))
                + "&key=" + URLEncoder.encode(apiKey, "UTF-8");
        String[] r = httpJson(url, "GET", null, null, null);
        if (!"200".equals(r[0]))
            throw new Exception("Data API HTTP " + r[0]
                    + "（金鑰/配額可能有問題）");
        return SearchCore.parseYouTubeDataApi(new JSONObject(r[1]));
    }

    private Object[] searchTwitch(String kw, boolean liveOnly,
                                  String cursor) throws Exception {
        // 已設定 Client ID＋登入：官方 Helix 搜尋（可分頁）
        if (chatAuthConfigured("twitch") && chatAuthLoggedIn("twitch")) {
            String token = validAccessToken("twitch");
            if (token != null) {
                String url = "https://api.twitch.tv/helix/search/channels"
                        + "?query=" + URLEncoder.encode(kw, "UTF-8")
                        + "&live_only=" + liveOnly + "&first=20"
                        + (cursor == null ? "" : "&after="
                                + URLEncoder.encode(cursor, "UTF-8"));
                String[] r = httpJson(url, "GET", null, token,
                        prefs.getString("twitchClientId", ""));
                if (!"200".equals(r[0]))
                    throw new Exception("Twitch 官方搜尋 HTTP " + r[0]
                            + "（登入可能過期，請重新登入）");
                return new Object[]{SearchCore.parseTwitchHelix(new JSONObject(r[1]), liveOnly), "官方 Helix（你的 Client ID 登入）"};
            }
        }
        if (cursor != null)
            throw new Exception("免金鑰 Twitch 目錄搜尋不支援下一頁，"
                    + "完成登入設定後可用官方搜尋分頁");
        // 免金鑰備援（v1.6.15）：searchFor 已被 integrity check 擋下
        // （真機+沙盒實測 IntegrityCheckFailed），改公開目錄 GraphQL：
        // 精確頻道 user(login)＋精確分類 game(name) 直播＋熱門/中文/
        // 日文/英文/韓文目錄首頁（各 30）關鍵字過濾。非全站搜尋，
        // 來源說明明講；完整搜尋請完成官方登入（上方引導按鈕）走 Helix。
        // Client-Id 為 Twitch 網頁公開識別（非使用者憑證、只讀公開目錄）。
        java.util.LinkedHashMap<String, SearchCore.Result> found =
                new java.util.LinkedHashMap<>();
        String loginKw = kw.toLowerCase(java.util.Locale.ROOT);
        if (loginKw.matches("[a-z0-9_]{3,25}")) {
            JSONObject resp = twitchGql("query($login:String!){user(login:$login)"
                    + "{login displayName stream{title viewersCount "
                    + "game{displayName}}}}",
                    new JSONObject().put("login", loginKw));
            for (SearchCore.Result r : SearchCore.parseTwitchUser(resp, liveOnly).results)
                found.put(r.id, r);
        }
        JSONObject gameResp = twitchGql("query($name:String!){game(name:$name)"
                + "{streams(first:30){edges{node{title viewersCount "
                + "broadcaster{login displayName} game{displayName}}}}}}",
                new JSONObject().put("name", kw));
        for (SearchCore.Result r : SearchCore.parseTwitchDirectory(gameResp, null).results)
            if (!found.containsKey(r.id)) found.put(r.id, r);
        String[] dirs = {"", "ZH", "JA", "EN", "KO"};
        for (String lang : dirs) {
            String q = "query{streams(first:30"
                    + (lang.isEmpty() ? "" : ",options:{languages:[" + lang + "]}")
                    + "){edges{node{title viewersCount "
                    + "broadcaster{login displayName} game{displayName}}}}}";
            JSONObject resp = twitchGql(q, null);
            for (SearchCore.Result r : SearchCore.parseTwitchDirectory(resp, kw).results)
                if (!found.containsKey(r.id)) found.put(r.id, r);
        }
        SearchCore.Page page = new SearchCore.Page();
        page.results.addAll(found.values());
        return new Object[]{page,
                "免金鑰公開目錄（非全站搜尋；完整搜尋請完成 Twitch 官方登入）"};
    }

    private JSONObject twitchGql(String query, JSONObject variables)
            throws Exception {
        JSONObject body = new JSONObject().put("query", query);
        if (variables != null) body.put("variables", variables);
        HttpURLConnection c = open("https://gql.twitch.tv/gql", "POST", 20000);
        c.setRequestProperty("Client-Id", "kimne78kx3ncx6brgo4mv6wki5h1ko");
        c.setRequestProperty("Content-Type", "application/json");
        c.setRequestProperty("User-Agent",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        + "(KHTML, like Gecko) Chrome/131.0 Safari/537.36");
        try (OutputStream os = c.getOutputStream()) {
            os.write(body.toString().getBytes(StandardCharsets.UTF_8));
        }
        String[] r = readHttp(c);
        if (!"200".equals(r[0]))
            throw new Exception("Twitch 公開目錄 HTTP " + r[0]);
        return new JSONObject(r[1]);
    }

    private void updateBiliSearchUi() {
        boolean bili = searchPlatformSpinner != null
                && searchPlatformSpinner.getSelectedItemPosition() == 2;
        if (biliSearchRow != null)
            biliSearchRow.setVisibility(bili ? View.VISIBLE : View.GONE);
        if (kwTrRow != null)
            kwTrRow.setVisibility(bili ? View.VISIBLE : View.GONE);
        if (searchLiveOnlyBox != null)
            searchLiveOnlyBox.setVisibility(bili ? View.GONE : View.VISIBLE);
    }

    /** Bilibili WBI 搜尋：快取 5 分鐘、限流在 biliGetJson、412 退避明示。 */
    private Object[] searchBilibili(String kw, int typeIdx, int sortIdx,
                                    String continuation) throws Exception {
        String[] types = {"video", "live_room", "media_bangumi"};
        String type = types[Math.max(0, Math.min(2, typeIdx))];
        String order = typeIdx == 1
                ? (sortIdx == 2 ? "live_time" : "online")
                : sortIdx == 1 ? "click" : sortIdx == 2 ? "pubdate" : "totalrank";
        if (typeIdx == 2) order = "totalrank";
        int pageNum = continuation == null ? 1
                : BilibiliCore.parseInt(continuation, 1);
        String cacheKey = type + "|" + kw + "|" + order + "|" + pageNum;
        synchronized (biliSearchCache) {
            Object[] hit = biliSearchCache.get(cacheKey);
            if (hit != null && System.currentTimeMillis() - (Long) hit[0] < 300000)
                return new Object[]{hit[1], "Bilibili 快取（5 分鐘內）"};
        }
        LinkedHashMap<String, String> params = new LinkedHashMap<>();
        params.put("search_type", type);
        params.put("keyword", kw);
        params.put("page", String.valueOf(pageNum));
        params.put("order", order);
        JSONObject root = biliSignedGet(
                "https://api.bilibili.com/x/web-interface/wbi/search/type", params);
        BilibiliCore.BiliPage biliPage = BilibiliCore.parseSearch(root, type);
        SearchCore.Page page = new SearchCore.Page();
        page.results.addAll(biliPage.results);
        page.continuation = pageNum < biliPage.numPages
                ? String.valueOf(pageNum + 1) : null;
        synchronized (biliSearchCache) {
            biliSearchCache.put(cacheKey,
                    new Object[]{System.currentTimeMillis(), page});
            while (biliSearchCache.size() > 20)
                biliSearchCache.remove(biliSearchCache.keySet().iterator().next());
        }
        return new Object[]{page, "Bilibili 非官方搜尋介面"};
    }

    /** 關鍵字翻譯預覽：Index 優先，失敗保留原文並明示。 */
    private void translateSearchKeyword() {
        String kw = searchInput == null ? ""
                : searchInput.getText().toString().trim();
        if (kw.isEmpty()) { toast("先輸入搜尋關鍵字"); return; }
        int idx = kwTrSpinner == null ? 0 : kwTrSpinner.getSelectedItemPosition();
        if (idx == 0) { kwPreviewInput.setText(kw); return; }
        String[] codes = {"", "zh-CN", "ja", "en"};
        String[] names = {"", "簡體中文", "日本語", "English"};
        searchStatus.setText("翻譯關鍵字中（" + names[idx] + "）…");
        net.execute(() -> {
            try {
                String out;
                if (indexTemplateEnabled() || cloudEnabledFor("video"))
                    out = cloudTranslateKind(kw, codes[idx], names[idx],
                            "search", null);
                else throw new Exception("未啟用翻譯範本/雲端翻譯（或未填金鑰）");
                ui.post(() -> {
                    kwPreviewInput.setText(out.trim());
                    searchStatus.setText("關鍵字已翻成" + names[idx] + "：「"
                            + out.trim() + "」（預覽可改，按搜尋用這個關鍵字）");
                });
            } catch (Exception e) {
                ui.post(() -> {
                    kwPreviewInput.setText(kw);
                    searchStatus.setText("關鍵字翻譯失敗（" + e.getMessage()
                            + "），保留原文搜尋。啟用翻譯範本可完整翻譯。");
                });
            }
        });
    }

    /** 搜尋結果翻譯：標題/簡介/UP主批次＋快取去重＋原文切換，失敗保留原文。 */
    private void toggleSearchTranslation() {
        if (searchTrOn) {
            searchTrOn = false;
            searchTrBtn.setText("翻譯搜尋結果");
            renderSearchResults();
            return;
        }
        java.util.List<SearchCore.Result> copy;
        synchronized (searchResults) { copy = new ArrayList<>(searchResults); }
        if (copy.isEmpty()) { toast("先搜尋，之後再翻譯結果"); return; }
        searchStatus.setText("翻譯搜尋結果中（標題/簡介/UP主）…");
        net.execute(() -> {
            try {
                // 收集未快取文字並去重
                LinkedHashMap<String, String> textMap = new LinkedHashMap<>();
                for (SearchCore.Result r : copy) {
                    if (searchTrCache.containsKey(r.platform + ":" + r.id))
                        continue;
                    for (String t : new String[]{r.title, r.desc, r.channel})
                        if (t != null && !t.trim().isEmpty())
                            textMap.put(t, null);
                }
                java.util.List<String> texts =
                        new ArrayList<>(textMap.keySet());
                boolean templateBatch = indexTemplateEnabled()
                        || (translateTemplateEnabled()
                                && cloudEnabledFor("video"));
                if (!texts.isEmpty() && templateBatch) {
                    for (int i = 0; i < texts.size(); i += 15) {
                        java.util.List<String> chunk = texts.subList(i,
                                Math.min(texts.size(), i + 15));
                        java.util.List<String> outs =
                                templateBatchTranslate(chunk, "search", "");
                        if (outs == null)
                            throw new Exception("批次翻譯對齊失敗");
                        for (int j = 0; j < chunk.size(); j++)
                            textMap.put(chunk.get(j), outs.get(j));
                    }
                } else {
                    // 無 Index：本地簡→繁轉換（標題多為簡體），不假裝雲端翻譯
                    for (String t : texts)
                        textMap.put(t, TraditionalChinese.convert(t));
                }
                for (SearchCore.Result r : copy) {
                    String key = r.platform + ":" + r.id;
                    if (searchTrCache.containsKey(key)) continue;
                    searchTrCache.put(key, new String[]{
                            textMap.getOrDefault(r.title, r.title),
                            r.desc == null || r.desc.isEmpty() ? ""
                                    : textMap.getOrDefault(r.desc, r.desc),
                            textMap.getOrDefault(r.channel, r.channel)});
                }
                while (searchTrCache.size() > 200)
                    searchTrCache.remove(searchTrCache.keySet().iterator().next());
                ui.post(() -> {
                    searchTrOn = true;
                    searchTrBtn.setText("顯示原文");
                    renderSearchResults();
                    searchStatus.setText(templateBatch
                            ? "搜尋結果已翻譯（" + currentTranslateEngineName()
                                    + "，原文可切換）"
                            : "搜尋結果已做本地簡→繁轉換（啟用翻譯範本可完整翻譯）");
                });
            } catch (Exception e) {
                ui.post(() -> searchStatus.setText(
                        "搜尋結果翻譯失敗（" + e.getMessage() + "），保留原文。"));
            }
        });
    }

    private void renderSearchResults() {
        if (searchResultsList == null) return;
        searchResultsList.removeAllViews();
        java.util.List<SearchCore.Result> copy;
        synchronized (searchResults) { copy = new ArrayList<>(searchResults); }
        int sortIdx = searchSortSpinner == null ? 0
                : searchSortSpinner.getSelectedItemPosition();
        SearchCore.sortResults(copy, sortIdx);
        for (SearchCore.Result r : copy) {
            LinearLayout row = new LinearLayout(this);
            row.setOrientation(LinearLayout.VERTICAL);
            row.setBackground(rounded(C_CARD, 12, C_STROKE, 1));
            row.setPadding(dp(10), dp(7), dp(10), dp(7));
            row.setMinimumHeight(dp(48));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.topMargin = dp(8); row.setLayoutParams(lp);
            String[] tr = searchTrOn
                    ? searchTrCache.get(r.platform + ":" + r.id) : null;
            TextView title = new TextView(this);
            title.setText(tr != null ? tr[0] : r.title);
            title.setTextSize(14); title.setTextColor(C_TEXT);
            title.setTypeface(Typeface.DEFAULT_BOLD);
            title.setMaxLines(1);
            title.setEllipsize(android.text.TextUtils.TruncateAt.END);
            TextView meta = new TextView(this);
            meta.setText((r.meta.isEmpty() ? "" : r.meta + "・")
                    + (tr != null ? tr[2] : r.channel) + "（點按播放並連聊天）");
            meta.setTextSize(12); meta.setTextColor(C_MUTED);
            meta.setPadding(0, dp(4), 0, 0);
            row.addView(title);
            String descShown = tr != null ? tr[1] : r.desc;
            if (descShown != null && !descShown.isEmpty()) {
                TextView desc = new TextView(this);
                desc.setText(descShown);
                desc.setTextSize(12); desc.setTextColor(C_MUTED);
                desc.setMaxLines(2);
                desc.setEllipsize(android.text.TextUtils.TruncateAt.END);
                desc.setPadding(0, dp(3), 0, 0);
                row.addView(desc);
            }
            row.addView(meta);
            final SearchCore.Result fr = r;
            row.setOnClickListener(v -> {
                String url = fr.url();
                if (urlInput != null) urlInput.setText(url);
                playUrl(url);
                toast("已載入：" + fr.title);
                if (mainScroll != null && stage != null)
                    mainScroll.postDelayed(() -> mainScroll.smoothScrollTo(
                            0, Math.max(0, stage.getTop() - dp(16))), 300);
            });
            searchResultsList.addView(row);
        }
    }

    // ---------- v1.6.9 公開直播聊天室翻譯（YouTube＋Twitch） ----------
    // 公開聊天免登入免金鑰：YouTube 自寫最小 Innertube（/next 取 continuation
    // 後輪詢 get_live_chat），Twitch 匿名 IRC 唯讀（justinfan）。不引入
    // NewPipeExtractor 或任何 GPL 程式碼；會員限定／私人／聊天關閉讀不到就
    // 白話明講，不繞登入／地區／年齡限制，不產生假訊息。
    // 四版統一預設：每則先偵測語系，已是目標語言只顯示原文、其他才翻；
    // 純表情／純連結／純數字／重複刷屏不送翻譯（重複合併 ×N＋快取）；
    // 冷門台全翻、熱門台抽樣只翻最新並顯示丟棄數；Super Chat／會員／
    // 置頂／版主優先永遠翻譯（解析得到標記時）。關鍵字高亮不做。
    private LinearLayout chatSection, chatList, chatBody, chatAdvanced,
            chatReplayRow, chatPrimaryRow, chatSendRow, chatCopyRow;
    private ScrollView chatScroll;
    private TextView chatStatus, chatTitle, chatStatsView; // v1.6.24 統計收進顯示設定
    private Button chatToggleBtn, chatPauseBtn, chatCollapseBtn, chatBackLatestBtn,
            chatMoreBtn, chatHeightBtn, chatReplayFollowBtn, chatReplayBrowseBtn,
            chatLoadMoreBtn, chatSetupBtn, chatCopyBtn, chatCopyOpenBtn;
    private CheckBox chatOnlyTrBox;
    private Spinner chatModeSpinner, chatLangSpinner;
    private int chatKind = LiveChat.KIND_UNKNOWN;
    private boolean chatPanelCollapsed = false;
    private boolean chatFollowingScroll = true;
    private int chatNewWhileAway = 0;
    private float chatFontSize = 14f;
    // v1.6.12 聊天重播狀態
    private final ArrayList<LiveChat.Msg> replayMsgs = new ArrayList<>();
    private final java.util.HashSet<String> replayIds = new java.util.HashSet<>();
    private String replayNextCont = null, replaySeekCont = null;
    private String replayKey = "", replayVer = "";
    private volatile boolean replayLoading = false, replayExhausted = false;
    private boolean replayFollowMode = true;
    private int replayShownCount = 0, replayPagesLoaded = 0;
    private long replayPlayerMs = -1, replayLastPlayerMs = -1;
    // v1.6.13 全螢幕聊天疊加
    private TextView overlayChatView;
    private final ArrayList<ChatRow> chatRecentRows = new ArrayList<>();
    private boolean replayPlayerKnown = false;
    private String chatYtId = null;      // 目前聊天來源的 YouTube id
    private String playingYtId = null;   // 播放器實際載入的 YouTube id
    private static final String[] CHAT_MODES = {
            "智慧翻譯（預設：已是目標語言不翻、熱門抽樣）",
            "全翻（熱門台也不抽樣，可能延遲）",
            "只翻選定語系"};
    private volatile int chatGen = 0;
    private volatile boolean chatPaused = false;
    private volatile java.net.Socket chatSocket;
    private String chatSourceKey = "";       // yt:<id> / tw:<channel>
    private String chatSourceLabel = "尚未連線";
    private String chatState = "貼上 YouTube／Twitch 直播或直播存檔連結後自動連線";
    private int chatReceived = 0, chatDropped = 0, chatTranslated = 0, chatSeenCounter = 0;
    private final ArrayDeque<Long> chatRateWindow = new ArrayDeque<>();
    private final LinkedHashSet<String> chatSeenIds = new LinkedHashSet<>();
    private final LinkedHashMap<String, String> chatCache = new LinkedHashMap<>();
    private final HashMap<String, ChatRow> chatRepeatRows = new HashMap<>();
    private final ArrayDeque<ChatRow> chatPending = new ArrayDeque<>();
    private final HashMap<String, Translator> chatTranslators = new HashMap<>();
    private final java.util.HashSet<String> chatModelReady = new java.util.HashSet<>();
    private final java.util.HashSet<String> chatModelDownloading = new java.util.HashSet<>();
    private boolean chatQueueRunning = false;
    // v1.6.11 聊天診斷：輪詢次數/最近回應，讓「已連線但 0 則」可判讀不空白
    private volatile int chatPolls = 0, chatLastActions = -1;
    private volatile long chatLastPollAt = 0;
    private TextView chatEmptyView;
    // v1.6.11 登入發言（官方 OAuth，憑證使用者自建、token Keystore 加密）
    private EditText fGoogleClientId, fGoogleClientSecret, fTwitchClientId;
    private EditText chatSendInput;
    private CheckBox chatSendTranslateBox;
    private TextView chatAuthStatus, oauthStatus;
    private Button chatSendBtn;
    private Spinner draftToneSpinner;

    private static final class ChatRow {
        LiveChat.Msg msg;
        TextView view;
        String detected = "unknown";
        String translated = null;   // null＝未翻/不翻
        String note = "";           // 如「熱門抽樣未翻」「翻譯失敗，顯示原文」
        int repeat = 1;
        long lastAt = 0;
        long lastOffsetMs = -1;
        boolean translating = false;
        boolean failed = false;
        java.util.List<String> protectedTokens;
        boolean fromCloud = false;      // v1.6.19 快速軌是否已是雲端/Index
        String fastTranslated = null;   // 精修前的快速譯文（保留可查）
        boolean refined = false;        // 已 Index 精修
    }

    private boolean chatEnabled() { return prefs.getBoolean("chatEnabled", true); }
    private int chatMode() { return prefIdx("chatMode", 0, CHAT_MODES.length); }

    private void buildChatUi(LinearLayout root) {
        chatFontSize = prefs.getFloat("chatFontSize", 14f);
        chatSection = new LinearLayout(this);
        chatSection.setOrientation(LinearLayout.VERTICAL);
        chatSection.setBackground(rounded(C_CARD, 14, C_STROKE, 1));
        chatSection.setPadding(dp(12), dp(10), dp(12), dp(10));
        LinearLayout.LayoutParams secLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        secLp.topMargin = dp(12);
        chatSection.setLayoutParams(secLp);

        LinearLayout head = new LinearLayout(this);
        head.setGravity(Gravity.CENTER_VERTICAL);
        chatTitle = new TextView(this);
        chatTitle.setText("💬 聊天室翻譯");
        chatTitle.setTextSize(15); chatTitle.setTextColor(C_TEXT);
        chatTitle.setSingleLine(true);
        chatTitle.setEllipsize(android.text.TextUtils.TruncateAt.END);
        chatTitle.setTypeface(Typeface.DEFAULT_BOLD);
        chatTitle.setLayoutParams(new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        chatCollapseBtn = btn("收合");
        chatCollapseBtn.setMinWidth(0); chatCollapseBtn.setMinHeight(dp(48));
        chatCollapseBtn.setPadding(dp(8), dp(6), dp(8), dp(6));
        chatCollapseBtn.setSingleLine(true);
        chatCollapseBtn.setOnClickListener(v -> {
            chatPanelCollapsed = !chatPanelCollapsed;
            prefs.edit().putBoolean("chatPanelCollapsed", chatPanelCollapsed).apply();
            refreshChatKindUi();
        });
        chatToggleBtn = btn("");
        chatToggleBtn.setMinWidth(0); chatToggleBtn.setMinHeight(dp(48));
        chatToggleBtn.setPadding(dp(8), dp(6), dp(8), dp(6));
        chatToggleBtn.setSingleLine(true);
        chatToggleBtn.setOnClickListener(v -> {
            boolean on = !chatEnabled();
            prefs.edit().putBoolean("chatEnabled", on).apply();
            refreshChatToggle();
            if (on) {
                chatSourceKey = "";
                String u = currentUrl.isEmpty()
                        ? urlInput.getText().toString().trim() : currentUrl;
                if (u.isEmpty()) chatSetState("聊天翻譯已開啟，貼上 YouTube／Twitch "
                        + "直播或直播存檔連結後自動連線");
                else chatOnUrl(u);
            } else {
                chatStop("聊天翻譯已關閉（按右上開關可再開啟）");
            }
        });
        head.addView(chatTitle); head.addView(chatCollapseBtn); head.addView(chatToggleBtn);
        chatSection.addView(head);

        chatBody = new LinearLayout(this);
        chatBody.setOrientation(LinearLayout.VERTICAL);
        chatSection.addView(chatBody);
        chatPanelCollapsed = prefs.getBoolean("chatPanelCollapsed", false);

        chatStatus = infoText(); chatStatus.setTextColor(C_TEXT); chatStatus.setTextSize(13);
        chatStatus.setMaxLines(2);
        chatStatus.setEllipsize(android.text.TextUtils.TruncateAt.END);
        chatBody.addView(chatStatus);

        // 聊天重播模式切換（只在直播存檔顯示）
        chatReplayRow = new LinearLayout(this);
        chatReplayFollowBtn = btn("跟隨播放進度");
        chatReplayBrowseBtn = btn("全部載入瀏覽");
        chatReplayFollowBtn.setOnClickListener(v -> setReplayFollowMode(true));
        chatReplayBrowseBtn.setOnClickListener(v -> setReplayFollowMode(false));
        for (Button b : new Button[]{chatReplayFollowBtn, chatReplayBrowseBtn}) {
            b.setMinWidth(0);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(6); b.setLayoutParams(lp);
            chatReplayRow.addView(b);
        }
        chatReplayRow.setVisibility(View.GONE);
        chatBody.addView(chatReplayRow);
        chatLoadMoreBtn = btn("載入更多聊天重播");
        chatLoadMoreBtn.setOnClickListener(v -> replayLoadMore());
        LinearLayout.LayoutParams lmLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lmLp.topMargin = dp(6); chatLoadMoreBtn.setLayoutParams(lmLp);
        chatLoadMoreBtn.setVisibility(View.GONE);
        chatBody.addView(chatLoadMoreBtn);

        // 主要控制列：暫停／回最新／只看譯文（其餘收進顯示設定，不擠手機寬度）
        chatPrimaryRow = new LinearLayout(this);
        chatPrimaryRow.setGravity(Gravity.CENTER_VERTICAL);
        chatPauseBtn = btn("⏸ 暫停");
        chatPauseBtn.setOnClickListener(v -> {
            chatPaused = !chatPaused;
            refreshChatPauseBtn();
            chatRefreshStatus();
            if (!chatPaused && chatKind == LiveChat.KIND_REPLAY && replayFollowMode)
                handleReplayPlayerTime();
        });
        // v1.6.24 回最新鈕移到訊息區正下方全寬顯示（見 chatScroll 後），
        // 上滑看歷史時新訊息不強制跳底，按此回到底部恢復自動跟隨。
        chatBackLatestBtn = btn("↓ 回最新");
        chatBackLatestBtn.setMinHeight(dp(48));
        chatBackLatestBtn.setVisibility(View.GONE);
        chatBackLatestBtn.setOnClickListener(v -> {
            chatFollowingScroll = true; chatNewWhileAway = 0;
            chatBackLatestBtn.setVisibility(View.GONE);
            if (chatScroll != null)
                chatScroll.post(() -> chatScroll.fullScroll(View.FOCUS_DOWN));
        });
        chatOnlyTrBox = new CheckBox(this);
        chatOnlyTrBox.setText("只看譯文");
        chatOnlyTrBox.setTextColor(C_TEXT); chatOnlyTrBox.setTextSize(14);
        chatOnlyTrBox.setMinHeight(dp(48));
        chatOnlyTrBox.setButtonTintList(ColorStateList.valueOf(C_ACCENT));
        chatOnlyTrBox.setMinHeight(dp(52));
        chatOnlyTrBox.setChecked(prefs.getBoolean("chatOnlyTranslated", false));
        chatOnlyTrBox.setOnCheckedChangeListener((b, c) -> {
            prefs.edit().putBoolean("chatOnlyTranslated", c).apply();
            if (chatList != null) for (int i = 0; i < chatList.getChildCount(); i++) {
                Object tag = chatList.getChildAt(i).getTag();
                if (tag instanceof ChatRow) renderChatRow((ChatRow) tag);
            }
            renderOverlayChat();
        });
        for (View v : new View[]{chatPauseBtn, chatOnlyTrBox}) {
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(4);
            if (v instanceof Button) ((Button) v).setMinWidth(0);
            v.setLayoutParams(lp); chatPrimaryRow.addView(v);
        }
        chatBody.addView(chatPrimaryRow);

        chatMoreBtn = btn("聊天顯示設定 ▾");
        chatMoreBtn.setOnClickListener(v -> {
            boolean show = chatAdvanced.getVisibility() != View.VISIBLE;
            chatAdvanced.setVisibility(show ? View.VISIBLE : View.GONE);
            chatMoreBtn.setText(show
                    ? "聊天顯示設定 ▴"
                    : "聊天顯示設定 ▾");
        });
        LinearLayout.LayoutParams moreLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        moreLp.topMargin = dp(4); chatMoreBtn.setLayoutParams(moreLp);
        chatBody.addView(chatMoreBtn);

        chatAdvanced = new LinearLayout(this);
        chatAdvanced.setOrientation(LinearLayout.VERTICAL);
        chatAdvanced.setVisibility(View.GONE);
        chatAdvanced.addView(label("翻譯模式"));
        chatModeSpinner = spinner(CHAT_MODES);
        chatModeSpinner.setSelection(chatMode());
        chatModeSpinner.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> p, View v, int pos, long id) {
                if (!uiReady || loadingSettings) return;
                prefs.edit().putInt("chatMode", pos).apply();
                chatRefreshStatus();
            }
            @Override public void onNothingSelected(AdapterView<?> p) {}
        });
        chatAdvanced.addView(chatModeSpinner);
        chatAdvanced.addView(label("只翻選定語系時，翻這個語系"));
        chatLangSpinner = spinner(LANG_NAMES);
        chatLangSpinner.setSelection(prefIdx("chatLangIdx", 3, LANG_NAMES.length));
        chatLangSpinner.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> p, View v, int pos, long id) {
                if (!uiReady || loadingSettings) return;
                prefs.edit().putInt("chatLangIdx", pos).apply();
            }
            @Override public void onNothingSelected(AdapterView<?> p) {}
        });
        chatAdvanced.addView(chatLangSpinner);
        LinearLayout fontRow = new LinearLayout(this);
        fontRow.setGravity(Gravity.CENTER_VERTICAL);
        TextView fontLabel = infoText(); fontLabel.setText("聊天字體大小");
        fontLabel.setLayoutParams(new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        Button fontMinus = btn("A-"), fontPlus = btn("A+");
        fontMinus.setOnClickListener(v -> setChatFontSize(chatFontSize - 1));
        fontPlus.setOnClickListener(v -> setChatFontSize(chatFontSize + 1));
        for (Button b : new Button[]{fontMinus, fontPlus}) {
            b.setMinWidth(dp(64));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.setMarginStart(dp(8)); lp.topMargin = dp(4); b.setLayoutParams(lp);
        }
        fontRow.addView(fontLabel); fontRow.addView(fontMinus); fontRow.addView(fontPlus);
        chatAdvanced.addView(fontRow);
        chatHeightBtn = btn("");
        chatHeightBtn.setOnClickListener(v -> {
            int idx = (prefIdx("chatPanelHeightIdx", 1, 3) + 1) % 3;
            prefs.edit().putInt("chatPanelHeightIdx", idx).apply();
            refreshChatHeightBtn(); updateChatPanelHeight();
        });
        LinearLayout.LayoutParams hLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        hLp.topMargin = dp(6); chatHeightBtn.setLayoutParams(hLp);
        chatAdvanced.addView(chatHeightBtn);
        refreshChatHeightBtn();
        CheckBox overlayBox = new CheckBox(this);
        overlayBox.setText("全螢幕聊天疊加");
        overlayBox.setTextColor(C_TEXT); overlayBox.setTextSize(14);
        overlayBox.setMinHeight(dp(48));
        overlayBox.setButtonTintList(ColorStateList.valueOf(C_ACCENT));
        overlayBox.setMinHeight(dp(52));
        overlayBox.setChecked(prefs.getBoolean("chatOverlayEnabled", true));
        overlayBox.setOnCheckedChangeListener((b, c) -> {
            prefs.edit().putBoolean("chatOverlayEnabled", c).apply();
            renderOverlayChat();
        });
        chatAdvanced.addView(overlayBox);
        LinearLayout overlayRow = new LinearLayout(this);
        overlayRow.setGravity(Gravity.CENTER_VERTICAL);
        Button overlayAlphaBtn = btn("");
        Runnable refreshAlpha = () -> {
            String[] names = {"淡", "中", "深"};
            overlayAlphaBtn.setText("疊加透明度：" + names[prefIdx("chatOverlayAlphaIdx", 1, 3)]);
        };
        refreshAlpha.run();
        overlayAlphaBtn.setOnClickListener(v -> {
            int idx = (prefIdx("chatOverlayAlphaIdx", 1, 3) + 1) % 3;
            prefs.edit().putInt("chatOverlayAlphaIdx", idx).apply();
            refreshAlpha.run(); renderOverlayChat();
        });
        Button overlayFontMinus = btn("疊加字 A-");
        Button overlayFontPlus = btn("疊加字 A+");
        overlayFontMinus.setOnClickListener(v -> setOverlayFontSize(
                prefs.getFloat("chatOverlayFontSize", 13f) - 1));
        overlayFontPlus.setOnClickListener(v -> setOverlayFontSize(
                prefs.getFloat("chatOverlayFontSize", 13f) + 1));
        for (Button b : new Button[]{overlayAlphaBtn, overlayFontMinus, overlayFontPlus}) {
            b.setMinWidth(0);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(4); b.setLayoutParams(lp);
            overlayRow.addView(b);
        }
        chatAdvanced.addView(overlayRow);
        TextView advHint = infoText(); advHint.setTextSize(12);
        advHint.setText("已是目標語言不翻；刷屏合併；會員限定讀不到。");
        chatAdvanced.addView(advHint);
        // v1.6.24 聊天統計（速率/已收/已翻/丟棄/輪詢/模式）收合於此，
        // 首屏狀態列只留一行摘要；功能不刪、展開可見。
        chatStatsView = infoText(); chatStatsView.setTextSize(12);
        chatAdvanced.addView(chatStatsView);
        chatBody.addView(chatAdvanced);

        chatScroll = new ScrollView(this);
        chatScroll.setBackground(rounded(C_BG, 12, C_STROKE, 1));
        // v1.6.24 巢狀捲動修正：訊息區在主頁 ScrollView 內，舊版父層
        // 攔截觸控導致聊天捲不動/與頁面打架。拖動方向上訊息區還能捲
        // 就禁止父層攔截；到頂/到底才放行讓主頁接手捲動。
        chatScroll.setNestedScrollingEnabled(true);
        chatScroll.setVerticalScrollBarEnabled(true);
        chatScroll.setScrollbarFadingEnabled(false);
        final float[] chatTouchY = {0f};
        chatScroll.setOnTouchListener((v, e) -> {
            if (e.getActionMasked() == MotionEvent.ACTION_DOWN) {
                chatTouchY[0] = e.getY();
                v.getParent().requestDisallowInterceptTouchEvent(true);
            } else if (e.getActionMasked() == MotionEvent.ACTION_MOVE) {
                float dy = e.getY() - chatTouchY[0];
                boolean consume = PlayerUiCore.chatConsumeVerticalDrag(
                        v.canScrollVertically(-1), v.canScrollVertically(1), dy);
                v.getParent().requestDisallowInterceptTouchEvent(consume);
            } else if (e.getActionMasked() == MotionEvent.ACTION_UP
                    || e.getActionMasked() == MotionEvent.ACTION_CANCEL) {
                v.getParent().requestDisallowInterceptTouchEvent(false);
            }
            return false; // 不消費，交給 ScrollView 本身捲動
        });
        LinearLayout.LayoutParams scLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        scLp.topMargin = dp(8);
        chatScroll.setLayoutParams(scLp);
        chatScroll.setOnScrollChangeListener((v, x, y, ox, oy) -> {
            if (chatList == null) return;
            int bottomGap = chatList.getHeight() - (y + v.getHeight());
            if (PlayerUiCore.chatAtBottom(bottomGap, dp(48))) {
                // 回到底部：恢復自動跟隨（直播與重播跟隨皆相容）
                chatFollowingScroll = true; chatNewWhileAway = 0;
                if (chatBackLatestBtn != null)
                    chatBackLatestBtn.setVisibility(View.GONE);
            } else if (PlayerUiCore.chatPauseFollowOnScroll(
                    y, oy, bottomGap, dp(48))) {
                // 上滑看歷史：暫停自動跟隨，新訊息只計數不強制跳底
                chatFollowingScroll = false;
                if (chatBackLatestBtn != null) {
                    chatBackLatestBtn.setText(chatNewWhileAway > 0
                            ? "↓ 回最新（" + chatNewWhileAway + " 則新訊息）"
                            : "↓ 回最新");
                    chatBackLatestBtn.setVisibility(View.VISIBLE);
                }
            }
        });
        chatList = new LinearLayout(this);
        chatList.setOrientation(LinearLayout.VERTICAL);
        chatList.setPadding(dp(10), dp(8), dp(10), dp(8));
        chatEmptyView = infoText();
        chatEmptyView.setTextSize(14);
        chatList.addView(chatEmptyView);
        chatScroll.addView(chatList);
        chatBody.addView(chatScroll);
        LinearLayout.LayoutParams backLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        backLp.topMargin = dp(6);
        chatBackLatestBtn.setLayoutParams(backLp);
        chatBody.addView(chatBackLatestBtn);

        // 發言區：未設定時直接給「設定登入發言」入口（逐步引導），不只寫進階設定
        chatAuthStatus = infoText(); chatAuthStatus.setTextColor(C_TEXT);
        chatBody.addView(chatAuthStatus);
        chatSetupBtn = btn("設定登入發言");
        stylePrimary(chatSetupBtn);
        chatSetupBtn.setOnClickListener(v -> openChatAuthSetup());
        LinearLayout.LayoutParams setupLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        setupLp.topMargin = dp(6); chatSetupBtn.setLayoutParams(setupLp);
        chatBody.addView(chatSetupBtn);

        chatSendRow = new LinearLayout(this);
        chatSendRow.setGravity(Gravity.CENTER_VERTICAL);
        chatSendInput = field("輸入要發送的聊天訊息", false);
        chatSendInput.setImeOptions(android.view.inputmethod.EditorInfo.IME_ACTION_SEND);
        chatSendInput.setOnEditorActionListener((v, actionId, event) -> {
            if (actionId == android.view.inputmethod.EditorInfo.IME_ACTION_SEND) {
                chatSendClicked(); return true;
            }
            return false;
        });
        // 鍵盤彈出時把發言框捲到可見處，不被鍵盤遮住（adjustResize＋捲動）
        chatSendInput.setOnFocusChangeListener((v, hasFocus) -> {
            if (hasFocus && mainScroll != null && chatSection != null)
                mainScroll.postDelayed(() -> mainScroll.smoothScrollTo(
                        0, Math.max(0, chatSection.getBottom() - dp(220))), 350);
        });
        LinearLayout.LayoutParams sendLp = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        sendLp.setMarginEnd(dp(8)); sendLp.topMargin = dp(8);
        chatSendInput.setLayoutParams(sendLp);
        chatSendBtn = btn("送出");
        chatSendBtn.setMinWidth(dp(76));
        LinearLayout.LayoutParams sendBtnLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        sendBtnLp.topMargin = dp(8);
        chatSendBtn.setLayoutParams(sendBtnLp);
        chatSendBtn.setOnClickListener(v -> chatSendClicked());
        chatSendRow.addView(chatSendInput); chatSendRow.addView(chatSendBtn);
        chatBody.addView(chatSendRow);
        // 免登入備援：譯好後複製，貼到官方 App 聊天室送出（未設定時主要方式）
        chatCopyRow = new LinearLayout(this);
        chatCopyBtn = btn("複製譯文");
        chatCopyBtn.setOnClickListener(v -> chatCopyTranslated(false));
        chatCopyOpenBtn = btn("複製並開啟官方 App");
        chatCopyOpenBtn.setOnClickListener(v -> chatCopyTranslated(true));
        for (Button b : new Button[]{chatCopyBtn, chatCopyOpenBtn}) {
            b.setMinWidth(0);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(6); b.setLayoutParams(lp);
            chatCopyRow.addView(b);
        }
        chatBody.addView(chatCopyRow);
        chatSendTranslateBox = new CheckBox(this);
        chatSendTranslateBox.setText("先翻譯成直播語言預覽，確認後送出");
        chatSendTranslateBox.setTextColor(C_TEXT); chatSendTranslateBox.setTextSize(14);
        chatSendTranslateBox.setButtonTintList(ColorStateList.valueOf(C_ACCENT));
        chatSendTranslateBox.setMinHeight(dp(52));
        chatSendTranslateBox.setChecked(prefs.getBoolean("chatSendTranslate", true));
        chatSendTranslateBox.setOnCheckedChangeListener((b, c) ->
                prefs.edit().putBoolean("chatSendTranslate", c).apply());
        chatBody.addView(chatSendTranslateBox);
        // v1.6.19 發言草稿語氣（Bilibili 複製貼上；Index 啟用時套用）
        LinearLayout toneRow = new LinearLayout(this);
        toneRow.setGravity(Gravity.CENTER_VERTICAL);
        TextView toneLabel = infoText(); toneLabel.setText("發言草稿語氣：");
        draftToneSpinner = spinner(new String[]{
                "一般", "禮貌", "口語", "粉絲應援"});
        draftToneSpinner.setSelection(prefIdx("draftToneIdx", 0, 4));
        draftToneSpinner.setOnItemSelectedListener(
                new AdapterView.OnItemSelectedListener() {
                    @Override public void onItemSelected(AdapterView<?> p, View v,
                                                         int pos, long id) {
                        if (uiReady) prefs.edit().putInt("draftToneIdx", pos).apply();
                    }
                    @Override public void onNothingSelected(AdapterView<?> p) {}
                });
        toneRow.addView(toneLabel);
        toneRow.addView(draftToneSpinner);
        chatBody.addView(toneRow);

        TextView hint = infoText(); hint.setTextSize(12);
        hint.setText("發言：複製貼上免登入，或自建 Client ID 登入。");
        chatBody.addView(hint);

        root.addView(chatSection);
        videoOnlyViews.add(chatSection);
        refreshChatToggle();
        refreshChatKindUi();
        chatRefreshStatus();
    }

    private void refreshChatPauseBtn() {
        if (chatPauseBtn == null) return;
        boolean replay = chatKind == LiveChat.KIND_REPLAY;
        chatPauseBtn.setText(chatPaused
                ? (replay ? "▶ 繼續跟隨" : "▶ 繼續")
                : (replay ? "⏸ 暫停跟隨" : "⏸ 暫停"));
    }

    private void refreshChatHeightBtn() {
        if (chatHeightBtn == null) return;
        String[] names = {"小（170）", "中（260）", "大（380）"};
        chatHeightBtn.setText("聊天面板高度：" + names[prefIdx("chatPanelHeightIdx", 1, 3)]
                + "");
    }

    private int chatRowCount() {
        int n = 0;
        if (chatList != null) for (int i = 0; i < chatList.getChildCount(); i++)
            if (chatList.getChildAt(i).getTag() instanceof ChatRow) n++;
        return n;
    }

    // 無訊息時面板高度隨空狀態說明縮小，不留大片空白黑框；有訊息才用選定高度。
    private void updateChatPanelHeight() {
        if (chatScroll == null) return;
        int[] heights = {170, 260, 380};
        int h = chatRowCount() == 0 ? ViewGroup.LayoutParams.WRAP_CONTENT
                : dp(heights[prefIdx("chatPanelHeightIdx", 1, 3)]);
        ViewGroup.LayoutParams lp = chatScroll.getLayoutParams();
        if (lp != null && lp.height != h) { lp.height = h; chatScroll.setLayoutParams(lp); }
    }

    private void setChatFontSize(float f) {
        chatFontSize = Math.max(12f, Math.min(20f, f));
        prefs.edit().putFloat("chatFontSize", chatFontSize).apply();
        if (chatList != null) for (int i = 0; i < chatList.getChildCount(); i++) {
            View child = chatList.getChildAt(i);
            if (child.getTag() instanceof ChatRow) ((TextView) child).setTextSize(chatFontSize);
        }
        toast("聊天字體大小：" + (int) chatFontSize);
    }

    // 依三種狀態（直播中／聊天重播／無聊天室）顯示對應控制，不顯示無關按鈕。
    private void refreshChatKindUi() {
        ui.post(() -> {
            if (chatBody == null) return;
            chatBody.setVisibility(chatPanelCollapsed ? View.GONE : View.VISIBLE);
            if (chatCollapseBtn != null)
                chatCollapseBtn.setText(chatPanelCollapsed ? "展開" : "收合");
            boolean none = chatKind == LiveChat.KIND_NONE;
            boolean replay = chatKind == LiveChat.KIND_REPLAY;
            if (chatTitle != null) chatTitle.setText("💬 聊天室翻譯"
                    + (chatKind == LiveChat.KIND_UNKNOWN ? ""
                            : "・" + LiveChat.kindLabel(chatKind)));
            if (chatReplayRow != null)
                chatReplayRow.setVisibility(replay ? View.VISIBLE : View.GONE);
            if (chatLoadMoreBtn != null) chatLoadMoreBtn.setVisibility(
                    replay && !replayFollowMode && !replayExhausted
                            ? View.VISIBLE : View.GONE);
            if (chatPrimaryRow != null)
                chatPrimaryRow.setVisibility(none ? View.GONE : View.VISIBLE);
            if (chatMoreBtn != null)
                chatMoreBtn.setVisibility(none ? View.GONE : View.VISIBLE);
            if (none && chatAdvanced != null) chatAdvanced.setVisibility(View.GONE);
            boolean canSend = !none && !replay;
            if (chatSendRow != null)
                chatSendRow.setVisibility(canSend ? View.VISIBLE : View.GONE);
            if (chatSendTranslateBox != null)
                chatSendTranslateBox.setVisibility(canSend ? View.VISIBLE : View.GONE);
            if (chatCopyRow != null)
                chatCopyRow.setVisibility(canSend ? View.VISIBLE : View.GONE);
            if (chatAuthStatus != null)
                chatAuthStatus.setVisibility(none ? View.GONE : View.VISIBLE);
            refreshChatPauseBtn();
            refreshReplayModeBtns();
            // 全螢幕中聊天才連上時，補掛疊加層
            if (isFullscreen && overlayEnabled()
                    && (overlayChatView == null
                            || overlayChatView.getParent() == null))
                attachOverlayChat();
            updateChatPanelHeight();
            refreshChatAuthStatus();
        });
    }

    private void refreshReplayModeBtns() {
        if (chatReplayFollowBtn == null) return;
        if (replayFollowMode) {
            stylePrimary(chatReplayFollowBtn);
            chatReplayBrowseBtn.setBackground(rounded(C_CARD2, 14, C_STROKE, 1));
            chatReplayBrowseBtn.setTextColor(C_TEXT);
        } else {
            stylePrimary(chatReplayBrowseBtn);
            chatReplayFollowBtn.setBackground(rounded(C_CARD2, 14, C_STROKE, 1));
            chatReplayFollowBtn.setTextColor(C_TEXT);
        }
    }

    private void refreshChatToggle() {
        if (chatToggleBtn == null) return;
        boolean on = chatEnabled();
        chatToggleBtn.setText(on ? "聊天：開" : "聊天：關"); // v1.6.24 標題列減雜縮短
        if (on) stylePrimary(chatToggleBtn);
        else {
            chatToggleBtn.setBackground(rounded(C_CARD2, 14, C_STROKE, 1));
            chatToggleBtn.setTextColor(C_TEXT);
        }
    }

    private void refreshChatUiFromPrefs() {
        if (chatSection == null) return;
        refreshChatToggle();
        if (chatModeSpinner != null) chatModeSpinner.setSelection(chatMode());
        if (chatLangSpinner != null)
            chatLangSpinner.setSelection(prefIdx("chatLangIdx", 3, LANG_NAMES.length));
        if (chatOnlyTrBox != null)
            chatOnlyTrBox.setChecked(prefs.getBoolean("chatOnlyTranslated", false));
        replayFollowMode = prefs.getBoolean("chatReplayFollow", true);
        refreshChatKindUi();
        chatRefreshStatus();
    }

    private int chatRatePerMin() {
        long now = System.currentTimeMillis();
        synchronized (chatRateWindow) {
            while (!chatRateWindow.isEmpty() && now - chatRateWindow.peekFirst() > 60000)
                chatRateWindow.pollFirst();
            return chatRateWindow.size();
        }
    }

    private void chatSetState(String s) { chatState = s; chatRefreshStatus(); }

    private void chatRefreshStatus() {
        if (chatStatus == null) return;
        String diag = chatPolls > 0
                ? "｜已輪詢 " + chatPolls + " 次｜最近回應 "
                        + (chatLastActions < 0 ? "—" : chatLastActions + " 則")
                        + (chatLastPollAt > 0 ? "（"
                                + Math.max(0, (System.currentTimeMillis()
                                        - chatLastPollAt) / 1000) + " 秒前）" : "")
                : "";
        String kindPart = chatKind == LiveChat.KIND_UNKNOWN ? ""
                : "｜" + LiveChat.kindLabel(chatKind);
        // v1.6.24 減雜：狀態列只留來源＋狀態摘要；速率/已收/已翻/
        // 丟棄/輪詢/模式/目標收進「聊天顯示設定」展開區（chatStatsView）。
        StringBuilder sb = new StringBuilder();
        sb.append(chatSourceLabel).append(kindPart)
                .append("｜").append(chatState);
        StringBuilder stats = new StringBuilder();
        if (chatKind == LiveChat.KIND_REPLAY) {
            long loadedTo; int loadedCount;
            synchronized (replayMsgs) {
                loadedCount = replayMsgs.size();
                loadedTo = replayMsgs.isEmpty() ? 0
                        : replayMsgs.get(replayMsgs.size() - 1).videoOffsetMs;
            }
            sb.append("\n").append(replayFollowMode
                    ? "跟隨播放進度" + (replayPlayerKnown
                            ? "（影片 " + LiveChat.formatVideoTime(replayPlayerMs) + "）"
                            : "（尚未偵測到播放進度）")
                    : "全部載入瀏覽")
                    .append(chatPaused ? "｜⏸ 已暫停跟隨" : "");
            stats.append("聊天重播：已載入 ").append(loadedCount).append(" 則")
                    .append("｜已顯示 ").append(chatReceived).append(" 則")
                    .append("｜已翻 ").append(chatTranslated)
                    .append("｜丟棄/抽樣未翻 ").append(chatDropped)
                    .append("\n已載入到影片時間 ")
                    .append(LiveChat.formatVideoTime(Math.max(0, loadedTo)))
                    .append(replayExhausted ? "（已到聊天結尾）"
                            : replayLoading ? "（載入中…）" : "（還有更多）");
        } else if (chatKind == LiveChat.KIND_LIVE
                || chatKind == LiveChat.KIND_TWITCH) {
            if (chatPaused) sb.append("｜⏸ 已暫停（暫停期間訊息不顯示）");
            stats.append("訊息 ").append(chatRatePerMin()).append(" 則/分鐘｜已收 ")
                    .append(chatReceived).append("｜已翻 ").append(chatTranslated)
                    .append("｜丟棄/抽樣未翻 ").append(chatDropped).append(diag);
        }
        if (chatKind != LiveChat.KIND_NONE) {
            if (stats.length() > 0) stats.append("\n");
            stats.append("翻譯模式：").append(CHAT_MODES[chatMode()].split("（")[0])
                    .append("｜目標：").append(LANG_NAMES[langSpinner == null ? 0
                            : langSpinner.getSelectedItemPosition()]);
        }
        final String statsText = stats.toString();
        ui.post(() -> {
            if (chatStatsView != null) chatStatsView.setText(
                    statsText.isEmpty() ? "尚無聊天統計" : statsText);
        });
        final String text = sb.toString();
        ui.post(() -> {
            if (chatStatus != null) chatStatus.setText(text);
            if (chatEmptyView != null && chatEmptyView.getParent() != null
                    && chatRowCount() == 0) {
                chatEmptyView.setText(chatKind == LiveChat.KIND_NONE
                        ? "此影片沒有聊天室\n" + chatState
                        : chatKind == LiveChat.KIND_REPLAY
                                ? "聊天重播載入中…\n" + chatState
                                : "尚無聊天訊息\n" + chatState);
            }
            updateChatPanelHeight();
        });
        refreshChatAuthStatus();
    }

    // 清空顯示並把空狀態說明放回清單（舊版 removeAllViews 後空狀態永遠消失，
    // 只剩大片空白黑框）。保留翻譯快取。
    private void clearChatDisplay() {
        chatSeenIds.clear(); chatRepeatRows.clear();
        synchronized (chatRecentRows) { chatRecentRows.clear(); }
        renderOverlayChat();
        synchronized (chatPending) { chatPending.clear(); }
        chatFollowingScroll = true; chatNewWhileAway = 0;
        ui.post(() -> {
            if (chatList != null) {
                chatList.removeAllViews();
                if (chatEmptyView != null) chatList.addView(chatEmptyView);
            }
            if (chatBackLatestBtn != null) chatBackLatestBtn.setVisibility(View.GONE);
            updateChatPanelHeight();
        });
    }

    private void chatStop(String reason) {
        chatGen++;
        chatSourceKey = "";
        chatKind = LiveChat.KIND_UNKNOWN;
        replayLoading = false;
        java.net.Socket sock = chatSocket;
        chatSocket = null;
        if (sock != null) { try { sock.close(); } catch (Exception ignored) {} }
        java.net.Socket bsock = biliSocket;
        biliSocket = null;
        if (bsock != null) { try { bsock.close(); } catch (Exception ignored) {} }
        synchronized (chatPending) { chatPending.clear(); }
        chatSetState(reason);
        refreshChatKindUi();
    }

    // 貼連結播放時自動辨識平台並連公開聊天（影片入口專屬）。
    private void chatOnUrl(String url) {
        commentsOnUrl(url); // v1.6.23 留言來源跟隨連結（展開才載入）
        if (chatSection == null) return;
        if (!chatEnabled()) {
            chatSetState("聊天翻譯已關閉（面板右上開關可開啟）");
            return;
        }
        String ytId = LiveChat.youtubeId(url);
        String twCh = ytId == null ? LiveChat.twitchChannel(url) : null;
        BilibiliCore.Ref bili = (ytId == null && twCh == null)
                ? BilibiliCore.parse(url) : null;
        if (bili != null && bili.isLive()) {
            String key = "bili:" + bili.roomId;
            if (key.equals(chatSourceKey)) return;
            chatStop("切換聊天來源…");
            chatSourceKey = key;
            chatReceived = 0; chatDropped = 0; chatTranslated = 0;
            chatSeenCounter = 0; chatPolls = 0; chatLastActions = -1;
            chatPaused = false;
            synchronized (chatRateWindow) { chatRateWindow.clear(); }
            clearChatDisplay();
            chatKind = LiveChat.KIND_BILIBILI;
            chatSourceLabel = "Bilibili 直播彈幕（唯讀，房間 " + bili.roomId + "）";
            chatSetState("連線中（匿名彈幕唯讀，免登入、不讀 Cookie）…");
            refreshChatKindUi();
            final int gen = chatGen;
            final String room = bili.roomId;
            new Thread(() -> chatBilibiliLoop(gen, room), "chat-bili").start();
            return;
        }
        if (bili != null) {
            chatStop("Bilibili 影片/番劇沒有即時聊天室（直播才有彈幕翻譯）；"
                    + "字幕翻譯照常用內部音訊辨識。官方字幕需登入，愛翻譯不代登入。");
            chatKind = LiveChat.KIND_NONE;
            chatSourceLabel = "Bilibili（非直播）";
            clearChatDisplay(); refreshChatKindUi(); chatRefreshStatus();
            return;
        }
        if (ytId == null && twCh == null) {
            chatStop("此連結沒有聊天室：不是 YouTube／Twitch／Bilibili 直播或直播存檔"
                    + "（HLS／其他網站不支援聊天翻譯，字幕翻譯不受影響）。"
                    + "下一步：貼上直播或已結束直播存檔連結。");
            chatKind = LiveChat.KIND_NONE;
            chatSourceLabel = "無聊天來源";
            clearChatDisplay();
            refreshChatKindUi();
            chatRefreshStatus();
            return;
        }
        String key = ytId != null ? "yt:" + ytId : "tw:" + twCh;
        if (key.equals(chatSourceKey)) return; // 同一場已在連線
        chatStop("切換聊天來源…");
        chatSourceKey = key;
        chatReceived = 0; chatDropped = 0; chatTranslated = 0; chatSeenCounter = 0;
        chatPolls = 0; chatLastActions = -1; chatLastPollAt = 0;
        chatPaused = false;
        synchronized (chatRateWindow) { chatRateWindow.clear(); }
        synchronized (replayMsgs) { replayMsgs.clear(); replayIds.clear(); }
        replayNextCont = null; replaySeekCont = null;
        replayExhausted = false; replayLoading = false;
        replayShownCount = 0; replayPagesLoaded = 0;
        replayPlayerMs = -1; replayLastPlayerMs = -1; replayPlayerKnown = false;
        replayFollowMode = prefs.getBoolean("chatReplayFollow", true);
        clearChatDisplay();
        final int gen = chatGen;
        chatYtId = ytId;
        if (ytId != null) {
            chatSourceLabel = "YouTube 公開聊天";
            chatSetState("連線中（確認直播中／聊天重播／無聊天室）…");
            refreshChatKindUi();
            new Thread(() -> chatYouTubeLoop(gen, ytId), "chat-yt").start();
        } else {
            chatKind = LiveChat.KIND_TWITCH;
            chatSourceLabel = "Twitch 公開聊天（#" + twCh + "）";
            chatSetState("連線中（匿名 IRC 唯讀，免登入）…");
            refreshChatKindUi();
            new Thread(() -> chatTwitchLoop(gen, twCh), "chat-tw").start();
        }
    }

    // ---------- YouTube Innertube 輪詢 ----------
    private String[] chatHttp(String url, String method, JSONObject body) throws Exception {
        HttpURLConnection c = open(url, method, 20000);
        c.setRequestProperty("User-Agent",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        + "(KHTML, like Gecko) Chrome/131.0 Safari/537.36");
        c.setRequestProperty("Accept-Language", "zh-TW,zh;q=0.9,en;q=0.8");
        c.setRequestProperty("Accept", "application/json, text/html;q=0.9");
        // v1.6.11：補 Referer/consent/client headers，降低真機被當機器人或
        // consent 牆擋下導致首頁抓不到 INNERTUBE_API_KEY 的機率
        c.setRequestProperty("Referer", "https://www.youtube.com/");
        c.setRequestProperty("Cookie", "CONSENT=YES+cb; SOCS=CAI");
        c.setRequestProperty("X-YouTube-Client-Name", "1");
        if (body != null) {
            c.setRequestProperty("Content-Type", "application/json");
            c.setRequestProperty("Origin", "https://www.youtube.com");
            try (OutputStream os = c.getOutputStream()) {
                os.write(body.toString().getBytes(StandardCharsets.UTF_8));
            }
        }
        int code = c.getResponseCode();
        InputStream in = code >= 200 && code < 300 ? c.getInputStream() : c.getErrorStream();
        String text = "";
        if (in != null) {
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] b = new byte[16384]; int n;
            while ((n = in.read(b)) > 0) o.write(b, 0, n);
            text = new String(o.toByteArray(), StandardCharsets.UTF_8);
        }
        return new String[]{String.valueOf(code), text};
    }

    // v1.6.11 重寫連線：舊版只走「首頁抓 key→/next」單一路徑，任一步失敗就
    // 直接結束（首頁被 consent/機器人檢查擋下、/next 非 200、continuation
    // 失效都讀不到且不再重試）。改為多路徑＋自動重試：
    // ① 觀看頁（watch?v=）直接取 key＋liveChatRenderer continuation
    // ② 首頁抓 key→/next 取 continuation
    // 任一成功即輪詢；輪詢失敗/continuation 結束先重新取得入口再續，
    // 連續失敗才停並顯示原因與下一步。狀態含輪詢次數/最近回應則數。
    private void chatYouTubeLoop(int gen, String videoId) {
        int failures = 0;
        while (gen == chatGen) {
            try {
                String[] entry = ytChatEntry(gen, videoId);
                if (entry == null) return; // 重播已另行載入，或確定無聊天室
                String apiKey = entry[0], clientVer = entry[1], continuation = entry[2];
                JSONObject ctx = new JSONObject().put("client", new JSONObject()
                        .put("clientName", "WEB").put("clientVersion", clientVer)
                        .put("hl", "zh-TW").put("gl", "TW"));
                if (gen == chatGen) chatSetState("直播中聊天已連線，接收公開聊天中");
                boolean firstBatch = true;
                while (gen == chatGen && continuation != null) {
                    JSONObject req = new JSONObject().put("context", ctx)
                            .put("continuation", continuation);
                    String[] r = chatHttp(
                            "https://www.youtube.com/youtubei/v1/live_chat/get_live_chat?key="
                                    + apiKey, "POST", req);
                    if (gen != chatGen) return;
                    chatPolls++; chatLastPollAt = System.currentTimeMillis();
                    if ("429".equals(r[0])) {
                        chatSetState("YouTube 要求放慢請求（429），30 秒後自動重試…");
                        chatRefreshStatus();
                        Thread.sleep(30000);
                        continue;
                    }
                    if (!"200".equals(r[0]))
                        throw new Exception("get_live_chat HTTP " + r[0]);
                    JSONObject resp = new JSONObject(r[1]);
                    java.util.List<LiveChat.Msg> msgs =
                            LiveChat.parseYouTubeActions(resp);
                    chatLastActions = msgs.size();
                    failures = 0;
                    if (firstBatch && msgs.size() > 12) {
                        chatDropped += msgs.size() - 12;
                        msgs = msgs.subList(msgs.size() - 12, msgs.size());
                    }
                    firstBatch = false;
                    for (LiveChat.Msg m : msgs) {
                        if (gen != chatGen) return;
                        chatOnMessage(m);
                    }
                    if (chatReceived == 0 && gen == chatGen)
                        chatSetState("直播中聊天已連線，等待聊天訊息"
                                + "（暫無新訊息或聊天室很安靜；持續輪詢中）");
                    else if (gen == chatGen)
                        chatSetState("直播中聊天已連線，接收公開聊天中");
                    chatRefreshStatus();
                    continuation = LiveChat.nextContinuation(resp);
                    if (continuation == null) break; // 重新取得入口確認是否結束
                    long wait = LiveChat.nextTimeoutMs(resp);
                    if (wait < 2000) wait = 3000;
                    if (wait > 10000) wait = 10000;
                    Thread.sleep(wait);
                }
                if (gen != chatGen) return;
                // continuation 結束：可能是直播結束，也可能是入口失效，重新取得
                if (++failures > 3) {
                    chatSetState("YouTube 聊天連線已結束（直播可能剛結束或聊天關閉）。"
                            + "下一步：按「重新連線」，若已結束且有聊天重播會自動切"
                            + "聊天重播模式，不需換連結。");
                    return;
                }
                chatSetState("聊天連線中斷，自動重新取得入口（第 " + failures + " 次）…");
                Thread.sleep(3000L * failures);
            } catch (InterruptedException e) {
                return;
            } catch (Exception e) {
                if (gen != chatGen) return;
                if (++failures > 4) {
                    String msg = e.getMessage();
                    chatSetState("YouTube 聊天連線失敗：" + (msg == null
                            ? e.getClass().getSimpleName() : msg)
                            + "。下一步：確認網路後按「重新連線」；"
                            + "會員限定／私人內容讀不到，不繞過限制。");
                    return;
                }
                chatSetState("YouTube 聊天連線失敗（"
                        + (e.getMessage() == null ? "網路異常" : e.getMessage())
                        + "），" + (3 * failures) + " 秒後自動重試（第 "
                        + failures + "/4 次）…");
                try { Thread.sleep(3000L * failures); }
                catch (InterruptedException ie) { return; }
            }
        }
    }

    // 取得 [apiKey, clientVersion, continuation]；確定無聊天（重播/關閉/
    // 會員限定）時顯示原因並回 null；暫時性失敗丟 Exception 供外層重試。
    private String[] ytChatEntry(int gen, String videoId) throws Exception {
        // 路徑①：觀看頁 ytInitialData 內含 liveChatRenderer
        try {
            String[] watch = chatHttp(
                    "https://www.youtube.com/watch?v=" + videoId, "GET", null);
            if ("200".equals(watch[0])) {
                String key = regexGroup(watch[1],
                        "\"INNERTUBE_API_KEY\":\"([^\"]+)\"");
                String ver = regexGroup(watch[1],
                        "\"INNERTUBE_CLIENT_VERSION\":\"([^\"]+)\"");
                JSONObject initial = extractYtInitialData(watch[1]);
                if (key != null && initial != null) {
                    LiveChat.YtInfo info = LiveChat.findYtChatInfo(initial);
                    String[] done = ytEntryResult(gen, key,
                            ver == null ? "2.20240101.00.00" : ver, info);
                    if (done != null || info.hasRenderer) return done;
                }
            }
        } catch (Exception ignored) {
            // 落到路徑②
        }
        // 路徑②：首頁抓 key → /next
        String[] home = chatHttp("https://www.youtube.com/", "GET", null);
        String key = regexGroup(home[1], "\"INNERTUBE_API_KEY\":\"([^\"]+)\"");
        String ver = regexGroup(home[1],
                "\"INNERTUBE_CLIENT_VERSION\":\"([^\"]+)\"");
        if (key == null)
            throw new Exception("無法取得 YouTube 公開聊天入口（HTTP " + home[0]
                    + "，頁面可能被 consent/機器人檢查擋下）");
        JSONObject ctx = new JSONObject().put("client", new JSONObject()
                .put("clientName", "WEB")
                .put("clientVersion", ver == null ? "2.20240101.00.00" : ver)
                .put("hl", "zh-TW").put("gl", "TW"));
        JSONObject req = new JSONObject().put("context", ctx).put("videoId", videoId);
        String[] r = chatHttp("https://www.youtube.com/youtubei/v1/next?key=" + key,
                "POST", req);
        if (!"200".equals(r[0]))
            throw new Exception("/next HTTP " + r[0]);
        LiveChat.YtInfo info = LiveChat.findYtChatInfo(new JSONObject(r[1]));
        return ytEntryResult(gen, key, ver == null ? "2.20240101.00.00" : ver, info);
    }

    private String[] ytEntryResult(int gen, String key, String ver,
                                   LiveChat.YtInfo info) {
        if (gen != chatGen) return null;
        int kind = LiveChat.classify(info);
        chatKind = kind;
        if (kind == LiveChat.KIND_REPLAY) {
            // v1.6.12：已結束直播/首播存檔真的載入聊天重播，不再叫使用者換直播。
            chatSourceLabel = "YouTube 直播存檔";
            replayKey = key; replayVer = ver;
            replayNextCont = info.continuation; replaySeekCont = null;
            replayExhausted = false; replayShownCount = 0; replayPagesLoaded = 0;
            synchronized (replayMsgs) { replayMsgs.clear(); replayIds.clear(); }
            for (LiveChat.Msg m : info.initialActions) replayAppend(m);
            chatSetState("聊天重播模式：這是已結束直播／首播存檔，"
                    + "訊息依播放進度同步顯示；也可切「全部載入瀏覽」。"
                    + "載入聊天重播中…");
            refreshChatKindUi();
            replayFetchPages(gen, replayFollowMode ? 2 : 8, -1);
            ui.postDelayed(() -> replayTick(gen), 600);
            return null;
        }
        if (kind == LiveChat.KIND_NONE) {
            chatSourceLabel = "YouTube 影片";
            if (info.hasRenderer && info.isReplay) {
                chatSetState("此影片沒有聊天室：這是直播存檔，但聊天重播"
                        + "未開放或已被關閉，無法載入。下一步：換一支有聊天"
                        + "重播的存檔或進行中的直播；字幕翻譯不受影響。");
            } else if (info.hasRenderer) {
                chatSetState("此影片沒有聊天室：聊天已關閉、尚未開播、"
                        + "會員限定或私人直播，本 App 不繞過登入／會員限制。"
                        + "下一步：確認聊天公開後按「重新連線」。");
            } else {
                chatSetState("此影片沒有聊天室：這是一般影片（不是直播，"
                        + "也沒有直播聊天重播）。下一步：貼上進行中的直播，"
                        + "或已結束直播／首播存檔連結看聊天重播；"
                        + "字幕翻譯不受影響。");
            }
            clearChatDisplay();
            refreshChatKindUi();
            chatRefreshStatus();
            return null;
        }
        chatSourceLabel = "YouTube 公開聊天";
        chatSetState("直播中聊天已連線，接收公開聊天中");
        refreshChatKindUi();
        for (LiveChat.Msg m : info.initialActions) {
            if (gen != chatGen) break;
            chatOnMessage(m);
        }
        return new String[]{key, ver, info.continuation};
    }

    // ---------- v1.6.12 聊天重播引擎 ----------
    // Innertube live_chat/get_live_chat_replay：continuation 逐頁載入
    // （liveChatReplayContinuationData），seek 用 playerSeekContinuationData
    // ＋currentPlayerState.playerOffsetMs。2026-12-20 真連線驗證：
    // 已結束歌回存檔首頁 58 actions、offset 0～953 秒，逐頁 offset 遞增。
    private void replayAppend(LiveChat.Msg m) {
        if (m == null) return;
        synchronized (replayMsgs) {
            String id = m.id.isEmpty()
                    ? m.author + "|" + m.videoOffsetMs + "|" + m.text : m.id;
            if (replayIds.contains(id)) return;
            replayIds.add(id);
            // 保持依影片時間排序（頁內大致有序，seek 頁可能交錯）
            int i = replayMsgs.size();
            while (i > 0 && replayMsgs.get(i - 1).videoOffsetMs > m.videoOffsetMs) i--;
            replayMsgs.add(i, m);
            while (replayMsgs.size() > 5000) {
                LiveChat.Msg old = replayMsgs.remove(0);
                replayIds.remove(old.id.isEmpty()
                        ? old.author + "|" + old.videoOffsetMs + "|" + old.text : old.id);
                if (replayShownCount > 0) replayShownCount--;
            }
        }
    }

    private long replayLoadedToMs() {
        synchronized (replayMsgs) {
            return replayMsgs.isEmpty() ? -1
                    : replayMsgs.get(replayMsgs.size() - 1).videoOffsetMs;
        }
    }

    // 背景逐頁載入；targetOffsetMs>=0 時載入到該影片時間為止（最多 maxPages 頁）。
    private void replayFetchPages(int gen, int maxPages, long targetOffsetMs) {
        if (replayLoading || replayExhausted || replayNextCont == null) return;
        replayLoading = true;
        chatRefreshStatus();
        new Thread(() -> {
            int pages = 0;
            try {
                while (gen == chatGen && chatKind == LiveChat.KIND_REPLAY
                        && pages < maxPages && replayNextCont != null
                        && (targetOffsetMs < 0 || replayLoadedToMs() < targetOffsetMs)) {
                    JSONObject ctx = new JSONObject().put("client", new JSONObject()
                            .put("clientName", "WEB").put("clientVersion", replayVer)
                            .put("hl", "zh-TW").put("gl", "TW"));
                    long offset = Math.max(0, replayLoadedToMs());
                    JSONObject req = new JSONObject().put("context", ctx)
                            .put("continuation", replayNextCont)
                            .put("currentPlayerState", new JSONObject()
                                    .put("playerOffsetMs", String.valueOf(offset)));
                    String[] r = chatHttp("https://www.youtube.com/youtubei/v1/"
                            + "live_chat/get_live_chat_replay?key=" + replayKey,
                            "POST", req);
                    if (gen != chatGen) return;
                    chatPolls++; chatLastPollAt = System.currentTimeMillis();
                    if (!"200".equals(r[0]))
                        throw new Exception("get_live_chat_replay HTTP " + r[0]);
                    JSONObject resp = new JSONObject(r[1]);
                    java.util.List<LiveChat.Msg> msgs =
                            LiveChat.parseYouTubeActions(resp);
                    chatLastActions = msgs.size();
                    for (LiveChat.Msg m : msgs) replayAppend(m);
                    String seek = LiveChat.replaySeekContinuation(resp);
                    if (seek != null) replaySeekCont = seek;
                    replayNextCont = LiveChat.replayNextContinuation(resp);
                    if (replayNextCont == null) replayExhausted = true;
                    replayPagesLoaded++; pages++;
                    ui.post(() -> {
                        if (gen != chatGen) return;
                        if (!replayFollowMode) replayFeedBrowseNew();
                        else handleReplayPlayerTime();
                        refreshChatKindUi();
                        chatRefreshStatus();
                    });
                }
                if (gen == chatGen && chatKind == LiveChat.KIND_REPLAY) {
                    chatSetState(replayExhausted
                            ? "聊天重播已全部載入。"
                            : "聊天重播模式：訊息依播放進度同步顯示，"
                                    + "也可切「全部載入瀏覽」。");
                }
            } catch (Exception e) {
                if (gen == chatGen) chatSetState("聊天重播載入失敗："
                        + (e.getMessage() == null ? "網路異常" : e.getMessage())
                        + "。下一步：確認網路後按「重新連線」。");
            } finally {
                replayLoading = false;
                if (gen == chatGen) { refreshChatKindUi(); chatRefreshStatus(); }
            }
        }, "chat-replay").start();
    }

    private void replayLoadMore() {
        if (chatKind != LiveChat.KIND_REPLAY) return;
        if (replayExhausted) { toast("聊天重播已全部載入"); return; }
        replayFetchPages(chatGen, 10, -1);
    }

    private void setReplayFollowMode(boolean follow) {
        if (chatKind != LiveChat.KIND_REPLAY) { replayFollowMode = follow; return; }
        replayFollowMode = follow;
        prefs.edit().putBoolean("chatReplayFollow", follow).apply();
        chatPaused = false; refreshChatPauseBtn();
        refreshChatKindUi();
        if (follow) {
            // 切回跟隨：依目前播放進度重排顯示（未知進度先顯示開頭）
            replayResetDisplayTo(replayPlayerKnown ? replayPlayerMs + 2000 : -1);
            ui.postDelayed(() -> replayTick(chatGen), 300);
            chatSetState("聊天重播模式：跟隨播放進度同步顯示。");
        } else {
            replayResetDisplayTo(Long.MAX_VALUE);
            replayFetchPages(chatGen, 8, -1);
            chatSetState("聊天重播模式：全部載入瀏覽（不跟隨播放進度），"
                    + "可捲動看已載入訊息，底部按鈕載入更多。");
        }
        chatRefreshStatus();
    }

    // 重排顯示：顯示 offset <= upToMs 的訊息（-1＝開頭前 60 則；
    // Long.MAX_VALUE＝全部已載入的最近 300 則）。
    private void replayResetDisplayTo(long upToMs) {
        java.util.List<LiveChat.Msg> snapshot;
        synchronized (replayMsgs) { snapshot = new ArrayList<>(replayMsgs); }
        int target = upToMs == Long.MAX_VALUE ? snapshot.size()
                : upToMs < 0 ? Math.min(60, snapshot.size())
                : LiveChat.countUpToOffset(snapshot, upToMs);
        replayShownCount = target;
        chatReceived = 0; chatDropped = 0; chatTranslated = 0; chatSeenCounter = 0;
        clearChatDisplay();
        int from = Math.max(0, target - (upToMs == Long.MAX_VALUE ? 300 : 80));
        for (int i = from; i < target; i++) chatOnMessage(snapshot.get(i));
        chatRefreshStatus();
    }

    private void replayFeedBrowseNew() {
        if (replayFollowMode) return;
        java.util.List<LiveChat.Msg> snapshot;
        synchronized (replayMsgs) { snapshot = new ArrayList<>(replayMsgs); }
        if (replayShownCount > snapshot.size()) replayShownCount = snapshot.size();
        // 首次/切換後 shownCount 已由 reset 設定；之後只補新載入的
        for (int i = replayShownCount; i < snapshot.size(); i++)
            chatOnMessage(snapshot.get(i));
        replayShownCount = snapshot.size();
    }

    // 每秒讀播放器 currentTime（IFrame infoDelivery，播放守護腳本已追蹤），
    // 跟隨顯示與 seek 對齊。尚未播放/未載入播放器時先顯示開頭訊息不空白。
    private void replayTick(int gen) {
        if (gen != chatGen || chatKind != LiveChat.KIND_REPLAY || !replayFollowMode)
            return;
        if (web == null) { ui.postDelayed(() -> replayTick(gen), 1000); return; }
        injectPlaybackGuardScript();
        try {
            web.evaluateJavascript(
                    "(function(){var y=window.__ailiveYt;return y?y.time:-1;})()",
                    value -> {
                        if (gen != chatGen || chatKind != LiveChat.KIND_REPLAY
                                || !replayFollowMode) return;
                        double sec = -1;
                        try { sec = Double.parseDouble(
                                value == null ? "-1" : value.trim()); }
                        catch (Exception ignored) {}
                        // 只信任播放器實際載入同一支影片時的進度；
                        // 只貼連結未播放時先顯示開頭訊息，不拿舊影片時間對齊。
                        if (sec >= 0 && chatYtId != null
                                && chatYtId.equals(playingYtId)) {
                            long nowMs = (long) (sec * 1000);
                            boolean firstKnown = !replayPlayerKnown;
                            replayPlayerKnown = true;
                            replayPlayerMs = nowMs;
                            if (firstKnown) {
                                java.util.List<LiveChat.Msg> snap;
                                synchronized (replayMsgs) {
                                    snap = new ArrayList<>(replayMsgs);
                                }
                                int target = LiveChat.countUpToOffset(snap, nowMs + 2000);
                                if (target < replayShownCount - 5
                                        || target > replayShownCount + 30) {
                                    replayResetDisplayTo(nowMs + 2000);
                                }
                            } else if (LiveChat.isSeekJump(replayLastPlayerMs, nowMs)) {
                                replayOnSeek(gen, nowMs);
                            }
                            replayLastPlayerMs = nowMs;
                            handleReplayPlayerTime();
                        } else if (!replayPlayerKnown && replayShownCount == 0
                                && !replayMsgs.isEmpty()) {
                            replayResetDisplayTo(-1);
                        }
                        chatRefreshStatus();
                        ui.postDelayed(() -> replayTick(gen), 1000);
                    });
        } catch (Exception e) {
            ui.postDelayed(() -> replayTick(gen), 1000);
        }
    }

    private void replayOnSeek(int gen, long targetMs) {
        long loadedTo = replayLoadedToMs();
        long loadedFrom;
        synchronized (replayMsgs) {
            loadedFrom = replayMsgs.isEmpty() ? -1 : replayMsgs.get(0).videoOffsetMs;
        }
        if (targetMs <= loadedTo && (loadedFrom < 0 || targetMs >= loadedFrom - 60000)) {
            replayResetDisplayTo(targetMs + 2000);
            chatSetState("聊天重播模式：已跳到影片 "
                    + LiveChat.formatVideoTime(targetMs) + " 附近的訊息。");
            return;
        }
        // 跳到已載入範圍外：用 playerSeek continuation 直接跳抓該時間窗
        if (replaySeekCont == null) {
            replayFetchPages(gen, 20, targetMs + 180000);
            replayResetDisplayTo(targetMs + 2000);
            return;
        }
        if (replayLoading) return;
        replayLoading = true;
        chatSetState("聊天重播模式：跳轉到影片 "
                + LiveChat.formatVideoTime(targetMs) + "，載入該時間附近訊息…");
        final String seekCont = replaySeekCont;
        new Thread(() -> {
            try {
                JSONObject ctx = new JSONObject().put("client", new JSONObject()
                        .put("clientName", "WEB").put("clientVersion", replayVer)
                        .put("hl", "zh-TW").put("gl", "TW"));
                JSONObject req = new JSONObject().put("context", ctx)
                        .put("continuation", seekCont)
                        .put("currentPlayerState", new JSONObject()
                                .put("playerOffsetMs", String.valueOf(targetMs)));
                String[] r = chatHttp("https://www.youtube.com/youtubei/v1/"
                        + "live_chat/get_live_chat_replay?key=" + replayKey,
                        "POST", req);
                if (gen != chatGen) return;
                if (!"200".equals(r[0]))
                    throw new Exception("get_live_chat_replay HTTP " + r[0]);
                JSONObject resp = new JSONObject(r[1]);
                java.util.List<LiveChat.Msg> msgs =
                        LiveChat.parseYouTubeActions(resp);
                synchronized (replayMsgs) { replayMsgs.clear(); replayIds.clear(); }
                for (LiveChat.Msg m : msgs) replayAppend(m);
                String seek = LiveChat.replaySeekContinuation(resp);
                if (seek != null) replaySeekCont = seek;
                replayNextCont = LiveChat.replayNextContinuation(resp);
                replayExhausted = replayNextCont == null;
                ui.post(() -> {
                    if (gen != chatGen) return;
                    replayResetDisplayTo(targetMs + 2000);
                    chatSetState("聊天重播模式：已跳到影片 "
                            + LiveChat.formatVideoTime(targetMs) + " 附近的訊息，"
                            + "跟隨播放進度同步顯示。");
                    chatRefreshStatus();
                });
            } catch (Exception e) {
                if (gen == chatGen) chatSetState("聊天重播跳轉載入失敗："
                        + (e.getMessage() == null ? "網路異常" : e.getMessage())
                        + "。下一步：按「重新連線」或切「全部載入瀏覽」。");
            } finally {
                replayLoading = false;
                if (gen == chatGen)
                    replayFetchPages(gen, 2, targetMs + 600000);
            }
        }, "chat-replay-seek").start();
    }

    // 跟隨模式：顯示到目前播放進度為止的訊息，並預載前方緩衝。
    private void handleReplayPlayerTime() {
        if (chatKind != LiveChat.KIND_REPLAY || !replayFollowMode || chatPaused)
            return;
        if (!replayPlayerKnown) {
            if (replayShownCount == 0 && !replayMsgs.isEmpty())
                replayResetDisplayTo(-1);
            return;
        }
        java.util.List<LiveChat.Msg> snapshot;
        synchronized (replayMsgs) { snapshot = new ArrayList<>(replayMsgs); }
        int target = LiveChat.countUpToOffset(snapshot, replayPlayerMs + 2000);
        if (target < replayShownCount) {
            replayResetDisplayTo(replayPlayerMs + 2000);
        } else {
            int feedTo = Math.min(target, replayShownCount + 60);
            for (int i = replayShownCount; i < feedTo; i++)
                chatOnMessage(snapshot.get(i));
            replayShownCount = feedTo;
        }
        if (!replayExhausted && replayLoadedToMs() < replayPlayerMs + 300000)
            replayFetchPages(chatGen, 3, replayPlayerMs + 600000);
    }

    private String regexGroup(String text, String pattern) {
        if (text == null) return null;
        Matcher m = Pattern.compile(pattern).matcher(text);
        return m.find() ? m.group(1) : null;
    }

    // 從觀看頁 HTML 取 ytInitialData JSON（平衡大括號掃描，不靠正則貪婪）
    private JSONObject extractYtInitialData(String html) {
        if (html == null) return null;
        int idx = html.indexOf("ytInitialData");
        if (idx < 0) return null;
        int start = html.indexOf('{', idx);
        if (start < 0) return null;
        int depth = 0;
        boolean inStr = false, esc = false;
        for (int i = start; i < html.length(); i++) {
            char c = html.charAt(i);
            if (inStr) {
                if (esc) esc = false;
                else if (c == '\\') esc = true;
                else if (c == '"') inStr = false;
            } else if (c == '"') inStr = true;
            else if (c == '{') depth++;
            else if (c == '}' && --depth == 0) {
                try {
                    return new JSONObject(html.substring(start, i + 1));
                } catch (Exception e) {
                    return null;
                }
            }
        }
        return null;
    }

    // ---------- v1.6.11 登入發言（官方 OAuth） ----------
    private void openUrl(String url) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
        } catch (Exception e) {
            toast("無法開啟瀏覽器：" + e.getMessage());
        }
    }

    private void saveOauthSettings() {
        if (fGoogleClientId == null) return;
        prefs.edit()
                .putString("googleClientId", fGoogleClientId.getText().toString().trim())
                .putString("twitchClientId", fTwitchClientId.getText().toString().trim())
                .apply();
        String secret = fGoogleClientSecret.getText().toString().trim();
        if (!secret.isEmpty()) securePut("googleClientSecret", secret);
        refreshOauthUi();
    }

    private void refreshOauthUi() {
        if (fGoogleClientId == null || prefs == null) return;
        if (fGoogleClientId.getText().toString().isEmpty())
            fGoogleClientId.setText(prefs.getString("googleClientId", ""));
        if (fTwitchClientId.getText().toString().isEmpty())
            fTwitchClientId.setText(prefs.getString("twitchClientId", ""));
        if (fGoogleClientSecret.getText().toString().isEmpty()) {
            String sec = secureGet("googleClientSecret");
            if (sec != null) fGoogleClientSecret.setText(sec);
        }
        String g = tokenState("google"), t = tokenState("twitch");
        String text = "Google/YouTube："
                + (prefs.getString("googleClientId", "").isEmpty()
                        ? "未填 Client ID，不能登入發言" : g)
                + "\nTwitch："
                + (prefs.getString("twitchClientId", "").isEmpty()
                        ? "未填 Client ID，不能登入發言" : t);
        if (oauthStatus != null) oauthStatus.setText(text);
        refreshChatAuthStatus();
    }

    private String tokenState(String platform) {
        JSONObject tok = loadToken(platform);
        if (tok == null) return "未登入";
        long exp = tok.optLong("expiresAt", 0);
        String account = prefs.getString("account_" + platform, "");
        return "已登入" + (account.isEmpty() ? "" : "（帳號 " + account + "）")
                + "（token " + ChatAuth.mask(tok.optString("access", ""))
                + (exp > System.currentTimeMillis() ? "，有效中" : "，已過期將自動刷新")
                + "）";
    }

    // 目前連結對應的發言平台：google / twitch / null
    private String chatSendPlatform() {
        String url = currentUrl.isEmpty()
                ? (urlInput == null ? "" : urlInput.getText().toString()) : currentUrl;
        if (LiveChat.youtubeId(url) != null) return "google";
        if (LiveChat.twitchChannel(url) != null) return "twitch";
        return null;
    }

    private boolean chatAuthConfigured(String platform) {
        if ("google".equals(platform))
            return !prefs.getString("googleClientId", "").isEmpty()
                    && secureGet("googleClientSecret") != null;
        if ("twitch".equals(platform))
            return !prefs.getString("twitchClientId", "").isEmpty();
        return false;
    }

    private boolean chatAuthLoggedIn(String platform) {
        return platform != null && loadToken(platform) != null;
    }

    private void refreshChatAuthStatus() {
        if (chatAuthStatus == null || prefs == null) return;
        String platform = chatSendPlatform();
        String s;
        String setupText = null;
        String sendText = "送出";
        String hint = "輸入要發送的聊天訊息";
        if (chatKind == LiveChat.KIND_REPLAY) {
            s = "發言：聊天重播不能發言（直播已結束），只能看重播訊息與翻譯。";
        } else if (chatKind == LiveChat.KIND_NONE) {
            s = "";
        } else if ("google".equals(platform)) {
            if (!chatAuthConfigured(platform)) {
                s = "發言（免登入）：輸入中文→按「複製並開啟官方 App」→"
                        + "在 YouTube App 聊天室貼上送出，不用設定。"
                        + "想在 App 內直接送出，再做進階登入設定（免費，約 5～10 分鐘）。";
                setupText = "進階：設定登入直接發言（Google／YouTube 逐步引導）";
                sendText = "複製並開啟 App";
                hint = "輸入中文，譯好複製到官方 App 貼上";
            } else if (!chatAuthLoggedIn(platform)) {
                s = "發言：YouTube 已設定，尚未登入。按下方登入後即可發言。";
                setupText = "登入 Google／YouTube 發言";
                sendText = "登入後送出";
                hint = "登入後可發言";
            } else {
                s = "發言：YouTube " + tokenState("google") + "，可直接送出。";
                setupText = "登入設定／測試連線（Google）";
            }
        } else if ("twitch".equals(platform)) {
            if (!chatAuthConfigured(platform)) {
                s = "發言（免登入）：輸入中文→按「複製並開啟官方 App」→"
                        + "在 Twitch App 聊天室貼上送出，不用設定。"
                        + "想在 App 內直接送出，再做進階登入設定（免費，約 3 分鐘）。";
                setupText = "進階：設定登入直接發言（Twitch 逐步引導）";
                sendText = "複製並開啟 App";
                hint = "輸入中文，譯好複製到官方 App 貼上";
            } else if (!chatAuthLoggedIn(platform)) {
                s = "發言：Twitch 已設定，尚未登入。按下方登入後即可發言。";
                setupText = "登入 Twitch 發言";
                sendText = "登入後送出";
                hint = "登入後可發言";
            } else {
                s = "發言：Twitch " + tokenState("twitch") + "，可直接送出。";
                setupText = "登入設定／測試連線（Twitch）";
            }
        } else {
            s = "發言：貼上 YouTube／Twitch 直播連結後，免登入複製貼上即可發言；"
                    + "登入直接發言是進階選項（讀聊天不用設定）。";
            setupText = "進階：設定登入直接發言（Google／Twitch 逐步引導）";
            sendText = "設定登入";
            hint = "貼上直播連結並登入後可發言";
        }
        final String fs = s, fSetup = setupText, fSend = sendText, fHint = hint;
        ui.post(() -> {
            if (chatAuthStatus != null) chatAuthStatus.setText(fs);
            if (chatSetupBtn != null) {
                chatSetupBtn.setVisibility(fSetup == null ? View.GONE : View.VISIBLE);
                if (fSetup != null) chatSetupBtn.setText(fSetup);
            }
            if (chatSendBtn != null) chatSendBtn.setText(fSend);
            if (chatSendInput != null) chatSendInput.setHint(fHint);
        });
    }

    // 發言框旁的設定入口：已設定未登入直接登入（即時回饋，不繞精靈）；
    // 未設定開引導精靈；已登入開精靈最後一步測試/登出；無平台先選。
    private void openChatAuthSetup() {
        String platform = chatSendPlatform();
        if (platform != null) {
            if (chatAuthConfigured(platform)
                    && !chatAuthLoggedIn(platform)) {
                if ("google".equals(platform)) googleLogin();
                else twitchLogin();
                return;
            }
            openChatAuthWizard(platform);
            return;
        }
        new AlertDialog.Builder(this)
                .setTitle("設定登入發言")
                .setMessage("直接發言需自建 Client ID，選平台照引導完成。")
                .setPositiveButton("Google／YouTube", (d, w) -> openChatAuthWizard("google"))
                .setNegativeButton("Twitch", (d, w) -> openChatAuthWizard("twitch"))
                .setNeutralButton("取消", null)
                .show();
    }

    // Keystore AES-GCM 加密保存（token 與 Google client secret）
    private javax.crypto.SecretKey oauthKey() throws Exception {
        java.security.KeyStore ks = java.security.KeyStore.getInstance("AndroidKeyStore");
        ks.load(null);
        java.security.KeyStore.Entry e = ks.getEntry("ailivetranslate_oauth", null);
        if (e instanceof java.security.KeyStore.SecretKeyEntry)
            return ((java.security.KeyStore.SecretKeyEntry) e).getSecretKey();
        javax.crypto.KeyGenerator kg = javax.crypto.KeyGenerator.getInstance(
                android.security.keystore.KeyProperties.KEY_ALGORITHM_AES,
                "AndroidKeyStore");
        kg.init(new android.security.keystore.KeyGenParameterSpec.Builder(
                "ailivetranslate_oauth",
                android.security.keystore.KeyProperties.PURPOSE_ENCRYPT
                        | android.security.keystore.KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(android.security.keystore.KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(
                        android.security.keystore.KeyProperties.ENCRYPTION_PADDING_NONE)
                .build());
        return kg.generateKey();
    }

    private void securePut(String name, String value) {
        try {
            javax.crypto.Cipher c = javax.crypto.Cipher.getInstance("AES/GCM/NoPadding");
            c.init(javax.crypto.Cipher.ENCRYPT_MODE, oauthKey());
            byte[] iv = c.getIV();
            byte[] enc = c.doFinal(value.getBytes(StandardCharsets.UTF_8));
            byte[] all = new byte[iv.length + enc.length];
            System.arraycopy(iv, 0, all, 0, iv.length);
            System.arraycopy(enc, 0, all, iv.length, enc.length);
            prefs.edit().putString("secure_" + name,
                    Base64.encodeToString(all, Base64.NO_WRAP)).apply();
        } catch (Exception e) {
            toast("安全保存失敗：" + e.getMessage());
        }
    }

    private String secureGet(String name) {
        try {
            String b64 = prefs.getString("secure_" + name, "");
            if (b64.isEmpty()) return null;
            byte[] all = Base64.decode(b64, Base64.NO_WRAP);
            byte[] iv = java.util.Arrays.copyOfRange(all, 0, 12);
            javax.crypto.Cipher c = javax.crypto.Cipher.getInstance("AES/GCM/NoPadding");
            c.init(javax.crypto.Cipher.DECRYPT_MODE, oauthKey(),
                    new javax.crypto.spec.GCMParameterSpec(128, iv));
            return new String(c.doFinal(all, 12, all.length - 12),
                    StandardCharsets.UTF_8);
        } catch (Exception e) {
            return null;
        }
    }

    private void saveToken(String platform, JSONObject resp, String oldRefresh) {
        try {
            JSONObject tok = new JSONObject()
                    .put("access", resp.optString("access_token", ""))
                    .put("refresh", resp.optString("refresh_token",
                            oldRefresh == null ? "" : oldRefresh))
                    .put("expiresAt", System.currentTimeMillis()
                            + resp.optLong("expires_in", 3600) * 1000L);
            securePut("token_" + platform, tok.toString());
        } catch (Exception ignored) {}
    }

    private JSONObject loadToken(String platform) {
        String raw = secureGet("token_" + platform);
        if (raw == null) return null;
        try {
            JSONObject tok = new JSONObject(raw);
            return tok.optString("access", "").isEmpty() ? null : tok;
        } catch (Exception e) {
            return null;
        }
    }

    private void logoutPlatform(String platform) {
        prefs.edit().remove("secure_token_" + platform)
                .remove("account_" + platform).apply();
        toast(("google".equals(platform) ? "Google" : "Twitch") + " 已登出，token 已清除");
        refreshOauthUi();
    }

    private String[] httpForm(String url, String formBody) throws Exception {
        HttpURLConnection c = open(url, "POST", 20000);
        c.setRequestProperty("Content-Type", "application/x-www-form-urlencoded");
        c.setRequestProperty("Accept", "application/json");
        try (OutputStream os = c.getOutputStream()) {
            os.write(formBody.getBytes(StandardCharsets.UTF_8));
        }
        return readHttp(c);
    }

    private String[] httpJson(String url, String method, JSONObject body,
                              String bearer, String clientId) throws Exception {
        HttpURLConnection c = open(url, method, 20000);
        c.setRequestProperty("Accept", "application/json");
        if (bearer != null) c.setRequestProperty("Authorization", "Bearer " + bearer);
        if (clientId != null) c.setRequestProperty("Client-Id", clientId);
        if (body != null) {
            c.setRequestProperty("Content-Type", "application/json");
            try (OutputStream os = c.getOutputStream()) {
                os.write(body.toString().getBytes(StandardCharsets.UTF_8));
            }
        }
        return readHttp(c);
    }

    private String[] readHttp(HttpURLConnection c) throws Exception {
        int code = c.getResponseCode();
        InputStream in = code >= 200 && code < 300
                ? c.getInputStream() : c.getErrorStream();
        String text = "";
        if (in != null) {
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] b = new byte[16384];
            int n;
            while ((n = in.read(b)) > 0) o.write(b, 0, n);
            text = new String(o.toByteArray(), StandardCharsets.UTF_8);
        }
        return new String[]{String.valueOf(code), text};
    }

    // ---------- v1.6.12 登入發言逐步引導精靈 ----------
    // 一般用戶不知道 Client ID 是什麼：一步一畫面、白話說明、每步有
    // 開啟主控台按鈕與要填的值一鍵複製、完成打勾、最後登入＋測試連線。
    // Google 與 Twitch 分開引導；不內建共用 Client ID 冒充已設定
    // （共用 ID 會被濫用/配額共用且違反平台政策，必須用自己的免費用戶端）。
    private static final class WizardStep {
        final String title, body, openLabel, openUrl;
        final String[][] copies; // [標籤, 值]
        final int input; // 0 無 1 Google ID+Secret 2 Twitch ID 3 登入+測試
        WizardStep(String title, String body, String openLabel, String openUrl,
                   String[][] copies, int input) {
            this.title = title; this.body = body;
            this.openLabel = openLabel; this.openUrl = openUrl;
            this.copies = copies; this.input = input;
        }
    }

    private String wizardPlatform = "google";
    private int wizardStepIdx = 0;
    private AlertDialog wizardDialog;

    private java.util.List<WizardStep> wizardSteps(String platform) {
        java.util.List<WizardStep> steps = new ArrayList<>();
        if ("google".equals(platform)) {
            steps.add(new WizardStep("為什麼要自己設定？",
                    "直接發言需自己的 Client ID（免費，約 5～10 分鐘，做一次）。不想設定可用免登入複製貼上。",
                    "開啟 Google Cloud Console",
                    "https://console.cloud.google.com/",
                    new String[][]{}, 0));
            steps.add(new WizardStep("建立一個專案",
                    "1. 開建立專案頁。\n2. 貼專案名稱。\n3. 按建立並確認選中新專案。",
                    "開啟建立專案頁",
                    "https://console.cloud.google.com/projectcreate",
                    new String[][]{{"專案名稱", "AITranslator Chat"}}, 0));
            steps.add(new WizardStep("啟用 YouTube Data API v3",
                    "確認專案後按「啟用」。",
                    "開啟 YouTube Data API v3 頁",
                    "https://console.cloud.google.com/apis/library/youtube.googleapis.com",
                    new String[][]{}, 0));
            steps.add(new WizardStep("OAuth 同意畫面",
                    "1. User Type 選外部。\n2. 貼應用程式名稱、填你的信箱。\n3. Scopes 跳過。\n4. 測試使用者加入你自己（重要）。\n5. 儲存。",
                    "開啟 OAuth 同意畫面設定",
                    "https://console.cloud.google.com/apis/credentials/consent",
                    new String[][]{
                            {"應用程式名稱", "愛翻譯聊天發言"},
                            {"權限 scope（核對用）", ChatAuth.GOOGLE_SCOPE}}, 0));
            steps.add(new WizardStep("建立用戶端 ID",
                    "建立憑證→OAuth 用戶端 ID→類型選桌面應用程式→貼名稱建立。下一步貼回 ID/Secret。",
                    "開啟憑證頁",
                    "https://console.cloud.google.com/apis/credentials",
                    new String[][]{
                            {"用戶端名稱", "愛翻譯聊天發言"},
                            {"redirect（核對用，桌面類型不用填）", ChatAuth.GOOGLE_REDIRECT}}, 0));
            steps.add(new WizardStep("貼回 ID 與 Secret",
                    "貼上 ID 與 Secret 按儲存（只存本機，勿外傳）。",
                    null, null, new String[][]{}, 1));
            steps.add(new WizardStep("登入＋測試連線",
                    "登入授權後回 App，按測試連線。",
                    null, null, new String[][]{}, 3));
        } else {
            steps.add(new WizardStep("為什麼要自己設定？",
                    "直接發言需自己的 Client ID（免費，約 3 分鐘）。不想設定可用免登入複製貼上。",
                    "開啟 Twitch 開發者主控台",
                    "https://dev.twitch.tv/console/apps",
                    new String[][]{}, 0));
            steps.add(new WizardStep("註冊一個應用程式",
                    "1. 貼名稱與重新導向 URL。\n2. 類別選 Chat Bot。\n3. 建立。",
                    "開啟註冊應用程式頁",
                    "https://dev.twitch.tv/console/apps/register",
                    new String[][]{
                            {"應用程式名稱", "愛翻譯聊天發言"},
                            {"OAuth 重新導向 URL", "http://localhost"}}, 0));
            steps.add(new WizardStep("複製 Client ID",
                    "複製 Client ID（不需 Secret）。",
                    "開啟應用程式清單",
                    "https://dev.twitch.tv/console/apps",
                    new String[][]{{"權限 scope（核對用）", ChatAuth.TWITCH_SCOPE}}, 0));
            steps.add(new WizardStep("把 Client ID 貼回來",
                    "貼上 Client ID 按儲存（只存本機）。",
                    null, null, new String[][]{}, 2));
            steps.add(new WizardStep("登入＋測試連線",
                    "登入輸入代碼授權後，按測試連線。",
                    null, null, new String[][]{}, 3));
        }
        return steps;
    }

    private void copyToClipboard(String label, String value) {
        ClipboardManager cm = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
        if (cm != null) cm.setPrimaryClip(ClipData.newPlainText(label, value));
        toast("已複製" + label + "：" + value);
    }

    private void openChatAuthWizard(String platform) {
        wizardPlatform = platform;
        java.util.List<WizardStep> steps = wizardSteps(platform);
        int saved = prefs.getInt("wizard_" + platform + "_step", 0);
        // 已設定好就直接跳到登入+測試那步，不重跑前面；
        // Google 只填了 ID 缺 Secret 時跳到貼回欄位那步。
        if (chatAuthConfigured(platform)) saved = steps.size() - 1;
        else if ("google".equals(platform)
                && !prefs.getString("googleClientId", "").isEmpty()) saved = 5;
        wizardStepIdx = Math.max(0, Math.min(saved, steps.size() - 1));
        if (wizardDialog != null && wizardDialog.isShowing()) wizardDialog.dismiss();
        wizardDialog = new AlertDialog.Builder(this).create();
        wizardDialog.setCanceledOnTouchOutside(false);
        renderWizardStep();
        wizardDialog.show();
    }

    private void renderWizardStep() {
        if (wizardDialog == null) return;
        java.util.List<WizardStep> steps = wizardSteps(wizardPlatform);
        WizardStep step = steps.get(wizardStepIdx);
        boolean last = wizardStepIdx == steps.size() - 1;
        prefs.edit().putInt("wizard_" + wizardPlatform + "_step", wizardStepIdx).apply();

        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setBackgroundColor(C_BG);
        box.setPadding(dp(18), dp(14), dp(18), dp(14));

        TextView progress = infoText();
        progress.setText(("google".equals(wizardPlatform)
                ? "Google／YouTube 登入發言設定" : "Twitch 登入發言設定")
                + "　第 " + (wizardStepIdx + 1) + " / " + steps.size() + " 步");
        box.addView(progress);
        TextView title = new TextView(this);
        title.setText(step.title);
        title.setTextSize(18); title.setTextColor(C_TEXT);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setPadding(0, dp(4), 0, dp(6));
        box.addView(title);
        TextView body = new TextView(this);
        body.setText(step.body);
        body.setTextSize(14); body.setTextColor(C_TEXT);
        body.setLineSpacing(0, 1.35f);
        box.addView(body);

        if (step.openUrl != null) {
            Button open = btn(step.openLabel);
            stylePrimary(open);
            open.setOnClickListener(v -> openUrl(step.openUrl));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.topMargin = dp(12); open.setLayoutParams(lp);
            box.addView(open);
        }
        for (String[] copy : step.copies) {
            TextView label = infoText();
            label.setText(copy[0] + "：");
            box.addView(label);
            LinearLayout row = new LinearLayout(this);
            row.setGravity(Gravity.CENTER_VERTICAL);
            TextView value = new TextView(this);
            value.setText(copy[1]);
            value.setTextSize(13); value.setTextColor(C_TEXT);
            value.setTextIsSelectable(true);
            value.setBackground(rounded(C_CARD, 10, C_STROKE, 1));
            value.setPadding(dp(10), dp(10), dp(10), dp(10));
            value.setLayoutParams(new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
            Button copyBtn = btn("複製");
            copyBtn.setMinWidth(dp(72));
            LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            clp.setMarginStart(dp(8)); copyBtn.setLayoutParams(clp);
            final String cl = copy[0], cv = copy[1];
            copyBtn.setOnClickListener(v -> copyToClipboard(cl, cv));
            row.addView(value); row.addView(copyBtn);
            box.addView(row);
        }

        CheckBox doneBox = new CheckBox(this);
        doneBox.setText(last ? "我完成了（登入並測試成功）" : "我完成了這一步");
        doneBox.setTextColor(C_TEXT); doneBox.setTextSize(15);
        doneBox.setButtonTintList(ColorStateList.valueOf(C_ACCENT));
        doneBox.setMinHeight(dp(52));
        boolean doneSaved = prefs.getBoolean(
                "wizard_" + wizardPlatform + "_done_" + wizardStepIdx, false);
        if (step.input == 1 || step.input == 2)
            doneSaved = doneSaved || chatAuthConfigured(wizardPlatform);
        if (step.input == 3)
            doneSaved = doneSaved || chatAuthLoggedIn(wizardPlatform);
        doneBox.setChecked(doneSaved);

        if (step.input == 1) {
            EditText idField = field("貼上 Google Client ID", false);
            idField.setText(prefs.getString("googleClientId", ""));
            EditText secretField = field("貼上 Google Client Secret（遮罩）", true);
            String sec = secureGet("googleClientSecret");
            if (sec != null) secretField.setText(sec);
            box.addView(idField); box.addView(secretField);
            TextView warn = infoText(); box.addView(warn);
            Button save = btn("儲存 Client ID 與 Secret");
            stylePrimary(save);
            save.setOnClickListener(v -> {
                String id = idField.getText().toString().trim();
                String secret = secretField.getText().toString().trim();
                if (id.isEmpty() || secret.isEmpty()) {
                    warn.setText("⚠ 兩個欄位都要填：Client ID 與 Client Secret "
                            + "都在建立用戶端後顯示的畫面裡。");
                    return;
                }
                prefs.edit().putString("googleClientId", id).apply();
                securePut("googleClientSecret", secret);
                if (fGoogleClientId != null) fGoogleClientId.setText(id);
                if (fGoogleClientSecret != null) fGoogleClientSecret.setText(secret);
                warn.setText(id.endsWith(".apps.googleusercontent.com")
                        ? "✓ 已儲存。格式看起來正確，按下一步登入測試。"
                        : "已儲存，但 Client ID 通常以 .apps.googleusercontent.com "
                                + "結尾，請核對是否貼錯欄位。");
                doneBox.setChecked(true);
                refreshOauthUi();
            });
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.topMargin = dp(10); save.setLayoutParams(lp);
            box.addView(save);
        } else if (step.input == 2) {
            EditText idField = field("貼上 Twitch Client ID", false);
            idField.setText(prefs.getString("twitchClientId", ""));
            box.addView(idField);
            TextView warn = infoText(); box.addView(warn);
            Button save = btn("儲存 Client ID");
            stylePrimary(save);
            save.setOnClickListener(v -> {
                String id = idField.getText().toString().trim();
                if (id.isEmpty()) {
                    warn.setText("⚠ 先貼上 Client ID（應用程式管理頁的那串英數字）。");
                    return;
                }
                prefs.edit().putString("twitchClientId", id).apply();
                if (fTwitchClientId != null) fTwitchClientId.setText(id);
                warn.setText(id.matches("[A-Za-z0-9]{20,40}")
                        ? "✓ 已儲存。格式看起來正確，按下一步登入測試。"
                        : "已儲存，但 Client ID 通常是約 30 個英數字，請核對。");
                doneBox.setChecked(true);
                refreshOauthUi();
            });
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.topMargin = dp(10); save.setLayoutParams(lp);
            box.addView(save);
        } else if (step.input == 3) {
            TextView result = infoText(); result.setTextColor(C_TEXT);
            result.setText(chatAuthLoggedIn(wizardPlatform)
                    ? "目前狀態：已登入。按測試連線確認有效。"
                    : "目前狀態：尚未登入。");
            Button login = btn("google".equals(wizardPlatform)
                    ? "登入 Google／YouTube" : "登入 Twitch");
            stylePrimary(login);
            login.setOnClickListener(v -> {
                result.setText("登入處理中…（下方/彈窗會顯示進度，"
                        + "授權完成回到 App 後按「測試連線」）");
                if ("google".equals(wizardPlatform)) googleLogin();
                else twitchLogin();
            });
            Button test = btn("測試連線");
            test.setOnClickListener(v -> testChatAuth(wizardPlatform, result, doneBox));
            Button logout = btn("登出（清除 token）");
            logout.setVisibility(chatAuthLoggedIn(wizardPlatform)
                    ? View.VISIBLE : View.GONE);
            logout.setOnClickListener(v -> {
                logoutPlatform(wizardPlatform);
                result.setText("已登出，token 已清除。");
                logout.setVisibility(View.GONE);
            });
            for (Button b : new Button[]{login, test, logout}) {
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT,
                        ViewGroup.LayoutParams.WRAP_CONTENT);
                lp.topMargin = dp(10); b.setLayoutParams(lp);
                box.addView(b);
            }
            box.addView(result);
        }

        box.addView(doneBox);
        LinearLayout nav = new LinearLayout(this);
        Button prev = btn("上一步");
        prev.setEnabled(wizardStepIdx > 0);
        prev.setOnClickListener(v -> {
            if (wizardStepIdx > 0) { wizardStepIdx--; renderWizardStep(); }
        });
        Button close = btn("關閉（下次接續）");
        close.setOnClickListener(v -> wizardDialog.dismiss());
        Button next = btn(last ? "完成" : "下一步");
        stylePrimary(next);
        next.setEnabled(doneBox.isChecked());
        doneBox.setOnCheckedChangeListener((b, checked) -> {
            prefs.edit().putBoolean("wizard_" + wizardPlatform
                    + "_done_" + wizardStepIdx, checked).apply();
            next.setEnabled(checked);
        });
        next.setOnClickListener(v -> {
            if (last) {
                prefs.edit().putInt("wizard_" + wizardPlatform + "_step", 0).apply();
                wizardDialog.dismiss();
                refreshOauthUi();
                toast(chatAuthLoggedIn(wizardPlatform)
                        ? "設定完成，現在可在聊天面板直接發言"
                        : "引導完成；登入後即可直接發言，免登入複製貼上也可先用");
            } else {
                wizardStepIdx++;
                renderWizardStep();
            }
        });
        for (Button b : new Button[]{prev, close, next}) {
            b.setMinWidth(0);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(10); b.setLayoutParams(lp);
            nav.addView(b);
        }
        box.addView(nav);

        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(C_BG);
        scroll.addView(box);
        wizardDialog.setContentView(scroll);
    }

    // 測試連線：驗證 token 有效與權限（不送訊息、不耗發言配額）。
    private void testChatAuth(String platform, TextView result, CheckBox doneBox) {
        result.setText("測試連線中…");
        new Thread(() -> {
            String msg;
            boolean ok = false;
            try {
                String token = validAccessToken(platform);
                if (token == null) {
                    msg = "尚未登入：先按上方登入按鈕授權，再測試連線。";
                } else if ("google".equals(platform)) {
                    String[] r = httpJson("https://oauth2.googleapis.com/tokeninfo"
                            + "?access_token=" + URLEncoder.encode(token, "UTF-8"),
                            "GET", null, null, null);
                    if ("200".equals(r[0])) {
                        JSONObject o = new JSONObject(r[1]);
                        boolean scopeOk = o.optString("scope", "")
                                .contains("youtube.force-ssl");
                        ok = scopeOk;
                        msg = scopeOk
                                ? "✓ 連線成功：Google 登入有效，權限包含送聊天訊息"
                                        + "（約 " + o.optLong("expires_in", 0)
                                        + " 秒後過期，App 會自動刷新）。"
                                : "登入有效但權限缺少送聊天訊息，請重新登入授權。";
                    } else {
                        msg = "測試失敗（HTTP " + r[0] + "）：登入可能已過期，"
                                + "請重新登入。";
                    }
                } else {
                    HttpURLConnection c = open(
                            "https://id.twitch.tv/oauth2/validate", "GET", 20000);
                    c.setRequestProperty("Authorization", "OAuth " + token);
                    String[] r = readHttp(c);
                    if ("200".equals(r[0])) {
                        JSONObject o = new JSONObject(r[1]);
                        ok = true;
                        msg = "✓ 連線成功：Twitch 登入有效（帳號 "
                                + o.optString("login", "") + "），可送聊天訊息。";
                    } else {
                        msg = "測試失敗（HTTP " + r[0] + "）：登入可能已過期，"
                                + "請重新登入。";
                    }
                }
            } catch (Exception e) {
                msg = "測試連線失敗：" + e.getMessage()
                        + "。確認網路後再試，或重新登入。";
            }
            final String fmsg = msg;
            final boolean fok = ok;
            ui.post(() -> {
                result.setText(fmsg);
                if (fok && doneBox != null) doneBox.setChecked(true);
                refreshChatAuthStatus();
            });
        }, "chat-auth-test").start();
    }

    // v1.6.23 登入即時回饋：狀態同時寫 oauthStatus＋chatAuthStatus＋
    // toast/對話框。舊版失敗只寫進階設定裡的 oauthStatus（常被收合或
    // 被精靈對話框遮住），Twitch 按下後網路回應前完全無回饋，Google
    // 重複按撞 loopback 埠占用也只寫隱藏狀態＝使用者看起來「沒反應」。
    private void setLoginStatus(String text) {
        ui.post(() -> {
            if (oauthStatus != null) oauthStatus.setText(text);
            if (chatAuthStatus != null) chatAuthStatus.setText(text);
        });
    }

    private void showLoginError(String platform, String rawError) {
        String msg = ChatAuth.friendlyLoginError(platform, rawError);
        setLoginStatus(msg);
        ui.post(() -> {
            if (isFinishing()) return;
            new AlertDialog.Builder(this)
                    .setTitle(("google".equals(platform)
                            ? "Google／YouTube" : "Twitch") + " 登入未完成")
                    .setMessage(msg)
                    .setPositiveButton("重新登入", (d, w) -> {
                        if ("google".equals(platform)) googleLogin();
                        else twitchLogin();
                    })
                    .setNeutralButton("開啟引導精靈",
                            (d, w) -> openChatAuthWizard(platform))
                    .setNegativeButton("先用免登入複製貼上", (d, w) ->
                            toast("免登入路徑：發言框輸入中文→"
                                    + "「複製並開啟官方 App」貼上送出"))
                    .show();
        });
    }

    private void showLoginBadFormat(String platform) {
        String msg = ChatAuth.loginBadFormatText(platform);
        setLoginStatus(msg);
        new AlertDialog.Builder(this)
                .setTitle("Client ID 格式可能不對")
                .setMessage(msg + "\n\n仍要試著登入，或先開引導精靈核對？")
                .setPositiveButton("去修正（引導精靈）",
                        (d, w) -> openChatAuthWizard(platform))
                .setNeutralButton("仍要登入", (d, w) -> {
                    if ("google".equals(platform)) googleLoginForced();
                    else twitchLoginForced();
                })
                .setNegativeButton("取消", null)
                .show();
    }

    // 登入成功後 best-effort 取帳號名稱顯示（失敗不影響登入狀態）
    private void fetchAccountName(String platform) {
        new Thread(() -> {
            try {
                String token = validAccessToken(platform);
                if (token == null) return;
                String name = "";
                if ("twitch".equals(platform)) {
                    HttpURLConnection c = open(
                            "https://id.twitch.tv/oauth2/validate", "GET", 15000);
                    c.setRequestProperty("Authorization", "OAuth " + token);
                    String[] r = readHttp(c);
                    if ("200".equals(r[0]))
                        name = new JSONObject(r[1]).optString("login", "");
                } else {
                    String[] r = httpJson(
                            "https://www.googleapis.com/youtube/v3/channels"
                                    + "?part=snippet&mine=true",
                            "GET", null, token, null);
                    if ("200".equals(r[0])) {
                        JSONArray items = new JSONObject(r[1])
                                .optJSONArray("items");
                        if (items != null && items.length() > 0) {
                            JSONObject sn = items.optJSONObject(0) == null
                                    ? null : items.optJSONObject(0)
                                            .optJSONObject("snippet");
                            if (sn != null) name = sn.optString("title", "");
                        }
                    }
                }
                if (!name.isEmpty()) {
                    prefs.edit().putString("account_" + platform, name).apply();
                    ui.post(this::refreshOauthUi);
                }
            } catch (Exception ignored) {}
        }, "account-name").start();
    }

    // Google 登入：loopback + PKCE，系統瀏覽器授權（不用 WebView）
    private void googleLogin() {
        saveOauthSettings();
        String clientId = prefs.getString("googleClientId", "");
        String secret = secureGet("googleClientSecret");
        int decision = ChatAuth.loginDecision("google", clientId,
                secret != null && !secret.isEmpty(), googleLoginInProgress);
        if (decision == ChatAuth.LOGIN_IN_PROGRESS) {
            toast("Google 登入進行中：已開啟瀏覽器授權，"
                    + "完成後會自動回到 App");
            setLoginStatus("Google 登入進行中：等待瀏覽器授權完成…"
                    + "（沒看到授權頁可按下方重開）");
            new AlertDialog.Builder(this)
                    .setTitle("Google 登入進行中")
                    .setMessage("已開啟瀏覽器授權，等待你完成授權後"
                            + "自動回到 App。沒看到授權頁可重新開啟；"
                            + "不想登入可取消本次。")
                    .setPositiveButton("重新開啟授權頁",
                            (d, w) -> openUrl(googleLoginUrl))
                    .setNeutralButton("取消本次登入", (d, w) -> {
                        googleLoginInProgress = false;
                        try {
                            if (googleLoginServer != null)
                                googleLoginServer.close();
                        } catch (Exception ignored) {}
                        toast("已取消本次 Google 登入");
                    })
                    .setNegativeButton("繼續等待", null)
                    .show();
            return;
        }
        if (decision == ChatAuth.LOGIN_NEED_SETUP) {
            toast("尚未設定 Client ID，開啟逐步引導（7 步）");
            setLoginStatus("尚未設定 Google Client ID/Secret："
                    + "已開啟逐步引導精靈，照步驟建立自己的免費用戶端；"
                    + "不想設定可用免登入複製貼上發言。");
            openChatAuthWizard("google");
            return;
        }
        if (decision == ChatAuth.LOGIN_BAD_FORMAT) {
            showLoginBadFormat("google");
            return;
        }
        googleLoginForced();
    }

    private void googleLoginForced() {
        String clientId = prefs.getString("googleClientId", "");
        String secret = secureGet("googleClientSecret");
        if (clientId.isEmpty() || secret == null || secret.isEmpty()) {
            openChatAuthWizard("google");
            return;
        }
        googleLoginInProgress = true;
        String verifier = ChatAuth.newCodeVerifier();
        String state = ChatAuth.newState();
        String url = ChatAuth.googleAuthUrl(clientId,
                ChatAuth.codeChallenge(verifier), state);
        googleLoginUrl = url;
        toast("開啟瀏覽器授權 Google…");
        setLoginStatus("已開啟瀏覽器授權 Google，授權後會自動回到 App "
                + "完成登入…（取消授權會在此顯示原因）");
        new Thread(() -> {
            try (java.net.ServerSocket server =
                         new java.net.ServerSocket(ChatAuth.LOOPBACK_PORT)) {
                googleLoginServer = server;
                server.setSoTimeout(300000);
                ui.post(() -> openUrl(url));
                try (java.net.Socket sock = server.accept()) {
                    java.io.BufferedReader br = new java.io.BufferedReader(
                            new java.io.InputStreamReader(sock.getInputStream(),
                                    StandardCharsets.UTF_8));
                    String line = br.readLine();
                    String[] parsed = ChatAuth.parseLoopbackRequest(line);
                    String html = "<html><body><h3>授權完成，請回到愛翻譯 App</h3>"
                            + "</body></html>";
                    OutputStream os = sock.getOutputStream();
                    os.write(("HTTP/1.1 200 OK\r\nContent-Type: text/html; "
                            + "charset=utf-8\r\nContent-Length: "
                            + html.getBytes(StandardCharsets.UTF_8).length
                            + "\r\n\r\n" + html).getBytes(StandardCharsets.UTF_8));
                    os.flush();
                    if (parsed == null || !parsed[2].isEmpty()
                            || parsed[0].isEmpty() || !state.equals(parsed[1]))
                        throw new Exception("授權被取消或 state 不符（"
                                + (parsed == null ? "無回應" : parsed[2]) + "）");
                    String[] r = httpForm("https://oauth2.googleapis.com/token",
                            ChatAuth.googleTokenBody(clientId, secret,
                                    parsed[0], verifier));
                    if (!"200".equals(r[0]))
                        throw new Exception(ChatAuth.classifySendError(
                                "Google", Integer.parseInt(r[0]), r[1]));
                    saveToken("google", new JSONObject(r[1]), null);
                    ui.post(() -> {
                        toast("Google/YouTube 登入成功");
                        setLoginStatus("Google/YouTube 登入成功，"
                                + "現在可在聊天面板直接發言。");
                        refreshOauthUi();
                    });
                    fetchAccountName("google");
                }
            } catch (Exception e) {
                if (googleLoginInProgress)
                    showLoginError("google", e.getMessage());
            } finally {
                googleLoginInProgress = false;
                googleLoginServer = null;
            }
        }, "oauth-google").start();
    }

    // Twitch 登入：官方 device code flow
    private void twitchLogin() {
        saveOauthSettings();
        String clientId = prefs.getString("twitchClientId", "");
        int decision = ChatAuth.loginDecision("twitch", clientId, true,
                twitchLoginInProgress);
        if (decision == ChatAuth.LOGIN_IN_PROGRESS) {
            toast("Twitch 登入進行中：代碼已顯示，"
                    + "在 twitch.tv/activate 輸入後自動完成");
            return;
        }
        if (decision == ChatAuth.LOGIN_NEED_SETUP) {
            toast("尚未設定 Client ID，開啟逐步引導（5 步）");
            setLoginStatus("尚未設定 Twitch Client ID："
                    + "已開啟逐步引導精靈，照步驟建立自己的免費用戶端；"
                    + "不想設定可用免登入複製貼上發言。");
            openChatAuthWizard("twitch");
            return;
        }
        if (decision == ChatAuth.LOGIN_BAD_FORMAT) {
            showLoginBadFormat("twitch");
            return;
        }
        twitchLoginForced();
    }

    private void twitchLoginForced() {
        String clientId = prefs.getString("twitchClientId", "");
        if (clientId.isEmpty()) { openChatAuthWizard("twitch"); return; }
        twitchLoginInProgress = true;
        toast("向 Twitch 取得登入代碼中…");
        setLoginStatus("Twitch 登入進行中：取得裝置代碼中…");
        new Thread(() -> {
            try {
                String[] r = httpForm("https://id.twitch.tv/oauth2/device",
                        ChatAuth.twitchDeviceBody(clientId));
                if (!"200".equals(r[0]))
                    throw new Exception(ChatAuth.classifySendError(
                            "Twitch", Integer.parseInt(r[0]), r[1]));
                JSONObject d = new JSONObject(r[1]);
                String userCode = d.optString("user_code", "");
                String verify = d.optString("verification_uri",
                        "https://www.twitch.tv/activate");
                String deviceCode = d.optString("device_code", "");
                long interval = Math.max(5, d.optLong("interval", 5)) * 1000L;
                long deadline = System.currentTimeMillis()
                        + d.optLong("expires_in", 1800) * 1000L;
                ui.post(() -> {
                    setLoginStatus("Twitch 登入代碼：" + userCode
                            + "（已開啟 twitch.tv/activate，"
                            + "輸入代碼授權後自動完成）");
                    new AlertDialog.Builder(this)
                            .setTitle("Twitch 登入代碼")
                            .setMessage("代碼：" + userCode
                                    + "\n\n已開啟 twitch.tv/activate，"
                                    + "輸入代碼並授權後，App 會自動完成登入。")
                            .setPositiveButton("開啟 twitch.tv/activate",
                                    (dd, w) -> openUrl(verify))
                            .setNegativeButton("知道了", null)
                            .show();
                    openUrl(verify);
                });
                while (System.currentTimeMillis() < deadline) {
                    Thread.sleep(interval);
                    String[] tr = httpForm("https://id.twitch.tv/oauth2/token",
                            ChatAuth.twitchDeviceTokenBody(clientId, deviceCode));
                    if ("200".equals(tr[0])) {
                        saveToken("twitch", new JSONObject(tr[1]), null);
                        ui.post(() -> {
                            toast("Twitch 登入成功");
                            setLoginStatus("Twitch 登入成功，"
                                    + "現在可在聊天面板直接發言。");
                            refreshOauthUi();
                        });
                        fetchAccountName("twitch");
                        return;
                    }
                    if (!tr[1].contains("authorization_pending")
                            && !tr[1].contains("slow_down"))
                        throw new Exception(ChatAuth.classifySendError(
                                "Twitch", Integer.parseInt(tr[0]), tr[1]));
                }
                throw new Exception("device code 已過期，請重新登入");
            } catch (Exception e) {
                showLoginError("twitch", e.getMessage());
            } finally {
                twitchLoginInProgress = false;
            }
        }, "oauth-twitch").start();
    }

    // 取得有效 access token（過期自動 refresh）；未登入回 null
    private String validAccessToken(String platform) throws Exception {
        JSONObject tok = loadToken(platform);
        if (tok == null) return null;
        if (tok.optLong("expiresAt", 0) > System.currentTimeMillis() + 60000)
            return tok.optString("access", "");
        String refresh = tok.optString("refresh", "");
        if (refresh.isEmpty()) return null;
        String[] r;
        if ("google".equals(platform)) {
            String secret = secureGet("googleClientSecret");
            r = httpForm("https://oauth2.googleapis.com/token",
                    ChatAuth.googleRefreshBody(
                            prefs.getString("googleClientId", ""),
                            secret == null ? "" : secret, refresh));
        } else {
            r = httpForm("https://id.twitch.tv/oauth2/token",
                    ChatAuth.twitchRefreshBody(
                            prefs.getString("twitchClientId", ""), refresh));
        }
        if (!"200".equals(r[0]))
            throw new Exception(ChatAuth.classifySendError(
                    "google".equals(platform) ? "Google" : "Twitch",
                    Integer.parseInt(r[0]), r[1]));
        saveToken(platform, new JSONObject(r[1]), refresh);
        JSONObject fresh = loadToken(platform);
        return fresh == null ? null : fresh.optString("access", "");
    }

    private void chatSendClicked() {
        String url = currentUrl.isEmpty()
                ? urlInput.getText().toString().trim() : currentUrl;
        BilibiliCore.Ref bili = BilibiliCore.parse(url);
        if (bili != null && bili.isLive()) { biliDraftPreview(false); return; }
        String ytId = LiveChat.youtubeId(url);
        String twCh = ytId == null ? LiveChat.twitchChannel(url) : null;
        if (chatKind == LiveChat.KIND_REPLAY) {
            toast("聊天重播不能發言（直播已結束）");
            return;
        }
        if (ytId == null && twCh == null) {
            openChatAuthSetup();
            return;
        }
        // 未設定 Client ID：主要方式是免登入複製貼上（譯好複製＋開官方 App）；
        // 已設定未登入：引導登入，不等按送出才報錯。
        String platform = ytId != null ? "google" : "twitch";
        if (!chatAuthConfigured(platform)) {
            chatCopyTranslated(true);
            return;
        }
        if (!chatAuthLoggedIn(platform)) {
            openChatAuthWizard(platform);
            return;
        }
        String text = chatSendInput == null ? ""
                : chatSendInput.getText().toString().trim();
        if (text.isEmpty()) { toast("先輸入要發送的訊息"); return; }
        translateForSend(text, pair -> {
            if (pair == null) return; // 翻譯失敗已提示
            if (pair[1] == null) { confirmAndSend(pair[0], ytId, twCh); return; }
            new AlertDialog.Builder(this)
                    .setTitle("翻譯預覽（" + LiveChat.langLabel(sourceBase()) + "）")
                    .setMessage("原文：" + pair[0] + "\n譯文：" + pair[1])
                    .setPositiveButton("送出譯文",
                            (d, w) -> confirmAndSend(pair[1], ytId, twCh))
                    .setNeutralButton("送出原文",
                            (d, w) -> confirmAndSend(pair[0], ytId, twCh))
                    .setNegativeButton("取消", null)
                    .show();
        });
    }

    // 發言翻譯共用：勾選先翻譯且直播語言非中文時，中文→直播語言；
    // 回呼 [原文, 譯文或 null（不需翻譯）]，失敗回呼 null 並已提示。
    private void translateForSend(String text,
                                  java.util.function.Consumer<String[]> callback) {
        boolean translateFirst = chatSendTranslateBox != null
                && chatSendTranslateBox.isChecked();
        String liveLang = sourceBase();
        if (!translateFirst || "auto".equals(liveLang) || liveLang.startsWith("zh")) {
            callback.accept(new String[]{text, null});
            return;
        }
        if (chatSendBtn != null) chatSendBtn.setEnabled(false);
        String srcMl = mlLang("zh-TW"), tgtMl = mlLang(liveLang);
        Translator tr = Translation.getClient(new TranslatorOptions.Builder()
                .setSourceLanguage(srcMl).setTargetLanguage(tgtMl).build());
        tr.downloadModelIfNeeded(new DownloadConditions.Builder().build())
                .addOnSuccessListener(v -> tr.translate(text)
                        .addOnSuccessListener(out -> {
                            if (chatSendBtn != null) chatSendBtn.setEnabled(true);
                            callback.accept(new String[]{text, out});
                        })
                        .addOnFailureListener(e -> {
                            if (chatSendBtn != null) chatSendBtn.setEnabled(true);
                            toast("翻譯失敗：" + e.getMessage()
                                    + "（可取消勾選先翻譯，複製/送出原文）");
                            callback.accept(null);
                        }))
                .addOnFailureListener(e -> {
                    if (chatSendBtn != null) chatSendBtn.setEnabled(true);
                    toast("翻譯模型下載失敗：" + e.getMessage());
                    callback.accept(null);
                });
    }

    // 免登入備援：譯好後複製（可同時開啟官方 App 到該直播，貼上送出）。
    private void chatCopyTranslated(boolean openApp) {
        String url = currentUrl.isEmpty()
                ? urlInput.getText().toString().trim() : currentUrl;
        BilibiliCore.Ref bili = BilibiliCore.parse(url);
        if (bili != null && bili.isLive()) { biliDraftPreview(openApp); return; }
        String ytId = LiveChat.youtubeId(url);
        String twCh = ytId == null ? LiveChat.twitchChannel(url) : null;
        if (chatKind == LiveChat.KIND_REPLAY) {
            toast("聊天重播不能發言（直播已結束）");
            return;
        }
        if (ytId == null && twCh == null) {
            toast("先貼上 YouTube／Twitch／Bilibili 直播連結");
            return;
        }
        String text = chatSendInput == null ? ""
                : chatSendInput.getText().toString().trim();
        if (text.isEmpty()) { toast("先輸入要發送的訊息"); return; }
        translateForSend(text, pair -> {
            if (pair == null) return;
            String out = pair[1] != null ? pair[1] : pair[0];
            copyToClipboard("聊天譯文", out);
            toast("已複製" + (pair[1] != null ? "譯文" : "原文") + "：「" + out
                    + "」" + (openApp
                            ? "，開啟官方 App 後在聊天室貼上送出"
                            : "，到官方 App 聊天室貼上送出"));
            if (openApp) openOfficialApp(ytId, twCh);
        });
    }

    // 深連結開啟官方 App 到該直播；App 未安裝/失敗退回瀏覽器。
    private void openOfficialApp(String ytId, String twCh) {
        try {
            Intent intent;
            if (ytId != null) {
                intent = new Intent(Intent.ACTION_VIEW,
                        Uri.parse("vnd.youtube://www.youtube.com/watch?v=" + ytId));
                intent.setPackage("com.google.android.youtube");
            } else {
                intent = new Intent(Intent.ACTION_VIEW,
                        Uri.parse("twitch://stream/" + twCh));
                intent.setPackage("tv.twitch.android.app");
            }
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(intent);
        } catch (Exception e) {
            // 官方 App 未安裝或深連結失敗：退回瀏覽器開啟直播頁
            openUrl(ytId != null
                    ? "https://www.youtube.com/watch?v=" + ytId
                    : "https://www.twitch.tv/" + twCh);
            toast("找不到官方 App，已改用瀏覽器開啟（譯文已複製，貼上送出）");
        }
    }

    private void confirmAndSend(String text, String ytId, String twCh) {
        chatSendBtn.setEnabled(false);
        new Thread(() -> {
            String result;
            try {
                result = ytId != null ? sendYouTubeChat(ytId, text)
                        : sendTwitchChat(twCh, text);
            } catch (Exception e) {
                result = e.getMessage();
            }
            final String msg = result;
            ui.post(() -> {
                chatSendBtn.setEnabled(true);
                toast(msg);
                if (msg.startsWith("已送出") && chatSendInput != null)
                    chatSendInput.setText("");
                if (chatAuthStatus != null) chatAuthStatus.setText("發言：" + msg);
            });
        }, "chat-send").start();
    }

    private String sendYouTubeChat(String videoId, String text) throws Exception {
        if (prefs.getString("googleClientId", "").isEmpty())
            return "尚未設定 Google 登入發言（按發言框旁「設定登入發言」逐步引導）";
        String token = validAccessToken("google");
        if (token == null) return "尚未登入 Google/YouTube（按「登入 Google／YouTube 發言」登入後再送）";
        String[] v = httpJson("https://www.googleapis.com/youtube/v3/videos"
                + "?part=liveStreamingDetails&id=" + videoId, "GET", null, token, null);
        if (!"200".equals(v[0]))
            return ChatAuth.classifySendError("YouTube",
                    Integer.parseInt(v[0]), v[1]);
        String liveChatId = ChatAuth.activeLiveChatId(new JSONObject(v[1]));
        if (liveChatId == null)
            return "找不到進行中的聊天室：直播未開始/已結束/聊天關閉，無法發言";
        String[] r = httpJson("https://www.googleapis.com/youtube/v3/"
                + "liveChat/messages?part=snippet", "POST",
                ChatAuth.youtubeInsertBody(liveChatId, text), token, null);
        if (!"200".equals(r[0]))
            return ChatAuth.classifySendError("YouTube",
                    Integer.parseInt(r[0]), r[1]);
        return "已送出到 YouTube 聊天室";
    }

    private String sendTwitchChat(String channel, String text) throws Exception {
        String clientId = prefs.getString("twitchClientId", "");
        if (clientId.isEmpty())
            return "尚未設定 Twitch 登入發言（按發言框旁「設定登入發言」逐步引導）";
        String token = validAccessToken("twitch");
        if (token == null) return "尚未登入 Twitch（進階設定登入後再送）";
        String[] me = httpJson("https://api.twitch.tv/helix/users",
                "GET", null, token, clientId);
        if (!"200".equals(me[0]))
            return ChatAuth.classifySendError("Twitch",
                    Integer.parseInt(me[0]), me[1]);
        String senderId = ChatAuth.helixUserId(new JSONObject(me[1]));
        String[] bc = httpJson("https://api.twitch.tv/helix/users?login=" + channel,
                "GET", null, token, clientId);
        if (!"200".equals(bc[0]))
            return ChatAuth.classifySendError("Twitch",
                    Integer.parseInt(bc[0]), bc[1]);
        String broadcasterId = ChatAuth.helixUserId(new JSONObject(bc[1]));
        if (senderId == null || broadcasterId == null)
            return "找不到 Twitch 頻道或登入帳號，無法發言";
        String[] r = httpJson("https://api.twitch.tv/helix/chat/messages",
                "POST", ChatAuth.twitchSendBody(broadcasterId, senderId, text),
                token, clientId);
        if (!"200".equals(r[0]))
            return ChatAuth.classifySendError("Twitch",
                    Integer.parseInt(r[0]), r[1]);
        String drop = ChatAuth.twitchDropReason(new JSONObject(r[1]));
        return drop == null ? "已送出到 Twitch 聊天室（#" + channel + "）"
                : "Twitch 未送出：" + drop;
    }

    // ---------- Twitch 匿名 IRC ----------
    private void chatTwitchLoop(int gen, String channel) {
        int attempt = 0;
        while (gen == chatGen && attempt < 5) {
            java.net.Socket socket = null;
            try {
                socket = javax.net.ssl.SSLSocketFactory.getDefault()
                        .createSocket("irc.chat.twitch.tv", 6697);
                socket.setSoTimeout(360000);
                chatSocket = socket;
                OutputStream out = socket.getOutputStream();
                String nick = "justinfan" + (10000 + (int) (Math.random() * 89999));
                String login = "CAP REQ :twitch.tv/tags twitch.tv/commands\r\n"
                        + "PASS oauth:anonymous\r\n"
                        + "NICK " + nick + "\r\n"
                        + "JOIN #" + channel + "\r\n";
                out.write(login.getBytes(StandardCharsets.UTF_8));
                out.flush();
                java.io.BufferedReader br = new java.io.BufferedReader(
                        new java.io.InputStreamReader(socket.getInputStream(),
                                StandardCharsets.UTF_8));
                boolean joined = false;
                long joinedAt = System.currentTimeMillis();
                String line;
                while (gen == chatGen && (line = br.readLine()) != null) {
                    if (LiveChat.isTwitchPing(line)) {
                        out.write("PONG :tmi.twitch.tv\r\n"
                                .getBytes(StandardCharsets.UTF_8));
                        out.flush();
                        continue;
                    }
                    if (!joined && (line.contains(" JOIN #" + channel)
                            || line.contains("ROOMSTATE"))) {
                        joined = true;
                        joinedAt = System.currentTimeMillis();
                        attempt = 0;
                        if (gen == chatGen) chatSetState("已連線，接收公開聊天中"
                                + "（匿名唯讀，不用登入）");
                        continue;
                    }
                    if (line.contains(" NOTICE ") && gen == chatGen) {
                        chatSetState("Twitch 聊天提示：" + line.substring(
                                Math.min(line.length(), line.indexOf(" :") + 2))
                                + "。若頻道未開播或聊天關閉／訂閱者限定，"
                                + "公開唯讀連線讀不到，本 App 不繞過限制。");
                        continue;
                    }
                    LiveChat.Msg m = LiveChat.parseTwitchLine(line);
                    if (m != null) {
                        if (!joined) {
                            joined = true;
                            if (gen == chatGen) chatSetState("已連線，接收公開聊天中"
                                    + "（匿名唯讀，不用登入）");
                        }
                        chatOnMessage(m);
                    }
                }
                if (gen == chatGen) {
                    chatSetState("Twitch 聊天連線中斷，自動重連中…");
                }
            } catch (Exception e) {
                if (gen == chatGen) chatSetState("Twitch 聊天連線失敗：" + e.getMessage()
                        + "。下一步：確認網路與頻道名，稍後自動重連或按「重新連線」。");
            } finally {
                if (chatSocket == socket) chatSocket = null;
                if (socket != null) { try { socket.close(); } catch (Exception ignored) {} }
            }
            attempt++;
            if (gen != chatGen) return;
            try { Thread.sleep(Math.min(30000, 3000L * attempt)); }
            catch (InterruptedException e) { return; }
        }
        if (gen == chatGen) chatSetState("Twitch 聊天多次重連失敗：頻道可能未開播、"
                + "聊天關閉或網路問題。下一步：確認頻道正在直播後按「重新連線」。");
    }

    // ---------- 共用聊天管線 ----------
    private void chatOnMessage(LiveChat.Msg m) {
        if (m == null || m.text == null || m.text.trim().isEmpty()) return;
        boolean replay = chatKind == LiveChat.KIND_REPLAY && m.videoOffsetMs >= 0;
        long now = System.currentTimeMillis();
        if (!replay) synchronized (chatRateWindow) { chatRateWindow.addLast(now); }
        chatReceived++;
        chatSeenCounter++;
        // 直播暫停期間訊息不顯示（計丟棄）；重播暫停只是暫停跟隨，
        // 訊息保留在緩衝、繼續後依進度補顯示，不丟棄。
        if (chatPaused && !replay) { chatDropped++; chatRefreshStatus(); return; }
        // 去重：id 優先，否則作者+時間+內容
        String dedupKey = !m.id.isEmpty() ? "id:" + m.id
                : m.author + "|" + m.timestampMs + "|" + m.text;
        synchronized (chatSeenIds) {
            if (chatSeenIds.contains(dedupKey)) { chatRefreshStatus(); return; }
            chatSeenIds.add(dedupKey);
            while (chatSeenIds.size() > 800) {
                java.util.Iterator<String> it = chatSeenIds.iterator();
                it.next(); it.remove();
            }
        }
        // 重複刷屏合併（60 秒內同句）：計數 ×N，不重複顯示/翻譯
        String norm = LiveChat.normalizeRepeat(m.text);
        if (!m.priority && norm.length() >= 1) {
            ChatRow prev = chatRepeatRows.get(norm);
            boolean withinWindow = replay
                    ? prev != null && prev.lastOffsetMs >= 0
                            && m.videoOffsetMs - prev.lastOffsetMs < 60000
                    : prev != null && now - prev.lastAt < 60000;
            if (withinWindow && prev.view != null
                    && prev.view.getParent() != null) {
                prev.repeat++;
                prev.lastAt = now;
                prev.lastOffsetMs = m.videoOffsetMs;
                ui.post(() -> renderChatRow(prev));
                chatRefreshStatus();
                return;
            }
        }
        // 熱門抽樣：>40 則/分鐘只顯示/翻譯抽樣（優先訊息永遠保留）；
        // 「全翻」模式不抽樣。冷門台全翻。重播以影片時間軸密度計算，
        // 整頁載入的到達速度不誤判刷屏。
        int rate;
        if (replay) {
            synchronized (replayMsgs) {
                rate = LiveChat.densityPerMinute(replayMsgs, m.videoOffsetMs);
            }
        } else rate = chatRatePerMin();
        if (!m.priority && chatMode() != 1 && rate > 40) {
            int keepEvery = (int) Math.ceil(rate / 40.0);
            if (chatSeenCounter % keepEvery != 0) {
                chatDropped++;
                chatRefreshStatus();
                return;
            }
        }
        ChatRow row = new ChatRow();
        row.msg = m;
        row.lastAt = now;
        row.lastOffsetMs = m.videoOffsetMs;
        row.detected = LiveChat.detectLang(m.text);
        if (!norm.isEmpty()) chatRepeatRows.put(norm, row);
        ui.post(() -> addChatRowView(row));
        decideChatTranslation(row);
        chatRefreshStatus();
    }

    private void addChatRowView(ChatRow row) {
        if (chatList == null) return;
        if (chatEmptyView != null && chatEmptyView.getParent() == chatList)
            chatList.removeView(chatEmptyView);
        TextView tv = new TextView(this);
        tv.setTextSize(chatFontSize); tv.setTextColor(C_TEXT);
        tv.setLineSpacing(0, 1.25f);
        tv.setPadding(dp(10), dp(7), dp(10), dp(7));
        // 重要訊息（Super Chat/會員/版主/置頂）暖色底＋亮色邊框區分
        tv.setBackground(row.msg.priority
                ? rounded(0xFF33270F, 10, 0xFFF59E0B, 1)
                : rounded(C_CARD, 10, 0, 0));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(6);
        tv.setLayoutParams(lp);
        tv.setTag(row);
        tv.setOnClickListener(v -> {
            if (row.failed) {
                row.failed = false; row.note = "";
                renderChatRow(row);
                decideChatTranslation(row);
            }
        });
        row.view = tv;
        synchronized (chatRecentRows) {
            chatRecentRows.add(row);
            while (chatRecentRows.size() > 30) chatRecentRows.remove(0);
        }
        chatList.addView(tv);
        int cap = chatKind == LiveChat.KIND_REPLAY && !replayFollowMode ? 300 : 100;
        while (chatRowCount() > cap) {
            for (int i = 0; i < chatList.getChildCount(); i++) {
                if (chatList.getChildAt(i).getTag() instanceof ChatRow) {
                    chatList.removeViewAt(i); break;
                }
            }
        }
        renderChatRow(row);
        renderOverlayChat();
        updateChatPanelHeight();
        if (chatFollowingScroll && chatScroll != null) {
            chatScroll.post(() -> chatScroll.fullScroll(View.FOCUS_DOWN));
        } else if (chatBackLatestBtn != null) {
            chatNewWhileAway++;
            chatBackLatestBtn.setText("↓ 回最新（" + chatNewWhileAway + " 則新訊息）");
            chatBackLatestBtn.setVisibility(View.VISIBLE);
        }
    }

    private void renderChatRow(ChatRow row) {
        if (row.view == null) return;
        // 層次：作者列（小字、作者藍/重要標籤橘、時間灰）→原文→譯文（粗體亮綠）
        SpannableStringBuilder sb = new SpannableStringBuilder();
        StringBuilder head = new StringBuilder();
        if (!row.msg.badge.isEmpty())
            head.append("⭐[").append(row.msg.badge).append("] ");
        head.append(row.msg.author.isEmpty() ? "（匿名）" : row.msg.author);
        if (row.repeat > 1) head.append(" ×").append(row.repeat);
        if (row.msg.videoOffsetMs >= 0) {
            head.append("  [").append(LiveChat.formatVideoTime(row.msg.videoOffsetMs))
                    .append("]");
        } else if (row.msg.timestampMs > 0) {
            head.append("  ").append(new java.text.SimpleDateFormat(
                    "HH:mm", Locale.TAIWAN).format(new java.util.Date(row.msg.timestampMs)));
        }
        int headStart = sb.length();
        sb.append(head);
        sb.setSpan(new StyleSpan(Typeface.BOLD), headStart, sb.length(),
                Spannable.SPAN_EXCLUSIVE_EXCLUSIVE);
        sb.setSpan(new RelativeSizeSpan(0.88f), headStart, sb.length(),
                Spannable.SPAN_EXCLUSIVE_EXCLUSIVE);
        sb.setSpan(new ForegroundColorSpan(row.msg.priority ? 0xFFFBBF24 : 0xFF7DD3FC),
                headStart, sb.length(), Spannable.SPAN_EXCLUSIVE_EXCLUSIVE);
        boolean onlyTr = chatOnlyTrBox != null && chatOnlyTrBox.isChecked();
        if (!(onlyTr && row.translated != null)) {
            sb.append("\n").append(row.msg.text);
        }
        if (row.translated != null) {
            sb.append("\n");
            int labelStart = sb.length();
            sb.append("[").append(LiveChat.langLabel(row.detected)).append("→譯] ");
            sb.setSpan(new RelativeSizeSpan(0.82f), labelStart, sb.length(),
                    Spannable.SPAN_EXCLUSIVE_EXCLUSIVE);
            sb.setSpan(new ForegroundColorSpan(C_MUTED), labelStart, sb.length(),
                    Spannable.SPAN_EXCLUSIVE_EXCLUSIVE);
            int trStart = sb.length();
            sb.append(row.translated);
            sb.setSpan(new StyleSpan(Typeface.BOLD), trStart, sb.length(),
                    Spannable.SPAN_EXCLUSIVE_EXCLUSIVE);
            sb.setSpan(new ForegroundColorSpan(0xFFA7F3D0), trStart, sb.length(),
                    Spannable.SPAN_EXCLUSIVE_EXCLUSIVE);
        } else if (!row.note.isEmpty()) {
            sb.append("\n");
            int noteStart = sb.length();
            sb.append("（").append(row.note).append("）");
            sb.setSpan(new RelativeSizeSpan(0.85f), noteStart, sb.length(),
                    Spannable.SPAN_EXCLUSIVE_EXCLUSIVE);
            sb.setSpan(new ForegroundColorSpan(C_MUTED), noteStart, sb.length(),
                    Spannable.SPAN_EXCLUSIVE_EXCLUSIVE);
        }
        row.view.setText(sb);
    }

    private void decideChatTranslation(ChatRow row) {
        String target = targetLang();
        String text = row.msg.text;
        if (LiveChat.isSkippable(text)) return; // 純表情/連結/數字不翻
        boolean zhConvert = "zh-TW".equals(target) && "zh-CN".equals(row.detected);
        if (zhConvert) {
            row.translated = TraditionalChinese.convert(text);
            chatTranslated++;
            ui.post(() -> renderChatRow(row));
            return;
        }
        if (LiveChat.isTargetLang(row.detected, target)) {
            if ("zh-TW".equals(target) && "zh".equals(row.detected)) {
                row.translated = TraditionalChinese.convert(text);
                if (row.translated.equals(text)) row.translated = null;
                else chatTranslated++;
                ui.post(() -> renderChatRow(row));
            }
            return; // 已是目標語言只顯示原文
        }
        if (chatMode() == 2 && !row.msg.priority) {
            String selected = LANG_CODES[prefIdx("chatLangIdx", 3, LANG_CODES.length)];
            boolean match = selected.equals(row.detected)
                    || (selected.startsWith("zh") && row.detected.startsWith("zh"));
            if (!match) return; // 只翻選定語系（優先訊息除外）
        }
        String cacheKey = row.detected + "|" + target + "|"
                + LiveChat.normalizeRepeat(text);
        String cached;
        synchronized (chatCache) { cached = chatCache.get(cacheKey); }
        if (cached != null) {
            row.translated = cached;
            chatTranslated++;
            ui.post(() -> renderChatRow(row));
            return;
        }
        row.translating = true;
        row.note = "翻譯中…";
        ui.post(() -> renderChatRow(row));
        synchronized (chatPending) {
            chatPending.addLast(row);
            // 佇列上限：丟最舊的非優先訊息並計數，優先永遠保留
            while (chatPending.size() > 40) {
                ChatRow drop = null;
                for (ChatRow r : chatPending) if (!r.msg.priority) { drop = r; break; }
                if (drop == null) break;
                chatPending.remove(drop);
                drop.translating = false;
                drop.failed = true;
                drop.note = "熱門抽樣未翻，點這則訊息可翻譯";
                chatDropped++;
                final ChatRow d = drop;
                ui.post(() -> renderChatRow(d));
            }
        }
        scheduleChatQueue();
    }

    private void scheduleChatQueue() {
        synchronized (chatPending) {
            if (chatQueueRunning) return;
            chatQueueRunning = true;
        }
        ui.postDelayed(this::processChatQueue, 600);
    }

    // 批次合併：同語系最多 8 則一批（雲端一次請求、ML Kit 逐則快速翻），
    // 單則失敗不卡整體。
    private void processChatQueue() {
        java.util.List<ChatRow> batch = new ArrayList<>();
        synchronized (chatPending) {
            chatQueueRunning = false;
            if (chatPending.isEmpty()) return;
            // 優先訊息先翻
            ChatRow first = null;
            for (ChatRow r : chatPending) if (r.msg.priority) { first = r; break; }
            if (first == null) first = chatPending.peekFirst();
            String lang = first.detected;
            java.util.Iterator<ChatRow> it = chatPending.iterator();
            while (it.hasNext() && batch.size() < 8) {
                ChatRow r = it.next();
                if (r.detected.equals(lang)) { batch.add(r); it.remove(); }
            }
            if (!chatPending.isEmpty()) {
                chatQueueRunning = true;
                ui.postDelayed(this::processChatQueue, 600);
            }
        }
        if (batch.isEmpty()) return;
        boolean cloud = cloudEnabledFor("video");
        if (cloud && fallbackIdx() != 1 && !refineTemplateActive()) {
            net.execute(() -> {
                try {
                    java.util.List<String> outs = cloudTranslateChatBatch(batch);
                    for (int i = 0; i < batch.size(); i++) {
                        batch.get(i).fromCloud = true;
                        finishChatTranslation(batch.get(i), outs.get(i));
                    }
                } catch (Exception e) {
                    if (fallbackIdx() == 2) {
                        for (ChatRow r : batch) failChatTranslation(r,
                                "雲端翻譯失敗，顯示原文");
                    } else {
                        for (ChatRow r : batch) mlTranslateChatRow(r, false);
                    }
                }
            });
        } else {
            for (ChatRow r : batch) mlTranslateChatRow(r,
                    cloud && (fallbackIdx() == 1 || refineTemplateActive()));
        }
    }

    // 表情/連結/@提及保護：換成佔位符再翻，譯後還原，保留原文不翻。
    private String protectChatText(ChatRow row) {
        row.protectedTokens = new ArrayList<>();
        String t = row.msg.text;
        Pattern p = Pattern.compile(
                "(https?://\\S+|www\\.\\S+|:[A-Za-z0-9_]{2,}:|@\\S+)");
        Matcher m = p.matcher(t);
        StringBuffer sb = new StringBuffer();
        while (m.find()) {
            int idx = row.protectedTokens.size();
            row.protectedTokens.add(m.group());
            m.appendReplacement(sb, Matcher.quoteReplacement("⟦" + idx + "⟧"));
        }
        m.appendTail(sb);
        return sb.toString();
    }

    private String restoreChatText(ChatRow row, String translated) {
        if (translated == null) return null;
        String out = translated;
        if (row.protectedTokens != null) {
            for (int i = 0; i < row.protectedTokens.size(); i++)
                out = out.replace("⟦" + i + "⟧", row.protectedTokens.get(i));
        }
        out = TraditionalChinese.normalize(out, targetLang());
        return out.trim();
    }

    private java.util.List<String> cloudTranslateChatBatch(
            java.util.List<ChatRow> batch) throws Exception {
        // PLaMo/Hy-MT3/本地逐句官方 prompt（不送 JSON 陣列格式）
        if (TranslateTemplatesCore.isTextOnlyKind(translateKind())) {
            java.util.List<String> outs = new ArrayList<>();
            for (ChatRow r : batch)
                outs.add(cloudTranslateKind(protectChatText(r),
                        targetLang(),
                        LANG_NAMES[langSpinner.getSelectedItemPosition()],
                        "chat", null));
            return outs;
        }
        JSONArray arr = new JSONArray();
        for (ChatRow r : batch) arr.put(protectChatText(r));
        String targetName = LANG_NAMES[langSpinner.getSelectedItemPosition()];
        try {
            String base = prefs.getString("trEndpoint", "https://api.openai.com/v1");
            JSONObject body = new JSONObject();
            body.put("model", prefs.getString("trModel", "gpt-4o-mini"));
            body.put("temperature", cloudTemp());
            JSONArray msgs = new JSONArray();
            msgs.put(new JSONObject().put("role", "system").put("content",
                    "你是直播聊天翻譯。輸入是 JSON 字串陣列，把每個字串翻成"
                            + BilibiliCore.targetInstruction(targetLang(),
                                    targetName)
                            + "，保留 ⟦數字⟧ 佔位符原樣，"
                            + "只輸出同長度 JSON 字串陣列，不要解釋。"));
            msgs.put(new JSONObject().put("role", "user").put("content", arr.toString()));
            body.put("messages", msgs);
            String out = sendChat(base, prefs.getString("trKey", ""), body, false);
            int s = out.indexOf('['), e = out.lastIndexOf(']');
            if (s < 0 || e <= s) throw new Exception("雲端批次回傳格式不符");
            JSONArray res = new JSONArray(out.substring(s, e + 1));
            if (res.length() != batch.size())
                throw new Exception("雲端批次回傳數量不符");
            java.util.List<String> outs = new ArrayList<>();
            for (int i = 0; i < res.length(); i++) outs.add(res.optString(i, ""));
            recordCloudUsage(arr.toString().length(), true);
            return outs;
        } catch (Exception e) {
            recordCloudUsage(arr.toString().length(), false);
            throw e;
        }
    }

    private void mlTranslateChatRow(ChatRow row, boolean cloudFallback) {
        String srcMl = mlLang(row.detected), tgtMl = mlLang(targetLang());
        if (srcMl.equals(tgtMl)) { ui.post(() -> renderChatRow(row)); return; }
        String pair = srcMl + "->" + tgtMl;
        Translator tr;
        synchronized (chatTranslators) {
            tr = chatTranslators.get(pair);
            if (tr == null) {
                tr = Translation.getClient(new TranslatorOptions.Builder()
                        .setSourceLanguage(srcMl).setTargetLanguage(tgtMl).build());
                chatTranslators.put(pair, tr);
            }
        }
        final Translator ftr = tr;
        Runnable doIt = () -> {
            final java.util.concurrent.atomic.AtomicBoolean done =
                    new java.util.concurrent.atomic.AtomicBoolean(false);
            ui.postDelayed(() -> {
                if (done.compareAndSet(false, true))
                    failChatTranslation(row, "翻譯逾時，顯示原文");
            }, 10000);
            ftr.translate(protectChatText(row))
                    .addOnSuccessListener(out -> {
                        if (done.compareAndSet(false, true))
                            finishChatTranslation(row, out);
                    })
                    .addOnFailureListener(e -> {
                        if (!done.compareAndSet(false, true)) return;
                        if (cloudFallback) {
                            net.execute(() -> {
                                try {
                                    String out = cloudTranslate(protectChatText(row),
                                            LANG_NAMES[langSpinner
                                                    .getSelectedItemPosition()]);
                                    row.fromCloud = true;
                                    finishChatTranslation(row, out);
                                } catch (Exception ex) {
                                    failChatTranslation(row, "翻譯失敗，顯示原文");
                                }
                            });
                        } else failChatTranslation(row, "翻譯失敗，顯示原文");
                    });
        };
        synchronized (chatModelReady) {
            if (chatModelReady.contains(pair)) { doIt.run(); return; }
        }
        // 模型未下載：先顯示原文，下載完成後補翻（不卡其他訊息）
        row.translating = true;
        row.note = "語言模型下載中，稍後補翻";
        ui.post(() -> renderChatRow(row));
        synchronized (chatModelDownloading) {
            if (chatModelDownloading.contains(pair)) {
                // 已在下載：排回佇列稍後再試
                ui.postDelayed(() -> {
                    synchronized (chatPending) { chatPending.addLast(row); }
                    scheduleChatQueue();
                }, 3000);
                return;
            }
            chatModelDownloading.add(pair);
        }
        ftr.downloadModelIfNeeded(new DownloadConditions.Builder().build())
                .addOnSuccessListener(v -> {
                    synchronized (chatModelReady) { chatModelReady.add(pair); }
                    synchronized (chatModelDownloading) {
                        chatModelDownloading.remove(pair);
                    }
                    row.note = "";
                    doIt.run();
                })
                .addOnFailureListener(e -> {
                    synchronized (chatModelDownloading) {
                        chatModelDownloading.remove(pair);
                    }
                    failChatTranslation(row, "語言模型下載失敗，顯示原文"
                            + "（確認網路後新訊息會再試）");
                });
    }

    private void finishChatTranslation(ChatRow row, String rawOut) {
        String out = restoreChatText(row, rawOut);
        if (out == null || out.isEmpty()) {
            failChatTranslation(row, "翻譯無結果，顯示原文");
            return;
        }
        row.translated = out;
        row.note = "";
        row.translating = false;
        row.failed = false;
        chatTranslated++;
        String cacheKey = row.detected + "|" + targetLang() + "|"
                + LiveChat.normalizeRepeat(row.msg.text);
        synchronized (chatCache) {
            chatCache.put(cacheKey, out);
            while (chatCache.size() > 200) {
                java.util.Iterator<String> it = chatCache.keySet().iterator();
                it.next(); it.remove();
            }
        }
        ui.post(() -> { renderChatRow(row); renderOverlayChat(); });
        chatRefreshStatus();
        enqueueChatRefine(row); // v1.6.19 快速軌後 Index 精修（範本啟用才送）
    }

    private void failChatTranslation(ChatRow row, String note) {
        row.translating = false;
        row.failed = true;
        row.note = note + "，點這則訊息重試";
        ui.post(() -> { renderChatRow(row); renderOverlayChat(); });
        chatRefreshStatus();
    }

    // ---------- 播放 ----------
    // v1.6.14 播放後自動收合搜尋、捲到播放器，播放畫面首屏可見
    // ---------- v1.6.19 Bilibili（官方嵌入播放＋WBI 搜尋/資訊＋彈幕唯讀） ----------
    // 邊界：不繞地區/會員/付費、不冒充登入、不要求 SESSDATA、不讀 Cookie；
    // 官方 OAuth 非主站登入、不能解鎖字幕/會員，所以不實作登入。
    // 官方字幕匿名 need_login_subtitle=true，無軌用內部音訊 ASR。
    private BilibiliCore.Ref biliRef = null;
    // 播放方式：embed 官方外鏈播放器／official 官方頁面／blocked 不可播
    private volatile String biliMode = "embed";
    private LinearLayout biliBar, biliChips;
    private TextView biliInfo;
    private Button biliDanmakuBtn, biliLivePlayerBtn;
    private Button biliFsBtn, biliLoginBtn, biliModeBtn;
    private Button biliQrBtn, biliTrackBtn; // v1.6.23 QR 登入/官方字幕軌
    private boolean biliLiveH5 = true;
    private volatile java.net.Socket biliSocket;
    private String wbiMixin = "";
    private long wbiMixinAt = 0;
    private long biliLastReqAt = 0;
    private volatile long biliBackoffUntil = 0;

    private void buildBiliBar(LinearLayout root) {
        biliBar = new LinearLayout(this);
        biliBar.setOrientation(LinearLayout.VERTICAL);
        biliBar.setVisibility(View.GONE);
        LinearLayout row = new LinearLayout(this);
        biliDanmakuBtn = btn("彈幕：關");
        biliDanmakuBtn.setOnClickListener(v -> {
            boolean on = !prefs.getBoolean("biliDanmakuOn", false);
            prefs.edit().putBoolean("biliDanmakuOn", on).apply();
            if (biliRef != null && "official".equals(biliMode)) {
                toast("官方頁面播放時，彈幕由 Bilibili 官方頁面控制"
                        + "（頁面播放器內開關）");
                return;
            }
            if (biliRef != null && !"blocked".equals(biliMode))
                loadBiliEmbed(biliRef);
            toast(on ? "播放器彈幕已開（可能遮住翻譯字幕）"
                    : "播放器彈幕已關（翻譯字幕不被遮）");
        });
        biliLivePlayerBtn = btn("直播播放器：H5");
        biliLivePlayerBtn.setOnClickListener(v -> {
            biliLiveH5 = !biliLiveH5;
            if (biliRef != null && !"blocked".equals(biliMode))
                loadBiliEmbed(biliRef);
        });
        Button openBtn = btn("在 Bilibili 開啟");
        openBtn.setOnClickListener(v -> {
            if (biliRef != null) openUrl(biliRef.canonicalUrl());
        });
        for (Button b : new Button[]{biliDanmakuBtn, biliLivePlayerBtn, openBtn}) {
            b.setMinWidth(0); b.setMinHeight(dp(48));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(6); b.setLayoutParams(lp);
            row.addView(b);
        }
        biliBar.addView(row);
        // v1.6.21 第二列：我方全螢幕（不需官方播放器選項）、登入
        // 提示自動關閉開關（記住偏好）、嵌入/官方頁播放方式切換
        // （嵌入 iframe 跨來源無法注入關登入提示，擋住時切官方頁）。
        LinearLayout row2 = new LinearLayout(this);
        biliFsBtn = btn("⛶ 全螢幕");
        biliFsBtn.setOnClickListener(v -> toggleFullscreen());
        biliLoginBtn = btn("登入提示：自動關閉");
        biliLoginBtn.setOnClickListener(v -> {
            boolean on = !prefs.getBoolean("biliLoginAutoClose", true);
            prefs.edit().putBoolean("biliLoginAutoClose", on).apply();
            updateBiliBarButtons();
            if (on) {
                injectBiliLoginPrompt();
                toast("Bilibili 登入提示將自動關閉（已記住），不代登入");
            } else {
                toast("登入提示改為顯示：重新載入官方頁後可手動登入");
                if ("official".equals(biliMode)) web.reload();
            }
        });
        biliModeBtn = btn("播放方式：官方嵌入");
        biliModeBtn.setOnClickListener(v -> {
            if (biliRef == null || "blocked".equals(biliMode)) {
                toast("此影片無法在此播放，請點「在 Bilibili 開啟」");
                return;
            }
            if ("official".equals(biliMode)) {
                loadBiliEmbed(biliRef);
                biliInfo.setText("已切換官方嵌入；登入提示擋住請切官方頁面。");
            } else {
                loadBiliOfficialPage(biliRef,
                        "已手動切換 Bilibili 官方頁面播放。");
            }
            updateBiliBarButtons();
        });
        for (Button b : new Button[]{biliFsBtn, biliLoginBtn, biliModeBtn}) {
            b.setMinWidth(0); b.setMinHeight(dp(48));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(6); b.setLayoutParams(lp);
            row2.addView(b);
        }
        biliBar.addView(row2);
        // v1.6.23 第三列：QR 登入/帳號、官方字幕軌（長按調整同步±5秒）
        LinearLayout row3 = new LinearLayout(this);
        biliQrBtn = btn("B站 QR 登入");
        biliQrBtn.setOnClickListener(v -> {
            if (biliLoggedIn()) {
                new AlertDialog.Builder(this)
                        .setTitle("Bilibili 帳號")
                        .setMessage("已登入（帳號 " + biliUname() + "）。"
                                + "可用官方字幕軌、留言/彈幕發言"
                                + "（預覽確認才送）。")
                        .setPositiveButton("登出（清除 session）",
                                (d, w) -> logoutBili())
                        .setNegativeButton("取消", null)
                        .show();
            } else {
                startBiliQrLogin();
            }
        });
        biliTrackBtn = btn("官方字幕軌");
        biliTrackBtn.setOnClickListener(v -> showBiliSubtitleTracks());
        biliTrackBtn.setOnLongClickListener(v -> {
            biliCueOffsetMs += 5000;
            toast("官方字幕同步 +5 秒（目前偏移 "
                    + (biliCueOffsetMs / 1000) + " 秒）");
            return true;
        });
        for (Button b : new Button[]{biliQrBtn, biliTrackBtn}) {
            b.setMinWidth(0); b.setMinHeight(dp(48));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(6); b.setLayoutParams(lp);
            row3.addView(b);
        }
        biliBar.addView(row3);
        updateBiliBarButtons();
        refreshBiliQrStatus();
        // 橫向選集列用水平捲動容器
        android.widget.HorizontalScrollView hsv =
                new android.widget.HorizontalScrollView(this);
        biliChips = new LinearLayout(this);
        biliChips.setOrientation(LinearLayout.HORIZONTAL);
        hsv.addView(biliChips);
        biliBar.addView(hsv);
        biliInfo = infoText(); biliInfo.setTextSize(12);
        biliBar.addView(biliInfo);
        LinearLayout.LayoutParams barLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        barLp.topMargin = dp(4); biliBar.setLayoutParams(barLp);
        root.addView(biliBar); // 可見性由 playBilibili/selectFeature 管理，不進 videoOnlyViews
    }

    private void updateBiliBarButtons() {
        if (biliLoginBtn != null)
            biliLoginBtn.setText(prefs.getBoolean("biliLoginAutoClose", true)
                    ? "登入提示：自動關閉" : "登入提示：顯示");
        if (biliModeBtn != null)
            biliModeBtn.setText("official".equals(biliMode)
                    ? "播放方式：官方頁面" : "播放方式：官方嵌入");
    }
    /** 注入登入提示自動關閉（僅 Bilibili 官方頁同源文件可注入；
     *  嵌入 iframe 跨來源不注入、不讀 Cookie、不代登入）。 */
    private void injectBiliLoginPrompt() {
        if (web == null) return;
        try {
            web.evaluateJavascript(PlayerScripts.biliLoginPromptScript(
                    prefs.getBoolean("biliLoginAutoClose", true)), null);
        } catch (Exception ignored) {}
    }
    private void loadBiliEmbed(BilibiliCore.Ref ref) {
        applyBiliCookiesToWebView();
        biliMode = "embed";
        updateBiliBarButtons();
        // 桌面 UA 相容模式（使用者 2026-12-21 同意）：僅 Bilibili
        // 播放器/官方頁面載入，避免手機 UA 載桌面播放器回錯誤片。
        setWebDesktopUa(true);
        boolean danmaku = prefs.getBoolean("biliDanmakuOn", false);
        biliDanmakuBtn.setText(danmaku ? "彈幕：開" : "彈幕：關");
        biliLivePlayerBtn.setText(biliLiveH5 ? "直播播放器：H5" : "直播播放器：活動版");
        biliLivePlayerBtn.setVisibility(ref.isLive() ? View.VISIBLE : View.GONE);
        String embed = BilibiliCore.embedUrl(ref, danmaku, biliLiveH5);
        String html = "<!DOCTYPE html><html><head><meta name=\"viewport\" "
                + "content=\"width=device-width,initial-scale=1\">"
                + "<style>html,body{margin:0;padding:0;background:#000;height:100%}"
                + "iframe{border:0;width:100%;height:100%;display:block}</style></head>"
                + "<body><iframe src=\"" + embed + "\" "
                + "allow=\"autoplay; encrypted-media; picture-in-picture; fullscreen\" "
                + "allowfullscreen></iframe></body></html>";
        web.loadDataWithBaseURL("https://com.ailivetranslate.app", html,
                "text/html", "UTF-8", null);
    }

    /** 禁止轉載：WebView 直接載 Bilibili 官方影片頁播放（主站頁面，
     *  非嵌入播放器、非串流擷取）。桌面 UA 相容模式僅限此載入；
     *  不讀/傳 Cookie、不偽造指紋、不繞地區/會員/付費；若官方頁要求
     *  登入或跳官方 App，攔截跳轉並保留「在 Bilibili 開啟」後路。 */
    private void loadBiliOfficialPage(BilibiliCore.Ref ref, String reason) {
        applyBiliCookiesToWebView();
        biliMode = "official";
        updateBiliBarButtons();
        setWebDesktopUa(true);
        biliDanmakuBtn.setText("彈幕：官方頁控制");
        biliLivePlayerBtn.setVisibility(View.GONE);
        web.loadUrl(BilibiliCore.officialPageUrl(ref));
        biliInfo.setText(reason
                + "官方頁播放後按開始翻譯；播不了點「在 Bilibili 開啟」。");
        setStatus("官方頁播放後按開始翻譯。");
    }

    /** 不可播：不載錯誤頁、停字幕管線防無聲幻覺，明示原因與後路。 */
    private void showBiliBlocked(BilibiliCore.Ref ref, String reason) {
        biliMode = "blocked";
        updateBiliBarButtons();
        setWebDesktopUa(false);
        if (internalActive) stopInternal();
        synchronized (segmenter) { segmenter.reset(); }
        subtitle.setText("");
        String msg = reason.replace("<", "").replace(">", "");
        String html = "<!DOCTYPE html><html><head><meta name=\"viewport\" "
                + "content=\"width=device-width,initial-scale=1\"></head>"
                + "<body style=\"margin:0;background:#14161c;color:#e8eaf0;"
                + "font-family:sans-serif;padding:24px;line-height:1.7\">"
                + "<h3 style=\"margin-top:0\">這支影片無法在此播放</h3>"
                + "<p>" + msg + "</p>"
                + "<p>點下方「在 Bilibili 開啟」觀看。</p>"
                + "</body></html>";
        web.loadDataWithBaseURL("https://com.ailivetranslate.app", html,
                "text/html", "UTF-8", null);
        biliInfo.setText(reason
                + "點「在 Bilibili 開啟」觀看。");
        setStatus("Bilibili：無法在此播放。" + reason);
    }

    private void playBilibili(BilibiliCore.Ref ref) {
        stopBiliCues();
        biliRef = ref;
        biliMode = "embed";
        playingYtId = null;
        video.stopPlayback(); hlsStarted = false;
        video.setVisibility(View.GONE); web.setVisibility(View.VISIBLE);
        biliBar.setVisibility(View.VISIBLE);
        biliChips.removeAllViews();
        String loginNote = "官方字幕需 B站 QR 登入；不登入按開始翻譯用辨識字幕。";
        if (ref.isLive()) {
            loadBiliEmbed(ref);
            biliInfo.setText("Bilibili 直播 " + ref.roomId + "。" + loginNote);
            setStatus("Bilibili 直播，播不了切活動版播放器。");
            return;
        }
        // v1.6.20 先查影片狀態再決定播放方式，不先載可能出錯的嵌入頁：
        // 允許轉載→官方嵌入（完整參數）；禁止轉載→官方頁面；
        // 刪除/地區/登入→明示原因停管線；查不到→照常嘗試嵌入。
        biliInfo.setText("查詢影片狀態中（是否禁止轉載/刪除/地區限制）…");
        setStatus("來源：Bilibili。查詢影片狀態後自動選播放方式…");
        showBiliLoading();
        net.execute(() -> {
            BilibiliCore.ViewInfo info = null;
            BilibiliCore.Verdict verdict;
            try {
                int apiCode = 0; String apiMsg = "";
                if (ref.kind == BilibiliCore.KIND_MD) {
                    JSONObject md = biliGetJson("https://api.bilibili.com"
                            + "/pgc/review/user?media_id=" + ref.mdId);
                    JSONObject media = md.optJSONObject("result") == null
                            ? null : md.optJSONObject("result")
                                    .optJSONObject("media");
                    long ss = media == null ? 0
                            : media.optLong("season_id", 0);
                    if (ss == 0) throw new Exception("md 連結轉換失敗");
                    ref.ssId = String.valueOf(ss);
                    ref.kind = BilibiliCore.KIND_SS;
                }
                if (ref.kind == BilibiliCore.KIND_EP
                        || ref.kind == BilibiliCore.KIND_SS) {
                    String q = !ref.epId.isEmpty() ? "ep_id=" + ref.epId
                            : "season_id=" + ref.ssId;
                    JSONObject root = biliGetJson("https://api.bilibili.com"
                            + "/pgc/view/web/season?" + q);
                    apiCode = root.optInt("code", 0);
                    apiMsg = root.optString("message", "");
                    info = BilibiliCore.parseSeason(root);
                } else {
                    LinkedHashMap<String, String> params =
                            new LinkedHashMap<>();
                    if (!ref.bvid.isEmpty()) params.put("bvid", ref.bvid);
                    else params.put("aid", ref.aid);
                    JSONObject root = biliSignedGet(
                            "https://api.bilibili.com/x/web-interface/wbi/view",
                            params);
                    apiCode = root.optInt("code", 0);
                    apiMsg = root.optString("message", "");
                    info = BilibiliCore.parseView(root);
                }
                if (info != null) {
                    if (!info.bvid.isEmpty()) ref.bvid = info.bvid;
                    if (!info.aid.isEmpty() && !"0".equals(info.aid))
                        ref.aid = info.aid;
                    // 依 p 選正確 cid（錯誤 cid 由 API 更正、p 超界夾住）
                    if (!info.parts.isEmpty()) {
                        int idx = Math.max(0, Math.min(
                                info.parts.size() - 1,
                                (ref.p > 0 ? ref.p : 1) - 1));
                        BilibiliCore.Part cur = info.parts.get(idx);
                        if (ref.kind == BilibiliCore.KIND_EP
                                || ref.kind == BilibiliCore.KIND_SS) {
                            if (ref.epId.isEmpty()
                                    && !cur.epId.isEmpty())
                                ref.epId = cur.epId;
                            if (!cur.bvid.isEmpty()) ref.bvid = cur.bvid;
                            if (!cur.aid.isEmpty()) ref.aid = cur.aid;
                        } else {
                            ref.p = cur.page > 0 ? cur.page : idx + 1;
                        }
                        ref.cid = cur.cid;
                    } else if (!info.cid.isEmpty()
                            && !"0".equals(info.cid)) {
                        ref.cid = info.cid;
                    }
                }
                verdict = BilibiliCore.verdict(apiCode, apiMsg, info);
            } catch (Exception e) {
                verdict = new BilibiliCore.Verdict(
                        BilibiliCore.VERDICT_UNKNOWN,
                        "讀不到影片資訊（" + e.getMessage()
                                + "），仍嘗試以官方播放器播放；"
                                + "若出現官方錯誤頁，可能是禁止轉載、"
                                + "刪除或地區/會員限制，點"
                                + "「在 Bilibili 開啟」確認。");
            }
            final BilibiliCore.ViewInfo fInfo = info;
            final BilibiliCore.Verdict fVerdict = verdict;
            ui.post(() -> {
                if (biliRef != ref) return; // 已切換其他影片
                if (fInfo != null) renderBiliChips(ref, fInfo);
                switch (fVerdict.kind) {
                    case BilibiliCore.VERDICT_OFFICIAL_PAGE:
                        loadBiliOfficialPage(ref, fVerdict.message);
                        break;
                    case BilibiliCore.VERDICT_BLOCKED:
                        showBiliBlocked(ref, fVerdict.message);
                        break;
                    default:
                        loadBiliEmbed(ref);
                        biliInfo.setText(fVerdict.message + loginNote);
                        setStatus("Bilibili 官方播放器。");
                        break;
                }
            });
            // 官方字幕狀態（只查狀態不取軌）
            try {
                if (!ref.aid.isEmpty() && !ref.cid.isEmpty()
                        && !"blocked".equals(biliMode)) {
                    JSONObject pv2 = biliGetJson("https://api.bilibili.com"
                            + "/x/player/v2?aid=" + ref.aid + "&cid="
                            + ref.cid + "&subtitle=1");
                    String state = BilibiliCore.subtitleState(pv2);
                    ui.post(() -> {
                        if (biliRef != ref
                                || "blocked".equals(biliMode)) return;
                        biliInfo.setText(biliInfo.getText() + "\n"
                                + ("need_login".equals(state)
                                        ? "官方字幕需登入（B站 QR）。"
                                        : "has_tracks".equals(state)
                                                ? "官方 CC 請點播放器 CC。"
                                                : "無公開官方字幕軌。"));
                    });
                }
            } catch (Exception ignored) {}
        });
    }

    private void showBiliLoading() {
        setWebDesktopUa(false);
        String html = "<!DOCTYPE html><html><head><meta name=\"viewport\" "
                + "content=\"width=device-width,initial-scale=1\"></head>"
                + "<body style=\"margin:0;background:#000;color:#cfd3dd;"
                + "font-family:sans-serif;padding:24px\">"
                + "查詢 Bilibili 影片狀態中…</body></html>";
        web.loadDataWithBaseURL("https://com.ailivetranslate.app", html,
                "text/html", "UTF-8", null);
    }

    private void renderBiliChips(BilibiliCore.Ref ref,
                                 BilibiliCore.ViewInfo info) {
        biliChips.removeAllViews();
        if (!info.title.isEmpty())
            setStatus("Bilibili：" + info.title + "｜字幕模式：" + modeName()
                    + (info.pay ? "｜可能需會員/付費" : ""));
        if (info.parts.size() <= 1) return;
        for (BilibiliCore.Part part : info.parts) {
            Button chip = btn(part.label.trim());
            chip.setMinWidth(0); chip.setMinHeight(dp(48));
            chip.setOnClickListener(v -> {
                if (!part.epId.isEmpty()) {
                    ref.epId = part.epId; ref.kind = BilibiliCore.KIND_EP;
                }
                ref.cid = part.cid;
                if (!part.bvid.isEmpty()) ref.bvid = part.bvid;
                if (!part.aid.isEmpty()) ref.aid = part.aid;
                if (part.page > 0) ref.p = part.page;
                if ("official".equals(biliMode))
                    loadBiliOfficialPage(ref,
                            "UP 主禁止轉載（no_reprint），官方外鏈嵌入"
                                    + "播放器會拒絕播放。");
                else if (!"blocked".equals(biliMode))
                    loadBiliEmbed(ref);
                toast("已切換：" + part.label.trim()
                        + (part.badgeVip ? "（會員集，官方播放器判定）" : ""));
            });
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(6);
            chip.setLayoutParams(lp);
            biliChips.addView(chip);
        }
    }

    /** b23.tv 跟隨重定向（不帶 Cookie，最終 host 必須 *.bilibili.com）。 */
    private String resolveB23(String shortUrl) throws Exception {
        String url = shortUrl;
        for (int i = 0; i < 5; i++) {
            HttpURLConnection c = open(url, "GET", 15000);
            c.setInstanceFollowRedirects(false);
            c.setRequestProperty("User-Agent",
                    "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
                            + "Chrome/120.0 Mobile Safari/537.36");
            int code = c.getResponseCode();
            if (code >= 300 && code < 400) {
                String loc = c.getHeaderField("Location");
                if (loc == null || loc.isEmpty()) break;
                url = loc.startsWith("http") ? loc
                        : new URL(new URL(url), loc).toString();
                continue;
            }
            break;
        }
        if (!BilibiliCore.allowedHost(url))
            throw new Exception("短連結最終網址不在 bilibili.com，已拒絕");
        return url;
    }

    // ---- WBI 原生 HTTP（裝置直連，無 CORS；快取金鑰 10 分、限流 1 req/s） ----
    private synchronized String wbiMixin() throws Exception {
        if (!wbiMixin.isEmpty()
                && System.currentTimeMillis() - wbiMixinAt < 600000)
            return wbiMixin;
        JSONObject nav = biliGetJson("https://api.bilibili.com/x/web-interface/nav");
        String[] keys = BilibiliCore.navKeys(nav);
        if (keys == null) throw new Exception("取不到 WBI 金鑰");
        wbiMixin = BilibiliCore.mixinKey(keys[0], keys[1]);
        wbiMixinAt = System.currentTimeMillis();
        return wbiMixin;
    }

    private JSONObject biliSignedGet(String base,
            LinkedHashMap<String, String> params) throws Exception {
        if (System.currentTimeMillis() < biliBackoffUntil)
            throw new Exception("Bilibili 暫時限制查詢（風控退避中），"
                    + "已停止自動重試，請稍後再試或直接貼連結播放");
        String query = BilibiliCore.signQuery(params, wbiMixin(),
                System.currentTimeMillis() / 1000);
        try {
            return biliGetJson(base + "?" + query);
        } catch (Exception e) {
            if (e.getMessage() != null && e.getMessage().contains("412")) {
                // 簽名失效與風控外觀相似：刷新金鑰重簽一次，仍失敗退避
                wbiMixin = ""; wbiMixinAt = 0;
                String q2 = BilibiliCore.signQuery(params, wbiMixin(),
                        System.currentTimeMillis() / 1000);
                try { return biliGetJson(base + "?" + q2); }
                catch (Exception e2) {
                    biliBackoffUntil = System.currentTimeMillis() + 300000;
                    throw new Exception("Bilibili 暫時限制查詢（412 風控），"
                            + "已停止自動重試並退避 5 分鐘。請稍後再搜尋，"
                            + "或直接貼上影片連結播放/按「開平台搜尋」");
                }
            }
            throw e;
        }
    }

    private JSONObject biliGetJson(String url) throws Exception {
        synchronized (this) {
            long wait = biliLastReqAt + 1000 - System.currentTimeMillis();
            if (wait > 0) Thread.sleep(wait);
            biliLastReqAt = System.currentTimeMillis();
        }
        HttpURLConnection c = open(url, "GET", 20000);
        c.setRequestProperty("User-Agent",
                "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
                        + "(KHTML, like Gecko) Chrome/120.0.6099.43 Mobile Safari/537.36");
        c.setRequestProperty("Referer", "https://www.bilibili.com/");
        // v1.6.28：只對 bilibili.com 官方網域帶 cookie：匿名
        // buvid（官方 finger/spi 發給瀏覽器，留言 -352 必需）＋
        // 已登入時自己的 session；其他網域不送。
        if (BilibiliCore.allowedHost(url)) {
            StringBuilder cookie = new StringBuilder(
                    BilibiliCore.buvidCookieHeader(
                            prefs.getString("biliBuvid3", ""),
                            prefs.getString("biliBuvid4", "")));
            Map<String, String> session = biliSession();
            if (session != null) {
                if (cookie.length() > 0) cookie.append("; ");
                cookie.append(BiliQrCore.cookieHeader(session));
            }
            if (cookie.length() > 0)
                c.setRequestProperty("Cookie", cookie.toString());
        }
        int code = c.getResponseCode();
        InputStream in = code >= 200 && code < 300
                ? c.getInputStream() : c.getErrorStream();
        String text = "";
        if (in != null) {
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] b = new byte[16384]; int n;
            while ((n = in.read(b)) > 0 && o.size() < 2000000) o.write(b, 0, n);
            text = new String(o.toByteArray(), StandardCharsets.UTF_8);
        }
        if (code == 412) throw new Exception("HTTP 412 request was banned");
        if (code < 200 || code >= 300)
            throw new Exception("HTTP " + code);
        JSONObject j = new JSONObject(text);
        int apiCode = j.optInt("code", 0);
        if (apiCode == -412 || apiCode == -403)
            throw new Exception("HTTP 412 code=" + apiCode);
        return j;
    }

    // ---- Bilibili 直播彈幕唯讀（getDanmuInfo 匿名 token＋WebSocket） ----
    private void chatBilibiliLoop(int gen, String roomId) {
        int failures = 0;
        while (gen == chatGen && failures < 3) {
            try {
                LinkedHashMap<String, String> params = new LinkedHashMap<>();
                params.put("id", roomId); params.put("type", "0");
                JSONObject info = biliSignedGet("https://api.live.bilibili.com"
                        + "/xlive/web-room/v1/index/getDanmuInfo", params);
                String[] di = BilibiliCore.danmuInfo(info);
                if (di == null)
                    throw new Exception("getDanmuInfo 無 token（code="
                            + info.optInt("code", -1) + "，可能未開播/風控）");
                danmuWebSocket(gen, roomId, di[0], di[1],
                        Integer.parseInt(di[2]));
                failures++;
                if (gen == chatGen) {
                    chatSetState("彈幕連線中斷，自動重連（" + failures + "/3）…");
                    Thread.sleep(3000L * failures);
                }
            } catch (Exception e) {
                failures++;
                if (gen != chatGen) return;
                if (failures >= 3) {
                    chatSetState("Bilibili 彈幕接不到（" + e.getMessage()
                            + "）。已降級：播放與字幕翻譯不受影響，"
                            + "彈幕可在官方播放器開啟彈幕看原文。");
                    return;
                }
                try { Thread.sleep(3000L * failures); }
                catch (InterruptedException ie) { return; }
            }
        }
    }

    /** 最小 WebSocket client（wss，client frame 遮罩，ping→pong）。 */
    private void danmuWebSocket(int gen, String roomId, String token,
                                String host, int port) throws Exception {
        javax.net.ssl.SSLSocketFactory factory =
                (javax.net.ssl.SSLSocketFactory)
                        javax.net.ssl.SSLSocketFactory.getDefault();
        java.net.Socket socket = factory.createSocket(host, port);
        biliSocket = socket;
        socket.setSoTimeout(45000);
        try {
            java.io.OutputStream out = socket.getOutputStream();
            InputStream in = socket.getInputStream();
            byte[] keyBytes = new byte[16];
            new java.security.SecureRandom().nextBytes(keyBytes);
            String key = Base64.encodeToString(keyBytes, Base64.NO_WRAP);
            String handshake = "GET /sub HTTP/1.1\r\nHost: " + host + ":" + port
                    + "\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                    + "Sec-WebSocket-Key: " + key + "\r\n"
                    + "Sec-WebSocket-Version: 13\r\n"
                    + "User-Agent: Mozilla/5.0 (Linux; Android 13) "
                    + "AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36\r\n"
                    + "Origin: https://live.bilibili.com\r\n\r\n";
            out.write(handshake.getBytes(StandardCharsets.UTF_8));
            out.flush();
            StringBuilder head = new StringBuilder();
            int matched = 0;
            while (matched < 4) {
                int ch = in.read();
                if (ch < 0) throw new Exception("WebSocket 握手被關閉");
                head.append((char) ch);
                matched = (ch == '\r' && (matched == 0 || matched == 2)) ? matched + 1
                        : (ch == '\n' && (matched == 1 || matched == 3)) ? matched + 1
                        : 0;
                if (head.length() > 8192) throw new Exception("握手回應過大");
            }
            if (!head.toString().contains("101"))
                throw new Exception("WebSocket 握手失敗："
                        + head.toString().split("\r\n")[0]);
            JSONObject auth = new JSONObject();
            auth.put("uid", 0); auth.put("roomid", Long.parseLong(roomId));
            auth.put("protover", 2); auth.put("platform", "web");
            auth.put("type", 2); auth.put("key", token);
            wsSend(out, BilibiliCore.danmuPacket(7,
                    auth.toString().getBytes(StandardCharsets.UTF_8)));
            chatPolls++;
            long lastHeartbeat = System.currentTimeMillis();
            ByteArrayOutputStream fragment = new ByteArrayOutputStream();
            while (gen == chatGen) {
                if (System.currentTimeMillis() - lastHeartbeat > 30000) {
                    wsSend(out, BilibiliCore.danmuPacket(2,
                            "[object Object]".getBytes(StandardCharsets.UTF_8)));
                    lastHeartbeat = System.currentTimeMillis();
                }
                int b0 = in.read();
                if (b0 < 0) return;
                int b1 = in.read();
                if (b1 < 0) return;
                boolean fin = (b0 & 0x80) != 0;
                int opcode = b0 & 0x0f;
                long len = b1 & 0x7f;
                if (len == 126) len = (readByte(in) << 8) | readByte(in);
                else if (len == 127) {
                    len = 0;
                    for (int i = 0; i < 8; i++) len = (len << 8) | readByte(in);
                }
                if ((b1 & 0x80) != 0) { // server 不應遮罩，仍處理
                    byte[] mask = readExact(in, 4);
                    byte[] payload = readExact(in, (int) len);
                    for (int i = 0; i < payload.length; i++)
                        payload[i] ^= mask[i % 4];
                    handleWsFrame(out, opcode, fin, payload, fragment, gen);
                } else {
                    byte[] payload = readExact(in, (int) len);
                    handleWsFrame(out, opcode, fin, payload, fragment, gen);
                }
                if (opcode == 8) return;
            }
        } finally {
            try { socket.close(); } catch (Exception ignored) {}
            if (biliSocket == socket) biliSocket = null;
        }
    }

    private int readByte(InputStream in) throws Exception {
        int b = in.read();
        if (b < 0) throw new Exception("連線關閉");
        return b;
    }
    private byte[] readExact(InputStream in, int n) throws Exception {
        byte[] buf = new byte[n];
        int off = 0;
        while (off < n) {
            int r = in.read(buf, off, n - off);
            if (r < 0) throw new Exception("連線關閉");
            off += r;
        }
        return buf;
    }
    private void handleWsFrame(java.io.OutputStream out, int opcode,
            boolean fin, byte[] payload, ByteArrayOutputStream fragment,
            int gen) throws Exception {
        if (opcode == 9) { // ping → pong（遮罩）
            wsSendFrame(out, 10, payload);
            return;
        }
        if (opcode == 2 || opcode == 0) {
            fragment.write(payload, 0, payload.length);
            if (!fin) return;
            byte[] full = fragment.toByteArray();
            fragment.reset();
            boolean[] authOk = {false};
            java.util.List<BilibiliCore.DanmuMsg> msgs =
                    BilibiliCore.parseDanmuPayload(full, authOk);
            if (authOk[0])
                chatSetState("彈幕已連線（唯讀，暱稱可能遮罩；"
                        + "依聊天預設偵測/去重/抽樣/重要優先翻譯）");
            for (BilibiliCore.DanmuMsg m : msgs) {
                LiveChat.Msg msg = new LiveChat.Msg(
                        "", m.author, m.text);
                msg.priority = m.priority;
                msg.badge = m.badge;
                msg.timestampMs = System.currentTimeMillis();
                chatOnMessage(msg);
            }
        }
    }
    private void wsSend(java.io.OutputStream out, byte[] payload)
            throws Exception {
        wsSendFrame(out, 2, payload);
    }
    private synchronized void wsSendFrame(java.io.OutputStream out, int opcode,
                                          byte[] payload) throws Exception {
        byte[] mask = new byte[4];
        new java.security.SecureRandom().nextBytes(mask);
        ByteArrayOutputStream frame = new ByteArrayOutputStream();
        frame.write(0x80 | opcode);
        if (payload.length < 126) frame.write(0x80 | payload.length);
        else if (payload.length < 65536) {
            frame.write(0x80 | 126);
            frame.write((payload.length >>> 8) & 0xff);
            frame.write(payload.length & 0xff);
        } else {
            frame.write(0x80 | 127);
            for (int i = 7; i >= 0; i--)
                frame.write((int) ((payload.length >>> (8 * i)) & 0xff));
        }
        frame.write(mask, 0, 4);
        for (int i = 0; i < payload.length; i++)
            frame.write(payload[i] ^ mask[i % 4]);
        out.write(frame.toByteArray());
        out.flush();
    }

    /** 發言草稿：中文→直播語言（語氣可選），預覽確認後複製貼上，
     *  不自動送出、不擷取 Cookie。 */
    private void biliDraftPreview(boolean openApp) {
        String text = chatSendInput == null ? ""
                : chatSendInput.getText().toString().trim();
        if (text.isEmpty()) { toast("先輸入要發送的訊息"); return; }
        String liveLang = sourceBase();
        final String tgtCode = ("auto".equals(liveLang)
                || "zh-TW".equals(liveLang)) ? "zh-CN" : liveLang;
        final String tgtName = "zh-CN".equals(tgtCode) ? "簡體中文"
                : LiveChat.langLabel(tgtCode);
        final String[] tones = {"general", "polite", "casual", "fan"};
        final String tone = tones[prefIdx("draftToneIdx", 0, 4)];
        if (chatSendBtn != null) chatSendBtn.setEnabled(false);
        net.execute(() -> {
            String out = null, engine = "";
            try {
                if (indexTemplateEnabled() || cloudEnabledFor("video")) {
                    out = cloudTranslateKind(text, tgtCode, tgtName,
                            "draft", tone);
                    engine = currentTranslateEngineName();
                }
            } catch (Exception e) {
                out = null;
            }
            if (out == null || out.trim().isEmpty()) {
                // 退回 ML Kit（zh-TW→zh-CN 同為 zh 模型時保留原文並明示）
                ui.post(() -> {
                    if (chatSendBtn != null) chatSendBtn.setEnabled(true);
                    if ("zh-CN".equals(tgtCode)) {
                        showDraftDialog(text, text, tgtName, tone,
                                "未啟用翻譯範本/雲端，簡體轉換需範本；"
                                        + "先複製原文，繁體多半可直接貼上", openApp);
                    } else {
                        translateForSendDraft(text, tgtCode, tgtName, tone,
                                openApp);
                    }
                });
                return;
            }
            final String fOut = out.trim(), fEngine = engine;
            ui.post(() -> {
                if (chatSendBtn != null) chatSendBtn.setEnabled(true);
                showDraftDialog(text, fOut, tgtName, tone, fEngine, openApp);
            });
        });
    }
    private void translateForSendDraft(String text, String tgtCode,
            String tgtName, String tone, boolean openApp) {
        String srcMl = mlLang("zh-TW"), tgtMl = mlLang(tgtCode);
        Translator tr = Translation.getClient(new TranslatorOptions.Builder()
                .setSourceLanguage(srcMl).setTargetLanguage(tgtMl).build());
        tr.downloadModelIfNeeded(new DownloadConditions.Builder().build())
                .addOnSuccessListener(v -> tr.translate(text)
                        .addOnSuccessListener(out -> showDraftDialog(
                                text, out, tgtName, tone,
                                "ML Kit（語氣調整需翻譯範本）", openApp))
                        .addOnFailureListener(e -> toast(
                                "草稿翻譯失敗：" + e.getMessage())))
                .addOnFailureListener(e -> toast(
                        "翻譯模型下載失敗：" + e.getMessage()));
    }
    private void showDraftDialog(String original, String translated,
            String tgtName, String tone, String engine, boolean openApp) {
        String toneName = "polite".equals(tone) ? "禮貌"
                : "casual".equals(tone) ? "口語"
                : "fan".equals(tone) ? "粉絲應援" : "一般";
        boolean canSend = biliLoggedIn() && biliRef != null
                && biliRef.isLive();
        AlertDialog.Builder builder = new AlertDialog.Builder(this)
                .setTitle("發言草稿預覽（" + tgtName + "・" + toneName + "）")
                .setMessage("原文：" + original + "\n譯文：" + translated
                        + "\n引擎：" + engine
                        + (canSend
                                ? "\n\n按送出才會送彈幕。"
                                : "\n\n未登入：複製到官方 App 貼上，或 B站 QR 登入後送出。"))
                .setNegativeButton("取消", null);
        if (canSend) {
            builder.setPositiveButton("送出彈幕（已預覽）",
                    (d, w) -> sendBiliDanmaku(translated));
            builder.setNeutralButton("複製譯文", (d, w) -> {
                copyToClipboard("聊天譯文", translated);
                toast("已複製譯文，到 Bilibili 貼上送出");
            });
        } else {
            builder.setPositiveButton("複製譯文", (d, w) -> {
                copyToClipboard("聊天譯文", translated);
                toast("已複製譯文，到 Bilibili 貼上送出");
            });
            builder.setNeutralButton("B站 QR 登入",
                    (d, w) -> startBiliQrLogin());
        }
        builder.show();
    }

    private void collapseSearchAndShowStage() {
        if (searchBody != null) {
            searchBody.setVisibility(View.GONE);
            prefs.edit().putBoolean("searchCollapsed", true).apply();
            if (searchCollapseBtn != null) searchCollapseBtn.setText("展開");
        }
        if (mainScroll != null && stage != null)
            mainScroll.postDelayed(() -> mainScroll.smoothScrollTo(
                    0, Math.max(0, stage.getTop() - dp(12))), 250);
    }
    private void playUrl(String url) {
        if (url.isEmpty()) { toast("先貼上直播連結，或按「貼上連結」"); updateReadyInfo(); return; }
        saveSettings();
        BilibiliCore.Ref bili = BilibiliCore.parse(url);
        if (bili != null && bili.kind == BilibiliCore.KIND_SHORT) {
            setStatus("解析 b23.tv 短連結中（跟隨重定向，不帶 Cookie）…");
            net.execute(() -> {
                try {
                    String resolved = resolveB23(bili.shortUrl);
                    ui.post(() -> { urlInput.setText(resolved); playUrl(resolved); });
                } catch (Exception e) {
                    setStatus("b23.tv 短連結解析失敗：" + e.getMessage()
                            + "。請改貼完整 Bilibili 連結。");
                }
            });
            return;
        }
        currentUrl = url;
        if (bili != null) {
            prefs.edit().putString("recentUrl", url).apply();
            chatOnUrl(url);
            collapseSearchAndShowStage();
            playBilibili(bili);
            updateReadyInfo();
            return;
        }
        if (biliBar != null) biliBar.setVisibility(View.GONE);
        biliRef = null;
        prefs.edit().putString("recentUrl", url).apply();
        chatOnUrl(url); // v1.6.9 自動辨識平台連公開聊天（免登入免金鑰）
        collapseSearchAndShowStage();
        updateReadyInfo();
        String ytId = youtubeId(url);
        playingYtId = ytId;
        setWebDesktopUa(false); // 桌面 UA 只限 Bilibili
        if (url.contains(".m3u8")) {
            web.setVisibility(View.GONE); video.setVisibility(View.VISIBLE);
            video.setVideoURI(Uri.parse(url));
            hlsStarted = false;
            video.setOnPreparedListener(mp -> { hlsPlayer = mp; hlsStarted = true; video.start(); });
            video.setOnErrorListener((mp, w, e) -> {
                setStatus("HLS 播放失敗（錯誤碼 " + w + "/" + e + "），請確認連結可公開存取。");
                return true;
            });
            setStatus("來源：HLS 串流（原生播放器）。字幕模式：" + modeName());
        } else if (ytId != null) {
            video.stopPlayback(); hlsStarted = false; video.setVisibility(View.GONE);
            web.setVisibility(View.VISIBLE);
            // v1.5.3：YouTube 2025-07 新增錯誤 153、2025-10 起嵌入播放強制
            // HTTP Referer 識別 App（https://+applicationId），無 Referer 會
            // 封鎖/一直轉圈。改官方 IFrame 嵌入：baseURL 與 origin 皆用
            // https://com.ailivetranslate.app（v1.1 用 youtube.com 是錯的，
            // v1.2 行動版觀看頁在 WebView 也易被擋）。enablejsapi 供播放守護
            // 以 postMessage 監看狀態/恢復播放；cc 參數開啟官方字幕自動翻譯。
            String tgt = targetLang();
            String embed = "https://www.youtube.com/embed/" + ytId
                    + "?autoplay=1&playsinline=1&enablejsapi=1&rel=0"
                    + "&origin=https://com.ailivetranslate.app"
                    + "&cc_load_policy=" + (prefs.getBoolean("playerCcOn", true) ? 1 : 0)
                    + "&hl=" + tgt + "&cc_lang_pref=" + tgt;
            String html = "<!DOCTYPE html><html><head><meta name=\"viewport\" "
                    + "content=\"width=device-width,initial-scale=1\">"
                    + "<style>html,body{margin:0;padding:0;background:#000;height:100%}"
                    + "iframe{border:0;width:100%;height:100%;display:block}</style></head>"
                    + "<body><iframe id=\"yt\" src=\"" + embed + "\" "
                    + "allow=\"autoplay; encrypted-media; picture-in-picture; fullscreen\" "
                    + "allowfullscreen referrerpolicy=\"strict-origin-when-cross-origin\">"
                    + "</iframe></body></html>";
            web.loadDataWithBaseURL("https://com.ailivetranslate.app", html,
                    "text/html", "UTF-8", null);
            setStatus("YouTube 播放中，按開始翻譯看字幕。");
        } else if (url.contains("twitch.tv/")) {
            video.stopPlayback(); hlsStarted = false; video.setVisibility(View.GONE);
            web.setVisibility(View.VISIBLE);
            String ch = url.replaceAll(".*twitch\\.tv/([A-Za-z0-9_]+).*", "$1");
            // v1.2：同 YouTube，改載入行動版頻道頁，避免嵌入 parent 驗證失敗。
            web.loadUrl("https://m.twitch.tv/" + ch);
            setStatus("Twitch 播放中，播不了點外部開啟。");
        } else {
            video.stopPlayback(); hlsStarted = false; video.setVisibility(View.GONE);
            web.setVisibility(View.VISIBLE);
            web.loadUrl(url.startsWith("http") ? url : "https://" + url);
            setStatus("網頁播放中。");
        }
    }

    private String youtubeId(String url) {
        return LiveChat.youtubeId(url);
    }

    // ---------- 主按鈕 / 模式啟停 ----------
    private void toggleMain() {
        saveSettings();
        String typed = urlInput.getText().toString().trim();
        boolean anyActive = internalActive || deviceActive || streamActive || recording;
        // v1.6.8：直播連結只屬於影片翻譯。語音翻譯共用此啟停路徑，
        // 不得因沒貼連結被擋下，也不得自動播放殘留的影片連結。
        if (featureIdx == 0 && !anyActive && !typed.isEmpty() && !typed.equals(currentUrl)) playUrl(typed);
        else if (featureIdx == 0 && !anyActive && typed.isEmpty() && currentUrl.isEmpty() && mode() != MODE_STREAM) {
            toast("先貼上直播連結"); setStatus("還沒貼連結：複製 YouTube/Twitch 直播連結後按「貼上連結」，再按開始翻譯。");
            updateReadyInfo(); return;
        }
        updateReadyInfo();
        int m = mode();
        if (modelDownloading) { modelDownloading = false; updateMainButton();
            setStatus("模型下載已取消，之後按開始會重新下載。"); return; }
        if (m == MODE_INTERNAL) {
            if (internalActive) { stopInternal(); return; }
            startInternal();
        } else if (m == MODE_DEVICE) {
            if (deviceActive) { stopDevice(); return; }
            if (!SpeechRecognizer.isRecognitionAvailable(this)) {
                setStatus("此裝置沒有可用的語音辨識服務（SpeechRecognizer 不可用），裝置端模式無法使用。"
                        + "請改用「本地版串流」或「麥克風→後端」模式。");
                toast("此裝置無辨識服務");
                return;
            }
            if (!ensureMicPermission(MODE_DEVICE)) return;
            startDevice();
        } else if (m == MODE_STREAM) {
            if (streamActive) { stopStream(true); return; }
            startStream();
        } else {
            toggleMic();
        }
    }

    private boolean ensureMicPermission(int forMode) {
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO)
                == PackageManager.PERMISSION_GRANTED) return true;
        pendingStartMode = forMode;
        requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, 1);
        setStatus("需要麥克風權限才能收音翻譯，請允許後自動開始。");
        return false;
    }

    @Override public void onRequestPermissionsResult(int code, String[] perms, int[] res) {
        super.onRequestPermissionsResult(code, perms, res);
        if (code == 2) {
            int side = convPendingSide; convPendingSide = -1;
            if (res.length > 0 && res[0] == PackageManager.PERMISSION_GRANTED && side >= 0)
                startConvRecording(side);
            else convSetInfo("麥克風權限被拒絕，無法對話翻譯。請到系統設定→應用程式→愛翻譯→權限開啟麥克風，再按說話按鈕。");
            return;
        }
        if (code == 1) {
            int forMode = pendingStartMode;
            pendingStartMode = -1;
            if (res.length > 0 && res[0] == PackageManager.PERMISSION_GRANTED) {
                if (forMode == MODE_DEVICE) startDevice();
                else if (forMode == MODE_INTERNAL) startInternal();
                else startMic();
            } else {
                setStatus("錄音權限被拒絕，無法收音/擷取音訊翻譯（內部音訊擷取依 Android 規定也需要錄音權限）。"
                        + "可到系統設定→應用程式→愛翻譯→權限開啟，或改用「本地版串流」模式。");
            }
        }
    }

    private void stopAllModes() {
        if (internalActive) stopInternal();
        if (deviceActive) stopDevice();
        if (streamActive) stopStream(true);
        if (recording) stopMic();
    }

    // ---------- 裝置端模式：SpeechRecognizer + ML Kit ----------
    private void startDevice() {
        deviceActive = true;
        playbackResumeCount = 0;
        requestPlaybackFocus();
        startPlaybackGuard();
        deviceErrorStreak = 0;
        deviceFinalCount = 0;
        updateMainButton();
        String src = sourceTag().isEmpty() ? "自動（裝置預設）" : SRC_NAMES[sourceSpinner.getSelectedItemPosition()];
        setMicInfo("裝置端：辨識語言 " + src + "｜辨識＝裝置辨識服務（可能走網路，非完全離線）"
                + "｜翻譯＝ML Kit 裝置端模型（目標 " + targetLang() + "→ML Kit 代碼 " + mlLang(targetLang()) + "）");
        setStatus("裝置端模式啟動中…不要戴耳機、音量開大，麥克風聽喇叭聲音。");
        preloadModelIfExplicit();
        beginListening();
    }

    private void stopDevice() {
        deviceActive = false;
        if (!recording) abandonPlaybackFocus();
        ui.removeCallbacks(deviceRestartRunnable);
        destroyRecognizer();
        volumeBar.setProgress(0);
        setMicInfo("裝置端：已停止（共辨識 " + deviceFinalCount + " 句）");
        updateMainButton();
    }

    private void destroyRecognizer() {
        if (recognizer != null) {
            try { recognizer.cancel(); } catch (Exception ignored) {}
            try { recognizer.destroy(); } catch (Exception ignored) {}
            recognizer = null;
        }
    }
    private void cancelRecognizer() {
        if (recognizer != null) {
            try { recognizer.cancel(); } catch (Exception ignored) {}
        }
    }

    private void beginListening() {
        if (!deviceActive) return;
        try {
            if (recognizer == null) {
                recognizer = SpeechRecognizer.createSpeechRecognizer(this);
                recognizer.setRecognitionListener(deviceListener);
            }
            Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                    RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
            intent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true);
            intent.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1);
            intent.putExtra(RecognizerIntent.EXTRA_CALLING_PACKAGE, getPackageName());
            // 拉長單次聆聽、減少重啟次數，避免頻繁搶音訊焦點中斷播放（v1.4；
            // 部分辨識服務可能忽略這些參數）
            intent.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_MINIMUM_LENGTH_MILLIS, 3000L);
            intent.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 1500L);
            intent.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, 1500L);
            String tag = sourceTag();
            if (!tag.isEmpty()) intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, tag);
            // 不強制 EXTRA_PREFER_OFFLINE：裝置未下載離線語音包時會直接失敗；
            // 辨識服務可能走網路，狀態列已誠實標示。
            recognizer.startListening(intent);
        } catch (Exception e) {
            setStatus("裝置辨識啟動失敗：" + e.getMessage() + "，稍後自動重試…");
            scheduleDeviceRestart(1500);
        }
    }

    private void scheduleDeviceRestart(long delayMs) {
        if (!deviceActive) return;
        ui.removeCallbacks(deviceRestartRunnable);
        ui.postDelayed(deviceRestartRunnable, delayMs);
    }

    private String speechErrorText(int error) {
        switch (error) {
            case SpeechRecognizer.ERROR_AUDIO: return "錄音錯誤（麥克風被占用或裝置問題）";
            case SpeechRecognizer.ERROR_CLIENT: return "辨識用戶端錯誤";
            case SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS: return "麥克風權限不足";
            case SpeechRecognizer.ERROR_NETWORK: return "辨識服務網路錯誤（辨識可能需要網路）";
            case SpeechRecognizer.ERROR_NETWORK_TIMEOUT: return "辨識服務網路逾時";
            case SpeechRecognizer.ERROR_NO_MATCH: return "未辨識到語音（音量太小、無人聲或語言不符）";
            case SpeechRecognizer.ERROR_RECOGNIZER_BUSY: return "辨識服務忙碌中";
            case SpeechRecognizer.ERROR_SERVER: return "辨識伺服器錯誤";
            case SpeechRecognizer.ERROR_SPEECH_TIMEOUT: return "沒有偵測到說話（逾時）";
            default: return "辨識錯誤（代碼 " + error + "）";
        }
    }

    private final RecognitionListener deviceListener = new RecognitionListener() {
        @Override public void onReadyForSpeech(Bundle params) {
            if (deviceActive) setStatus("裝置端辨識中（裝置辨識服務）…等待語音，目標："
                    + LANG_NAMES[langSpinner.getSelectedItemPosition()]);
        }
        @Override public void onBeginningOfSpeech() {}
        @Override public void onRmsChanged(float rmsdB) {
            int vol = (int) Math.max(0, Math.min(100, (rmsdB + 2) * 8));
            ui.post(() -> volumeBar.setProgress(vol));
        }
        @Override public void onBufferReceived(byte[] buffer) {}
        @Override public void onEndOfSpeech() {}
        @Override public void onError(int error) {
            if (!deviceActive) return;
            deviceErrorStreak++;
            String msg = speechErrorText(error);
            if (error == SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS) {
                setStatus("裝置端辨識停止：" + msg + "。請到系統設定開啟麥克風權限，或改用本地版串流模式。");
                stopDevice();
                return;
            }
            long delay;
            if (error == SpeechRecognizer.ERROR_NO_MATCH
                    || error == SpeechRecognizer.ERROR_SPEECH_TIMEOUT) delay = 1200;
            else if (error == SpeechRecognizer.ERROR_RECOGNIZER_BUSY) delay = 2000;
            else delay = Math.min(5000, 1000L * deviceErrorStreak);
            setStatus("裝置端辨識：" + msg + "（連續 " + deviceErrorStreak + " 次），"
                    + (delay / 1000.0) + " 秒後自動重啟辨識…");
            if (error == SpeechRecognizer.ERROR_CLIENT
                    || error == SpeechRecognizer.ERROR_RECOGNIZER_BUSY) {
                destroyRecognizer(); // 重建 recognizer 避免卡在忙碌狀態
            }
            scheduleDeviceRestart(delay);
        }
        @Override public void onResults(Bundle results) {
            if (!deviceActive) return;
            deviceErrorStreak = 0;
            ArrayList<String> list = results.getStringArrayList(
                    SpeechRecognizer.RESULTS_RECOGNITION);
            String text = (list != null && !list.isEmpty()) ? list.get(0).trim() : "";
            if (!text.isEmpty()) {
                deviceFinalCount++;
                translateDevice(text, System.currentTimeMillis());
            } else {
                setStatus("裝置端辨識：這一句未辨識到文字，繼續聆聽…");
            }
            scheduleDeviceRestart(800);
        }
        @Override public void onPartialResults(Bundle partialResults) {
            if (!deviceActive) return;
            ArrayList<String> list = partialResults.getStringArrayList(
                    SpeechRecognizer.RESULTS_RECOGNITION);
            if (list != null && !list.isEmpty()) {
                String text = list.get(0).trim();
                if (!text.isEmpty()) ui.post(() -> showProvisionalPartial(text, null));
            }
        }
        @Override public void onEvent(int eventType, Bundle params) {}
    };

    // ML Kit 語言代碼：zh-TW/zh-CN 都對應 "zh" 中文模型（輸出偏簡體，
    // 目標繁體時譯文再經 TraditionalChinese 簡→繁轉換）
    private String mlLang(String code) {
        if (code == null) return TranslateLanguage.ENGLISH;
        if (code.startsWith("zh")) return TranslateLanguage.CHINESE;
        String ml = TranslateLanguage.fromLanguageTag(code);
        return ml != null ? ml : code.split("-")[0];
    }

    // 來源自動時依文字字元簡單偵測翻譯來源
    private String detectSourceBase(String text) {
        boolean kana = false, hangul = false, han = false, thai = false;
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if ((c >= 0x3040 && c <= 0x30FF) || (c >= 0x31F0 && c <= 0x31FF)) kana = true;
            else if (c >= 0xAC00 && c <= 0xD7AF) hangul = true;
            else if (c >= 0x0E00 && c <= 0x0E7F) thai = true;
            else if (c >= 0x4E00 && c <= 0x9FFF) han = true;
        }
        if (kana) return "ja";
        if (hangul) return "ko";
        if (thai) return "th";
        if (han) return "zh-TW";
        return "en";
    }

    private Translator translatorFor(String srcMl, String tgtMl) {
        String pair = srcMl + "->" + tgtMl;
        if (translator == null || !pair.equals(translatorPair)) {
            if (translator != null) { try { translator.close(); } catch (Exception ignored) {} }
            TranslatorOptions options = new TranslatorOptions.Builder()
                    .setSourceLanguage(srcMl)
                    .setTargetLanguage(tgtMl)
                    .build();
            translator = Translation.getClient(options);
            translatorPair = pair;
        }
        return translator;
    }

    private void preloadModelIfExplicit() {
        String base = sourceBase();
        if ("auto".equals(base)) {
            // v1.5.7 預載：來源自動時先預載上次偵測語言（預設英文）的 ML Kit 模型，
            // 第一句辨識完成即可直接翻譯，不等模型下載
            base = prefs.getString("lastDetectedBase", "en");
        }
        String srcMl = mlLang(base), tgtMl = mlLang(targetLang());
        if (srcMl.equals(tgtMl)) return;
        ensureModel(srcMl, tgtMl, null, 0);
    }

    // 確保 ML Kit 模型已下載；pendingText 非空時下載完成後翻譯該句
    private void ensureModel(String srcMl, String tgtMl, String pendingText, long pendingAt) {
        ensureModel(srcMl, tgtMl, pendingText, pendingAt, false);
    }
    private void ensureModel(String srcMl, String tgtMl, String pendingText,
                             long pendingAt, boolean provisional) {
        String pair = srcMl + "->" + tgtMl;
        Translator tr = translatorFor(srcMl, tgtMl);
        if (pair.equals(modelReadyPair)) {
            diagMlkitState = "已就緒（" + pair + "）";
            if (pendingText != null) doTranslate(tr, pendingText, pendingAt, srcMl, tgtMl, provisional);
            return;
        }
        // partial 先行譯文不排隊等模型下載，定稿句才排（不擋管線）
        if (pendingText != null && !provisional) { pendingFinalText = pendingText; pendingFinalAt = pendingAt; }
        if (provisional) return;
        if (pair.equals(modelDownloadingPair)) return;
        modelDownloadingPair = pair;
        diagMlkitState = "語言模型下載中（" + pair + "）";
        setMicInfo("ML Kit 語言模型下載中（" + pair + "，每語言約 30MB，首次需網路）…");
        setStatus("ML Kit 語言模型下載中（" + pair + "），下載完成後自動翻譯；辨識原文先顯示。");
        DownloadConditions conditions = new DownloadConditions.Builder().build();
        tr.downloadModelIfNeeded(conditions)
            .addOnSuccessListener(v -> {
                modelDownloadingPair = "";
                modelReadyPair = pair;
                diagMlkitState = "已就緒（" + pair + "）";
                setMicInfo("ML Kit 語言模型已就緒（" + pair + "），裝置端翻譯中。");
                if (pendingFinalText != null && pair.equals(translatorPair)) {
                    String t = pendingFinalText; long at = pendingFinalAt;
                    pendingFinalText = null;
                    doTranslate(tr, t, at, srcMl, tgtMl);
                }
            })
            .addOnFailureListener(e -> {
                modelDownloadingPair = "";
                diagMlkitState = "語言模型下載失敗（" + pair + "）";
                diagLastError = "ML Kit 模型下載失敗：" + e.getMessage();
                setStatus("ML Kit 語言模型下載失敗（" + pair + "）：" + e.getMessage()
                        + "。請確認網路（模型經 Google Play 服務下載）後再試；目前只顯示辨識原文。");
                if (pendingFinalText != null) {
                    showSubtitle(pendingFinalText, "");
                    pendingFinalText = null;
                }
            });
    }

    private void translateDevice(String text, long finalAt) {
        translateDevice(text, finalAt, null);
    }
    /** v1.6.20 斷句管線入口：辨識結果先進 Segmenter（停頓 0.8 秒/
     *  最大 7 秒定稿、碎片合併、連接詞延續），未完句先顯示原文
     *  partial（不加句點），定稿整句才翻譯替換。官方字幕/聊天/搜尋/
     *  純文字不經此路徑。 */
    private void translateDevice(String text, long finalAt,
                                 String detectedBase) {
        translateDevice(text, finalAt, detectedBase, -1);
    }
    /** speechEndedAtMs：音訊中語音實際結束時刻（切塊已等停頓，
     *  斷句停頓以此起算不重複計時，v1.6.21）。 */
    private void translateDevice(String text, long finalAt,
                                 String detectedBase, long speechEndedAtMs) {
        double now = System.currentTimeMillis() / 1000.0;
        java.util.List<SubtitlePipeline.Segment> segs;
        synchronized (segmenter) {
            segs = segmenter.ingest(text, true, now,
                    speechEndedAtMs > 0 ? speechEndedAtMs / 1000.0 : -1);
            diagSegmentInfo = segmenter.diagnostic();
        }
        if (segs.isEmpty()) {
            String partial;
            synchronized (segmenter) { partial = segmenter.partialText(); }
            if (!partial.isEmpty()) showProvisionalPartial(partial, detectedBase);
            scheduleSegmentTick(detectedBase);
            return;
        }
        for (SubtitlePipeline.Segment seg : segs)
            translateDeviceSentence(seg, finalAt, detectedBase);
        scheduleSegmentTick(detectedBase);
    }
    private void scheduleSegmentTick(String detectedBase) {
        // v1.6.21 依斷句截止時刻排程（原固定 850ms 且停頓重複
        // 計時）：音訊停頓已滿足時約 60ms 內定稿；新辨識結果到達
        // 時以世代號重新排程，舊排程作廢。
        final int gen = ++segmentTickGen;
        long delay;
        synchronized (segmenter) {
            delay = segmenter.tickDelayMillis(
                    System.currentTimeMillis() / 1000.0);
        }
        if (delay < 0) { segmentTickScheduled = false; return; }
        segmentTickScheduled = true;
        ui.postDelayed(() -> {
            if (gen != segmentTickGen) return;
            segmentTickScheduled = false;
            double now = System.currentTimeMillis() / 1000.0;
            java.util.List<SubtitlePipeline.Segment> segs;
            synchronized (segmenter) {
                segs = segmenter.tick(now);
                diagSegmentInfo = segmenter.diagnostic();
            }
            for (SubtitlePipeline.Segment seg : segs)
                translateDeviceSentence(seg, System.currentTimeMillis(),
                        detectedBase);
            String partial;
            synchronized (segmenter) { partial = segmenter.partialText(); }
            if (!partial.isEmpty()) scheduleSegmentTick(detectedBase);
        }, Math.max(60, Math.min(delay, 7500)));
    }
    /** 未完句 partial 先行翻譯（v1.6.21）：ML Kit 本地快速軌先翻
     *  partial 顯示（加 … 標示未完），定稿整句再替換；雲端翻譯
     *  不做 partial（避免額外呼叫/費用與延遲），維持原文 partial。
     *  節流：同文不重翻、至少間隔 400ms。 */
    private void showProvisionalPartial(String partial, String detectedBase) {
        String shown = SubtitlePipeline.SubtitlePunctuation.display(partial);
        if (shown.isEmpty()) return;
        if (cloudEnabledFor("video") && !refineTemplateActive()) {
            showSubtitle(shown + " …", "", true);
            return;
        }
        long now = System.currentTimeMillis();
        if (shown.equals(lastProvisionalText)
                || now - lastProvisionalAt < 400) {
            showSubtitle(shown + " …", "", true);
            return;
        }
        lastProvisionalAt = now;
        lastProvisionalText = shown;
        String base = sourceBase();
        if ("auto".equals(base))
            base = detectedBase != null ? detectedBase : detectSourceBase(shown);
        String srcMl = mlLang(base), tgtMl = mlLang(targetLang());
        if (srcMl.equals(tgtMl)) {
            boolean toTrad = "zh-TW".equals(targetLang()) && "zh".equals(srcMl);
            showSubtitle((toTrad ? TraditionalChinese.convert(shown) : shown)
                    + " …", "", true);
            return;
        }
        // 先顯示原文 partial，譯文回來立即替換（provisional 不排隊）
        showSubtitle(shown + " …", "", true);
        ensureModel(srcMl, tgtMl, shown, now, true);
    }
    private void flushSegmenter(String detectedBase) {
        java.util.List<SubtitlePipeline.Segment> segs;
        synchronized (segmenter) {
            segs = segmenter.flush(System.currentTimeMillis() / 1000.0);
        }
        for (SubtitlePipeline.Segment seg : segs)
            translateDeviceSentence(seg, System.currentTimeMillis(),
                    detectedBase);
    }
    private void translateDeviceSentence(SubtitlePipeline.Segment seg,
            long finalAt, String detectedBase) {
        String text = seg.text;
        diagStageSegmentMs = Math.round(seg.waitedSeconds * 1000);
        diagSegmentInfo = "斷句：" + seg.reason + "定稿（等待約 "
                + String.format("%.1f", seg.waitedSeconds) + " 秒）";
        // 雲端翻譯（非 Index 範本）直接翻整句並帶前文上下文；
        // Index 範本維持 ML Kit 快速軌＋雙軌精修（精修批次帶上下文）。
        if (cloudEnabledFor("video") && !refineTemplateActive()) {
            showSubtitle(SubtitlePipeline.SubtitlePunctuation
                    .display(text) + " …", "", true);
            // 專用單執行緒依句序翻譯，不被精修/聊天/搜尋擋住
            subtitleNet.execute(() -> {
                long trT0 = System.currentTimeMillis();
                try {
                    String out = cloudTranslateKind(text, targetLang(),
                            LANG_NAMES[langSpinner
                                    .getSelectedItemPosition()],
                            "subtitle", null, seg.context);
                    diagStageTranslateMs =
                            System.currentTimeMillis() - trT0;
                    showSubtitle(out, text);
                    setStatus("辨識完成＋雲端翻譯（" + seg.reason
                            + "定稿，帶前文上下文）｜已辨識 "
                            + deviceFinalCount + " 句\n" + diagLine());
                } catch (Exception e) {
                    if (fallbackIdx() == 2) {
                        showSubtitle(text, "");
                        setStatus("雲端翻譯失敗，顯示原文：" + e.getMessage());
                    } else {
                        translateDeviceMlKit(text, finalAt, detectedBase);
                    }
                }
            });
            return;
        }
        translateDeviceMlKit(text, finalAt, detectedBase);
    }
    private void translateDeviceMlKit(String text, long finalAt,
                                      String detectedBase) {
        String base = sourceBase();
        if ("auto".equals(base)) base = detectedBase != null ? detectedBase : detectSourceBase(text);
        String srcMl = mlLang(base), tgtMl = mlLang(targetLang());
        if (srcMl.equals(tgtMl)) {
            // 中文來源→繁體目標：ML Kit 同為 zh 不翻譯，但仍做簡→繁轉換
            boolean toTrad = "zh-TW".equals(targetLang()) && "zh".equals(srcMl);
            diagStageTranslateMs = 0;
            showSubtitle(toTrad ? TraditionalChinese.convert(text) : text, "");
            setStatus("裝置端辨識｜來源與目標同為 " + srcMl
                    + (toTrad ? "，ML Kit zh→繁體轉換" : "，不需翻譯")
                    + "｜已辨識 " + deviceFinalCount + " 句");
            return;
        }
        // 先顯示原文，譯文完成後疊加替換（partial 標示，定稿譯文
        // 回來立即替換不等最短停留）
        showSubtitle(SubtitlePipeline.SubtitlePunctuation.display(text)
                + " …", "", true);
        ensureModel(srcMl, tgtMl, text, finalAt);
    }

    private void doTranslate(Translator tr, String text, long finalAt,
                             String srcMl, String tgtMl) {
        doTranslate(tr, text, finalAt, srcMl, tgtMl, false);
    }
    private void doTranslate(Translator tr, String text, long finalAt,
                             String srcMl, String tgtMl, boolean provisional) {
        final long translateT0 = System.currentTimeMillis();
        final boolean toTrad0 = "zh-TW".equals(targetLang()) && "zh".equals(tgtMl);
        String cacheKey = srcMl + "->" + tgtMl + "|" + text;
        String cached;
        synchronized (translateCache) { cached = translateCache.get(cacheKey); }
        if (cached != null) {
            diagStageTranslateMs = 0;
            String out = toTrad0 ? TraditionalChinese.convert(cached) : cached;
            showSubtitle(provisional ? out + " …" : out, text, provisional);
            return;
        }
        // v1.5.6 翻譯看門狗：ML Kit 10 秒未回傳就跳過該句、繼續下一塊，
        // 遲到的回傳直接忽略，不讓整條管線卡死
        final java.util.concurrent.atomic.AtomicBoolean done =
                new java.util.concurrent.atomic.AtomicBoolean(false);
        final boolean toTrad = "zh-TW".equals(targetLang()) && "zh".equals(tgtMl);
        ui.postDelayed(() -> {
            if (!done.compareAndSet(false, true)) return;
            diagTranslateTimeouts++;
            diagMlkitState = "翻譯逾時已跳句（" + srcMl + "->" + tgtMl + "）";
            diagLastError = "ML Kit 翻譯逾時（10 秒未回傳），已跳過該句繼續下一塊";
            setStatus("ML Kit 翻譯逾時（10 秒未回傳），已跳過該句繼續下一塊"
                    + "｜已辨識 " + deviceFinalCount + " 句\n" + diagLine());
        }, 10000);
        tr.translate(text)
            .addOnSuccessListener(translated -> {
                if (!done.compareAndSet(false, true)) return; // 逾時後遲到回傳，忽略
                String rawOut = translated.trim();
                synchronized (translateCache) {
                    translateCache.put(srcMl + "->" + tgtMl + "|" + text, rawOut);
                }
                diagStageTranslateMs = System.currentTimeMillis() - translateT0;
                String out = rawOut;
                if (toTrad) out = TraditionalChinese.convert(out);
                diagMlkitState = "翻譯正常（" + srcMl + "->" + tgtMl
                        + (toTrad ? "→繁體轉換" : "") + "）";
                long ms = System.currentTimeMillis() - finalAt;
                if (!provisional) diagLastLatencyMs = ms;
                showSubtitle(provisional ? out + " …" : out, text, provisional);
                if (provisional) return; // partial 不覆寫狀態列
                setStatus("辨識完成＋ML Kit 翻譯 " + srcMl + "→" + tgtMl
                        + (toTrad ? "→繁體轉換（ML Kit zh→繁體轉換）" : "")
                        + "｜總延遲估計約 " + String.format("%.1f", ms / 1000.0) + " 秒（擷取→字幕）｜已辨識 " + deviceFinalCount + " 句");
            })
            .addOnFailureListener(e -> {
                if (!done.compareAndSet(false, true)) return;
                if (provisional) return; // partial 失敗保留原文 partial
                diagMlkitState = "翻譯失敗（" + srcMl + "->" + tgtMl + "）";
                diagLastError = "ML Kit 翻譯失敗：" + e.getMessage();
                showSubtitle(text, "");
                setStatus("ML Kit 翻譯失敗（" + srcMl + "→" + tgtMl + "）：" + e.getMessage()
                        + "，先顯示辨識原文。");
            });
    }

    // ---------- 播放守護（v1.4：辨識搶焦點中斷播放的修復） ----------
    // 1) App 先取得音訊焦點：MAY_DUCK + willPauseWhenDucked=false，
    //    辨識服務取得焦點時播放只會被 duck（或不變），不應被暫停；
    //    焦點變化回呼刻意不暫停播放，只觸發一次播放檢查。
    private void requestPlaybackFocus() {
        try {
            if (audioManager == null)
                audioManager = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
            if (audioManager == null) return;
            audioManager.setMode(AudioManager.MODE_NORMAL);
            if (focusRequest == null) {
                AudioAttributes attrs = new AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_MEDIA)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                        .build();
                focusRequest = new AudioFocusRequest.Builder(
                        AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK)
                        .setAudioAttributes(attrs)
                        .setWillPauseWhenDucked(false)
                        .setOnAudioFocusChangeListener(change -> {
                            // 不暫停播放；焦點被搶時儘快檢查並恢復播放
                            if (deviceActive || recording) {
                                ui.postDelayed(this::checkPlaybackOnce, 300);
                            }
                        }, ui)
                        .build();
            }
            int r = audioManager.requestAudioFocus(focusRequest);
            focusHeld = (r == AudioManager.AUDIOFOCUS_REQUEST_GRANTED);
        } catch (Exception ignored) {
            focusHeld = false;
        }
    }

    private void abandonPlaybackFocus() {
        try {
            if (audioManager != null && focusRequest != null && focusHeld)
                audioManager.abandonAudioFocusRequest(focusRequest);
        } catch (Exception ignored) {}
        focusHeld = false;
    }

    // 2) 每秒檢查播放：WebView 注入 JS 監看 <video>，非使用者暫停時自動 play()；
    //    HLS（VideoView）同理。使用者在播放器上點按後 2 秒內的 pause 視為
    //    使用者操作，不自動恢復。
    private void startPlaybackGuard() {
        if (guardRunning) return;
        guardRunning = true;
        injectPlaybackGuardScript();
        ui.postDelayed(playbackGuardRunnable, 1000);
    }

    private void injectPlaybackGuardScript() {
        if (web == null) return;
        String js = "(function(){if(window.__ailiveGuard)return 'ok';"
            + "window.__ailiveGuard=1;window.__ailiveUserPaused=false;"
            + "window.__ailiveLastPointer=0;window.__ailiveLastTime=-1;"
            + "window.__ailiveLastAdvance=Date.now();"
            + "document.addEventListener('pointerdown',function(){"
            + "window.__ailiveLastPointer=Date.now();},true);"
            + "document.addEventListener('pause',function(){"
            + "if(Date.now()-window.__ailiveLastPointer<2000)"
            + "window.__ailiveUserPaused=true;},true);"
            + "document.addEventListener('play',function(){"
            + "window.__ailiveUserPaused=false;},true);"
            // YouTube IFrame API：postMessage 訂閱 infoDelivery 取得播放狀態
            + "window.__ailiveYt={state:-99,time:-1,dur:0,lastAdvance:Date.now()};"
            + "window.addEventListener('message',function(e){try{"
            + "var d=typeof e.data==='string'?JSON.parse(e.data):e.data;"
            + "if(d&&d.event==='infoDelivery'&&d.info){var y=window.__ailiveYt;"
            + "if(typeof d.info.playerState==='number')y.state=d.info.playerState;"
            + "if(typeof d.info.duration==='number')y.dur=d.info.duration;"
            + "if(d.info.playbackQuality)y.quality=d.info.playbackQuality;"
            + "if(typeof d.info.volume==='number')y.volume=d.info.volume;"
            + "if(typeof d.info.muted==='boolean')y.muted=d.info.muted;"
            + "if(typeof d.info.playbackRate==='number')y.rate=d.info.playbackRate;"
            + "if(typeof d.info.currentTime==='number'){"
            + "if(d.info.currentTime>y.time+0.1)y.lastAdvance=Date.now();"
            + "y.time=d.info.currentTime;}}}catch(err){}});"
            + "setInterval(function(){var f=document.getElementById('yt');"
            + "if(f&&f.contentWindow)f.contentWindow.postMessage("
            + "JSON.stringify({event:'listening',id:1}),'*');},2000);"
            + "return 'installed';})()";
        try { web.evaluateJavascript(js, null); } catch (Exception ignored) {}
    }

    private void checkPlaybackOnce() {
        if (!deviceActive && !recording && !internalActive) return;
        // HLS 原生播放器
        if (video != null && video.getVisibility() == View.VISIBLE) {
            if (hlsStarted && !video.isPlaying()) {
                try { video.start(); onPlaybackResumed(); } catch (Exception ignored) {}
            } else if (hlsStarted) {
                int pos = video.getCurrentPosition();
                if (pos > hlsLastPos + 100) { hlsLastPos = pos; hlsStallChecks = 0; }
                else if (++hlsStallChecks >= 4) {
                    hlsStallChecks = 0;
                    try { video.start(); onPlaybackResumed(); } catch (Exception ignored) {}
                }
            }
            return;
        }
        if (web == null || web.getVisibility() != View.VISIBLE) return;
        injectPlaybackGuardScript();
        String js = "(function(){var v=document.querySelector('video');"
            + "if(!v){var f=document.getElementById('yt');"
            + "if(!f||!f.contentWindow)return 'novideo';"
            + "var y=window.__ailiveYt||{state:-99,time:-1,dur:0,lastAdvance:Date.now()};"
            // state: 1 播放中、2 使用者暫停（不誤恢復）、3 緩衝、5/-1 已載入未播
            + "if(y.state===2)return 'userpaused';"
            + "if((y.state===1||y.state===3)&&Date.now()-y.lastAdvance>4000){"
            + "y.lastAdvance=Date.now();"
            + "try{if(y.dur>0&&y.dur-y.time>120)f.contentWindow.postMessage("
            + "JSON.stringify({event:'command',func:'seekTo',args:[y.dur-1,true]}),'*');}catch(e){}"
            + "f.contentWindow.postMessage(JSON.stringify("
            + "{event:'command',func:'playVideo',args:[]}),'*');"
            + "return 'stalled yt state='+y.state;}"
            + "return 'yt state='+y.state;}"
            + "if(window.__ailiveUserPaused)return 'userpaused';"
            + "if(v.paused&&!v.ended){var p=v.play();"
            + "if(p&&p.catch)p.catch(function(){});"
            + "window.__ailiveLastAdvance=Date.now();return 'resumed';}"
            + "if(v.ended)return 'ended';"
            + "if(v.currentTime>window.__ailiveLastTime+0.1){"
            + "window.__ailiveLastTime=v.currentTime;"
            + "window.__ailiveLastAdvance=Date.now();return 'playing';}"
            + "if(Date.now()-window.__ailiveLastAdvance>4000){"
            + "window.__ailiveLastAdvance=Date.now();"
            + "try{if(v.seekable&&v.seekable.length){"
            + "var end=v.seekable.end(v.seekable.length-1);"
            + "if((!isFinite(v.duration)||v.duration-v.currentTime>120)"
            + "&&end-v.currentTime>5)v.currentTime=Math.max(0,end-1);}}catch(e){}"
            + "var p2=v.play();if(p2&&p2.catch)p2.catch(function(){});"
            + "return 'stalled rs='+v.readyState;}"
            + "return 'buffering rs='+v.readyState;})()";
        try {
            web.evaluateJavascript(js, value -> {
                if (value != null && (value.contains("resumed") || value.contains("stalled")))
                    onPlaybackResumed();
            });
        } catch (Exception ignored) {}
    }

    private void onPlaybackResumed() {
        playbackResumeCount++;
        String msg = "播放停滯/中斷已自動恢復（第 " + playbackResumeCount + " 次）";
        if (playbackResumeCount >= 3) {
            msg += "。播放反覆卡住，已優先降載辨識保播放；若仍卡，"
                    + "請確認效能模式為省電、模型為 tiny，或改用「本地版串流」模式由電腦辨識。";
        }
        if (internalActive) msg += "\n" + diagLine();
        setStatus(msg);
        setMicInfo(msg);
    }

    // ---------- 本地版串流模式 ----------
    private String localBase() {
        return prefs.getString("localUrl", "").replaceAll("/+$", "");
    }
    private void addLocalToken(HttpURLConnection c) {
        String tok = prefs.getString("localToken", "");
        if (!tok.isEmpty()) c.setRequestProperty("X-Lan-Token", tok);
    }
    private String streamErrorHint(String msg) {
        if (msg.startsWith("HTTP 401") || msg.startsWith("HTTP 403"))
            return msg + "（token 不正確，請核對本地版區網模式主控台印出的 token）";
        if (msg.startsWith("HTTP 400"))
            return msg + "（本地版缺元件/供應商未設定或參數錯誤，請看本地版設定頁與主控台）";
        if (msg.startsWith("HTTP 409"))
            return msg + "（本地版已有串流工作階段進行中，先停止舊的再試）";
        if (msg.startsWith("HTTP 404"))
            return msg + "（本地版沒有串流端點，請確認本地版已更新到支援 /api/extension/stream 的版本）";
        return msg + "（檢查本地版位址、手機與電腦是否同 Wi-Fi、本地版是否已啟動區網模式）";
    }

    private void startStream() {
        String base = localBase();
        String url = urlInput.getText().toString().trim();
        if (url.isEmpty()) url = currentUrl;
        if (base.isEmpty()) {
            setStatus("先填本地版位址與 token（進階設定）。");
            toast("尚未填本地版位址");
            return;
        }
        if (url.isEmpty()) {
            setStatus("先貼上直播連結，再按「本地版串流翻譯」。");
            toast("先貼上直播連結");
            return;
        }
        streamActive = true;
        streamSessionId = "";
        streamSince = 0;
        streamFailures = 0;
        streamLineCount = 0;
        final int gen = ++streamGeneration;
        updateMainButton();
        setMicInfo("本地版串流：連線中（不用麥克風）…");
        setStatus("本地版串流：向 " + base + " 啟動串流翻譯…");
        final String fUrl = url;
        net.execute(() -> {
            try {
                JSONObject body = new JSONObject();
                body.put("url", fUrl);
                body.put("target_lang", prefs.getString("targetLang", "zh-TW"));
                body.put("source_lang", sourceBase());
                HttpURLConnection c = open(base + "/api/extension/stream/start", "POST", 30000);
                addLocalToken(c);
                JSONObject d = sendJson(c, body);
                String sid = d.optString("session_id", d.optString("sessionId", d.optString("id", "")));
                if (sid.isEmpty()) throw new Exception("本地版回應缺少 session_id：" + d.toString());
                if (!streamActive || gen != streamGeneration) return;
                streamSessionId = sid;
                String st = d.optString("status", "running");
                setStatus("本地版串流：已啟動（status=" + st + "），每約 2 秒輪詢字幕…");
                setMicInfo("本地版串流：執行中（不用麥克風），已收到 0 行字幕。");
                scheduleStreamPoll(gen, 800);
            } catch (Exception e) {
                if (gen != streamGeneration) return;
                streamActive = false;
                updateMainButton();
                setMicInfo("本地版串流：啟動失敗。");
                setStatus("本地版串流啟動失敗：" + streamErrorHint(String.valueOf(e.getMessage())));
            }
        });
    }

    private void scheduleStreamPoll(int gen, long delayMs) {
        ui.postDelayed(() -> {
            if (streamActive && gen == streamGeneration) pollStream(gen);
        }, delayMs);
    }

    private void pollStream(int gen) {
        final String base = localBase();
        final String sid = streamSessionId;
        final long since = streamSince;
        net.execute(() -> {
            long t0 = System.currentTimeMillis();
            try {
                String q = base + "/api/extension/stream/subtitles?session_id="
                        + URLEncoder.encode(sid, "UTF-8") + "&since=" + since;
                HttpURLConnection c = open(q, "GET", 15000);
                addLocalToken(c);
                JSONObject d = readJson(c);
                if (!streamActive || gen != streamGeneration) return;
                streamFailures = 0;
                long ms = System.currentTimeMillis() - t0;
                String err = d.optString("error", "");
                String st = d.optString("status", d.optBoolean("running", true) ? "running" : "stopped");
                JSONArray lines = null;
                for (String key : new String[]{"lines", "subtitles", "items", "results"}) {
                    if (d.has(key) && d.optJSONArray(key) != null) { lines = d.optJSONArray(key); break; }
                }
                String lastTranslated = null, lastOriginal = null;
                if (lines != null) {
                    for (int i = 0; i < lines.length(); i++) {
                        JSONObject item = lines.optJSONObject(i);
                        if (item == null) continue;
                        long seq = item.optLong("seq", item.optLong("index",
                                item.optLong("id", item.optLong("n", -1))));
                        if (seq >= 0) streamSince = Math.max(streamSince, seq + 1);
                        String original = item.optString("text",
                                item.optString("original", item.optString("source", ""))).trim();
                        String translated = item.optString("translated",
                                item.optString("translation", item.optString("target", ""))).trim();
                        if (!original.isEmpty() || !translated.isEmpty()) {
                            streamLineCount++;
                            lastOriginal = original;
                            lastTranslated = translated.isEmpty() ? original : translated;
                        }
                    }
                }
                long nextSince = d.optLong("next_since",
                        d.optLong("nextSince", d.optLong("latest_seq", -1)));
                if (nextSince > streamSince) streamSince = nextSince;
                if (lastTranslated != null) showSubtitle(lastTranslated, lastOriginal);
                setMicInfo("本地版串流：執行中（不用麥克風），已收到 " + streamLineCount + " 行字幕。");
                if (!err.isEmpty() && !"null".equals(err)) {
                    setStatus("本地版串流 status=" + st + "｜錯誤：" + err);
                } else {
                    setStatus("本地版串流 status=" + st + "｜輪詢延遲約 " + ms
                            + "ms｜目標：" + LANG_NAMES[langSpinner.getSelectedItemPosition()]);
                }
                if ("stopped".equals(st) || "error".equals(st)
                        || "completed".equals(st) || "finished".equals(st)) {
                    streamActive = false;
                    updateMainButton();
                    setMicInfo("本地版串流：已結束（status=" + st + "，共 " + streamLineCount + " 行）。");
                    return;
                }
                scheduleStreamPoll(gen, 2000);
            } catch (Exception e) {
                if (!streamActive || gen != streamGeneration) return;
                streamFailures++;
                String msg = String.valueOf(e.getMessage());
                boolean fatal = msg.startsWith("HTTP 401") || msg.startsWith("HTTP 403")
                        || msg.startsWith("HTTP 404");
                if (fatal || streamFailures >= 5) {
                    streamActive = false;
                    updateMainButton();
                    setMicInfo("本地版串流：輪詢停止。");
                    setStatus("本地版串流輪詢失敗：" + streamErrorHint(msg));
                } else {
                    setStatus("本地版串流輪詢失敗（第 " + streamFailures + " 次，自動重試）："
                            + streamErrorHint(msg));
                    scheduleStreamPoll(gen, 2000);
                }
            }
        });
    }

    private void stopStream(boolean notifyServer) {
        boolean wasActive = streamActive;
        streamActive = false;
        streamGeneration++;
        final String sid = streamSessionId;
        streamSessionId = "";
        updateMainButton();
        if (wasActive) setMicInfo("本地版串流：已停止（共收到 " + streamLineCount + " 行字幕）。");
        if (notifyServer && sid != null && !sid.isEmpty()) {
            final String base = localBase();
            net.execute(() -> {
                try {
                    JSONObject body = new JSONObject();
                    body.put("session_id", sid);
                    HttpURLConnection c = open(base + "/api/extension/stream/stop", "POST", 10000);
                    addLocalToken(c);
                    sendJson(c, body);
                    setStatus("本地版串流：已通知本地版停止。");
                } catch (Exception e) {
                    setStatus("本地版串流：本機已停止，但通知本地版停止失敗：" + e.getMessage());
                }
            });
        }
    }

    // ---------- 麥克風→後端模式（既有） ----------
    private void toggleMic() {
        if (recording) { stopMic(); return; }
        saveSettings();
        if (!backendReady()) {
            setStatus("尚未設定後端，無法辨識翻譯。請在下方選後端並填位址/金鑰後儲存，"
                    + "或切換到免設定的「裝置端」模式。");
            toast("尚未設定後端");
            return;
        }
        if (!ensureMicPermission(MODE_BACKEND)) return;
        startMic();
    }

    private void startMic() {
        recording = true; chunkCount = 0;
        playbackResumeCount = 0;
        requestPlaybackFocus();
        startPlaybackGuard();
        updateMainButton();
        micInfo.setText("麥克風：收音中（停頓約 0.8 秒或最長 7 秒送一塊到"
                + backendName() + "，不強制斷句）");
        recThread = new Thread(this::recordLoop, "mic");
        recThread.start();
    }

    private void stopMic() {
        recording = false;
        if (!deviceActive) abandonPlaybackFocus();
        updateMainButton();
        micInfo.setText("麥克風：已停止（共送出 " + chunkCount + " 塊）");
        volumeBar.setProgress(0);
    }

    private void recordLoop() {
        int rate = 16000;
        int minBuf = AudioRecord.getMinBufferSize(rate,
                AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
        AudioRecord rec;
        try {
            rec = new AudioRecord(MediaRecorder.AudioSource.MIC, rate,
                    AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT,
                    Math.max(minBuf, rate * 2));
        } catch (SecurityException e) {
            ui.post(() -> { stopMic(); setStatus("麥克風開啟失敗：" + e.getMessage()); });
            return;
        }
        if (rec.getState() != AudioRecord.STATE_INITIALIZED) {
            ui.post(() -> { stopMic(); setStatus("麥克風初始化失敗，此裝置可能不支援或被其他 App 占用。"); });
            return;
        }
        rec.startRecording();
        byte[] buf = new byte[rate * 2 / 2]; // 0.5 秒
        ByteArrayOutputStream chunk = new ByteArrayOutputStream();
        long chunkStart = System.currentTimeMillis();
        double chunkRmsSum = 0; int chunkRmsCount = 0;
        double micSpeechSec = 0, micSilenceSec = 0;
        try {
            while (recording) {
                int n = rec.read(buf, 0, buf.length);
                if (n <= 0) continue;
                chunk.write(buf, 0, n);
                double sum = 0;
                for (int i = 0; i + 1 < n; i += 2) {
                    int s = (buf[i] & 0xff) | (buf[i + 1] << 8);
                    sum += (double) s * s;
                }
                double rms = Math.sqrt(sum / (n / 2));
                chunkRmsSum += rms; chunkRmsCount++;
                int vol = (int) Math.min(100, rms / 120.0);
                ui.post(() -> volumeBar.setProgress(vol));
                int sens0 = prefs.getInt("micSensIdx", 1);
                double gate0 = MIC_SENS_RMS[sens0 >= 0 && sens0 < 3 ? sens0 : 1];
                if (rms >= gate0) { micSpeechSec += 0.5; micSilenceSec = 0; }
                else micSilenceSec += 0.5;
                // v1.6.20 停頓 0.8 秒（兩塊 0.5 秒）或最大 7 秒送辨識，
                // 不再固定 5 秒強制斷句。
                long chunkMs = System.currentTimeMillis() - chunkStart;
                if (chunkMs >= 7000
                        || (micSpeechSec >= 1.0 && micSilenceSec >= 1.0)) {
                    byte[] pcm = chunk.toByteArray();
                    double avgRms = chunkRmsCount > 0 ? chunkRmsSum / chunkRmsCount : 0;
                    chunk.reset(); chunkStart = System.currentTimeMillis();
                    chunkRmsSum = 0; chunkRmsCount = 0;
                    double speechSec = micSpeechSec;
                    micSpeechSec = 0; micSilenceSec = 0;
                    int sens = prefs.getInt("micSensIdx", 1);
                    double gate = MIC_SENS_RMS[sens >= 0 && sens < 3 ? sens : 1];
                    if (avgRms < gate || speechSec < 0.35) {
                        ui.post(() -> micInfo.setText("麥克風：收音中，這一塊太安靜已跳過"
                                + "（RMS " + (int) avgRms + "，門檻 " + (int) gate
                                + "；聽不到可調高靈敏度）"));
                        continue;
                    }
                    chunkCount++;
                    int idx = chunkCount;
                    ui.post(() -> micInfo.setText("麥克風：收音中，已送出 " + idx
                            + " 塊，辨識翻譯中…（後端：" + backendName() + "）"));
                    byte[] wav = toWav(pcm, rate);
                    net.execute(() -> transcribeAndShow(wav));
                }
            }
        } finally {
            try { rec.stop(); } catch (Exception ignored) {}
            rec.release();
        }
    }

    private byte[] toWav(byte[] pcm, int rate) {
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        int dataLen = pcm.length;
        writeStr(o, "RIFF"); writeIntLE(o, 36 + dataLen); writeStr(o, "WAVE");
        writeStr(o, "fmt "); writeIntLE(o, 16); writeShortLE(o, 1); writeShortLE(o, 1);
        writeIntLE(o, rate); writeIntLE(o, rate * 2); writeShortLE(o, 2); writeShortLE(o, 16);
        writeStr(o, "data"); writeIntLE(o, dataLen);
        o.write(pcm, 0, pcm.length);
        return o.toByteArray();
    }
    private void writeStr(ByteArrayOutputStream o, String s) {
        byte[] b = s.getBytes(StandardCharsets.US_ASCII); o.write(b, 0, b.length);
    }
    private void writeIntLE(ByteArrayOutputStream o, int v) {
        o.write(v & 0xff); o.write((v >> 8) & 0xff); o.write((v >> 16) & 0xff); o.write((v >> 24) & 0xff);
    }
    private void writeShortLE(ByteArrayOutputStream o, int v) {
        o.write(v & 0xff); o.write((v >> 8) & 0xff);
    }

    // ---------- 後端 ----------
    private void transcribeAndShow(byte[] wav) {
        long t0 = System.currentTimeMillis();
        try {
            String[] r = prefs.getInt("backend", 0) == 1
                    ? transcribeLocal(wav) : transcribeOpenAI(wav);
            String text = r[0].trim(), translated = r[1].trim();
            long ms = System.currentTimeMillis() - t0;
            lastChunkMs = ms;
            if (text.isEmpty() && translated.isEmpty()) {
                setStatus("來源：麥克風｜後端：" + backendName() + "｜延遲約 " + ms
                        + "ms｜這一塊未辨識到語音（音量太小或無人聲）");
                return;
            }
            // 斷句器合併碎片：未完句先顯示原文 partial，定稿整句替換。
            // 後端已回譯文時以定稿句原文為準顯示對應譯文（單塊對應）。
            java.util.List<SubtitlePipeline.Segment> segs;
            synchronized (segmenter) {
                segs = segmenter.ingest(text, true,
                        System.currentTimeMillis() / 1000.0);
                diagSegmentInfo = segmenter.diagnostic();
            }
            if (segs.isEmpty()) {
                String partial;
                synchronized (segmenter) {
                    partial = segmenter.partialText();
                }
                showProvisionalPartial(partial, null);
                scheduleSegmentTick(null);
            } else {
                for (SubtitlePipeline.Segment seg : segs) {
                    diagSegmentInfo = "斷句：" + seg.reason + "定稿（等待約 "
                            + String.format("%.1f", seg.waitedSeconds)
                            + " 秒）";
                    if (seg.text.equals(text) && !translated.isEmpty())
                        showSubtitle(translated, seg.text);
                    else
                        translateDeviceSentence(seg,
                                System.currentTimeMillis(), null);
                }
            }
            setStatus("來源：麥克風｜後端：" + backendName()
                    + "｜延遲約 " + ms + "ms｜目標：" + LANG_NAMES[langSpinner.getSelectedItemPosition()]);
        } catch (Exception e) {
            setStatus("辨識/翻譯失敗：" + e.getMessage()
                    + "（檢查後端位址、金鑰/token、手機與電腦是否同 Wi-Fi）");
        }
    }

    private String[] transcribeLocal(byte[] wav) throws Exception {
        String base = localBase();
        JSONObject body = new JSONObject();
        body.put("audio_base64", Base64.encodeToString(wav, Base64.NO_WRAP));
        body.put("mime", "audio/wav");
        body.put("target_lang", prefs.getString("targetLang", "zh-TW"));
        body.put("source_lang", sourceBase());
        HttpURLConnection c = open(base + "/api/extension/transcribe", "POST", 60000);
        addLocalToken(c);
        JSONObject d = sendJson(c, body);
        return new String[]{d.optString("text", ""),
                d.optString("translated", d.optString("translation", ""))};
    }

    private String[] transcribeOpenAI(byte[] wav) throws Exception {
        String text = sttOpenAI(wav);
        if (text.isEmpty()) return new String[]{"", ""};
        return new String[]{text, translateOpenAI(text)};
    }
    /** 只做語音轉文字（①辨識），不翻譯。 */
    private String sttOpenAI(byte[] wav) throws Exception {
        String sttBase = prefs.getString("sttEndpoint", "").replaceAll("/+$", "");
        String boundary = "----ailt" + System.currentTimeMillis();
        HttpURLConnection c = open(sttBase + "/audio/transcriptions", "POST",
                Math.max(60000, cloudTimeoutMs()));
        c.setRequestProperty("Content-Type", "multipart/form-data; boundary=" + boundary);
        String key = prefs.getString("sttKey", "");
        if (!key.isEmpty()) c.setRequestProperty("Authorization", "Bearer " + key);
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        writeStr(o, "--" + boundary + "\r\nContent-Disposition: form-data; name=\"model\"\r\n\r\n"
                + prefs.getString("sttModel", "") + "\r\n");
        String src = sourceBase();
        if (!"auto".equals(src)) {
            writeStr(o, "--" + boundary + "\r\nContent-Disposition: form-data; name=\"language\"\r\n\r\n"
                    + src.split("-")[0] + "\r\n");
        }
        writeStr(o, "--" + boundary + "\r\nContent-Disposition: form-data; name=\"file\"; "
                + "filename=\"chunk.wav\"\r\nContent-Type: audio/wav\r\n\r\n");
        o.write(wav, 0, wav.length);
        writeStr(o, "\r\n--" + boundary + "--\r\n");
        JSONObject d = sendBytes(c, o.toByteArray());
        return d.optString("text", "").trim();
    }

    private String translateOpenAI(String text) throws Exception {
        // v1.6.20 統一走 cloudTranslateKind：字幕 prompt＋繁體台灣後處理
        return cloudTranslateKind(text, targetLang(),
                LANG_NAMES[langSpinner.getSelectedItemPosition()],
                "subtitle", null);
    }

    private void testConnection() {
        if (!backendReady()) {
            setStatus("尚未設定後端，無法測試（裝置端模式免設定，不需測試）。");
            return;
        }
        setStatus("測試連線中…");
        net.execute(() -> {
            long t0 = System.currentTimeMillis();
            try {
                if (prefs.getInt("backend", 0) == 1) {
                    String base = localBase();
                    HttpURLConnection c = open(base + "/api/status", "GET", 10000);
                    addLocalToken(c);
                    JSONObject d = readJson(c);
                    setStatus("連線成功：本地版回應正常（" + (System.currentTimeMillis() - t0)
                            + "ms）" + (d.has("config") ? "，設定已讀取" : ""));
                } else {
                    String out = translateOpenAI("Hello, this is a connection test.");
                    setStatus("連線成功：翻譯端點測試譯文「" + out + "」（"
                            + (System.currentTimeMillis() - t0) + "ms）");
                }
            } catch (Exception e) {
                setStatus("連線失敗：" + e.getMessage());
            }
        });
    }

    private HttpURLConnection open(String url, String method, int timeout) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setRequestMethod(method);
        c.setConnectTimeout(10000); c.setReadTimeout(timeout);
        if ("POST".equals(method)) c.setDoOutput(true);
        return c;
    }
    private JSONObject sendJson(HttpURLConnection c, JSONObject body) throws Exception {
        c.setRequestProperty("Content-Type", "application/json");
        return sendBytes(c, body.toString().getBytes(StandardCharsets.UTF_8));
    }
    private JSONObject sendBytes(HttpURLConnection c, byte[] data) throws Exception {
        try (OutputStream os = c.getOutputStream()) { os.write(data); }
        return readJson(c);
    }
    private JSONObject readJson(HttpURLConnection c) throws Exception {
        int code = c.getResponseCode();
        InputStream in = code >= 200 && code < 300 ? c.getInputStream() : c.getErrorStream();
        String text = "";
        if (in != null) {
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] b = new byte[8192]; int n;
            while ((n = in.read(b)) > 0) o.write(b, 0, n);
            text = new String(o.toByteArray(), StandardCharsets.UTF_8);
        }
        JSONObject d;
        try { d = new JSONObject(text); } catch (Exception e) { d = new JSONObject(); }
        if (code < 200 || code >= 300) {
            String err = d.optString("error", "");
            if (err.isEmpty() && d.has("error")) err = d.get("error").toString();
            throw new Exception("HTTP " + code + (err.isEmpty()
                    ? "：" + text.substring(0, Math.min(200, text.length())) : "：" + err));
        }
        return d;
    }


    // ---------- 內部音訊模式：MediaProjection 擷取 + ONNX 裝置辨識 ----------
    private void updateOnnxInfo() {
        if (onnxSummary != null) {
            long total = 0, unusedBytes = 0; StringBuilder unused = new StringBuilder();
            int rec = recommendedEngineFor(sourceBase());
            for (ModelPack pk : ONNX_PACKS) if (modelPackReady(pk)) {
                long actual = 0;
                for (ModelFile mf : pk.files) actual += onnxLocalFile(mf).length();
                total += actual;
                if (pk.engine != rec && pk.engine != engineIdx()) {
                    unused.append(pk.shortName).append(" ");
                    unusedBytes += actual;
                }
            }
            final long fUnused = unusedBytes;
            String txt = "已下載模型：約 " + String.format("%.1fMiB", total / 1048576.0)
                + "\n推薦：" + recommendationReason(sourceBase())
                + "（執行緒 " + PERF_THREADS[perfIdx()] + "、裝置分級 " + deviceTier() + "）"
                + (unused.length() > 0
                    ? "\n目前語系未使用：" + unused.toString().trim() + "（約 "
                        + String.format("%.1fMiB", unusedBytes / 1048576.0)
                        + "，可刪除）"
                    : "");
            ui.post(() -> {
                onnxSummary.setText(txt);
                if (unusedDeleteBtn != null) {
                    unusedDeleteBtn.setEnabled(fUnused > 0);
                    unusedDeleteBtn.setText(fUnused > 0
                            ? "刪除未使用模型（釋放約 "
                                + String.format("%.1fMiB", fUnused / 1048576.0) + "）"
                            : "沒有未使用模型可刪除");
                }
            });
        }
        for (int i = 0; i < ONNX_PACKS.length; i++) {
            ModelPack pack = ONNX_PACKS[i];
            TextView view = onnxInfoViews[i];
            if (view == null) continue;
            String txt = pack.name + "：" + (modelPackReady(pack) ? "已下載" : "未下載")
                    + "（" + pack.sizeText() + "）"
                    + "\n支援語言：" + pack.langs
                    + "\n" + pack.note
                    + "\n授權：" + pack.license + "。";
            ui.post(() -> view.setText(txt));
        }
    }

    private static String sha256Hex(File f) throws Exception {
        java.security.MessageDigest md = java.security.MessageDigest.getInstance("SHA-256");
        try (InputStream in = new java.io.FileInputStream(f)) {
            byte[] buf = new byte[65536]; int n;
            while ((n = in.read(buf)) > 0) md.update(buf, 0, n);
        }
        StringBuilder hex = new StringBuilder();
        for (byte b : md.digest()) hex.append(String.format("%02x", b));
        return hex.toString();
    }

    // ONNX 模型共用下載器：逐檔下載到 .part，驗 exact bytes＋SHA-256 後
    // 才 rename 啟用；已完整且 hash 正確的檔跳過（斷點續下）。同時只下一個
    // 模型；下載中按開始會排隊 onReady，下載完成自動續行。
    private void downloadOnnxModel(ModelPack pack, Runnable onReady) {
        if (!modelPackReady(pack) && !modelDownloading) {
            // 下載前只推薦一個並明示大小與理由，避免默默下載兩個才發現選錯
            String reason = recommendationReason(sourceBase());
            new AlertDialog.Builder(this)
                .setTitle("下載辨識模型 " + pack.shortName + "？")
                .setMessage("①辨識模型約 " + pack.sizeText() + "（建議 Wi-Fi）。" + reason)
                .setPositiveButton("下載辨識模型", (d, w) -> downloadOnnxModelConfirmed(pack, onReady))
                .setNegativeButton("先不要", (d, w) ->
                    setStatus("已取消下載。"))
                .show();
            return;
        }
        downloadOnnxModelConfirmed(pack, onReady);
    }
    private void downloadOnnxModelConfirmed(ModelPack pack, Runnable onReady) {
        if (modelDownloading) {
            if (pack.id.equals(downloadingPackId) && onReady != null) {
                pendingDownloadReady = onReady;
                setStatus(pack.shortName + " 模型下載中，下載完成後自動繼續…");
            } else {
                setStatus("辨識模型下載進行中（" + diagEngineState + "），尚未開始辨識，"
                        + "請等下載完成或點主按鈕取消。");
            }
            return;
        }
        long freeBytes = 0;
        try { freeBytes = new StatFs(getFilesDir().getAbsolutePath()).getAvailableBytes(); }
        catch (Exception ignored) {}
        if (freeBytes > 0 && freeBytes < pack.totalBytes() + 64L * 1048576) {
            setStatus("儲存空間不足：下載 " + pack.name + " 需約 " + pack.sizeText()
                    + "，可用約 " + (freeBytes / 1048576) + "MB。請先刪除其他模型或釋放空間。");
            return;
        }
        modelDownloading = true;
        downloadingPackId = pack.id;
        pendingDownloadReady = onReady;
        diagEngineState = pack.shortName + " 模型下載中 0%（尚未辨識）";
        updateMainButton();
        setStatus("下載 " + pack.name + "（共 " + pack.sizeText() + "，建議 Wi-Fi）…");
        net.execute(() -> {
            try {
                long doneBefore = 0;
                for (ModelFile f : pack.files) {
                    downloadOnnxFile(pack, f, doneBefore);
                    doneBefore += f.bytes;
                }
                modelDownloading = false;
                downloadingPackId = "";
                diagEngineState = pack.shortName + " 模型已下載（待載入）";
                ui.post(() -> { volumeBar.setProgress(0); updateMainButton(); updateOnnxInfo(); });
                setStatus(pack.name + " 下載完成（逐檔 SHA-256 驗證通過）。");
                Runnable ready = pendingDownloadReady; pendingDownloadReady = null;
                if (ready != null) ui.post(ready);
            } catch (Exception e) {
                modelDownloading = false;
                downloadingPackId = "";
                pendingDownloadReady = null;
                diagEngineState = pack.shortName + " 模型下載失敗";
                diagLastError = pack.shortName + " 模型下載失敗：" + e.getMessage();
                ui.post(() -> { volumeBar.setProgress(0); updateMainButton(); updateOnnxInfo(); });
                setStatus(pack.name + " 下載失敗：" + e.getMessage()
                        + "。檢查網路後按「下載 " + pack.shortName + " 模型」或開始翻譯重試"
                        + "（已下載完整的檔不會重下）；也可改用其他 CPU 引擎。");
            }
        });
    }

    private void downloadOnnxFile(ModelPack pack, ModelFile file, long doneBefore)
            throws Exception {
        File target = onnxLocalFile(file);
        if (target.exists() && target.length() == file.bytes
                && file.sha256.equals(sha256Hex(target))) return; // 已完整，跳過
        File tmp = new File(getFilesDir(), file.local + ".part");
        try {
            HttpURLConnection c = open(pack.baseUrl + file.remote, "GET", 300000);
            int code = c.getResponseCode();
            if (code < 200 || code >= 300)
                throw new Exception("HTTP " + code + "（" + file.remote + "）");
            long done = 0; long lastUi = 0;
            java.security.MessageDigest md = java.security.MessageDigest.getInstance("SHA-256");
            try (InputStream in = c.getInputStream();
                 FileOutputStream out = new FileOutputStream(tmp)) {
                byte[] buf = new byte[65536]; int n;
                while ((n = in.read(buf)) > 0) {
                    if (!modelDownloading) throw new Exception("已取消下載");
                    out.write(buf, 0, n); md.update(buf, 0, n); done += n;
                    long now = System.currentTimeMillis();
                    if (now - lastUi > 500) {
                        lastUi = now;
                        long totalDone = doneBefore + done;
                        int pct = (int) Math.min(100, totalDone * 100 / pack.totalBytes());
                        diagEngineState = pack.shortName + " 下載中 " + pct
                                + "%（" + file.remote + "，尚未辨識）";
                        ui.post(() -> {
                            volumeBar.setProgress(pct);
                            micInfo.setText(pack.shortName + " 模型下載中：" + file.remote
                                    + "｜總進度 " + (totalDone / 1048576) + "/"
                                    + (pack.totalBytes() / 1048576) + "MiB（" + pct + "%）"
                                    + "｜下載完成前不會辨識、沒有字幕");
                        });
                    }
                }
            }
            if (done != file.bytes)
                throw new Exception("下載大小不符（" + file.remote + " " + done
                        + " bytes，應為 " + file.bytes + "）");
            StringBuilder hex = new StringBuilder();
            for (byte b : md.digest()) hex.append(String.format("%02x", b));
            if (!file.sha256.equals(hex.toString()))
                throw new Exception("SHA-256 不符（" + file.remote + "），檔案可能損壞，請重試");
            if (target.exists()) target.delete();
            if (!tmp.renameTo(target)) throw new Exception("模型檔案移動失敗（" + file.remote + "）");
        } catch (Exception e) {
            tmp.delete();
            throw e;
        }
    }

    private void startInternal() {
        if (Build.VERSION.SDK_INT < 29) {
            setStatus("內部音訊擷取需要 Android 10（API 29）以上，此裝置不支援。"
                    + "請改用「麥克風」或「本地後端串流」模式。");
            return;
        }
        int engine = engineIdx();
        ModelPack pack = packForEngine(engine);
        String langErr = engineLanguageError(engine);
        if (langErr != null) { setStatus(langErr); return; }
        if (!ensureMicPermission(MODE_INTERNAL)) return;
        if (!modelPackReady(pack) && cloudSttReady()) {
            // 已設定雲端辨識：不要求下載本地辨識模型
            setStatus("雲端辨識，請允許擷取授權…");
            requestProjection();
            return;
        }
        if (!modelPackReady(pack)) {
            diagEngineState = pack.shortName + " 辨識模型未下載（尚未辨識）";
            new AlertDialog.Builder(this)
                .setTitle("需要辨識模型")
                .setMessage("辨識模型 " + pack.shortName + "（約 " + pack.sizeText() + "）未下載；官方字幕/聊天/文字仍可用。")
                .setPositiveButton("下載本地辨識模型", (d, w) ->
                        downloadOnnxModel(pack, this::requestProjection))
                .setNeutralButton("設定雲端辨識", (d, w) -> {
                    setStatus("到進階設定填雲端辨識 STT。");
                    toast("到進階設定填辨識 STT");
                })
                .setNegativeButton("只看官方字幕/聊天", (d, w) ->
                    setStatus("未啟動辨識，其他功能照常可用。"))
                .show();
            return;
        }
        requestProjection();
    }

    private void requestProjection() {
        // Android 14：先啟動 mediaProjection 前景服務，再請求授權/取得 projection
        try {
            Intent svc = new Intent(this, CaptureService.class);
            if (Build.VERSION.SDK_INT >= 26) startForegroundService(svc);
            else startService(svc);
        } catch (Exception e) {
            setStatus("啟動擷取前景服務失敗：" + e.getMessage() + "，請改用本地版串流模式。");
            return;
        }
        MediaProjectionManager mpm =
                (MediaProjectionManager) getSystemService(Context.MEDIA_PROJECTION_SERVICE);
        if (mpm == null) {
            setStatus("此裝置不支援 MediaProjection 擷取，請改用本地版串流模式。");
            stopService(new Intent(this, CaptureService.class));
            return;
        }
        setStatus("請允許擷取授權（系統會跳出確認，這是擷取本 App 播放聲音所需）…");
        startActivityForResult(mpm.createScreenCaptureIntent(), REQ_PROJECTION);
    }

    @Override protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == 77) {
            if (resultCode == RESULT_OK && data != null && data.getData() != null) runOcr(data.getData());
            return;
        }
        if (requestCode != REQ_PROJECTION) return;
        if (resultCode != RESULT_OK || data == null) {
            stopService(new Intent(this, CaptureService.class));
            setStatus("你拒絕了擷取授權，內部音訊模式無法啟動。"
                    + "可再按一次開始並允許，或改用「裝置端麥克風」「本地版串流」模式。");
            return;
        }
        MediaProjectionManager mpm =
                (MediaProjectionManager) getSystemService(Context.MEDIA_PROJECTION_SERVICE);
        try {
            projection = mpm.getMediaProjection(resultCode, data);
        } catch (Exception e) {
            stopService(new Intent(this, CaptureService.class));
            setStatus("取得擷取授權失敗：" + e.getMessage() + "，請改用本地版串流模式。");
            return;
        }
        if (projection == null) {
            stopService(new Intent(this, CaptureService.class));
            setStatus("取得擷取授權失敗（projection 為空），請改用本地版串流模式。");
            return;
        }
        // Android 14 要求註冊 callback
        projection.registerCallback(new MediaProjection.Callback() {
            @Override public void onStop() {
                if (internalActive) {
                    ui.post(() -> {
                        setStatus("系統已停止音訊擷取（授權被收回或被其他擷取取代），內部音訊模式停止。");
                        stopInternal();
                    });
                }
            }
        }, ui);
        beginInternalCapture();
    }

    private void beginInternalCapture() {
        sessionEngine = engineIdx();
        sessionSourceBase = sourceBase();
        final int gen = ++sessionGeneration;
        ModelPack pack = packForEngine(sessionEngine);
        // 本地辨識模型未下載但已設定雲端 STT：雲端辨識，不擋下載
        sessionCloudStt = !modelPackReady(pack) && cloudSttReady();
        sessionModel = sessionCloudStt
                ? "雲端STT:" + prefs.getString("sttModel", "") : pack.id;
        int cores = Runtime.getRuntime().availableProcessors();
        sessionThreads = Math.max(1, Math.min(PERF_THREADS[perfIdx()], cores));
        internalActive = true;
        internalChunkCount = 0;
        internalLagStreak = 0;
        diagRms = 0; diagMaxRms = 0; diagCapturedSec = 0; diagSpeechSec = 0;
        diagSentChunks = 0; diagDroppedChunks = 0; diagSkippedChunks = 0; diagFilteredChunks = 0;
        diagPartialCount = 0; diagFinalCount = 0; diagDroppedFrames = 0; diagLastRtf = -1;
        diagLastChars = -1; diagTotalChars = 0; diagDegraded = false; diagLastChunkMs = -1;
        diagSilenceWarned = false; diagLastError = "無";
        diagEngineState = "模型載入中（" + sessionModel + "）";
        playbackResumeCount = 0; hlsLastPos = -1; hlsStallChecks = 0;
        chunkQueue.clear(); chunkTimeQueue.clear(); streamQueue.clear();
        synchronized (segmenter) { segmenter.reset(); }
        diagSegmentInfo = "斷句：等待語音";
        startPlaybackGuard();
        updateMainButton();
        setMicInfo("內部音訊：擷取中（不用麥克風）｜模型 " + sessionModel
                + "｜" + PERF_NAMES[perfIdx()] + "（實際 " + sessionThreads + " 執行緒）");
        setStatus(sessionCloudStt
                ? "內部音訊翻譯啟動：擷取本 App 播放聲音，①雲端辨識 STT（"
                        + sessionModel + "，不需下載本地模型）＋②"
                        + (cloudEnabledFor("video") && !refineTemplateActive()
                                ? "雲端翻譯（不需下載模型）"
                                : "ML Kit 快速翻譯＋範本精修")
                        + "。音訊會送到你設定的辨識服務。\n" + diagLine()
                : "內部音訊翻譯啟動：擷取本 App 播放聲音，"
                        + ENGINE_NAMES[sessionEngine]
                        + "（" + sessionModel + "）裝置辨識＋ML Kit 翻譯（"
                        + sessionThreads + " 執行緒，優先保播放流暢）。"
                        + "\n" + diagLine());
        preloadModelIfExplicit();
        if (sessionEngine == ENGINE_MOONSHINE && "auto".equals(sessionSourceBase))
            setStatus("Moonshine Base JA 為日文專用模型，來源選自動時假設日文辨識。\n" + diagLine());
        startRecognizeThread();
        captureThread = new Thread(() -> captureLoop(gen), "capture");
        captureThread.start();
    }

    private void startRecognizeThread() {
        final int gen = ++recognizeGeneration;
        recognizeThread = new Thread(
                sessionCloudStt ? () -> cloudSttLoop(gen)
                        : sessionEngine == ENGINE_ZIPFORMER
                                ? () -> onlineLoop(gen)
                                : () -> offlineLoop(gen),
                sessionCloudStt ? "cloud-stt"
                        : sessionEngine == ENGINE_ZIPFORMER
                                ? "zipformer" : "onnx-offline");
        recognizeThread.setPriority(Thread.NORM_PRIORITY - 1); // v1.6.21 辨識延遲優先於省電，播放仍有解碼硬體加速
        recognizeThread.start();
    }
    // 設定變更自動套用：只重啟辨識管線，保留擷取授權、播放與字幕，
    // 不用停用語音再重新開啟。舊 recognizer 由舊執行緒 finally 釋放。
    private void restartInternalRecognizer(String reason) {
        if (!internalActive) return;
        int engine = engineIdx();
        String langErr = engineLanguageError(engine);
        if (langErr != null) { setStatus(langErr + "（目前辨識維持原設定）"); return; }
        ModelPack pack = packForEngine(engine);
        if (!modelPackReady(pack)) {
            setStatus(reason + "：需先下載 " + pack.name + "（" + pack.sizeText()
                    + "），下載完成自動套用，目前辨識不中斷…");
            downloadOnnxModel(pack, () -> restartInternalRecognizer(reason));
            return;
        }
        sessionEngine = engine;
        sessionSourceBase = sourceBase();
        sessionModel = pack.id;
        int cores = Runtime.getRuntime().availableProcessors();
        sessionThreads = Math.max(1, Math.min(PERF_THREADS[perfIdx()], cores));
        chunkQueue.clear(); chunkTimeQueue.clear(); streamQueue.clear();
        diagEngineState = "模型載入中（" + sessionModel + "）";
        startRecognizeThread();
        setStatus(reason + "，已自動套用：" + ENGINE_NAMES[sessionEngine]
                + "｜來源 " + sessionSourceBase + "｜" + sessionThreads
                + " 執行緒（播放與擷取不中斷）。\n" + diagLine());
    }

    private void stopInternal() {
        boolean was = internalActive;
        if (was) flushSegmenter(sessionSourceBase);
        internalActive = false;
        sessionGeneration++; recognizeGeneration++; // 舊執行緒自行退出並釋放 recognizer
        chunkQueue.clear(); chunkTimeQueue.clear(); streamQueue.clear();
        if (captureRecord != null) {
            try { captureRecord.stop(); } catch (Exception ignored) {}
        }
        if (projection != null) {
            try { projection.stop(); } catch (Exception ignored) {}
            projection = null;
        }
        stopService(new Intent(this, CaptureService.class));
        volumeBar.setProgress(0);
        if (was) setMicInfo("內部音訊：已停止（共辨識 " + internalChunkCount + " 塊）");
        updateMainButton();
    }

    private void captureLoop(int gen) {
        int rate = 16000;
        AudioRecord rec = null;
        try {
            AudioPlaybackCaptureConfiguration config =
                    new AudioPlaybackCaptureConfiguration.Builder(projection)
                            .addMatchingUsage(AudioAttributes.USAGE_MEDIA)
                            .addMatchingUsage(AudioAttributes.USAGE_GAME)
                            .addMatchingUsage(AudioAttributes.USAGE_UNKNOWN)
                            .build();
            int minBuf = AudioRecord.getMinBufferSize(rate,
                    AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
            rec = new AudioRecord.Builder()
                    .setAudioFormat(new AudioFormat.Builder()
                            .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                            .setSampleRate(rate)
                            .setChannelMask(AudioFormat.CHANNEL_IN_MONO)
                            .build())
                    .setBufferSizeInBytes(Math.max(minBuf, rate * 2))
                    .setAudioPlaybackCaptureConfig(config)
                    .build();
            captureRecord = rec;
            if (rec.getState() != AudioRecord.STATE_INITIALIZED)
                throw new Exception("AudioRecord 初始化失敗");
            rec.startRecording();
            diagCaptureRate = rec.getSampleRate();
            diagCaptureChannels = Math.max(1, rec.getChannelCount());
        } catch (Exception e) {
            diagLastError = "內部音訊擷取啟動失敗：" + e.getMessage();
            ui.post(() -> {
                setStatus("內部音訊擷取啟動失敗：" + e.getMessage()
                        + "。可能原因：授權失效、裝置不支援 playback capture。"
                        + "請改用「裝置端麥克風」或「本地版串流」模式。");
                stopInternal();
            });
            return;
        }
        // 切塊：累積語音，滿 6 秒或語音後靜音 0.8 秒（且至少 3 秒）送辨識；VAD 跳純靜音
        // 擷取實際格式以裝置回報為準（可能 48kHz 立體聲），下方混音+線性降採樣
        // 統一轉 16kHz 單聲道 float（/32768）再送辨識引擎，不假設請求格式即實際格式。
        int capRate = diagCaptureRate > 0 ? diagCaptureRate : rate;
        int capCh = Math.max(1, diagCaptureChannels);
        short[] buf = new short[9600];
        java.util.ArrayList<Float> resampleBuf = new java.util.ArrayList<>();
        double resampleStep = capRate / (double) rate, resampleIdx = 0;
        java.util.ArrayList<Float> chunk = new java.util.ArrayList<>();
        double speechSeconds = 0, silenceSeconds = 0;
        long chunkSpeechStartAt = 0;
        // Streaming Zipformer：100ms 幀緩衝（1600 samples @16kHz）
        float[] frameBuf = new float[1600];
        int frameFill = 0;
        boolean frameSpeech = false;
        long frameStartAt = 0;
        long lastLevelUi = 0, lastDiagUi = 0;
        try {
            while (internalActive && gen == sessionGeneration) {
                int n = rec.read(buf, 0, buf.length);
                if (n <= 0) {
                    if (n == AudioRecord.ERROR_INVALID_OPERATION
                            || n == AudioRecord.ERROR_BAD_VALUE) break;
                    continue;
                }
                int frames = n / capCh;
                if (frames <= 0) continue;
                double sum = 0;
                float[] mono = new float[frames];
                for (int i = 0; i < frames; i++) {
                    int acc = 0;
                    for (int c = 0; c < capCh; c++) acc += buf[i * capCh + c];
                    mono[i] = acc / (float) capCh;
                    sum += (double) mono[i] * mono[i];
                }
                double rms = Math.sqrt(sum / frames);
                // 混音後降採樣到 16kHz（串流線性插值，跨 buffer 連續）
                java.util.ArrayList<Float> pcm16k = new java.util.ArrayList<>();
                if (capRate == rate) {
                    for (float v : mono) pcm16k.add(v / 32768f);
                } else {
                    for (float v : mono) resampleBuf.add(v / 32768f);
                    while (resampleIdx + 1 < resampleBuf.size()) {
                        int i0 = (int) resampleIdx;
                        float frac = (float) (resampleIdx - i0);
                        pcm16k.add(resampleBuf.get(i0) * (1 - frac)
                                + resampleBuf.get(i0 + 1) * frac);
                        resampleIdx += resampleStep;
                    }
                    int consumed = (int) resampleIdx;
                    if (consumed > 0) {
                        resampleBuf.subList(0, Math.min(consumed, resampleBuf.size())).clear();
                        resampleIdx -= consumed;
                    }
                }
                long now = System.currentTimeMillis();
                if (now - lastLevelUi > 300) {
                    lastLevelUi = now;
                    int vol = (int) Math.min(100, rms / 60.0);
                    ui.post(() -> volumeBar.setProgress(vol));
                }
                boolean speech = rms > 180; // 內部音訊無環境噪音，門檻可低
                double sec = frames / (double) capRate;
                diagRms = rms;
                if (rms > diagMaxRms) diagMaxRms = rms;
                diagCapturedSec += sec;
                if (speech) diagSpeechSec += sec;
                if (!diagSilenceWarned && diagCapturedSec >= 8.0 && diagSpeechSec < 0.5) {
                    diagSilenceWarned = true;
                    diagLastError = "擷取到靜音（8 秒最高 RMS " + (int) diagMaxRms + "）";
                    setStatus("擷取到靜音，播放器音訊可能被系統阻擋（或影片未播放/靜音）。"
                            + "請確認影片正在播放且有聲音；若仍靜音，請改用「裝置端麥克風」"
                            + "（麥克風聽喇叭）或「本地版串流」模式。\n" + diagLine());
                }
                if (now - lastDiagUi > 1000 && internalActive) {
                    lastDiagUi = now;
                    setMicInfo("內部音訊擷取中｜" + diagLine());
                }
                if (sessionEngine == ENGINE_ZIPFORMER && !sessionCloudStt) {
                    // 真串流：小幀直接餵 online recognizer，不經切塊佇列
                    for (float v : pcm16k) {
                        if (frameFill == 0) { frameStartAt = now; frameSpeech = false; }
                        frameBuf[frameFill++] = v;
                        if (speech) frameSpeech = true;
                        if (frameFill == frameBuf.length) {
                            float[] frame = frameBuf.clone();
                            frameFill = 0;
                            diagSentChunks++;
                            if (!streamQueue.offer(new AudioFrame(
                                    frame, frameStartAt, frameSpeech, false))) {
                                // 背壓：解碼跟不上。丟幀計數並要求 reset stream，
                                // 避免缺口污染串流狀態；不默默丟中間幀假裝連續。
                                diagDroppedFrames++;
                                streamQueue.clear();
                                streamQueue.offer(new AudioFrame(null, now, false, true));
                                if (!diagDegraded) {
                                    diagDegraded = true;
                                    diagLastError = "Zipformer 解碼跟不上，已丟幀並重置串流";
                                    setStatus("Streaming Zipformer 解碼跟不上直播，已丟棄積壓音訊"
                                            + "並重置串流狀態，字幕可能跳句。診斷 RTF 若持續 >1，"
                                            + "此引擎在此裝置無法即時。\n" + diagLine());
                                }
                            }
                        }
                    }
                    continue;
                }
                if (speech) { speechSeconds += sec; silenceSeconds = 0; }
                else silenceSeconds += sec;
                if (speech && speechSeconds <= sec && chunkSpeechStartAt == 0) chunkSpeechStartAt = now;
                if (speechSeconds > 0) chunk.addAll(pcm16k);
                double chunkSec = chunk.size() / (double) rate;
                // v1.6.20 斷句：停頓約 0.8 秒或最大約 7 秒才送辨識，
                // 不再 0.45 秒強制切碎句子；定稿後 Segmenter 再合併碎片。
                double maxChunk = 7.0;
                double minChunk = diagDegraded ? 3.0 : 2.0;
                boolean flush = chunkSec >= maxChunk
                        || (chunkSec >= minChunk && silenceSeconds >= 0.8);
                if (flush && speechSeconds < 0.35) {
                    // 幻覺把關：近靜音/短暫聲響（如錯誤頁點擊聲）不送
                    // 辨識，避免無聲產生亂碼字幕。
                    chunk.clear(); speechSeconds = 0; silenceSeconds = 0;
                    chunkSpeechStartAt = 0;
                    diagSkippedChunks++;
                    diagLastError = "近靜音塊已跳過辨識（防幻覺字幕）";
                } else if (flush) {
                    float[] samples = new float[chunk.size()];
                    for (int i = 0; i < chunk.size(); i++) samples[i] = chunk.get(i);
                    // 語音實際結束時刻：切塊送出時刻扣掉尾端靜音，
                    // 斷句停頓以此起算不重複計時（v1.6.21）
                    long speechEndAt = now - Math.round(silenceSeconds * 1000);
                    chunk.clear(); speechSeconds = 0; silenceSeconds = 0;
                    long chunkStartAt = chunkSpeechStartAt > 0 ? chunkSpeechStartAt : now;
                    chunkSpeechStartAt = 0;
                    if (diagDegraded && (diagSentChunks % 2 == 1)) {
                        // 降載：跳過一半音訊塊，辨識不與播放搶 CPU
                        diagSkippedChunks++;
                    } else {
                        diagSentChunks++;
                        if (!chunkQueue.offer(samples)) {
                            // 佇列只留最新一塊：丟舊塊不累積，立即降載保播放
                            chunkQueue.poll(); chunkTimeQueue.poll();
                            chunkQueue.offer(samples);
                            chunkTimeQueue.offer(new long[]{chunkStartAt, now, speechEndAt});
                            diagDroppedChunks++;
                            if (!diagDegraded) {
                                diagDegraded = true;
                                setStatus("辨識跟不上，已自動降載（丟棄舊音訊塊、跳過部分音訊）"
                                        + "優先保播放流暢，字幕可能跳句。\n" + diagLine());
                            }
                        } else {
                            chunkTimeQueue.offer(new long[]{chunkStartAt, now, speechEndAt});
                        }
                    }
                } else if (speechSeconds == 0 && silenceSeconds > 2.0) {
                    chunk.clear(); chunkSpeechStartAt = 0; // 純靜音不累積
                }
            }
        } finally {
            try { rec.stop(); } catch (Exception ignored) {}
            rec.release();
            if (captureRecord == rec) captureRecord = null;
        }
    }

    private void sleepQuiet(long ms) {
        try { Thread.sleep(ms); } catch (InterruptedException ignored) {}
    }

    /** 雲端辨識迴圈：內部音訊切塊送使用者設定的 STT 端點（①辨識），
     *  原文經斷句器定稿後翻譯（②）。不需下載本地辨識模型。 */
    private void cloudSttLoop(int gen) {
        diagEngineState = "雲端辨識 STT（" + sessionModel + "）";
        setMicInfo("內部音訊：擷取＋雲端辨識中｜" + sessionModel
                + "｜等待語音…｜" + diagLine());
        while (internalActive && gen == recognizeGeneration) {
            float[] samples;
            try {
                samples = chunkQueue.poll(500,
                        java.util.concurrent.TimeUnit.MILLISECONDS);
            } catch (InterruptedException e) { break; }
            if (samples == null) continue;
            long[] chunkTimes = chunkTimeQueue.poll();
            long chunkStartAt = chunkTimes != null ? chunkTimes[0]
                    : System.currentTimeMillis();
            if (chunkTimes != null && chunkTimes.length > 1) {
                diagStageChunkMs = Math.max(0, chunkTimes[1] - chunkTimes[0]);
                diagStageQueueMs = Math.max(0,
                        System.currentTimeMillis() - chunkTimes[1]);
            }
            long chunkSpeechEndAt = chunkTimes != null
                    && chunkTimes.length > 2 ? chunkTimes[2] : -1;
            byte[] pcm = new byte[samples.length * 2];
            for (int i = 0; i < samples.length; i++) {
                int v = Math.max(-32768, Math.min(32767,
                        (int) (samples[i] * 32768f)));
                pcm[i * 2] = (byte) (v & 0xff);
                pcm[i * 2 + 1] = (byte) ((v >> 8) & 0xff);
            }
            long t0 = System.currentTimeMillis();
            try {
                String text = cleanRepetition(sttOpenAI(toWav(pcm, 16000))
                        .replaceAll("\\[[^\\]]*\\]", "").trim());
                long ms = System.currentTimeMillis() - t0;
                diagLastChunkMs = ms;
                diagLastChars = text.length();
                diagTotalChars += text.length();
                internalChunkCount++;
                if (text.isEmpty()) {
                    setStatus("內部音訊｜雲端辨識第 " + internalChunkCount
                            + " 塊未辨識到語音｜耗時 " + ms + "ms\n"
                            + diagLine());
                    continue;
                }
                deviceFinalCount++;
                setMicInfo("內部音訊：擷取＋雲端辨識中｜第 "
                        + internalChunkCount + " 塊耗時 " + ms + "ms\n"
                        + diagLine());
                translateDevice(text, chunkStartAt, null, chunkSpeechEndAt);
            } catch (Exception e) {
                diagLastError = "雲端辨識失敗：" + e.getMessage();
                setStatus("雲端辨識 STT 失敗：" + e.getMessage()
                        + "（檢查辨識端點/模型/金鑰；或下載本地辨識模型）\n"
                        + diagLine());
                sleepQuiet(1000);
            }
        }
    }

    private void offlineLoop(int gen) {
        diagEngineState = "模型載入中（" + sessionModel + "）";
        setMicInfo("內部音訊：載入辨識模型 " + sessionModel + " 中…｜" + diagLine());
        OfflineRecognizer offlineRecognizer = null;
        boolean ok;
        ModelPack pack = packForEngine(sessionEngine);
        try {
            OfflineModelConfig mc = new OfflineModelConfig();
            if (sessionEngine == ENGINE_SENSEVOICE) {
                OfflineSenseVoiceModelConfig sv = new OfflineSenseVoiceModelConfig();
                sv.setModel(onnxLocalFile(pack, "sensevoice-model.int8.onnx").getAbsolutePath());
                sv.setLanguage(senseVoiceLang());
                sv.setUseInverseTextNormalization(true);
                mc.setSenseVoice(sv);
                mc.setTokens(onnxLocalFile(pack, "sensevoice-tokens.txt").getAbsolutePath());
            } else { // Moonshine v2：encoder + merged decoder
                OfflineMoonshineModelConfig ms = new OfflineMoonshineModelConfig();
                ms.setEncoder(onnxLocalFile(pack, "moonshine-base-ja-encoder.ort")
                        .getAbsolutePath());
                ms.setMergedDecoder(onnxLocalFile(pack, "moonshine-base-ja-decoder-merged.ort")
                        .getAbsolutePath());
                mc.setMoonshine(ms);
                mc.setTokens(onnxLocalFile(pack, "moonshine-base-ja-tokens.txt")
                        .getAbsolutePath());
            }
            mc.setNumThreads(sessionThreads);
            mc.setProvider("cpu");
            mc.setDebug(false);
            OfflineRecognizerConfig cfg = new OfflineRecognizerConfig();
            cfg.setModelConfig(mc);
            offlineRecognizer = new OfflineRecognizer(null, cfg);
            ok = true;
            diagEngineState = "模型已載入（" + sessionModel + "，" + sessionThreads
                    + " 執行緒，來源 " + sessionSourceBase
                    + (sessionEngine == ENGINE_MOONSHINE && "auto".equals(sessionSourceBase)
                            ? "，假設日文" : "") + "）";
        } catch (Throwable t) {
            ok = false;
            diagEngineState = pack.shortName + " 模型載入失敗";
            diagLastError = pack.shortName + " 模型載入失敗：" + t.getMessage();
            setStatus(pack.name + " 載入失敗：" + t.getMessage()
                    + "。模型檔可能損壞或記憶體不足，請在設定刪除後重新下載，"
                    + "或改用其他 CPU 引擎。");
        }
        if (!ok) {
            if (offlineRecognizer != null) { try { offlineRecognizer.release(); } catch (Throwable ignored) {} }
            if (internalActive && gen == recognizeGeneration) ui.post(() -> {
                setStatus("辨識模型載入失敗（" + sessionModel
                        + "）。模型檔可能不完整，請在設定刪除模型後重新下載，或改用本地版串流。");
                stopInternal();
            });
            return;
        }
        setMicInfo("內部音訊：擷取＋辨識中｜模型 " + sessionModel
                + "｜" + sessionThreads + " 執行緒｜等待語音…｜" + diagLine());
        while (internalActive && gen == recognizeGeneration) {
            float[] samples;
            try {
                samples = chunkQueue.poll(500, java.util.concurrent.TimeUnit.MILLISECONDS);
            } catch (InterruptedException e) { break; }
            if (samples == null) continue;
            long[] chunkTimes = chunkTimeQueue.poll();
            long chunkSpeechStartAt = chunkTimes != null ? chunkTimes[0] : System.currentTimeMillis();
            if (chunkTimes != null && chunkTimes.length > 1) {
                diagStageChunkMs = Math.max(0, chunkTimes[1] - chunkTimes[0]);
                diagStageQueueMs = Math.max(0,
                        System.currentTimeMillis() - chunkTimes[1]);
            }
            long chunkSpeechEndAt = chunkTimes != null
                    && chunkTimes.length > 2 ? chunkTimes[2] : -1;
            double audioSec = samples.length / 16000.0;
            long t0 = System.currentTimeMillis();
            // v1.5.6 辨識看門狗：原生辨識無法中斷，逾時先記錄錯誤並降載，
            // 該塊回來後若已逾時就丟棄舊結果，管線繼續下一塊
            chunkStartedAt = t0;
            chunkAudioSec = audioSec;
            chunkTimedOut = false;
            final long chunkT0 = t0;
            final long recognizeTimeoutMs = Math.max(15000L, (long) (audioSec * 3000));
            Thread wd = new Thread(() -> {
                sleepQuiet(recognizeTimeoutMs);
                if (internalActive && gen == recognizeGeneration
                        && chunkStartedAt == chunkT0
                        && !chunkTimedOut) {
                    chunkTimedOut = true;
                    diagRecognizeTimeouts++;
                    diagDegraded = true;
                    diagLastError = "辨識逾時（>" + (recognizeTimeoutMs / 1000)
                            + " 秒），該塊將丟棄並自動降載";
                    setStatus("辨識逾時（>" + (recognizeTimeoutMs / 1000)
                            + " 秒），已記錄並自動降載，該塊回來後丟棄、繼續下一塊。\n"
                            + diagLine());
                }
            });
            wd.setDaemon(true);
            wd.start();
            String result = null;
            try {
                OfflineStream stream = offlineRecognizer.createStream();
                try {
                    stream.acceptWaveform(samples, 16000);
                    offlineRecognizer.decode(stream);
                    OfflineRecognizerResult r = offlineRecognizer.getResult(stream);
                    String lang = sessionEngine == ENGINE_MOONSHINE ? "ja"
                            : (r.getLang() == null ? "" : r.getLang());
                    String txt = r.getText() == null ? "" : r.getText();
                    result = lang + "\t1\t" + txt;
                } finally {
                    try { stream.release(); } catch (Throwable ignored) {}
                }
            } catch (Throwable t) {
                diagLastError = "辨識失敗：" + t.getMessage();
                diagLastChars = 0;
                setStatus("辨識失敗：" + t.getMessage() + "\n" + diagLine());
            }
            long ms = System.currentTimeMillis() - t0;
            diagLastChunkMs = ms;
            diagLastRtf = audioSec > 0 ? ms / (audioSec * 1000.0) : -1;
            chunkStartedAt = 0;
            if (!internalActive || gen != recognizeGeneration) break;
            if (chunkTimedOut) {
                diagLastChars = 0;
                setStatus("內部音訊｜第 " + (internalChunkCount + 1)
                        + " 塊辨識逾時已丟棄（耗時 " + ms + "ms），繼續下一塊。\n"
                        + diagLine());
                internalChunkCount++;
                sleepQuiet(600);
                continue;
            }
            internalChunkCount++;
            boolean lagging = ms > audioSec * 1000;
            internalLagStreak = lagging ? internalLagStreak + 1 : 0;
            if (internalLagStreak >= 2 && !diagDegraded) {
                diagDegraded = true;
                setStatus("辨識持續落後，已自動降載（拉長切塊、跳過部分音訊）優先保播放流暢，"
                        + "字幕可能跳句。\n" + diagLine());
            }
            String lagText = lagging
                    ? "｜落後直播（耗時大於音訊長度）" : "｜即時跟得上";
            if (internalLagStreak >= 3) {
                lagText += "｜持續落後，可試效能模式、換 SenseVoice 或本地後端串流";
            }
            if (result == null) {
                diagLastChars = 0;
                setStatus("內部音訊｜模型 " + sessionModel + "｜第 " + internalChunkCount
                        + " 塊辨識失敗｜耗時 " + ms + "ms（音訊 " + String.format("%.1f", audioSec) + " 秒）"
                        + lagText + "\n" + diagLine());
                sleepQuiet(diagDegraded ? 400 : 50);
                continue;
            }
            String detected = null, text = result;
            String[] parts = result.split("\t", 3);
            if (parts.length == 3) {
                detected = parts[0].trim();
                try { diagLastSegments = Integer.parseInt(parts[1].trim()); }
                catch (Exception ignored) { diagLastSegments = -1; }
                text = parts[2].trim();
            } else if (parts.length == 2) {
                detected = parts[0].trim(); text = parts[1].trim();
            }
            // 過濾非語音標記
            text = text.replaceAll("\\[[^\\]]*\\]", "").replaceAll("\\([^)]*\\)", "")
                    .replaceAll("<\\|[^|]*\\|>", "").trim();
            String cleaned = cleanRepetition(text);
            if (!cleaned.equals(text)) {
                diagFilteredChunks++;
                diagLastError = "已過濾重複/幻覺辨識（" + text.length() + "→" + cleaned.length() + " 字）";
                text = cleaned;
            }
            diagLastChars = text.length();
            diagTotalChars += text.length();
            if (text.isEmpty()) {
                if (diagTotalChars == 0 && internalChunkCount >= 3)
                    diagLastError = "已送 " + diagSentChunks + " 塊辨識但回傳 0 字"
                            + "（擷取最高 RMS " + (int) diagMaxRms + "）";
                setStatus("內部音訊｜模型 " + sessionModel + "｜第 " + internalChunkCount
                        + " 塊未辨識到語音（回傳 0 字）｜耗時 " + ms + "ms（音訊 "
                        + String.format("%.1f", audioSec) + " 秒）" + lagText
                        + "\n" + diagLine());
                sleepQuiet(diagDegraded ? 400 : 50);
                continue;
            }
            deviceFinalCount++;
            setMicInfo("內部音訊：擷取＋辨識中｜模型 " + sessionModel + "｜第 "
                    + internalChunkCount + " 塊耗時 " + ms + "ms（音訊 "
                    + String.format("%.1f", audioSec) + " 秒）" + lagText
                    + (detected != null && !detected.isEmpty() ? "｜偵測語言 " + detected : "")
                    + "\n" + diagLine());
            String detectedBase = detected;
            if ("zh".equals(detectedBase)) detectedBase = "zh-TW";
            if (detectedBase != null && !detectedBase.isEmpty())
                prefs.edit().putString("lastDetectedBase", detectedBase).apply();
            // v1.5.7 流水線平行：翻譯是非同步的，送出後立刻辨識下一塊，
            // 上一塊翻譯與下一塊辨識同時進行。v1.6.21 移除每塊固定
            // 50ms 間隔（佇列 poll 本身會阻塞等待，不需錯峰睡眠）。
            translateDevice(text, chunkSpeechStartAt, detectedBase, chunkSpeechEndAt);
            if (diagDegraded) sleepQuiet(200);
        }
        if (offlineRecognizer != null) {
            try { offlineRecognizer.release(); } catch (Throwable ignored) {}
        }
    }

    // Zipformer 語言標籤 decoder：原檔 hash 驗證後複製並改 Clip 常數 1 byte，
    // 修補後 hash 驗證通過才啟用；原檔保留供其他語言/回滾。見常數區說明。
    private File prepareZipformerDecoder(int langId) throws Exception {
        ModelPack pack = packForEngine(ENGINE_ZIPFORMER);
        File original = onnxLocalFile(pack, "zipformer8-decoder.onnx");
        File patched = zipformerPatchedDecoderFile(langId);
        String expectPatched = ZIPFORMER_PATCHED_DECODER_SHA256[langId];
        if (patched.exists() && patched.length() == original.length()
                && expectPatched.equals(sha256Hex(patched))) return patched;
        ModelFile decoderFile = null;
        for (ModelFile f : pack.files)
            if (f.local.equals("zipformer8-decoder.onnx")) decoderFile = f;
        if (decoderFile == null || original.length() != decoderFile.bytes
                || !decoderFile.sha256.equals(sha256Hex(original)))
            throw new Exception("Zipformer decoder 原檔驗證失敗，請刪除模型重新下載");
        File tmp = new File(getFilesDir(), patched.getName() + ".part");
        try {
            try (InputStream in = new java.io.FileInputStream(original);
                 FileOutputStream out = new FileOutputStream(tmp)) {
                byte[] buf = new byte[65536]; int n;
                while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
            }
            try (RandomAccessFile raf = new RandomAccessFile(tmp, "rw")) {
                raf.seek(ZIPFORMER_DECODER_CLIP_OFFSET);
                byte[] v = new byte[8];
                raf.readFully(v);
                for (byte b : v)
                    if (b != 0) throw new Exception("Zipformer decoder 結構不符預期，拒絕修補");
                raf.seek(ZIPFORMER_DECODER_CLIP_OFFSET);
                raf.write(langId); // int64 little-endian：Clip min 0 -> 語言 token id
                raf.getFD().sync();
            }
            if (!expectPatched.equals(sha256Hex(tmp)))
                throw new Exception("Zipformer decoder 語言標籤修補驗證失敗");
            if (patched.exists()) patched.delete();
            if (!tmp.renameTo(patched)) throw new Exception("Zipformer decoder 檔案移動失敗");
            return patched;
        } catch (Exception e) {
            tmp.delete();
            throw e;
        }
    }

    private static String stripZipformerTags(String text) {
        if (text == null) return "";
        return text.replaceAll("<(ZH|EN|VI|RU|JA|AR|TH|ID|blk|sos/eos|unk)>", "")
                .replaceAll("\\s+", " ").trim();
    }

    // Streaming Zipformer 真串流：100ms 幀餵入、partial 即時顯示原文，
    // endpoint 定稿後才 cleanRepetition＋ML Kit 翻譯（避免逐字翻譯抖動）。
    private void onlineLoop(int gen) {
        ModelPack pack = packForEngine(ENGINE_ZIPFORMER);
        int langId = zipformerLangId(sessionSourceBase);
        OnlineRecognizer recognizer = null;
        OnlineStream stream = null;
        try {
            File decoder = prepareZipformerDecoder(langId);
            OnlineTransducerModelConfig transducer = new OnlineTransducerModelConfig();
            transducer.setEncoder(onnxLocalFile(pack, "zipformer8-encoder.int8.onnx")
                    .getAbsolutePath());
            transducer.setDecoder(decoder.getAbsolutePath());
            transducer.setJoiner(onnxLocalFile(pack, "zipformer8-joiner.int8.onnx")
                    .getAbsolutePath());
            OnlineModelConfig mc = new OnlineModelConfig();
            mc.setTransducer(transducer);
            mc.setTokens(onnxLocalFile(pack, "zipformer8-tokens.txt").getAbsolutePath());
            mc.setNumThreads(sessionThreads);
            mc.setProvider("cpu");
            mc.setDebug(false);
            FeatureConfig feat = new FeatureConfig();
            feat.setSampleRate(16000);
            feat.setFeatureDim(80);
            EndpointConfig endpoint = new EndpointConfig();
            endpoint.setRule1(new EndpointRule(false, 2.4f, 0f));
            endpoint.setRule2(new EndpointRule(true, 0.9f, 0f));
            endpoint.setRule3(new EndpointRule(false, 0f, 15f));
            OnlineRecognizerConfig cfg = new OnlineRecognizerConfig();
            cfg.setFeatConfig(feat);
            cfg.setModelConfig(mc);
            cfg.setEndpointConfig(endpoint);
            cfg.setEnableEndpoint(true);
            cfg.setDecodingMethod("greedy_search");
            recognizer = new OnlineRecognizer(null, cfg);
            stream = recognizer.createStream("");
            diagEngineState = "模型已載入（zipformer8，" + sessionThreads
                    + " 執行緒，來源 " + sessionSourceBase + "，語言標籤 id " + langId + "）";
            setMicInfo("內部音訊：串流擷取＋辨識中｜模型 zipformer8｜"
                    + sessionThreads + " 執行緒｜等待語音…｜" + diagLine());
        } catch (Throwable t) {
            diagEngineState = "Zipformer 模型載入失敗";
            diagLastError = "Zipformer 模型載入失敗：" + t.getMessage();
            setStatus("Streaming Zipformer 載入失敗：" + t.getMessage()
                    + "。模型檔可能損壞或記憶體不足（encoder int8 約 283MiB），"
                    + "請在設定刪除後重新下載，或改用其他 CPU 引擎。");
            if (stream != null) { try { stream.release(); } catch (Throwable ignored) {} }
            if (recognizer != null) { try { recognizer.release(); } catch (Throwable ignored) {} }
            if (internalActive && gen == recognizeGeneration) ui.post(this::stopInternal);
            return;
        }
        String lastPartial = "";
        long utteranceStartAt = 0, lastPartialUi = 0;
        int lagStreak = 0;
        try {
            while (internalActive && gen == recognizeGeneration) {
                AudioFrame frame;
                try {
                    frame = streamQueue.poll(200, java.util.concurrent.TimeUnit.MILLISECONDS);
                } catch (InterruptedException e) { break; }
                if (frame == null) continue;
                if (frame.reset) {
                    recognizer.reset(stream);
                    lastPartial = "";
                    utteranceStartAt = 0;
                    continue;
                }
                if (frame.speech && utteranceStartAt == 0) utteranceStartAt = frame.capturedAt;
                long t0 = System.currentTimeMillis();
                stream.acceptWaveform(frame.samples, 16000);
                while (recognizer.isReady(stream)) recognizer.decode(stream);
                long ms = System.currentTimeMillis() - t0;
                diagLastChunkMs = ms;
                diagLastRtf = ms / 100.0; // 每幀 100ms 音訊
                lagStreak = ms > 100 ? lagStreak + 1 : 0;
                if (lagStreak >= 30 && !diagDegraded) {
                    diagDegraded = true;
                    diagLastError = "Zipformer 每幀解碼持續超過 100ms（RTF>1）";
                    setStatus("Streaming Zipformer 解碼持續落後（RTF>1），"
                            + "此引擎在此裝置可能無法即時跟上直播，字幕延遲會累積。\n" + diagLine());
                }
                OnlineRecognizerResult r = recognizer.getResult(stream);
                String text = stripZipformerTags(r == null ? "" : r.getText());
                boolean endpoint = recognizer.isEndpoint(stream);
                if (endpoint) {
                    recognizer.reset(stream);
                    lastPartial = "";
                    long startAt = utteranceStartAt > 0 ? utteranceStartAt : frame.capturedAt;
                    utteranceStartAt = 0;
                    if (!text.isEmpty()) {
                        String cleaned = cleanRepetition(text);
                        if (!cleaned.equals(text)) {
                            diagFilteredChunks++;
                            diagLastError = "已過濾重複/幻覺辨識（" + text.length()
                                    + "→" + cleaned.length() + " 字）";
                            text = cleaned;
                        }
                    }
                    diagLastChars = text.length();
                    diagTotalChars += text.length();
                    if (!text.isEmpty()) {
                        diagFinalCount++;
                        internalChunkCount++;
                        deviceFinalCount++;
                        String detectedBase = sessionSourceBase.startsWith("zh")
                                ? "zh-TW" : sessionSourceBase;
                        setMicInfo("內部音訊：串流辨識中｜模型 zipformer8｜final 第 "
                                + diagFinalCount + " 句｜每幀解碼 " + ms + "ms\n" + diagLine());
                        translateDevice(text, startAt, detectedBase, frame.capturedAt);
                    }
                } else if (!text.isEmpty() && !text.equals(lastPartial)) {
                    lastPartial = text;
                    diagPartialCount++;
                    diagLastChars = text.length();
                    long now = System.currentTimeMillis();
                    if (now - lastPartialUi > 250) {
                        lastPartialUi = now;
                        // v1.6.21 partial 先行翻譯（ML Kit 快速軌，
                        // 節流在 showProvisionalPartial 內）
                        showProvisionalPartial(capSubtitle(text),
                                sessionSourceBase.startsWith("zh")
                                        ? "zh-TW" : sessionSourceBase);
                        setMicInfo("內部音訊：串流辨識中（partial）｜模型 zipformer8｜每幀解碼 "
                                + ms + "ms\n" + diagLine());
                    }
                }
            }
        } catch (Throwable t) {
            diagLastError = "Zipformer 串流辨識失敗：" + t.getMessage();
            setStatus("Streaming Zipformer 辨識失敗：" + t.getMessage()
                    + "。請停止後重新開始，或改用其他 CPU 引擎。\n" + diagLine());
            if (internalActive && gen == recognizeGeneration) ui.post(this::stopInternal);
        } finally {
            if (stream != null) { try { stream.release(); } catch (Throwable ignored) {} }
            if (recognizer != null) { try { recognizer.release(); } catch (Throwable ignored) {} }
        }
    }

    // ---------- v1.6.23 全螢幕翻面 ----------
    // 沉浸全螢幕內「翻面」按鈕：LANDSCAPE ↔ REVERSE_LANDSCAPE 切換，
    // 記住方向（fullscreenReverse），退出還原進入前方向。Activity
    // configChanges 含 orientation，翻面不重建、不重載播放器；字幕/
    // 聊天疊加保留（寬度以長邊計算，翻面後不變）。
    private void attachFlipBtn() {
        // v1.6.24 翻面鈕在全螢幕頂部中央列內，不再單獨壓播放器上方
        if (fullscreenContainer == null) return;
        attachFullscreenControlBar();
    }

    private void toggleFullscreenFlip() {
        boolean reverse = !prefs.getBoolean("fullscreenReverse", false);
        prefs.edit().putBoolean("fullscreenReverse", reverse).apply();
        setRequestedOrientation(reverse
                ? ActivityInfo.SCREEN_ORIENTATION_REVERSE_LANDSCAPE
                : ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE);
        toast(reverse ? "已翻面（反向橫向，已記住）"
                : "已翻面（正向橫向，已記住）");
        // 翻面後疊加層寬度/字幕位置重算，確保不重疊不被切
        ui.postDelayed(() -> {
            if (!isFullscreen) return;
            if (overlayChatView != null
                    && overlayChatView.getParent() != null) {
                detachOverlayChat();
                attachOverlayChat();
            }
            attachFlipBtn();
            applyImmersive(true);
        }, 350);
    }

    // ---------- v1.6.23 一鍵本地模型自我測試 ----------
    // 內建已知答案合成音（assets PCM）走完整管線：就緒檢查→載入→
    // 辨識對照→目前翻譯引擎翻繁中。每步狀態與耗時，失敗停該步白話
    // 說明＋下一步，原始錯誤收診斷詳情（結果區尾段）。不需麥克風、
    // 不改設定、可取消；辨識進行中拒絕（不衝突）。翻譯未設定明示
    // 跳過，不誤判模型故障。
    private void startSelfTest() {
        if (selfTestRunning) { toast("自我測試進行中"); return; }
        if (internalActive || deviceActive || recording || streamActive
                || convRecordingSide >= 0) {
            selfTestResult.setText(SelfTestCore.verdictText(
                    SelfTestCore.VERDICT_BUSY)
                    + "\n下一步：按停止翻譯後再按一鍵測試。");
            toast("辨識進行中，先停止再測試");
            return;
        }
        selfTestRunning = true;
        selfTestCancel = false;
        selfTestBtn.setEnabled(false);
        selfTestCancelBtn.setVisibility(View.VISIBLE);
        final int engine = engineIdx();
        final ModelPack pack = packForEngine(engine);
        new Thread(() -> {
            StringBuilder log = new StringBuilder();
            String diag = "";
            int verdict;
            try {
                log.append("自我測試：").append(pack.shortName)
                        .append("（目前選定裝置模型）\n");
                // 步驟 1 就緒
                long t0 = System.currentTimeMillis();
                boolean ready = modelPackReady(pack);
                log.append("① 模型就緒：").append(ready
                        ? "已下載 ✓（" + pack.sizeText() + "）"
                        : "未下載（約 " + pack.sizeText() + "）")
                        .append("（").append(msSince(t0)).append("）\n");
                selfTestShow(log);
                if (!ready) {
                    verdict = SelfTestCore.VERDICT_NOT_READY;
                    log.append("判定：").append(SelfTestCore.verdictText(verdict))
                            .append("\n下一步：按上方「下載語音辨識模型」下載 ")
                            .append(pack.shortName).append("（約 ")
                            .append(pack.sizeText())
                            .append("），下載完成再按一鍵測試。");
                    selfTestShow(log);
                    return;
                }
                if (selfTestCancel) {
                    log.append("判定：").append(SelfTestCore.verdictText(
                            SelfTestCore.VERDICT_CANCELLED));
                    selfTestShow(log);
                    return;
                }
                // 步驟 2+3 載入＋辨識（日文必測；SenseVoice/Zipformer 加中文）
                boolean jaPass = false, zhPass = false, zhTested = false;
                String jaText = "";
                long loadMs = -1;
                try {
                    long t1 = System.currentTimeMillis();
                    jaText = selfTestRecognize(engine, pack, "ja",
                            SelfTestCore.JA_ASSET);
                    loadMs = System.currentTimeMillis() - t1;
                    jaPass = SelfTestCore.recognizePass(
                            SelfTestCore.JA_EXPECTED, jaText);
                    log.append("② 載入＋辨識（日文測試音）：")
                            .append(jaPass ? "通過 ✓" : "未通過 ✗")
                            .append("（含載入共 ").append(loadMs).append("ms）\n")
                            .append("　預期：").append(SelfTestCore.JA_EXPECTED)
                            .append("\n　辨識：")
                            .append(jaText.isEmpty() ? "（空白）" : jaText)
                            .append("\n　相似度：")
                            .append(String.format(Locale.ROOT, "%.0f%%",
                                    SelfTestCore.similarity(
                                            SelfTestCore.JA_EXPECTED, jaText)
                                            * 100))
                            .append("\n");
                    selfTestShow(log);
                    if (engine != ENGINE_MOONSHINE && !selfTestCancel) {
                        zhTested = true;
                        long t2 = System.currentTimeMillis();
                        String zhText = selfTestRecognize(engine, pack, "zh",
                                SelfTestCore.ZH_ASSET);
                        zhPass = SelfTestCore.recognizePass(
                                SelfTestCore.ZH_EXPECTED, zhText);
                        log.append("② 載入＋辨識（中文測試音）：")
                                .append(zhPass ? "通過 ✓" : "未通過 ✗")
                                .append("（").append(msSince(t2)).append("）\n")
                                .append("　預期：").append(SelfTestCore.ZH_EXPECTED)
                                .append("\n　辨識：")
                                .append(zhText.isEmpty() ? "（空白）" : zhText)
                                .append("\n　相似度：")
                                .append(String.format(Locale.ROOT, "%.0f%%",
                                        SelfTestCore.similarity(
                                                SelfTestCore.ZH_EXPECTED, zhText)
                                                * 100))
                                .append("\n");
                        selfTestShow(log);
                    }
                } catch (Throwable t) {
                    diag = String.valueOf(t);
                    log.append("② 載入＋辨識：失敗 ✗\n")
                            .append("下一步：模型檔可能損壞或記憶體不足。"
                                    + "到進階設定刪除 ").append(pack.shortName)
                            .append(" 後重新下載，再按一鍵測試；"
                                    + "或改選其他 CPU 引擎。\n");
                    verdict = SelfTestCore.verdict(true, false, 0);
                    log.append("判定：").append(SelfTestCore.verdictText(verdict));
                    selfTestShow(log, diag);
                    return;
                }
                if (selfTestCancel) {
                    log.append("判定：").append(SelfTestCore.verdictText(
                            SelfTestCore.VERDICT_CANCELLED));
                    selfTestShow(log);
                    return;
                }
                boolean recognizePass = jaPass || (zhTested && zhPass);
                if (!recognizePass) {
                    log.append("下一步：辨識結果與已知答案差距過大。"
                            + "先確認選的引擎與來源語言相符；"
                            + "仍失敗請刪除模型重新下載，或換 SenseVoice 再測。\n");
                    verdict = SelfTestCore.verdict(true, false, 0);
                    log.append("判定：").append(SelfTestCore.verdictText(verdict));
                    selfTestShow(log);
                    return;
                }
                // 步驟 4 翻譯（目前引擎翻繁中；未設定明示跳過）
                int translateState = 0;
                String srcForTranslate = jaPass ? jaText : SelfTestCore.JA_EXPECTED;
                long t3 = System.currentTimeMillis();
                try {
                    String out = selfTestTranslate(srcForTranslate);
                    if (out == null) {
                        log.append("③ 翻譯繁中：未設定/未執行（跳過，"
                                + "不判定翻譯）\n");
                        translateState = 0;
                    } else if (out.trim().isEmpty()) {
                        log.append("③ 翻譯繁中：失敗 ✗（無譯文，")
                                .append(msSince(t3)).append("）\n")
                                .append("下一步：檢查②文字翻譯引擎設定，"
                                        + "或切換 ML Kit/B站 AI 翻譯再測。\n");
                        translateState = 2;
                    } else {
                        log.append("③ 翻譯繁中（")
                                .append(currentTranslateEngineName())
                                .append("）：通過 ✓（").append(msSince(t3))
                                .append("）\n　譯文：").append(out.trim())
                                .append("\n");
                        translateState = 1;
                    }
                } catch (Exception e) {
                    diag = String.valueOf(e);
                    log.append("③ 翻譯繁中：失敗 ✗（").append(msSince(t3))
                            .append("）\n")
                            .append("下一步：翻譯引擎連線/設定問題，"
                                    + "不是語音模型故障。檢查②文字翻譯"
                                    + "（雲端金鑰/網路），或切換 ML Kit 再測。\n");
                    translateState = 2;
                }
                verdict = SelfTestCore.verdict(true, true, translateState);
                log.append("判定：").append(SelfTestCore.verdictText(verdict));
                selfTestShow(log, diag);
            } finally {
                selfTestRunning = false;
                ui.post(() -> {
                    if (selfTestBtn != null) selfTestBtn.setEnabled(true);
                    if (selfTestCancelBtn != null)
                        selfTestCancelBtn.setVisibility(View.GONE);
                });
            }
        }, "self-test").start();
    }

    private String msSince(long t0) {
        return (System.currentTimeMillis() - t0) + "ms";
    }

    private void selfTestShow(StringBuilder log) { selfTestShow(log, ""); }

    private void selfTestShow(StringBuilder log, String diag) {
        final String text = log.toString()
                + (diag == null || diag.isEmpty() ? ""
                        : "\n診斷詳情（原始錯誤）：" + diag);
        ui.post(() -> {
            if (selfTestResult != null) selfTestResult.setText(text);
        });
    }

    private float[] loadSelfTestPcm(String asset) throws Exception {
        try (InputStream in = getAssets().open(asset)) {
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] b = new byte[16384]; int n;
            while ((n = in.read(b)) > 0) o.write(b, 0, n);
            byte[] raw = o.toByteArray();
            float[] samples = new float[raw.length / 2];
            for (int i = 0; i < samples.length; i++) {
                int v = (raw[i * 2] & 0xff) | (raw[i * 2 + 1] << 8);
                samples[i] = v / 32768f;
            }
            return samples;
        }
    }

    /** 自建 recognizer 實例辨識測試音（不共用對話/直播實例，不衝突）。 */
    private String selfTestRecognize(int engine, ModelPack pack,
                                     String lang, String asset)
            throws Exception {
        float[] samples = loadSelfTestPcm(asset);
        if (engine == ENGINE_ZIPFORMER) {
            File decoder = prepareZipformerDecoder(zipformerLangId(lang));
            OnlineTransducerModelConfig transducer =
                    new OnlineTransducerModelConfig();
            transducer.setEncoder(onnxLocalFile(pack,
                    "zipformer8-encoder.int8.onnx").getAbsolutePath());
            transducer.setDecoder(decoder.getAbsolutePath());
            transducer.setJoiner(onnxLocalFile(pack,
                    "zipformer8-joiner.int8.onnx").getAbsolutePath());
            OnlineModelConfig mc = new OnlineModelConfig();
            mc.setTransducer(transducer);
            mc.setTokens(onnxLocalFile(pack, "zipformer8-tokens.txt")
                    .getAbsolutePath());
            mc.setNumThreads(PERF_THREADS[perfIdx()]);
            mc.setProvider("cpu"); mc.setDebug(false);
            FeatureConfig feat = new FeatureConfig();
            feat.setSampleRate(16000); feat.setFeatureDim(80);
            OnlineRecognizerConfig cfg = new OnlineRecognizerConfig();
            cfg.setFeatConfig(feat); cfg.setModelConfig(mc);
            cfg.setEnableEndpoint(false);
            cfg.setDecodingMethod("greedy_search");
            OnlineRecognizer recognizer = new OnlineRecognizer(null, cfg);
            OnlineStream stream = recognizer.createStream("");
            try {
                // 100ms 分幀餵入（整段一次餵入串流模型會漏字）
                for (int i = 0; i < samples.length && !selfTestCancel;
                        i += 1600) {
                    int len = Math.min(1600, samples.length - i);
                    float[] frame = new float[len];
                    System.arraycopy(samples, i, frame, 0, len);
                    stream.acceptWaveform(frame, 16000);
                    while (recognizer.isReady(stream))
                        recognizer.decode(stream);
                }
                float[] tail = new float[16000];
                stream.acceptWaveform(tail, 16000);
                while (recognizer.isReady(stream)) recognizer.decode(stream);
                OnlineRecognizerResult r = recognizer.getResult(stream);
                return stripZipformerTags(r == null ? "" : r.getText());
            } finally {
                try { stream.release(); } catch (Throwable ignored) {}
                try { recognizer.release(); } catch (Throwable ignored) {}
            }
        }
        OfflineModelConfig mc = new OfflineModelConfig();
        if (engine == ENGINE_SENSEVOICE) {
            OfflineSenseVoiceModelConfig sv =
                    new OfflineSenseVoiceModelConfig();
            sv.setModel(onnxLocalFile(pack, "sensevoice-model.int8.onnx")
                    .getAbsolutePath());
            sv.setLanguage(senseVoiceLangFor(lang));
            sv.setUseInverseTextNormalization(true);
            mc.setSenseVoice(sv);
            mc.setTokens(onnxLocalFile(pack, "sensevoice-tokens.txt")
                    .getAbsolutePath());
        } else {
            OfflineMoonshineModelConfig ms =
                    new OfflineMoonshineModelConfig();
            ms.setEncoder(onnxLocalFile(pack,
                    "moonshine-base-ja-encoder.ort").getAbsolutePath());
            ms.setMergedDecoder(onnxLocalFile(pack,
                    "moonshine-base-ja-decoder-merged.ort").getAbsolutePath());
            mc.setMoonshine(ms);
            mc.setTokens(onnxLocalFile(pack, "moonshine-base-ja-tokens.txt")
                    .getAbsolutePath());
        }
        mc.setNumThreads(PERF_THREADS[perfIdx()]);
        mc.setProvider("cpu"); mc.setDebug(false);
        OfflineRecognizerConfig cfg = new OfflineRecognizerConfig();
        cfg.setModelConfig(mc);
        OfflineRecognizer recognizer = new OfflineRecognizer(null, cfg);
        OfflineStream stream = recognizer.createStream();
        try {
            stream.acceptWaveform(samples, 16000);
            recognizer.decode(stream);
            OfflineRecognizerResult r = recognizer.getResult(stream);
            String text = r == null || r.getText() == null
                    ? "" : r.getText().trim();
            return text.replaceAll("<\\|[^|]*\\|>", "").trim();
        } finally {
            try { stream.release(); } catch (Throwable ignored) {}
            try { recognizer.release(); } catch (Throwable ignored) {}
        }
    }

    /**
     * 目前翻譯引擎翻繁中（同步等待，自我測試執行緒呼叫）。
     * 回 null＝翻譯未設定（雲端已開但未填且不退回本地等），明示跳過。
     */
    private String selfTestTranslate(String jaText) throws Exception {
        if (cloudEnabledFor("video") && fallbackIdx() != 1) {
            try {
                return cloudTranslateKind(jaText, "zh-TW", "繁體中文",
                        "plain", null);
            } catch (Exception e) {
                if (fallbackIdx() == 2) throw e;
                // 退回 ML Kit 繼續驗證
            }
        } else if (prefs.getBoolean("cloudEnabled", false)
                && fallbackIdx() == 2
                && !cloudEnabledFor("video")) {
            return null; // 雲端未設定完成且設定不退回本地：未設定明示
        }
        // ML Kit 裝置端 ja→zh（同步等模型下載＋翻譯，上限 60 秒）
        final String[] out = new String[1];
        final Exception[] err = new Exception[1];
        final java.util.concurrent.CountDownLatch latch =
                new java.util.concurrent.CountDownLatch(1);
        Translator tr = Translation.getClient(new TranslatorOptions.Builder()
                .setSourceLanguage(mlLang("ja"))
                .setTargetLanguage(mlLang("zh-TW")).build());
        tr.downloadModelIfNeeded(new DownloadConditions.Builder().build())
                .addOnSuccessListener(v -> tr.translate(jaText)
                        .addOnSuccessListener(o -> {
                            out[0] = TraditionalChinese.convert(o);
                            latch.countDown();
                        })
                        .addOnFailureListener(e -> {
                            err[0] = e; latch.countDown();
                        }))
                .addOnFailureListener(e -> {
                    err[0] = e; latch.countDown();
                });
        if (!latch.await(60, java.util.concurrent.TimeUnit.SECONDS))
            throw new Exception("ML Kit 翻譯逾時（語言模型下載或翻譯太久）");
        try { tr.close(); } catch (Exception ignored) {}
        if (err[0] != null) throw err[0];
        return out[0];
    }

    // ---------- v1.6.23 影片留言讀取＋翻譯 ----------
    // YouTube 自寫最小 Innertube（continuation/排序/回覆串），Bilibili
    // 公開評論介面（oid=aid、熱門/最新、offset 分頁、回覆串）。
    // 留言區在播放器下方摺疊，展開才載入，不擋首屏；載入失敗不影響
    // 播放與字幕。翻譯走目前引擎批次快取去重；原文已繁中不重翻、
    // 簡體轉繁；無翻譯引擎只顯示原文並明示。Twitch 明示不適用。
    private LinearLayout commentsSection, commentsBody, commentsList;
    private TextView commentsStatus;
    private Button commentsCollapseBtn, commentsSortBtn, commentsMoreBtn,
            commentsLangBtn, commentsOfficialBtn;
    private EditText commentsInput;
    private boolean commentsCollapsed = true;
    private int commentsDisplayMode = 0; // 0 譯文＋原文 1 只原文 2 只譯文
    private int commentsSort = 0;        // 0 熱門 1 最新
    private String commentsKey = "";     // yt:<id> / bili:<bvid|aid> / tw / none
    private String commentsYtId = null;
    private BilibiliCore.Ref commentsBiliRef = null;
    private String commentsYtApiKey = "", commentsYtVer = "";
    private String commentsNextToken = "", commentsHotToken = "",
            commentsNewToken = "";
    private String commentsBiliOffset = "";
    private long commentsBiliAid = 0;
    private volatile int commentsGen = 0;
    private volatile boolean commentsLoading = false;
    private boolean commentsLoadedOnce = false;
    private final ArrayList<CommentRow> commentRows = new ArrayList<>();
    private final java.util.HashSet<String> commentSeenIds =
            new java.util.HashSet<>(); // v1.6.28 跨頁去重
    private final LinkedHashMap<String, String> commentsCache =
            new LinkedHashMap<>();

    private static final class CommentRow {
        CommentsCore.Comment c;
        String translated = null;
        String note = "";
        TextView view;
        LinearLayout repliesBox;
        Button repliesBtn;
        boolean repliesLoaded = false;
        int replyPage = 1;
        String replyNextToken = "";
        final ArrayList<CommentRow> replyRows = new ArrayList<>();
    }

    private void buildCommentsUi(LinearLayout root) {
        commentsSection = new LinearLayout(this);
        commentsSection.setOrientation(LinearLayout.VERTICAL);
        commentsSection.setBackground(rounded(C_CARD, 14, C_STROKE, 1));
        commentsSection.setPadding(dp(12), dp(10), dp(12), dp(10));
        LinearLayout.LayoutParams secLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        secLp.topMargin = dp(12);
        commentsSection.setLayoutParams(secLp);
        LinearLayout head = new LinearLayout(this);
        head.setGravity(Gravity.CENTER_VERTICAL);
        TextView title = new TextView(this);
        title.setText("🗨 影片留言（翻譯）");
        title.setTextSize(15); title.setTextColor(C_TEXT);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setLayoutParams(new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        commentsCollapseBtn = btn("展開留言");
        commentsCollapseBtn.setMinWidth(0); commentsCollapseBtn.setMinHeight(dp(48));
        commentsCollapseBtn.setOnClickListener(v -> {
            commentsCollapsed = !commentsCollapsed;
            refreshCommentsVisibility();
            if (!commentsCollapsed && !commentsLoadedOnce) loadComments(true);
        });
        head.addView(title); head.addView(commentsCollapseBtn);
        commentsSection.addView(head);
        commentsBody = new LinearLayout(this);
        commentsBody.setOrientation(LinearLayout.VERTICAL);
        commentsSection.addView(commentsBody);
        commentsStatus = infoText(); commentsStatus.setTextColor(C_TEXT);
        commentsStatus.setTextSize(13);
        commentsStatus.setText("貼影片連結後展開留言。");
        commentsBody.addView(commentsStatus);
        LinearLayout row = new LinearLayout(this);
        commentsSortBtn = btn("排序：熱門");
        commentsSortBtn.setOnClickListener(v -> {
            commentsSort = commentsSort == 0 ? 1 : 0;
            commentsSortBtn.setText(commentsSort == 0
                    ? "排序：熱門" : "排序：最新");
            loadComments(true);
        });
        commentsLangBtn = btn("顯示：譯文＋原文");
        commentsLangBtn.setOnClickListener(v -> {
            commentsDisplayMode = (commentsDisplayMode + 1) % 3;
            commentsLangBtn.setText(commentsDisplayMode == 0
                    ? "顯示：譯文＋原文"
                    : commentsDisplayMode == 1 ? "顯示：只原文"
                    : "顯示：只譯文");
            for (CommentRow r : commentRows) renderCommentRow(r);
        });
        Button refreshBtn = btn("重新整理");
        refreshBtn.setOnClickListener(v -> loadComments(true));
        commentsOfficialBtn = btn("在官方開啟");
        commentsOfficialBtn.setOnClickListener(v -> {
            String u = commentsYtId != null
                    ? "https://www.youtube.com/watch?v=" + commentsYtId
                    : commentsBiliRef != null
                            ? commentsBiliRef.canonicalUrl() : "";
            if (u.isEmpty()) toast("先貼上 YouTube／Bilibili 影片連結");
            else openUrl(u);
        });
        for (Button b : new Button[]{commentsSortBtn, commentsLangBtn,
                refreshBtn, commentsOfficialBtn}) {
            b.setMinWidth(0); b.setMinHeight(dp(48)); b.setSingleLine(true);
            b.setTextSize(12);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(6)); lp.topMargin = dp(6); b.setLayoutParams(lp);
            row.addView(b);
        }
        commentsBody.addView(row);
        commentsList = new LinearLayout(this);
        commentsList.setOrientation(LinearLayout.VERTICAL);
        commentsBody.addView(commentsList);
        commentsMoreBtn = btn("載入更多留言");
        commentsMoreBtn.setVisibility(View.GONE);
        commentsMoreBtn.setOnClickListener(v -> loadComments(false));
        commentsBody.addView(commentsMoreBtn);
        // Bilibili 留言發送（QR 登入後；預覽確認才送，不自動送）
        LinearLayout sendRow = new LinearLayout(this);
        commentsInput = field("寫留言（Bilibili 登入後可送出）", false);
        commentsInput.setLayoutParams(new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        Button sendBtn = btn("預覽送出");
        sendBtn.setMinWidth(dp(96));
        sendBtn.setOnClickListener(v -> biliCommentPreview());
        sendRow.addView(commentsInput); sendRow.addView(sendBtn);
        commentsBody.addView(sendRow);
        root.addView(commentsSection);
        videoOnlyViews.add(commentsSection);
        refreshCommentsVisibility();
    }

    private void refreshCommentsVisibility() {
        if (commentsBody != null)
            commentsBody.setVisibility(commentsCollapsed
                    ? View.GONE : View.VISIBLE);
        if (commentsCollapseBtn != null)
            commentsCollapseBtn.setText(commentsCollapsed
                    ? "展開留言" : "收合留言");
    }

    /** 連結變更時更新留言來源（不自動載入，展開才載，不擋首屏）。 */
    private void commentsOnUrl(String url) {
        if (commentsSection == null) return;
        String ytId = LiveChat.youtubeId(url);
        String twCh = ytId == null ? LiveChat.twitchChannel(url) : null;
        BilibiliCore.Ref bili = (ytId == null && twCh == null)
                ? BilibiliCore.parse(url) : null;
        String key;
        if (ytId != null) key = "yt:" + ytId;
        else if (bili != null && !bili.isLive())
            key = "bili:" + (bili.bvid.isEmpty() ? bili.aid : bili.bvid)
                    + ":" + bili.epId;
        else if (twCh != null) key = "tw:" + twCh;
        else if (bili != null) key = "bili-live";
        else key = "none";
        if (key.equals(commentsKey)) return;
        commentsKey = key;
        commentsGen++;
        commentsLoadedOnce = false;
        commentsYtId = ytId;
        commentsBiliRef = bili;
        commentsNextToken = ""; commentsHotToken = ""; commentsNewToken = "";
        commentsBiliOffset = ""; commentsBiliAid = 0;
        commentRows.clear();
        commentSeenIds.clear();
        if (commentsList != null) commentsList.removeAllViews();
        if (commentsMoreBtn != null) commentsMoreBtn.setVisibility(View.GONE);
        String status;
        if (ytId != null)
            status = "YouTube 留言：展開後讀取熱門留言並翻譯"
                    + "（免登入公開留言；留言關閉/會員限定會明示）。";
        else if (bili != null && !bili.isLive())
            status = "Bilibili 留言：展開後讀取熱門留言並翻譯"
                    + "（公開評論介面；已登入時用你的帳號權限讀取）。";
        else if (twCh != null)
            status = "Twitch 沒有影片留言區（留言不適用）："
                    + "即時聊天在上方聊天室面板翻譯。";
        else if (bili != null)
            status = "Bilibili 直播沒有影片留言區：彈幕在上方聊天室面板翻譯。";
        else
            status = "貼上 YouTube／Bilibili 影片連結後，"
                    + "展開留言讀取並翻譯（不影響播放與字幕）。";
        if (commentsStatus != null) commentsStatus.setText(status);
        if (!commentsCollapsed
                && (ytId != null || (bili != null && !bili.isLive())))
            loadComments(true);
    }

    private void loadComments(boolean firstPage) {
        if (commentsLoading) { toast("留言載入中"); return; }
        if (commentsYtId == null && commentsBiliRef == null) {
            commentsStatus.setText(commentsKey.startsWith("tw:")
                    ? "Twitch 無留言區，聊天在上方。"
                    : "先貼影片連結。");
            return;
        }
        if (commentsBiliRef != null && commentsBiliRef.isLive()) {
            commentsStatus.setText("直播彈幕在上方聊天面板。");
            return;
        }
        commentsLoading = true;
        commentsLoadedOnce = true;
        final int gen = commentsGen;
        commentsStatus.setText(firstPage ? "留言載入中…"
                : "載入更多留言中…");
        new Thread(() -> {
            try {
                CommentsCore.Page page = commentsYtId != null
                        ? fetchYouTubeComments(firstPage)
                        : fetchBilibiliComments(firstPage);
                ui.post(() -> {
                    commentsLoading = false;
                    if (gen != commentsGen) return;
                    applyCommentsPage(page, firstPage);
                });
            } catch (Exception e) {
                ui.post(() -> {
                    commentsLoading = false;
                    if (gen != commentsGen) return;
                    commentsStatus.setText(e.getMessage()
                            + "\n（留言載入失敗不影響播放與字幕）");
                    if (commentsMoreBtn != null && !firstPage)
                        commentsMoreBtn.setVisibility(View.VISIBLE);
                });
            }
        }, "comments").start();
    }

    private CommentsCore.Page fetchYouTubeComments(boolean firstPage)
            throws Exception {
        String token;
        if (firstPage) {
            // 排序切換且已有 token 時直接用排序 token，不重抓觀看頁
            String sortToken = commentsSort == 0
                    ? commentsHotToken : commentsNewToken;
            if (!sortToken.isEmpty() && !commentsYtApiKey.isEmpty()) {
                token = sortToken;
            } else {
                String[] watch = chatHttp("https://www.youtube.com/watch?v="
                        + commentsYtId, "GET", null);
                if (!"200".equals(watch[0]))
                    throw new Exception("YouTube 留言讀取失敗（HTTP "
                            + watch[0] + "），播放與字幕不受影響。"
                            + "下一步：稍後重新整理，或按「在官方開啟」看留言。");
                String key = regexGroup(watch[1],
                        "\"INNERTUBE_API_KEY\":\"([^\"]+)\"");
                String ver = regexGroup(watch[1],
                        "\"INNERTUBE_CLIENT_VERSION\":\"([^\"]+)\"");
                JSONObject initial = extractYtInitialData(watch[1]);
                if (key == null || initial == null)
                    throw new Exception("YouTube 留言入口解析失敗"
                            + "（可能被 consent/機器人檢查擋下），"
                            + "播放與字幕不受影響。下一步：稍後重新整理，"
                            + "或按「在官方開啟」看留言。");
                commentsYtApiKey = key;
                commentsYtVer = ver == null ? "2.20240101.00.00" : ver;
                CommentsCore.Page entry =
                        CommentsCore.parseYouTubeWatch(initial);
                if (entry.disabled) return entry;
                token = entry.nextContinuation;
                // 預設熱門；選最新時第一頁回應表頭才有最新 token，
                // 先取熱門頁拿 sort token 再切（apply 時自動續切）。
            }
        } else {
            token = commentsNextToken;
            if (token.isEmpty())
                throw new Exception("沒有更多留言了。");
        }
        CommentsCore.Page page = ytCommentsNext(token);
        if (firstPage && commentsSort == 1
                && !page.sortNewToken.isEmpty()
                && page.sortNewToken.equals(commentsNewToken)
                && !token.equals(page.sortNewToken)) {
            // 剛拿到最新排序 token：切到最新再回傳
            page = ytCommentsNext(page.sortNewToken);
        }
        return page;
    }

    private CommentsCore.Page ytCommentsNext(String token) throws Exception {
        JSONObject ctx = new JSONObject().put("client", new JSONObject()
                .put("clientName", "WEB").put("clientVersion", commentsYtVer)
                .put("hl", "zh-TW").put("gl", "TW"));
        JSONObject req = new JSONObject().put("context", ctx)
                .put("continuation", token);
        String[] r = chatHttp("https://www.youtube.com/youtubei/v1/next?key="
                + commentsYtApiKey, "POST", req);
        if (!"200".equals(r[0]))
            throw new Exception("YouTube 留言讀取失敗（HTTP " + r[0]
                    + ("429".equals(r[0]) ? "，要求放慢請求" : "")
                    + "），播放與字幕不受影響。下一步：稍後重新整理，"
                    + "或按「在官方開啟」看留言。");
        return CommentsCore.parseYouTubeNext(new JSONObject(r[1]));
    }

    /** 取匿名 buvid（官方 finger/spi，一次保存重用；失敗不擋留言）。 */
    private void ensureBiliBuvid() {
        if (!prefs.getString("biliBuvid3", "").isEmpty()) return;
        try {
            HttpURLConnection c = open(
                    "https://api.bilibili.com/x/frontend/finger/spi",
                    "GET", 15000);
            c.setRequestProperty("User-Agent",
                    "Mozilla/5.0 (Linux; Android 13; Pixel 7) "
                            + "AppleWebKit/537.36 (KHTML, like Gecko) "
                            + "Chrome/120.0.6099.43 Mobile Safari/537.36");
            c.setRequestProperty("Referer", "https://www.bilibili.com/");
            InputStream in = c.getInputStream();
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] b = new byte[8192]; int n;
            while ((n = in.read(b)) > 0 && o.size() < 200000)
                o.write(b, 0, n);
            String[] buvid = BilibiliCore.parseBuvid(new JSONObject(
                    new String(o.toByteArray(), StandardCharsets.UTF_8)));
            if (buvid != null)
                prefs.edit().putString("biliBuvid3", buvid[0])
                        .putString("biliBuvid4", buvid[1]).apply();
        } catch (Exception ignored) {}
    }

    /**
     * 留言 WBI 簽名 GET（v1.6.28）：回 -352 時刷新金鑰重簽一次，
     * 仍 -352 交呼叫端白話明示，不假造留言。
     */
    private JSONObject biliCommentsSignedGet(String base,
            LinkedHashMap<String, String> params) throws Exception {
        ensureBiliBuvid();
        JSONObject root = biliSignedGet(base, params);
        if (root.optInt("code", 0) == -352) {
            wbiMixin = ""; wbiMixinAt = 0;
            root = biliSignedGet(base, params);
        }
        return root;
    }

    private CommentsCore.Page fetchBilibiliComments(boolean firstPage)
            throws Exception {
        if (commentsBiliAid == 0) {
            BilibiliCore.Ref ref = commentsBiliRef;
            if (ref != null && !ref.aid.isEmpty()
                    && !"0".equals(ref.aid)) {
                commentsBiliAid = Long.parseLong(ref.aid);
            } else if (ref != null && !ref.bvid.isEmpty()) {
                LinkedHashMap<String, String> params = new LinkedHashMap<>();
                params.put("bvid", ref.bvid);
                JSONObject root = biliSignedGet(
                        "https://api.bilibili.com/x/web-interface/wbi/view",
                        params);
                BilibiliCore.ViewInfo info = BilibiliCore.parseView(root);
                if (!info.aid.isEmpty() && !"0".equals(info.aid))
                    commentsBiliAid = Long.parseLong(info.aid);
            } else if (ref != null
                    && (ref.kind == BilibiliCore.KIND_EP
                            || ref.kind == BilibiliCore.KIND_SS)) {
                String q = !ref.epId.isEmpty() ? "ep_id=" + ref.epId
                        : "season_id=" + ref.ssId;
                JSONObject root = biliGetJson("https://api.bilibili.com"
                        + "/pgc/view/web/season?" + q);
                BilibiliCore.ViewInfo info = BilibiliCore.parseSeason(root);
                if (!info.parts.isEmpty()
                        && !info.parts.get(0).aid.isEmpty())
                    commentsBiliAid = Long.parseLong(info.parts.get(0).aid);
            }
            if (commentsBiliAid == 0)
                throw new Exception("取不到這支 Bilibili 影片的 aid，"
                        + "留言無法讀取（播放與字幕不受影響）。"
                        + "下一步：按「在官方開啟」到官方頁看留言。");
        }
        // v1.6.28：留言介面需 WBI 簽名，未簽名回 -352。
        LinkedHashMap<String, String> params = new LinkedHashMap<>();
        params.put("type", "1");
        params.put("oid", String.valueOf(commentsBiliAid));
        params.put("mode", commentsSort == 0 ? "3" : "2");
        params.put("ps", "20");
        if (!firstPage && !commentsBiliOffset.isEmpty()) {
            String pagination = new JSONObject()
                    .put("offset", commentsBiliOffset).toString();
            params.put("pagination_str", pagination);
        }
        JSONObject root;
        try {
            root = biliCommentsSignedGet(
                    "https://api.bilibili.com/x/v2/reply/main", params);
        } catch (Exception e) {
            int http = e.getMessage() != null
                    && e.getMessage().contains("412") ? 412 : 0;
            throw new Exception(CommentsCore.bilibiliErrorText(
                    http, 0, e.getMessage()));
        }
        CommentsCore.Page page = CommentsCore.parseBilibiliMain(root);
        if (page.apiCode != 0 && page.comments.isEmpty())
            throw new Exception(CommentsCore.bilibiliErrorText(
                    200, page.apiCode, page.apiMessage));
        return page;
    }

    private void applyCommentsPage(CommentsCore.Page page, boolean firstPage) {
        if (page.disabled) {
            commentsStatus.setText(page.disabledReason);
            commentsMoreBtn.setVisibility(View.GONE);
            if (firstPage) {
                commentRows.clear();
                commentsList.removeAllViews();
            }
            return;
        }
        if (!page.sortHotToken.isEmpty()) commentsHotToken = page.sortHotToken;
        if (!page.sortNewToken.isEmpty()) commentsNewToken = page.sortNewToken;
        commentsNextToken = page.nextContinuation;
        commentsBiliOffset = page.nextOffset;
        if (firstPage) {
            commentRows.clear();
            commentSeenIds.clear();
            commentsList.removeAllViews();
        }
        ArrayList<CommentRow> added = new ArrayList<>();
        for (CommentsCore.Comment c
                : CommentsCore.dedupe(page.comments, commentSeenIds)) {
            CommentRow row = new CommentRow();
            row.c = c;
            row.replyNextToken = c.replyContinuation;
            commentRows.add(row);
            added.add(row);
            commentsList.addView(buildCommentRowView(row, 0));
        }
        boolean hasMore = commentsYtId != null
                ? !commentsNextToken.isEmpty()
                : !page.isEnd && !commentsBiliOffset.isEmpty();
        commentsMoreBtn.setVisibility(hasMore ? View.VISIBLE : View.GONE);
        String count = page.countText.isEmpty()
                ? (page.totalCount >= 0
                        ? CommentsCore.formatCount(page.totalCount) + " 則留言"
                        : "")
                : page.countText;
        if (commentRows.isEmpty()) {
            // v1.6.28：空頁明示原因，不留空白留言區
            commentsStatus.setText(CommentsCore.emptyReason(
                    commentsYtId != null ? "YouTube" : "Bilibili",
                    page.totalCount));
            commentsMoreBtn.setVisibility(View.GONE);
            return;
        }
        commentsStatus.setText((commentsYtId != null
                ? "YouTube 留言" : "Bilibili 留言")
                + (count.isEmpty() ? "" : "（" + count + "）")
                + "｜排序：" + (commentsSort == 0 ? "熱門" : "最新")
                + "｜已顯示 " + commentRows.size() + " 則"
                + "｜翻譯引擎：" + currentTranslateEngineName()
                + (hasMore ? "｜可載入更多" : "｜已到最後"));
        translateCommentRows(added);
    }

    private View buildCommentRowView(CommentRow row, int indentDp) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(indentDp), dp(6), dp(2), dp(6));
        TextView tv = new TextView(this);
        tv.setTextSize(14); tv.setTextColor(C_TEXT);
        tv.setLineSpacing(0, 1.3f);
        tv.setTextIsSelectable(true);
        row.view = tv;
        box.addView(tv);
        renderCommentRow(row);
        if (row.c.replyCount > 0 || !row.c.previewReplies.isEmpty()) {
            row.repliesBtn = btn("展開回覆（"
                    + (row.c.replyCountText.isEmpty()
                            ? row.c.previewReplies.size()
                            : row.c.replyCountText) + "）");
            row.repliesBtn.setMinHeight(dp(48));
            row.repliesBtn.setTextSize(12);
            row.repliesBtn.setOnClickListener(v -> toggleCommentReplies(row));
            box.addView(row.repliesBtn);
        }
        row.repliesBox = new LinearLayout(this);
        row.repliesBox.setOrientation(LinearLayout.VERTICAL);
        row.repliesBox.setVisibility(View.GONE);
        box.addView(row.repliesBox);
        return box;
    }

    private void renderCommentRow(CommentRow row) {
        if (row.view == null) return;
        CommentsCore.Comment c = row.c;
        StringBuilder head = new StringBuilder();
        if (c.pinned) head.append("📌置頂 ");
        if (c.creator) head.append("⭐創作者 ");
        head.append(c.author.isEmpty() ? "（匿名）" : c.author);
        String time = c.timeText;
        if (time.isEmpty() && c.ctimeSec > 0) {
            time = new java.text.SimpleDateFormat("yyyy-MM-dd HH:mm",
                    Locale.TAIWAN).format(new java.util.Date(c.ctimeSec * 1000L));
        }
        if (!time.isEmpty()) head.append("・").append(time);
        if (!c.likeText.isEmpty()) head.append("・👍 ").append(c.likeText);
        String body;
        if (commentsDisplayMode == 1 || row.translated == null) {
            body = c.text;
        } else if (commentsDisplayMode == 2) {
            body = row.translated;
        } else {
            body = row.translated + "\n（原文：" + c.text + "）";
        }
        row.view.setText(head + "\n" + body
                + (row.note.isEmpty() ? "" : "\n" + row.note));
    }

    private void toggleCommentReplies(CommentRow row) {
        boolean show = row.repliesBox.getVisibility() != View.VISIBLE;
        row.repliesBox.setVisibility(show ? View.VISIBLE : View.GONE);
        row.repliesBtn.setText(show ? "收合回覆" : "展開回覆（"
                + (row.c.replyCountText.isEmpty()
                        ? row.c.previewReplies.size()
                        : row.c.replyCountText) + "）");
        if (!show || row.repliesLoaded) return;
        row.repliesLoaded = true;
        // Bilibili 預覽回覆先顯示，再載入完整串
        ArrayList<CommentRow> added = new ArrayList<>();
        for (CommentsCore.Comment sub : row.c.previewReplies) {
            CommentRow sr = new CommentRow();
            sr.c = sub;
            row.replyRows.add(sr);
            added.add(sr);
            row.repliesBox.addView(buildCommentRowView(sr, 16));
        }
        translateCommentRows(added);
        loadCommentReplies(row);
    }

    private void loadCommentReplies(CommentRow row) {
        final int gen = commentsGen;
        new Thread(() -> {
            try {
                CommentsCore.Page page;
                if (commentsYtId != null) {
                    if (row.replyNextToken.isEmpty()) return;
                    page = ytCommentsNext(row.replyNextToken);
                    row.replyNextToken = page.nextContinuation;
                } else {
                    LinkedHashMap<String, String> rparams =
                            new LinkedHashMap<>();
                    rparams.put("type", "1");
                    rparams.put("oid", String.valueOf(commentsBiliAid));
                    rparams.put("root", String.valueOf(row.c.rpid));
                    rparams.put("ps", "20");
                    rparams.put("pn", String.valueOf(row.replyPage));
                    JSONObject root;
                    try {
                        root = biliCommentsSignedGet(
                                "https://api.bilibili.com/x/v2/reply/reply",
                                rparams);
                    } catch (Exception e) {
                        int http = e.getMessage() != null
                                && e.getMessage().contains("412") ? 412 : 0;
                        throw new Exception(CommentsCore.bilibiliErrorText(
                                http, 0, e.getMessage()));
                    }
                    page = CommentsCore.parseBilibiliReplies(root);
                    row.replyPage++;
                }
                ui.post(() -> {
                    if (gen != commentsGen) return;
                    java.util.HashSet<String> seen = new java.util.HashSet<>();
                    for (CommentRow r : row.replyRows) seen.add(r.c.id);
                    ArrayList<CommentRow> added = new ArrayList<>();
                    for (CommentsCore.Comment c : page.comments) {
                        if (!seen.add(c.id)) continue;
                        CommentRow sr = new CommentRow();
                        sr.c = c;
                        sr.replyNextToken = c.replyContinuation;
                        row.replyRows.add(sr);
                        added.add(sr);
                        row.repliesBox.addView(buildCommentRowView(sr, 16));
                    }
                    boolean hasMore = commentsYtId != null
                            ? !row.replyNextToken.isEmpty() : !page.isEnd;
                    if (hasMore) {
                        Button more = btn("載入更多回覆");
                        more.setMinHeight(dp(48)); more.setTextSize(12);
                        more.setOnClickListener(v -> {
                            row.repliesBox.removeView(more);
                            loadCommentReplies(row);
                        });
                        row.repliesBox.addView(more);
                    }
                    if (added.isEmpty() && row.replyRows.isEmpty()) {
                        TextView tv = infoText();
                        tv.setText("回覆讀不到（可能已刪除或需登入），"
                                + "可按「在官方開啟」確認。");
                        row.repliesBox.addView(tv);
                    }
                    translateCommentRows(added);
                });
            } catch (Exception e) {
                ui.post(() -> {
                    if (gen != commentsGen) return;
                    TextView tv = infoText();
                    tv.setText("回覆載入失敗：" + e.getMessage());
                    row.repliesBox.addView(tv);
                });
            }
        }, "comment-replies").start();
    }

    /**
     * 留言批次翻譯：去重＋快取；已繁中不重翻、簡體轉繁；雲端/Index
     * 編號批次，失敗退 ML Kit（依備援設定）；無引擎只顯示原文並明示。
     */
    private void translateCommentRows(java.util.List<CommentRow> rows) {
        if (rows == null || rows.isEmpty()) return;
        // 留言規格固定原文＋繁中譯文，不跟隨影片字幕目標語言設定。
        String target = "zh-TW";
        ArrayList<CommentRow> todo = new ArrayList<>();
        for (CommentRow row : rows) {
            String text = row.c.text;
            String detected = LiveChat.detectLang(text);
            if (LiveChat.isSkippable(text)) {
                row.note = "";
                continue;
            }
            if ("zh-CN".equals(detected) && "zh-TW".equals(target)) {
                row.translated = TraditionalChinese.convert(text);
                renderCommentRow(row);
                continue;
            }
            if (LiveChat.isTargetLang(detected, target)
                    || "unknown".equals(detected)) {
                if ("zh-TW".equals(target)
                        && TraditionalChinese.containsSimplifiedOnly(text))
                    row.translated = TraditionalChinese.convert(text);
                renderCommentRow(row);
                continue;
            }
            String cacheKey = detected + "|" + target + "|"
                    + LiveChat.normalizeRepeat(text);
            synchronized (commentsCache) {
                String cached = commentsCache.get(cacheKey);
                if (cached != null) {
                    row.translated = cached;
                    renderCommentRow(row);
                    continue;
                }
            }
            row.note = "翻譯中…";
            renderCommentRow(row);
            todo.add(row);
        }
        if (todo.isEmpty()) return;
        // 去重：同文只翻一次
        LinkedHashMap<String, ArrayList<CommentRow>> byText =
                new LinkedHashMap<>();
        for (CommentRow row : todo) {
            String k = LiveChat.normalizeRepeat(row.c.text);
            byText.computeIfAbsent(k, x -> new ArrayList<>()).add(row);
        }
        ArrayList<CommentRow> unique = new ArrayList<>();
        for (ArrayList<CommentRow> group : byText.values())
            unique.add(group.get(0));
        final int gen = commentsGen;
        if (cloudEnabledFor("video") && fallbackIdx() != 1) {
            net.execute(() -> {
                try {
                    ArrayList<String> lines = new ArrayList<>();
                    for (CommentRow r : unique) lines.add(r.c.text);
                    java.util.List<String> outs;
                    if (indexTemplateEnabled() || translateTemplateEnabled()) {
                        outs = templateBatchTranslate(lines, "chat", "",
                                "zh-TW", "繁體中文");
                        if (outs == null)
                            throw new Exception("範本批次對齊失敗");
                    } else {
                        outs = new ArrayList<>();
                        for (String line : lines)
                            outs.add(cloudTranslateKind(line, target,
                                    "繁體中文", "chat", null));
                    }
                    for (int i = 0; i < unique.size(); i++) {
                        String out = outs.get(i) == null
                                ? "" : outs.get(i).trim();
                        finishCommentTranslation(unique.get(i),
                                byText.get(LiveChat.normalizeRepeat(
                                        unique.get(i).c.text)), out, gen);
                    }
                } catch (Exception e) {
                    if (fallbackIdx() == 2) {
                        for (CommentRow r : unique)
                            failCommentTranslation(r, byText.get(
                                    LiveChat.normalizeRepeat(r.c.text)),
                                    "翻譯失敗，顯示原文（雲端未退回本地）", gen);
                    } else {
                        for (CommentRow r : unique)
                            mlTranslateComment(r, byText.get(
                                    LiveChat.normalizeRepeat(r.c.text)), gen);
                    }
                }
            });
        } else if (prefs.getBoolean("cloudEnabled", false)
                && fallbackIdx() == 2 && !cloudEnabledFor("video")) {
            for (CommentRow r : unique)
                failCommentTranslation(r, byText.get(
                        LiveChat.normalizeRepeat(r.c.text)),
                        "翻譯引擎未設定完成，只顯示原文"
                                + "（到②文字翻譯設定或切換 ML Kit）", gen);
        } else {
            for (CommentRow r : unique)
                mlTranslateComment(r, byText.get(
                        LiveChat.normalizeRepeat(r.c.text)), gen);
        }
    }

    private void finishCommentTranslation(CommentRow row,
            java.util.List<CommentRow> group, String out, int gen) {
        if (out == null || out.isEmpty()) {
            failCommentTranslation(row, group, "翻譯無結果，顯示原文", gen);
            return;
        }
        String normalized = TraditionalChinese.normalize(out, "zh-TW");
        String cacheKey = LiveChat.detectLang(row.c.text) + "|zh-TW|"
                + LiveChat.normalizeRepeat(row.c.text);
        synchronized (commentsCache) {
            commentsCache.put(cacheKey, normalized);
            while (commentsCache.size() > 300) {
                java.util.Iterator<String> it =
                        commentsCache.keySet().iterator();
                it.next(); it.remove();
            }
        }
        ui.post(() -> {
            if (gen != commentsGen) return;
            for (CommentRow r : group) {
                r.translated = normalized;
                r.note = "";
                renderCommentRow(r);
            }
        });
    }

    private void failCommentTranslation(CommentRow row,
            java.util.List<CommentRow> group, String note, int gen) {
        ui.post(() -> {
            if (gen != commentsGen) return;
            for (CommentRow r : group) {
                r.note = note;
                renderCommentRow(r);
            }
        });
    }

    private void mlTranslateComment(CommentRow row,
            java.util.List<CommentRow> group, int gen) {
        String detected = LiveChat.detectLang(row.c.text);
        String srcMl = mlLang(detected), tgtMl = mlLang("zh-TW");
        if (srcMl.equals(tgtMl)) {
            failCommentTranslation(row, group, "", gen);
            return;
        }
        Translator tr;
        String pair = srcMl + "->" + tgtMl;
        synchronized (chatTranslators) {
            tr = chatTranslators.get(pair);
            if (tr == null) {
                tr = Translation.getClient(new TranslatorOptions.Builder()
                        .setSourceLanguage(srcMl).setTargetLanguage(tgtMl)
                        .build());
                chatTranslators.put(pair, tr);
            }
        }
        final Translator ftr = tr;
        Runnable doIt = () -> ftr.translate(row.c.text)
                .addOnSuccessListener(out -> finishCommentTranslation(
                        row, group, out, gen))
                .addOnFailureListener(e -> failCommentTranslation(
                        row, group, "翻譯失敗，顯示原文", gen));
        synchronized (chatModelReady) {
            if (chatModelReady.contains(pair)) { doIt.run(); return; }
        }
        ftr.downloadModelIfNeeded(new DownloadConditions.Builder().build())
                .addOnSuccessListener(v -> {
                    synchronized (chatModelReady) { chatModelReady.add(pair); }
                    doIt.run();
                })
                .addOnFailureListener(e -> failCommentTranslation(
                        row, group, "翻譯語言模型下載失敗，顯示原文", gen));
    }

    // ---------- v1.6.23 Bilibili QR 掃碼登入 ----------
    // passport generate/poll 非官方文件端點（介面明示，可能因 B站
    // 調整失效）。session 以 Keystore AES-GCM 加密存本機（securePut），
    // 不進匯出/log/診斷/回報；只送 bilibili.com 官方網域；登出清除。
    // 用途：官方 CC/AI 字幕軌、留言/彈幕發言（預覽確認）、帳號顯示。
    // 會員/地區/付費只用帳號本身權限，不繞過。
    private volatile int biliQrGen = 0;
    private String biliQrUrl = "";
    private Bitmap biliQrBitmap = null;
    private final ArrayList<long[]> biliCues = new ArrayList<>(); // [fromMs,toMs]
    private final ArrayList<String> biliCueTexts = new ArrayList<>();
    private volatile long biliCueStartAt = 0;
    private volatile long biliCueOffsetMs = 0;
    private volatile boolean biliCuesActive = false;

    private static final class BiliResp {
        int code; String body = "";
        final ArrayList<String> setCookies = new ArrayList<>();
    }

    private Map<String, String> biliSession() {
        String raw = secureGet("bili_session");
        if (raw == null) return null;
        try {
            JSONObject o = new JSONObject(raw);
            LinkedHashMap<String, String> map = new LinkedHashMap<>();
            JSONArray names = o.names();
            if (names != null) {
                for (int i = 0; i < names.length(); i++) {
                    String k = names.optString(i);
                    if (!"uname".equals(k)) map.put(k, o.optString(k, ""));
                }
            }
            return BiliQrCore.hasSession(map) ? map : null;
        } catch (Exception e) {
            return null;
        }
    }

    private String biliUname() {
        String raw = secureGet("bili_session");
        if (raw == null) return "";
        try {
            return new JSONObject(raw).optString("uname", "");
        } catch (Exception e) {
            return "";
        }
    }

    private boolean biliLoggedIn() { return biliSession() != null; }

    private void refreshBiliQrStatus() {
        ui.post(() -> {
            boolean loggedIn = biliLoggedIn();
            boolean expired = !loggedIn
                    && prefs.getBoolean("biliSessionExpired", false);
            String uname = loggedIn ? biliUname()
                    : prefs.getString("biliUnameLast", "");
            if (biliQrStatus != null)
                biliQrStatus.setText(
                        BiliQrCore.statusText(loggedIn, expired, uname));
            if (biliQrBtn != null)
                biliQrBtn.setText(loggedIn
                        ? "B站帳號：" + (uname.isEmpty() ? "已登入" : uname)
                        : expired ? "B站登入已失效，點此重登"
                        : "B站 QR 登入");
        });
    }

    private void logoutBili() {
        prefs.edit().remove("secure_bili_session")
                .remove("biliSessionExpired").remove("biliUnameLast")
                .apply();
        clearBiliCookiesFromWebView();
        toast("Bilibili 已登出，session 與播放器 cookie 已清除");
        refreshBiliQrStatus();
    }

    // v1.6.28：session 套用到播放器 WebView（只限 .bilibili.com），
    // 官方頁/嵌入播放器呈登入狀態，解除未登入 30 秒試看/登入牆。
    // 登入成功、App 啟動、每次載入 B站播放器前呼叫；登出/失效清除。
    private void applyBiliCookiesToWebView() {
        Map<String, String> session = biliSession();
        if (session == null) return;
        ui.post(() -> {
            try {
                CookieManager cm = CookieManager.getInstance();
                cm.setAcceptCookie(true);
                if (web != null)
                    cm.setAcceptThirdPartyCookies(web, true);
                for (String cookie
                        : BiliQrCore.webViewCookieStrings(session)) {
                    cm.setCookie("https://www.bilibili.com", cookie);
                    cm.setCookie("https://player.bilibili.com", cookie);
                }
                cm.flush();
            } catch (Exception ignored) {}
        });
    }

    private void clearBiliCookiesFromWebView() {
        ui.post(() -> {
            try {
                CookieManager cm = CookieManager.getInstance();
                for (String cookie
                        : BiliQrCore.webViewCookieClearStrings()) {
                    cm.setCookie("https://www.bilibili.com", cookie);
                    cm.setCookie("https://player.bilibili.com", cookie);
                }
                cm.flush();
            } catch (Exception ignored) {}
        });
    }

    private volatile long biliVerifyAt = 0;

    /**
     * 帳號驗證（nav）：明確失效才清 session＋標已失效引導重登；
     * 網路/風控未知不誤判。背景執行，5 分鐘內不重複驗。
     * onDone(state) 在背景執行緒回呼（可為 null）。
     */
    private void verifyBiliSession(boolean force,
                                   java.util.function.IntConsumer onDone) {
        if (!biliLoggedIn()) {
            if (onDone != null) onDone.accept(BiliQrCore.NAV_EXPIRED);
            return;
        }
        long now = System.currentTimeMillis();
        if (!force && now - biliVerifyAt < 300000) {
            if (onDone != null) onDone.accept(BiliQrCore.NAV_UNKNOWN);
            return;
        }
        biliVerifyAt = now;
        new Thread(() -> {
            int state = BiliQrCore.NAV_UNKNOWN;
            try {
                BiliResp r = biliSessionRequest("GET",
                        "https://api.bilibili.com/x/web-interface/nav",
                        null);
                JSONObject root = new JSONObject(r.body);
                state = BiliQrCore.navState(root);
                if (state == BiliQrCore.NAV_LOGGED_IN) {
                    String uname = BiliQrCore.parseNavUname(root);
                    if (uname != null && !uname.isEmpty()
                            && !uname.equals(biliUname())) {
                        String raw = secureGet("bili_session");
                        if (raw != null) {
                            JSONObject store = new JSONObject(raw);
                            store.put("uname", uname);
                            securePut("bili_session", store.toString());
                        }
                    }
                    prefs.edit().remove("biliSessionExpired").apply();
                    applyBiliCookiesToWebView();
                } else if (state == BiliQrCore.NAV_EXPIRED) {
                    markBiliSessionExpired();
                }
            } catch (Exception ignored) {
                state = BiliQrCore.NAV_UNKNOWN;
            }
            refreshBiliQrStatus();
            if (onDone != null) onDone.accept(state);
        }, "bili-verify").start();
    }

    private void markBiliSessionExpired() {
        String uname = biliUname();
        prefs.edit().remove("secure_bili_session")
                .putBoolean("biliSessionExpired", true)
                .putString("biliUnameLast", uname).apply();
        clearBiliCookiesFromWebView();
        ui.post(() -> toast("Bilibili 登入已失效，請重新登入"
                + "（未登入播 B站影片可能只試看 30 秒）"));
        refreshBiliQrStatus();
    }

    /** 帶 session 的 Bilibili 請求（只准 bilibili.com 網域）。 */
    private BiliResp biliSessionRequest(String method, String url,
                                        String formBody) throws Exception {
        if (!BiliQrCore.sessionAllowedHost(url))
            throw new Exception("拒絕送 session 到非 bilibili.com 網域");
        HttpURLConnection c = open(url, method, 20000);
        c.setInstanceFollowRedirects(false);
        c.setRequestProperty("User-Agent",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        + "(KHTML, like Gecko) Chrome/131.0 Safari/537.36");
        c.setRequestProperty("Referer", "https://www.bilibili.com/");
        Map<String, String> session = biliSession();
        if (session != null)
            c.setRequestProperty("Cookie", BiliQrCore.cookieHeader(session));
        if (formBody != null) {
            c.setRequestProperty("Content-Type",
                    "application/x-www-form-urlencoded");
            try (OutputStream os = c.getOutputStream()) {
                os.write(formBody.getBytes(StandardCharsets.UTF_8));
            }
        }
        BiliResp resp = new BiliResp();
        resp.code = c.getResponseCode();
        for (Map.Entry<String, java.util.List<String>> e
                : c.getHeaderFields().entrySet()) {
            if (e.getKey() != null
                    && "Set-Cookie".equalsIgnoreCase(e.getKey()))
                resp.setCookies.addAll(e.getValue());
        }
        InputStream in = resp.code >= 200 && resp.code < 300
                ? c.getInputStream() : c.getErrorStream();
        if (in != null) {
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] b = new byte[16384]; int n;
            while ((n = in.read(b)) > 0 && o.size() < 2000000)
                o.write(b, 0, n);
            resp.body = new String(o.toByteArray(), StandardCharsets.UTF_8);
        }
        return resp;
    }

    private void startBiliQrLogin() {
        toast("產生 Bilibili 登入 QR Code 中…");
        final int gen = ++biliQrGen;
        new Thread(() -> {
            try {
                BiliResp r = biliSessionRequest("GET",
                        BiliQrCore.GENERATE_URL, null);
                if (r.code == 412)
                    throw new Exception("Bilibili 暫時限制查詢（412 風控），"
                            + "稍後再試；播放與字幕不受影響。");
                String[] parsed = BiliQrCore.parseGenerate(
                        new JSONObject(r.body));
                if (parsed == null)
                    throw new Exception("QR 產生失敗（HTTP " + r.code
                            + "）：passport 為非官方文件端點，"
                            + "可能因 B站調整失效。下一步：稍後重試，"
                            + "或按「在 Bilibili 開啟」用官方 App。");
                biliQrUrl = parsed[0];
                biliQrBitmap = makeQrBitmap(parsed[0], 720);
                ui.post(() -> {
                    if (gen == biliQrGen) showBiliQrDialog(gen, parsed[1]);
                });
            } catch (Exception e) {
                ui.post(() -> new AlertDialog.Builder(this)
                        .setTitle("Bilibili QR 登入未完成")
                        .setMessage(e.getMessage())
                        .setPositiveButton("重新產生",
                                (d, w) -> startBiliQrLogin())
                        .setNegativeButton("取消", null)
                        .show());
            }
        }, "bili-qr-gen").start();
    }

    private Bitmap makeQrBitmap(String text, int size) throws Exception {
        com.google.zxing.common.BitMatrix matrix =
                new com.google.zxing.MultiFormatWriter().encode(text,
                        com.google.zxing.BarcodeFormat.QR_CODE, size, size);
        Bitmap bmp = Bitmap.createBitmap(size, size,
                Bitmap.Config.ARGB_8888);
        for (int y = 0; y < size; y++)
            for (int x = 0; x < size; x++)
                bmp.setPixel(x, y, matrix.get(x, y)
                        ? Color.BLACK : Color.WHITE);
        return bmp;
    }

    private void showBiliQrDialog(int gen, String qrcodeKey) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setBackgroundColor(C_BG);
        box.setPadding(dp(18), dp(14), dp(18), dp(14));
        TextView title = new TextView(this);
        title.setText("Bilibili QR 掃碼登入");
        title.setTextSize(18); title.setTextColor(C_TEXT);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        box.addView(title);
        TextView guide = infoText(); guide.setTextColor(C_TEXT);
        guide.setText("同支手機不用掃自己螢幕：①按下方「用 B站 App 確認登入」"
                + " ②在 B站 App 按確認 ③回本 App 自動完成。QR 有效 180 秒。");
        box.addView(guide);
        Button sameDeviceBtn = btn("用 B站 App 確認登入");
        stylePrimary(sameDeviceBtn);
        sameDeviceBtn.setMinHeight(dp(56));
        sameDeviceBtn.setOnClickListener(v -> openBiliAppForQr());
        LinearLayout.LayoutParams sdLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        sdLp.topMargin = dp(10); sdLp.bottomMargin = dp(10);
        sameDeviceBtn.setLayoutParams(sdLp);
        box.addView(sameDeviceBtn);
        android.widget.ImageView qrView = new android.widget.ImageView(this);
        qrView.setImageBitmap(biliQrBitmap);
        qrView.setBackgroundColor(Color.WHITE);
        qrView.setPadding(dp(12), dp(12), dp(12), dp(12));
        qrView.setContentDescription("Bilibili 登入 QR Code，點按嘗試跳 B站 App");
        int qrSize = Math.min(dp(300),
                getResources().getDisplayMetrics().widthPixels - dp(72));
        qrView.setLayoutParams(new LinearLayout.LayoutParams(qrSize, qrSize));
        qrView.setOnClickListener(v -> openBiliAppForQr());
        box.addView(qrView);
        TextView status = infoText(); status.setTextColor(C_TEXT);
        status.setText(BiliQrCore.stateText(BiliQrCore.STATE_WAIT_SCAN));
        box.addView(status);
        TextView countdown = infoText(); countdown.setTextColor(C_ACCENT);
        box.addView(countdown);
        TextView backupGuide = infoText();
        backupGuide.setText("備援一：存 QR 到相簿→開 B站 App「掃一掃」→相簿選這張圖。"
                + "備援二：另一台裝置開 B站 App 掃上方 QR。");
        box.addView(backupGuide);
        LinearLayout backupRow = new LinearLayout(this);
        Button saveBtn = btn("存 QR 到相簿掃描");
        saveBtn.setOnClickListener(v -> saveQrToGallery());
        Button officialBtn = btn("改用 B站官方登入頁");
        officialBtn.setOnClickListener(v -> openBiliOfficialLogin());
        for (Button b : new Button[]{saveBtn, officialBtn}) {
            b.setMinWidth(0); b.setMinHeight(dp(52)); b.setTextSize(13);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMarginEnd(dp(8)); lp.topMargin = dp(8);
            b.setLayoutParams(lp);
            backupRow.addView(b);
        }
        box.addView(backupRow);
        ScrollView qrScroll = new ScrollView(this);
        qrScroll.addView(box);
        AlertDialog dialog = new AlertDialog.Builder(this)
                .setView(qrScroll)
                .setNegativeButton("取消", (d, w) -> biliQrGen++)
                .create();
        dialog.setCanceledOnTouchOutside(false);
        dialog.show();
        final long generatedAt = System.currentTimeMillis();
        // 倒數
        Runnable tick = new Runnable() {
            @Override public void run() {
                if (gen != biliQrGen || !dialog.isShowing()) return;
                int left = BiliQrCore.remainingSec(generatedAt,
                        System.currentTimeMillis());
                countdown.setText(left > 0
                        ? "QR 剩餘 " + left + " 秒"
                        : "QR 已過期，按下方重新產生");
                if (left > 0) ui.postDelayed(this, 1000);
            }
        };
        ui.post(tick);
        // 輪詢
        new Thread(() -> {
            while (gen == biliQrGen) {
                try {
                    Thread.sleep(BiliQrCore.POLL_INTERVAL_MS);
                    if (gen != biliQrGen) return;
                    if (BiliQrCore.remainingSec(generatedAt,
                            System.currentTimeMillis()) == 0) {
                        ui.post(() -> {
                            status.setText(BiliQrCore.stateText(
                                    BiliQrCore.STATE_EXPIRED));
                            countdown.setText("QR 已過期");
                            new AlertDialog.Builder(this)
                                    .setTitle("QR Code 已過期")
                                    .setMessage("180 秒內未完成掃碼。"
                                            + "重新產生一張再掃。")
                                    .setPositiveButton("重新產生", (d, w) -> {
                                        dialog.dismiss();
                                        startBiliQrLogin();
                                    })
                                    .setNegativeButton("取消", (d, w) -> {
                                        biliQrGen++;
                                        dialog.dismiss();
                                    })
                                    .show();
                        });
                        return;
                    }
                    BiliResp r = biliSessionRequest("GET",
                            BiliQrCore.POLL_URL + "?qrcode_key="
                                    + URLEncoder.encode(qrcodeKey, "UTF-8"),
                            null);
                    int code = BiliQrCore.parsePollCode(
                            new JSONObject(r.body));
                    if (code == BiliQrCore.STATE_SUCCESS) {
                        Map<String, String> cookies =
                                BiliQrCore.parseSessionCookies(r.setCookies);
                        if (!BiliQrCore.hasSession(cookies)) {
                            ui.post(() -> status.setText(
                                    "掃碼成功但未取得 session（介面可能已調整）。"
                                            + "下一步：重新產生再掃，"
                                            + "或用官方 App 觀看。"));
                            return;
                        }
                        JSONObject store = new JSONObject();
                        for (Map.Entry<String, String> e
                                : cookies.entrySet())
                            store.put(e.getKey(), e.getValue());
                        securePut("bili_session", store.toString());
                        // v1.6.28 防假成功：先以 nav 驗證帳號，
                        // 明確失效不宣稱成功；網路未知保留憑證並明示。
                        String uname = "";
                        int navState = BiliQrCore.NAV_UNKNOWN;
                        try {
                            BiliResp nav = biliSessionRequest("GET",
                                    "https://api.bilibili.com"
                                            + "/x/web-interface/nav", null);
                            JSONObject navRoot = new JSONObject(nav.body);
                            navState = BiliQrCore.navState(navRoot);
                            String u = BiliQrCore.parseNavUname(navRoot);
                            if (u != null) uname = u;
                        } catch (Exception ignored) {}
                        if (navState == BiliQrCore.NAV_EXPIRED) {
                            prefs.edit().remove("secure_bili_session")
                                    .apply();
                            ui.post(() -> status.setText(
                                    "掃碼完成但帳號驗證未通過（登入未生效）。"
                                            + "下一步：重新產生 QR 再確認，"
                                            + "或改用 B站官方登入頁。"));
                            return;
                        }
                        if (!uname.isEmpty()) {
                            store.put("uname", uname);
                            securePut("bili_session", store.toString());
                        }
                        prefs.edit().remove("biliSessionExpired")
                                .remove("biliUnameLast").apply();
                        biliVerifyAt = System.currentTimeMillis();
                        applyBiliCookiesToWebView();
                        final String fUname = uname;
                        final boolean verified =
                                navState == BiliQrCore.NAV_LOGGED_IN;
                        biliQrGen++;
                        ui.post(() -> {
                            dialog.dismiss();
                            toast(verified
                                    ? "Bilibili 登入成功"
                                            + (fUname.isEmpty() ? ""
                                                    : "（帳號 " + fUname + "）")
                                    : "已取得 Bilibili 登入憑證，帳號驗證"
                                            + "暫未完成（網路），稍後自動再驗");
                            refreshBiliQrStatus();
                            setStatus("Bilibili 已登入"
                                    + (fUname.isEmpty() ? ""
                                            : "（帳號 " + fUname + "）")
                                    + "：播放器已套用登入狀態，"
                                    + "可用官方字幕軌、留言/彈幕發言"
                                    + "（預覽確認才送）。");
                        });
                        return;
                    }
                    ui.post(() -> status.setText(
                            BiliQrCore.stateText(code)));
                    if (code == BiliQrCore.STATE_EXPIRED) return;
                } catch (InterruptedException e) {
                    return;
                } catch (Exception e) {
                    ui.post(() -> status.setText(
                            "輪詢失敗（網路或風控），重試中…"
                                    + "播放與字幕不受影響。"));
                }
            }
        }, "bili-qr-poll").start();
    }

    private void openBiliAppForQr() {
        if (!BiliQrCore.isPassportQrUrl(biliQrUrl)) {
            toast("QR 連結異常，請重新產生；或改存相簿掃描");
            return;
        }
        // 主路徑：指定 B站 App 接 passport 連結確認（同機免掃碼）
        try {
            Intent intent = new Intent(Intent.ACTION_VIEW,
                    Uri.parse(biliQrUrl));
            intent.setPackage("tv.danmaku.bili");
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(intent);
            toast("在 B站 App 按確認登入後，回本 App 自動完成");
            return;
        } catch (Exception ignored) {}
        // 備援：不指定套件，讓系統選能開此連結的 App
        try {
            Intent intent = new Intent(Intent.ACTION_VIEW,
                    Uri.parse(biliQrUrl));
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(intent);
            toast("請選 Bilibili App 開啟並確認登入，再回本 App");
        } catch (Exception e) {
            toast("跳 B站 App 失敗（未安裝或不支援此連結）："
                    + "請改「存 QR 到相簿掃描」，或用另一台裝置掃碼，"
                    + "或改用 B站官方登入頁");
        }
    }

    /**
     * 官方登入頁備援（v1.6.28）：帳號密碼/簡訊只輸入 B站官方頁，
     * 本 App 不讀取不保存密碼；登入後 cookie 由 CookieManager
     * 取回、加密存本機並套用到播放器，登出清除。B站可能對
     * WebView 登入加驗證/風控，失敗請改 QR 同機確認。
     */
    private void openBiliOfficialLogin() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setBackgroundColor(C_BG);
        box.setPadding(dp(14), dp(12), dp(14), dp(12));
        TextView guide = infoText(); guide.setTextColor(C_TEXT);
        guide.setText("在 B站官方頁登入（密碼只進 B站，本 App 不讀取不保存）；"
                + "登入完成自動套用到播放器。");
        box.addView(guide);
        WebView loginWeb = new WebView(this);
        WebSettings lws = loginWeb.getSettings();
        lws.setJavaScriptEnabled(true);
        lws.setDomStorageEnabled(true);
        lws.setUserAgentString(MOBILE_UA);
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance()
                .setAcceptThirdPartyCookies(loginWeb, true);
        int h = (int) (getResources().getDisplayMetrics().heightPixels
                * 0.62);
        loginWeb.setLayoutParams(new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, h));
        box.addView(loginWeb);
        final boolean[] completing = {false};
        AlertDialog dialog = new AlertDialog.Builder(this)
                .setView(box)
                .setPositiveButton("登入完成，檢查狀態", null)
                .setNegativeButton("取消", null)
                .create();
        Runnable checkLogin = () -> {
            if (completing[0]) return;
            String header = CookieManager.getInstance()
                    .getCookie("https://www.bilibili.com");
            Map<String, String> cookies =
                    BiliQrCore.parseCookieHeader(header);
            if (!BiliQrCore.hasSession(cookies)) return;
            completing[0] = true;
            new Thread(() -> {
                try {
                    JSONObject store = new JSONObject();
                    for (Map.Entry<String, String> e : cookies.entrySet())
                        store.put(e.getKey(), e.getValue());
                    securePut("bili_session", store.toString());
                    BiliResp nav = biliSessionRequest("GET",
                            "https://api.bilibili.com/x/web-interface/nav",
                            null);
                    JSONObject navRoot = new JSONObject(nav.body);
                    int state = BiliQrCore.navState(navRoot);
                    if (state == BiliQrCore.NAV_EXPIRED) {
                        prefs.edit().remove("secure_bili_session").apply();
                        completing[0] = false;
                        ui.post(() -> toast("官方頁登入未生效，"
                                + "請完成驗證後再按「登入完成，檢查狀態」，"
                                + "或改 QR 同機確認"));
                        return;
                    }
                    String uname = BiliQrCore.parseNavUname(navRoot);
                    if (uname != null && !uname.isEmpty()) {
                        store.put("uname", uname);
                        securePut("bili_session", store.toString());
                    }
                    prefs.edit().remove("biliSessionExpired")
                            .remove("biliUnameLast").apply();
                    biliVerifyAt = System.currentTimeMillis();
                    biliQrGen++;
                    applyBiliCookiesToWebView();
                    ui.post(() -> {
                        dialog.dismiss();
                        toast("Bilibili 登入成功"
                                + (uname == null || uname.isEmpty() ? ""
                                        : "（帳號 " + uname + "）"));
                        refreshBiliQrStatus();
                    });
                } catch (Exception e) {
                    completing[0] = false;
                    ui.post(() -> toast("登入狀態檢查失敗（網路），"
                            + "稍後按「登入完成，檢查狀態」重試"));
                }
            }, "bili-official-login").start();
        };
        loginWeb.setWebViewClient(new WebViewClient() {
            @Override public void onPageFinished(WebView view, String url) {
                super.onPageFinished(view, url);
                if (url != null && BilibiliCore.allowedHost(url)
                        && !url.contains("passport.bilibili.com"))
                    checkLogin.run();
            }
        });
        dialog.setOnShowListener(d -> dialog
                .getButton(AlertDialog.BUTTON_POSITIVE)
                .setOnClickListener(v -> {
                    String header = CookieManager.getInstance()
                            .getCookie("https://www.bilibili.com");
                    if (!BiliQrCore.hasSession(
                            BiliQrCore.parseCookieHeader(header))) {
                        toast("尚未偵測到登入：請先在上方官方頁完成登入");
                        return;
                    }
                    checkLogin.run();
                }));
        dialog.setOnDismissListener(d -> loginWeb.destroy());
        dialog.show();
        loginWeb.loadUrl("https://passport.bilibili.com/login");
    }

    private void saveQrToGallery() {
        if (biliQrBitmap == null) { toast("QR 尚未產生"); return; }
        new Thread(() -> {
            try {
                String name = "ailivetranslate-bili-qr-"
                        + System.currentTimeMillis() + ".png";
                ContentValues values = new ContentValues();
                values.put(MediaStore.Images.Media.DISPLAY_NAME, name);
                values.put(MediaStore.Images.Media.MIME_TYPE, "image/png");
                if (Build.VERSION.SDK_INT >= 29)
                    values.put(MediaStore.Images.Media.RELATIVE_PATH,
                            "Pictures/AITranslator");
                Uri uri = getContentResolver().insert(
                        MediaStore.Images.Media.EXTERNAL_CONTENT_URI, values);
                if (uri == null) throw new Exception("相簿寫入失敗");
                try (OutputStream os = getContentResolver()
                        .openOutputStream(uri)) {
                    biliQrBitmap.compress(Bitmap.CompressFormat.PNG, 100, os);
                }
                ui.post(() -> toast("QR 已存到相簿：開 Bilibili App "
                        + "掃一掃→相簿，選這張圖確認登入"
                        + "（180 秒內完成，過期重新產生）"));
            } catch (Exception e) {
                ui.post(() -> toast("存相簿失敗：" + e.getMessage()
                        + "。請改用另一台裝置掃碼，或跳 B站 App 確認"));
            }
        }, "bili-qr-save").start();
    }

    /** nav 查帳號名稱；明確失效標已失效引導重登（v1.6.28）。 */
    private String fetchBiliUname() {
        try {
            BiliResp r = biliSessionRequest("GET",
                    "https://api.bilibili.com/x/web-interface/nav", null);
            JSONObject root = new JSONObject(r.body);
            if (BiliQrCore.navState(root) == BiliQrCore.NAV_EXPIRED
                    && biliLoggedIn())
                markBiliSessionExpired();
            String uname = BiliQrCore.parseNavUname(root);
            return uname == null ? "" : uname;
        } catch (Exception e) {
            return "";
        }
    }

    // ---------- 官方字幕軌（登入後取得） ----------
    private void showBiliSubtitleTracks() {
        if (biliRef == null || biliRef.isLive()) {
            toast("先播放 Bilibili 影片再取官方字幕軌");
            return;
        }
        toast(biliLoggedIn() ? "查詢官方字幕軌中（已登入）…"
                : "查詢官方字幕軌中（未登入多半需登入才提供）…");
        final BilibiliCore.Ref ref = biliRef;
        net.execute(() -> {
            try {
                String aid = ref.aid, cid = ref.cid;
                if (aid.isEmpty() || cid.isEmpty())
                    throw new Exception("影片資訊尚未載入完成，稍等再試");
                BiliResp r = biliSessionRequest("GET",
                        "https://api.bilibili.com/x/player/v2?aid=" + aid
                                + "&cid=" + cid + "&subtitle=1", null);
                JSONObject root = new JSONObject(r.body);
                JSONObject data = root.optJSONObject("data");
                JSONObject subtitle = data == null ? null
                        : data.optJSONObject("subtitle");
                JSONArray tracks = subtitle == null ? null
                        : subtitle.optJSONArray("subtitles");
                boolean needLogin = data != null
                        && data.optBoolean("need_login_subtitle", false);
                ui.post(() -> {
                    if (tracks == null || tracks.length() == 0) {
                        new AlertDialog.Builder(this)
                                .setTitle("官方字幕軌")
                                .setMessage(needLogin && !biliLoggedIn()
                                        ? "官方字幕需 B站 QR 登入；不登入可用辨識字幕。"
                                        : "無公開官方字幕軌，可用辨識字幕。")
                                .setPositiveButton(biliLoggedIn()
                                                ? "知道了" : "B站 QR 登入",
                                        (d, w) -> {
                                            if (!biliLoggedIn())
                                                startBiliQrLogin();
                                        })
                                .setNegativeButton("取消", null)
                                .show();
                        return;
                    }
                    String[] labels = new String[tracks.length()];
                    for (int i = 0; i < tracks.length(); i++) {
                        JSONObject t = tracks.optJSONObject(i);
                        labels[i] = (t == null ? "字幕軌 " + (i + 1)
                                : t.optString("lan_doc",
                                        t.optString("lan", "字幕軌")))
                                + (t != null && t.optInt("ai_type", 0) > 0
                                        ? "（AI 字幕）" : "（CC）");
                    }
                    new AlertDialog.Builder(this)
                            .setTitle("選擇官方字幕軌")
                            .setItems(labels, (d, which) -> {
                                JSONObject t = tracks.optJSONObject(which);
                                String url = t == null ? ""
                                        : t.optString("subtitle_url", "");
                                if (url.startsWith("//")) url = "https:" + url;
                                loadBiliCues(url, labels[which]);
                            })
                            .setNegativeButton("取消", null)
                            .show();
                });
            } catch (Exception e) {
                ui.post(() -> toast("官方字幕軌查詢失敗：" + e.getMessage()
                        + "（辨識字幕不受影響）"));
            }
        });
    }

    private void loadBiliCues(String url, String label) {
        if (url.isEmpty()) { toast("字幕軌網址為空"); return; }
        toast("載入官方字幕「" + label + "」中…");
        net.execute(() -> {
            try {
                // v1.6.28：字幕檔在 hdslb CDN，舊版被網域檢查擋下。
                // 放行 hdslb/bilibili 官方網域；session 只送
                // bilibili.com，不送 hdslb。
                BiliResp r;
                if (BilibiliCore.allowedHost(url)) {
                    r = biliSessionRequest("GET", url, null);
                } else if (BilibiliCore.subtitleFileAllowedHost(url)) {
                    HttpURLConnection c = open(url, "GET", 20000);
                    c.setRequestProperty("User-Agent",
                            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                    + "AppleWebKit/537.36 (KHTML, like Gecko) "
                                    + "Chrome/131.0 Safari/537.36");
                    c.setRequestProperty("Referer",
                            "https://www.bilibili.com/");
                    r = new BiliResp();
                    r.code = c.getResponseCode();
                    InputStream in = r.code >= 200 && r.code < 300
                            ? c.getInputStream() : c.getErrorStream();
                    if (in != null) {
                        ByteArrayOutputStream o = new ByteArrayOutputStream();
                        byte[] b = new byte[16384]; int n;
                        while ((n = in.read(b)) > 0 && o.size() < 4000000)
                            o.write(b, 0, n);
                        r.body = new String(o.toByteArray(),
                                StandardCharsets.UTF_8);
                    }
                    if (r.code < 200 || r.code >= 300)
                        throw new Exception("字幕檔下載失敗（HTTP "
                                + r.code + "）");
                } else {
                    throw new Exception("字幕檔網址不在官方網域，已拒絕");
                }
                JSONObject root = new JSONObject(r.body);
                JSONArray body = root.optJSONArray("body");
                if (body == null || body.length() == 0)
                    throw new Exception("字幕內容為空");
                synchronized (biliCues) {
                    biliCues.clear();
                    biliCueTexts.clear();
                    for (int i = 0; i < body.length(); i++) {
                        JSONObject cue = body.optJSONObject(i);
                        if (cue == null) continue;
                        long from = (long) (cue.optDouble("from", 0) * 1000);
                        long to = (long) (cue.optDouble("to", 0) * 1000);
                        String content = cue.optString("content", "");
                        if (content.isEmpty()) continue;
                        biliCues.add(new long[]{from, to});
                        biliCueTexts.add(content);
                    }
                }
                biliCueStartAt = System.currentTimeMillis();
                biliCueOffsetMs = 0;
                biliCuesActive = true;
                ui.post(() -> {
                    toast("官方字幕已載入（" + biliCueTexts.size()
                            + " 句）：以現在為影片 0 秒估算同步，"
                            + "請把影片回到開頭播放；偏差可用字幕軌"
                            + "按鈕長按調整（±5 秒）");
                    biliCueTick();
                });
            } catch (Exception e) {
                ui.post(() -> toast("官方字幕載入失敗：" + e.getMessage()
                        + "（辨識字幕不受影響）"));
            }
        });
    }

    private void biliCueTick() {
        if (!biliCuesActive) return;
        long pos = System.currentTimeMillis() - biliCueStartAt
                + biliCueOffsetMs;
        String text = "";
        synchronized (biliCues) {
            for (int i = 0; i < biliCues.size(); i++) {
                if (pos >= biliCues.get(i)[0] && pos <= biliCues.get(i)[1]) {
                    text = biliCueTexts.get(i);
                    break;
                }
            }
        }
        if (subtitle != null && subtitleVisible && !text.isEmpty())
            subtitle.setText(text);
        ui.postDelayed(this::biliCueTick, 500);
    }

    private void stopBiliCues() {
        biliCuesActive = false;
        synchronized (biliCues) {
            biliCues.clear();
            biliCueTexts.clear();
        }
    }

    // ---------- 留言/彈幕發言（預覽確認才送） ----------
    private void biliCommentPreview() {
        String text = commentsInput == null ? ""
                : commentsInput.getText().toString().trim();
        if (commentsBiliRef == null || commentsBiliRef.isLive()) {
            toast("留言發送只支援 Bilibili 影片（先貼 B站影片連結）");
            return;
        }
        if (text.isEmpty()) { toast("先輸入留言內容"); return; }
        if (!biliLoggedIn()) {
            new AlertDialog.Builder(this)
                    .setTitle("需要 Bilibili 登入")
                    .setMessage("送留言需要你的 Bilibili 帳號。"
                            + "QR 掃碼登入後可預覽確認送出；"
                            + "不想登入可複製到官方 App 貼上。")
                    .setPositiveButton("QR 掃碼登入",
                            (d, w) -> startBiliQrLogin())
                    .setNeutralButton("複製留言", (d, w) -> {
                        copyToClipboard("留言", text);
                        toast("已複製，到 Bilibili 官方 App 貼上送出");
                    })
                    .setNegativeButton("取消", null)
                    .show();
            return;
        }
        new AlertDialog.Builder(this)
                .setTitle("留言預覽（確認才送出）")
                .setMessage("帳號：" + biliUname() + "\n留言：" + text
                        + "\n\n按送出才會真的送到 Bilibili，不自動送。")
                .setPositiveButton("送出留言", (d, w) -> sendBiliComment(text))
                .setNegativeButton("取消", null)
                .show();
    }

    private void sendBiliComment(String text) {
        net.execute(() -> {
            try {
                if (commentsBiliAid == 0) fetchBilibiliComments(true);
                Map<String, String> session = biliSession();
                if (session == null) throw new Exception("登入已過期");
                String form = "oid=" + commentsBiliAid + "&type=1"
                        + "&message=" + URLEncoder.encode(text, "UTF-8")
                        + "&plat=1&csrf=" + URLEncoder.encode(
                                session.getOrDefault("bili_jct", ""), "UTF-8");
                BiliResp r = biliSessionRequest("POST",
                        "https://api.bilibili.com/x/v2/reply/add", form);
                JSONObject root = new JSONObject(r.body);
                int code = root.optInt("code", -1);
                ui.post(() -> {
                    if (code == 0) {
                        toast("留言已送出");
                        if (commentsInput != null) commentsInput.setText("");
                        loadComments(true);
                    } else {
                        toast("留言送出失敗（code " + code + "："
                                + root.optString("message", "")
                                + "）。下一步：確認登入未過期、"
                                + "留言未含敏感詞，或到官方 App 送出");
                    }
                });
            } catch (Exception e) {
                ui.post(() -> toast("留言送出失敗：" + e.getMessage()
                        + "。下一步：重新 QR 登入或到官方 App 送出"));
            }
        });
    }

    private void sendBiliDanmaku(String text) {
        if (biliRef == null || !biliRef.isLive()) {
            toast("彈幕發送只支援 Bilibili 直播");
            return;
        }
        final String roomId = biliRef.roomId;
        net.execute(() -> {
            try {
                Map<String, String> session = biliSession();
                if (session == null) throw new Exception("登入已過期");
                String csrf = session.getOrDefault("bili_jct", "");
                String form = "bubble=0&msg="
                        + URLEncoder.encode(text, "UTF-8")
                        + "&color=16777215&mode=1&fontsize=25&rnd="
                        + (System.currentTimeMillis() / 1000)
                        + "&roomid=" + roomId
                        + "&csrf=" + URLEncoder.encode(csrf, "UTF-8")
                        + "&csrf_token=" + URLEncoder.encode(csrf, "UTF-8");
                BiliResp r = biliSessionRequest("POST",
                        "https://api.live.bilibili.com/msg/send", form);
                JSONObject root = new JSONObject(r.body);
                int code = root.optInt("code", -1);
                ui.post(() -> toast(code == 0 ? "彈幕已送出"
                        : "彈幕送出失敗（code " + code + "："
                                + root.optString("message", "")
                                + "）。下一步：確認登入/粉絲牌/禁言狀態，"
                                + "或複製到官方 App 送出"));
            } catch (Exception e) {
                ui.post(() -> toast("彈幕送出失敗：" + e.getMessage()));
            }
        });
    }

    @Override protected void onDestroy() {
        chatGen++;
        java.net.Socket cs = chatSocket;
        if (cs != null) { try { cs.close(); } catch (Exception ignored) {} }
        for (Translator t : chatTranslators.values()) { try { t.close(); } catch (Exception ignored) {} }
        if (internalActive) stopInternal();
        recording = false;
        internalActive = false;
        deviceActive = false;
        streamActive = false;
        streamGeneration++;
        destroyRecognizer();
        convStop = true;
        if (convRecognizer != null) { try { convRecognizer.release(); } catch (Throwable ignored) {} }
        for (Translator t : convTranslators.values()) { try { t.close(); } catch (Exception ignored) {} }
        if (convTts != null) { try { convTts.stop(); convTts.shutdown(); } catch (Exception ignored) {} }
        if (translator != null) { try { translator.close(); } catch (Exception ignored) {} }
        if (web != null) web.destroy();
        super.onDestroy();
    }
}
