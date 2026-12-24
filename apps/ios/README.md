# 愛翻譯 iOS 原型 v0.4.8

0.4.8 PLaMo 3 Translate／Hy-MT3：②文字翻譯一鍵雲端範本（PLaMo 預設 `plamo-3.0-translate` 品質級、可選 trial 至 2027-01-31；Hy-MT3 預設 `hy-mt3-pro`、新加坡優先、台灣註冊付款不保證）＋本地模型目錄四級（預設推薦品質級，需連電腦本地後端、裝置端不塞 LLM）；非預設、不改①辨識、金鑰自填遮罩不匯出、套用讀回、連線測試分項、失敗退回原引擎、純文字（圖文只翻 OCR 後文字）。價格／授權 2026-12-24 查證，詳見 docs/FEATURES.md。CI／mock 驗證，真金鑰待實測，未宣稱真 API 已通；unsigned 不能裝真 iPhone、無真機。

0.4.7 程式內說明精簡：逐頁說明/提示/設定文案縮成一句白話、重複刪除，邊界各一句（unsigned、ReplayKit 錄製指示、B站禁止轉載、畫質、登入）；功能與四入口順序不變。詳細見 docs/FEATURES.md。

0.4.6 播放器整理四件：①移除播放器左上重複「字幕：開/關」疊加鈕（下方控制列／播放設定／設定頁同步）；聊天疊加改播放器左側垂直置中、allowsHitTesting(false) 不擋觸控，隱藏翻譯字幕不影響聊天；聊天捲動降低暫停門檻（30→8）、捲回底部自動恢復跟隨、全螢幕明示聊天疊加僅最近 8 則、捲動請退出全螢幕。②新增「播放設定」面板（下方控制列入口，不壓四角）：YouTube 嵌入速度／音量／靜音以 IFrame 指令控制（直播可能不生效明示），Twitch／Bilibili 明示不支援程式控制請用播放器控制列；我方翻譯字幕與聊天疊加開關、官方 CC 引導（App 無法代切）＋開啟官方頁面、畫質白話說明（自動畫質依即時網速降檔、齒輪可手動選較高畫質但嵌入選項有限、程式無法強制鎖定因指定畫質 API 已棄用、穩定高畫質請開官方 App／頁面；目前畫質播放器有回報才顯示、讀不到不假造）、全螢幕／翻面集中面板。③首屏減雜：系統音訊與長說明收合展開、聊天統計收合一行、聊天顯示控制進選單、控制列橫向捲動不擠壓；四入口順序不變、功能不刪。未簽章版無法直接裝真 iPhone，使用者無 iPhone，真機未驗證，僅 CI 模擬器建置＋單元測試。

0.4.5 六件合併（與 macOS 共享邏輯鏡像）：①雲端翻譯設定一致性修正——B站 AI 翻譯（Index-Translate，免費免金鑰）卡片常駐設定②區啟用／停用、範本／供應商套用讀回驗證失敗明示、目前有效引擎顯示與實際呼叫一致、影片頁播放區引擎切換入口、版號讀 bundle 顯示於設定頂部、進階設定收合、供應商範本／模型清單、連線分項測試（文字／模型清單／圖文，非 Index 後端也測）、Index 請求帶瀏覽器 UA＋Referer/Origin、412／429 白話退回不顯示原始錯誤、全中文 prompt 要求台灣繁體＋簡體／粵語殘留偵測重試、繁體詞彙表去重、Keychain 保存讀回驗證＋遮罩。②一鍵本地模型自我測試——設定①區按鈕，系統語音合成日文／中文已知答案測試音（不內建音檔、不需麥克風）→Apple Speech 辨識對照→目前引擎翻繁中，逐步狀態／耗時／判定（全部通過／辨識通過翻譯失敗／辨識失敗／未就緒引導），翻譯未設定明示不誤判，可取消。③全螢幕翻面——App 內全螢幕翻面按鈕切換橫向兩方向，字幕／聊天疊加跟著翻、不重載播放器、記住方向、退出還原直向。④影片留言讀取＋翻譯——YouTube 自寫最小 Innertube（continuation）與 Bilibili 公開評論介面（oid=aid）：作者／時間／按讚／置頂、原文＋繁中譯文切換、熱門／最新、載入更多、回覆串展開；翻譯批次快取去重、繁中不重翻、簡轉繁、無後端只原文明示；留言關閉／無留言明示，Twitch／B站直播・番劇明示不適用，不擋播放。⑤登入入口全面盤點——Google／Twitch 設定頁直接登入／登出／測試＋狀態、未填 Client ID 按登入開引導白話說明、精靈未設定警告與回填 ID 步、下一步勾選提示、授權取消／失敗白話、token 保存驗證、Twitch 輪詢可取消。⑥Bilibili QR 掃碼登入——passport QR generate（180 秒倒數／重新產生）→poll 86101／86090／0／86038 白話→session 存 Keychain（不進匯出／log、絕不輸出值、只送 bilibili.com、登出清除、過期引導重登）；同機三路（點 QR 跳 B站 App／儲存 QR 圖相簿掃／另一裝置掃）；用途官方 CC／AI 字幕軌、留言／彈幕發言預覽確認、帳號顯示／登出；passport 為非官方文件端點風險明示，會員／地區／付費只用帳號權限。未簽章版無法直接裝真 iPhone，使用者無 iPhone，真機／真帳號掃碼未驗證，僅 CI 模擬器建置＋單元測試。

