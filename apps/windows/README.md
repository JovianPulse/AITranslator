# 愛翻譯（AI 翻譯）（本地版）

在你的 Windows 電腦上擷取**公開**直播的音訊，即時語音辨識＋AI 翻譯，字幕疊在播放器上，手機可連區網看字幕。
Python 3.10+ 標準函式庫核心、零必裝依賴。不繞過 DRM／登入／付費牆，不自動化登入帳號，只處理公開內容。

> 本地版不能直連 Muse 內建模型。即時翻譯需要你自己的本地或雲端模型（見下方供應商設定）；未設定時程式會明講缺什麼，不會產生假字幕。

> 現行版 v1.6.21 prerelease（2026-12-26）：B站登入不再假成功（掃碼後驗證帳號才顯示成功、失效清除引導重登、狀態分已登入/未登入/已失效/未確認）＋播放器邊界講清（QR 登入不套用嵌入 iframe，30 秒試看引導同瀏覽器登入 bilibili.com 後重載/降 480P/360P/官方頁）＋留言原文先顯示譯文後補、長留言不截斷、去重、獨立捲動、B站失效退匿名與 412 引導（插件代理形狀不變）＋Google/Twitch 無死按鈕盤點。418 測試全過＋真連線公開留言（見 Release）；真帳號掃碼、登入後官方字幕、播放超過 30 秒與 Windows 真機待實測。覆蓋更新保留 `data/` 設定/金鑰/登入。
>
> v1.6.20 prerelease（2026-12-24）：②文字翻譯新增 PLaMo 3 Translate／Hy-MT3 一鍵範本（預設品質級、自填金鑰遮罩保存、非預設、不改①辨識，價格／授權／資料送出各一句，失敗退回原引擎明示）＋本地翻譯模型目錄四級（預設推薦品質級 8B／7B、記憶體不足降級、0.8B 低階備選，官方 HF 連結確認才下載、不打包權重）＋llama.cpp／Ollama 本地端點範本＋說明精簡。兩者純文字翻譯，圖文先 OCR。403 測試全過（mock，不打真 API）；真金鑰、真 GGUF 與 Windows 真機待實測，不宣稱真 API 已通。覆蓋更新保留 `data/` 設定與金鑰。
>
> v1.6.18（2026-12-21）疊加按鈕不壓四角＋聊天可捲動＋播放設定面板：一般畫面移除播放器內字幕開關（改播放器下方控制列，不再壓左上頭像/標題）；全螢幕/頁內放大改右側中段可收合「愛翻譯」控制列（字幕/翻面/聊天疊加/播放設定/退出集中右邊中間，進全螢幕展開約 6 秒自動收合），不壓右上 CC/設定齒輪、左上標題、右下控制列，退出鈕在列內可按（也可 Esc）；聊天疊加移左側中段（上下避開控制區）改可捲動看歷史。聊天清單與疊加捲動隔離（不與頁面打架），上滑看歷史新訊息不強制跳底、顯示「↓ 回到底部（N則新訊息）」，回底部恢復跟隨；重播 seek 重新對齊不強制跳底。新增「⚙ 播放設定」面板（下方控制列＋全螢幕控制列，置中不壓四角）：速度/音量/靜音能控制才啟用（YouTube IFrame API、HLS 直接控制；Twitch/Bilibili 嵌入無控制 API 明示不能調並引導播放器設定/官方頁，不假裝），含翻譯字幕開關、官方 CC 引導（嵌入已帶 cc_load_policy、按播放器 CC）、全螢幕/放大/翻面/聊天疊加入口。畫質白話：突然變差多半是自動畫質依即時網速降檔，齒輪可手動選較高畫質但嵌入選項有限，程式指定/鎖定畫質 API 已被 YouTube 棄用不生效、無法強制鎖定，穩定高畫質請開官方頁面/App；目前畫質/解析度讀得到才顯示、讀不到不假造。介面減雜：首屏只留播放器＋字幕＋主要控制，長說明收進「說明」展開、引擎一行摘要（精修細節進診斷展開）、聊天說明與統計收合只留狀態一行，功能不刪、四入口順序不變。preview prerelease，Windows 真機/真瀏覽器待使用者實測。
>
> v1.6.17（2026-12-21）自我測試＋雲端檢查＋翻面＋留言＋登入盤點＋Bilibili QR 掃碼登入：設定頁①「一鍵測試本地模型」用內建已知答案測試音（SenseVoice 官方範例日文＋中文，Apache-2.0）走引擎就緒檢查（缺什麼明示大小與下一步、不自動下載）→辨識原文與預期對照判定→翻譯繁中把關，每步狀態/耗時、失敗白話＋下一步、原始錯誤收診斷；判定分全部通過／辨識通過翻譯失敗／翻譯未設定（引導 B站 AI 翻譯免金鑰，不判模型故障）／辨識失敗／未就緒，不需麥克風、可取消。雲端檢查：Index-Translate 存入讀回、引擎顯示與實際一致、瀏覽器標頭、412 白話退回、台灣繁體把關（沙盒真連線約 1.0 秒無殘留）。全螢幕/放大「⇋ 翻面」兩方向（直式轉橫向 ±90°、橫式 180°），字幕聊天跟著翻、不重載、記住方向。影片留言區 YouTube（自寫 Innertube）/Bilibili（公開評論 WBI）：作者/時間/按讚/置頂、原文譯文切換、熱門最新、載入更多、回覆串，翻譯批次快取去重、繁中不重翻、簡轉繁，Twitch 明示不適用；插件備援端點 `POST /api/extension/comments`（對齊插件 v0.7.6，token/CORS/PNA 沿用，匿名抓取不讀 Cookie，412 白話 error_code）。Bilibili QR 掃碼登入（180 秒、狀態白話、session DPAPI 加密只存本機只送 bilibili.com、登出清除；官方字幕軌/留言彈幕發言預覽確認；passport 非官方文件端點明示；QR 用 Nayuki qrcodegen MIT）。登入入口盤點無死按鈕（Twitch 引導展開/失敗明示/授權頁被擋提示、Google/Twitch 直接發言未內建可按說明＋複製開官方備援、B站官方開啟未載入明示）。343 測試全過＋沙盒真連線（留言/QR/Index/自我測試 tiny＋Index 全部通過/插件代理 HTTP 200）；Windows 真機、真帳號掃碼、手機翻面手感待使用者實測。preview prerelease。
>
> v1.6.16（2026-12-21）對話翻譯對方語音同型查證與修正：本地版 SenseVoice 走原生 sherpa-onnx（`from_sense_voice` 語言字串＋`accept_waveform` 浮點取樣），不手組 ONNX tensor，空間版 `tensor(int64)`/`int32` 型別錯誤在本地版不成立——沙盒以官方 SenseVoice int8 模型＋已知答案測試音實跑繁中/日文/英文/韓文/粵語皆辨識成功（對方日文路徑正常），faster-whisper tiny 實跑中/日/英/韓亦成功。查到同家族語言參數缺口並修正：SenseVoice 目錄漏粵語（yue）與 zh 導致被擋，補齊語言對照、對話/語音選單新增粵語；whisper.cpp 補漏傳的 `-l` 語言參數；各引擎語言代碼統一（zh-TW→zh、ja/ko/en/yue 原碼）。Breeze 只適用台灣華語＋英文、對方說日文時，辨識失敗自動退到其他已就緒引擎（已下載 SenseVoice/Breeze、已設定 whisper.cpp/雲端 STT、已快取 faster-whisper，不偷偷下載大模型），畫面明示實際辨識引擎與退路原因，每引擎只試一次、失敗冷卻 60 秒防重試迴圈（沙盒實跑 Breeze+日文→自動退 SenseVoice 真模型辨識成功）。辨識錯誤白話化：只顯示原因＋下一步，原始訊息收進「診斷詳情」。314 測試全過；Windows 真機對話對方說日文待使用者複測。preview prerelease。
>
> v1.6.15（2026-12-21）全螢幕有感＋嵌入同頁 AI 語音翻譯：全螢幕按鈕移入播放器正下方控制列「⛶ 全螢幕（字幕＋聊天）」，旁加「頁內放大（含字幕）」直接按鈕（立刻鋪滿視窗、不經系統全螢幕）與即時狀態列（系統全螢幕/頁內放大/一般大小、退出方式）；按鈕旁講清 YouTube/Twitch/Bilibili iframe 刻意不給全螢幕權限（播放器內全螢幕字幕聊天留在 iframe 外，用我們的全螢幕/放大才有字幕）。桌面保留系統全螢幕，2.5 秒逾時/拒絕自動降級頁內放大不重載播放器、字幕聊天保留、Esc/右上角退出。嵌入可播影片（YouTube/Twitch/Bilibili/HLS）播放器下方直接出現「AI 語音翻譯（同頁麥克風字幕）」：本頁播放開喇叭（不要戴耳機）→按「開始 AI 語音翻譯」允許麥克風→麥克風聽喇叭即時辨識翻譯，字幕同時疊播放器（全螢幕/放大可見）與面板大字幕＋歷史；實際來源瀏覽器麥克風聽喇叭聲（無 WASAPI 系統音訊，不假裝有）。①STT②翻譯實際引擎與下載標示誠實顯示（雲端翻譯不需下載、本地辨識模型需下載），未設定明示缺什麼；無聲音不送辨識不幻覺、斷句/繁體/句尾規則沿用。官方字幕自動檢查優先；開始翻譯失敗就地顯示原因並導向同頁麥克風，不再只跳 alert。303 測試全過＋Node stub 實跑狀態機/面板；Windows 真機/真麥克風/喇叭待實測。preview prerelease。
>
> v1.6.14（2026-12-21）新增「官方開啟＋麥克風字幕」模式（禁止轉載/不可嵌入替代路）：Bilibili 禁止轉載（rights.no_reprint=1）、地區/會員付費、番劇無集數或嵌入參數不完整時，第一眼顯示三步——①在 Bilibili 官方頁播放（開喇叭）②切回本頁按「開始聆聽」③麥克風聽喇叭聲音即時辨識翻譯大字幕（原文＋譯文）。只開官方頁，不代理/抽串流/繞過限制；禁止轉載仍不載嵌入、不啟動公開音訊管線。系統音訊盤點：本地版沒有 WASAPI loopback/系統音訊擷取，實際來源是瀏覽器麥克風聽喇叭聲，明示不要戴耳機（耳機聲音麥克風聽不到），不假裝有系統音訊。辨識沿用①STT（faster-whisper/Breeze/SenseVoice/whisper.cpp/雲端 STT，顯示實際引擎）、翻譯沿用②（含已啟用 B站 AI 翻譯，未啟用不送出）；前端音量停頓約 0.8 秒/最長約 7 秒切段＋後端斷句合併/上下文/繁體/句尾不強制句點；無聲音不送辨識（前端門檻＋後端語音秒數把關）不幻覺；音量條與狀態分清有無收到聲音與辨識有無回字；麥克風權限拒絕/無裝置/占用/非 localhost 白話明示下一步。297 測試全過（新增 11 項：入口條件/狀態機/無聲不送辨識/權限文案/引擎標示）＋Node stub 實跑入口渲染；Windows 真機/真瀏覽器/真麥克風待使用者實測，不宣稱真機確認。preview prerelease。
>
> v1.6.13（2026-12-21）Bilibili 嵌入播放器被覆寫 bug 修正：影片頁 loadPlayer 把官方嵌入 iframe（或禁止轉載白話說明＋「在 Bilibili 開啟」）放進播放器區後，後段平台分支對 Bilibili 也落入最後 else 覆寫成「此平台無法嵌入播放」——可嵌入影片看不到播放器、禁止轉載也看不到原因與替代路（Node DOM stub 實跑舊版證實）。改為 Bilibili 分支完整處理不再被覆寫。搜尋結果分批查證 rights.no_reprint 標示「禁止轉載 · 嵌入不能播」/「可嵌入播放」（搜尋介面不回 rights，逐支查證＋快取＋自我限流，查不到標未知）；view 查詢失敗缺 aid/cid 時 pagelist 補 cid、仍缺明示嵌入參數不完整。286 測試全過＋Node DOM stub 實跑 loadPlayer 五情境＋沙盒真連線查證 BV19AngzXEaF 禁止轉載 blocked、可嵌入影片完整參數；Windows 真機/真瀏覽器待使用者實測，不宣稱真機確認。preview prerelease。
>
> v1.6.12（2026-12-21）全螢幕防卡住（查證空間版同型問題）：我方按鈕舊版裸 await requestFullscreen/exitFullscreen 無逾時/防連按/進入驗證，拒絕只留字、全螢幕內無退出按鈕、強制開啟聊天疊加退出不還原；v1.6.12 全修（2.5 秒逾時、防連按、進入/退出驗證、右上角退出按鈕、Esc 還原疊加開關、webkit/moz 前綴），瀏覽器拒絕/逾時自動降級頁內放大（不移動/重載 iframe、播放不中斷、字幕與聊天疊加保留、明示非系統全螢幕、可退出/Esc 還原）。iframe 維持不給 fullscreen/allowfullscreen（v1.6.10 刻意設計：播放器內全螢幕會讓字幕/聊天疊加留在 iframe 外；我方全螢幕對本頁 playerWrap 呼叫、不需要 iframe 權限，補上反而讓疊加消失）。280 測試全過＋JS 狀態機 Node DOM stub 實跑（拒絕降級/逾時/連按/webkit 前綴/退出失敗/遲到接管/反覆進出）通過；Edge/Chrome/Firefox 真瀏覽器與 Windows 真機待使用者實測（尚未測試本地版，不宣稱真機確認）。Index 非預設等既有設定不變、ffmpeg 維持 LGPL 外部下載不內建。preview prerelease。
>
> v1.6.11（2026-12-21）B站 AI 翻譯（Index-Translate）與 AI 雲端翻譯設定全面修正：設定頁「② 文字翻譯」最上方直接顯示「B站 AI 翻譯（Index-Translate，免費免金鑰）」卡片（啟用/停用＋目前引擎狀態），影片頁播放器附近顯示目前翻譯引擎與啟用/停用/設定入口，版號在設定頁可見。供應商範本（Ollama/LM Studio/OpenAI 相容/OpenRouter/B站 AI 翻譯/自訂）改走後端原子套用＋寫入後讀回驗證，失敗明示並還原、不再看起來已設定實際用舊引擎；啟用 B站 AI 翻譯設為主要引擎（既有供應商備援）、停用退回既有引擎，供應商標籤與端點不一致不冒充 Index-Translate。Index 請求統一帶瀏覽器 UA＋Referer/Origin（字幕/精修/官方字幕/聊天彈幕/搜尋/圖文/純文字/模型清單/連線測試/插件代理），HTTP 412 白話明示流量管制/限流、不無限重試、退回既有引擎。Prompt 全中文明示繁體中文（台灣）不用粵語書面語，簡體＋粵語殘留偵測重試、仍粵語退回備援；台灣詞彙補實時→即時、視頻→影片等。端點貼完整 /chat/completions 或漏填 https:// 自動校正；切換範本舊建議模型不殘留；連線測試模型不在清單明示未確認。Index 非預設、啟用明示文字/圖片送 Bilibili、免金鑰不填假金鑰、不改①語音轉文字、金鑰本機遮罩不匯出；ffmpeg 維持 LGPL 外部下載不內建。preview prerelease，275 測試＋沙盒真連線實打各路徑通過，Windows 真機待使用者實測（尚未測試，不宣稱真機確認）。
>
> v1.6.10（2026-12-21）全螢幕整合＋Bilibili 登入提示明示＋延遲診斷誠實化：嵌入播放器（YouTube/Twitch/Bilibili iframe）不再給 `allowfullscreen`、HLS 影片 `controlslist=nofullscreen`，避免用播放器內全螢幕時翻譯字幕與聊天疊加被留在跨來源 iframe 外看不到也切不了；改用本頁「全螢幕＋聊天疊加」按鈕（字幕開關、字幕、聊天疊加都在全螢幕內）。Bilibili 官方嵌入若跳登入提示，介面明示可關閉提示繼續匿名播放（畫質/官方字幕軌可能受限）、本程式不代登入不讀 Cookie、要登入按「在 Bilibili 開啟」到官方頁。延遲診斷改標「估算上限（切塊＋排隊/辨識＋翻譯；顯示延遲未量測）」，移除寫死 0ms 的假顯示分段。preview prerelease，Windows 真機待實測（沙盒單元測試驗證）。
>
> v1.6.9（2026-12-21）Bilibili 播放錯誤與幻覺字幕修正：播放前以公開 view/season/live API 查狀態（code/message/state/rights），影片不存在/已下架（-404 等）、地區/會員/付費（-403）、UP 主禁止轉載（`rights.no_reprint=1`，主站可播但外鏈嵌入回錯誤頁）、番劇無可播集數時不再載入官方錯誤頁 iframe，白話明示原因＋下一步＋「在 Bilibili 開啟」備援並停止字幕管線；付費/地區標示但公開介面正常時照常嵌入並警告。嵌入改官方分享碼格式 `isOutside=true&aid=&bvid=&cid=&p=`（實證只給 bvid 缺 aid/cid 會進官方錯誤頁；複現 BV19AngzXEaF 官方頁可播、view 正常），多 P cid 以 view pages 校正（錯誤/過期 cid 修正、p 超界夾回）、番劇 ss 先解析 episodeId 再嵌入。無聲幻覺把關：音訊塊量測語音秒數，語音不足約 0.35 秒不送辨識；faster-whisper/Breeze 低信心段（no_speech_prob＋avg_logprob）丟棄；插件送來音訊同樣先量測靜音。保留 v1.6.8 四項修正。preview prerelease，Windows 真機待實測。
>
> v1.6.8（2026-12-21）四項修正：①**下載分清**——介面分「① 語音轉文字（辨識）」「② 文字翻譯」並各顯示引擎與是否需下載；雲端翻譯（含 Index-Translate 範本）顯示「不需下載模型」（只送文字），本地 STT 卡標「語音辨識模型，不是翻譯模型」＋大小用途，yt-dlp/ffmpeg 標串流擷取元件、Tesseract 標 OCR 語言包；官方字幕/聊天彈幕/搜尋/純文字/圖文/已設雲端 STT 不被下載提示擋，無官方字幕且未設雲端 STT 才三選一（下載本地辨識/設定雲端辨識/只看官方字幕與聊天）。②**斷句**——不再每塊強制一句：以停頓約 0.8 秒＋句末標點＋最大累積約 7 秒/60 字定稿，固定切塊只作上限；partial 原文先顯示、定稿譯文替換，短碎片合併，日文は・が・を・に・て形與中文因為/但是/所以結尾延續，翻譯附前 1–2 句上下文（prompt 只翻新句），字幕最短停留約 1.2 秒、最多兩行，診斷顯示斷句原因/等待/合併數；官方字幕/聊天/搜尋/純文字不套用，對話/語音整段定稿不變。③**繁體**——各路徑 prompt 明示「繁體中文（台灣）」禁止簡體，輸出共用簡→繁＋台灣詞彙後處理（软件→軟體、视频→影片、网络→網路；自建對照表擴充，未內嵌 OpenCC 字典），仍殘留簡體專用字診斷計數並重試一次；zh-CN 不誤轉、原文不轉。④**句尾句點**——字幕顯示移除強制句尾「。」/「.」（問號/驚嘆/省略號保留，小數點/縮寫不誤刪），逐字稿/匯出保留完整標點，partial 不加句點，碎片合併先去假句點，prompt 明示未完句不補完整句。preview prerelease，Windows 真機待實測。
>
> v1.6.7（2026-12-21）三項精修：①**雙軌精修字幕**——快速軌既有引擎即時顯示不等待；已啟用 Bilibili Index-Translate 範本時，精修軌批次（10 句或 6 秒）依前後文/角色名/術語表重譯，回來只替換對應句（逐字稿保留原文與快速譯文、標示實際引擎與精修狀態，不跳動錯位），編號/行數對齊驗證、不一致逐句重試或保留快速譯文，限流（429/412）/逾時/離線自動降載停用精修 120 秒並明示；可開關，未啟用 Index 範本不送出。適用 ASR 原文字幕（YouTube/Twitch/Bilibili 音訊辨識）與 Bilibili 官方字幕（播放位置附近 20 句視窗精修，不整部送出）。②**搜尋結果翻譯**——Bilibili/YouTube/Twitch 結果標題/簡介/頻道（UP主）批次翻譯成目標語言（快取去重、簡中轉繁本地處理），可切換原文/譯文，失敗保留原文不擋搜尋播放；關鍵字可先翻簡體中文/日文/英文預覽（可見可改，按下才用譯文搜尋，不偷改）。③**Bilibili 直播彈幕翻譯＋發言草稿語氣**——匿名 WebSocket 接公開彈幕（`getDanmuInfo` 免登入 token、uid=0、不擷取 Cookie、不冒充登入；未登入暱稱由官方遮罩、彈幕文字可讀），沿用聊天預設（語系偵測/去重/忙碌抽樣/重要優先/原文+譯文），快速軌先顯示、Index 精修俚語後替換，接不到照實降級；發言草稿新增禮貌/口語/粉絲聊天語氣，先預覽確認、沿用複製貼上不自動送出。preview prerelease，Windows 真機待實測（沙盒匿名實測：彈幕認證 code 0 並實收 DANMU_MSG、精修批次 3 句約 2.8 秒對齊替換、搜尋簡轉繁 13 欄位 4ms、草稿語氣可用）。
>
> v1.6.6（2026-12-21）Index-Translate 一鍵範本正式化：名稱「Bilibili Index-Translate（免費公開 API，免申請）」，一鍵只設定翻譯端點與模型，OCR/圖文視覺同步套用並標用途，不改 STT；免金鑰公開端點正式支援、不要求假金鑰。套用前後明示文字/圖片送 Bilibili、額度/限流/可用性無保證、失敗退回既有引擎；不自動預設。字幕/聊天彈幕/圖文分開 prompt（字幕繁中台灣用語、只輸出譯文、保留行數/順序/專名/術語表，批次行數不一致逐句重試或退回）；連線測試一鍵驗證文字翻譯，圖文另報端點/模型狀態。新增插件代理端點 `POST /api/extension/index-translate`（區網 token 保護，本地版後端以自訂 UA 呼叫，插件不必直連被 extension Origin WAF 412 擋下；不移除 Origin、不繞風控）。preview prerelease，Windows 真機待實測。
>
> v1.6.5（2026-12-21）修正 Bilibili Index-Translate 範本整合（依評估報告實測）：內建繁體中文（台灣用語）prompt 模板（官方 prompt 只寫「中文」會輸出簡體）、temperature 0、enable_thinking=false、自訂 User-Agent（urllib 預設 UA 會被 WAF 回 412）；併發 1、批次 15 句、失敗退回既有引擎。單句實測延遲 1.3–2.2 秒、批次 15 句約 6.5 秒；官方無限流/條款/SLA 明示，文字會送 Bilibili，非預設、不取代既有雲端模型，不能取得站內 AI 字幕或影片音訊。preview prerelease，Windows 真機待實測。
>
> v1.6.4（2026-12-21）新增 Bilibili（影片／直播／番劇影視／搜尋／翻譯字幕）：貼 BV/av、b23.tv 短連結、多 P（p/cid）、番劇/影視 ep/ss、直播房間連結或分享文字即可解析，官方外鏈播放器 `player.bilibili.com/player.html`（bvid/aid/cid/p/t/danmaku）與官方直播嵌入 `live.bilibili.com/blanc` 播放，彈幕可開關且翻譯字幕疊在 iframe 外層不被遮住；地區/大會員/付費/下架由官方播放器如實顯示，不繞過。搜尋卡選 Bilibili 可搜影片/直播/番劇/影視（自寫最小 WBI 簽名、免登入免金鑰、快取＋自我限流、排序、下一頁、歷史、點結果播放；關鍵字會送到 Bilibili 並標示；412/風控/介面變更明示並給 Bilibili 搜尋頁備援，不顯示假結果；未用 GPL bilibili-api-python）。翻譯字幕先查官方 CC/AI 字幕軌：匿名取得得到就解析時間軸翻譯（雙語/隱藏/延遲校正沿用字幕顯示設定），匿名查不到明示可能需登入主站、不要求貼 SESSDATA/Cookie，退回既有 yt-dlp/ffmpeg 公開音訊→STT→翻譯；官方播放器無可靠進度回報，官方字幕用可校正本地計時同步（開始/暫停/±5 秒/手動秒數），seek/暫停/切 P/切集重新對位。不實作主站 Cookie 登入：官方 OAuth 不等於主站登入、不能解鎖大會員/付費/地區/字幕軌；不繞 DRM/地區/會員/付費/年齡/風控，不偽造指紋。另加可選翻譯供應商範本「Bilibili Index-Translate（免費公開 API，免申請）」（預填 `https://index-translate.bilibili.com/v1` 與 `Index-Translate-35B-A3B`、免金鑰；非預設、不覆寫既有模型，免費公開服務無 SLA、沙盒實測延遲約 10 秒級，失敗退回既有引擎；只能翻譯文字，不能取得站內 AI 字幕或影片音訊）。preview prerelease，Windows 真機播放/彈幕/同步待實測。
>
> v1.6.3（2026-12-20）同步 Android v1.6.15：Twitch 搜尋兩層。①免金鑰公開目錄備援：精確頻道 `user(login)`／精確分類 `game(name)` 直播＋熱門與中／日／英／韓目錄首頁（各 30）關鍵字過濾，介面明講**非全站搜尋**、零結果誠實提示並直接給官方登入引導入口；`searchFor` 已被 integrity check 擋下，不偽造 integrity、不冒充登入、不繞驗證。②Twitch 官方登入（裝置代碼 device code，免 Secret、免 redirect）：搜尋卡選 Twitch 後未設定時直接給逐步引導（註冊應用程式→複製 Client ID→貼回→`twitch.tv/activate` 輸入代碼，一般用戶照步驟做，約 3 分鐘）；登入後官方 Helix `search/channels`（`live_only`＋分頁 cursor）全站搜尋，token 與聊天發言共用、scope 最小只取 `user:write:chat`（登入發言本身本版仍未接上、明講）。token 只存本機 `data/twitch_auth.json`（Windows 以 DPAPI 加密綁目前使用者、非 Windows 權限限制檔案並明示），不進設定匯出、畫面不顯示，登出清除並向 Twitch 撤銷；舊版 Client ID/Secret（client credentials）備援保留。preview prerelease，Windows 真機與真帳號登入待實測。
>
> v1.6.2（2026-12-20）同步 Android v1.6.14：①翻譯字幕隱藏開關——播放器左上角明顯「字幕：開/關」＋播放器下方與「進階：字幕顯示」同步開關，偏好存設定 `subtitle_visible` 記住，本頁全螢幕（整個播放區）也能切；隱藏只藏字幕疊加，聊天不受影響。用 YouTube 播放器內全螢幕時疊加在跨來源 iframe 外、無法顯示或切換，請用本頁全螢幕按鈕（誠實標示）。②頁面順序以觀眾體感重排：四入口（影片→對話→語音→畫面截圖文字，順序不變，改 2×2 緊湊）→直播連結→播放器（首屏可見）→開始翻譯/字幕開關緊鄰播放器→聊天→搜尋（預設收合、偏好 `search_collapsed`，點結果/載入後自動收合並捲到播放器）→字幕顯示/逐字稿；設定在上方導覽。舊順序搜尋/貼連結分頁大區塊在播放器之前。③依裝置閱讀：觸控高度≥48px、字體 16px/行距 1.55、鍵盤捲動留白不遮輸入框、手機直向常用按鈕在播放器正下方拇指可及、橫向（矮螢幕）播放＋聊天並排（疊加仍可用）、大螢幕/平板限寬 880px 置中。preview prerelease，Windows 真機待實測。
>
> v1.6.1（2026-12-20）同步 Android v1.6.12/v1.6.13：聊天三狀態（直播中聊天／直播存檔聊天重播／一般影片無聊天室），重播用 Innertube `live_chat/get_live_chat_replay` continuation＋`replayChatItemAction.videoOffsetTimeMsec` 對齊，跟隨播放進度（YouTube IFrame API 讀時間、讀不到可手動同步秒數）、seek 用 `playerSeekContinuationData` 跳對應位置、可切「全部載入瀏覽」；翻譯沿用智慧預設（已是目標語言只原文、刷屏合併、熱門抽樣丟棄數、Super Chat/會員/版主/置頂優先、雙行/只看譯文）。聊天介面改善（作者/時間/原文/譯文層次、重要訊息醒目、自動跟隨＋上滑暫停＋「回最新（N則）」、字體與面板高度、翻譯中先顯示原文、空狀態白話下一步、次要設定收合）。發言三條路：①複製譯文、②複製並開啟官方平台（免登入，預設主要方式）；③登入發言本版未內建（不內建共用 Client ID），明講並引導複製貼上或瀏覽器插件。免金鑰搜尋補齊：YouTube Innertube 搜尋優先（只看直播預設開、排序、下一頁 continuation、搜尋歷史可點、點結果直接播放並連聊天含存檔重播），失效明講不假裝結果。全螢幕聊天疊加：用本頁「全螢幕＋聊天疊加」按鈕（整個播放區全螢幕）開啟半透明疊加，可調透明度與字體、不擋播放器控制、字幕縮寬避開、退出還原；YouTube 播放器內全螢幕時疊加在跨來源 iframe 外無法顯示。聊天輪詢端點支援重播（回應含 `chat_kind`、每則 `video_offset_ms`/`offset_label`/`time_label`，新增 position 端點）。preview prerelease，Windows 真機待實測，不宣稱真機已確認。
>
> v1.6.0（2026-12-20）新增 YouTube＋Twitch 公開直播聊天室翻譯：影片入口貼連結自動辨識平台，按明顯的「開啟聊天室翻譯」即可，電腦直接讀公開聊天、免登入免金鑰（YouTube 為自寫最小 Innertube live chat continuation 輪詢、未引入 GPL 程式碼；Twitch 為匿名唯讀 IRC justinfan、TLS `irc.chat.twitch.tv:6697`，PING/PONG、PRIVMSG 與 tags 解析）。會員限定／私人／聊天關閉讀不到時白話明講，不繞限制、不產生假訊息。共用聊天管線：去重、節流抽樣（佇列上限 40、丟棄計數，冷門台全翻、熱門台只翻最新幾則）、批次合併翻譯、單則失敗不卡整體、無翻譯供應商時明講缺什麼仍顯示原文；翻譯沿用既有供應商設定（預設本地 Ollama／雲端，金鑰遮罩不進 repo），本地版不能直連 Muse 內建模型。每則先偵測語系（四版統一預設）：已是目標語言（預設繁體中文）只顯示原文、其他語系才翻，簡體中文直接轉繁體不送供應商；設定可改「只翻選定語系」或「全翻」。純表情／純連結／純數字不送翻譯（連結與表情在混合訊息中以佔位符保護不翻），重複刷屏合併計數（×N），同句短時間重複用翻譯快取。Super Chat／會員／置頂／版主訊息優先、永遠翻譯（YouTube 可解析置頂橫幅與徽章；Twitch 置頂不經匿名 IRC 傳送、無法顯示置頂標記，介面誠實標示）。顯示原文＋譯文雙行、可切只看譯文、譯文標語系小標籤（如 [日文]）、可暫停接收；狀態顯示來源／連線／每分鐘訊息數／丟棄數／錯誤白話與下一步。新增聊天輪詢端點供空間／App／插件（見下「聊天室翻譯」），沿用既有 token／CORS／PNA 與 space_stream 開關邏輯。ffmpeg 仍為 LGPL 外部元件不內建；四入口其他三者（對話／語音／畫面截圖文字）不要求直播連結。只打包、未正式發布（不切 tag），Windows 真機待實測。
>
> v1.5.0（2026-12-19）介面/架構/運算配置優化（接續空間版同等優化，依本地版邊界實作）：影片流程改為「貼連結或搜尋 → 自動檢查官方字幕軌 → 只推薦一個來源（官方字幕／本地辨識／雲端辨識／上傳字幕檔，其他方式收合）→ 按開始翻譯」；狀態白話一句、診斷收合（延遲分段擷取/辨識/翻譯/顯示、實際後端、快取/去重）、錯誤就地顯示＋下一步、設定常用在前進階收合、版本標示與更新紀錄可見。步數對照：改前約 7 步（選功能→搜尋或貼連結→載入播放器→自己判斷字幕來源→選模式/語言→開始→展開診斷找錯誤）；改後 3 步（貼連結或搜尋→看推薦來源→開始翻譯），對話/語音/畫面文字維持免直播連結。架構：字幕來源 adapter 共用字幕事件、翻譯層與顯示層分離、MODEL_CATALOG 集中目錄、單一狀態機（未設定/下載中/就緒/運行中/降載/失敗/已停止）、設定單一真相＋版本遷移（保留金鑰與供應商選擇）、錯誤分類白話＋下一步。運算配置：上下文感知翻譯（前幾句）、術語表、小塊合併批次、重複句快取、ASR 原文標點/重複修正與去重、擷取/辨識/翻譯平行、官方字幕軌預取檢查、延遲分段量測、硬體分級（入門/主流/旗艦）自動降載。模型：新增原生 sherpa-onnx CPU ONNX 引擎，SenseVoice int8（中/英/日/韓/粵，約 239 MB）可一鍵下載（按了才下載、顯示進度）；Moonshine Base JA 與 Streaming Zipformer 八語可辨識已放入 `models/sherpa/<模型>/` 的模型，但一鍵下載來源尚未內建、介面明示缺口，日文目前仍只推薦 faster-whisper small、台灣華語 Breeze-ASR-25、英文 base、多語 small，只推薦一個完全適用模型。Vulkan 評估結論：Windows 原生 Vulkan 真實可用，但官方 whisper.cpp Windows release 未含 Vulkan 建置（需自編 `-DGGML_VULKAN=ON` 或第三方建置），本程式不自動下載第三方建置、不做假加速；僅使用者自備 whisper.cpp 且同目錄有 `ggml-vulkan.dll` 時可選 Vulkan，探測不到明示退回 CPU，預設 CPU 主線。既有 extension/space 串流端點、CORS/PNA、token 行為不變；只打包、未正式發布，Windows 真機待實測。
>
> v1.4.2（2026-12-19）ffmpeg 授權修正：元件頁下載改用 FFmpeg-Builds（原 BtbN）Windows x86_64 **LGPL shared** 建置（FFmpeg 9.1、約 79 MB、LGPL-3.0-or-later；無 `--enable-gpl`／`--enable-nonfree`，不含 libx264／libx265），取代舊版 gyan.dev essentials（GPLv3）。下載後除 `ffmpeg.exe`／`ffprobe.exe` 與 shared DLL 外，授權檔保留為 `tools/ffmpeg-LICENSE.txt`、建置資訊記錄在 `tools/ffmpeg-BUILD-INFO.txt`；元件頁會偵測舊 GPL 建置並提示重新下載 LGPL 版覆蓋，不自動刪除使用者檔案。新增 `THIRD_PARTY_NOTICES.md` 第三方授權總覽（ffmpeg、yt-dlp 等外部元件皆不打包在安裝包內、使用者觸發下載或自行安裝）。功能與端點不變；只打包、未正式發布。
>
> v1.4.1（2026-12-19）本地/雲端模型設定優化：供應商預設範本（Ollama/LM Studio 本地優先、OpenAI 相容、OpenRouter、自訂，套用只填端點與建議模型、不覆寫已填模型、金鑰自己填）；辨識/翻譯/OCR 視覺三個模型分開（視覺留空＝用翻譯模型，舊版 cloud_model 設定自動遷移）；「取得模型清單」打 /models 供下拉挑選、也可手填；進階選項逾時（5–300 秒）/重試（0–5，只重試暫時性錯誤）/溫度/串流/備援順序（預設本機/既有優先，失敗退回並明示，可改雲端優先或只用一邊）；連線測試分項回報位址/金鑰/逐用途模型。本地設定：STT 引擎推薦理由就地說明（faster-whisper/Breeze/whisper.cpp/OpenAI 相容端點）、執行緒（0＝自動）與裝置（auto/cpu/cuda）、本地服務位址測試、本地模型容量盤點（models/＋faster-whisper HF 快取＋whisper.cpp 模型檔，標示使用中與未使用刪除建議，使用中與自備路徑拒絕代刪）。設定匯出/匯入（不含金鑰、匯入保留本機金鑰、舊版平面匯出可匯入）、恢復預設（需確認、清除金鑰）、變更自動套用（離開欄位自動儲存、狀態即時一致；只設雲端時影片管線/插件就緒判定不再誤判）。四入口與既有端點不變。
>
> v1.4.0（2026-12-19）四功能直觀入口：首頁依序「1. 影片即時翻譯 → 2. 對話翻譯 → 3. 語音翻譯 → 4. 畫面/截圖/文字翻譯」，手機/桌機觸控友善、主要按鈕固定在底部、狀態就地提示下一步、進階設定收合。對話翻譯雙區（對方區可旋轉面對面、預設繁體中文 ↔ 日文可交換、各區錄音或打字、原文譯文大字、紀錄複製/清除）；語音翻譯大按鈕錄音→STT→翻譯；畫面/截圖/文字可貼文字翻譯，截圖 OCR 二選一推薦一條（本機 tesseract 需自行安裝＋中/日/韓/英語言包，或雲端視覺模型；**沒有內建 OCR**）。雲端 OpenAI 相容設定整合（端點/模型/金鑰遮罩只存本機、連線測試、失敗退回既有翻譯並明示、費用隱私提示）；模型推薦依來源語言只給一個、只下載一個（日文 faster-whisper small、台灣華語 Breeze-ASR-25、英文 base、多語 small）。既有影片/搜尋/串流/Breeze/空間端點不變。注意：瀏覽器麥克風通常只在 localhost 或 https 可用，區網 http 可能被封鎖，對話/語音錄音請在電腦本機（127.0.0.1）使用或改文字輸入；本地版與 App/空間版的引擎與邊界不同，不假裝相同。
>
> v1.3.0（2026-12-18）新增 Breeze-ASR-25（聯發科台灣華語）辨識選項：元件頁一鍵下載約 1.5GB 模型後自動套用，詳見下方「Breeze-ASR-25」。
>
> v1.2.0（2026-12-18）本地 Agent 字幕串流：空間版沒有公開 API，本地版不能直接呼叫空間伺服器推字幕；改由空間版頁面（瀏覽器）輪詢本地版串流顯示。協定：`GET /api/extension/stream/subtitles?since=N`（帶 `X-Lan-Token`，session_id 可選）回 `lines[{index,source,translated,latency_ms}]`、`next`、`running`、`reset`、`diagnostics`；`POST /api/extension/stream/start {url,target_lang,source_lang}` 可遠端開始。串流端點允許任意 Origin CORS＋Private Network Access（安全性靠 token，--lan 一律驗、localhost 不豁免）。「配對」頁有串流開關與步驟；配對碼為預留、目前不使用。
>
> v1.1.2（2026-12-18）專案改名為「愛翻譯（AI 翻譯）」，功能不變；舊名為 AI 直播自動翻譯平台。

