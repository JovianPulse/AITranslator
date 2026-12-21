# 愛翻譯（AI 翻譯）已知 Issue 與待辦彙總

更新：2026-12-21（空間版 space-2026.12.21.8 修雲端翻譯整合含 Bilibili Index-Translate，已修待使用者複測；本輪三實測問題六版皆已修並發 prerelease／preview，待複測；前輪五項修正亦已修）。目前六版皆 prerelease／preview／unsigned／未公證／XPI 未簽章，非正式版；正式版待使用者確認（見文末門檻）。GitHub PAT 無 Issues 權限（曾 403），issue 以本文件
彙總為主，不假裝已建 GitHub Issue。嚴重度：高＝擋核心路徑；
中＝影響體驗／需使用者配合；低＝改善項。

## 空間版雲端翻譯整合（space-2026.12.21.8，2026-12-21，已修待複測）

使用者回報空間版 AI 雲端翻譯整合有問題（含 Bilibili Index-Translate）。
查證根因：使用者保存狀態顯示範本從未成功套用（引擎仍 Muse、雲端欄位
空）；Index 端點在 Bilibili WAF 後，非瀏覽器身分回 412；英文目標名混入
中文 prompt 使 Index 輸出粵語書面語。

| # | Issue | 嚴重度 | 狀態 | 下一步 |
|---|---|---|---|---|
| 1 | 雲端範本從未成功套用（引擎 Muse、雲端欄位空），介面卻可能誤示已啟用 | 高 | .8 已修：範本依序寫入＋讀回驗證才宣稱成功、引擎立即保存；Bilibili 影片頁新增一鍵啟用入口（只換②文字翻譯、①語音轉文字仍自選、雲端翻譯不需下載）。探針實走一鍵啟用→讀回驗證→日文翻繁體標明引擎 | 使用者複測一鍵啟用後引擎標示與保存狀態 |
| 2 | Index 端點 WAF 412（非瀏覽器身分） | 高 | .8 已修：伺服器所有雲端請求統一帶瀏覽器 UA＋Referer/Origin；412 不重試、白話明示退回 Muse。沙盒實打快速字幕/聊天/純文字 Index 回繁體台灣用語約 1.4–2.2 秒、精修對齊、連線測試全 ok、圖文視覺 OCR、Bilibili 禁止轉載明示、未啟用雲端退回 Muse | **未驗證：正式伺服器出口 IP 是否仍被 WAF 412**，待使用者複測；若仍 412 應看到白話退回 Muse 明示 |
| 3 | Index 輸出粵語書面語／簡體殘留（目標繁體台灣） | 高 | .8 已修：改全中文 prompt＋簡體/粵語殘留品質把關（重試後仍不合格退回 Muse）；繁體後處理移除台灣→臺灣、實時→即時 | 使用者以 Bilibili 字幕/彈幕複測繁體台灣用語與流暢度（真機流暢度未驗證） |

邊界：Index 非預設、啟用明示送 Bilibili、免金鑰不填假金鑰、不改 STT、
金鑰存伺服器遮罩。未驗證：正式伺服器出口 IP WAF 412、真機 Bilibili
字幕/彈幕流暢度，待使用者複測，不宣稱已確認。

## 本輪三實測問題（2026-12-21，已修待複測）

最終版號：Android v1.6.21 prerelease（debug 簽章、split ABI、
versionCode 411–414，arm64-v8a 29,401,627 bytes）、
Space space-2026.12.21.8（.7 為本輪三問題修正版）、Windows v1.6.10 preview（zip 273,399 bytes）、
Extension v0.7.5（XPI 未簽章，zip／xpi 各 129,848 bytes）、
iOS v0.4.4 unsigned（IPA 666,213 bytes，不能裝真 iPhone）、
macOS v0.1.4 universal 未公證（DMG 1,487,461 bytes）。