0.4.4 問題盤點修正：App 內全螢幕（播放器填滿＋翻譯字幕／聊天疊加保留，WKWebView 系統全螢幕仍由 iOS 接管無法疊加）；旋轉／展開重用同一 WKWebView 不重載播放器；Bilibili 播放器導向登入頁時攔截不開登入視窗，改顯示登入提示卡＋官方開啟／系統音訊下一步；翻譯延遲診斷（上一句／近 20 句平均，含排隊）；系統音訊舊譯文晚回不覆蓋新句。未簽章版無法直接裝真 iPhone，僅 CI 模擬器建置＋單元測試。

0.4.3 修正 Bilibili 播放錯誤與幻覺字幕：播放前以公開 view API（WBI 簽名）查狀態，已刪除（-404）／編號錯誤（-400）／禁止轉載（rights.no_reprint=1，主站可播但外鏈嵌入回官方錯誤頁，複現 BV19AngzXEaF）／地區／登入／審核鎖定皆白話明示＋下一步＋「在 Bilibili 開啟」備援，不載官方錯誤頁；嵌入改官方分享碼格式 aid＋bvid＋該分 P cid＋page，查狀態前不先載播放器；番劇 ep 播指定集；無聲／音量過低不送 Apple Speech 辨識（hangover 保留句中停頓）、低信心重複幻覺丟棄。未簽章版無法直接裝真 iPhone。

v0.4.2 修正雲端翻譯下載提示：介面分清「① 語音轉文字（辨識）」（Apple Speech 系統服務；缺語系時下載的是系統語音辨識資產，不是翻譯模型）與「② 文字翻譯」（雲端／Index-Translate 只翻文字、不需下載模型，「模型」欄位只是雲端模型名稱）；Apple Vision OCR 免下載；官方字幕、聊天／彈幕、搜尋結果與純文字直接走 ②、不被辨識提示擋住；影片無官方字幕時明示雲端翻譯無法辨識語音、下一步為 ReplayKit 系統音訊骨架（需簽章真機、未驗證）。未簽章版無法直接裝真 iPhone。 同版另修斷句與繁體：Apple Speech partial 只顯示未完句，定稿以句末標點＋停頓約 0.8 秒＋最大累積約 7 秒為準，短碎片與連接詞結尾合併延續，翻譯附前 1–2 句上下文只翻新句，字幕最短停留 1.2 秒、最多兩行、移除強制句尾句點（問號／驚嘆保留，逐字稿保留完整標點）；目標繁體中文（台灣）時 prompt 嚴禁簡體且所有雲端結果經 Apple Hans-Hant＋台灣詞彙後處理（軟體／影片／網路），仍有簡體專用字加強 prompt 重試一次。官方字幕／聊天／彈幕／搜尋／純文字不套用斷句。

