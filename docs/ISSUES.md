# 愛翻譯（AI 翻譯）已知 Issue 與待辦彙總

更新：2026-12-21（本輪五項修正逐版狀態見下；Android 阻塞原因明示）。GitHub PAT 無 Issues 權限（曾 403），issue 以本文件
彙總為主，不假裝已建 GitHub Issue。嚴重度：高＝擋核心路徑；
中＝影響體驗／需使用者配合；低＝改善項。

## 本輪五項修正（2026-12-21）

最終版號：Android v1.6.19（未修正）、Space space-2026.12.21.6、
Windows v1.6.9 preview、Extension v0.7.4、iOS v0.4.3 unsigned、
macOS v0.1.3 未公證。

**Android 阻塞原因**：Android 程式修正被執行風險檢查擋下，尚未修正；
須待使用者同意後才能進行修正與發版。在同意前，Android v1.6.19
以下五項皆維持未修正狀態，不得宣稱已修。

| # | Issue | 嚴重度 | 狀態（逐版） | 下一步 |
|---|---|---|---|---|
| 1 | 下載提示未分①辨識模型 ②翻譯模型，使用者分不清在下載哪一個 | 中 | Space／Windows／Extension／iOS／macOS 已修；Android 待修 | 使用者同意後修 Android 並實測下載提示順序 |
| 2 | 強制斷句造成字幕被切碎 | 高 | Space／Windows／Extension／iOS／macOS 已改停頓／合併／partial／上下文（停頓約 0.8 秒、最大約 7 秒；Space 等待最多約 2.6 秒）；Android 待修 | 使用者同意後修 Android；各版以真實語音實測延遲與斷句 |
| 3 | Index-Translate 輸出簡體（目標繁體台灣） | 高 | Space／Windows／Extension／iOS／macOS 已修（prompt 指定繁體台灣＋簡轉繁後處理＋殘留偵測）；Android 待修（使用者實測出問題版） | 使用者同意後優先修 Android 並以原實測句複驗 |
| 4 | 字尾強制加句點顯示 | 低 | Space／Windows／Extension／iOS／macOS 已移除強制句點；Android 待修 | 使用者同意後修 Android |
| 5 | Bilibili 嵌入錯誤（主站可播、嵌入失敗／播錯片／幻覺字幕） | 高 | 根因：`BV19AngzXEaF` 的 `no_reprint=1` 禁止轉載，主站可播但嵌入拒絕；另系統性參數不完整（缺 `isOutside`／`aid`／`cid`／`p`）、Mobile UA 載桌面播放器可能回錯誤片、幻覺字幕。熱門抽樣 8 支有 3 支 `no_reprint=1`。Space／Windows／Extension／iOS／macOS 已修狀態判定／官方格式／幻覺把關；Android 待修 | 使用者同意後修 Android；iOS 行動 UA mbplayer 路徑與桌面 UA 取捨待真機／使用者決定；禁止轉載影片明示狀態、不繞過 |

## Android v1.6.19（本輪未修正）

| Issue | 嚴重度 | 狀態 | 下一步 |
|---|---|---|---|
| 本輪五項（下載提示分①②、斷句、Index 簡體、字尾句點、Bilibili 嵌入）未修正 | 高 | 程式修正被執行風險檢查擋下，待使用者同意 | 使用者同意後修正、建置、發版並以實測案例複驗（尤其 Index 簡體與 Bilibili `BV19AngzXEaF`） |
| debug 簽章，安裝前需解除安裝舊版、設定與模型重置 | 中 | 已知，正式 keystore 延後（使用者選定簽章不急） | 使用者決定時照 docs/SIGNING.md 產生 keystore＋四個 secrets |
| PP-OCRv6 small 下載／準確度／速度未經裝置實測 | 中 | 建置驗證 | 使用者裝置實測中文／日文截圖與韓文退回 ML Kit |
| Bilibili 播放／搜尋／彈幕／內部音訊字幕未經裝置實測；番劇搜尋沙盒 0 筆疑地區限制 | 中 | 沙盒驗證 | 台灣網路實測番劇搜尋與 412 風控 |
| Index-Translate 精修替換手感、免費額度／限流無保證 | 低 | 沙盒單句約 1.5 秒 | 長時間使用觀察限流，失敗自動退回 |

