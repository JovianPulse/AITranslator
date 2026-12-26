# 愛翻譯（AI 翻譯）AITranslator

即時翻譯直播／影片並生成指定語言字幕（預設繁體中文）的跨平台專案。
貼上連結或搜尋，播放同時辨識語音、翻譯、字幕疊加顯示；另有對話翻譯、
語音翻譯、畫面／截圖／文字翻譯四個入口（順序固定：影片→對話→語音→圖文）。

> 狀態（2026-12-26）：六版皆為 prerelease／preview／unsigned／未公證／
> XPI 未簽章，**非正式版**。功能矩陣見 [docs/FEATURES.md](docs/FEATURES.md)，
> 已知問題與待實測見 [docs/ISSUES.md](docs/ISSUES.md)。
> 「已完成」多為建置／沙盒驗證，待真機／真帳號實測者會明示，不等於已確認可用。

## 六版與下載

| 版本 | 目錄 | 目前已發佈 | 本版重點 |
|---|---|---|---|
| Android App | `apps/android/` | [v1.6.28 prerelease](https://github.com/JovianPulse/AITranslator/releases/tag/android-v1.6.28)（arm64 APK 29,997,243 bytes，debug 簽章、versionCode 481–484；解除安裝重裝、設定／模型重置） | B站同機「用 B站 App 確認登入」＋備援、session 套用播放器解除 30 秒試看、失效偵測防假成功、留言 WBI 簽名修 -352、hdslb 字幕放行、留言去重原文先行（CI 全過、真連線留言成功；真帳號同機確認／播逾 30 秒／官方字幕待實測） |
| Windows 本地版 | `apps/windows/` | [v1.6.21 prerelease](https://github.com/JovianPulse/AITranslator/releases/tag/windows-v1.6.21)（ZIP 740,045 bytes，unsigned 一般打包；覆蓋更新保留 `data/`） | 登入驗證四態防假成功、播放器 iframe 邊界明示＋同瀏覽器登入重載引導、留言原文先行譯文後補、去重獨立捲動、風控明示（418 測試、真連線 YouTube 20 則／B站 19 則；真帳號掃碼／登入後字幕／播逾 30 秒待實測） |
| 瀏覽器插件 | `apps/extension/` | [v0.7.10 prerelease](https://github.com/JovianPulse/AITranslator/releases/tag/extension-v0.7.10)（ZIP／XPI 各 159,863 bytes，XPI 未簽章） | 登入清死儲存＋複驗、留言重讀重置／id 去重／WBI 直連；真瀏覽器待實測 |
| iOS 原型 | `apps/ios/` | [v0.4.9 unsigned prerelease](https://github.com/JovianPulse/AITranslator/releases/tag/ios-v0.4.9)（IPA 925,887 bytes，不能裝真 iPhone；無真機、僅 CI） | session 寫播放器 cookie、同機 passport 連結、留言新格式／WBI＋buvid；真機待實測 |
| macOS 版 | `apps/macos/` | [v0.1.10 universal 未公證 prerelease](https://github.com/JovianPulse/AITranslator/releases/tag/macos-v0.1.10)（DMG 2,140,883 bytes，ad-hoc 未公證、右鍵開啟） | session 寫 WKWebView cookie 套用播放器、nav 驗證失效偵測、留言 WBI 簽名＋buvid 修 -352、hdslb 放行、Google iOS 類型用戶端未真機驗證明示（CI 全過、真連線留言成功；Mac 真機待實測） |
| Muse 空間版 | 原始碼不在 repo | space-2026.12.26.2 | 本輪登入／留言修復已發佈；跨來源嵌入播放器無法代塞 cookie 等邊界見 docs |

repo 已於 2026-12-21 改公開（切換前全歷史敏感資料掃描乾淨），
GitHub Actions 標準 runner 不限量。本輪（2026-12-26）登入與留言修復：
空間 space-2026.12.26.2、Android v1.6.28、Windows v1.6.21、macOS v0.1.10
、插件 v0.7.10、iOS v0.4.9 六版全齊已發。細節見
[docs/FEATURES.md](docs/FEATURES.md) 與 [docs/ISSUES.md](docs/ISSUES.md)。

## 功能總覽

- YouTube／Twitch／Bilibili 官方嵌入播放、免金鑰搜尋（自寫最小 Innertube／
  公開目錄／WBI 解析，不使用 GPL 函式庫）、直播聊天與重播聊天翻譯、
  Bilibili 彈幕翻譯、影片留言讀取＋翻譯（熱門／最新、載入更多、回覆串）。
- 字幕管線：官方字幕優先；無軌時依各版音源能力即時辨識（Android 內部
  音訊、Windows 抓公開串流、插件頁面擷取、macOS 系統音訊、空間版麥克風／
  本地版回傳）。斷句以停頓判定＋碎片合併＋上下文，不強制斷句、不強制句尾句點。
- 翻譯引擎：裝置端（ML Kit 等）、本地模型（Ollama 等）、雲端 OpenAI 相容
  端點、Bilibili Index-Translate 免金鑰一鍵範本（非預設，文字送 Bilibili，
  免費額度與可用性不保證）；繁體中文輸出經簡轉繁與台灣用語把關。
- PLaMo 3 Translate／Hy-MT3（2026-12-24 查證）：②文字翻譯一鍵雲端範本
  （PLaMo 預設 `plamo-3.0-translate` 品質級、可選試用版至 2027-01-31；
  Hy-MT3 預設 `hy-mt3-pro`、新加坡節點優先），自填金鑰遮罩保存、不設預設、
  不改①辨識，純文字翻譯（圖文只翻 OCR 後文字）；本地模型目錄四級
  （快速／平衡／品質／旗艦）預設推薦品質級，記憶體不足降級、0.8B 只作
  低階備選。價格／授權／各版狀態與待實測見 docs/FEATURES.md；
  六版皆已套用，真金鑰與本地 GGUF 實跑待實測。
- 登入：Google／Twitch 自建 Client ID（附逐步引導精靈，配額與身分屬使用者
  本人）、免登入複製貼上發言、Bilibili QR 掃碼登入（passport 非官方文件
  端點，可能因改版／風控失效；session 加密存使用者裝置、只送 bilibili.com、
  登出清除、不匯出）。
- 本輪四件（六版已發、已修待真機複測）：1) 我方疊加按鈕移出播放器四角：全螢幕／翻面／字幕開關集中播放器下方控制列或側邊中段，齒輪／CC／標題不再被壓；2) 直播聊天可捲動看歷史，捲離底部不強制跳底＋「回到底部」新訊息提示、回底部恢復跟隨，重播相容；3) 新增播放設定面板：速度／音量／靜音依能力、翻譯字幕開關、官方 CC 引導、畫質白話（自動畫質依網速降檔／齒輪手動選／程式鎖定 API 已棄用／穩定高畫質開官方 App，目前畫質讀得到才顯示）；4) 介面減雜：首屏播放器＋字幕＋主要控制、引擎一行摘要、聊天統計收合，功能不刪只收合。
- 設定：①語音轉文字與②文字翻譯分開，雲端翻譯不需下載模型；金鑰遮罩保存、
  不進匯出；一鍵本地模型自我測試（已知答案測試音逐步判定）。
- 更新檢查＋下載（Android v1.6.25／Windows v1.6.19 已實作待真機複測）：查 GitHub releases 列表（per_page=30）依平台 tag 前綴（`android-v`／`windows-v`）＋更新頻道過濾、版號數字比較、ETag 快取，查不到明示「暫時查不到」；不用 `/releases/latest`，因六版共用同一 repo 分平台 tag 且目前全 prerelease，該端點只回正式版會查不到。啟動背景檢查＋設定手動檢查（顯示目前版號／上次檢查時間）；更新頻道可選正式版／測試版、預設測試版（目前全 prerelease，選正式版查不到直到有正式版，介面白話明示），切換立即重查。確認後才下載：Android 下載對應 ABI APK（四 ABI）、驗大小、跳系統安裝、未知來源授權引導，debug 簽章期間須先解除安裝舊版、設定／模型重置；Windows 下載 ZIP 驗大小、備份使用者檔、更新腳本於程式結束後覆蓋並保留 `data/` 設定／金鑰／登入、失敗還原、成功重啟新版（瀏覽器需重新整理、區網 token 換新），頻道設定存 `config.json` 覆蓋保留。其餘四版未做更新檢查：空間版本來自動最新不需；插件／macOS／iOS 待補（只能提示＋手動安裝），判定邏輯共用上述規格。

## 安裝／使用

- **Android**：debug 簽章 prerelease，安裝新版前需先解除安裝舊版，
  設定與已下載模型會重置。正式 keystore 待真機複測通過後才產生，
  之後同簽章可覆蓋安裝。
- **Windows**：需 Python 3.10+，解壓 zip 後雙擊 `start.bat`，瀏覽器開啟
  `http://127.0.0.1:8772`；覆蓋舊資料夾保留設定。v1.6.19 起可於設定檢查更新、
  確認後下載覆蓋更新並保留 `data/`（已實作待真機複測，見功能總覽）。
  yt-dlp／ffmpeg（LGPL 建置）不內建，於元件頁確認後下載。
- **插件**：XPI 未簽章，Firefox Android 不能直接安裝；需 Windows 本地版
  當後端（不能直接連 Muse）。
- **iOS**：unsigned IPA 不能裝真 iPhone，需 Apple Developer 簽章／TestFlight；
  無 Android 式內部音訊擷取，ReplayKit 為骨架待真機驗證。
- **macOS**：ad-hoc 簽章未公證，首次開啟需右鍵「打開」或到系統設定放行；
  螢幕錄製／麥克風權限更新後可能需重新授權。macOS 13+，universal。
- **空間版**：在 Muse 空間內使用，聽不到跨來源嵌入播放器的聲音，
  無官方字幕時靠裝置模型／麥克風／Windows 本地版回傳。

## 執行邊界（誠實標示）

- 空間版沙盒碰不到使用者電腦、不能擷取其他 App 或嵌入播放器音訊；
  真正擷取音訊靠 Android 內部音訊、Windows 本地版、插件、macOS 系統音訊。
- Bilibili 官方 CC／AI 字幕軌匿名多半需主站登入；禁止轉載影片官方嵌入
  永遠拒絕（創作者設定），不代理、不抽串流、不偽造來源繞過。
  Android 以官方頁面模式播放（桌面 UA 僅限 Bilibili 相容處理）。
- 不繞 DRM／會員／付費／地區／年齡限制；不讀傳 Cookie、不代登入；
  會員內容只用使用者帳號本身權限。
- YouTube／Twitch／Bilibili 搜尋、留言、彈幕、QR 登入含非官方端點，
  可能因平台改版、風控（HTTP 412 等）失效，失敗時白話明示、不假造結果。
- 裝置端辨識以 CPU ONNX int8 小模型為預設（SenseVoice／Moonshine Base JA／
  Streaming Zipformer），不依賴 GPU／NPU／旗艦晶片；不支援語系明示引導本地後端。

## 開發／建置

monorepo：`apps/android|windows|extension|ios|macos`、`docs/`、
`.github/workflows/`（路徑觸發；push 產 artifact，平台 tag 發 prerelease）。
各版獨立版號＋共用規格，見 [docs/VERSIONING.md](docs/VERSIONING.md)；
簽章見 [docs/SIGNING.md](docs/SIGNING.md)。Android 建置需求 JDK 17、
Android SDK 34：

```bash
cd apps/android && ./gradlew assembleRelease
```

## 授權

本專案採 **GPL-3.0 加 No Claude 排除條款**的自訂授權（非純 GPL-3.0，
GitHub 顯示為 Other；SPDX 自訂識別
`LicenseRef-GPL-3.0-NoClaude`）。衍生散布須同樣開源並保留排除條款；
Anthropic, PBC 及其關係企業、代其行事之人員與其爬蟲／訓練／評估管線
與產品（如 Claude／Claude Code／ClaudeBot）被排除於授權之外，
排除條款效力未經法院驗證。全文見 [LICENSE](LICENSE)。
第三方元件（Apache-2.0、MIT、模型授權等）見
`apps/windows/THIRD_PARTY_NOTICES.md` 與各版文件；Moonshine 模型為
Community License（非商用），下載使用前請留意。

---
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

- 本輪四件修復六版已發（2026-12-21）：空間 space-2026.12.21.21、Android v1.6.24 prerelease（debug 簽章、arm64-v8a 29,858,381 bytes，解除安裝重裝、設定／模型重置）、Windows v1.6.18（ZIP 703,765 bytes）、插件 v0.7.7（ZIP／XPI 各 155,611 bytes，XPI 未簽章）、iOS v0.4.6 unsigned（IPA 874,569 bytes）、macOS v0.1.7 未公證（DMG 2,019,228 bytes）。1) 我方疊加按鈕移出播放器四角：全螢幕／翻面／字幕開關集中播放器下方控制列或側邊中段，齒輪／CC／標題不再被壓；2) 直播聊天可捲動看歷史，捲離底部不強制跳底＋「回到底部」新訊息提示、回底部恢復跟隨，重播相容；3) 新增播放設定面板：速度／音量／靜音依能力、翻譯字幕開關、官方 CC 引導、畫質白話（自動畫質依網速降檔／齒輪手動選／程式鎖定 API 已棄用／穩定高畫質開官方 App，目前畫質讀得到才顯示）；4) 介面減雜：首屏播放器＋字幕＋主要控制、引擎一行摘要、聊天統計收合，功能不刪只收合。已修待真機複測：Android 截圖情境、空間／Windows／插件真機；iOS／macOS 無真機、僅 CI。