SwiftUI 原型，bundle id `com.ailivetranslate.app`，繁體中文介面，
目標語言預設繁體中文。四入口順序：**影片 → 對話 → 語音 → 畫面／截圖／文字**
（設定為第五分頁）。v0.4.0 新增 **Bilibili**：BV／av／b23 短連結／
多 P／番劇 ep・ss／直播房間解析（含分享文字夾帶連結）、WKWebView
官方外鏈播放器（`player.bilibili.com/player.html`）與官方直播嵌入、
彈幕開關（偏好記住）、免登入自寫 WBI 簽名搜尋影片／直播／番劇
（排序／下一頁／搜尋歷史，點結果播放；快取 5 分鐘、請求限流；
412 風控如實明示＋官方搜尋頁備援，不假造結果、不偽造指紋）、
官方 CC／AI 字幕軌匿名可取得時解析＋翻譯＋同步（可校正計時，
官方外鏈播放器無可靠進度 postMessage，介面明示；需登入時明示，
不要求貼 SESSDATA、不讀 Cookie），無字幕用既有 ReplayKit 系統
音訊／Apple Speech 路徑。登入不實作主站 Cookie：官方開放平台
OAuth 需合作審核、沒有給一般第三方 App 的公開登入，介面明示；
地區／會員／付費以官方播放器如實顯示，不繞過。另加一鍵雲端
翻譯範本 **Bilibili Index-Translate（免費公開 API，免申請）**：預填 `https://index-translate.bilibili.com/v1` 與
模型 `Index-Translate-35B-A3B`、免金鑰（不要求假金鑰）、非 SLA
（額度／限流／可用性無保證）、一鍵只設定翻譯端點與模型（不改
STT）、聊天／彈幕與字幕與圖文分開 prompt、字幕批次編號行保留
行數順序（不一致逐句重試）、OCR 圖文視覺可同步套用（圖片送
Bilibili，失敗退回本機 OCR）、設定頁連線測試分文字／圖文、
內建繁體中文
（台灣用語）prompt 模板＋temperature 0＋enable_thinking=false
＋自訂 UA＋併發 1、失敗退回既有
後端，**不設為預設**；它只能翻譯文字，不能取得站內 AI 字幕
或影片音訊。v0.3.0 新增 **ReplayKit 系統音訊骨架**：
Broadcast Upload Extension（`com.ailivetranslate.app.broadcast`）
只處理 `.audioApp`（裝置正在播放的乾淨數位音訊，含本 App
WKWebView 的 YouTube／Twitch、切到其他 App 也行、耳機播放照樣
擷取），忽略 `.video` 與 `.audioMic`（預設不錄麥克風）；轉
16kHz mono Int16 寫 App Group（`group.com.ailivetranslate.app`）
mmap ring buffer（約 30 秒，溢位丟棄誠實顯示），主 App 讀取餵
Apple Speech 辨識（約 1 分鐘分段重啟），譯文走既有翻譯後端，
無後端只顯示原文。使用者必須手動從系統面板啟動（影片頁系統
廣播按鈕），系統顯示錄製指示，無法背景偷錄；不存檔、停止即清
緩衝。**DRM／FairPlay 與通話／VoIP 音訊由 iOS 靜音，不繞過。**
真機廣播流程需 Apple Developer 簽章（主 App 與 extension 都要
provisioning＋App Groups entitlement）＋iPhone 才能驗證；
未簽章 IPA 裝不了真機、模擬器驗不了 broadcast，CI 只驗建置與
ring buffer／格式轉換單元測試，**真機啟動流程、擷取品質、延遲、
長時間穩定性全部未驗證**。免費 Personal Team 只能裝自己裝置、
7 天過期；TestFlight／App Store 需 Apple Developer Program
（US$99/年），上架需申報音訊擷取隱私用途。
v0.2.2 同步 Android v1.6.15：Twitch 搜尋兩層
（未登入免金鑰公開目錄備援——`searchFor` 已被 integrity check 擋下、
真連線實測，不偽造 integrity／不冒充登入，改精確頻道 `user(login)`＋
精確分類 `game(name)` 直播＋熱門與中／日／英／韓目錄首頁各 30 筆
關鍵字過濾，非全站搜尋、來源明講、零結果誠實；完成官方登入後共用
同一 token 走 Helix `search/channels` 完整搜尋可分頁，scope 只
`user:write:chat`、搜尋不需額外 scope，token 存 Keychain、登出清除）＋
搜尋頁直接給「Twitch 官方登入搜尋（逐步引導 5 步）」入口（未設定不用
去發言框找）。v0.2.1 同步 Android v1.6.14：翻譯字幕隱藏開關
（播放器左上角「字幕：開/關」＋播放器下方控制列與設定頁同步、偏好
記住、隱藏時聊天不受影響；控制 App 翻譯字幕疊加，官方字幕在播放器
內 CC 控制 App 無法代切，WKWebView 系統全螢幕無法疊加/切換、橫向
App 內畫面可切，介面明講）、頁面順序重排（連結→播放器首屏可見→
字幕/疊加控制列緊鄰播放器→聊天→發言→搜尋預設收合且播放後自動
收合→設定分頁最後；舊順序搜尋在播放器之前）、依裝置閱讀（觸控
≥44pt、行距、鍵盤互動收合不遮輸入框、橫向播放＋聊天並排/疊加、
iPad/大螢幕限寬 640pt）。v0.2.0 同步 Android v1.6.12（聊天重播三狀態、
聊天介面改善、發言三條路）與 v1.6.13（免金鑰搜尋、全螢幕聊天疊加），
Swift 自行實作，不引入 NewPipeExtractor 或任何 GPL 程式碼。

