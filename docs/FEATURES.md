# 愛翻譯（AI 翻譯）六版 Feature 矩陣

更新：2026-12-21（空間版 space-2026.12.21.10 本次變更：B站 AI 翻譯（Index-Translate）卡片常駐設定頁②文字翻譯區與影片頁播放器下方、雲端設定移出進階折疊、範本讀回驗證／分項測試／測試一句、Bilibili 禁止轉載明示＋官方頁面播放（實驗）＋搜尋標記、空間版無法改 iframe UA 與伺服器代理不做（需偽造身分）之限制、待真機複測；space-2026.12.21.8 修雲端翻譯整合、Windows v1.6.12 preview 查證空間版全螢幕卡住同型問題並修正（按鈕逾時/防連按/驗證/頁內放大降級；iframe 維持刻意不給 fullscreen）、v1.6.11 同步修 B站 AI 翻譯與雲端翻譯設定，皆已修待使用者複測；其餘四版維持本輪三實測問題修正版號，待裝置複測；前輪五項修正亦已修）。目前六版皆為 prerelease／preview／unsigned／未公證／XPI 未簽章，非正式版；正式版待使用者確認（門檻見文末「正式版門檻」）。
圖例：✅ 已完成（建置／沙盒驗證）｜◐ 部分支援（見註）｜❌ 不支援（見原因）｜
待實測 = 尚未經使用者裝置／真實帳號確認，不等於已確認可用。