| # | Issue | 嚴重度 | 狀態（逐版） | 下一步 |
|---|---|---|---|---|
| 1 | Bilibili 登入提示擋播放 | 高 | 已修待複測：Android 官方頁提示自動關閉（記住偏好／可切顯示手動登入，不讀傳 Cookie、不代登入）＋嵌入／官方頁播放方式切換；Space／Windows／Extension 登入提示說明；iOS／macOS 登入導向／攔截提示卡。**已知限制：嵌入播放器內提示跨來源無法自動關閉，後路切官方頁** | Android 真機複測官方頁自動關閉與切換；其餘各版裝置／真瀏覽器／Mac 複測說明與提示卡 |
| 2 | 全螢幕字幕／聊天疊加不見或不鋪滿 | 高 | 已修待複測：Android 我方全螢幕網頁全屏鋪滿＋字幕疊加＋返回鍵；Space 容器全螢幕（含字幕）探針實走同框；Windows 本頁全螢幕字幕聊天疊加（三平台移除 iframe allowfullscreen）；Extension 疊加移入全螢幕元素；iOS App 內全螢幕＋旋轉不重載；macOS 字幕浮動視窗全螢幕可見 | 各版真機／裝置／真瀏覽器／Mac 複測全螢幕鋪滿、字幕與聊天同框、返回／退出 |
| 3 | 翻譯延遲偏高、看不出卡在哪一段 | 高 | 已修待複測：Android 斷句停頓不重複計時、partial 先行快速譯文、快取、精修 6 句／3 秒、管線各段耗時診斷；Space 延遲診斷補齊（探針實走數字）＋設定邊界文案修正；Windows／Extension 延遲診斷／標示誠實標示；iOS 延遲診斷＋舊譯文不覆蓋新句；macOS 延遲診斷 | 以真實直播／影片複測體感延遲並回報診斷數字，確認各段耗時合理 |

驗證狀態（建置／沙盒，非真機確認）：Android 61 單元測試＋
assembleRelease＋分 ABI CI 通過；Windows 263 測試 CI 通過；Extension
fixture 測試 CI 通過（另加 workflow 版號把關）；iOS CI 模擬器通過；
macOS CI 通過（另補聊天重播跟隨、番劇選集／多 P 選單、Google client
type 說明與登入錯誤／裝置代碼顯示修正）；Space 探針實走全螢幕同框／
登入說明／診斷數字。

## 前輪五項修正（2026-12-21）

當輪版號：Android v1.6.20、Space space-2026.12.21.6、
Windows v1.6.9 preview、Extension v0.7.4、iOS v0.4.3 unsigned、
macOS v0.1.3 未公證（皆已被上方本輪版號取代）。

**Android**：使用者 2026-12-21 同意處理並同意桌面 UA 載 Bilibili
播放器，v1.6.20 已修正五項並發 prerelease（debug 簽章、分 ABI）。
禁止轉載影片改在 App 內載 Bilibili 官方頁面播放，屬已實作待真機
驗證，不得宣稱已確認可播。

| # | Issue | 嚴重度 | 狀態（逐版） | 下一步 |
|---|---|---|---|---|
| 1 | 下載提示未分①辨識模型 ②翻譯模型，使用者分不清在下載哪一個 | 中 | 六版已修 | 使用者裝置實測下載提示與雲端翻譯流程 |
| 2 | 強制斷句造成字幕被切碎 | 高 | 六版已改停頓／合併／partial／上下文（停頓約 0.8 秒、最大約 7 秒；Space 等待最多約 2.6 秒） | 各版以真實語音實測延遲與斷句手感 |
| 3 | Index-Translate 輸出簡體（目標繁體台灣） | 高 | 六版已修（prompt 指定繁體台灣＋簡轉繁後處理＋殘留偵測） | Android 以原實測情境複驗繁體字幕 |
| 4 | 字尾強制加句點顯示 | 低 | 六版已移除強制句點 | 使用者裝置確認句尾顯示 |
| 5 | Bilibili 嵌入錯誤（主站可播、嵌入失敗／播錯片／幻覺字幕） | 高 | 根因：`BV19AngzXEaF` 的 `no_reprint=1` 禁止轉載，主站可播但嵌入拒絕；另系統性參數不完整（缺 `isOutside`／`aid`／`cid`／`p`）、Mobile UA 載桌面播放器可能回錯誤片、幻覺字幕。熱門抽樣 8 支有 3 支 `no_reprint=1`。六版已修狀態判定／官方格式／幻覺把關；Android 禁止轉載改官方頁面＋桌面 UA 相容（僅 Bilibili）待真機 | Android 以 BV19AngzXEaF 與一般影片複測；iOS 行動 UA mbplayer 路徑與桌面 UA 取捨待真機／使用者決定；不繞過禁止轉載 |