## 功能

- **Bilibili 影片／直播／番劇**（v0.4.0，影片入口）：貼 BV／av／
  b23 短連結（自動跟隨轉址）／多 P（`?p=` 與分 P 選單）／番劇
  ep・ss（選集選單，集數徽章如限免／會員如實顯示）／直播房間
  連結，分享文字夾帶連結也可解析。官方外鏈播放器播放、彈幕
  開關；直播用官方直播嵌入頁，未開播／輪播狀態明示。搜尋切到
  Bilibili 可選影片／直播／番劇，排序（影片：相關性／播放／
  最新；直播／番劇官方不支援排序參數，用預設並明示）、下一頁、
  搜尋歷史共用，點結果直接播放。翻譯字幕：官方 CC／AI 字幕軌
  匿名可取得時選軌解析、逐句翻譯（簡體本地轉繁體）、疊加在
  播放器底部，同步用可校正計時（開始同步／±1・±5 秒／暫停
  繼續，播放器若回報進度可一鍵校正）；匿名取得不到（多半需
  登入）時明示並引導 ReplayKit 系統音訊字幕。WKWebView 系統
  全螢幕無法疊加翻譯字幕，請用橫向 App 內畫面。
- **免金鑰搜尋直播**（影片入口，可收合）：YouTube＋Twitch 關鍵字搜尋，
  自寫最小 Innertube search 解析。只看直播預設開（`sp=EgJAAQ==`）、
  排序（相關性／收看觀看人數／最新直播優先）、下一頁、搜尋歷史，
  點結果直接播放並連聊天（含存檔重播）。Twitch 兩層（v0.2.2）：
  未登入免金鑰公開目錄（精確頻道／分類＋熱門與中／日／英／韓目錄
  首頁過濾，非全站搜尋明講、零結果誠實、不支援下一頁）；搜尋頁有
  「Twitch 官方登入搜尋（逐步引導 5 步）」入口，完成自建 Client ID＋
  device code 官方登入後共用 token 走 Helix 完整搜尋（可分頁）。
  YouTube 官方 Data API 金鑰選填備援（設定頁，Keychain）。
