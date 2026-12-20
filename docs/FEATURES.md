# 愛翻譯（AI 翻譯）六版 Feature 矩陣

更新：2026-12-21（本輪五項修正六版皆已修：Android v1.6.20 使用者同意後完成；各版待使用者裝置實測）。
圖例：✅ 已完成（建置／沙盒驗證）｜◐ 部分支援（見註）｜❌ 不支援（見原因）｜
待實測 = 尚未經使用者裝置／真實帳號確認，不等於已確認可用。

| 功能 | Android v1.6.20 | Space space-2026.12.21.6 | Windows v1.6.9 preview | Extension v0.7.4 | iOS v0.4.3 unsigned | macOS v0.1.3 未公證 |
|---|---|---|---|---|---|---|
| 四入口（影片→對話→語音→畫面/截圖/文字） | ✅ | ✅ | ✅ | ◐ popup 三入口＋頁面疊加 | ✅ | ✅ 側邊欄＋選單列 |
| YouTube 播放（官方嵌入） | ✅ | ✅ | ✅ | ✅ 頁面內 | ✅ | ✅ |
| Twitch 播放（官方嵌入） | ✅ | ✅ | ✅ | ✅ 頁面內 | ✅ | ✅ |
| Bilibili 播放（官方外鏈／直播嵌入） | ◐ 允許轉載官方嵌入；禁止轉載官方頁面（待真機） | ✅ | ✅ | ✅ 頁面內 | ✅ | ✅ |
| 字幕隱藏＋播放器優先版面 | ✅ | ✅ | ✅ | ◐ 浮動開關 | ✅ | ✅ |
| 音源：影片字幕 | ✅ 內部音訊擷取＋CPU ONNX ASR | ❌ 沙盒聽不到嵌入播放器音訊；官方字幕／麥克風／Windows 本地串流 | ✅ yt-dlp/ffmpeg 抓公開串流＋本地/雲端 ASR | ✅ 頁面字幕 DOM／captureStream 送後端 | ◐ ReplayKit 骨架（需簽章真機，未驗證） | ✅ ScreenCaptureKit 系統音訊＋Apple Speech（需螢幕錄製權限，待真機） |
| YouTube 搜尋 | ✅ Innertube 免金鑰 | ◐ 官方金鑰或同意後第三方站台備援（預設關） | ✅ Innertube 免金鑰 | ◐ 開平台搜尋頁＋讀結果 | ✅ Innertube 免金鑰 | ✅ Innertube 免金鑰 |
| Twitch 搜尋 | ✅ 公開目錄＋官方登入 Helix | ✅ 同左 | ✅ 同左 | ✅ 頁面 DOM＋目錄＋Helix | ✅ 公開目錄＋Helix | ✅ 公開目錄＋Helix |
| Bilibili 搜尋（影片/直播/番劇） | ✅ WBI | ✅ 伺服器 WBI | ✅ WBI | ✅ popup 搜尋 | ✅ WBI | ✅ WBI |
| 聊天翻譯（YouTube/Twitch） | ✅ | ✅ | ✅ | ✅ DOM 為主 | ✅ | ✅ |
| 聊天重播三狀態 | ✅ | ✅ | ✅ | ◐ DOM 判定待真頁面 | ✅ | ◐ 連線層支援，介面跟隨待真機 |
| Bilibili 彈幕翻譯 | ✅ 唯讀接入 | ◐ 沙盒出口可能連不上，照實降級 | ✅ WebSocket 實連驗證 | ◐ DOM，待真頁面 | ✅ 唯讀接入 | ✅ 唯讀接入（待真機） |
| 雙軌精修字幕 | ✅ | ✅ | ✅ | ✅ 經 Windows 代理 | ✅ | ✅ |
| 搜尋結果翻譯 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 發言草稿（語氣預覽） | ✅ | ✅ | ✅ | ✅ 填框 | ✅ | ✅ 複製貼上 |
| 登入發言 | ✅ 自建 Client ID OAuth | ◐ Twitch 登入供搜尋；YouTube 複製貼上 | ❌ 未內建，複製貼上 | ◐ 頁面填框送出 | ✅ 自建 Client ID | ◐ 自建 Client ID（Google/Twitch 登入入口，待真帳號） |
| Index-Translate 一鍵範本 | ✅ | ✅ 伺服器代連 | ✅ | ◐ 經 Windows 本地版代理（直連 WAF 412） | ✅ | ✅ 原生直連 |
| OCR | ✅ ML Kit 預設＋PP-OCRv6 small 進階 | ✅ Tesseract.js | ◐ 本地 tesseract／雲端視覺 | ◐ 雲端視覺 only | ✅ Apple Vision | ✅ Apple Vision＋全螢幕擷取 |
| 語音／對話翻譯 | ✅ 裝置 ASR＋TTS | ◐ 瀏覽器辨識／裝置模型 | ✅ 本地/雲端 ASR | ◐ 需後端 | ✅ Apple Speech | ✅ Apple Speech＋朗讀 |
| 雲端/本地模型設定 | ✅ 金鑰遮罩 | ✅ 金鑰存伺服器 | ✅ 本機保存 | ✅ 本機保存 | ✅ Keychain | ✅ Keychain |
| 直接連 Muse | ❌ 無公開 API | ✅ 內建翻譯（文字） | ❌ | ❌ | ❌ | ❌ |
| 下載提示分①辨識模型 ②翻譯模型 | ✅ 已修（雲端翻譯不需下載；雲端 STT 免本地模型） | ✅ 已修 | ✅ 已修 | ✅ 已修 | ✅ 已修 | ✅ 已修 |
| 斷句：停頓／合併／partial／上下文（非強制斷句） | ✅ 已修（停頓約 0.8 秒、最大約 7 秒） | ✅ 已修（停頓約 0.8 秒、最大約 7 秒、等待最多約 2.6 秒） | ✅ 已修（停頓約 0.8 秒、最大約 7 秒） | ✅ 已修（停頓約 0.8 秒、最大約 7 秒） | ✅ 已修（停頓約 0.8 秒、最大約 7 秒） | ✅ 已修（停頓約 0.8 秒、最大約 7 秒） |
| Index-Translate 繁體台灣輸出（prompt＋簡轉繁後處理＋殘留偵測） | ✅ 已修 | ✅ 已修 | ✅ 已修 | ✅ 已修 | ✅ 已修 | ✅ 已修 |
| 字尾不強制加句點顯示 | ✅ 已修（移除強制句點） | ✅ 已修（移除強制句點） | ✅ 已修（移除強制句點） | ✅ 已修（移除強制句點） | ✅ 已修（移除強制句點） | ✅ 已修（移除強制句點） |
| Bilibili 嵌入錯誤判定（no_reprint 禁止轉載／官方參數／幻覺字幕把關） | ◐ 已修狀態判定／官方格式／幻覺把關；禁止轉載改載官方頁面＋桌面 UA 相容（僅 Bilibili），真機播放待實測 | ✅ 已修狀態判定／官方格式／幻覺把關 | ✅ 已修狀態判定／官方格式／幻覺把關 | ✅ 已修狀態判定／官方格式／幻覺把關 | ◐ 已修狀態判定／官方格式／幻覺把關；行動 UA mbplayer 路徑與桌面 UA 取捨待真機／使用者決定 | ✅ 已修狀態判定／官方格式／幻覺把關 |
| 簽章狀態 | debug 簽章 prerelease | 空間內部署 | preview zip 未簽章 | XPI 未簽章 | unsigned IPA | ad-hoc 簽章、未公證 |
| 成品位置 | GitHub Release `android-v1.6.20` 分 ABI prerelease | Muse 空間 | Release `windows-v1.6.9` | Release `extension-v0.7.4` | Release `ios-v0.4.3` | Release `macos-v0.1.3` DMG＋app.zip |