## Windows 雙擊啟動

1. 安裝 Python 3.10 以上（https://www.python.org/downloads/），安裝時勾選 **Add python.exe to PATH**。
2. 解壓縮本包，雙擊 **`start.bat`**。
3. 瀏覽器會開啟 `http://127.0.0.1:8772`。黑色視窗不要關，關閉即停止服務。
4. 第一次使用：到「元件」頁按一鍵下載 **yt-dlp** 與 **ffmpeg（LGPL 建置，約 79 MB）**（外部元件、安裝包不包含，按下確認才從官方來源下載到 `tools/`，ffmpeg 授權檔保留在 `tools/ffmpeg-LICENSE.txt`）；到「設定」頁選 STT 與翻譯供應商並儲存。
5. 回首頁選功能：影片即時翻譯搜尋直播或貼連結 → 選目標語言（預設繁體中文）→ 按「開始翻譯」；或用對話/語音/畫面截圖文字翻譯（見下）。

## 四個功能（v1.4.0，設定頁 v1.4.1 優化）

首頁四個入口依序排列，每個入口下方就地顯示狀態（已設定/還缺什麼與下一步），不會假裝可用。

1. **影片即時翻譯**：既有流程，搜尋直播或貼連結，電腦抓公開音訊辨識＋翻譯字幕。
2. **對話翻譯**：上下兩區（上：對方、下：我），對方區可按「旋轉對方區」轉 180 度面對面看；預設繁體中文 ↔ 日文，可交換語言。各區可錄音（瀏覽器麥克風錄下上傳本程式，用你設定的 STT 辨識＋翻譯）或打字輸入，原文與譯文大字顯示；對話紀錄可複製/清除。STT 未設定時就地明示下一步，文字輸入可先用。
3. **語音翻譯**：選我說的語言與目標語言，按大按鈕開始/停止錄音，辨識後大字顯示原文與譯文，狀態與錯誤白話提示，可複製結果。
4. **畫面 / 截圖 / 文字翻譯**：貼文字直接翻譯；選截圖/圖片做 OCR 後翻譯，中/日/韓/英自動辨識，辨識文字可編輯修正、複製，譯文可複製。OCR 路線二選一、依現況只推薦一條：
   - **本機 tesseract**（免費、離線、圖片不離開電腦）：本地版**沒有內建 OCR**，需自行安裝。Windows：到 UB Mannheim 的 Tesseract 官方安裝頁（github.com/UB-Mannheim/tesseract/wiki）下載安裝程式，安裝時勾選語言包繁體中文（chi_tra）、日文（jpn）、韓文（kor）、英文（eng）；安裝後重開本程式，或在設定頁進階區填 `tesseract.exe` 完整路徑。元件頁會偵測並明示已安裝的語言包。
   - **雲端視覺模型**（OpenAI 相容）：在設定頁雲端區填端點/視覺模型/金鑰。圖片會送到你設定的服務、可能產生費用；不想安裝 tesseract 時用這條。
   - 自動模式只走推薦的那一條，失敗會明示原因與另一條的設定步驟，不會偷偷換路（費用/隱私不同）。

