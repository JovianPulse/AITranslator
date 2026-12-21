# 愛翻譯（AI 翻譯）AITranslator

即時翻譯直播影片並生成指定語言字幕（預設繁體中文）的跨平台專案。
貼上直播連結或搜尋直播，播放同時辨識語音、翻譯、字幕疊加顯示。

## 六版規劃（feature 矩陣見 docs/FEATURES.md，已知 issue 見 docs/ISSUES.md）

| 版本 | 目錄 | 狀態 |
|---|---|---|
| Android App | `apps/android/` | [v1.6.23 prerelease](https://github.com/JovianPulse/AITranslator/releases/tag/android-v1.6.23)（debug 簽章、split ABI、versionCode 431–434，解除安裝舊版、設定與模型重置；本輪五件：①一鍵本地模型自我測試（內建 CC0 合成日文/中文已知答案音，依目前 SenseVoice/Moonshine/Zipformer 檢查下載就緒→載入辨識對照→目前引擎翻繁中，逐步狀態/耗時/白話判定，免麥克風可取消）；②全螢幕翻面（橫向兩方向切換、記住方向、退出還原，字幕/聊天疊加保留不重載）；③影片留言讀取＋翻譯（YouTube 自寫 Innertube continuation、Bilibili 公開評論介面，作者/時間/按讚/置頂、熱門/最新、載入更多、回覆串，原文＋繁中譯文切換，批次快取去重，Twitch 明示不適用）；④Google/Twitch 登入按鈕沒反應修復（根因：失敗只寫進階設定隱藏狀態、Twitch 按下無即時回饋、Google 重複按撞 loopback 埠占用；改即時 toast/狀態/對話框、未填 Client ID 開 7/5 步精靈、格式錯白話、進行中可重開/取消、失敗重試、成功顯示帳號與登出）；⑤Bilibili QR 掃碼登入（passport 非官方文件端點明示，180 秒倒數/過期重新產生/poll 四狀態，同機跳 App/存相簿/另一裝置三路，session Keystore AES-GCM 加密存本機不匯出不 log、只送 bilibili.com、登出清除，官方 CC/AI 字幕軌、留言/彈幕預覽確認發言、帳號顯示）。建置/單元測試與真連線格式驗證，待真機複測，正式 keystore 待複測全過才產生）；v1.6.22（雲端翻譯設定與頁面入口一致性小幅調整：②文字翻譯直接顯示「B站 AI 翻譯（Index-Translate，免費免金鑰）」卡片＋啟用/停用/連線測試/目前引擎、播放器附近目前翻譯引擎＋切換入口、版號可見；範本套用/停用/切換寫入後讀回驗證失敗明示、停用還原套用前設定；Index 請求含 /models 帶瀏覽器 UA＋Referer/Origin、412 白話退回不重試；全中文 prompt＋簡體/粵語殘留把關＋繁體台灣後處理。沙盒實打 Index 各路徑 200 約 0.9–1.4 秒繁體，待真機複測，v1.6.21 登入/全螢幕/延遲修正未改一併複測）；v1.6.21（本輪三實測問題已修待真機複測：Bilibili 官方頁登入提示自動關閉（記住偏好／可切顯示手動登入，不讀傳 Cookie、不代登入）＋嵌入／官方頁播放方式切換（嵌入內提示跨來源無法自動關閉為已知限制，後路切官方頁）、我方全螢幕網頁全屏鋪滿＋字幕疊加＋返回鍵、翻譯延遲優化（斷句停頓不重複計時、partial 先行快速譯文、快取、精修 6 句／3 秒、管線各段耗時診斷）；61 單元測試＋assembleRelease＋分 ABI CI 通過）；v1.6.20（前輪五項已修：下載提示分①辨識②翻譯、雲端翻譯不需下載、雲端 STT 免本地模型；停頓約 0.8 秒／最大約 7 秒斷句合併 partial 上下文；Index 繁體台灣 prompt＋簡轉繁後處理＋殘留偵測；字尾不強制句點；Bilibili 播放前狀態判定、官方嵌入參數、禁止轉載改載官方頁面＋桌面 UA 相容僅限 Bilibili、不可播明示停管線防幻覺，待真機實測）：Bilibili 影片/直播/番劇搜尋（自寫 WBI）＋官方播放器＋彈幕開關＋官方字幕需登入明示、無軌內部音訊 ASR；Index-Translate 一鍵範本（免金鑰、非預設）＋雙軌精修字幕＋搜尋結果翻譯＋直播彈幕唯讀翻譯/發言草稿語氣；v1.6.18：圖文 OCR 新增 PP-OCRv6 small 進階離線選項（ML Kit 維持預設；PP-OCRv6 模型約 30MB 不進 APK，選用先顯示大小/官方來源/Apache-2.0 授權，確認後下載，進度/取消/刪除/空間檢查/逐檔 SHA-256，失敗退回 ML Kit；支援繁簡中文/英文/日文/拉丁字母，韓文等不支援語系自動退回 ML Kit 並明示；診斷顯示實際引擎/耗時/行數/信心；ORT 原生庫與 sherpa-onnx 共用）；v1.6.17：修圖文翻譯誤導（畫面／截圖／文字頁不再顯示語音模型推薦卡/下載按鈕/音量診斷，圖文走 ML Kit OCR 或雲端視覺＋翻譯、不用語音模型，頁面明寫流程；進階設定語音引擎與 STT 區標示只供影片／對話／語音）；v1.6.16：修開啟 App 跳出「字幕背景：淡，位置：下方」Toast（還原偏好誤觸提示，改只套用樣式不彈窗，按字幕背景/位置按鈕才提示）；v1.6.15：Twitch 搜尋修正（searchFor 被 integrity 擋下，免金鑰改公開目錄：精確頻道/分類＋熱門與各語言目錄首頁過濾，非全站搜尋明講；搜尋頁直接給 Twitch 官方登入引導 5 步，登入後共用 token 走 Helix 完整搜尋）；v1.6.14：翻譯字幕可隱藏（播放器左上「字幕：開/關」＋字幕樣式列同步、全螢幕可切、記住偏好、聊天疊加不受影響）＋頁面順序重排（播放器移到連結正下方、開始/字幕控制緊鄰播放器、聊天在播放器下、搜尋預設收合且播放後自動收合捲到播放器、結果緊湊）；v1.6.13：App 免金鑰搜尋（YouTube＋Twitch、只看直播預設開、排序/下一頁/歷史、點結果播放連聊天）＋全螢幕聊天疊加；v1.6.12：聊天重播（已結束直播/首播存檔跟隨播放進度或全部載入瀏覽）＋聊天介面改善＋字幕預覽重疊修正＋發言三條路（免登入複製貼上為主要方式、自建 Client ID 登入逐步引導精靈）；v1.6.11：分 ABI 四包（arm64-v8a 一般手機／armeabi-v7a 舊 32 位元／x86_64・x86 模擬器，取代 v1.6.10 通用單包 98,551,358 bytes）＋修 YouTube 聊天讀不到（貼連結自動連、分享格式、雙路徑重試、狀態診斷）＋登入發聊天訊息（Google/Twitch 官方 OAuth，自建 Client ID）；v1.6.10：通用版 APK；v1.6.9：YouTube＋Twitch 公開直播聊天室翻譯（免登入免金鑰，見下方專節）；v1.6.8：對話／語音／畫面・截圖・文字翻譯不用直播連結（進入不顯示連結欄位／播放器／貼連結步驟，語音啟動不再被「先貼上直播連結」擋下）；v1.6.7：本地/雲端模型設定優化（供應商範本、辨識/翻譯/OCR 分開模型、GET /models 清單、逾時/重試/溫度/串流、備援順序、分項連線測試、用量估算、設定匯出入不含金鑰、恢復預設）＋四大功能入口（影片即時翻譯→對話翻譯→語音翻譯→畫面・截圖・文字翻譯 OCR）＋直觀三步流程（貼連結→開始翻譯→看字幕）、推薦模型一鍵下載、進階設定收合；三模式（內部音訊／麥克風／本地後端串流）＋CPU ONNX 辨識（SenseVoice 預設・Moonshine Base JA・Streaming Zipformer 八語）＋ML Kit 翻譯＋硬體檢測建議 |
| Windows 本地版 | `apps/windows/` | [v1.6.17 preview](https://github.com/JovianPulse/AITranslator/releases/tag/windows-v1.6.17)（一鍵本地模型自我測試：已知答案測試音走就緒檢查→辨識對照判定→翻譯繁中把關，未就緒/翻譯未設定明示引導不判模型故障；雲端 Index 檢查真連線繁體無殘留；全螢幕翻面兩方向；YouTube/Bilibili 留言讀取＋翻譯＋插件代理端點 /api/extension/comments；Bilibili QR 掃碼登入 DPAPI 存 session、官方字幕/留言彈幕發言預覽確認、非官方端點明示；登入入口無死按鈕；343 測試＋沙盒真連線，Windows 真機/真帳號掃碼待實測）；v1.6.16 preview（對話對方語音同型查證：本地 SenseVoice 走原生 sherpa-onnx 不手組 ONNX tensor、空間版 int64/int32 型別錯誤不成立，官方模型已知答案音實跑中/日/英/韓/粵皆成功；修正 SenseVoice 漏粵語/zh、whisper.cpp 漏傳 -l 語言、Breeze 對日文無退路——辨識失敗自動退已就緒引擎並明示實際引擎、錯誤白話化診斷收合；314 測試全過，Windows 真機待實測）；v1.6.15 preview（全螢幕有感：按鈕移入播放器控制列＋頁內放大直接按鈕＋即時狀態列、iframe 無全螢幕權限取捨講清；嵌入可播同頁 AI 語音翻譯：本頁播放開喇叭→麥克風聽喇叭辨識翻譯、字幕疊播放器與大字幕、無 WASAPI 不要戴耳機、引擎/下載誠實顯示、開始翻譯失敗就地導向；303 測試全過，Windows 真機待實測）；v1.6.14 preview（官方開啟＋麥克風字幕：禁止轉載/不可嵌入時官方頁播放開喇叭→回本頁開始聆聽→麥克風聽聲音出大字幕；無 WASAPI 系統音訊、實際來源瀏覽器麥克風、不要戴耳機；沿用①STT②翻譯含已啟用 B站 AI 翻譯、斷句/繁體/句尾規則、無聲不送辨識；297 測試全過，Windows 真機待實測）；v1.6.13 preview（Bilibili 嵌入播放器被覆寫 bug 已修待真機：loadPlayer 後段 else 覆寫官方嵌入 iframe/禁止轉載說明，改 Bilibili 分支完整處理；搜尋結果分批查證標示禁止轉載/可嵌入；view 失敗 pagelist 補 cid、參數不完整明示；286 測試全過，Windows 真機待實測）；v1.6.12 preview（全螢幕防卡住已修待真機：查證空間版同型問題，我方按鈕 2.5 秒逾時/防連按/進入退出驗證/全螢幕內退出按鈕/Esc 還原聊天疊加、拒絕降級頁內放大（播放不中斷、字幕聊天保留、明示非系統全螢幕）；iframe 維持刻意不給 fullscreen（播放器內全螢幕會讓疊加留在 iframe 外，我方全螢幕不需要 iframe 權限）；280 測試全過，Edge/Chrome/Firefox 真瀏覽器與 Windows 真機待實測）；v1.6.11 preview：B站 AI 翻譯與雲端翻譯設定修正已修待真機：設定頁②文字翻譯 B站 AI 翻譯卡片＋影片頁目前引擎入口、六種範本原子套用讀回驗證、啟用設主要引擎/停用退回、Index 全路徑瀏覽器 UA＋Referer/Origin、412 白話不重試、全中文 prompt＋簡體/粵語把關＋實時→即時、端點正規化/舊模型不殘留/模型未確認明示；275 測試＋沙盒真連線實打各路徑通過，使用者尚未測試 Windows 真機）；v1.6.10 preview：本頁全螢幕字幕聊天疊加、Bilibili 登入提示說明、延遲診斷誠實標示；v1.6.9 preview：前輪五項已修（下載提示分①辨識②翻譯、停頓約 0.8 秒／最大約 7 秒斷句合併 partial 上下文、Index 繁體台灣 prompt＋簡轉繁＋殘留偵測、移除字尾強制句點、Bilibili 嵌入狀態判定／官方格式／幻覺把關）；v1.6.7 preview：Bilibili 搜尋/官方播放器/官方字幕檢查/本地 ASR＋Index-Translate 一鍵範本＋插件代理＋雙軌精修＋搜尋結果翻譯＋直播彈幕翻譯/發言草稿；v1.6.2：同步 Android v1.6.14（字幕隱藏開關播放器左上＋下方同步、記住偏好、本頁全螢幕可切、聊天不受影響，YouTube iframe 全螢幕無法疊加明講；順序重排連結→播放器首屏→開始/字幕控制→聊天→搜尋預設收合；觸控≥48px/橫向並排/大螢幕限寬）；v1.6.1：同步 Android v1.6.12/v1.6.13（聊天重播三狀態/跟隨 seek、聊天介面改善、發言複製兩路＋登入未內建明講、免金鑰搜尋下一頁、全螢幕聊天疊加）；v1.6.0 YouTube＋Twitch 公開直播聊天室翻譯；v1.5.0 四入口、本地/雲端模型設定、yt-dlp/ffmpeg 抓串流 |
| 瀏覽器插件 | `apps/extension/` | [v0.7.6](https://github.com/JovianPulse/AITranslator/releases/tag/extension-v0.7.6)（XPI 未簽章，zip／xpi 各 152,201 bytes；影片留言讀取＋翻譯：YouTube／Bilibili 留言 DOM 主路徑捲動補翻、Innertube／B站公開評論經 Windows 本地代理備援、留言關閉明示、Twitch 不適用；登入死按鈕修正＋Bilibili QR 掃碼登入（先偵測已登入、180 秒、session 本機遮罩不匯出、非官方文件端點明示）；fixture 測試 CI 通過，待真瀏覽器）；v0.7.4：前輪五項已修（下載提示分①②、斷句停頓／合併／partial／上下文、Index 繁體台灣、移除字尾強制句點、Bilibili 嵌入判定／官方格式／幻覺把關）；v0.7.2：Bilibili 頁面字幕 DOM/captureStream＋popup 搜尋＋Index-Translate 範本（經 Windows 本地版代理）＋雙軌精修＋搜尋結果翻譯＋彈幕/發言草稿（XPI 未簽章）；v0.4.0：YouTube＋Twitch 公開直播聊天室翻譯；頁面字幕/captureStream 切塊送後端；本地/雲端模型設定優化（XPI 未簽章） |
| iOS 原型 | `apps/ios/` | [v0.4.4 unsigned](https://github.com/JovianPulse/AITranslator/releases/tag/ios-v0.4.4)（IPA 666,213 bytes，不能裝真 iPhone；本輪已修：App 內全螢幕＋旋轉不重載、Bilibili 登入導向攔截提示卡、延遲診斷、舊譯文不覆蓋新句；CI 模擬器通過）；v0.4.3 unsigned：前輪五項已修（下載提示分①②、斷句停頓／合併／partial／上下文、Index 繁體台灣、移除字尾強制句點、Bilibili 嵌入判定／官方格式／幻覺把關；行動 UA mbplayer 與桌面 UA 取捨待真機／使用者決定）；v0.4.1（未簽章）：Bilibili 搜尋/官方播放器/彈幕開關/ReplayKit 字幕路徑＋Index-Translate 一鍵範本＋雙軌精修＋搜尋結果翻譯＋直播彈幕唯讀/發言草稿；v0.2.2（未簽章 IPA＋模擬器包 prerelease，無法直接裝真 iPhone，需 Apple Developer 簽章／TestFlight；未真機實測、無內部音訊）：同步 Android v1.6.15（Twitch 搜尋兩層：未登入免金鑰公開目錄精確頻道/分類＋熱門與中/日/英/韓目錄首頁過濾、非全站明講零結果誠實；官方登入共用 token 走 Helix 完整搜尋，搜尋頁直接給登入引導 5 步）；v0.2.1 同步 Android v1.6.14（字幕開關播放器左上＋控制列同步、記住偏好、聊天不受影響，WKWebView 系統全螢幕無法疊加/切換明講；順序連結→播放器首屏→控制列→聊天→搜尋預設收合；觸控≥44pt/iPad 限寬）；v0.2.0 同步 Android v1.6.12 聊天重播三狀態（直播中／存檔重播跟隨進度 seek／一般影片無聊天室）＋聊天介面改善＋發言三條路（免登入複製貼上為主要方式、自建 Client ID 登入逐步引導，Google 用 iOS 類型用戶端）＋v1.6.13 免金鑰搜尋（YouTube＋Twitch、只看直播預設開、排序／下一頁／歷史）＋橫向聊天疊加（WKWebView 系統全螢幕無法疊加，橫向 App 內畫面替代）；無 Android 內部音訊擷取、無 ReplayKit，字幕靠官方字幕／聊天／麥克風／Windows 本地版；v0.1.0：四入口 SwiftUI 原型（WKWebView 官方嵌入、公開聊天翻譯、Apple Speech、Vision OCR） |
| Muse 空間版 | Muse 空間（原始碼不在 repo） | space-2026.12.21.20 修影片／對話閃退（裝置模型全頁單例不疊加、一次只常駐一份大模型、測速依序載入、手機自動模式只用 CPU；下載單一緩衝尖峰約 720MB→239MB、推論後釋放 tensor、切塊佇列背壓、快取字幕上限、背景輪詢降頻；首次載入大模型記憶體確認、輕量路徑優先；閃退重開顯示最後動作診斷橫幅並恢復頁面／連結／對話紀錄、不自動重啟辨識；伺服器資料 integrity ok、設定未損壞、資料保留；探針驗證更新紀錄／對話／重載恢復／放大／設定，沙盒無法重現真機回收、已修待真機複測）；space-2026.12.21.18 修頁內放大旋轉偏右（fixed 滿版＋絕對定位置中＋直向寬高互換旋轉、橫向滿版不旋轉、控制移入旋轉層不重疊；探針直向 390x844 量測 frame bbox=(0,0,390,844) 中心對齊、橫向規則驗證；沙盒封外連真播未證明、待使用者真機複測；保留 .17 int32、.16 同頁麥克風、.15 嵌入判定狀態，皆未宣稱真機已確認）；space-2026.12.21.17（修對話翻譯對方日文裝置模型 tensor 型別 bug：SenseVoice 純量輸入 int64→int32、錯誤白話化、自動退路，已修待真機複測）；space-2026.12.21.14（新增「官方開啟＋麥克風字幕」模式：禁止轉載／不可嵌入時提供入口（與「在 Bilibili 開啟觀看」「換可嵌入影片（搜尋）」並列）；三步流程：①官方頁播放並開喇叭（外放）→②回空間按「開始聆聽」→③麥克風辨識＋翻譯字幕。字幕顯示在空間內、非同畫面疊加到官方頁；同手機需在官方頁與空間之間切換（切回空間時官方頁可能被系統暫停，屬已知限制）；電腦播放、手機開空間聆聽效果最好。辨識／翻譯引擎誠實顯示實際使用引擎；無聲音／音量不足不產生字幕、不幻覺；不代理、不抽串流、不繞禁止轉載。探針驗證入口與三步流程；沙盒麥克風被拒時誠實停止並明示、不假裝聆聽；真機（麥克風權限、同手機切換、辨識品質）待複測）；space-2026.12.21.13（B站嵌入三類處理：禁止轉載（搜尋樣本 20 支中 13 支）第一眼顯示不能嵌入＋原因，主按鈕「在 Bilibili 開啟觀看」、次按鈕「換可嵌入影片（搜尋）」直達搜尋並開「只看可嵌入」，不載錯誤頁、不啟動字幕管線，替代路 Android App 官方頁面模式／Windows 本地版；官方頁面實驗降級（手機 UA 302 導向 m.bilibili.com、WebView 未證明能播，移出主按鈕、只留進階實驗明示）；可嵌入參數依官方文件 aid/bvid 二選一、有 cid 不送 p、多P換 cid、番劇 episodeId/seasonId+cid 先確認狀態、直播官方嵌入、autoplay=0 明示點中央播放；未知明示不確定仍試播給退路；搜尋三類徽章＋統計＋只看可嵌入篩選。仍不能嵌入：禁止轉載／刪除・不可見・地區／會員付費番劇。保留 .12 頁內放大、.10 防護。沙盒封鎖外連，實際播放待真機複測，請使用者提供失敗連結對照）；space-2026.12.21.12（空間內版號；全螢幕當機緊急修復：使用者真機回報直接按全螢幕按鈕當機（.11 未經真機驗證）。根因風險：.11 按鈕仍先呼叫系統全螢幕 `requestFullscreen`，逾時與頁內放大降級都在呼叫之後，真機 WebView 呼叫當下當機來不及降級；.10 同一呼叫裸等表現卡住。.12 緊急修復：按鈕改名「放大（含字幕）」、完全不再呼叫系統全螢幕（任何平台／狀態皆然、不用能力偵測重新啟用）、預設頁內放大不重載播放器、字幕／聊天疊加保留、右上角退出、明示非系統全螢幕、防連按與例外就地明示重試。探針進出 3 次正常，沙盒封鎖外連未真播，待使用者真機複測 YouTube 播放中按放大；播放器自身全螢幕屬官方行為、看不到字幕疊加）；space-2026.12.21.10（本次變更：B站 AI 翻譯（Index-Translate）卡片常駐設定頁②文字翻譯區與影片頁播放器下方、雲端設定移出進階折疊、範本讀回驗證／分項測試／測試一句、Bilibili 禁止轉載明示＋官方頁面播放（實驗）＋搜尋標記、空間版無法改 iframe UA 與伺服器代理不做（需偽造身分）之限制、待真機複測）；space-2026.12.21.8（雲端翻譯整合修正已修待使用者複測：查證範本從未成功套用（引擎 Muse、雲端欄位空）＋Index 端點 Bilibili WAF 非瀏覽器身分回 412＋英文目標名混入 prompt 輸出粵語書面語；修正為伺服器雲端請求統一瀏覽器 UA＋Referer/Origin、412 不重試白話明示退回 Muse，範本依序寫入＋讀回驗證才宣稱成功、引擎立即保存、Bilibili 影片頁一鍵啟用（只換②文字翻譯、①語音轉文字仍自選、雲端翻譯不需下載），全中文 prompt＋簡體/粵語殘留品質把關（重試後仍不合格退回 Muse）、繁體後處理移除台灣→臺灣／實時→即時；沙盒實打快速字幕/聊天/純文字 Index 回繁體台灣用語約 1.4–2.2 秒、精修對齊、連線測試全 ok、圖文視覺 OCR、Bilibili 禁止轉載明示、未啟用雲端退回 Muse，探針實走一鍵啟用→讀回驗證→日文翻繁體標明引擎；未驗證正式伺服器出口 IP 是否仍被 WAF 412、真機 Bilibili 字幕/彈幕流暢度；Index 非預設、明示送 Bilibili、免金鑰不填假金鑰、不改 STT、金鑰伺服器遮罩）；space-2026.12.21.7（本輪已修待裝置複測：全螢幕（含字幕）容器全螢幕、Bilibili 登入提示說明、翻譯延遲診斷補齊、設定邊界文案修正；探針實走全螢幕同框／登入說明／診斷數字）；space-2026.12.21.6：前輪五項已修（下載提示分①②、斷句停頓約 0.8 秒／最大約 7 秒／等待最多約 2.6 秒、Index 繁體台灣、移除字尾強制句點、Bilibili 嵌入判定／官方格式／幻覺把關）；space-2026.12.21.2：Bilibili 搜尋（伺服器 WBI 代理）/官方嵌入/官方字幕需登入明示＋Index-Translate 一鍵範本（伺服器代連）＋雙軌精修＋搜尋結果翻譯＋彈幕面板/發言草稿；沙盒無法擷取嵌入播放器音訊 |
| macOS 版 | `apps/macos/` | [v0.1.5 universal 未公證](https://github.com/JovianPulse/AITranslator/releases/tag/macos-v0.1.5)（DMG 1,541,258 bytes；雲端翻譯設定一致性修正待 Mac 實測：設定②直接顯示「B站 AI 翻譯（Index-Translate，免費免金鑰）」卡片啟用/停用＋目前引擎、影片頁引擎列與切換、版號可見、範本/引擎/Keychain 保存讀回驗證失敗明示、供應商範本與進階收合、WAF 瀏覽器 UA＋Referer/Origin 與 412 白話退回、全中文 prompt 簡體/粵語把關與台灣不誤轉臺灣、模型清單與連線分項測試；CI 通過，未真機實測）；v0.1.4（未公證）：聊天重播跟隨接上、番劇選集／多 P 選單、字幕浮動視窗全螢幕可見、登入攔截提示卡、Google client type 說明與登入錯誤／裝置代碼顯示修正、延遲診斷；CI 通過）；v0.1.3（未公證）：前輪五項已修（下載提示分①②、斷句停頓／合併／partial／上下文、Index 繁體台灣、移除字尾強制句點、Bilibili 嵌入判定／官方格式／幻覺把關）；v0.1.1（ad-hoc 簽章、未公證，universal arm64+x86_64 DMG＋app.zip，macOS 13+）：原生 SwiftUI 四入口＋側邊欄/選單列、Bilibili/YouTube/Twitch 官方嵌入播放與搜尋、聊天/彈幕翻譯、ScreenCaptureKit 系統音訊字幕、Index-Translate 一鍵範本＋雙軌精修/搜尋結果翻譯/發言草稿、Vision OCR 與全螢幕擷取；CI 建置＋單元測試，未真機實測 |
| 共用規格 | （尚未建立 `shared/`） | 待上傳：診斷欄位、字幕格式、簡繁對照 |

各版共用規格、原生實作；版本以 tag 前綴區分（如 `android-v1.6.21`、
`windows-v1.6.17`、`extension-v0.7.6`、`ios-v0.4.4`、`macos-v0.1.5`；
Space 版號 `space-2026.12.21.20` 在空間內顯示，原始碼不在 repo）。
成品位置：上表各版連結即 GitHub Release（Space 除外）。

**目前六版皆為 prerelease／preview／unsigned／未公證／XPI 未簽章，
非正式版。** 正式版待使用者確認，門檻至少包含：Android 正式
keystore（現 debug 簽章，安裝需解除安裝舊版、設定與模型重置）、
各版真機／裝置／真瀏覽器／Mac 複測通過、iOS 簽章（Apple Developer／
TestFlight，現 unsigned 不能裝真 iPhone）、macOS 公證（現未公證）、
插件 AMO 簽章（現 XPI 未簽章）。使用者未確認前不切正式版、
不刪既有 Release。已知限制：Bilibili 嵌入播放器內的登入提示屬
跨來源內容、無法自動關閉，後路是切換官方頁播放（Android 官方頁
提示可自動關閉）；六版皆不讀傳 Cookie、不代登入。

## Android 建置

需求：JDK 17、Android SDK 34（v1.6.3 起無自有原生碼，不需 NDK/CMake）。

```bash
cd apps/android && ./gradlew assembleRelease
```

## Android 免金鑰搜尋與全螢幕聊天疊加（v1.6.13）

- **免金鑰搜尋**（影片入口「🔍 搜尋直播（免金鑰）」，可收合）：
  YouTube＋Twitch 關鍵字搜尋，自寫最小 Innertube search 解析
  （`SearchCore`，不碰 GPL/NewPipeExtractor）。只看直播預設開
  （YouTube `sp=EgJAAQ==` 直播篩選）、排序（相關性／收看・觀看人數／
  最新直播優先）、下一頁（Innertube continuation）、搜尋歷史
  （最近 10 筆點按重搜、可清除），點結果直接載入播放並連聊天
  （直播連即時聊天、存檔連聊天重播）。
  - YouTube 備援：搜尋進階設定可填自己的 YouTube Data API 金鑰
    （選填、遮罩保存、不進匯出），免金鑰失效/被擋時自動改官方 API；
    也可按「開平台搜尋」跳 YouTube 搜尋頁。
  - Twitch：已完成登入設定（自建 Client ID＋device code 登入，
    scope 只 `user:write:chat`，搜尋不需額外 scope）走官方 Helix
    `search/channels`（live_only＋分頁），搜尋共用登入 token。
    未登入免金鑰備援：`searchFor` 已被 integrity check 擋下
    （真機實測），改公開目錄 GraphQL（精確頻道/分類＋熱門與
    中/日/英/韓目錄首頁關鍵字過濾，非全站搜尋、來源明講）；
    搜尋頁直接有「Twitch 官方登入搜尋（逐步引導 5 步）」入口。
  - 失效/被擋一律白話明講原因與下一步，不產生假結果。
- **全螢幕聊天疊加**：橫向全螢幕右側半透明聊天疊加層（最近 8 則，
  作者＋譯文，只看譯文沿用），聊天顯示設定可開關、調透明度
  （淡/中/深）與字體大小；疊加層不可點不攔截觸控、不擋播放器控制，
  字幕縮到左側 56% 寬與聊天疊加不重疊，退出全螢幕還原。

真連線驗證（2026-12-20 沙盒以 App 相同 headers 請求）：
YouTube 搜尋「新聞 直播」只看直播 20/20 直播徽章、下一頁
Innertube continuation 再取得 20 則；「lofi music」只看直播 20/20、
未篩選 19 則含 5 直播。Twitch 免金鑰 GraphQL 在沙盒被
integrity check 擋下（`IntegrityCheckFailed`），已依設計明講並備援，
解析以 fixture 單元測試覆蓋；Helix 官方搜尋需使用者 Client ID＋登入
真機驗證。全螢幕疊加手感（觸控/遮擋/字體）待紅米實測。

分 ABI 四包：一般手機 **arm64-v8a**、舊 32 位元 **armeabi-v7a**、
模擬器 **x86_64**（舊 x86）。資產
`AITranslator-android-v1.6.13-<abi>.apk`，versionCode
331／332／333／334。debug 簽章測試版（prerelease，簽章不急、
正式 keystore 延後），安裝前先解除安裝舊版，設定與模型會重設。

## Android 聊天重播、介面改善與發言三條路（v1.6.12）

真機回報非直播影片未顯示 YouTube 聊天、已結束直播只顯示「只剩聊天重播」
叫使用者換直播。本版支援聊天重播並改善聊天介面：

- **三種狀態明示**：狀態列與面板標題分清「直播中聊天」「直播存檔・
  聊天重播」「此影片沒有聊天室」（一般影片不顯示等待/0 則誤導，
  面板自動縮小只顯示說明，可收合不佔版面）。
- **聊天重播真的載入**：已結束直播/首播存檔走 Innertube
  `live_chat/get_live_chat_replay` continuation 逐頁載入，
  `replayChatItemAction` 的 `videoOffsetTimeMsec` 對齊影片時間。
  預設「跟隨播放進度」：訊息依播放器 currentTime 同步出現，
  seek 跳到對應位置（已載入範圍外用 playerSeek continuation 跳抓）；
  尚未播放時先顯示開頭訊息不空白。也可切「全部載入瀏覽」逐頁載入
  捲動看（底部按鈕載入更多）。翻譯沿用智慧預設：已是目標語言只顯示
  原文、刷屏合併 ×N、熱門以影片時間軸密度抽樣並顯示丟棄數、
  Super Chat/會員/版主/置頂優先、雙行或只看譯文。
- **聊天介面**：作者/時間（直播時鐘或重播影片時間戳）/原文/譯文
  層次分明，語系標籤小字，重要訊息暖色底＋邊框區分；預設自動跟隨
  最新，上滑看舊訊息暫停跟隨並出現「回最新（N 則新訊息）」；
  暫停/繼續、只看譯文、聊天字體大小、面板高度（小/中/大）與收合；
  控制列分組，翻譯模式/語系/字體/高度收進「聊天顯示設定」，
  手機寬度不擠、觸控目標 ≥48dp。翻譯中先顯示原文＋「翻譯中…」，
  譯文到達再補；失敗點該則訊息重試。無訊息不留大片空白黑框。
  全螢幕明示聊天不在全螢幕內（字幕跟著放大），退出全螢幕看聊天。
- **字幕預覽重疊截斷修正**：舞台高度依螢幕寬 16:9（舊固定 240dp
  留黑邊）、預覽文案縮短、字體越大字幕行數與字數上限越少、
  上方字幕避開全螢幕按鈕、退出全螢幕還原字幕上/下位置。

### 發言三條路

1. **免登入複製貼上（未設定時主要方式）**：輸入中文（可勾先翻譯成
   直播語言）→「複製譯文」或「複製並開啟官方 App」（深連結開該直播：
   YouTube `vnd.youtube://…watch?v=<id>`、Twitch `twitch://stream/<頻道>`，
   官方 App 未安裝/失敗退回瀏覽器）→在官方 App 聊天室貼上送出。
   未設定 Client ID 時主按鈕就是「複製並開啟 App」。
2. **自建 Client ID 登入直接發言（進階）**：免費做一次，App 內有
   逐步引導精靈（發言框旁「進階：設定登入直接發言」或進階設定區），
   Google 與 Twitch 分開，一步一畫面、白話、每步有開啟主控台按鈕與
   要填的值一鍵複製、完成打勾、中途關閉下次接續，最後登入＋測試連線。
   不內建共用 Client ID（會被濫用/配額共用/可能被封鎖），
   未設定不假裝已登入。步驟概要見下。
3. **電腦插件頁面發言**：瀏覽器插件在 YouTube/Twitch 頁面發言。

#### 引導精靈步驟（Google／YouTube，7 步，約 5～10 分鐘）

| 步 | 做什麼 | 要填的值（精靈內一鍵複製） |
|---|---|---|
| 1 | 先講清楚為什麼要自己設定（免費、不用信用卡） | — |
| 2 | Google Cloud Console 建立專案 | 專案名稱 `AITranslator Chat` |
| 3 | 啟用 YouTube Data API v3 | — |
| 4 | OAuth 同意畫面：外部、填名稱/信箱、**加入自己為測試使用者** | 應用程式名稱 `愛翻譯聊天發言`；scope 核對 `https://www.googleapis.com/auth/youtube.force-ssl` |
| 5 | 憑證→建立 OAuth 用戶端 ID，類型選**桌面應用程式** | 用戶端名稱 `愛翻譯聊天發言`；redirect 核對 `http://127.0.0.1:8765/oauth2callback`（桌面類型不用填） |
| 6 | Client ID＋Secret 貼回精靈欄位儲存（Secret 加密保存遮罩） | ID 以 `.apps.googleusercontent.com` 結尾 |
| 7 | 登入（瀏覽器授權）＋測試連線（tokeninfo 驗權限，不耗發言配額） | — |

#### 引導精靈步驟（Twitch，5 步，約 3 分鐘）

| 步 | 做什麼 | 要填的值（精靈內一鍵複製） |
|---|---|---|
| 1 | 先講清楚為什麼要自己設定（免費、免 secret） | — |
| 2 | dev.twitch.tv/console 註冊應用程式 | 名稱 `愛翻譯聊天發言`（被占用加數字）；OAuth 重新導向 URL `http://localhost`；類別 Chat Bot |
| 3 | 複製 Client ID（不產生 secret） | scope 核對 `user:write:chat` |
| 4 | Client ID 貼回精靈欄位儲存 | 約 30 個英數字 |
| 5 | 登入（device code 到 twitch.tv/activate）＋測試連線（validate 驗登入） | — |

真連線驗證（2026-12-20 沙盒以 App 相同 headers/body 請求）：
直播中 Al Jazeera English（`gCNeDWCI0vo`）get_live_chat 77 則、
三立新聞 24 小時直播（`yeYC0mbSIOo`）77 則；已結束歌回存檔
（`tS-wyFWtbd0`，isReplay=true）get_live_chat_replay 首頁 58 actions
（offset 0～953 秒）、逐頁 offset 遞增、playerSeek 跳 60 分鐘
回傳 offset 40～74 分鐘窗；一般影片（`dQw4w9WgXcQ`）無
liveChatRenderer 判無聊天室。單元測試覆蓋 replay 解析/offset、
三狀態判定、seek 對齊。紅米真機手感（跟隨/seek/鍵盤/深連結）待實測。

分 ABI 四包：一般手機選 **arm64-v8a**（含紅米 Note 10 5G）、
舊 32 位元選 **armeabi-v7a**、模擬器選 **x86_64**（舊模擬器 x86）。
資產命名 `AITranslator-android-v1.6.12-<abi>.apk`，versionCode
321／322／323／324。debug 簽章測試版（prerelease），
安裝前先解除安裝舊版，設定與已下載模型會重設。

## Android 聊天室翻譯與登入發言（v1.6.11）

v1.6.11 修真機回報「YouTube 聊天讀不到」：貼上／輸入／最近連結即自動連
聊天（不需先按播放或開始字幕翻譯；舊版只在按播放時啟動）；連結擷取支援
`watch?si=…&v=…` 等分享格式（舊版 v 必須是第一個參數）；連線改觀看頁＋
首頁/`/next` 雙路徑、失敗自動重試（舊版單一路徑失敗即結束）；狀態顯示
輪詢次數／最近回應則數，0 則顯示原因（等待訊息／聊天關閉／會員限定／
連線失敗與下一步）不空白。

登入發言（App 版先行）：聊天面板有發言框，可直接送出，或勾「先翻譯成
直播語言預覽」輸入中文→譯文預覽→確認送出。登入走官方 OAuth、不用
WebView 登入，憑證需自建（免費），填在進階設定「聊天登入發言」：

- **Google/YouTube**：Google Cloud Console 建專案→啟用 YouTube Data
  API v3→OAuth 同意畫面（外部，加入自己的測試使用者）→憑證→建立 OAuth
  用戶端 ID（類型「桌面應用程式」）→填 Client ID＋Client Secret。
  登入開系統瀏覽器授權，redirect 為本機
  `http://127.0.0.1:8765/oauth2callback`（桌面類型自動允許 loopback，
  不用在主控台填 redirect URI）。scope 只取 `youtube.force-ssl`，
  發言走官方 `liveChatMessages.insert`（先以 `videos.list` 取
  `activeLiveChatId`）。注意 Data API 有每日配額，發言與查詢都耗配額。
- **Twitch**：dev.twitch.tv/console 建應用程式→填 Client ID（免
  secret、免 redirect URI）。登入用官方 device code flow：App 顯示
  代碼並開啟 twitch.tv/activate，輸入代碼授權。scope 只取
  `user:write:chat`，發言走 Helix Send Chat Message。
- 未填 Client ID 不能登入發言，介面明示、不假裝已登入。token 以
  Android Keystore 加密保存、遮罩顯示、登出清除，不進設定匯出/repo。
  失敗顯示原因（配額／權限／慢速模式／會員限定等）與下一步。
- 真帳號登入與真發言待填 Client ID 後真機實測，尚未驗證。

分 ABI 下載（v1.6.11 起，不再發通用單包）：一般手機選 **arm64-v8a**
（含紅米 Note 10 5G）、舊 32 位元手機選 **armeabi-v7a**、電腦模擬器選
**x86_64**（舊模擬器 x86）。資產命名
`AITranslator-android-v<版本>-<abi>.apk`（v1.6.12 為
321／322／323／324），CI 解包驗證每包只含對應 ABI 的 .so。

## Android 聊天室翻譯（v1.6.9）

影片翻譯入口貼 YouTube／Twitch 公開直播連結播放後，播放器下方聊天面板
自動辨識平台並連公開聊天（面板右上開關可關，預設開）：

- **YouTube**：自寫最小 Innertube 解析（`/next` 取 continuation 後輪詢
  `get_live_chat`，解析 `addChatItemAction` 作者／訊息 runs／表情），
  不引入 NewPipeExtractor 或任何 GPL 程式碼。
- **Twitch**：匿名 IRC 唯讀（TLS 連 `irc.chat.twitch.tv:6697`，
  `justinfan`＋隨機數，處理 PING/PONG、JOIN、PRIVMSG 與 tags 徽章），
  頻道名由 `twitch.tv/<channel>` 連結取得。
- 公開聊天免登入、免金鑰。會員限定／私人／聊天已關閉讀不到，
  面板會白話說明原因與下一步；不繞過登入／地區／年齡限制，
  不產生假訊息。已結束直播/首播存檔 v1.6.12 起支援聊天重播
  （見上方專節）。HLS／其他網站沒有公開聊天室，面板會明示不支援。
- 四版統一預設：每則先偵測語系，已是目標語言（預設繁體中文）只顯示
  原文、其他語系才翻（簡體中文轉繁體）；設定可改「全翻（熱門也不
  抽樣）」或「只翻選定語系」。純表情／純連結／純數字／重複刷屏不送
  翻譯，重複合併計數（×N），同句短時間重複用翻譯快取；表情符號、
  連結與 @提及保留原文不翻。
- 冷門台全翻；熱門台（>40 則/分鐘）抽樣只翻最新並顯示丟棄數，佇列
  上限 40。Super Chat／Super Sticker／會員／置頂／版主／頻道主／
  Twitch 訂閱者・VIP（解析得到標記時）優先、永遠翻譯、不抽樣丟棄。
- 顯示原文＋譯文雙行、譯文標語系小標籤（如 `[日文]`），可暫停、
  可切只看譯文；狀態顯示聊天來源／連線狀態／每分鐘訊息數／丟棄數／
  錯誤白話原因與下一步。翻譯沿用既有引擎（ML Kit 預設、雲端已設定
  時沿用影片功能開關），同語系批次合併（雲端一次請求最多 8 則），
  單則失敗顯示原文不卡整體。關鍵字高亮不做。
- 全螢幕時聊天面板不在畫面內（退出全螢幕看聊天），不擋字幕與播放；
  對話／語音／畫面・截圖・文字三入口不顯示聊天面板、不要求直播連結。

實測狀態（v1.6.9）：YouTube 解析已以當下公開直播真連線驗證
（Al Jazeera English、三立新聞 24 小時直播，各取得 60+ 則真實聊天
並正確解析作者／訊息／表情；已結束直播正確判為聊天重播）。
Twitch 匿名 IRC 因建置沙盒直連 TCP 被擋，未能在此真連線，以錄製
fixture 單元測試（`LiveChatTest`，Actions 建置時執行）驗證解析，
真連線待真機實測。真機手感、熱門台節流、會員聊天、全螢幕聊天面板
均待紅米 Note 10 5G 實測，不要宣稱已驗證。

簽章維持 debug 簽章測試版（prerelease，非正式版）：正式 keystore
尚未產生，安裝測試版前請先解除安裝舊版，設定與已下載模型會重設。

## Android 模式與辨識引擎（v1.6.3）

模式分三種，設定頁只顯示目前模式相關選項：

- **內部音訊（推薦）**：擷取本 App 播放聲音，裝置辨識＋ML Kit 翻譯。
- **麥克風**：裝置端辨識（免設定）或後端 STT（自備後端）兩種方式，
  含權限狀態與靈敏度（靜音門檻）。
- **本地後端串流**：Windows 本地版抓串流音訊，手機填位址/token 輪詢字幕。

共用設定（來源/目標語言，預設繁中、雙語、字體）獨立分區。設定頁含
硬體檢測卡：裝置型號、Android 版本、CPU 核心、RAM、可用儲存、
GPU/Vulkan 版本（實際查詢），並給引擎與執行緒建議，可一鍵套用。

v1.6.3 起 Whisper（CPU 與 Vulkan）全部移除：Vulkan 後端僅 whisper.cpp
可用、不能跑 ONNX 模型，且需 Vulkan 1.2、多數裝置驅動不支援
（如紅米 Note 10 5G Mali-G57 僅 1.1）。舊引擎設定依來源語言遷移至支援的引擎（不支援語系明示引導本地後端），
舊 Whisper 模型檔一次性清理。

語系覆蓋（手機端合計約 10 種）：SenseVoice＝中/英/日/韓/粵；
Moonshine Base JA＝僅日文；Streaming Zipformer＝阿/英/印尼/日/俄/泰/越/中。
法/德/西/義/葡等歐洲語系與冷門語系手機端無引擎，請改用本地後端串流
或麥克風後端模式（電腦/自備後端辨識），介面會明示、不假裝支援。原生 whisper.cpp/JNI 與 workflow clone
步驟一併移除，APK 縮小。

### CPU 引擎（sherpa-onnx，Apache-2.0，AAR 經 JitPack）

ONNX 模型不進 APK/repo，由 App 內逐檔下載（釘 Hugging Face revision，
逐檔驗 exact bytes＋SHA-256，可刪除）。

- **SenseVoice（預設）**：SenseVoiceSmall int8（共約 228.4MiB），僅中/英/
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

同影片對照方式：同一支直播/影片，依序切換三個引擎各跑一段，
截圖診斷行（引擎、來源語言、每塊/批辨識 ms、RTF、總延遲、過濾塊數；
Zipformer 另有 partial/final 數與丟幀數）。實際延遲/品質以真機實測為準，
建置通過不代表已驗證。

GitHub Actions（`.github/workflows/android.yml`）：push 到
`apps/android/**` 或手動觸發即建置 APK 並上傳 artifact；
推 `android-v*` tag 時另發 Release 附 APK（缺 signing secrets 時為
debug 簽章 prerelease 測試版並明示，非正式版，安裝前需解除安裝舊版）。

簽章：repo 不含任何 keystore。Actions 若設定 secrets
`ANDROID_KEYSTORE_BASE64`、`ANDROID_KEYSTORE_PASSWORD`、`ANDROID_KEY_ALIAS`、
`ANDROID_KEY_PASSWORD` 則以該金鑰簽 release；未設定時一般 push 用 debug
簽章（僅供測試，無法覆蓋安裝正式版）。

注意：v1.6.10 曾為通用版 APK（含四種 ABI，98,551,358 bytes）；
v1.6.11 起改分 ABI 四包（見上方選包說明），每包只含對應 ABI 的 .so
（ML Kit translate/OCR、sherpa-onnx 三組原生依賴皆提供四種 ABI，
v1.6.10 已解包驗證）。32 位元（armeabi-v7a/x86）與 x86_64
裝置/模擬器實裝尚未真機驗證。

## 目錄分類（monorepo）

```
AITranslator/
  apps/android/      # Android App（v1.6.13）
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


## 設定架構（v1.6.7，方便維護更新）

- 共用設定一份：目標語言、雙語、字體大小/背景/位置（`settings` SharedPreferences）。
- 功能模組設定分開：影片＝模式/辨識引擎/執行緒；語音＝麥克風方式/靈敏度；對話翻譯＝雙語語言對（預設繁中↔日文）/TTS 朗讀開關/對方區旋轉（`convLangA`/`convLangB`/`convTts`/`convRotate`，辨識依語系推薦引擎、翻譯 ML Kit 雙向）；雲端模型＝共用 OpenAI 相容設定（端點/模型/金鑰遮罩只存裝置，`cloudEnabled`＋各功能 `cloud_video/conv/voice/text` 開關，預設本地、失敗退回本地，文字送雲端有費用/延遲/隱私提示）；模型推薦只選一個完全適用、已下載適用優先沿用、下載前確認大小與理由；畫面・截圖・文字＝OCR 引擎（ML Kit 預設依來源語言自動選 script／PP-OCRv6 small 進階離線約 30MB 確認下載／雲端視覺需設定，`ocrEngineIdx` 保存並匯出；舊設定無此鍵時保留舊行為）/翻譯。
- 模型目錄集中管理：ONNX 模型在 `MainActivity.ONNX_PACKS`（名稱、大小、語言、授權、下載檔與 SHA-256、適用引擎）；新增模型只加目錄項目，UI 依目錄產生下載/刪除與推薦，不改 UI 邏輯。ML Kit 翻譯/OCR 模型由 Google Play 服務下載管理。
- 設定版本與遷移：以 `v163WhisperRemoved`、`v163ModeGroups` 等旗標做一次性遷移，舊設定保留；新增設定請加新旗標，不要改舊鍵意義。
- 新增功能步驟：加功能入口按鈕與 section、共用 `translateDevice` 翻譯管線、模型進目錄、README 同步。

### 本地/雲端模型設定（v1.6.7）

- 影片翻譯預設內部音訊（不用麥克風、不搶音訊焦點、不中斷播放）；麥克風只用於語音/對話翻譯，影片功能手動選麥克風會警告干擾播放並建議內部音訊，舊設定停在麥克風會遷移回內部音訊並明示，語音功能留下的麥克風設定不帶進影片。
- 預設本地不變：SenseVoice＋ML Kit，雲端預設關閉。常用開關（啟用雲端、各功能開關、分項測試）在共用區，細節在進階設定收合區，變更自動套用。
- 供應商範本只填位址：OpenAI 相容通用 `https://api.openai.com/v1`、OpenRouter `https://openrouter.ai/api/v1`、Ollama `http://192.168.1.10:11434/v1`、LM Studio `http://192.168.1.10:1234/v1`（後兩者 IP 須改成自己電腦區網 IP，手機 localhost 是手機自己；本地端點免金鑰）。
- 辨識 STT／翻譯／OCR 視覺三組端點/模型/金鑰分開（OCR 端點/金鑰留空沿用翻譯，OCR 模型留空表示雲端視覺未設定；圖文頁選「雲端視覺」且已設定才送圖片到雲端，未設定明示改用 ML Kit）。模型可按「取得清單」以 GET `/models` 選擇，也可手填。
- 逾時（10/30/60/120 秒）、失敗重試（0–3 次）、翻譯溫度（0/0.2/0.5/0.8）、串流開關（SSE delta，供應商需支援）、備援順序（雲端→本地／本地→雲端／只用雲端不退回，套用文字與對話翻譯、OCR）。
- 分項連線測試（GET `/models`，不送翻譯內容）：位址可達／金鑰有效／模型存在，翻譯、辨識、OCR 分開回報；本地服務測試含 Windows 本地版 `/api/status` 與本地 Ollama/LM Studio 端點。
- 費用/隱私提示與用量估算（呼叫次數、送出字數、失敗次數；實際費用依供應商單價，App 無法換算金額）。金鑰只存裝置、遮罩顯示。
- 本地模型：推薦理由、已下載實際容量、未使用模型刪除建議與一鍵刪除（確認後）、執行緒/裝置分級（CPU ONNX int8 預設）。
- 設定匯出/匯入 JSON（白名單欄位，絕不含金鑰/token，匯入忽略金鑰欄位）、恢復預設（清偏好與金鑰、保留模型檔）、實際生效設定診斷與設定一致。

- B站嵌入判定：.14 實測出現綠字可嵌入但播放器錯誤頁，根因與 .15 修復規格見 docs/ISSUES.md「2026-12-21 空間版 B站嵌入判定不一致」；判定改保守、參數改官方分享格式＋danmakuClosed=true，未複測前不宣稱已修好。

- 空間版 space-2026.12.21.20（2026-12-21）：雲端翻譯前端修復（成功通知不再誤報錯誤、引擎競態、cloud 快取、佇列背壓、繁體把關、最近一次雲端呼叫診斷）、放大翻面、一鍵本地模型自我測試、YouTube/Bilibili 影片留言讀取＋翻譯、登入入口盤點、Bilibili QR 掃碼登入（憑證只存瀏覽器、伺服器不持久化）。真機待使用者確認。
