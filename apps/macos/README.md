# 愛翻譯 macOS 版 v0.1.5

0.1.5 雲端翻譯設定與頁面入口一致性修正：設定「② 文字翻譯」直接顯示
「B站 AI 翻譯（Index-Translate，免費免金鑰）」卡片與啟用/停用、目前有效
引擎（端點/模型/金鑰遮罩）；影片頁播放器附近引擎列＋切換選單；側邊欄與
設定頁版號可見；四入口順序不變、播放器優先。範本/引擎切換/供應商範本
（OpenAI/OpenRouter/Ollama/LM Studio）與 Keychain 金鑰保存皆讀回驗證、
失敗明示；進階設定收合；模型清單取得/選取與連線分項測試（文字/模型
清單/圖文）。Index 請求帶瀏覽器 UA＋Referer/Origin，412/429 白話明示
退回不無限重試；全中文 prompt 嚴禁簡體/粵語書面語，殘留加強重試，
繁體後處理「台灣」不誤轉「臺灣」。Index 非預設、免金鑰、文字送
Bilibili 明示、不改語音辨識。ad-hoc 簽章、未公證（DMG 1,541,258 bytes），
CI 通過、未真機實測，首次開啟需右鍵「打開」或系統設定允許。

0.1.4 問題盤點修正：聊天重播跟隨接上播放器進度（先前進度橋無人呼叫）＋跟隨／全部載入切換、載入更多、暫停跟隨、已載入進度顯示；番劇選集與多 P 分 P 選單（先前只能播指定／第一集）；字幕浮動視窗（置頂、全螢幕 Space 可見）＋視窗全螢幕保留疊加；Bilibili 登入導向攔截＋提示卡，核心文案改 ScreenCaptureKit（先前誤寫 ReplayKit／手機）；Google 用戶端類型明示選「iOS」＋Bundle ID com.ailivetranslate.mac（不要選桌面類型），登入錯誤如實顯示、Twitch 裝置代碼顯示並開啟啟用頁（先前被吞掉）；翻譯延遲診斷＋聊天譯文快取＋舊譯文不覆蓋新句；系統音訊音量恢復時狀態文字恢復、辨識約 50 秒分段重啟。ad-hoc 簽章、未公證，僅 CI 建置＋單元測試，未真機實測。

0.1.3 修正 Bilibili 播放錯誤與幻覺字幕：播放前以公開 view API（WBI 簽名）查狀態，已刪除（-404）／編號錯誤（-400）／禁止轉載（rights.no_reprint=1，主站可播但外鏈嵌入回官方錯誤頁，複現 BV19AngzXEaF）／地區／登入／審核鎖定皆白話明示＋下一步＋「在 Bilibili 開啟」備援，不載官方錯誤頁；嵌入改官方分享碼格式 aid＋bvid＋該分 P cid＋page，查狀態前不先載播放器；番劇 ep 播指定集；無聲／音量過低不送 Apple Speech 辨識（hangover 保留句中停頓）、低信心重複幻覺丟棄。ad-hoc 簽章、未公證。

v0.1.2 修正雲端翻譯下載提示（與 iOS v0.4.2 同步）：介面分清「① 語音轉文字（辨識）」（Apple Speech 系統服務；缺語系時下載的是系統語音辨識資產，不是翻譯模型）與「② 文字翻譯」（雲端／Index-Translate 只翻文字、不需下載模型，「模型」欄位只是雲端模型名稱）；Apple Vision OCR 免下載；官方字幕、聊天／彈幕、搜尋結果與純文字直接走 ②、不被辨識提示擋住；影片無官方字幕時明示雲端翻譯無法辨識語音、下一步為 ScreenCaptureKit 系統音訊字幕（需螢幕錄製權限）。ad-hoc 簽章、未公證。 同版另修斷句與繁體：Apple Speech partial 只顯示未完句，定稿以句末標點＋停頓約 0.8 秒＋最大累積約 7 秒為準，短碎片與連接詞結尾合併延續，翻譯附前 1–2 句上下文只翻新句，字幕最短停留 1.2 秒、最多兩行、移除強制句尾句點（問號／驚嘆保留，逐字稿保留完整標點）；目標繁體中文（台灣）時 prompt 嚴禁簡體且所有雲端結果經 Apple Hans-Hant＋台灣詞彙後處理（軟體／影片／網路），仍有簡體專用字加強 prompt 重試一次。官方字幕／聊天／彈幕／搜尋／純文字不套用斷句。

原生 SwiftUI macOS app（macOS 13+，universal binary arm64 + x86_64），
第六版。核心邏輯複製自 `apps/ios`（BilibiliCore／ChatCore／
SearchAuthCore／BilibiliService／Services，同步方式見各檔頭註解），
介面與系統整合為 macOS 原生（側邊欄、選單列常駐、ScreenCaptureKit）。

## 功能

- 四入口：影片 → 對話 → 語音 → 畫面/截圖/文字（順序與其他版一致）
- 影片：YouTube／Twitch／Bilibili 連結播放（WKWebView 官方嵌入，
  BV／av／b23／多 P／番劇 ep・ss／直播房間，含分享文字）、字幕隱藏、
  播放器優先版面
- 系統音訊字幕：ScreenCaptureKit 擷取系統播放音訊 → Apple Speech
  本機辨識 → 翻譯疊加（需「螢幕錄製」權限；DRM 可能靜音，不繞過）
- 搜尋：YouTube 免金鑰 Innertube、Twitch 公開目錄＋官方登入 Helix、
  Bilibili WBI（影片／直播／番劇）；搜尋結果翻譯、關鍵字翻簡中／日／英
- 聊天／彈幕翻譯（YouTube 三狀態、Twitch、Bilibili 彈幕唯讀）、
  雙軌精修、發言草稿三語氣預覽不自動送出
- Index-Translate 一鍵範本（免申請、免金鑰、非預設、不改語音辨識）
- 對話／語音翻譯（麥克風＋Apple Speech＋朗讀）
- 畫面／截圖／文字（Vision 本機 OCR、全螢幕擷取、Index 圖文直翻）
- 設定：OpenAI 相容／Windows 本地版區網／Index-Translate 後端，
  金鑰存 Keychain、遮罩、不進匯出

## 邊界

- 不能直接連 Muse（Muse 沒有給 App 用的公開 API）
- Bilibili 官方字幕軌匿名多半需主站登入，不要求貼 Cookie；
  會員／地區／付費限制不繞過
- 播放器全螢幕由系統接管時改用字幕浮動視窗／視窗全螢幕保留疊加
- ad-hoc 簽章、未公證：首次開啟需右鍵「打開」或系統設定允許；
  更新後螢幕錄製／麥克風權限可能需重新授權

## 建置與部署

- 本機：安裝 XcodeGen 後在 `apps/macos` 執行 `xcodegen generate`，
  用 Xcode 開 `AITranslator.xcodeproj`（.xcodeproj 不進 repo）
- CI：`.github/workflows/macos.yml`（macos-15 runner）跑單元測試、
  archive universal、ad-hoc 簽章、lipo 架構檢查、打包 DMG＋app.zip；
  push main 產 artifact，push `macos-v*` tag 發 prerelease
- 正式簽章／公證步驟見 `docs/SIGNING.md`

## 驗證狀態

CI 建置＋單元測試（複製自 iOS 的核心測試）驗證；未真機實測
（開發者無 Mac），播放／系統音訊／麥克風／截圖 OCR／Gatekeeper
流程待 Mac 使用者驗證。