## 共同邊界

- Bilibili 官方 CC/AI 字幕軌匿名多半需主站登入才回傳；六版皆明示，
  不要求貼 SESSDATA、不讀 Cookie、不繞會員／地區／付費／DRM。
- Bilibili 登入不實作：開放平台 OAuth 非主站登入，不能解鎖字幕／會員。
- Index-Translate 為免費公開 API：免申請、免金鑰、非預設、不改語音
  辨識；文字／圖片送 Bilibili，額度／限流／可用性無保證，失敗退回
  既有引擎。它不能取得站內 AI 字幕或影片音訊。
- Bilibili 嵌入：部分影片 `no_reprint=1` 禁止轉載，主站可播但官方嵌入會拒絕（例：`BV19AngzXEaF`；熱門抽樣 8 支有 3 支 `no_reprint=1`），須明示狀態而非誤判為一般播放失敗；嵌入參數需完整（`isOutside`／`aid`／`cid`／`p` 等官方格式），Mobile UA 載桌面播放器可能回錯誤片，字幕需幻覺把關。iOS 行動 UA mbplayer 路徑與桌面 UA 取捨待真機／使用者決定。
- Space 程式不在 repo（Muse artifact），本表依其空間內版號與已知
  邊界記錄；改 Space 本體需另行處理。