| 功能 | Android v1.6.22 prerelease（debug 簽章、split ABI、versionCode 421–424） | Space space-2026.12.21.10 | Windows v1.6.12 preview | Extension v0.7.5（XPI 未簽章） | iOS v0.4.4 unsigned | macOS v0.1.5 universal 未公證 |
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
| 聊天重播三狀態 | ✅ | ✅ | ✅ | ◐ DOM 判定待真頁面 | ✅ | ✅ 跟隨已接上（待 Mac 真機複測） |
| Bilibili 彈幕翻譯 | ✅ 唯讀接入 | ◐ 沙盒出口可能連不上，照實降級 | ✅ WebSocket 實連驗證 | ◐ DOM，待真頁面 | ✅ 唯讀接入 | ✅ 唯讀接入（待真機） |
| 雙軌精修字幕 | ✅ | ✅ | ✅ | ✅ 經 Windows 代理 | ✅ | ✅ |
| 搜尋結果翻譯 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 發言草稿（語氣預覽） | ✅ | ✅ | ✅ | ✅ 填框 | ✅ | ✅ 複製貼上 |
| 登入發言 | ✅ 自建 Client ID OAuth | ◐ Twitch 登入供搜尋；YouTube 複製貼上 | ❌ 未內建，複製貼上 | ◐ 頁面填框送出 | ✅ 自建 Client ID | ◐ 自建 Client ID（Google/Twitch 登入入口，待真帳號） |
| Index-Translate 一鍵範本 | ✅ v1.6.22：②文字翻譯直接顯示「B站 AI 翻譯（Index-Translate，免費免金鑰）」卡片＋啟用/停用/連線測試、目前引擎；播放器附近顯示目前翻譯引擎＋切換入口；範本套用/停用/切換寫入後讀回驗證，失敗明示；Index 請求（含 /models）帶瀏覽器 UA＋Referer/Origin，412 白話明示退回不重試；全中文 prompt＋簡體/粵語殘留把關 | ✅ 伺服器代連（.9：B站 AI 翻譯（Index-Translate）卡片常駐設定頁②文字翻譯區與影片頁播放器下方、雲端設定移出進階折疊、範本讀回驗證／分項測試／測試一句，待真機複測；.8：範本依序寫入＋讀回驗證才宣稱成功、引擎立即保存；Bilibili 影片頁一鍵啟用入口，只換②文字翻譯、①語音轉文字仍自選、雲端翻譯不需下載） | ✅ | ◐ 經 Windows 本地版代理（直連 WAF 412） | ✅ | ✅ 原生直連 |
| OCR | ✅ ML Kit 預設＋PP-OCRv6 small 進階 | ✅ Tesseract.js | ◐ 本地 tesseract／雲端視覺 | ◐ 雲端視覺 only | ✅ Apple Vision | ✅ Apple Vision＋全螢幕擷取 |
| 語音／對話翻譯 | ✅ 裝置 ASR＋TTS | ◐ 瀏覽器辨識／裝置模型 | ✅ 本地/雲端 ASR | ◐ 需後端 | ✅ Apple Speech | ✅ Apple Speech＋朗讀 |
| 雲端/本地模型設定 | ✅ 金鑰遮罩 | ✅ 金鑰存伺服器 | ✅ 本機保存 | ✅ 本機保存 | ✅ Keychain | ✅ Keychain |
| 直接連 Muse | ❌ 無公開 API | ✅ 內建翻譯（文字） | ❌ | ❌ | ❌ | ❌ |
| 下載提示分①辨識模型 ②翻譯模型 | ✅ 已修（雲端翻譯不需下載；雲端 STT 免本地模型） | ✅ 已修 | ✅ 已修 | ✅ 已修 | ✅ 已修 | ✅ 已修 |
| 斷句：停頓／合併／partial／上下文（非強制斷句） | ✅ 已修（停頓約 0.8 秒、最大約 7 秒） | ✅ 已修（停頓約 0.8 秒、最大約 7 秒、等待最多約 2.6 秒） | ✅ 已修（停頓約 0.8 秒、最大約 7 秒） | ✅ 已修（停頓約 0.8 秒、最大約 7 秒） | ✅ 已修（停頓約 0.8 秒、最大約 7 秒） | ✅ 已修（停頓約 0.8 秒、最大約 7 秒） |
| Index-Translate 繁體台灣輸出（prompt＋簡轉繁後處理＋殘留偵測） | ✅ 已修 | ✅ 已修 | ✅ 已修 | ✅ 已修 | ✅ 已修 | ✅ 已修 |
| 空間版雲端翻譯整合（WAF 412／範本未套用／粵語殘留） | — | ✅ 已修待複測（.8：伺服器雲端請求統一瀏覽器 UA＋Referer/Origin，412 不重試、白話明示退回 Muse；全中文 prompt＋簡體/粵語殘留品質把關，重試後仍不合格退回 Muse；繁體後處理移除台灣→臺灣、實時→即時。沙盒實打快速字幕/聊天/純文字 Index 回繁體台灣用語約 1.4–2.2 秒、精修對齊、連線測試全 ok、圖文視覺 OCR、Bilibili 禁止轉載明示、未啟用雲端退回 Muse；探針實走一鍵啟用→讀回驗證→日文翻繁體標明引擎。未驗證：正式伺服器出口 IP 是否仍被 WAF 412、真機 Bilibili 字幕/彈幕流暢度） | — | — | — | — |
| 空間版 B站 AI 翻譯入口與 Bilibili 播放標記（.9） | — | ◐ .9 本次變更：B站 AI 翻譯（Index-Translate）卡片常駐設定頁②文字翻譯區與影片頁播放器下方、雲端設定移出進階折疊、範本讀回驗證／分項測試／測試一句、Bilibili 禁止轉載明示＋官方頁面播放（實驗）＋搜尋標記、空間版無法改 iframe UA 與伺服器代理不做（需偽造身分）之限制、待真機複測 | — | — | — | — |
| 字尾不強制加句點顯示 | ✅ 已修（移除強制句點） | ✅ 已修（移除強制句點） | ✅ 已修（移除強制句點） | ✅ 已修（移除強制句點） | ✅ 已修（移除強制句點） | ✅ 已修（移除強制句點） |
| Bilibili 嵌入錯誤判定（no_reprint 禁止轉載／官方參數／幻覺字幕把關） | ◐ 已修狀態判定／官方格式／幻覺把關；禁止轉載改載官方頁面＋桌面 UA 相容（僅 Bilibili），真機播放待實測 | ✅ 已修狀態判定／官方格式／幻覺把關；.9 Bilibili 禁止轉載明示＋官方頁面播放（實驗）＋搜尋標記，空間版無法改 iframe UA、伺服器代理不做（需偽造身分），待真機複測 | ✅ 已修狀態判定／官方格式／幻覺把關 | ✅ 已修狀態判定／官方格式／幻覺把關 | ◐ 已修狀態判定／官方格式／幻覺把關；行動 UA mbplayer 路徑與桌面 UA 取捨待真機／使用者決定 | ✅ 已修狀態判定／官方格式／幻覺把關 |
| 全螢幕字幕／聊天疊加 | ✅ 我方全螢幕網頁全屏鋪滿＋字幕疊加＋返回鍵（待真機複測） | ✅ 容器全螢幕（含字幕）同框，探針實走，待裝置複測 | ✅ 本頁全螢幕字幕聊天疊加（三平台移除 iframe allowfullscreen）；v1.6.12 防卡住：2.5 秒逾時/防連按/進入退出驗證/全螢幕內退出按鈕/Esc 還原疊加、拒絕降級頁內放大（播放不中斷、明示非系統全螢幕），待真機/真瀏覽器 | ✅ 字幕疊加移入全螢幕元素，待真瀏覽器 | ✅ App 內全螢幕＋旋轉不重載（CI 模擬器，不能裝真 iPhone） | ✅ 字幕浮動視窗全螢幕可見，待 Mac 實測 |
| Bilibili 登入提示處理 | ◐ 官方頁登入提示自動關閉（記住偏好／可切顯示手動登入；不讀傳 Cookie、不代登入）＋嵌入／官方頁播放方式切換，待真機複測；嵌入內提示跨來源無法自動關閉（已知限制，後路切官方頁） | ◐ 登入提示說明（探針實走），待裝置複測；嵌入內無法自動關閉 | ◐ 登入提示說明，待真機；嵌入內無法自動關閉 | ◐ 登入提示說明，待真瀏覽器；嵌入內無法自動關閉 | ◐ 登入導向攔截提示卡（CI 模擬器） | ◐ 登入攔截提示卡，待 Mac 實測 |
| 翻譯延遲優化／診斷 | ✅ 斷句停頓不重複計時、partial 先行快速譯文、快取、精修 6 句／3 秒、管線各段耗時診斷（61 單元測試＋assembleRelease＋分 ABI CI 通過，待真機複測延遲） | ✅ 延遲診斷補齊（探針實走診斷數字），待裝置複測 | ✅ 延遲診斷誠實標示（263 測試 CI 通過），待真機 | ✅ 延遲標示（fixture 測試 CI 通過），待真瀏覽器 | ✅ 延遲診斷＋舊譯文不覆蓋新句（CI 模擬器通過） | ✅ 延遲診斷（CI 通過），待 Mac 實測 |
| 簽章狀態 | debug 簽章 prerelease（解除安裝舊版、設定與模型重置） | 空間內部署 | preview zip 未簽章 | XPI 未簽章 | unsigned IPA（不能裝真 iPhone） | universal、ad-hoc 簽章、未公證 |
| 成品位置 | GitHub Release [`android-v1.6.22`](https://github.com/JovianPulse/AITranslator/releases/tag/android-v1.6.22) 分 ABI prerelease（debug 簽章，解除安裝舊版、設定與模型重置） | Muse 空間（space-2026.12.21.10，原始碼不在 repo） | Release [`windows-v1.6.12`](https://github.com/JovianPulse/AITranslator/releases/tag/windows-v1.6.12) preview zip 288,074 bytes（全螢幕防卡住/頁內放大降級，含 v1.6.11 B站 AI 翻譯與雲端設定修正；280 測試全過，Windows 真機待實測） | Release [`extension-v0.7.5`](https://github.com/JovianPulse/AITranslator/releases/tag/extension-v0.7.5) zip／xpi 各 129,848 bytes | Release [`ios-v0.4.4`](https://github.com/JovianPulse/AITranslator/releases/tag/ios-v0.4.4) unsigned IPA 666,213 bytes | Release [`macos-v0.1.5`](https://github.com/JovianPulse/AITranslator/releases/tag/macos-v0.1.5) universal DMG 1,541,258 bytes＋app.zip 1,110,128 bytes（雲端翻譯設定一致性修正，CI 通過、待 Mac 實測） |

## 共同邊界

- Bilibili 官方 CC/AI 字幕軌匿名多半需主站登入才回傳；六版皆明示，
  不要求貼 SESSDATA、不讀 Cookie、不繞會員／地區／付費／DRM。
- Bilibili 登入不實作：開放平台 OAuth 非主站登入，不能解鎖字幕／會員。
- Index-Translate 為免費公開 API：免申請、免金鑰（不填假金鑰）、非預設、
  不改語音辨識（STT）；啟用即明示文字／圖片送 Bilibili，額度／限流／
  可用性無保證，失敗退回既有引擎。它不能取得站內 AI 字幕或影片音訊。
  空間版金鑰存伺服器並遮罩顯示。Index 端點在 Bilibili WAF 後，非瀏覽器
  身分回 412；.8 起伺服器所有雲端請求統一帶瀏覽器 UA＋Referer/Origin，
  412 不重試、白話明示退回 Muse（正式伺服器出口 IP 是否仍被 412 待複測）。
- Bilibili 嵌入：部分影片 `no_reprint=1` 禁止轉載，主站可播但官方嵌入會拒絕（例：`BV19AngzXEaF`；熱門抽樣 8 支有 3 支 `no_reprint=1`），須明示狀態而非誤判為一般播放失敗；嵌入參數需完整（`isOutside`／`aid`／`cid`／`p` 等官方格式），Mobile UA 載桌面播放器可能回錯誤片，字幕需幻覺把關。iOS 行動 UA mbplayer 路徑與桌面 UA 取捨待真機／使用者決定。
- Space 程式不在 repo（Muse artifact），本表依其空間內版號與已知
  邊界記錄；改 Space 本體需另行處理。space-2026.12.21.10：B站 AI
  翻譯（Index-Translate）卡片常駐設定頁②文字翻譯區與影片頁播放器
  下方、雲端設定移出進階折疊、範本讀回驗證／分項測試／測試一句、
  Bilibili 禁止轉載明示＋官方頁面播放（實驗）＋搜尋標記；空間版無法
  改 iframe UA，伺服器代理不做（需偽造身分），待真機複測。

- Bilibili 登入提示：官方頁路徑可自動關閉／攔截提示並記住偏好（Android），
  其餘各版以說明／提示卡引導；**嵌入播放器內的登入提示屬跨來源內容，
  我方無法自動關閉（已知限制）**，後路是切換到官方頁播放。六版皆不讀傳
  Cookie、不代登入、不繞會員／地區／付費／DRM。
- macOS v0.1.5 雲端翻譯設定一致性：設定②「B站 AI 翻譯（Index-Translate，免費免金鑰）」卡片啟用/停用＋目前有效引擎、影片頁引擎列切換、版號可見；範本/引擎/Keychain 保存讀回驗證失敗明示、供應商範本、進階收合；WAF 瀏覽器 UA＋Referer/Origin、412/429 白話退回不無限重試（沙盒實打 200 約 1.1–1.4 秒繁體台灣，412 未在此網路重現）；全中文 prompt＋簡體/粵語殘留重試、台灣不誤轉臺灣；模型清單＋連線分項測試（文字/模型清單/圖文）。Google client type 與雲端設定無關、未改。ad-hoc 簽章未公證、CI 通過、待 Mac 實測。
- macOS v0.1.4 另補：聊天重播跟隨接上、番劇選集／多 P 選單、Google
  client type 說明與登入錯誤／裝置代碼顯示修正（CI 通過，待 Mac 實測）。
- Extension v0.7.5 另加 workflow 版號把關；Space space-2026.12.21.7 修
  設定邊界文案；space-2026.12.21.8 修雲端翻譯整合（見上表），已修待複測；
  space-2026.12.21.10 B站 AI 翻譯卡片常駐／雲端設定移出進階折疊／
  範本讀回驗證・分項測試・測試一句／Bilibili 禁止轉載明示＋官方頁面
  播放（實驗）＋搜尋標記，無法改 iframe UA、伺服器代理不做（需偽造
  身分），待真機複測。

## 正式版門檻（目前皆 prerelease，待使用者確認）

目前六版皆為 prerelease／preview／unsigned／未公證／XPI 未簽章，
**尚未切正式版**。切正式版前待使用者確認，至少包含：Android 正式
keystore（現 debug 簽章，安裝需解除安裝舊版）、各版真機／真瀏覽器／
Mac 複測通過、iOS 簽章（Apple Developer／TestFlight，現 unsigned 不能
裝真 iPhone）、macOS 公證（現未公證）、插件 AMO 簽章（現 XPI 未簽章）。
使用者未確認前不切正式版、不刪既有 Release。