## Android v1.6.21 prerelease（debug 簽章、split ABI、versionCode 411–414）

| Issue | 嚴重度 | 狀態 | 下一步 |
|---|---|---|---|
| 本輪三實測問題已修（v1.6.21，61 單元測試＋assembleRelease＋分 ABI CI 通過，arm64-v8a 29,401,627 bytes）：官方頁登入提示自動關閉、嵌入／官方頁切換、我方全螢幕鋪滿＋字幕疊加＋返回鍵、延遲優化與各段耗時診斷 | 高 | 建置驗證，待真機複測 | 真機複測登入提示自動關閉／記住偏好、全螢幕鋪滿與字幕、翻譯延遲體感與診斷數字 |
| 嵌入播放器內 Bilibili 登入提示無法自動關閉 | 中（已知限制） | 跨來源內容，我方無法操作嵌入內 DOM；已提供嵌入／官方頁播放方式切換作後路 | 提示擋住時切官方頁；不讀傳 Cookie、不代登入 |
| 前輪五項已修（v1.6.20，CI 57 項單元測試＋assembleRelease＋分 ABI 驗證通過） | 高 | 建置驗證，待真機 | 以實測案例複驗：Bilibili `BV19AngzXEaF` 官方頁播放/字幕疊加/全螢幕、一般影片嵌入、Index 繁體、斷句手感、句尾句點、雲端翻譯下載提示 |
| Bilibili 禁止轉載官方頁路徑真機未證（登入牆/跳官方 App/412/全螢幕/內部音訊） | 高 | 已實作＋桌面 UA 相容（僅 Bilibili，介面明示）；不可播時明示＋停管線＋在 Bilibili 開啟 | 使用者裝置複測後回報哪條路通 |
| debug 簽章，安裝前需解除安裝舊版、設定與模型重置 | 中 | 已知，正式 keystore 延後（使用者選定簽章不急） | 使用者決定時照 docs/SIGNING.md 產生 keystore＋四個 secrets |
| PP-OCRv6 small 下載／準確度／速度未經裝置實測 | 中 | 建置驗證 | 使用者裝置實測中文／日文截圖與韓文退回 ML Kit |
| Bilibili 播放／搜尋／彈幕／內部音訊字幕未經裝置實測；番劇搜尋沙盒 0 筆疑地區限制 | 中 | 沙盒驗證 | 台灣網路實測番劇搜尋與 412 風控 |
| Index-Translate 精修替換手感、免費額度／限流無保證 | 低 | 沙盒單句約 1.5 秒 | 長時間使用觀察限流，失敗自動退回 |

## Space space-2026.12.21.8