**麥克風邊界**：對話/語音錄音用瀏覽器麥克風，通常只在 `localhost`（127.0.0.1）或 https 可用；用區網 http（`--lan`）在手機開啟時可能被瀏覽器封鎖，畫面會白話明示，請改在電腦本機使用錄音，或用文字輸入。手機看影片字幕不受影響。

**模型設定（v1.4.1）**：設定頁依序「1. 本機語音辨識 → 2. 翻譯/視覺/辨識服務 → 3. 既有翻譯供應商（備援）」，變更離開欄位自動儲存並立即套用。第 2 區先選供應商範本（Ollama `http://127.0.0.1:11434/v1`、LM Studio `http://127.0.0.1:1234/v1` 本地免費離線推薦先試；OpenAI 相容 `https://api.openai.com/v1`、OpenRouter `https://openrouter.ai/api/v1` 雲端需金鑰、可能收費；或自訂端點），範本只填端點與建議模型、不覆寫你已填的模型。翻譯、視覺 OCR（留空＝用翻譯模型）、語音辨識（例 `whisper-1`，不假設 chat 模型能辨識；Ollama/LM Studio 通常沒有辨識請留空，STT 用本地引擎）三模型分開；填了辨識模型且 STT 未選時自動用該服務辨識。模型可按「取得模型清單」（打 `/models`）下拉挑選，也可手填；「連線測試」分項回報位址/金鑰/逐用途模型是否在清單。進階選項：逾時、重試（只重試 429/5xx/連線等暫時性錯誤）、溫度、串流、備援順序（預設本機/既有優先、失敗退回雲端並明示；可改雲端優先、只用本機、只用雲端）。金鑰只存本機 `data/config.json`、遮罩顯示、匯出/匯入不含。費用與隱私：雲端會收到文字/圖片/音訊，可能依用量收費；本地服務不離開電腦。