- **影片翻譯**：貼 YouTube／Twitch 連結（含分享格式），WKWebView 官方
  嵌入播放器播放；下方聊天面板自動連公開聊天室翻譯，三種狀態明示：
  - **直播中聊天**：YouTube 自寫最小 Innertube（雙路徑取得入口後輪詢
    `get_live_chat`，失敗自動重取）；Twitch 匿名 IRC 唯讀
    （TLS 連 `irc.chat.twitch.tv:6697`，`justinfan`＋隨機數）。
  - **直播存檔・聊天重播**：已結束直播／首播存檔自動載入
    `get_live_chat_replay`（`replayChatItemAction.videoOffsetTimeMsec`
    跟隨播放進度、seek 用 `playerSeekContinuationData` 跳窗），
    可切「跟隨播放進度／全部載入瀏覽」，翻譯沿用智慧預設
    （目標語言只原文、刷屏合併、熱門抽樣丟棄數、重要優先、
    雙行／只看譯文；重播密度以影片時間軸計算不誤判熱門）。
  - **此影片沒有聊天室**：一般影片／聊天關閉／重播未開放明講原因與
    下一步，不留空白。
  - 聊天介面：作者／時間（直播時鐘或重播時間戳）／原文／譯文層次、
    重要訊息（Super Chat／會員／置頂／版主）暖色醒目、自動跟隨＋
    上滑暫停＋回最新（含新訊息數）、只看譯文、字體大小、面板高度
    收合、翻譯中先顯示原文、空狀態白話＋下一步。
  - 推薦預設：每則先偵測語系，已是目標語言只顯示原文、其他才翻
    （簡體中文本地轉繁體）；設定可改「只翻選定語系」或「全翻」。
    純表情／連結／數字／刷屏不送翻譯、重複合併 ×N、同句快取；
    熱門台抽樣只翻最新並顯示丟棄數。
- **橫向聊天疊加**：橫向使用 App 內畫面時，半透明聊天疊加在播放器
  右上（最近 8 則、作者＋譯文），可開關、調透明度與字體，不接收觸控
  不擋控制、避開底部官方字幕。**WKWebView 系統全螢幕（播放器全螢幕
  按鈕）由 iOS 接管畫面，App 無法在上面疊加介面**；要看疊加請橫向
  使用 App 內畫面，不要按播放器全螢幕（介面與設定頁皆明示）。
- **發言三條路**：
  1. **免登入複製貼上（預設主要方式）**：「複製譯文」「複製並開啟
     官方 App」（深連結 `youtube://`／`twitch://` 開該直播，失敗退
     瀏覽器），不用設定。
  2. **自建 Client ID 登入直接發言（進階）**：Google／Twitch 分開的
     逐步白話引導精靈（一步一畫面、開啟主控台、要填的值一鍵複製、
     完成打勾、最後登入＋測試連線）。App 不內建共用 ID；token 存
     Keychain。iOS 差異：Google 用「iOS」類型用戶端（填 Bundle ID
     `com.ailivetranslate.app`、無 Client Secret）＋PKCE＋系統授權頁
     （ASWebAuthenticationSession，不用 WebView 登入）；Twitch 用官方
     device code flow。送出前翻譯預覽（送出譯文／原文／取消）。
     發言翻譯走設定頁翻譯後端（iOS 無 Android 的裝置端 ML Kit），
     無後端明講、可送原文，不假裝已翻譯或已登入。
  3. **官方 App／瀏覽器插件頁面發言**：介面文案明示。
  聊天重播與無聊天室不能發言，介面明講。
- **對話翻譯**：雙區（我方／對方），對方區可旋轉 180 度面對面；
  各區選語言、麥克風辨識或打字，譯文大字顯示在對方區。
- **語音翻譯**：麥克風＋Apple Speech 框架辨識 → 後端翻譯。
- **畫面／截圖／文字**：貼文字翻譯；相簿選圖 Vision OCR → 翻譯。
- **翻譯後端（設定頁）**：OpenAI 相容端點／模型／金鑰，或 Windows 本地版
  區網端點（`POST /api/extension/translate`＋`X-Lan-Token`）。
  金鑰與 token 只存 Keychain、遮罩顯示，不進 repo。
  無後端時明講只顯示原文並引導設定。另有可選範本（非預設）
  Bilibili Index-Translate（免費公開 API，免申請）（免金鑰、非 SLA、文字
  會送 Bilibili、失敗退回既有後端）。**iOS 版不能直接連 Muse**
  （Muse 沒有給 App 用的公開 API）。

## 邊界（明示）

- **未簽章 IPA 無法直接裝真 iPhone**：需 Apple Developer 簽章／TestFlight
  才能安裝。CI 產出的未簽章 IPA 與模擬器 .app 僅供建置驗證與模擬器測試。
- **iOS 沒有 Android 的內部音訊擷取**：v0.3.0 起以 ReplayKit
  Broadcast Extension 骨架取得系統播放音訊（需簽章真機，未驗證）；
  其餘影片字幕靠播放器內官方字幕、聊天翻譯、麥克風語音翻譯，或
  Windows 本地版。畫面翻譯用相簿選圖 OCR，不是即時螢幕擷取。