| Issue | 嚴重度 | 狀態 | 下一步 |
|---|---|---|---|
| .8 已修待複測：雲端翻譯整合（範本讀回驗證／一鍵啟用、WAF 412 處理、全中文 prompt＋殘留把關），見上方專節；正式出口 IP 412 與真機 Bilibili 字幕/彈幕流暢度未驗證 | 高 | 沙盒實打＋探針實走，待使用者複測 | 使用者複測一鍵啟用、Index 繁體與 412 退回明示 |
| .7 本輪已修：容器全螢幕（含字幕）同框、Bilibili 登入提示說明、翻譯延遲診斷補齊、設定邊界文案修正 | 高 | 探針實走全螢幕同框／登入說明／診斷數字，待裝置複測 | 使用者裝置複測全螢幕、登入說明與延遲診斷 |
| 沙盒聽不到跨來源嵌入播放器音訊，貼連結不會自動有字幕 | 高（邊界） | 已明示，靠官方字幕／麥克風／Windows 本地串流 | 維持誠實引導，不假裝可擷取 |
| YouTube 搜尋第三方站台備援需使用者同意、預設關閉，站台穩定性無保證 | 中 | 已實作同意流程 | 觀察站台可用性，失效降級官方金鑰／貼連結 |
| Bilibili 彈幕沙盒出口可能連不上 | 低 | 照實降級 | 正式環境實測收訊 |
| Space 程式不在 repo，文件與本體同步靠人工 | 低 | 已知 | feature/issue 文件照實記錄版號與邊界 |

## Windows v1.6.10 preview（zip 273,399 bytes）

| Issue | 嚴重度 | 狀態 | 下一步 |
|---|---|---|---|
| 本輪已修：本頁全螢幕字幕聊天疊加（三平台移除 iframe allowfullscreen）、Bilibili 登入提示說明、延遲診斷誠實標示 | 高 | 263 測試 CI 通過，待真機 | 真機複測全螢幕疊加、登入提示說明與延遲診斷 |
| 使用者電腦無 Ollama、無雲端金鑰，辨識＋翻譯真機未通 | 高 | 待分階段實測 | 先啟動截圖→裝 Ollama 小模型→連線測試→直播字幕 |
| yt-dlp／ffmpeg LGPL 首次下載約 79MB，需使用者確認 | 中 | 已實作確認下載 | 真機驗證下載／防毒／防火牆 |
| 登入發言未內建 | 低 | 複製貼上為主 | 需要時再評估自建 Client ID |
| preview 未正式簽章／未切正式版 | 低 | 已知 | 真機通過後再決定 |

## Extension v0.7.5（XPI 未簽章，zip／xpi 各 129,848 bytes）

| Issue | 嚴重度 | 狀態 | 下一步 |
|---|---|---|---|
| 本輪已修：全螢幕字幕疊加移入全螢幕元素、登入提示說明、延遲標示、workflow 版號把關 | 高 | fixture 測試 CI 通過，待真瀏覽器 | 真瀏覽器複測全螢幕疊加與登入提示說明 |
| XPI 未簽章，Firefox Android 不能直接安裝 | 中 | 已知，AMO 簽章僅評估未授權 | 使用者決定時走 AMO unlisted 簽章 |
| 真實頁面 DOM 選擇器（聊天／彈幕／搜尋／填框）未驗證 | 中 | fixture 測試通過 | 真瀏覽器實測 YouTube／Twitch／Bilibili 頁面 |
| Index-Translate 直連被 WAF 412，需 Windows 本地版代理 | 低 | 已實作代理路徑 | 真機驗證代理延遲 |

## iOS v0.4.4 unsigned（IPA 666,213 bytes）

| Issue | 嚴重度 | 狀態 | 下一步 |
|---|---|---|---|
| 本輪已修：App 內全螢幕＋旋轉不重載、Bilibili 登入導向攔截提示卡、延遲診斷、舊譯文不覆蓋新句 | 高 | CI 模擬器通過，不能裝真 iPhone | 簽章後真機複測全螢幕、提示卡與延遲 |
| unsigned IPA 不能裝真 iPhone | 高（邊界） | 已明示 | Apple Developer 簽章／TestFlight 才可真機 |
| Bilibili 行動 UA mbplayer 路徑與桌面 UA 取捨未定 | 中 | 本輪已修狀態判定／官方格式／幻覺把關，UA 路徑待定 | 真機驗證後由使用者決定採 mbplayer 或桌面 UA |
| ReplayKit 系統音訊骨架真機未驗證 | 中 | 模擬器測試通過 | 有 iPhone＋簽章後驗證廣播流程 |
| 使用者無 iPhone，無法真機實測 | 中 | 已知 | 維持模擬器驗證標示 |