- 本輪更新檢查＋下載（2026-12-22）：Android v1.6.25 prerelease（debug 簽章、arm64-v8a 29,991,855 bytes，四 ABI，https://github.com/JovianPulse/AITranslator/releases/tag/android-v1.6.25 ）＋Windows v1.6.19 prerelease（ZIP 717,780 bytes，https://github.com/JovianPulse/AITranslator/releases/tag/windows-v1.6.19 ）已實作待真機複測（判定／頻道／下載細節見功能總覽）；其餘四版維持空間 space-2026.12.21.21、插件 v0.7.7、iOS v0.4.7、macOS v0.1.7，未做更新檢查（空間自動最新不需，插件／macOS／iOS 待補提示＋手動安裝）。

- Android v1.6.26 說明精簡（2026-12-22）：逐頁縮短 App 內說明/提示/設定文案（首屏、對話/語音、圖文、自我測試、播放設定、搜尋、聊天/留言、設定②、引擎①/硬體/模型、雲端進階、登入/B站 QR、更新檢查、模型下載、B站播放說明），過長段落縮成一句白話、重複刪除；必要邊界各一句保留（debug 簽章解除安裝、未知來源授權、畫質自動降檔、登入需 Client ID/B站 QR）。功能/入口/四入口順序不變，首屏減雜不回退。中文文案字面量約 36,442→27,317 字（-24%），≥35 字長文案區塊約 11,013→4,974 字（-52%）。待真機逐頁確認，未宣稱真機確認。

- PLaMo／Hy-MT3 本輪（2026-12-24）：六版全齊（Android v1.6.27、Windows v1.6.20、插件 v0.7.9、iOS v0.4.8、macOS v0.1.9、空間 space-2026.12.24.1；CI／mock 驗證，簽章維持 debug／preview 未簽章／XPI 未簽章／unsigned／未公證，安裝影響見上表）。真金鑰實翻與本地 GGUF 實跑待實測，未宣稱真 API 已通。

- 登入與留言修復輪（2026-12-26）：空間 space-2026.12.26.2、Android v1.6.28（arm64 APK 29,997,243 bytes，debug 簽章解除安裝重裝）、Windows v1.6.21（ZIP 740,045 bytes，unsigned、覆蓋保留 `data/`）、macOS v0.1.10（DMG 2,140,883 bytes，ad-hoc 未公證右鍵開啟）、插件 v0.7.10（ZIP／XPI 各 159,863 bytes，XPI 未簽章）、iOS v0.4.9（IPA 925,887 bytes unsigned）已發，六版登入留言修復全齊。各版修復與待實測見上表及 docs。