**本地設定（v1.4.1）**：STT 引擎就地說明推薦理由（faster-whisper 多語 CPU int8 通用、Breeze-ASR-25 台灣華語最佳但約 1.5GB 且 CPU 可能跟不上、whisper.cpp 免 Python 套件但需自備執行檔/模型、OpenAI 相容音訊端點免本地運算但音訊外送）；執行緒（0＝自動）傳給 faster-whisper/Breeze/whisper.cpp，裝置 auto/cpu/cuda（auto 時 faster-whisper 用 CPU int8 保守預設、Breeze 有 NVIDIA 自動用 GPU）。STT/翻譯本地服務位址可分項測試。「本地模型容量」盤點 `models/`、faster-whisper 的 Hugging Face 快取與你填的 whisper.cpp 模型檔，標示使用中與未使用刪除建議；使用中的模型與自備路徑拒絕代刪，刪除未使用模型需確認。設定可匯出/匯入（不含金鑰、匯入保留本機金鑰、舊版匯出可匯入）與恢復預設（需確認、清除金鑰）。

**模型推薦（只給一個）**：設定頁依來源語言只推薦一個 STT 模型、只下載那一個：日文 → faster-whisper `small`（本地版沒有 App 的 Moonshine 日文引擎）、台灣華語 → Breeze-ASR-25、英文 → faster-whisper `base`、自動/其他語言 → `small`。按「套用這個推薦」即寫入設定，照提示完成下載/安裝即可。

