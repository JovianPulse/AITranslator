# 愛翻譯（AI 翻譯）AITranslator

即時翻譯直播影片並生成指定語言字幕（預設繁體中文）的跨平台專案。
貼上直播連結或搜尋直播，播放同時辨識語音、翻譯、字幕疊加顯示。

## 四版規劃

| 版本 | 目錄 | 狀態 |
|---|---|---|
| Android App | `apps/android/` | v1.6.2：內部音訊擷取＋裝置辨識（CPU 主線：Whisper tiny-q5_1 固定預設・SenseVoice・Moonshine Base JA・Streaming Zipformer 八語；GPU 實驗：Whisper Vulkan）＋ML Kit 翻譯 |
| Windows 本地版 | `apps/windows/` | 待上傳：yt-dlp 抓串流＋STT/翻譯供應商 |
| 瀏覽器插件 | `apps/extension/` | 待上傳：頁面字幕/captureStream 切塊送後端 |
| Muse 空間版 | `apps/space/` | 待上傳：規格與匯出（沙盒無法擷取嵌入播放器音訊） |
| 共用規格 | `shared/` | 待上傳：診斷欄位、字幕格式、簡繁對照 |

各版共用規格、原生實作；版本以 tag 前綴區分（如 `android-v1.5.9`）。

## Android 建置

需求：JDK 17、Android SDK 34、NDK、CMake 3.22.1。

whisper.cpp 原始碼預期位於 `apps/android/app/src/main/cpp/whisper.cpp`
（v1.7.5），建置前取得：

```bash
git clone --depth 1 --branch v1.7.5 https://github.com/ggml-org/whisper.cpp \
  apps/android/app/src/main/cpp/whisper.cpp
cd apps/android && ./gradlew assembleRelease
```

## Android 辨識引擎（v1.6.2 分類）

內部音訊模式可在設定切換辨識引擎，預設不變。v1.6.2 起引擎依
CPU 主線／GPU 實驗分類，Whisper 固定 tiny-q5_1，移除 tiny/base/small
模型選項與下載/刪除 UI（舊設定遷移回 tiny，已下載 base/small 檔一次性
清理）。ONNX 模型不進 APK/repo，由 App 內逐檔下載（釘 Hugging Face
revision，逐檔驗 exact bytes＋SHA-256，可刪除、斷點續下已完整檔案）。

### CPU 引擎（主線）

- **Whisper（預設）**：whisper.cpp tiny-q5_1 固定（約 31MB），首次使用
  App 內自動下載，多語言自動偵測。
- **SenseVoice**：SenseVoiceSmall int8（共約 228.4MiB），僅中/英/
  日/韓/粵來源，可自動偵測。模型 SenseVoiceSmall by FunASR/FunAudioLLM，
  依 FunASR Model Open Source License Agreement 使用。
- **Moonshine Base JA**：Moonshine Base 日文 quantized 版
  （encoder＋merged decoder＋tokens，共約 134.8MiB），僅日文來源；
  來源選自動時假設日文，選其他語言會拒絕啟動。Moonshine 非英文模型為
  Moonshine Community License（非商業授權，不是 MIT），LICENSE 隨模型
  一併下載保存。Powered by Moonshine AI。
- **Streaming Zipformer 八語**：PengChengStarling 八語串流模型
  （encoder/joiner int8＋decoder＋tokens，共約 323.2MiB，Apache-2.0），
  支援阿/英/印尼/日/俄/泰/越/中，須明確選來源語言、不自動切換。
  真串流：100ms 幀餵入、partial 即時顯示原文、endpoint 定稿後翻譯。
  sherpa-onnx 無語言標籤 API，App 下載原 decoder 驗證 SHA-256 後，
  在本機把 decoder 圖中 Clip 常數由 blank(0) 改為所選語言 token id
  （1 byte，修補後再驗 SHA-256），等效注入語言標籤；原檔保留。
  模型大，中階機可能跟不上直播，診斷 RTF 持續 >1 即無法即時。

### GPU 引擎（實驗）

- **Whisper Vulkan**：tiny-q5_1 固定，ggml-vulkan 後端，需 Vulkan 1.2
  且支援 16-bit storage；probe 不通過或 GPU 初始化失敗自動退回 CPU
  並在診斷明示目前裝置探測結果。紅米 Note 10 5G（Mali-G57）原廠驅動
  僅 Vulkan 1.1，預期退回 CPU。Vulkan 只加速、不改善辨識品質，且不
  通用於所有裝置（取決於 GPU 驅動）。Whisper 引擎原生庫因連結
  Vulkan 1.1 符號，需要 Android 9（API 28）以上。

ONNX 引擎共用 sherpa-onnx（Apache-2.0，AAR 經 JitPack）。

同影片對照方式：同一支直播/影片，依序切換五個引擎各跑一段，
截圖診斷行（引擎、來源語言、每塊/批辨識 ms、RTF、總延遲、過濾塊數；
Zipformer 另有 partial/final 數與丟幀數）。實驗引擎在目標手機的實際
延遲/品質以真機實測為準，建置通過不代表已驗證。

GitHub Actions（`.github/workflows/android.yml`）會自動完成上述步驟：
push 到 `apps/android/**` 或手動觸發即建置 APK 並上傳 artifact；
推 `android-v*` tag 時另發 Release 附 APK。

簽章：repo 不含任何 keystore。Actions 若設定 secrets
`ANDROID_KEYSTORE_BASE64`、`ANDROID_KEYSTORE_PASSWORD`、`ANDROID_KEY_ALIAS`、
`ANDROID_KEY_PASSWORD` 則以該金鑰簽 release；未設定時用 debug 簽章
（與正式發布簽章不同，無法覆蓋安裝正式版，僅供測試）。

注意：App 只打包 arm64-v8a；Whisper 模型（tiny-q5_1 約 31MB）首次使用時
由 App 下載，不進 repo。

## 目錄分類（monorepo）

```
AITranslator/
  apps/android/      # Android App（v1.6.2）
  apps/windows/      # Windows 本地版（待補上）
  apps/extension/    # 瀏覽器插件（待補上）
  apps/space/        # Muse 空間版規格/匯出（待補上）
  shared/            # 共用規格：診斷欄位、字幕格式、簡繁對照（待補上）
  docs/              # 架構、版本對照、實測清單（待補上）
  .github/workflows/ # 各平台建置分開 workflow，路徑觸發
```

先上傳功能正常已能使用的 App 程式碼，不等其他平台；
之後依同一分類逐版補上，各版 workflow 以 paths 過濾只建改動的平台，
tag 以前綴分版（如 `android-v1.5.9`）。

## 二進位檔說明

首次上傳經 API 只能傳文字檔，以下二進位未進 repo：
- `apps/android/gradle/wrapper/gradle-wrapper.jar`：Actions 改用
  gradle/actions/setup-gradle 提供 Gradle 8.7，不依賴 wrapper jar；
  本機 `./gradlew` 需要時請自行補上該檔（或用本機 gradle）。
- 圖示 PNG（`apps/android/app/src/main/res/mipmap-*/ic_launcher*.png`、
  `drawable-xxxhdpi/ic_launcher_foreground.png`）：改以向量 drawable
  `res/drawable/ic_launcher_foreground.xml` 替代，建置不受影響；
  日後手動上傳 PNG 可還原原圖示。
