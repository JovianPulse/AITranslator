# [評估] 編解碼與 HLS 替代方案：是否需要取代 LGPL ffmpeg

- 狀態：待評估（deferred），目前不實作
- 建立：2026-12-19
- 範圍：Windows 本地版為主；Android／插件／空間版目前不用 ffmpeg
- 標籤建議：`enhancement`、`licensing`、`windows`、`deferred`

## 背景

愛翻譯只需要把公開直播的音訊解碼成 16kHz 單聲道 PCM，送語音辨識模型；不需要影片編碼。

2026-12-19 已完成 Windows 本地版 v1.4.2：

- ffmpeg 改用 FFmpeg-Builds 的 win64-lgpl-shared 建置，configuration 無 `--enable-gpl`／`--enable-nonfree`，無 libx264／libx265／libfdk-aac。
- 安裝包不包含 ffmpeg，由使用者在元件頁觸發下載；下載後保留 `tools/ffmpeg-LICENSE.txt` 與建置資訊，附 `THIRD_PARTY_NOTICES.md`。
- AAC／Opus／MP3／Vorbis 解碼、HLS、16kHz 單聲道 segment 切塊經同 variant 建置驗證；Windows 真機實際下載與真實直播切塊待實測。

本 issue 記錄「之後再看看有何更適合的方案」的候選與評估標準，避免之後重新查證。現況沒有功能缺口，不要為了換而換。

## 候選替代方案

### 影片編碼（目前用不到；將來做「匯出翻譯影片」才評估）

| 原元件 | 替代 | 授權 | 備註 |
|---|---|---|---|
| x264（GPL） | OpenH264 | BSD-2 | Cisco 官方 binary 涵蓋 H.264 專利授權費；只支援 Constrained Baseline，品質／速度不如 x264；自行編譯散布需自理專利 |
| x265（GPL） | Kvazaar | BSD-3 | HEVC 編碼；功能少於 x265（如 4:2:0 為主）；HEVC 專利另計 |
| x265 解碼面 | libde265 | LGPL-3.0 | HEVC 解碼 |
| — | AV1（SVT-AV1／dav1d）、VP9（libvpx） | BSD＋專利授權 | 免專利費路線；編碼速度與播放器相容性需評估 |
| — | 硬體編碼器（NVENC／QuickSync／MediaCodec／VideoToolbox） | 作業系統／驅動提供 | 不散布編碼器；裝置支援度不一，需軟體退路 |

### 音訊解碼（目前由 LGPL ffmpeg 內建解碼器處理）

| 格式 | 替代 | 授權 | 備註 |
|---|---|---|---|
| AAC | ffmpeg 原生解碼器（現況） | LGPL | 避開 FAAD2（GPL）與 FDK-AAC（與 ffmpeg 組合後不可再散布） |
| AAC | 作業系統解碼器（Media Foundation／MediaCodec） | 系統提供 | 每平台各寫一份，行為差異需測試 |
| Opus | libopus | BSD-3 | 專利免授權費 |
| MP3 | minimp3／mpg123 | CC0／LGPL | minimp3 單檔好整合 |
| Vorbis | libvorbis／stb_vorbis | BSD-3／公有領域或 MIT | stb_vorbis 單檔好整合 |

### HLS（協定＋解封裝，不是編解碼器）

| 方案 | 授權 | 備註 |
|---|---|---|
| ffmpeg HLS demuxer（現況） | LGPL | 已驗證可用 |
| hls.js／Shaka Player | Apache-2.0 | 瀏覽器播放用，轉封裝餵 MSE，不直接給 PCM，做即時辨識不順手 |
| GStreamer | LGPL（插件各異） | 後端管線替代；插件授權需逐項查 |
| Media3／ExoPlayer | Apache-2.0 | Android 播放；不解決 Windows 本地版 |
| 自行解析 m3u8＋解封裝 | 自有程式碼 | m3u8 不難；MPEG-TS／fMP4 解封裝、時間戳同步、斷流重連是主要成本 |

## 評估標準（之後比較時逐項打分）

1. 授權：能否散布、是否需附原始碼、專利是否另計、是否污染本專案授權。
2. 功能完整度：AAC／Opus／MP3／Vorbis、HLS（TS 與 fMP4）、直播斷流重連、時間戳同步、16kHz 單聲道輸出。
3. 大部分裝置適用：Windows 入門裝置 CPU 佔用、延遲；不依賴特定 GPU。
4. 維護成本：元件數量、更新頻率、安全修補、跨平台一致性。
5. 體積與下載：安裝包大小、是否需使用者另外下載、離線可用性。
6. 失敗模式：不支援格式時能否明示並退回現有路徑，不假裝支援。

## 重新評估的觸發條件

- 要做「匯出翻譯影片」等影片編碼功能。
- LGPL ffmpeg 建置來源停更、改授權，或真機實測出現無法接受的問題（下載失敗、防毒攔截、切塊不穩）。
- 準備正式發布／商業散布，需要重新檢視授權與專利。
- 出現明顯更輕量且維護活躍的整合方案。

## 非目標

- 不自寫 AAC／Opus 等解碼器。
- 不引入 GPL／nonfree 建置（x264、x265、FAAD2、FDK-AAC 組合）。
- 不繞過 DRM 或會員限定內容。
- 在觸發條件出現前，不排入版本計畫，不影響聊天室／搜尋／登入的既定順序。

## 待辦（評估時才做）

- [ ] 以同一條公開直播比較現況與候選：延遲、CPU、切塊穩定度、字幕品質。
- [ ] 逐項核對候選授權原文與專利狀態，更新 `THIRD_PARTY_NOTICES.md` 草稿。
- [ ] 決定維持現況或遷移；遷移需附退路（舊路徑保留一版）與真機實測清單。