新增端點（本機 UI 用，區網需 token）：`GET /api/features/status`、`GET /api/recommend?source_lang=`、`POST /api/dialog/translate`、`/api/dialog/voice`、`/api/voice/translate`、`/api/text/translate`、`/api/ocr`、`/api/cloud/test`；v1.4.1 另加 `GET /api/cloud/templates`、`GET /api/models/inventory`、`POST /api/cloud/models`（/models 清單）、`/api/local/test`（本地服務分項測試）、`/api/settings/import`、`/api/settings/reset`、`/api/models/delete`。既有插件/App/空間串流端點不變。

## 聊天室／彈幕翻譯（v1.6.0 直播、v1.6.1 存檔重播、v1.6.7 Bilibili 直播彈幕）

1. 首頁「1. 影片即時翻譯」貼上或搜尋點選 YouTube／Twitch 公開直播或 Bilibili 直播房間連結（自動辨識平台），在「聊天室／彈幕翻譯」卡按 **開啟聊天室翻譯**。聊天與字幕翻譯互相獨立，可只開聊天。Bilibili 只有直播房間可接彈幕，影片/番劇會明講改用官方字幕或音訊辨識。
2. 電腦直接讀公開聊天/彈幕：YouTube 自寫最小 Innertube live chat（從 watch 頁取 initial continuation 後輪詢 `get_live_chat`），Twitch 匿名唯讀 IRC（justinfan，TLS 6697），Bilibili 直播彈幕匿名 WebSocket（`getDanmuInfo` 免登入 token、uid=0、protover=2 zlib、心跳與重連；**不擷取 Cookie、不冒充登入**，未登入暱稱由官方遮罩、彈幕文字可讀，醒目留言/大航海優先）。**不用登入、不用金鑰**；會員限定／私人／聊天已關閉的直播讀不到，畫面會白話說明，不繞限制、不產生假訊息。Twitch 訂閱者限定／追隨者限定發言仍可公開讀取，狀態會標示；Twitch 置頂訊息不經匿名 IRC 傳送，無法顯示置頂標記。彈幕接不到（未開播/風控/網路擋直連 443/2244）會照實降級明示，官方播放器內彈幕層仍可用開關控制。
3. 翻譯沿用「設定」頁既有翻譯供應商（預設本地 Ollama／LM Studio，或雲端 OpenAI 相容；金鑰只存本機、遮罩顯示）。**本地版不能直連 Muse 內建模型**；未設定供應商時聊天照常顯示原文並明講缺什麼，設定好後的新訊息自動開始翻譯。
4. 每則先偵測語系：已是目標語言（預設繁體中文）只顯示原文、其他語系才翻（簡體中文直接轉繁體）；「翻譯範圍」可改 **只翻選定語系**（填逗號分隔代碼，例 `ja,en,ko`）或 **全翻**。純表情／純連結／純數字不送翻譯；重複刷屏合併成一則並計數（×12）；同句重複用翻譯快取。聊天太熱門時抽樣只翻最新幾則，狀態列顯示每分鐘訊息數與抽樣丟棄數；Super Chat／會員／置頂（YouTube）／版主訊息優先、永遠翻譯。
5. 顯示原文＋譯文雙行與語系標籤（如 [日文]），可切「只看譯文」、可暫停接收（暫停期間的新訊息不接收）。狀態列顯示來源／連線／每分鐘訊息數／丟棄數／錯誤白話與下一步。
6. **三狀態與聊天重播（v1.6.1）**：開啟聊天後狀態列明示「直播中聊天」／「直播存檔・聊天重播」／「此影片沒有聊天室」（一般影片或存檔無公開重播，不會空白等待）。重播預設**跟隨播放進度**：訊息依影片時間戳（`videoOffsetTimeMsec`）出現，拖動進度（seek）會跳到對應位置重新對齊；也可切**全部載入瀏覽**一次看已載入的全部。播放時間由 YouTube IFrame API 讀取，讀不到時可用「手動同步位置（秒）」。跟隨模式一次補發太多時保留優先訊息＋最新幾則，其餘計入抽樣丟棄。
7. **聊天介面（v1.6.1）**：每則顯示時間（直播時鐘或重播影片時間戳）／作者／原文／譯文層次，Super Chat/會員/版主/置頂醒目底色；自動跟隨最新，上滑看舊訊息會暫停跟隨並出現「回最新（N則）」；翻譯中先顯示原文；字體大小與面板高度（小/中/大/收合）在「聊天設定」收合區。
8. **發言三條路（v1.6.1，v1.6.7 加語氣）**：「發言」收合區輸入要說的話、選翻成直播語言與語氣（**禮貌/口語/粉絲聊天**）、翻譯草稿預覽可編輯確認；①**複製譯文**、②**複製並開啟官方平台**（開新分頁到該直播貼上送出）免登入為預設主要方式；③**登入發言本版未內建**（不內建共用 Client ID、不自動化登入），需要直接發言請用瀏覽器插件或複製貼上。
9. **全螢幕聊天疊加（v1.6.1）**：按播放器下方「全螢幕＋聊天疊加」（整個播放區全螢幕）或開「聊天疊加」開關，右側半透明聊天層可調透明度與字體、點擊穿透不擋播放器控制、字幕縮寬避開、退出全螢幕還原。用 YouTube 播放器內的全螢幕按鈕時疊加層在跨來源 iframe 外、無法顯示，請用本頁按鈕。

聊天端點（供空間版／App／插件輪詢，`--lan` 時一律帶 `X-Lan-Token` header 驗證、localhost 不豁免；允許任意 Origin CORS＋Private Network Access，安全性靠 token；輪詢受「配對」頁 space_stream 開關控制，關閉時回 403）：

- `POST /api/extension/chat/start` body `{url, target_lang, offset_ms, replay_mode}`（target_lang/offset_ms/replay_mode 可選；replay_mode=`follow` 跟隨播放或 `browse` 全部載入瀏覽）→ `{ok, session_id, chat, chat_kind, chat_kind_label}`；已有聊天進行中回 409。`chat_kind`：`live` 直播中聊天、`replay` 直播存檔聊天重播、`none` 此影片沒有聊天室、`twitch`、`danmaku` Bilibili 直播彈幕、`unknown` 確認中（bootstrap 完成後由 messages/status 更新）。
- `GET /api/extension/chat/messages?since=N&session_id=`（session_id 可選）→ `{ok, session_id, running, paused, status, error, next, reset, epoch, chat_kind, chat_kind_label, player_offset_ms, replay_mode, lines, stats, chat}`。`since` 傳上次回應的 `next` 游標；`epoch` 變化（seek 跳窗/新工作階段）應清空重讀；`lines[]` 欄位：`index, author, text, translated, fast_translated, refine_status, refine_engine, lang, lang_label, kind, kind_label, priority, repeat_count, status, note, ts, platform, emotes, video_offset_ms, offset_label, time_label`（v1.6.7 雙軌精修：`translated` 為顯示譯文、精修後以同 `index` 重送替換，`fast_translated` 保留快速譯文）（重播訊息 `video_offset_ms` 為影片時間點毫秒、`offset_label`/`time_label` 如 `12:34`；直播 `video_offset_ms=-1`、`time_label` 為時鐘）。同一 `index` 可能因刷屏合併／譯文完成以更新後內容重送，客戶端以 `index` 覆寫；`reset=true` 表示新工作階段，應清空重讀。`status` 可能值：`pending`（翻譯中）、`translated`、`converted`（簡轉繁）、`original_only`（已是目標語言或純表情/連結/數字，原因在 `note`）、`skipped_sampling`（熱門抽樣略過）、`no_provider`（未設定翻譯供應商）、`failed`、`deleted`（被版主刪除）。`stats` 含 `received, dropped, merged, deduped, translated, skipped, failed, cache_hits, msgs_per_minute, queue_len`。`chat.replay` 含 `mode, player_offset_ms, loaded_count, loaded_up_to_ms, complete, seek_available`；`chat.send.login_send=false`（登入發言未內建，見 `login_send_note`）。
- `POST /api/extension/chat/position` body `{offset_ms, mode, session_id}`（mode 可選 follow/browse）→ 回報播放位置供重播跟隨/seek 對齊，回 `{ok, offset_ms, mode, seek, epoch, chat_kind, chat}`；token/CORS/PNA 與 space_stream 開關同其他 chat 端點。
- `POST /api/extension/chat/stop` body `{session_id}` → 停止；停止後仍可輪詢讀完已產生的訊息，直到下一場開始。

本機 UI 端點：`POST /api/chat/start|stop|pause|position`、`GET /api/chat/status|messages?since=N`（區網需 token）。v1.6.7 新增：`POST /api/chat/draft`（發言草稿語氣預覽，不自動送出）、`POST /api/search/keyword-translate`（關鍵字翻簡中/日/英預覽）、`POST /api/refine/cues`（官方/上傳字幕視窗精修）；`/api/search` 回應加 `search_translate` 與結果 `*_translated` 欄位（原文保留）。