- **未真機實測**：開發者沒有 iPhone，本原型只做到模擬器建置＋單元測試。
  真機安裝／播放／手感、Speech、OCR、Keychain、登入發言、深連結開啟
  官方 App、橫向疊加實際觀感都待有 iPhone 時實測，不要宣稱已確認。
- **Bilibili 登入邊界**：不實作主站 Cookie 登入、不要求貼
  SESSDATA、不讀 WKWebView Cookie、不偽造瀏覽器指紋；官方開放
  平台 OAuth 需合作審核，沒有給一般第三方 App 的公開登入。
  搜尋與公開資訊免登入；彈幕發送需登入故不實作；地區／會員／
  付費／DRM 以官方播放器如實顯示，不繞過。
- 公開聊天免登入、免金鑰。會員限定／私人／聊天關閉讀不到，面板白話
  說明；不繞 DRM、會員、登入或地區限制，不產生假訊息。
- 權限文案齊全（Info.plist）：麥克風、語音辨識、相簿、本地網路。

## 驗證狀態（v0.4.1）

- 雙軌精修字幕／聊天：快速軌既有引擎即時顯示，Index-Translate
  精修軌批次依前後文／角色名／術語表回來後只替換對應句不跳動，
  原文與快速譯文保留可查、標示引擎／精修狀態，編號行 ID 對齊
  驗證、不一致逐句重試或保留快速，限流／逾時自動降載，可開關、
  只有已啟用 Index 範本才送出；適用 YouTube／Twitch 聊天與
  Bilibili 字幕／彈幕。
- 搜尋結果翻譯：Bilibili 標題／簡介／UP 主批次翻譯＋原文切換＋
  快取去重，失敗保留原文；關鍵字可選翻成簡中／日／英再搜尋
  （可見可改）。
- Bilibili 直播彈幕唯讀接入（getDanmuInfo 匿名 token 沙盒實測
  code 0，WebSocket 認證／心跳／zlib 批次解析）：依聊天預設
  （語言偵測／去重／抽樣／重要優先／原文＋譯文，Index 精修
  俚語）；接不到照實降級明示。發言草稿中文→直播語言
  （禮貌／口語／粉絲語氣）預覽確認、複製／開官方，不自動送出。
- 彈幕 WebSocket 真連線未在沙盒完整驗證（無 WS 用戶端），
  封包／DANMU_MSG 解析以 fixture 單元測試；真機彈幕接入、
  精修實際效果、搜尋翻譯手感待實測（未簽章不能裝真 iPhone）。

## 驗證狀態（v0.4.0）

- Bilibili 真連線驗證（2026-12-21 建置沙盒，程式相同 headers，
  沙盒網路結果與真機／台灣網路可能不同）：`nav` 匿名（code -101
  未登入）仍回 `wbi_img` 金鑰；自寫 WBI 簽名搜尋影片（初音ミク
  1000 筆／50 頁）、直播（歌回 402 筆，live_room 含房間／人氣／
  分類）、番劇（凡人修仙传 ss28747）皆 code 0；日文番劇關鍵字
  （葬送のフリーレン）與哆啦A梦回 0 筆（地區／版權目錄差異，
  如實顯示零結果）；`wbi/view` BV1xx411c7mD 回標題／UP 主／
  pages cid；`pgc/view/web/season` ss28747 回集數（ep733316 起）
  與 payment tip、area_limit／is_preview 限制欄位；直播
  `room/v1/Room/get_info` 房間 6 回直播中狀態；b23.tv 302
  轉址正常；官方外鏈播放器與直播嵌入頁皆 HTTP 200。
- 官方字幕：`x/player/wbi/v2` 匿名查詢多支影片與番劇集，
  字幕軌皆為空陣列（需登入才回傳）——介面如實明示並引導
  ReplayKit，不假裝有字幕；字幕軌／字幕檔解析與同步計時以
  fixture 單元測試驗證，真機取得字幕軌的情況待有登入環境時
  再驗（App 本身不做登入）。
