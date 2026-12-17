# 愛翻譯（AI 翻譯）AITranslator

即時翻譯直播影片並生成指定語言字幕（預設繁體中文）的跨平台專案。
貼上直播連結或搜尋直播，播放同時辨識語音、翻譯、字幕疊加顯示。

## 四版規劃

| 版本 | 目錄 | 狀態 |
|---|---|---|
| Android App | `apps/android/` | 已上傳（v1.5.9）：內部音訊擷取＋裝置 Whisper 辨識＋ML Kit 翻譯 |
| Windows 本地版 | `apps/windows/` | 待上傳：yt-dlp 抓串流＋STT/翻譯供應商 |
| 瀏覽器插件 | `apps/extension/` | 待上傳：頁面字幕/captureStream 切塊送後端 |
| Muse 空間版 | `apps/space/` | 待上傳：規格與匯出（沙盒無法擷取嵌入播放器音訊） |
| 共用規格 | `shared/` | 待上傳：診斷欄位、字幕格式、簡繁對照 |

各版共用規格、原生實作；版本以 tag 前綴區分（如 `android-v1.5.9`）。

## Android 建置

需求：JDK 17、Android SDK 34、NDK、CMake 3.22.1。

whisper.cpp 原始碼預期位於 `apps/android/app/src/main/cpp/whisper.cpp`
（v1.7.4），建置前取得：

```bash
git clone --depth 1 --branch v1.7.4 https://github.com/ggml-org/whisper.cpp \
  apps/android/app/src/main/cpp/whisper.cpp
cd apps/android && ./gradlew assembleDebug
```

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
  apps/android/      # Android App（已上傳 v1.5.9）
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