## 手機連區網看字幕

1. 在電腦用 `start.bat --lan` 啟動（或在命令提示字元執行 `py -3 app.py --lan`）。
2. 黑色視窗會顯示含 token 的區網網址，例如 `http://192.168.1.10:8772/?token=xxxx`。
3. 手機連同一個 Wi-Fi，用瀏覽器開啟該網址。token 請勿外流；區網存取沒有 token 會被拒絕。
4. 若連不上，請在 Windows 防火牆允許 Python 通過私人網路。

## 瀏覽器插件連接（手機 Firefox／桌面瀏覽器）

插件本身不能直連 Muse 或空間版內建模型；選「本地版」後端時，插件把字幕文字或播放音訊塊送到本程式，由本程式既有的 STT／翻譯供應商處理後回傳譯文。

1. 電腦以區網模式啟動：`start.bat --lan`（或 `py -3 app.py --lan`）。主控台會顯示區網位址與 token，例如 `http://192.168.1.10:8772/?token=xxxx`，並印出插件要填的位址與 token。
2. 先在本程式「設定」頁選好 STT 與翻譯供應商並儲存（見下方範例）。未設定時插件會收到明確錯誤，不會假裝成功；插件音訊不是 wav 時需要 ffmpeg 轉換，請到「元件」頁下載。
3. 手機與電腦連同一個 Wi-Fi。開啟插件設定：後端選「本地版（Windows 區網）」，本地版位址填 `http://192.168.1.10:8772`（換成主控台顯示的 IP，不要加 `?token=`），localToken 填主控台顯示的 token，目標語言預設繁體中文，儲存後按連線測試。
4. 在 YouTube／Twitch 頁面播放公開直播並開啟插件字幕：有字幕軌時插件送文字到 `POST /api/extension/translate`；無字幕軌時擷取播放音訊切塊送 `POST /api/extension/transcribe`（base64 JSON），本程式轉錄＋翻譯後回傳原文與譯文疊在播放器上。
5. token 錯誤或未填會回 401 並明講；token 每次以 `--lan` 啟動都會重新產生，插件設定要跟著更新，請勿外流。若連不上，檢查同 Wi-Fi、Windows 防火牆允許 Python 私人網路、手機瀏覽器是否允許插件連區網 http 位址。

桌面瀏覽器插件連同一台電腦時，可不用 `--lan`、位址填 `http://127.0.0.1:8772`、token 留空；手機插件必須用 `--lan` 與區網 IP。

## App 本地版串流模式

App 的「本地版串流模式」由**電腦**直接抓公開直播音訊辨識翻譯，App 只負責貼連結與顯示字幕，**不用麥克風**、不用開著喇叭收音，手機也不必擷取播放音訊。

1. 電腦以區網模式啟動：`start.bat --lan`（或 `py -3 app.py --lan`）。主控台會顯示區網位址與 token，並印出 App 要填的位址與 token。
2. 先在本程式「元件」頁下載 yt-dlp 與 ffmpeg、「設定」頁選好 STT 與翻譯供應商並儲存（見下方範例）。**缺元件或供應商時，App 開始串流會收到明確錯誤並列出缺什麼，不會假裝成功或產生假字幕**，補齊後再開始即可。
3. 手機與電腦連同一個 Wi-Fi。開啟 App 本地版設定：位址填主控台顯示的 `http://192.168.1.10:8772`（換成你的區網 IP，不要加 `?token=`），token 填主控台顯示的 token，儲存。
4. 在 App 貼上公開直播連結、選目標語言（預設繁體中文）後開始：電腦以 yt-dlp 取得公開音訊串流、ffmpeg 切塊、STT 辨識、翻譯供應商翻譯，App 輪詢字幕逐行顯示；按停止即結束工作階段，停止後仍可讀完已產生的字幕。
5. 同一時間只跑一場串流翻譯：已有工作階段進行中（包含本程式網頁介面正在翻譯）時，新的開始會被拒絕並明示，請先停止目前那場。取不到公開音訊串流（會員限定、DRM 或平台限制）時 App 會顯示錯誤原因，本程式不繞過。
6. token 錯誤或未填會回 401 並明講；token 每次以 `--lan` 啟動都會重新產生，App 設定要跟著更新，請勿外流。若連不上，檢查同 Wi-Fi、Windows 防火牆允許 Python 私人網路。

串流端點（供 App 呼叫）：`POST /api/extension/stream/start`、`GET /api/extension/stream/subtitles?session_id=&since=`、`POST /api/extension/stream/stop`，`--lan` 時一律帶 `X-Lan-Token` header 驗證（localhost 也不豁免）。

## 空間版連本地版 Whisper（v1.1.1，瀏覽器直連）

空間版（https 頁面）可由**瀏覽器直接連**本程式的本地 Whisper／翻譯供應商，不經空間伺服器：空間版把麥克風或分頁音訊切塊送到本程式辨識＋翻譯，再把字幕顯示回空間版。

1. 電腦以區網模式啟動：`start.bat --lan`（或 `py -3 app.py --lan`）。主控台會顯示區網位址與 token，並印出空間版要填的位址與 token。
2. 先在本程式「設定」頁選好 STT（例如 faster-whisper 或 whisper.cpp，即本地 Whisper）與翻譯供應商並儲存；插件音訊不是 wav 時需要 ffmpeg，請到「元件」頁下載。未設定供應商時空間版會收到明確錯誤，不會假裝成功。
3. 在空間版的本地版連接設定填：位址 `http://192.168.1.10:8772`（換成主控台顯示的區網 IP，不要加 `?token=`），token 填主控台顯示的 token，儲存後按連線測試（打 `GET /api/status`）。
4. 之後空間版送音訊塊到 `POST /api/extension/transcribe`（base64 JSON）、送文字到 `POST /api/extension/translate`，都帶 `X-Lan-Token` header。
5. **CORS／PNA**：這三個端點允許任意 Origin（反射 Origin 回 `Access-Control-Allow-Origin`）、`Access-Control-Allow-Headers` 含 `Content-Type, X-Lan-Token`、OPTIONS preflight 回 204，並回 `Access-Control-Allow-Private-Network: true` 回應 https 頁面連區網／127.0.0.1 的 Private Network Access preflight。安全性靠 token：`--lan` 時一律驗 `X-Lan-Token`、localhost 不豁免，token 錯誤回 401；token 每次啟動重新產生，請勿外流。
6. 若連不上：檢查電腦與開空間版的裝置同 Wi-Fi、Windows 防火牆允許 Python 私人網路、位址 IP 正確；部分瀏覽器對 https 頁面連 http 區網位址仍可能跳權限詢問或攔截（混合內容／PNA 政策依瀏覽器而異），請允許本地網路存取後重試。

## Bilibili（v1.6.4）

1. **貼連結播放**：影片入口貼 BV/av 連結、b23.tv 短連結、多 P 連結（`?p=`，播放器下方可切分 P）、番劇/影視 `ep`/`ss` 連結（可切集數）、直播房間連結，或整段分享文字（含連結或裸 BV/av 號），按「載入並自動檢查來源」。播放用官方外鏈播放器／官方直播嵌入，**彈幕開關**在播放器下方（偏好記住），翻譯字幕疊在播放器外層上方、不會被彈幕遮住。地區/大會員/付費/下架由官方播放器如實顯示，本程式不繞過；公開介面查到的付費/地區/限免標示會先在畫面明講。
2. **搜尋**：搜尋卡平台選 Bilibili，分類選影片/直播/番劇/影視，關鍵字搜尋（排序適用影片：相關/最新/觀看/彈幕/收藏；下一頁、搜尋歷史、點結果直接播放）。免登入、免金鑰，自寫最小 WBI 簽名（未用 GPL bilibili-api-python），結果快取 5 分鐘、請求自我限流；**搜尋關鍵字會送到 Bilibili**。412/風控/介面變更會明示原因並給 Bilibili 搜尋頁備援連結，不顯示假結果。番劇分類在某些 IP 地區匿名可能回 0 筆，畫面會明講並建議改搜影片或用備援。
3. **翻譯字幕**：先按「載入官方字幕翻譯」查官方 CC/AI 字幕軌——匿名取得得到就解析時間軸並用你設定的翻譯供應商翻譯（雙語/隱藏/延遲校正沿用字幕顯示設定，實際引擎會標示）；匿名查不到會明示「可能無 CC，或字幕軌需登入主站」，**不要求貼 SESSDATA/Cookie**，改按「開始翻譯」走既有 yt-dlp/ffmpeg 公開音訊→STT→翻譯（公開內容；地區/會員/付費取不到串流會明示）。直播無官方字幕軌，直接走音訊辨識。官方播放器沒有可靠進度回報，官方字幕以**可校正本地計時**同步：播放後按「計時開始」，在播放器暫停/seek/切 P/切集後用暫停計時、±5 秒或手動秒數重新對位（若收到官方進度訊息會自動對位並明示不保證持續）。
4. **登入邊界**：不實作主站 Cookie 登入。Bilibili 官方開放平台 OAuth 不等於主站登入，不能解鎖大會員/付費/地區內容或官方字幕軌；不要貼 SESSDATA/Cookie，本程式不會讀取或外傳 Cookie。不繞 DRM/地區/會員/付費/年齡/風控，不偽造指紋。v1.6.7 起 Bilibili **直播**彈幕可匿名只讀翻譯（見聊天室/彈幕節）；影片/番劇沒有即時彈幕流，仍用官方字幕或音訊辨識。
5. **Index-Translate 可選範本**：設定頁供應商範本可選「Bilibili Index-Translate（免費公開 API，免申請）」，預填 `https://index-translate.bilibili.com/v1` 與模型 `Index-Translate-35B-A3B`、免金鑰。**不是預設、不覆寫你已填的翻譯模型**（已有模型時請自行確認改名）；文字會送到 Bilibili，免費公開服務無 SLA、可能限流/變更/停用，沙盒低量實測繁中品質可用但延遲約 10 秒級，不適合即時直播字幕主線，較適合官方字幕批次翻譯/聊天/文字；失敗依備援順序退回既有引擎。它只能翻譯文字，**不能取得站內 AI 字幕或影片音訊**。

新增端點（本機 UI 用，區網需 token）：`POST /api/bilibili/subtitles`；`/api/embed`、`/api/video/plan`、`/api/search`（platform=`bilibili`、bili_kind=`video|live|bangumi|ft`）擴充 Bilibili。

## 搜尋（免金鑰優先，v1.6.1 補齊；Twitch 兩層 v1.6.3；Bilibili v1.6.4）