- Index-Translate 免費公開 API 低量實測（沙盒）：`GET /v1/models`
  200（Index-Translate-2B／9B／35B-A3B）；`POST /v1/chat/completions`
  免金鑰日→繁中、英→繁中 2/2 成功，各約 7～8 秒（評估報告
  單句 1.3～2.2 秒、批次 15 句 6.5 秒；延遲隨負載變化，聊天
  即時翻譯可能跟不上，字幕逐句較合適）。官方範例 prompt 只寫
  「中文」會輸出簡體，範本已內建台灣用語 prompt。非 SLA，穩定性
  未長期驗證，故只做可選範本、失敗退回既有後端。
- 單元測試新增 `AITranslatorTests/BilibiliCoreTests.swift`
  （連結解析／WBI 向量／搜尋與資訊 fixture／字幕／計時校正／
  錯誤分類），CI 模擬器執行。真 iPhone 播放、彈幕開關實際
  效果、直播嵌入、字幕疊加觀感、搜尋手感待真機實測
  （未簽章版不能裝真 iPhone）。

## 驗證狀態（v0.3.0）

- ReplayKit 骨架：extension target＋App Group ring buffer＋主 App
  接收／辨識／翻譯管線＋啟動引導 UI 已實作；CI macOS 建置與
  ring buffer／格式轉換單元測試在模擬器執行。**真機廣播流程
  未驗證**（無 iPhone、未簽章）：系統面板啟動、YouTube 公開直播
  擷取、耳機、切 App、停止／重啟、DRM 靜音提示、長時間記憶體、
  字幕延遲皆待有 iPhone＋簽章後實測，不要宣稱可用。

## 驗證狀態（v0.2.2）

- 真連線驗證（2026-12-20 建置沙盒，以程式相同 headers/body）：
  Twitch 公開目錄 `user(login:"riotgames")` 200 回 Riot Games
  （當時未開播）；`game(name:"VALORANT")` 直播 28 edges；熱門／
  ZH／JA／EN／KO 目錄首頁各 29–30 edges；舊 `searchFor` 仍回
  `IntegrityCheckFailed`（故改目錄備援，不偽造 integrity）；Helix
  `search/channels` 無 token 回 401 `OAuth token is missing`；
  device code 端點無效 Client ID 回 400 `invalid client`
  （登入需使用者自建 Client ID，未冒充登入驗證）。目錄／精確頻道
  解析以 fixture 單元測試在 CI 模擬器執行；真 iPhone 登入、Helix
  搜尋與目錄搜尋手感待真機實測（未簽章版不能裝真 iPhone）。

## 驗證狀態（v0.2.0）

- 核心邏輯（聊天解析／重播對齊／三狀態／搜尋解析／發言組裝／語系
  偵測／管線）抽在 `AITranslator/ChatCore.swift` 與
  `AITranslator/SearchAuthCore.swift`（純 Foundation），單元測試
  `AITranslatorTests/ChatCoreTests.swift` 在 CI 模擬器執行。
- 真連線驗證（2026-12-20 建置沙盒，以程式相同 headers/body）：
  直播中 `get_live_chat` 取得 74 actions；已結束歌回存檔重播逐頁
  offset 遞增（0～97.9 秒→98.7～185.8 秒→187.0～197.3 秒），
  seek 跳到 1997.3 秒附近回傳 offset 1976.1～2019.2 秒對齊；
  一般影片無 liveChatRenderer（判無聊天室）；YouTube 搜尋只看直播
  20/20 直播徽章；Twitch 免金鑰 GraphQL 被 integrity check 擋下
  （介面明講＋備援）；Twitch 匿名 IRC 沙盒 TLS 被擋，以 fixture
  單元測試驗證解析，真連線待真機／一般網路實測。

## 建置

專案檔以 XcodeGen 定義（`project.yml`），CI 在 macos-15 runner 產生
`.xcodeproj` 後模擬器建置＋跑單元測試，並產出未簽章 IPA
（`CODE_SIGNING_ALLOWED=NO` archive 後打包 Payload）與模擬器 .app zip。
見 `.github/workflows/ios.yml`；tag `ios-v*` 發 prerelease 附未簽章 IPA。

本機（macOS）：

```bash
brew install xcodegen
cd apps/ios && xcodegen generate
open AITranslator.xcodeproj
```