## macOS v0.1.4 universal 未公證（DMG 1,487,461 bytes）

| Issue | 嚴重度 | 狀態 | 下一步 |
|---|---|---|---|
| ad-hoc 簽章、未公證，Gatekeeper 首次開啟需右鍵「打開」 | 中 | 已明示 | Apple Developer 帳號後照 docs/SIGNING.md 公證 |
| 未真機實測（開發者無 Mac）：播放／搜尋／聊天／ScreenCaptureKit 系統音訊／麥克風／截圖 OCR | 中 | CI 建置＋單元測試 | Mac 使用者驗證核心路徑與權限流程 |
| ad-hoc 簽章每次建置身分不同，更新後螢幕錄製／麥克風權限可能需重新授權 | 低 | 已明示 | 公證後可改善 |
| 本輪已修：聊天重播跟隨接上、番劇選集／多 P 選單、字幕浮動視窗全螢幕可見、登入攔截提示卡、Google client type 說明與登入錯誤／裝置代碼顯示修正、延遲診斷 | 中 | CI 通過，待 Mac 實測 | Mac 複測聊天重播跟隨、選集選單、全螢幕字幕、登入提示卡與延遲診斷 |

## 跨版

| Issue | 嚴重度 | 狀態 | 下一步 |
|---|---|---|---|
| Bilibili 嵌入內登入提示跨來源無法自動關閉 | 中（已知限制） | 六版明示；Android 可切官方頁（提示可自動關閉），其餘各版說明／提示卡引導 | 不讀傳 Cookie、不代登入、不繞存取控制 |
| 簽章／公證未完成：Android debug 簽章、iOS unsigned、macOS 未公證、Extension XPI 未簽章、Windows preview | 中（已知限制） | 皆 prerelease／preview，使用者選定簽章不急 | 正式版門檻見下，待使用者確認 |
| Bilibili 官方字幕需主站登入，匿名取得不到 | 中（邊界） | 六版明示，無軌走各版 ASR | 維持，不貼 Cookie |
| Bilibili 番劇地區限制／412 風控 | 中 | 明示＋官方搜尋頁備援 | 台灣網路實測 |
| Index-Translate 免費額度／限流／可用性無官方保證 | 中 | 非預設、失敗退回 | 觀察，必要時自架權重 |
| codec/HLS 替代方案延後 | 低 | 見 docs/issues/2026-12-19-codec-alternatives.md | 觸發條件成立再評估 |

## 改善待辦（依既定優先序）

1. 更新檢查
2. 聊天關鍵字醒目／過濾
3. Super Chat／會員提醒與置頂區
4. 聊天翻譯 TTS
5. 常用語快捷
6. 背景／PiP 聊天持續更新
7. 一鍵診斷匯出
8. 正式簽章（Android keystore、iOS 簽章、macOS 公證、Extension AMO）——使用者選定延後

## 正式版門檻（目前皆 prerelease，待使用者確認）

目前六版皆為 prerelease／preview／unsigned／未公證／XPI 未簽章，
**尚未切正式版、不刪既有 Release**。切正式版待使用者確認，至少包含：
Android 正式 keystore（現 debug 簽章，安裝需解除安裝舊版）、各版
真機／裝置／真瀏覽器／Mac 複測通過（本輪三實測問題）、iOS 簽章
（Apple Developer／TestFlight，現 unsigned 不能裝真 iPhone）、
macOS 公證（現未公證）、插件 AMO 簽章（現 XPI 未簽章）。