1. **免金鑰 Innertube 搜尋（YouTube，v1.6.1）**：自寫最小實作讀公開搜尋頁 `ytInitialData`（不碰 GPL/NewPipeExtractor），「只看直播中」預設開啟（`sp=EgJAAQ==`）、排序（相關/最新/觀看數）、**下一頁**（continuation 打 `youtubei/v1/search`）、搜尋歷史可點重新搜尋；點結果**直接播放並自動連聊天**（直播中連即時聊天、已結束存檔連聊天重播、一般影片明講沒有聊天室）。失效明講原因，不假裝結果。
2. **yt-dlp 搜尋**（已安裝時）：YouTube 關鍵字搜尋備援。
3. **無頭瀏覽器備援**：自動偵測系統內建 **Edge／Chrome**，以 headless 模式抓公開搜尋頁解析（YouTube 解析 ytInitialData 含 LIVE 標記；Twitch 用渲染後頁面解析）。免額外下載。
   - 也可自備 CDP 端點（設定頁填 `ws://127.0.0.1:9222`），例如 Lightpanda（見下）。
4. **Twitch 免金鑰公開目錄（v1.6.3，未登入預設）**：精確頻道 `user(login)`（關鍵字剛好是頻道英文 ID 時命中，未開播也會顯示）＋精確分類 `game(name)` 直播＋熱門／中文／日文／英文／韓文目錄首頁（各 30）關鍵字過濾（標題/頻道/ID/分類）。**這不是全站搜尋**，介面與結果來源都會明講；零結果會誠實提示「找不到不代表 Twitch 上沒有」並給官方登入引導入口。沒有下一頁。
5. **Twitch 官方登入搜尋（v1.6.3）**：搜尋卡選 Twitch，未設定時直接顯示「Twitch 官方登入設定（逐步引導）」入口——照步驟註冊免費應用程式、複製 Client ID 貼回、按登入後在 `twitch.tv/activate` 輸入代碼授權（裝置代碼流程，**不用 Secret**）。登入後搜尋走官方 Helix `search/channels` 全站搜尋（「只看直播中」對應 `live_only`、可載入下一頁 cursor），token 與聊天發言共用、scope 最小只取 `user:write:chat`；過期自動 refresh，登出清除本機 token 並向 Twitch 撤銷。token 只存本機 `data/twitch_auth.json`（Windows DPAPI 加密），不進設定匯出、畫面不顯示。不內建共用 Client ID。
6. **官方 API 金鑰（可選備援）**：YouTube Data API 金鑰填在設定頁；Twitch 舊版 Client ID／Secret（client credentials）仍保留為備援（已填者可用，新設定建議改用裝置代碼登入免 Secret）。金鑰只存本機 `data/config.json`、畫面遮罩顯示。

搜尋失敗會顯示每一層的原因與備援（貼連結），不會顯示假結果。「只看直播中」預設開啟。

**搜尋結果翻譯（v1.6.7）**：搜尋卡可開關「搜尋結果翻譯」——Bilibili/YouTube/Twitch 結果的標題/簡介/頻道（UP主）批次翻譯成目標語言（同文去重、結果快取、簡體中文轉繁體本地處理不送供應商），原文保留可按「顯示原文/顯示譯文」切換，翻譯失敗保留原文不擋搜尋與播放；狀態列顯示實際引擎、欄位數、快取命中與耗時。關鍵字可先選翻成簡體中文/日文/英文按「翻譯關鍵字預覽」：譯文出現在可編輯預覽框、原關鍵字保留，按「用譯文搜尋」才用譯文搜尋，不會偷改。

**雙軌精修字幕（v1.6.7）**：播放器下方「雙軌精修」開關。快速軌用既有引擎即時顯示、永不等待；只有已啟用「Bilibili Index-Translate（免費公開 API，免申請）」範本時，精修軌才把原文批次（10 句或最舊等 6 秒）送 Index-Translate，依前後文/角色名/術語表重譯，回來只替換對應句並標「精修」與實際引擎，逐字稿保留原文與快速譯文可查，不跳動錯位。編號/行數對齊驗證：不一致逐句重試，仍失敗保留快速譯文。限流（429/412）/逾時/離線自動降載停用精修 120 秒並在狀態列明示，快速軌不受影響。適用 ASR 原文字幕（YouTube/Twitch/Bilibili 音訊辨識）、聊天/彈幕（俚語精修）與 Bilibili 官方字幕（只送播放位置附近 20 句視窗，不整部送出；上傳字幕檔送前 30 句）。未啟用 Index 範本時不送出、狀態列明講原因。精修文字會送 Bilibili，免費公開 API 無限流/條款/SLA 保證。

## 元件一鍵下載

「元件」頁可偵測 yt-dlp、ffmpeg、Edge/Chrome、faster-whisper、whisper.cpp 與供應商狀態。
一鍵下載來源（按下確認才下載，顯示進度，下載後自動驗證版本）：

- yt-dlp：https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe（官方 GitHub release，Unlicense）
- ffmpeg：https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/latest/ffmpeg-n9.1-latest-win64-lgpl-shared-9.1.zip（FFmpeg-Builds 的 Windows x86_64 LGPL shared 建置、FFmpeg 9.1、約 79 MB；授權 LGPL-3.0-or-later，建置不含 `--enable-gpl`／`--enable-nonfree` 與 libx264／libx265。解出 `ffmpeg.exe`／`ffprobe.exe` 與 shared DLL 到 `tools/`，授權檔保留為 `tools/ffmpeg-LICENSE.txt`、建置資訊在 `tools/ffmpeg-BUILD-INFO.txt`；原始碼見 https://ffmpeg.org/download.html 與建置來源 https://github.com/FFmpeg-Builds/FFmpeg-Builds）

本安裝包**不包含** yt-dlp／ffmpeg／Lightpanda 執行檔；ffmpeg 為外部元件，本程式以子程序呼叫、不連結其函式庫。v1.4.1 以前下載的 gyan.dev essentials 為 GPLv3 建置，元件頁偵測到會提示重新下載 LGPL 版覆蓋，不會自動刪除你的檔案。第三方授權總覽見 `THIRD_PARTY_NOTICES.md`。

## STT／翻譯供應商設定範例

### Breeze-ASR-25（聯發科，台灣華語，v1.3.0 新增）

