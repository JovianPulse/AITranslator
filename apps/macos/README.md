# 愛翻譯 macOS 版 v0.1.6

0.1.6 三件新功能＋登入盤點修正：
- 一鍵本地模型自我測試（設定「① 語音轉文字」明顯按鈕）：
  已知答案日文＋中文測試音以系統語音本機合成（零下載、
  不需麥克風），走完整管線：Apple Speech 實際引擎就緒
  （明示裝置端／Apple 伺服器）→辨識原文與預期相似度對照
  →目前翻譯引擎翻繁中；每步狀態與耗時、失敗停該步白話
  說明＋下一步、原始錯誤收診斷詳情；明確判定全部通過／
  辨識通過翻譯失敗／辨識通過翻譯未設定（不誤判模型故障）／
  辨識失敗／未就緒引導；不改設定、可取消、與進行中辨識互斥。
- 全螢幕翻面：播放器與字幕浮動視窗加「翻面」按鈕，桌面
  形態為等效畫面方向切換（正常→180° 翻轉→左右鏡像），
  字幕疊加跟著翻、不重疊、不重載播放器；方向記住，離開
  影片頁／關閉浮動視窗還原正常、下次自動套用。
- 影片留言讀取＋翻譯（右欄「留言」分頁）：YouTube 自寫
  最小 Innertube 解析（continuation、commentEntityPayload
  新格式＋commentRenderer 舊格式、不碰 GPL）與 Bilibili
  公開評論介面（oid=aid、熱門/最新、cursor 分頁、回覆串、
  412 白話退路）；作者／時間／按讚／置頂、原文＋繁中譯文
  可切換（原文+譯文／只看譯文／只看原文）、載入更多、
  回覆串展開；翻譯走目前引擎批次快取去重、繁中不重翻、
  簡轉繁、無後端只顯示原文並明示；留言關閉／無留言明示、
  不讀 Cookie；Twitch／直播明示不適用；留言失敗不影響播放字幕。
- 登入入口盤點修正（回報「登入按下去沒有效果」）：先前
  逐步引導精靈、登出、登入狀態、聊天送出函式存在但介面
  無入口。現設定與發言區都有「逐步引導設定」精靈（一步
  一畫面、開主控台、複製要填的值、貼回 Client ID、登入＋
  測試、進度記住）；未填／格式錯按登入立刻白話說明並開
  引導（無死按鈕）；登入忙碌狀態＋取消、狀態顯示與登出；
  發言區加登入發言送出／複製並開啟官方頁面。Google 用
  「iOS」類型用戶端＋Bundle ID com.ailivetranslate.mac
  （不要選桌面類型），macOS 尚未真機驗證、介面明示；
  Twitch 裝置代碼登入；Bilibili QR 掃碼登入（passport
  generate 180 秒倒數／重新產生、手機 B站 App 掃 Mac
  顯示的 QR、poll 86101 未掃／86090 已掃待確認／0 成功／
  86038 過期白話、session 存 Keychain 不匯出不記錄、只送
  bilibili.com、登出清除、過期引導重登；非官方文件端點
  風險明示，會員／地區／付費只用帳號權限；用途官方
  CC／AI 字幕、留言／彈幕發言預覽確認、帳號顯示／登出；
  真帳號掃碼待實測）。
ad-hoc 簽章、未公證，CI 通過後發 prerelease，未真機實測
（使用者未確認有 Mac），首次開啟需右鍵「打開」。
與 iOS 共享邏輯鏡像：留言解析／自我測試判定／翻面模式／
登入入口狀態為共用邏輯；差異在介面形態（macOS 右欄分頁
與內容區翻面、iOS 影片頁下方區塊與全螢幕方向）。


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
