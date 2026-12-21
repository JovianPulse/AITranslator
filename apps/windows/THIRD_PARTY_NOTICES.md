# 第三方授權說明（愛翻譯本地版）

本安裝包只包含愛翻譯本地版自己的程式碼。下列外部元件**不包含**在本安裝包內，
由使用者自行安裝、或在本程式「元件」頁按下確認後才從官方來源下載到 `tools/`，
各依其原始授權使用；本程式以子程序呼叫外部執行檔，不連結其函式庫。
授權名稱以各專案官方文件為準，本頁僅作索引、不取代授權全文。

## 使用者觸發下載的元件

### FFmpeg（音訊解碼／重採樣／切塊）

- 建置：FFmpeg-Builds（原 BtbN）Windows x86_64 **LGPL shared** 建置（FFmpeg 9.1），
  下載檔 `ffmpeg-n9.1-latest-win64-lgpl-shared-9.1.zip`。
- 授權：**LGPL-3.0-or-later**（建置含 `--enable-version3`，不含
  `--enable-gpl`／`--enable-nonfree`，libx264／libx265／libfdk-aac 皆未啟用）。
- 下載後授權全文保留在 `tools/ffmpeg-LICENSE.txt`，建置資訊記錄在
  `tools/ffmpeg-BUILD-INFO.txt`；shared 版 DLL 與 `ffmpeg.exe` 同放在 `tools/`，
  可自行替換為相容版本。
- 來源與原始碼：FFmpeg 專案 https://ffmpeg.org/download.html ；
  建置腳本 https://github.com/FFmpeg-Builds/FFmpeg-Builds 。
- 舊版（v1.4.1 以前）下載的是 gyan.dev essentials（GPLv3）建置；v1.4.2 起
  元件頁會偵測並提示重新下載 LGPL 版覆蓋，本程式不會自動刪除使用者檔案。

### yt-dlp（搜尋／取得公開音訊串流）

- 來源：https://github.com/yt-dlp/yt-dlp/releases （官方 GitHub release）。
- 授權：**Unlicense**（公有領域釋出）。

## 使用者自行安裝的可選元件

- **faster-whisper**（本機 STT，需 pip 安裝）：MIT；其推論引擎 CTranslate2：MIT。
  模型權重另依各模型授權（例如 Breeze-ASR-25 為 Apache-2.0，見 README）。
- **whisper.cpp**（本機 STT，使用者自備執行檔與模型）：MIT。Vulkan 建置需使用者自編
  （`-DGGML_VULKAN=ON`）或自備第三方建置，本程式不打包、不自動下載。
- **sherpa-onnx**（原生 CPU ONNX STT，需 `pip install sherpa-onnx`）：Apache-2.0。
  SenseVoice 模型依 FunAudioLLM/SenseVoice 授權；Moonshine 非英文模型為
  Community License（非 MIT，請保留模型 LICENSE）；Zipformer 依模型包授權。
  模型不打包在本安裝包內，SenseVoice 由使用者在模型目錄觸發下載。
- **Tesseract OCR**（截圖辨識，使用者自行安裝＋語言包）：Apache-2.0。
- **Edge／Chrome**（無頭搜尋備援，使用者電腦既有瀏覽器）：依 Microsoft／Google
  各自授權，本程式只以命令列呼叫。
- **Lightpanda**（可選自備 CDP 端點，不打包、不自動下載）：AGPL-3.0，
  使用者自行部署時依其授權辦理。

## 雲端／本地模型服務

OpenAI 相容端點（OpenAI、OpenRouter、Ollama、LM Studio 或自訂服務）由使用者
自行設定與付費（若有），資料送往使用者指定的服務；本程式不內含任何金鑰。

## 聊天室讀取（v1.6.0）

YouTube 聊天為本程式自寫的最小 Innertube live chat 用戶端（continuation 輪詢），
Twitch 聊天為自寫的匿名唯讀 IRC 用戶端（justinfan）；兩者皆只用 Python 標準函式庫，
未引入任何第三方聊天函式庫、未複製 GPL 程式碼，只讀公開聊天、不登入、不繞限制。

## 內含元件（v1.6.17）

### Nayuki QR Code Generator（Bilibili 掃碼登入 QR 產生）

- 檔案：`qrcodegen.py`（Python 單檔版，授權標頭保留在檔內）。
- 來源：https://github.com/nayuki/QR-Code-generator （Project Nayuki）。
- 授權：**MIT**。

### SenseVoice 官方範例音（本地模型自我測試已知答案測試音）

- 檔案：`selftest/selftest_ja.wav`、`selftest/selftest_zh.wav`
  （由官方範例 mp3 轉 16 kHz mono WAV，未改內容）。
- 來源：FunAudioLLM/SenseVoice 官方範例（ModelScope `iic/SenseVoiceSmall/example/`）。
- 授權：**Apache-2.0**（SenseVoice 專案授權）。