[Breeze-ASR-25](https://huggingface.co/MediaTek-Research/Breeze-ASR-25) 是聯發科研究院以 Whisper large-v2 微調的語音辨識模型，專攻**台灣華語（直接輸出繁體）＋英文＋中英混雜**，Apache-2.0 授權。本地版走 faster-whisper／CTranslate2 路線：

1. 先 `pip install faster-whisper`。
2. 到「元件」頁按「下載並套用 Breeze-ASR-25」，確認後從 Hugging Face 下載約 **1.5 GB** 模型到 `models/`（顯示進度，失敗會明講原因；可刪除重下）。下載完成會自動把 STT 供應商設為 Breeze-ASR-25。
   - 來源說明：原始模型為官方 `MediaTek-Research/Breeze-ASR-25`；CTranslate2 int8_float16 轉換版為社群 `shdennlin/breeze-asr-25-ct2`（以 ct2-transformers-converter 自官方格式轉換，Apache-2.0）。模型**不打包**在本安裝包內。
3. 來源語言選「自動」或「繁體中文」（英文亦可）；**日文等其他語言不在 Breeze 優化/驗證範圍**，選了會被明確拒絕並提示切回一般 Whisper 模型，不會產生假字幕。
4. 設定頁可選運算裝置：`auto`（有 NVIDIA GPU 自動使用，建議）／CPU／CUDA。large 模型在純 CPU 上可能跟不上直播（延遲上升、跳塊），診斷欄會誠實顯示延遲與逾時；建議有獨顯 GPU，或接受較高延遲。
5. 預設 STT 不變，不會擅自改用 Breeze；你選了才下載、才套用。Breeze 已輸出繁體，目標繁體時的簡→繁轉換不會破壞既有繁體。

### 全本地（免雲端金鑰）

- STT：`pip install faster-whisper` 後，設定頁 STT 選「faster-whisper」，模型填 `base`（較快）或 `small`（較準，首次會下載模型）。
  - 或下載 whisper.cpp 執行檔與 ggml 模型，設定頁選「whisper.cpp」並填兩個路徑。
- 翻譯：安裝 Ollama（https://ollama.com），執行 `ollama pull qwen2.5:7b`；設定頁翻譯選「OpenAI 相容」，端點 `http://127.0.0.1:11434/v1`，模型 `qwen2.5:7b`，金鑰留空。
  - LM Studio 同理：開啟本機伺服器後端點通常是 `http://127.0.0.1:1234/v1`。

### 雲端（OpenAI 相容）

- STT 選「OpenAI 相容」，端點 `https://api.openai.com/v1`，模型 `whisper-1`，填你的金鑰。
- 翻譯選「OpenAI 相容」，端點同上，模型填你帳號可用的 chat 模型，填金鑰。
- 其他 OpenAI 相容服務（OpenRouter 等）把端點與模型換成該服務的即可。
- LibreTranslate：翻譯選「LibreTranslate」，端點填你的 LibreTranslate 伺服器網址。

金鑰只存本機 `data/config.json`，設定匯出不含金鑰。請勿把金鑰貼到聊天或公開場合。

## Lightpanda（可選進階元件）

[Lightpanda](https://github.com/lightpanda-io/browser) 是 AGPL-3.0 授權的無頭瀏覽器，支援 CDP server。
Windows 官方安裝需透過 **WSL2**（或 Docker），**不是必要條件**——本程式預設用系統 Edge/Chrome headless 即可免金鑰搜尋。
若你已在 WSL2／Docker 跑 Lightpanda：

1. 啟動時停用 telemetry：`LIGHTPANDA_DISABLE_TELEMETRY=true ./lightpanda serve --host 127.0.0.1 --port 9222`
2. 本程式設定頁「自備 CDP 端點」填 `ws://127.0.0.1:9222`（WSL2 需確認 Windows 能連到該埠，必要時用 Docker 發布埠）。
3. 授權聲明：Lightpanda 採 GNU Affero General Public License v3.0；本程式僅透過 CDP 網路介面連接使用者自備的 Lightpanda，不包含其程式碼或執行檔。散布 Lightpanda 本身時請遵守 AGPL-3.0。

實測備註（2026-12-17，Linux 版 v1.0.9）：YouTube 搜尋頁解析可行（含 LIVE 標記）；Twitch 動態頁只渲染外殼。無媒體播放／音訊擷取能力，不作直播翻譯主路徑。

## 與空間版配對

設定頁／配對頁可產生配對碼，本地版提供字幕串流 API：`GET /api/subtitles/stream?token=<區網token>`（SSE）、`GET /api/cues`。
目前為**預留介面，尚未連上空間伺服器**，介面會誠實標示，不假裝已配對。
逐字稿可「橋接匯出」JSON，事後翻譯後再「橋接匯入」譯文（不含金鑰）；即時翻譯仍需本地／雲端模型。

## 常見問題

- **按開始翻譯說還缺元件／供應商**：照訊息到「元件」頁下載、到「設定」頁選供應商。這是刻意的誠實提示，不會先給假字幕。
- **搜尋沒結果**：看搜尋頁列出的每一層原因。平台改版或擋自動化時，改貼直播連結，或填官方 API 金鑰。
- **取不到音訊串流**：該直播可能是會員限定、DRM 或平台限制，本程式不繞過。換公開直播試。
- **字幕延遲**：快速模式約每 4 秒一塊、準確模式 6 秒，加上辨識與翻譯時間；本地小模型較快、雲端看網路。可用字幕顯示的「延遲校正」微調。
- **手機打不開區網網址**：確認同 Wi-Fi、用 `--lan` 啟動、網址含 token、Windows 防火牆允許 Python。
- **防毒攔截 yt-dlp.exe／ffmpeg.exe**：從「元件」頁重新下載並在防毒軟體允許 `tools/` 資料夾。

## 測試

```
py -3 -m unittest discover -s tests -v
```

涵蓋搜尋解析 fixture、SRT 解析／匯出、音訊切塊與 VAD、設定遮罩／匯出、伺服器 smoke test、插件端點、App 串流工作階段端點與平台同步（簡→繁、嵌入 origin、診斷欄位、看門狗逾時、平行 worker；mock 管線／供應商，不需真 yt-dlp），以及 v1.4.0 四功能（首頁入口順序、對話/語音/文字翻譯、雲端優先與失敗退回、連線測試、OCR tesseract/雲端視覺/兩條都沒就緒、單一模型推薦；mock STT/翻譯/雲端與假 tesseract 執行檔）。共 230 項（72 項基準＋v1.6.7 新增 30 項：精修門檻（只有 Index 範本送出/可關閉）、批次編號對齊與前後文/術語表、漏行逐句重試、同文保留快速、全失敗拋出降載、快速先顯示後只替換對應句、精修快取、429/412 降載停用與佇列丟棄、佇列上限保優先、目標語言不送、管線套用核對原文不錯位、官方字幕視窗上限、搜尋翻譯批次去重/簡轉繁/快取/失敗保留原文/關閉與無供應商、Bilibili 簡介欄位、關鍵字預覽不偷改、發言三語氣、彈幕封包/zlib 批次/事件解析（暱稱遮罩、醒目留言優先）、WS frame 分片組裝、getDanmuInfo 匿名、彈幕聊天啟動/影片拒絕/ingest 決策與精修送出、keyword/draft/refine/search 端點與介面標記；mock 供應商與彈幕連線，真連線證據見版號說明；＋v1.6.6/v1.6.5/v1.6.4 新增 20 項（Index 範本/prompt/UA/代理、Bilibili 解析/搜尋/官方字幕，見 test_v164）；＋v1.6.3 新增 18 項：Twitch 目錄/精確頻道/Helix 解析 fixture、目錄合併去重過濾與零結果誠實引導、登入 Helix 分頁與失敗退回目錄明示、token 保存不外洩/匯出不含/登出清除、裝置代碼 start/poll/假 Client ID 白話錯誤、搜尋頁引導入口標記、auth/search 端點；mock 網路，真帳號登入待真機；＋v1.6.2 新增 8 項：字幕開關偏好往返/匯出、搜尋收合預設、四入口與觀看順序、開關三處同步與全螢幕邊界文案、裝置 CSS；＋v1.6.1 新增 22 項：聊天三狀態 bootstrap（直播/存檔重播/一般影片/無重播存檔）、重播解析（videoOffsetTimeMsec、seek/next continuation 不混淆、replace 變體）、時間格式/offset 上界/seek 判定、重播管線跟隨發出/全部瀏覽/seek 重置重發/未涵蓋跳窗請求/snapshot 與 messages 的 kind/offset/epoch、Innertube 搜尋頁解析/sp 參數/排序/只看直播篩選/下一頁 continuation/失敗誠實、extension position token/CORS 與介面標記；mock 網路與翻譯，不需真金鑰；＋v1.6.0 新增 26 項：語系偵測與翻譯決策（自動/只翻選定/全翻、簡轉繁、純表情連結數字不翻）、連結表情佔位保護、YouTube bootstrap 與 live chat 解析 fixture（Super Chat/會員/版主/置頂/continuation、會員限定與非直播白話錯誤）、Twitch IRC 解析 fixture（PRIVMSG tags/徽章/emote、PING、NOTICE、ROOMSTATE、CLEARMSG、頻道解析）、聊天管線（去重、刷屏合併、批次翻譯、快取、單則失敗不卡、無供應商顯示原文、抽樣丟棄保優先、暫停）、聊天端點（本機/extension、token/CORS/PNA、space_stream 開關）與介面標記；mock 翻譯供應商，不需真金鑰；＋v1.5.0 新增 9 項：模型目錄/狀態機、單一來源推薦、上下文/術語/快取/批次/去重、硬體分級/Vulkan 探測退回 CPU、錯誤分類、設定遷移保留金鑰、sherpa 語系門檻、介面流程標記、影片計畫/目錄端點、字幕檔批次翻譯；mock 供應商/字幕軌檢查，不需真金鑰；＋v1.4.2 新增 8 項：ffmpeg 下載來源為 LGPL、建置授權判定、解壓保留授權檔/DLL/建置資訊、缺授權檔拒絕覆蓋、舊 GPL 版提示重新下載、第三方授權說明與介面/README 明示；＋v1.4.1 新增 17 項：範本套用、三模型分開、設定正規化/遷移、匯出匯入恢復預設不含金鑰、備援順序、重試/溫度/逾時、串流解析、連線分項、容量盤點與刪除保護、自動套用狀態一致；mock 供應商/服務，不需真金鑰）。

## 平台同步（v1.1.0 起，與 App 已驗證功能對齊；v1.1.1 補空間版直連 CORS/PNA）

共用規格、各版原生實作（本地版 Python、插件 JS、App Java/C++），功能目標與資料欄位一致，手段依平台：

- **共用診斷欄位與狀態文案**：狀態列與所有端點回應都帶 `diagnostics`（擷取音量 RMS/最高、已擷取/語音秒數、送辨識塊數、丟舊/靜音略過、辨識回傳/累計字數、STT/翻譯狀態、延遲、翻譯/辨識逾時計次、最近錯誤）與中文 `summary`，失敗一律明講原因，不無聲失敗、不產生假字幕。
- **看門狗逾時跳句**：翻譯超過 10 秒、辨識超過 max(15 秒, 塊長×3) 未回傳就跳過該句繼續下一塊並計次；原生/網路呼叫無法強制中斷，遲到結果直接丟棄。
- **繁體轉換**：目標選繁體中文時，譯文顯示前做簡→繁轉換（台灣用語優先，如软件→軟體、差异→差異），與 App 同源對照表，零付費依賴；選簡體不轉換。翻譯供應商即使回簡體也會轉成繁體。
- **流水線平行**：擷取切塊 → STT → 翻譯三段平行（佇列各留 2 塊，落後丟舊塊保延遲並計次），字幕延遲即時顯示。延遲仍取決於塊長（快速 4 秒/準確 6 秒）＋辨識與翻譯模型速度，本地小模型通常比雲端快。
- **YouTube 嵌入來源識別**：嵌入網址帶實際頁面 `origin` 與官方字幕自動翻譯參數，iframe 以 `referrerpolicy` 讓瀏覽器送出 Referer，盡力符合 YouTube 2025-10 起的嵌入識別規範（錯誤 153）。誠實標示：本地頁面 origin 是 `http://127.0.0.1:8772` 或區網 IP，是否被 YouTube 接受依其政策，不保證；嵌入被拒時請外部開啟觀看，本地版抓公開音訊翻譯不依賴嵌入播放。

既有端點相容不變：`POST /api/extension/translate`、`/api/extension/transcribe`、`/api/extension/stream/start|subtitles|stop`，`--lan` 時一律驗 `X-Lan-Token`（localhost 不豁免），插件跨來源 CORS 照舊，空間版直連三端點（translate／transcribe／status）另開放任意 Origin＋PNA（見上）；回應新增 `diagnostics` 欄位，逾時回 504 並帶 `timeout: true`。

待實測：v1.6.7 Windows 真機雙軌精修手感（快速先顯示、精修替換不跳動、官方字幕視窗精修與計時同步）、搜尋結果翻譯切換與關鍵字預覽操作、Bilibili 直播彈幕直連（防火牆/防毒是否擋 443/2244、熱門房抽樣與精修延遲、暱稱遮罩顯示）、發言草稿三語氣複製貼上；v1.6.3 Windows 真機 Twitch 逐步引導註冊 Client ID、裝置代碼登入（activate 輸入代碼）、DPAPI token 保存/重開免重登/登出清除、登入後 Helix 全站搜尋與下一頁、免金鑰目錄搜尋命中率；v1.6.2 Windows 真機/手機區網字幕開關（播放器左上/本頁全螢幕切換、偏好記住、隱藏時聊天續跑）、新順序首屏播放可見與搜尋收合、橫向並排與鍵盤不遮輸入；v1.6.1 Windows 真機聊天重播跟隨/seek 手感與 YouTube IFrame API 播放時間、全螢幕疊加（本頁全螢幕按鈕）與字幕避讓、發言複製貼上流程、免金鑰搜尋真連線與下一頁、區網 position 輪詢；v1.6.0 Windows 真機 YouTube／Twitch 公開直播聊天真連線與 Ollama 真翻譯聊天延遲、熱門台抽樣與丟棄數、區網輪詢（空間/App/插件）、會員限定/聊天關閉的白話提示；v1.5.0 Windows 雙擊與四入口第一次使用、貼連結自動檢查與單一來源推薦、SenseVoice 下載/辨識延遲與品質、Moonshine/Zipformer 自備模型辨識、上下文/術語/批次翻譯品質、硬體分級與降載、自備 whisper.cpp Vulkan 建置實際後端與速度；Windows 雙擊啟動與 `--lan`、真實 yt-dlp/ffmpeg 抓直播、真實 STT/翻譯供應商延遲與品質、手機區網看字幕、嵌入播放是否被 YouTube 接受、防火牆與防毒攔截；v1.4.0 另待實測：瀏覽器麥克風錄音（localhost 與區網 http 封鎖行為）、真實 tesseract 安裝與中/日/韓/英語言包 OCR 品質、真實雲端金鑰的翻譯/視覺 OCR/連線測試與費用、手機觸控操作四入口。v1.4.2 另待實測：Windows 實際下載 LGPL 建置（約 79 MB）與解壓結構、`ffmpeg -version` configuration 確認、shared DLL 同目錄可執行、真實直播音訊切塊、舊 GPL 版提示與覆蓋。v1.4.1 另待實測：真實 Ollama/LM Studio/OpenRouter/OpenAI 的 /models 清單與分項測試、串流回傳相容性、執行緒/裝置（尤其 CUDA）實際速度、HF 快取容量盤點與刪除、設定匯入/恢復預設與自動套用的手機操作。以上未在 Windows 真機驗證前不宣稱已修好。