## Space space-2026.12.21.6

| Issue | 嚴重度 | 狀態 | 下一步 |
|---|---|---|---|
| 沙盒聽不到跨來源嵌入播放器音訊，貼連結不會自動有字幕 | 高（邊界） | 已明示，靠官方字幕／麥克風／Windows 本地串流 | 維持誠實引導，不假裝可擷取 |
| YouTube 搜尋第三方站台備援需使用者同意、預設關閉，站台穩定性無保證 | 中 | 已實作同意流程 | 觀察站台可用性，失效降級官方金鑰／貼連結 |
| Bilibili 彈幕沙盒出口可能連不上 | 低 | 照實降級 | 正式環境實測收訊 |
| Space 程式不在 repo，文件與本體同步靠人工 | 低 | 已知 | feature/issue 文件照實記錄版號與邊界 |

## Windows v1.6.9 preview

| Issue | 嚴重度 | 狀態 | 下一步 |
|---|---|---|---|
| 使用者電腦無 Ollama、無雲端金鑰，辨識＋翻譯真機未通 | 高 | 待分階段實測 | 先啟動截圖→裝 Ollama 小模型→連線測試→直播字幕 |
| yt-dlp／ffmpeg LGPL 首次下載約 79MB，需使用者確認 | 中 | 已實作確認下載 | 真機驗證下載／防毒／防火牆 |
| 登入發言未內建 | 低 | 複製貼上為主 | 需要時再評估自建 Client ID |
| preview 未正式簽章／未切正式版 | 低 | 已知 | 真機通過後再決定 |

## Extension v0.7.4

| Issue | 嚴重度 | 狀態 | 下一步 |
|---|---|---|---|
| XPI 未簽章，Firefox Android 不能直接安裝 | 中 | 已知，AMO 簽章僅評估未授權 | 使用者決定時走 AMO unlisted 簽章 |
| 真實頁面 DOM 選擇器（聊天／彈幕／搜尋／填框）未驗證 | 中 | fixture 測試通過 | 真瀏覽器實測 YouTube／Twitch／Bilibili 頁面 |
| Index-Translate 直連被 WAF 412，需 Windows 本地版代理 | 低 | 已實作代理路徑 | 真機驗證代理延遲 |

## iOS v0.4.3 unsigned

| Issue | 嚴重度 | 狀態 | 下一步 |
|---|---|---|---|
| unsigned IPA 不能裝真 iPhone | 高（邊界） | 已明示 | Apple Developer 簽章／TestFlight 才可真機 |
| Bilibili 行動 UA mbplayer 路徑與桌面 UA 取捨未定 | 中 | 本輪已修狀態判定／官方格式／幻覺把關，UA 路徑待定 | 真機驗證後由使用者決定採 mbplayer 或桌面 UA |
| ReplayKit 系統音訊骨架真機未驗證 | 中 | 模擬器測試通過 | 有 iPhone＋簽章後驗證廣播流程 |
| 使用者無 iPhone，無法真機實測 | 中 | 已知 | 維持模擬器驗證標示 |

## macOS v0.1.3 未公證

| Issue | 嚴重度 | 狀態 | 下一步 |
|---|---|---|---|
| ad-hoc 簽章、未公證，Gatekeeper 首次開啟需右鍵「打開」 | 中 | 已明示 | Apple Developer 帳號後照 docs/SIGNING.md 公證 |
| 未真機實測（開發者無 Mac）：播放／搜尋／聊天／ScreenCaptureKit 系統音訊／麥克風／截圖 OCR | 中 | CI 建置＋單元測試 | Mac 使用者驗證核心路徑與權限流程 |
| ad-hoc 簽章每次建置身分不同，更新後螢幕錄製／麥克風權限可能需重新授權 | 低 | 已明示 | 公證後可改善 |
| 聊天重播介面跟隨、番劇選集選單未做完整（首版先載入第一集） | 低 | 部分支援 | 依使用回饋補齊 |

## 跨版

| Issue | 嚴重度 | 狀態 | 下一步 |
|---|---|---|---|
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
8. 正式簽章（Android keystore、iOS/macOS 公證、Extension AMO）——使用者選定延後
