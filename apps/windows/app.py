#!/usr/bin/env python3
"""愛翻譯（AI 翻譯）（本地版，原 AI 直播自動翻譯平台）
Python 3.10+ 標準函式庫核心，零必裝依賴。
只處理公開內容；不繞過 DRM / 登入 / 付費牆；不自動化登入帳號。
"""
import argparse, base64, hashlib, io, json, math, os, queue, re, secrets, shutil
import socket, sqlite3, ssl, struct, subprocess, sys, tempfile, threading, time, urllib.parse
import zlib
import urllib.request, uuid, wave, zipfile
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("AILT_DATA_DIR", BASE / "data"))
TOOLS = BASE / "tools"
VERSION = "1.6.21"
SETTINGS_VERSION = 6
CHANGELOG = [
    {"version": "1.6.21", "date": "2026-12-26",
     "items": ["B站登入不再假成功：掃碼取得 session 後先向 Bilibili 驗證帳號（isLogin＋帳號名）才顯示登入成功；驗證不過清除 session 引導重掃，網路/風控驗證不到明示「未確認」不冒充已登入。登入狀態分已登入（帳號）/未登入/已失效需重登/未確認，載入影片與開啟頁面自動驗證（60 秒快取），失效自動清除；發留言/彈幕或讀留言/字幕軌回 -101（未登入）同樣清除並引導重登。session 照舊 DPAPI 加密只存本機、遮罩、登出清除、不進匯出/log/聊天。",
               "播放器與 QR 登入分開講清：QR session 只用於官方字幕軌/留言/彈幕等程式呼叫，跨來源嵌入 iframe 塞不了 cookie、不假裝已登入播放器。播放器跳登入或 30 秒試看時，介面引導同一瀏覽器先開 bilibili.com 登入再按「重載播放器」（第三方 cookie 可能仍被瀏覽器擋下）、或在播放器降 480P/360P、或官方頁播放；新增「開啟 bilibili.com 登入」與「重載播放器」按鈕。",
               "留言顯示修復：原文先顯示、譯文後補（新增 /api/comments/translate，翻譯慢/失敗不擋原文）；長留言不再截斷 500 字翻譯；空白留言不顯示空列、載入更多與回覆串去重、防連按重複請求；留言區獨立捲動（overscroll 隔離）、長字串換行不重疊、排序切換自動重載；無留言/關閉在清單區明示不留空白。B站留言已登入帶 session 讀取，session 失效自動退匿名並明示；412/風控明示並引導登入後再讀或官方頁，不繞風控。插件代理 POST /api/extension/comments 形狀不變。",
               "Google/Twitch 入口盤點：無死按鈕（90 個 onclick 皆有處理函式）；YouTube/Google 直接發言未內建明示＋複製貼上/開官方備援，Twitch 官方登入逐步引導（自建 Client ID、裝置代碼）與失敗白話重試維持。真帳號掃碼、登入後官方字幕與播放超過 30 秒待使用者實測，不宣稱真機確認。"]},
    {"version": "1.6.20", "date": "2026-12-24",
     "items": ["②文字翻譯新增 PLaMo 3 Translate／Hy-MT3 一鍵範本（預設品質級、自填金鑰遮罩保存、非預設、不改①辨識；價格／授權／資料送出各一句，失敗退回原引擎並明示實際引擎）。",
               "新增本地翻譯模型目錄四級（預設推薦品質級 8B／7B、記憶體不足降級、0.8B 低階備選）＋llama.cpp／Ollama 本地端點範本；權重確認後才從官方連結下載，不打包。",
               "兩者純文字翻譯：圖文先 OCR 只翻文字，不送圖片；官方 prompt 組裝、簡轉繁把關、不強制句尾句點。",
               "說明精簡：程式內長說明縮成一句白話、必要邊界各一句，功能不刪。真金鑰、真 GGUF 與 Windows 真機待實測（mock 驗證，不宣稱真 API 已通）。"]},
    {"version": "1.6.19", "date": "2026-12-22",
     "items": ["自動檢查更新（不用上架、免金鑰）：啟動時背景查一次 GitHub Releases（不擋啟動首屏，有新版才在首頁提示），設定頁「版本與更新」常駐目前版號、上次成功檢查時間與手動檢查按鈕。六版共用同一 repo 且全是 prerelease，不用 /releases/latest（只回非 prerelease 全 repo 最新一筆、不分平台），改打 releases 列表依 windows-v 前綴過濾、版號數字逐段比取最高；同版或較低不提示。用 ETag 快取（304 不計配額）存本機，不內建任何 token；查不到/逾時/配額用完顯示「暫時查不到，稍後再試」＋上次成功檢查時間，不假裝已是最新",
               "更新頻道可選正式版／測試版（設定頁「版本與更新」，預設測試版）：選測試版正式版與測試版都認、取版號最高；選正式版只認 prerelease=false 的 windows-v 版。目前全部是測試版，選正式版會查不到新版，直到有正式版發布才會提示，介面白話明示不假裝已是最新。切換後立即重新檢查並顯示結果；頻道存使用者設定檔，覆蓋更新備份保留不重置",
               "一鍵下載更新（確認才下載，不背景偷下載）：有新版顯示新版號＋Release 說明摘要＋ZIP 大小，按「下載並更新」確認後下載並驗大小與 Release 資產一致，不一致停下白話報錯、不覆蓋。下載後解壓到暫存區驗包內版號，先備份全部使用者設定/金鑰/登入/資料庫檔（data/config.json、twitch_auth.json、bilibili_auth.json、app.db 等），再由更新腳本等主程式結束後覆蓋程式（避開 Windows 執行中鎖檔與 start.bat），保留 data/ 設定與金鑰，失敗還原備份白話報錯，成功自動重新啟動新版。手動覆蓋 ZIP 解壓保留 data/ 的舊方式仍可用"]},
    {"version": "1.6.18", "date": "2026-12-21",
     "items": ["疊加按鈕不再壓播放器四角（實測回報修正）：一般畫面移除播放器內的字幕開關（改用播放器下方控制列的「字幕：開/關」，不再壓左上頻道頭像/標題）；全螢幕/頁內放大改右側中段可收合「愛翻譯」控制列（字幕/翻面/聊天疊加/播放設定/退出集中在右邊中間，進全螢幕先展開約 6 秒自動收合、點「愛翻譯」再展開），不再壓右上 CC/設定齒輪、左上標題與右下控制列，退出鈕在控制列內可按、也可按 Esc。聊天疊加移至左側中段（上下各留 72/84px 避開播放器上下控制區），字幕縮寬避開疊加與控制列",
               "直播聊天可捲動看歷史＋不強制跳底：聊天清單與全螢幕聊天疊加都可捲動（overscroll 隔離、不與頁面捲動打架）；上滑看歷史時新訊息不把畫面拉回底部，顯示「↓ 回到底部（N則新訊息）」，按了或自己捲回底部才恢復自動跟隨。疊加先前 pointer-events 穿透不可互動，本版改可捲動並保留捲動位置（顯示最近 100 則）；重播 seek 重新對齊時若正在看歷史也不強制跳底，跟隨播放進度與手動捲動相容",
               "新增「播放設定」面板（播放器下方控制列與全螢幕控制列都可開，面板置中不壓四角）：播放速度與音量/靜音在能控制時才啟用——YouTube 嵌入走 IFrame API、HLS 直接控制影片元素；Twitch/Bilibili 嵌入沒有可用的控制 API，明示不能調並引導用播放器自己的設定或開啟官方頁面，不假裝能調。含我方翻譯字幕開關、官方字幕（CC）引導（嵌入已帶 cc_load_policy，開關按播放器 CC，我方按鈕已移開不擋）、全螢幕/頁內放大/翻面/聊天疊加入口集中",
               "畫質提示白話說明：播放到一半畫質突然變差多半是自動畫質依即時網速降檔（網路變慢先降畫質保播放不中斷）；可按播放器設定齒輪手動選較高畫質，但嵌入播放器的畫質選項有限、網路不穩仍可能緩衝；程式指定/鎖定畫質的 API 已被 YouTube 棄用、不生效，本程式無法強制鎖定高畫質，要穩定高畫質請開啟官方頁面/App 調整。面板只在讀得到時顯示目前畫質/解析度，讀不到不假造",
               "介面減雜（功能不刪、只收合分層，四入口順序不變）：首屏只留播放器＋字幕＋主要控制；全螢幕/字幕開關長說明收進「說明」展開區，引擎狀態保留一行摘要（雙軌精修細節收進診斷展開區），聊天室長說明收合、聊天統計收進「聊天統計」展開區只留狀態一行，頁首說明縮短白話，按鈕文字可換行不擠壓"]},
    {"version": "1.6.17", "date": "2026-12-21",
     "items": ["一鍵本地模型自我測試（設定頁①語音轉文字區「一鍵測試本地模型」）：用內建已知答案測試音（SenseVoice 官方範例日文＋中文，Apache-2.0）走完整管線——檢查目前辨識引擎是否就緒（缺套件/模型未下載明示大小與下一步、不自動下載）→載入辨識原文與預期對照判定（關鍵字命中＋相似度）→目前翻譯引擎翻繁體中文並把關。每步即時狀態與耗時、失敗停在該步白話說明＋下一步、原始錯誤收診斷詳情；明確判定全部通過／辨識通過翻譯失敗／辨識通過翻譯未設定（引導啟用 B站 AI 翻譯免金鑰範本，不把未設定判成模型故障）／辨識失敗／未就緒。不需麥克風、不改設定資料、可取消；影片管線或麥克風聆聽進行中會拒絕並明示，避免兩個辨識搶模型。Breeze 只適用台灣華語，自動只測中文案例並明示",
               "雲端 AI 翻譯檢查（比照空間版排查）：設定存入後讀回驗證、目前引擎顯示與實際呼叫一致、B站 Index-Translate 免金鑰真連線（瀏覽器標頭、412 白話退回不卡管線）、zh-TW 台灣繁體把關（簡體/粵語殘留重試或退回備援）、失敗退回既有引擎並明示實際路線。沙盒實測 Index 日文/簡中→台灣繁體成功（約 1.0–1.5 秒、無簡體/粵語殘留）；使用者電腦無 Ollama/雲端金鑰時，啟用 B站 AI 翻譯即可免金鑰翻譯，自我測試翻譯步未設定會明示引導",
               "全螢幕翻面：頁內放大/系統全螢幕內新增「⇋ 翻面」按鈕（播放器下方控制列也有），兩個方向切換——直式視窗（手機區網連入）放大自動轉橫向、翻面換另一邊（+90°/-90°），橫式翻面為 180°；字幕/聊天疊加/字幕開關/退出鈕跟著翻不重疊、不重載播放器、播放不中斷，記住上次方向，退出還原。桌面系統全螢幕路徑（逾時降級頁內放大、Esc 退出）不變",
               "影片留言讀取＋翻譯（影片頁下方留言區）：YouTube（自寫最小 Innertube，不碰 GPL）與 Bilibili（公開評論 WBI 介面）留言作者/時間/按讚數/置頂/回覆數，原文＋繁中譯文可切換，熱門/最新排序、載入更多、回覆串展開；翻譯走目前引擎批次快取去重，已是繁中不重翻、簡中本地簡轉繁，翻譯未設定顯示原文並明示。留言關閉/無留言明示不假造、不讀 Cookie；B站 412/風控白話退路；Twitch 明示不適用（請用聊天室翻譯）。插件 B站留言備援代理端點 POST /api/extension/comments（對齊插件 v0.7.6 請求與 X-Lan-Token，匿名抓取、412 白話 error_code）。沙盒真連線：YouTube 公開影片留言 20 串、Bilibili 留言熱門/最新與插件代理皆成功",
               "Bilibili QR 掃碼登入（影片頁 Bilibili 列與留言區入口）：產生 QR（180 秒倒數/重新產生）→手機 B站 App 掃碼→狀態白話顯示（未掃碼/已掃待確認/成功/過期）→session 以 Windows DPAPI 加密存本機（不進設定匯出/log/聊天，登出清除，只送 bilibili.com）。用途：官方 CC/AI 字幕軌（登入後查軌帶 session）、留言/彈幕發言（先預覽確認才送出，不自動送）、帳號顯示/登出/過期偵測重新登入。passport 為非官方文件端點、可能失效，介面明示；會員/地區/付費只用帳號本身權限不繞過；不要求貼 SESSDATA、不讀瀏覽器 Cookie。真帳號掃碼待使用者實測",
               "登入入口盤點修正（不允許死按鈕）：Twitch 官方登入引導開啟時自動展開搜尋區、狀態讀取失敗明示、授權頁被瀏覽器擋下時提示點連結；Google/YouTube 登入發言未內建改為可按按鈕，按下明示原因與備援（複製開官方/插件）；Bilibili 官方開啟在未載入影片時明示先貼連結；聊天發言③登入發言按鈕按下說明 Twitch/Google/B站各自狀態與下一步"]},
    {"version": "1.6.16", "date": "2026-12-21",
     "items": ["對話翻譯對方語音同型問題查證與修正：本地版 SenseVoice 走原生 sherpa-onnx（from_sense_voice＋accept_waveform 浮點取樣），不手組 ONNX tensor，空間版的 tensor(int64)/int32 型別錯誤在本地版不成立——沙盒以官方 SenseVoice int8 模型＋已知答案測試音實跑我方繁中、對方日文、英文、韓文皆辨識成功（日文對方路徑正常）。但查到同家族語言參數缺口：SenseVoice 標籤寫中/英/日/韓/粵，目錄語言清單卻漏粵語（yue）與 zh，選粵語會被擋下；本版補齊 yue/zh 語言對照，對話/語音語言選單新增粵語",
               "各辨識引擎語言參數統一：SenseVoice（zh-TW/zh-CN/zh→zh、en/ja/ko/yue 原碼、其他 auto）、faster-whisper/Breeze/雲端 STT（zh-TW→zh、日文 ja、粵語 yue）、whisper.cpp 補上原本漏傳的 -l 語言參數（對方日文不再只靠自動偵測）。Breeze 只適用台灣華語＋英文，對方說日文時不再直接失敗卡住：辨識失敗會自動退到其他已就緒的引擎（已下載的 SenseVoice/Breeze、已設定的 whisper.cpp/雲端 STT、已快取的 faster-whisper，不會偷偷下載大模型），畫面明示實際使用的辨識引擎與退路原因；每個引擎只試一次、失敗引擎 60 秒內不重試，避免麥克風字幕每塊重打失敗引擎的迴圈",
               "辨識錯誤白話化：對話/語音/同頁麥克風字幕失敗時只顯示原因＋下一步（模型未下載、語言不適用、模型格式不相容、雲端連不上等），原始錯誤訊息收進「診斷詳情」收合區，不再把堆疊式訊息直接丟給一般使用者。對話雙方、語音翻譯、影片同頁麥克風字幕共用同一條辨識管線，一併修正"]},
    {"version": "1.6.15", "date": "2026-12-21",
     "items": ["全螢幕有感修正（同步空間版實測回報「全螢幕沒有作用」）：根因盤點——v1.6.12 狀態機本身有逾時/降級，但按鈕在播放器下方第二列、說明是長段落、狀態只寫在頁面下方 embedNote，按了是否生效第一眼看不出來，容易被當成沒作用。本版按鈕移入播放器正下方控制列（緊鄰開始翻譯）改名「⛶ 全螢幕（字幕＋聊天）」，旁邊加「頁內放大（含字幕）」直接按鈕（不經系統全螢幕、立刻鋪滿視窗），按鈕下方即時狀態列顯示目前是系統全螢幕/頁內放大/一般畫面與退出方式；字幕疊加預設定位 bottom:5%＋z-index 明確分層（字幕不擋點擊、退出鈕最上層），頁內放大直式視窗提示橫向觀看",
               "嵌入播放器內建全螢幕取捨在按鈕旁一句講清：YouTube/Twitch/Bilibili iframe 刻意不給全螢幕權限，因為用播放器自己的全螢幕，翻譯字幕與聊天疊加會留在跨來源 iframe 外看不到；要用我們的全螢幕/放大才有字幕。桌面瀏覽器保留系統全螢幕（2.5 秒逾時/拒絕自動降級頁內放大、不重載播放器、字幕聊天保留、Esc/右上角退出），與空間版手機 WebView 當機情境不同",
               "AI 語音翻譯同頁整合（嵌入可播影片）：YouTube/Twitch/Bilibili 可嵌入/HLS 載入後，播放器下方直接出現「AI 語音翻譯（同頁麥克風字幕）」面板，不必切官方頁——影片在本頁播放出聲，按「開始 AI 語音翻譯」允許麥克風，麥克風聽喇叭即時辨識翻譯，字幕同時顯示在面板大字幕與播放器字幕疊加（全螢幕/放大也看得到）、保留歷史。誠實標示實際來源是瀏覽器麥克風聽喇叭聲（本地版沒有 WASAPI loopback 系統音訊擷取，不假裝有）、不要戴耳機。重用 v1.6.14 麥克風元件：音量條、原文/譯文、引擎顯示、權限拒絕白話、無聲音不送辨識不幻覺、停頓斷句/碎片合併/上下文/繁體把關/句尾不強制句點",
               "字幕來源講清不卡死：載入後自動檢查官方字幕，有官方字幕優先翻譯顯示；無官方字幕時計畫區明示三條路（開始翻譯走公開音訊辨識／同頁 AI 語音翻譯麥克風聽喇叭／只看聊天），按開始翻譯失敗不再只跳 alert，改就地顯示原因＋下一步並捲到同頁麥克風面板。引擎誠實顯示①STT 實際引擎與是否需下載本地辨識模型、②翻譯實際引擎（雲端翻譯不需下載模型），未設定明示缺什麼與設定入口，不假裝聆聽。禁止轉載官方開啟麥克風模式、B站判定/嵌入/搜尋標示、聊天/重播/搜尋、字幕隱藏維持；不代理繞過禁止轉載、不抽串流、不讀 Cookie"]},
    {"version": "1.6.14", "date": "2026-12-21",
     "items": ["新增「官方開啟＋麥克風字幕」模式（禁止轉載/不可嵌入的替代路）：Bilibili 禁止轉載（rights.no_reprint=1）、地區/會員付費、番劇無集數或嵌入參數不完整時，播放器區與 Bilibili 列第一眼顯示三步流程——①按「在 Bilibili 官方頁播放」到官方頁播放並開喇叭 ②切回本頁按「開始聆聽」 ③麥克風聽喇叭聲音即時辨識翻譯成大字幕（原文＋譯文）。官方開啟只開官方頁，不代理、不抽串流、不繞過禁止轉載/地區/會員/付費限制；禁止轉載仍不載入嵌入播放器、不啟動公開音訊字幕管線",
               "麥克風字幕沿用既有引擎與規則：辨識用設定頁①語音轉文字（faster-whisper/Breeze/SenseVoice/whisper.cpp/雲端 STT，畫面顯示實際引擎不假標籤）、翻譯用②文字翻譯（含已啟用的 B站 AI 翻譯 Index-Translate，未啟用不送出）；前端以音量停頓約 0.8 秒/最長約 7 秒切段、後端 SentenceSegmenter 合併短碎片與未完句、翻譯附前文上下文、繁體後處理與句尾不強制句點沿用。無聲音不送辨識：前端音量未達門檻不切段送出，後端轉 wav 後量測語音秒數不足約 0.35 秒略過不辨識，不產生幻覺字幕；收音音量條與狀態分清「有沒有收到聲音」與「辨識有沒有回字」",
               "系統音訊盤點（誠實標示）：本地版目前沒有 WASAPI loopback/系統音訊擷取路徑（只有瀏覽器麥克風 getUserMedia 與公開串流音訊擷取），本模式實際來源是瀏覽器麥克風聽喇叭聲，畫面明示不要戴耳機（耳機聲音麥克風聽不到）、喇叭開大聲並靠近麥克風；不假裝有系統音訊。麥克風權限拒絕/找不到裝置/被其他程式占用/非 localhost 被封鎖時白話明示原因與下一步；STT 或翻譯未設定時明示缺什麼與設定入口，不假裝聆聽中"]},
    {"version": "1.6.13", "date": "2026-12-21",
     "items": ["修正 Bilibili 嵌入播放器載入後立刻被覆寫的 bug（根因）：影片頁 loadPlayer 先依 Bilibili 解析結果把官方嵌入 iframe（或禁止轉載/下架的白話說明＋「在 Bilibili 開啟」）放進播放器區，緊接著的平台分支卻對 Bilibili 也落入最後 else，把播放器區覆寫成「此平台無法嵌入播放」——可嵌入影片看不到播放器、禁止轉載影片也看不到正確原因與替代路。改為 Bilibili 分支完整處理後不再被後段覆寫；YouTube/Twitch/HLS/其他平台分支不變",
               "Bilibili 搜尋結果標示轉載狀態：搜尋介面本身不回 rights，結果先顯示後再分批查證每支影片的 rights.no_reprint（快取＋自我限流，不擋搜尋與點選），卡片標「禁止轉載 · 嵌入不能播」或「可嵌入播放」，查不到標「轉載狀態未知（點開查證）」不假裝；禁止轉載點開仍明示原因＋官方頁替代路並停止字幕管線",
               "嵌入參數不完整明示：公開查詢失敗（412/風控/網路）導致 aid/cid 缺失時，先以 pagelist 備援補 cid/分P；仍缺 aid 或 cid 時明示「嵌入參數不完整、官方播放器可能顯示錯誤頁」與重試/官方頁下一步，不再假裝正常載入。官方嵌入參數 aid/bvid/cid/p/isOutside、多P cid 校正、番劇 episodeId/seasonId、直播 blanc 維持完整；登入提示/地區/付費/刪除事前偵測與字幕管線停止維持"]},
    {"version": "1.6.12", "date": "2026-12-21",
     "items": ["全螢幕防卡住（查證空間版同型問題）：我方「全螢幕＋聊天疊加」按鈕舊版裸 await requestFullscreen/exitFullscreen，無逾時、無防連按、無進入驗證，瀏覽器拒絕或不回應時只在頁面下方留一行字、全螢幕內沒有退出按鈕（只能 Esc）、強制開啟的聊天疊加退出後不還原——本版全修：2.5 秒逾時、防連按、進入/退出驗證（以 fullscreenElement 實際狀態為準）、全螢幕/放大內右上角退出按鈕、Esc 退出還原進全螢幕前的聊天疊加開關，可反覆進出",
               "瀏覽器拒絕或逾時不進系統全螢幕時，自動降級「頁內放大」：只加 CSS 鋪滿視窗、不移動或重載播放器 iframe，播放不中斷，翻譯字幕與聊天疊加保留，畫面明示「不是系統全螢幕」，按右上角「退出放大」或 Esc 還原；逾時後系統全螢幕才進入時自動接管並收掉頁內放大",
               "iframe 權限查證結論（不改）：YouTube/Twitch/Bilibili 嵌入 iframe 維持不給 fullscreen/allowfullscreen（v1.6.10 刻意設計，播放器內全螢幕會把字幕與聊天疊加留在跨來源 iframe 外看不到也切不了）；我方全螢幕是對本頁 playerWrap 元素呼叫，不需要 iframe 的 fullscreen 權限，補上反而讓疊加消失。Edge/Chrome/Firefox 走標準 Fullscreen API，舊版與 Safari 走 webkit/moz 前綴備援（無 Promise 時輪詢驗證）"]},
    {"version": "1.6.11", "date": "2026-12-21",
     "items": ["B站 AI 翻譯設定入口直觀化：設定頁「② 文字翻譯」最上方直接顯示「B站 AI 翻譯（Index-Translate，免費免金鑰）」卡片（啟用/停用＋目前引擎狀態＋文字/圖片送 Bilibili 明示）；影片頁播放器附近顯示目前翻譯引擎與啟用/停用/設定入口；版號在設定頁與頁首可見",
               "範本套用改走後端原子套用＋寫入後讀回驗證：供應商範本（Ollama/LM Studio/OpenAI 相容/OpenRouter/B站 AI 翻譯/自訂）套用失敗會明示並還原下拉，不再看起來已設定實際用舊引擎；一般設定儲存也回報讀回驗證結果。啟用 B站 AI 翻譯會設為主要翻譯引擎（既有供應商作備援），停用退回既有引擎並明示；供應商標籤與端點不一致時不再冒充 Index-Translate",
               "Index-Translate 請求統一帶瀏覽器 UA＋Referer/Origin（聊天/精修/搜尋/聊天彈幕/圖文/模型清單/連線測試/插件代理全路徑）；HTTP 412 白話明示為 Bilibili 流量管制/限流、不無限重試、退回既有引擎不卡管線",
               "繁體把關加強：prompt 全中文明示繁體中文（台灣）且不用粵語書面語；簡體＋粵語殘留偵測重試，仍粵語則退回備援引擎；台灣詞彙後處理補「實時→即時、視頻→影片、軟件→軟體、網絡→網路」等繁體字形的大陸用語",
               "AI 雲端翻譯設定全面檢查修正：端點貼上完整 /chat/completions 或 /models 路徑、漏填 https:// 會自動校正；切換範本時舊範本建議模型不殘留到新供應商；連線測試模型不在清單時明示「位址可連通但模型未確認」不假裝成功；有效設定顯示與實際主要/備援引擎一致"]},
    {"version": "1.6.10", "date": "2026-12-21",
     "items": ["全螢幕整合：嵌入播放器（YouTube/Twitch/Bilibili iframe）不再給 allowfullscreen、HLS 影片 controlslist=nofullscreen，避免用播放器內全螢幕時翻譯字幕與聊天疊加被留在跨來源 iframe 外看不到也切不了；改用本頁「全螢幕＋聊天疊加」按鈕，字幕開關、字幕與聊天疊加都在全螢幕內，退出自動還原",
               "Bilibili 嵌入登入提示明示：官方嵌入播放器可能跳出登入提示，可關閉提示繼續匿名播放（畫質與官方字幕軌可能受限）；本程式不代登入、不讀 Cookie，要登入請按「在 Bilibili 開啟」到官方頁自行登入，字幕改走公開音訊辨識或匿名可得的官方軌",
               "延遲診斷誠實化：總延遲標明為估算上限（切塊長度＋排隊/辨識/翻譯），分段改標「切塊」而非擷取，移除寫死 0ms 的假「顯示」分段（顯示延遲未量測，不假裝數字）"]},
    {"version": "1.6.9", "date": "2026-12-21",
     "items": ["Bilibili 播放狀態查證：播放前以公開 view/season/live API 查 code/message/state/rights，影片不存在/已下架（-404 等）、地區/會員/付費（-403）、UP 主禁止轉載（rights.no_reprint=1，主站可播但外鏈嵌入回錯誤頁，複現 BV19AngzXEaF）、番劇無可播集數時不再載入官方錯誤頁 iframe，白話明示原因＋下一步＋「在 Bilibili 開啟」備援，並停止字幕管線（不啟動音訊辨識）；付費/地區標示但公開介面仍回正常時照常嵌入並警告，以官方播放器判定為準，不繞限制、不讀 Cookie",
               "Bilibili 嵌入參數校正：多 P 以 view 回傳 pages 的 cid 為準（貼入的錯誤/過期 cid 會被校正、p 超界夾回）、番劇 ss 先解析出第一集 episodeId 再嵌入（官方文件 episodeId 為 OGV 必填，seasonId 單獨嵌入會進錯誤頁）、ep 補 seasonId；b23 短連結解析到非影片頁（專欄/動態等）明示無法播放",
               "無聲幻覺字幕把關：音訊塊改量測語音秒數（20ms 幀 RMS），整塊語音不足約 0.35 秒不送辨識；faster-whisper/Breeze 段落以 no_speech_prob＋avg_logprob 丟棄低信心段；插件送來的音訊同樣先量測靜音，靜音塊回 0 字不辨識。播放錯誤/無聲時不再產生日文亂碼式幻覺字幕，診斷計數靜音略過"]},
    {"version": "1.6.8", "date": "2026-12-21",
     "items": ["下載分清：介面分「① 語音轉文字（辨識）」「② 文字翻譯」並各顯示引擎與是否需下載；雲端翻譯（含 Index-Translate 範本）明示「不需下載模型，只送文字」；本地 STT 卡標「語音辨識模型，不是翻譯模型」＋大小用途；yt-dlp/ffmpeg 標串流擷取元件、Tesseract 標 OCR 語言包。官方字幕/聊天彈幕/搜尋/純文字/圖文/已設雲端 STT 不被下載提示擋；影片無官方字幕且未設雲端 STT 時三選一（下載本地辨識模型/設定雲端辨識/只看官方字幕與聊天）",
               "斷句改以停頓＋句末標點＋最大等待為主，固定切塊只作上限：短碎片合併、日文助詞/て形與中文連接詞結尾延續、partial 原文先顯示完成定稿替換、翻譯附前 1–2 句上下文（只翻新句）、字幕最短停留與兩行上限；參數停頓約 0.8 秒、最大累積約 7 秒，診斷顯示斷句原因/等待。官方字幕/聊天/搜尋/純文字不套用；對話/語音整段錄音定稿不切塊",
               "繁體修正：所有路徑 prompt 明示「繁體中文（台灣）」禁止簡體；輸出後處理 zh-TW 一律簡→繁＋台灣詞彙（軟體/影片/網路等）共用一套並擴充對照表，仍偵測簡體專用字時診斷計數並重試一次；zh-CN 不誤轉、原文不轉",
               "句尾句點：字幕顯示移除強制句尾「。」/「.」，問號驚嘆省略號保留，逐字稿/匯出保留完整標點；partial 不加句點，碎片合併先去假句點，prompt 明示未完句不補完整句，小數點/縮寫不誤刪"]},
    {"version": "1.6.7", "date": "2026-12-21",
     "items": ["雙軌精修字幕：快速軌既有引擎即時顯示不等待；已啟用 Bilibili Index-Translate 範本時，精修軌以批次（10 句或 6 秒）依前後文/角色名/術語表重譯，回來只替換對應句（逐字稿保留原文與快速譯文可查、標示實際引擎與精修狀態，不跳動錯位）。編號/行數對齊驗證，不一致逐句重試、仍失敗保留快速譯文；限流（429/412）/逾時/離線自動降載停用精修 120 秒並明示。精修可開關；未啟用 Index 範本不送出。適用 ASR 原文字幕（YouTube/Twitch/Bilibili 音訊辨識）與 Bilibili 官方字幕（播放位置附近視窗精修）",
               "搜尋結果翻譯：Bilibili/YouTube/Twitch 搜尋結果標題/簡介/頻道（UP主）批次翻譯成目標語言（快取去重、簡中轉繁本地處理），可切換原文/譯文；翻譯失敗保留原文不擋搜尋與播放。關鍵字可選先翻成簡體中文/日文/英文預覽（可見可改，按下才用譯文搜尋，不偷改）",
               "Bilibili 直播彈幕翻譯：匿名 WebSocket 接公開彈幕（getDanmuInfo 免登入 token、uid=0、不擷取 Cookie、不冒充登入；未登入暱稱由官方遮罩、彈幕文字可讀），沿用聊天預設（語系偵測/去重/忙碌抽樣/重要優先/原文+譯文），快速軌先顯示、Index 精修俚語後替換；接不到（未開播/風控/網路擋直連）照實降級明示。發言草稿新增語氣（禮貌/口語/粉絲聊天）：中文翻直播語言先預覽確認，沿用複製貼上邊界不自動送出"]},
    {"version": "1.6.6", "date": "2026-12-21",
     "items": ["Index-Translate 一鍵範本正式化：名稱「Bilibili Index-Translate（免費公開 API，免申請）」，一鍵只設定翻譯端點與模型，OCR/圖文視覺同步套用並標用途，不改 STT；免金鑰公開端點正式支援、不要求假金鑰。套用前後明示文字/圖片送 Bilibili、額度/限流/可用性無保證、失敗退回既有引擎；不自動預設",
               "字幕/聊天彈幕/圖文分開 prompt：字幕繁中台灣用語、只輸出譯文、保留行數/順序/專名/術語表，批次行數不一致逐句重試或退回；連線測試一鍵驗證文字翻譯，圖文另報端點/模型狀態",
               "新增插件可用 Index-Translate 代理端點 POST /api/extension/index-translate（區網 token 保護）：由本地版後端以自訂 UA 呼叫，插件不必直連被 extension Origin WAF 412 擋下；不移除 Origin、不繞風控，失敗退回既有引擎並明示"]},
    {"version": "1.6.5", "date": "2026-12-21",
     "items": ["修正 Bilibili Index-Translate 範本整合（依評估報告實測）：內建繁體中文（台灣用語）prompt 模板（只寫「中文」會輸出簡體）、temperature 0、chat_template_kwargs enable_thinking=false、自訂 User-Agent（urllib 預設 UA 會被 WAF 回 412）；併發 1、批次 15 句、失敗退回既有引擎。單句實測延遲 1.3–2.2 秒、批次 15 句約 6.5 秒；官方無限流/條款/SLA 明示，文字會送 Bilibili，非預設、不取代既有雲端模型，不能取得站內 AI 字幕或影片音訊"]},
    {"version": "1.6.4", "date": "2026-12-21",
     "items": ["新增 Bilibili：貼 BV/av、b23.tv 短連結、多 P、番劇/影視 ep/ss、直播房間連結或分享文字即可解析播放（官方外鏈播放器 player.bilibili.com/player.html 與官方直播嵌入；彈幕可開關、翻譯字幕疊在播放器外層不被彈幕遮住；地區/大會員/付費/下架由官方播放器如實顯示，不繞過）",
               "Bilibili 搜尋：影片/直播/番劇/影視關鍵字搜尋（自寫最小 WBI 簽名、免登入免金鑰、快取＋自我限流、排序、下一頁、歷史、點結果播放；關鍵字會送到 Bilibili 並標示；412/風控/介面變更明示並給 Bilibili 搜尋頁備援，不顯示假結果）",
               "Bilibili 翻譯字幕：先查官方 CC/AI 字幕軌，匿名取得得到就解析時間軸翻譯（雙語/隱藏/延遲校正）；匿名查不到明示可能需登入主站，不要求貼 SESSDATA/Cookie，退回既有 yt-dlp/ffmpeg 公開音訊→STT→翻譯。官方播放器無可靠進度回報，字幕用可校正本地計時同步（開始/暫停/±5 秒/手動秒數），seek/暫停/切 P 重新對位",
               "登入邊界明示：不實作主站 Cookie 登入；官方 OAuth 不等於主站登入、不能解鎖大會員/付費/地區/字幕軌；不繞 DRM/地區/會員/付費/年齡/風控，不偽造指紋",
               "可選翻譯供應商範本「Bilibili Index-Translate（免費公開 API，免申請）」：預填 https://index-translate.bilibili.com/v1 與 Index-Translate-35B-A3B、免金鑰；非預設、不覆寫既有模型，免費公開服務無官方限流/條款/SLA、單句實測 1.3–2.2 秒，失敗退回既有引擎；只能翻譯文字，不能取得站內 AI 字幕或影片音訊"]},
    {"version": "1.6.3", "date": "2026-12-20",
     "items": ["同步 Android v1.6.15：Twitch 搜尋兩層——免金鑰公開目錄備援（精確頻道 user(login)／精確分類 game(name) 直播＋熱門與中／日／英／韓目錄首頁關鍵字過濾，明講非全站搜尋、零結果誠實提示並給官方登入引導入口）；searchFor 已被 integrity check 擋下，不偽造 integrity、不冒充登入、不繞驗證",
               "Twitch 官方登入（裝置代碼 device code，免 secret、免 redirect）：搜尋頁未設定時直接給逐步引導（註冊應用程式→複製 Client ID→貼回→twitch.tv/activate 輸入代碼），一般用戶照步驟做；登入後官方 Helix search/channels（live_only＋分頁 cursor）全站搜尋，token 與聊天發言共用、scope 最小只取 user:write:chat",
               "token 只存本機 data/twitch_auth.json（Windows 以 DPAPI 加密、非 Windows 權限限制檔案並明示），不進設定匯出、畫面不顯示 token，登出清除並向 Twitch 撤銷；舊版 Client ID/Secret（client credentials）備援保留"]},
    {"version": "1.6.2", "date": "2026-12-20",
     "items": ["同步 Android v1.6.14：翻譯字幕隱藏開關——播放器左上角明顯「字幕：開/關」＋播放器下方同步按鈕，記住偏好（設定 subtitle_visible），本頁全螢幕也能切；隱藏只藏字幕疊加，聊天不受影響。用 YouTube 播放器內全螢幕時疊加在跨來源 iframe 外、無法顯示或切換，請用本頁全螢幕按鈕（誠實標示）",
               "頁面順序以觀眾體感重排：四入口（順序不變）→直播連結→播放器（首屏可見）→開始翻譯/字幕開關緊鄰播放器→聊天→搜尋（預設收合，播放後自動收合並捲到播放器）→字幕顯示/逐字稿；設定仍在上方導覽最後",
               "依裝置閱讀修正：手機直向常用按鈕拇指可及（觸控高度≥48px）、橫向播放＋聊天疊加/並排、字體行距、鍵盤不遮輸入框（捲動留白）、大螢幕/平板限寬置中"]},
    {"version": "1.6.1", "date": "2026-12-20",
     "items": ["同步 Android v1.6.12/v1.6.13：聊天三狀態（直播中聊天／直播存檔聊天重播／一般影片無聊天室），重播跟隨播放進度、seek 跳對應位置、跟隨/全部載入瀏覽切換",
               "聊天介面改善：作者/時間/原文/譯文層次、重要訊息醒目、自動跟隨＋上滑暫停＋回最新、字體與面板高度、空狀態白話下一步",
               "發言三條路：複製譯文、複製並開啟官方平台為預設；登入發言本版未內建，明講並引導複製貼上或瀏覽器插件（不內建共用 Client ID）",
               "免金鑰搜尋補齊：YouTube Innertube 搜尋優先、只看直播預設開、排序、下一頁、搜尋歷史可點、點結果直接播放並連聊天（含存檔重播）",
               "全螢幕聊天疊加：本頁全螢幕按鈕開啟半透明聊天疊加，可調透明度與字體、不擋播放器控制、字幕縮寬避開、退出還原",
               "聊天輪詢端點支援重播：回應含 chat_kind 與每則 video_offset_ms/offset_label，新增 position 端點供空間/App/插件回報播放位置"]},
    {"version": "1.6.0", "date": "2026-12-20",
     "items": ["新增 YouTube＋Twitch 公開直播聊天室翻譯（免登入、免金鑰；自寫最小 Innertube continuation 輪詢＋Twitch 匿名 IRC 唯讀）",
               "每則先偵測語系：已是目標語言只顯示原文、其他語系才翻（簡中直接轉繁）；可改只翻選定語系或全翻",
               "純表情/純連結/純數字不送翻譯、重複刷屏合併計數、同句用翻譯快取；熱門台抽樣只翻最新並顯示丟棄數",
               "Super Chat/會員/置頂/版主優先永遠翻譯；原文＋譯文雙行、可切只看譯文、譯文標語系標籤",
               "新增聊天輪詢端點供空間/App/插件（沿用 token/CORS/PNA 與 space_stream 開關）"]},
    {"version": "1.5.0", "date": "2026-12-19",
     "items": ["介面流程：貼連結自動檢查、只推薦一個來源、診斷收合、設定常用在前",
               "架構：來源 adapter、MODEL_CATALOG、單一狀態機、錯誤分類",
               "運算：上下文翻譯、術語表、快取、批次、去重、延遲分段、硬體分級",
               "模型：原生 sherpa-onnx SenseVoice 一鍵下載；Moonshine/Zipformer 明示缺口",
               "Vulkan：僅使用者自備 whisper.cpp Vulkan 建置，探測不到退回 CPU"]},
    {"version": "1.4.2", "date": "2026-12-19", "items": ["ffmpeg 改 LGPL 建置並保留授權檔"]},
    {"version": "1.4.1", "date": "2026-12-19", "items": ["本地/雲端模型設定優化"]},
    {"version": "1.4.0", "date": "2026-12-19", "items": ["四功能直觀入口"]},
]
SECRET_KEYS = {"stt_key", "translate_key", "youtube_key", "twitch_secret", "cloud_key"}
DEFAULTS = {
    "target_lang": "zh-TW", "source_lang": "auto", "bilingual": True,
    "font_size": 22, "bg_opacity": 0.65, "position": "bottom", "delay": 0,
    "mode": "fast", "live_only": True,
    "stt_provider": "none", "stt_endpoint": "https://api.openai.com/v1",
    "stt_model": "whisper-1", "stt_key": "", "whisper_cpp_path": "", "whisper_model_path": "",
    "translate_provider": "none", "translate_endpoint": "http://127.0.0.1:11434/v1",
    "translate_model": "", "translate_key": "",
    "youtube_key": "", "twitch_id": "", "twitch_secret": "",
    "cdp_endpoint": "", "pairing_code": "", "space_stream_enabled": True,
    "breeze_device": "auto",  # Breeze-ASR：auto（有 NVIDIA GPU 自動用）/ cpu / cuda
    # v1.4.0 雲端 OpenAI 相容整合；v1.4.1 分開翻譯/視覺/辨識三個模型
    # （cloud_model 為舊版相容欄位，同步等於 cloud_translate_model；
    # 視覺模型留空＝用翻譯模型；STT 需另填 cloud_stt_model，不假設 chat 模型能辨識語音）。
    # 金鑰只存本機、遮罩、匯出不含。預設本地優先：備援順序預設本機/既有供應商先。
    "cloud_provider": "custom", "cloud_endpoint": "", "cloud_model": "",
    "cloud_translate_model": "", "cloud_vision_model": "", "cloud_stt_model": "",
    "cloud_key": "", "cloud_timeout": 60, "cloud_retries": 1,
    "cloud_temperature": 0.2, "cloud_stream": False,
    "fallback_order": "local_first",  # local_first/cloud_first/local_only/cloud_only
    "stt_threads": 0,  # 0=自動（函式庫預設）；>0 傳給 faster-whisper/Breeze/whisper.cpp
    "stt_device": "auto",  # auto/cpu/cuda；與 breeze_device 同步（舊欄位相容）
    "ocr_mode": "auto", "tesseract_path": "",
    "dialog_lang_a": "zh-TW", "dialog_lang_b": "ja",
    # v1.5.0：設定單一真相＋運算配置。舊設定缺欄位時由 DEFAULTS 補齊，不清除金鑰。
    "settings_version": SETTINGS_VERSION,
    "subtitle_source": "auto",  # auto/official/local/cloud/upload；auto 只推薦一個
    "context_enabled": True, "context_lines": 3,
    "batch_enabled": True, "glossary_text": "",
    "hardware_tier": "auto",  # auto/entry/mainstream/flagship
    "gpu_backend": "cpu",  # cpu 預設；vulkan 僅限使用者自備 whisper.cpp Vulkan 建置
    # v1.6.0 聊天翻譯（四版統一預設）：auto 只翻非目標語系；selected 只翻選定語系；all 全翻
    "chat_translate_mode": "auto", "chat_translate_langs": "ja,en,ko",
    "chat_only_translated": False,
    # v1.6.1 聊天介面/重播/疊加（同步 Android v1.6.12/v1.6.13）
    "chat_font_size": 15, "chat_panel_height": 440,
    "chat_replay_mode": "follow",  # follow 跟隨播放進度 / browse 全部載入瀏覽
    "chat_overlay_enabled": False, "chat_overlay_opacity": 0.85,
    # v1.6.2 同步 Android v1.6.14：字幕顯示偏好＋搜尋預設收合
    "subtitle_visible": True, "search_collapsed": True,
    "chat_overlay_font_size": 14, "chat_send_lang": "ja",
    # v1.6.4 Bilibili 彈幕開關（預設開；翻譯字幕疊在 iframe 外層上方）
    "bilibili_danmaku": True,
    # v1.6.7 三項精修：雙軌精修（只在已啟用 Index-Translate 範本時送出）、
    # 搜尋結果翻譯、發言草稿語氣
    "refine_enabled": True,
    # v1.6.11 B站 AI 翻譯啟用旗標：停用時保留端點/模型供再啟用，
    # 但不送出、不冒充已啟用；舊設定由 _migrate_legacy 依端點推定。
    "index_translate_enabled": False,
    "search_translate_enabled": True,
    "search_translate_original": False,
    "chat_send_tone": "casual",  # polite 禮貌 / casual 口語 / fan 粉絲聊天
    # v1.6.19 更新頻道：prerelease 測試版（預設，正式版+測試版都認）/
    # stable 正式版（只認 prerelease=false；目前全是測試版，選正式版查不到新版）
    "update_channel": "prerelease",
}
# v1.4.1 供應商預設範本：套用只填端點與建議模型（模型欄已有值不覆寫），金鑰永遠自己填。
# 本地範本（Ollama/LM Studio）免費離線、資料不離開電腦；雲端範本會送出文字/圖片/音訊、
# 可能依用量收費。Ollama/LM Studio 一般沒有語音辨識端點，辨識模型留空、STT 請用本地引擎。

# v1.6.20 PLaMo 3 Translate＋Hy-MT3（官方規格 2026-12-24 查證）。
# 雲端範本預設品質級、非預設、自填金鑰；本地目錄預設推薦品質級。
# 兩者純文字翻譯（無圖片/OCR/語音），圖文先 OCR 只翻文字。
PLAMO_ENDPOINT = "https://api.platform.preferredai.jp/v1"
PLAMO_MODEL = "plamo-3.0-translate"
PLAMO_TRIAL_MODEL = "plamo-3.0-translate-trial"
HYMT_ENDPOINT_SG = "https://tokenhub-intl.tencentmaas.com/v1"
HYMT_ENDPOINT_GZ = "https://tokenhub.tencentmaas.com/v1"
HYMT_MODEL = "hy-mt3-pro"
TEXT_ONLY_NOTE = "純文字模型：只翻文字，圖片先經 OCR。"
PLAMO_PRICE_NOTE = ("價格（2026-12-24 查證）：正式版輸入 66、輸出 275 日圓/百萬 token（含稅）；"
                    "試用版至 2027-01-31 免費（約每分鐘 8 萬字、每日 200 萬字上限），之後價格未公布。")
PLAMO_LICENSE_NOTE = ("授權：PLaMo Community License，個人/非商用免費免登記，"
                      "商用營收 ≤10 億日圓登記後免費、超過另簽約。")
PLAMO_DATA_NOTE = "資料：翻譯文字送 Preferred Networks（日本），失敗退回原引擎。"
HYMT_PRICE_NOTE = ("價格（2026-12-24 查證）：pro/plus 輸入 0.5、輸出 2 人民幣/百萬 token，"
                   "lite 輸入 0.3、輸出 1.2。")
HYMT_LICENSE_NOTE = ("授權：Apache-2.0 可商用再散布（保留授權聲明）；需騰訊雲帳號開通模型，"
                     "台灣註冊/付款請以官方為準（不保證可註冊）。")
HYMT_DATA_NOTE = "資料：翻譯文字送騰訊 TokenHub（新加坡/廣州，依所選節點），失敗退回原引擎。"
# 本地翻譯模型目錄四級（Q4_K_M 大小、推估 RAM 8K ctx，標推估）。
# 權重不打包：官方 HF 連結引導，使用者確認才下載。
LOCAL_TRANSLATE_CATALOG = [
    {"tier": "快速", "name": "PLaMo 3 Translate 0.8B", "size": "0.57GB",
     "license": "PLaMo Community License", "languages": "53 語言（含繁中）",
     "url": "https://huggingface.co/pfnet/plamo-3-translate-0.8b-GGUF",
     "scenario": "低階電腦/短句備選", "ram": "約 1.2–1.8GB", "recommended": False,
     "ollama_pull": "ollama pull hf.co/pfnet/plamo-3-translate-0.8b-GGUF:Q4_K_M"},
    {"tier": "快速", "name": "Hy-MT3 1.8B", "size": "1.35GB",
     "license": "Apache-2.0", "languages": "102 語言（含繁中）",
     "url": "https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF",
     "scenario": "低階電腦/短句", "ram": "約 2–2.8GB", "recommended": False,
     "ollama_pull": "ollama pull hf.co/tencent/Hy-MT3-1.8B-GGUF:Q4_K_M"},
    {"tier": "平衡", "name": "PLaMo 3 Translate 2B", "size": "1.81GB",
     "license": "PLaMo Community License", "languages": "53 語言（含繁中）",
     "url": "https://huggingface.co/pfnet/plamo-3-translate-2b-GGUF",
     "scenario": "記憶體不足時降級", "ram": "約 2.4–3.2GB", "recommended": False,
     "ollama_pull": "ollama pull hf.co/pfnet/plamo-3-translate-2b-GGUF:Q4_K_M"},
    {"tier": "品質", "name": "PLaMo 3 Translate 8B", "size": "5.28GB",
     "license": "PLaMo Community License", "languages": "53 語言（含繁中）",
     "url": "https://huggingface.co/pfnet/plamo-3-translate-8b-GGUF",
     "scenario": "日常字幕/聊天", "ram": "約 6–7GB，建議 16GB", "recommended": True,
     "ollama_pull": "ollama pull hf.co/pfnet/plamo-3-translate-8b-GGUF:Q4_K_M"},
    {"tier": "品質", "name": "Hy-MT3 7B", "size": "5.15GB",
     "license": "Apache-2.0", "languages": "102 語言（含繁中）",
     "url": "https://huggingface.co/tencent/Hy-MT3-7B-GGUF",
     "scenario": "日常字幕/聊天", "ram": "約 5.8–6.8GB，建議 16GB", "recommended": True,
     "ollama_pull": "ollama pull hf.co/tencent/Hy-MT3-7B-GGUF:Q4_K_M"},
    {"tier": "旗艦", "name": "PLaMo 3 Translate 31B", "size": "19.53GB",
     "license": "PLaMo Community License", "languages": "53 語言（含繁中）",
     "url": "https://huggingface.co/pfnet/plamo-3-translate-31b-GGUF",
     "scenario": "進階可選", "ram": "約 21–23GB，建議 32GB", "recommended": False,
     "ollama_pull": "ollama pull hf.co/pfnet/plamo-3-translate-31b-GGUF:Q4_K_M"},
    {"tier": "旗艦", "name": "Hy-MT3 30B-A3B", "size": "19.50GB",
     "license": "Apache-2.0", "languages": "102 語言（含繁中）",
     "url": "https://huggingface.co/tencent/Hy-MT3-30B-A3B-GGUF",
     "scenario": "進階可選", "ram": "約 20–22GB，建議 32GB", "recommended": False,
     "ollama_pull": "ollama pull hf.co/tencent/Hy-MT3-30B-A3B-GGUF:Q4_K_M"},
]
LOCAL_TRANSLATE_CATALOG_NOTE = ("本地模型在這台電腦跑（llama.cpp/Ollama），權重由你確認後"
                                "從官方連結下載，本程式不打包。")
LOCAL_TRANSLATE_CATALOG_HINT = ("預設推薦品質級；記憶體不足降平衡/快速，0.8B 只作低階備選。"
                                "小模型短句夠用，但俚語/上下文/專有名詞弱於 8B。")
HYMT_OLLAMA_NOTE = "Hy-MT3 Ollama 無官方 library 條目，hf.co 拉法未實機驗證。"

def local_translate_memory_advice(memory_gb):
    """依電腦記憶體給降級建議（推估，8K ctx）。"""
    try:
        gb = float(memory_gb)
    except (TypeError, ValueError):
        return LOCAL_TRANSLATE_CATALOG_HINT
    if gb >= 32:
        return f"記憶體約 {int(gb)}GB：品質級順跑，旗艦級進階可選。"
    if gb >= 16:
        return f"記憶體約 {int(gb)}GB：推薦品質級（8B/7B）。"
    if gb >= 8:
        return f"記憶體約 {int(gb)}GB：品質級吃緊，建議降平衡級 2B。"
    return f"記憶體約 {int(gb)}GB：建議快速級（0.8B 低階備選/1.8B）。"

PROVIDER_TEMPLATES = {
    "ollama": {"label": "Ollama（本地，推薦先試）", "endpoint": "http://127.0.0.1:11434/v1",
               "key_required": False, "local": True,
               "suggest": {"cloud_translate_model": "qwen2.5:7b", "cloud_vision_model": "",
                           "cloud_stt_model": ""},
               "note": "本地免費、離線、資料不離開電腦。先安裝 Ollama 並執行 ollama pull qwen2.5:7b，"
                       "再按「取得模型清單」或手填模型。Ollama 沒有語音辨識，STT 請用下方本地引擎。"},
    "lmstudio": {"label": "LM Studio（本地）", "endpoint": "http://127.0.0.1:1234/v1",
                 "key_required": False, "local": True,
                 "suggest": {"cloud_translate_model": "", "cloud_vision_model": "",
                             "cloud_stt_model": ""},
                 "note": "本地免費、離線。在 LM Studio 載入模型並開啟本機伺服器（Local Server）後，"
                         "按「取得模型清單」選已載入的模型，或手填。沒有語音辨識，STT 請用下方本地引擎。"},
    "openai": {"label": "OpenAI 相容（雲端）", "endpoint": "https://api.openai.com/v1",
               "key_required": True, "local": False,
               "suggest": {"cloud_translate_model": "", "cloud_vision_model": "",
                           "cloud_stt_model": "whisper-1"},
               "note": "雲端服務：文字/圖片/音訊會送到該服務，可能依用量收費。翻譯與視覺模型請填你帳號"
                       "可用的模型（可按「取得模型清單」），辨識模型建議 whisper-1。金鑰只存本機。"},
    "openrouter": {"label": "OpenRouter（雲端）", "endpoint": "https://openrouter.ai/api/v1",
                   "key_required": True, "local": False,
                   "suggest": {"cloud_translate_model": "", "cloud_vision_model": "",
                               "cloud_stt_model": ""},
                   "note": "雲端服務：文字/圖片會送到 OpenRouter 與其後端供應商，可能依用量收費。"
                           "模型名稱格式通常是「供應商/模型」，可按「取得模型清單」挑選或手填；"
                           "視覺 OCR 要選支援圖片輸入的模型。語音辨識不保證支援，STT 建議用本地引擎。"},
    "bilibili-index": {"label": "B站 AI 翻譯（Index-Translate，免費免金鑰）",
               "endpoint": "https://index-translate.bilibili.com/v1",
               "key_required": False, "local": False,
               "suggest": {"cloud_translate_model": "Index-Translate-35B-A3B",
                           "cloud_vision_model": "Index-Translate-35B-A3B",
                           "cloud_stt_model": ""},
               "note": "一鍵套用只設定翻譯端點 https://index-translate.bilibili.com/v1"
                       "與模型 Index-Translate-35B-A3B，OCR/圖文視覺同步套用同一模型"
                       "（用途：截圖圖文辨識/翻譯），不改 STT。免申請、免金鑰、"
                       "不要求假金鑰。文字/圖片會送到 Bilibili；額度/限流/可用性"
                       "無保證（官方無限流/條款/SLA 明示，可能限流/變更/停用），"
                       "實測單句 1.3–2.2 秒、批次 15 句約 6.5 秒。失敗依備援順序"
                       "退回既有引擎。不自動預設；它不能取得站內 AI 字幕或影片音訊。"},
    "plamo-cloud": {"label": "PLaMo 3 Translate（Preferred Networks，品質級）",
               "endpoint": PLAMO_ENDPOINT,
               "key_required": True, "local": False, "text_only": True,
               "kind": "plamo-cloud",
               "models": [PLAMO_MODEL, PLAMO_TRIAL_MODEL],
               "suggest": {"cloud_translate_model": PLAMO_MODEL,
                           "cloud_vision_model": "", "cloud_stt_model": ""},
               "note": PLAMO_PRICE_NOTE + PLAMO_LICENSE_NOTE + PLAMO_DATA_NOTE
                       + TEXT_ONLY_NOTE + "自填金鑰（遮罩保存、不匯出），非預設、不改①辨識。"},
    "hymt-cloud": {"label": "Hy-MT3（騰訊混元，品質級）",
               "endpoint": HYMT_ENDPOINT_SG,
               "endpoints": [HYMT_ENDPOINT_SG, HYMT_ENDPOINT_GZ],
               "key_required": True, "local": False, "text_only": True,
               "kind": "hymt-cloud",
               "models": [HYMT_MODEL, "hy-mt3-plus", "hy-mt3-lite"],
               "suggest": {"cloud_translate_model": HYMT_MODEL,
                           "cloud_vision_model": "", "cloud_stt_model": ""},
               "note": HYMT_PRICE_NOTE + HYMT_LICENSE_NOTE + HYMT_DATA_NOTE
                       + "新加坡節點優先，兩站金鑰不互通、以控制台顯示為準，未開通回 402。"
                       + TEXT_ONLY_NOTE + "自填金鑰（遮罩保存、不匯出），非預設、不改①辨識。"},
    "plamo-local": {"label": "本地 PLaMo 8B（llama.cpp，品質級推薦）",
               "endpoint": "http://127.0.0.1:8080/v1",
               "key_required": False, "local": True, "text_only": True,
               "kind": "plamo-local",
               "models": ["plamo-3-translate-8b"],
               "suggest": {"cloud_translate_model": "plamo-3-translate-8b",
                           "cloud_vision_model": "", "cloud_stt_model": ""},
               "note": "本地免費、離線、資料不離開電腦；先用 llama-server 載入官方 GGUF"
                       "（--jinja --alias plamo-3-translate-8b）。" + TEXT_ONLY_NOTE},
    "plamo-local-ollama": {"label": "本地 PLaMo 8B（Ollama，品質級推薦）",
               "endpoint": "http://127.0.0.1:11434/v1",
               "key_required": False, "local": True, "text_only": True,
               "kind": "plamo-local",
               "models": ["hf.co/pfnet/plamo-3-translate-8b-GGUF:Q4_K_M"],
               "suggest": {"cloud_translate_model": "hf.co/pfnet/plamo-3-translate-8b-GGUF:Q4_K_M",
                           "cloud_vision_model": "", "cloud_stt_model": ""},
               "note": "本地免費、離線；先執行 ollama pull "
                       "hf.co/pfnet/plamo-3-translate-8b-GGUF:Q4_K_M。" + TEXT_ONLY_NOTE},
    "hymt-local": {"label": "本地 Hy-MT3 7B（llama.cpp，品質級推薦）",
               "endpoint": "http://127.0.0.1:8080/v1",
               "key_required": False, "local": True, "text_only": True,
               "kind": "hymt-local",
               "models": ["hy-mt3-7b"],
               "suggest": {"cloud_translate_model": "hy-mt3-7b",
                           "cloud_vision_model": "", "cloud_stt_model": ""},
               "note": "本地免費、離線、資料不離開電腦；先用 llama-server 載入官方 GGUF"
                       "（--jinja --alias hy-mt3-7b）。" + TEXT_ONLY_NOTE},
    "hymt-local-ollama": {"label": "本地 Hy-MT3 7B（Ollama，未實機驗證）",
               "endpoint": "http://127.0.0.1:11434/v1",
               "key_required": False, "local": True, "text_only": True,
               "kind": "hymt-local",
               "models": ["hf.co/tencent/Hy-MT3-7B-GGUF:Q4_K_M"],
               "suggest": {"cloud_translate_model": "hf.co/tencent/Hy-MT3-7B-GGUF:Q4_K_M",
                           "cloud_vision_model": "", "cloud_stt_model": ""},
               "note": "本地免費、離線；" + HYMT_OLLAMA_NOTE + TEXT_ONLY_NOTE},
    "custom": {"label": "自訂 OpenAI 相容端點", "endpoint": "",
               "key_required": False, "local": False,
               "suggest": {"cloud_translate_model": "", "cloud_vision_model": "",
                           "cloud_stt_model": ""},
               "note": "自己填端點（需支援 /models 與 /chat/completions）。若是雲端服務，"
                       "文字/圖片/音訊會送出、可能收費；本地服務（如 127.0.0.1）則不離開電腦。"},
}
# v1.4.1 本地 STT 引擎推薦理由（設定頁就地說明，不用猜）
STT_ENGINES = [
    {"id": "faster-whisper", "label": "faster-whisper（多語通用，預設推薦）",
     "why": "日文/英文/多語都可，CPU int8 在一般電腦可跑，模型首次使用自動下載（small 約 500MB）。"
            "需先 pip install faster-whisper。"},
    {"id": "breeze-asr", "label": "Breeze-ASR-25（台灣華語最佳）",
     "why": "聯發科台灣華語模型、直接輸出繁體、中英混雜佳；但模型約 1.5GB、large 架構 CPU 可能跟不上直播，"
            "有 NVIDIA 獨顯較順。日文等其他語言不適用。"},
    {"id": "whisper-cpp", "label": "whisper.cpp（免 Python 套件）",
     "why": "自己下載執行檔與 ggml 模型即可，不依賴 pip；執行緒數可調。安裝步驟較多，"
            "適合不想裝 Python 套件、或想精細控制 CPU 執行緒的人。"},
    {"id": "sherpa-onnx", "label": "sherpa-onnx（原生 CPU ONNX，SenseVoice 等）",
     "why": "CPU int8 主線、不依賴 GPU；SenseVoice 中/英/日/韓/粵可一鍵下載，"
            "Moonshine Base JA 與 Zipformer 八語可辨識已放入的模型（一鍵下載來源尚未內建，明示缺口）。"
            "需先 pip install sherpa-onnx。"},
    {"id": "openai", "label": "OpenAI 相容音訊端點（雲端/本地服務）",
     "why": "免本地運算、免下載模型；但音訊會送到該服務（雲端可能收費、需網路）。"
            "本地服務位址（如自架 Whisper 服務）則不離開區網。"},
]
LANGS = {"zh-TW": "繁體中文", "zh-CN": "簡體中文", "en": "英文", "ja": "日文",
         "ko": "韓文", "yue": "粵語", "es": "西班牙文", "fr": "法文", "de": "德文",
         "vi": "越南文", "th": "泰文", "id": "印尼文"}
def target_lang_rule(target_lang):
    """所有翻譯路徑共用：zh-TW 明示繁體中文（台灣）禁止簡體。"""
    if target_lang == "zh-TW":
        return ("繁體中文（台灣）——使用台灣慣用詞彙與標點，"
                "不要使用簡體字、中國大陸用語或粵語書面語")
    if target_lang == "zh-CN":
        return "简体中文"
    return LANGS.get(target_lang, target_lang or "繁體中文（台灣）")
SUBTITLE_PUNCT_RULE = ("字幕句尾不要加句號「。」或「.」；問號、驚嘆號、省略號可保留；"
                       "原文未完句不要補成完整句、不要自行補句尾句點；"
                       "小數點與縮寫照原文保留。")
CONTEXT_RULE = "附上的前文只供理解代名詞與語氣，只翻譯最後一句，不要輸出前文譯文。"

# ---------- v1.5.0 架構：模型目錄 / 狀態機 / 運算配置 / 字幕管線 ----------
# 原則：來源 adapter 只產生字幕事件；翻譯層只處理文字；顯示層只消費事件。
# 新增模型只改 MODEL_CATALOG，新增來源只加 adapter，不改顯示邏輯。
MODEL_CATALOG = [
    {"id": "breeze-asr-25", "label": "Breeze-ASR-25（台灣華語）",
     "provider": "breeze-asr", "model": "Breeze-ASR-25 CT2 int8_float16",
     "languages": ["zh-TW", "zh-CN", "en"], "size_label": "約 1.5 GB",
     "approx_bytes": 1_560_000_000, "license": "Apache-2.0",
     "backend": "faster-whisper/CTranslate2 CPU 或 CUDA",
     "download": "元件頁一鍵下載（按了才下載）", "functions": ["video", "dialog", "voice"]},
    {"id": "faster-whisper-small", "label": "faster-whisper small（多語）",
     "provider": "faster-whisper", "model": "small",
     "languages": ["auto", "ja", "ko", "es", "fr", "de", "vi", "th", "id", "en", "zh-TW"],
     "size_label": "約 500 MB", "approx_bytes": 500_000_000,
     "license": "MIT（模型權重依 OpenAI Whisper）", "backend": "CPU int8（預設）/ CUDA",
     "download": "首次辨識由 faster-whisper 下載；需先 pip install faster-whisper",
     "functions": ["video", "dialog", "voice"]},
    {"id": "faster-whisper-base", "label": "faster-whisper base（英文）",
     "provider": "faster-whisper", "model": "base", "languages": ["en"],
     "size_label": "約 150 MB", "approx_bytes": 150_000_000,
     "license": "MIT（模型權重依 OpenAI Whisper）", "backend": "CPU int8（預設）/ CUDA",
     "download": "首次辨識由 faster-whisper 下載；需先 pip install faster-whisper",
     "functions": ["video", "dialog", "voice"]},
    {"id": "sensevoice-int8", "label": "SenseVoice int8（中/英/日/韓/粵）",
     "provider": "sherpa-onnx", "model": "sensevoice-int8",
     "languages": ["auto", "zh-TW", "zh-CN", "zh", "en", "ja", "ko", "yue"],
     "size_label": "約 239 MB（解壓後模型檔）", "approx_bytes": 239_233_841,
     "license": "模型依 FunAudioLLM/SenseVoice 授權；sherpa-onnx Apache-2.0",
     "backend": "原生 sherpa-onnx CPU ONNX int8",
     "download": "模型目錄一鍵下載官方 sherpa-onnx asr-models 壓縮檔（按了才下載）",
     "functions": ["video", "dialog", "voice"],
     "archive_url": "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
                    "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17.tar.bz2",
     "archive_dir": "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17",
     "files": ["model.int8.onnx", "tokens.txt"]},
    {"id": "moonshine-base-ja", "label": "Moonshine Base JA（僅日文）",
     "provider": "sherpa-onnx", "model": "moonshine-base-ja", "languages": ["ja"],
     "size_label": "約 135 MiB", "approx_bytes": 141_313_934,
     "license": "Moonshine Community License（非 MIT，請保留模型 LICENSE）",
     "backend": "原生 sherpa-onnx CPU ONNX",
     "download": "缺口明示：本地版可辨識已放入 models/sherpa/moonshine-base-ja/ 的模型，"
                 "但尚未內建一鍵下載來源；日文目前只推薦 faster-whisper small，避免假下載。",
     "functions": ["video", "dialog", "voice"],
     "files": ["encoder_model.onnx", "decoder_model_merged.onnx", "tokens.txt"]},
    {"id": "zipformer-8lang", "label": "Streaming Zipformer 八語",
     "provider": "sherpa-onnx", "model": "zipformer-8lang",
     "languages": ["ar", "en", "id", "ja", "ru", "th", "vi", "zh-TW", "zh-CN"],
     "size_label": "約 323 MiB", "approx_bytes": 338_873_347,
     "license": "依模型包授權；sherpa-onnx Apache-2.0",
     "backend": "原生 sherpa-onnx CPU ONNX（串流 transducer）",
     "download": "缺口明示：本地版可辨識已放入 models/sherpa/zipformer-8lang/ 的模型，"
                 "但尚未內建一鍵下載來源與語言 token 注入；不支援自動語系切換。",
     "functions": ["video", "dialog", "voice"],
     "files": ["encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt"]},
    {"id": "cloud-stt", "label": "OpenAI 相容音訊端點（本地服務/雲端）",
     "provider": "openai", "model": "whisper-1", "languages": ["auto"],
     "size_label": "免下載", "approx_bytes": 0, "license": "依服務商條款",
     "backend": "使用者指定的本地服務或雲端", "download": "不下載模型；音訊會送到該服務",
     "functions": ["video", "dialog", "voice"]},
]

def catalog_entry(model_id):
    return next((dict(m) for m in MODEL_CATALOG if m["id"] == model_id), None)

def sherpa_model_dir(model_id):
    return MODELS / "sherpa" / model_id

def sherpa_model_status(model_id):
    entry = catalog_entry(model_id) or {}
    d = sherpa_model_dir(model_id)
    files = {f: ((d / f).stat().st_size if (d / f).exists() else 0)
             for f in entry.get("files", [])}
    try:
        import sherpa_onnx  # noqa
        runtime = True
    except Exception:
        runtime = False
    return {"id": model_id, "path": str(d), "files": files,
            "downloaded": bool(files) and all(v > 0 for v in files.values()),
            "runtime_installed": runtime,
            "next_step": "" if runtime else "先執行 pip install sherpa-onnx（CPU 版），再下載或放入模型。"}

def model_catalog_status(cfg=None):
    cfg = cfg or load_config()
    out = []
    for m in MODEL_CATALOG:
        item = dict(m)
        if m["id"] == "breeze-asr-25":
            item["downloaded"] = breeze_status()["downloaded"]
        elif m["provider"] == "sherpa-onnx":
            st = sherpa_model_status(m["id"])
            item.update(downloaded=st["downloaded"], runtime_installed=st["runtime_installed"],
                        path=st["path"], next_step=st["next_step"])
        elif m["provider"] == "faster-whisper":
            item["downloaded"] = any(
                i.get("kind") == "faster-whisper" and i.get("label", "").endswith(m["model"])
                for i in models_inventory(cfg)["items"])
        else:
            item["downloaded"] = None
        item["in_use"] = (cfg.get("stt_provider") == m["provider"]
                          and (cfg.get("stt_model") or "") == m["model"])
        out.append(item)
    return out

PIPELINE_STATES = ("unconfigured", "downloading", "ready", "running",
                   "degraded", "failed", "stopped")
STATE_LABELS = {"unconfigured": "尚未設定", "downloading": "下載中", "ready": "就緒",
                "running": "運行中", "degraded": "降載運行", "failed": "失敗",
                "stopped": "已停止"}
class PipelineStateMachine:
    """單一狀態來源：狀態列、按鈕、診斷都讀這裡，避免多處狀態不一致。"""
    def __init__(self):
        self.state = "stopped"; self.source = ""; self.error = ""
        self.next_step = "貼上連結或搜尋直播，按「開始翻譯」。"
        self.lock = threading.Lock()
    def transition(self, state, source=None, error="", next_step=None):
        if state not in PIPELINE_STATES:
            raise ValueError(f"未知管線狀態：{state}")
        with self.lock:
            self.state = state
            if source is not None: self.source = source
            self.error = error or ""
            if next_step is not None: self.next_step = next_step
            return self.snapshot_locked()
    def snapshot_locked(self):
        return {"state": self.state, "state_label": STATE_LABELS[self.state],
                "source": self.source, "error": self.error,
                "next_step": self.next_step,
                "plain_status": (f"{STATE_LABELS[self.state]}：{self.error}。下一步：{self.next_step}"
                                 if self.state == "failed" and self.error
                                 else f"{STATE_LABELS[self.state]}。{self.next_step}")}
    def snapshot(self):
        with self.lock:
            return self.snapshot_locked()

def classify_error(message):
    """錯誤分類：白話原因＋下一步。回傳 {kind,label,next_step}。"""
    m = str(message or "")
    low = m.lower()
    rules = [
        ("permission", ("權限", "permission", "401", "403", "token"),
         "權限或 token 問題", "檢查區網 token／金鑰是否正確，必要時重新啟動取得新 token。"),
        ("network", ("連不上", "connection", "timed out", "逾時", "network", "urlopen"),
         "網路或服務連線問題", "確認服務已啟動、位址正確、同一 Wi-Fi，防火牆允許 Python 私人網路。"),
        ("download", ("下載", "download", "模型尚未", "找不到模型", "不存在"),
         "模型或元件未就緒", "到元件／模型目錄按下載（只下載推薦的一個），完成後再開始。"),
        ("slow", ("跟不上", "丟舊", "降載", "too slow"),
         "運算速度跟不上", "改快速模式、較小模型或官方字幕；入門裝置會自動降載保延遲。"),
        ("language", ("不適用", "不支援", "語言"),
         "來源語言不支援", "改選支援的來源語言，或切換到推薦模型／本地後端。"),
        ("unconfigured", ("尚未設定", "還缺", "未設定"),
         "尚未設定", "照畫面下一步補齊供應商或元件，不會產生假字幕。"),
    ]
    for kind, needles, label, nxt in rules:
        if any(n in low or n in m for n in needles):
            return {"kind": kind, "label": label, "next_step": nxt}
    return {"kind": "unknown", "label": "發生錯誤",
            "next_step": "看診斷的最近錯誤；可停止後重新開始，或換一個來源。"}

def hardware_profile(cfg=None):
    """保守硬體分級：只用 CPU 核心與記憶體，不假設 GPU。"""
    cores = os.cpu_count() or 2
    ram_gb = None
    try:
        ram_gb = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 1e9
    except Exception:
        pass
    if ram_gb is None and os.name == "nt":
        try:
            import ctypes
            class _MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong),
                            ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong),
                            ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            ms = _MS(); ms.dwLength = ctypes.sizeof(_MS)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):
                ram_gb = ms.ullTotalPhys / 1e9
        except Exception:
            pass
    forced = (cfg or {}).get("hardware_tier") or "auto"
    if forced in ("entry", "mainstream", "flagship"):
        tier = forced
    elif cores <= 4 or (ram_gb is not None and ram_gb < 8):
        tier = "entry"
    elif cores >= 12 and (ram_gb is None or ram_gb >= 16):
        tier = "flagship"
    else:
        tier = "mainstream"
    plan = {"entry": {"chunk_seconds": 5, "queue_size": 1, "threads": max(1, cores // 2),
                      "label": "入門", "advice": "優先官方字幕或小模型；管線佇列縮小保延遲。"},
            "mainstream": {"chunk_seconds": 4, "queue_size": 2, "threads": max(2, cores // 2),
                           "label": "主流", "advice": "CPU int8 主線；可試較大模型。"},
            "flagship": {"chunk_seconds": 4, "queue_size": 3, "threads": max(4, cores * 2 // 3),
                         "label": "旗艦", "advice": "可試 Breeze／較大模型；GPU 仍為可選加速。"}}[tier]
    return {"tier": tier, "cpu_cores": cores,
            "ram_gb": round(ram_gb, 1) if ram_gb else None, **plan}

def vulkan_probe(cfg=None):
    """Vulkan 評估結論的實作邊界：官方 whisper.cpp Windows release 未提供 Vulkan
    建置（需自編 -DGGML_VULKAN=ON 或第三方建置），因此不自動下載不明建置、
    不做假加速。只有使用者自備 whisper.cpp 且同目錄有 ggml-vulkan.dll 時，
    才允許選 vulkan；探測不到就明示退回 CPU。"""
    cfg = cfg or {}
    exe = (cfg.get("whisper_cpp_path") or "").strip()
    dll = Path(exe).parent / "ggml-vulkan.dll" if exe else None
    available = bool(exe and Path(exe).exists() and dll and dll.exists())
    selected = cfg.get("gpu_backend") or "cpu"
    actual = "Vulkan（使用者自備 whisper.cpp）" if selected == "vulkan" and available else "CPU"
    return {"selected": selected, "available": available, "actual_backend": actual,
            "dll": str(dll) if dll else "",
            "note": ("偵測到 ggml-vulkan.dll，可選 Vulkan；實際是否用 GPU 以 whisper.cpp "
                     "stderr 與延遲為準，失敗退回 CPU。" if available else
                     "未偵測到使用者自備的 whisper.cpp Vulkan 建置（ggml-vulkan.dll），"
                     "實際後端為 CPU。官方 Windows release 未含 Vulkan 建置，"
                     "本程式不自動下載第三方建置、不假裝加速。")}

def parse_glossary(text):
    out = {}
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        for sep in ("=", "：", ":", "\t"):
            if sep in line:
                a, b = line.split(sep, 1)
                if a.strip() and b.strip():
                    out[a.strip()] = b.strip()
                break
    return out

def normalize_asr_text(text):
    """ASR 原文輕修正：空白、標點間距、連續重複詞/句去重；不改語意。"""
    t = re.sub(r"\s+", " ", (text or "")).strip()
    t = re.sub(r"\s+([，。！？、；：,.!?;:])", r"\1", t)
    t = re.sub(r"([，。！？、；：])\1+", r"\1", t)
    # 連續重複短語（幻覺迴圈）只留一次：例如「謝謝 謝謝 謝謝」
    t = re.sub(r"(\S{2,12})(?:\s+\1){2,}", r"\1", t)
    t = re.sub(r"(.{4,30}?)(?:\1){2,}", r"\1", t)
    return t.strip()

class TranslationEngine:
    """翻譯層：上下文、術語表、重複句快取、小塊合併批次、去重。
    顯示層不碰這些；來源 adapter 只給原文。"""
    def __init__(self):
        self.cache = {}; self.cache_order = []; self.context = []
        self.lock = threading.Lock()
    def reset_context(self):
        with self.lock:
            self.context = []
    def clear(self):
        with self.lock:
            self.cache = {}; self.cache_order = []; self.context = []
    def _cache_get(self, key):
        with self.lock:
            return self.cache.get(key)
    def _cache_put(self, key, value):
        with self.lock:
            if key not in self.cache:
                self.cache_order.append(key)
            self.cache[key] = value
            while len(self.cache_order) > 300:
                self.cache.pop(self.cache_order.pop(0), None)
    def translate(self, text, cfg, diag=None):
        text = normalize_asr_text(text)
        if not text:
            return ""
        glossary = parse_glossary(cfg.get("glossary_text"))
        with self.lock:
            context = list(self.context[-min(2, int(cfg.get("context_lines") or 2)):]) \
                if cfg.get("context_enabled", True) else []
        key = (text, cfg.get("source_lang"), cfg.get("target_lang"),
               cfg.get("translate_provider"), cfg.get("translate_endpoint"),
               cfg.get("translate_model"), cfg.get("cloud_endpoint"),
               cfg.get("cloud_translate_model"), cfg.get("fallback_order"),
               tuple(sorted(glossary.items())))
        hit = self._cache_get(key)
        if hit is not None:
            if diag: diag.add(cache_hits=1)
            return hit
        out, _via, _warn = translate_with_fallback(
            text, cfg.get("source_lang"), cfg.get("target_lang") or "zh-TW", cfg,
            context=context, glossary=glossary)
        for src_term, dst_term in glossary.items():
            if src_term in text and dst_term not in out:
                out = out.replace(src_term, dst_term)
        self._cache_put(key, out)
        with self.lock:
            self.context.append((text, out))
            self.context = self.context[-10:]
        return out
    def translate_batch(self, texts, cfg, diag=None):
        """小塊合併：一次送多行編號翻譯；格式不符時逐句退回，不假裝批次成功。"""
        cleaned = [normalize_asr_text(t) for t in texts]
        if not cfg.get("batch_enabled", True) or len(cleaned) < 2:
            return [self.translate(t, cfg, diag=diag) if t else "" for t in cleaned]
        numbered = "\n".join(f"{i+1}. {t}" for i, t in enumerate(cleaned) if t)
        try:
            joined = self.translate(numbered, cfg, diag=diag)
            parts = {}
            for line in joined.splitlines():
                m = re.match(r"\s*(\d+)[.、)]\s*(.*)", line)
                if m:
                    parts[int(m.group(1))] = m.group(2).strip()
            if len(parts) == len([t for t in cleaned if t]):
                if diag: diag.add(batch_count=1)
                return [parts.get(i + 1, "") if t else "" for i, t in enumerate(cleaned)]
        except Exception:
            pass
        return [self.translate(t, cfg, diag=diag) if t else "" for t in cleaned]

TRANSLATOR = TranslationEngine()

def subtitle_event(index, start, end, source, translated, source_kind,
                   lang="", latency_ms=0):
    # v1.6.7 雙軌：translated 顯示用（精修後替換），fast_translated 保留
    # 快速譯文可查，refine_status: fast/pending/refined/kept_fast/off
    # v1.6.8：顯示去強制句尾句點（translated/source_display）；
    # translated_full/source 保留完整標點供逐字稿/匯出。
    return {"index": index, "start": round(float(start), 2),
            "end": round(float(end), 2), "source": source,
            "source_display": strip_terminal_period(source or ""),
            "translated": strip_terminal_period(translated or ""),
            "translated_full": translated,
            "fast_translated": strip_terminal_period(translated or ""),
            "fast_translated_full": translated,
            "refine_status": "fast", "refine_engine": "",
            "source_kind": source_kind,
            "lang": lang, "latency": round(latency_ms / 1000, 1),
            "latency_ms": int(latency_ms)}

class OfficialCaptionAdapter:
    kind = "official"; label = "官方字幕"
    def probe(self, url):
        yt = find_tool("yt-dlp")
        if not yt:
            return {"available": False, "tracks": [],
                    "reason": "yt-dlp 未安裝，無法預取檢查官方字幕軌。"}
        try:
            r = subprocess.run([yt, "--dump-json", "--no-warnings", "--skip-download", url],
                               capture_output=True, text=True, timeout=60)
            d = json.loads((r.stdout or "").strip().splitlines()[0])
            tracks = sorted(set(list((d.get("subtitles") or {}).keys())
                                + list((d.get("automatic_captions") or {}).keys())))
            return {"available": bool(tracks), "tracks": tracks,
                    "reason": ("此影片有官方字幕軌，優先用官方字幕，不必跑辨識。"
                               if tracks else "此影片沒有查到官方字幕軌。")}
        except Exception as e:
            return {"available": False, "tracks": [],
                    "reason": f"官方字幕軌檢查失敗：{e}。改用本地辨識或貼字幕檔。"}

class LocalRecognitionAdapter:
    kind = "local"; label = "本地辨識"
class CloudRecognitionAdapter:
    kind = "cloud"; label = "雲端辨識"
class UploadedSubtitleAdapter:
    kind = "upload"; label = "上傳字幕檔"
    def parse(self, text):
        return parse_srt(text)

def recommend_subtitle_source(url, cfg, official_probe=None):
    """只推薦一個來源：有官方字幕走官方；否則本地辨識（已設定）；
    本地未設定但雲端辨識已設定走雲端；都沒有就明示先設定或上傳字幕檔。"""
    cfg = effective_stt_cfg(cfg)
    if official_probe is None and extract_bilibili_input(url or ""):
        return bilibili_plan(url, cfg)
    probe = official_probe if official_probe is not None else \
        (OfficialCaptionAdapter().probe(url) if valid_url(url or "") else
         {"available": False, "tracks": [], "reason": "尚未貼連結。"})
    if probe.get("available"):
        rec = {"kind": "official", "label": "官方字幕",
               "why": probe["reason"] + " 在播放器開 CC 選目標語言即可。",
               "next_step": "按「開始翻譯」或直接播放並開啟 CC。"}
    elif cfg.get("stt_provider") not in (None, "none", ""):
        cloud = cfg.get("stt_provider") == "openai"
        rec = {"kind": "cloud" if cloud else "local",
               "label": "雲端辨識" if cloud else "本地辨識",
               "why": probe.get("reason", "") + " 已設定辨識供應商，電腦抓公開音訊辨識＋翻譯。",
               "next_step": "按「開始翻譯」。"}
    elif cloud_configured(cfg, "stt"):
        rec = {"kind": "cloud", "label": "雲端辨識",
               "why": "本地辨識未設定，但雲端辨識模型已填；音訊會送到你設定的服務。",
               "next_step": "按「開始翻譯」，或到設定改本地辨識。"}
    else:
        rec = {"kind": "choose", "label": "無官方字幕：三選一",
               "why": probe.get("reason", "") + " 目前沒有可用的辨識供應商；"
                      "雲端翻譯不需下載模型，要下載的是本地語音辨識模型。",
               "next_step": "下載本地辨識模型／設定雲端辨識／只看官方字幕與聊天，"
                            "或用播放器下方「AI 語音翻譯（同頁麥克風字幕）"
                            "（需先設定①辨識②翻譯），"
                            "或在「其他方式」上傳 SRT/VTT 翻譯。"}
    overview = engine_overview(cfg)
    return {"recommended": rec, "official": probe, "engines": overview,
            "options": overview["no_official_options"]
                       if rec["kind"] == "choose" else [],
            "alternatives": [
                {"kind": "official", "label": "官方字幕"},
                {"kind": "local", "label": "本地辨識"},
                {"kind": "cloud", "label": "雲端辨識"},
                {"kind": "upload", "label": "上傳字幕檔"}],
            "steps": ["貼連結或搜尋", "自動檢查並只推薦一個來源", "按開始翻譯"]}


# ---------- 簡→繁（與 App 共用規格：目標繁體時轉換，台灣用語優先） ----------
# 對照表與 Android 版 TraditionalChinese.java 同源（常用詞彙＋逐字備援），零付費依賴。
_S2T_PHRASES = [('软件', '軟體'), ('硬件', '硬體'), ('网络', '網路'), ('互联网', '網際網路'), ('视频', '影片'), ('信息', '資訊'), ('数据', '資料'), ('数据库', '資料庫'), ('质量', '品質'), ('项目', '專案'), ('程序', '程式'), ('默认', '預設'), ('设置', '設定'), ('打印', '列印'), ('鼠标', '滑鼠'), ('屏幕', '螢幕'), ('内存', '記憶體'), ('硬盘', '硬碟'), ('服务器', '伺服器'), ('用户', '使用者'), ('登录', '登入'), ('账号', '帳號'), ('密码', '密碼'), ('差异', '差異'), ('认为', '認為'), ('觉得', '覺得'), ('问题', '問題'), ('时间', '時間'), ('现在', '現在'), ('已经', '已經'), ('这个', '這個'), ('什么', '什麼'), ('我们', '我們'), ('他们', '他們'), ('没有', '沒有'), ('应该', '應該'), ('因为', '因為'), ('然后', '然後'), ('还有', '還有'), ('还是', '還是'), ('手机', '手機'), ('电脑', '電腦'), ('电话', '電話'), ('电视', '電視'), ('新闻', '新聞'), ('直播', '直播'), ('会议', '會議'), ('听证', '聽證'), ('总统', '總統'), ('政府', '政府'), ('国家', '國家'), ('经济', '經濟'), ('市场', '市場'), ('公司', '公司'), ('工作', '工作'), ('学习', '學習'), ('学生', '學生'), ('老师', '老師'), ('朋友', '朋友'), ('家庭', '家庭'), ('孩子', '孩子'), ('生活', '生活'), ('发展', '發展'), ('社会', '社會'), ('历史', '歷史'), ('文化', '文化'), ('教育', '教育'), ('健康', '健康'), ('医院', '醫院'), ('医生', '醫生'), ('法律', '法律'), ('政治', '政治'), ('军事', '軍事'), ('战争', '戰爭'), ('和平', '和平'), ('安全', '安全'), ('环境', '環境'), ('技术', '技術'), ('科学', '科學'), ('研究', '研究'), ('报告', '報告'), ('调查', '調查'), ('决定', '決定'), ('选择', '選擇'), ('机会', '機會'), ('开始', '開始'), ('结束', '結束'), ('继续', '繼續'), ('重要', '重要'), ('主要', '主要'), ('特别', '特別'), ('非常', '非常'), ('可能', '可能'), ('需要', '需要'), ('希望', '希望'), ('知道', '知道'), ('了解', '了解'), ('发现', '發現'), ('出现', '出現'), ('发生', '發生'), ('变化', '變化'), ('关系', '關係'), ('影响', '影響'), ('结果', '結果'), ('原因', '原因'), ('情况', '情況'), ('方式', '方式'), ('方法', '方法'), ('方面', '方面'), ('部分', '部分'), ('全部', '全部'), ('所有', '所有'), ('其他', '其他'), ('自己', '自己'), ('大家', '大家'), ('人们', '人們'), ('世界', '世界'), ('中国', '中國'), ('美国', '美國'), ('日本', '日本'), ('台湾', '台灣'), ('香港', '香港'), ('国际', '國際'), ('国内', '國內'), ('国外', '國外'), ('地区', '地區'), ('城市', '城市'), ('农村', '農村'), ('农业', '農業'), ('工业', '工業'), ('商业', '商業'), ('贸易', '貿易'), ('金融', '金融'), ('银行', '銀行'), ('价格', '價格'), ('产品', '產品'), ('生产', '生產'), ('消费', '消費'), ('投资', '投資'), ('增长', '成長'), ('减少', '減少'), ('增加', '增加'), ('提高', '提高'), ('降低', '降低'), ('支持', '支持'), ('反对', '反對'), ('同意', '同意'), ('不同', '不同'), ('相同', '相同'), ('一样', '一樣'), ('一起', '一起'), ('一直', '一直'), ('一定', '一定'), ('一般', '一般'), ('第一', '第一'), ('最后', '最後'), ('最近', '最近'), ('今天', '今天'), ('明天', '明天'), ('昨天', '昨天'), ('今年', '今年'), ('去年', '去年'), ('以后', '以後'), ('以前', '以前'), ('时候', '時候'), ('小时', '小時'), ('分钟', '分鐘'), ('个月', '個月'), ('个', '個'), ('这', '這'), ('为', '為'), ('认', '認')]
_S2T_PAIRS = '爱愛碍礙袄襖坝壩罢罷摆擺败敗颁頒办辦帮幫绑綁宝寶报報贝貝备備辈輩笔筆闭閉边邊变變标標别別宾賓并並补補参參残殘蚕蠶仓倉层層产產长長尝嘗肠腸厂廠畅暢车車彻徹尘塵陈陳衬襯称稱惩懲迟遲齿齒冲衝虫蟲宠寵筹籌丑醜础礎处處触觸传傳创創词詞辞辭聪聰从從达達带帶贷貸单單担擔胆膽当當挡擋党黨导導岛島祷禱灯燈邓鄧敌敵递遞点點电電垫墊调調叠疊订訂东東动動冻凍栋棟斗鬥独獨读讀赌賭断斷锻鍛队隊对對兑兌钝鈍夺奪堕墮恶惡饿餓尔爾发發罚罰阀閥范範饭飯访訪飞飛费費纷紛奋奮粪糞丰豐风風锋鋒冯馮凤鳳肤膚妇婦复復负負赋賦赶趕个個给給根根巩鞏贡貢钩鉤构構购購够夠顾顧刮刮挂掛关關观觀馆館广廣归歸规規龟龜国國过過还還韩韓汉漢号號合合后後壶壺护護华華画畫话話怀懷坏壞欢歡环環缓緩换換黄黃汇匯会會毁毀惠惠昏昏获獲祸禍击擊鸡雞积積极極际際继繼纪紀记記际際价價驾駕坚堅间間艰艱监監拣揀简簡见見建建剑劍荐薦鉴鑑将將浆漿奖獎讲講酱醬骄驕胶膠脚腳搅攪轿轎阶階节節洁潔结結届屆借借紧緊仅僅进進经經惊驚竞競净淨径徑纠糾旧舊举舉据據惧懼剧劇绝絕军軍开開凯凱刊刊壳殼颗顆课課恳懇垦墾坑坑空空夸誇块塊宽寬矿礦亏虧困困扩擴阔闊蜡蠟来來赖賴兰蘭拦攔栏欄烂爛劳勞乐樂类類泪淚离離礼禮历歷厉厲丽麗联聯练練炼煉粮糧两兩辆輛疗療辽遼聊聊猎獵临臨邻鄰灵靈龄齡领領刘劉龙龍楼樓录錄陆陸虑慮绿綠乱亂伦倫轮輪罗羅萝蘿逻邏骆駱码碼骂罵买買卖賣迈邁麦麥满滿么麼没沒门門们們梦夢弥彌谜謎绵綿面面庙廟灭滅鸣鳴铭銘谋謀亩畝纳納难難恼惱脑腦内內拟擬鸟鳥聂聶宁寧钮鈕农農浓濃诺諾欧歐盘盤庞龐抛拋赔賠喷噴贫貧频頻苹蘋凭憑评評泼潑颇頗扑撲铺鋪朴樸齐齊骑騎棋棋气氣弃棄牵牽签簽钱錢潜潛浅淺枪槍强強墙牆抢搶桥橋乔喬窃竊亲親轻輕倾傾庆慶穷窮琼瓊秋秋区區驱驅权權劝勸却卻确確让讓扰擾热熱认認荣榮绒絨软軟锐銳润潤洒灑萨薩赛賽伞傘丧喪扫掃涩澀杀殺纱紗筛篩晒曬伤傷赏賞烧燒绍紹设設摄攝审審肾腎渗滲声聲胜勝圣聖师師诗詩湿濕时時识識实實蚀蝕驶駛势勢视視试試饰飾适適释釋寿壽兽獸书書输輸术術树樹竖豎数數帅帥双雙谁誰顺順说說硕碩丝絲饲飼松鬆讼訟诉訴肃肅虽雖随隨岁歲孙孫损損缩縮锁鎖态態摊攤贪貪谈談叹嘆汤湯唐唐烫燙涛濤讨討腾騰体體条條调調贴貼铁鐵听聽厅廳图圖涂塗团團推推颓頹蜕蛻脱脫驮馱湾灣弯彎万萬网網为為围圍违違伟偉伪偽纬緯卫衛温溫闻聞稳穩问問卧臥乌烏无無吴吳务務误誤雾霧牺犧习習袭襲戏戲细細虾蝦峡峽狭狹吓嚇鲜鮮闲閒贤賢显顯险險现現宪憲献獻乡鄉详詳响響项項萧蕭销銷晓曉协協胁脅写寫谢謝兴興绪緒续續轩軒悬懸选選学學寻尋讯訊压壓亚亞严嚴岩巖盐鹽颜顏厌厭验驗扬揚阳陽养養样樣瑶瑤药藥爷爺业業叶葉页頁医醫仪儀遗遺艺藝忆憶议議异異译譯阴陰银銀隐隱应應营營赢贏影影拥擁优優邮郵犹猶游遊诱誘于於鱼魚渔漁与與语語狱獄预預远遠愿願约約跃躍云雲运運杂雜灾災载載暂暫赞贊脏髒则則择擇泽澤责責贼賊赠贈扎紮闸閘诈詐斋齋债債战戰张張涨漲账賬赵趙这這针針诊診阵陣争爭征徵证證郑鄭织織职職执執直直纸紙质質滞滯钟鐘种種众眾昼晝皱皺猪豬诸諸术術烛燭嘱囑著著注注筑築专專砖磚转轉赚賺桩樁装裝壮壯状狀坠墜准準资資踪蹤总總纵縱组組钻鑽嘴嘴边邊际際应應当當国國时時过過进進远遠运運还還这這么麼为為么麼们們个個来來对對开開关關门門问問间間闻聞阅閱队隊阳陽阴陰阵陣阶階际際陆陸陈陳随隨隐隱难難双雙难難称稱种種积積称稱秘祕称稱称稱称稱称稱称稱称稱称稱称稱称稱称稱称稱称稱称稱称稱称稱'
_S2T_CHAR = {_S2T_PAIRS[i]: _S2T_PAIRS[i+1] for i in range(0, len(_S2T_PAIRS)-1, 2)}
def to_traditional(text):
    if not text: return text
    out = text
    for a, b in sorted(_S2T_PHRASES, key=lambda x: -len(x[0])):
        if a in out: out = out.replace(a, b)
    return "".join(_S2T_CHAR.get(c, c) for c in out)
def maybe_traditional(text, target_lang):
    return to_traditional(text) if target_lang == "zh-TW" else text

# v1.6.8 簡轉繁擴充（自建對照表，非 OpenCC 資料檔；OpenCC 為 Apache-2.0，
# 本版不內嵌其字典以維持零依賴小體積，改擴充既有共用表＋殘留偵測重試）。
_S2T_PHRASES += [('實時', '即時'), ('視頻', '影片'), ('軟件', '軟體'),
    ('網絡', '網路'), ('打印', '列印'), ('鼠標', '滑鼠'), ('屏幕', '螢幕'),
    ('內存', '記憶體'), ('硬盤', '硬碟'), ('服務器', '伺服器'),
    ('默認', '預設'), ('信息', '資訊'), ('头发', '頭髮'), ('复制', '複製'), ('粘贴', '貼上'), ('剪切', '剪下'), ('撤销', '復原'), ('文件夹', '資料夾'), ('浏览器', '瀏覽器'), ('应用程序', '應用程式'), ('操作系统', '作業系統'), ('人工智能', '人工智慧'), ('机器学习', '機器學習'), ('深度学习', '深度學習'), ('云端', '雲端'), ('在线', '線上'), ('离线', '離線'), ('实时', '即時'), ('弹幕', '彈幕'), ('粉丝', '粉絲'), ('点赞', '按讚'), ('转发', '轉發'), ('下载', '下載'), ('上传', '上傳'), ('链接', '連結'), ('网址', '網址'), ('网页', '網頁'), ('网站', '網站'), ('注册', '註冊'), ('验证码', '驗證碼'), ('显卡', '顯示卡'), ('主板', '主機板'), ('固态硬盘', '固態硬碟'), ('移动硬盘', '行動硬碟'), ('摄像头', '攝影機'), ('麦克风', '麥克風'), ('耳机', '耳機'), ('扬声器', '喇叭'), ('打印机', '印表機'), ('复印', '影印'), ('扫描', '掃描'), ('充电宝', '行動電源'), ('充电器', '充電器'), ('数据线', '傳輸線'), ('信号', '訊號'), ('直播间', '直播間'), ('观众', '觀眾'), ('翻译', '翻譯'), ('识别', '辨識'), ('语音', '語音'), ('录音', '錄音'), ('录像', '錄影'), ('截图', '截圖'), ('画质', '畫質'), ('音质', '音質'), ('延迟', '延遲'), ('卡顿', '卡頓'), ('流畅', '流暢'), ('选项', '選項'), ('菜单', '選單'), ('按钮', '按鈕'), ('键盘', '鍵盤'), ('触摸', '觸控'), ('滑动', '滑動'), ('滚动', '捲動'), ('点击', '點擊'), ('双击', '雙擊'), ('长按', '長按'), ('确认', '確認'), ('保存', '儲存'), ('删除', '刪除'), ('添加', '新增'), ('编辑', '編輯'), ('搜索', '搜尋'), ('查找', '尋找'), ('筛选', '篩選'), ('导入', '匯入'), ('导出', '匯出'), ('打开', '開啟'), ('关闭', '關閉'), ('启动', '啟動'), ('暂停', '暫停'), ('失败', '失敗'), ('错误', '錯誤'), ('消息', '訊息'), ('状态', '狀態'), ('进度', '進度'), ('连接', '連線'), ('断开', '中斷'), ('宽带', '寬頻'), ('账单', '帳單'), ('支付', '付款'), ('余额', '餘額'), ('优惠券', '優惠券'), ('积分', '點數'), ('等级', '等級'), ('会员', '會員'), ('权限', '權限'), ('访问', '存取'), ('拒绝', '拒絕'), ('允许', '允許'), ('隐私', '隱私'), ('验证', '驗證'), ('绑定', '綁定'), ('解绑', '解除綁定'), ('身份证', '身分證'), ('护照', '護照'), ('签证', '簽證'), ('机票', '機票'), ('酒店', '飯店'), ('餐厅', '餐廳'), ('外卖', '外送'), ('快递', '快遞'), ('邮编', '郵遞區號'), ('地铁', '捷運'), ('公交', '公車'), ('出租车', '計程車'), ('飞机', '飛機'), ('火车', '火車'), ('高铁', '高鐵'), ('汽车', '汽車'), ('自行车', '腳踏車'), ('摩托车', '機車'), ('电动车', '電動車'), ('充电桩', '充電樁'), ('停车场', '停車場'), ('皇后', '皇后'), ('太后', '太后'), ('以后', '以後')]
_S2T_PAIRS += '维維觉覺汇彙键鍵滚滾删刪辑輯筛篩滤濾启啟暂暫错錯静靜麦麥摄攝缆纜蓝藍连連红紅级級册冊侣侶侨僑俭儉偿償储儲刚剛剂劑勋勳匮匱厕廁厨廚县縣叙敘呕嘔呜嗚咏詠咸鹹哑啞哗嘩唠嘮唤喚啧嘖啰囉啸嘯喽嘍嘘噓园園圆圓场場坛壇坞塢坟墳垄壟堑塹妆妝妈媽娄婁娅婭娇嬌娱娛娴嫻婶嬸孪孿寝寢对對尧堯尴尷尽盡属屬屡屢屿嶼岂豈岗崗岖嶇岚嵐岭嶺峄嶧峡峽峥崢峦巒崭嶄嵘嶸巅巔币幣庄莊庐廬库庫废廢张張弹彈归歸录錄彦彥径徑忏懺忧憂怂慫怃憮怄慪怅悵怆愴怜憐怼懟怿懌恳懇恶惡恸慟恹懨恺愷恻惻恼惱悬懸悭慳悯憫惊驚惧懼惨慘惩懲惫憊惬愜惭慚惮憚惯慣愠慍愦憒愤憤愿願慑懾懑懣懒懶戏戲戗戧战戰览覽讯訊询詢诚誠诞誕诂詁诃訶诅詛诈詐诛誅诞誕诟詬诠詮诡詭诣詣诤諍该該诧詫诨諢诩詡诫誡诬誣诮誚诰誥诲誨诳誆诶誒请請诹諏诼諑诽誹诿諉谀諛谂諗谄諂谅諒谆諄谇誶谊誼谌諶谍諜谎謊谏諫谐諧谑謔谒謁谓謂谔諤谕諭谖諼谗讒谘諮谙諳谚諺谛諦谝諞谞諝谟謨谠讜谡謖谣謠谤謗谥諡谦謙谧謐谨謹谩謾谪謫谫譾谬謬谭譚谮譖谯譙谰讕谱譜谲譎谳讞谴譴谵譫谶讖财財责責贤賢账賬货貨贩販贪貪贫貧贬貶贮貯贯貫贰貳贱賤贲賁贳貰贶貺贸貿贺賀贻貽贽贄贾賈贿賄赀貲赁賃赂賂赃贓赅賅赆贐赇賕赈賑赉賚赊賒赋賦赍齎赎贖赏賞赐賜赑贔赒賙赓賡赔賠赕賧赖賴赗賵赘贅赙賻赛賽赜賾赝贗赞贊赟贇赡贍赣贛贝貝贞貞负負贡貢贫貧货貨贩販贪貪贯貫贱賤贴貼贷貸贸貿费費贺賀贼賊贾賈资資赋賦赌賭赏賞赔賠赖賴赚賺赛賽赞贊赠贈钅釒钆釓钇釔针針钉釘钊釗钋釙钌釕钍釷钎釺钏釧钐釤钒釩钓釣钔鍆钕釹钖鍚钗釵钙鈣钚鈈钛鈦钜鉅钝鈍钞鈔钟鐘钠鈉钡鋇钢鋼钣鈑钤鈐钥鑰钦欽钧鈞钨鎢钩鉤钪鈧钫鈁钬鈥钭鈄钮鈕钯鈀钰鈺钱錢钲鉦钳鉗钴鈷钵缽钶鈳钷鉕钸鈸钹鈹钺鉞钻鑽钼鉬钽鉭钾鉀钿鈿铀鈾铁鐵铂鉑铃鈴铄鑠铅鉛铆鉚铇鉋铈鈰铉鉉铊鉈铋鉍铌鈮铍鈹铎鐸铏鉶铐銬铑銠铒鉺铓鋩铕銪铖鋮铗鋏铘鋣铙鐃铚銍铛鐺铜銅铝鋁铞銱铟銦铠鎧铡鍘铢銖铣銑铤鋌铥銩铦銛铧鏵铨銓铩鎩铪鉿铫銚铬鉻铮錚铯銫铰鉸铱銥铲鏟铳銃铴鐋铵銨银銀铷銣铸鑄铹鐒铺鋪铻鋙铼錸铽鋱链鏈铿鏗销銷锁鎖锂鋰锄鋤锅鍋锆鋯锇鋨锉銼锊鋝锋鋒锌鋅锍鋶锎鐦锏鐧锐銳锑銻锒鋃锔鋦锕錒锖錆锗鍺锘鍩错錯锚錨锜錡锝鍀锞錁锟錕锠錩锡錫锢錮锣鑼锤錘锥錐锦錦锧鑕锨鍁锩錈锪鍃锫錇锬錟锭錠键鍵锯鋸锰錳锱錙锲鍥锳鍈锴鍇锵鏘锶鍶锷鍔锸鍤锹鍬锺鍾锻鍛锼鎪锽鍠锾鍰锿鎄镀鍍镁鎂镂鏤镃鎡镄鐨镆鏌镇鎮镈鎛镉鎘镊鑷镌鐫镍鎳镎鎿镏鎦镐鎬镑鎊镒鎰镓鎵镔鑌镕鎔镖鏢镗鏜镘鏝镙鏍镚鏰镛鏞镜鏡镝鏑镞鏃镟鏇镠鎦镡鐔镢鐝镣鐐镤鏷镥鑥镦鐓镧鑭镨鐠镩鑹镪鏹镫鐙镬鑊镭鐳镮鐶镯鐲镰鐮镱鐿镲鑔镳鏢镴鑞镵鑱镶鑲'
_S2T_CHAR.update({_S2T_PAIRS[i]: _S2T_PAIRS[i+1]
                   for i in range(0, len(_S2T_PAIRS)-1, 2)
                   if _S2T_PAIRS[i] != _S2T_PAIRS[i+1]})
# 簡體專用字偵測集：轉換後仍殘留（對照表未收錄）時計數並重試一次。
_SIMPLIFIED_ONLY = set('维觉汇键滚删辑筛滤启暂错静麦摄缆蓝连红级册侣侨俭偿储刚剂勋匮厕厨县叙呕呜咏咸哑哗唠唤啧啰啸喽嘘园圆场坛坞坟垄堑妆妈娄娅娇娱娴婶孪寝对尧尴尽属屡屿岂岗岖岚岭峄峡峥峦崭嵘巅币庄庐库废张弹归录彦径忏忧怂怃怄怅怆怜怼怿恳恶恸恹恺恻恼悬悭悯惊惧惨惩惫惬惭惮惯愠愦愤愿慑懑懒戏戗战览讯询诚诞诂诃诅诈诛诟诠诡诣诤该诧诨诩诫诬诮诰诲诳诶请诹诼诽诿谀谂谄谅谆谇谊谌谍谎谏谐谑谒谓谔谕谖谗谘谙谚谛谝谞谟谠谡谣谤谥谦谧谨谩谪谫谬谭谮谯谰谱谲谳谴谵谶财责贤账货贩贪贫贬贮贯贰贱贲贳贶贸贺贻贽贾贿赀赁赂赃赅赆赇赈赉赊赋赍赎赏赐赑赒赓赔赕赖赗赘赙赛赜赝赞赟赡赣钅针钉钊钋钌钍钎钏钐钒钓钔钕钗钙钚钛钜钝钞钟钠钡钢钣钤钥钦钧钨钩钪钫钬钭钮钯钰钱钲钳钴钵钶钷钸钹钺钻钼钽钾钿铀铁铂铃铄铅铆铇铈铉铊铋铌铍铎铏铐铑铒铓铕铖铗铘铙铚铛铜铝铞铟铠铡铢铣铤铥铦铧铨铩铪铫铬铮铯铰铱铲铳铴铵银铷铸铹铺铻铼铽链铿销锁锂锄锅锆锇锉锊锋锌锍锎锏锐锑锒锔锕锖锗锘错锚锜锝锞锟锠锡锢锣锤锥锦锧锨锩锪锫锬锭键锯锰锱锲锳锴锵锶锷锸锹锺锻锼锽锾锿镀镁镂镃镄镆镇镈镉镊镋镌镍镎镏镐镑镒镓镔镕镖镗镘镙镚镛镜镝镞镟镠镡镢镣镤镥镦镧镨镩镪镫镬镭镮镯镰镱镲镳镴镵镶爱碍袄坝罢摆败颁办帮绑宝报贝备辈笔闭边变标别宾并补参残蚕仓层产长尝肠厂畅车彻尘陈衬称惩迟齿冲虫宠筹丑础处触传创词辞聪从达带贷单担胆当挡党导岛祷灯邓敌递点电垫调叠订东动冻栋斗独读赌断锻队对兑钝夺堕恶饿尔发罚阀范饭访飞费纷奋粪丰风锋冯凤肤妇复负赋赶个给巩贡钩构购够顾挂关观馆广归规龟国过还韩汉号后壶护华画话怀坏欢环缓换黄汇会毁获祸击鸡积积极际继纪记价驾坚间艰监拣简见剑荐鉴将浆奖讲酱骄胶脚搅轿阶节洁结届紧仅进经惊竞净径纠旧举据惧剧绝军开凯刊壳颗课恳垦块矿亏困扩阔蜡来赖兰拦栏烂劳乐类泪离礼历厉丽联练炼粮两辆疗辽猎临邻灵龄领刘龙楼录陆虑绿乱伦轮罗萝逻骆码骂买买卖迈麦满么没门们梦弥谜绵庙灭鸣铭谋亩纳难恼脑内拟鸟聂宁钮农浓诺欧盘庞赔喷贫频苹凭评泼颇扑铺朴齐骑气弃牵签钱潜浅枪强墙抢桥乔窃亲轻倾庆穷琼区驱权劝却确让扰热认荣绒软锐润洒萨赛伞丧扫涩杀纱筛晒伤赏烧绍设摄审肾渗声胜圣师诗湿时识实蚀驶势视试饰适释寿兽书输术树竖数帅双谁顺说硕丝饲松讼诉肃虽随岁孙损缩锁态摊贪谈叹汤涛讨腾体条贴铁听厅图涂团脱驮湾弯万网为围违伟伪纬卫温闻稳问卧乌无吴务误雾牺习袭戏细虾峡狭吓鲜闲贤显险现宪献乡详响项萧销晓协胁写谢兴绪续轩悬选学寻讯压亚严岩盐颜厌验扬阳养样瑶药爷业叶页医仪遗艺忆议异译阴银隐应营赢影拥优邮犹游诱于鱼渔与语狱预远愿约跃云运杂灾载暂赞脏则择泽责贼赠扎闸诈斋债战张涨账赵这针诊阵争征证郑织职执纸质滞钟种众昼皱猪诸烛嘱专砖转赚桩装壮状坠准资踪总纵组钻边际应当时过进远运还这么为们个来对开关门问间闻阅队阳阴阵阶际陆陈随隐难双称种积称')
_SIMPLIFIED_ONLY -= set("影后斗复松面干里只台借余准范姜板表征制致志周朱注筑著秘朴郁咸淀涂涌游划刮券剩剪副割占卜尸宫岩岳巫差市布平年幸幻庶康庸廉廊弦御德徽")
S2T_DIAG = {"detected": 0, "retries": 0, "residual": 0}
_s2t_diag_lock = threading.Lock()
def simplified_residual(text):
    """回傳文字中殘留的簡體專用字（去重排序）；繁體/原文不誤判由呼叫端限定 zh-TW。"""
    return sorted({c for c in (text or "") if c in _SIMPLIFIED_ONLY})
# 粵語書面語標記（台灣繁體不用）：英文語言名混入 prompt 時模型可能輸出粵語，
# 與簡體殘留同級把關——偵測後重試，仍殘留退回備援引擎，不顯示錯誤語體。
_CANTONESE_MARKERS = ("嘅", "咗", "喺", "唔", "佢哋", "冇", "啲", "咁", "乜嘢",
                      "點解", "邊度", "係咪", "瞓", "攰", "畀")
def cantonese_residual(text):
    return sorted({w for w in _CANTONESE_MARKERS if w in (text or "")})
def traditional_quality_issues(text):
    """zh-TW 譯文品質問題：簡體專用字＋粵語標記（去重）。"""
    return simplified_residual(text) + cantonese_residual(text)
def _s2t_note(kind, n=1):
    with _s2t_diag_lock:
        S2T_DIAG[kind] = S2T_DIAG.get(kind, 0) + n
def finalize_traditional(text, target_lang, retry_fn=None):
    """zh-TW 輸出後處理共用一套：簡→繁＋台灣詞彙；仍殘留簡體專用字時
    診斷計數並以 retry_fn() 重試一次（重試結果較乾淨才採用）。zh-CN/其他不轉。"""
    if target_lang != "zh-TW" or not text:
        return text
    out = to_traditional(text)
    residual = traditional_quality_issues(out)
    if not residual:
        return out
    _s2t_note("detected")
    if retry_fn is not None:
        _s2t_note("retries")
        try:
            again = to_traditional(retry_fn() or "")
        except Exception:
            again = ""
        if again and len(traditional_quality_issues(again)) < len(residual):
            out = again
            residual = traditional_quality_issues(out)
    if residual:
        _s2t_note("residual")
    return out

def strip_terminal_period(text):
    """字幕顯示用：移除強制句尾「。」/「.」；問號/驚嘆/省略號保留；
    小數點（3.5）與縮寫（U.S.）不誤刪。逐字稿/匯出不用此函式。"""
    t = (text or "").rstrip()
    if not t:
        return t
    if t.endswith(("。", "．")):
        return t[:-1].rstrip()
    if t.endswith(".") and not t.endswith("..."):
        if re.search(r"\d\.\d$", t) or re.search(r"(?:^|\s)(?:[A-Za-z]\.){2,}$", t) \
                or re.search(r"\b[A-Za-z]\.$", t):
            return t
        return t[:-1].rstrip()
    return t

# ---------- v1.6.8 斷句（停頓＋句末標點＋最大等待，固定切塊只作上限） ----------
# 參數：停頓門檻約 0.8 秒；最大累積約 7 秒（或 60 字）強制定稿，避免無限等待。
SEG_PAUSE_SECONDS = 0.8
SEG_MAX_SECONDS = 7.0
SEG_MAX_CHARS = 60
SEG_MIN_CHARS = 4        # 短碎片（去標點後 <4 字）先合併，除非問號/驚嘆定稿
_JA_CONTINUATION = ("は", "が", "を", "に", "へ", "と", "で", "も", "や", "、",
                    "て", "し", "けど", "けれど", "から", "ので", "のに",
                    "ながら", "たり", "ば", "たら", "ても", "でも", "たりして")
_JA_FINAL = ("です", "ます", "でした", "ました", "ください", "でしょう",
             "ですね", "ですよ", "ますね", "ますよ", "だよ", "だね", "かな",
             "かも", "じゃない", "ではない", "ありがとう", "すごい", "やばい")
_ZH_CONTINUATION = ("因為", "但是", "所以", "而且", "然後", "如果", "雖然",
                    "不過", "就是", "還是", "或者", "以及", "還有", "接著",
                    "覺得", "認為", "知道", "希望", "想要", "應該", "可以",
                    "會", "要", "想", "是", "有", "在", "把", "被", "和",
                    "與", "的", "地", "得", "了嗎", "嗎", "呢")
# 「嗎/呢」其實是句末語氣詞，下方 complete 判定優先於延續判定。
_EN_CONTINUATION = (" and", " but", " so", " because", " if", " when", " that",
                    " the", " a", " an", " to", " of", " in", " on", " with",
                    " for", " or", " then", " which", " who")
def _seg_core(text):
    return re.sub(r"[。．.!！?？…、,，;；:：\s]+$", "", (text or "").strip())
def ends_continuation(text):
    """結尾是助詞/連接詞/て形等未完句訊號 → 延續合併，不強制斷句。"""
    t = _seg_core(text)
    if not t:
        return False
    if t.endswith(("嗎", "呢", "吧", "啊", "呀", "喔", "哦")):
        return False
    if any(t.endswith(w) for w in _ZH_CONTINUATION if w not in ("嗎", "呢")):
        # 中文單字延續詞需前文夠長，避免「是」單字誤判（短碎片另行合併）
        return True
    if any(t.endswith(w) for w in _JA_CONTINUATION):
        # 日文助詞結尾：需含假名，避免中文「に」等誤判
        if re.search(r"[\u3040-\u30ff]", t):
            return True
    low = " " + t.lower()
    return any(low.endswith(w) for w in _EN_CONTINUATION)
def ends_complete(text):
    t = (text or "").strip()
    if t.endswith(("。", "！", "？", "!", "?", "…", "...")):
        return True
    if t.endswith(".") and strip_terminal_period(t) != t:
        return True
    core = _seg_core(t)
    if core.endswith(("嗎", "呢", "吧", "啊", "呀", "喔", "哦")):
        return True
    if re.search(r"[\u3040-\u30ff]", core) and \
            any(core.endswith(w) for w in _JA_FINAL):
        return True
    return False
def join_fragments(a, b):
    """合併碎片：先去前段假句點；CJK 邊界不加空格，拉丁邊界加空格。"""
    a = strip_terminal_period((a or "").strip())
    b = (b or "").strip()
    if not a:
        return b
    if not b:
        return a
    if re.search(r"[\u3040-\u30ff\u3400-\u9fff]$", a) or \
            re.match(r"^[\u3040-\u30ff\u3400-\u9fff，。！？、；：,.!?;:]", b):
        return a + b
    return a + " " + b
def split_sentence_pieces(text):
    """一塊含多句時依句末標點切開（小數點/縮寫不切），保留標點供逐字稿。"""
    t = (text or "").strip()
    if not t:
        return []
    pieces = re.findall(r"[^。！？!?…]+(?:[。！？!?]|\.\.\.|…)?", t)
    out = []
    for pc in pieces:
        pc = pc.strip()
        if not pc:
            continue
        # 英文句點結尾且非小數/縮寫時再切
        sub = re.split(r"(?<=[a-zA-Z])\.(?=\s+[A-Z])", pc)
        for i, sp in enumerate(sub):
            sp = sp.strip()
            if sp:
                out.append(sp + ("." if i < len(sub) - 1 else ""))
    return out or [t]
class SentenceSegmenter:
    """ASR 碎片→完整句：停頓（>=0.8s）/句末標點定稿，短碎片與未完句合併，
    最大累積 7 秒/60 字強制上限。feed 回傳定稿清單；buffer 為 partial。"""
    def __init__(self, pause_seconds=SEG_PAUSE_SECONDS,
                 max_seconds=SEG_MAX_SECONDS, max_chars=SEG_MAX_CHARS):
        self.pause_seconds = pause_seconds
        self.max_seconds = max_seconds
        self.max_chars = max_chars
        self.buffer = ""
        self.buffer_start = None
        self.buffer_end = None
        self.merged = 0
        self.emitted = 0
        self.last_reason = ""
        self.last_wait = 0.0
    def reset(self):
        self.buffer = ""; self.buffer_start = None; self.buffer_end = None
        self.merged = 0; self.emitted = 0; self.last_reason = ""
        self.last_wait = 0.0
    @property
    def partial(self):
        return strip_terminal_period(self.buffer)
    def _emit(self, reason):
        text = self.buffer.strip()
        start = self.buffer_start if self.buffer_start is not None else 0.0
        end = self.buffer_end if self.buffer_end is not None else start
        self.last_reason = reason
        self.last_wait = round(max(0.0, end - start), 2)
        self.emitted += 1
        self.buffer = ""; self.buffer_start = None; self.buffer_end = None
        return {"text": text, "start": start, "end": end, "reason": reason,
                 "wait_seconds": self.last_wait}
    def _should_emit(self, pause_after, final):
        if not self.buffer:
            return ""
        core = _seg_core(self.buffer)
        duration = 0.0
        if self.buffer_start is not None and self.buffer_end is not None:
            duration = self.buffer_end - self.buffer_start
        if final:
            return "結束定稿"
        complete = ends_complete(self.buffer)
        short = len(core) < SEG_MIN_CHARS and \
            not self.buffer.strip().endswith(("！", "？", "!", "?"))
        if complete and not short and not ends_continuation(self.buffer):
            return "句末標點"
        if duration >= self.max_seconds or len(core) >= self.max_chars:
            return "最大等待上限"
        if pause_after is not None and pause_after >= self.pause_seconds \
                and not short and not ends_continuation(self.buffer):
            return "停頓"
        return ""
    def feed(self, text, start=None, end=None, pause_after=None, final=False):
        out = []
        pieces = split_sentence_pieces(normalize_asr_text(text))
        if not pieces and final and self.buffer:
            out.append(self._emit("結束定稿"))
            return out
        for i, piece in enumerate(pieces):
            if self.buffer:
                self.merged += 1
            self.buffer = join_fragments(self.buffer, piece)
            if self.buffer_start is None:
                self.buffer_start = start
            self.buffer_end = end if end is not None else self.buffer_end
            is_last = i == len(pieces) - 1
            reason = self._should_emit(
                pause_after if is_last else None,
                final and is_last)
            # 塊內多句：非最後一句已是完整句就先定稿
            if not reason and not is_last and ends_complete(piece) \
                    and not ends_continuation(self.buffer):
                reason = "句末標點"
            if reason:
                out.append(self._emit(reason))
        return out
    def note_pause(self, pause_seconds, end=None):
        """靜音塊/停頓訊號：停頓夠久且非未完句/短碎片才定稿。"""
        if end is not None and self.buffer:
            self.buffer_end = end
        reason = self._should_emit(pause_seconds, False)
        return [self._emit(reason)] if reason else []
    def flush(self, reason="結束定稿"):
        return [self._emit(reason)] if self.buffer else []
    def diagnostics(self):
        wait = 0.0
        if self.buffer and self.buffer_start is not None \
                and self.buffer_end is not None:
            wait = round(max(0.0, self.buffer_end - self.buffer_start), 2)
        return {"segment_reason": self.last_reason,
                 "segment_wait_s": wait or self.last_wait,
                 "segment_buffer_chars": len(self.buffer),
                 "segments_merged": self.merged,
                 "segments_emitted": self.emitted,
                 "segment_pause_s": self.pause_seconds,
                 "segment_max_s": self.max_seconds}

# ---------- 共用診斷欄位（與 App/插件同名同文案，不無聲失敗） ----------
DIAG_FIELDS = ("capture_rms","capture_rms_max","captured_seconds","speech_seconds",
    "chunks_sent","chunks_dropped","chunks_skipped_silence","last_chars","total_chars",
    "last_segments","stt_status","translate_status","model_status","last_error",
    "translate_timeouts","stt_timeouts","last_latency_ms","last_latency_s",
    "state","source","actual_backend","capture_latency_ms","stt_latency_ms",
    "translate_latency_ms","display_latency_ms","cache_hits","deduped",
    "batch_count","hardware_tier","segment_reason","segment_wait_s",
    "segment_buffer_chars","segments_merged","segments_emitted",
    "s2t_detected","s2t_retries","s2t_residual")
class Diagnostics:
    def __init__(self):
        self.lock = threading.Lock(); self.reset()
    def reset(self, cfg=None):
        with self.lock:
            self.d = {k: 0 for k in DIAG_FIELDS}
            self.d.update(capture_rms=0, capture_rms_max=0, captured_seconds=0.0,
                          speech_seconds=0.0, stt_status="未啟動", translate_status="未啟動",
                          model_status="未啟動", last_error="", last_latency_ms=0,
                          last_latency_s=0.0, state="stopped", source="",
                          actual_backend="CPU", capture_latency_ms=0,
                          stt_latency_ms=0, translate_latency_ms=0,
                          display_latency_ms=0, cache_hits=0, deduped=0,
                          batch_count=0, hardware_tier="",
                          segment_reason="", segment_wait_s=0.0,
                          segment_buffer_chars=0, segments_merged=0,
                          segments_emitted=0, s2t_detected=0,
                          s2t_retries=0, s2t_residual=0)
            if cfg:
                self.d["stt_status"] = self.d["model_status"] = \
                    f"{cfg.get('stt_provider') or '未設定'}（{cfg.get('stt_model') or '-'}）"
                self.d["translate_status"] = \
                    f"{cfg.get('translate_provider') or '未設定'}（{cfg.get('translate_model') or '-'}）" + \
                    ("→繁體轉換" if cfg.get("target_lang") == "zh-TW" else "")
    def begin(self, cfg=None):
        # 一次性端點：保留累計計數，只更新供應商狀態
        if cfg:
            self.update(stt_status=f"{cfg.get('stt_provider') or '未設定'}（{cfg.get('stt_model') or '-'}）",
                        translate_status=f"{cfg.get('translate_provider') or '未設定'}（{cfg.get('translate_model') or '-'}）"
                        + ("→繁體轉換" if cfg.get("target_lang") == "zh-TW" else ""))
    def update(self, **kw):
        with self.lock:
            for k, v in kw.items():
                if k in self.d: self.d[k] = v
            if "stt_status" in kw: self.d["model_status"] = kw["stt_status"]
    def add(self, **kw):
        with self.lock:
            for k, v in kw.items():
                if k in self.d and isinstance(self.d[k], (int, float)):
                    self.d[k] = round(self.d[k] + v, 2) if isinstance(v, float) else self.d[k] + v
    def snapshot(self, running=False, status=""):
        with self.lock: d = dict(self.d)
        with _s2t_diag_lock:
            d.update(s2t_detected=S2T_DIAG["detected"],
                     s2t_retries=S2T_DIAG["retries"],
                     s2t_residual=S2T_DIAG["residual"])
        d["running"] = running; d["status"] = status
        d["summary"] = (
            f"診斷｜擷取音量 RMS {d['capture_rms']}（最高 {d['capture_rms_max']}）"
            f"｜已擷取 {d['captured_seconds']:.0f} 秒（語音 {d['speech_seconds']:.0f} 秒）"
            f"｜送辨識 {d['chunks_sent']} 塊（丟舊 {d['chunks_dropped']}、靜音略過 {d['chunks_skipped_silence']}）"
            f"｜辨識回傳 {d['last_chars']} 字（累計 {d['total_chars']} 字）"
            f"｜STT：{d['stt_status']}｜翻譯：{d['translate_status']}"
            f"｜延遲估算上限約 {d['last_latency_s']} 秒"
            f"（切塊 {d.get('capture_latency_ms',0)}ms＋排隊/辨識 {d.get('stt_latency_ms',0)}ms"
            f"＋翻譯 {d.get('translate_latency_ms',0)}ms；顯示延遲未量測）"
            f"｜狀態 {d.get('state','')}｜來源 {d.get('source','') or '-'}"
            f"｜實際後端 {d.get('actual_backend','CPU')}｜快取命中 {d.get('cache_hits',0)}"
            f"｜去重 {d.get('deduped',0)}"
            f"｜翻譯逾時跳句 {d['translate_timeouts']} 次｜辨識逾時 {d['stt_timeouts']} 次"
            f"｜斷句：{d.get('segment_reason') or '-'}"
            f"（等待 {d.get('segment_wait_s',0)} 秒、合併 {d.get('segments_merged',0)} 碎片、"
            f"緩衝 {d.get('segment_buffer_chars',0)} 字；停頓門檻 {SEG_PAUSE_SECONDS} 秒、"
            f"最大累積 {SEG_MAX_SECONDS:.0f} 秒）"
            f"｜簡體殘留偵測 {d.get('s2t_detected',0)} 次"
            f"（重試 {d.get('s2t_retries',0)}、仍殘留 {d.get('s2t_residual',0)}）"
            f"｜最近錯誤：{d['last_error'] or '無'}")
        return d
EXT_DIAG = Diagnostics()  # 插件/App 一次性端點的診斷計數
_EXT_SEGMENTERS = {}
_EXT_SEGMENTERS_LOCK = threading.Lock()
def ext_segmenter(session_id):
    with _EXT_SEGMENTERS_LOCK:
        if session_id not in _EXT_SEGMENTERS:
            if len(_EXT_SEGMENTERS) > 20:
                _EXT_SEGMENTERS.pop(next(iter(_EXT_SEGMENTERS)), None)
            _EXT_SEGMENTERS[session_id] = SentenceSegmenter()
        return _EXT_SEGMENTERS[session_id]

# ---------- 看門狗（逾時跳句，不讓單塊卡死整條管線） ----------
TRANSLATE_TIMEOUT = 10.0   # 秒，與 App 一致
STT_TIMEOUT = 15.0         # 秒基準；管線依塊長取 max(15, 塊長*3)
class WatchdogTimeout(TimeoutError):
    pass
def run_watchdog(fn, timeout, label):
    ex = ThreadPoolExecutor(max_workers=1)
    fut = ex.submit(fn)
    try:
        return fut.result(timeout=timeout)
    except FutureTimeout:
        raise WatchdogTimeout(f"{label}逾時（{timeout:.0f} 秒）已跳過該句，繼續下一塊")
    finally:
        ex.shutdown(wait=False)  # 原生/網路呼叫無法強制中斷，遲到結果直接丟棄
def translate_watchdog(text, cfg, diag=None):
    diag = diag or EXT_DIAG
    t0 = time.time()
    try:
        out = run_watchdog(lambda: translate_any(text, cfg), TRANSLATE_TIMEOUT, "翻譯")
    except WatchdogTimeout as e:
        diag.add(translate_timeouts=1); diag.update(last_error=str(e)); raise
    out = finalize_traditional(out, cfg.get("target_lang"))
    diag.update(last_latency_ms=int((time.time()-t0)*1000),
                translate_latency_ms=int((time.time()-t0)*1000),
                last_latency_s=round(time.time()-t0, 1),
                translate_status=f"{cfg.get('translate_provider')}（{cfg.get('translate_model') or '-'}）"
                                 + ("→繁體轉換" if cfg.get("target_lang") == "zh-TW" else ""))
    return out
def stt_watchdog(path, cfg, seg_seconds=5.0, diag=None):
    diag = diag or EXT_DIAG
    timeout = max(STT_TIMEOUT, seg_seconds * 3)
    t0 = time.time()
    try:
        text, lang = run_watchdog(lambda: stt_transcribe(path, cfg), timeout, "辨識")
    except WatchdogTimeout as e:
        diag.add(stt_timeouts=1); diag.update(last_error=str(e)); raise
    diag.update(last_chars=len(text or ""), last_segments=1 if text else 0,
                stt_latency_ms=int((time.time()-t0)*1000),
                actual_backend=(vulkan_probe(cfg)["actual_backend"]
                                if cfg.get("stt_provider") == "whisper-cpp" else
                                "CPU ONNX int8" if cfg.get("stt_provider") == "sherpa-onnx" else
                                "CUDA" if cfg.get("stt_device") == "cuda" else "CPU"),
                stt_status=f"{cfg.get('stt_provider')}（{cfg.get('stt_model') or '-'}）")
    diag.add(total_chars=len(text or ""))
    return text, lang

# ---------- 設定 ----------
def _normalize_endpoint(endpoint):
    """OpenAI 相容端點正規化：補 scheme、去掉誤貼的完整 API 路徑尾巴。"""
    ep = (endpoint or "").strip().rstrip("/") if isinstance(endpoint, str) else ""
    if not ep:
        return ""
    if "://" not in ep:
        host = ep.split("/")[0].lower()
        local = host.startswith(("127.", "192.168.", "10.", "localhost")) or ":" in host
        ep = ("http://" if local else "https://") + ep
    for suffix in ("/chat/completions", "/audio/transcriptions", "/models"):
        if ep.lower().endswith(suffix):
            ep = ep[: -len(suffix)].rstrip("/")
            break
    return ep

def _clamp_num(v, lo, hi, default, cast=float):
    try:
        return max(lo, min(hi, cast(v)))
    except (TypeError, ValueError):
        return default

def normalize_config(cfg):
    """設定狀態一致：夾住數值範圍、枚舉退回預設、同步相容欄位。
    cloud_model 同步等於翻譯模型（舊版欄位）；breeze_device 同步等於 stt_device。"""
    cfg = {**DEFAULTS, **{k: v for k, v in (cfg or {}).items() if k in DEFAULTS}}
    if cfg.get("cloud_provider") not in PROVIDER_TEMPLATES:
        cfg["cloud_provider"] = "custom"
    if cfg.get("fallback_order") not in ("local_first", "cloud_first", "local_only", "cloud_only"):
        cfg["fallback_order"] = "local_first"
    if cfg.get("stt_device") not in ("auto", "cpu", "cuda"):
        cfg["stt_device"] = "auto"
    cfg["breeze_device"] = cfg["stt_device"]
    cfg["cloud_timeout"] = _clamp_num(cfg.get("cloud_timeout"), 5, 300, 60, float)
    if float(cfg["cloud_timeout"]).is_integer():
        cfg["cloud_timeout"] = int(cfg["cloud_timeout"])
    cfg["cloud_retries"] = int(_clamp_num(cfg.get("cloud_retries"), 0, 5, 1, float))
    cfg["cloud_temperature"] = _clamp_num(cfg.get("cloud_temperature"), 0, 2, 0.2, float)
    cfg["stt_threads"] = int(_clamp_num(cfg.get("stt_threads"), 0, 64, 0, float))
    cfg["cloud_stream"] = bool(cfg.get("cloud_stream"))
    cfg["settings_version"] = SETTINGS_VERSION
    if cfg.get("subtitle_source") not in ("auto", "official", "local", "cloud", "upload"):
        cfg["subtitle_source"] = "auto"
    if cfg.get("hardware_tier") not in ("auto", "entry", "mainstream", "flagship"):
        cfg["hardware_tier"] = "auto"
    if cfg.get("gpu_backend") not in ("cpu", "vulkan"):
        cfg["gpu_backend"] = "cpu"
    cfg["context_enabled"] = bool(cfg.get("context_enabled", True))
    cfg["batch_enabled"] = bool(cfg.get("batch_enabled", True))
    cfg["context_lines"] = int(_clamp_num(cfg.get("context_lines"), 0, 10, 3, float))
    cfg["glossary_text"] = cfg.get("glossary_text") if isinstance(cfg.get("glossary_text"), str) else ""
    if cfg.get("chat_translate_mode") not in ("auto", "selected", "all"):
        cfg["chat_translate_mode"] = "auto"
    cfg["chat_translate_langs"] = cfg.get("chat_translate_langs") \
        if isinstance(cfg.get("chat_translate_langs"), str) else "ja,en,ko"
    cfg["chat_only_translated"] = bool(cfg.get("chat_only_translated"))
    cfg["chat_font_size"] = int(_clamp_num(cfg.get("chat_font_size"), 12, 24, 15, float))
    cfg["chat_panel_height"] = int(_clamp_num(cfg.get("chat_panel_height"), 0, 900, 440, float))
    if cfg.get("chat_replay_mode") not in ("follow", "browse"):
        cfg["chat_replay_mode"] = "follow"
    cfg["chat_overlay_enabled"] = bool(cfg.get("chat_overlay_enabled"))
    cfg["subtitle_visible"] = cfg.get("subtitle_visible") is not False
    cfg["bilibili_danmaku"] = cfg.get("bilibili_danmaku") is not False
    cfg["refine_enabled"] = cfg.get("refine_enabled") is not False
    cfg["search_translate_enabled"] = \
        cfg.get("search_translate_enabled") is not False
    cfg["search_translate_original"] = bool(cfg.get("search_translate_original"))
    if cfg.get("chat_send_tone") not in ("polite", "casual", "fan"):
        cfg["chat_send_tone"] = "casual"
    if cfg.get("update_channel") not in ("stable", "prerelease"):
        cfg["update_channel"] = "prerelease"
    cfg["search_collapsed"] = cfg.get("search_collapsed") is not False
    cfg["chat_overlay_opacity"] = _clamp_num(cfg.get("chat_overlay_opacity"), 0.2, 1.0, 0.85, float)
    cfg["chat_overlay_font_size"] = int(_clamp_num(cfg.get("chat_overlay_font_size"), 11, 22, 14, float))
    if cfg.get("chat_send_lang") not in LANGS:
        cfg["chat_send_lang"] = "ja"
    for k in ("cloud_endpoint", "cloud_translate_model", "cloud_vision_model", "cloud_stt_model"):
        cfg[k] = (cfg.get(k) or "").strip() if isinstance(cfg.get(k), str) else cfg.get(k) or ""
    # 端點校正：貼上完整 /chat/completions、/models 路徑或漏填 scheme 時自動修，
    # 避免第一次使用者照文件貼完整 URL 後每條路徑都 404。
    for k in ("cloud_endpoint", "translate_endpoint", "stt_endpoint"):
        cfg[k] = _normalize_endpoint(cfg.get(k))
    cfg["index_translate_enabled"] = bool(cfg.get("index_translate_enabled"))
    if cfg["cloud_translate_model"]:
        cfg["cloud_model"] = cfg["cloud_translate_model"]
    elif not cfg.get("cloud_model"):
        cfg["cloud_model"] = ""
    # cloud_translate_model 空但 cloud_model 有值＝舊版設定，cloud_model_for 會退回使用；
    # UI 儲存時會同時送出兩欄，不會把已清除的模型 resurrect 回來。
    return cfg

def _migrate_legacy(raw):
    """舊版（v1.4.0 以前）設定遷移：cloud_model 同時是翻譯+視覺模型、breeze_device 是裝置。"""
    raw = dict(raw or {})
    if "cloud_translate_model" not in raw and (raw.get("cloud_model") or "").strip():
        raw["cloud_translate_model"] = raw["cloud_model"].strip()
    if "stt_device" not in raw and raw.get("breeze_device") in ("auto", "cpu", "cuda"):
        raw["stt_device"] = raw["breeze_device"]
    # v1.5.0 設定版本遷移：只補新欄位預設，不清除金鑰、不改既有供應商選擇。
    raw.setdefault("settings_version", SETTINGS_VERSION)
    # v1.6.11：舊設定沒有啟用旗標——已套用 B站範本（標籤或端點主機）視為已啟用，
    # 不讓升級把使用者已設定的引擎默默關掉。
    if "index_translate_enabled" not in raw:
        host = (urllib.parse.urlparse(raw.get("cloud_endpoint") or "")
                .hostname or "").lower()
        if raw.get("cloud_provider") == "bilibili-index" or \
                host == "index-translate.bilibili.com":
            raw["index_translate_enabled"] = True
    return raw

def load_config():
    DATA.mkdir(parents=True, exist_ok=True)
    p = DATA / "config.json"
    raw = {}
    if p.exists():
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            raw = {}
    return normalize_config(_migrate_legacy(raw))

def save_config(cfg):
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "config.json").write_text(
        json.dumps(normalize_config(cfg), ensure_ascii=False, indent=2), encoding="utf-8")

def mask_config(cfg):
    out = dict(cfg)
    for k in SECRET_KEYS:
        v = out.get(k) or ""
        out[k] = ("••••" + v[-4:]) if v else ""
        out[k + "_set"] = bool(v)
    return out

def export_config(cfg):
    # 匯出永遠不含金鑰；平面格式相容舊版，帶格式標記方便匯入辨識
    out = {"kind": "ailt-settings-v1", "export_version": VERSION}
    out.update({k: v for k, v in normalize_config(cfg).items() if k not in SECRET_KEYS})
    return out

def import_config(old, data):
    """匯入設定：接受新版包裝或舊版平面 dict。金鑰一律不匯入（保留本機現有金鑰），
    未知欄位忽略、數值夾範圍。回傳 (新設定, 已套用欄位數)。"""
    if not isinstance(data, dict):
        raise ValueError("匯入內容不是 JSON 物件")
    inner = data.get("config") if isinstance(data.get("config"), dict) else data
    inner = {k: v for k, v in inner.items() if k in DEFAULTS and k not in SECRET_KEYS}
    if not inner:
        raise ValueError("匯入檔裡沒有可辨識的設定欄位（金鑰不會匯入，請確認檔案是本程式匯出的設定）")
    return merge_config(old, _migrate_legacy(inner)), len(inner)

def reset_config():
    """恢復預設（含清除金鑰）：回傳預設設定，呼叫端負責儲存。"""
    return normalize_config(dict(DEFAULTS))

# ---------- v1.6.19 自動檢查更新（GitHub Releases，免上架、免金鑰） ----------
# 六版共用同一 repo 且全是 prerelease，不能用 /releases/latest（只回非 prerelease
# 的全 repo 最新一筆、不分平台）；改打 releases 列表，依 windows-v 前綴過濾、
# 版號數字逐段比取最高。不內建 token（公開散布等於公開金鑰），只用標準庫 urllib；
# ETag 快取（If-None-Match，304 不計配額）存本機 data/update_check.json。
UPDATE_RELEASES_URL = ("https://api.github.com/repos/JovianPulse/AITranslator"
                       "/releases?per_page=30")
UPDATE_TAG_PREFIX = "windows-v"
# 使用者資料/金鑰檔（全在 data/，ZIP 不含 data/，覆蓋程式不會動到；更新前仍全備份）
USER_DATA_FILES = ("config.json", "twitch_auth.json", "bilibili_auth.json",
                   "app.db", "app.db-wal", "app.db-shm", "update_check.json")
_UPDATE_LOCK = threading.Lock()
_UPDATE_STATE = {"status": "not_checked", "checking": False, "ok": False,
                 "current_version": VERSION, "latest_version": "",
                 "update_available": False, "release_notes_summary": "",
                 "asset": None, "html_url": "", "last_success_at": "",
                 "checked_at": "", "message": "尚未檢查更新",
                 "channel": "prerelease", "channel_label": "測試版"}

class UpdateError(Exception):
    """更新下載/套用失敗（白話訊息，可直接顯示給使用者）。"""

def parse_version_tuple(text):
    """'1.6.19'/'v1.6.19' -> (1,6,19)；非純數字段回 None。"""
    s = str(text or "").strip().lstrip("vV")
    if not s:
        return None
    parts = s.split(".")
    if not all(p.isdigit() for p in parts):
        return None
    return tuple(int(p) for p in parts)

def _version_gt(a, b):
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))

def _release_summary(body, limit=600):
    lines = []
    for raw in str(body or "").splitlines():
        line = raw.strip().lstrip("#").strip()
        if line.startswith(("- ", "* ")):
            line = "・" + line[2:].strip()
        if line:
            lines.append(line)
    text = "\n".join(lines)
    return text[:limit] + ("…" if len(text) > limit else "")

UPDATE_CHANNELS = {"stable": "正式版", "prerelease": "測試版"}

def pick_latest_windows_release(releases, channel="prerelease"):
    """從 releases 列表挑 windows-v 前綴、非 draft、含 ZIP 資產的最高版號。
    channel=stable 只認 prerelease=false（正式版）；prerelease 兩者都認。
    回傳 {version, tag, prerelease, summary, html_url, asset{name,size,url}} 或 None。"""
    best = None
    for rel in releases or []:
        if not isinstance(rel, dict) or rel.get("draft"):
            continue
        if channel == "stable" and rel.get("prerelease"):
            continue
        tag = str(rel.get("tag_name") or "")
        if not tag.startswith(UPDATE_TAG_PREFIX):
            continue
        ver_text = tag[len(UPDATE_TAG_PREFIX):]
        ver = parse_version_tuple(ver_text)
        if ver is None:
            continue
        asset = None
        for a in rel.get("assets") or []:
            name = str(a.get("name") or "")
            if name.lower().endswith(".zip") and a.get("browser_download_url"):
                if name.startswith("AILiveTranslate-windows-"):
                    asset = a
                    break
                asset = asset or a
        if not asset:
            continue
        if best is None or _version_gt(ver, best["_ver"]):
            best = {"_ver": ver, "version": ver_text, "tag": tag,
                    "prerelease": bool(rel.get("prerelease")),
                    "summary": _release_summary(rel.get("body")),
                    "html_url": str(rel.get("html_url") or ""),
                    "asset": {"name": str(asset.get("name") or ""),
                              "size": int(asset.get("size") or 0),
                              "url": str(asset.get("browser_download_url") or "")}}
    if best:
        best.pop("_ver", None)
    return best

def _trim_releases(data):
    out = []
    for rel in data or []:
        if not isinstance(rel, dict):
            continue
        out.append({"tag_name": rel.get("tag_name"), "draft": bool(rel.get("draft")),
                    "prerelease": bool(rel.get("prerelease")),
                    "body": str(rel.get("body") or "")[:4000],
                    "html_url": rel.get("html_url"),
                    "assets": [{"name": a.get("name"), "size": a.get("size"),
                                "browser_download_url": a.get("browser_download_url")}
                               for a in rel.get("assets") or []
                               if isinstance(a, dict)]})
    return out

def _update_state_path(state_path=None):
    return Path(state_path) if state_path else DATA / "update_check.json"

def _load_update_cache(state_path=None):
    try:
        data = json.loads(_update_state_path(state_path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}

def _save_update_cache(cache, state_path=None):
    try:
        p = _update_state_path(state_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass  # 快取寫不進去不擋檢查結果

def _time_label(epoch=None):
    return time.strftime("%Y-%m-%d %H:%M:%S",
                         time.localtime(epoch if epoch is not None else time.time()))

def check_for_update(current=VERSION, state_path=None, opener=None, timeout=10,
                     channel=None):
    """查 GitHub Releases 判定是否有新版。網路/配額失敗回 status=unknown
    （「暫時查不到，稍後再試」＋上次成功檢查時間），不假裝已是最新、不拋例外。"""
    if channel not in UPDATE_CHANNELS:
        try:
            channel = load_config().get("update_channel")
        except Exception:
            channel = None
    if channel not in UPDATE_CHANNELS:
        channel = "prerelease"
    cache = _load_update_cache(state_path)
    last_success = str(cache.get("last_success_at") or "")
    headers = {"Accept": "application/vnd.github+json",
               "User-Agent": f"AITranslator-Windows/{current}"}
    if cache.get("etag"):
        headers["If-None-Match"] = str(cache["etag"])
    req = urllib.request.Request(UPDATE_RELEASES_URL, headers=headers)
    open_fn = opener or urllib.request.urlopen
    releases, etag = None, cache.get("etag") or ""
    try:
        try:
            with open_fn(req, timeout=timeout) as resp:
                status = getattr(resp, "status", 200)
                if status == 304:
                    releases = cache.get("releases") or []
                else:
                    etag = resp.headers.get("ETag") or etag
                    releases = _trim_releases(json.loads(resp.read().decode("utf-8")))
        except urllib.error.HTTPError as e:
            if e.code == 304:  # urllib 對 304 拋 HTTPError；用快取判定，不計配額
                releases = cache.get("releases") or []
            else:
                raise
    except Exception:
        result = {"ok": False, "status": "unknown", "checking": False,
                  "channel": channel, "channel_label": UPDATE_CHANNELS[channel],
                  "current_version": current, "latest_version": "",
                  "update_available": False, "release_notes_summary": "",
                  "asset": None, "html_url": "",
                  "last_success_at": last_success, "checked_at": _time_label(),
                  "message": "暫時查不到，稍後再試（網路或 GitHub 查詢額度問題）"
                             + (f"；上次成功檢查：{last_success}" if last_success
                                else "；尚無成功檢查紀錄")}
        with _UPDATE_LOCK:
            _UPDATE_STATE.update(result)
        return result
    now_label = _time_label()
    _save_update_cache({"etag": etag, "releases": releases,
                        "last_success_at": now_label}, state_path)
    latest = pick_latest_windows_release(releases, channel)
    cur = parse_version_tuple(current) or (0,)
    available = bool(latest and _version_gt(
        parse_version_tuple(latest["version"]) or (0,), cur))
    if latest is None and channel == "stable":
        status, message = "no_stable_release", (
            "目前沒有正式版可更新（目前發布的全部是測試版）；"
            "選正式版會查不到新版，直到有正式版發布才會提示。"
            "想收到測試版更新請把更新頻道切到「測試版」")
    elif available:
        status, message = "update_available", f"有新版 v{latest['version']} 可更新"
    else:
        status, message = "up_to_date", f"已是最新版（目前 v{current}）"
    result = {"ok": True, "checking": False, "status": status,
              "channel": channel, "channel_label": UPDATE_CHANNELS[channel],
              "current_version": current,
              "latest_version": latest["version"] if latest else "",
              "update_available": available,
              "release_notes_summary": latest["summary"] if latest else "",
              "asset": latest["asset"] if latest else None,
              "html_url": latest["html_url"] if latest else "",
              "last_success_at": now_label, "checked_at": now_label,
              "message": message}
    with _UPDATE_LOCK:
        _UPDATE_STATE.update(result)
    return result

def update_status_snapshot():
    with _UPDATE_LOCK:
        snap = dict(_UPDATE_STATE)
    snap["current_version"] = VERSION
    if not snap.get("last_success_at"):
        snap["last_success_at"] = str(
            _load_update_cache().get("last_success_at") or "")
    return snap

def start_background_update_check():
    """啟動時背景查一次，不擋啟動首屏；有新版才在介面提示。"""
    with _UPDATE_LOCK:
        if _UPDATE_STATE.get("checking"):
            return None
        _UPDATE_STATE["checking"] = True
    def _run():
        try:
            check_for_update()
        except Exception:
            with _UPDATE_LOCK:
                _UPDATE_STATE["checking"] = False
    t = threading.Thread(target=_run, daemon=True, name="update-check")
    t.start()
    return t

def download_update_zip(asset, dest_dir, opener=None, timeout=120):
    """下載更新 ZIP 並驗大小與 Release 資產 size 一致；不一致刪檔報錯、不覆蓋。"""
    url = str((asset or {}).get("url") or "")
    name = str((asset or {}).get("name") or "")
    size = int((asset or {}).get("size") or 0)
    parsed = urllib.parse.urlparse(url)
    if (parsed.scheme != "https" or parsed.hostname != "github.com"
            or "/JovianPulse/AITranslator/releases/download/" not in parsed.path
            or not name.lower().endswith(".zip") or size <= 0
            or size > 100 * 1024 * 1024):
        raise UpdateError("更新檔案資訊不正確，已停止下載（未覆蓋任何檔案）")
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / Path(name).name
    req = urllib.request.Request(
        url, headers={"User-Agent": f"AITranslator-Windows/{VERSION}"})
    open_fn = opener or urllib.request.urlopen
    got = 0
    try:
        with open_fn(req, timeout=timeout) as resp, open(dest, "wb") as f:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                got += len(chunk)
                if got > size:
                    break
                f.write(chunk)
    except UpdateError:
        raise
    except Exception as e:
        dest.unlink(missing_ok=True)
        raise UpdateError(f"下載更新失敗：{e}。未覆蓋任何檔案，稍後再試") from e
    if got != size:
        dest.unlink(missing_ok=True)
        raise UpdateError(
            f"下載的檔案大小不對（收到 {got:,} bytes，應該是 {size:,} bytes），"
            "已停止更新、未覆蓋任何檔案，請稍後重新下載")
    return dest

def stage_update_zip(zip_path, staging_dir, expected_version):
    """解壓到暫存區並驗證包內 app.py 版號；防 zip 路徑穿越。回傳暫存程式根目錄。"""
    staging_dir = Path(staging_dir)
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True)
    try:
        with zipfile.ZipFile(zip_path) as zf:
            for info in zf.infolist():
                target = (staging_dir / info.filename).resolve()
                if not str(target).startswith(str(staging_dir.resolve())):
                    raise UpdateError("更新包內容路徑異常，已停止更新（未覆蓋任何檔案）")
            zf.extractall(staging_dir)
    except UpdateError:
        raise
    except Exception as e:
        raise UpdateError(f"更新包解壓失敗：{e}。未覆蓋任何檔案") from e
    root = staging_dir / "AILiveTranslate"
    if not (root / "app.py").exists():
        root = staging_dir
    app_py = root / "app.py"
    if not app_py.exists():
        raise UpdateError("更新包裡找不到程式檔 app.py，已停止更新（未覆蓋任何檔案）")
    m = re.search(r'^VERSION\s*=\s*"([^"]+)"',
                  app_py.read_text(encoding="utf-8", errors="replace"), re.M)
    if not m or m.group(1) != expected_version:
        raise UpdateError(
            f"更新包版號不符（包內 {m.group(1) if m else '不明'}，"
            f"預期 v{expected_version}），已停止更新、未覆蓋任何檔案")
    return root

def backup_user_data(data_dir, backup_dir):
    """備份全部使用者設定/金鑰/登入/資料庫檔；回傳已備份檔名清單。"""
    data_dir, backup_dir = Path(data_dir), Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    for name in USER_DATA_FILES:
        src = data_dir / name
        if src.is_file():
            shutil.copy2(src, backup_dir / name)
            saved.append(name)
    return saved

def restore_user_data(backup_dir, data_dir):
    backup_dir, data_dir = Path(backup_dir), Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    restored = []
    for name in USER_DATA_FILES:
        src = backup_dir / name
        if src.is_file():
            shutil.copy2(src, data_dir / name)
            restored.append(name)
    return restored

def apply_staged_update(staged_root, install_dir, data_dir=None, backup_dir=None):
    """把暫存的新版程式覆蓋到安裝目錄（不動 data/ 使用者資料）。
    先備份使用者資料與將被覆蓋的舊程式檔；任一步失敗還原備份並拋 UpdateError，
    不留半套安裝。回傳 {files, backup_dir, backed_up}。"""
    staged_root, install_dir = Path(staged_root), Path(install_dir)
    data_dir = Path(data_dir) if data_dir else install_dir / "data"
    backup_dir = Path(backup_dir) if backup_dir else (
        data_dir / ("update_backup-" + time.strftime("%Y%m%d-%H%M%S")))
    user_backup = backup_dir / "user_data"
    program_backup = backup_dir / "program"
    backed_up = backup_user_data(data_dir, user_backup)
    staged_files = [p for p in staged_root.rglob("*") if p.is_file()
                    and p.relative_to(staged_root).parts[0] != "data"]
    added, overwritten = [], []
    try:
        for src in staged_files:
            rel = src.relative_to(staged_root)
            dest = install_dir / rel
            if dest.exists():
                keep = program_backup / rel
                keep.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dest, keep)
                overwritten.append(rel)
            else:
                added.append(rel)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
    except Exception as e:
        for rel in added:
            (install_dir / rel).unlink(missing_ok=True)
        for rel in overwritten:
            try:
                shutil.copy2(program_backup / rel, install_dir / rel)
            except Exception:
                pass
        restore_user_data(user_backup, data_dir)
        raise UpdateError(
            f"更新覆蓋失敗，已還原備份、設定保留：{e}。請重新啟動後再試") from e
    return {"files": len(staged_files), "backup_dir": str(backup_dir),
            "backed_up": backed_up}

def build_updater_script(staged_root, install_dir, data_dir, backup_dir,
                         pid, relaunch_cmd):
    """產生獨立更新腳本：等主程式結束（避開 Windows 鎖檔/執行中 start.bat）
    後才覆蓋、失敗還原備份、寫結果檔並重新啟動新版。"""
    cfg = {"staged": str(staged_root), "install": str(install_dir),
           "data": str(data_dir), "backup": str(backup_dir), "pid": int(pid),
           "relaunch": [str(x) for x in relaunch_cmd],
           "user_files": list(USER_DATA_FILES)}
    return (
        "# 愛翻譯自動更新腳本（由主程式產生，等主程式結束後覆蓋並重啟）\n"
        "import json, os, shutil, subprocess, sys, time\n"
        "from pathlib import Path\n"
        f"CFG = {cfg!r}\n"
        "def wait_pid(pid):\n"
        "    deadline = time.time() + 120\n"
        "    while time.time() < deadline:\n"
        "        if os.name == 'nt':\n"
        "            import ctypes\n"
        "            h = ctypes.windll.kernel32.OpenProcess(0x100000, False, pid)\n"
        "            if not h:\n"
        "                return\n"
        "            ctypes.windll.kernel32.WaitForSingleObject(h, 500)\n"
        "            ctypes.windll.kernel32.CloseHandle(h)\n"
        "        else:\n"
        "            try:\n"
        "                os.kill(pid, 0)\n"
        "            except OSError:\n"
        "                return\n"
        "            time.sleep(0.5)\n"
        "def main():\n"
        "    wait_pid(CFG['pid'])\n"
        "    staged, install = Path(CFG['staged']), Path(CFG['install'])\n"
        "    data, backup = Path(CFG['data']), Path(CFG['backup'])\n"
        "    user_bak, prog_bak = backup / 'user_data', backup / 'program'\n"
        "    result = {'ok': False, 'message': ''}\n"
        "    added, overwritten = [], []\n"
        "    try:\n"
        "        user_bak.mkdir(parents=True, exist_ok=True)\n"
        "        for name in CFG['user_files']:\n"
        "            src = data / name\n"
        "            if src.is_file():\n"
        "                shutil.copy2(src, user_bak / name)\n"
        "        for src in staged.rglob('*'):\n"
        "            if not src.is_file():\n"
        "                continue\n"
        "            rel = src.relative_to(staged)\n"
        "            if rel.parts[0] == 'data':\n"
        "                continue\n"
        "            dest = install / rel\n"
        "            if dest.exists():\n"
        "                keep = prog_bak / rel\n"
        "                keep.parent.mkdir(parents=True, exist_ok=True)\n"
        "                shutil.copy2(dest, keep)\n"
        "                overwritten.append(rel)\n"
        "            else:\n"
        "                added.append(rel)\n"
        "            dest.parent.mkdir(parents=True, exist_ok=True)\n"
        "            shutil.copy2(src, dest)\n"
        "        result = {'ok': True, 'message': '更新完成，設定已保留'}\n"
        "    except Exception as e:\n"
        "        for rel in added:\n"
        "            try: (install / rel).unlink(missing_ok=True)\n"
        "            except Exception: pass\n"
        "        for rel in overwritten:\n"
        "            try: shutil.copy2(prog_bak / rel, install / rel)\n"
        "            except Exception: pass\n"
        "        for name in CFG['user_files']:\n"
        "            src = user_bak / name\n"
        "            if src.is_file():\n"
        "                try: shutil.copy2(src, data / name)\n"
        "                except Exception: pass\n"
        "        result = {'ok': False, 'message': '更新失敗，已還原備份：' + str(e)}\n"
        "    try:\n"
        "        data.mkdir(parents=True, exist_ok=True)\n"
        "        (data / 'update_result.json').write_text(\n"
        "            json.dumps(result, ensure_ascii=False), encoding='utf-8')\n"
        "    except Exception:\n"
        "        pass\n"
        "    flags = 0x00000010 if os.name == 'nt' else 0  # CREATE_NEW_CONSOLE\n"
        "    subprocess.Popen(CFG['relaunch'], cwd=str(install),\n"
        "                     creationflags=flags, close_fds=True)\n"
        "main()\n")

def prepare_update(asset, expected_version, install_dir=None, data_dir=None,
                   opener=None):
    """下載→驗大小→暫存解壓驗版號→備份設定→寫更新腳本。
    不覆蓋執行中程式；呼叫端啟動腳本後結束主程式，腳本覆蓋並重啟。"""
    install_dir = Path(install_dir) if install_dir else BASE
    data_dir = Path(data_dir) if data_dir else DATA
    staging = data_dir / "update_staging"
    zip_path = download_update_zip(asset, staging, opener=opener)
    staged_root = stage_update_zip(zip_path, staging / "extracted",
                                   expected_version)
    backup_dir = data_dir / ("update_backup-" + time.strftime("%Y%m%d-%H%M%S"))
    backed_up = backup_user_data(data_dir, backup_dir / "user_data")
    relaunch = [sys.executable, str(install_dir / "app.py")] + sys.argv[1:]
    script = staging / "apply_update.py"
    script.write_text(build_updater_script(
        staged_root, install_dir, data_dir, backup_dir, os.getpid(), relaunch),
        encoding="utf-8")
    return {"script": str(script), "staged_root": str(staged_root),
            "backup_dir": str(backup_dir), "backed_up": backed_up,
            "version": expected_version}

def launch_prepared_update(prepared):
    """啟動更新腳本（獨立程序）並安排主程式結束；腳本等結束後覆蓋並重啟。"""
    kwargs = {"cwd": str(BASE), "close_fds": True}
    if os.name == "nt":
        kwargs["creationflags"] = 0x00000010  # CREATE_NEW_CONSOLE
    subprocess.Popen([sys.executable, prepared["script"]], **kwargs)
    threading.Timer(1.0, lambda: os._exit(0)).start()


def merge_config(old, new):
    cfg = dict(old)
    new = dict(new or {})
    # 舊欄位相容：只送 cloud_model 時視為翻譯模型；只送 breeze_device 時視為裝置
    if "cloud_model" in new and "cloud_translate_model" not in new:
        new["cloud_translate_model"] = new["cloud_model"]
    if "breeze_device" in new and "stt_device" not in new:
        new["stt_device"] = new["breeze_device"]
    for k, v in new.items():
        if k not in DEFAULTS:
            continue
        if k in SECRET_KEYS and isinstance(v, str) and "•" in v:
            continue  # 遮罩值不覆寫真金鑰
        cfg[k] = v
    if "cloud_translate_model" in new:
        cfg["cloud_model"] = (new["cloud_translate_model"] or "").strip() \
            if isinstance(new["cloud_translate_model"], str) else ""
    # 手動把端點改成 Index-Translate 主機＝有意啟用（停用會清端點，不會誤觸）
    if "index_translate_enabled" not in new:
        _new_host = (urllib.parse.urlparse(cfg.get("cloud_endpoint") or "")
                     .hostname or "").lower()
        _old_host = (urllib.parse.urlparse(old.get("cloud_endpoint") or "")
                     .hostname or "").lower()
        if _new_host == "index-translate.bilibili.com" and _old_host != _new_host:
            cfg["index_translate_enabled"] = True
    return normalize_config(cfg)

def apply_provider_template(cfg, template_id):
    """套用供應商範本：填端點；建議模型只填空欄，不覆寫使用者已填的模型；金鑰不動。
    例外：目前模型是「別的範本的建議值」時視為舊範本殘留，換範本時一併換掉
    （例 Ollama 的 qwen2.5:7b 不該殘留到 OpenAI 端點造成模型不存在）。"""
    tpl = PROVIDER_TEMPLATES.get(template_id)
    if not tpl:
        raise ValueError(f"未知供應商範本：{template_id}")
    cfg = dict(cfg)
    old_host = (urllib.parse.urlparse(cfg.get("cloud_endpoint") or "")
                .hostname or "").lower()
    cfg["_old_cloud_endpoint"] = cfg.get("cloud_endpoint") or ""
    cfg["cloud_provider"] = template_id
    if tpl["endpoint"]:
        cfg["cloud_endpoint"] = tpl["endpoint"]
    if tpl.get("text_only"):
        # PLaMo/Hy-MT3 純文字範本：只改②文字翻譯，不改①辨識供應商；
        # 視覺/STT 模型清空，避免把圖片/音訊送給純文字端點或誤用舊模型。
        # 已選的同範本變體（trial/plus/lite、Hy-MT3 節點）保留。
        models = tpl.get("models") or []
        cur_model = (cfg.get("cloud_translate_model") or "").strip()
        cfg["cloud_translate_model"] = cur_model if cur_model in models \
            else tpl["suggest"]["cloud_translate_model"]
        endpoints = tpl.get("endpoints") or [tpl["endpoint"]]
        # endpoint 已先設為預設；舊端點是同範本另一節點時保留（金鑰不互通見下）
        old_ep = _normalize_endpoint(cfg.get("_old_cloud_endpoint") or "")
        if old_ep in endpoints:
            cfg["cloud_endpoint"] = old_ep
        cfg.pop("_old_cloud_endpoint", None)
        cfg["cloud_vision_model"] = ""
        cfg["cloud_stt_model"] = ""
        cfg["index_translate_enabled"] = False
        new_host = (urllib.parse.urlparse(cfg["cloud_endpoint"])
                    .hostname or "").lower()
        if old_host and new_host and old_host != new_host:
            # 換供應商不把別家金鑰送過去（Hy-MT3 兩站金鑰亦不互通）
            cfg["cloud_key"] = ""
        return normalize_config(cfg)
    if template_id == "bilibili-index":
        # 一鍵只設定翻譯端點+模型，OCR/圖文視覺同步套用；不改 STT/金鑰
        cfg["cloud_translate_model"] = tpl["suggest"]["cloud_translate_model"]
        cfg["cloud_vision_model"] = tpl["suggest"]["cloud_vision_model"]
        cfg["index_translate_enabled"] = True
        cfg.pop("_old_cloud_endpoint", None)
        return normalize_config(cfg)
    cfg.pop("_old_cloud_endpoint", None)
    cfg["index_translate_enabled"] = False
    stale = {v for tid, t in PROVIDER_TEMPLATES.items() if tid != template_id
             for v in t["suggest"].values() if v}
    for k, v in tpl["suggest"].items():
        cur = (cfg.get(k) or "").strip()
        if v and (not cur or cur in stale):
            cfg[k] = v
        elif not v and cur in stale:
            cfg[k] = ""
    return normalize_config(cfg)

def set_index_translate(cfg, enabled):
    """B站 AI 翻譯啟用/停用（卡片按鈕）：啟用＝套用範本並設為主要翻譯引擎
    （既有供應商作備援）；停用＝清除 Index 端點/模型、不送出、退回既有
    引擎。兩者都不改 STT 與金鑰。"""
    cfg = dict(cfg)
    if enabled:
        cfg = apply_provider_template(cfg, "bilibili-index")
        existing = cfg.get("translate_provider") not in (None, "none", "")
        cfg["fallback_order"] = "cloud_first" if existing else "cloud_only"
    else:
        cfg["index_translate_enabled"] = False
        if cfg.get("cloud_provider") == "bilibili-index":
            cfg["cloud_provider"] = "custom"
        # 清除 Index 端點/模型，避免停用後仍被當雲端路線送出；
        # 再啟用時一鍵套回範本（不改 STT/金鑰）。
        cfg["cloud_endpoint"] = ""
        cfg["cloud_translate_model"] = ""
        cfg["cloud_vision_model"] = ""
        existing = cfg.get("translate_provider") not in (None, "none", "")
        cfg["fallback_order"] = "local_first" if existing else "local_only"
    return normalize_config(cfg)

def set_translate_template(cfg, template_id, enabled, model=None,
                           endpoint=None):
    """PLaMo/Hy-MT3 卡片啟用/停用：啟用＝套用範本（可選變體模型/節點）
    並設為主要翻譯引擎（既有供應商作備援）；停用＝清除端點/模型、
    不送出、退回既有引擎。都不改①辨識；金鑰保留供再啟用（遮罩保存）。"""
    tpl = PROVIDER_TEMPLATES.get(template_id)
    if not tpl or not tpl.get("text_only"):
        raise ValueError(f"未知純文字翻譯範本：{template_id}")
    cfg = dict(cfg)
    existing = cfg.get("translate_provider") not in (None, "none", "")
    if enabled:
        cfg = apply_provider_template(cfg, template_id)
        if model:
            if model not in (tpl.get("models") or []):
                raise ValueError(f"模型 {model} 不在此範本選項內")
            cfg["cloud_translate_model"] = model
        if endpoint:
            endpoints = tpl.get("endpoints") or [tpl["endpoint"]]
            if _normalize_endpoint(endpoint) not in endpoints:
                raise ValueError("端點不在此範本選項內")
            if _normalize_endpoint(endpoint) != cfg["cloud_endpoint"]:
                cfg["cloud_key"] = ""  # 換節點金鑰不互通，不送舊金鑰
            cfg["cloud_endpoint"] = _normalize_endpoint(endpoint)
        cfg["fallback_order"] = "cloud_first" if existing else "cloud_only"
    else:
        if cfg.get("cloud_provider") == template_id:
            cfg["cloud_provider"] = "custom"
        cfg["cloud_endpoint"] = ""
        cfg["cloud_translate_model"] = ""
        cfg["cloud_vision_model"] = ""
        cfg["cloud_stt_model"] = ""
        cfg["fallback_order"] = "local_first" if existing else "local_only"
    return normalize_config(cfg)

def verify_saved_config(expected):
    """寫入後讀回驗證：比對磁碟上的設定與預期（金鑰只比是否已設定）。
    回 (全部一致, 讀回的設定, 不一致欄位清單)。"""
    disk = load_config()
    expected = normalize_config(expected)
    bad = []
    for k, v in expected.items():
        if k in SECRET_KEYS:
            if bool(disk.get(k)) != bool(v):
                bad.append(k)
        elif disk.get(k) != v:
            bad.append(k)
    return not bad, disk, bad

# ---------- 資料庫 ----------
def db():
    DATA.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DATA / "app.db")
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, ts REAL, kind TEXT, query TEXT, url TEXT, title TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS cues(id INTEGER PRIMARY KEY, session TEXT, start REAL, end REAL, source TEXT, translated TEXT)")
    con.commit()
    return con

def add_history(kind, query="", url="", title=""):
    con = db(); con.execute("INSERT INTO history(ts,kind,query,url,title) VALUES(?,?,?,?,?)",
                             (time.time(), kind, query, url, title)); con.commit(); con.close()

# ---------- URL / 平台 ----------
def valid_url(u):
    try:
        p = urllib.parse.urlparse(u)
        return p.scheme in ("http", "https") and bool(p.netloc)
    except Exception:
        return False

def detect_platform(u):
    host = urllib.parse.urlparse(u).netloc.lower()
    if "youtube.com" in host or "youtu.be" in host: return "youtube"
    if "twitch.tv" in host: return "twitch"
    if "bilibili.com" in host or host.endswith("b23.tv"): return "bilibili"
    if u.lower().split("?")[0].endswith(".m3u8"): return "hls"
    return "other"

def youtube_id(u):
    p = urllib.parse.urlparse(u)
    if "youtu.be" in p.netloc:
        return p.path.strip("/").split("/")[0] or None
    q = urllib.parse.parse_qs(p.query)
    if q.get("v"): return q["v"][0]
    m = re.search(r"/(?:live|embed|shorts)/([A-Za-z0-9_-]{6,})", p.path)
    return m.group(1) if m else None

def embed_url(u, parent_host="localhost", parent_origin=None, target_lang="zh-TW"):
    plat = detect_platform(u)
    if plat == "youtube":
        vid = youtube_id(u)
        if not vid: return None
        # YouTube 2025-10 起嵌入強制以 HTTP Referer 識別嵌入方（錯誤 153）。
        # 本地網頁由瀏覽器送出 Referer（iframe 設 referrerpolicy），origin 參數
        # 帶實際頁面 origin（http://127.0.0.1:8772 或區網 IP）盡力符合規範；
        # localhost/區網 origin 是否被 YouTube 接受依其政策，不保證，介面會誠實標示。
        origin = parent_origin or f"http://{parent_host}"
        cc = "zh-TW" if target_lang == "zh-TW" else (target_lang or "zh-TW")
        q = urllib.parse.urlencode({"autoplay": 1, "rel": 0, "playsinline": 1,
                                    "origin": origin, "enablejsapi": 1,
                                    "cc_load_policy": 1, "hl": cc, "cc_lang_pref": cc})
        return f"https://www.youtube.com/embed/{vid}?{q}"
    if plat == "twitch":
        ch = urllib.parse.urlparse(u).path.strip("/").split("/")[0]
        return f"https://player.twitch.tv/?channel={urllib.parse.quote(ch)}&parent={parent_host}&autoplay=true" if ch else None
    if plat == "bilibili":
        try:
            return resolve_bilibili(u, enrich=False)["embed"]
        except Exception:
            return None
    return None

# ---------- 字幕格式 ----------
def _ts_to_sec(s):
    s = s.strip().replace(",", ".")
    parts = s.split(":")
    try:
        if len(parts) == 3: return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
        if len(parts) == 2: return int(parts[0]) * 60 + float(parts[1])
    except ValueError:
        return 0.0
    return 0.0

def _sec_to_ts(sec, comma=True):
    sec = max(0.0, float(sec)); h = int(sec // 3600); m = int(sec % 3600 // 60); s = sec % 60
    sep = "," if comma else "."
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", sep)

def parse_srt(text):
    cues = []
    blocks = re.split(r"\n\s*\n", (text or "").replace("\r\n", "\n").strip())
    for b in blocks:
        lines = [l for l in b.split("\n") if l.strip()]
        if not lines: continue
        if lines[0].strip().isdigit(): lines = lines[1:]
        if lines and lines[0].strip().upper() == "WEBVTT": lines = lines[1:]
        if not lines or "-->" not in lines[0]: continue
        a, _, bb = lines[0].partition("-->")
        cues.append({"start": _ts_to_sec(a), "end": _ts_to_sec(bb.split()[0]),
                     "source": "\n".join(lines[1:]).strip(), "translated": ""})
    return cues

def format_srt(cues, bilingual=True):
    out = []
    for i, c in enumerate(cues, 1):
        full = c.get("translated_full") or c.get("translated") or ""
        text = full or c.get("source", "")
        if bilingual and full and c.get("source") and full != c["source"]:
            text = full + "\n" + c["source"]
        out.append(f"{i}\n{_sec_to_ts(c['start'])} --> {_sec_to_ts(c['end'])}\n{text}\n")
    return "\n".join(out)

def format_vtt(cues, bilingual=True):
    body = format_srt(cues, bilingual).replace(",", ".")
    # 移除序號行
    lines = [l for l in body.split("\n") if not l.strip().isdigit()]
    return "WEBVTT\n\n" + "\n".join(lines)

# ---------- 音訊切塊 / VAD ----------
def wav_rms(data):
    try:
        with wave.open(io.BytesIO(data)) as w:
            frames = w.readframes(w.getnframes()); width = w.getsampwidth()
    except Exception:
        return 0.0
    if not frames: return 0.0
    if width == 2:
        n = len(frames) // 2
        vals = struct.unpack("<" + "h" * n, frames[: n * 2])
        return math.sqrt(sum(v * v for v in vals) / max(1, n)) / 32768.0
    return 0.0

def should_transcribe(data, threshold=0.008):
    return wav_rms(data) >= threshold

def wav_speech_stats(data, threshold=0.008, frame_ms=20):
    """量測 wav 的語音活動：回 {rms, peak, duration_s, speech_s,
    speech_ratio}。整塊 RMS 會被短暫雜訊/點擊聲灌過門檻，改以
    20ms 幀逐幀判定語音秒數，無聲/錯誤頁音訊 speech_s≈0。"""
    out = {"rms": 0.0, "peak": 0.0, "duration_s": 0.0,
           "speech_s": 0.0, "speech_ratio": 0.0}
    try:
        with wave.open(io.BytesIO(data)) as w:
            rate, width, ch = w.getframerate(), w.getsampwidth(), w.getnchannels()
            frames = w.readframes(w.getnframes())
    except Exception:
        return out
    if width != 2 or not frames or not rate:
        return out
    n = len(frames) // 2
    vals = struct.unpack("<" + "h" * n, frames[: n * 2])
    if ch > 1:  # 混音單聲道
        vals = tuple(sum(vals[i:i + ch]) / ch
                     for i in range(0, n - ch + 1, ch))
    if not vals:
        return out
    out["rms"] = math.sqrt(sum(v * v for v in vals) / len(vals)) / 32768.0
    out["peak"] = max(abs(v) for v in vals) / 32768.0
    out["duration_s"] = len(vals) / float(rate)
    step = max(1, int(rate * frame_ms / 1000))
    speech = 0
    for i in range(0, len(vals), step):
        seg = vals[i:i + step]
        fr = math.sqrt(sum(v * v for v in seg) / len(seg)) / 32768.0
        if fr >= threshold:
            speech += len(seg)
    out["speech_s"] = speech / float(rate)
    out["speech_ratio"] = out["speech_s"] / out["duration_s"] \
        if out["duration_s"] else 0.0
    return out

# 語音活動下限：低於此秒數視為無聲/錯誤頁，不送辨識（防幻覺字幕）
MIN_SPEECH_SECONDS = 0.35

def chunk_has_speech(stats):
    return (stats or {}).get("speech_s", 0) >= MIN_SPEECH_SECONDS

def filter_asr_segments(segs):
    """丟棄低信心辨識段（Whisper 慣用門檻：no_speech_prob>0.6 且
    avg_logprob<-1.0）。無信心欄位的引擎段落原樣保留。回 (保留, 丟棄數)。"""
    kept, dropped = [], 0
    for sg in segs or []:
        nsp, alp = sg.get("no_speech_prob"), sg.get("avg_logprob")
        if nsp is not None and alp is not None \
                and nsp > 0.6 and alp < -1.0:
            dropped += 1
            continue
        kept.append(sg)
    return kept, dropped

def chunk_plan(duration, chunk=5.0, overlap=0.5):
    """回傳 (start,end) 切塊計畫；含重疊避免切斷句子。"""
    plan, t = [], 0.0
    step = max(0.5, chunk - overlap)
    while t < duration:
        plan.append((round(t, 3), round(min(duration, t + chunk), 3)))
        t += step
    return plan

# ---------- 搜尋解析 ----------
def _runs_text(obj):
    if isinstance(obj, dict):
        if "runs" in obj: return "".join(r.get("text", "") for r in obj["runs"])
        if "simpleText" in obj: return obj["simpleText"]
    return ""

def parse_youtube_html(html):
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", html or "", re.S)
    if not m:
        m = re.search(r'ytInitialData"\s*:\s*(\{.*?\})\s*,\s*"', html or "", re.S)
    if not m: return []
    try:
        data = json.loads(m.group(1))
    except Exception:
        return []
    results, seen = [], set()
    def walk(o):
        if isinstance(o, dict):
            v = o.get("videoRenderer")
            if isinstance(v, dict) and v.get("videoId") and v["videoId"] not in seen:
                seen.add(v["videoId"])
                badges = [b.get("metadataBadgeRenderer", {}).get("label", "") for b in v.get("badges", [])]
                live = any("LIVE" in (b or "").upper() for b in badges) or \
                    bool(v.get("thumbnailOverlays") and "LIVE" in json.dumps(v["thumbnailOverlays"]).upper())
                thumbs = v.get("thumbnail", {}).get("thumbnails", [])
                viewers = _runs_text(v.get("viewCountText", {}))
                published = _runs_text(v.get("publishedTimeText", {}))
                length = _runs_text(v.get("lengthText", {}))
                if "正在收看" in viewers or "watching" in viewers.lower():
                    live = True
                meta_parts = (["🔴直播中"] if live else []) + \
                    [x for x in (viewers, published, "" if live else length) if x]
                results.append({
                    "platform": "youtube", "id": v["videoId"],
                    "title": _runs_text(v.get("title", {})) or "（無標題）",
                    "channel": _runs_text(v.get("ownerText", {})) or _runs_text(v.get("longBylineText", {})),
                    "description": _runs_text(v.get("descriptionSnippet", {}))[:200],
                    "live": live, "viewers": viewers,
                    "published": published, "length": length,
                    "meta": "・".join(meta_parts),
                    "viewers_count": parse_view_count(viewers),
                    "age_minutes": -1 if live else parse_age_minutes(published),
                    "thumbnail": thumbs[-1]["url"] if thumbs else "",
                    "url": f"https://www.youtube.com/watch?v={v['videoId']}",
                })
            for x in o.values(): walk(x)
        elif isinstance(o, list):
            for x in o: walk(x)
    walk(data)
    return results

def parse_twitch_html(html):
    results, seen = [], set()
    # 渲染後 DOM：頻道連結 + 鄰近標題文字（盡力解析，解析不到就回空，不假造）
    for m in re.finditer(r'href="/([A-Za-z0-9_]{3,25})"[^>]*>(.*?)</a>', html or "", re.S):
        ch, inner = m.group(1), re.sub(r"<[^>]+>", " ", m.group(2))
        inner = re.sub(r"\s+", " ", inner).strip()
        if ch.lower() in ("directory", "videos", "search", "settings", "login", "signup", "p", "turbo", "jobs") or ch in seen:
            continue
        if not inner: continue
        seen.add(ch)
        results.append({"platform": "twitch", "id": ch, "title": inner[:120], "channel": ch,
                        "live": True, "viewers": "", "thumbnail": "",
                        "url": f"https://www.twitch.tv/{ch}"})
        if len(results) >= 30: break
    return results

def parse_view_count(text):
    """「6,910 人正在收看」「觀看次數：466,899次」「1.2萬」「3.4M」→ 數字，未知 -1。"""
    t = (text or "").replace(",", "").replace("，", "")
    m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*([萬万億亿KMBkmb]?)", t)
    if not m:
        return -1
    v = float(m.group(1)); unit = m.group(2)
    mult = {"萬": 10000, "万": 10000, "億": 100000000, "亿": 100000000}.get(unit)
    if mult:
        v *= mult
    elif unit.upper() == "K":
        v *= 1000
    elif unit.upper() == "M":
        v *= 1000000
    elif unit.upper() == "B":
        v *= 1000000000
    return int(v)

def parse_age_minutes(text):
    """「4 小時前」「5 天前」「3 個月前」→ 約略分鐘，未知 -1。"""
    t = (text or "").lower()
    m = re.search(r"([0-9]+)\s*(分鐘|分|小時|天|週|星期|個月|月|年|minute|hour|day|week|month|year)", t)
    if not m:
        return -1
    n, unit = int(m.group(1)), m.group(2)
    if unit.startswith("分") or unit.startswith("minute"):
        return n
    if unit.startswith("小時") or unit.startswith("hour"):
        return n * 60
    if unit.startswith("天") or unit.startswith("day"):
        return n * 1440
    if unit.startswith(("週", "星期", "week")):
        return n * 10080
    if "月" in unit or unit.startswith("month"):
        return n * 43200
    return n * 525600

def youtube_search_sp(live_only, sort):
    """YouTube 搜尋篩選/排序 sp 參數（與 Android v1.6.13 同值，真連線驗證過）：
    EgJAAQ== 只看直播；CAM= 觀看次數排序；最新改客戶端依發布時間排序。"""
    if live_only:
        return "EgJAAQ=="
    if sort == "views":
        return "CAM="
    return ""

def sort_search_results(results, sort):
    """客戶端排序：views 收看/觀看多→少；date 最新（直播優先）；relevance 保持伺服器順序。"""
    if sort == "views":
        return sorted(results, key=lambda r: -(r.get("viewers_count") or -1))
    if sort == "date":
        return sorted(results, key=lambda r: (0 if r.get("live") else 1,
                                              r.get("age_minutes") if (r.get("age_minutes") or -1) >= 0 else 10 ** 12))
    return list(results)

def parse_youtube_search_data(data):
    """從 ytInitialData / Innertube search 回應收集 videoRenderer 與下一頁 continuation。"""
    results, seen, continuation = [], set(), ""
    def walk(o):
        nonlocal continuation
        if isinstance(o, dict):
            v = o.get("videoRenderer")
            if isinstance(v, dict) and v.get("videoId") and v["videoId"] not in seen:
                seen.add(v["videoId"])
                badges = [b.get("metadataBadgeRenderer", {}).get("label", "") for b in v.get("badges", [])]
                live = any("LIVE" in (b or "").upper() for b in badges) or \
                    bool(v.get("thumbnailOverlays") and "LIVE" in json.dumps(v["thumbnailOverlays"]).upper())
                thumbs = v.get("thumbnail", {}).get("thumbnails", [])
                viewers = _runs_text(v.get("viewCountText", {}))
                published = _runs_text(v.get("publishedTimeText", {}))
                length = _runs_text(v.get("lengthText", {}))
                if "正在收看" in viewers or "watching" in viewers.lower():
                    live = True
                meta_parts = (["🔴直播中"] if live else []) + \
                    [x for x in (viewers, published, "" if live else length) if x]
                results.append({
                    "platform": "youtube", "id": v["videoId"],
                    "title": _runs_text(v.get("title", {})) or "（無標題）",
                    "channel": _runs_text(v.get("ownerText", {})) or _runs_text(v.get("longBylineText", {})),
                    "live": live, "viewers": viewers, "published": published,
                    "length": length, "meta": "・".join(meta_parts),
                    "viewers_count": parse_view_count(viewers),
                    "age_minutes": -1 if live else parse_age_minutes(published),
                    "thumbnail": thumbs[-1]["url"] if thumbs else "",
                    "url": f"https://www.youtube.com/watch?v={v['videoId']}",
                })
            cir = o.get("continuationItemRenderer")
            if isinstance(cir, dict) and not continuation:
                token = (((cir.get("continuationEndpoint") or {}).get("continuationCommand") or {})
                         .get("token") or "")
                if token:
                    continuation = token
            for x in o.values():
                walk(x)
        elif isinstance(o, list):
            for x in o:
                walk(x)
    walk(data or {})
    return {"results": results, "continuation": continuation}

def parse_youtube_search_page(html):
    """搜尋結果頁：結果＋下一頁 continuation＋Innertube 金鑰/版本（下一頁用）。"""
    data = _extract_js_json(html or "", "var ytInitialData")
    page = parse_youtube_search_data(data) if data else {"results": [], "continuation": ""}
    key_m = re.search(r'"INNERTUBE_API_KEY":"([^"]+)"', html or "")
    ver_m = re.search(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"', html or "")
    page["api_key"] = key_m.group(1) if key_m else ""
    page["client_version"] = ver_m.group(1) if ver_m else "2.20240601.00.00"
    return page

# ---------- 元件偵測 ----------
def find_tool(name):
    local = TOOLS / (name + (".exe" if os.name == "nt" else ""))
    if local.exists(): return str(local)
    return shutil.which(name)

def find_browser():
    cands = []
    if os.name == "nt":
        for root in [os.environ.get("ProgramFiles", r"C:\Program Files"),
                     os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                     os.environ.get("LOCALAPPDATA", "")]:
            if root:
                cands += [Path(root) / "Microsoft/Edge/Application/msedge.exe",
                          Path(root) / "Google/Chrome/Application/chrome.exe"]
    else:
        for n in ("microsoft-edge", "google-chrome", "chromium", "chromium-browser"):
            p = shutil.which(n)
            if p: cands.append(Path(p))
    for c in cands:
        if c and Path(c).exists(): return str(c)
    return None

def tool_version(path, args=("--version",)):
    if not path: return None
    try:
        r = subprocess.run([path, *args], capture_output=True, text=True, timeout=10)
        line = (r.stdout or r.stderr or "").strip().split("\n")[0]
        return line[:120] or None
    except Exception:
        return None

def components_status(cfg=None):
    cfg = cfg or load_config()
    yt, ff, br = find_tool("yt-dlp"), find_tool("ffmpeg"), find_browser()
    try:
        import faster_whisper  # noqa
        fw = True
    except Exception:
        fw = False
    return {
        "yt_dlp": {"found": bool(yt), "path": yt, "version": tool_version(yt)},
        "ffmpeg": ffmpeg_status(ff),
        "browser": {"found": bool(br), "path": br,
                    "name": "Edge" if br and "edge" in br.lower() else ("Chrome/Chromium" if br else None)},
        "faster_whisper": {"found": fw},
        "whisper_cpp": {"found": bool(cfg.get("whisper_cpp_path") and Path(cfg["whisper_cpp_path"]).exists())},
        "stt_provider": cfg.get("stt_provider"), "translate_provider": cfg.get("translate_provider"),
        "cdp_endpoint": cfg.get("cdp_endpoint") or "", "breeze": breeze_status(),
        "sherpa_onnx": {"found": sherpa_model_status("sensevoice-int8")["runtime_installed"],
                        "models": {m["id"]: sherpa_model_status(m["id"])
                                   for m in MODEL_CATALOG if m["provider"] == "sherpa-onnx"}},
        "model_catalog": model_catalog_status(cfg),
        "hardware": hardware_profile(cfg), "vulkan": vulkan_probe(cfg),
        "tesseract": tesseract_status(cfg),
        "cloud": {"configured": cloud_configured(cfg),
                  "provider": cfg.get("cloud_provider") or "custom",
                  "endpoint": cfg.get("cloud_endpoint") or "",
                  "model": cloud_model_for(cfg, "translate"),
                  "translate_model": cloud_model_for(cfg, "translate"),
                  "vision_model": cloud_model_for(cfg, "vision"),
                  "stt_model": cloud_model_for(cfg, "stt")},
        "local_models": models_inventory(cfg),
        "engines": engine_overview(cfg),
        "platform": sys.platform,
    }

# v1.4.2：ffmpeg 改用 LGPL 建置（舊版 gyan.dev essentials 為 GPLv3）。
# FFmpeg-Builds（原 BtbN）win64-lgpl-shared：--enable-version3 --enable-shared，
# 無 --enable-gpl / --enable-nonfree，libx264/libx265/libfdk-aac 皆 disable，
# 授權 LGPL-3.0-or-later；含 HLS/HTTPS、AAC/Opus/MP3/Vorbis 解碼、segment/wav。
# ffmpeg 是外部元件：安裝包不包含，使用者按下才下載，本程式以子程序呼叫、不連結。
FFMPEG_BUILD = {
    "url": "https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/latest/"
           "ffmpeg-n9.1-latest-win64-lgpl-shared-9.1.zip",
    "archive": "ffmpeg-n9.1-latest-win64-lgpl-shared-9.1.zip",
    "variant": "Windows x86_64 LGPL shared（FFmpeg 9.1）",
    "license": "LGPL-3.0-or-later",
    "approx_label": "約 79 MB",
    "source_url": "https://ffmpeg.org/download.html",
    "build_source_url": "https://github.com/FFmpeg-Builds/FFmpeg-Builds",
    "license_file": "ffmpeg-LICENSE.txt",
    "build_info_file": "ffmpeg-BUILD-INFO.txt",
}
DOWNLOADS = {
    "yt-dlp": {"url": "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe",
               "file": "yt-dlp.exe", "label": "yt-dlp（官方 GitHub release，Unlicense）"},
    "ffmpeg": {"url": FFMPEG_BUILD["url"], "file": "ffmpeg.zip",
               "label": "ffmpeg LGPL 建置（FFmpeg-Builds，LGPL-3.0-or-later）"},
}

def classify_ffmpeg_version_output(text):
    """由 `ffmpeg -version` 全文判斷建置授權：lgpl / gpl / nonfree / unknown。"""
    t = text or ""
    if "--enable-nonfree" in t:
        return "nonfree"
    if "--enable-gpl" in t or "essentials_build" in t or "gyan.dev" in t:
        return "gpl"
    if "configuration:" in t:
        return "lgpl"
    return "unknown"

def ffmpeg_status(path=None):
    """ffmpeg 元件狀態＋授權判定；舊 GPL 版只提示重新下載，不自動刪檔。"""
    path = path if path is not None else find_tool("ffmpeg")
    lic = TOOLS / FFMPEG_BUILD["license_file"]
    info = TOOLS / FFMPEG_BUILD["build_info_file"]
    out = {"found": bool(path), "path": path, "version": None,
           "license_kind": "missing" if not path else "unknown",
           "license_file": str(lic), "license_file_exists": lic.exists(),
           "build_info_exists": info.exists(),
           "needs_redownload": False, "notice": ""}
    if not path:
        out["notice"] = ("尚未下載。ffmpeg 是外部元件、安裝包不包含；按下載後才會從 "
                         "FFmpeg-Builds 下載 LGPL 建置（" + FFMPEG_BUILD["approx_label"] +
                         "），授權檔保留在 tools/" + FFMPEG_BUILD["license_file"] + "。")
        return out
    full = ""
    try:
        r = subprocess.run([path, "-version"], capture_output=True, text=True, timeout=10)
        full = (r.stdout or "") + (r.stderr or "")
    except Exception:
        pass
    out["version"] = (full.strip().split("\n")[0][:120] or None) if full.strip() else None
    kind = classify_ffmpeg_version_output(full)
    out["license_kind"] = kind
    if kind in ("gpl", "nonfree"):
        out["needs_redownload"] = True
        label = "GPL" if kind == "gpl" else "nonfree（不可再散布）"
        out["notice"] = (f"偵測到目前 ffmpeg 是 {label} 建置（舊版下載來源）。"
                         "請按「下載 ffmpeg（LGPL）」重新下載 LGPL 版覆蓋；"
                         "本程式不會自動刪除你的檔案，舊檔在你按下載前保持原樣。")
    elif kind == "lgpl" and lic.exists():
        out["notice"] = ("LGPL 建置，授權檔保留在 tools/" + FFMPEG_BUILD["license_file"] +
                         "；原始碼見 ffmpeg.org 與 FFmpeg-Builds 建置來源。")
    elif kind == "lgpl":
        out["notice"] = ("configuration 未含 --enable-gpl/--enable-nonfree（LGPL 方向）；"
                         "若為自備版本，請自行保留該建置的授權檔，"
                         "或按下載取得 LGPL 版與授權檔。")
    else:
        out["notice"] = ("無法由版本輸出判定授權建置；建議按「下載 ffmpeg（LGPL）」"
                         "取得 LGPL 版與授權檔（不會自動刪除現有檔案）。")
    return out

def extract_ffmpeg_archive(zip_path, tools_dir=None):
    """解出 LGPL shared 建置的 bin 執行檔/DLL，並保留 LICENSE 與建置資訊。

    只取 bin/ 下的 .exe/.dll（shared 版需要 DLL 與 exe 同目錄）與根目錄
    LICENSE.txt（存為 tools/ffmpeg-LICENSE.txt）；不解壓 doc/include/lib。
    缺 ffmpeg.exe 或 LICENSE 時直接報錯、不寫入半成品。
    """
    tools_dir = Path(tools_dir) if tools_dir else TOOLS
    tools_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        bin_files = [n for n in names
                     if "/bin/" in n.replace("\\", "/")
                     and Path(n).suffix.lower() in (".exe", ".dll")
                     and Path(n).name.lower() != "ffplay.exe"]
        lic_names = [n for n in names if Path(n).name.upper() in ("LICENSE.TXT", "LICENSE")]
        if not any(Path(n).name.lower() == "ffmpeg.exe" for n in bin_files):
            raise RuntimeError("下載的壓縮檔裡找不到 bin/ffmpeg.exe，已停止，未覆蓋現有檔案")
        if not lic_names:
            raise RuntimeError("下載的壓縮檔裡找不到 LICENSE，已停止，未覆蓋現有檔案")
        extracted = []
        for name in bin_files:
            out = tools_dir / Path(name).name
            out.write_bytes(z.read(name))
            extracted.append(out.name)
        lic_out = tools_dir / FFMPEG_BUILD["license_file"]
        lic_out.write_bytes(z.read(lic_names[0]))
    info_out = tools_dir / FFMPEG_BUILD["build_info_file"]
    info_out.write_text(
        "ffmpeg 外部元件建置資訊（愛翻譯本地版下載時記錄）\n"
        f"建置：{FFMPEG_BUILD['variant']}\n"
        f"壓縮檔：{FFMPEG_BUILD['archive']}\n"
        f"下載來源：{FFMPEG_BUILD['url']}\n"
        f"授權：{FFMPEG_BUILD['license']}（授權全文見同目錄 {FFMPEG_BUILD['license_file']}）\n"
        f"FFmpeg 原始碼：{FFMPEG_BUILD['source_url']}\n"
        f"建置腳本來源：{FFMPEG_BUILD['build_source_url']}\n"
        "說明：ffmpeg 不包含在本安裝包內，由使用者在元件頁觸發下載；"
        "本程式以子程序呼叫 ffmpeg.exe，不連結其函式庫。\n"
        f"解出檔案：{', '.join(sorted(extracted))}\n",
        encoding="utf-8")
    return {"extracted": sorted(extracted), "license_file": str(lic_out),
            "build_info_file": str(info_out)}
_dl_state = {"running": False, "tool": None, "progress": 0, "message": "", "error": ""}

# ---------- Breeze-ASR-25（聯發科，台灣華語）----------
# 原始模型：MediaTek-Research/Breeze-ASR-25（Whisper large-v2 微調，Apache-2.0，
# 台灣華語輸出繁體＋英文＋中英混雜；日文等其他語言不在優化/驗證範圍）。
# 本地版用 faster-whisper/CTranslate2 路線：CT2 轉換版為社群 shdennlin 製作
# （ct2-transformers-converter 自官方 transformers 格式轉換，來源與授權在 UI 明示），
# int8_float16 約 1.5GB，GPU/CPU 皆可（compute_type=default 由 CT2 依裝置選）。
# whisper.cpp ggml 版（q5_k 約 1.1GB）亦存在，但需使用者自備 whisper.cpp 執行檔，
# 整合不如 faster-whisper 乾淨，故預設選項採 CT2 路線。
BREEZE = {
    "name": "Breeze-ASR-25（台灣華語，聯發科）",
    "model_label": "Breeze-ASR-25 CT2 int8_float16",
    "repo": "shdennlin/breeze-asr-25-ct2",
    "upstream": "MediaTek-Research/Breeze-ASR-25",
    "license": "Apache-2.0",
    "approx_bytes": 1_560_000_000,
    "size_label": "約 1.5 GB",
    "files": ["model.bin", "config.json", "vocabulary.json",
              "tokenizer.json", "preprocessor_config.json"],
    "subdir": "int8_float16",
    "note": "台灣華語＋英文最佳、輸出繁體；日文等其他語言不建議，請切回一般 Whisper 模型。"
            "large 模型 CPU 可能跟不上直播，建議有 NVIDIA 獨顯 GPU，或接受較高延遲/跳塊。",
}
MODELS = BASE / "models"
def breeze_dir():
    return MODELS / "breeze-asr-25-ct2-int8_float16"
def breeze_file_url(fname):
    return (f"https://huggingface.co/{BREEZE['repo']}/resolve/main/"
            f"{BREEZE['subdir']}/{fname}")
def breeze_status():
    d = breeze_dir()
    files = {}
    total = 0
    for f in BREEZE["files"]:
        fp = d / f
        sz = fp.stat().st_size if fp.exists() else 0
        files[f] = sz; total += sz
    # model.bin 完整約 1.55GB；門檻 500MB 排除下載中斷的半成品被誤判就緒
    downloaded = all(files[f] > 0 for f in BREEZE["files"]) and files["model.bin"] > 500_000_000
    return {"downloaded": downloaded, "path": str(d), "bytes": total,
            "files": files, "name": BREEZE["name"], "model_label": BREEZE["model_label"],
            "repo": BREEZE["repo"], "upstream": BREEZE["upstream"],
            "license": BREEZE["license"], "size_label": BREEZE["size_label"],
            "approx_bytes": BREEZE["approx_bytes"], "note": BREEZE["note"],
            "download": dict(_breeze_dl_state)}
_breeze_dl_state = {"running": False, "progress": 0, "message": "", "error": ""}
def apply_breeze_config():
    cfg = load_config()
    cfg["stt_provider"] = "breeze-asr"
    cfg["stt_model"] = BREEZE["model_label"]
    save_config(cfg)
    return cfg
def download_breeze():
    if _breeze_dl_state["running"]:
        return False
    def run():
        _breeze_dl_state.update(running=True, progress=0, message="下載 Breeze-ASR-25 模型中…", error="")
        try:
            d = breeze_dir(); d.mkdir(parents=True, exist_ok=True)
            done_total = 0
            for fname in BREEZE["files"]:
                dest = d / fname
                if dest.exists() and dest.stat().st_size > 0 and fname != "model.bin":
                    done_total += dest.stat().st_size; continue
                if fname == "model.bin" and dest.exists() and dest.stat().st_size > 500_000_000:
                    done_total += dest.stat().st_size; continue
                part = d / (fname + ".part")
                req = urllib.request.Request(breeze_file_url(fname),
                        headers={"User-Agent": "AILiveTranslate/" + VERSION})
                with urllib.request.urlopen(req, timeout=300) as r, open(part, "wb") as f:
                    total = int(r.headers.get("Content-Length") or 0); done = 0
                    while True:
                        chunk = r.read(262144)
                        if not chunk: break
                        f.write(chunk); done += len(chunk)
                        est = done_total + done
                        _breeze_dl_state["progress"] = min(99, int(est * 100 / BREEZE["approx_bytes"]))
                        _breeze_dl_state["message"] = (f"下載 {fname}：{est/1e9:.2f} / "
                                                       f"{BREEZE['approx_bytes']/1e9:.2f} GB")
                if total and done < total:
                    raise RuntimeError(f"{fname} 下載不完整（{done}/{total} bytes），請重新下載")
                part.replace(dest)
                done_total += dest.stat().st_size
            if not breeze_status()["downloaded"]:
                raise RuntimeError("下載完成但模型檔不完整，請刪除後重新下載")
            apply_breeze_config()
            _breeze_dl_state.update(progress=100,
                message="完成：Breeze-ASR-25 已下載並自動設為 STT 供應商（來源語言建議選繁體中文或自動）")
        except Exception as e:
            _breeze_dl_state["error"] = f"Breeze-ASR 下載失敗：{e}"
        finally:
            _breeze_dl_state["running"] = False
    threading.Thread(target=run, daemon=True).start()
    return True
def delete_breeze():
    if _breeze_dl_state["running"]:
        return False
    d = breeze_dir()
    if d.exists():
        shutil.rmtree(d)
    for k in [k for k in _fw_model if k.startswith("breeze-asr")]:
        del _fw_model[k]
    return True
def breeze_language_ok(source_lang):
    return source_lang in ("auto", "", None, "zh-TW", "zh-CN", "zh", "en")

# ---------- v1.4.1 本地模型容量管理 ----------
def size_label(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024

def _dir_bytes(p):
    total = 0
    try:
        for root, _dirs, files in os.walk(p):
            for f in files:
                try: total += (Path(root) / f).stat().st_size
                except OSError: pass
    except OSError:
        pass
    return total

def _hf_hub_cache():
    env = os.environ.get("HUGGINGFACE_HUB_CACHE")
    if env: return Path(env)
    home = os.environ.get("HF_HOME")
    if home: return Path(home) / "hub"
    return Path.home() / ".cache" / "huggingface" / "hub"

def models_inventory(cfg=None):
    """盤點本地模型佔用：Breeze（models/）、faster-whisper（HF 快取）、
    models/ 其他資料夾、whisper.cpp 模型檔。標示使用中與未使用刪除建議，不自動刪除。"""
    cfg = cfg or load_config()
    items = []
    provider, model = cfg.get("stt_provider"), (cfg.get("stt_model") or "")
    def add(mid, label, path, nbytes, in_use, deletable, kind):
        items.append({"id": mid, "label": label, "path": str(path), "bytes": int(nbytes),
                      "size_label": size_label(nbytes), "in_use": bool(in_use),
                      "deletable": bool(deletable), "kind": kind,
                      "suggestion": ("目前使用中，保留。" if in_use else
                                     f"目前未使用，可刪除釋放 {size_label(nbytes)}（需要時再重新下載）。"
                                     if deletable else
                                     "目前未使用；這是你自備的路徑，請自行確認後手動刪除。")})
    if MODELS.exists():
        for d in sorted(p for p in MODELS.iterdir() if p.is_dir()):
            if d == breeze_dir():
                add("breeze", BREEZE["model_label"], d, _dir_bytes(d),
                    provider == "breeze-asr", True, "breeze")
            else:
                add("models:" + d.name, d.name, d, _dir_bytes(d),
                    provider == "faster-whisper" and model == str(d), True, "local-dir")
    hub = _hf_hub_cache()
    if hub.exists():
        for d in sorted(hub.glob("models--*faster-whisper*")):
            if not d.is_dir(): continue
            name = d.name.split("faster-whisper-")[-1] if "faster-whisper-" in d.name else d.name
            add("hf:" + d.name, f"faster-whisper {name}", d, _dir_bytes(d),
                provider == "faster-whisper" and model == name, True, "faster-whisper")
    wpath = (cfg.get("whisper_model_path") or "").strip()
    if wpath and Path(wpath).exists():
        add("whisper-cpp-model", "whisper.cpp 模型檔（" + Path(wpath).name + "）", wpath,
            Path(wpath).stat().st_size, provider == "whisper-cpp",
            Path(wpath).resolve().is_relative_to(MODELS.resolve()) if MODELS.exists() else False,
            "whisper-cpp")
    total = sum(i["bytes"] for i in items)
    unused = sum(i["bytes"] for i in items if not i["in_use"] and i["deletable"])
    try:
        free = shutil.disk_usage(BASE).free
    except OSError:
        free = None
    return {"items": items, "total_bytes": total, "total_label": size_label(total),
            "unused_deletable_bytes": unused, "unused_deletable_label": size_label(unused),
            "disk_free_bytes": free, "disk_free_label": size_label(free) if free is not None else "",
            "note": "只盤點本程式 models/、faster-whisper 的 Hugging Face 快取與你填的 whisper.cpp 模型檔；"
                    "刪除前請確認未使用，需要時可重新下載。"}

def delete_local_model(model_id, cfg=None):
    """刪除未使用的本地模型。只允許 models/ 與 HF 快取內的 faster-whisper 資料夾，
    使用中的模型拒絕刪除；任意路徑一律不接受（防誤刪）。"""
    cfg = cfg or load_config()
    inv = {i["id"]: i for i in models_inventory(cfg)["items"]}
    item = inv.get(model_id)
    if not item:
        raise ValueError("找不到這個模型（可能已刪除），請重新整理容量清單")
    if item["in_use"]:
        raise ValueError(f"「{item['label']}」目前使用中，不能刪除；請先在設定切換 STT 供應商/模型再刪")
    if not item["deletable"]:
        raise ValueError(f"「{item['label']}」是你自備的路徑，本程式不代刪，請自行確認後手動刪除：{item['path']}")
    target = Path(item["path"]).resolve()
    roots = [MODELS.resolve(), _hf_hub_cache().resolve()]
    if not any(target.is_relative_to(r) and target != r for r in roots):
        raise ValueError("模型路徑不在可管理範圍內，拒絕刪除")
    if model_id == "breeze":
        if not delete_breeze():
            raise ValueError("模型下載進行中，無法刪除")
    elif target.is_dir():
        shutil.rmtree(target)
    elif target.exists():
        target.unlink()
    for k in [k for k in _fw_model if item["label"].split()[-1] in k or k.startswith("breeze-asr")]:
        del _fw_model[k]
    return {"deleted": item["label"], "freed_label": item["size_label"],
            "note": f"已刪除「{item['label']}」，釋放約 {item['size_label']}。需要時可重新下載。"}

def download_component(tool):
    if tool not in DOWNLOADS or _dl_state["running"]:
        return False
    def run():
        _dl_state.update(running=True, tool=tool, progress=0, message="下載中…", error="")
        try:
            TOOLS.mkdir(parents=True, exist_ok=True)
            info = DOWNLOADS[tool]; dest = TOOLS / info["file"]
            req = urllib.request.Request(info["url"], headers={"User-Agent": "AILiveTranslate/" + VERSION})
            with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
                total = int(r.headers.get("Content-Length") or 0); done = 0
                while True:
                    chunk = r.read(65536)
                    if not chunk: break
                    f.write(chunk); done += len(chunk)
                    _dl_state["progress"] = int(done * 100 / total) if total else 0
            if tool == "ffmpeg":
                _dl_state["message"] = "解壓縮 ffmpeg（LGPL，保留授權檔）…"
                extract_ffmpeg_archive(dest, TOOLS)
                dest.unlink(missing_ok=True)
            exe = TOOLS / (tool + ".exe")
            ver = tool_version(str(exe), ("-version",) if tool == "ffmpeg" else ("--version",))
            if not ver:
                raise RuntimeError("下載完成但無法執行驗證，請確認防毒軟體未攔截")
            if tool == "ffmpeg":
                st = ffmpeg_status(str(exe))
                if st["license_kind"] != "lgpl" or not st["license_file_exists"]:
                    raise RuntimeError(
                        "下載的 ffmpeg 授權驗證未通過（判定：" + st["license_kind"] +
                        "），未當作完成；請勿使用此檔，稍後重試或回報")
                _dl_state.update(progress=100, message=(
                    f"完成：{ver}（LGPL 建置，授權檔保留在 tools/"
                    + FFMPEG_BUILD["license_file"] + "）"))
            else:
                _dl_state.update(progress=100, message=f"完成：{ver}")
        except Exception as e:
            _dl_state["error"] = f"下載失敗：{e}"
        finally:
            _dl_state["running"] = False
    threading.Thread(target=run, daemon=True).start()
    return True

# ---------- 無頭瀏覽器（Edge/Chrome dump-dom + 自備 CDP） ----------
def headless_dump_dom(url, wait_ms=9000):
    browser = find_browser()
    if not browser:
        raise RuntimeError("找不到 Edge/Chrome，請安裝 Edge（Windows 內建）或在設定填自備 CDP 端點")
    with tempfile.TemporaryDirectory() as td:
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run",
               "--disable-extensions", f"--user-data-dir={td}",
               f"--virtual-time-budget={wait_ms}", "--dump-dom", url]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if not r.stdout:
        raise RuntimeError("無頭瀏覽器沒有回傳頁面內容：" + (r.stderr or "")[:200])
    return r.stdout

class _WS:
    """最小 WebSocket client（CDP 用，ws:// 明文）。"""
    def __init__(self, url, timeout=20):
        p = urllib.parse.urlparse(url)
        if p.scheme not in ("ws", ""):
            raise RuntimeError("CDP 端點只支援 ws://（本機/區網）")
        self.sock = socket.create_connection((p.hostname or "127.0.0.1", p.port or 9222), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        path = p.path or "/"
        self.sock.sendall((f"GET {path} HTTP/1.1\r\nHost: {p.netloc}\r\nUpgrade: websocket\r\n"
                           f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.sock.recv(4096)
        if b"101" not in buf.split(b"\r\n")[0]:
            raise RuntimeError("CDP WebSocket 握手失敗")
        self.buf = buf.split(b"\r\n\r\n", 1)[1]
        self._id = 0
    def _send(self, text):
        data = text.encode(); mask = os.urandom(4)
        head = bytearray([0x81])
        n = len(data)
        if n < 126: head.append(0x80 | n)
        elif n < 65536: head.append(0x80 | 126); head += struct.pack(">H", n)
        else: head.append(0x80 | 127); head += struct.pack(">Q", n)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(bytes(head) + mask + masked)
    def _recv_exact(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk: raise RuntimeError("CDP 連線中斷")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out
    def _recv_msg(self):
        payload = b""
        while True:
            h = self._recv_exact(2); fin, op = h[0] & 0x80, h[0] & 0x0F
            ln = h[1] & 0x7F
            if ln == 126: ln = struct.unpack(">H", self._recv_exact(2))[0]
            elif ln == 127: ln = struct.unpack(">Q", self._recv_exact(8))[0]
            data = self._recv_exact(ln) if ln else b""
            if op == 9: continue
            payload += data
            if fin: return payload.decode("utf-8", "ignore")
    def call(self, method, params=None, session=None):
        self._id += 1; mid = self._id
        msg = {"id": mid, "method": method, "params": params or {}}
        if session: msg["sessionId"] = session
        self._send(json.dumps(msg))
        while True:
            resp = json.loads(self._recv_msg())
            if resp.get("id") == mid:
                if "error" in resp: raise RuntimeError(str(resp["error"])[:200])
                return resp.get("result", {})

def cdp_fetch_html(endpoint, url, wait_s=8):
    ws = _WS(endpoint)
    try:
        target = ws.call("Target.createTarget", {"url": "about:blank"})
        tid = target["targetId"]
        sess = ws.call("Target.attachToTarget", {"targetId": tid, "flatten": True})["sessionId"]
        ws.call("Page.enable", session=sess)
        ws.call("Page.navigate", {"url": url}, session=sess)
        time.sleep(wait_s)
        r = ws.call("Runtime.evaluate",
                    {"expression": "document.documentElement.outerHTML", "returnByValue": True}, session=sess)
        return r.get("result", {}).get("value", "") or ""
    finally:
        try: ws.sock.close()
        except Exception: pass

# ---------- v1.6.3 Twitch 官方登入（同步 Android v1.6.15） ----------
# 裝置代碼（device code）流程：免 client secret、免 redirect URI，適合
# Windows 本地版——使用者在瀏覽器開 twitch.tv/activate 輸入代碼授權。
# scope 最小只取 user:write:chat（與 Android 共用同一顆 token 語意：
# 官方 Helix 搜尋不需要額外 scope，同一 token 之後也可供登入發言）。
# 不內建共用 Client ID：使用者自建免費應用程式逐步引導填入。
# token 只存本機 data/twitch_auth.json，不進設定匯出、畫面不顯示；
# Windows 以 DPAPI（CryptProtectData，綁目前使用者帳號）加密保存，
# 非 Windows 無 DPAPI 時以權限限制（0600）檔案保存並在狀態明示，不假裝加密。
TWITCH_SCOPE = "user:write:chat"
TWITCH_GQL_CLIENT_ID = "kimne78kx3ncx6brgo4mv6wki5h1ko"  # Twitch 網頁公開識別（非使用者憑證，只讀公開目錄）
_twitch_device_pending = {}  # device_code 只放記憶體，不落盤、不回傳前端

def _dpapi(data: bytes, protect: bool):
    """Windows DPAPI 加/解密；非 Windows 或失敗回 None。"""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        class Blob(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD),
                        ("pbData", ctypes.POINTER(ctypes.c_char))]
        buf = ctypes.create_string_buffer(data, len(data))
        src = Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
        dst = Blob()
        fn = (ctypes.windll.crypt32.CryptProtectData if protect
              else ctypes.windll.crypt32.CryptUnprotectData)
        if not fn(ctypes.byref(src), None, None, None, None, 0, ctypes.byref(dst)):
            return None
        try:
            return ctypes.string_at(dst.pbData, dst.cbData)
        finally:
            ctypes.windll.kernel32.LocalFree(dst.pbData)
    except Exception:
        return None

def twitch_auth_path():
    return DATA / "twitch_auth.json"

def save_twitch_token(resp, client_id, old_refresh="", login=""):
    tok = {"access": resp.get("access_token", ""),
           "refresh": resp.get("refresh_token") or old_refresh or "",
           "expires_at": time.time() + float(resp.get("expires_in") or 0),
           "scope": " ".join(resp.get("scope") or [TWITCH_SCOPE]),
           "client_id": client_id, "login": login}
    DATA.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(tok).encode()
    enc = _dpapi(raw, True)
    if enc is not None:
        payload = {"storage": "dpapi", "data": base64.b64encode(enc).decode()}
    else:
        payload = {"storage": "file", "data": tok}
    p = twitch_auth_path()
    p.write_text(json.dumps(payload), encoding="utf-8")
    try:
        os.chmod(p, 0o600)
    except Exception:
        pass
    return tok

def load_twitch_token():
    p = twitch_auth_path()
    if not p.exists():
        return None
    try:
        payload = json.loads(p.read_text(encoding="utf-8"))
        if payload.get("storage") == "dpapi":
            raw = _dpapi(base64.b64decode(payload["data"]), False)
            return json.loads(raw.decode()) if raw else None
        tok = payload.get("data")
        return tok if isinstance(tok, dict) and tok.get("access") else None
    except Exception:
        return None

def clear_twitch_token():
    try:
        twitch_auth_path().unlink()
    except Exception:
        pass

def twitch_auth_status(cfg):
    """登入狀態（永不含 token 本身）。configured=已填 Client ID。"""
    cid = (cfg.get("twitch_id") or "").strip()
    tok = load_twitch_token()
    logged = bool(tok and cid and tok.get("client_id") == cid)
    storage = ""
    if tok:
        try:
            storage = json.loads(twitch_auth_path().read_text(
                encoding="utf-8")).get("storage", "")
        except Exception:
            storage = ""
    return {"configured": bool(cid), "logged_in": logged,
            "login": (tok or {}).get("login", "") if logged else "",
            "scope": TWITCH_SCOPE,
            "storage": ("Windows DPAPI 加密" if storage == "dpapi"
                        else "本機檔案（權限限制；此系統無 DPAPI）" if storage
                        else ""),
            "note": ("已登入：Twitch 搜尋走官方 Helix 全站搜尋（可分頁）。"
                     if logged else
                     "已填 Client ID、尚未登入：按「登入 Twitch」用裝置代碼授權。"
                     if cid else
                     "尚未設定：免金鑰公開目錄可先用（非全站搜尋）；"
                     "完成官方登入設定後可全站搜尋。")}

def _http_form(url, fields, timeout=30):
    body = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(url, data=body, headers={
        "Content-Type": "application/x-www-form-urlencoded",
        "User-Agent": "AILiveTranslate/" + VERSION})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8", "ignore") or "{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8", "ignore") or "{}")
        except Exception:
            return e.code, {}

def _twitch_auth_error(code, resp):
    msg = (resp or {}).get("message", "")
    if "invalid client" in msg.lower() or code in (400, 401):
        return ("Twitch 拒絕這組 Client ID（" + (msg or f"HTTP {code}") +
                "）。下一步：核對 Client ID 是複製自你自己註冊的應用程式"
                "（約 30 個英數字、不要貼到 Secret），再重新登入。")
    return f"Twitch 登入失敗（HTTP {code} {msg}）。下一步：確認網路後重新登入。"

def twitch_device_start(cfg, client_id=""):
    cid = (client_id or cfg.get("twitch_id") or "").strip()
    if not cid:
        raise RuntimeError("尚未填 Client ID：請先照逐步引導註冊應用程式並貼回 Client ID。")
    code, resp = _http_form("https://id.twitch.tv/oauth2/device",
                            {"client_id": cid, "scopes": TWITCH_SCOPE})
    if code != 200 or not resp.get("device_code"):
        raise RuntimeError(_twitch_auth_error(code, resp))
    _twitch_device_pending.clear()
    _twitch_device_pending.update(
        device_code=resp["device_code"], client_id=cid,
        interval=max(5, int(resp.get("interval") or 5)),
        deadline=time.time() + float(resp.get("expires_in") or 1800))
    return {"user_code": resp.get("user_code", ""),
            "verification_uri": resp.get("verification_uri")
            or "https://www.twitch.tv/activate",
            "expires_in": int(resp.get("expires_in") or 1800),
            "interval": _twitch_device_pending["interval"],
            "scope": TWITCH_SCOPE}

def twitch_device_poll(cfg):
    pend = _twitch_device_pending
    if not pend:
        return {"status": "idle", "error": "沒有進行中的登入：請按「登入 Twitch」重新開始。"}
    if time.time() > pend["deadline"]:
        _twitch_device_pending.clear()
        return {"status": "expired",
                "error": "登入代碼已過期。下一步：按「登入 Twitch」取得新代碼再授權。"}
    code, resp = _http_form(
        "https://id.twitch.tv/oauth2/token",
        {"client_id": pend["client_id"], "device_code": pend["device_code"],
         "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
    if code == 200 and resp.get("access_token"):
        cid = pend["client_id"]
        _twitch_device_pending.clear()
        login = _twitch_fetch_login(cid, resp["access_token"])
        save_twitch_token(resp, cid, login=login)
        return {"status": "done", "login": login,
                "auth": twitch_auth_status({**cfg, "twitch_id": cid})}
    msg = (resp or {}).get("message", "")
    if "authorization_pending" in msg or "slow_down" in msg:
        return {"status": "pending", "interval": pend["interval"]}
    _twitch_device_pending.clear()
    return {"status": "error", "error": _twitch_auth_error(code, resp)}

def _twitch_fetch_login(client_id, access):
    try:
        d = _http_json("https://api.twitch.tv/helix/users", headers={
            "Client-Id": client_id, "Authorization": "Bearer " + access})
        data = d.get("data") or []
        return data[0].get("login", "") if data else ""
    except Exception:
        return ""

def valid_twitch_access_token(cfg):
    """有效 access token（過期自動 refresh）；未登入/Client ID 不符回 None。"""
    cid = (cfg.get("twitch_id") or "").strip()
    tok = load_twitch_token()
    if not tok or not cid or tok.get("client_id") != cid:
        return None
    if float(tok.get("expires_at") or 0) > time.time() + 60:
        return tok.get("access") or None
    if not tok.get("refresh"):
        return None
    code, resp = _http_form("https://id.twitch.tv/oauth2/token",
                            {"client_id": cid, "refresh_token": tok["refresh"],
                             "grant_type": "refresh_token"})
    if code != 200 or not resp.get("access_token"):
        raise RuntimeError("Twitch 登入已失效（refresh 失敗）。"
                           "下一步：到搜尋卡重新登入 Twitch。")
    save_twitch_token(resp, cid, old_refresh=tok["refresh"],
                      login=tok.get("login", ""))
    return resp["access_token"]

def twitch_logout(cfg):
    tok = load_twitch_token()
    cid = (cfg.get("twitch_id") or "").strip()
    if tok and cid and tok.get("access"):
        try:  # 向 Twitch 撤銷（best effort，失敗仍清除本機）
            _http_form("https://id.twitch.tv/oauth2/revoke",
                       {"client_id": cid, "token": tok["access"]}, timeout=10)
        except Exception:
            pass
    clear_twitch_token()
    _twitch_device_pending.clear()
    return twitch_auth_status(cfg)

# ---------- 搜尋三層 ----------
def search_ytdlp(query, platform, live_only, sort):
    yt = find_tool("yt-dlp")
    if not yt: raise RuntimeError("yt-dlp 未安裝")
    if platform == "twitch":
        raise RuntimeError("yt-dlp 不支援 Twitch 關鍵字搜尋")
    q = query + (" live" if live_only else "")
    cmd = [yt, "--dump-json", "--flat-playlist", "--no-warnings", f"ytsearch20:{q}"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    results = []
    for line in r.stdout.splitlines():
        try: v = json.loads(line)
        except Exception: continue
        live = bool(v.get("is_live") or v.get("live_status") == "is_live")
        if live_only and not live and v.get("live_status"):
            continue
        results.append({"platform": "youtube", "id": v.get("id", ""), "title": v.get("title", ""),
                        "channel": v.get("channel") or v.get("uploader", ""), "live": live,
                        "viewers": str(v.get("concurrent_view_count") or v.get("view_count") or ""),
                        "thumbnail": (v.get("thumbnails") or [{}])[-1].get("url", "") if v.get("thumbnails") else "",
                        "url": v.get("url") or f"https://www.youtube.com/watch?v={v.get('id','')}"})
    if not results:
        raise RuntimeError("yt-dlp 沒有回傳結果：" + (r.stderr or "")[:200])
    return results

def search_headless(query, platform, live_only, sort, cfg):
    if platform == "youtube":
        sp = "&sp=EgJAAQ%253D%253D" if live_only else ""
        url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query) + sp
    else:
        url = "https://www.twitch.tv/search?term=" + urllib.parse.quote(query)
    if cfg.get("cdp_endpoint"):
        html = cdp_fetch_html(cfg["cdp_endpoint"], url)
        engine = "自備 CDP 端點"
    else:
        html = headless_dump_dom(url)
        engine = "Edge/Chrome headless"
    results = parse_youtube_html(html) if platform == "youtube" else parse_twitch_html(html)
    if live_only and platform == "youtube":
        live = [r for r in results if r["live"]]
        if live: results = live
    if not results:
        raise RuntimeError(f"{engine} 已載入頁面但解析不到結果（平台可能改版或擋自動化），請改貼連結或用官方 API")
    return results, engine

BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

class HttpStatusError(RuntimeError):
    """HTTP 狀態錯誤（帶 code 供重試/分項判定）＋白話說明。"""
    def __init__(self, code, detail=""):
        self.code = code
        if code == 412:
            msg = ("Bilibili 服務暫時拒絕請求（HTTP 412，可能是流量管制/限流）；"
                   "已停止重試，稍後再試或改用既有翻譯引擎")
        elif code == 429:
            msg = "服務限流（HTTP 429）：請求太頻繁，稍後再試"
        elif code in (401, 403):
            msg = f"金鑰被拒絕或無權限（HTTP {code}）：請確認金鑰正確且屬於這個端點的帳號"
        else:
            msg = f"服務回傳 HTTP {code}" + (f"：{detail}" if detail else "")
        super().__init__(msg)

def _request_headers(url, headers=None):
    """統一請求標頭：Index-Translate 在 Bilibili WAF 後，非瀏覽器身分回 412，
    故該主機一律帶瀏覽器 UA＋Referer/Origin；其他服務用程式 UA。"""
    host = (urllib.parse.urlparse(url or "").hostname or "").lower()
    out = {"Content-Type": "application/json",
           "User-Agent": "AILiveTranslate/" + VERSION + " (Windows local)"}
    out.update(headers or {})
    if host == "index-translate.bilibili.com":
        out["User-Agent"] = BROWSER_UA
        out.setdefault("Referer", "https://www.bilibili.com/")
        out.setdefault("Origin", "https://www.bilibili.com")
    return out

def _open_json(req, timeout):
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "ignore"))
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", "ignore")[:200].strip()
        except Exception:
            pass
        raise HttpStatusError(e.code, detail) from None

def _http_json(url, data=None, headers=None, timeout=30):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, method="POST" if body else "GET",
                                 headers=_request_headers(url, headers))
    return _open_json(req, timeout)

def search_official(query, platform, live_only, sort, cfg):
    if platform == "youtube":
        if not cfg.get("youtube_key"): raise RuntimeError("未設定 YouTube Data API 金鑰")
        params = {"part": "snippet", "type": "video", "maxResults": "20", "q": query,
                  "key": cfg["youtube_key"], "order": {"relevance": "relevance", "date": "date", "views": "viewCount"}.get(sort, "relevance")}
        if live_only: params["eventType"] = "live"
        d = _http_json("https://www.googleapis.com/youtube/v3/search?" + urllib.parse.urlencode(params))
        return [{"platform": "youtube", "id": i["id"]["videoId"], "title": i["snippet"]["title"],
                 "channel": i["snippet"]["channelTitle"],
                 "live": i["snippet"].get("liveBroadcastContent") == "live", "viewers": "",
                 "thumbnail": i["snippet"]["thumbnails"]["medium"]["url"],
                 "url": f"https://www.youtube.com/watch?v={i['id']['videoId']}"} for i in d.get("items", [])]
    results, _cursor = search_twitch_official_cc(query, live_only, cfg)
    return results

def _twitch_result(login, channel, title, live, viewers_count=-1, game="",
                   thumbnail=""):
    meta_parts = ["🔴直播中"] if live else ["未開播"]
    if live and viewers_count is not None and viewers_count >= 0:
        meta_parts.append(f"{viewers_count} 人正在收看")
    if game:
        meta_parts.append(game)
    return {"platform": "twitch", "id": login,
            "title": title or channel or login, "channel": channel or login,
            "description": game or "",
            "live": bool(live),
            "viewers": (f"{viewers_count} 人正在收看"
                        if live and viewers_count is not None
                        and viewers_count >= 0 else ""),
            "viewers_count": viewers_count if viewers_count is not None else -1,
            "age_minutes": -1, "meta": "・".join(meta_parts),
            "thumbnail": thumbnail, "url": f"https://www.twitch.tv/{login}"}

def parse_twitch_directory(resp, filter_kw=""):
    """公開目錄 streams/game streams edges 解析（與 Android SearchCore 同語意）。
    filter_kw 非空時只留標題/頻道/login/分類含關鍵字者（目錄首頁過濾）。"""
    data = (resp or {}).get("data") or {}
    holder = data.get("streams")
    if holder is None and isinstance(data.get("game"), dict):
        holder = data["game"].get("streams")
    edges = (holder or {}).get("edges") or []
    kw = (filter_kw or "").strip().lower()
    results, seen = [], set()
    for edge in edges:
        node = (edge or {}).get("node") or {}
        bc = node.get("broadcaster") or {}
        login = bc.get("login") or ""
        if not login or login in seen:
            continue
        seen.add(login)
        channel = bc.get("displayName") or login
        title = node.get("title") or ""
        game = ((node.get("game") or {}).get("displayName") or "")
        if kw and kw not in (title + " " + channel + " " + login + " "
                             + game).lower():
            continue
        results.append(_twitch_result(login, channel, title, True,
                                      node.get("viewersCount", -1), game))
    return results

def parse_twitch_user(resp, live_only):
    """精確頻道 user(login:) 解析：關鍵字剛好是頻道 login 時命中。"""
    user = ((resp or {}).get("data") or {}).get("user")
    if not user or not user.get("login"):
        return []
    stream = user.get("stream")
    live = stream is not None
    if live_only and not live:
        return []
    if live:
        return [_twitch_result(
            user["login"], user.get("displayName") or user["login"],
            stream.get("title") or "", True,
            stream.get("viewersCount", -1),
            ((stream.get("game") or {}).get("displayName") or ""))]
    return [_twitch_result(user["login"],
                           user.get("displayName") or user["login"],
                           "", False)]

def parse_twitch_helix(resp, live_only):
    """官方 Helix search/channels 解析，回傳 (results, cursor)。"""
    results = []
    for i in (resp or {}).get("data") or []:
        login = i.get("broadcaster_login") or ""
        if not login:
            continue
        live = bool(i.get("is_live"))
        if live_only and not live:
            continue
        results.append(_twitch_result(
            login, i.get("display_name") or login, i.get("title") or "",
            live, -1, i.get("game_name") or "",
            i.get("thumbnail_url") or ""))
    cursor = ((resp or {}).get("pagination") or {}).get("cursor") or ""
    return results, cursor

def twitch_gql(query, variables=None):
    """公開目錄 GraphQL（只讀公開目錄；searchFor 已被 integrity check 擋下，
    不偽造 integrity、不冒充登入、不繞驗證，改用目錄查詢）。"""
    body = {"query": query}
    if variables is not None:
        body["variables"] = variables
    req = urllib.request.Request(
        "https://gql.twitch.tv/gql", data=json.dumps(body).encode(),
        headers={"Client-Id": TWITCH_GQL_CLIENT_ID,
                 "Content-Type": "application/json",
                 "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                 "AppleWebKit/537.36 (KHTML, like Gecko) "
                 "Chrome/131.0 Safari/537.36"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))

def search_twitch_directory(query, live_only):
    """免金鑰公開目錄備援（同步 Android v1.6.15）：精確頻道 user(login)＋
    精確分類 game(name) 直播＋熱門/中文/日文/英文/韓文目錄首頁（各 30）
    關鍵字過濾。非全站搜尋，呼叫端明講；零結果誠實回空清單。"""
    found, errors = {}, []
    login_kw = query.strip().lower()
    if re.fullmatch(r"[a-z0-9_]{3,25}", login_kw):
        try:
            resp = twitch_gql(
                "query($login:String!){user(login:$login){login displayName "
                "stream{title viewersCount game{displayName}}}}",
                {"login": login_kw})
            for r in parse_twitch_user(resp, live_only):
                found[r["id"]] = r
        except Exception as e:
            errors.append(f"精確頻道：{e}")
    try:
        resp = twitch_gql(
            "query($name:String!){game(name:$name){streams(first:30)"
            "{edges{node{title viewersCount broadcaster{login displayName} "
            "game{displayName}}}}}}", {"name": query})
        for r in parse_twitch_directory(resp):
            found.setdefault(r["id"], r)
    except Exception as e:
        errors.append(f"精確分類：{e}")
    for lang in ("", "ZH", "JA", "EN", "KO"):
        q = ("query{streams(first:30"
             + ("" if not lang else f",options:{{languages:[{lang}]}}")
             + "){edges{node{title viewersCount "
             "broadcaster{login displayName} game{displayName}}}}}")
        try:
            resp = twitch_gql(q)
            for r in parse_twitch_directory(resp, query):
                found.setdefault(r["id"], r)
        except Exception as e:
            errors.append(f"目錄{lang or '熱門'}：{e}")
    if not found and len(errors) >= 6:
        raise RuntimeError("Twitch 公開目錄連不上（" + "；".join(errors[:2])
                           + "）。下一步：確認網路，或完成官方登入用 Helix 搜尋。")
    return list(found.values())

def _helix_search_channels(query, live_only, client_id, token, cursor=None):
    url = ("https://api.twitch.tv/helix/search/channels?query="
           + urllib.parse.quote(query)
           + "&live_only=" + ("true" if live_only else "false")
           + "&first=20"
           + ("&after=" + urllib.parse.quote(cursor) if cursor else ""))
    req = urllib.request.Request(url, headers={
        "Client-Id": client_id, "Authorization": "Bearer " + token,
        "User-Agent": "AILiveTranslate/" + VERSION})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            resp = json.loads(r.read().decode("utf-8", "ignore"))
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise RuntimeError("Twitch 登入已失效（HTTP 401）。"
                               "下一步：到搜尋卡重新登入 Twitch。")
        raise RuntimeError(f"Twitch 官方搜尋失敗（HTTP {e.code}）。"
                           "下一步：稍後重試，或重新登入。")
    return parse_twitch_helix(resp, live_only)

def search_twitch_helix(query, live_only, cfg, cursor=None):
    """官方登入 Helix 搜尋（共用登入 token，live_only＋分頁 cursor）。"""
    token = valid_twitch_access_token(cfg)
    if not token:
        raise RuntimeError("尚未登入 Twitch：請先照搜尋卡逐步引導完成官方登入。")
    return _helix_search_channels(query, live_only,
                                  (cfg.get("twitch_id") or "").strip(),
                                  token, cursor)

def search_twitch_official_cc(query, live_only, cfg, cursor=None):
    """舊版備援：Client ID/Secret（client credentials）官方搜尋。
    新設定建議改用裝置代碼登入（免 secret）；已填 Secret 者保留可用。"""
    if not (cfg.get("twitch_id") and cfg.get("twitch_secret")):
        raise RuntimeError("未設定 Twitch Client ID/Secret")
    code, resp = _http_form("https://id.twitch.tv/oauth2/token", {
        "client_id": cfg["twitch_id"], "client_secret": cfg["twitch_secret"],
        "grant_type": "client_credentials"})
    if code != 200 or not resp.get("access_token"):
        raise RuntimeError(_twitch_auth_error(code, resp))
    return _helix_search_channels(query, live_only, cfg["twitch_id"],
                                  resp["access_token"], cursor)

def search_youtube_innertube(query, live_only, sort, continuation=None, api_key="", client_version=""):
    """免金鑰 YouTube 搜尋（自寫最小 Innertube，與 Android v1.6.13 同路線，不碰 GPL）：
    第一頁讀公開搜尋頁 ytInitialData；下一頁用 continuation 打 youtubei/v1/search。
    失效就拋錯由呼叫端明講，不假裝結果。回傳 {results, continuation, api_key, client_version}。"""
    if continuation:
        if not api_key:
            raise RuntimeError("下一頁缺少 Innertube 金鑰，請重新搜尋一次")
        body = json.dumps({"context": {"client": {"clientName": "WEB",
                           "clientVersion": client_version or "2.20240601.00.00",
                           "hl": "zh-TW", "gl": "TW"}},
                           "continuation": continuation}).encode()
        resp = _yt_fetch("https://www.youtube.com/youtubei/v1/search"
                         f"?key={urllib.parse.quote(api_key)}&prettyPrint=false",
                         data=body, headers={"Content-Type": "application/json"})
        page = parse_youtube_search_data(json.loads(resp))
        page.update(api_key=api_key, client_version=client_version)
    else:
        sp = youtube_search_sp(live_only, sort)
        url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query)
        if sp:
            url += "&sp=" + urllib.parse.quote(sp)
        page = parse_youtube_search_page(_yt_fetch(url))
    results = page["results"]
    if live_only:
        live = [r for r in results if r["live"]]
        # 只看直播篩選偶爾混入非直播：有直播結果時只留直播；全非直播就明講不假裝
        if live:
            results = live
        elif results:
            raise RuntimeError("搜尋頁有結果但都不是直播中（只看直播篩選未生效或目前無直播），"
                               "請換關鍵字或切「全部影片」")
    if not results:
        raise RuntimeError("Innertube 搜尋解析不到結果（平台可能改版或擋自動化）")
    page["results"] = sort_search_results(results, sort)
    return page

def do_search(query, platform, live_only, sort, cfg, continuation=None, api_key="", client_version="", bili_kind="video"):
    attempts = []
    if platform == "bilibili":
        return _do_search_bilibili(query, sort, continuation, bili_kind)
    if platform == "twitch":
        return _do_search_twitch(query, live_only, sort, cfg, continuation)
    if continuation:
        # 下一頁只走免金鑰 Innertube continuation；失效明講，不退回第一頁假裝下一頁
        try:
            page = search_youtube_innertube(query, live_only, sort, continuation,
                                            api_key, client_version)
            return {"results": page["results"], "engine": "免金鑰 Innertube（下一頁）",
                    "attempts": attempts, "continuation": page["continuation"],
                    "api_key": page["api_key"], "client_version": page["client_version"]}
        except Exception as e:
            return {"results": [], "engine": None, "attempts": [f"免金鑰 Innertube 下一頁：{e}"],
                    "continuation": "",
                    "error": "下一頁載入失敗（continuation 可能已失效）。請重新搜尋，或直接貼直播連結。"}
    layers = [("免金鑰 Innertube", lambda: _innertube_layer(query, live_only, sort)),
              ("yt-dlp", lambda: (search_ytdlp(query, platform, live_only, sort), "yt-dlp", {})),
              ("無頭瀏覽器", lambda: (*search_headless(query, platform, live_only, sort, cfg), {})),
              ("官方 API", lambda: (search_official(query, platform, live_only, sort, cfg), "官方 API", {}))]
    for name, fn in layers:
        try:
            results, engine, extra = fn()
            if results:
                return {"results": sort_search_results(results, sort), "engine": engine,
                        "attempts": attempts, "continuation": extra.get("continuation", ""),
                        "api_key": extra.get("api_key", ""),
                        "client_version": extra.get("client_version", "")}
            attempts.append(f"{name}：無結果")
        except Exception as e:
            attempts.append(f"{name}：{e}")
    return {"results": [], "engine": None, "attempts": attempts, "continuation": "",
            "error": "搜尋都沒有結果（各層原因如下）。請換關鍵字，或直接貼直播連結；不會顯示假結果。"}

def _do_search_twitch(query, live_only, sort, cfg, continuation=None):
    """Twitch 兩層（同步 Android v1.6.15）：已官方登入走 Helix 全站搜尋
    （live_only＋分頁）；未登入走免金鑰公開目錄備援（非全站搜尋、無下一頁、
    零結果誠實提示＋引導入口）。舊版 Client ID/Secret 備援居中保留。
    官方層失敗時退回目錄並在 attempts/note 明講，不無聲切換、不假裝結果。"""
    auth = twitch_auth_status(cfg)
    attempts = []
    official = None
    if auth["logged_in"]:
        official = ("官方 Helix（你的 Client ID 登入）",
                    lambda cur: search_twitch_helix(query, live_only, cfg, cur))
    elif cfg.get("twitch_id") and cfg.get("twitch_secret"):
        official = ("官方 API（Client ID/Secret）",
                    lambda cur: search_twitch_official_cc(query, live_only, cfg, cur))
    if continuation:
        if not official:
            return {"results": [], "engine": None, "attempts": attempts,
                    "continuation": "", "twitch_auth": auth, "guide": True,
                    "error": "免金鑰公開目錄搜尋沒有下一頁。下一步：完成 Twitch "
                             "官方登入設定（搜尋卡逐步引導）後可用官方搜尋分頁，"
                             "或換關鍵字重搜。"}
        try:
            results, cursor = official[1](continuation)
            return {"results": sort_search_results(results, sort),
                    "engine": official[0] + "（下一頁）", "attempts": attempts,
                    "continuation": cursor, "twitch_auth": auth}
        except Exception as e:
            return {"results": [], "engine": None,
                    "attempts": [f"{official[0]} 下一頁：{e}"],
                    "continuation": "", "twitch_auth": auth, "guide": True,
                    "error": "下一頁載入失敗（登入可能過期或 cursor 失效）。"
                             "下一步：重新搜尋，或重新登入 Twitch。"}
    if official:
        try:
            results, cursor = official[1](None)
            note = ("" if results else
                    "官方搜尋沒有找到符合的頻道（這是全站搜尋結果）。"
                    "下一步：換關鍵字" + ("、關閉「只看直播」" if live_only else "") + "。")
            return {"results": sort_search_results(results, sort),
                    "engine": official[0], "attempts": attempts,
                    "continuation": cursor, "note": note, "twitch_auth": auth}
        except Exception as e:
            attempts.append(f"{official[0]}：{e}")
    try:
        results = search_twitch_directory(query, live_only)
    except Exception as e:
        attempts.append(f"免金鑰公開目錄：{e}")
        return {"results": [], "engine": None, "attempts": attempts,
                "continuation": "", "twitch_auth": auth, "guide": True,
                "error": "Twitch 搜尋失敗（各層原因如下），這不代表沒有結果。"
                         "下一步：完成官方登入設定後用官方搜尋，或直接貼直播連結。"}
    engine = "免金鑰公開目錄（非全站搜尋；完整搜尋請完成 Twitch 官方登入）"
    if results:
        note = "這是公開目錄備援結果（精確頻道/分類＋熱門與中日英韓目錄首頁過濾），不是全站搜尋。"
        if attempts:
            note = "官方層失敗已退回公開目錄：" + "；".join(attempts) + "。" + note
        return {"results": sort_search_results(results, sort), "engine": engine,
                "attempts": attempts, "continuation": "", "note": note,
                "twitch_auth": auth, "guide": not auth["logged_in"]}
    return {"results": [], "engine": engine, "attempts": attempts,
            "continuation": "", "twitch_auth": auth, "guide": True,
            "error": "免金鑰公開目錄沒找到「" + query + "」：這不是全站搜尋，"
                     "只查精確頻道/分類與熱門、中、日、英、韓目錄首頁，"
                     "找不到不代表 Twitch 上沒有。下一步：換頻道英文 ID 或分類名、"
                     "關閉「只看直播」，或完成下方 Twitch 官方登入設定做全站搜尋。"}

def _innertube_layer(query, live_only, sort):
    page = search_youtube_innertube(query, live_only, sort)
    return page["results"], "免金鑰 Innertube", page

# ---------- STT / 翻譯供應商 ----------
_fw_model = {}
# ---------- sherpa-onnx 原生 CPU 模型（v1.5.0） ----------
_sherpa_recognizer = {}
_sherpa_dl_state = {"running": False, "model": None, "progress": 0, "message": "", "error": ""}

def _read_wav_samples(path):
    with wave.open(path) as w:
        rate, width, channels = w.getframerate(), w.getsampwidth(), w.getnchannels()
        frames = w.readframes(w.getnframes())
    if width != 2:
        raise RuntimeError("sherpa-onnx 需要 16-bit PCM wav（管線已轉 16kHz 單聲道）")
    vals = struct.unpack("<" + "h" * (len(frames) // 2), frames)
    if channels > 1:
        vals = [sum(vals[i:i + channels]) / channels
                for i in range(0, len(vals) - channels + 1, channels)]
    return rate, [v / 32768.0 for v in vals]


# ---------- v1.6.16 對話對方語音：語言參數統一＋辨識退路＋白話錯誤 ----------
# 查證結論：本地版 SenseVoice 走原生 sherpa-onnx（from_sense_voice 語言字串
# ＋accept_waveform 浮點取樣），不手組 ONNX tensor，空間版 tensor(int64)/
# int32 型別錯誤在此不成立；同家族缺口是語言代碼（yue/zh 被擋、whisper.cpp
# 漏傳 -l、Breeze 對日文直接失敗無退路、原始錯誤直接顯示），本節一併修。
SENSEVOICE_LANGS = ("zh", "en", "ja", "ko", "yue")
def sensevoice_language(source_lang):
    """SenseVoice language 參數（純函式）：zh-TW/zh-CN/zh→zh，
    en/ja/ko/yue 原碼，其餘（含 auto）→auto。"""
    src = (source_lang or "auto").strip()
    if src in ("zh-TW", "zh-CN", "zh"):
        return "zh"
    return src if src in SENSEVOICE_LANGS else "auto"

def stt_language_code(source_lang):
    """Whisper 家族（faster-whisper/Breeze/whisper.cpp/雲端 STT）語言代碼：
    auto/空→None（自動偵測）；zh-TW→zh；ja/ko/en/yue 原碼。"""
    src = (source_lang or "auto").strip()
    if src in ("auto", ""):
        return None
    return src.split("-")[0]

def whisper_cpp_cmd(cfg, wav_path):
    """whisper.cpp 指令組裝（純函式）：補 -l 語言（舊版漏傳，對方日文
    只靠自動偵測）；auto 時傳 -l auto 明示。"""
    exe, model = cfg.get("whisper_cpp_path"), cfg.get("whisper_model_path")
    cmd = [exe, "-m", model, "-f", wav_path, "-otxt", "-of", wav_path, "-nt",
           "-l", stt_language_code(cfg.get("source_lang")) or "auto"]
    threads = int(cfg.get("stt_threads") or 0)
    if threads > 0:
        cmd += ["-t", str(threads)]
    if vulkan_probe(cfg)["actual_backend"] == "CPU":
        cmd.append("-ng")  # 明確 CPU；選 Vulkan 但探測不到 DLL 也退回 CPU
    return cmd

def stt_engine_label(cfg):
    provider = (cfg or {}).get("stt_provider") or "none"
    model = (cfg or {}).get("stt_model") or ""
    names = {"sherpa-onnx": "SenseVoice（sherpa-onnx 本地）",
             "faster-whisper": "faster-whisper（本地）",
             "breeze-asr": "Breeze-ASR-25（本地）",
             "whisper-cpp": "whisper.cpp（本地）",
             "openai": "雲端/本地服務 STT"}
    label = names.get(provider, provider)
    return f"{label}（{model}）" if model else label

class SttError(RuntimeError):
    """辨識失敗（白話原因＋下一步＋診斷詳情分開，畫面只顯示前兩者）。"""
    def __init__(self, message, next_step="", detail="", attempts=None):
        super().__init__(message)
        self.next_step = next_step
        self.detail = detail
        self.attempts = attempts or []

def stt_error_info(exc, cfg=None):
    """原始辨識錯誤→白話（純函式）：回 {error,next_step,error_detail}。
    原始訊息只進 error_detail（診斷收合），不直接給一般使用者看。"""
    if isinstance(exc, SttError):
        return {"error": str(exc), "next_step": exc.next_step,
                "error_detail": exc.detail or str(exc)}
    raw = str(exc or "")
    low = raw.lower()
    if "tensor" in low and ("int64" in low or "int32" in low):
        return {"error": "語音辨識模型輸入格式不相容，這一句沒有辨識成功。",
                "next_step": "請更新到最新版後再試；若仍失敗，到設定頁改選 "
                             "faster-whisper 或雲端 STT，並把診斷詳情回報。",
                "error_detail": raw}
    if "breeze" in low and ("不適用" in raw or "只優化" in raw):
        return {"error": "目前的辨識模型（Breeze-ASR-25）只適用台灣華語＋英文，"
                         "不適用對方這句的語言。",
                "next_step": "到設定頁改選 SenseVoice 或 faster-whisper，"
                             "或設定雲端 STT；已下載/已設定的其他引擎會自動退路。",
                "error_detail": raw}
    if "不支援來源語言" in raw:
        return {"error": "目前的辨識模型不支援這句的語言。",
                "next_step": "改選支援該語言的模型（中/英/日/韓/粵可用 "
                             "SenseVoice，多語可用 faster-whisper），或設定雲端 STT。",
                "error_detail": raw}
    if "尚未安裝" in raw or "尚未下載" in raw or "模型檔不存在" in raw \
            or "no module named" in low:
        return {"error": "語音辨識模型還沒準備好（未安裝或未下載）。",
                "next_step": STT_SETUP_HINT, "error_detail": raw}
    if "ffmpeg" in low:
        return {"error": "錄音格式轉換失敗，這一句沒有辨識成功。",
                "next_step": "到元件頁下載 ffmpeg 後再錄一次；"
                             "或把 STT 改為 OpenAI 相容/雲端 STT。",
                "error_detail": raw}
    if any(k in low for k in ("timed out", "timeout", "urlopen", "connection",
                              "http error", "412", "429", "401", "403")):
        return {"error": "連不上辨識服務（網路或服務限流），這一句沒有辨識成功。",
                "next_step": "確認網路與設定頁的 STT 端點/金鑰後再試；"
                             "本地引擎（SenseVoice/faster-whisper）不需網路。",
                "error_detail": raw}
    if "尚未設定" in raw:
        return {"error": "還沒有設定語音辨識（①語音轉文字）。",
                "next_step": STT_SETUP_HINT, "error_detail": raw}
    return {"error": "語音辨識失敗，這一句沒有辨識成功。",
            "next_step": "請再錄一次（靠近麥克風、說大聲一點）；"
                         "若一直失敗，到設定頁換一個辨識引擎或檢查模型是否下載完成。",
            "error_detail": raw}

_stt_fail_until = {}
_STT_FAIL_COOLDOWN_S = 60
def _stt_attempt_key(cfg):
    return (cfg.get("stt_provider"), cfg.get("stt_model") or "",
            cfg.get("source_lang") or "auto")
def clear_stt_failure_cooldown():
    _stt_fail_until.clear()

def _fw_model_cached(model):
    """faster-whisper 模型是否已在本機（目錄或 HF 快取）；未快取不作退路，
    避免失敗時偷偷下載數百 MB 模型。"""
    if not model:
        return False
    if Path(str(model)).is_dir():
        return True
    hub = _hf_hub_cache()
    return hub.is_dir() and any(
        d.is_dir() and d.name.endswith("faster-whisper-" + str(model))
        for d in hub.glob("models--*"))

def stt_fallback_cfgs(cfg):
    """可自動退路的辨識設定（只含已就緒、不需下載者；本地優先、雲端最後，
    因為雲端會把音訊送出）。回傳 cfg 清單，不含與主引擎相同者。"""
    cfg = effective_stt_cfg(cfg or {})
    src = cfg.get("source_lang") or "auto"
    primary = (cfg.get("stt_provider"), cfg.get("stt_model") or "")
    out = []
    def add(provider, model, extra=None):
        if (provider, model) == primary:
            return
        c = dict(cfg); c["stt_provider"] = provider; c["stt_model"] = model
        if extra:
            c.update(extra)
        out.append(c)
    # SenseVoice：runtime＋模型已下載且語言支援
    if sensevoice_language(src) != "auto" or src == "auto":
        st = sherpa_model_status("sensevoice-int8")
        if st["runtime_installed"] and st["downloaded"]:
            add("sherpa-onnx", "sensevoice-int8")
    # Breeze：模型已下載＋faster-whisper 可用＋語言適用
    if breeze_language_ok(src) and breeze_status()["downloaded"]:
        import importlib.util
        if importlib.util.find_spec("faster_whisper"):
            add("breeze-asr", BREEZE["model_label"])
    # whisper.cpp：執行檔＋模型檔都存在
    exe, model = cfg.get("whisper_cpp_path"), cfg.get("whisper_model_path")
    if exe and model and Path(exe).exists() and Path(model).exists():
        add("whisper-cpp", cfg.get("stt_model") or "")
    # faster-whisper：套件可用且模型已快取（主引擎是它時用其模型，否則 small）
    import importlib.util
    if importlib.util.find_spec("faster_whisper"):
        fw_model = cfg.get("stt_model") if primary[0] == "faster-whisper" else "small"
        if _fw_model_cached(fw_model):
            add("faster-whisper", fw_model)
    # 雲端 STT：已設定端點＋辨識模型（最後，因為音訊會送出）
    if (cfg.get("cloud_endpoint") or "").strip() and cloud_model_for(cfg, "stt"):
        add("openai", cloud_model_for(cfg, "stt"),
            {"stt_endpoint": cfg["cloud_endpoint"],
             "stt_key": cfg.get("cloud_key") or cfg.get("stt_key") or ""})
    elif primary[0] != "openai" and (cfg.get("stt_endpoint") or "").strip() \
            and (cfg.get("stt_key") or "").strip():
        add("openai", "whisper-1")
    # 去重（同 provider+model 只留第一個）
    seen, uniq = set(), []
    for c in out:
        k = (c["stt_provider"], c["stt_model"])
        if k not in seen:
            seen.add(k); uniq.append(c)
    return uniq

def stt_transcribe_with_fallback(wav_path, cfg):
    """辨識＋自動退路：主引擎失敗→依序試已就緒的其他引擎，每個只試一次；
    失敗引擎 60 秒冷卻（麥克風字幕連續塊不重打）。回 dict：
    text/lang/engine（實際引擎）/fallback_used/warning/attempts。"""
    cfg = effective_stt_cfg(cfg or {})
    attempts = []
    chain = [cfg] + stt_fallback_cfgs(cfg)
    now = time.time()
    last_exc = None
    for i, c in enumerate(chain):
        key = _stt_attempt_key(c)
        if len(chain) > 1 and _stt_fail_until.get(key, 0) > now:
            attempts.append({"engine": stt_engine_label(c),
                             "ok": False, "skipped": "冷卻中（剛失敗，60 秒內不重試）"})
            continue
        try:
            text, lang = stt_transcribe(wav_path, c)
        except Exception as e:
            last_exc = e
            _stt_fail_until[key] = time.time() + _STT_FAIL_COOLDOWN_S
            attempts.append({"engine": stt_engine_label(c), "ok": False,
                             "error_detail": str(e)[:300]})
            continue
        _stt_fail_until.pop(key, None)
        attempts.append({"engine": stt_engine_label(c), "ok": True})
        warning = ""
        if i > 0 or any(not a["ok"] for a in attempts[:-1]):
            failed = "、".join(a["engine"] for a in attempts[:-1] if not a["ok"])
            warning = (f"原辨識引擎（{failed}）失敗，已自動改用 "
                       f"{stt_engine_label(c)} 辨識。")
        return {"text": text, "language": lang or "",
                "engine": stt_engine_label(c),
                "provider": c.get("stt_provider"),
                "fallback_used": bool(warning), "warning": warning,
                "attempts": attempts}
    info = stt_error_info(last_exc, cfg) if last_exc else {
        "error": "語音辨識失敗，這一句沒有辨識成功。",
        "next_step": STT_SETUP_HINT, "error_detail": ""}
    tried = "、".join(a["engine"] for a in attempts) or stt_engine_label(cfg)
    raise SttError(info["error"] + f"（已嘗試：{tried}）",
                   next_step=info["next_step"],
                   detail=info["error_detail"], attempts=attempts)

def sherpa_transcribe(wav_path, cfg):
    model_id = cfg.get("stt_model") or "sensevoice-int8"
    entry = catalog_entry(model_id)
    if not entry or entry.get("provider") != "sherpa-onnx":
        raise RuntimeError(f"未知 sherpa-onnx 模型：{model_id}。請在模型目錄選 SenseVoice／"
                           "Moonshine Base JA／Zipformer 八語。")
    src = (cfg.get("source_lang") or "auto")
    if src != "auto" and src not in entry["languages"] and src.split("-")[0] not in entry["languages"]:
        raise RuntimeError(f"{entry['label']} 不支援來源語言 {src}；支援："
                           + "、".join(entry["languages"]) + "。請改語言或換推薦模型。")
    st = sherpa_model_status(model_id)
    if not st["runtime_installed"]:
        raise RuntimeError("尚未安裝 sherpa-onnx：" + st["next_step"])
    if not st["downloaded"]:
        raise RuntimeError(f"{entry['label']} 模型尚未下載/放入（{entry['size_label']}，"
                           f"{entry['download']}）存放位置：{st['path']}")
    import sherpa_onnx
    threads = int(cfg.get("stt_threads") or 0) or hardware_profile(cfg)["threads"]
    key = f"{model_id}:{threads}:{src}"
    d = sherpa_model_dir(model_id)
    if key not in _sherpa_recognizer:
        if model_id == "sensevoice-int8":
            lang = sensevoice_language(src)
            rec = sherpa_onnx.OfflineRecognizer.from_sense_voice(
                model=str(d / "model.int8.onnx"), tokens=str(d / "tokens.txt"),
                num_threads=threads, use_itn=True, language=lang, provider="cpu")
        elif model_id == "moonshine-base-ja":
            rec = sherpa_onnx.OfflineRecognizer.from_moonshine(
                preprocessor=str(d / "preprocess.onnx") if (d / "preprocess.onnx").exists() else "",
                encoder=str(d / "encoder_model.onnx"),
                uncached_decoder=str(d / "uncached_decoder_model.onnx")
                if (d / "uncached_decoder_model.onnx").exists() else str(d / "decoder_model_merged.onnx"),
                cached_decoder=str(d / "cached_decoder_model.onnx")
                if (d / "cached_decoder_model.onnx").exists() else str(d / "decoder_model_merged.onnx"),
                tokens=str(d / "tokens.txt"), num_threads=threads, provider="cpu")
        else:  # zipformer-8lang：串流 transducer，整塊餵入後取結果
            rec = sherpa_onnx.OnlineRecognizer.from_transducer(
                encoder=str(d / "encoder.int8.onnx"), decoder=str(d / "decoder.int8.onnx"),
                joiner=str(d / "joiner.int8.onnx"), tokens=str(d / "tokens.txt"),
                num_threads=threads, provider="cpu")
        _sherpa_recognizer[key] = rec
    rec = _sherpa_recognizer[key]
    rate, samples = _read_wav_samples(wav_path)
    stream = rec.create_stream()
    stream.accept_waveform(rate, samples)
    if model_id == "zipformer-8lang":
        stream.input_finished()
        while rec.is_ready(stream):
            rec.decode_stream(stream)
        return normalize_asr_text(rec.get_result(stream).text), src
    rec.decode_stream(stream)
    return normalize_asr_text(stream.result.text), src

def download_sherpa_model(model_id):
    """只下載目錄中有官方 archive_url 的模型（目前 SenseVoice）；按了才下載。"""
    entry = catalog_entry(model_id)
    if not entry or not entry.get("archive_url"):
        raise ValueError((entry or {}).get("download") or "此模型沒有一鍵下載來源")
    if _sherpa_dl_state["running"]:
        return False
    def run():
        _sherpa_dl_state.update(running=True, model=model_id, progress=0,
                                message=f"下載 {entry['label']}（{entry['size_label']}）…", error="")
        try:
            import tarfile
            dest_dir = sherpa_model_dir(model_id)
            dest_dir.mkdir(parents=True, exist_ok=True)
            archive = dest_dir / "model.tar.bz2.part"
            req = urllib.request.Request(entry["archive_url"],
                                         headers={"User-Agent": "AILiveTranslate/" + VERSION})
            with urllib.request.urlopen(req, timeout=300) as r, open(archive, "wb") as f:
                total = int(r.headers.get("Content-Length") or 0); done = 0
                while True:
                    chunk = r.read(262144)
                    if not chunk: break
                    f.write(chunk); done += len(chunk)
                    _sherpa_dl_state["progress"] = int(done * 90 / total) if total else 0
                    _sherpa_dl_state["message"] = f"下載 {entry['label']}：{size_label(done)}"
            with tarfile.open(archive, "r:bz2") as tar:
                for member in tar.getmembers():
                    name = Path(member.name).name
                    if name in entry["files"] and member.isfile():
                        src = tar.extractfile(member)
                        if src:
                            (dest_dir / name).write_bytes(src.read())
            archive.unlink(missing_ok=True)
            if not sherpa_model_status(model_id)["downloaded"]:
                raise RuntimeError("下載完成但模型檔不完整，請刪除後重新下載")
            cfg = load_config(); cfg["stt_provider"] = "sherpa-onnx"; cfg["stt_model"] = model_id
            save_config(cfg)
            _sherpa_dl_state.update(progress=100,
                message=f"完成：{entry['label']} 已下載並設為 STT（CPU ONNX int8）。"
                        + sherpa_model_status(model_id)["next_step"])
        except Exception as e:
            _sherpa_dl_state["error"] = f"模型下載失敗：{e}"
        finally:
            _sherpa_dl_state["running"] = False
    threading.Thread(target=run, daemon=True).start()
    return True

def _stt_transcribe_impl(wav_path, cfg):
    provider = cfg.get("stt_provider", "none")
    if provider == "faster-whisper":
        from faster_whisper import WhisperModel
        name = cfg.get("stt_model") or "base"
        # 裝置：auto＝CPU int8 保守預設（大部分裝置可跑）；cuda 需 NVIDIA 驅動與 CUDA 函式庫
        device = cfg.get("stt_device") or "auto"
        device = "cpu" if device == "auto" else device
        threads = int(cfg.get("stt_threads") or 0)
        key = f"fw:{name}:{device}:{threads}"
        if key not in _fw_model:
            kw = {"device": device,
                  "compute_type": "int8" if device == "cpu" else "default"}
            if threads > 0: kw["cpu_threads"] = threads
            _fw_model[key] = WhisperModel(name, **kw)
        _fw_model[name] = _fw_model[key]  # 相容舊快取鍵
        lang = stt_language_code(cfg.get("source_lang"))
        segments, info = _fw_model[name].transcribe(wav_path, language=lang, vad_filter=True)
        segs = [{"text": sg.text.strip(), "start": float(sg.start or 0),
                 "end": float(sg.end or 0),
                 "no_speech_prob": getattr(sg, "no_speech_prob", None),
                 "avg_logprob": getattr(sg, "avg_logprob", None)}
                for sg in segments if sg.text.strip()]
        return segs, getattr(info, "language", lang or "")
    if provider == "breeze-asr":
        if not breeze_language_ok(cfg.get("source_lang")):
            raise RuntimeError("Breeze-ASR-25 只優化台灣華語＋英文，來源語言 "
                               f"{cfg.get('source_lang')} 不適用：請把來源改自動/繁體中文，"
                               "或把 STT 切回一般 Whisper 模型")
        st = breeze_status()
        if not st["downloaded"]:
            raise RuntimeError("Breeze-ASR-25 模型尚未下載：請到元件頁按「下載 Breeze-ASR-25」"
                               f"（{BREEZE['size_label']}，來源 Hugging Face {BREEZE['repo']}）")
        try:
            from faster_whisper import WhisperModel
        except Exception:
            raise RuntimeError("尚未安裝 faster-whisper：請先 pip install faster-whisper 再用 Breeze-ASR")
        device = cfg.get("stt_device") or cfg.get("breeze_device") or "auto"
        threads = int(cfg.get("stt_threads") or 0)
        key = f"breeze-asr:{device}:{threads}"
        if key not in _fw_model:
            kw = {"device": device, "compute_type": "default"}
            if threads > 0: kw["cpu_threads"] = threads
            _fw_model[key] = WhisperModel(str(breeze_dir()), **kw)
        src = cfg.get("source_lang")
        lang = "zh" if src in ("zh-TW", "zh-CN", "zh") else ("en" if src == "en" else None)
        segments, info = _fw_model[key].transcribe(wav_path, language=lang, vad_filter=True)
        segs = [{"text": sg.text.strip(), "start": float(sg.start or 0),
                 "end": float(sg.end or 0),
                 "no_speech_prob": getattr(sg, "no_speech_prob", None),
                 "avg_logprob": getattr(sg, "avg_logprob", None)}
                for sg in segments if sg.text.strip()]
        return segs, getattr(info, "language", lang or "")
    if provider == "whisper-cpp":
        exe, model = cfg.get("whisper_cpp_path"), cfg.get("whisper_model_path")
        if not (exe and Path(exe).exists() and model and Path(model).exists()):
            raise RuntimeError("whisper.cpp 執行檔或模型檔不存在，請在設定填正確路徑")
        out = wav_path + ".txt"
        cmd = whisper_cpp_cmd(cfg, wav_path)  # 含 -l 語言（v1.6.16 補）
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if not Path(out).exists():
            raise RuntimeError("whisper.cpp 沒有輸出：" + (r.stderr or "")[:200])
        return Path(out).read_text(encoding="utf-8", errors="ignore").strip(), ""
    if provider == "sherpa-onnx":
        return sherpa_transcribe(wav_path, cfg)
    if provider == "openai":
        endpoint = (cfg.get("stt_endpoint") or "").rstrip("/")
        if not endpoint: raise RuntimeError("未設定 STT 端點")
        boundary = "----ailt" + uuid.uuid4().hex
        audio = Path(wav_path).read_bytes()
        parts = []
        def field(name, value):
            return (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n").encode()
        parts.append(field("model", cfg.get("stt_model") or "whisper-1"))
        _lang = stt_language_code(cfg.get("source_lang"))
        if _lang:
            parts.append(field("language", _lang))
        suffix = Path(wav_path).suffix.lower() or ".wav"
        mime = {".wav": "audio/wav", ".webm": "audio/webm", ".ogg": "audio/ogg",
                ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".mp4": "audio/mp4"}.get(suffix, "application/octet-stream")
        parts.append((f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"chunk{suffix}\"\r\n"
                      f"Content-Type: {mime}\r\n\r\n").encode() + audio + b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        headers = {"Content-Type": f"multipart/form-data; boundary={boundary}"}
        if cfg.get("stt_key"): headers["Authorization"] = "Bearer " + cfg["stt_key"]
        req = urllib.request.Request(endpoint + "/audio/transcriptions", data=b"".join(parts), headers=headers)
        with urllib.request.urlopen(req, timeout=120) as r:
            d = json.loads(r.read().decode("utf-8", "ignore"))
        return (d.get("text") or "").strip(), d.get("language", "")
    raise RuntimeError("尚未設定 STT 供應商：請到設定選 Breeze-ASR-25 / faster-whisper / sherpa-onnx / whisper.cpp / OpenAI 相容端點")

def stt_transcribe_segments(wav_path, cfg, seg_seconds=5.0):
    """回 ([{text,start,end}], lang)：faster-whisper/Breeze 用 VAD 分段時間
    供斷句停頓判定；其他引擎整塊一段（start=0,end=塊長）。"""
    out, lang = _stt_transcribe_impl(wav_path, cfg)
    if isinstance(out, list):
        kept, _dropped = filter_asr_segments(out)
        return kept, lang
    text = normalize_asr_text(out or "")
    return ([{"text": text, "start": 0.0, "end": float(seg_seconds)}]
            if text else []), lang

def stt_transcribe(wav_path, cfg):
    segs, lang = stt_transcribe_segments(wav_path, cfg)
    return " ".join(sg["text"] for sg in segs).strip(), lang

def _translate_raw(text, cfg, context=None, glossary=None,
                   system_override=None):
    if not text: return ""
    provider = cfg.get("translate_provider", "none")
    target = target_lang_rule(cfg.get("target_lang"))
    if provider == "libre":
        endpoint = (cfg.get("translate_endpoint") or "").rstrip("/")
        d = _http_json(endpoint + "/translate",
                       {"q": text, "source": "auto", "target": (cfg.get("target_lang") or "zh").split("-")[0],
                        "format": "text"}, timeout=60)
        return d.get("translatedText", "")
    if provider == "openai":
        endpoint = (cfg.get("translate_endpoint") or "").rstrip("/")
        model = cfg.get("translate_model")
        if not endpoint or not model:
            raise RuntimeError("翻譯供應商未設定完整：需要端點與模型名稱（例如 Ollama 的 qwen2.5:7b）")
        headers = {}
        if cfg.get("translate_key"): headers["Authorization"] = "Bearer " + cfg["translate_key"]
        system = system_override or (
            f"你是即時字幕翻譯。把使用者文字翻成{target}，只輸出譯文，"
            f"不要解釋。保留專有名詞。{SUBTITLE_PUNCT_RULE}"
            + (CONTEXT_RULE if context else ""))
        if glossary:
            system += " 術語表（必須照用）：" + "；".join(f"{a}→{b}" for a, b in glossary.items())
        messages = [{"role": "system", "content": system}]
        for src_ctx, dst_ctx in (context or []):
            messages += [{"role": "user", "content": src_ctx},
                         {"role": "assistant", "content": dst_ctx}]
        messages.append({"role": "user", "content": text})
        d = _http_json(endpoint + "/chat/completions", {
            "model": model, "temperature": _clamp_num(cfg.get("cloud_temperature"), 0, 2, 0.2),
            "messages": messages}, headers=headers, timeout=90)
        return d["choices"][0]["message"]["content"].strip()
    raise RuntimeError("尚未設定翻譯供應商：請到設定選 OpenAI 相容端點（含 Ollama/LM Studio）或 LibreTranslate")

def translate_text(text, cfg, context=None, glossary=None,
                   system_override=None):
    out = _translate_raw(text, cfg, context=context, glossary=glossary,
                         system_override=system_override)
    def _retry():
        rule = ("上一版譯文仍含簡體字，必須全部改為繁體中文（台灣）"
                "並使用台灣詞彙，嚴禁簡體字。")
        base = system_override or (
            f"你是即時字幕翻譯。把使用者文字翻成"
            f"{target_lang_rule(cfg.get('target_lang'))}，只輸出譯文，不要解釋。")
        return _translate_raw(text, cfg, context=context, glossary=glossary,
                              system_override=base + rule)
    return finalize_traditional(out, cfg.get("target_lang"), retry_fn=_retry)

def _endpoint_is_local(endpoint):
    host = (urllib.parse.urlparse(endpoint or "").hostname or "").lower()
    if host in ("127.0.0.1", "localhost", "::1") or host.startswith("192.168.") \
            or host.startswith("10.") or host.endswith(".local"):
        return True
    parts = host.split(".")
    return len(parts) == 4 and parts[0] == "172" and parts[1].isdigit() \
        and 16 <= int(parts[1]) <= 31
def engine_overview(cfg):
    """① 語音轉文字（辨識）② 文字翻譯 分開顯示引擎與是否需下載。
    雲端翻譯只送文字、不需下載模型；要下載的是本地辨識模型/串流擷取元件。"""
    cfg = cfg or {}
    eff = effective_stt_cfg(cfg)
    provider = eff.get("stt_provider") or "none"
    model = eff.get("stt_model") or ""
    local_sizes = {"breeze-asr": "約 1.5 GB", "faster-whisper": "small 約 500 MB／base 約 150 MB",
                   "sherpa-onnx": "SenseVoice int8 約 239 MB",
                   "whisper-cpp": "使用者自備 ggml 模型檔"}
    if provider in local_sizes:
        stt = {"stage": "① 語音轉文字（辨識）", "engine": f"{provider}（{model or '-'}）",
               "configured": True, "needs_download": True,
               "download_label": f"語音辨識模型（不是翻譯模型），{local_sizes[provider]}；"
                                 "用途：把影片/麥克風語音轉成文字，未下載前不能辨識無官方字幕的影片"}
    elif provider == "openai":
        stt = {"stage": "① 語音轉文字（辨識）",
               "engine": f"雲端/本地服務辨識（{model or 'whisper-1'}）",
               "configured": True, "needs_download": False,
               "download_label": "不需下載模型（音訊送到你設定的辨識服務）"}
    else:
        stt = {"stage": "① 語音轉文字（辨識）", "engine": "尚未設定",
               "configured": False, "needs_download": None,
               "download_label": "官方字幕/聊天彈幕/搜尋/純文字/圖文不需要辨識模型；"
                                 "只有無官方字幕影片要辨識時，才需下載本地辨識模型或設定雲端辨識"}
    seq = fallback_sequence(cfg)
    kind = translate_template_kind(cfg)
    if kind and seq and seq[0] == "cloud":
        local_kind = kind.endswith("-local")
        tr = {"stage": "② 文字翻譯",
              "engine": translate_engine_label(cfg)
                        + ("；備援：既有供應商" if "existing" in seq else ""),
              "configured": True, "needs_download": local_kind,
              "download_label": ("本地模型需自行下載官方 GGUF 並啟動 llama.cpp/Ollama，"
                                 "本程式不打包權重；" + TEXT_ONLY_NOTE
                                 if local_kind else
                                 "不需下載模型（雲端翻譯只送文字）；" + TEXT_ONLY_NOTE)}
    elif kind and kind in ("plamo-cloud", "hymt-cloud") \
            and not (cfg.get("cloud_key") or "").strip():
        tr = {"stage": "② 文字翻譯",
              "engine": translate_engine_label(cfg)
                        + (f"；目前實際引擎：既有翻譯供應商（{cfg.get('translate_provider')}）"
                           if seq else ""),
              "configured": bool(seq), "needs_download": False,
              "download_label": "不需下載模型；填自己的金鑰（遮罩保存、不匯出）後啟用。"
                                + TEXT_ONLY_NOTE}
    elif is_index_translate(cfg) and seq and seq[0] == "cloud":
        tr = {"stage": "② 文字翻譯",
              "engine": "B站 AI 翻譯（Index-Translate-35B-A3B，雲端免金鑰）"
                        + ("；備援：既有供應商" if "existing" in seq else ""),
              "configured": True, "needs_download": False,
              "download_label": "不需下載模型（雲端翻譯只送文字，免金鑰公開 API）"}
    elif seq and seq[0] == "cloud":
        local_ep = _endpoint_is_local(cfg.get("cloud_endpoint"))
        tr = {"stage": "② 文字翻譯",
              "engine": f"{'本地服務' if local_ep else '雲端'}翻譯（{cloud_model_for(cfg, 'translate')}）",
              "configured": True, "needs_download": local_ep,
              "download_label": ("本地服務需自行安裝並下載模型（如 Ollama pull），本程式不代下載"
                                 if local_ep else
                                 "不需下載模型（雲端翻譯只送文字）")}
    elif seq:
        local_ep = _endpoint_is_local(cfg.get("translate_endpoint"))
        _backup = ("；備援/精修：B站 AI 翻譯（Index-Translate）"
                   if is_index_translate(cfg) and "cloud" in seq else
                   f"；備援：{translate_engine_label(cfg)}"
                   if kind and "cloud" in seq else
                   "；備援：雲端翻譯" if "cloud" in seq else "")
        tr = {"stage": "② 文字翻譯",
              "engine": f"既有翻譯供應商 {cfg.get('translate_provider')}（{cfg.get('translate_model') or '-'}）" + _backup,
              "configured": True, "needs_download": local_ep,
              "download_label": ("本地服務需自行安裝並下載模型（如 Ollama pull），本程式不代下載"
                                 if local_ep else
                                 "不需下載模型（只送文字到翻譯服務）")}
    else:
        tr = {"stage": "② 文字翻譯", "engine": "尚未設定", "configured": False,
              "needs_download": None,
              "download_label": "設定雲端翻譯不需下載模型；本地翻譯服務才需自行下載模型"}
    return {"stt": stt, "translate": tr,
            "components": [
                {"name": "yt-dlp", "purpose": "串流擷取元件（抓公開音訊/查字幕軌，不是翻譯模型）"},
                {"name": "ffmpeg", "purpose": "串流擷取元件（音訊切塊/轉檔，不是翻譯模型）"},
                {"name": "Tesseract", "purpose": "OCR 語言包（截圖文字辨識，不是翻譯模型）"}],
            "no_official_options": [
                {"kind": "download_local_stt", "label": "下載本地辨識模型",
                 "next_step": "到設定選推薦的語音辨識模型（只下載一個）或元件頁下載 Breeze-ASR-25"},
                {"kind": "cloud_stt", "label": "設定雲端辨識",
                 "next_step": "到設定填雲端辨識模型（不需下載，音訊會送到該服務）"},
                {"kind": "official_chat_only", "label": "只看官方字幕與聊天",
                 "next_step": "不啟動音訊辨識：開播放器 CC 看官方字幕、聊天室/彈幕照常翻譯"}]}

def provider_readiness(cfg):
    # 狀態與實際一致：雲端辨識模型已填時 STT 算就緒；翻譯依備援順序判定
    # （只用雲端時只有本地供應商不算就緒，反之亦然）。
    cfg = effective_stt_cfg(cfg)
    missing = []
    if cfg.get("stt_provider") in (None, "none", ""):
        missing.append("① 語音轉文字（辨識 STT）尚未設定：無官方字幕影片三選一——"
                       "下載本地辨識模型（語音辨識模型，不是翻譯模型）／"
                       "設定雲端辨識（不需下載）／只看官方字幕與聊天；"
                       "雲端翻譯已設定時不需下載翻譯模型")
    if cfg.get("stt_provider") == "breeze-asr":
        if not breeze_status()["downloaded"]:
            missing.append(f"Breeze-ASR-25 模型（語音辨識模型，不是翻譯模型；"
                           f"元件頁一鍵下載，{BREEZE['size_label']}，用途台灣華語辨識）")
        if not breeze_language_ok(cfg.get("source_lang")):
            missing.append("Breeze-ASR-25 不適用目前來源語言（只優化台灣華語＋英文，"
                           "請改自動/繁體中文或切回一般 Whisper）")
        try:
            import faster_whisper  # noqa
        except Exception:
            missing.append("faster-whisper（pip install faster-whisper，Breeze-ASR 需要）")
    if not translate_available(cfg):
        missing.append("② 文字翻譯供應商（設定頁選擇並填寫；雲端翻譯不需下載模型；"
                       "備援順序目前為"
                       + FALLBACK_LABELS.get(cfg.get("fallback_order") or "local_first", "") + "）")
    if not find_tool("yt-dlp"):
        missing.append("yt-dlp（串流擷取元件，抓公開音訊，不是翻譯模型；元件頁一鍵下載）")
    if not find_tool("ffmpeg"):
        missing.append("ffmpeg（串流擷取元件，音訊切塊，不是翻譯模型；元件頁一鍵下載）")
    return missing


# ---------- v1.4.0 四功能：對話 / 語音 / 畫面截圖文字 / 雲端整合 ----------
# 邊界：本地版沒有內建 OCR、沒有內建模型。OCR 二選一：本機 tesseract（需自行安裝＋
# 語言包）或雲端視覺模型（OpenAI 相容，需自備端點/模型/金鑰）；依現況只推薦一條。
# 語音/對話錄音由瀏覽器麥克風錄下上傳本程式，再用既有 STT 供應商辨識＋翻譯；
# 瀏覽器麥克風通常只在 localhost 或 https 可用，區網 http 可能被瀏覽器封鎖（UI 明示）。
OCR_LANG_PACKS = {"chi_tra": "繁體中文", "jpn": "日文", "kor": "韓文", "eng": "英文"}
TESSERACT_INSTALL_HINT = ("安裝步驟（Windows）：1) 到 UB Mannheim 的 Tesseract 官方安裝頁"
    "（github.com/UB-Mannheim/tesseract/wiki）下載安裝程式；2) 安裝時在語言包勾選"
    "繁體中文（chi_tra）、日文（jpn）、韓文（kor）、英文（eng）；"
    "3) 安裝後重開本程式，或在設定頁填 tesseract.exe 完整路徑。")
CLOUD_SETUP_HINT = ("設定步驟：到「設定」頁「雲端（OpenAI 相容）」填端點（例 https://api.openai.com/v1）、"
    "模型名稱與你的金鑰，按儲存後再按連線測試。金鑰只存本機 data/config.json、遮罩顯示。")
STT_SETUP_HINT = ("下一步：到「設定」頁選一個 STT 供應商——台灣華語推薦 Breeze-ASR-25"
    "（元件頁下載模型）、日文等其他語言推薦 faster-whisper（pip install faster-whisper），"
    "或填雲端 OpenAI 相容端點＋STT 模型；儲存後回來再錄音。")
TRANSLATE_SETUP_HINT = ("下一步：到「設定」頁設定翻譯——填雲端 OpenAI 相容端點/模型/金鑰，"
    "或選既有翻譯供應商（Ollama/LM Studio 的 OpenAI 相容端點、LibreTranslate）；儲存後再試。")

def _recommend_stt_model(source_lang):
    # 依來源語言只推薦一個模型、只下載那一個，不列一排讓使用者猜。
    lang = (source_lang or "auto").split("-")[0]
    if lang == "zh":
        return {"id": "breeze-asr", "provider": "breeze-asr", "model": BREEZE["model_label"],
                "label": "Breeze-ASR-25（台灣華語，聯發科）",
                "why": "台灣華語＋英文最佳、直接輸出繁體；只下載這一個模型（約 1.5 GB，元件頁一鍵下載）。",
                "next_step": "先 pip install faster-whisper，再到元件頁按「下載並套用 Breeze-ASR-25」。"}
    if lang == "ja":
        return {"id": "faster-whisper-small", "provider": "faster-whisper", "model": "small",
                "label": "faster-whisper small（日文推薦）",
                "why": "日文辨識準確度優先；本地版沒有 App 的 Moonshine 日文引擎，"
                       "small 是本地版日文只下載一個的推薦（CPU int8 可跑，首次使用自動下載模型）。",
                "next_step": "pip install faster-whisper 後，在設定頁套用推薦即可，首次辨識會下載 small。"}
    if lang == "en":
        return {"id": "faster-whisper-base", "provider": "faster-whisper", "model": "base",
                "label": "faster-whisper base（英文推薦）",
                "why": "英文用 base 已足夠且快；只下載這一個模型。",
                "next_step": "pip install faster-whisper 後，在設定頁套用推薦即可，首次辨識會下載 base。"}
    return {"id": "faster-whisper-small", "provider": "faster-whisper", "model": "small",
            "label": "faster-whisper small（多語推薦）",
            "why": "來源語言未定或為其他語言時，small 多語準確度較穩；只下載這一個模型。",
            "next_step": "pip install faster-whisper 後，在設定頁套用推薦即可，首次辨識會下載 small。"}

def recommend_stt_model(source_lang):
    rec = _recommend_stt_model(source_lang)
    engine = next((e for e in STT_ENGINES if e["id"] == rec["provider"]), None)
    rec["engine_label"] = engine["label"] if engine else rec["provider"]
    rec["engine_reason"] = engine["why"] if engine else ""
    rec["engines"] = STT_ENGINES
    return rec

FALLBACK_LABELS = {"local_first": "本機/既有優先，失敗退回雲端",
                   "cloud_first": "雲端優先，失敗退回本機/既有",
                   "local_only": "只用本機/既有供應商",
                   "cloud_only": "只用雲端"}
CLOUD_COST_NOTE = ("費用與隱私：雲端服務會收到你送出的文字/圖片/音訊，可能依用量收費；"
                   "本地服務（Ollama/LM Studio/127.0.0.1）不離開電腦、免費。"
                   "金鑰只存本機 data/config.json、遮罩顯示、匯出/匯入不含，請勿貼到聊天或公開場合。")

def cloud_model_for(cfg, purpose="translate"):
    """三用途分開模型：翻譯 / 視覺 OCR / 語音辨識。視覺留空用翻譯模型；
    翻譯留空時退回舊版 cloud_model（相容 v1.4.0 設定）。"""
    cfg = cfg or {}
    if purpose == "stt":
        return (cfg.get("cloud_stt_model") or "").strip()
    if purpose == "vision":
        return (cfg.get("cloud_vision_model") or "").strip() or cloud_model_for(cfg, "translate")
    return (cfg.get("cloud_translate_model") or "").strip() or (cfg.get("cloud_model") or "").strip()

def cloud_configured(cfg, purpose="translate"):
    if purpose in ("vision", "stt") and translate_template_kind(cfg):
        return False  # 純文字模型不送圖片/音訊
    return bool((cfg.get("cloud_endpoint") or "").strip() and cloud_model_for(cfg, purpose))

def effective_stt_cfg(cfg):
    # STT 未選但雲端填了 STT 模型時，用雲端端點/金鑰當 OpenAI 相容 STT（不假設 chat 模型可辨識）
    cfg = dict(cfg)
    if cfg.get("stt_provider") in (None, "none", "") and (cfg.get("cloud_endpoint") or "").strip() \
            and (cfg.get("cloud_stt_model") or "").strip() \
            and not translate_template_kind(cfg):
        cfg["stt_provider"] = "openai"
        cfg["stt_endpoint"] = cfg["cloud_endpoint"]
        cfg["stt_model"] = cfg["cloud_stt_model"]
        if cfg.get("cloud_key"): cfg["stt_key"] = cfg["cloud_key"]
    return cfg

def fallback_sequence(cfg):
    """依備援順序回傳要嘗試的路線清單（只含已設定的）：cloud / existing。
    預設 local_first（預設本地、省費用）；cloud_only/local_only 不退回另一邊。"""
    order = cfg.get("fallback_order") or "local_first"
    cloud = cloud_configured(cfg, "translate")
    _host = (urllib.parse.urlparse(cfg.get("cloud_endpoint") or "")
             .hostname or "").lower()
    if _host == "index-translate.bilibili.com" and \
            cfg.get("index_translate_enabled") is False:
        cloud = False  # B站 AI 翻譯已停用：保留設定但不送出
    no_key = translate_template_kind(cfg) in ("plamo-cloud", "hymt-cloud") \
        and not (cfg.get("cloud_key") or "").strip()
    if no_key:
        cloud = False  # 範本已套用但未填金鑰：不送出，退回原引擎/原文
    existing = cfg.get("translate_provider") not in (None, "none", "")
    seq = {"cloud_first": ["cloud", "existing"], "local_first": ["existing", "cloud"],
           "cloud_only": ["cloud"], "local_only": ["existing"]}.get(order, ["existing", "cloud"])
    out = [r for r in seq if (cloud if r == "cloud" else existing)]
    if no_key and existing and "existing" not in out:
        # 套用時無既有供應商被設 cloud_only，之後才設定既有供應商：
        # 雲端根本不能跑（未填金鑰），退回原引擎而非全滅。
        out.append("existing")
    return out

def translate_available(cfg):
    return bool(fallback_sequence(cfg))

def _retryable(e):
    code = getattr(e, "code", None)
    if code is None:
        m = re.search(r"\b(401|403|400|404|429|5\d\d)\b", str(e))
        code = int(m.group(1)) if m else None
    if code is not None:
        return code == 429 or code >= 500
    return isinstance(e, (urllib.error.URLError, TimeoutError, ConnectionError, OSError)) \
        or "connection" in str(e).lower() or "timed out" in str(e).lower()

def parse_sse_chat(lines):
    """解析 OpenAI 相容串流（SSE）回傳，組出完整文字。"""
    parts = []
    for raw in lines:
        line = raw.decode("utf-8", "ignore") if isinstance(raw, bytes) else str(raw)
        line = line.strip()
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if payload == "[DONE]":
            break
        try:
            d = json.loads(payload)
            delta = d["choices"][0].get("delta") or d["choices"][0].get("message") or {}
            if delta.get("content"):
                parts.append(delta["content"])
        except Exception:
            continue
    return "".join(parts).strip()

def _http_sse_lines(url, data, headers=None, timeout=60):
    req = urllib.request.Request(url, data=json.dumps(data).encode(), method="POST",
                                 headers=_request_headers(url, headers))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "ignore").splitlines()
    except urllib.error.HTTPError as e:
        raise HttpStatusError(e.code) from None

INDEX_TRANSLATE_HOST = "index-translate.bilibili.com"
_index_translate_lock = threading.Lock()  # 併發 1：免費公開 API 自我節流

def is_index_translate(cfg):
    """是否真的在用 B站 AI 翻譯：端點主機必須是 Index-Translate 且未停用。
    只有供應商標籤是 bilibili-index、端點卻是別家時不冒充（範本套用失敗
    或手改端點的殘留狀態）；停用後不送出。舊設定缺旗標視為已啟用
    （_migrate_legacy 會補 True）。"""
    cfg = cfg or {}
    if cfg.get("index_translate_enabled") is False:
        return False
    host = (urllib.parse.urlparse(cfg.get("cloud_endpoint") or "")
            .hostname or "").lower()
    return host == INDEX_TRANSLATE_HOST

def translate_template_kind(cfg):
    """依端點＋模型辨識純文字翻譯格式；本地靠模型名含 plamo/hy-mt。
    回 plamo-cloud/hymt-cloud/plamo-local/hymt-local 或 ""。"""
    cfg = cfg or {}
    ep = _normalize_endpoint(cfg.get("cloud_endpoint") or "").lower()
    if ep == PLAMO_ENDPOINT:
        return "plamo-cloud"
    if ep in (HYMT_ENDPOINT_SG, HYMT_ENDPOINT_GZ):
        return "hymt-cloud"
    if _endpoint_is_local(cfg.get("cloud_endpoint")):
        model = cloud_model_for(cfg, "translate").lower()
        if "plamo" in model:
            return "plamo-local"
        if "hy-mt" in model or "hy_mt" in model:
            return "hymt-local"
    return ""

def is_text_only_translate(cfg):
    return bool(translate_template_kind(cfg))

def translate_engine_label(cfg):
    """實際引擎白話名稱（設定卡/診斷/狀態共用同一真相）。"""
    kind = translate_template_kind(cfg)
    if not kind:
        return ""
    model = cloud_model_for(cfg, "translate")
    key = bool((cfg.get("cloud_key") or "").strip())
    if kind == "plamo-cloud":
        return (f"PLaMo 3 Translate（{model}）" if key else
                f"PLaMo 3 Translate（{model}）範本已套用，未填金鑰（目前退回原引擎或原文）")
    if kind == "hymt-cloud":
        node = "新加坡" if _normalize_endpoint(
            cfg.get("cloud_endpoint") or "") == HYMT_ENDPOINT_SG else "廣州"
        return (f"Hy-MT3（{model}／{node}）" if key else
                f"Hy-MT3（{model}／{node}）範本已套用，未填金鑰（目前退回原引擎或原文）")
    if kind == "plamo-local":
        return f"本地 PLaMo（{model}）"
    return f"本地 Hy-MT3（{model}）"

def plamo_target_lang(target_code):
    """PLaMo target_lang：繁中 zh-hant（不可 zh-TW）、簡中 zh-hans。"""
    return {"zh-TW": "zh-hant", "zh-CN": "zh-hans", "": "zh-hant",
            None: "zh-hant"}.get(target_code, target_code)

def hymt_target_name(target_code):
    """Hy-MT3 語言全稱（不用代碼）：繁中寫繁体中文、日文寫日语。"""
    return {"zh-TW": "繁体中文", "zh-CN": "简体中文", "ja": "日语",
            "en": "英语", "ko": "韩语", "es": "西班牙语", "fr": "法语",
            "de": "德语", "vi": "越南语", "th": "泰语",
            "id": "印度尼西亚语", "ar": "阿拉伯语", "ru": "俄语",
            "yue": "粤语"}.get(target_code, "繁体中文")

def _glossary_pairs(glossary):
    if isinstance(glossary, dict):
        return [(str(a), str(b)) for a, b in glossary.items() if a and b]
    return [(str(a), str(b)) for a, b in (glossary or []) if a and b]

def _context_text(context):
    """context 可為字串或 [(原文, 譯文)] 前文 pairs，只供理解不重翻。"""
    if isinstance(context, str):
        return context.strip()
    lines = []
    for item in (context or []):
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            src, dst = str(item[0] or ""), str(item[1] or "")
            lines.append(f"{src}（{dst}）" if dst else src)
        elif item:
            lines.append(str(item))
    return "；".join(x for x in lines if x)

def hymt_prompt(text, target_code, glossary=None, context=None):
    """Hy-MT3 官方中文 prompt：術語/背景格式、語言用全稱。"""
    target = hymt_target_name(target_code)
    terms = _glossary_pairs(glossary)
    ctx = _context_text(context)
    out = ""
    if terms:
        out += "参考下面的翻译：\n" + "".join(
            f"{a} 翻译成 {b}\n" for a, b in terms)
    if ctx:
        out += (f"【背景信息】\n{ctx}\n"
                f"请结合背景信息将以下文本翻译为 {target}。\n"
                f"【待翻译文本】\n{text}")
    else:
        out += (f"将以下文本翻译为 {target}，"
                f"注意只需要输出翻译后的结果，不要额外解释：\n{text}")
    return out

def build_translate_body(kind, model, text, target_code, glossary=None,
                         context=None, source_lang=None):
    """組官方格式 request body。省略 source_lang=自動偵測；
    temperature 0（PLaMo 官方預設；Hy-MT3 官方建議 0.7，
    字幕穩定採 0，非官方建議值）。"""
    body = {"model": (model or "").strip(), "temperature": 0}
    terms = _glossary_pairs(glossary)
    ctx = _context_text(context)
    if kind == "plamo-cloud":
        # 不可 system role、不可 tools；原文放最後 user message。
        kwargs = {"target_lang": plamo_target_lang(target_code)}
        if source_lang and source_lang != "auto":
            kwargs["source_lang"] = plamo_target_lang(source_lang) \
                if source_lang.startswith("zh") else source_lang
        if ctx:
            kwargs["context"] = ctx
        if terms:
            kwargs["glossary"] = [{"source": a, "target": b}
                                  for a, b in terms]
        body["chat_template_kwargs"] = kwargs
        body["messages"] = [{"role": "user", "content": text}]
    elif kind == "plamo-local":
        # 本地 GGUF 無法傳 chat_template_kwargs，用
        # [plamo-translate] leading system 寫法；target 明示 zh-hant
        # （省略時本地預設只日英互譯）。
        sys_text = "[plamo-translate]\n"
        sys_text += f"target_lang={plamo_target_lang(target_code)}\n"
        if source_lang and source_lang != "auto":
            src = plamo_target_lang(source_lang) \
                if source_lang.startswith("zh") else source_lang
            sys_text += f"source_lang={src}\n"
        for a, b in terms:
            sys_text += f"glossary={a} => {b}\n"
        if ctx:
            sys_text += "---\n" + ctx
        body["messages"] = [
            {"role": "system", "content": sys_text.strip()},
            {"role": "user", "content": text}]
    else:  # hymt-cloud / hymt-local
        body["messages"] = [{"role": "user", "content": hymt_prompt(
            text, target_code, terms, ctx)}]
    return body

def friendly_template_error(kind, exc):
    """HTTP 錯誤白話化（不含金鑰）；回 RuntimeError 保留 code。"""
    who = {"plamo-cloud": "PLaMo", "plamo-local": "本地 PLaMo",
           "hymt-cloud": "Hy-MT3", "hymt-local": "本地 Hy-MT3"}.get(kind, "翻譯")
    code = getattr(exc, "code", None)
    if code is None:
        m = re.search(r"\b(400|401|402|403|404|429|5\d\d)\b", str(exc))
        code = int(m.group(1)) if m else None
    tail = "已退回原引擎（有設定時）或顯示原文。"
    if code == 402 and kind == "hymt-cloud":
        msg = ("HTTP 402：Hy-MT3 模型尚未在騰訊雲控制台開通"
               "（或額度不足），" + tail)
    elif code in (401, 403):
        msg = (f"HTTP {code}：{who} 金鑰無效或無權限，"
               "請檢查金鑰（遮罩欄位）與節點是否對應，" + tail)
    elif code == 404:
        msg = f"HTTP 404：{who} 端點或模型名不存在，請檢查模型名，" + tail
    elif code == 429:
        msg = f"HTTP 429：{who} 請求太頻繁/額度受限，" + tail + "稍後再試。"
    elif code == 400:
        msg = f"HTTP 400：{who} 請求參數或模型不支援，請檢查模型名，" + tail
    elif code is not None and code >= 500:
        msg = f"HTTP {code}：{who} 服務暫時異常，" + tail
    elif kind.endswith("-local"):
        msg = (f"連不上{who}本地服務：{exc}。請確認 llama.cpp/Ollama 已啟動、"
               "模型已載入、位址與防火牆，" + tail)
    else:
        return exc
    err = RuntimeError(msg)
    err.code = code
    return err

def index_translate_system_prompt(target_lang, glossary=None,
                                  prompt_kind="subtitle"):
    """官方 prompt 只寫「中文」會輸出簡體；繁中必須明寫台灣用語。
    字幕/聊天彈幕/一般文字分開 prompt。"""
    lang_rule = target_lang_rule(target_lang)
    if prompt_kind == "chat":
        system = (f"你是直播聊天/彈幕翻譯。請將以下聊天訊息翻譯為{lang_rule}，"
                  "保留口語語氣、表情符號與專有名詞，只輸出譯文，"
                  "不要解釋、不要加引號。")
    elif prompt_kind == "text":
        system = (f"請將以下文本翻譯為{lang_rule}，直接輸出翻譯結果，"
                  "不要進行任何解釋。保留專有名詞、段落與格式。")
    else:  # subtitle
        system = (f"你是字幕翻譯。請將以下字幕翻譯為{lang_rule}，"
                  "只輸出譯文，不要解釋。保留專有名詞；若輸入是編號逐行，"
                  "必須逐行對應、保留相同行數、順序與編號，不可合併、"
                  "省略或新增行。" + SUBTITLE_PUNCT_RULE)
    if glossary:
        system += " 術語表（必須照用）：" + "；".join(
            f"{x}→{y}" for x, y in glossary.items())
    return system

def translate_batch_size(cfg):
    # Index-Translate 批次 10–20 句較划算（實測 15 句約 6.5 秒）
    return 15 if is_index_translate(cfg) else 8

def _cloud_payload_send(payload, cfg, timeout=None):
    endpoint = (cfg.get("cloud_endpoint") or "").strip().rstrip("/")
    headers = {"User-Agent": "AILiveTranslate/" + VERSION + " (Windows local)"}
    if cfg.get("cloud_key"): headers["Authorization"] = "Bearer " + cfg["cloud_key"]
    eff_timeout = timeout if timeout else _clamp_num(cfg.get("cloud_timeout"), 5, 300, 60)
    retries = int(_clamp_num(cfg.get("cloud_retries"), 0, 5, 1))
    # Index-Translate 併發 1（免費公開 API 自我節流）；其他供應商不鎖
    _lock_ctx = _index_translate_lock if is_index_translate(cfg) else threading.Lock()
    _lock_ctx.acquire()
    try:
        return _cloud_chat_attempts(payload, endpoint, headers, cfg,
                                    eff_timeout, retries)
    finally:
        _lock_ctx.release()

def _cloud_chat(messages, cfg, timeout=None, purpose="translate"):
    endpoint = (cfg.get("cloud_endpoint") or "").strip().rstrip("/")
    model = cloud_model_for(cfg, purpose)
    if not endpoint or not model:
        label = {"translate": "翻譯", "vision": "視覺 OCR", "stt": "語音辨識"}.get(purpose, purpose)
        raise RuntimeError(f"尚未設定雲端端點/{label}模型。" + CLOUD_SETUP_HINT)
    index = is_index_translate(cfg)
    payload = {"model": model,
               "temperature": 0 if index else
               _clamp_num(cfg.get("cloud_temperature"), 0, 2, 0.2),
               "messages": messages}
    if index:
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    return _cloud_payload_send(payload, cfg, timeout=timeout)

def _template_chat(text, cfg, target_lang, glossary=None, context=None,
                   source_lang=None, timeout=None):
    """PLaMo/Hy-MT3 官方格式呼叫（雲端/本地）。錯誤白話化，
    不含金鑰；失敗由呼叫端退回原引擎並明示。"""
    kind = translate_template_kind(cfg)
    if not kind:
        raise RuntimeError("尚未套用 PLaMo/Hy-MT3 範本")
    if kind in ("plamo-cloud", "hymt-cloud") and not (cfg.get("cloud_key") or "").strip():
        raise RuntimeError(translate_engine_label(cfg)
                           + "；請到設定頁②填自己的金鑰（遮罩保存、不匯出）")
    payload = build_translate_body(
        kind, cloud_model_for(cfg, "translate"), text, target_lang,
        glossary=glossary, context=context, source_lang=source_lang)
    try:
        return _cloud_payload_send(payload, cfg, timeout=timeout)
    except Exception as e:
        raise friendly_template_error(kind, e) from None

def _cloud_chat_attempts(payload, endpoint, headers, cfg, eff_timeout, retries):
    last_err = None
    for attempt in range(retries + 1):
        try:
            if cfg.get("cloud_stream"):
                out = parse_sse_chat(_http_sse_lines(
                    endpoint + "/chat/completions", {**payload, "stream": True},
                    headers=headers, timeout=eff_timeout))
                if not out:
                    raise RuntimeError("雲端串流回傳空內容，請確認模型支援串流，或在設定關閉串流")
                return out
            d = _http_json(endpoint + "/chat/completions", payload,
                           headers=headers, timeout=eff_timeout)
            try:
                return d["choices"][0]["message"]["content"].strip()
            except Exception:
                raise RuntimeError("雲端服務回傳格式不符 OpenAI 相容 chat/completions，請確認端點與模型名稱")
        except Exception as e:
            last_err = e
            if attempt < retries and _retryable(e):
                time.sleep(min(0.3 * (2 ** attempt), 2.0))
                continue
            raise
    raise last_err  # pragma: no cover

def translate_with_fallback(text, source_lang, target_lang, cfg, context=None, glossary=None, prompt_kind="subtitle"):
    # 依備援順序嘗試（預設本機/既有優先）；第一條失敗退回下一條並明示，不無聲切換、不假裝成功。
    # 回傳 (譯文, via, warning)；via: cloud / existing
    if not text: return "", "", ""
    target_name = target_lang_rule(target_lang)
    cfg_t = dict(cfg); cfg_t["target_lang"] = target_lang
    if source_lang: cfg_t["source_lang"] = source_lang
    seq = fallback_sequence(cfg)
    if not seq:
        kind = translate_template_kind(cfg)
        if kind in ("plamo-cloud", "hymt-cloud") \
                and not (cfg.get("cloud_key") or "").strip():
            raise RuntimeError(translate_engine_label(cfg)
                               + "；請到設定頁②填自己的金鑰（遮罩保存、不匯出），"
                               "或設定既有翻譯供應商作備援。")
        raise RuntimeError("尚未設定翻譯供應商（備援順序目前為"
                           + FALLBACK_LABELS.get(cfg.get("fallback_order") or "local_first", "")
                           + "）。" + TRANSLATE_SETUP_HINT)
    errors = []
    for route in seq:
        try:
            if route == "cloud" and translate_template_kind(cfg):
                # PLaMo/Hy-MT3 官方格式；來源自動偵測（不傳 source_lang），
                # 上下文/術語走官方 context/glossary 或術語/背景格式。
                def _call_template(extra=""):
                    ctx = _context_text(context)
                    if extra:
                        ctx = (ctx + "；" + extra) if ctx else extra
                    return _template_chat(text, cfg, target_lang,
                                          glossary=glossary, context=ctx)
                out = finalize_traditional(
                    _call_template(), target_lang,
                    retry_fn=lambda: _call_template(
                        "上一版譯文仍含簡體字或粵語書面語，必須全部改為"
                        "繁體中文（台灣）並使用台灣詞彙，嚴禁簡體字與粵語書面語"))
            elif route == "cloud":
                if is_index_translate(cfg):
                    system = index_translate_system_prompt(target_lang, glossary, prompt_kind)
                else:
                    system = (f"你是翻譯。把使用者文字翻成{target_name}，"
                              "只輸出譯文，不要解釋。保留專有名詞。"
                              + (SUBTITLE_PUNCT_RULE
                                 if prompt_kind == "subtitle" else ""))
                    if glossary:
                        system += " 術語表（必須照用）：" + "；".join(
                            f"{a}→{b}" for a, b in glossary.items())
                if context:
                    system += CONTEXT_RULE
                def _call_cloud(sys_text):
                    messages = [{"role": "system", "content": sys_text}]
                    for src_ctx, dst_ctx in (context or []):
                        messages += [{"role": "user", "content": src_ctx},
                                     {"role": "assistant", "content": dst_ctx}]
                    messages.append({"role": "user", "content": text})
                    return _cloud_chat(messages, cfg, purpose="translate")
                out = finalize_traditional(
                    _call_cloud(system), target_lang,
                    retry_fn=lambda: _call_cloud(
                        system + "上一版譯文仍含簡體字或粵語書面語，必須全部改為"
                        "繁體中文（台灣）並使用台灣詞彙，嚴禁簡體字與粵語書面語。"))
            else:
                try:
                    out = translate_text(text, cfg_t, context=context, glossary=glossary)
                except TypeError:
                    out = translate_text(text, cfg_t)  # 相容舊簽名/測試替身
            if target_lang == "zh-TW" and cantonese_residual(out):
                raise RuntimeError("譯文含粵語書面語（"
                                   + "、".join(cantonese_residual(out))
                                   + "），不符合繁體中文（台灣），已改用備援引擎")
            warning = ""
            if errors:
                cloud_label = translate_engine_label(cfg) or "雲端"
                failed = cloud_label if seq[0] == "cloud" else "本機/既有供應商"
                used = cloud_label if route == "cloud" else f"既有翻譯供應商（{cfg.get('translate_provider')}）"
                warning = f"{failed}翻譯失敗（{errors[0]}），已退回{used}"
            return out, route, warning
        except Exception as e:
            errors.append(str(e))
    if len(seq) == 1 and seq[0] == "cloud":
        raise RuntimeError(f"雲端翻譯失敗：{errors[0]}。備援順序目前為只用雲端，"
                           "請檢查雲端端點/模型/金鑰（設定頁可連線測試），或改備援順序並設定既有翻譯供應商。")
    raise RuntimeError("翻譯失敗：" + "；".join(errors)
                       + "。請到設定頁連線測試檢查端點/金鑰/模型。")

def translate_any(text, cfg):
    """管線/插件共用：依備援順序翻譯（雲端或既有供應商）。
    兩邊都未設定時交給 translate_text 拋出明確的未設定錯誤。"""
    if not fallback_sequence(cfg):
        return translate_text(text, cfg)
    return TRANSLATOR.translate(text, cfg)


# ---------- v1.6.7 雙軌精修字幕 / 搜尋結果翻譯 / 發言草稿語氣 ----------
# 雙軌原則：快速軌（既有引擎）即時顯示、永不等待精修；精修軌只在使用者
# 已啟用 Bilibili Index-Translate 範本時才送出（文字送 Bilibili，免費公開
# API 無限流/條款/SLA 保證），批次依前後文/角色名/術語表重譯，回來只
# 替換對應句，原文與快速譯文保留可查。編號/行數對齊驗證：不一致逐句
# 重試，仍失敗保留快速譯文，不跳動錯位、不假裝精修成功。限流/逾時/
# 離線自動降載停用精修一段時間並明示，快速軌不受影響。
REFINE_BATCH_SIZE = 10        # 批次句數（實測 15 句約 6.5 秒；10 句兼顧延遲）
REFINE_FLUSH_SECONDS = 6.0    # 最舊一句等待上限，湊不滿也送
REFINE_MAX_PENDING = 60       # 佇列上限，超過丟最舊（保留快速譯文並計數）
REFINE_TIMEOUT = 35.0         # 精修批次逾時（秒）
REFINE_COOLDOWN = 120.0       # 降載停用秒數
REFINE_FAIL_LIMIT = 3         # 連續失敗達此數也降載
REFINE_ENGINE_LABEL = "Index-Translate 精修"
CHAT_SEND_TONES = {"polite": "禮貌", "casual": "口語", "fan": "粉絲聊天"}
CHAT_SEND_TONE_RULES = {
    "polite": "禮貌客氣、用敬語與完整句，適合對主播與不熟的觀眾說話",
    "casual": "自然口語、像朋友聊天，不要太正式也不要失禮",
    "fan": "粉絲聊天室語氣：短句、活潑，可保留常見聊天縮寫與表情符號，"
           "但不要過度刷屏式重複",
}

def refine_engine_label(cfg):
    if is_index_translate(cfg):
        return REFINE_ENGINE_LABEL
    label = translate_engine_label(cfg)
    return (label.split("（")[0] + " 精修") if label else ""

def refine_available(cfg):
    """回 (可用, 原因)。只有已啟用 Index/PLaMo/Hy-MT3 範本才送精修。"""
    cfg = cfg or {}
    if cfg.get("refine_enabled") is False:
        return False, "精修已關閉（影片頁「雙軌精修」開關），只顯示快速譯文"
    kind = translate_template_kind(cfg)
    if not is_index_translate(cfg) and not kind:
        return False, ("精修只在已啟用 B站 AI 翻譯（Index-Translate）／PLaMo／Hy-MT3 範本時送出；"
                       "目前未啟用，只顯示快速譯文")
    if kind in ("plamo-cloud", "hymt-cloud") \
            and not (cfg.get("cloud_key") or "").strip():
        return False, translate_engine_label(cfg) + "，只顯示快速譯文"
    if not cloud_configured(cfg, "translate"):
        return False, "精修端點/模型未設定完整，只顯示快速譯文"
    who = "Index-Translate" if is_index_translate(cfg) \
        else translate_engine_label(cfg)
    return True, f"精修開啟：快速譯文先顯示，{who} 批次精修後替換對應句"

def parse_numbered_translations(text):
    """解析「編號. 譯文」逐行回傳，回 {編號: 譯文}（空譯文不收）。"""
    parts = {}
    for line in (text or "").splitlines():
        m = re.match(r"\s*(\d+)[.、)]\s*(.*)", line)
        if m and m.group(2).strip():
            parts[int(m.group(1))] = m.group(2).strip()
    return parts

def _numbered_translate(texts, cfg, target_lang, system, prompt_kind="text",
                        chat_fn=None, timeout=None):
    """編號逐行批次翻譯＋對齊驗證。回與 texts 等長的 list，失敗處為 None
    （呼叫端保留原文/快速譯文）。批次行數/編號不一致時逐句重試一次。
    chat_fn(messages, cfg) 可注入測試替身；正式走既有供應商路線。"""
    texts = [t or "" for t in texts]
    out = [None] * len(texts)
    idx = [i for i, t in enumerate(texts) if t.strip()]
    if not idx:
        return out
    if chat_fn is None and translate_template_kind(cfg):
        # PLaMo/Hy-MT3 官方格式逐句（搜尋/留言/聊天批次共用），
        # 術語表走 glossary/術語格式；單句失敗保留原文不卡整體。
        glossary = parse_glossary((cfg or {}).get("glossary_text"))
        for i in idx:
            try:
                single = _template_chat(texts[i], cfg, target_lang,
                                        glossary=glossary, timeout=timeout)
                if single and single.strip():
                    out[i] = finalize_traditional(single.strip(), target_lang)
            except Exception:
                out[i] = None
        return out
    def call(messages):
        if chat_fn is not None:
            return chat_fn(messages, cfg)
        seq = fallback_sequence(cfg)
        if "cloud" in seq and (is_index_translate(cfg)
                               or seq[0] == "cloud"):
            return _cloud_chat(messages, cfg, timeout=timeout,
                               purpose="translate")
        # 既有供應商：把 system 指令併入文字（LibreTranslate 無 system，
        # 對齊失敗會走逐句重試，仍失敗保留原文並明示）
        joined = "\n".join(m["content"] for m in messages
                           if m["role"] == "user")
        cfg_t = dict(cfg); cfg_t["target_lang"] = target_lang
        return translate_text(joined, cfg_t)
    if len(idx) > 1:
        numbered = "\n".join(f"{n + 1}. {texts[i]}"
                             for n, i in enumerate(idx))
        try:
            joined = call([{"role": "system", "content": system},
                           {"role": "user", "content": numbered}])
            parts = parse_numbered_translations(joined)
            for n, i in enumerate(idx):
                if parts.get(n + 1):
                    out[i] = finalize_traditional(parts[n + 1], target_lang)
            if target_lang == "zh-TW" and any(
                    v and traditional_quality_issues(v) for v in out):
                _s2t_note("detected"); _s2t_note("retries")
                joined2 = call([{"role": "system", "content": system +
                                 "上一版譯文仍含簡體字或粵語書面語，必須全部改為"
                                 "繁體中文（台灣）並使用台灣詞彙，嚴禁簡體字與粵語書面語。"},
                                {"role": "user", "content": numbered}])
                parts2 = parse_numbered_translations(joined2)
                for n, i in enumerate(idx):
                    if parts2.get(n + 1):
                        cand = to_traditional(parts2[n + 1])
                        if out[i] is None or len(traditional_quality_issues(cand)) < \
                                len(traditional_quality_issues(out[i] or "")):
                            out[i] = cand
                if any(v and traditional_quality_issues(v) for v in out):
                    _s2t_note("residual")
        except Exception:
            pass  # 批次失敗改逐句，單句失敗不卡整體
    for i in idx:
        if out[i] is None:
            try:
                single = call([{"role": "system", "content": system},
                               {"role": "user", "content": texts[i]}])
                # 逐句回傳若仍帶編號前綴，剝掉
                single = re.sub(r"^\s*\d+[.、)]\s*", "",
                                (single or "").strip())
                if single:
                    out[i] = finalize_traditional(
                        single, target_lang,
                        retry_fn=lambda: re.sub(
                            r"^\s*\d+[.、)]\s*", "",
                            (call([{"role": "system", "content": system +
                                    "上一版譯文仍含簡體字或粵語書面語，必須全部改為"
                                    "繁體中文（台灣）並使用台灣詞彙，嚴禁簡體字與粵語書面語。"},
                                   {"role": "user", "content": texts[i]}])
                             or "").strip()))
            except Exception:
                out[i] = None
    return out

def refine_system_prompt(cfg, target_lang, kind="subtitle",
                         context_before=None, context_after=None):
    glossary = parse_glossary((cfg or {}).get("glossary_text"))
    prompt_kind = "chat" if kind == "chat" else "subtitle"
    system = index_translate_system_prompt(target_lang, glossary, prompt_kind)
    system += (" 這是精修重譯：快速譯文已先顯示，你依前後文修正語氣、"
               "代名詞、俚語/梗與術語一致性；角色名與專有名詞照術語表，"
               "沒有術語表時前後文出現過的譯法要一致。"
               "輸入是編號逐行原文，輸出必須同編號逐行譯文，"
               "行數與編號不可增減、合併或省略。")
    def fmt(ctx):
        return "；".join(f"{s}（{t}）" if t else s
                         for s, t in (ctx or []) if s)
    before, after = fmt(context_before), fmt(context_after)
    if before:
        system += f" 前文（只供理解，不要輸出）：{before}。"
    if after:
        system += f" 後文（只供理解，不要輸出）：{after}。"
    return system

def refine_batch_translate(items, cfg, context_before=None,
                           context_after=None, kind="subtitle",
                           chat_fn=None):
    """items: [{id, source, fast}]。回 {id: 精修譯文}（只含成功且與快速
    譯文不同者；相同或失敗不回，呼叫端保留快速譯文）。整批連線失敗
    （逐句也全失敗且有例外）時拋出最後例外供降載判定。"""
    target = (cfg or {}).get("target_lang") or "zh-TW"
    errors = []
    if translate_template_kind(cfg) and chat_fn is None:
        # PLaMo/Hy-MT3 官方格式逐句精修：前後文走 context/背景、
        # 術語表走 glossary/術語格式，只翻該句。
        glossary = parse_glossary((cfg or {}).get("glossary_text"))
        ctx_parts = []
        for label, ctx in (("前文", context_before), ("後文", context_after)):
            text_ctx = _context_text(ctx)
            if text_ctx:
                ctx_parts.append(f"{label}（只供理解，不要輸出）：{text_ctx}")
        ctx = "；".join(ctx_parts)
        results = []
        for it in items:
            try:
                refined = _template_chat(
                    it["source"], cfg, target, glossary=glossary,
                    context=ctx, timeout=REFINE_TIMEOUT)
                results.append(finalize_traditional(
                    (refined or "").strip(), target) or None)
            except Exception as e:
                errors.append(e)
                results.append(None)
        if items and all(r is None for r in results) and errors:
            raise errors[-1]
        out = {}
        for it, refined in zip(items, results):
            if refined and refined.strip() and refined.strip() != (it.get("fast") or "").strip():
                out[it["id"]] = refined.strip()
        return out
    system = refine_system_prompt(cfg, target, kind,
                                  context_before, context_after)
    def tracking_chat(messages, c):
        try:
            if chat_fn is not None:
                return chat_fn(messages, c)
            return _cloud_chat(messages, c, timeout=REFINE_TIMEOUT,
                               purpose="translate")
        except Exception as e:
            errors.append(e)
            raise
    results = _numbered_translate([it["source"] for it in items], cfg,
                                  target, system, prompt_kind=kind,
                                  chat_fn=tracking_chat)
    if items and all(r is None for r in results) and errors:
        raise errors[-1]
    out = {}
    for it, refined in zip(items, results):
        if refined and refined.strip() and refined.strip() != (it.get("fast") or "").strip():
            out[it["id"]] = refined.strip()
    return out

def _refine_error_kind(e):
    msg = str(e)
    code = getattr(e, "code", None)
    if code is None:
        m = re.search(r"\b(412|429)\b", msg)
        code = int(m.group(1)) if m else None
    if code in (412, 429):
        return "rate_limited"
    if isinstance(e, (TimeoutError,)) or "timed out" in msg.lower() \
            or "逾時" in msg:
        return "timeout"
    if isinstance(e, (urllib.error.URLError, ConnectionError, OSError)) \
            or "connection" in msg.lower() or "name or service" in msg.lower():
        return "offline"
    return "error"

class RefineEngine:
    """精修佇列：批次送 Index-Translate，結果以 apply_fn(id, refined,
    meta) 替換對應句。apply_fn 回 False 表示該句已不在顯示/逐字稿
    （換場次等），計數明示不錯位。"""
    def __init__(self, name):
        self.name = name
        self.lock = threading.Lock()
        self.pending = []          # [{id, source, fast, kind, priority, ts, seq, apply_fn, meta}]
        self.history = []          # [{seq, source, translated}] 前後文
        self.seq = 0
        self.cache = {}
        self.stats = {"submitted": 0, "refined": 0, "kept_fast": 0,
                      "dropped": 0, "cache_hits": 0, "batches": 0,
                      "failures": 0, "degraded": 0, "stale": 0}
        self.last_error = ""
        self.last_latency_ms = 0
        self.disabled_until = 0.0
        self.cfg = dict(DEFAULTS)
        self.chat_fn = None        # 測試注入
        self._thread = None
        self._wake = threading.Event()
    def reset(self):
        with self.lock:
            self.pending = []; self.history = []; self.seq = 0
            self.stats = {k: 0 for k in self.stats}
            self.last_error = ""; self.disabled_until = 0.0
    def status(self, cfg=None):
        cfg = cfg or self.cfg
        ok, reason = refine_available(cfg)
        with self.lock:
            disabled = max(0.0, self.disabled_until - time.time())
            return {"name": self.name, "enabled": cfg.get("refine_enabled")
                    is not False, "available": ok and disabled <= 0,
                    "reason": (f"精修已自動降載停用（{self.last_error}），"
                               f"約 {int(disabled)} 秒後自動恢復；"
                               "快速譯文不受影響" if disabled > 0 else reason),
                    "engine": refine_engine_label(cfg) if ok else "",
                    "pending": len(self.pending),
                    "batch_size": REFINE_BATCH_SIZE,
                    "flush_seconds": REFINE_FLUSH_SECONDS,
                    "last_latency_ms": self.last_latency_ms,
                    "last_error": self.last_error,
                    "disabled_seconds": int(disabled),
                    "stats": dict(self.stats)}
    def submit(self, item_id, source, fast, cfg, apply_fn, kind="subtitle",
               priority=False, meta=None):
        """回狀態字串：pending/cached/off/degraded/dropped/duplicate。"""
        source = (source or "").strip()
        if not source or not (fast or "").strip():
            return "off"
        ok, _reason = refine_available(cfg)
        if not ok:
            return "off"
        self.cfg = dict(cfg)
        target = cfg.get("target_lang") or "zh-TW"
        # 已是目標語言（快速譯文=原文且語系相同）不送精修，省額度
        if fast.strip() == source and detect_chat_lang(source) == target:
            return "off"
        with self.lock:
            if time.time() < self.disabled_until:
                self.stats["dropped"] += 1
                return "degraded"
            if any(p["id"] == item_id for p in self.pending):
                return "duplicate"
            self.seq += 1
            seq = self.seq
            self.history.append({"seq": seq, "source": source,
                                 "translated": fast})
            self.history = self.history[-40:]
            hit = self.cache.get((source, target))
            if hit is not None:
                self.stats["cache_hits"] += 1
                if hit and hit != fast.strip():
                    self.stats["refined"] += 1
                    cached = hit
                else:
                    self.stats["kept_fast"] += 1
                    return "cached"
            else:
                cached = None
                while len(self.pending) >= REFINE_MAX_PENDING:
                    victim = next((p for p in self.pending
                                   if not p["priority"]), None)
                    if victim is None:
                        self.stats["dropped"] += 1
                        return "dropped"
                    self.pending.remove(victim)
                    self.stats["dropped"] += 1
                self.pending.append(
                    {"id": item_id, "source": source, "fast": fast,
                     "kind": kind, "priority": bool(priority),
                     "ts": time.time(), "seq": seq,
                     "apply_fn": apply_fn, "meta": meta or {}})
                self.stats["submitted"] += 1
        if cached is not None:
            apply_fn(item_id, cached, meta or {})
            return "cached"
        self._ensure_worker()
        self._wake.set()
        return "pending"
    def _ensure_worker(self):
        if self._thread is None or not self._thread.is_alive():
            self._thread = threading.Thread(target=self._loop, daemon=True,
                                            name=f"refine-{self.name}")
            self._thread.start()
    def _loop(self):
        while True:
            self._wake.wait(timeout=0.5)
            self._wake.clear()
            try:
                while self._should_flush():
                    if self.process_once() == 0:
                        break
            except Exception:
                pass  # process_once 內部已計數降載；worker 不可死
    def _should_flush(self):
        with self.lock:
            if not self.pending:
                return False
            if time.time() < self.disabled_until:
                return False
            if len(self.pending) >= REFINE_BATCH_SIZE:
                return True
            return time.time() - self.pending[0]["ts"] >= REFINE_FLUSH_SECONDS
    def process_once(self, cfg=None, now=None):
        """送出一批精修（測試可直接呼叫）。回處理句數。"""
        now = now if now is not None else time.time()
        cfg = dict(cfg or self.cfg)
        with self.lock:
            if not self.pending or now < self.disabled_until:
                return 0
            batch = self.pending[:REFINE_BATCH_SIZE]
            self.pending = self.pending[len(batch):]
            seqs = [b["seq"] for b in batch]
            before = [(h["source"], h["translated"]) for h in self.history
                      if h["seq"] < min(seqs)][-3:]
            after = [(h["source"], h["translated"]) for h in self.history
                     if h["seq"] > max(seqs)][:3]
        kind = batch[0]["kind"]
        t0 = time.time()
        try:
            refined = refine_batch_translate(
                batch, cfg, context_before=before, context_after=after,
                kind=kind, chat_fn=self.chat_fn)
        except Exception as e:
            kind_err = _refine_error_kind(e)
            with self.lock:
                self.stats["failures"] += 1
                self.stats["kept_fast"] += len(batch)
                self.last_error = str(e)[:200]
                degrade = kind_err in ("rate_limited", "timeout", "offline") \
                    or self.stats["failures"] >= REFINE_FAIL_LIMIT
                if degrade:
                    self.disabled_until = now + REFINE_COOLDOWN
                    self.stats["degraded"] += 1
                    self.stats["dropped"] += len(self.pending)
                    self.pending = []
                    self.last_error = (f"{kind_err}：{str(e)[:160]}")
            return len(batch)
        target = cfg.get("target_lang") or "zh-TW"
        with self.lock:
            self.stats["batches"] += 1
            self.stats["failures"] = 0
            self.last_latency_ms = int((time.time() - t0) * 1000)
            for b in batch:
                self.cache[(b["source"], target)] = \
                    refined.get(b["id"], b["fast"].strip())
            while len(self.cache) > 500:
                self.cache.pop(next(iter(self.cache)), None)
        for b in batch:
            text = refined.get(b["id"])
            if text:
                applied = False
                try:
                    applied = bool(b["apply_fn"](b["id"], text, b["meta"]))
                except Exception:
                    applied = False
                with self.lock:
                    if applied:
                        self.stats["refined"] += 1
                    else:
                        self.stats["stale"] += 1
            else:
                with self.lock:
                    self.stats["kept_fast"] += 1
        return len(batch)

REFINE_SUBTITLE = RefineEngine("subtitle")
REFINE_CHAT = RefineEngine("chat")

# ---------- v1.6.7 搜尋結果翻譯（標題/簡介/頻道，批次＋快取去重） ----------
_search_translate_cache = {}
_search_translate_lock = threading.Lock()

def _search_translate_engine_label(cfg):
    if is_index_translate(cfg):
        return "Index-Translate"
    label = translate_engine_label(cfg)
    if label:
        return label
    seq = fallback_sequence(cfg)
    if seq and seq[0] == "cloud":
        return f"雲端（{cloud_model_for(cfg, 'translate')}）"
    return f"既有翻譯供應商（{cfg.get('translate_provider')}）"

def translate_search_results(results, cfg, target_lang=None, chat_fn=None):
    """批次翻譯搜尋結果標題/簡介/頻道（UP主）。原文保留在原欄位，
    譯文放 *_translated；失敗保留原文不擋搜尋播放。回 (results, info)。"""
    cfg = dict(cfg or {})
    target = target_lang or cfg.get("target_lang") or "zh-TW"
    cfg["target_lang"] = target
    out = [dict(r) for r in (results or [])]
    info = {"enabled": cfg.get("search_translate_enabled") is not False,
            "target_lang": target, "translated_fields": 0,
            "converted_fields": 0, "cache_hits": 0, "deduped": 0,
            "batches": 0, "ms": 0, "engine": "", "error": "", "note": ""}
    if not out:
        return out, info
    if not info["enabled"]:
        info["note"] = "搜尋結果翻譯已關閉，顯示原文"
        return out, info
    if chat_fn is None and not translate_available(cfg):
        info["error"] = "尚未設定翻譯供應商，搜尋結果顯示原文"
        info["note"] = info["error"] + "；設定後重新搜尋即可翻譯，不影響播放"
        return out, info
    t0 = time.time()
    fields = ("title", "channel", "description")
    # 收集待翻文字：去重、已是目標語言不送、簡中→繁中本地轉換不送供應商
    wanted = {}   # text -> [(result_idx, field)]
    total_fields = 0
    for i, r in enumerate(out[:30]):
        for f in fields:
            text = (r.get(f) or "").strip()
            if not text:
                continue
            total_fields += 1
            if f == "description":
                text = text[:160]
            lang = detect_chat_lang(text)
            if lang == target or chat_text_kind(text) != "text":
                continue
            if lang == "zh-CN" and target == "zh-TW":
                r[f + "_translated"] = finalize_traditional(text, target)
                info["converted_fields"] += 1
                continue
            wanted.setdefault(text, []).append((i, f))
    info["deduped"] = total_fields - len(wanted) - info["converted_fields"]
    sig = (cfg.get("cloud_endpoint"), cloud_model_for(cfg, "translate"),
           cfg.get("translate_provider"), cfg.get("translate_model"))
    to_send = []
    with _search_translate_lock:
        for text in wanted:
            hit = _search_translate_cache.get((text, target, sig))
            if hit is not None:
                info["cache_hits"] += 1
                for i, f in wanted[text]:
                    out[i][f + "_translated"] = hit
                    info["translated_fields"] += 1
            else:
                to_send.append(text)
    if to_send:
        system = (index_translate_system_prompt(target, prompt_kind="text")
                  if is_index_translate(cfg) else
                  f"你是翻譯。把使用者文字翻成{target_lang_rule(target)}，"
                  "只輸出譯文，不要解釋。保留專有名詞。")
        system += (" 這是搜尋結果的標題/簡介/頻道名，輸入是編號逐行，"
                   "輸出必須同編號逐行譯文，行數與編號不可增減合併；"
                   "頻道名/UP主名是專名，音譯或保留原名皆可但要一致。")
        bs = translate_batch_size(cfg)
        for start in range(0, len(to_send), bs):
            chunk = to_send[start:start + bs]
            info["batches"] += 1
            try:
                translated = _numbered_translate(
                    chunk, cfg, target, system, prompt_kind="text",
                    chat_fn=chat_fn, timeout=30)
            except Exception as e:
                translated = [None] * len(chunk)
                info["error"] = str(e)[:200]
            for text, tr in zip(chunk, translated):
                if tr and tr.strip():
                    with _search_translate_lock:
                        _search_translate_cache[(text, target, sig)] = tr.strip()
                        while len(_search_translate_cache) > 500:
                            _search_translate_cache.pop(
                                next(iter(_search_translate_cache)), None)
                    for i, f in wanted[text]:
                        out[i][f + "_translated"] = tr.strip()
                        info["translated_fields"] += 1
                elif not info["error"]:
                    info["error"] = "部分欄位翻譯失敗，已保留原文"
    info["ms"] = int((time.time() - t0) * 1000)
    info["engine"] = _search_translate_engine_label(cfg) \
        if (info["translated_fields"] or to_send) else ""
    if info["translated_fields"] or info["converted_fields"]:
        info["note"] = (f"搜尋結果已翻譯（{info['engine'] or '簡轉繁'}，"
                        f"{info['translated_fields'] + info['converted_fields']} 欄位"
                        f"，快取命中 {info['cache_hits']}，{info['ms']}ms）；"
                        "可切換原文/譯文，點結果播放不受影響")
    elif info["error"]:
        info["note"] = f"搜尋結果翻譯失敗（{info['error']}），已保留原文，不影響搜尋與播放"
    else:
        info["note"] = "搜尋結果已是目標語言，顯示原文"
    return out, info

def translate_search_keyword(query, target_lang, cfg):
    """關鍵字先翻預覽（簡中/日/英），不偷改：回譯文供使用者確認修改。"""
    query = (query or "").strip()
    if target_lang not in ("zh-CN", "ja", "en"):
        raise ValueError("關鍵字翻譯目標只支援簡體中文/日文/英文")
    if not query:
        raise ValueError("請先輸入關鍵字")
    if detect_chat_lang(query) == target_lang:
        return {"original": query, "translated": query,
                "target_lang": target_lang, "engine": "",
                "note": "關鍵字已是目標語言，不需翻譯"}
    if target_lang == "zh-CN" and detect_chat_lang(query) == "zh-TW":
        pass  # 繁→簡沒有本地對照表，走供應商
    translated, via, warning = translate_with_fallback(
        query, "auto", target_lang, cfg, prompt_kind="text")
    return {"original": query, "translated": translated.strip(),
            "target_lang": target_lang,
            "engine": ("Index-Translate" if is_index_translate(cfg)
                       else translate_engine_label(cfg) or via),
            "warning": warning,
            "note": "這是預覽譯文，可修改；按下「用譯文搜尋」才會用它搜尋，"
                    "原關鍵字不會被偷改"}

def draft_translate(text, source_lang, target_lang, tone, cfg):
    """發言草稿：中文→直播語言，語氣禮貌/口語/粉絲聊天。只回預覽，
    不自動送出（沿用複製貼上邊界）。"""
    text = (text or "").strip()
    if not text:
        raise ValueError("請先輸入要說的話")
    if tone not in CHAT_SEND_TONES:
        tone = "casual"
    if target_lang not in LANGS:
        raise ValueError(f"不支援的目標語言：{target_lang}")
    rule = CHAT_SEND_TONE_RULES[tone]
    kind = translate_template_kind(cfg)
    if is_index_translate(cfg):
        system = index_translate_system_prompt(target_lang, prompt_kind="chat")
    else:
        system = (f"你是直播聊天發言翻譯。把使用者文字翻成"
                  f"{target_lang_rule(target_lang)}，只輸出譯文，"
                  "不要解釋、不要加引號。保留表情符號與專有名詞。")
    system += f" 語氣要求：{rule}（{CHAT_SEND_TONES[tone]}）。"
    seq = fallback_sequence(cfg)
    if not seq:
        raise RuntimeError("尚未設定翻譯供應商。" + TRANSLATE_SETUP_HINT)
    errors = []
    for route in seq:
        try:
            if route == "cloud" and kind:
                # 官方格式；語氣走 context/背景（PLaMo form 僅日文目標，
                # 禮貌語氣可另帶，但統一 context 較一致）
                out = _template_chat(
                    text, cfg, target_lang,
                    glossary=parse_glossary(cfg.get("glossary_text")),
                    context=f"語氣要求：{rule}（{CHAT_SEND_TONES[tone]}）")
                via = kind
            elif route == "cloud":
                out = _cloud_chat(
                    [{"role": "system", "content": system},
                     {"role": "user", "content": text}], cfg,
                    purpose="translate")
                via = "index-translate" if is_index_translate(cfg) else "cloud"
            else:
                cfg_t = dict(cfg); cfg_t["target_lang"] = target_lang
                out = translate_text(text, cfg_t, system_override=system)
                via = "existing"
            out = finalize_traditional((out or "").strip(), target_lang)
            if not out:
                raise RuntimeError("翻譯供應商回傳空譯文")
            warning = (f"第一條路線失敗（{errors[0]}），已退回{via}"
                       if errors else "")
            return {"translated": out, "tone": tone,
                    "tone_label": CHAT_SEND_TONES[tone], "via": via,
                    "warning": warning,
                    "note": "草稿預覽：確認/編輯後用複製貼上送出，"
                            "本程式不會自動送出"}
        except Exception as e:
            errors.append(str(e))
    raise RuntimeError("發言草稿翻譯失敗：" + "；".join(errors))


class ServiceTestError(RuntimeError):
    def __init__(self, message, checks):
        super().__init__(message)
        self.checks = checks

def service_test(endpoint, key="", wanted=None, timeout=20, key_required=False, label="服務"):
    """連線測試分項：位址 / 金鑰 / 模型（逐用途）。打 GET /models。
    回傳 {ok, endpoint, checks, models, models_count, note}；位址或金鑰明確失敗時
    仍回傳分項結果（ok=False），由呼叫端決定是否拋錯。"""
    endpoint = (endpoint or "").strip().rstrip("/")
    wanted = {k: v for k, v in (wanted or {}).items() if (v or "").strip()}
    checks = {"endpoint": {"ok": False, "detail": ""},
              "key": {"ok": None, "detail": ""},
              "models": {k: {"model": v, "found": None, "detail": ""} for k, v in wanted.items()}}
    parsed = urllib.parse.urlparse(endpoint)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        checks["endpoint"]["detail"] = "位址格式不正確：請填完整端點，例 https://api.openai.com/v1 或 http://127.0.0.1:11434/v1"
        checks["key"]["detail"] = "位址不正確，無法驗證金鑰"
        for m in checks["models"].values():
            m["detail"] = "位址不正確，無法確認模型"
        return {"ok": False, "endpoint": endpoint, "checks": checks, "models": [],
                "models_count": 0, "note": checks["endpoint"]["detail"]}
    if key_required and not key:
        checks["key"] = {"ok": False, "detail": "尚未填金鑰（此供應商需要金鑰；金鑰只存本機、遮罩顯示）"}
    headers = {}
    if key: headers["Authorization"] = "Bearer " + key
    try:
        d = _http_json(endpoint + "/models", headers=headers, timeout=timeout)
    except Exception as e:
        code = getattr(e, "code", None)
        if code is None:
            m = re.search(r"\b(401|402|403|412|429)\b", str(e))
            code = int(m.group(1)) if m else None
        if code == 412:
            checks["endpoint"] = {"ok": False,
                "detail": "Bilibili 服務暫時拒絕請求（HTTP 412，可能是流量"
                          "管制/限流）；不是金鑰問題，稍後再試，翻譯會退回既有引擎"}
            if checks["key"]["ok"] is None:
                checks["key"] = {"ok": True,
                                 "detail": "免金鑰公開端點（412 與金鑰無關）"}
        elif code == 402:
            checks["endpoint"] = {"ok": True, "detail": f"位址可連通（{endpoint}）"}
            checks["key"] = {"ok": False,
                             "detail": "模型尚未開通或額度不足（HTTP 402）：請到供應商控制台開通模型（Hy-MT3 需開通），或檢查額度"}
        elif code in (401, 403):
            checks["endpoint"] = {"ok": True, "detail": f"位址可連通（{endpoint}）"}
            checks["key"] = {"ok": False,
                             "detail": f"金鑰被拒絕（HTTP {code}）：請確認金鑰正確、未過期，且屬於這個端點的帳號（Hy-MT3 兩站金鑰不互通）"}
        else:
            checks["endpoint"] = {"ok": False,
                                  "detail": f"連不上 {endpoint}：{e}。請確認位址、服務是否已啟動（本地服務）、網路與防火牆"}
            if checks["key"]["ok"] is None:
                checks["key"]["detail"] = "位址連不上，無法驗證金鑰"
        for m in checks["models"].values():
            m["detail"] = "無法取得模型清單，不能確認（仍可手填模型名稱）"
        return {"ok": False, "endpoint": endpoint, "checks": checks, "models": [],
                "models_count": 0,
                "note": checks["key"]["detail"] if code in (401, 402, 403) else checks["endpoint"]["detail"]}
    ids = [m.get("id") for m in (d.get("data") or []) if isinstance(m, dict) and m.get("id")]
    checks["endpoint"] = {"ok": True, "detail": f"位址可連通（{endpoint}）"}
    if checks["key"]["ok"] is None:
        checks["key"] = {"ok": True,
                         "detail": "金鑰可用" if key else "此服務未要求金鑰（本地服務通常免金鑰）"}
    labels = {"translate": "翻譯", "vision": "視覺 OCR", "stt": "語音辨識", "model": "模型"}
    for purpose, m in checks["models"].items():
        if not ids:
            m["detail"] = "服務未回傳模型清單，無法確認；請手填正確模型名稱"
        elif m["model"] in ids:
            m["found"] = True
            m["detail"] = f"{labels.get(purpose, purpose)}模型「{m['model']}」在清單中"
        else:
            m["found"] = False
            m["detail"] = (f"{labels.get(purpose, purpose)}模型「{m['model']}」不在服務清單中"
                           "（部分服務不列全部模型），請確認名稱，或按「取得模型清單」挑選")
    missing = [m["detail"] for m in checks["models"].values() if m["found"] is False]
    note = ("位址可連通，但模型未確認：" if missing else "連線成功。") + ("；".join(missing) if missing else
                          "模型在清單中。" if ids and wanted else
                          f"服務回傳 {len(ids)} 個模型。" if ids else "服務未回傳模型清單。")
    return {"ok": checks["key"]["ok"] is not False, "endpoint": endpoint, "checks": checks,
            "models": ids, "models_count": len(ids), "note": note}

def cloud_test(cfg, text_test=True):
    kind = translate_template_kind(cfg)
    if kind in ("plamo-cloud", "hymt-cloud") \
            and not (cfg.get("cloud_key") or "").strip():
        checks = {"endpoint": {"ok": None,
                               "detail": f"端點已預填（{cfg.get('cloud_endpoint')}），未填金鑰無法驗證"},
                  "key": {"ok": False,
                          "detail": "尚未填金鑰（填自己的金鑰，遮罩保存、不匯出）"},
                  "models": {"translate": {
                      "model": cloud_model_for(cfg, "translate"),
                      "found": None, "detail": "未填金鑰，無法確認模型"}}}
        raise ServiceTestError(
            translate_engine_label(cfg)
            + "；請填金鑰後再連線測試，不會假裝可用。", checks)
    tpl = PROVIDER_TEMPLATES.get(cfg.get("cloud_provider") or "custom", {})
    wanted = {"translate": cloud_model_for(cfg, "translate"),
              "vision": (cfg.get("cloud_vision_model") or "").strip(),
              "stt": cloud_model_for(cfg, "stt")}
    result = service_test(cfg.get("cloud_endpoint"), cfg.get("cloud_key") or "",
                          wanted=wanted, key_required=bool(tpl.get("key_required")),
                          label="雲端")
    result["model"] = wanted["translate"]
    tm = result["checks"]["models"].get("translate")
    result["model_found"] = tm["found"] if tm else None
    if is_index_translate(cfg) and text_test:
        # 一鍵連線測試：實際驗證文字翻譯；圖文只報端點/模型狀態（不送圖片省額度）
        result["key_required"] = False
        result["checks"]["key"] = {"ok": True,
            "detail": "免金鑰公開端點（不要求假金鑰）"}
        vm = result["checks"]["models"].get("vision")
        result["vision_test"] = {
            "ok": bool(vm and vm.get("found")),
            "detail": ("圖文視覺模型在清單中（用途：截圖圖文辨識/翻譯；"
                       "本次未送圖片測試）" if vm and vm.get("found") else
                       "圖文視覺模型未確認在清單中（用途：截圖圖文辨識/翻譯）")}
        try:
            t0 = time.time()
            sample = _cloud_chat([
                {"role": "system", "content":
                 index_translate_system_prompt("zh-TW", prompt_kind="text")},
                {"role": "user", "content": "昨日の配信、超面白かった"}],
                cfg, purpose="translate")
            result["text_test"] = {"ok": bool(sample), "sample": sample,
                "ms": int((time.time() - t0) * 1000),
                "detail": f"文字翻譯測試成功（{int((time.time()-t0)*1000)} ms）：{sample}"}
            result["note"] += ("；" + result["text_test"]["detail"]
                               + "；" + result["vision_test"]["detail"]
                               + "。文字/圖片會送 Bilibili，額度/限流/可用性無保證，失敗退回既有引擎。")
        except Exception as e:
            result["text_test"] = {"ok": False, "sample": "",
                "detail": f"文字翻譯測試失敗：{e}（可能限流/WAF/服務變更；失敗時退回既有引擎）"}
            result["note"] += "；" + result["text_test"]["detail"]
    elif kind and text_test:
        # 分項實翻：日文→繁體中文一句（官方格式）；不送圖片。
        result["key_required"] = kind in ("plamo-cloud", "hymt-cloud")
        try:
            t0 = time.time()
            sample = _template_chat("昨日の配信、超面白かった", cfg, "zh-TW")
            sample = finalize_traditional((sample or "").strip(), "zh-TW")
            ms = int((time.time() - t0) * 1000)
            result["text_test"] = {"ok": bool(sample), "sample": sample,
                "ms": ms,
                "detail": f"實際翻譯測試成功（日文→繁體中文，{ms} ms）：{sample}"}
            result["note"] += ("；" + result["text_test"]["detail"]
                               + "。" + TEXT_ONLY_NOTE
                               + "失敗時退回原引擎並明示。")
        except Exception as e:
            result["text_test"] = {"ok": False, "sample": "",
                "detail": f"實際翻譯測試失敗：{e}"}
            result["note"] += "；" + result["text_test"]["detail"]
    if not result["ok"]:
        raise ServiceTestError(
            f"雲端連線測試失敗：{result['note']}。請依分項結果修正位址/金鑰/模型；"
            "不會假裝雲端可用。", result["checks"])
    return result

def cloud_models(cfg):
    """取得 /models 清單供挑選；失敗時拋 ServiceTestError（UI 仍可手填）。"""
    result = cloud_test(cfg, text_test=False)
    return {"ok": True, "models": result["models"], "models_count": result["models_count"],
            "checks": result["checks"],
            "note": (f"取得 {result['models_count']} 個模型，可從下拉清單挑選或手填。"
                     if result["models"] else "服務未回傳模型清單，請手填模型名稱。")}

def find_tesseract(cfg=None):
    cfg = cfg or {}
    custom = (cfg.get("tesseract_path") or "").strip()
    if custom and Path(custom).exists(): return custom
    local = TOOLS / ("tesseract.exe" if os.name == "nt" else "tesseract")
    if local.exists(): return str(local)
    return shutil.which("tesseract")

def tesseract_status(cfg=None):
    cfg = cfg or load_config()
    exe = find_tesseract(cfg)
    langs = []
    if exe:
        try:
            r = subprocess.run([exe, "--list-langs"], capture_output=True, text=True, timeout=15)
            langs = [ln.strip() for ln in (r.stdout or "").splitlines()
                     if ln.strip() and not ln.lower().startswith("list of")]
        except Exception:
            langs = []
    have = [k for k in OCR_LANG_PACKS if k in langs]
    missing = [k for k in OCR_LANG_PACKS if k not in langs]
    return {"found": bool(exe), "path": exe, "langs": langs,
            "packs_have": have, "packs_missing": missing,
            "packs_label": "、".join(f"{OCR_LANG_PACKS[k]}（{k}）" for k in have) or "無",
            "install_hint": TESSERACT_INSTALL_HINT}

def ocr_status(cfg):
    tess = tesseract_status(cfg)
    cloud = cloud_configured(cfg, "vision")
    if tess["found"] and tess["packs_have"]:
        route, why = "tesseract", "本機已安裝 tesseract 且有語言包：免費、離線、圖片不離開電腦，推薦用這條。"
    elif cloud:
        route, why = "cloud", "本機沒有可用的 tesseract 語言包，但雲端已設定：推薦用雲端視覺模型（圖片會送到你設定的雲端服務，可能產生費用）。"
    else:
        route, why = "tesseract", "兩條都還沒就緒：推薦先裝本機 tesseract（免費、離線、圖片不外送）；不想安裝也可改設雲端視覺模型。"
    note = "本地版沒有內建 OCR；中/日/韓/英自動辨識依所選路線的語言包或視覺模型能力。"
    if translate_template_kind(cfg):
        note += (translate_engine_label(cfg).split("（")[0]
                 + " 是純文字模型，不送圖片；圖片先經本機 OCR，文字再翻譯。")
    return {"recommended_route": route, "recommend_reason": why, "tesseract": tess,
            "cloud_configured": cloud, "cloud_hint": CLOUD_SETUP_HINT,
            "note": note}

def ocr_tesseract(image_bytes, mime, cfg):
    st = tesseract_status(cfg)
    if not st["found"]:
        raise RuntimeError("本機尚未安裝 tesseract（本地版沒有內建 OCR）。" + TESSERACT_INSTALL_HINT +
                           " 或改用雲端視覺模型：" + CLOUD_SETUP_HINT)
    if not st["packs_have"]:
        raise RuntimeError("tesseract 已安裝但缺少中/日/韓/英語言包（目前語言包："
                           + ("、".join(st["langs"]) or "無") + "）。" + TESSERACT_INSTALL_HINT)
    ext = {".png": ".png", "image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp",
           "image/gif": ".gif", "image/bmp": ".bmp"}.get((mime or "").lower(), ".png")
    with tempfile.TemporaryDirectory(prefix="ailt-ocr-") as td:
        img = Path(td) / ("image" + ext); img.write_bytes(image_bytes)
        r = subprocess.run([st["path"], str(img), "stdout", "-l", "+".join(st["packs_have"])],
                           capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError("tesseract 辨識失敗：" + (r.stderr or "")[:300])
    return (r.stdout or "").strip()

def ocr_cloud(image_bytes, mime, cfg):
    if translate_template_kind(cfg):
        raise RuntimeError(translate_engine_label(cfg).split("（")[0]
                           + " 是純文字模型，不送圖片；請先用本機 tesseract OCR，"
                           "文字再交給它翻譯。")
    if not cloud_configured(cfg, "vision"):
        raise RuntimeError("尚未設定雲端視覺模型（本地版沒有內建 OCR）。" + CLOUD_SETUP_HINT +
                           " 或改用本機 tesseract：" + TESSERACT_INSTALL_HINT)
    mime = (mime or "image/png").split(";")[0].strip().lower()
    data_uri = f"data:{mime};base64," + base64.b64encode(image_bytes).decode()
    if is_index_translate(cfg):
        system = ("你是圖文辨識。只輸出圖片中的文字，保留原本行序與換行，"
                  "不要解釋、不要翻譯、不要補字。圖片會送到 Bilibili 處理。")
        user_text = "請辨識這張圖片的文字（中/日/韓/英自動），逐行輸出。"
    else:
        system = ("你是 OCR。只輸出圖片中的文字，保留換行，不要解釋、不要翻譯。"
                  "文字可能是繁體中文、日文、韓文或英文，自動辨識。")
        user_text = "請辨識這張圖片的文字（中/日/韓/英自動）。"
    return _cloud_chat([
        {"role": "system", "content": system},
        {"role": "user", "content": [
            {"type": "text", "text": user_text},
            {"type": "image_url", "image_url": {"url": data_uri}}]}], cfg, purpose="vision")

def ocr_image(image_bytes, mime, cfg, mode="auto"):
    # 回傳 (文字, route)；auto 依 ocr_status 只走推薦的那一條，失敗明示不偷偷換路（費用/隱私不同）
    route = mode if mode in ("tesseract", "cloud") else ocr_status(cfg)["recommended_route"]
    if route == "cloud":
        return ocr_cloud(image_bytes, mime, cfg), "cloud"
    return ocr_tesseract(image_bytes, mime, cfg), "tesseract"

def transcribe_audio_bytes_meta(audio, mime, cfg):
    # 瀏覽器麥克風錄音（webm/ogg/m4a/wav）上傳後端：非 wav 且 STT 非 OpenAI 相容時需 ffmpeg 轉換
    cfg = effective_stt_cfg(cfg)
    if cfg.get("stt_provider") in (None, "none", ""):
        raise RuntimeError("尚未設定 STT 語音辨識供應商，無法辨識錄音。" + STT_SETUP_HINT)
    mime = (mime or "audio/webm").split(";")[0].strip().lower()
    ext = {"audio/webm": ".webm", "audio/ogg": ".ogg", "audio/wav": ".wav",
           "audio/x-wav": ".wav", "audio/mpeg": ".mp3", "audio/mp3": ".mp3",
           "audio/mp4": ".m4a", "audio/x-m4a": ".m4a"}.get(mime, ".webm")
    with tempfile.TemporaryDirectory(prefix="ailt-mic-") as td:
        src = Path(td) / ("mic" + ext); src.write_bytes(audio)
        path = str(src)
        if ext != ".wav":
            ffmpeg = find_tool("ffmpeg")
            if ffmpeg:
                wav = Path(td) / "mic.wav"
                r = subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(src),
                                    "-ar", "16000", "-ac", "1", str(wav)],
                                   capture_output=True, text=True, timeout=60)
                if r.returncode == 0 and wav.exists(): path = str(wav)
                elif cfg.get("stt_provider") != "openai":
                    raise RuntimeError("ffmpeg 無法轉換錄音格式：" + (r.stderr or "")[:200] +
                                       "。請換瀏覽器重錄，或把 STT 改為 OpenAI 相容端點。")
            elif cfg.get("stt_provider") != "openai":
                raise RuntimeError("錄音不是 wav 且找不到 ffmpeg 轉換：請到元件頁下載 ffmpeg，"
                                   "或把 STT 改為 OpenAI 相容／雲端 STT。")
        return stt_transcribe_with_fallback(path, cfg)

def transcribe_audio_bytes(audio, mime, cfg):
    """相容舊呼叫：回 (text, lang)；新路徑用 _meta 取得實際引擎/退路。"""
    r = transcribe_audio_bytes_meta(audio, mime, cfg)
    return r["text"], r["language"]

# ---------- v1.6.14 官方開啟＋麥克風字幕（禁止轉載/不可嵌入替代路） ----------
# 邊界：官方開啟只開 Bilibili 官方頁，不代理、不抽串流、不繞禁止轉載/
# 地區/會員/付費。本地版沒有 WASAPI loopback/系統音訊擷取路徑（盤點：
# 只有瀏覽器麥克風 getUserMedia 與 yt-dlp/ffmpeg 公開串流擷取），
# 本模式實際來源＝瀏覽器麥克風聽喇叭聲，介面明示不要戴耳機。
MIC_SUBTITLE_STEPS = [
    "① 在 Bilibili 官方頁播放（開喇叭、不要戴耳機，耳機聲音麥克風聽不到）",
    "② 切回本頁（同一台電腦分頁切換即可），按「開始聆聽」並允許麥克風",
    "③ 麥克風聽喇叭聲音，即時辨識＋翻譯成下方大字幕（原文＋譯文）",
]
MIC_SUBTITLE_CATEGORIES = ("no_reprint", "region_or_pay", "no_episode",
                           "embed_params_incomplete")

def system_audio_status():
    """系統音訊盤點結果（誠實標示）：目前無 WASAPI loopback 路徑。"""
    return {"available": False, "source": "瀏覽器麥克風（getUserMedia）",
            "label": "實際來源：瀏覽器麥克風聽喇叭聲（本地版沒有系統音訊/WASAPI loopback 擷取，不假裝有）",
            "note": "請開喇叭、不要戴耳機（耳機聲音麥克風聽不到），"
                    "喇叭音量開大一點並靠近麥克風，辨識會比較準。"}

def mic_subtitle_offer(playback):
    """入口出現條件（純函式）：禁止轉載/地區付費/無集數/參數不完整才出現；
    可嵌入（ok/warn 一般）與影片不存在（官方頁也播不了）不出現。"""
    pb = playback or {}
    cat = pb.get("category") or ""
    available = cat in MIC_SUBTITLE_CATEGORIES
    return {"available": available, "category": cat,
            "title": "官方開啟＋麥克風字幕",
            "steps": list(MIC_SUBTITLE_STEPS) if available else [],
            "system_audio": system_audio_status(),
            "note": ("嵌入播不了時改用官方頁播放＋麥克風聽聲音出字幕；"
                     "只開官方頁，不繞過任何限制。"
                     if available else "")}

def mic_error_message(name):
    """麥克風錯誤白話對照（純函式，前端 micErrorText 同文案）。"""
    table = {
        "NotAllowedError": "麥克風權限被拒絕：請點瀏覽器網址列旁的麥克風/權限圖示改為「允許」，再按一次開始聆聽；若是用區網 http 開啟被封鎖，請改在電腦本機（127.0.0.1）開啟本頁。",
        "SecurityError": "瀏覽器因安全性封鎖麥克風（通常是區網 http）：請改在電腦本機（127.0.0.1）或 https 開啟本頁再試。",
        "NotFoundError": "找不到麥克風裝置：請確認麥克風已插上/已啟用（Windows 設定→系統→音效→輸入），再按一次開始聆聽。",
        "OverconstrainedError": "找不到符合條件的麥克風裝置：請確認麥克風已插上/已啟用，再按一次開始聆聽。",
        "NotReadableError": "麥克風被其他程式占用或讀不到：請關閉正在用麥克風的程式（會議/錄音軟體），再按一次開始聆聽。",
        "AbortError": "麥克風啟動被中斷：請再按一次開始聆聽；若一直失敗，重新整理本頁再試。",
        "NotSupportedError": "這個瀏覽器不支援麥克風錄音：請改用 Edge/Chrome 在電腦本機（127.0.0.1）開啟本頁。",
    }
    return table.get(name or "", "拿不到麥克風（%s）：請允許麥克風權限、確認裝置已插上，並在電腦本機（127.0.0.1）開啟本頁再試。" % (name or "未知錯誤"))

class MicSubtitleSession:
    """麥克風字幕狀態機＋斷句（純邏輯可測）：idle→listening→stopped/error。
    feed_text 依停頓/句末定稿並翻譯；無聲塊由呼叫端先擋（不進辨識）。"""
    def __init__(self):
        self.state = "idle"; self.segmenter = SentenceSegmenter()
        self.context = []; self.cues = []; self.error = ""
        self.chunks = 0; self.skipped_silence = 0; self.empty_results = 0
    def start(self):
        self.state = "listening"; self.error = ""
        self.segmenter.reset(); self.context = []; self.cues = []
        self.chunks = 0; self.skipped_silence = 0; self.empty_results = 0
        return self.snapshot()
    def stop(self):
        if self.state == "listening":
            self.state = "stopped"
        return self.snapshot()
    def fail(self, message):
        self.state = "error"; self.error = message or ""
        return self.snapshot()
    def snapshot(self):
        return {"state": self.state, "error": self.error,
                "chunks": self.chunks,
                "skipped_silence": self.skipped_silence,
                "empty_results": self.empty_results,
                "cues": len(self.cues),
                "partial": self.segmenter.partial}

MIC_SESSION = MicSubtitleSession()
_MIC_LOCK = threading.Lock()

EMBED_MIC_STEPS = [
    "① 在本頁播放影片並開喇叭（不要戴耳機，耳機聲音麥克風聽不到）",
    "② 按「開始 AI 語音翻譯」並允許麥克風（同一畫面完成，不必切官方頁）",
    "③ 麥克風聽喇叭聲音，即時辨識＋翻譯，字幕顯示在播放器與下方大字幕",
]

def embed_mic_offer(platform, playable, playback=None):
    """同頁麥克風字幕入口（純函式）：嵌入可播→same_page 同頁模式；
    禁止轉載等不可嵌入→official 官方開啟模式（v1.6.14）；
    其餘不可播（下架等）不出現。兩模式共用麥克風元件與引擎。"""
    official = mic_subtitle_offer(playback)
    if official["available"]:
        return {"available": True, "mode": "official",
                "title": "官方開啟＋麥克風字幕",
                "steps": list(MIC_SUBTITLE_STEPS),
                "system_audio": system_audio_status(),
                "note": official["note"]}
    if playable and platform in ("youtube", "twitch", "bilibili", "hls"):
        return {"available": True, "mode": "same_page",
                "title": "AI 語音翻譯（同頁麥克風字幕）",
                "steps": list(EMBED_MIC_STEPS),
                "system_audio": system_audio_status(),
                "note": ("影片在本頁播放出聲，麥克風聽喇叭即時辨識翻譯，"
                         "字幕疊在播放器上（全螢幕/放大也看得到）；"
                         "實際來源是瀏覽器麥克風聽喇叭聲，沒有系統音訊"
                         "擷取，不要戴耳機。")}
    return {"available": False, "mode": "", "title": "", "steps": [],
            "system_audio": system_audio_status(), "note": ""}

def mic_engine_labels(cfg):
    ov = engine_overview(cfg)
    missing = []
    if not ov["stt"]["configured"]:
        missing.append("①語音轉文字（辨識 STT）尚未設定：到設定頁下載"
                       "本地辨識模型（語音辨識模型，不是翻譯模型）或"
                       "設定雲端辨識（不需下載）")
    if not ov["translate"]["configured"]:
        missing.append("②文字翻譯尚未設定：到設定頁設定翻譯"
                       "（雲端翻譯不需下載模型，只送文字）")
    return {"stt_engine": ov["stt"]["engine"],
            "stt_configured": ov["stt"]["configured"],
            "stt_download_label": ov["stt"]["download_label"],
            "translate_engine": ov["translate"]["engine"],
            "translate_configured": ov["translate"]["configured"],
            "translate_download_label": ov["translate"]["download_label"],
            "missing": missing,
            "system_audio": system_audio_status(),
            "steps": list(MIC_SUBTITLE_STEPS),
            "embed_steps": list(EMBED_MIC_STEPS)}

def _mic_prepare_wav(audio, mime, cfg, td):
    """錄音→可辨識路徑＋語音量測。回 (path, stats|None)。
    非 wav 且有 ffmpeg 先轉 16k 單聲道 wav 並量測；無 ffmpeg 且
    STT 為 OpenAI 相容時原樣送（stats=None，靠前端音量門檻擋無聲，
    回應明示未量測）；其他引擎無 ffmpeg 明示下一步。"""
    mime = (mime or "audio/webm").split(";")[0].strip().lower()
    ext = {"audio/webm": ".webm", "audio/ogg": ".ogg", "audio/wav": ".wav",
           "audio/x-wav": ".wav", "audio/mpeg": ".mp3", "audio/mp3": ".mp3",
           "audio/mp4": ".m4a", "audio/x-m4a": ".m4a"}.get(mime, ".webm")
    src = Path(td) / ("mic" + ext); src.write_bytes(audio)
    if ext == ".wav":
        return str(src), wav_speech_stats(audio)
    ffmpeg = find_tool("ffmpeg")
    if ffmpeg:
        wav = Path(td) / "mic.wav"
        r = subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(src),
                            "-ar", "16000", "-ac", "1", str(wav)],
                           capture_output=True, text=True, timeout=60)
        if r.returncode == 0 and wav.exists():
            return str(wav), wav_speech_stats(wav.read_bytes())
        if cfg.get("stt_provider") != "openai":
            raise RuntimeError("ffmpeg 無法轉換錄音格式：" + (r.stderr or "")[:200]
                               + "。請換瀏覽器重試，或把 STT 改為 OpenAI 相容端點。")
        return str(src), None
    if cfg.get("stt_provider") != "openai":
        raise RuntimeError("錄音不是 wav 且找不到 ffmpeg 轉換：請到元件頁下載 ffmpeg（LGPL 外部元件、確認後下載），或把 STT 改為 OpenAI 相容／雲端 STT。")
    return str(src), None

def mic_subtitle_chunk(audio, mime, cfg, source_lang="auto",
                       target_lang="zh-TW", pause_after=None,
                       elapsed=None, final=False, session=None):
    """一塊麥克風錄音→字幕句。無聲不送辨識（不幻覺）；辨識沿用①STT、
    翻譯沿用②（含已啟用 B站 AI 翻譯）、斷句/繁體/句尾規則沿用。"""
    session = session if session is not None else MIC_SESSION
    cfg = effective_stt_cfg(cfg)
    labels = mic_engine_labels(cfg)
    if cfg.get("stt_provider") in (None, "none", ""):
        raise RuntimeError("尚未設定①語音轉文字（辨識 STT），麥克風字幕還不能用。" + STT_SETUP_HINT)
    if not translate_available(cfg):
        raise RuntimeError("尚未設定②文字翻譯，麥克風字幕還不能用。" + TRANSLATE_SETUP_HINT)
    cfg2 = dict(cfg); cfg2["source_lang"] = source_lang
    cfg2["target_lang"] = target_lang
    with tempfile.TemporaryDirectory(prefix="ailt-micsub-") as td:
        path, stats = _mic_prepare_wav(audio, mime, cfg2, td)
        measured = stats is not None
        if measured and not chunk_has_speech(stats):
            session.skipped_silence += 1
            return {"ok": True, "skipped_silence": True, "cues": [],
                    "partial": session.segmenter.partial,
                    "speech_s": round(stats["speech_s"], 2),
                    "rms": round(stats["rms"], 4), "measured": True,
                    "note": "這一塊沒有收到足夠聲音（語音約 %.2f 秒），已略過不送辨識，不產生幻覺字幕。請確認官方頁正在播放、喇叭有開且沒戴耳機。" % stats["speech_s"],
                    **labels, "session": session.snapshot()}
        session.chunks += 1
        _r = stt_transcribe_with_fallback(path, cfg2)
        text, lang = _r["text"], _r["language"]
        labels = {**labels, "stt_engine": _r["engine"],
                  "stt_engine_actual": _r["engine"],
                  "stt_fallback_used": _r["fallback_used"],
                  "stt_warning": _r["warning"]}
    text = (text or "").strip()
    if not text:
        session.empty_results += 1
        return {"ok": True, "skipped_silence": False, "cues": [],
                "partial": session.segmenter.partial, "language": lang or "",
                "speech_s": round(stats["speech_s"], 2) if stats else None,
                "rms": round(stats["rms"], 4) if stats else None,
                "measured": measured,
                "note": "有收到聲音，但這一塊辨識沒有回字（可能是音樂/音效或聲音太小）：請把喇叭開大一點、靠近麥克風，繼續播放即可，不用重按。",
                **labels, "session": session.snapshot()}
    start = float(elapsed) if elapsed is not None else None
    emitted = session.segmenter.feed(
        text, start=start,
        end=(start + (stats["duration_s"] if stats else 0)) if start is not None else None,
        pause_after=pause_after, final=final)
    cues = []
    for seg in emitted:
        src = seg["text"]
        translated, via, warning = translate_with_fallback(
            src, source_lang, target_lang, cfg,
            context=session.context[-2:] or None, prompt_kind="subtitle")
        cue = {"source": src, "translated": translated,
               "source_display": strip_terminal_period(src),
               "translated_display": strip_terminal_period(translated),
               "via": via, "warning": warning,
               "segment_reason": seg.get("reason", ""),
               "language": lang or source_lang}
        cues.append(cue); session.cues.append(cue)
        session.context.append((src, translated))
    return {"ok": True, "skipped_silence": False, "cues": cues,
            "partial": session.segmenter.partial,
            "recognized": text, "language": lang or source_lang,
            "speech_s": round(stats["speech_s"], 2) if stats else None,
            "rms": round(stats["rms"], 4) if stats else None,
            "measured": measured,
            "note": ("" if cues else "已辨識到原文，等待停頓/句末斷句定稿後顯示譯文（短碎片會與下一句合併）。")
                    + ("" if measured else "（本機無 ffmpeg 可量測音量，靠瀏覽器音量門檻擋無聲。）")
                    + (_r["warning"] or ""),
            **labels, "session": session.snapshot()}


# ---------- v1.6.17 一鍵本地模型自我測試 ----------
# 用內建已知答案測試音（SenseVoice 官方範例音，Apache-2.0，見
# THIRD_PARTY_NOTICES）走完整管線：引擎就緒檢查→載入/辨識原文與預期
# 對照判定→目前翻譯引擎翻繁中。不需麥克風、不改設定、不自動下載模型；
# 翻譯未設定明示「翻譯未設定」並引導 Index-Translate 免金鑰範本，
# 不把未設定判成模型故障；辨識步獨立判定。
SELFTEST_CASES = [
    {"id": "ja", "lang": "ja", "label": "日文",
     "file": "selftest_ja.wav",
     "expected": "うちの中学は弁当制で持っていけない場合は50円ぐらいの"
                 "学校販売のパンを買う",
     "keywords": ["学校販売", "パン", "50円", "中学"]},
    {"id": "zh", "lang": "zh-TW", "label": "中文",
     "file": "selftest_zh.wav",
     "expected": "開放時間早上9點至下午5點",
     "keywords": ["開放時間", "下午5點", "早上", "9點"]},
]
SELFTEST_DIR = BASE / "selftest"

def _selftest_norm(text):
    t = to_traditional(text or "")
    return re.sub(r"[\s，。、！？!?.,・…「」『』（）()]+", "", t)

def selftest_score(text, case):
    """辨識原文與預期對照判定（純函式）：關鍵字命中＋相似度。
    通過門檻：關鍵字命中>=2 或相似度>=0.55（小模型容錯，但不假裝）。"""
    import difflib
    got = _selftest_norm(text)
    exp = _selftest_norm(case["expected"])
    hits = [k for k in case["keywords"]
            if _selftest_norm(k) in got]
    sim = difflib.SequenceMatcher(None, got, exp).ratio() if got else 0.0
    return {"ok": bool(got) and (len(hits) >= 2 or sim >= 0.55),
            "keyword_hits": hits, "similarity": round(sim, 3)}

def stt_readiness(cfg):
    """目前選定辨識引擎是否就緒（不觸發下載）：回
    {ready, engine, missing[], next_step, size_label}。"""
    cfg = effective_stt_cfg(cfg or {})
    provider = cfg.get("stt_provider") or "none"
    model = cfg.get("stt_model") or ""
    engine = stt_engine_label(cfg)
    sizes = {"breeze-asr": "約 1.5 GB", "sherpa-onnx": "SenseVoice int8 約 239 MB",
             "faster-whisper": "small 約 500 MB／base 約 150 MB／tiny 約 75 MB",
             "whisper-cpp": "使用者自備 ggml 模型檔", "openai": "免下載"}
    out = {"ready": False, "engine": engine, "provider": provider,
           "model": model, "missing": [], "next_step": "",
           "size_label": sizes.get(provider, "")}
    import importlib.util
    if provider in (None, "none", ""):
        out["missing"] = ["尚未選辨識引擎（①語音轉文字）"]
        out["next_step"] = ("到設定頁①選一個引擎：中/英/日/韓/粵推薦 "
                            "SenseVoice（約 239 MB，模型目錄一鍵下載）；"
                            "多語用 faster-whisper small（約 500 MB）；"
                            "台灣華語用 Breeze-ASR-25（約 1.5 GB，元件頁下載）；"
                            "或設定雲端 STT（免下載，音訊會送到該服務）。")
    elif provider == "sherpa-onnx":
        mid = model if catalog_entry(model) else "sensevoice-int8"
        st = sherpa_model_status(mid)
        if not st["runtime_installed"]:
            out["missing"].append("sherpa-onnx 套件未安裝")
        if not st["downloaded"]:
            out["missing"].append(f"辨識模型 {mid} 未下載（約 239 MB）")
        out["ready"] = not out["missing"]
        out["next_step"] = ("" if out["ready"] else
                            "到設定頁①模型目錄：先 pip install sherpa-onnx，"
                            "再按下載 SenseVoice（約 239 MB）後重測。")
    elif provider == "breeze-asr":
        if importlib.util.find_spec("faster_whisper") is None:
            out["missing"].append("faster-whisper 套件未安裝")
        if not breeze_status()["downloaded"]:
            out["missing"].append("Breeze-ASR-25 模型未下載（約 1.5 GB）")
        out["ready"] = not out["missing"]
        out["next_step"] = ("" if out["ready"] else
                            "到元件頁下載 Breeze-ASR-25（約 1.5 GB）並 "
                            "pip install faster-whisper 後重測；"
                            "只測台灣華語可用 SenseVoice（約 239 MB）。")
    elif provider == "faster-whisper":
        if importlib.util.find_spec("faster_whisper") is None:
            out["missing"].append("faster-whisper 套件未安裝")
        elif not _fw_model_cached(model or "small"):
            out["missing"].append(
                f"faster-whisper 模型 {model or 'small'} 尚未下載快取"
                f"（{out['size_label']}；自我測試不自動下載）")
        out["ready"] = not out["missing"]
        out["next_step"] = ("" if out["ready"] else
                            "先 pip install faster-whisper，並在影片翻譯"
                            "或元件流程觸發一次模型下載（small 約 500 MB）"
                            "後重測；或改選 SenseVoice（約 239 MB）。")
    elif provider == "whisper-cpp":
        exe = cfg.get("whisper_cpp_path") or ""
        mdl = cfg.get("whisper_model_path") or ""
        if not exe or not Path(exe).exists():
            out["missing"].append("whisper.cpp 執行檔路徑不存在")
        if not mdl or not Path(mdl).exists():
            out["missing"].append("whisper.cpp 模型檔路徑不存在")
        out["ready"] = not out["missing"]
        out["next_step"] = ("" if out["ready"] else
                            "到設定頁進階區填正確的 whisper.cpp 執行檔與"
                            "模型檔路徑。")
    elif provider == "openai":
        if not (cfg.get("stt_endpoint") or "").strip():
            out["missing"].append("STT 端點未填")
        if not model:
            out["missing"].append("STT 模型未填")
        out["ready"] = not out["missing"]
        out["next_step"] = ("" if out["ready"] else
                            "到設定頁填 OpenAI 相容音訊端點與辨識模型"
                            "（免下載，測試音會送到該服務）。")
    else:
        out["missing"] = [f"未知辨識引擎：{provider}"]
        out["next_step"] = "到設定頁①重新選一個辨識引擎。"
    return out

_selftest_state = {"running": False, "cancel": False, "steps": [],
                   "verdict": "", "verdict_label": "", "started": 0,
                   "engine": "", "translate_engine": ""}
_selftest_lock = threading.Lock()

def _selftest_step(name, status, detail="", ms=None, extra=None):
    step = {"name": name, "status": status, "detail": detail, "ms": ms}
    if extra:
        step.update(extra)
    with _selftest_lock:
        for i, s in enumerate(_selftest_state["steps"]):
            if s["name"] == name:
                _selftest_state["steps"][i] = step
                return step
        _selftest_state["steps"].append(step)
    return step

def selftest_snapshot():
    with _selftest_lock:
        return {"running": _selftest_state["running"],
                "steps": [dict(s) for s in _selftest_state["steps"]],
                "verdict": _selftest_state["verdict"],
                "verdict_label": _selftest_state["verdict_label"],
                "engine": _selftest_state["engine"],
                "translate_engine": _selftest_state["translate_engine"]}

def run_selftest(cfg):
    """同步跑自我測試（背景執行緒呼叫；步驟即時寫入 _selftest_state）。
    回 verdict：all_pass/stt_pass_translate_fail/stt_pass_translate_unset/
    stt_fail/not_ready/cancelled。"""
    cfg = dict(cfg or {})
    t_all = time.time()
    readiness = stt_readiness(cfg)
    with _selftest_lock:
        _selftest_state.update(steps=[], verdict="", verdict_label="",
                               engine=readiness["engine"],
                               translate_engine=engine_overview(cfg)
                               ["translate"]["engine"])
    _selftest_step("檢查辨識引擎就緒",
                   "ok" if readiness["ready"] else "fail",
                   (f"{readiness['engine']} 已就緒"
                    if readiness["ready"] else
                    "未就緒：" + "；".join(readiness["missing"])
                    + "。下一步：" + readiness["next_step"]),
                   ms=int((time.time() - t_all) * 1000),
                   extra={"size_label": readiness["size_label"]})
    if not readiness["ready"]:
        verdict, label = "not_ready", "未就緒：辨識引擎還沒準備好（見第一步下一步）"
        with _selftest_lock:
            _selftest_state.update(verdict=verdict, verdict_label=label)
        return verdict
    cases = SELFTEST_CASES
    if readiness["provider"] == "breeze-asr":
        cases = [c for c in SELFTEST_CASES if c["id"] == "zh"]
        _selftest_step("案例選擇", "ok",
                       "Breeze-ASR-25 只適用台灣華語＋英文，本次只測中文案例"
                       "（日文請改 SenseVoice/faster-whisper 再測）")
    stt_ok = True
    ja_text = ""
    for case in cases:
        if _selftest_state["cancel"]:
            _selftest_step(f"辨識{case['label']}測試音", "fail", "已取消")
            with _selftest_lock:
                _selftest_state.update(verdict="cancelled",
                                       verdict_label="已取消自我測試")
            return "cancelled"
        wav = SELFTEST_DIR / case["file"]
        name = f"辨識{case['label']}測試音"
        if not wav.exists():
            _selftest_step(name, "fail",
                           f"內建測試音檔不存在（{case['file']}），"
                           "安裝包可能不完整，請重新下載解壓。")
            stt_ok = False
            continue
        _selftest_step(name, "running",
                       f"載入 {readiness['engine']} 辨識中…"
                       "（首次載入模型較久，請稍候）")
        case_cfg = dict(cfg)
        case_cfg["source_lang"] = case["lang"]
        t0 = time.time()
        try:
            result = stt_transcribe_with_fallback(str(wav), case_cfg)
        except Exception as e:
            info = stt_error_info(e, case_cfg)
            _selftest_step(name, "fail",
                           info["error"] + " 下一步：" + info["next_step"],
                           ms=int((time.time() - t0) * 1000),
                           extra={"error_detail": info["error_detail"]})
            stt_ok = False
            continue
        text = (result.get("text") or "").strip()
        score = selftest_score(text, case)
        if case["id"] == "ja":
            ja_text = text
        _selftest_step(
            name, "ok" if score["ok"] else "fail",
            (f"原文：{text or '（無辨識結果）'}｜預期：{case['expected']}｜"
             f"關鍵字命中 {len(score['keyword_hits'])}/{len(case['keywords'])}"
             f"（{'、'.join(score['keyword_hits']) or '無'}）｜"
             f"相似度 {score['similarity']}｜實際引擎 {result.get('engine')}"
             + (f"｜{result['warning']}" if result.get("warning") else "")),
            ms=int((time.time() - t0) * 1000),
            extra={"text": text, "expected": case["expected"],
                   "score": score, "actual_engine": result.get("engine")})
        if not score["ok"]:
            stt_ok = False
    if not stt_ok:
        verdict = "stt_fail"
        label = ("辨識失敗：本地模型沒有正確辨識測試音（見各步原文與預期對照）。"
                 "下一步：確認模型下載完整，或改選其他辨識引擎再測。")
        with _selftest_lock:
            _selftest_state.update(verdict=verdict, verdict_label=label)
        return verdict
    src_text = ja_text or SELFTEST_CASES[0]["expected"]
    name = "翻譯成繁體中文"
    if _selftest_state["cancel"]:
        _selftest_step(name, "fail", "已取消")
        with _selftest_lock:
            _selftest_state.update(verdict="cancelled",
                                   verdict_label="已取消自我測試")
        return "cancelled"
    if not translate_available(cfg):
        _selftest_step(name, "fail",
                       "翻譯未設定：辨識已通過，但②文字翻譯還沒設定，"
                       "這不是本地模型故障。下一步：到設定頁②按「啟用 "
                       "B站 AI 翻譯」（Index-Translate 免費免金鑰、"
                       "不需下載），或設定 Ollama/雲端供應商後再測一次。")
        verdict = "stt_pass_translate_unset"
        label = ("辨識通過、翻譯未設定：本地模型正常，"
                 "啟用 B站 AI 翻譯（免金鑰）或設定翻譯供應商即可完整使用。")
        with _selftest_lock:
            _selftest_state.update(verdict=verdict, verdict_label=label)
        return verdict
    _selftest_step(name, "running",
                   f"用目前翻譯引擎（{engine_overview(cfg)['translate']['engine']}）"
                   "翻譯中…")
    t0 = time.time()
    try:
        out, via, warning = translate_with_fallback(
            src_text, "ja", "zh-TW", cfg, prompt_kind="text")
    except Exception as e:
        _selftest_step(name, "fail",
                       f"翻譯失敗：{e}。下一步：到設定頁②連線測試檢查"
                       "端點/模型/金鑰，或啟用 B站 AI 翻譯（免金鑰）備援。",
                       ms=int((time.time() - t0) * 1000),
                       extra={"error_detail": str(e)[:300]})
        verdict = "stt_pass_translate_fail"
        label = "辨識通過、翻譯失敗：本地模型正常，問題在翻譯引擎（見翻譯步）。"
        with _selftest_lock:
            _selftest_state.update(verdict=verdict, verdict_label=label)
        return verdict
    issues = traditional_quality_issues(out)
    ok = bool(out.strip()) and not issues
    _selftest_step(name, "ok" if ok else "fail",
                   f"譯文：{out}｜實際路線 {via}"
                   + (f"｜{warning}" if warning else "")
                   + (f"｜繁體把關未通過：{'、'.join(issues)}" if issues else
                      "｜繁體中文（台灣）把關通過"),
                   ms=int((time.time() - t0) * 1000),
                   extra={"translated": out, "via": via})
    if ok:
        verdict, label = "all_pass", "全部通過：本地模型辨識＋翻譯管線正常。"
    else:
        verdict = "stt_pass_translate_fail"
        label = "辨識通過、翻譯未達標：譯文為空或含簡體/粵語殘留（見翻譯步）。"
    with _selftest_lock:
        _selftest_state.update(verdict=verdict, verdict_label=label)
    return verdict

def start_selftest(cfg):
    """啟動背景自我測試；進行中辨識（管線/麥克風）衝突時拒絕並明示。"""
    with _selftest_lock:
        if _selftest_state["running"]:
            return False, "自我測試已在進行中，請等它跑完或按取消。"
    pipe = globals().get("PIPE")
    if pipe is not None and getattr(pipe, "running", False):
        return False, ("影片翻譯管線進行中，先按「停止」再跑自我測試，"
                       "避免兩個辨識同時搶模型。")
    if MIC_SESSION.state == "listening":
        return False, ("麥克風字幕聆聽中，先停止聆聽再跑自我測試，"
                       "避免兩個辨識同時搶模型。")
    with _selftest_lock:
        _selftest_state.update(running=True, cancel=False, steps=[],
                               verdict="", verdict_label="",
                               started=time.time())
    def run():
        try:
            run_selftest(cfg)
        except Exception as e:
            _selftest_step("自我測試", "fail",
                           f"自我測試中斷：{e}。下一步：重新按一次，"
                           "仍失敗把診斷詳情回報。",
                           extra={"error_detail": str(e)[:300]})
            with _selftest_lock:
                _selftest_state.update(verdict="stt_fail",
                                       verdict_label="自我測試中斷（見步驟說明）")
        finally:
            with _selftest_lock:
                _selftest_state["running"] = False
    threading.Thread(target=run, daemon=True).start()
    return True, "自我測試已開始（不需麥克風、不會自動下載模型）"

def cancel_selftest():
    with _selftest_lock:
        if not _selftest_state["running"]:
            return False
        _selftest_state["cancel"] = True
    return True


def feature_status(cfg):
    eff = effective_stt_cfg(cfg)
    stt_ok = eff.get("stt_provider") not in (None, "none", "")
    tr_ok = translate_available(cfg)
    return {
        "version": VERSION,
        "stt": {"configured": stt_ok, "provider": eff.get("stt_provider"),
                "model": eff.get("stt_model") or "",
                "next_step": "" if stt_ok else STT_SETUP_HINT,
                "recommendation": recommend_stt_model(cfg.get("source_lang"))},
        "translate": {"configured": tr_ok,
                      "provider": (fallback_sequence(cfg) or [cfg.get("translate_provider")])[0],
                      "fallback_order": cfg.get("fallback_order") or "local_first",
                      "fallback_label": FALLBACK_LABELS.get(cfg.get("fallback_order") or "local_first", ""),
                      "sequence": fallback_sequence(cfg),
                      "next_step": "" if tr_ok else TRANSLATE_SETUP_HINT},
        "cloud": {"configured": cloud_configured(cfg),
                  "provider": cfg.get("cloud_provider") or "custom",
                  "endpoint": cfg.get("cloud_endpoint") or "",
                  "model": cloud_model_for(cfg, "translate"),
                  "translate_model": cloud_model_for(cfg, "translate"),
                  "vision_model": cloud_model_for(cfg, "vision"),
                  "vision_configured": cloud_configured(cfg, "vision"),
                  "stt_model": cloud_model_for(cfg, "stt"),
                  "stt_configured": cloud_configured(cfg, "stt"),
                  "key_set": bool(cfg.get("cloud_key")),
                  "index_enabled": is_index_translate(cfg),
                  "translate_kind": translate_template_kind(cfg),
                  "translate_label": translate_engine_label(cfg),
                  "index_active": is_index_translate(cfg)
                                  and "cloud" in fallback_sequence(cfg),
                  "primary_engine": engine_overview(cfg)["translate"]["engine"],
                  "timeout": cfg.get("cloud_timeout"), "retries": cfg.get("cloud_retries"),
                  "temperature": cfg.get("cloud_temperature"),
                  "stream": bool(cfg.get("cloud_stream")),
                  "note": CLOUD_COST_NOTE},
        "engines": engine_overview(cfg),
        "provider_templates": PROVIDER_TEMPLATES,
        "local_translate_catalog": LOCAL_TRANSLATE_CATALOG,
        "local_translate_catalog_note": LOCAL_TRANSLATE_CATALOG_NOTE,
        "local_translate_catalog_hint": LOCAL_TRANSLATE_CATALOG_HINT,
        "local_translate_memory_advice": local_translate_memory_advice(
            hardware_profile(cfg).get("ram_gb")),
        "hymt_ollama_note": HYMT_OLLAMA_NOTE,
        "stt_engines": STT_ENGINES,
        "local": {"threads": cfg.get("stt_threads") or 0,
                  "device": cfg.get("stt_device") or "auto"},
        "model_catalog": model_catalog_status(cfg),
        "hardware": hardware_profile(cfg),
        "vulkan": vulkan_probe(cfg),
        "compute": {
            "placement": [
                {"layer": "本機 CPU", "work": "擷取、VAD、sherpa/faster-whisper 辨識、OCR(tesseract)"},
                {"layer": "本機/雲端翻譯服務", "work": "上下文翻譯、術語表、批次合併、快取"},
                {"layer": "瀏覽器", "work": "播放、字幕顯示、麥克風錄音上傳"},
                {"layer": "可選 GPU", "work": "CUDA（faster-whisper/Breeze）或使用者自備 whisper.cpp Vulkan；預設 CPU"}],
            "context_enabled": bool(cfg.get("context_enabled", True)),
            "batch_enabled": bool(cfg.get("batch_enabled", True)),
            "glossary_terms": len(parse_glossary(cfg.get("glossary_text")))},
        "refine": {"subtitle": REFINE_SUBTITLE.status(cfg),
                   "chat": REFINE_CHAT.status(cfg),
                   "note": "雙軌精修：快速譯文先顯示；只有已啟用 "
                           "Index/PLaMo/Hy-MT3 範本才批次精修替換對應句，"
                           "限流/逾時/離線自動降載，原文與快速譯文保留可查"},
        "search_translate": {
            "enabled": cfg.get("search_translate_enabled") is not False,
            "show_original": bool(cfg.get("search_translate_original")),
            "note": "搜尋結果標題/簡介/頻道批次翻譯成目標語言（快取去重、"
                    "可切原文）；關鍵字可先翻簡中/日/英預覽，不偷改"},
        "chat": {"platforms": ["youtube", "twitch", "bilibili"],
                 "translate_mode": cfg.get("chat_translate_mode") or "auto",
                 "translate_mode_label": CHAT_MODE_LABELS.get(
                     cfg.get("chat_translate_mode") or "auto", ""),
                 "only_translated": bool(cfg.get("chat_only_translated")),
                 "note": "公開聊天免登入免金鑰（YouTube 自寫最小 Innertube、Twitch 匿名 IRC 唯讀、"
                         "Bilibili 直播彈幕匿名 WebSocket uid=0 只讀，未登入暱稱官方遮罩）；"
                         "會員限定/私人/關閉聊天讀不到，不繞限制、不擷取 Cookie、不冒充登入。"
                         "Twitch 置頂訊息不經匿名 IRC 傳送，無法顯示置頂標記；"
                         "YouTube 置頂/Super Chat/會員/版主與 Bilibili 醒目留言/大航海優先翻譯。"},
        "twitch_auth": twitch_auth_status(cfg),
        "selftest": selftest_snapshot(),
        "bilibili_auth": bilibili_auth_status(),
        "changelog": CHANGELOG,
        "ocr": ocr_status(cfg),
        "mic_subtitle": {**mic_engine_labels(cfg), "session": MIC_SESSION.snapshot()},
        "mic_note": "瀏覽器麥克風通常只在 localhost 或 https 可用；用區網 http 開啟時可能被瀏覽器封鎖，"
                    "請改在電腦本機（127.0.0.1）使用對話/語音錄音，或改用文字輸入。",
    }

# ---------- 即時管線（三段平行：擷取切塊 → STT → 翻譯，佇列滿丟舊塊保延遲） ----------
class Pipeline:
    def __init__(self):
        self.running = False; self.session = None; self.url = ""
        self.started = 0; self.cues = []; self.subscribers = []
        self.procs = []; self.status = "閒置"; self.error = ""
        self.lock = threading.Lock(); self.diag = Diagnostics()
        self.machine = PipelineStateMachine(); self.last_source_text = ""
        self.cfg = dict(DEFAULTS)
        self.segmenter = SentenceSegmenter()
    def broadcast(self, event):
        for q in list(self.subscribers):
            try: q.put_nowait(event)
            except Exception: pass
    def diagnostics(self):
        self.diag.update(**self.segmenter.diagnostics())
        d = self.diag.snapshot(running=self.running, status=self.status)
        d["segmenter"] = self.segmenter.diagnostics()
        d["pipeline_state"] = self.machine.snapshot()
        d["refine"] = REFINE_SUBTITLE.status(self.cfg)
        return d
    def _apply_refined(self, index, refined, meta):
        """精修回來只替換對應句：核對 index 與原文，換場次/錯位不套用。"""
        for cue in self.cues:
            if cue.get("index") == index:
                if meta.get("source") and cue.get("source") != meta["source"]:
                    return False
                if not cue.get("fast_translated"):
                    cue["fast_translated"] = cue.get("translated", "")
                    cue["fast_translated_full"] = cue.get(
                        "translated_full", cue.get("translated", ""))
                cue["translated_full"] = refined
                cue["translated"] = strip_terminal_period(refined)
                cue["refine_status"] = "refined"
                cue["refine_engine"] = refine_engine_label(self.cfg) or REFINE_ENGINE_LABEL
                self.broadcast({"type": "cue_update", "cue": cue,
                                "diagnostics": self.diagnostics()})
                return True
        return False
    def submit_refine(self, cue, cfg):
        status = REFINE_SUBTITLE.submit(
            cue["index"], cue.get("source", ""), cue.get("translated", ""),
            cfg, self._apply_refined, kind="subtitle",
            meta={"source": cue.get("source", "")})
        cue["refine_status"] = {"pending": "pending", "cached": "refined"
                                if cue.get("refine_status") == "refined"
                                else "kept_fast",
                                "degraded": "kept_fast",
                                "dropped": "kept_fast"}.get(status, "fast")
        if status == "off":
            cue["refine_status"] = "off"
        return status
    def submit_refine_window(self, indexes, cfg):
        """官方字幕/上傳字幕：只精修播放位置附近視窗，不整部送出。"""
        self.cfg = dict(cfg)
        by_index = {c.get("index"): c for c in self.cues}
        submitted = 0
        for i in list(indexes or [])[:30]:
            cue = by_index.get(i)
            if cue and cue.get("refine_status") not in ("refined", "pending"):
                if self.submit_refine(cue, cfg) in ("pending", "cached"):
                    submitted += 1
        return {"submitted": submitted,
                "refine": REFINE_SUBTITLE.status(cfg)}
    def set_status(self, s):
        self.status = s
        self.broadcast({"type": "status", "status": s, "running": self.running,
                        "diagnostics": self.diagnostics()})
    def _diag_event(self):
        self.broadcast({"type": "diagnostics", "diagnostics": self.diagnostics()})
    def start(self, url, cfg):
        cfg = effective_stt_cfg(cfg)  # 雲端辨識模型已填時管線直接用，不與狀態判定脫節
        with self.lock:
            if self.running: raise RuntimeError("已有一場翻譯進行中，請先停止")
            if extract_bilibili_input(url):
                try:
                    url = resolve_bilibili(url, enrich=False)["canonical_url"]
                except BilibiliError as e:
                    raise RuntimeError(str(e))
            elif not valid_url(url):
                raise RuntimeError("連結格式不正確")
            missing = provider_readiness(cfg)
            if missing:
                raise RuntimeError("還缺：" + "、".join(missing) + "。設定完成後再開始，不會產生假字幕。")
            self.running = True; self.url = url; self.cues = []
            self.cfg = dict(cfg); REFINE_SUBTITLE.reset()
            self.session = uuid.uuid4().hex[:12]; self.started = time.time(); self.error = ""
            self.status = "啟動中…"; session = self.session
            self.diag.reset(cfg); TRANSLATOR.reset_context(); self.last_source_text = ""
            self.segmenter.reset()
            plan = recommend_subtitle_source(url, cfg, official_probe={"available": False, "tracks": [], "reason": ""})
            source_kind = cfg.get("subtitle_source") if cfg.get("subtitle_source") not in (None, "auto") else plan["recommended"]["kind"]
            self.machine.transition("ready", source=source_kind,
                                    next_step="正在取得公開音訊並開始辨識。")
            hw = hardware_profile(cfg)
            self.diag.update(state="ready", source=source_kind, hardware_tier=hw["tier"],
                             actual_backend=vulkan_probe(cfg)["actual_backend"]
                             if cfg.get("stt_provider") == "whisper-cpp" else "CPU")
        self.broadcast({"type": "status", "status": self.status, "running": True,
                        "diagnostics": self.diagnostics()})
        threading.Thread(target=self._run, args=(url, cfg), daemon=True).start()
        return session
    def stop(self):
        # 保留 session/cues/error/diagnostics：停止後仍可讀完剩餘字幕，直到下一個 start 清空
        self.running = False
        for p in self.procs:
            try: p.terminate()
            except Exception: pass
        self.procs = []
        self.machine.transition("stopped", next_step="已停止。可重新貼連結開始。")
        self.diag.update(state="stopped")
        self.set_status("已停止")
    @staticmethod
    def _put_drop_oldest(q, item, diag):
        try:
            q.put_nowait(item); return
        except queue.Full:
            pass
        try:
            old = q.get_nowait(); diag.add(chunks_dropped=1); diag.update(state="degraded")
            if isinstance(old, dict) and old.get("path"):
                try: Path(old["path"]).unlink()
                except Exception: pass
        except queue.Empty:
            pass
        try: q.put_nowait(item)
        except queue.Full: diag.add(chunks_dropped=1)
    def _stt_worker(self, cfg, seg, in_q, out_q):
        item_idx = [0]; last_lang = [""]
        while True:
            item = in_q.get()
            if item is None:
                for done in self.segmenter.flush():
                    self._put_drop_oldest(out_q, {
                        "idx": item_idx[0], "t0": time.time(),
                        "text": done["text"], "lang": last_lang[0],
                        "start": done["start"], "end": done["end"],
                        "segment_reason": done["reason"],
                        "segment_wait_s": done["wait_seconds"]}, self.diag)
                out_q.put(None); return
            if not self.running:
                continue
            if item.get("silence"):
                # 靜音塊＝停頓訊號：停頓夠久且非未完句才定稿
                for done in self.segmenter.note_pause(
                        seg, end=(item["idx"] + 1) * seg):
                    self._put_drop_oldest(out_q, {
                        "idx": item["idx"], "t0": time.time(),
                        "text": done["text"], "lang": last_lang[0],
                        "start": done["start"], "end": done["end"],
                        "segment_reason": done["reason"],
                        "segment_wait_s": done["wait_seconds"]}, self.diag)
                self.diag.update(**self.segmenter.diagnostics())
                self._diag_event(); continue
            item_idx[0] = item["idx"]
            self.diag.add(chunks_sent=1)
            if cfg.get("mode") == "fast":
                self.broadcast({"type": "partial", "text": "辨識中…"})
            try:
                if cfg.get("stt_provider") in ("faster-whisper", "breeze-asr"):
                    segs, lang = run_watchdog(
                        lambda: stt_transcribe_segments(item["path"], cfg,
                                                        seg_seconds=seg),
                        max(STT_TIMEOUT, seg * 3), "辨識")
                    self.diag.update(
                        last_chars=sum(len(sg["text"]) for sg in segs),
                        last_segments=len(segs),
                        stt_status=f"{cfg.get('stt_provider')}（{cfg.get('stt_model') or '-'}）")
                    self.diag.add(total_chars=sum(len(sg["text"]) for sg in segs))
                else:
                    text0, lang = stt_watchdog(item["path"], cfg,
                                               seg_seconds=seg, diag=self.diag)
                    text0 = normalize_asr_text(text0)
                    segs = ([{"text": text0, "start": 0.0, "end": float(seg)}]
                            if text0 else [])
                last_lang[0] = lang or last_lang[0]
            except Exception as e:  # 含看門狗逾時：跳句繼續，不卡死
                if isinstance(e, WatchdogTimeout):
                    self.diag.add(stt_timeouts=1)
                self.diag.update(last_error=str(e)); self._diag_event(); continue
            finally:
                try: Path(item["path"]).unlink()
                except Exception: pass
            base = item["idx"] * seg
            emitted = []
            for j, sg in enumerate(segs):
                pause_after = None
                if j + 1 < len(segs):
                    pause_after = max(0.0, segs[j + 1]["start"] - sg["end"])
                else:
                    pause_after = max(0.0, seg - sg["end"])
                emitted += self.segmenter.feed(
                    sg["text"], start=base + sg["start"],
                    end=base + sg["end"], pause_after=pause_after)
            self.diag.update(**self.segmenter.diagnostics())
            if self.segmenter.buffer:
                # partial 原文先顯示（不加句點），定稿譯文回來替換
                self.broadcast({"type": "partial",
                                "text": self.segmenter.partial,
                                "segment": self.segmenter.diagnostics(),
                                "diagnostics": self.diagnostics()})
            self._diag_event()
            for done in emitted:
                if done["text"] == self.last_source_text:
                    self.diag.add(deduped=1); continue
                self.last_source_text = done["text"]
                self._put_drop_oldest(out_q, {
                    "idx": item["idx"], "t0": item["t0"],
                    "text": done["text"], "lang": last_lang[0],
                    "start": done["start"], "end": done["end"],
                    "segment_reason": done["reason"],
                    "segment_wait_s": done["wait_seconds"]}, self.diag)
    def _translate_worker(self, cfg, seg, in_q):
        while True:
            item = in_q.get()
            if item is None: return
            if not self.running: continue
            try:
                translated = translate_watchdog(item["text"], cfg, diag=self.diag)
            except Exception as e:  # 含看門狗逾時：跳句繼續
                self.diag.update(last_error=str(e)); self._diag_event(); continue
            latency = round(seg + (time.time() - item["t0"]), 1)
            self.diag.update(last_latency_s=latency, last_latency_ms=int(latency * 1000),
                             capture_latency_ms=int(seg * 1000), display_latency_ms=0,
                             state="running")
            self.machine.transition("running", next_step="翻譯中，字幕會即時顯示；按停止結束。")
            cue = subtitle_event(len(self.cues),
                                 item.get("start", item["idx"] * seg),
                                 item.get("end", (item["idx"] + 1) * seg),
                                 item["text"], translated,
                                 self.machine.snapshot()["source"] or "local",
                                 lang=item.get("lang", ""), latency_ms=int(latency * 1000))
            cue["segment_reason"] = item.get("segment_reason", "")
            cue["segment_wait_s"] = item.get("segment_wait_s", 0)
            self.cues.append(cue)
            # 雙軌：快速譯文先顯示（下方廣播），精修背景批次不等待
            self.submit_refine(cue, cfg)
            try:
                con = db(); con.execute("INSERT INTO cues(session,start,end,source,translated) VALUES(?,?,?,?,?)",
                                         (self.session, cue["start"], cue["end"], cue["source"], translated))
                con.commit(); con.close()
            except Exception as e:
                self.diag.update(last_error=f"字幕存檔失敗：{e}")
            self.broadcast({"type": "cue", "cue": cue, "diagnostics": self.diagnostics()})
    def _run(self, url, cfg):
        tmp = tempfile.mkdtemp(prefix="ailt-")
        hw = hardware_profile(cfg)
        qsize = hw["queue_size"]
        stt_q, trans_q = queue.Queue(maxsize=qsize), queue.Queue(maxsize=qsize)
        seg = (hw["chunk_seconds"] if cfg.get("mode") == "fast" else 6)
        self.diag.update(hardware_tier=hw["tier"], capture_latency_ms=int(seg * 1000))
        workers = [threading.Thread(target=self._stt_worker, args=(cfg, seg, stt_q, trans_q), daemon=True),
                   threading.Thread(target=self._translate_worker, args=(cfg, seg, trans_q), daemon=True)]
        try:
            self.set_status("取得公開直播音訊串流…")
            yt, ff = find_tool("yt-dlp"), find_tool("ffmpeg")
            r = subprocess.run([yt, "-f", "bestaudio/best", "-g", "--no-warnings", url],
                               capture_output=True, text=True, timeout=90)
            stream = (r.stdout or "").strip().splitlines()[0] if (r.stdout or "").strip() else ""
            if not stream.startswith("http"):
                raise RuntimeError("取不到公開音訊串流（可能是會員限定、DRM 或平台限制）：" + (r.stderr or "")[:300])
            cmd = [ff, "-nostdin", "-loglevel", "error", "-i", stream, "-vn",
                   "-ar", "16000", "-ac", "1", "-f", "segment", "-segment_time", str(seg),
                   "-reset_timestamps", "1", os.path.join(tmp, "chunk%05d.wav")]
            proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            self.procs.append(proc)
            for w in workers: w.start()
            self.machine.transition("running", next_step="翻譯中，字幕會即時顯示；按停止結束。")
            self.diag.update(state="running")
            self.set_status(f"翻譯中（{cfg.get('stt_provider')} → {cfg.get('translate_provider')}，擷取每 {seg} 秒一塊只作上限，斷句以停頓 {SEG_PAUSE_SECONDS} 秒/句末標點/最大累積 {SEG_MAX_SECONDS:.0f} 秒為主）")
            processed, idx = set(), 0
            while self.running:
                files = sorted(Path(tmp).glob("chunk*.wav"))
                if proc.poll() is not None and not [f for f in files if f.name not in processed]:
                    if idx == 0:
                        raise RuntimeError("音訊串流結束或 ffmpeg 中斷，未擷取到任何音訊塊")
                    break
                ready = files[:-1] if proc.poll() is None else files
                progressed = False
                for f in ready:
                    if f.name in processed or not self.running: continue
                    processed.add(f.name); progressed = True
                    data = f.read_bytes()
                    stats = wav_speech_stats(data)
                    rms = int(stats["rms"] * 32768)
                    snap = self.diag.snapshot()
                    self.diag.update(capture_rms=rms,
                                     capture_rms_max=max(rms, snap["capture_rms_max"]))
                    self.diag.add(captured_seconds=float(seg))
                    if not chunk_has_speech(stats):
                        # 無聲/播放錯誤頁：不送辨識，避免幻覺字幕
                        self.diag.update(last_error=(
                            "本塊語音活動不足（語音約 %.2f 秒/RMS %d），"
                            "已略過不送辨識（防無聲幻覺字幕）；若影片"
                            "未播放或顯示錯誤頁，請確認播放狀態。"
                            % (stats["speech_s"], rms)))
                        self.diag.add(chunks_skipped_silence=1)
                        try: f.unlink()
                        except Exception: pass
                        self._put_drop_oldest(
                            stt_q, {"idx": idx, "silence": True}, self.diag)
                        idx += 1; self._diag_event(); continue
                    self.diag.add(speech_seconds=stats["speech_s"])
                    self._put_drop_oldest(stt_q, {"idx": idx, "path": str(f), "t0": time.time()}, self.diag)
                    idx += 1; self._diag_event()
                if not progressed:
                    time.sleep(0.5)
        except Exception as e:
            self.error = str(e); cls = classify_error(self.error)
            self.machine.transition("failed", error=self.error, next_step=cls["next_step"])
            self.diag.update(last_error=self.error, state="failed")
            self.broadcast({"type": "error", "error": self.error, "diagnostics": self.diagnostics()})
            self.set_status("錯誤：" + self.error)
        finally:
            was_running = self.running
            self.running = False
            for p in self.procs:
                try: p.terminate()
                except Exception: pass
            self.procs = []
            try: stt_q.put_nowait(None)
            except Exception: pass
            for w in workers:
                if w.is_alive(): w.join(timeout=2)
            if self.status.startswith("翻譯中") or self.status.startswith("取得"):
                self.set_status("已結束")
            self._diag_event()

PIPE = Pipeline()


# ---------- v1.6.0 公開直播聊天室翻譯（YouTube Innertube / Twitch 匿名 IRC） ----------
# 邊界：只讀公開聊天，不登入、不用金鑰、不繞會員限定/私人/關閉聊天；
# YouTube 為自寫最小 Innertube live chat（continuation 輪詢），未引入 GPL 程式碼；
# Twitch 為匿名唯讀 IRC（justinfan，TLS 6697）。翻譯沿用既有供應商設定，
# 本地版不能直連 Muse 內建模型；無供應商時明講缺什麼、仍顯示原文，不產生假訊息。
# Twitch 置頂訊息不經匿名 IRC 傳送（需 PubSub），解析不到就誠實標示、不假裝支援。
CHAT_LANG_LABELS = {**LANGS, "zh": "中文", "ar": "阿拉伯文", "ru": "俄文",
                    "hi": "印地文", "bn": "孟加拉文", "ta": "坦米爾文",
                    "te": "泰盧固文", "ur": "烏爾都文", "pt": "葡萄牙文",
                    "it": "義大利文", "nl": "荷蘭文", "pl": "波蘭文",
                    "tr": "土耳其文", "other": "其他語系", "unknown": "未知"}
CHAT_MSG_KIND_LABELS = {"superchat": "Super Chat", "member": "會員",
                        "pinned": "置頂", "mod": "版主", "owner": "頻道主",
                        "sticker": "貼圖", "superchat_bili": "醒目留言",
                        "guard": "大航海"}
CHAT_TRANSLATE_MODES = ("auto", "selected", "all")
CHAT_MODE_LABELS = {"auto": "自動（只翻非目標語系）", "selected": "只翻選定語系",
                    "all": "全翻"}
_URL_RE = re.compile(r"https?://[^\s]+|www\.[^\s]+")
_EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿️‍]+")
_LATIN_STOPWORDS = {
    "en": {"the", "and", "you", "this", "that", "with", "for", "are", "was", "have", "hello", "thanks", "what", "just", "like"},
    "es": {"el", "la", "los", "las", "que", "una", "por", "con", "gracias", "hola", "esto", "para", "como"},
    "fr": {"le", "les", "des", "est", "que", "pour", "avec", "merci", "bonjour", "dans", "une", "pas"},
    "de": {"der", "die", "das", "und", "ist", "ich", "nicht", "mit", "danke", "hallo", "ein", "eine"},
    "id": {"yang", "dan", "ini", "itu", "tidak", "ada", "dari", "untuk", "terima", "kasih", "halo", "saya"},
    "pt": {"que", "não", "para", "com", "obrigado", "olá", "isso", "uma", "por", "como"},
    "it": {"che", "di", "non", "per", "grazie", "ciao", "questo", "una", "come", "sono"},
    "nl": {"het", "een", "van", "ik", "niet", "dat", "dank", "hallo", "voor", "met"},
    "tr": {"bir", "ve", "bu", "çok", "teşekkür", "merhaba", "için", "değil", "gibi"},
}

class ChatSourceError(RuntimeError):
    """聊天來源不可讀（會員限定/私人/關閉/非直播等），訊息為白話＋下一步。"""

def detect_chat_lang(text):
    """輕量語系偵測（字元腳本＋拉丁語系常用詞），不需模型。
    回傳語系代碼；拉丁文字無法區分時預設英文，標籤誠實但僅供顯示/篩選。"""
    t = _URL_RE.sub(" ", text or "")
    if re.search(r"[぀-ヿㇰ-ㇿ]", t):
        return "ja"
    if re.search(r"[가-힣ᄀ-ᇿ]", t):
        return "ko"
    if re.search(r"[฀-๿]", t):
        return "th"
    if re.search(r"[؀-ۿ]", t):
        return "ar"
    if re.search(r"[Ѐ-ӿ]", t):
        return "ru"
    if re.search(r"[ऀ-ॿ]", t):
        return "hi"
    if re.search(r"[ঀ-৿]", t):
        return "bn"
    if re.search(r"[஀-௿]", t):
        return "ta"
    if re.search(r"[ఀ-౿]", t):
        return "te"
    han = re.findall(r"[一-鿿]", t)
    if han:
        simplified = sum(1 for c in han if c in _S2T_CHAR and _S2T_CHAR[c] != c)
        return "zh-CN" if simplified else "zh-TW"
    if re.search(r"[ăâđêôơưĂÂĐÊÔƠƯ]|[àáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ]", t):
        return "vi"
    words = re.findall(r"[a-zà-ÿ']+", t.lower())
    if not words:
        return "unknown"
    scores = {lang: sum(1 for w in words if w in stops)
              for lang, stops in _LATIN_STOPWORDS.items()}
    best = max(scores, key=lambda k: scores[k])
    return best if scores[best] > 0 else "en"

def chat_text_kind(text, emotes=None):
    """分類：text（需判斷翻譯）/ emoji / link / number / empty。
    純表情、純連結、純數字不送翻譯。"""
    t = (text or "").strip()
    if not t:
        return "empty"
    rest = _URL_RE.sub(" ", t)
    for e in (emotes or []):
        if e:
            rest = rest.replace(e, " ")
    rest = _EMOJI_RE.sub(" ", rest)
    rest = re.sub(r"[:;][\w\-]+[:;]", " ", rest)  # :emote: 形式
    letters = re.findall(r"[^\W\d_]", rest, flags=re.UNICODE)
    if letters:
        return "text"
    if _URL_RE.search(t):
        return "link"
    if re.search(r"\d", rest):
        return "number"
    return "emoji"

def protect_chat_text(text, emotes=None):
    """連結/表情/emote 不翻：換成佔位符送翻譯，譯後還原。"""
    tokens = []
    def _sub(m):
        tokens.append(m.group(0))
        return f"⟪{len(tokens) - 1}⟫"
    out = _URL_RE.sub(_sub, text or "")
    for e in sorted({e for e in (emotes or []) if e}, key=len, reverse=True):
        out = out.replace(e, _sub(type("M", (), {"group": lambda self, i=0, e=e: e})()))
    out = _EMOJI_RE.sub(_sub, out)
    return out, tokens

def restore_chat_text(text, tokens):
    out = text or ""
    for i, tok in enumerate(tokens or []):
        out = re.sub(r"⟪\s*" + str(i) + r"\s*⟫", lambda m, tok=tok: tok, out)
    return out

def chat_translate_decision(text, cfg, emotes=None):
    """每則先偵測語系再決定翻不翻（四版統一預設）：
    auto＝已是目標語言只顯示原文、其他語系才翻（簡中→繁中直接轉換不送供應商）；
    selected＝只翻選定語系；all＝全翻。純表情/連結/數字一律不送翻譯。"""
    cfg = cfg or {}
    target = cfg.get("target_lang") or "zh-TW"
    mode = cfg.get("chat_translate_mode") or "auto"
    if mode not in CHAT_TRANSLATE_MODES:
        mode = "auto"
    kind = chat_text_kind(text, emotes)
    lang = detect_chat_lang(text) if kind == "text" else "unknown"
    base = {"lang": lang, "lang_label": CHAT_LANG_LABELS.get(lang, lang),
            "kind": kind, "translate": False, "converted": "", "reason": ""}
    if kind != "text":
        base["reason"] = {"emoji": "純表情不翻", "link": "純連結不翻",
                          "number": "純數字不翻", "empty": "空訊息"}.get(kind, "不翻")
        return base
    if mode == "all":
        base.update(translate=True, reason="全翻模式")
        return base
    if mode == "selected":
        selected = {s.strip() for s in re.split(r"[,，\s]+", cfg.get("chat_translate_langs") or "") if s.strip()}
        if "zh" in selected:
            selected |= {"zh-TW", "zh-CN"}
        if lang in selected:
            base.update(translate=True, reason="選定語系")
        else:
            base["reason"] = f"未選定語系（{base['lang_label']}）不翻"
        return base
    # auto
    if lang == target or (lang == "zh" and target.startswith("zh")):
        base["reason"] = f"已是{CHAT_LANG_LABELS.get(target, target)}，只顯示原文"
        return base
    if lang == "zh-CN" and target == "zh-TW":
        base.update(converted=finalize_traditional(text, "zh-TW"), reason="簡體轉繁體")
        return base
    base.update(translate=True, reason=f"{base['lang_label']}→{CHAT_LANG_LABELS.get(target, target)}")
    return base

def _extract_js_json(html, marker):
    i = (html or "").find(marker)
    if i < 0:
        return None
    j = html.find("{", i)
    if j < 0:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(html[j:])
        return obj
    except Exception:
        return None

def _find_key_values(obj, key, out=None):
    out = [] if out is None else out
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                out.append(v)
            _find_key_values(v, key, out)
    elif isinstance(obj, list):
        for x in obj:
            _find_key_values(x, key, out)
    return out

CHAT_KIND_LABELS = {"live": "直播中聊天", "replay": "直播存檔・聊天重播",
                    "none": "此影片沒有聊天室", "twitch": "Twitch 直播聊天",
                    "danmaku": "Bilibili 直播彈幕",
                    "unknown": "聊天狀態確認中"}

def _typed_continuation(conts, kind):
    for c in conts or []:
        if isinstance(c, dict) and isinstance(c.get(kind), dict) \
                and c[kind].get("continuation"):
            return c[kind]["continuation"], c[kind].get("timeoutMs") or 5000
    return "", 5000

def _continuation_of(conts):
    # 依類型挑選，避免重播回應誤拿 playerSeekContinuationData 當下一頁（Android v1.6.12 同邏輯）
    for kind in ("invalidationContinuationData", "liveChatReplayContinuationData",
                 "timedContinuationData", "reloadContinuationData"):
        cont, timeout_ms = _typed_continuation(conts, kind)
        if cont:
            return cont, timeout_ms
    return "", 5000

def format_video_time(ms):
    """影片時間戳：59:59 以內 m:ss，超過 h:mm:ss。"""
    sec = max(0, int(ms or 0)) // 1000
    h, m, sec = sec // 3600, (sec % 3600) // 60, sec % 60
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"

def count_up_to_offset(sorted_offsets, time_ms):
    """已排序 offset 清單中 offset <= time_ms 的數量（upper bound）。"""
    lo, hi = 0, len(sorted_offsets or [])
    while lo < hi:
        mid = (lo + hi) // 2
        if 0 <= sorted_offsets[mid] <= time_ms:
            lo = mid + 1
        else:
            hi = mid
    return lo

def is_seek_jump(prev_ms, now_ms, threshold_ms=10000):
    """播放進度跳動判定：差超過門檻視為 seek（暫停時時間不動、正常播放約 1 秒/秒）。"""
    return prev_ms is not None and prev_ms >= 0 and now_ms is not None \
        and now_ms >= 0 and abs(now_ms - prev_ms) > threshold_ms

def youtube_chat_bootstrap(html, video_id=""):
    """從 watch 頁面取 Innertube 金鑰/版本與聊天 initial continuation，並判三狀態：
    live 直播中聊天／replay 已結束存檔聊天重播（liveChatRenderer.isReplay）／
    none 一般影片無聊天室（或存檔無公開重播）。會員/私人/機器人確認仍拋
    ChatSourceError 白話明講，不繞限制；none 不拋錯，回 kind=none 讓介面明示。"""
    html = html or ""
    key_m = re.search(r'"INNERTUBE_API_KEY":"([^"]+)"', html)
    ver_m = re.search(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"', html)
    if not key_m:
        raise ChatSourceError("讀不到 YouTube 頁面資訊（可能被平台限制或網路問題）。"
                              "下一步：確認連結是公開直播或公開存檔，稍後重試。")
    data = _extract_js_json(html, "var ytInitialData")
    renderers = _find_key_values(data, "liveChatRenderer") if data else []
    cont, timeout_ms, is_replay, initial = "", 5000, False, []
    for r in renderers:
        if isinstance(r, dict):
            c, t = _continuation_of(r.get("continuations"))
            if c:
                cont, timeout_ms = c, t
                is_replay = bool(r.get("isReplay"))
                initial = parse_youtube_chat_actions(r.get("actions") or [])
                break
    player = _extract_js_json(html, "var ytInitialPlayerResponse") or {}
    details = player.get("videoDetails") or {}
    base = {"api_key": key_m.group(1),
            "client_version": ver_m.group(1) if ver_m else "2.20240601.00.00",
            "continuation": cont, "timeout_ms": timeout_ms, "video_id": video_id,
            "is_replay": is_replay, "initial_messages": initial,
            "title": details.get("title") or "",
            "length_seconds": int(details.get("lengthSeconds") or 0)
            if str(details.get("lengthSeconds") or "").isdigit() else 0}
    if cont:
        base["kind"] = "replay" if is_replay else "live"
        return base
    status = ((player.get("playabilityStatus") or {}).get("status") or "")
    reason = ((player.get("playabilityStatus") or {}).get("reason") or "")
    low = (reason + " " + status).lower()
    if "member" in low or "會員" in reason:
        raise ChatSourceError("這場直播是會員限定，公開方式讀不到聊天室。"
                              "本程式不登入、不繞會員限制；請換公開直播或公開存檔。")
    if "not a bot" in low or "機器人" in reason:
        raise ChatSourceError("YouTube 要求登入確認不是機器人（自動化存取限制），"
                              "公開聊天暫時讀不到。本程式不自動化登入繞過；"
                              "下一步：稍後重試，或換一場公開直播。")
    if status == "LOGIN_REQUIRED" or "private" in low or "私人" in reason:
        raise ChatSourceError("這支影片是私人或需要登入，公開方式讀不到聊天室。"
                              "本程式不自動化登入；請換公開直播或公開存檔。")
    if details.get("isLive"):
        raise ChatSourceError("直播中但讀不到公開聊天室（聊天可能已關閉或僅限會員）。"
                              "本程式不繞限制；請確認聊天室在 YouTube 頁面上公開可見後重試。")
    base["kind"] = "none"
    if details.get("isLiveContent"):
        base["none_reason"] = ("這是已結束的直播存檔，但沒有公開聊天重播"
                               "（主播可能未開啟聊天重播，或聊天已關閉）。"
                               "下一步：換一支有聊天重播的存檔，或貼直播中的連結。")
    else:
        base["none_reason"] = ("這是一般影片，沒有聊天室。"
                               "下一步：貼直播中的連結，或已結束但有聊天重播的直播存檔。")
    return base

_YT_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                             "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
               "Accept-Language": "en-US,en;q=0.9", "Cookie": "CONSENT=YES+cb; SOCS=CAI"}

def _yt_fetch(url, data=None, headers=None, timeout=20):
    h = dict(_YT_HEADERS); h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")

def fetch_youtube_chat_bootstrap(video_id):
    html = _yt_fetch(f"https://www.youtube.com/watch?v={urllib.parse.quote(video_id)}")
    return youtube_chat_bootstrap(html, video_id)

def _yt_runs(runs):
    parts, emotes = [], []
    for run in runs or []:
        if not isinstance(run, dict):
            continue
        if run.get("text"):
            parts.append(run["text"])
        emoji = run.get("emoji") or {}
        if emoji:
            shortcuts = emoji.get("shortcuts") or []
            label = shortcuts[0] if shortcuts else (emoji.get("emojiId") or "")
            if label:
                parts.append(label)
                emotes.append(label)
    return "".join(parts).strip(), emotes

def _yt_renderer_message(renderer_name, r):
    if not isinstance(r, dict):
        return None
    kind, priority = "normal", False
    if renderer_name in ("liveChatPaidMessageRenderer", "liveChatPaidStickerRenderer"):
        kind, priority = "superchat", True
    elif "Membership" in renderer_name or "Sponsorship" in renderer_name:
        kind, priority = "member", True
    for badge in r.get("authorBadges") or []:
        b = (badge or {}).get("liveChatAuthorBadgeRenderer") or {}
        icon = ((b.get("icon") or {}).get("iconType") or "").upper()
        tooltip = (b.get("tooltip") or "")
        if icon == "MODERATOR":
            kind, priority = "mod", True
        elif icon == "OWNER":
            kind, priority = "owner", True
        elif kind == "normal" and ("member" in tooltip.lower() or "會員" in tooltip):
            kind, priority = "member", True
    text, emotes = _yt_runs((r.get("message") or {}).get("runs"))
    if not text:
        for field in ("headerSubtext", "headerPrimaryText"):
            text, emotes = _yt_runs((r.get(field) or {}).get("runs"))
            if text:
                break
    amount = ((r.get("purchaseAmountText") or {}).get("simpleText") or "")
    if amount:
        text = (f"[{amount}] " + text).strip()
    if not text:
        return None
    ts = 0.0
    try:
        ts = int(r.get("timestampUsec") or 0) / 1_000_000
    except (TypeError, ValueError):
        ts = 0.0
    return {"id": r.get("id") or "", "platform": "youtube",
            "author": ((r.get("authorName") or {}).get("simpleText") or ""),
            "text": text, "emotes": emotes, "ts": ts or time.time(),
            "kind": kind, "priority": priority, "video_offset_ms": -1}

def _parse_offset_ms(v):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return -1

def parse_youtube_chat_actions(actions):
    """解析 chat actions：一般/Super Chat/會員/置頂，加上重播的
    replayChatItemAction（videoOffsetTimeMsec 對齊影片時間）與 replaceChatItemAction。"""
    messages = []
    for action in actions or []:
        if not isinstance(action, dict):
            continue
        replay = action.get("replayChatItemAction")
        if isinstance(replay, dict):
            offset = _parse_offset_ms(replay.get("videoOffsetTimeMsec"))
            for msg in parse_youtube_chat_actions(replay.get("actions") or []):
                if msg.get("video_offset_ms", -1) < 0:
                    msg["video_offset_ms"] = offset
                messages.append(msg)
            continue
        item = ((action.get("addChatItemAction") or {}).get("item") or {})
        if not item:
            item = ((action.get("replaceChatItemAction") or {}).get("replacementItem") or {})
        for name, renderer in item.items():
            msg = _yt_renderer_message(name, renderer)
            if msg:
                messages.append(msg)
        banner = ((action.get("addBannerToLiveChatCommand") or {}).get("bannerRenderer") or {})
        contents = ((banner.get("liveChatBannerRenderer") or {}).get("contents") or {})
        for name, renderer in contents.items():
            msg = _yt_renderer_message(name, renderer)
            if msg:
                msg.update(kind="pinned", priority=True)
                messages.append(msg)
    return messages

def parse_youtube_chat_response(data):
    """get_live_chat / get_live_chat_replay 回應：
    {messages, next_continuation, seek_continuation, timeout_ms}。
    seek_continuation＝playerSeekContinuationData，搭配 playerOffsetMs 跳窗。"""
    lc = ((data or {}).get("continuationContents") or {}).get("liveChatContinuation") or {}
    cont, timeout_ms = _continuation_of(lc.get("continuations"))
    seek_cont, _ = _typed_continuation(lc.get("continuations"),
                                       "playerSeekContinuationData")
    return {"messages": parse_youtube_chat_actions(lc.get("actions") or []),
            "next_continuation": cont, "seek_continuation": seek_cont,
            "timeout_ms": timeout_ms}

def parse_youtube_live_chat(data):
    """解析 get_live_chat 回應：回傳 (訊息清單, 下一個 continuation, timeout_ms)。"""
    r = parse_youtube_chat_response(data)
    return r["messages"], r["next_continuation"], r["timeout_ms"]

def _yt_chat_post(boot, endpoint, continuation, player_offset_ms=None):
    body = {"context": {"client": {"clientName": "WEB",
                    "clientVersion": boot["client_version"], "hl": "en", "gl": "US"}},
            "continuation": continuation}
    if player_offset_ms is not None:
        body["currentPlayerState"] = {"playerOffsetMs": str(int(player_offset_ms))}
    resp = _yt_fetch(f"https://www.youtube.com/youtubei/v1/live_chat/{endpoint}"
                     f"?key={urllib.parse.quote(boot['api_key'])}&prettyPrint=false",
                     data=json.dumps(body).encode(),
                     headers={"Content-Type": "application/json"})
    return json.loads(resp)

def youtube_live_chat_poll(boot, continuation):
    return _yt_chat_post(boot, "get_live_chat", continuation)

def youtube_live_chat_replay_poll(boot, continuation, player_offset_ms=0):
    """聊天重播逐頁/跳窗：live_chat_replay continuation +
    currentPlayerState.playerOffsetMs 對齊播放位置（seek 時用 seek continuation）。"""
    return _yt_chat_post(boot, "get_live_chat_replay", continuation,
                         player_offset_ms=max(0, int(player_offset_ms or 0)))

def twitch_channel_from_url(url):
    p = urllib.parse.urlparse(url or "")
    if "twitch.tv" not in p.netloc.lower():
        return ""
    parts = [x for x in p.path.split("/") if x]
    if not parts:
        return ""
    channel = parts[0].lower()
    if channel in ("directory", "videos", "search", "settings", "login", "signup",
                   "p", "turbo", "jobs", "moderator", "popout"):
        return ""
    return channel if re.fullmatch(r"[a-z0-9_]{3,25}", channel) else ""

def _irc_unescape(v):
    return (v or "").replace("\\s", " ").replace("\\:", ";").replace("\\r", "\r") \
        .replace("\\n", "\n").replace("\\\\", "\\")

def parse_twitch_irc_line(line):
    """解析一行 Twitch IRC。回傳 dict：type=privmsg/ping/notice/roomstate/clearmsg/..."""
    line = (line or "").rstrip("\r\n")
    tags = {}
    rest = line
    if rest.startswith("@"):
        tag_str, _, rest = rest[1:].partition(" ")
        for pair in tag_str.split(";"):
            k, _, v = pair.partition("=")
            tags[k] = _irc_unescape(v)
    prefix = ""
    if rest.startswith(":"):
        prefix, _, rest = rest[1:].partition(" ")
    command, _, params = rest.partition(" ")
    command = command.upper()
    trailing = ""
    if " :" in params:
        params, _, trailing = params.partition(" :")
    elif params.startswith(":"):
        trailing, params = params[1:], ""
    if command == "PING":
        return {"type": "ping", "token": trailing or params}
    if command == "PRIVMSG":
        nick = prefix.split("!")[0]
        badges = {}
        for b in (tags.get("badges") or "").split(","):
            name, _, ver = b.partition("/")
            if name:
                badges[name] = ver
        kind, priority = "normal", False
        if "broadcaster" in badges:
            kind, priority = "owner", True
        elif "moderator" in badges or tags.get("mod") == "1":
            kind, priority = "mod", True
        elif "subscriber" in badges or "founder" in badges or tags.get("subscriber") == "1":
            kind, priority = "member", True
        emotes = []
        for spec in (tags.get("emotes") or "").split("/"):
            _eid, _, ranges = spec.partition(":")
            for rng in ranges.split(","):
                a, _, b = rng.partition("-")
                try:
                    emotes.append(trailing[int(a):int(b) + 1])
                except (ValueError, IndexError):
                    pass
        ts = 0.0
        try:
            ts = int(tags.get("tmi-sent-ts") or 0) / 1000
        except ValueError:
            ts = 0.0
        return {"type": "privmsg", "id": tags.get("id") or "", "platform": "twitch",
                "author": tags.get("display-name") or nick, "text": trailing,
                "emotes": [e for e in emotes if e], "ts": ts or time.time(),
                "kind": kind, "priority": priority, "badges": badges}
    if command == "NOTICE":
        return {"type": "notice", "text": trailing, "msg_id": tags.get("msg-id") or ""}
    if command == "ROOMSTATE":
        return {"type": "roomstate", "tags": tags}
    if command == "CLEARMSG":
        return {"type": "clearmsg", "target_id": tags.get("target-msg-id") or ""}
    if command == "CLEARCHAT":
        return {"type": "clearchat", "text": trailing}
    return {"type": command.lower() or "unknown", "text": trailing, "tags": tags}

class ChatPipeline:
    """共用聊天管線：去重、刷屏合併、節流抽樣、批次翻譯、優先訊息永遠翻譯。
    冷門台佇列不滿就全翻；熱門台佇列滿時丟最舊的非優先訊息並計數顯示。"""
    QUEUE_CAP = 40
    BATCH_SIZE = 8
    MERGE_WINDOW = 120.0
    MAX_LINES = 2000
    REPLAY_STORE_CAP = 30000
    REPLAY_EMIT_CAP = 80  # 跟隨模式一次補發上限（優先訊息除外），其餘計抽樣丟棄
    def __init__(self):
        self.lock = threading.Lock()
        self.running = False; self.paused = False
        self.session = ""; self.platform = ""; self.url = ""; self.channel = ""
        self.status = "閒置"; self.error = ""; self.next_step = "貼上 YouTube／Twitch 公開直播連結，開啟聊天室翻譯。"
        self.started = 0.0; self.cfg = dict(DEFAULTS)
        self.lines = []; self.rev = 0; self.index_seq = 0
        self.seen_ids = {}; self.pending = []; self.cache = {}
        self.recv_times = []
        self.stats = {"received": 0, "emitted": 0, "dropped": 0, "merged": 0,
                      "deduped": 0, "translated": 0, "skipped": 0, "failed": 0,
                      "cache_hits": 0, "paused_dropped": 0, "no_provider": 0}
        self.stop_event = threading.Event()
        self.translate_fn = None  # 測試注入；正式走 translate_with_fallback
        self._source_thread = None; self._worker_thread = None
        # v1.6.1 三狀態與聊天重播
        self.chat_kind = "unknown"  # live/replay/none/twitch/unknown
        self.replay_mode = "follow"  # follow 跟隨播放 / browse 全部載入瀏覽
        self.player_offset_ms = 0
        self._prev_offset_ms = -1
        self.replay_store = []       # 已載入重播訊息（依 offset 排序）
        self._replay_seen = set()
        self._replay_emitted = set()  # 已發出 store index 對應 id/序號
        self._replay_emit_seq = 0
        self.replay_loaded_up_to_ms = -1
        self.replay_complete = False
        self.replay_seek_cont = ""
        self._replay_seek_request = None  # 待跳窗 offset_ms
        self.epoch = 0  # seek/重開時遞增，客戶端看到變化就清空重讀
        self.video_title = ""; self.length_seconds = 0
    # -- 生命週期 --
    def start(self, url, cfg, offset_ms=0, replay_mode=None):
        platform = detect_platform(url or "")
        bili_room = None
        if platform == "bilibili" or extract_bilibili_input(url or ""):
            info = extract_bilibili_input(url or "")
            if info and info.get("kind") == "live":
                bili_room = info.get("room_id")
            elif info and info.get("kind") == "short":
                try:
                    resolved = resolve_bilibili(url, enrich=False)
                    if resolved.get("kind") == "live":
                        bili_room = resolved.get("room_id")
                        url = resolved.get("canonical_url") or url
                except Exception:
                    bili_room = None
            if not bili_room:
                raise ChatSourceError(
                    "Bilibili 彈幕翻譯只支援直播房間連結（live.bilibili.com/房間號）；"
                    "影片/番劇沒有即時彈幕流可接。下一步：貼直播房間連結，"
                    "或影片用官方字幕/音訊辨識翻譯。")
            platform = "bilibili"
        if platform == "youtube" and not youtube_id(url):
            raise ChatSourceError("YouTube 連結裡找不到影片 ID。下一步：貼 watch／live 連結。")
        if platform == "twitch" and not twitch_channel_from_url(url):
            raise ChatSourceError("Twitch 連結裡找不到頻道名稱（VOD 存檔聊天重播目前不支援）。"
                                  "下一步：貼 twitch.tv/頻道 直播連結。")
        if platform not in ("youtube", "twitch", "bilibili"):
            raise ChatSourceError("聊天室翻譯目前支援 YouTube、Twitch 公開直播與 "
                                  "Bilibili 直播彈幕。HLS／其他平台沒有公開聊天來源可讀；"
                                  "請貼 YouTube、Twitch 或 Bilibili 直播連結。")
        self.stop()
        with self.lock:
            self.running = True; self.paused = False
            self.session = uuid.uuid4().hex[:12]
            self.platform = platform; self.url = url
            self.channel = (youtube_id(url) if platform == "youtube"
                            else str(bili_room) if platform == "bilibili"
                            else twitch_channel_from_url(url))
            self.cfg = dict(cfg or DEFAULTS)
            self.status = "連線中…"; self.error = ""
            self.next_step = "正在連接公開聊天室（免登入、免金鑰）。"
            self.started = time.time()
            self.lines = []; self.rev = 0; self.index_seq = 0
            self.seen_ids = {}; self.pending = []; self.recv_times = []
            self.stats = {k: 0 for k in self.stats}
            self.stop_event = threading.Event()
            self.chat_kind = ("twitch" if platform == "twitch"
                              else "danmaku" if platform == "bilibili"
                              else "unknown")
            REFINE_CHAT.reset()
            self.replay_mode = replay_mode if replay_mode in ("follow", "browse") \
                else (cfg.get("chat_replay_mode") if (cfg or {}).get("chat_replay_mode")
                      in ("follow", "browse") else "follow")
            try:
                self.player_offset_ms = max(0, int(offset_ms or 0))
            except (TypeError, ValueError):
                self.player_offset_ms = 0
            self._prev_offset_ms = self.player_offset_ms
            self.replay_store = []; self._replay_seen = set()
            self._replay_emitted = set(); self._replay_emit_seq = 0
            self.replay_loaded_up_to_ms = -1; self.replay_complete = False
            self.replay_seek_cont = ""; self._replay_seek_request = None
            self.epoch += 1
            self.video_title = ""; self.length_seconds = 0
            session = self.session
        self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker_thread.start()
        runner = (self._run_youtube if platform == "youtube"
                  else self._run_bilibili_danmaku if platform == "bilibili"
                  else self._run_twitch)
        self._source_thread = threading.Thread(target=runner, daemon=True)
        self._source_thread.start()
        return session
    def stop(self):
        was = self.running
        self.running = False
        self.stop_event.set()
        with self.lock:
            self.pending = []
            if was:
                self.status = "已停止"
                self.next_step = "可重新開啟聊天室翻譯。"
    def set_paused(self, paused):
        with self.lock:
            self.paused = bool(paused)
            if self.running:
                self.status = "已暫停（暫停期間的新訊息不接收）" if self.paused else "已連線"
        return self.paused
    def _set_state(self, status, error="", next_step=None):
        with self.lock:
            self.status = status
            self.error = error or ""
            if next_step is not None:
                self.next_step = next_step
    # -- 接收 --
    def ingest(self, msg, now=None):
        now = now if now is not None else time.time()
        text = (msg.get("text") or "").strip()
        if not text:
            return None
        with self.lock:
            self.stats["received"] += 1
            self.recv_times.append(now)
            self.recv_times = [t for t in self.recv_times if now - t <= 60]
            if self.paused:
                self.stats["paused_dropped"] += 1
                return None
            mid = msg.get("id") or ""
            if mid:
                if mid in self.seen_ids:
                    self.stats["deduped"] += 1
                    return None
                self.seen_ids[mid] = now
                if len(self.seen_ids) > 4000:
                    for k in list(self.seen_ids)[:1000]:
                        self.seen_ids.pop(k, None)
            merge_key = re.sub(r"\s+", " ", text.lower())
            offset_ms = msg.get("video_offset_ms", -1)
            try:
                offset_ms = int(offset_ms)
            except (TypeError, ValueError):
                offset_ms = -1
            for line in reversed(self.lines[-100:]):
                if line["_merge_key"] != merge_key:
                    continue
                # 重播以影片時間軸判合併窗；直播以牆鐘時間
                if offset_ms >= 0 and line.get("video_offset_ms", -1) >= 0:
                    within = abs(offset_ms - line["video_offset_ms"]) <= self.MERGE_WINDOW * 1000
                else:
                    within = now - line["ts"] <= self.MERGE_WINDOW
                if within:
                    line["repeat_count"] += 1
                    if offset_ms < 0:
                        line["ts"] = now
                    self.rev += 1; line["rev"] = self.rev
                    self.stats["merged"] += 1
                    return line
            decision = chat_translate_decision(text, self.cfg, msg.get("emotes"))
            self.rev += 1
            line = {"index": self.index_seq, "rev": self.rev, "id": mid,
                    "platform": msg.get("platform") or self.platform,
                    "author": msg.get("author") or "", "text": text,
                    "translated": decision["converted"],
                    "fast_translated": decision["converted"],
                    "refine_status": "fast", "refine_engine": "",
                    "lang": decision["lang"],
                    "lang_label": decision["lang_label"], "ts": msg.get("ts") or now,
                    "kind": msg.get("kind") or "normal",
                    "kind_label": CHAT_MSG_KIND_LABELS.get(msg.get("kind") or "", ""),
                    "priority": bool(msg.get("priority")),
                    "repeat_count": 1, "emotes": msg.get("emotes") or [],
                    "status": "pending", "note": decision["reason"],
                    "video_offset_ms": offset_ms,
                    "offset_label": format_video_time(offset_ms) if offset_ms >= 0 else "",
                    "time_label": (format_video_time(offset_ms) if offset_ms >= 0
                                   else time.strftime("%H:%M:%S",
                                                      time.localtime(msg.get("ts") or now))),
                    "_merge_key": merge_key}
            self.index_seq += 1
            if decision["converted"]:
                line["status"] = "converted"
                self.stats["translated"] += 1
            elif not decision["translate"]:
                line["status"] = "original_only"
                self.stats["skipped"] += 1
            elif text in self.cache:
                line["translated"] = self.cache[text]
                line["fast_translated"] = self.cache[text]
                line["status"] = "translated"
                self.stats["translated"] += 1
                self.stats["cache_hits"] += 1
            else:
                self.pending.append(line)
                self._enforce_queue_cap_locked()
            self.lines.append(line)
            if len(self.lines) > self.MAX_LINES:
                self.lines = self.lines[-self.MAX_LINES:]
            self.stats["emitted"] += 1
            return line
    def _enforce_queue_cap_locked(self):
        while len(self.pending) > self.QUEUE_CAP:
            victim = next((l for l in self.pending if not l["priority"]), None)
            if victim is None:
                break  # 全是優先訊息：永遠翻譯，允許佇列暫時超過上限
            self.pending.remove(victim)
            victim["status"] = "skipped_sampling"
            victim["note"] = "聊天太熱門，抽樣略過（只翻最新幾則）"
            self.rev += 1; victim["rev"] = self.rev
            self.stats["dropped"] += 1
            self.stats["skipped"] += 1
    def remove_by_id(self, mid):
        if not mid:
            return
        with self.lock:
            for line in self.lines:
                if line["id"] == mid and line["status"] != "deleted":
                    line["status"] = "deleted"
                    line["note"] = "已被版主刪除"
                    self.rev += 1; line["rev"] = self.rev
    # -- 聊天重播：載入 store、跟隨發出、seek 跳窗 --
    def replay_add(self, messages):
        """把一頁重播訊息放進 store（去重、依 offset 排序）。回傳新增數。"""
        added = 0
        with self.lock:
            for msg in messages or []:
                key = msg.get("id") or f"{msg.get('video_offset_ms')}|{msg.get('author')}|{msg.get('text')}"
                if key in self._replay_seen:
                    continue
                self._replay_seen.add(key)
                msg = dict(msg); msg["_store_key"] = key
                self.replay_store.append(msg)
                added += 1
            if added:
                self.replay_store.sort(key=lambda m: (m.get("video_offset_ms", -1),
                                                      m.get("ts") or 0))
                if len(self.replay_store) > self.REPLAY_STORE_CAP:
                    self.replay_store = self.replay_store[-self.REPLAY_STORE_CAP:]
                offsets = [m.get("video_offset_ms", -1) for m in self.replay_store]
                self.replay_loaded_up_to_ms = max(offsets) if offsets else -1
        if added and self.replay_mode == "browse":
            self._replay_emit()
        return added
    def _replay_emit(self):
        """依模式發出：browse 全部已載入；follow 只發 offset <= 播放位置。
        一次補發太多（seek/快轉）時保留優先訊息＋最新 REPLAY_EMIT_CAP 則，
        其餘計入抽樣丟棄明示，不讓翻譯佇列被歷史訊息淹沒。"""
        with self.lock:
            limit = None if self.replay_mode == "browse" else self.player_offset_ms
            todo = [m for m in self.replay_store
                    if m["_store_key"] not in self._replay_emitted
                    and (limit is None or 0 <= m.get("video_offset_ms", -1) <= limit)]
            if self.replay_mode == "follow" and len(todo) > self.REPLAY_EMIT_CAP:
                keep = [m for m in todo if m.get("priority")]
                rest = [m for m in todo if not m.get("priority")]
                keep += rest[-(self.REPLAY_EMIT_CAP - min(len(keep), self.REPLAY_EMIT_CAP)):] \
                    if len(keep) < self.REPLAY_EMIT_CAP else []
                keep_ids = {id(m) for m in keep}
                dropped = [m for m in todo if id(m) not in keep_ids]
                for m in dropped:
                    self._replay_emitted.add(m["_store_key"])
                self.stats["received"] += len(dropped)
                self.stats["dropped"] += len(dropped)
                todo = sorted(keep, key=lambda m: m.get("video_offset_ms", -1))
            for m in todo:
                self._replay_emitted.add(m["_store_key"])
        for m in todo:
            self.ingest({k: v for k, v in m.items() if not k.startswith("_")})
        return len(todo)
    def set_position(self, offset_ms, mode=None):
        """播放位置回報（本機 UI / 空間/App/插件）：更新跟隨位置；
        seek 跳動時清空已顯示、要求載入執行緒用 seek continuation 跳窗，
        再依新位置重發附近訊息。回傳 snapshot 摘要 dict。"""
        try:
            offset_ms = max(0, int(offset_ms or 0))
        except (TypeError, ValueError):
            raise ChatSourceError("offset_ms 必須是整數毫秒")
        seek = False
        with self.lock:
            if mode in ("follow", "browse") and mode != self.replay_mode:
                self.replay_mode = mode
                if mode == "browse":
                    seek = False
            prev = self._prev_offset_ms
            self.player_offset_ms = offset_ms
            if self.chat_kind == "replay" and self.replay_mode == "follow" \
                    and is_seek_jump(prev, offset_ms):
                seek = True
                self.lines = []; self.pending = []; self.seen_ids = {}
                self._replay_emitted = set()
                self.epoch += 1; self.rev += 1
                # store 沒涵蓋新位置附近時，請載入執行緒跳窗抓該段
                near = any(abs((m.get("video_offset_ms", -1)) - offset_ms) <= 120000
                           for m in self.replay_store)
                if not near and not self.replay_complete:
                    self._replay_seek_request = offset_ms
            self._prev_offset_ms = offset_ms
        if self.chat_kind == "replay":
            self._replay_emit()
        return {"offset_ms": offset_ms, "mode": self.replay_mode,
                "seek": seek, "epoch": self.epoch, "chat_kind": self.chat_kind}
    # -- 翻譯 worker --
    def _translate_one(self, text, cfg):
        if self.translate_fn:
            return self.translate_fn(text, cfg)
        out, _via, _warn = translate_with_fallback(
            text, "auto", cfg.get("target_lang") or "zh-TW", cfg,
            prompt_kind="chat")
        return out
    def process_pending_once(self, cfg=None):
        with self.lock:
            if not self.pending:
                return 0
            batch = sorted(self.pending, key=lambda l: (not l["priority"], l["index"]))
            batch = batch[:self.BATCH_SIZE]
            for line in batch:
                self.pending.remove(line)
        cfg = dict(cfg or self.cfg)
        cfg["target_lang"] = self.cfg.get("target_lang") or cfg.get("target_lang") or "zh-TW"
        if not self.translate_fn and not translate_available(cfg):
            with self.lock:
                for line in batch:
                    line["status"] = "no_provider"
                    line["note"] = "尚未設定翻譯供應商，只顯示原文"
                    self.rev += 1; line["rev"] = self.rev
                    self.stats["no_provider"] += 1
                self.next_step = ("聊天已連線但還沒設定翻譯供應商，所以只顯示原文。"
                                  + TRANSLATE_SETUP_HINT)
            return len(batch)
        protected = [protect_chat_text(l["text"], l.get("emotes")) for l in batch]
        results = [None] * len(batch)
        if len(batch) > 1 and not translate_template_kind(cfg):
            numbered = "\n".join(f"{i + 1}. {p}" for i, (p, _t) in enumerate(protected))
            try:
                joined = self._translate_one(numbered, cfg)
                parts = {}
                for ln in (joined or "").splitlines():
                    m = re.match(r"\s*(\d+)[.、)]\s*(.*)", ln)
                    if m:
                        parts[int(m.group(1))] = m.group(2).strip()
                if len(parts) == len(batch) and all(parts.values()):
                    results = [parts[i + 1] for i in range(len(batch))]
            except Exception:
                results = [None] * len(batch)  # 批次失敗改逐則，單則失敗不卡整體
        for i, line in enumerate(batch):
            err = ""
            if results[i] is None:
                try:
                    results[i] = self._translate_one(protected[i][0], cfg)
                except Exception as e:
                    err = str(e)[:200]
            with self.lock:
                if err or not (results[i] or "").strip():
                    line["status"] = "failed"
                    line["note"] = "翻譯失敗：" + (err or "供應商回傳空譯文")
                    self.stats["failed"] += 1
                else:
                    line["translated"] = finalize_traditional(
                        restore_chat_text(results[i].strip(), protected[i][1]),
                        cfg.get("target_lang"))
                    line["fast_translated"] = line["translated"]
                    line["status"] = "translated"
                    self.stats["translated"] += 1
                    self.cache[line["text"]] = line["translated"]
                    if len(self.cache) > 300:
                        self.cache.pop(next(iter(self.cache)), None)
                self.rev += 1; line["rev"] = self.rev
        # 雙軌：快速譯文已可顯示；Index 精修俚語背景批次，替換對應則
        for line in batch:
            if line.get("status") == "translated":
                status = REFINE_CHAT.submit(
                    line["index"], line["text"], line["translated"], cfg,
                    self._apply_refined, kind="chat",
                    priority=line.get("priority"),
                    meta={"source": line["text"]})
                with self.lock:
                    if line.get("refine_status") != "refined":
                        line["refine_status"] = (
                            "pending" if status == "pending"
                            else "kept_fast" if status in
                            ("degraded", "dropped", "cached") else "off")
                        self.rev += 1; line["rev"] = self.rev
        return len(batch)
    def _apply_refined(self, index, refined, meta):
        with self.lock:
            for line in self.lines:
                if line["index"] == index:
                    if meta.get("source") and line["text"] != meta["source"]:
                        return False
                    if line.get("status") == "deleted":
                        return False
                    if not line.get("fast_translated"):
                        line["fast_translated"] = line.get("translated", "")
                    line["translated"] = refined
                    line["refine_status"] = "refined"
                    line["refine_engine"] = refine_engine_label(self.cfg) or REFINE_ENGINE_LABEL
                    self.cache[line["text"]] = refined
                    self.rev += 1; line["rev"] = self.rev
                    return True
        return False
    def _worker_loop(self):
        while self.running and not self.stop_event.is_set():
            try:
                cfg = load_config()
                cfg["target_lang"] = self.cfg.get("target_lang") or cfg.get("target_lang")
                if self.process_pending_once(cfg) == 0:
                    time.sleep(0.3)
            except Exception:
                time.sleep(0.5)
    # -- 來源：YouTube --
    def _run_youtube(self):
        video_id = self.channel
        boot = None
        for attempt in range(3):
            try:
                boot = fetch_youtube_chat_bootstrap(video_id)
                break
            except ChatSourceError as e:
                # 機器人確認/頁面資訊屬暫時性限制，重試；會員/私人/非直播直接明講
                if attempt < 2 and ("機器人" in str(e) or "頁面資訊" in str(e)):
                    self.stop_event.wait(3)
                    continue
                self._fail(str(e))
                return
            except Exception as e:
                if attempt < 2:
                    self.stop_event.wait(3)
                    continue
                self._fail(f"連不上 YouTube 聊天室：{e}。下一步：確認網路後重新開啟聊天室翻譯。")
                return
        with self.lock:
            self.chat_kind = boot.get("kind") or "live"
            self.video_title = boot.get("title") or ""
            self.length_seconds = boot.get("length_seconds") or 0
        if boot.get("kind") == "none":
            # 三狀態之三：一般影片無聊天室／存檔無公開重播，白話明示不假裝等待
            self.running = False
            self.stop_event.set()
            self._set_state(CHAT_KIND_LABELS["none"],
                            next_step=boot.get("none_reason") or "此影片沒有聊天室。")
            return
        if boot.get("kind") == "replay":
            return self._run_youtube_replay(boot)
        self._set_state("已連線（直播中聊天）",
                        next_step="聊天翻譯中；Super Chat／會員／置頂／版主訊息優先翻譯。")
        cont, retries, first_poll = boot["continuation"], 0, True
        while self.running and not self.stop_event.is_set():
            try:
                data = youtube_live_chat_poll(boot, cont)
                messages, next_cont, timeout_ms = parse_youtube_live_chat(data)
                retries = 0
            except Exception as e:
                retries += 1
                if retries >= 3:
                    self._fail(f"YouTube 聊天連線中斷：{e}。下一步：重新開啟聊天室翻譯；"
                               "若直播已結束或聊天關閉，公開方式讀不到。")
                    return
                self.stop_event.wait(min(2 * retries, 6))
                continue
            if first_poll and len(messages) > 25:
                # 剛加入時的第一批是歷史積壓：只取最新 25 則，其餘計入丟棄數明示
                trimmed = len(messages) - 25
                with self.lock:
                    self.stats["received"] += trimmed
                    self.stats["dropped"] += trimmed
                messages = messages[-25:]
            first_poll = False
            for msg in messages:
                self.ingest(msg)
            if not next_cont:
                self._fail("YouTube 聊天室已結束或關閉（沒有下一個 continuation）。"
                           "下一步：確認直播仍在進行、聊天公開可見後重新開啟。")
                return
            cont = next_cont
            self.stop_event.wait(max(1.0, min((timeout_ms or 5000) / 1000, 6.0)))
    def _run_youtube_replay(self, boot):
        """已結束存檔聊天重播：逐頁載入 store，跟隨模式依播放位置發出、
        瀏覽模式全部發出；seek 時用 playerSeekContinuationData 跳到該段。"""
        self._set_state("已連線（直播存檔・聊天重播）",
                        next_step="重播跟隨播放進度顯示；可切「全部載入瀏覽」一次看已載入的全部。")
        if boot.get("initial_messages"):
            self.replay_add(boot["initial_messages"])
        cont, retries = boot["continuation"], 0
        while self.running and not self.stop_event.is_set():
            with self.lock:
                seek_req, seek_cont = self._replay_seek_request, self.replay_seek_cont
                offset = self.player_offset_ms
            use_cont, use_offset = cont, offset
            if seek_req is not None and seek_cont:
                use_cont, use_offset = seek_cont, seek_req
            try:
                data = youtube_live_chat_replay_poll(boot, use_cont, use_offset)
                parsed = parse_youtube_chat_response(data)
                retries = 0
            except Exception as e:
                retries += 1
                if retries >= 3:
                    self._fail(f"聊天重播載入中斷：{e}。下一步：重新開啟聊天室翻譯；"
                               "已載入的部分仍可瀏覽。")
                    return
                self.stop_event.wait(min(2 * retries, 6))
                continue
            with self.lock:
                if parsed["seek_continuation"]:
                    self.replay_seek_cont = parsed["seek_continuation"]
                if seek_req is not None:
                    self._replay_seek_request = None
            self.replay_add(parsed["messages"])
            if self.replay_mode == "follow":
                self._replay_emit()
            cont = parsed["next_continuation"]
            if not cont:
                with self.lock:
                    self.replay_complete = True
                self._set_state("聊天重播已全部載入",
                                next_step="跟隨模式會依播放進度顯示；也可切「全部載入瀏覽」。")
                return
            self.stop_event.wait(0.3)
    # -- 來源：Twitch --
    def _run_twitch(self):
        channel = self.channel
        retries = 0
        while self.running and not self.stop_event.is_set():
            sock = None
            try:
                ctx = ssl.create_default_context()
                raw = socket.create_connection(("irc.chat.twitch.tv", 6697), timeout=15)
                sock = ctx.wrap_socket(raw, server_hostname="irc.chat.twitch.tv")
                sock.settimeout(1.0)
                nick = "justinfan" + str(int(time.time() * 1000) % 100000000)
                sock.sendall(("CAP REQ :twitch.tv/tags twitch.tv/commands\r\n"
                              f"NICK {nick}\r\nJOIN #{channel}\r\n").encode())
                self._set_state("已連線", next_step="聊天翻譯中（匿名唯讀，不用登入）。"
                                "Twitch 置頂訊息不經匿名 IRC 傳送，無法顯示置頂標記。")
                retries = 0
                buf = b""
                while self.running and not self.stop_event.is_set():
                    try:
                        chunk = sock.recv(8192)
                    except socket.timeout:
                        continue
                    if not chunk:
                        raise ConnectionError("Twitch IRC 連線被關閉")
                    buf += chunk
                    while b"\n" in buf:
                        raw_line, buf = buf.split(b"\n", 1)
                        event = parse_twitch_irc_line(raw_line.decode("utf-8", "ignore"))
                        if event["type"] == "ping":
                            sock.sendall(f"PONG :{event['token']}\r\n".encode())
                        elif event["type"] == "privmsg":
                            self.ingest(event)
                        elif event["type"] == "clearmsg":
                            self.remove_by_id(event.get("target_id"))
                        elif event["type"] == "roomstate":
                            tags = event.get("tags") or {}
                            notes = []
                            if tags.get("subs-only") == "1":
                                notes.append("訂閱者限定發言（公開仍可讀）")
                            if tags.get("followers-only") not in (None, "-1"):
                                notes.append("追隨者限定發言（公開仍可讀）")
                            if tags.get("emote-only") == "1":
                                notes.append("僅表情模式")
                            if notes:
                                self._set_state("已連線（" + "、".join(notes) + "）")
                        elif event["type"] == "notice" and event.get("text"):
                            self._set_state("已連線", next_step="Twitch 通知：" + event["text"])
            except Exception as e:
                retries += 1
                if retries >= 3 or not self.running:
                    if self.running:
                        self._fail(f"連不上 Twitch 聊天室：{e}。下一步：確認網路與防火牆允許"
                                   "連出 6697 埠（TLS），頻道名稱正確且正在直播；"
                                   "會員/私人聊天公開方式讀不到，本程式不繞限制。")
                    return
                self._set_state(f"連線中斷，自動重連（{retries}/3）…", error=str(e)[:200])
                self.stop_event.wait(min(2 * retries, 6))
            finally:
                if sock:
                    try:
                        sock.close()
                    except Exception:
                        pass
    # -- 來源：Bilibili 直播彈幕（匿名 WebSocket，只讀） --
    def _run_bilibili_danmaku(self):
        room_id = int(self.channel)
        retries = 0
        while self.running and not self.stop_event.is_set():
            sock = None
            try:
                info = bilibili_danmaku_info(room_id)
                buvid = bilibili_buvid()
                last_err = None
                connected = None
                for use_tls in (True, False):
                    for host_entry in info["hosts"]:
                        try:
                            connected = _danmaku_ws_connect(
                                host_entry, room_id, info["token"], buvid,
                                use_tls=use_tls)
                            break
                        except Exception as e:
                            last_err = e
                    if connected:
                        break
                if not connected:
                    raise ConnectionError(
                        f"彈幕主機都連不上：{last_err}")
                sock, parser, tls_note = connected
                sock.settimeout(1.0)
                self._set_state(
                    "已連線（Bilibili 直播彈幕）",
                    next_step="彈幕翻譯中（匿名只讀、不登入；未登入暱稱由"
                              "官方遮罩，彈幕文字可讀）。" + tls_note)
                retries = 0
                authed = False
                last_hb = 0.0
                packet_rest = b""
                while self.running and not self.stop_event.is_set():
                    if time.time() - last_hb >= 30:
                        sock.sendall(ws_encode_frame(
                            danmaku_packet(2, "[object Object]")))
                        last_hb = time.time()
                    try:
                        chunk = sock.recv(65536)
                    except socket.timeout:
                        continue
                    if not chunk:
                        raise ConnectionError("彈幕連線被伺服器關閉")
                    for opcode, payload in parser.feed(chunk):
                        if opcode == 9:  # ping -> pong
                            sock.sendall(ws_encode_frame(payload, opcode=10))
                            continue
                        if opcode == 8:
                            raise ConnectionError("彈幕伺服器要求關閉連線")
                        if opcode not in (1, 2):
                            continue
                        events, packet_rest = parse_danmaku_packets(
                            packet_rest + payload)
                        for ev in events:
                            if ev["op"] == 8:  # 認證回覆
                                try:
                                    code = json.loads(
                                        ev["body"].decode(
                                            "utf-8", "ignore")).get("code")
                                except Exception:
                                    code = None
                                if code != 0:
                                    raise ConnectionError(
                                        f"彈幕認證被拒（code {code}）："
                                        "可能房間未開播或介面風控；"
                                        "本程式不冒充登入、不繞風控")
                                authed = True
                            elif ev["op"] == 5 and ev["body"]:
                                try:
                                    msg = json.loads(ev["body"].decode(
                                        "utf-8", "ignore"))
                                except Exception:
                                    continue
                                if msg.get("cmd") == "LOG_IN_NOTICE":
                                    self._set_state(
                                        "已連線（Bilibili 直播彈幕）",
                                        next_step="彈幕翻譯中（匿名只讀）："
                                                  "未登入無法查看他人暱稱"
                                                  "（官方遮罩），彈幕文字"
                                                  "照常翻譯。" + tls_note)
                                    continue
                                parsed = parse_danmaku_event(msg)
                                if parsed:
                                    self.ingest(parsed)
            except Exception as e:
                retries += 1
                if retries >= 3 or not self.running:
                    if self.running:
                        self._fail(
                            f"接不到 Bilibili 彈幕：{e}。下一步：確認房間"
                            "正在直播、網路/防火牆允許直連彈幕主機 "
                            "443/2244 埠後重新開啟；官方播放器內彈幕層"
                            "仍可用開關控制，翻譯字幕可走官方字幕或"
                            "音訊辨識。本程式不擷取 Cookie、不冒充登入、"
                            "不繞風控。")
                    return
                self._set_state(f"彈幕連線中斷，自動重連（{retries}/3）…",
                                error=str(e)[:200])
                self.stop_event.wait(min(2 * retries, 6))
            finally:
                if sock:
                    try:
                        sock.close()
                    except Exception:
                        pass
    def _fail(self, message):
        self.running = False
        self.stop_event.set()
        self._set_state("連線失敗", error=message, next_step=message)
    # -- 查詢 --
    def snapshot(self):
        with self.lock:
            now = time.time()
            per_min = sum(1 for t in self.recv_times if now - t <= 60)
            cfg = self.cfg
            provider_ok = bool(self.translate_fn) or translate_available(cfg)
            source_label = {"youtube": "YouTube", "twitch": "Twitch",
                            "bilibili": "Bilibili 彈幕"}.get(self.platform, "未連接")
            stats = dict(self.stats)
            stats.update(msgs_per_minute=per_min, queue_len=len(self.pending),
                         queue_cap=self.QUEUE_CAP)
            kind_label = CHAT_KIND_LABELS.get(self.chat_kind, CHAT_KIND_LABELS["unknown"])
            plain = (f"聊天室：{source_label}｜{kind_label}"
                     + (f"（{self.channel}）" if self.channel else "")
                     + f"｜{self.status}｜每分鐘約 {per_min} 則｜抽樣丟棄 {stats['dropped']} 則"
                     + (f"｜錯誤：{self.error}" if self.error else "")
                     + f"｜下一步：{self.next_step}")
            return {"running": self.running, "paused": self.paused,
                    "session_id": self.session, "platform": self.platform,
                    "source": source_label, "channel": self.channel, "url": self.url,
                    "status": self.status, "error": self.error,
                    "next_step": self.next_step, "plain_status": plain,
                    "target_lang": cfg.get("target_lang") or "zh-TW",
                    "translate_mode": cfg.get("chat_translate_mode") or "auto",
                    "translate_mode_label": CHAT_MODE_LABELS.get(
                        cfg.get("chat_translate_mode") or "auto", ""),
                    "provider_available": provider_ok,
                    "provider_note": "" if provider_ok else
                        "尚未設定翻譯供應商，聊天只顯示原文。" + TRANSLATE_SETUP_HINT,
                    "chat_kind": self.chat_kind, "chat_kind_label": kind_label,
                    "epoch": self.epoch, "video_title": self.video_title,
                    "length_seconds": self.length_seconds,
                    "official_url": self.url,
                    "replay": {"mode": self.replay_mode,
                               "player_offset_ms": self.player_offset_ms,
                               "player_offset_label": format_video_time(self.player_offset_ms),
                               "loaded_count": len(self.replay_store),
                               "loaded_up_to_ms": self.replay_loaded_up_to_ms,
                               "loaded_up_to_label": format_video_time(
                                   self.replay_loaded_up_to_ms)
                               if self.replay_loaded_up_to_ms >= 0 else "",
                               "complete": self.replay_complete,
                               "seek_available": bool(self.replay_seek_cont)},
                    "send": {"copy": True, "copy_and_open_official": True,
                             "login_send": False,
                             "login_send_note": "登入發言本版未內建（Twitch 官方登入已可用於搜尋、"
                                                "token 共用，但直接發言尚未接上）；"
                                                "請用複製譯文貼到官方平台，或用瀏覽器插件發言。"},
                    "refine": REFINE_CHAT.status(cfg),
                    "stats": stats, "next": self.rev}
    def messages_since(self, cursor):
        with self.lock:
            reset = cursor > self.rev
            lines = []
            for line in self.lines:
                if reset or line["rev"] > cursor:
                    lines.append({k: v for k, v in line.items()
                                  if not k.startswith("_")})
            lines.sort(key=lambda l: l["index"])
            return {"lines": lines, "next": self.rev, "reset": reset,
                    "epoch": self.epoch, "chat_kind": self.chat_kind,
                    "chat_kind_label": CHAT_KIND_LABELS.get(
                        self.chat_kind, CHAT_KIND_LABELS["unknown"]),
                    "player_offset_ms": self.player_offset_ms,
                    "replay_mode": self.replay_mode}

CHAT = ChatPipeline()


# ---------- v1.6.4 Bilibili（影片／直播／番劇影視／搜尋／官方字幕） ----------
# 邊界：只處理公開內容、免登入；不實作主站 Cookie 登入、不要求貼
# SESSDATA/Cookie、不讀取或外傳瀏覽器 Cookie；不繞 DRM／地區／大會員／
# 付費／年齡／風控，不偽造指紋。搜尋與 WBI 簽名為自寫最小實作，
# 未使用 GPL bilibili-api-python、未複製其程式碼。
# 播放用官方外鏈播放器 player.bilibili.com/player.html 與官方直播嵌入
# live.bilibili.com/blanc；地區/會員/付費/下架由官方播放器如實顯示。
# 官方 CC/AI 字幕：匿名 player/wbi/v2 多數回空清單（字幕軌需登入主站），
# 本程式明示此事並退回既有 yt-dlp/ffmpeg 公開音訊→STT→翻譯管線，
# 不假裝有字幕。官方播放器沒有可靠公開 postMessage 進度協定，
# 字幕同步用可校正的本地計時（開始/暫停/±5 秒/手動秒數），介面明示。
BILI_SEARCH_TYPES = {"video": "video", "live": "live",
                     "bangumi": "media_bangumi", "ft": "media_ft"}
BILI_ORDER_MAP = {"relevance": "totalrank", "date": "pubdate",
                  "views": "click", "danmaku": "dm", "favorites": "stow"}
BILI_MIN_INTERVAL = 0.8  # 自我限流：對 Bilibili 的請求至少間隔秒數
_bili_cache = {}
_bili_lock = threading.Lock()
_bili_last_req = [0.0]
BILI_LOGIN_NOTE = ("Bilibili 登入用 QR 掃碼（手機 B站 App 掃描確認）："
                   "登入後可用官方 CC/AI 字幕軌與留言/彈幕發言（預覽確認"
                   "才送出）；session 以 DPAPI 加密只存這台電腦、只送 "
                   "bilibili.com，不要求貼 SESSDATA、不讀瀏覽器 Cookie。"
                   "passport 為非官方文件端點、可能失效；會員/地區/付費"
                   "只用帳號本身權限，不繞過。官方嵌入播放器若跳出登入"
                   "提示，可關閉提示繼續匿名播放（畫質與官方字幕軌可能"
                   "受限）。注意：QR 登入只套用到本程式的官方字幕軌/"
                   "留言/彈幕呼叫，不會套用到嵌入播放器（跨來源 iframe "
                   "塞不了 cookie，本程式不假裝已登入播放器）。播放器"
                   "跳登入或 30 秒試看時：同一瀏覽器先開 bilibili.com "
                   "登入再按「重載播放器」（第三方 cookie 可能仍被瀏覽器"
                   "擋下）、或在播放器降 480P/360P、或按「在 Bilibili "
                   "開啟」官方頁播放。")

class BilibiliError(RuntimeError):
    def __init__(self, message, kind="error", code=None):
        super().__init__(message)
        self.kind = kind  # risk=412/風控, notfound, http, parse
        self.code = code  # Bilibili API code（查證播放狀態用）

def _bili_throttle():
    with _bili_lock:
        wait = _bili_last_req[0] + BILI_MIN_INTERVAL - time.time()
        if wait > 0:
            time.sleep(wait)
        _bili_last_req[0] = time.time()

def _bili_cache_get(key, ttl):
    ent = _bili_cache.get(key)
    if ent and time.time() - ent[0] < ttl:
        return ent[1]
    return None

def _bili_cache_put(key, value):
    if len(_bili_cache) > 200:
        _bili_cache.clear()
    _bili_cache[key] = (time.time(), value)
    return value

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def _bili_http(url, timeout=20, follow=True, cookie="", data=None):
    """回 (status, headers, body_bytes)。只送誠實 UA 與 Referer，
    不偽造指紋。cookie 只在掃碼登入後、且目標主機為 bilibili.com
    網域時才帶（session 不送往其他網域）；headers 另含 _set_cookie
    清單供登入流程取 session（不得寫入 log/回應）。"""
    _bili_throttle()
    headers = {
        "User-Agent": "AILiveTranslate/" + VERSION + " (Windows local)",
        "Referer": "https://www.bilibili.com/",
        "Accept": "application/json,text/plain,*/*"}
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    if cookie and (host == "bilibili.com" or host.endswith(".bilibili.com")):
        headers["Cookie"] = cookie
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=data, headers=headers)
    opener = urllib.request.build_opener() if follow else \
        urllib.request.build_opener(_NoRedirect())
    try:
        with opener.open(req, timeout=timeout) as r:
            hdrs = dict(r.headers)
            hdrs["_set_cookie"] = r.headers.get_all("Set-Cookie") or []
            return r.status, hdrs, r.read()
    except urllib.error.HTTPError as e:
        hdrs = dict(e.headers or {})
        hdrs["_set_cookie"] = (e.headers.get_all("Set-Cookie")
                               if e.headers else []) or []
        return e.code, hdrs, e.read()

def _bili_json(url, timeout=20, cookie=""):
    try:
        status, _headers, body = _bili_http(url, timeout=timeout,
                                            cookie=cookie)
    except Exception as e:
        raise BilibiliError(f"連不上 Bilibili：{e}", "http")
    if status == 412:
        raise BilibiliError(
            "Bilibili 回 412（風控攔截）：請求太頻繁或介面風控，"
            "本程式不會偽造指紋或繞風控。請稍後再試，或用 Bilibili "
            "搜尋頁備援連結。", "risk")
    if status != 200:
        raise BilibiliError(f"Bilibili 回 HTTP {status}", "http")
    try:
        data = json.loads(body.decode("utf-8", "replace"))
    except Exception:
        raise BilibiliError("Bilibili 回應不是 JSON（介面可能已變更）", "parse")
    code = data.get("code")
    if code in (-352, -412, -509, -799):
        raise BilibiliError(
            f"Bilibili 風控攔截（code {code}：{data.get('message') or ''}）："
            "本程式不會偽造指紋或繞風控。請稍後再試，或用 Bilibili "
            "搜尋頁備援連結。", "risk", code=code)
    return data

# WBI 簽名（自寫最小實作）：nav 取 img/sub key，依公開的固定重排表
# 產生 mixin key，參數排序後 md5(query + mixin) 為 w_rid。
_BILI_MIXIN_TABLE = [46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3,
                     45, 35, 27, 43, 5, 49, 33, 9, 42, 19, 29, 28, 14, 39,
                     12, 38, 41, 13, 37, 48, 7, 16, 24, 55, 40, 61, 26, 17,
                     0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 6, 63, 57,
                     62, 11, 36, 20, 34, 44, 52]

def bili_wbi_mixin(img_key, sub_key):
    raw = (img_key or "") + (sub_key or "")
    return "".join(raw[i] for i in _BILI_MIXIN_TABLE if i < len(raw))[:32]

def bili_wbi_sign(params, mixin, wts=None):
    p = {k: re.sub(r"[!'()*]", "", str(v)) for k, v in (params or {}).items()}
    p["wts"] = str(int(wts if wts is not None else time.time()))
    query = urllib.parse.urlencode(sorted(p.items()))
    p["w_rid"] = hashlib.md5((query + mixin).encode()).hexdigest()
    return p

def _bili_wbi_mixin_cached():
    hit = _bili_cache_get("wbi_mixin", 6 * 3600)
    if hit:
        return hit
    data = _bili_json("https://api.bilibili.com/x/web-interface/nav")
    wbi = (data.get("data") or {}).get("wbi_img") or {}
    def _key(url):
        return (url or "").rsplit("/", 1)[-1].split(".")[0]
    mixin = bili_wbi_mixin(_key(wbi.get("img_url")), _key(wbi.get("sub_url")))
    if len(mixin) < 32:
        raise BilibiliError("取不到 Bilibili WBI 簽名金鑰（介面可能已變更）",
                            "parse")
    return _bili_cache_put("wbi_mixin", mixin)

def _bili_signed_json(base, params, cookie=""):
    signed = bili_wbi_sign(params, _bili_wbi_mixin_cached())
    return _bili_json(base + "?" + urllib.parse.urlencode(signed),
                      cookie=cookie)

def _bili_strip_em(text):
    out = re.sub(r"</?em[^>]*>", "", text or "")
    out = (out.replace("&amp;", "&").replace("&lt;", "<")
           .replace("&gt;", ">").replace("&quot;", '"')
           .replace("&#39;", "'"))
    return out.strip()

def _bili_int(v, default=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default

def extract_bilibili_input(text):
    """從連結或分享文字解析 Bilibili 目標；解析不到回 None。
    支援 BV/av、多 P（p/cid）、b23.tv 短連結、番劇/影視 ep/ss、
    直播房間、官方外鏈播放器連結、分享文字夾帶連結與裸 BV/av 號。"""
    text = (text or "").strip()
    if not text:
        return None
    candidates = re.findall(r"https?://[^\s<>\"'）】」]+", text)
    for cand in candidates:
        cand = cand.rstrip("。，、；：！？)]}>\"'")
        parsed = _parse_bilibili_url(cand)
        if parsed:
            parsed["source_text"] = text
            return parsed
    m = re.search(r"\b(BV[0-9A-Za-z]{10})\b", text)
    if m:
        return {"kind": "video", "bvid": m.group(1), "p": 1,
                "source_text": text}
    m = re.search(r"(?<![0-9A-Za-z])av(\d+)\b", text, re.I)
    if m:
        return {"kind": "video", "aid": int(m.group(1)), "p": 1,
                "source_text": text}
    return None

def _parse_bilibili_url(url):
    try:
        u = urllib.parse.urlparse(url)
    except Exception:
        return None
    host = (u.hostname or "").lower()
    q = urllib.parse.parse_qs(u.query)
    def q1(name):
        return (q.get(name) or [""])[0]
    p = max(1, _bili_int(q1("p"), 1))
    t = _bili_int(q1("t"), 0)
    cid = _bili_int(q1("cid"), 0) or None
    if host in ("b23.tv", "www.b23.tv"):
        code = u.path.strip("/").split("/")[0]
        if code:
            return {"kind": "short", "short_url": url, "code": code}
        return None
    if host == "live.bilibili.com" or host.endswith(".live.bilibili.com"):
        m = re.match(r"/(\d+)", u.path)
        if m:
            return {"kind": "live", "room_id": int(m.group(1))}
        return None
    if not (host == "bilibili.com" or host.endswith(".bilibili.com")):
        return None
    m = re.search(r"/video/(BV[0-9A-Za-z]{10}|av\d+)", u.path)
    if m:
        ident = m.group(1)
        out = {"kind": "video", "p": p, "t": t, "cid": cid}
        if ident.startswith("BV"):
            out["bvid"] = ident
        else:
            out["aid"] = int(ident[2:])
        return out
    m = re.search(r"/bangumi/play/(ep|ss)(\d+)", u.path)
    if m:
        out = {"kind": "bangumi", "t": t}
        out["episode_id" if m.group(1) == "ep" else "season_id"] = \
            int(m.group(2))
        return out
    if "player.html" in u.path:
        if q1("episodeId") or q1("seasonId"):
            return {"kind": "bangumi", "t": t,
                    "episode_id": _bili_int(q1("episodeId")) or None,
                    "season_id": _bili_int(q1("seasonId")) or None}
        if q1("bvid") or q1("aid"):
            return {"kind": "video", "bvid": q1("bvid") or None,
                    "aid": _bili_int(q1("aid")) or None,
                    "p": p, "t": t, "cid": cid}
    return None

def canonical_bilibili_url(info):
    kind = info.get("kind")
    if kind == "video":
        ident = info.get("bvid") or ("av%s" % info.get("aid"))
        url = f"https://www.bilibili.com/video/{ident}"
        if _bili_int(info.get("p"), 1) > 1:
            url += f"?p={info['p']}"
        return url
    if kind == "bangumi":
        if info.get("episode_id"):
            return ("https://www.bilibili.com/bangumi/play/ep%s"
                    % info["episode_id"])
        return ("https://www.bilibili.com/bangumi/play/ss%s"
                % info.get("season_id"))
    if kind == "live":
        return f"https://live.bilibili.com/{info.get('room_id')}"
    return info.get("short_url") or ""

def bilibili_embed_url(info, danmaku=True, t=None):
    """官方外鏈/直播嵌入播放器網址；danmaku 開關只影響彈幕層，
    翻譯字幕疊在 iframe 外層上方，不會被彈幕遮住。"""
    kind = info.get("kind")
    start = _bili_int(t if t is not None else info.get("t"), 0)
    if kind == "live":
        return (f"https://live.bilibili.com/blanc/{info.get('room_id')}"
                "?liteVersion=true")
    # 官方分享嵌入碼格式：isOutside=true&aid=&bvid=&cid=&p=
    # 實證只給 bvid（缺 aid/cid）嵌入會進官方錯誤頁，aid/cid/p 必帶
    # （cid 由 view 回傳校正）；番劇 episodeId 必填、seasonId 輔助。
    params = {"isOutside": "true"}
    if kind == "bangumi" and info.get("episode_id"):
        params["episodeId"] = info["episode_id"]
        if info.get("season_id"):
            params["seasonId"] = info["season_id"]
    elif kind == "bangumi" and info.get("season_id"):
        params["seasonId"] = info["season_id"]
    else:
        if info.get("aid"):
            params["aid"] = info["aid"]
        if info.get("bvid"):
            params["bvid"] = info["bvid"]
        if info.get("cid"):
            params["cid"] = info["cid"]
        params["p"] = max(1, _bili_int(info.get("p"), 1))
    params["danmaku"] = "1" if danmaku else "0"
    params["autoplay"] = "1"
    if start > 0:
        params["t"] = start
    return ("https://player.bilibili.com/player.html?"
            + urllib.parse.urlencode(params))

def _bili_follow_short(short_url):
    url = short_url
    for _ in range(5):
        host = (urllib.parse.urlparse(url).hostname or "").lower()
        if not (host in ("b23.tv", "www.b23.tv")
                or host == "bilibili.com" or host.endswith(".bilibili.com")):
            raise BilibiliError("短連結重定向到非 Bilibili 網域，已停止跟隨")
        try:
            status, headers, _body = _bili_http(url, follow=False)
        except Exception as e:
            raise BilibiliError(f"b23.tv 短連結連不上：{e}", "http")
        loc = headers.get("Location") or headers.get("location") or ""
        if status in (301, 302, 303, 307, 308) and loc:
            url = urllib.parse.urljoin(url, loc)
            parsed = _parse_bilibili_url(url)
            if parsed and parsed.get("kind") != "short":
                return parsed
            continue
        parsed = _parse_bilibili_url(url)
        if parsed and parsed.get("kind") != "short":
            return parsed
        if status in (301, 302, 303, 307, 308) or status == 200:
            raise BilibiliError(
                "b23.tv 短連結指向的不是影片/直播/番劇頁（可能是專欄、"
                "動態或已下架內容），無法嵌入播放。下一步：按「在 "
                "Bilibili 開啟」確認，或貼影片頁完整連結。", "notfound")
        raise BilibiliError(
            f"b23.tv 短連結無法解析（HTTP {status}，可能已失效或被風控）",
            "risk" if status == 412 else "notfound")
    raise BilibiliError("b23.tv 短連結重定向次數過多，已停止", "risk")

def resolve_bilibili(text, enrich=True, p_override=None):
    """解析並（可選）以匿名公開介面補標題/分P/集數/直播狀態。
    補資料失敗不假裝：notes/error 明示，embed 仍依已知 ID 組官方播放器，
    地區/會員/付費/下架由官方播放器如實顯示。"""
    parsed = extract_bilibili_input(text)
    if not parsed:
        raise BilibiliError("解析不到 Bilibili 連結：請貼 BV/av 連結、"
                            "b23.tv 短連結、番劇 ep/ss 連結、直播房間連結，"
                            "或含連結的分享文字")
    if parsed.get("kind") == "short":
        parsed = _bili_follow_short(parsed["short_url"])
    info = {"platform": "bilibili", "notes": [], "error": "",
            "title": "", "owner": "", "thumbnail": "", "duration": 0,
            "live": False, "pages": [], "episodes": []}
    info.update({k: v for k, v in parsed.items() if k != "source_text"})
    if p_override:
        info["p"] = max(1, _bili_int(p_override, 1))
    if enrich:
        try:
            if info["kind"] == "video":
                _bili_enrich_video(info)
            elif info["kind"] == "bangumi":
                _bili_enrich_bangumi(info)
            elif info["kind"] == "live":
                _bili_enrich_live(info)
        except BilibiliError as e:
            info["error"] = str(e)
            info["playback"] = bilibili_playback_status(
                kind=info["kind"], code=e.code if e.code is not None
                else ("risk" and -412 if e.kind == "risk" else None),
                message=str(e))
            if info["playback"]["level"] != "blocked":
                info["notes"].append(
                    "公開資料補齊失敗（" + str(e) + "）；播放器仍用官方"
                    "外鏈，若已下架/地區/會員限定，官方播放器會如實"
                    "顯示，本程式不繞過。")
    if info["kind"] == "video" and not (info.get("aid") and info.get("cid")):
        # view 查詢失敗時 aid/cid 可能缺失：先以 pagelist 備援補 cid/分P，
        # 避免只帶 bvid 的嵌入進官方錯誤頁還假裝正常。
        try:
            _bili_enrich_pagelist(info)
        except BilibiliError:
            pass
    if "playback" not in info:
        info["playback"] = bilibili_playback_status(
            kind=info["kind"], code=0, state=info.get("state", 0),
            rights=info.get("rights") or {}, badge=info.get("badge", ""),
            live=info.get("live") if info["kind"] == "live" else None,
            has_episode=bool(info.get("episode_id"))
            if info["kind"] == "bangumi" else True)
    if info["kind"] == "video" and info["playback"]["level"] != "blocked" \
            and not (info.get("aid") and info.get("cid")):
        info["playback"] = {
            "level": "warn", "category": "embed_params_incomplete",
            "message": "公開查詢暫時失敗，嵌入參數不完整（缺 aid 或 "
                       "cid），官方播放器可能顯示錯誤頁；這不代表影片"
                       "本身不能播。",
            "next_step": "稍等幾分鐘重新載入（參數補齊後再嵌入），或按"
                         "「在 Bilibili 開啟」到官方頁觀看；播放器顯示"
                         "錯誤時請勿啟動字幕管線。",
            "can_embed": True, "can_start_subtitles": True,
            "code": info["playback"].get("code"), "api_message": ""}
    info["mic_subtitle"] = mic_subtitle_offer(info["playback"])
    info["canonical_url"] = canonical_bilibili_url(info)
    info["open_url"] = info["canonical_url"]
    # blocked（下架/地區付費/無集數）：不載入官方錯誤頁 iframe，
    # 介面改顯示白話原因＋「在 Bilibili 開啟」備援，字幕管線不啟動。
    info["embed"] = ("" if info["playback"]["level"] == "blocked"
                     else bilibili_embed_url(info))
    info["login_note"] = BILI_LOGIN_NOTE
    return info

def _bili_enrich_pagelist(info):
    params = {}
    if info.get("bvid"):
        params["bvid"] = info["bvid"]
    elif info.get("aid"):
        params["aid"] = info["aid"]
    else:
        return
    data = _bili_json("https://api.bilibili.com/x/player/pagelist?"
                      + urllib.parse.urlencode(params))
    err = _bili_api_error(data, "影片分P")
    if err:
        raise err
    pages = []
    for pg in data.get("data") or []:
        pages.append({"p": _bili_int(pg.get("page"), len(pages) + 1),
                      "cid": pg.get("cid"),
                      "part": pg.get("part") or "",
                      "duration": _bili_int(pg.get("duration"))})
    if pages and not info.get("pages"):
        info["pages"] = pages
    if pages and not info.get("cid"):
        p = min(max(1, _bili_int(info.get("p"), 1)), len(pages))
        info["p"] = p
        info["cid"] = pages[p - 1].get("cid")

def bilibili_rights_batch(bvids):
    """搜尋結果轉載狀態查證：搜尋介面不回 rights，逐支以 view 查
    rights.no_reprint（快取 1 小時＋自我限流）。查不到回 no_reprint=None
    （未知），不假裝可嵌入。"""
    out = {}
    for bvid in (bvids or [])[:25]:
        bvid = str(bvid or "").strip()
        if not re.fullmatch(r"BV[0-9A-Za-z]{10}", bvid):
            continue
        hit = _bili_cache_get(("rights", bvid), 3600)
        if hit is not None:
            out[bvid] = hit
            continue
        try:
            data = _bili_json(
                "https://api.bilibili.com/x/web-interface/view?"
                + urllib.parse.urlencode({"bvid": bvid}))
            err = _bili_api_error(data, "影片")
            if err:
                raise err
            rights = (data.get("data") or {}).get("rights") or {}
            entry = {"no_reprint": bool(rights.get("no_reprint")),
                     "label": ("禁止轉載 · 嵌入不能播"
                               if rights.get("no_reprint")
                               else "可嵌入播放")}
        except BilibiliError as e:
            entry = {"no_reprint": None,
                     "label": "轉載狀態未知（點開查證）",
                     "error": str(e)}
        out[bvid] = _bili_cache_put(("rights", bvid), entry) \
            if entry["no_reprint"] is not None else entry
    return out

def _bili_api_error(data, what):
    code = data.get("code")
    if code == 0:
        return None
    if code in (-404, 62002, 62004):
        return BilibiliError(f"{what}不存在或已下架（code {code}："
                             f"{data.get('message') or ''}）", "notfound",
                             code=code)
    if code in (-403, -400):
        return BilibiliError(f"{what}無法公開存取（code {code}："
                             f"{data.get('message') or ''}），"
                             "可能是地區/會員/付費限制，本程式不繞過",
                             "forbidden", code=code)
    return BilibiliError(f"{what}查詢失敗（code {code}："
                         f"{data.get('message') or ''}）", code=code)

def bilibili_playback_status(kind="video", code=0, message="", state=0,
                             rights=None, badge="", live=None,
                             has_episode=True):
    """播放前狀態判定（純函式）：依公開 API code/message/state/rights
    分類。level=blocked 不載入官方錯誤頁、不啟動字幕管線；
    warn 照常嵌入但警告（付費/地區標示以官方播放器判定）；
    ok 正常。回 {level, category, message, next_step,
    can_embed, can_start_subtitles}。"""
    rights = rights or {}
    def out(level, category, msg, nxt):
        return {"level": level, "category": category, "message": msg,
                "next_step": nxt, "can_embed": level != "blocked",
                "can_start_subtitles": level != "blocked",
                "code": code, "api_message": message or ""}
    if code in (-404, 62002, 62004):
        return out("blocked", "not_found",
                   "這支影片不存在、已下架或連結失效"
                   f"（Bilibili code {code}：{message or '啥都木有'}）。"
                   "官方播放器只會顯示錯誤頁，已停止載入與字幕管線。",
                   "確認連結是否正確/是否已被 UP 主刪除；可按「在 "
                   "Bilibili 開啟」到官方頁確認，或換一支影片。")
    if code == -403:
        return out("blocked", "region_or_pay",
                   "這支內容在目前地區/帳號狀態下無法公開播放"
                   f"（Bilibili code -403：{message or ''}），"
                   "可能是地區版權、大會員或付費限制。已停止載入與"
                   "字幕管線，本程式不繞限制。",
                   "按「在 Bilibili 開啟」到官方頁看限制說明；若你有"
                   "大會員/已購買，請在官方 App/網頁登入觀看。")
    if code in (-352, -412, -509, -799):
        return out("warn", "risk",
                   f"Bilibili 暫時風控攔截查詢（code {code}），"
                   "播放器仍嘗試官方嵌入；本程式不偽造指紋、不繞風控。",
                   "若播放器顯示錯誤，稍等幾分鐘再試，或按「在 "
                   "Bilibili 開啟」到官方頁觀看。")
    if code not in (0, None):
        return out("warn", "api_error",
                   f"Bilibili 公開查詢回 code {code}：{message or ''}，"
                   "播放器仍嘗試官方嵌入，以官方播放器顯示為準。",
                   "若播放器顯示錯誤，按「在 Bilibili 開啟」確認，"
                   "或稍後再試。")
    if rights.get("no_reprint"):
        # UP 主禁止轉載：影片本身正常、主站可播，但官方外鏈嵌入
        # 播放器回錯誤頁（複現 BV19AngzXEaF：view code 0/state 0、
        # rights.no_reprint=1、官方頁可播、嵌入錯誤頁）。
        return out("blocked", "no_reprint",
                   "這支影片本身正常，但 UP 主設定禁止轉載"
                   "（rights.no_reprint=1），官方外鏈嵌入播放器會顯示"
                   "錯誤頁。已停止載入嵌入播放器與字幕管線，"
                   "不產生幻覺字幕。",
                   "按「在 Bilibili 開啟」到官方頁/App 觀看（主站可"
                   "正常播放）；或換一支允許轉載的影片在本程式嵌入。")
    if kind == "bangumi" and not has_episode:
        return out("blocked", "no_episode",
                   "這部番劇/影視查不到可播放集數（可能已下架或目前"
                   "地區不提供），官方播放器只會顯示錯誤頁，已停止"
                   "載入與字幕管線。",
                   "按「在 Bilibili 開啟」到官方頁確認，或換一部作品。")
    if kind == "live" and live is False:
        return out("warn", "live_offline",
                   "直播間目前未開播，官方嵌入播放器會顯示未開播狀態；"
                   "無聲音時字幕管線不會產生字幕。",
                   "等開播後重新載入，或按「在 Bilibili 開啟」確認。")
    warns = []
    if rights.get("pay") or rights.get("ugc_pay") or \
            rights.get("arc_pay") or "会员" in (badge or "") or \
            "會員" in (badge or ""):
        warns.append("標示大會員/付費")
    if rights.get("area_limit") or rights.get("ban_area_show") or \
            rights.get("can_watch") == 0:
        warns.append("標示地區限制")
    if _bili_int(state) not in (0,):
        warns.append("狀態非正常公開（可能審核中/受限）")
    if warns:
        return out("warn", "restricted_flag",
                   "此內容" + "、".join(warns) + "：官方播放器會如實"
                   "顯示能否播放，本程式不繞地區/會員/付費。若播放器"
                   "顯示錯誤頁，字幕管線請勿啟動（無聲會被略過，"
                   "不產生幻覺字幕）。",
                   "播放器能播再按開始翻譯；不能播請按「在 Bilibili "
                   "開啟」到官方頁確認限制。")
    return out("ok", "ok", "公開查詢正常（code 0），官方播放器載入中。",
               "播放後按開始翻譯；無官方字幕時走公開音訊辨識。")

def _bili_enrich_video(info):
    params = {}
    if info.get("bvid"):
        params["bvid"] = info["bvid"]
    elif info.get("aid"):
        params["aid"] = info["aid"]
    data = _bili_json("https://api.bilibili.com/x/web-interface/view?"
                      + urllib.parse.urlencode(params))
    err = _bili_api_error(data, "影片")
    if err:
        raise err
    d = data.get("data") or {}
    info["bvid"] = d.get("bvid") or info.get("bvid")
    info["aid"] = d.get("aid") or info.get("aid")
    info["cid"] = d.get("cid") or info.get("cid")
    info["title"] = d.get("title") or ""
    info["owner"] = (d.get("owner") or {}).get("name") or ""
    info["thumbnail"] = d.get("pic") or ""
    info["duration"] = _bili_int(d.get("duration"))
    pages = []
    for pg in d.get("pages") or []:
        pages.append({"p": _bili_int(pg.get("page"), len(pages) + 1),
                      "cid": pg.get("cid"),
                      "part": pg.get("part") or "",
                      "duration": _bili_int(pg.get("duration"))})
    if not pages and info.get("cid"):
        pages = [{"p": 1, "cid": info["cid"], "part": info["title"],
                  "duration": info["duration"]}]
    info["pages"] = pages
    p = min(max(1, _bili_int(info.get("p"), 1)), max(1, len(pages)))
    info["p"] = p
    if pages:
        # cid 以 view 回傳該 P 的 cid 為準：貼入的錯誤/過期 cid 校正掉，
        # 避免嵌入播放器因 cid 對不上進錯誤頁。
        page_cid = next((pg.get("cid") for pg in pages
                         if pg.get("p") == p), None) \
            or pages[p - 1].get("cid")
        if info.get("cid") and page_cid and info["cid"] != page_cid:
            info["notes"].append(
                "連結內的 cid 與影片不符，已校正為第 %d P 的 cid。" % p)
        info["cid"] = page_cid or info.get("cid")
        if len(pages) > 1:
            info["notes"].append(f"多 P 影片共 {len(pages)} P，"
                                 "可在播放器下方切換分 P。")
    rights = d.get("rights") or {}
    info["state"] = _bili_int(d.get("state"))
    info["rights"] = {k: rights.get(k) for k in
                      ("pay", "ugc_pay", "arc_pay", "area_limit",
                       "ban_area_show", "can_watch", "no_reprint")
                      if k in rights}
    if d.get("is_upower_exclusive"):
        info["rights"]["pay"] = 1
    if rights.get("pay") or rights.get("ugc_pay") or \
            d.get("is_upower_exclusive"):
        info["notes"].append("此影片標示付費/充電專屬：官方播放器會如實"
                             "顯示，本程式不繞付費。")
    if _bili_int(d.get("state")) not in (0,):
        info["notes"].append("影片狀態非正常公開（可能審核/下架），"
                             "以官方播放器顯示為準。")

def _bili_enrich_bangumi(info):
    params = {}
    if info.get("episode_id"):
        params["ep_id"] = info["episode_id"]
    else:
        params["season_id"] = info.get("season_id")
    data = _bili_json("https://api.bilibili.com/pgc/view/web/season?"
                      + urllib.parse.urlencode(params))
    err = _bili_api_error(data, "番劇/影視")
    if err:
        raise err
    r = data.get("result") or {}
    info["season_id"] = r.get("season_id") or info.get("season_id")
    info["title"] = r.get("title") or ""
    info["thumbnail"] = r.get("cover") or ""
    eps = []
    for ep in r.get("episodes") or []:
        eps.append({"episode_id": ep.get("id"), "aid": ep.get("aid"),
                    "bvid": ep.get("bvid"), "cid": ep.get("cid"),
                    "title": (str(ep.get("title") or "") + " "
                              + str(ep.get("long_title") or "")).strip(),
                    "badge": ep.get("badge") or "",
                    "duration": _bili_int(ep.get("duration")) // 1000})
    info["episodes"] = eps[:500]
    selected = None
    for ep in eps:
        if info.get("episode_id") and ep["episode_id"] == info["episode_id"]:
            selected = ep
            break
    if selected is None and eps:
        selected = eps[0]
        info["episode_id"] = selected["episode_id"]
    if selected:
        info["aid"] = selected.get("aid")
        info["bvid"] = selected.get("bvid")
        info["cid"] = selected.get("cid")
        info["duration"] = selected.get("duration") or 0
        if selected.get("badge"):
            info["notes"].append(
                f"本集標示「{selected['badge']}」：大會員/付費/限免以"
                "官方播放器顯示為準，本程式不繞會員或付費。")
    rights = r.get("rights") or {}
    info["rights"] = {k: rights.get(k) for k in
                      ("pay", "area_limit", "ban_area_show", "can_watch",
                       "is_preview") if k in rights}
    if selected:
        info["badge"] = selected.get("badge") or ""
    if rights.get("ban_area_show") or rights.get("area_limit"):
        info["notes"].append("此番劇/影視有地區限制標示：不在授權地區時"
                             "官方播放器會如實顯示，本程式不繞地區。")
    if rights.get("can_watch") == 0:
        info["notes"].append("公開介面標示目前不可觀看（地區/會員/付費），"
                             "本程式不繞過。")
    if len(eps) > 1:
        info["notes"].append(f"共 {len(eps)} 集，可在播放器下方切換集數。")

def _bili_enrich_live(info):
    data = _bili_json("https://api.live.bilibili.com/room/v1/Room/get_info?"
                      + urllib.parse.urlencode(
                          {"room_id": info.get("room_id")}))
    err = _bili_api_error(data, "直播房間")
    if err:
        raise err
    d = data.get("data") or {}
    info["room_id"] = d.get("room_id") or info.get("room_id")
    info["title"] = d.get("title") or ""
    info["thumbnail"] = d.get("user_cover") or d.get("keyframe") or ""
    info["live"] = _bili_int(d.get("live_status")) == 1
    info["online"] = _bili_int(d.get("online"))
    area = d.get("parent_area_name") or ""
    info["notes"].append(
        ("直播中" if info["live"] else "目前未開播（官方嵌入播放器會顯示"
         "未開播狀態）")
        + (f" · 分區 {area}" if area else "")
        + "。直播無官方字幕軌，翻譯走公開音訊辨識管線。")

def _bili_thumb(url):
    url = url or ""
    if url.startswith("//"):
        return "https:" + url
    return url

def _bili_count_label(n):
    n = _bili_int(n)
    if n >= 10000:
        return f"{n / 10000:.1f}萬"
    return str(n) if n else ""

def parse_bilibili_search(resp, kind):
    """把搜尋介面回應轉成與 YouTube/Twitch 相同的結果格式。"""
    data = (resp or {}).get("data") or {}
    result = data.get("result")
    out = []
    if kind == "live":
        rooms = []
        if isinstance(result, dict):
            rooms = (result.get("live_room") or []) + \
                    (result.get("live_user") or [])
        for r in rooms:
            room = r.get("roomid")
            if not room:
                continue
            live = _bili_int(r.get("live_status")) == 1
            meta = " · ".join(x for x in [
                _bili_strip_em(r.get("cate_name") or ""),
                (f"{_bili_count_label(r.get('online'))} 人氣"
                 if r.get("online") else ""),
                "" if live else "未開播"] if x)
            out.append({"platform": "bilibili", "id": f"live{room}",
                        "kind": "live", "title": _bili_strip_em(
                            r.get("title") or r.get("uname") or ""),
                        "channel": _bili_strip_em(r.get("uname") or ""),
                        "description": _bili_strip_em(
                            r.get("description") or r.get("cate_name")
                            or "")[:200],
                        "url": f"https://live.bilibili.com/{room}",
                        "thumbnail": _bili_thumb(r.get("cover")
                                                 or r.get("uface")),
                        "live": live, "meta": meta,
                        "viewers_count": _bili_int(r.get("online"))})
        return out
    if not isinstance(result, list):
        return out
    for r in result:
        if kind == "video":
            bvid = r.get("bvid")
            if not bvid:
                continue
            meta = " · ".join(x for x in [
                r.get("duration") or "",
                (f"{_bili_count_label(r.get('play'))} 播放"
                 if r.get("play") else ""),
                _bili_strip_em(r.get("typename") or "")] if x)
            out.append({"platform": "bilibili", "id": bvid, "kind": "video",
                        "title": _bili_strip_em(r.get("title") or ""),
                        "channel": _bili_strip_em(r.get("author") or ""),
                        "description": _bili_strip_em(
                            r.get("description") or "")[:200],
                        "url": f"https://www.bilibili.com/video/{bvid}",
                        "thumbnail": _bili_thumb(r.get("pic")),
                        "live": False, "meta": meta,
                        "viewers_count": _bili_int(r.get("play"))})
        else:  # bangumi / ft
            season = r.get("season_id")
            if not season:
                continue
            meta = " · ".join(x for x in [
                r.get("season_type_name") or "",
                (f"{r.get('ep_size')} 集" if r.get("ep_size") else ""),
                _bili_strip_em(r.get("areas") or "")] if x)
            out.append({"platform": "bilibili", "id": f"ss{season}",
                        "kind": kind,
                        "title": _bili_strip_em(r.get("title") or ""),
                        "channel": _bili_strip_em(
                            (r.get("staff") or "").split("\n")[0]),
                        "description": _bili_strip_em(
                            r.get("desc") or r.get("description")
                            or r.get("evaluate") or "")[:200],
                        "url": ("https://www.bilibili.com/bangumi/play/ss%s"
                                % season),
                        "thumbnail": _bili_thumb(r.get("cover")),
                        "live": False, "meta": meta, "viewers_count": 0})
    return out

def bilibili_search(query, kind="video", order="relevance", page=1):
    kind = kind if kind in BILI_SEARCH_TYPES else "video"
    page = max(1, _bili_int(page, 1))
    cache_key = ("search", query, kind, order, page)
    hit = _bili_cache_get(cache_key, 300)
    if hit:
        return hit
    params = {"search_type": BILI_SEARCH_TYPES[kind], "keyword": query,
              "page": page}
    if kind == "video":
        params["order"] = BILI_ORDER_MAP.get(order, "totalrank")
    resp = _bili_signed_json(
        "https://api.bilibili.com/x/web-interface/wbi/search/type", params)
    err = _bili_api_error(resp, "搜尋")
    if err:
        raise err
    data = resp.get("data") or {}
    num_pages = _bili_int(data.get("numPages"))
    results = parse_bilibili_search(resp, kind)
    out = {"results": results, "page": page, "num_pages": num_pages,
           "continuation": str(page + 1) if page < num_pages else "",
           "engine": "Bilibili 免登入搜尋（自寫 WBI 簽名）",
           "fallback_url": ("https://search.bilibili.com/all?keyword="
                            + urllib.parse.quote(query))}
    if kind in ("bangumi", "ft") and not results:
        out["note"] = ("此關鍵字在番劇/影視分類沒有匿名搜尋結果（也可能是"
                       "目前 IP 地區不提供此分類結果）。可改搜影片分類，"
                       "或用 Bilibili 搜尋頁備援；不會顯示假結果。")
    return _bili_cache_put(cache_key, out)

def _do_search_bilibili(query, sort, continuation=None, bili_kind="video"):
    page = _bili_int(continuation, 1) if continuation else 1
    fallback = ("https://search.bilibili.com/all?keyword="
                + urllib.parse.quote(query))
    try:
        out = bilibili_search(query, bili_kind, sort, page)
    except BilibiliError as e:
        return {"results": [], "engine": None, "attempts": [str(e)],
                "continuation": "", "fallback_url": fallback,
                "error": str(e) + " 關鍵字會送到 Bilibili 搜尋；"
                         "備援：在 Bilibili 搜尋頁開啟同一關鍵字，"
                         "或直接貼影片/直播/番劇連結。不會顯示假結果。"}
    out = dict(out)
    out["attempts"] = []
    if not out["results"] and not out.get("note"):
        out["error"] = ("Bilibili 搜尋沒有結果。下一步：換關鍵字、換分類"
                        "（影片/直播/番劇/影視），或直接貼連結；"
                        "不會顯示假結果。")
    out["note"] = (out.get("note") or "") + \
        " 搜尋關鍵字會送到 Bilibili（免登入、免金鑰、已快取與自我限流）。"
    return out

def bilibili_subtitle_tracks(bvid, cid, aid=None):
    params = {"cid": cid}
    if bvid:
        params["bvid"] = bvid
    elif aid:
        params["aid"] = aid
    had_cookie = bool(bilibili_cookie_header())
    resp = _bili_signed_json("https://api.bilibili.com/x/player/wbi/v2",
                             params, cookie=bilibili_cookie_header())
    if resp.get("code") == -101 and had_cookie:
        _bili_session_clear()
        raise BilibiliError("Bilibili 登入已失效（code -101），session "
                            "已清除。下一步：重新掃碼登入後再查官方"
                            "字幕軌。", "forbidden", code=-101)
    err = _bili_api_error(resp, "字幕軌查詢")
    if err:
        raise err
    sub = (resp.get("data") or {}).get("subtitle") or {}
    tracks = []
    for t in sub.get("subtitles") or []:
        url = t.get("subtitle_url") or ""
        if url.startswith("//"):
            url = "https:" + url
        tracks.append({"lan": t.get("lan") or "",
                       "lan_doc": t.get("lan_doc") or "",
                       "url": url,
                       "ai": bool(t.get("ai_type") or
                                  str(t.get("lan") or "").startswith("ai-"))})
    return tracks

def parse_bilibili_subtitle_body(data):
    cues = []
    for item in (data or {}).get("body") or []:
        text = (item.get("content") or "").strip()
        if not text:
            continue
        cues.append({"start": float(item.get("from") or 0),
                     "end": float(item.get("to") or 0),
                     "source": text, "translated": ""})
    return cues

def _bili_fetch_subtitle_cues(track):
    url = track.get("url") or ""
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    if not (host.endswith(".hdslb.com") or host == "hdslb.com"
            or host.endswith(".bilibili.com")):
        raise BilibiliError("字幕檔網址不是 Bilibili 官方網域，已拒絕下載")
    status, _h, body = _bili_http(url)
    if status != 200:
        raise BilibiliError(f"官方字幕檔下載失敗（HTTP {status}）")
    try:
        return parse_bilibili_subtitle_body(
            json.loads(body.decode("utf-8", "replace")))
    except BilibiliError:
        raise
    except Exception:
        raise BilibiliError("官方字幕檔格式無法解析（介面可能已變更）",
                            "parse")

def _bili_track_matches_target(lan, target):
    lan = (lan or "").lower().replace("ai-", "")
    if target == "zh-TW":
        return lan in ("zh-hant", "zh-tw", "zh-cht")
    if target == "zh-CN":
        return lan in ("zh-hans", "zh-cn", "zh", "ai-zh")
    return lan == (target or "").lower()

def bilibili_official_subtitles(info, cfg):
    """先查官方 CC/AI 字幕軌：匿名取得得到就解析時間軸並翻譯；
    取得不到明示（多數需登入主站），不要求 Cookie，退回音訊辨識。"""
    target = cfg.get("target_lang") or "zh-TW"
    base = {"platform": "bilibili", "cues": [], "tracks": [],
            "login_note": BILI_LOGIN_NOTE}
    if info.get("kind") == "live":
        return {**base, "status": "live_no_official",
                "note": "直播沒有官方字幕軌。下一步：按「開始翻譯」走"
                        "公開音訊→STT→翻譯管線（實際引擎見設定/診斷）。"}
    if not info.get("cid"):
        return {**base, "status": "no_cid",
                "note": "取不到此影片/集數的 cid，無法查官方字幕軌"
                        "（可能下架/地區/會員限制）。可按「開始翻譯」"
                        "試公開音訊辨識，取不到串流會明示原因。"}
    try:
        tracks = bilibili_subtitle_tracks(info.get("bvid"), info["cid"],
                                          info.get("aid"))
    except BilibiliError as e:
        return {**base, "status": "probe_failed", "note": str(e) +
                " 下一步：按「開始翻譯」走公開音訊辨識，或稍後再試。"}
    usable = [t for t in tracks if t.get("url")]
    base["tracks"] = [{"lan": t["lan"], "lan_doc": t["lan_doc"],
                       "ai": t["ai"]} for t in tracks]
    if not usable:
        return {**base, "status": "unavailable_anonymous",
                "note": "匿名查不到官方 CC/AI 字幕軌：可能是此影片沒有"
                        "字幕，或字幕軌需登入 Bilibili 主站才提供。"
                        "本程式不要求貼 SESSDATA/Cookie。下一步：按"
                        "「開始翻譯」用公開音訊→STT→翻譯（地區/會員/"
                        "付費內容取不到串流會明示，不繞過）。"}
    track = next((t for t in usable
                  if _bili_track_matches_target(t["lan"], target)),
                 usable[0])
    try:
        cues = _bili_fetch_subtitle_cues(track)[:1500]
    except BilibiliError as e:
        return {**base, "status": "fetch_failed", "note": str(e)}
    if not cues:
        return {**base, "status": "empty_track",
                "note": "官方字幕軌存在但內容為空。下一步：改用公開"
                        "音訊辨識翻譯。"}
    lan = (track["lan"] or "").lower()
    same_zh = lan.replace("ai-", "").startswith("zh") and target == "zh-TW"
    if _bili_track_matches_target(track["lan"], target) or same_zh:
        for c in cues:
            c["translated"] = finalize_traditional(c["source"], target)
        engine = (f"官方字幕軌（{track['lan_doc'] or track['lan']}"
                  + ("，AI 字幕" if track["ai"] else "")
                  + "）" + ("＋簡轉繁" if same_zh else "，已是目標語言"))
        status = "official"
    elif not translate_available(cfg):
        return {**base, "status": "need_translate_provider", "cues": cues,
                "note": f"已取得官方字幕軌（{track['lan_doc'] or track['lan']}"
                        "），但尚未設定翻譯供應商，先顯示原文。"
                        "到設定選翻譯供應商後重新載入即可翻譯。"}
    else:
        texts = [c["source"] for c in cues]
        translated = []
        _bs = translate_batch_size(cfg)
        for i in range(0, len(texts), _bs):
            translated += TRANSLATOR.translate_batch(texts[i:i + _bs], cfg)
        for i, c in enumerate(cues):
            c["translated"] = finalize_traditional(
                translated[i] if i < len(translated) else "", target)
        engine = (f"官方字幕軌（{track['lan_doc'] or track['lan']}"
                  + ("，AI 字幕" if track["ai"] else "")
                  + f"）→ 翻譯供應商 {cfg.get('translate_provider') or 'cloud'}"
                  "（實際引擎以設定為準）")
        status = "official_translated"
    events = [subtitle_event(i, c["start"], c["end"], c["source"],
                             c["translated"], "official",
                             lang=track["lan"])
              for i, c in enumerate(cues)]
    return {**base, "status": status, "cues": events, "engine": engine,
            "note": engine + "。官方播放器沒有可靠進度回報，字幕用本地"
                    "計時同步：播放後按「計時開始」，暫停/seek/切 P 後"
                    "用 ±5 秒或手動秒數重新對位；延遲校正在字幕顯示設定。"}

def bilibili_plan(text, cfg):
    """與 recommend_subtitle_source 相同形狀的 Bilibili 來源推薦。"""
    info = resolve_bilibili(text)
    if (info.get("playback") or {}).get("level") == "blocked":
        pb = info["playback"]
        overview = engine_overview(cfg)
        return {"recommended": {"kind": "blocked",
                                "label": "無法播放，已停止字幕管線",
                                "why": pb["message"],
                                "next_step": pb["next_step"]},
                "official": {"available": False, "tracks": [],
                             "reason": pb["message"]},
                "bilibili": info, "engines": overview, "options": [],
                "alternatives": [{"kind": "open", "label": "在 Bilibili 開啟"}],
                "steps": ["確認連結", "在 Bilibili 開啟確認", "換一支影片"]}
    probe = {"available": False, "tracks": [], "reason": ""}
    if info.get("kind") != "live" and info.get("cid"):
        try:
            tracks = bilibili_subtitle_tracks(info.get("bvid"),
                                              info["cid"], info.get("aid"))
            usable = [t for t in tracks if t.get("url")]
            probe = {"available": bool(usable),
                     "tracks": [t["lan"] for t in tracks],
                     "reason": ("匿名取得得到官方字幕軌，優先用官方字幕"
                                "翻譯，不必跑辨識。" if usable else
                                "匿名查不到官方字幕軌（可能無 CC，或字幕"
                                "需登入主站；不要求貼 Cookie）。")}
        except BilibiliError as e:
            probe = {"available": False, "tracks": [],
                     "reason": f"官方字幕軌檢查失敗：{e}"}
    elif info.get("kind") == "live":
        probe["reason"] = "直播沒有官方字幕軌。"
    else:
        probe["reason"] = "取不到 cid，無法查官方字幕軌（可能下架/地區/會員限制）。"
    if probe["available"]:
        rec = {"kind": "official", "label": "官方字幕翻譯",
               "why": probe["reason"],
               "next_step": "按「載入官方字幕翻譯」，播放後按計時開始同步。"}
    elif cfg.get("stt_provider") not in (None, "none", "") \
            or cloud_configured(cfg, "stt"):
        rec = {"kind": "local", "label": "公開音訊辨識翻譯",
               "why": probe["reason"] + " 已設定辨識供應商，電腦抓公開"
                      "音訊辨識＋翻譯（地區/會員/付費取不到會明示）。",
               "next_step": "按「開始翻譯」。"}
    else:
        rec = {"kind": "choose", "label": "無官方字幕：三選一",
               "why": probe["reason"] + " 目前沒有可用的辨識供應商；"
                      "雲端翻譯不需下載模型，要下載的是本地語音辨識模型。",
               "next_step": "下載本地辨識模型／設定雲端辨識／只看官方字幕與聊天，"
                            "或在「其他方式」上傳 SRT/VTT 翻譯。"}
    overview = engine_overview(cfg)
    return {"recommended": rec, "official": probe, "bilibili": info,
            "engines": overview,
            "options": overview["no_official_options"]
                       if rec["kind"] == "choose" else [],
            "alternatives": [
                {"kind": "official", "label": "官方字幕"},
                {"kind": "local", "label": "本地辨識"},
                {"kind": "cloud", "label": "雲端辨識"},
                {"kind": "upload", "label": "上傳字幕檔"}],
            "steps": ["貼連結或搜尋", "自動檢查並只推薦一個來源",
                      "按開始翻譯"]}



# ---------- v1.6.17 Bilibili QR 掃碼登入 ----------
# 流程：passport generate 取 url+qrcode_key（180 秒）→頁面顯示 QR，
# 手機 B站 App 掃碼→poll 狀態（86101 未掃/86090 已掃待確認/0 成功/
# 86038 過期）→成功 session（SESSDATA 等）以 DPAPI 加密存本機
# data/bilibili_auth.json（非 Windows 權限限制檔案並明示），不進設定
# 匯出/log/聊天，登出清除，只送 bilibili.com 網域。
# 用途：官方 CC/AI 字幕軌、留言/彈幕發言（預覽確認後才送）、帳號顯示。
# passport 端點為非官方文件介面，可能失效，介面明示；會員/地區/付費
# 只用帳號本身權限，不繞過。不要求貼 SESSDATA、不讀瀏覽器 Cookie。
BILI_QR_TTL_S = 180
_bili_qr_pending = {"key": "", "expires_at": 0}
_bili_auth_cache = {"at": 0, "status": None}

def bili_auth_path():
    return DATA / "bilibili_auth.json"

def _bili_session_save(session):
    DATA.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(session).encode()
    enc = _dpapi(raw, True)
    if enc is not None:
        payload = {"storage": "dpapi", "data": base64.b64encode(enc).decode()}
    else:
        payload = {"storage": "file", "data": session}
    p = bili_auth_path()
    p.write_text(json.dumps(payload), encoding="utf-8")
    try:
        os.chmod(p, 0o600)
    except Exception:
        pass
    _bili_auth_cache.update(at=0, status=None)
    return payload["storage"]

def _bili_session_load():
    p = bili_auth_path()
    if not p.exists():
        return None
    try:
        payload = json.loads(p.read_text(encoding="utf-8"))
        if payload.get("storage") == "dpapi":
            raw = _dpapi(base64.b64decode(payload["data"]), False)
            session = json.loads(raw.decode()) if raw else None
        else:
            session = payload.get("data")
        if isinstance(session, dict) and \
                (session.get("cookies") or {}).get("SESSDATA"):
            return session
    except Exception:
        pass
    return None

def _bili_session_clear():
    try:
        bili_auth_path().unlink()
    except Exception:
        pass
    _bili_auth_cache.update(at=0, status=None)

def bilibili_cookie_header():
    """登入 session 的 Cookie 標頭（只供 bilibili.com 請求使用；
    未登入回空字串，呼叫端不得把回傳值寫入 log/回應）。"""
    session = _bili_session_load()
    if not session:
        return ""
    cookies = session.get("cookies") or {}
    return "; ".join(f"{k}={v}" for k, v in cookies.items() if v)

def _bili_qr_svg(url):
    """QR SVG（Nayuki qrcodegen，MIT，隨包附授權標頭）。"""
    try:
        from qrcodegen import QrCode
    except Exception:
        return ""
    qr = QrCode.encode_text(url, QrCode.Ecc.MEDIUM)
    size = qr.get_size()
    border = 2
    parts = []
    for y in range(size):
        x = 0
        while x < size:
            if qr.get_module(x, y):
                x0 = x
                while x < size and qr.get_module(x, y):
                    x += 1
                parts.append(f"M{x0 + border} {y + border}h{x - x0}v1h{-(x - x0)}z")
            else:
                x += 1
    dim = size + border * 2
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {dim} {dim}" '
            f'width="220" height="220" role="img" aria-label="Bilibili 登入 QR">'
            f'<rect width="{dim}" height="{dim}" fill="#fff"/>'
            f'<path d="{"".join(parts)}" fill="#000"/></svg>')

def bilibili_qr_generate():
    resp = _bili_json(
        "https://passport.bilibili.com/x/passport-login/web/qrcode/generate")
    data = resp.get("data") or {}
    url, key = data.get("url") or "", data.get("qrcode_key") or ""
    if resp.get("code") != 0 or not url or not key:
        raise BilibiliError(
            f"Bilibili 登入 QR 產生失敗（code {resp.get('code')}："
            f"{resp.get('message') or ''}）。passport 為非官方文件端點，"
            "可能已變更；下一步：稍後再試，或到 Bilibili 官方頁登入觀看。",
            "parse", code=resp.get("code"))
    _bili_qr_pending.update(key=key, expires_at=time.time() + BILI_QR_TTL_S)
    return {"qr_svg": _bili_qr_svg(url), "expires_in": BILI_QR_TTL_S,
            "note": "用手機 Bilibili App 掃描 QR 並在手機上確認登入；"
                    "QR 180 秒後過期，可按重新產生。passport 為非官方"
                    "文件端點，可能失效；session 只存這台電腦"
                    "（Windows DPAPI 加密），只送 bilibili.com。"}

_BILI_QR_MESSAGES = {
    86101: ("waiting_scan", "尚未掃碼：用手機 Bilibili App 掃描 QR。"),
    86090: ("waiting_confirm", "已掃碼，請在手機 Bilibili App 上確認登入。"),
    86038: ("expired", "QR 已過期，請按「重新產生 QR」再掃一次。"),
}

def _bili_parse_login_cookies(headers, data):
    cookies = {}
    for raw in (headers or {}).get("_set_cookie") or []:
        first = raw.split(";", 1)[0].strip()
        if "=" in first:
            k, v = first.split("=", 1)
            if k.strip() and v.strip():
                cookies[k.strip()] = v.strip()
    url = (data or {}).get("url") or ""
    for k, v in urllib.parse.parse_qsl(urllib.parse.urlparse(url).query):
        if k in ("SESSDATA", "bili_jct", "DedeUserID", "DedeUserID__ckMd5",
                 "sid") and v:
            cookies.setdefault(k, v)
    return {k: v for k, v in cookies.items()
            if k in ("SESSDATA", "bili_jct", "DedeUserID",
                     "DedeUserID__ckMd5", "sid", "buvid3", "buvid4")}

def bilibili_qr_poll():
    key = _bili_qr_pending.get("key") or ""
    if not key:
        return {"status": "idle",
                "message": "沒有進行中的掃碼登入：請先按「產生登入 QR」。"}
    if time.time() > _bili_qr_pending.get("expires_at", 0):
        _bili_qr_pending.update(key="", expires_at=0)
        return {"status": "expired",
                "message": "QR 已過期（180 秒），請按「重新產生 QR」再掃一次。"}
    status_http, headers, body = _bili_http(
        "https://passport.bilibili.com/x/passport-login/web/qrcode/poll"
        f"?qrcode_key={urllib.parse.quote(key)}")
    if status_http == 412:
        raise BilibiliError("Bilibili 回 412（風控攔截）：登入輪詢被擋，"
                            "本程式不偽造指紋或繞風控。下一步：稍後再試。",
                            "risk")
    try:
        resp = json.loads(body.decode("utf-8", "replace"))
    except Exception:
        raise BilibiliError("Bilibili 登入輪詢回應不是 JSON"
                            "（passport 非官方端點可能已變更）", "parse")
    data = resp.get("data") or {}
    code = data.get("code")
    if code in _BILI_QR_MESSAGES:
        status, message = _BILI_QR_MESSAGES[code]
        if status == "expired":
            _bili_qr_pending.update(key="", expires_at=0)
        return {"status": status, "message": message, "code": code}
    if code != 0:
        return {"status": "error", "code": code,
                "message": f"Bilibili 登入未完成（code {code}："
                           f"{data.get('message') or resp.get('message') or ''}）。"
                           "下一步：重新產生 QR 再掃一次。"}
    cookies = _bili_parse_login_cookies(headers, data)
    if not cookies.get("SESSDATA"):
        return {"status": "error", "code": code,
                "message": "掃碼成功但取不到登入 session（passport "
                           "非官方端點可能已變更）。下一步：重新產生 QR "
                           "再試，或到 Bilibili 官方頁登入觀看。"}
    session = {"cookies": cookies,
               "refresh_token": data.get("refresh_token") or "",
               "saved_at": time.time(), "uname": "", "mid": ""}
    storage = _bili_session_save(session)
    _bili_qr_pending.update(key="", expires_at=0)
    # 取得 session 不等於登入成功：先向 Bilibili 驗證帳號才回 done，
    # 驗證不過清除、不假成功（v1.6.21 修假成功）。
    account = bilibili_account(force=True)
    if account.get("logged_in") is False:
        _bili_session_clear()
        return {"status": "error", "code": code,
                "message": "掃碼完成但 Bilibili 不認這組登入 session"
                           "（可能已失效或被風控），已清除。下一步："
                           "重新產生 QR 再掃一次；仍失敗請到官方頁"
                           "登入觀看。",
                "auth": bilibili_auth_status()}
    if account.get("logged_in") is not True:
        return {"status": "unverified", "code": code,
                "message": "已取得登入 session，但帳號驗證未完成（"
                           + (account.get("error") or "網路/風控") +
                           "），不宣稱登入成功。下一步：按「重新確認"
                           "登入狀態」；仍未確認請登出後重新掃碼。",
                "storage": storage, "auth": bilibili_auth_status()}
    session["uname"] = account.get("uname") or ""
    session["mid"] = account.get("mid") or ""
    _bili_session_save(session)
    return {"status": "done", "code": 0,
            "message": "Bilibili 登入成功"
                       + (f"（{account['uname']}）" if account.get("uname")
                          else "")
                       + "：官方字幕軌、留言/彈幕發言可用（嵌入播放器"
                         "不受 QR 登入影響，見下方說明）；session "
                         "只存這台電腦，只送 bilibili.com。",
            "storage": storage, "auth": bilibili_auth_status(verify=True)}

def bilibili_account(force=False):
    cookie = bilibili_cookie_header()
    if not cookie:
        return {"logged_in": False, "uname": "", "mid": ""}
    try:
        resp = _bili_json("https://api.bilibili.com/x/web-interface/nav",
                          cookie=cookie)
    except Exception:
        return {"logged_in": None, "uname": "", "mid": "",
                "error": "查不到帳號狀態（網路/風控），session 保留未清除"}
    data = resp.get("data") or {}
    if data.get("isLogin"):
        return {"logged_in": True, "uname": data.get("uname") or "",
                "mid": str(data.get("mid") or "")}
    return {"logged_in": False, "uname": "", "mid": ""}

def bilibili_auth_status(verify=False):
    session = _bili_session_load()
    if not session:
        return {"logged_in": False, "uname": "", "mid": "",
                "storage": "", "expired": False, "state": "logged_out",
                "verified": False,
                "note": "尚未登入 Bilibili：掃碼登入後可用官方 CC/AI "
                        "字幕軌與留言/彈幕發言；不登入也能匿名播放、"
                        "搜尋、讀留言與彈幕。"}
    storage = ""
    try:
        storage = json.loads(bili_auth_path().read_text(
            encoding="utf-8")).get("storage", "")
    except Exception:
        pass
    status = {"logged_in": True, "uname": session.get("uname") or "",
              "mid": session.get("mid") or "", "expired": False,
              "state": "unverified", "verified": False,
              "storage": ("Windows DPAPI 加密" if storage == "dpapi"
                          else "本機檔案（權限限制，非 Windows 無 DPAPI）"),
              "note": "session 只存這台電腦、不進設定匯出、只送 "
                      "bilibili.com；會員/地區/付費只用帳號本身權限，"
                      "不繞過。"}
    if verify:
        cached = _bili_auth_cache.get("status")
        if cached and time.time() - _bili_auth_cache.get("at", 0) < 60 \
                and cached.get("mid") == status["mid"]:
            return dict(cached)
        account = bilibili_account(force=True)
        if account.get("logged_in") is False:
            _bili_session_clear()
            return {"logged_in": False, "uname": "", "mid": "",
                    "storage": "", "expired": True, "state": "expired",
                    "verified": True,
                    "note": "Bilibili 登入已失效，session 已清除。"
                            "下一步：重新掃碼登入。"}
        if account.get("logged_in") is True:
            status["state"] = "logged_in"
            status["verified"] = True
            if account.get("uname"):
                status["uname"] = account["uname"]
                status["mid"] = account["mid"]
            _bili_auth_cache.update(at=time.time(), status=dict(status))
        elif account.get("error"):
            # 驗證不到（網路/風控）：不冒充已登入，也不清除 session
            status["note"] = ("登入狀態未確認（" + account["error"] +
                              "）。下一步：按「重新確認登入狀態」；"
                              "若持續未確認，登出後重新掃碼登入。")
    else:
        status["note"] += "（尚未向 Bilibili 驗證，開啟影片頁會自動確認。）"
    return status

def bilibili_logout():
    session = _bili_session_load()
    server_note = ""
    if session:
        csrf = (session.get("cookies") or {}).get("bili_jct") or ""
        if csrf:
            try:
                _bili_http("https://passport.bilibili.com/login/exit/v2",
                           cookie=bilibili_cookie_header(),
                           data=urllib.parse.urlencode(
                               {"biliCSRF": csrf}).encode())
                server_note = "已通知 Bilibili 登出；"
            except Exception:
                server_note = ("通知 Bilibili 登出失敗（可到 Bilibili App "
                               "帳號安全頁手動移除登入裝置）；")
    _bili_session_clear()
    _bili_qr_pending.update(key="", expires_at=0)
    return {"ok": True,
            "note": server_note + "本機 session 已清除，回到匿名模式"
                    "（播放/搜尋/留言/彈幕照常，官方字幕軌可能查不到）。"}

def _bili_post_form(url, fields):
    session = _bili_session_load()
    if not session:
        raise BilibiliError("尚未登入 Bilibili：先掃碼登入才能發言。",
                            "forbidden")
    csrf = (session.get("cookies") or {}).get("bili_jct") or ""
    if not csrf:
        raise BilibiliError("登入 session 缺少 csrf（bili_jct），"
                            "請登出後重新掃碼登入。", "forbidden")
    fields = dict(fields or {})
    fields["csrf"] = csrf
    status, _headers, body = _bili_http(
        url, cookie=bilibili_cookie_header(),
        data=urllib.parse.urlencode(fields).encode())
    if status == 412:
        raise BilibiliError("Bilibili 回 412（風控攔截）：發言被擋，"
                            "本程式不繞風控。下一步：稍後再試，或到"
                            "官方頁發言。", "risk")
    try:
        resp = json.loads(body.decode("utf-8", "replace"))
    except Exception:
        raise BilibiliError("Bilibili 發言回應不是 JSON（介面可能已變更）",
                            "parse")
    if resp.get("code") == -101:  # 帳號未登入：session 已失效
        _bili_session_clear()
        raise BilibiliError("Bilibili 登入已失效（code -101），session "
                            "已清除。下一步：重新掃碼登入後再發言。",
                            "forbidden", code=-101)
    return resp

def bilibili_post_comment(aid, message, root_id=""):
    message = (message or "").strip()
    if not aid or not message:
        raise ValueError("缺少影片或留言內容")
    fields = {"oid": int(aid), "type": 1, "message": message,
              "plat": 1}
    if root_id:
        fields["root"] = int(root_id)
        fields["parent"] = int(root_id)
    resp = _bili_post_form("https://api.bilibili.com/x/v2/reply/add",
                           fields)
    if resp.get("code") != 0:
        raise BilibiliError(
            f"留言送出失敗（code {resp.get('code')}："
            f"{resp.get('message') or ''}）。下一步：確認登入未過期、"
            "內容未違反留言規範，或到官方頁發言。",
            code=resp.get("code"))
    return {"ok": True, "note": "留言已送出到 Bilibili（以你的帳號發表）。"}

def bilibili_post_danmaku(cid, message, progress_ms=0):
    message = (message or "").strip()
    if not cid or not message:
        raise ValueError("缺少影片 cid 或彈幕內容")
    resp = _bili_post_form(
        "https://api.bilibili.com/x/v2/dm/post",
        {"type": 1, "oid": int(cid), "msg": message,
         "progress": max(0, int(progress_ms or 0)), "mode": 1,
         "fontsize": 25, "color": 16777215, "pool": 0,
         "rnd": int(time.time() * 1000000)})
    if resp.get("code") != 0:
        raise BilibiliError(
            f"彈幕送出失敗（code {resp.get('code')}："
            f"{resp.get('message') or ''}）。下一步：確認登入未過期，"
            "或到官方頁發彈幕。", code=resp.get("code"))
    return {"ok": True, "note": "彈幕已送出到 Bilibili（以你的帳號發表）。"}



# ---------- v1.6.17 影片留言讀取＋翻譯（YouTube / Bilibili） ----------
# YouTube：自寫最小 Innertube（watch 頁取留言 continuation→youtubei/v1/next，
# 解析 commentEntityPayload；熱門/最新排序 token 由 commentsHeader 提供，
# 載入更多與回覆串走各自 continuation）。不碰 GPL、不讀 Cookie。
# Bilibili：公開評論 WBI 介面 x/v2/reply/wbi/main（mode 3 熱門/2 最新，
# next cursor 分頁、top_replies 置頂），回覆串 x/v2/reply/reply。
# 412/風控白話退路，不偽造指紋。留言關閉/無留言明示，不假造。
# Twitch 無影片留言概念，介面明示不適用。翻譯批次快取去重，
# 已是繁中不重翻、簡中本地簡轉繁。

def _comment_item(cid, author, text, time_label="", likes="",
                  reply_count=0, pinned=False, creator=False,
                  replies_token="", root_id=""):
    return {"id": str(cid or ""), "author": author or "",
            "text": (text or "").strip(), "time_label": time_label or "",
            "likes": str(likes if likes is not None else ""),
            "reply_count": int(reply_count or 0),
            "pinned": bool(pinned), "creator": bool(creator),
            "replies_token": replies_token or "",
            "root_id": str(root_id or "")}

def parse_youtube_comments(data):
    data = data or {}
    payloads = {}
    for p in _find_key_values(data, "commentEntityPayload"):
        if isinstance(p, dict):
            props = p.get("properties") or {}
            if props.get("commentId"):
                payloads[props["commentId"]] = p
    comments, seen = [], set()
    threads = _find_key_values(data, "commentThreadRenderer")
    thread_tokens = {}
    for t in threads:
        if not isinstance(t, dict):
            continue
        vm = (t.get("commentViewModel") or {}).get("commentViewModel") or {}
        cid = vm.get("commentId") or ""
        toks = _find_key_values(t.get("replies") or {}, "continuationCommand")
        thread_tokens[cid] = (toks[0].get("token") or "") if toks else ""
    ordered_ids = []
    for t in threads:
        vm = ((t or {}).get("commentViewModel") or {}).get(
            "commentViewModel") or {}
        if vm.get("commentId"):
            ordered_ids.append(vm["commentId"])
    if not ordered_ids:
        ordered_ids = list(payloads.keys())
    for cid in ordered_ids:
        p = payloads.get(cid)
        if not p or cid in seen:
            continue
        seen.add(cid)
        props = p.get("properties") or {}
        author = p.get("author") or {}
        toolbar = p.get("toolbar") or {}
        pinned = bool(props.get("pinnedText") or props.get("isPinned")
                      or p.get("pinnedCommentBadge"))
        try:
            rc = int(str(toolbar.get("replyCount") or "0").replace(",", ""))
        except Exception:
            rc = 0
        _txt = ((props.get("content") or {}).get("content") or "").strip()
        if not _txt:
            continue  # 空白留言不顯示空列
        comments.append(_comment_item(
            cid, author.get("displayName") or "", _txt,
            props.get("publishedTime") or "",
            toolbar.get("likeCountNotliked")
            or toolbar.get("likeCountLiked") or "",
            rc, pinned=pinned, creator=bool(author.get("isCreator")),
            replies_token=thread_tokens.get(cid, "")))
    if not comments:
        for r in _find_key_values(data, "commentRenderer"):
            if not isinstance(r, dict) or not r.get("commentId"):
                continue
            text, _e = _yt_runs((r.get("contentText") or {}).get("runs"))
            author, _e2 = _yt_runs((r.get("authorText") or {}).get("runs"))
            published, _e3 = _yt_runs(
                (r.get("publishedTimeText") or {}).get("runs"))
            likes, _e4 = _yt_runs((r.get("voteCount") or {}).get("runs"))
            if not (text or "").strip() or r["commentId"] in seen:
                continue
            seen.add(r["commentId"])
            comments.append(_comment_item(
                r["commentId"], author, text, published, likes,
                pinned=bool(r.get("pinnedCommentBadge"))))
    sort_tokens, total_label = {}, ""
    for hdr in _find_key_values(data, "commentsHeaderRenderer"):
        if not isinstance(hdr, dict):
            continue
        total_label, _e = _yt_runs((hdr.get("countText") or {}).get("runs"))
        for menu in _find_key_values(hdr, "sortFilterSubMenuRenderer"):
            for item in (menu or {}).get("subMenuItems") or []:
                tok = (((item.get("serviceEndpoint") or {})
                        .get("continuationCommand") or {}).get("token") or "")
                title = item.get("title") or ""
                if tok and ("熱門" in title or "Top" in title):
                    sort_tokens["hot"] = tok
                elif tok and ("最新" in title or "Newest" in title):
                    sort_tokens["new"] = tok
    reply_tokens = set(thread_tokens.values())
    next_token = ""
    for c in _find_key_values(data, "continuationItemRenderer"):
        tok = (((c or {}).get("continuationEndpoint") or {})
               .get("continuationCommand") or {}).get("token") or ""
        if tok and tok not in reply_tokens:
            next_token = tok
    return {"comments": comments, "next_token": next_token,
            "sort_tokens": sort_tokens, "total_label": total_label}

def _yt_comments_next(token, api_key, client_version):
    body = {"context": {"client": {"clientName": "WEB",
                                   "clientVersion": client_version,
                                   "hl": "zh-TW", "gl": "TW"}},
            "continuation": token}
    raw = _yt_fetch(
        f"https://www.youtube.com/youtubei/v1/next?key={api_key}"
        "&prettyPrint=false",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"})
    return json.loads(raw)

def youtube_comments(video_id, sort="hot", token="", api_key="",
                     client_version=""):
    if not video_id:
        raise ValueError("沒有 YouTube 影片 ID")
    if not token:
        html = _yt_fetch(
            f"https://www.youtube.com/watch?v={urllib.parse.quote(video_id)}")
        key_m = re.search(r'"INNERTUBE_API_KEY":"([^"]+)"', html)
        ver_m = re.search(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"', html)
        if not key_m:
            raise RuntimeError("讀不到 YouTube 頁面資訊（可能被平台限制或"
                               "網路問題）。下一步：確認連結是公開影片，稍後重試。")
        api_key = key_m.group(1)
        client_version = ver_m.group(1) if ver_m else "2.20240601.00.00"
        data = _extract_js_json(html, "var ytInitialData")
        token = ""
        for sec in _find_key_values(data, "itemSectionRenderer"):
            if isinstance(sec, dict) and \
                    sec.get("targetId") == "comments-section":
                toks = _find_key_values(sec, "continuationCommand")
                if toks:
                    token = toks[0].get("token") or ""
                break
        if not token:
            return {"comments": [], "next_token": "", "sort_tokens": {},
                    "total_label": "", "api_key": api_key,
                    "client_version": client_version, "status": "closed",
                    "note": "這支影片讀不到留言區（留言可能已關閉、"
                            "僅限會員或年齡限制）。本程式不登入、不繞限制；"
                            "可在 YouTube 官方頁確認。"}
    if not api_key:
        raise ValueError("缺少 Innertube 工作階段資訊，請重新載入留言")
    page = parse_youtube_comments(
        _yt_comments_next(token, api_key, client_version))
    if sort == "new" and page["sort_tokens"].get("new"):
        page = parse_youtube_comments(_yt_comments_next(
            page["sort_tokens"]["new"], api_key, client_version))
    status = "ok" if page["comments"] else "empty"
    note = ("" if page["comments"] else
            "目前沒有讀到留言（可能尚無留言，或留言被平台隱藏/審核中）。")
    return {**page, "api_key": api_key, "client_version": client_version,
            "status": status, "note": note}

def youtube_comment_replies(token, api_key, client_version):
    if not token or not api_key:
        raise ValueError("缺少回覆串資訊，請重新載入留言")
    page = parse_youtube_comments(
        _yt_comments_next(token, api_key, client_version))
    return {**page, "status": "ok" if page["comments"] else "empty",
            "note": "" if page["comments"] else "這串目前沒有可讀的回覆。"}

def _bili_comment_item(r, pinned=False):
    member = r.get("member") or {}
    content = r.get("content") or {}
    ctime = int(r.get("ctime") or 0)
    time_label = (time.strftime("%Y-%m-%d %H:%M", time.localtime(ctime))
                  if ctime else "")
    return _comment_item(
        r.get("rpid"), member.get("uname") or "",
        content.get("message") or "", time_label,
        r.get("like") if r.get("like") is not None else "",
        r.get("rcount") or 0, pinned=pinned,
        root_id=r.get("rpid") or "")

def parse_bilibili_comments(data):
    data = (data or {}).get("data") or {}
    comments, seen = [], set()
    for r in data.get("top_replies") or []:
        item = _bili_comment_item(r, pinned=True)
        if item["text"] and item["id"] not in seen:
            seen.add(item["id"]); comments.append(item)
    for r in data.get("replies") or []:
        item = _bili_comment_item(r)
        if item["text"] and item["id"] not in seen:
            seen.add(item["id"]); comments.append(item)
    cursor = data.get("cursor") or {}
    return {"comments": comments,
            "next_cursor": cursor.get("next") if not cursor.get("is_end")
            else None,
            "all_count": cursor.get("all_count"),
            "mode_name": cursor.get("name") or ""}

def bilibili_comments(aid, sort="hot", next_cursor=None, ps=20, use_cookie=True):
    if not aid:
        raise ValueError("沒有 Bilibili 影片 aid（先載入影片）")
    mode = 2 if sort == "new" else 3
    params = {"type": 1, "oid": int(aid), "mode": mode,
              "ps": max(1, min(int(ps or 20), 30)), "plat": 1}
    if next_cursor is not None:
        params["next"] = next_cursor
    had_cookie = bool(use_cookie and bilibili_cookie_header())
    try:
        resp = _bili_signed_json(
            "https://api.bilibili.com/x/v2/reply/wbi/main", params,
            cookie=bilibili_cookie_header() if use_cookie else "")
    except BilibiliError as e:
        if e.kind == "risk" and not had_cookie:
            raise BilibiliError(
                str(e) + " 下一步：掃碼登入 Bilibili 後改以登入身分"
                "讀留言，或到官方頁看留言；本程式不繞風控。",
                "risk", code=e.code)
        raise
    code = resp.get("code")
    if code == -101 and had_cookie:
        # session 已失效：清除後退匿名讀一次，不假裝登入讀取
        _bili_session_clear()
        page = bilibili_comments(aid, sort=sort,
                                 next_cursor=next_cursor, ps=ps,
                                 use_cookie=False)
        page["note"] = ("Bilibili 登入已失效（session 已清除），"
                        "本次改匿名讀留言。下一步：重新掃碼登入。"
                        + (page.get("note") or ""))
        page["auth_expired"] = True
        return page
    if code == -403:
        raise BilibiliError("Bilibili 留言介面拒絕請求（code -403，"
                            "可能需登入或風控）。下一步：稍後再試，"
                            "或掃碼登入 Bilibili 後再讀；本程式不繞風控。",
                            "risk", code=code)
    err = _bili_api_error(resp, "留言查詢")
    if err:
        raise err
    page = parse_bilibili_comments(resp)
    status = "ok" if page["comments"] else "empty"
    note = ("" if page["comments"] else
            "目前沒有讀到留言（可能尚無留言，或留言區已關閉/審核中）。")
    return {**page, "status": status, "note": note}

def bilibili_comment_replies(aid, root_id, pn=1, ps=20, use_cookie=True):
    if not aid or not root_id:
        raise ValueError("缺少留言串資訊，請重新載入留言")
    had_cookie = bool(use_cookie and bilibili_cookie_header())
    resp = _bili_signed_json(
        "https://api.bilibili.com/x/v2/reply/reply",
        {"type": 1, "oid": int(aid), "root": int(root_id),
         "ps": max(1, min(int(ps or 20), 30)), "pn": max(1, int(pn or 1))},
        cookie=bilibili_cookie_header() if use_cookie else "")
    if resp.get("code") == -101 and had_cookie:
        _bili_session_clear()
        page = bilibili_comment_replies(aid, root_id, pn=pn, ps=ps,
                                        use_cookie=False)
        page["note"] = ("Bilibili 登入已失效（session 已清除），"
                        "本次改匿名讀回覆。下一步：重新掃碼登入。"
                        + (page.get("note") or ""))
        page["auth_expired"] = True
        return page
    err = _bili_api_error(resp, "留言回覆查詢")
    if err:
        raise err
    data = resp.get("data") or {}
    comments, _seen = [], set()
    for r in data.get("replies") or []:
        _it = _bili_comment_item(r)
        if _it["text"] and _it["id"] not in _seen:
            _seen.add(_it["id"]); comments.append(_it)
    page_info = data.get("page") or {}
    total = page_info.get("count") or len(comments)
    return {"comments": comments, "total": total,
            "next_pn": (int(pn) + 1
                        if int(pn) * int(ps or 20) < int(total or 0)
                        else None),
            "status": "ok" if comments else "empty",
            "note": "" if comments else "這串目前沒有可讀的回覆。"}

def translate_comments(comments, cfg, target_lang="zh-TW", chat_fn=None):
    cfg = dict(cfg or {})
    target = target_lang or cfg.get("target_lang") or "zh-TW"
    out = [dict(c) for c in (comments or [])]
    info = {"translated": 0, "converted": 0, "cache_hits": 0,
            "engine": "", "error": "", "note": ""}
    if not out:
        return out, info
    if chat_fn is None and not translate_available(cfg):
        info["error"] = ("尚未設定翻譯供應商，留言顯示原文；"
                         "啟用 B站 AI 翻譯（免金鑰）或設定供應商後"
                         "重新載入即可翻譯")
        info["note"] = info["error"]
        return out, info
    wanted = {}
    for i, c in enumerate(out):
        text = (c.get("text") or "").strip()
        if not text:
            continue
        lang = detect_chat_lang(text)
        if lang == target or chat_text_kind(text) != "text":
            continue
        if lang == "zh-CN" and target == "zh-TW":
            c["translated"] = finalize_traditional(text, target)
            info["converted"] += 1
            continue
        wanted.setdefault(text, []).append(i)  # 長留言不截斷翻譯
    sig = (cfg.get("cloud_endpoint"), cloud_model_for(cfg, "translate"),
           cfg.get("translate_provider"), cfg.get("translate_model"))
    to_send = []
    with _search_translate_lock:
        for text in wanted:
            hit = _search_translate_cache.get((text, target, sig))
            if hit is not None:
                info["cache_hits"] += 1
                for i in wanted[text]:
                    out[i]["translated"] = hit
                    info["translated"] += 1
            else:
                to_send.append(text)
    if to_send:
        system = (index_translate_system_prompt(target, prompt_kind="chat")
                  if is_index_translate(cfg) else
                  f"你是翻譯。把使用者文字翻成{target_lang_rule(target)}，"
                  "只輸出譯文，不要解釋。保留專有名詞與表情符號。")
        system += (" 這是影片留言，輸入是編號逐行，輸出必須同編號逐行"
                   "譯文，行數與編號不可增減合併。")
        bs = translate_batch_size(cfg)
        for start in range(0, len(to_send), bs):
            chunk = to_send[start:start + bs]
            try:
                translated = _numbered_translate(
                    chunk, cfg, target, system, prompt_kind="chat",
                    chat_fn=chat_fn, timeout=30)
            except Exception as e:
                translated = [None] * len(chunk)
                info["error"] = str(e)[:200]
            for text, tr in zip(chunk, translated):
                if tr and tr.strip():
                    tr = finalize_traditional(tr.strip(), target)
                    with _search_translate_lock:
                        _search_translate_cache[(text, target, sig)] = tr
                        while len(_search_translate_cache) > 500:
                            _search_translate_cache.pop(
                                next(iter(_search_translate_cache)), None)
                    for i in wanted[text]:
                        out[i]["translated"] = tr
                        info["translated"] += 1
                elif not info["error"]:
                    info["error"] = "部分留言翻譯失敗，已保留原文"
    info["engine"] = _search_translate_engine_label(cfg) if to_send else ""
    if info["translated"] or info["converted"]:
        info["note"] = (f"留言已翻譯（{info['engine'] or '簡轉繁'}，"
                        f"{info['translated'] + info['converted']} 則，"
                        f"快取命中 {info['cache_hits']}）；可切換原文/譯文")
    elif info["error"]:
        info["note"] = f"留言翻譯失敗（{info['error']}），已保留原文"
    else:
        info["note"] = "留言已是目標語言，顯示原文"
    return out, info

def video_comments(platform, cfg, url="", sort="hot", token="",
                   next_cursor=None, api_key="", client_version="",
                   translate=True):
    platform = (platform or "").lower()
    if platform == "twitch":
        return {"platform": "twitch", "comments": [], "status": "na",
                "note": "Twitch 是直播聊天室，沒有影片留言區；"
                        "請用上方聊天室翻譯讀即時聊天。"}
    if platform == "youtube":
        vid = youtube_id(url or "") or (url or "").strip()
        page = youtube_comments(vid, sort=sort, token=token,
                                api_key=api_key,
                                client_version=client_version)
    elif platform == "bilibili":
        info = resolve_bilibili(url)
        if info.get("kind") == "live":
            return {"platform": "bilibili", "comments": [], "status": "na",
                    "note": "Bilibili 直播沒有影片留言區；"
                            "即時彈幕請用聊天室翻譯。"}
        page = bilibili_comments(info.get("aid"), sort=sort,
                                 next_cursor=next_cursor)
        page["aid"] = info.get("aid")
    else:
        return {"platform": platform, "comments": [], "status": "na",
                "note": "此平台不支援留言讀取（支援 YouTube 與 Bilibili "
                        "影片；Twitch 請用聊天室翻譯）。"}
    if translate:
        comments, tinfo = translate_comments(
            page.get("comments") or [], cfg)
        page["comments"] = comments
        page["translate"] = tinfo
    else:
        # 原文先顯示：譯文由 /api/comments/translate 後補，
        # 翻譯慢/失敗不擋原文（v1.6.21）
        page["translate"] = {"translated": 0, "converted": 0,
                             "cache_hits": 0, "engine": "", "error": "",
                             "note": "原文已載入，譯文翻譯中…",
                             "pending": True}
    page["platform"] = platform
    return page

def extension_comments(body):
    """插件 Bilibili 留言備援代理（POST /api/extension/comments）。
    插件 v0.7.6 實際請求：{platform:"bilibili",url,bvid,aid,sort:"hot"}
    ＋ X-Lan-Token 標頭（驗證/CORS/PNA 沿用既有 extension 端點）。
    伺服器端以公開評論 WBI 介面匿名抓取（不讀瀏覽器 Cookie、不帶
    本地掃碼 session、不假造）；回插件形狀 comments[{id,platform,
    author,text,timeLabel,likeLabel,replyLabel,pinned}] 並附本版欄位
    與分頁 next_cursor/all_count。412/風控由呼叫端回白話 error＋
    error_code 供插件顯示。"""
    body = body or {}
    platform = (body.get("platform") or "bilibili").lower()
    if platform != "bilibili":
        raise ValueError("留言代理只支援 Bilibili（YouTube 留言插件以 "
                         "Innertube 直抓、Twitch 無影片留言區）")
    aid = body.get("aid") or ""
    if isinstance(aid, str):
        aid = aid.strip().removeprefix("av")
    if not aid:
        ident = (body.get("bvid") or body.get("url") or "").strip()
        if not ident:
            raise ValueError("缺少影片識別（aid/bvid/url）：請在 Bilibili "
                             "影片頁再按留言，或貼影片連結")
        info = resolve_bilibili(ident)
        if info.get("kind") == "live":
            return {"ok": True, "closed": False, "comments": [],
                    "status": "na",
                    "note": "Bilibili 直播沒有影片留言區；即時彈幕請用聊天面板。"}
        aid = info.get("aid") or ""
        if not aid:
            raise BilibiliError("解析不到影片 aid（連結可能不是一般影片）："
                                "下一步：確認是 BV/av 影片頁再試", "parse")
    sort = "new" if (body.get("sort") in ("new", "newest", "latest")) else "hot"
    next_cursor = body.get("next_cursor", body.get("cursor"))
    ps = body.get("ps") or body.get("page_size") or 20
    page = bilibili_comments(aid, sort=sort, next_cursor=next_cursor,
                             ps=ps, use_cookie=False)
    comments = []
    for c in page.get("comments") or []:
        comments.append({
            "id": c.get("id") or "", "platform": "bilibili",
            "author": c.get("author") or "（未知作者）",
            "text": c.get("text") or "",
            "timeLabel": c.get("time_label") or "",
            "likeLabel": str(c.get("likes") or ""),
            "replyLabel": (f"{c['reply_count']} 則回覆"
                           if c.get("reply_count") else ""),
            "pinned": bool(c.get("pinned")),
            "time_label": c.get("time_label") or "",
            "likes": c.get("likes") or "",
            "reply_count": c.get("reply_count") or 0,
            "root_id": c.get("root_id") or ""})
    return {"ok": True, "closed": False, "comments": comments,
            "status": page.get("status") or "ok",
            "note": page.get("note") or "",
            "next_cursor": page.get("next_cursor"),
            "all_count": page.get("all_count"),
            "mode_name": page.get("mode_name") or "",
            "sort": sort, "aid": int(aid),
            "source": "B站公開評論經 Windows 本地版代理（匿名）"}


# ---------- v1.6.7 Bilibili 直播彈幕（匿名 WebSocket，只讀公開彈幕） ----------
# 邊界（2026-12-21 沙盒匿名實測）：getDanmuInfo 以自寫 WBI 簽名免登入
# 取得 token＋host_list；WebSocket 認證 uid=0、buvid 為匿名裝置 id
# （spi 介面取得、只存記憶體不寫檔）、不帶任何 Cookie、不冒充登入，
# 伺服器回 auth code 0 並推送 DANMU_MSG。未登入時暱稱由官方遮罩
# （LOG_IN_NOTICE：為保護用戶隐私，未登录无法查看他人昵称），彈幕文字
# 可讀。protover=2（zlib，標準函式庫可解）；protover=3 為 brotli，
# 標準函式庫無解碼器，故不用。接不到（未開播/風控/網路擋直連）照實
# 降級明示，不偽造指紋、不繞風控。發言不經此通道（不自動送出）。
_bili_buvid_cache = [""]

def bilibili_buvid():
    if _bili_buvid_cache[0]:
        return _bili_buvid_cache[0]
    try:
        resp = _bili_json("https://api.bilibili.com/x/frontend/finger/spi")
        buvid = ((resp.get("data") or {}).get("b_3") or "")
    except Exception:
        buvid = ""
    _bili_buvid_cache[0] = buvid
    return buvid

def bilibili_danmaku_info(room_id):
    """匿名取得彈幕 token 與主機清單。失敗拋 BilibiliError（白話）。"""
    resp = _bili_signed_json(
        "https://api.live.bilibili.com/xlive/web-room/v1/index/getDanmuInfo",
        {"id": int(room_id), "type": 0})
    err = _bili_api_error(resp, "彈幕連線資訊")
    if err:
        raise err
    data = resp.get("data") or {}
    token = data.get("token") or ""
    hosts = []
    for h in data.get("host_list") or []:
        if h.get("host"):
            hosts.append({"host": h["host"],
                          "wss_port": _bili_int(h.get("wss_port"), 443),
                          "ws_port": _bili_int(h.get("ws_port"), 2244)})
    if not token or not hosts:
        raise BilibiliError("彈幕連線資訊不完整（無 token/主機，介面可能已變更"
                            "或房間未開播）", "parse")
    return {"token": token, "hosts": hosts}

def danmaku_packet(op, body, proto=1):
    if isinstance(body, str):
        body = body.encode("utf-8")
    return struct.pack(">IHHII", 16 + len(body), 16, proto, op, 1) + body

def parse_danmaku_packets(data):
    """解析彈幕二進位封包串。回 (events, rest)；events 為
    [{op, proto, body}]，zlib 批次（proto=2）展開為子封包；
    brotli（proto=3）標準函式庫無法解，標記 skipped 不假裝讀到。"""
    events = []
    buf = bytes(data or b"")
    while len(buf) >= 16:
        total, hlen, proto, op, _seq = struct.unpack(">IHHII", buf[:16])
        if total < 16 or hlen < 16 or total > len(buf):
            break
        body = buf[hlen:total]
        buf = buf[total:]
        if op == 5 and proto == 2:
            try:
                sub, _rest = parse_danmaku_packets(zlib.decompress(body))
                events.extend(sub)
            except Exception:
                events.append({"op": op, "proto": proto, "body": b"",
                               "skipped": "zlib 解壓失敗"})
        elif op == 5 and proto == 3:
            events.append({"op": op, "proto": proto, "body": b"",
                           "skipped": "brotli 批次（本程式以 protover=2 連線，"
                                      "正常不會收到）"})
        else:
            events.append({"op": op, "proto": proto, "body": body})
    return events, buf

def parse_danmaku_event(msg):
    """把彈幕 JSON 事件轉成共用聊天訊息格式；不顯示的事件回 None。
    DANMU_MSG: info[1]=文字、info[2]=[uid, 暱稱(未登入遮罩), ...]、
    info[0] 含時間與彈幕雜湊。醒目留言/大航海為重要優先。"""
    if not isinstance(msg, dict):
        return None
    cmd = str(msg.get("cmd") or "").split(":")[0]
    if cmd == "DANMU_MSG":
        info = msg.get("info") or []
        text = str(info[1]).strip() if len(info) > 1 else ""
        if not text:
            return None
        author = ""
        if len(info) > 2 and isinstance(info[2], list) and len(info[2]) > 1:
            author = str(info[2][1] or "")
        meta = info[0] if info and isinstance(info[0], list) else []
        ts_ms = meta[4] if len(meta) > 4 else 0
        danmu_hash = str(meta[7]) if len(meta) > 7 else ""
        return {"id": f"bili-{danmu_hash}-{ts_ms}" if danmu_hash else "",
                "platform": "bilibili", "author": author, "text": text,
                "kind": "normal", "priority": False,
                "ts": (ts_ms / 1000) if ts_ms else time.time()}
    if cmd == "SUPER_CHAT_MESSAGE":
        data = msg.get("data") or {}
        text = str(data.get("message") or "").strip()
        if not text:
            return None
        user = data.get("user_info") or {}
        return {"id": f"bili-sc-{data.get('id') or ''}",
                "platform": "bilibili",
                "author": str(user.get("uname") or ""), "text": text,
                "kind": "superchat_bili", "priority": True,
                "ts": time.time()}
    if cmd == "GUARD_BUY":
        data = msg.get("data") or {}
        uname = str(data.get("username") or "")
        if not uname:
            return None
        return {"id": f"bili-guard-{data.get('uid') or ''}-{int(time.time())}",
                "platform": "bilibili", "author": uname,
                "text": f"{uname} 開通了大航海", "kind": "guard",
                "priority": True, "ts": time.time()}
    return None

def ws_encode_frame(payload, opcode=2, mask_key=None):
    if isinstance(payload, str):
        payload = payload.encode("utf-8")
    mask_key = mask_key or secrets.token_bytes(4)
    n = len(payload)
    if n < 126:
        hdr = bytes([0x80 | opcode, 0x80 | n])
    elif n < 65536:
        hdr = bytes([0x80 | opcode, 0xFE]) + struct.pack(">H", n)
    else:
        hdr = bytes([0x80 | opcode, 0xFF]) + struct.pack(">Q", n)
    masked = bytes(b ^ mask_key[i % 4] for i, b in enumerate(payload))
    return hdr + mask_key + masked

class _WSFrameParser:
    """最小 WebSocket frame 解析（server→client，含分片組裝）。"""
    def __init__(self):
        self.buf = b""
        self._frag_op = None
        self._frag = b""
    def feed(self, data):
        self.buf += data or b""
        frames = []
        while len(self.buf) >= 2:
            b0, b1 = self.buf[0], self.buf[1]
            fin, opcode = bool(b0 & 0x80), b0 & 0x0F
            masked, ln, off = bool(b1 & 0x80), b1 & 0x7F, 2
            if ln == 126:
                if len(self.buf) < 4:
                    break
                ln = struct.unpack(">H", self.buf[2:4])[0]; off = 4
            elif ln == 127:
                if len(self.buf) < 10:
                    break
                ln = struct.unpack(">Q", self.buf[2:10])[0]; off = 10
            mask = b""
            if masked:
                if len(self.buf) < off + 4:
                    break
                mask = self.buf[off:off + 4]; off += 4
            if len(self.buf) < off + ln:
                break
            payload = self.buf[off:off + ln]
            self.buf = self.buf[off + ln:]
            if masked:
                payload = bytes(b ^ mask[i % 4]
                                for i, b in enumerate(payload))
            if opcode == 0:  # continuation
                self._frag += payload
                if fin:
                    frames.append((self._frag_op or 2, self._frag))
                    self._frag_op, self._frag = None, b""
            elif opcode in (1, 2):
                if fin:
                    frames.append((opcode, payload))
                else:
                    self._frag_op, self._frag = opcode, payload
            else:  # ping/pong/close
                frames.append((opcode, payload))
        return frames

def _danmaku_ws_connect(host_entry, room_id, token, buvid, use_tls=True):
    """連一台彈幕主機並完成 WS 握手＋認證送出。回 (sock, parser, note)。"""
    host = host_entry["host"]
    port = host_entry["wss_port"] if use_tls else host_entry["ws_port"]
    raw = socket.create_connection((host, port), timeout=15)
    try:
        sock = (ssl.create_default_context().wrap_socket(
            raw, server_hostname=host) if use_tls else raw)
        key = base64.b64encode(secrets.token_bytes(16)).decode()
        sock.sendall((
            f"GET /sub HTTP/1.1\r\nHost: {host}\r\n"
            "Upgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n"
            f"User-Agent: AILiveTranslate/{VERSION} (Windows local)\r\n"
            "Origin: https://live.bilibili.com\r\n\r\n").encode())
        buf = b""
        sock.settimeout(15)
        while b"\r\n\r\n" not in buf:
            chunk = sock.recv(4096)
            if not chunk:
                raise ConnectionError("彈幕主機在握手時關閉連線")
            buf += chunk
        head, rest = buf.split(b"\r\n\r\n", 1)
        status_line = head.decode("utf-8", "ignore").splitlines()[0] \
            if head else ""
        if "101" not in status_line:
            raise ConnectionError(f"彈幕 WebSocket 握手失敗：{status_line}")
        auth = json.dumps({"uid": 0, "roomid": int(room_id), "protover": 2,
                           "buvid": buvid, "platform": "web", "type": 2,
                           "key": token})
        sock.sendall(ws_encode_frame(danmaku_packet(7, auth)))
        parser = _WSFrameParser()
        parser.buf = rest
        note = "" if use_tls else "（wss 連不上，已退回明文 ws 備援）"
        return sock, parser, note
    except Exception:
        try:
            raw.close()
        except Exception:
            pass
        raise



# ---------- Web UI ----------
HTML = r"""<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>愛翻譯（AI 翻譯）（本地版）</title>
<script src="https://cdn.jsdelivr.net/npm/hls.js@1"></script>
<style>
:root{--bg:#0f1420;--card:#1a2233;--txt:#eef2f8;--mut:#9fb0c7;--acc:#4da3ff;--ok:#3ecf8e;--err:#ff6b6b}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,"Microsoft JhengHei",sans-serif;background:var(--bg);color:var(--txt)}
header{padding:14px 16px 6px}h1{font-size:20px;margin:0}.sub{color:var(--mut);font-size:13px;margin-top:4px}
nav{display:flex;gap:8px;padding:10px 16px;flex-wrap:wrap}nav button{flex:1;min-width:70px}
button{background:var(--acc);color:#fff;border:0;border-radius:10px;padding:11px 14px;font-size:15px;cursor:pointer}
button.ghost{background:var(--card);color:var(--txt);border:1px solid #33415e}button:disabled{opacity:.5}
main{padding:0 16px 40px;max-width:960px;margin:auto}.card{background:var(--card);border-radius:14px;padding:14px;margin:12px 0}
input,select,textarea{width:100%;padding:11px;border-radius:10px;border:1px solid #33415e;background:#111827;color:var(--txt);font-size:15px;margin:5px 0 10px}
label{font-size:13px;color:var(--mut)}.row{display:flex;gap:8px}.row>*{flex:1}
#playerWrap{position:relative;background:#000;border-radius:14px;overflow:hidden;aspect-ratio:16/9}
#playerWrap iframe,#playerWrap video{width:100%;height:100%;border:0}
#subtitle{position:absolute;left:4%;right:4%;bottom:5%;z-index:5;text-align:center;pointer-events:none;line-height:1.35}
#subtitle span{background:rgba(0,0,0,.65);padding:4px 10px;border-radius:8px;display:inline-block;max-width:100%;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
#subtitle .src{display:block;font-size:.72em;color:#cfe3ff}
.result{display:flex;gap:10px;padding:10px 0;border-bottom:1px solid #2a3752;cursor:pointer}
.result img{width:120px;aspect-ratio:16/9;object-fit:cover;border-radius:8px;background:#000}
.badge{background:#e33;color:#fff;font-size:11px;padding:2px 6px;border-radius:6px}
.mut{color:var(--mut);font-size:13px}.err{color:var(--err)}.ok{color:var(--ok)}
.cue{padding:8px 0;border-bottom:1px solid #2a3752}.cue .t{color:var(--mut);font-size:12px}
.hidden{display:none}progress{width:100%}
button{min-height:52px;touch-action:manipulation;white-space:normal;line-height:1.35;min-width:0}
.entry{display:block;width:100%;text-align:left;min-height:84px;margin:10px 0;padding:16px;border-radius:14px}
.entry b{font-size:19px;display:block}.entry span{font-size:13px;opacity:.9;display:block;margin-top:4px}
.stickybar{position:sticky;bottom:10px;z-index:5;background:var(--card);padding:8px;border-radius:12px;box-shadow:0 4px 18px rgba(0,0,0,.45)}
.bigbtn{width:100%;min-height:72px;font-size:20px;border-radius:16px}
.bigresult{font-size:24px;line-height:1.45;min-height:64px;padding:12px;background:#111827;border-radius:12px;word-break:break-word}
.bigresult .orig{font-size:16px;color:var(--mut);display:block;margin-bottom:6px}
.rotated{transform:rotate(180deg)}
details.card summary{cursor:pointer;font-size:16px;padding:6px 0;min-height:44px}
textarea{font-size:17px}select,input{min-height:50px}
.recording{background:#c0392b!important}
#chatList{max-height:440px;overflow-y:auto;font-size:15px;overscroll-behavior:contain;-webkit-overflow-scrolling:touch;touch-action:pan-y;scrollbar-gutter:stable}
.chatmsg{padding:8px 6px;border-bottom:1px solid #2a3752;word-break:break-word;border-radius:6px}
.chatmsg.priority{background:rgba(255,183,71,.13);border-left:4px solid #ffb747}
.chatmsg .meta{font-size:.82em;color:var(--mut);margin-bottom:2px}
.chatmsg .author{color:#8fc3ff;font-weight:600}
.chatmsg .ctime{color:#7d90ad;margin-right:6px;font-variant-numeric:tabular-nums}
.chatmsg .langtag{background:#2a3752;border-radius:6px;padding:1px 6px;font-size:12px;color:#cfe3ff}
.chatmsg .pri{background:#7a4b00;border-radius:6px;padding:1px 6px;font-size:12px;color:#ffd98a}
.chatmsg .orig{color:var(--mut);font-size:.9em;margin-top:2px}
.chatmsg .pending{color:#ffd98a;font-size:.85em}
.chatmsg .repeat{color:#ffd98a;font-size:13px}
#chatEmpty{padding:14px;background:#111827;border-radius:10px}
/* v1.6.18 聊天疊加移左側中段（上下避開播放器控制區、不壓四角），可捲動看歷史 */
#chatOverlay{position:absolute;top:72px;left:8px;bottom:84px;width:min(34%,320px);
 background:rgba(8,12,20,.85);border-radius:12px;padding:10px;overflow:hidden;
 display:none;flex-direction:column;z-index:4;font-size:14px;line-height:1.4}
#chatOverlayList{flex:1;overflow-y:auto;overscroll-behavior:contain;-webkit-overflow-scrolling:touch;touch-action:pan-y;scrollbar-gutter:stable}
#chatOverlayBack{margin-top:6px;min-height:44px;border-radius:10px;background:#1a73e8;color:#fff;border:0;font-size:14px;font-weight:700}
#chatOverlay .chatmsg{border-bottom:1px solid rgba(255,255,255,.14);padding:5px 2px}
#playerWrap.overlay-on #subtitle{left:37%;right:4%}
#playerWrap:fullscreen,#playerWrap:-webkit-full-screen,#playerWrap:-moz-full-screen{aspect-ratio:auto;width:100%;height:100%}
/* v1.6.12 頁內放大降級：只改 CSS、不移動/重載 iframe，播放不中斷，字幕/聊天疊加保留 */
#playerWrap.page-zoom{position:fixed;inset:0;width:100vw;height:100dvh;z-index:999;aspect-ratio:auto;border-radius:0}
body.fs-zoom-lock{overflow:hidden}
#playerWrap.page-zoom iframe,#playerWrap.page-zoom video{width:100%;height:100%}
#fsStatus{margin-top:6px;font-weight:600}
/* v1.6.18 全螢幕/放大控制列：右側中段可收合，不壓右上 CC/齒輪、左上標題、右下控制列 */
#fsDock{position:absolute;right:8px;top:50%;transform:translateY(-50%);z-index:8;display:none;flex-direction:column;gap:6px;align-items:flex-end}
#playerWrap.fs-on #fsDock{display:flex}
#fsDock button{min-height:48px;padding:8px 14px;border-radius:10px;background:rgba(5,10,24,.78);color:#fff;border:1px solid rgba(255,255,255,.35);font-size:15px;font-weight:700;touch-action:manipulation}
#fsDock .dock-item{display:none}
#fsDock.expanded .dock-item{display:block}
#fsDockToggle{opacity:.92}
#fsZoomNote{position:absolute;bottom:96px;left:50%;transform:translateX(-50%);width:max-content;max-width:min(560px,86%);z-index:7;background:rgba(5,10,24,.85);color:#ffd98a;border:1px solid rgba(255,217,138,.5);border-radius:10px;padding:8px 12px;font-size:14px;pointer-events:none;text-align:center}
#playerStage{position:absolute;inset:0;transition:transform .35s ease}
#player{height:100%}
/* 翻面/退出/字幕鈕都在 #fsDock 內（右側中段），不再各自壓角落 */
.comment{padding:10px 6px;border-bottom:1px solid #2a3752;word-break:break-word;overflow-wrap:anywhere}
#commentsList{max-height:520px;overflow-y:auto;overscroll-behavior:contain;-webkit-overflow-scrolling:touch;touch-action:pan-y;scrollbar-gutter:stable}
.comment .ctext{white-space:pre-wrap;overflow-wrap:anywhere}
.comment .meta{font-size:.85em;color:var(--mut);margin-bottom:2px}
.comment .author{color:#8fc3ff;font-weight:600}
.comment .pin{background:#7a4b00;border-radius:6px;padding:1px 6px;font-size:12px;color:#ffd98a}
.comment .orig{color:var(--mut);font-size:.9em;margin-top:2px}
.comment .replies{margin:6px 0 0 14px;border-left:3px solid #2a3752;padding-left:10px}
.step{padding:6px 0;border-bottom:1px solid #2a3752}
.histchip{display:inline-block;background:#2a3752;border-radius:999px;padding:4px 10px;margin:2px;cursor:pointer}
.sendcard{background:#111827;border-radius:10px;padding:10px;margin:8px 0}
/* v1.6.2 依裝置閱讀：觸控≥48px、字體行距、鍵盤留白、大螢幕限寬、橫向並排 */
button,input,select,summary{min-height:48px}
body{line-height:1.55;font-size:16px}
html{scroll-padding-bottom:45vh}
input,select,textarea{scroll-margin-bottom:45vh;font-size:16px}
/* 字幕開關：一般畫面用播放器下方控制列（不壓左上頭像/標題）；全螢幕在 #fsDock 內 */
#playerWrap.sub-off #subtitle{display:none}
/* v1.6.14 官方開啟＋麥克風字幕 */
#micSubPanel{margin-top:10px;border:1px solid #2a4a7a;border-radius:12px;padding:12px;background:#0d1830}
#micSubBig{background:#000;border-radius:12px;padding:18px 14px;text-align:center;min-height:96px;display:flex;flex-direction:column;justify-content:center;gap:6px}
#micSubTranslated{font-size:30px;line-height:1.4;font-weight:700;word-break:break-word}
#micSubSource{font-size:17px;color:#cfe3ff;word-break:break-word}
#micLevelWrap{height:14px;background:#1b2740;border-radius:7px;overflow:hidden;margin:8px 0 4px}
#micLevel{height:100%;width:0%;background:#3fae5a;transition:width .08s linear}
.entrygrid{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.entrygrid .entry{margin:0;min-height:64px;padding:12px}
@media(max-width:640px){.row{flex-wrap:wrap}.row>*{flex:1 1 140px}main{padding:0 10px 40px}
 header{padding:10px 12px 2px}nav{padding:6px 10px}.card{padding:12px;margin:10px 0}}
@media(min-width:1100px){main{max-width:880px}}
@media(orientation:landscape) and (max-height:560px){
 main{max-width:none}
 #watchGrid{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(280px,1fr);gap:10px;align-items:start}
 #chatList{max-height:62vh}}
/* v1.6.18 播放設定面板：置中、上下留白，不壓播放器四角 */
#playbackPanel{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);z-index:9;width:min(440px,92%);max-height:calc(100% - 150px);overflow-y:auto;overscroll-behavior:contain;background:rgba(10,16,28,.96);border:1px solid #33415e;border-radius:14px;padding:14px;font-size:15px;line-height:1.5}
#playbackPanel h3{margin:0 0 8px;font-size:17px}
#playbackPanel .pb-row{display:flex;gap:8px;align-items:center;margin:8px 0;flex-wrap:wrap}
#playbackPanel .pb-row>*{flex:1}
#playbackPanel select,#playbackPanel input[type=range]{margin:0}
#playbackPanel button{min-height:48px}
</style></head><body>
<header><h1>愛翻譯（AI 翻譯）</h1><div class="sub">本地版 v__VERSION__ · 影片／對話／語音／畫面文字四功能。不能直連 Muse 內建模型，需本地或雲端模型（設定頁），未設定會就地告訴你下一步。</div></header>
<nav>
<button class="ghost" onclick="show('home')">首頁</button>
<button class="ghost" onclick="show('components')">元件</button>
<button class="ghost" onclick="show('settings')">設定</button>
<button class="ghost" onclick="show('pairing')">配對</button>
</nav>
<main>
<div id="updateBanner" class="card hidden" role="status"></div>
<section id="home">
 <div class="card"><h3>你要翻譯什麼？</h3>
  <div class="entrygrid">
  <button class="entry" onclick="goVideo()"><b>1. 影片即時翻譯</b><span>搜尋直播或貼連結，電腦抓公開音訊辨識＋翻譯字幕</span><span id="entryVideoStatus"></span></button>
  <button class="entry" onclick="show('dialog')"><b>2. 對話翻譯</b><span>面對面雙語對話，預設繁體中文 ↔ 日文，可交換</span><span id="entryDialogStatus"></span></button>
  <button class="entry" onclick="show('voice')"><b>3. 語音翻譯</b><span>按大按鈕錄音，辨識後翻成目標語言</span><span id="entryVoiceStatus"></span></button>
  <button class="entry" onclick="show('screen')"><b>4. 畫面 / 截圖 / 文字翻譯</b><span>貼文字直接翻，或選截圖 OCR 後翻譯（中/日/韓/英自動）</span><span id="entryScreenStatus"></span></button>
  </div>
  <div id="featureStatus" class="mut">載入狀態中…</div>
 </div>
 <!-- v1.6.2 順序（觀眾體感）：連結→播放器→開始翻譯/字幕開關→聊天→搜尋（預設收合）→設定類退後。
      舊順序：搜尋/貼連結分頁大區塊在播放器之前，播放畫面被推到首屏外。 -->
 <div class="card" id="videoSection">
  <h3>影片即時翻譯</h3>
  <div id="panePaste">
   <input id="url" placeholder="貼上 YouTube / Twitch / Bilibili 連結（BV/av/b23/番劇 ep/ss/直播房間/分享文字）或 HLS .m3u8">
   <div class="row"><button style="flex:2" onclick="loadPlayer()">載入並自動檢查來源</button>
   <button class="ghost" onclick="expandSearch()">🔍 搜尋直播</button></div>
  </div>
  <div id="planBox" class="mut" style="margin-top:10px">流程：貼連結或搜尋 → 自動檢查 → 只推薦一個來源 → 按開始翻譯。播放器下方「字幕：開/關」可隱藏翻譯字幕（聊天不受影響，我方按鈕不壓播放器四角）。Bilibili：官方播放器播放、彈幕可開關；先查官方 CC/AI 字幕軌，匿名查不到明示並改公開音訊辨識，不要求貼 Cookie。</div>
 </div>
 <div id="watchGrid">
 <div class="card" id="playerCard">
  <div id="playerWrap"><div id="playerStage"><div id="player" style="display:grid;place-items:center;height:100%" class="mut">尚未載入直播</div>
  <div id="fsDock" aria-label="愛翻譯全螢幕控制列">
   <button id="fsDockToggle" onclick="toggleFsDock()" aria-expanded="false" aria-label="展開或收合愛翻譯控制列">愛翻譯 ›</button>
   <button class="dock-item" id="subtitleToggleBtn" onclick="toggleSubtitleVisible()" aria-label="隱藏翻譯字幕">字幕：開</button>
   <button class="dock-item" id="fsFlipBtn" onclick="toggleFsFlip()" aria-label="翻面到另一邊">⇋ 翻面</button>
   <button class="dock-item" id="overlayDockBtn" onclick="toggleChatOverlay()">聊天疊加：關</button>
   <button class="dock-item" id="playbackDockBtn" onclick="togglePlaybackPanel()">⚙ 播放設定</button>
   <button class="dock-item" id="fsExitBtn" onclick="togglePlayerFullscreen()" aria-label="退出全螢幕">✕ 退出全螢幕</button>
  </div>
  <div id="fsZoomNote" class="hidden" role="status"></div>
  <div id="chatOverlay" aria-label="全螢幕聊天疊加"><div id="chatOverlayList" onscroll="chatOverlayScrolled()"></div><button id="chatOverlayBack" class="hidden" onclick="chatOverlayBackToLatest()">↓ 回到底部</button></div>
  <div id="playbackPanel" class="hidden" role="dialog" aria-label="播放設定">
   <h3>播放設定</h3>
   <div id="playbackCapNote" class="mut">載入影片後這裡會明示哪些能調、哪些不能調。</div>
   <div class="pb-row"><label for="playbackRate">播放速度</label><select id="playbackRate" onchange="setPlaybackRate(this.value)"><option value="0.5">0.5×</option><option value="0.75">0.75×</option><option value="1" selected>1×（正常）</option><option value="1.25">1.25×</option><option value="1.5">1.5×</option><option value="2">2×</option></select></div>
   <div class="pb-row"><label for="playbackVolume">音量</label><input id="playbackVolume" type="range" min="0" max="100" value="100" oninput="setPlaybackVolume(this.value)"><button class="ghost" id="playbackMuteBtn" onclick="togglePlaybackMute()">靜音</button></div>
   <div class="pb-row"><button class="ghost" id="playbackSubtitleBtn" onclick="toggleSubtitleVisible();refreshPlaybackPanel()">翻譯字幕：開</button><button class="ghost" onclick="toggleChatOverlay();refreshPlaybackPanel()" id="playbackOverlayBtn">聊天疊加：關</button></div>
   <p class="mut" id="playbackCcNote">官方字幕（CC）：開關在播放器自己的 CC 按鈕（我方按鈕已移開、不會擋住）；YouTube 嵌入已預設帶入字幕語言偏好。</p>
   <p class="mut" id="playbackQualityNote">畫質：播放到一半畫質突然變差，多半是自動畫質依即時網速降檔（網路變慢時先降畫質、保播放不中斷）。可按播放器設定齒輪手動選較高畫質，但嵌入播放器的畫質選項有限、網路不穩仍可能緩衝或再降檔；程式指定/鎖定畫質的 API 已被 YouTube 棄用、不生效，本程式無法強制鎖定高畫質。要穩定高畫質，請開啟官方頁面/App 在齒輪裡調整。</p>
   <div class="mut" id="playbackQualityNow"></div>
   <div class="pb-row"><button class="ghost" onclick="togglePlayerFullscreen()">⛶ 全螢幕（字幕＋聊天）</button><button class="ghost" onclick="togglePageZoom()">頁內放大</button></div>
   <div class="pb-row"><button class="ghost" onclick="toggleFsFlip()">⇋ 翻面（換另一邊）</button><button class="ghost" onclick="openOfficialPage()">開啟官方頁面調畫質/CC</button></div>
   <div class="pb-row"><button onclick="togglePlaybackPanel(false)">關閉播放設定</button></div>
  </div>
  <div id="subtitle"><span id="subText">字幕會顯示在這裡</span></div></div></div>
  <div class="row stickybar" style="margin-top:8px"><button id="startBtn" style="flex:2" onclick="startTranslate()">開始翻譯</button>
  <button class="ghost" id="fsToggleBtn" style="flex:2" onclick="togglePlayerFullscreen()">⛶ 全螢幕（字幕＋聊天）</button>
  <button class="ghost" id="subtitleToggleBtn2" onclick="toggleSubtitleVisible()">字幕：開</button>
  <button class="ghost" onclick="stopTranslate()">停止</button></div>
  <div class="row" style="margin-top:8px">
   <button class="ghost" id="fsZoomBtn" onclick="togglePageZoom()">頁內放大（含字幕）</button>
   <button class="ghost" id="fsFlipRowBtn" onclick="toggleFsFlip()">⇋ 翻面（換另一邊）</button>
   <button class="ghost" id="overlayToggleBtn" onclick="toggleChatOverlay()">聊天疊加：關</button>
   <button class="ghost" id="playbackBtn" onclick="togglePlaybackPanel()">⚙ 播放設定</button>
  </div>
  <div id="fsStatus" class="mut" role="status">畫面：一般大小。按「⛶ 全螢幕（字幕＋聊天）」進系統全螢幕；瀏覽器不允許時會自動改頁內放大，也可直接按「頁內放大（含字幕）」。</div>
  <details><summary>說明：全螢幕／字幕開關／播放設定</summary>
  <p class="mut" style="margin:6px 0">為什麼不用播放器自己的全螢幕？YouTube／Twitch／Bilibili 嵌入播放器刻意不給全螢幕權限：用播放器內全螢幕，翻譯字幕與聊天疊加會留在跨來源 iframe 外看不到——<b>用我們的全螢幕／放大才有字幕</b>。</p>
  <p class="mut">字幕開關在播放器下方控制列（偏好會記住）；全螢幕/頁內放大時按右側中段「愛翻譯」展開控制列（字幕/翻面/聊天疊加/播放設定/退出集中在右邊中間，不壓右上 CC/齒輪、左上標題與右下控制列），隱藏只藏翻譯字幕、聊天不受影響。嵌入播放器（YouTube／Twitch／Bilibili）已停用播放器內全螢幕：用播放器內全螢幕時字幕與聊天疊加會被留在跨來源 iframe 外面看不到也切不了——請用上方本頁「全螢幕＋聊天疊加」按鈕。聊天疊加在左側中段、可捲動看歷史，字幕會縮寬避開，退出全螢幕自動還原（控制列內有退出按鈕，也可按 Esc）。瀏覽器若拒絕或逾時不進系統全螢幕，會自動改用頁內放大（畫面會明示不是系統全螢幕，播放不中斷、字幕與聊天疊加保留，按控制列「退出放大」或 Esc 還原），不會卡住沒反應。播放速度/音量/畫質在「⚙ 播放設定」面板，能控制的才啟用、不能控制的會明示原因與替代路徑。</p></details>
  <div class="row" style="margin-top:10px">
   <div><label>目標語言</label><select id="targetLang"></select></div>
   <div><label>模式</label><select id="mode"><option value="fast">快速</option><option value="accurate">準確</option></select></div>
  </div>
  <div class="row" style="margin-top:8px">
   <div><label>雙軌精修（Index-Translate）</label><select id="refineEnabled" onchange="refineSettingsChanged()">
    <option value="1">開：快速譯文先顯示，精修後替換對應句</option>
    <option value="0">關：只顯示快速譯文</option></select></div>
  </div>
  <div class="row" style="margin-top:8px"><div id="engineBar" class="mut">目前翻譯引擎：載入中…</div></div><div class="row"><button class="ghost" id="engineBarToggle" onclick="toggleIndexFromVideo()">啟用 B站 AI 翻譯（免費免金鑰）</button><button class="ghost" onclick="show('settings')">翻譯設定</button></div><div id="engineBarMsg" class="mut"></div>
  <div id="pipeStatus" class="mut" style="margin-top:8px">狀態：閒置。貼連結後按開始翻譯。</div>
  <details><summary>診斷（延遲分段／實際後端／雙軌精修／錯誤）與引擎細節</summary><div id="refineStatus" class="mut">雙軌精修：快速軌即時顯示不等待；只有已啟用「Bilibili Index-Translate」範本時才批次精修（文字送 Bilibili），未啟用不送出。</div><div id="diag" class="mut"></div></details>
  <div id="embedNote" class="mut"></div>
  <div id="providerInfo" class="mut"></div>
  <div id="biliBar" class="hidden" style="margin-top:10px">
   <div class="row">
    <button class="ghost" id="danmakuBtn" onclick="toggleDanmaku()">彈幕：開</button>
    <div><label>分 P</label><select id="biliPageSel" onchange="biliPageChanged()"></select></div>
    <div><label>集數（番劇/影視）</label><select id="biliEpSel" onchange="biliEpChanged()"></select></div>
   </div>
   <div id="biliPlaybackMsg" class="mut" style="margin-top:8px"></div>
   <button class="ghost" id="biliOpenBtn" style="width:100%;margin-top:8px" onclick="openBiliOfficial()">在 Bilibili 開啟（官方頁確認限制/登入觀看）</button>
   <button style="width:100%;margin-top:8px" onclick="loadBiliSubtitles()">載入官方字幕翻譯（先查 CC/AI 軌）</button>
   <div id="biliSubMsg" class="mut" style="margin-top:8px"></div>
   <p class="mut">字幕同步：官方播放器沒有可靠進度回報，用本地計時對位。按播放後按「計時開始」；在播放器暫停/seek/切 P 後，用暫停計時、±5 秒或手動秒數重新對位。延遲校正在下方字幕顯示設定。彈幕在官方播放器內，翻譯字幕疊在外層上方，不會被彈幕遮住。</p>
   <div class="row">
    <button class="ghost" id="biliClockBtn" onclick="toggleBiliClock()">計時開始</button>
    <button class="ghost" onclick="adjustBiliClock(-5)">-5 秒</button>
    <button class="ghost" onclick="adjustBiliClock(5)">+5 秒</button>
    <div><label>手動同步（秒）</label><input id="biliClockSec" type="number" min="0" step="1" placeholder="例如 125"></div>
    <button class="ghost" onclick="manualBiliClock()">同步到此秒數</button>
   </div>
   <div id="biliClockMsg" class="mut">計時：未開始（0.0 秒）</div>
   <p class="mut" id="biliLoginNote"></p>
   <div class="sendcard" id="biliAuthBox">
    <div id="biliAuthStatus" class="mut">Bilibili 登入狀態載入中…</div>
    <div class="row" style="margin-top:8px">
     <button id="biliQrBtn" onclick="biliQrStart()">QR 掃碼登入 Bilibili</button>
     <button class="ghost hidden" id="biliLogoutBtn" onclick="biliLogout()">登出 Bilibili</button>
    </div>
    <div id="biliQrArea" class="hidden" style="margin-top:10px;text-align:center">
     <div id="biliQrSvg"></div>
     <div id="biliQrMsg" class="mut" role="status"></div>
     <button class="ghost" onclick="biliQrStart()">重新產生 QR</button>
    </div>
    <p class="mut">掃碼登入用途：官方 CC/AI 字幕軌、留言/彈幕發言（預覽確認才送出）。passport 為非官方文件端點、可能失效；session 以 Windows DPAPI 加密只存這台電腦、不進設定匯出、只送 bilibili.com；不要求貼 SESSDATA、不讀瀏覽器 Cookie。會員/地區/付費只用帳號本身權限，不繞過。<b>QR 登入不會套用到嵌入播放器</b>（跨來源 iframe 塞不了 cookie）；播放器跳登入或 30 秒試看：同一瀏覽器先開 bilibili.com 登入再按「重載播放器」（第三方 cookie 可能仍被擋）、或在播放器降 480P/360P、或官方頁播放。</p>
    <div class="row">
     <button class="ghost" onclick="window.open('https://www.bilibili.com/','_blank','noopener')">開啟 bilibili.com 登入（同一瀏覽器）</button>
     <button class="ghost" onclick="reloadBiliPlayer()">重載播放器</button>
     <button class="ghost" onclick="loadBiliAuth(true)">重新確認登入狀態</button>
    </div>
    <label>發彈幕（需登入，先預覽確認才送出）</label>
    <div class="row"><input id="biliDanmakuText" placeholder="要發的彈幕內容（以目前計時位置送出）">
    <button class="ghost" onclick="biliDanmakuPreview()">預覽確認發彈幕</button></div>
    <div id="biliDanmakuMsg" class="mut"></div>
   </div>
  </div>
  </div>
  <div id="micSubPanel" class="hidden">
   <h3 id="micSubTitle" style="margin:4px 0">官方開啟＋麥克風字幕（嵌入播不了的替代路）</h3>
   <p class="mut" id="micSubIntro" style="margin:6px 0">這支影片嵌入播不了，改這樣看字幕：<b>① 在 Bilibili 官方頁播放（開喇叭）</b> → <b>② 切回本頁按「開始聆聽」</b> → <b>③ 麥克風聽喇叭聲音即時辨識翻譯成大字幕</b>。同一台電腦分頁切換即可。只開官方頁，不繞過禁止轉載/地區/會員/付費限制。</p>
   <p class="mut" style="margin:6px 0">實際來源：<b>瀏覽器麥克風聽喇叭聲</b>（本地版沒有系統音訊/WASAPI loopback 擷取，不假裝有）。<b>不要戴耳機</b>（耳機聲音麥克風聽不到），喇叭開大一點並靠近麥克風。</p>
   <div class="row">
    <button id="micOfficialBtn" style="flex:2" onclick="openBiliOfficial()">① 在 Bilibili 官方頁播放（開喇叭）</button>
    <button class="ghost" id="micSubBtn" style="flex:2" onclick="toggleMicSub()">② 開始聆聽</button>
   </div>
   <div id="micSubEngines" class="mut" style="margin-top:8px">辨識/翻譯引擎：按開始聆聽後顯示實際使用的引擎（沿用設定頁①②，含已啟用的 B站 AI 翻譯）。</div>
   <div id="micLevelWrap" aria-label="收音音量"><div id="micLevel"></div></div>
   <div id="micSubStatus" class="mut">狀態：未開始。先到官方頁播放，再回來按開始聆聽。</div>
   <div id="micSubBig" style="margin-top:10px">
    <div id="micSubTranslated">字幕會顯示在這裡</div>
    <div id="micSubSource"></div>
   </div>
   <div id="micSubHistory" style="margin-top:8px"></div>
  </div>
 </div>
 <div class="card" id="chatCard">
  <h3>聊天室／彈幕翻譯（YouTube／Twitch 公開直播、存檔重播、Bilibili 直播彈幕）</h3>
  <details><summary>聊天室翻譯說明（平台／狀態／邊界）</summary>
  <p class="mut">公開聊天/彈幕免登入讀取（直播中聊天／直播存檔・聊天重播／Bilibili 彈幕），已是目標語言只顯示原文；會員限定/私人/關閉讀不到，不繞限制、不擷取 Cookie。</p></details>
  <button id="chatToggleBtn" class="bigbtn" onclick="toggleChat()">開啟聊天室翻譯</button>
  <div id="chatStatus" class="mut" style="margin:8px 0">聊天室：未連接。貼 YouTube／Twitch 連結後開啟。</div>
  <div class="row">
   <button class="ghost" id="chatPauseBtn" onclick="toggleChatPause()">暫停接收</button>
   <div><label>顯示方式</label><select id="chatOnlyTranslated" onchange="chatDisplayChanged()">
    <option value="0">原文＋譯文雙行</option><option value="1">只看譯文</option></select></div>
   <button class="ghost hidden" id="chatBackBtn" onclick="chatBackToLatest()">↓ 回到底部</button>
  </div>
  <div id="replayBar" class="hidden">
   <div class="row">
    <button class="ghost" id="replayFollowBtn" onclick="setReplayMode('follow')">跟隨播放進度</button>
    <button class="ghost" id="replayBrowseBtn" onclick="setReplayMode('browse')">全部載入瀏覽</button>
   </div>
   <div id="replayInfo" class="mut">聊天重播載入中…</div>
   <div class="row">
    <div><label>手動同步位置（秒，播放器時間讀不到時用）</label>
    <input id="replayPosSec" type="number" min="0" step="1" placeholder="例如 3600"></div>
    <button class="ghost" onclick="manualReplayPosition()">同步到這個位置</button>
   </div>
  </div>
  <div id="chatList" onscroll="chatListScrolled()">
   <div id="chatEmpty" class="mut">還沒有聊天訊息。下一步：貼上直播、直播存檔或 Bilibili 直播房間連結，按「開啟聊天室翻譯」；
   若是一般影片會明講沒有聊天室，不會一直空白等待。</div>
  </div>
  <details><summary>聊天設定（翻譯範圍／字體／面板／疊加）</summary>
   <div class="row">
    <div><label>翻譯範圍</label><select id="chatMode" onchange="chatSettingsChanged()">
     <option value="auto">自動：只翻非目標語系（預設）</option>
     <option value="selected">只翻選定語系</option>
     <option value="all">全翻</option></select></div>
    <div><label>選定語系（逗號分隔，例 ja,en,ko）</label>
     <input id="chatLangs" onchange="chatSettingsChanged()"></div>
   </div>
   <div class="row">
    <div><label>聊天字體大小</label><input id="chatFontSize" type="number" min="12" max="24" onchange="chatUiSettingsChanged()"></div>
    <div><label>面板高度</label><select id="chatPanelHeight" onchange="chatUiSettingsChanged()">
     <option value="260">小</option><option value="440">中</option>
     <option value="640">大</option><option value="0">收合（只看狀態）</option></select></div>
   </div>
   <div class="row">
    <div><label>全螢幕聊天疊加</label><select id="chatOverlayEnabled" onchange="chatUiSettingsChanged()">
     <option value="0">關</option><option value="1">開</option></select></div>
    <div><label>疊加透明度（0.2–1）</label><input id="chatOverlayOpacity" type="number" min="0.2" max="1" step="0.05" onchange="chatUiSettingsChanged()"></div>
    <div><label>疊加字體大小</label><input id="chatOverlayFontSize" type="number" min="11" max="22" onchange="chatUiSettingsChanged()"></div>
   </div>
  </details>
  <details><summary>發言（把你的話翻好送進聊天室）</summary>
   <p class="mut">①複製譯文、②複製並開啟官方平台（預設）；③登入發言本版未內建，請用插件或複製貼上。</p>
   <div class="row">
    <div><label>我寫的語言</label><select id="chatSendSource"></select></div>
    <div><label>翻成（直播語言）</label><select id="chatSendLang" onchange="chatUiSettingsChanged()"></select></div>
    <div><label>語氣</label><select id="chatSendTone" onchange="chatUiSettingsChanged()">
     <option value="polite">禮貌</option><option value="casual">口語</option>
     <option value="fan">粉絲聊天</option></select></div>
   </div>
   <p class="mut">發言草稿先翻譯預覽、可編輯確認，再複製貼上；不會自動送出。</p>
   <label>要說的話</label>
   <textarea id="chatSendText" rows="2" placeholder="例如：大家好，今天的直播很精彩！"></textarea>
   <button class="ghost" style="width:100%" onclick="translateChatSend()">翻譯預覽</button>
   <label>譯文（可編輯）</label>
   <textarea id="chatSendTranslated" rows="2" placeholder="譯文會出現在這裡，可修改後再複製"></textarea>
   <div class="row">
    <button onclick="copyChatSend()">① 複製譯文</button>
    <button onclick="copyAndOpenOfficial()">② 複製並開啟官方平台</button>
   </div>
   <div id="chatSendMsg" class="mut"></div>
   <div class="sendcard mut">③ 登入發言：YouTube/Google 與 Twitch 直接發言本版未內建
   （Twitch 官方登入已在搜尋卡可用於搜尋，token 共用但直接發言尚未接上）；
   Bilibili 已可 QR 掃碼登入後在留言區/彈幕列發言（預覽確認）。
   <button class="ghost" id="chatLoginSendBtn" style="width:100%;margin-top:8px" onclick="chatLoginSendInfo()">③ 登入發言（各平台狀態與下一步）</button></div>
  </details>
 </div>
 </div><!-- /watchGrid -->
 <div class="card" id="commentsCard">
  <h3 style="margin-top:0">影片留言（YouTube / Bilibili）</h3>
  <p class="mut">留言譯文走目前引擎，原文/譯文可切換；留言關閉不假造、不讀 Cookie，Twitch 請用聊天室翻譯。</p>
  <div class="row">
   <div><label>排序</label><select id="commentsSort" onchange="if(commentsState.items.length||commentsState.url)loadComments(true)"><option value="hot">熱門</option><option value="new">最新</option></select></div>
   <button onclick="loadComments(true)">載入留言</button>
   <button class="ghost" id="commentsLangBtn" onclick="toggleCommentsLang()">顯示：譯文</button>
  </div>
  <div id="commentsStatus" class="mut" role="status">載入影片後按「載入留言」。</div>
  <div id="commentsList"></div>
  <button class="ghost hidden" id="commentsMoreBtn" style="width:100%;margin-top:8px" onclick="loadComments(false)">載入更多留言</button>
  <div class="sendcard" id="commentPostBox">
   <label>發留言（Bilibili，需 QR 掃碼登入；先預覽確認才送出）</label>
   <textarea id="commentPostText" rows="2" placeholder="要發的留言內容"></textarea>
   <button class="ghost" style="width:100%" onclick="commentPostPreview()">預覽確認發留言</button>
   <div id="commentPostMsg" class="mut"></div>
  </div>
 </div>
 <div class="card" id="searchCard">
  <div class="row" style="align-items:center"><h3 style="flex:2;margin:0">🔍 搜尋直播（免金鑰）</h3>
  <button class="ghost" id="searchCollapseBtn" onclick="toggleSearchCollapsed()">展開</button></div>
  <div id="paneSearch" class="hidden">
   <input id="q" placeholder="輸入關鍵字，例如 lofi radio、新聞直播">
   <div class="row">
    <select id="platform" onchange="platformBoxSync()"><option value="youtube">YouTube</option><option value="twitch">Twitch</option><option value="bilibili">Bilibili</option></select>
    <select id="sort"><option value="relevance">相關</option><option value="date">最新</option><option value="views">觀看數</option><option value="danmaku">彈幕數（Bilibili 影片）</option><option value="favorites">收藏數（Bilibili 影片）</option></select>
    <select id="liveOnly"><option value="1">只看直播中</option><option value="0">全部影片</option></select>
   </div>
   <div class="row hidden" id="biliKindRow">
    <div><label>Bilibili 分類</label><select id="biliKind">
     <option value="video">影片</option><option value="live">直播</option>
     <option value="bangumi">番劇</option><option value="ft">影視</option></select></div>
   </div>
   <div id="biliSearchNote" class="sendcard hidden" style="margin:8px 0">
    <div class="mut">Bilibili 搜尋免登入、免金鑰（自寫 WBI 簽名、快取＋自我限流）；<b>搜尋關鍵字會送到 Bilibili</b>。排序適用影片分類；直播/番劇/影視依官方回傳順序。412/風控或介面變更會明示並給 Bilibili 搜尋頁備援，不顯示假結果。點結果直接播放（番劇/影視開第一集或所選集，地區/大會員/付費由官方播放器如實顯示）；影片結果會分批標示「禁止轉載 · 嵌入不能播」或「可嵌入播放」（搜尋介面不回轉載狀態，逐支查證需幾秒，查不到標未知不假裝）。<br>
    登入邊界：搜尋免登入；官方字幕軌/留言彈幕發言可 QR 掃碼登入（影片頁 Bilibili 列，passport 非官方文件端點、session DPAPI 加密只存本機、只送 bilibili.com）；不要貼 SESSDATA/Cookie，本程式不讀瀏覽器 Cookie；會員/付費/地區只用帳號本身權限，不繞過。</div>
   </div>
   <div id="twitchAuthBox" class="sendcard hidden" style="margin:8px 0">
    <div id="twitchAuthStatus" class="mut">Twitch 搜尋：免金鑰公開目錄可用（非全站搜尋）；完成官方登入後可全站搜尋＋分頁。</div>
    <div class="row" style="margin-top:8px">
     <button class="ghost" id="twitchGuideBtn" onclick="openTwitchGuide()">Twitch 官方登入設定（逐步引導）</button>
     <button class="ghost hidden" id="twitchLogoutBtn" onclick="twitchLogout()">登出 Twitch</button>
    </div>
    <div id="twitchGuide" class="hidden" style="margin-top:10px">
     <p class="mut"><b>先講清楚：為什麼要自己設定？</b>讀聊天與免金鑰目錄搜尋不用登入；想做 Twitch
     <b>全站搜尋</b>，Twitch 要求每個程式用自己的「用戶端 ID」（Client ID）證明身分。
     免費、不用信用卡、<b>不用 Secret</b>，只需做一次，約 3 分鐘。本程式不能內建共用 ID
     （會被濫用、可能被 Twitch 封鎖），所以要用你自己的 Twitch 帳號建一個。
     不想設定也沒關係：免金鑰公開目錄照樣能搜（精確頻道/分類＋熱門與中日英韓目錄首頁，
     但不是全站搜尋）。</p>
     <p class="mut"><b>第 1 步：註冊一個應用程式</b><br>
     1. 按「開啟註冊頁」，用你的 Twitch 帳號登入（需先完成信箱驗證）。<br>
     2. 名稱貼「愛翻譯 Windows 搜尋」（若說名稱已被使用，後面加幾個數字）。<br>
     3. OAuth 重新導向 URL 貼「http://localhost」（表格必填；本程式用裝置代碼登入，實際不會用到它）。<br>
     4. 類別選 Chat Bot 或 Application Integration，通過驗證後按「建立」。</p>
     <div class="row">
      <button class="ghost" onclick="window.open('https://dev.twitch.tv/console/apps/register','_blank')">開啟註冊頁</button>
      <button class="ghost" onclick="copyText('愛翻譯 Windows 搜尋','應用程式名稱')">複製名稱</button>
      <button class="ghost" onclick="copyText('http://localhost','OAuth 重新導向 URL')">複製重新導向 URL</button>
     </div>
     <p class="mut"><b>第 2 步：複製 Client ID</b><br>
     1. 回到應用程式清單，點剛建的那個「管理」。<br>
     2. 複製「用戶端 ID」（Client ID）那串英數字（約 30 個）。<br>
     3. <b>不需要 Client Secret，不要按產生 secret。</b>
     登入時只要求一個權限：user:write:chat（與聊天發言共用同一顆 token；搜尋本身不需額外權限）。</p>
     <div class="row">
      <button class="ghost" onclick="window.open('https://dev.twitch.tv/console/apps','_blank')">開啟應用程式清單</button>
      <button class="ghost" onclick="copyText('user:write:chat','權限 scope')">複製 scope（核對用）</button>
     </div>
     <p class="mut"><b>第 3 步：把 Client ID 貼回來並登入</b><br>
     貼到下面欄位，按「儲存並登入 Twitch」：畫面會顯示一組代碼並開啟 twitch.tv/activate，
     輸入代碼授權後自動完成。Client ID 與 token 只存在這台電腦（Windows 以 DPAPI 加密），
     不會上傳、不進設定匯出，也不要貼給任何人。</p>
     <label>Twitch Client ID（貼上剛複製的那串英數字）</label>
     <input id="twitchGuideClientId" placeholder="例：abcdefghijklmnopqrstuvwxyz1234">
     <button style="width:100%" onclick="twitchLoginStart()">儲存並登入 Twitch</button>
     <div id="twitchLoginMsg" class="mut" style="margin-top:8px"></div>
    </div>
   </div>
   <div class="row">
    <div><label>關鍵字先翻譯（預覽，可改，不偷改）</label><select id="kwTargetLang">
     <option value="zh-CN">翻成簡體中文</option><option value="ja">翻成日文</option>
     <option value="en">翻成英文</option></select></div>
    <button class="ghost" onclick="translateKeyword()">翻譯關鍵字預覽</button>
   </div>
   <div id="kwPreviewRow" class="hidden">
    <label>譯文預覽（可修改；原關鍵字保留在上方）</label>
    <input id="kwPreview" placeholder="關鍵字譯文會出現在這裡">
    <div class="row"><button onclick="searchWithKeywordPreview()">用譯文搜尋</button>
    <button class="ghost" onclick="document.getElementById('kwPreviewRow').classList.add('hidden')">不用譯文</button></div>
    <div id="kwMsg" class="mut"></div>
   </div>
   <div class="row">
    <div><label>搜尋結果翻譯（標題/簡介/頻道）</label><select id="searchTranslateEnabled" onchange="searchTranslateChanged()">
     <option value="1">開：翻成目標語言（可切原文）</option>
     <option value="0">關：顯示原文</option></select></div>
    <button class="ghost" id="searchOriginalBtn" onclick="toggleSearchOriginal()">顯示原文</button>
   </div>
   <button style="width:100%" onclick="doSearch()">搜尋（免金鑰優先）</button>
   <div id="searchMsg" class="mut"></div><div id="results"></div>
   <button class="ghost hidden" id="searchNextBtn" style="width:100%" onclick="searchNextPage()">載入下一頁</button>
   <div class="mut">搜尋歷史（點一下重新搜尋）：<span id="searchHist"></span></div>
   <p class="mut">點結果會直接播放並自動連聊天：YouTube/Twitch 自動連聊天（直播中連即時聊天、存檔連重播、一般影片明講沒有聊天室）；Bilibili 進官方播放器，可開關彈幕並載入官方字幕翻譯或開始音訊辨識翻譯。</p>

  </div>
  <details><summary>其他方式（官方字幕／本地辨識／雲端辨識／上傳字幕檔）</summary>
   <p class="mut">預設只推薦一個來源；需要時才展開。官方字幕在播放器開 CC；本地/雲端辨識在設定選供應商；上傳字幕檔會批次翻譯並顯示逐字稿。</p>
   <label>上傳 SRT/VTT 字幕檔翻譯</label>
   <input id="subFile" type="file" accept=".srt,.vtt,text/plain">
   <button class="ghost" style="width:100%" onclick="uploadSubtitles()">翻譯字幕檔</button>
   <div id="subFileMsg" class="mut"></div>
  </details>
 </div>
 <details class="card"><summary>進階：字幕顯示</summary>
  <div class="row">
   <div><label>雙語</label><select id="bilingual"><option value="1">開</option><option value="0">關</option></select></div>
   <div><label>字體大小</label><input id="fontSize" type="number" min="14" max="40"></div>
   <div><label>延遲校正（秒）</label><input id="delay" type="number" step="0.5"></div>
   <div><label>背景濃度 0-1</label><input id="bgOpacity" type="number" step="0.05" min="0" max="1"></div>
   <div><label>位置</label><select id="position"><option value="bottom">下方</option><option value="top">上方</option></select></div>
   <div><label>翻譯字幕顯示</label><select id="subtitleVisibleSel" onchange="setSubtitleVisible(this.value==='1')"><option value="1">顯示（字幕：開）</option><option value="0">隱藏（字幕：關）</option></select></div>
  </div>
  <button class="ghost" onclick="saveDisplay()">儲存顯示設定</button>
 </details>
 <details class="card"><summary>逐字稿與匯出</summary><div id="transcript"></div>
  <div class="row"><button class="ghost" onclick="exportSubs('srt')">匯出 SRT</button>
  <button class="ghost" onclick="exportSubs('vtt')">匯出 VTT</button>
  <button class="ghost" onclick="bridgeExport()">橋接匯出（事後翻譯）</button></div>
  <label>橋接匯入（貼上翻譯後 JSON）</label><textarea id="bridgeIn" rows="3"></textarea>
  <button class="ghost" onclick="bridgeImport()">匯入譯文</button>
 </details>
</section>

<section id="dialog" class="hidden">
 <div class="card"><h3>對話翻譯</h3>
  <div class="row">
   <div><label>我說的語言</label><select id="dialogLangA" onchange="dialogLangChanged()"></select></div>
   <div><label>對方語言</label><select id="dialogLangB" onchange="dialogLangChanged()"></select></div>
  </div>
  <div class="row"><button class="ghost" onclick="swapDialogLangs()">⇄ 交換語言</button>
  <button class="ghost" onclick="toggleRotate()">旋轉對方區（面對面）</button></div>
  <div id="dialogStatus" class="mut" style="margin-top:8px"></div>
 </div>
 <div class="card" id="dialogPanelB">
  <h3>對方（<span id="dialogNameB"></span> → <span id="dialogNameA2"></span>）</h3>
  <div class="bigresult" id="dialogResultB">對方的譯文會大字顯示在這裡</div>
  <label>或打字輸入</label><textarea id="dialogTextB" rows="2" placeholder="輸入對方語言的文字"></textarea>
  <div class="row"><button id="dialogRecB" onclick="dialogRecord('B')">🎙 錄音翻譯</button>
  <button class="ghost" onclick="dialogTextTranslate('B')">翻譯文字</button></div>
 </div>
 <div class="card" id="dialogPanelA">
  <h3>我（<span id="dialogNameA"></span> → <span id="dialogNameB2"></span>）</h3>
  <div class="bigresult" id="dialogResultA">我的譯文會大字顯示在這裡，給對方看</div>
  <label>或打字輸入</label><textarea id="dialogTextA" rows="2" placeholder="輸入你語言的文字"></textarea>
  <div class="row"><button id="dialogRecA" onclick="dialogRecord('A')">🎙 錄音翻譯</button>
  <button class="ghost" onclick="dialogTextTranslate('A')">翻譯文字</button></div>
 </div>
 <div class="card"><h3>對話紀錄</h3><div id="dialogHistory" class="mut">尚無紀錄</div>
  <div class="row" style="margin-top:8px"><button class="ghost" onclick="copyText(dialogHistoryText())">複製紀錄</button>
  <button class="ghost" onclick="clearDialogHistory()">清除紀錄</button></div>
 </div>
</section>
<section id="voice" class="hidden">
 <div class="card"><h3>語音翻譯</h3>
  <div class="row">
   <div><label>我說的語言</label><select id="voiceSource"></select></div>
   <div><label>翻成</label><select id="voiceTarget"></select></div>
  </div>
  <div id="voiceStatus" class="mut" style="margin:8px 0"></div>
  <div class="bigresult" id="voiceResult">譯文會大字顯示在這裡</div>
  <div class="stickybar" style="margin-top:12px">
   <button class="bigbtn" id="voiceRecBtn" onclick="voiceRecord()">🎙 按一下開始錄音</button>
  </div>
  <div class="row" style="margin-top:8px"><button class="ghost" onclick="copyText(document.getElementById('voiceResult').innerText)">複製結果</button></div>
  <p class="mut">錄音由瀏覽器麥克風錄下、送到本程式用你設定的 STT 辨識＋翻譯。麥克風通常只在 localhost 或 https 可用；區網 http 被封鎖時請改在電腦本機開啟，或用對話翻譯的文字輸入。</p>
 </div>
</section>
<section id="screen" class="hidden">
 <div class="card"><h3>畫面 / 截圖 / 文字翻譯</h3>
  <div class="row">
   <div><label>來源語言</label><select id="screenSource"></select></div>
   <div><label>翻成</label><select id="screenTarget"></select></div>
  </div>
  <label>貼文字翻譯</label>
  <textarea id="screenText" rows="4" placeholder="把要翻譯的文字貼在這裡"></textarea>
  <button style="width:100%" onclick="screenTextTranslate()">翻譯文字</button>
  <div class="bigresult" id="screenTextResult" style="margin-top:10px">譯文會顯示在這裡</div>
 </div>
 <div class="card"><h3>截圖 / 圖片 OCR</h3>
  <div id="ocrStatus" class="mut">載入 OCR 狀態中…</div>
  <label>OCR 路線（自動＝只走推薦的那一條）</label>
  <select id="ocr_mode"><option value="auto">自動（推薦路線）</option>
  <option value="tesseract">本機 tesseract（需自行安裝＋語言包）</option>
  <option value="cloud">雲端視覺模型（OpenAI 相容，圖片送雲端）</option></select>
  <label>選圖片（截圖）</label>
  <input id="ocrFile" type="file" accept="image/png,image/jpeg,image/webp,image/gif,image/bmp">
  <img id="ocrPreview" style="max-width:100%;border-radius:10px;display:none">
  <div class="stickybar"><button class="bigbtn" onclick="runOcr()">辨識並翻譯</button></div>
  <div id="ocrMsg" class="mut" style="margin-top:8px"></div>
  <label>辨識文字（可編輯修正）</label>
  <textarea id="ocrText" rows="5" placeholder="OCR 結果會出現在這裡，可修正後再翻譯"></textarea>
  <div class="row"><button class="ghost" onclick="ocrRetranslate()">翻譯上方文字</button>
  <button class="ghost" onclick="copyText(document.getElementById('ocrText').value)">複製辨識文字</button></div>
  <div class="bigresult" id="ocrResult" style="margin-top:10px">譯文會顯示在這裡</div>
  <div class="row" style="margin-top:8px"><button class="ghost" onclick="copyText(document.getElementById('ocrResult').innerText)">複製譯文</button></div>
  <p class="mut">沒有內建 OCR：本機 tesseract 免費離線；雲端視覺會送圖片、可能收費。純文字模型只翻 OCR 後文字。</p>
 </div>
</section>
<section id="components" class="hidden"><div class="card"><h3>元件狀態（串流擷取元件／語音辨識模型，不是翻譯模型）</h3><p class="mut">雲端翻譯不需下載模型；要下載的是辨識模型與串流擷取元件。</p><div id="compList"></div>
<details><summary>下載與授權說明</summary><p class="mut">確認後才從官方來源下載到 tools/，不打包在安裝包內；ffmpeg 為 LGPL 外部元件（約 79 MB），授權檔保留在 tools/ffmpeg-LICENSE.txt，來源見 <a href="https://ffmpeg.org/download.html" target="_blank" rel="noopener">ffmpeg.org</a> 與 <a href="https://github.com/FFmpeg-Builds/FFmpeg-Builds" target="_blank" rel="noopener">FFmpeg-Builds</a>；舊 GPL 建置會提示重下、不自動刪檔；第三方授權見 THIRD_PARTY_NOTICES.md。</p></details>
<div class="row"><button onclick="downloadComp('yt-dlp')">下載 yt-dlp（串流擷取元件）</button>
<button onclick="downloadComp('ffmpeg')">下載 ffmpeg（串流擷取元件，LGPL）</button></div>
<div id="dlMsg" class="mut"></div><progress id="dlProg" value="0" max="100" class="hidden"></progress>
<h3>Breeze-ASR-25 語音辨識模型（不是翻譯模型；台灣華語，聯發科，約 1.5 GB）</h3><p class="mut">用途：① 語音轉文字（台灣華語辨識）。雲端翻譯不需下載它；只有無官方字幕影片要用本地辨識時才下載。</p>
<div id="breezeInfo" class="mut">載入中…</div>
<div class="row"><button onclick="downloadBreeze()">下載並套用 Breeze-ASR-25</button>
<button class="ghost" onclick="applyBreeze()">套用已下載模型</button>
<button class="ghost" onclick="deleteBreeze()">刪除模型</button></div>
<div id="breezeMsg" class="mut"></div><progress id="breezeProg" value="0" max="100" class="hidden"></progress>
</div></section>
<section id="settings" class="hidden">
<div class="card"><h3>常用設定（先看這裡）</h3>
<p class="mut">本地版 v__VERSION__。目標語言、雙語、字體在影片頁調整；模型與進階設定在下方收合區，變更自動套用。</p>
<div id="computeBox" class="mut">載入運算配置中…</div>
<details><summary>更新紀錄（v__VERSION__）</summary><div id="changelogBox" class="mut"></div></details>
</div>
<div class="card"><h3>版本與更新</h3>
<p class="mut">目前版本：<b>v__VERSION__</b>。背景自動查更新，確認才下載；更新保留設定與金鑰，失敗還原。</p>
<label>更新頻道</label><select id="updateChannel" onchange="setUpdateChannel(this.value)">
<option value="prerelease">測試版（預設，正式版＋測試版都提示）</option>
<option value="stable">正式版（只提示正式版）</option></select>
<p class="mut">目前發布的全部是測試版：選「正式版」會查不到新版，直到有正式版發布才會提示；想收到目前的更新請選「測試版」。切換後會立即重新檢查。</p>
<div id="updateBox" class="mut">載入更新狀態中…</div>
<div class="row"><button class="ghost" id="updateCheckBtn" onclick="checkUpdate()">檢查更新</button><button id="updateApplyBtn" class="hidden" onclick="applyUpdate()">下載並更新（保留設定）</button></div>
<div id="updateMsg" class="mut" style="margin-top:6px"></div></div>
<div class="card"><h3>模型設定（① 語音轉文字／② 文字翻譯分開看）</h3><div id="engineOverview" class="mut">載入引擎總覽中…</div>
<p class="mut">改完自動儲存套用；費用與隱私：雲端會收到送出的內容並可能收費，本地服務不離開電腦。金鑰只存本機、遮罩顯示、匯出不含。</p>
<div id="setMsg" class="mut"></div>
<h3>① 語音轉文字（辨識）— 本機辨識模型需下載，雲端辨識不需下載</h3><p class="mut">這裡下載的是語音辨識模型（不是翻譯模型）：把語音轉成文字。官方字幕/聊天彈幕/搜尋/純文字/圖文不需要它。</p>
<div class="sendcard" id="selftestBox"><b>本地模型自我測試</b>
<p class="mut">用內建測試音驗辨識＋翻譯，不需麥克風、不自動下載；未設定會明示下一步。</p>
<div class="row"><button id="selftestBtn" onclick="startSelftest()">一鍵測試本地模型</button>
<button class="ghost hidden" id="selftestCancelBtn" onclick="cancelSelftest()">取消測試</button></div>
<div id="selftestResult" class="mut" role="status">尚未測試。下載好辨識模型後按上方按鈕，即可判定辨識與翻譯是否正常。</div></div>
<div id="engineGuide" class="mut">載入引擎說明中…</div>
<label>語音辨識模型推薦（依來源語言，只推薦一個、只下載一個）</label>
<select id="source_lang" onchange="loadRecommendation()"></select>
<div id="recommendBox" class="mut">載入推薦中…</div>
<div class="row"><button class="ghost" onclick="applyRecommendation()">套用這個推薦</button></div>
<label>STT 引擎</label><select id="stt_provider">
<option value="none">未設定</option><option value="faster-whisper">faster-whisper（本機多語，需 pip 安裝）</option>
<option value="breeze-asr">Breeze-ASR-25（台灣華語，聯發科，元件頁下載模型）</option>
<option value="sherpa-onnx">sherpa-onnx（原生 CPU ONNX，SenseVoice 等）</option>
<option value="whisper-cpp">whisper.cpp 執行檔（免 Python 套件）</option><option value="openai">OpenAI 相容音訊端點（本地服務/雲端）</option></select>
<label>STT 模型（base / small / whisper-1…）</label><input id="stt_model">
<div class="row">
<div><label>運算裝置</label><select id="stt_device"><option value="auto">auto（建議：faster-whisper 用 CPU int8；Breeze 有 NVIDIA 自動用 GPU）</option><option value="cpu">CPU</option><option value="cuda">CUDA GPU（需 NVIDIA）</option></select></div>
<div><label>執行緒（0＝自動）</label><input id="stt_threads" type="number" min="0" max="64" step="1"></div>
</div>
<p class="mut">執行緒填 0 用函式庫預設；電腦卡頓可試填實體核心數的一半。Breeze-ASR-25 適用台灣華語＋英文、輸出繁體，large 模型純 CPU 可能跟不上直播；日文等其他語言請用 faster-whisper。</p>
<details><summary>進階：STT 端點、whisper.cpp 路徑</summary>
<label>STT 端點（OpenAI 相容音訊服務；本地服務例 http://127.0.0.1:8000/v1）</label><input id="stt_endpoint">
<label>STT 金鑰（只存本機、遮罩顯示）</label><input id="stt_key" type="password">
<div class="row"><button class="ghost" onclick="testLocal('stt')">測試 STT 服務位址</button></div>
<div id="localSttMsg" class="mut" style="margin-top:8px"></div>
<label>whisper.cpp 執行檔路徑</label><input id="whisper_cpp_path">
<label>whisper.cpp 模型檔路徑</label><input id="whisper_model_path">
</details>
<h3>語音辨識模型目錄（不是翻譯模型；只推薦一個完全適用）</h3>
<div id="modelCatalog" class="mut">載入模型目錄中…</div>
<details><summary>進階：上下文、術語表、硬體分級、GPU 後端</summary>
<label>上下文感知翻譯（帶前幾句）</label><select id="context_enabled"><option value="1">開啟</option><option value="0">關閉</option></select>
<label>小塊合併批次翻譯</label><select id="batch_enabled"><option value="1">開啟</option><option value="0">關閉</option></select>
<label>術語表（每行一組：原文=譯文）</label><textarea id="glossary_text" rows="4" placeholder="例：推し=我推"></textarea>
<label>硬體分級</label><select id="hardware_tier"><option value="auto">自動偵測</option><option value="entry">入門</option><option value="mainstream">主流</option><option value="flagship">旗艦</option></select>
<label>GPU 後端（預設 CPU；Vulkan 需自備 whisper.cpp Vulkan 建置）</label><select id="gpu_backend"><option value="cpu">CPU（預設）</option><option value="vulkan">Vulkan（實驗，探測不到退回 CPU）</option></select>
<div id="vulkanBox" class="mut"></div>
</details>
<h3>本地模型容量（語音辨識模型，不是翻譯模型）</h3>
<div id="modelInventory" class="mut">載入容量清單中…</div>
<div class="row"><button class="ghost" onclick="loadInventory()">重新整理容量</button></div>
</div>
<div class="card"><h3>② 文字翻譯 / 視覺 / 辨識服務（OpenAI 相容，本地或雲端；雲端翻譯不需下載模型）</h3><p class="mut">雲端翻譯（含 Index-Translate 範本）只送文字、不需下載模型；本地服務（Ollama/LM Studio）才需自行下載模型。</p>
<p class="mut">先選範本自動填端點；翻譯/視覺/辨識可分開模型，模型可清單挑選或手填。</p>
<div class="cue" id="indexCard"><b>B站 AI 翻譯（Index-Translate，免費免金鑰）</b><div id="indexCardStatus" class="mut">載入狀態中…</div><p class="mut">一鍵只設定②翻譯，不改①辨識、免金鑰；文字/圖片送 Bilibili，額度無保證，失敗退回既有引擎。</p><div class="row"><button onclick="setIndexTranslate(true)">啟用 B站 AI 翻譯</button><button class="ghost" onclick="setIndexTranslate(false)">停用（退回既有引擎）</button></div><div id="indexCardMsg" class="mut" style="margin-top:6px"></div></div>
<div class="cue" id="plamoCard"><b>PLaMo 3 Translate（Preferred Networks，品質級）</b><div id="plamoCardStatus" class="mut">載入狀態中…</div>
<p class="mut">價格（2026-12-24 查證）：正式版輸入 66、輸出 275 日圓/百萬 token（含稅）；試用版至 2027-01-31 免費，之後價格未公布。</p>
<p class="mut">授權：PLaMo Community License，個人/非商用免費免登記，商用營收 ≤10 億日圓登記後免費。</p>
<p class="mut">資料：翻譯文字送 Preferred Networks（日本），失敗退回原引擎。純文字模型：只翻文字，圖片先經 OCR。</p>
<label>模型</label><select id="tpl_plamo_model"><option value="plamo-3.0-translate">plamo-3.0-translate（8B 正式版，品質級）</option>
<option value="plamo-3.0-translate-trial">plamo-3.0-translate-trial（試用版至 2027-01-31 免費）</option></select>
<label>金鑰（自己的金鑰；遮罩保存、不匯出）</label><input id="tpl_plamo_key" type="password" placeholder="填自己的 PLaMo 金鑰">
<div class="row"><button onclick="setTranslateTemplate('plamo-cloud',true)">套用 PLaMo</button>
<button class="ghost" onclick="testTranslateTemplate('plamo-cloud')">連線測試</button>
<button class="ghost" onclick="setTranslateTemplate('plamo-cloud',false)">停用（退回原引擎）</button></div>
<div id="plamoCardMsg" class="mut" style="margin-top:6px"></div></div>
<div class="cue" id="hymtCard"><b>Hy-MT3（騰訊混元，品質級）</b><div id="hymtCardStatus" class="mut">載入狀態中…</div>
<p class="mut">價格（2026-12-24 查證）：pro/plus 輸入 0.5、輸出 2 人民幣/百萬 token，lite 輸入 0.3、輸出 1.2。</p>
<p class="mut">授權：Apache-2.0 可商用；需騰訊雲帳號開通模型，台灣註冊/付款請以官方為準（不保證可註冊）。</p>
<p class="mut">資料：翻譯文字送騰訊 TokenHub，失敗退回原引擎。純文字模型：只翻文字，圖片先經 OCR。</p>
<label>節點（新加坡優先；兩站金鑰不互通）</label><select id="tpl_hymt_endpoint">
<option value="https://tokenhub-intl.tencentmaas.com/v1">新加坡（tokenhub-intl）</option>
<option value="https://tokenhub.tencentmaas.com/v1">廣州（tokenhub）</option></select>
<label>模型</label><select id="tpl_hymt_model"><option value="hy-mt3-pro">hy-mt3-pro（品質級）</option>
<option value="hy-mt3-plus">hy-mt3-plus</option><option value="hy-mt3-lite">hy-mt3-lite</option></select>
<label>金鑰（自己的金鑰；遮罩保存、不匯出）</label><input id="tpl_hymt_key" type="password" placeholder="填自己的 TokenHub 金鑰">
<div class="row"><button onclick="setTranslateTemplate('hymt-cloud',true)">套用 Hy-MT3</button>
<button class="ghost" onclick="testTranslateTemplate('hymt-cloud')">連線測試</button>
<button class="ghost" onclick="setTranslateTemplate('hymt-cloud',false)">停用（退回原引擎）</button></div>
<div id="hymtCardMsg" class="mut" style="margin-top:6px"></div></div>
<div class="cue" id="localTranslateCard"><b>本地翻譯模型目錄（PLaMo／Hy-MT3 GGUF）</b>
<div id="localTranslateCatalog" class="mut">載入目錄中…</div>
<div class="row"><button class="ghost" onclick="setTranslateTemplate('plamo-local',true)">套用 PLaMo 8B（llama.cpp）</button>
<button class="ghost" onclick="setTranslateTemplate('plamo-local-ollama',true)">套用 PLaMo 8B（Ollama）</button>
<button class="ghost" onclick="setTranslateTemplate('hymt-local',true)">套用 Hy-MT3 7B（llama.cpp）</button>
<button class="ghost" onclick="setTranslateTemplate('hymt-local-ollama',true)">套用 Hy-MT3 7B（Ollama）</button>
<button class="ghost" onclick="testCloud()">本地端點連線測試</button></div>
<div id="localTranslateMsg" class="mut" style="margin-top:6px"></div></div>
<label>供應商範本（其他供應商：Ollama/LM Studio/OpenAI 相容/OpenRouter/自訂）</label><select id="cloud_provider" onchange="applyTemplate()">
<option value="ollama">Ollama（本地，推薦先試）</option>
<option value="lmstudio">LM Studio（本地）</option>
<option value="openai">OpenAI 相容（雲端）</option>
<option value="openrouter">OpenRouter（雲端）</option>
<option value="bilibili-index">B站 AI 翻譯（Index-Translate，免費免金鑰）</option>
<option value="plamo-cloud">PLaMo 3 Translate（品質級）</option>
<option value="hymt-cloud">Hy-MT3（品質級）</option>
<option value="plamo-local">本地 PLaMo 8B（llama.cpp）</option>
<option value="plamo-local-ollama">本地 PLaMo 8B（Ollama）</option>
<option value="hymt-local">本地 Hy-MT3 7B（llama.cpp）</option>
<option value="hymt-local-ollama">本地 Hy-MT3 7B（Ollama，未實機驗證）</option>
<option value="custom">自訂 OpenAI 相容端點</option></select>
<div id="templateNote" class="mut"></div>
<label>端點</label><input id="cloud_endpoint" placeholder="http://127.0.0.1:11434/v1">
<label>翻譯模型</label><input id="cloud_translate_model" list="cloudModels" placeholder="例 qwen2.5:7b（本地）或你帳號可用的雲端模型">
<label>視覺 OCR 模型（截圖辨識；留空＝用翻譯模型，需支援圖片輸入）</label><input id="cloud_vision_model" list="cloudModels">
<label>語音辨識模型（可選，例 whisper-1；填了且 STT 未選時自動用此辨識）</label><input id="cloud_stt_model" list="cloudModels">
<datalist id="cloudModels"></datalist>
<label>金鑰（雲端才需要；只存本機、遮罩顯示）</label><input id="cloud_key" type="password">
<div class="row"><button class="ghost" onclick="fetchCloudModels()">取得模型清單</button>
<button class="ghost" onclick="testCloud()">連線測試（位址/金鑰/模型分項）</button></div>
<div id="cloudMsg" class="mut" style="margin-top:8px"></div>
<details><summary>進階：逾時、重試、溫度、串流、備援順序</summary>
<div class="row">
<div><label>逾時（秒，5–300）</label><input id="cloud_timeout" type="number" min="5" max="300" step="1"></div>
<div><label>失敗重試次數（0–5，只重試暫時性錯誤）</label><input id="cloud_retries" type="number" min="0" max="5" step="1"></div>
<div><label>溫度（0–2，翻譯建議 0.2）</label><input id="cloud_temperature" type="number" min="0" max="2" step="0.1"></div>
</div>
<label>串流回傳</label><select id="cloud_stream"><option value="0">關閉（建議，完整回傳）</option><option value="1">開啟（服務需支援 stream）</option></select>
<label>翻譯備援順序</label><select id="fallback_order">
<option value="local_first">本機/既有優先，失敗退回雲端（預設，省費用）</option>
<option value="cloud_first">雲端優先，失敗退回本機/既有</option>
<option value="local_only">只用本機/既有供應商</option>
<option value="cloud_only">只用雲端</option></select>
<p class="mut">「本機/既有」指下方既有翻譯供應商；退回時結果會明示，不會無聲切換。</p>
</details>
</div>
<div class="card"><h3>② 文字翻譯備援（既有供應商；雲端不需下載，本地服務需自行下載模型）</h3>
<label>翻譯供應商</label><select id="translate_provider">
<option value="none">未設定</option><option value="openai">OpenAI 相容 chat 端點（Ollama/LM Studio/雲端）</option>
<option value="libre">LibreTranslate</option></select>
<label>翻譯端點（例 Ollama：http://127.0.0.1:11434/v1）</label><input id="translate_endpoint">
<label>翻譯模型（例 qwen2.5:7b）</label><input id="translate_model">
<label>翻譯金鑰</label><input id="translate_key" type="password">
<div class="row"><button class="ghost" onclick="testLocal('translate')">測試本地翻譯服務位址</button></div>
<div id="localTranslateMsg" class="mut" style="margin-top:8px"></div>
<details><summary>進階：搜尋金鑰、CDP、tesseract 路徑</summary>
<label>tesseract 執行檔路徑（OCR 本機路線；留空自動偵測）</label><input id="tesseract_path" placeholder="例 C:\Program Files\Tesseract-OCR\tesseract.exe">
<label>YouTube Data API 金鑰（搜尋可選）</label><input id="youtube_key" type="password">
<label>Twitch Client ID（官方登入搜尋用；逐步引導在搜尋卡選 Twitch 後開啟）</label><input id="twitch_id">
<label>Twitch Client Secret（裝置代碼登入不需要；只有舊版 client credentials 備援才用）</label><input id="twitch_secret" type="password">
<p class="mut">Twitch 官方登入在搜尋卡完成（裝置代碼，免 Secret）：登入後搜尋走官方 Helix 全站搜尋＋分頁，
token 只存本機（Windows DPAPI 加密）、不進匯出，登出在搜尋卡。未登入時搜尋用免金鑰公開目錄（非全站搜尋）。</p>
<label>自備 CDP 端點（例 ws://127.0.0.1:9222，Lightpanda 需 WSL2/Docker 並停用 telemetry）</label><input id="cdp_endpoint">
</details>
<button style="width:100%" onclick="saveSettings()">立即儲存設定</button>
</div>
<div class="card"><h3>設定匯出 / 匯入 / 恢復預設</h3>
<p class="mut">匯出不含金鑰；匯入也不會匯入金鑰（保留本機現有金鑰），匯入後立即套用。恢復預設會清除全部設定與金鑰。</p>
<div class="row"><button class="ghost" onclick="exportSettings()">匯出設定（不含金鑰）</button>
<button class="ghost" onclick="document.getElementById('importFile').click()">匯入設定</button>
<button class="ghost" onclick="resetSettings()">恢復預設</button></div>
<input id="importFile" type="file" accept="application/json,.json" class="hidden" onchange="importSettings(this)">
<div id="ioMsg" class="mut" style="margin-top:8px"></div>
</div></section>
<section id="pairing" class="hidden"><div class="card"><h3>空間版連接（本地 Agent 字幕串流）</h3>
<p class="mut">空間版頁面輪詢本地版字幕串流：電腦抓直播翻譯、手機看字幕。</p>
<p class="mut">步驟：1) 以 <b>start.bat --lan</b> 啟動，主控台顯示區網位址與 token；2) 在本地版貼直播連結開始翻譯；3) 空間版設定填本地版區網位址（例 http://192.168.1.10:8772）與 token，開啟「本地串流字幕」輪詢。</p>
<p class="mut" id="streamApi"></p>
<label>本地串流字幕（供空間版輪詢）</label>
<select id="space_stream_enabled"><option value="1">開啟</option><option value="0">關閉</option></select>
<button class="ghost" onclick="saveStreamToggle()">儲存串流開關</button>
<label>配對碼（預留，空間伺服器無公開 API，目前不使用）</label><input id="pairing_code" readonly>
<button class="ghost" onclick="newPairing()">產生新配對碼</button>
<details><summary>聊天輪詢協定（進階）</summary><p class="mut">POST /api/extension/chat/start {url,target_lang}；GET /api/extension/chat/messages?since=N（帶 X-Lan-Token）；POST /api/extension/chat/stop {session_id}。</p></details>
<p class="mut">手機看字幕也可直接開區網網址（含 token）。token 每次啟動更新，勿外傳。</p></div></section>
</main>
<script>
const token=new URLSearchParams(location.search).get('token')||'';
const H=token?{'X-Token':token}:{};
async function api(path,opt={}){opt.headers={...(opt.headers||{}),...H,'Content-Type':'application/json'};
 const r=await fetch(path,opt);const d=await r.json().catch(()=>({}));
 if(!r.ok){const e=new Error(d.error||('HTTP '+r.status));e.data=d;throw e}return d}
let cfg={},currentUrl='';
function show(id){['home','dialog','voice','screen','components','settings','pairing'].forEach(x=>document.getElementById(x).classList.toggle('hidden',x!==id));
 window.scrollTo({top:0});if(id==='components')loadComponents();if(id==='settings'){loadInventory();loadFeatureStatus();loadUpdateStatus()}if(id==='screen'||id==='dialog'||id==='voice')loadFeatureStatus()}
function goVideo(){show('home');setTimeout(()=>document.getElementById('videoSection').scrollIntoView({behavior:'smooth',block:'start'}),50)}
function tab(t){if(t==='search')expandSearch();else collapseSearch()}
let searchCollapsed=true;
function applySearchCollapsed(){document.getElementById('paneSearch').classList.toggle('hidden',searchCollapsed);
 document.getElementById('searchCollapseBtn').textContent=searchCollapsed?'展開':'收合'}
function setSearchCollapsed(v,persist=true){searchCollapsed=!!v;applySearchCollapsed();
 if(persist)api('/api/settings',{method:'POST',body:JSON.stringify({search_collapsed:searchCollapsed})}).catch(()=>{})}
function toggleSearchCollapsed(){setSearchCollapsed(!searchCollapsed)}
function expandSearch(){setSearchCollapsed(false);
 document.getElementById('searchCard').scrollIntoView({behavior:'smooth',block:'start'})}
function collapseSearch(){setSearchCollapsed(true)}
/* v1.6.2 字幕開關（同步 Android v1.6.14）：下方控制列＋全螢幕控制列＋設定三處同步，
   偏好存設定 subtitle_visible；隱藏只藏 #subtitle，聊天管線/面板/疊加不受影響。
   本頁全螢幕（playerWrap requestFullscreen）按鈕在全螢幕元素內、可切；
   YouTube iframe 內全螢幕無法疊加（介面已明講）。 */
let subtitleVisible=true;
function applySubtitleVisible(){const label=subtitleVisible?'字幕：開':'字幕：關';
 document.getElementById('playerWrap').classList.toggle('sub-off',!subtitleVisible);
 ['subtitleToggleBtn','subtitleToggleBtn2'].forEach(id=>{const b=document.getElementById(id);
  if(b){b.textContent=label;b.setAttribute('aria-label',subtitleVisible?'隱藏翻譯字幕':'顯示翻譯字幕')}});
 const sel=document.getElementById('subtitleVisibleSel');if(sel)sel.value=subtitleVisible?'1':'0'}
function setSubtitleVisible(v,persist=true){subtitleVisible=!!v;applySubtitleVisible();
 if(persist)api('/api/settings',{method:'POST',body:JSON.stringify({subtitle_visible:subtitleVisible})}).catch(()=>{})}
function toggleSubtitleVisible(){setSubtitleVisible(!subtitleVisible);
 document.getElementById('pipeStatus').textContent=subtitleVisible?'翻譯字幕已顯示':'翻譯字幕已隱藏（聊天不受影響）'}
function collapseSearchAndShowStage(){setSearchCollapsed(true);
 setTimeout(()=>document.getElementById('playerCard').scrollIntoView({behavior:'smooth',block:'start'}),60)}
const LANGS={'zh-TW':'繁體中文','zh-CN':'簡體中文','en':'英文','ja':'日文','ko':'韓文','yue':'粵語','es':'西班牙文','fr':'法文','de':'德文','vi':'越南文','th':'泰文','id':'印尼文'};

// ---------- v1.6.19 自動檢查更新 ----------
let updateInfo=null;
function fmtBytes(n){if(!n)return '大小不明';if(n<1024)return n+' bytes';
 if(n<1024*1024)return (n/1024).toFixed(1)+' KB';return (n/1024/1024).toFixed(2)+' MB'}
function renderUpdate(u){updateInfo=u;const box=document.getElementById('updateBox');
 const banner=document.getElementById('updateBanner');
 const applyBtn=document.getElementById('updateApplyBtn');
 if(box){let html='目前版本：<b>v'+escapeHtml(u.current_version||'')+'</b>'
  +'；上次成功檢查：'+escapeHtml(u.last_success_at||'尚無紀錄');
  if(u.checking)html+='<br>正在背景檢查更新…';
  else if(u.status==='update_available'&&u.asset){
   html+='<br><span class="ok">有新版 v'+escapeHtml(u.latest_version)+' 可更新</span>'
    +'（'+escapeHtml(u.asset.name)+'，'+fmtBytes(u.asset.size)+'）';
   if(u.release_notes_summary)html+='<div class="cue" style="white-space:pre-wrap">'
    +escapeHtml(u.release_notes_summary)+'</div>';
  }else if(u.status==='unknown')html+='<br><span class="err">'+escapeHtml(u.message)+'</span>';
  else if(u.status==='up_to_date')html+='<br><span class="ok">已是最新版</span>';
  else if(u.status==='no_stable_release')html+='<br>'+escapeHtml(u.message);
  const chSel=document.getElementById('updateChannel');
  if(chSel&&u.channel)chSel.value=u.channel;
  box.innerHTML=html}
 if(applyBtn)applyBtn.classList.toggle('hidden',!(u.update_available&&u.asset));
 if(banner){if(u.update_available&&u.asset){banner.classList.remove('hidden');
   banner.innerHTML='<b>有新版 v'+escapeHtml(u.latest_version)+' 可更新</b>'
    +'（目前 v'+escapeHtml(u.current_version)+'，下載 '+fmtBytes(u.asset.size)
    +'，保留設定與金鑰） <button onclick="show(\'settings\')">到設定頁更新</button>'}
  else banner.classList.add('hidden')}}
async function loadUpdateStatus(retry=0){try{const d=await api('/api/update/status');
  renderUpdate(d.update);
  if(d.update.checking&&retry<3)setTimeout(()=>loadUpdateStatus(retry+1),3000)}
 catch(e){}}
async function checkUpdate(){const btn=document.getElementById('updateCheckBtn');
 const msg=document.getElementById('updateMsg');btn.disabled=true;
 msg.textContent='正在檢查更新…';
 try{const d=await api('/api/update/check',{method:'POST',body:'{}'});
  renderUpdate(d.update);msg.textContent=d.update.message}
 catch(e){msg.textContent='暫時查不到，稍後再試（'+e.message+'）'}
 btn.disabled=false}
async function setUpdateChannel(channel){const msg=document.getElementById('updateMsg');
 msg.textContent='切換頻道並重新檢查中…';
 try{const d=await api('/api/update/channel',{method:'POST',body:JSON.stringify({channel})});
  renderUpdate(d.update);msg.textContent=d.note}
 catch(e){msg.textContent='頻道切換失敗：'+e.message;loadUpdateStatus()}}
async function applyUpdate(){if(!updateInfo||!updateInfo.update_available)return;
 const msg=document.getElementById('updateMsg');
 if(!confirm('下載並更新到 v'+updateInfo.latest_version+'（'+fmtBytes(updateInfo.asset.size)
   +'）？\n會先備份設定與金鑰，程式關閉後自動覆蓋更新（保留設定）並重新啟動；失敗會還原備份。'))return;
 const btn=document.getElementById('updateApplyBtn');btn.disabled=true;
 msg.textContent='正在下載並驗證新版，程式即將關閉更新，請稍候…';
 try{const d=await api('/api/update/apply',{method:'POST',body:JSON.stringify({confirm:true})});
  msg.textContent=d.note;alert(d.note)}
 catch(e){msg.textContent=e.message;btn.disabled=false}}
async function init(){loadUpdateStatus();const s=await api('/api/status');cfg=s.config;
 const sel=document.getElementById('targetLang');
 const langOpts=Object.entries(LANGS).map(([k,v])=>`<option value="${k}">${v}</option>`).join('');
 sel.innerHTML=langOpts;
 sel.value=cfg.target_lang;
 const srcOpts='<option value="auto">自動偵測</option>'+langOpts;
 [['dialogLangA',cfg.dialog_lang_a||'zh-TW'],['dialogLangB',cfg.dialog_lang_b||'ja'],
  ['voiceTarget',cfg.target_lang],['screenTarget',cfg.target_lang]].forEach(([id,v])=>{
   const el=document.getElementById(id);el.innerHTML=langOpts;el.value=v});
 [['voiceSource',cfg.source_lang||'auto'],['screenSource','auto'],['source_lang',cfg.source_lang||'auto']].forEach(([id,v])=>{
   const el=document.getElementById(id);el.innerHTML=srcOpts;el.value=v});
 dialogLangChanged(false);loadRecommendation();document.getElementById('mode').value=cfg.mode;
 document.getElementById('bilingual').value=cfg.bilingual?'1':'0';
 document.getElementById('fontSize').value=cfg.font_size;document.getElementById('delay').value=cfg.delay;
 document.getElementById('position').value=cfg.position;document.getElementById('bgOpacity').value=cfg.bg_opacity;applyDisplay();
 ['stt_provider','stt_endpoint','stt_model','stt_key','whisper_cpp_path','whisper_model_path',
  'stt_device','translate_provider','translate_endpoint','translate_model','translate_key','youtube_key',
  'twitch_id','twitch_secret','cdp_endpoint','pairing_code','cloud_provider',
  'cloud_endpoint','cloud_vision_model','cloud_stt_model','cloud_key','ocr_mode','tesseract_path',
  'fallback_order','hardware_tier','gpu_backend','glossary_text'].forEach(k=>{
   const el=document.getElementById(k);if(el)el.value=cfg[k]||''});
 document.getElementById('cloud_translate_model').value=cfg.cloud_translate_model||cfg.cloud_model||'';
 document.getElementById('stt_threads').value=cfg.stt_threads??0;
 document.getElementById('cloud_timeout').value=cfg.cloud_timeout??60;
 document.getElementById('cloud_retries').value=cfg.cloud_retries??1;
 document.getElementById('cloud_temperature').value=cfg.cloud_temperature??0.2;
 document.getElementById('cloud_stream').value=cfg.cloud_stream?'1':'0';
 document.getElementById('context_enabled').value=cfg.context_enabled===false?'0':'1';
 document.getElementById('batch_enabled').value=cfg.batch_enabled===false?'0':'1';
 updateTemplateNote();
 document.getElementById('providerInfo').textContent=
  `STT：${cfg.stt_provider}（${cfg.stt_model||'-'}） · 翻譯：${cfg.translate_provider}（${cfg.translate_model||'-'}）`+
  (s.missing.length?` · 還缺：${s.missing.join('、')}`:' · 管線元件齊全');
 document.getElementById('streamApi').textContent=
  `輪詢協定：GET /api/extension/stream/subtitles?since=N（帶 X-Lan-Token）→ lines[{index,source,translated,latency_ms}]、next、running、diagnostics；POST /api/extension/stream/start {url,target_lang,source_lang} 可由空間版遠端開始`;
 document.getElementById('space_stream_enabled').value=cfg.space_stream_enabled===false?'0':'1';
 const h=await api('/api/history');
 renderSearchHistory(h.history);
 if(s.pipeline&&s.pipeline.diagnostics)document.getElementById('diag').textContent=s.pipeline.diagnostics.summary;
 if(s.features)renderFeatureStatus(s.features);
 if(s.features&&s.features.bilibili_auth)renderBiliAuth(s.features.bilibili_auth);loadBiliAuth(true);
 document.getElementById('chatMode').value=cfg.chat_translate_mode||'auto';
 document.getElementById('chatLangs').value=cfg.chat_translate_langs||'ja,en,ko';
 document.getElementById('chatOnlyTranslated').value=cfg.chat_only_translated?'1':'0';
 document.getElementById('chatFontSize').value=cfg.chat_font_size||15;
 document.getElementById('chatPanelHeight').value=String(cfg.chat_panel_height??440);
 document.getElementById('chatOverlayEnabled').value=cfg.chat_overlay_enabled?'1':'0';
 document.getElementById('chatOverlayOpacity').value=cfg.chat_overlay_opacity??0.85;
 document.getElementById('chatOverlayFontSize').value=cfg.chat_overlay_font_size||14;
 const sendSrc=document.getElementById('chatSendSource'),sendLang=document.getElementById('chatSendLang');
 sendSrc.innerHTML=langOpts;sendSrc.value=cfg.target_lang||'zh-TW';
 sendLang.innerHTML=langOpts;sendLang.value=cfg.chat_send_lang||'ja';
 applyChatUiSettings();
 setSubtitleVisible(cfg.subtitle_visible!==false,false);
 document.getElementById('refineEnabled').value=cfg.refine_enabled===false?'0':'1';
 document.getElementById('searchTranslateEnabled').value=cfg.search_translate_enabled===false?'0':'1';
 showSearchOriginal=!!cfg.search_translate_original;applySearchOriginalBtn();
 document.getElementById('chatSendTone').value=cfg.chat_send_tone||'casual';
 if(s.features&&s.features.refine)renderRefineStatus(s.features.refine.subtitle);
 biliDanmaku=cfg.bilibili_danmaku!==false;
 setSearchCollapsed(cfg.search_collapsed!==false,false);
 loadTwitchAuth();
 pollChatStatus();
 connectSSE()}
function applyDisplay(){const st=document.getElementById('subtitle');
 st.style.fontSize=(document.getElementById('fontSize').value||22)+'px';
 document.getElementById('subText').style.background=`rgba(0,0,0,${document.getElementById('bgOpacity').value||0.65})`;
 const top=document.getElementById('position').value==='top';
 st.style.top=top?'4%':'';st.style.bottom=top?'':'5%'}
async function saveDisplay(){await api('/api/settings',{method:'POST',body:JSON.stringify({
 bilingual:document.getElementById('bilingual').value==='1',
 font_size:+document.getElementById('fontSize').value,delay:+document.getElementById('delay').value,
 position:document.getElementById('position').value,bg_opacity:+document.getElementById('bgOpacity').value,target_lang:document.getElementById('targetLang').value,
 mode:document.getElementById('mode').value})});applyDisplay();alert('已儲存')}
let searchState={continuation:'',apiKey:'',clientVersion:'',query:'',seen:new Set(),results:[]};
let showSearchOriginal=false;
function renderSearchHistory(history){
 const qs=[...new Set((history||[]).filter(x=>x.kind==='search').map(x=>x.query))].slice(0,8);
 document.getElementById('searchHist').innerHTML=qs.length
  ?qs.map(q=>`<span class="histchip" onclick="searchFromHistory('${q.replace(/'/g,"\\'")}')">${escapeHtml(q)}</span>`).join('')
  :'（無）'}
function searchFromHistory(q){document.getElementById('q').value=q;doSearch()}
function searchParams(){return{query:document.getElementById('q').value.trim(),
 platform:document.getElementById('platform').value,sort:document.getElementById('sort').value,
 bili_kind:document.getElementById('biliKind').value,
 translate_results:document.getElementById('searchTranslateEnabled').value==='1',
 live_only:document.getElementById('liveOnly').value==='1'}}
async function searchTranslateChanged(){try{await api('/api/settings',{method:'POST',body:JSON.stringify(
 {search_translate_enabled:document.getElementById('searchTranslateEnabled').value==='1'})})}catch(e){}}
function applySearchOriginalBtn(){const b=document.getElementById('searchOriginalBtn');
 if(b)b.textContent=showSearchOriginal?'顯示譯文':'顯示原文'}
async function toggleSearchOriginal(){showSearchOriginal=!showSearchOriginal;applySearchOriginalBtn();
 renderAllResults();
 try{await api('/api/settings',{method:'POST',body:JSON.stringify(
  {search_translate_original:showSearchOriginal})})}catch(e){}}
function renderAllResults(){document.getElementById('results').innerHTML=
 searchState.results.map(resultHtml).join('')}
async function translateKeyword(){const q=document.getElementById('q').value.trim();
 const msg=document.getElementById('kwMsg');
 if(!q){alert('請先輸入關鍵字');return}
 document.getElementById('kwPreviewRow').classList.remove('hidden');
 msg.textContent='翻譯關鍵字中…（原關鍵字不會被修改）';
 try{const d=await api('/api/search/keyword-translate',{method:'POST',body:JSON.stringify(
   {query:q,target_lang:document.getElementById('kwTargetLang').value})});
  document.getElementById('kwPreview').value=d.translated||'';
  msg.textContent=`原關鍵字「${d.original}」→ 譯文預覽（${d.engine||'已是目標語言'}）。${d.note||''}${d.warning||''}`}
 catch(e){msg.innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>'}}
function searchWithKeywordPreview(){const v=document.getElementById('kwPreview').value.trim();
 if(!v){alert('譯文預覽是空的');return}
 document.getElementById('q').value=v;doSearch()}
function platformBoxSync(){twitchAuthBoxSync();
 const bili=document.getElementById('platform').value==='bilibili';
 document.getElementById('biliKindRow').classList.toggle('hidden',!bili);
 document.getElementById('biliSearchNote').classList.toggle('hidden',!bili);
 document.getElementById('liveOnly').classList.toggle('hidden',bili)}
function resultHtml(r){
 const biliBadge={'video':'Bilibili 影片','live':'Bilibili 直播','bangumi':'番劇','ft':'影視'}[r.kind]||'Bilibili';
 const badge=r.live?'<span class="badge">LIVE 直播中</span> '
  :(r.platform==='bilibili'?`<span class="badge" style="background:#fb7299">${biliBadge}</span> `
  :(r.platform==='youtube'?'<span class="badge" style="background:#446">影片／存檔</span> ':''));
 const pickField=(orig,tr)=>showSearchOriginal?orig:(tr||orig);
 const title=pickField(r.title,r.title_translated);
 const channel=pickField(r.channel||'',r.channel_translated);
 const desc=pickField(r.description||'',r.description_translated);
 const origLine=(!showSearchOriginal&&r.title_translated&&r.title_translated!==r.title)
  ?`<div class="mut">原文：${escapeHtml(r.title)}</div>`:'';
 const rightsBadge=(r.platform==='bilibili'&&r.kind==='video')
  ?(r.no_reprint===true?' <span class="badge" style="background:#c0392b">禁止轉載 · 嵌入不能播</span>'
    :r.no_reprint===false?' <span class="badge" style="background:#277da1">可嵌入播放</span>'
    :r.no_reprint==='unknown'?' <span class="badge" style="background:#888">轉載狀態未知（點開查證）</span>'
    :' <span class="badge" style="background:#888">轉載狀態查證中…</span>'):'';
 return `<div class="result" onclick="pick('${r.url.replace(/'/g,"")}')">
  ${r.thumbnail?`<img src="${escapeHtml(r.thumbnail)}">`:''}<div><div>${badge}${escapeHtml(title)}${rightsBadge}</div>
  ${origLine}<div class="mut">${escapeHtml(channel)}${r.meta?' · '+escapeHtml(r.meta):(r.viewers?' · '+escapeHtml(r.viewers):'')}</div>
  ${desc?`<div class="mut">${escapeHtml(desc)}</div>`:''}</div></div>`}
/* v1.6.3 Twitch 官方登入（裝置代碼，同步 Android v1.6.15）：搜尋頁未設定
   直接給逐步引導入口；token 只存本機後端，前端永遠拿不到 token。 */
let twitchAuth=null,twitchPollTimer=null;
function copyText(text,label){const done=()=>{const m=document.getElementById('twitchLoginMsg');
  if(m)m.textContent='已複製'+label+'：'+text};
 if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(text).then(done).catch(()=>prompt('複製'+label,text));
 else prompt('複製'+label,text)}
function twitchAuthBoxSync(){const tw=document.getElementById('platform').value==='twitch';
 document.getElementById('twitchAuthBox').classList.toggle('hidden',!tw);
 if(tw)loadTwitchAuth()}
function renderTwitchAuth(a){twitchAuth=a;
 if(!a){const st=document.getElementById('twitchAuthStatus');
  if(st)st.textContent='Twitch 登入狀態暫時讀不到：免金鑰公開目錄搜尋可先用；下一步：重新整理頁面，或按下方逐步引導設定官方登入。';return}
 const st=document.getElementById('twitchAuthStatus');
 st.textContent=a.logged_in?`Twitch 已登入${a.login?'（'+a.login+'）':''}：搜尋走官方 Helix 全站搜尋（只看直播可切換、可載入下一頁）。token 保存：${a.storage||'本機'}，不進設定匯出。`
  :a.configured?'Twitch 已填 Client ID、尚未登入：目前搜尋用免金鑰公開目錄（非全站搜尋）。按下方引導完成登入後可全站搜尋＋分頁。'
  :'Twitch 尚未設定官方登入：目前搜尋用免金鑰公開目錄（精確頻道/分類＋熱門與中日英韓目錄首頁，非全站搜尋）。完成逐步引導後可全站搜尋＋分頁。';
 document.getElementById('twitchLogoutBtn').classList.toggle('hidden',!a.logged_in);
 document.getElementById('twitchGuideBtn').textContent=a.logged_in?'重新設定 Twitch 登入（逐步引導）':'Twitch 官方登入設定（逐步引導）';
 if(cfg.twitch_id)document.getElementById('twitchGuideClientId').value=cfg.twitch_id}
async function loadTwitchAuth(){try{const d=await api('/api/twitch/auth/status');renderTwitchAuth(d.auth)}
 catch(e){const st=document.getElementById('twitchAuthStatus');
  if(st)st.innerHTML='<span class="err">Twitch 登入狀態讀取失敗（'+escapeHtml(e.message)+'）。</span>下一步：確認本地版程式還在執行，重新整理頁面；免金鑰公開目錄搜尋仍可先用。'}}
function openTwitchGuide(){expandSearch();document.getElementById('platform').value='twitch';twitchAuthBoxSync();
 const g=document.getElementById('twitchGuide');g.classList.remove('hidden');
 g.scrollIntoView({behavior:'smooth',block:'start'})}
async function twitchLoginStart(){const msg=document.getElementById('twitchLoginMsg');
 const cid=document.getElementById('twitchGuideClientId').value.trim();
 if(!cid){msg.innerHTML='<span class="err">先貼上 Client ID（第 2 步複製的那串英數字），再按登入。</span>';return}
 msg.textContent='向 Twitch 取得登入代碼中…';
 try{const d=await api('/api/twitch/auth/start',{method:'POST',body:JSON.stringify({client_id:cid})});
  cfg.twitch_id=cid;const el=document.getElementById('twitch_id');if(el)el.value=cid;
  msg.innerHTML=`登入代碼：<b style="font-size:1.4em;letter-spacing:2px">${escapeHtml(d.user_code)}</b><br>`+
   `已開啟 <a href="${escapeHtml(d.verification_uri)}" target="_blank" rel="noopener">twitch.tv/activate</a>，`+
   `輸入代碼授權（只要求 user:write:chat 權限）後這裡會自動完成。代碼約 ${Math.round(d.expires_in/60)} 分鐘內有效。`;
  const opened=window.open(d.verification_uri,'_blank');
  if(!opened)msg.innerHTML+='<br><span class="err">瀏覽器擋下了自動開啟的授權頁：請點上方 twitch.tv/activate 連結，輸入代碼授權。</span>';
  clearInterval(twitchPollTimer);
  twitchPollTimer=setInterval(twitchLoginPoll,Math.max(5,d.interval||5)*1000);
 }catch(e){msg.innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>'}}
async function twitchLoginPoll(){const msg=document.getElementById('twitchLoginMsg');
 try{const d=await api('/api/twitch/auth/poll',{method:'POST',body:'{}'});
  if(d.status==='done'){clearInterval(twitchPollTimer);
   msg.textContent=`Twitch 登入成功${d.login?'（'+d.login+'）':''}：現在搜尋走官方 Helix 全站搜尋，可載入下一頁。`;
   renderTwitchAuth(d.auth)}
  else if(d.status==='expired'||d.status==='error'||d.status==='idle'){
   clearInterval(twitchPollTimer);
   msg.innerHTML='<span class="err">'+escapeHtml(d.error||'登入未完成，請重新登入。')+'</span>'}
 }catch(e){/* 網路暫時失敗：下一輪再試，不中斷授權等待 */}}
async function twitchLogout(){if(!confirm('登出 Twitch？本機 token 會清除並向 Twitch 撤銷，搜尋退回免金鑰公開目錄。'))return;
 try{const d=await api('/api/twitch/auth/logout',{method:'POST',body:'{}'});
  renderTwitchAuth(d.auth);
  document.getElementById('twitchLoginMsg').textContent=d.note||'已登出。';
 }catch(e){alert(e.message)}}
async function doSearch(){const q=document.getElementById('q').value.trim();if(!q)return;
 const msg=document.getElementById('searchMsg');msg.textContent='搜尋中…（免金鑰優先）';
 searchState={continuation:'',apiKey:'',clientVersion:'',query:q,seen:new Set(),results:[]};
 try{const d=await api('/api/search',{method:'POST',body:JSON.stringify(searchParams())});
  if(d.twitch_auth)renderTwitchAuth(d.twitch_auth);
  const guideBtn=(d.guide?' <button class="ghost" onclick="openTwitchGuide()">開啟 Twitch 官方登入設定（逐步引導）</button>':'')
   +(d.fallback_url?` <a href="${escapeHtml(d.fallback_url)}" target="_blank" rel="noopener">在 Bilibili 搜尋頁開啟備援</a>`:'');
  msg.innerHTML=d.results.length?`引擎：${escapeHtml(d.engine||'')}，${d.results.length} 筆。點結果直接播放並連聊天。`
    +(d.search_translate&&d.search_translate.note?'<br>'+escapeHtml(d.search_translate.note):'')
    +(d.note?'<br>'+escapeHtml(d.note):'')+guideBtn
   :`<span class="err">${escapeHtml(d.error||'無結果')}</span><br>`+(d.attempts||[]).map(escapeHtml).join('<br>')+guideBtn;
  d.results.forEach(r=>searchState.seen.add(r.platform+':'+r.id));
  searchState.results=d.results;renderAllResults();markBiliRights(d.results);
  searchState.continuation=d.continuation||'';searchState.apiKey=d.api_key||'';
  searchState.clientVersion=d.client_version||'';
  document.getElementById('searchNextBtn').classList.toggle('hidden',!searchState.continuation);
  const h=await api('/api/history');renderSearchHistory(h.history);
 }catch(e){msg.innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>'}}
async function markBiliRights(results){
 const targets=(results||[]).filter(r=>r.platform==='bilibili'&&r.kind==='video'&&r.no_reprint===undefined);
 for(let i=0;i<targets.length;i+=5){
  const batch=targets.slice(i,i+5);
  try{const d=await api('/api/bilibili/rights',{method:'POST',body:JSON.stringify({bvids:batch.map(r=>r.id)})});
   batch.forEach(r=>{const v=(d.rights||{})[r.id];r.no_reprint=v?(v.no_reprint===null?'unknown':!!v.no_reprint):'unknown'})}
  catch(e){batch.forEach(r=>{r.no_reprint='unknown'})}
  renderAllResults()}}
async function searchNextPage(){if(!searchState.continuation)return;
 const msg=document.getElementById('searchMsg');msg.textContent='載入下一頁…';
 try{const d=await api('/api/search',{method:'POST',body:JSON.stringify(
   {...searchParams(),continuation:searchState.continuation,
    api_key:searchState.apiKey,client_version:searchState.clientVersion})});
  if(d.twitch_auth)renderTwitchAuth(d.twitch_auth);
  if(!d.results.length){msg.innerHTML='<span class="err">'+escapeHtml(d.error||'下一頁無結果')+'</span><br>'
   +(d.attempts||[]).map(escapeHtml).join('<br>')
   +(d.guide?' <button class="ghost" onclick="openTwitchGuide()">開啟 Twitch 官方登入設定（逐步引導）</button>':'');
   document.getElementById('searchNextBtn').classList.add('hidden');return}
  const fresh=d.results.filter(r=>!searchState.seen.has(r.platform+':'+r.id));
  fresh.forEach(r=>searchState.seen.add(r.platform+':'+r.id));
  searchState.results=searchState.results.concat(fresh);renderAllResults();markBiliRights(fresh);
  searchState.continuation=d.continuation||'';searchState.apiKey=d.api_key||searchState.apiKey;
  searchState.clientVersion=d.client_version||searchState.clientVersion;
  document.getElementById('searchNextBtn').classList.toggle('hidden',!searchState.continuation);
  msg.textContent=`已載入下一頁，新增 ${fresh.length} 筆。`
   +(d.search_translate&&d.search_translate.note?' '+d.search_translate.note:'');
 }catch(e){msg.innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>'}}
function escapeHtml(s){return (s||'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function pick(url){currentUrl=url;document.getElementById('url').value=url;
 loadPlayer().then(()=>{if(detectChatPlatform(url))startChat()});
 collapseSearchAndShowStage()}
let biliInfo=null,biliCues=[],biliDanmaku=true;
let biliClock={pos:0,ts:0,playing:false,timer:null};
function biliClockPos(){return biliClock.playing?biliClock.pos+(Date.now()-biliClock.ts)/1000:biliClock.pos}
function renderBiliClock(){const el=document.getElementById('biliClockMsg');if(!el)return;
 el.textContent=`計時：${biliClock.playing?'進行中':'已暫停'}（${biliClockPos().toFixed(1)} 秒）`+(biliCues.length?` · 官方字幕 ${biliCues.length} 句`:'');
 document.getElementById('biliClockBtn').textContent=biliClock.playing?'計時暫停':'計時開始'}
let biliRefineWindowStart=-1;
function biliClockTick(){renderBiliClock();if(!biliCues.length)return;
 const delay=+document.getElementById('delay').value||0;
 const t=biliClockPos()+delay;
 const idx=biliCues.findIndex(c=>t>=c.start&&t<=Math.max(c.end,c.start+1.5));
 if(idx>=0){showCue(biliCues[idx]);
  // 官方字幕雙軌精修：只送播放位置附近視窗（目前句起 20 句），不整部送出
  if(document.getElementById('refineEnabled').value==='1'
     &&Math.abs(idx-biliRefineWindowStart)>=10){
   biliRefineWindowStart=idx;
   const indexes=biliCues.slice(idx,idx+20).map(c=>c.index);
   api('/api/refine/cues',{method:'POST',body:JSON.stringify({indexes})})
    .then(d=>renderRefineStatus(d.refine)).catch(()=>{})}}}
function setBiliClock(pos,playing){biliClock.pos=Math.max(0,pos);biliClock.ts=Date.now();
 biliClock.playing=!!playing;clearInterval(biliClock.timer);
 if(biliClock.playing)biliClock.timer=setInterval(biliClockTick,250);
 biliClockTick()}
function toggleBiliClock(){setBiliClock(biliClockPos(),!biliClock.playing)}
function adjustBiliClock(d){setBiliClock(biliClockPos()+d,biliClock.playing)}
function manualBiliClock(){const sec=+document.getElementById('biliClockSec').value;
 if(isNaN(sec)||sec<0){alert('請填秒數，例如 125');return}setBiliClock(sec,biliClock.playing)}
window.addEventListener('message',e=>{try{
 if(!String(e.origin||'').includes('bilibili.com'))return;
 const d=typeof e.data==='string'?JSON.parse(e.data):e.data;
 const t=d&&(d.currentTime??d.time??(d.data&&d.data.currentTime));
 if(typeof t==='number'&&isFinite(t)&&biliInfo){setBiliClock(t,biliClock.playing);
  document.getElementById('biliClockMsg').textContent+='（收到官方播放器進度訊息已對位；此訊息不保證持續，仍可手動校正）'}
}catch(_){}});

// v1.6.14 官方開啟＋麥克風字幕：官方頁播放（開喇叭）→回本頁開始聆聽→
// 麥克風聽聲音即時字幕。實際來源瀏覽器麥克風（無系統音訊/WASAPI），
// 不要戴耳機。前端音量門檻＋停頓約0.8秒/最長約7秒切段，無聲不送出；
// 後端再量測語音秒數把關，不產生幻覺字幕。
function micSubOffer(info){return (info&&info.mic_subtitle)||null}
function micSubEntryHtml(info){const o=micSubOffer(info);
 if(!o||!o.available)return '<br><button class="ghost" style="margin-top:10px" onclick="openBiliOfficial()">在 Bilibili 開啟</button>';
 return '<br><b>替代路：官方開啟＋麥克風字幕</b><br>'+o.steps.map(escapeHtml).join('<br>')
  +'<br><span>實際來源：瀏覽器麥克風聽喇叭聲（沒有系統音訊擷取）；不要戴耳機。</span>'
  +'<br><button style="margin-top:10px" onclick="openBiliOfficial()">① 在 Bilibili 官方頁播放（開喇叭）</button>'
  +' <button class="ghost" style="margin-top:10px" onclick="scrollToMicSub()">② 回本頁開始聆聽</button>'}
let micMode='official'; // official=官方開啟(v1.6.14) / same_page=嵌入同頁(v1.6.15)
let embedPlayable=false,embedPlatform='';
function micStartLabel(){return micMode==='same_page'?'🎙 開始 AI 語音翻譯（麥克風聽喇叭）':'② 開始聆聽'}
function renderMicSubPanel(info){const panel=document.getElementById('micSubPanel');
 if(!panel)return;const o=micSubOffer(info);
 const official=!!(o&&o.available);
 const samePage=!official&&embedPlayable;
 micMode=official?'official':'same_page';
 panel.classList.toggle('hidden',!(official||samePage));
 if(!(official||samePage))return;
 document.getElementById('micSubTitle').textContent=official
  ?'官方開啟＋麥克風字幕（嵌入播不了的替代路）'
  :'AI 語音翻譯（同頁麥克風字幕，影片在本頁播放）';
 document.getElementById('micSubIntro').innerHTML=official
  ?'這支影片嵌入播不了，改這樣看字幕：<b>① 在 Bilibili 官方頁播放（開喇叭）</b> → <b>② 切回本頁按「開始聆聽」</b> → <b>③ 麥克風聽喇叭聲音即時辨識翻譯成大字幕</b>。同一台電腦分頁切換即可。只開官方頁，不繞過禁止轉載/地區/會員/付費限制。'
  :'影片在本頁播放出聲，<b>同一畫面</b>出字幕：<b>① 本頁播放並開喇叭（不要戴耳機）</b> → <b>② 按「開始 AI 語音翻譯」允許麥克風</b> → <b>③ 麥克風聽喇叭即時辨識翻譯，字幕疊在播放器上（全螢幕／放大也看得到）</b>。有官方字幕時優先用官方字幕翻譯；無官方字幕、或公開音訊管線抓不到時用這條。';
 document.getElementById('micOfficialBtn').classList.toggle('hidden',!official);
 const btn=document.getElementById('micSubBtn');
 if(!micSub)btn.textContent=micStartLabel();
 if(!micSub)micSubSetStatus(official
  ?'狀態：未開始。先到官方頁播放，再回來按開始聆聽。'
  :'狀態：未開始。先在本頁播放影片並開喇叭，再按「開始 AI 語音翻譯」。')}
function scrollToMicSub(){const panel=document.getElementById('micSubPanel');
 if(panel){panel.classList.remove('hidden');
  panel.scrollIntoView({behavior:'smooth',block:'center'})}}
function micErrorText(name){
 const table={
  NotAllowedError:'麥克風權限被拒絕：請點瀏覽器網址列旁的麥克風/權限圖示改為「允許」，再按一次開始聆聽；若是用區網 http 開啟被封鎖，請改在電腦本機（127.0.0.1）開啟本頁。',
  SecurityError:'瀏覽器因安全性封鎖麥克風（通常是區網 http）：請改在電腦本機（127.0.0.1）或 https 開啟本頁再試。',
  NotFoundError:'找不到麥克風裝置：請確認麥克風已插上/已啟用（Windows 設定→系統→音效→輸入），再按一次開始聆聽。',
  OverconstrainedError:'找不到符合條件的麥克風裝置：請確認麥克風已插上/已啟用，再按一次開始聆聽。',
  NotReadableError:'麥克風被其他程式占用或讀不到：請關閉正在用麥克風的程式（會議/錄音軟體），再按一次開始聆聽。',
  AbortError:'麥克風啟動被中斷：請再按一次開始聆聽；若一直失敗，重新整理本頁再試。',
  NotSupportedError:'這個瀏覽器不支援麥克風錄音：請改用 Edge/Chrome 在電腦本機（127.0.0.1）開啟本頁。'};
 return table[name]||('拿不到麥克風（'+(name||'未知錯誤')+'）：請允許麥克風權限、確認裝置已插上，並在電腦本機（127.0.0.1）開啟本頁再試。')}
let micSub=null; // {stream,ctx,analyser,mr,chunks,segStart,lastVoice,speaking,startedAt,queue}
function micSubSetStatus(html){document.getElementById('micSubStatus').innerHTML=html}
function micSubShowEngines(d){if(!d)return;
 document.getElementById('micSubEngines').innerHTML=
  '①辨識引擎：<b>'+escapeHtml(d.stt_engine||'尚未設定')+'</b>（'+escapeHtml(d.stt_download_label||'')+'）<br>②翻譯引擎：<b>'
  +escapeHtml(d.translate_engine||'尚未設定')+'</b>（'+escapeHtml(d.translate_download_label||'雲端翻譯不需下載模型')+'）'
  +((d.missing&&d.missing.length)?'<br><span class="err">還缺：'+escapeHtml(d.missing.join('；'))+'</span>':'')
  +'<br>實際來源：瀏覽器麥克風聽喇叭聲（沒有系統音訊/WASAPI 擷取，不假裝系統音訊）；不要戴耳機。'}
async function toggleMicSub(){if(micSub){stopMicSub();return}await startMicSub()}
async function startMicSub(){
 const btn=document.getElementById('micSubBtn');
 if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia||typeof MediaRecorder==='undefined'){
  micSubSetStatus('<span class="err">'+escapeHtml(micErrorText('NotSupportedError'))+'</span>');return}
 let stream;
 try{stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:false,noiseSuppression:false,autoGainControl:true}})}
 catch(e){micSubSetStatus('<span class="err">'+escapeHtml(micErrorText(e.name||''))+'</span>');return}
 let startInfo=null;
 try{startInfo=await api('/api/mic-subtitle/start',{method:'POST',body:'{}'})}
 catch(e){stream.getTracks().forEach(t=>t.stop());
  micSubSetStatus('<span class="err">開始聆聽失敗：'+escapeHtml(e.message)+'</span>');return}
 micSubShowEngines(startInfo);
 if(startInfo&&(!startInfo.stt_configured||!startInfo.translate_configured)){
  stream.getTracks().forEach(t=>t.stop());
  micSubSetStatus('<span class="err">還缺設定：'
   +escapeHtml((startInfo.missing||[]).join('；')||'①辨識或②翻譯尚未設定')
   +'。請到設定頁選好引擎再回來按開始（不會假裝聆聽中）。</span> '
   +'<button class="ghost" onclick="show(\'settings\')">去設定</button>');return}
 const ctx=new (window.AudioContext||window.webkitAudioContext)();
 const analyser=ctx.createAnalyser();analyser.fftSize=2048;
 ctx.createMediaStreamSource(stream).connect(analyser);
 micSub={stream,ctx,analyser,mr:null,chunks:[],segStart:0,lastVoice:0,
  speaking:false,startedAt:Date.now(),queue:Promise.resolve(),timer:null};
 btn.textContent='⏹ 停止聆聽';btn.classList.add('recording');
 micSubSetStatus('聆聽中：等待聲音…請確認影片正在播放、喇叭有開、沒戴耳機。音量條有動代表有收到聲音。');
 micSubSegment();micSub.timer=setInterval(micSubTick,100)}
function micSubSegment(){if(!micSub)return;
 micSub.chunks=[];micSub.segStart=Date.now();micSub.speaking=false;micSub.lastVoice=0;
 const mr=new MediaRecorder(micSub.stream);micSub.mr=mr;
 mr.ondataavailable=e=>{if(e.data.size)micSub&&micSub.chunks.push(e.data)};
 mr.onstop=()=>{const chunks=micSub?micSub.chunks:[];const spoke=micSub&&micSub.speaking;
  const pause=micSub&&micSub.lastVoice?Math.max(0,(Date.now()-micSub.lastVoice)/1000):null;
  if(micSub)micSubSegment();
  if(spoke&&chunks.length)micSubSend(new Blob(chunks,{type:mr.mimeType||'audio/webm'}),pause)};
 mr.start()}
function micSubTick(){if(!micSub)return;
 const buf=new Uint8Array(micSub.analyser.fftSize);
 micSub.analyser.getByteTimeDomainData(buf);
 let sum=0;for(let i=0;i<buf.length;i++){const v=(buf[i]-128)/128;sum+=v*v}
 const rms=Math.sqrt(sum/buf.length);
 document.getElementById('micLevel').style.width=Math.min(100,Math.round(rms*400))+'%';
 const now=Date.now(),segSec=(now-micSub.segStart)/1000;
 if(rms>=0.02){micSub.speaking=true;micSub.lastVoice=now;
  micSubSetStatus('聆聽中：<b>有收到聲音</b>（音量 '+(rms*100).toFixed(1)+'%），停頓約 0.8 秒後送辨識…')}
 else if(micSub.speaking&&(now-micSub.lastVoice)>=800){micSub.mr.stop()}
 else if(segSec>=7&&micSub.speaking){micSub.mr.stop()}
 else if(segSec>=7&&!micSub.speaking){micSub.mr.stop();
  micSubSetStatus('聆聽中：<b>還沒收到聲音</b>（音量條沒動，不送辨識、不產生幻覺字幕）。請確認影片正在播放、喇叭有開、沒戴耳機、麥克風沒靜音。')}}
function micSubSend(blob,pause){if(!micSub)return;
 const elapsed=(Date.now()-micSub.startedAt)/1000;
 micSub.queue=micSub.queue.then(async()=>{
  try{const b64=await blobToBase64(blob);
   const d=await api('/api/mic-subtitle/chunk',{method:'POST',body:JSON.stringify(
    {audio_base64:b64,mime:blob.type||'audio/webm',
     source_lang:'auto',
     target_lang:document.getElementById('targetLang').value||'zh-TW',
     pause_after:pause,elapsed})});
   micSubShowEngines(d);
   if(d.cues&&d.cues.length){d.cues.forEach(c=>{
     showCue({translated:c.translated_display||c.translated||'',source:c.source_display||c.source||'',index:-1});
     document.getElementById('micSubTranslated').textContent=c.translated_display||c.translated||'';
     document.getElementById('micSubSource').textContent=c.source_display||c.source||'';
     const h=document.createElement('div');h.className='cue';
     h.innerHTML='<div>'+escapeHtml(c.translated_display||c.translated||'')+'</div><div class="mut">原文：'
      +escapeHtml(c.source_display||c.source||'')+'</div>';
     const hist=document.getElementById('micSubHistory');
     hist.insertBefore(h,hist.firstChild);
     while(hist.children.length>12)hist.removeChild(hist.lastChild)});
    micSubSetStatus('聆聽中：已出字幕（辨識有回字）。繼續播放即可，停頓約 0.8 秒出下一句。')}
   else if(d.skipped_silence){micSubSetStatus('聆聽中：'+escapeHtml(d.note||'這一塊沒有足夠聲音，已略過不送辨識。'))}
   else if(d.partial){document.getElementById('micSubSource').textContent=d.partial;
    micSubSetStatus('聆聽中：已辨識原文、等待斷句定稿…'+escapeHtml(d.note||''))}
   else micSubSetStatus('聆聽中：'+escapeHtml(d.note||'這一塊辨識沒有回字，繼續播放即可。'));
   if(d.warning)micSubSetStatus(document.getElementById('micSubStatus').innerHTML+' '+escapeHtml(d.warning));
  }catch(e){micSubSetStatus(errHtml(e)
    +'<br>（聆聽繼續中，下一塊會再試；若一直失敗請檢查設定頁引擎）')}})}
function stopMicSub(){if(!micSub)return;
 clearInterval(micSub.timer);
 try{if(micSub.mr&&micSub.mr.state!=='inactive')micSub.mr.stop()}catch(e){}
 micSub.stream.getTracks().forEach(t=>t.stop());
 try{micSub.ctx.close()}catch(e){}
 micSub=null;
 document.getElementById('micLevel').style.width='0%';
 const btn=document.getElementById('micSubBtn');
 btn.textContent=micStartLabel();btn.classList.remove('recording');
 micSubSetStatus('已停止聆聽。字幕保留在上方；再按開始聆聽可繼續。');
 api('/api/mic-subtitle/stop',{method:'POST',body:'{}'}).catch(()=>{})}
function renderBiliBar(info){biliInfo=info;const bar=document.getElementById('biliBar');
 bar.classList.toggle('hidden',!info);if(!info){renderMicSubPanel(null);return}
 document.getElementById('danmakuBtn').textContent='彈幕：'+(biliDanmaku?'開':'關');
 const ps=document.getElementById('biliPageSel');
 ps.innerHTML=(info.pages||[]).map(pg=>`<option value="${pg.p}">P${pg.p}${pg.part?' · '+escapeHtml(pg.part):''}</option>`).join('')
  ||'<option value="1">P1</option>';
 ps.value=String(info.p||1);ps.disabled=(info.pages||[]).length<2;
 const es=document.getElementById('biliEpSel');
 es.innerHTML=(info.episodes||[]).map(ep=>`<option value="${ep.episode_id}">${escapeHtml(ep.title||('ep'+ep.episode_id))}${ep.badge?'（'+escapeHtml(ep.badge)+'）':''}</option>`).join('')
  ||'<option value="">（無集數）</option>';
 if(info.episode_id)es.value=String(info.episode_id);
 es.disabled=(info.episodes||[]).length<2;
 document.getElementById('biliLoginNote').textContent=info.login_note||'';
 const pb=info.playback||{};const pm=document.getElementById('biliPlaybackMsg');
 if(pm)pm.innerHTML=pb.level==='blocked'
  ?'<span class="err">'+escapeHtml(pb.message||'')+'</span> 下一步：'+escapeHtml(pb.next_step||'')
  :pb.level==='warn'?escapeHtml(pb.message||'')+' 下一步：'+escapeHtml(pb.next_step||''):'';
 renderMicSubPanel(info);renderBiliClock();loadBiliAuth(true)}
function openBiliOfficial(){const u=(biliInfo&&(biliInfo.open_url||biliInfo.canonical_url))||currentUrl
  ||document.getElementById('url').value.trim();
 if(!u){alert('還沒有載入 Bilibili 影片：請先在上方貼上 Bilibili 連結並載入，或搜尋點選影片，再按官方開啟。');
  document.getElementById('url').focus();
  document.getElementById('videoSection').scrollIntoView({behavior:'smooth',block:'start'});return}
 const opened=window.open(u,'_blank','noopener');
 if(!opened)alert('瀏覽器擋下了新分頁：請允許本站彈出視窗，或複製連結到 Bilibili 官方頁開啟：'+u)}
async function reloadBiliEmbed(extra={}){if(!biliInfo)return;
 const url=extra.url||biliInfo.canonical_url;
 const d=await api('/api/embed',{method:'POST',body:JSON.stringify(
  {url,p:extra.p||biliInfo.p,danmaku:biliDanmaku,t:Math.floor(biliClockPos())})});
 const pb=(d.bilibili&&d.bilibili.playback)||{};
 embedPlatform='bilibili';embedPlayable=!(pb.level==='blocked'||!d.embed);
 document.getElementById('player').innerHTML=(pb.level==='blocked'||!d.embed)
  ?'<div class="mut" style="padding:20px"><span class="err">'+escapeHtml(pb.message||'此影片無法播放。')+'</span><br>下一步：'+escapeHtml(pb.next_step||'')+micSubEntryHtml(d.bilibili)+'</div>'
  :`<iframe id="biliPlayerFrame" src="${d.embed}" allow="autoplay;encrypted-media" referrerpolicy="strict-origin-when-cross-origin"></iframe>`;
 document.getElementById('embedNote').textContent=d.embed_note||'';
 currentUrl=d.bilibili.canonical_url;document.getElementById('url').value=currentUrl;
 renderBiliBar(d.bilibili)}
async function toggleDanmaku(){biliDanmaku=!biliDanmaku;
 api('/api/settings',{method:'POST',body:JSON.stringify({bilibili_danmaku:biliDanmaku})}).catch(()=>{});
 document.getElementById('danmakuBtn').textContent='彈幕：'+(biliDanmaku?'開':'關');
 try{await reloadBiliEmbed();
  document.getElementById('biliSubMsg').textContent='彈幕已'+(biliDanmaku?'開啟':'關閉')+'（播放器已以目前計時位置重新載入；若播放器進度不同，請用計時校正對位）'}
 catch(e){alert(e.message)}}
async function biliPageChanged(){const p=+document.getElementById('biliPageSel').value||1;
 biliCues=[];setBiliClock(0,false);
 document.getElementById('biliSubMsg').textContent='已切換分 P：字幕已清空，請重新載入官方字幕或開始音訊辨識，並重新計時對位。';
 try{await reloadBiliEmbed({p});loadPlan(currentUrl)}catch(e){alert(e.message)}}
async function biliEpChanged(){const ep=document.getElementById('biliEpSel').value;if(!ep)return;
 biliCues=[];setBiliClock(0,false);
 document.getElementById('biliSubMsg').textContent='已切換集數：字幕已清空，請重新載入官方字幕或開始音訊辨識，並重新計時對位。';
 try{await reloadBiliEmbed({url:'https://www.bilibili.com/bangumi/play/ep'+ep});loadPlan(currentUrl)}catch(e){alert(e.message)}}
async function loadBiliSubtitles(){if(!biliInfo)return;
 if(biliInfo.playback&&biliInfo.playback.level==='blocked'){document.getElementById('biliSubMsg').textContent='無法播放，已停止字幕管線：'+biliInfo.playback.message+' 下一步：'+biliInfo.playback.next_step;return}
 const msg=document.getElementById('biliSubMsg');msg.textContent='查詢官方 CC/AI 字幕軌中…';
 try{const d=await api('/api/bilibili/subtitles',{method:'POST',body:JSON.stringify(
   {url:biliInfo.canonical_url,p:biliInfo.p})});
  msg.textContent=d.note||'';
  if(d.cues&&d.cues.length){biliCues=d.cues;biliRefineWindowStart=-1;
   document.getElementById('transcript').innerHTML='';d.cues.forEach(addCue);
   msg.textContent+=(d.engine?' 引擎：'+d.engine+'。':'')+' 播放後按「計時開始」同步；雙語/隱藏/延遲校正沿用字幕顯示設定。';
   renderBiliClock()}
  else biliCues=[];
 }catch(e){msg.innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>'}}
async function loadPlayer(){const url=document.getElementById('url').value.trim()||currentUrl;currentUrl=url;
 let d;try{d=await api('/api/embed',{method:'POST',body:JSON.stringify({url,danmaku:biliDanmaku})})}
 catch(e){document.getElementById('embedNote').innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>';return}
 const p=document.getElementById('player');
 document.getElementById('embedNote').textContent=d.embed_note||'';
 if(d.platform==='bilibili'&&d.bilibili){biliCues=[];setBiliClock(d.bilibili.t||0,false);
  currentUrl=d.bilibili.canonical_url;document.getElementById('url').value=currentUrl;
  const pb=d.bilibili.playback||{};
  embedPlatform='bilibili';embedPlayable=!(pb.level==='blocked'||!d.embed);
  if(pb.level==='blocked'||!d.embed){
   p.innerHTML='<div class="mut" style="padding:20px"><span class="err">'+escapeHtml(pb.message||'此影片無法播放。')+'</span><br>下一步：'+escapeHtml(pb.next_step||'換一支影片，或在 Bilibili 開啟確認。')+micSubEntryHtml(d.bilibili)+'</div>';
   renderBiliBar(d.bilibili);
   document.getElementById('biliSubMsg').textContent='播放狀態異常，已停止載入播放器與字幕管線，不會產生幻覺字幕。';
   document.getElementById('pipeStatus').textContent='狀態：無法播放（'+(pb.category||'blocked')+'），字幕管線未啟動。下一步：'+(pb.next_step||'');
  }else{
   p.innerHTML=`<iframe id="biliPlayerFrame" src="${d.embed}" allow="autoplay;encrypted-media" referrerpolicy="strict-origin-when-cross-origin"></iframe>`;
   renderBiliBar(d.bilibili);
   document.getElementById('biliSubMsg').textContent=(d.bilibili.title?'「'+d.bilibili.title+'」':'')+'官方播放器已載入。下一步：載入官方字幕翻譯，或按開始翻譯走公開音訊辨識。'}}
 else{embedPlatform=d.platform||'';embedPlayable=!!d.embed||d.platform==='hls';
  renderBiliBar(null);renderMicSubPanel(null);
  if(d.embed){p.innerHTML=`<iframe id="ytPlayerFrame" src="${d.embed}" allow="autoplay;encrypted-media" referrerpolicy="strict-origin-when-cross-origin"></iframe>`;
   setupYtPlayer()}
  else if(d.platform==='hls'){p.innerHTML='<video id="hlsv" controls controlslist="nofullscreen" autoplay playsinline></video>';
   const v=document.getElementById('hlsv');
   if(window.Hls&&Hls.isSupported()){const h=new Hls();h.loadSource(url);h.attachMedia(v)}
   else v.src=url}
  else p.innerHTML='<div class="mut" style="padding:20px">此平台無法嵌入播放，但仍可按開始翻譯，字幕會顯示在下方。</div>'}
 loadPlan(url);updateChatHint(url);collapseSearchAndShowStage();refreshPlaybackPanel()}
async function loadPlan(url){const box=document.getElementById('planBox');
 box.textContent='自動檢查官方字幕軌與可用來源中…';
 try{const d=await api('/api/video/plan',{method:'POST',body:JSON.stringify({url})});
  box.innerHTML='<b>'+escapeHtml(d.plain_status)+'</b>'+
   (d.engines?'<br>'+escapeHtml(d.engines.stt.stage)+'：'+escapeHtml(d.engines.stt.engine)+'（'+escapeHtml(d.engines.stt.download_label)+'）<br>'+escapeHtml(d.engines.translate.stage)+'：'+escapeHtml(d.engines.translate.engine)+'（'+escapeHtml(d.engines.translate.download_label)+'）':'')+
   (d.options&&d.options.length?'<br>三選一：'+d.options.map(o=>escapeHtml(o.label)+'（'+escapeHtml(o.next_step)+'）').join('；')+
    '<br><button class="ghost" onclick="show(\'settings\')">下載本地辨識模型／設定雲端辨識</button> <button class="ghost" onclick="show(\'components\')">元件頁下載辨識模型</button> <span>或只看官方字幕與聊天（不啟動音訊辨識）</span>':'')+
   (d.missing&&d.missing.length?'<br><span class="err">還缺：'+escapeHtml(d.missing.join('、'))+'</span>':'')}
 catch(e){box.innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>；下一步：確認連結後重試，或展開其他方式。'}}
async function uploadSubtitles(){const f=document.getElementById('subFile').files[0];
 const msg=document.getElementById('subFileMsg');if(!f){msg.textContent='請先選 SRT/VTT 檔。';return}
 msg.textContent='批次翻譯字幕檔中…';
 try{const text=await f.text();
  const d=await api('/api/subtitles/translate',{method:'POST',body:JSON.stringify({text})});
  document.getElementById('transcript').innerHTML='';d.cues.forEach(addCue);
  msg.textContent='完成：已翻譯 '+d.count+' 句，逐字稿在下方可匯出。';
  if(document.getElementById('refineEnabled').value==='1'){
   const indexes=d.cues.slice(0,30).map(c=>c.index);
   api('/api/refine/cues',{method:'POST',body:JSON.stringify({indexes})})
    .then(r=>{renderRefineStatus(r.refine);
     if(r.submitted)msg.textContent+=' 前 '+r.submitted+' 句已送精修，精修後逐字稿對應句會替換（快速譯文保留）。'})
    .catch(()=>{})}}
 catch(e){msg.innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>'}}
async function downloadSherpa(id){
 if(!confirm('將從官方 sherpa-onnx asr-models 下載 SenseVoice int8（約 239 MB）到 models/sherpa/，確定？'))return;
 try{await api('/api/models/sherpa/download',{method:'POST',body:JSON.stringify({id})});
  const timer=setInterval(async()=>{const d=await api('/api/models/sherpa/status');
   document.getElementById('modelCatalog').textContent=d.download.error||d.download.message;
   if(!d.download.running){clearInterval(timer);init()}},1000)}
 catch(e){alert(e.message)}}
async function startTranslate(){const url=document.getElementById('url').value.trim()||currentUrl;
 if(!url){alert('請先搜尋點選直播，或貼上連結');return}
 if(biliInfo&&biliInfo.playback&&biliInfo.playback.level==='blocked'){
  document.getElementById('pipeStatus').textContent='狀態：無法播放，字幕管線未啟動。'+biliInfo.playback.message+' 下一步：'+biliInfo.playback.next_step;return}
 if(biliInfo&&biliCues.length){setBiliClock(biliClockPos(),true);
  document.getElementById('pipeStatus').textContent='狀態：官方字幕計時同步中（暫停/seek 後請用計時校正重新對位）';return}
 await saveDisplaySilent();
 try{const d=await api('/api/session/start',{method:'POST',body:JSON.stringify({url})});
  document.getElementById('pipeStatus').textContent='狀態：'+d.status+'（無官方字幕時走公開音訊辨識；抓不到或沒聲音時，改用下方同頁 AI 語音翻譯）'}
 catch(e){document.getElementById('pipeStatus').innerHTML='<span class="err">開始翻譯失敗：'+escapeHtml(e.message)+'</span> 下一步：確認①辨識②翻譯與 yt-dlp/ffmpeg 元件（設定/元件頁），或改用下方「AI 語音翻譯（同頁麥克風字幕）」——本頁播放開喇叭、麥克風聽聲音出字幕。';
  renderMicSubPanel(biliInfo);scrollToMicSub()}}
async function saveDisplaySilent(){try{await api('/api/settings',{method:'POST',body:JSON.stringify({
 target_lang:document.getElementById('targetLang').value,mode:document.getElementById('mode').value})})}catch(e){}}
async function stopTranslate(){await api('/api/session/stop',{method:'POST',body:'{}'})}
async function refineSettingsChanged(){const on=document.getElementById('refineEnabled').value==='1';
 try{const d=await api('/api/settings',{method:'POST',body:JSON.stringify({refine_enabled:on})});
  if(d.features&&d.features.refine)renderRefineStatus(d.features.refine.subtitle)}catch(e){alert(e.message)}}
function renderRefineStatus(r){if(!r)return;const el=document.getElementById('refineStatus');if(!el)return;
 const st=r.stats||{};
 el.textContent=`雙軌精修：${r.available?'開啟（'+(r.engine||'Index-Translate')+'，批次 '+r.batch_size+' 句/'+r.flush_seconds+' 秒）':'未送出'}。${r.reason||''}`
  +` 已精修 ${st.refined||0} 句、保留快速 ${st.kept_fast||0} 句、佇列 ${r.pending||0}`
  +(r.last_latency_ms?`、最近批次 ${r.last_latency_ms}ms`:'')
  +(st.degraded?`、已降載 ${st.degraded} 次`:'')}
function connectSSE(){const es=new EventSource('/api/events'+(token?'?token='+token:''));
 es.onmessage=e=>{const d=JSON.parse(e.data);
  if(d.diagnostics){document.getElementById('diag').textContent=d.diagnostics.summary;
   if(d.diagnostics.refine)renderRefineStatus(d.diagnostics.refine)}
  if(d.type==='status')document.getElementById('pipeStatus').textContent='狀態：'+d.status;
  if(d.type==='error')document.getElementById('pipeStatus').innerHTML='<span class="err">錯誤：'+escapeHtml(d.error)+'</span>';
  if(d.type==='partial'){pendingCue=null;clearTimeout(pendingCueTimer);document.getElementById('subText').textContent=d.text}
  if(d.type==='cue'){document.getElementById('pipeStatus').textContent='狀態：翻譯中 · 延遲約 '+(d.cue.latency||'-')+' 秒';
   const delay=(+document.getElementById('delay').value||0)*1000;
   setTimeout(()=>showCue(d.cue),Math.max(0,delay));addCue(d.cue)}
  if(d.type==='cue_update'){updateCue(d.cue);
   if(currentCueIndex===d.cue.index)showCue(d.cue)}}}
let currentCueIndex=-1;
function refineTag(c){return c.refine_status==='refined'
 ?` <span class="langtag">精修</span>`:c.refine_status==='pending'
 ?` <span class="langtag">精修中…</span>`:''}
let lastCueShownAt=0,pendingCue=null,pendingCueTimer=null;
function showCue(c){const now=Date.now();const wait=1200-(now-lastCueShownAt);
 if(wait>0&&lastCueShownAt){pendingCue=c;clearTimeout(pendingCueTimer);
  pendingCueTimer=setTimeout(()=>{if(pendingCue){const p=pendingCue;pendingCue=null;showCueNow(p)}},wait);return}
 showCueNow(c)}
function showCueNow(c){currentCueIndex=c.index;lastCueShownAt=Date.now();
 const bi=document.getElementById('bilingual').value==='1';
 const src=c.source_display||c.source||'';
 document.getElementById('subText').innerHTML=escapeHtml(c.translated||src)+refineTag(c)+
  (bi&&c.translated&&src!==c.translated?`<span class="src">${escapeHtml(src)}</span>`:'')}
function cueHtml(c){const fast=(c.refine_status==='refined'&&(c.fast_translated_full||c.fast_translated)&&(c.fast_translated_full||c.fast_translated)!==(c.translated_full||c.translated))
  ?`<div class="mut">快速譯文：${escapeHtml(c.fast_translated_full||c.fast_translated)}</div>`:'';
 const engine=c.refine_engine?` · ${escapeHtml(c.refine_engine)}`
  :c.refine_status==='pending'?' · 精修中（快速譯文先顯示）'
  :c.refine_status==='kept_fast'?' · 保留快速譯文':'';
 return `<div class="t">${c.start.toFixed(0)}s · 延遲約 ${c.latency||'-'}s${engine}${c.segment_reason?' · 斷句：'+escapeHtml(c.segment_reason):''}</div>
 <div>${escapeHtml(c.translated_full||c.translated||'')}${refineTag(c)}</div>${fast}<div class="mut">原文：${escapeHtml(c.source||'')}</div>`}
function addCue(c){let el=document.getElementById('cue-'+c.index);
 if(!el){el=document.createElement('div');el.className='cue';el.id='cue-'+c.index;
  document.getElementById('transcript').appendChild(el)}
 el.innerHTML=cueHtml(c)}
function updateCue(c){addCue(c);
 const bi=biliCues.findIndex(x=>x.index===c.index);
 if(bi>=0)biliCues[bi]=c}
async function exportSubs(fmt){const r=await fetch('/api/export?format='+fmt,{headers:H});
 const blob=await r.blob();const a=document.createElement('a');
 a.href=URL.createObjectURL(blob);a.download='subtitles.'+fmt;a.click()}
async function bridgeExport(){const d=await api('/api/bridge/export');
 const blob=new Blob([JSON.stringify(d,null,2)],{type:'application/json'});
 const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='bridge-transcript.json';a.click()}
async function bridgeImport(){try{const d=JSON.parse(document.getElementById('bridgeIn').value);
 const r=await api('/api/bridge/import',{method:'POST',body:JSON.stringify(d)});
 alert('已匯入 '+r.updated+' 句譯文')}catch(e){alert('匯入失敗：'+e.message)}}
async function loadComponents(){const c=await api('/api/components');
 const row=(n,v,extra='')=>`<div class="cue"><b>${n}</b>：${v.found?'<span class="ok">已就緒</span>':'<span class="err">未安裝</span>'}
  <span class="mut">${escapeHtml(v.version||v.path||'')} ${extra}</span></div>`;
 document.getElementById('compList').innerHTML=
  row('yt-dlp（串流擷取元件：搜尋/抓公開音訊，不是翻譯模型）',c.yt_dlp)+row('ffmpeg（串流擷取元件：音訊切塊，不是翻譯模型）',c.ffmpeg,escapeHtml((c.ffmpeg&&c.ffmpeg.notice)||''))+
  row('Edge/Chrome（無頭搜尋備援）',c.browser,c.browser.name||'')+
  row('faster-whisper（① 語音辨識引擎，模型需下載）',c.faster_whisper)+row('whisper.cpp（① 語音辨識引擎）',c.whisper_cpp)+
  row('tesseract OCR（OCR 語言包：截圖文字辨識，不是翻譯模型）',c.tesseract||{found:false},c.tesseract?('語言包：'+c.tesseract.packs_label):'')+
  `<div class="mut">STT 供應商：${c.stt_provider} · 翻譯供應商：${c.translate_provider} · 自備 CDP：${c.cdp_endpoint||'未設定'}</div>`;
 const b=c.breeze||{};
 document.getElementById('breezeInfo').innerHTML=
  `狀態：${b.downloaded?'<span class="ok">已下載</span>':'<span class="err">未下載</span>'} · ${escapeHtml(b.model_label||'')}（語音辨識模型，不是翻譯模型；${escapeHtml(b.size_label||'')}；用途台灣華語辨識）<br>`+
  `原始模型：${escapeHtml(b.upstream||'')}（聯發科研究院，${escapeHtml(b.license||'')}）· CT2 轉換版來源：Hugging Face ${escapeHtml(b.repo||'')}<br>`+
  `${escapeHtml(b.note||'')}<br>存放：${escapeHtml(b.path||'')}`;
 if(b.download&&(b.download.running||b.download.error||b.download.message)){
  document.getElementById('breezeMsg').textContent=b.download.error||b.download.message;
  const bp=document.getElementById('breezeProg');bp.classList.remove('hidden');bp.value=b.download.progress||0}}
async function downloadComp(tool){const msg=tool==='ffmpeg'?'將從 FFmpeg-Builds 下載 ffmpeg LGPL 建置（約 79 MB，LGPL-3.0-or-later）到 tools/，授權檔會保留為 tools/ffmpeg-LICENSE.txt；若已有舊版將覆蓋執行檔，確定？':'將從官方來源下載 '+tool+' 到 tools/ 資料夾，確定？';if(!confirm(msg))return;
 await api('/api/components/download',{method:'POST',body:JSON.stringify({tool})});
 const prog=document.getElementById('dlProg');prog.classList.remove('hidden');
 const timer=setInterval(async()=>{const s=await api('/api/components/download/status');
  prog.value=s.progress;document.getElementById('dlMsg').textContent=s.error||s.message;
  if(!s.running){clearInterval(timer);loadComponents()}},800)}
async function downloadBreeze(){if(!confirm('將從 Hugging Face shdennlin/breeze-asr-25-ct2 下載 Breeze-ASR-25 模型（約 1.5 GB，Apache-2.0）到 models/ 資料夾，下載後自動設為 STT 供應商。確定？'))return;
 try{await api('/api/models/breeze/download',{method:'POST',body:'{}'})}catch(e){alert(e.message);return}
 const prog=document.getElementById('breezeProg');prog.classList.remove('hidden');
 const timer=setInterval(async()=>{const s=await api('/api/models/breeze/status');
  prog.value=s.download.progress;document.getElementById('breezeMsg').textContent=s.download.error||s.download.message;
  if(!s.download.running){clearInterval(timer);loadComponents();init()}},1000)}
async function applyBreeze(){try{await api('/api/models/breeze/apply',{method:'POST',body:'{}'});
 alert('已套用 Breeze-ASR-25 為 STT 供應商');init()}catch(e){alert(e.message)}}
async function deleteBreeze(){if(!confirm('刪除已下載的 Breeze-ASR-25 模型（約 1.5 GB）？'))return;
 try{await api('/api/models/breeze/delete',{method:'POST',body:'{}'});loadComponents()}catch(e){alert(e.message)}}
const SETTING_FIELDS=['stt_provider','stt_endpoint','stt_model','stt_key','whisper_cpp_path','whisper_model_path',
 'stt_device','translate_provider','translate_endpoint','translate_model','translate_key','youtube_key',
 'twitch_id','twitch_secret','cdp_endpoint','cloud_provider','cloud_endpoint','cloud_translate_model',
 'cloud_vision_model','cloud_stt_model','cloud_key','ocr_mode','tesseract_path','fallback_order','hardware_tier','gpu_backend','glossary_text'];
function collectSettings(){const body={};
 SETTING_FIELDS.forEach(k=>{const el=document.getElementById(k);if(el)body[k]=el.value});
 body.cloud_model=body.cloud_translate_model||'';
 body.stt_threads=+document.getElementById('stt_threads').value||0;
 body.cloud_timeout=+document.getElementById('cloud_timeout').value||60;
 body.cloud_retries=+document.getElementById('cloud_retries').value||0;
 body.cloud_temperature=+document.getElementById('cloud_temperature').value||0;
 body.cloud_stream=document.getElementById('cloud_stream').value==='1';
 body.context_enabled=document.getElementById('context_enabled').value==='1';
 body.batch_enabled=document.getElementById('batch_enabled').value==='1';
 body.source_lang=document.getElementById('source_lang').value;
 body.dialog_lang_a=document.getElementById('dialogLangA').value;
 body.dialog_lang_b=document.getElementById('dialogLangB').value;
 return body}
let autoSaveTimer=null;
async function saveSettings(auto=false){const msg=document.getElementById('setMsg');
 try{const d=await api('/api/settings',{method:'POST',body:JSON.stringify(collectSettings())});
  cfg=d.config;
  msg.innerHTML='<span class="'+(d.verified===false?'err':'ok')+'">已'+(auto?'自動':'')+'套用'
   +(d.verified?'並讀回驗證':'（⚠ 讀回不一致：'+escapeHtml((d.verify_bad||[]).join('、'))+'）')
   +'（'+new Date().toLocaleTimeString()+'，金鑰只存本機）</span>'+(d.missing&&d.missing.length?' 還缺：'+escapeHtml(d.missing.join('、')):'');
  if(d.features)renderFeatureStatus(d.features);
  document.getElementById('providerInfo').textContent=
   `STT：${cfg.stt_provider}（${cfg.stt_model||'-'}） · 翻譯備援：${d.features?d.features.translate.fallback_label:''}`+
   (d.missing&&d.missing.length?` · 還缺：${d.missing.join('、')}`:' · 管線元件齊全');
 }catch(e){msg.innerHTML='<span class="err">儲存失敗：'+escapeHtml(e.message)+'</span>'}}
// 變更自動套用：設定區欄位改完（離開輸入框）自動儲存，不打斷正在輸入的欄位
document.addEventListener('change',e=>{
 if(e.target.closest&&e.target.closest('#settings')&&e.target.id!=='importFile'&&e.target.id!=='source_lang'&&e.target.id!=='cloud_provider'&&!(e.target.id||'').startsWith('tpl_')){
  clearTimeout(autoSaveTimer);autoSaveTimer=setTimeout(()=>saveSettings(true),400)}});
async function exportSettings(){const d=await api('/api/settings/export');
 const blob=new Blob([JSON.stringify(d,null,2)],{type:'application/json'});
 const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='settings-export.json';a.click();
 document.getElementById('ioMsg').textContent='已匯出設定（不含金鑰）。'}
async function importSettings(input){const f=input.files[0];input.value='';if(!f)return;
 const msg=document.getElementById('ioMsg');
 try{const data=JSON.parse(await f.text());
  const d=await api('/api/settings/import',{method:'POST',body:JSON.stringify({settings:data})});
  msg.innerHTML='<span class="ok">'+escapeHtml(d.note)+'</span>';await init();loadInventory()}
 catch(e){msg.innerHTML='<span class="err">匯入失敗：'+escapeHtml(e.message)+'</span>'}}
async function resetSettings(){
 if(!confirm('恢復預設會清除全部設定與金鑰，確定？'))return;
 const msg=document.getElementById('ioMsg');
 try{const d=await api('/api/settings/reset',{method:'POST',body:JSON.stringify({confirm:true})});
  msg.innerHTML='<span class="ok">'+escapeHtml(d.note)+'</span>';await init();loadInventory()}
 catch(e){msg.innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>'}}
function checksHtml(checks){if(!checks)return'';
 const icon=v=>v===true?'<span class="ok">✓</span>':v===false?'<span class="err">✗</span>':'<span>？</span>';
 let h=`<br>${icon(checks.endpoint.ok)} 位址：${escapeHtml(checks.endpoint.detail)}`+
  `<br>${icon(checks.key.ok)} 金鑰：${escapeHtml(checks.key.detail)}`;
 const labels={translate:'翻譯模型',vision:'視覺模型',stt:'辨識模型',model:'模型'};
 Object.entries(checks.models||{}).forEach(([k,m])=>{
  h+=`<br>${icon(m.found)} ${labels[k]||k}：${escapeHtml(m.detail)}`});
 return h}
let providerTemplates=null;
function updateTemplateNote(){const el=document.getElementById('templateNote');if(!el)return;
 const t=providerTemplates&&providerTemplates[document.getElementById('cloud_provider').value];
 el.textContent=t?t.note:''}
function syncCloudFields(c){['cloud_provider','cloud_endpoint','cloud_translate_model',
 'cloud_vision_model','cloud_stt_model','fallback_order','cloud_key'].forEach(k=>{
  const el=document.getElementById(k);if(el)el.value=c[k]||''});updateTemplateNote()}
async function setIndexTranslate(enabled,fromVideo=false){
 const msg=document.getElementById(fromVideo?'engineBarMsg':'indexCardMsg');
 if(msg)msg.textContent=enabled?'啟用中（寫入並讀回驗證）…':'停用中…';
 try{const d=await api('/api/cloud/index-translate',{method:'POST',
   body:JSON.stringify({enabled})});
  cfg=d.config;syncCloudFields(cfg);
  if(d.features)renderFeatureStatus(d.features);
  const note=(d.verified?'✓ 已寫入並讀回驗證：':'⚠ 寫入後讀回不一致：')+d.note;
  if(msg)msg.innerHTML='<span class="'+(d.verified?'ok':'err')+'">'+escapeHtml(note)+'</span>';
  const cm=document.getElementById('cloudMsg');
  if(cm)cm.innerHTML='<span class="'+(d.verified?'ok':'err')+'">'+escapeHtml(note)+'</span>';
 }catch(e){if(msg)msg.innerHTML='<span class="err">'
   +(enabled?'啟用':'停用')+'失敗：'+escapeHtml(e.message)+'（設定未變更）</span>'}}
function toggleIndexFromVideo(){
 const active=featureStatus&&featureStatus.cloud&&featureStatus.cloud.index_active;
 setIndexTranslate(!active,true)}
async function applyTemplate(){const id=document.getElementById('cloud_provider').value;
 const msg=document.getElementById('cloudMsg');
 msg.textContent='套用範本中（寫入並讀回驗證）…';
 try{const d=await api('/api/cloud/template',{method:'POST',
   body:JSON.stringify({template_id:id})});
  cfg=d.config;syncCloudFields(cfg);
  if(d.features)renderFeatureStatus(d.features);
  msg.innerHTML='<span class="'+(d.verified?'ok':'err')+'">'
   +escapeHtml((d.verified?'✓ 範本已套用並讀回驗證：':'⚠ 範本寫入後讀回不一致：')+d.note)+'</span>';
 }catch(e){document.getElementById('cloud_provider').value=cfg.cloud_provider||'custom';
  updateTemplateNote();
  msg.innerHTML='<span class="err">範本套用失敗：'+escapeHtml(e.message)
   +'（設定未變更，仍用原引擎）</span>'}}
function templateCardValues(id){
 if(id==='plamo-cloud')return{model:document.getElementById('tpl_plamo_model').value,
  key:document.getElementById('tpl_plamo_key').value,msg:'plamoCardMsg'};
 if(id==='hymt-cloud')return{model:document.getElementById('tpl_hymt_model').value,
  endpoint:document.getElementById('tpl_hymt_endpoint').value,
  key:document.getElementById('tpl_hymt_key').value,msg:'hymtCardMsg'};
 return{msg:'localTranslateMsg'}}
async function setTranslateTemplate(id,enabled){
 const v=templateCardValues(id);const msg=document.getElementById(v.msg);
 if(msg)msg.textContent=enabled?'套用中（寫入並讀回驗證）…':'停用中…';
 const body={template_id:id,enabled};
 if(enabled&&v.model)body.model=v.model;
 if(enabled&&v.endpoint)body.endpoint=v.endpoint;
 if(enabled&&v.key)body.cloud_key=v.key;
 try{const d=await api('/api/cloud/translate-template',{method:'POST',
   body:JSON.stringify(body)});
  cfg=d.config;syncCloudFields(cfg);
  ['tpl_plamo_key','tpl_hymt_key'].forEach(k=>{const el=document.getElementById(k);if(el)el.value=''});
  if(d.features)renderFeatureStatus(d.features);
  const note=(d.verified?'✓ 已寫入並讀回驗證：':'⚠ 寫入後讀回不一致：')+d.note;
  if(msg)msg.innerHTML='<span class="'+(d.verified?'ok':'err')+'">'+escapeHtml(note)+'</span>';
 }catch(e){if(msg)msg.innerHTML='<span class="err">'
   +(enabled?'套用':'停用')+'失敗：'+escapeHtml(e.message)+'（設定未變更）</span>'}}
async function testTranslateTemplate(id){
 const v=templateCardValues(id);const msg=document.getElementById(v.msg);
 if(msg)msg.textContent='連線測試中（端點/金鑰/模型/實際翻譯一句）…';
 const body=collectSettings();body.cloud_provider=id;
 body.cloud_endpoint=id==='plamo-cloud'?'https://api.platform.preferredai.jp/v1':v.endpoint;
 body.cloud_translate_model=v.model;body.cloud_model=v.model;
 body.cloud_vision_model='';body.cloud_stt_model='';
 if(v.key)body.cloud_key=v.key;
 try{const d=await api('/api/cloud/test',{method:'POST',body:JSON.stringify(body)});
  const bad=d.model_found===false||(d.text_test&&!d.text_test.ok);
  if(msg)msg.innerHTML='<span class="'+(bad?'err':'ok')+'">'+escapeHtml(d.note)+'</span>'+checksHtml(d.checks)}
 catch(e){if(msg)msg.innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>'
  +checksHtml(e.data&&e.data.checks)}}
async function fetchCloudModels(){const msg=document.getElementById('cloudMsg');
 msg.textContent='取得模型清單中…';
 try{const d=await api('/api/cloud/models',{method:'POST',body:JSON.stringify(collectSettings())});
  document.getElementById('cloudModels').innerHTML=
   d.models.map(m=>`<option value="${escapeHtml(m)}">`).join('');
  msg.innerHTML='<span class="ok">'+escapeHtml(d.note)+'</span>'+checksHtml(d.checks)}
 catch(e){msg.innerHTML='<span class="err">'+escapeHtml(e.message)+
  '（取得不到清單仍可直接手填模型名稱）</span>'+checksHtml(e.data&&e.data.checks)}}
async function testLocal(kind){const msg=document.getElementById(kind==='stt'?'localSttMsg':'localTranslateMsg');
 msg.textContent='測試本地服務位址中…';
 const body=kind==='stt'
  ?{kind,endpoint:document.getElementById('stt_endpoint').value,
    model:document.getElementById('stt_model').value,key:document.getElementById('stt_key').value}
  :{kind,endpoint:document.getElementById('translate_endpoint').value,
    model:document.getElementById('translate_model').value,key:document.getElementById('translate_key').value};
 try{const d=await api('/api/local/test',{method:'POST',body:JSON.stringify(body)});
  msg.innerHTML='<span class="ok">'+escapeHtml(d.note)+'</span>'+checksHtml(d.checks)}
 catch(e){msg.innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>'+
  checksHtml(e.data&&e.data.checks)}}
async function loadInventory(){const el=document.getElementById('modelInventory');if(!el)return;
 try{const d=await api('/api/models/inventory');
  el.innerHTML=`本地模型共 ${escapeHtml(d.total_label)}；未使用可刪除 ${escapeHtml(d.unused_deletable_label)}`+
   (d.disk_free_label?`；磁碟剩餘 ${escapeHtml(d.disk_free_label)}`:'')+'<br>'+escapeHtml(d.note)+
   (d.items.length?d.items.map(i=>`<div class="cue"><b>${escapeHtml(i.label)}</b> · ${escapeHtml(i.size_label)} · `+
    `${i.in_use?'<span class="ok">使用中</span>':'未使用'}<br><span class="mut">${escapeHtml(i.suggestion)}<br>${escapeHtml(i.path)}</span>`+
    (!i.in_use&&i.deletable?`<br><button class="ghost" onclick="deleteModel('${escapeHtml(i.id)}','${escapeHtml(i.label)}','${escapeHtml(i.size_label)}')">刪除釋放 ${escapeHtml(i.size_label)}</button>`:'')+
    '</div>').join(''):'<br>目前沒有已下載的本地模型。')}
 catch(e){el.textContent='容量清單載入失敗：'+e.message}}
async function deleteModel(id,label,size){
 if(!confirm('刪除未使用的模型「'+label+'」（'+size+'）？需要時可重新下載。'))return;
 try{const d=await api('/api/models/delete',{method:'POST',body:JSON.stringify({id})});
  alert(d.note);loadInventory();loadFeatureStatus()}
 catch(e){alert(e.message)}}
async function saveStreamToggle(){await api('/api/settings',{method:'POST',body:JSON.stringify({space_stream_enabled:document.getElementById('space_stream_enabled').value==='1'})});alert('已儲存')}
async function newPairing(){const d=await api('/api/pairing/new',{method:'POST',body:'{}'});
 document.getElementById('pairing_code').value=d.pairing_code}

// ---------- v1.4.0 四功能 ----------
let featureStatus=null,dialogHistory=[],currentRec=null,recState=null;
function renderFeatureStatus(f){featureStatus=f;
 if(f.provider_templates){providerTemplates=f.provider_templates;updateTemplateNote()}
 const cb=document.getElementById('computeBox');
 if(cb&&f.hardware)cb.innerHTML=`硬體分級：${escapeHtml(f.hardware.label)}（${f.hardware.cpu_cores} 核心`+
  (f.hardware.ram_gb?`、約 ${f.hardware.ram_gb} GB RAM`:'')+`）。${escapeHtml(f.hardware.advice)}<br>`+
  (f.compute?f.compute.placement.map(x=>`${escapeHtml(x.layer)}：${escapeHtml(x.work)}`).join('<br>'):'');
 const vb=document.getElementById('vulkanBox');
 if(vb&&f.vulkan)vb.textContent='實際後端：'+f.vulkan.actual_backend+'。'+f.vulkan.note;
 const mc=document.getElementById('modelCatalog');
 if(mc&&f.model_catalog)mc.innerHTML=f.model_catalog.map(m=>
  `<div class="cue"><b>${escapeHtml(m.label)}</b>（語音辨識模型，不是翻譯模型） · ${escapeHtml(m.size_label)} · ${escapeHtml(m.backend)}<br>`+
  `<span class="mut">語系：${escapeHtml(m.languages.join('、'))}；授權：${escapeHtml(m.license)}；`+
  `${m.downloaded?'已下載':m.downloaded===false?'未下載':'免下載'}${m.in_use?'；使用中':''}<br>${escapeHtml(m.download)}`+
  (m.next_step?'<br>'+escapeHtml(m.next_step):'')+'</span>'+
  (m.id==='sensevoice-int8'&&!m.downloaded?`<br><button class="ghost" onclick="downloadSherpa('sensevoice-int8')">下載 SenseVoice（約 239 MB）</button>`:'')+
  '</div>').join('');
 const cl=document.getElementById('changelogBox');
 if(cl&&f.changelog)cl.innerHTML=f.changelog.map(c=>`<div class="cue"><b>v${escapeHtml(c.version)}</b> ${escapeHtml(c.date)}<br>${c.items.map(escapeHtml).join('<br>')}</div>`).join('');
 const eo=document.getElementById('engineOverview');
 if(eo&&f.engines){const e=f.engines;
  eo.innerHTML=`<div class="cue"><b>${escapeHtml(e.stt.stage)}</b>：${escapeHtml(e.stt.engine)}<br><span class="mut">${escapeHtml(e.stt.download_label)}</span></div>`
  +`<div class="cue"><b>${escapeHtml(e.translate.stage)}</b>：${escapeHtml(e.translate.engine)}<br><span class="mut">${escapeHtml(e.translate.download_label)}</span></div>`
  +e.components.map(c=>`<div class="mut">${escapeHtml(c.name)}：${escapeHtml(c.purpose)}</div>`).join('')}
 const ic=document.getElementById('indexCardStatus');
 const active=!!(f.cloud&&f.cloud.index_active);
 const primary=f.engines&&f.engines.translate?f.engines.translate.engine:'';
 if(ic)ic.innerHTML=active
  ?'<span class="ok">目前狀態：已啟用，正在使用 B站 AI 翻譯（Index-Translate-35B-A3B，免金鑰）</span>'
  :'目前狀態：未啟用。目前翻譯引擎：'+escapeHtml(primary||'尚未設定');
 const eb=document.getElementById('engineBar');
 if(eb)eb.innerHTML='目前翻譯引擎：<b>'+escapeHtml(primary||'尚未設定')+'</b>'
  +(active?'（B站 AI 翻譯，免金鑰；文字送 Bilibili）':'');
 const et=document.getElementById('engineBarToggle');
 if(et)et.textContent=active?'停用 B站 AI 翻譯（退回既有引擎）':'啟用 B站 AI 翻譯（免費免金鑰）';
 const kind=f.cloud&&f.cloud.translate_kind;
 [['plamoCardStatus','plamo-cloud','PLaMo'],['hymtCardStatus','hymt-cloud','Hy-MT3']].forEach(([elId,k,name])=>{
  const el=document.getElementById(elId);if(!el)return;
  el.innerHTML=kind===k?'<span class="ok">目前狀態：已套用，'+escapeHtml(f.cloud.translate_label||name)+'</span>'
   :'目前狀態：未套用（非預設，需你按下套用）。目前翻譯引擎：'+escapeHtml(primary||'尚未設定')});
 const lc=document.getElementById('localTranslateCatalog');
 if(lc&&f.local_translate_catalog)lc.innerHTML=
  escapeHtml(f.local_translate_catalog_note||'')+'<br>'+escapeHtml(f.local_translate_memory_advice||'')
  +'<br>'+escapeHtml(f.local_translate_catalog_hint||'')+'<br>'+escapeHtml(f.hymt_ollama_note||'')
  +f.local_translate_catalog.map(m=>`<div class="cue"><b>${escapeHtml(m.tier)}${m.recommended?'（推薦）':''}｜${escapeHtml(m.name)}</b> · ${escapeHtml(m.size)} · ${escapeHtml(m.license)}<br><span class="mut">${escapeHtml(m.languages)}；${escapeHtml(m.scenario)}；推估 RAM ${escapeHtml(m.ram)}<br>官方下載（確認才下載）：<a href="${escapeHtml(m.url)}" target="_blank" rel="noopener">${escapeHtml(m.url)}</a><br>${escapeHtml(m.ollama_pull)}</span></div>`).join('')
  +(kind&&kind.endsWith('-local')?'<span class="ok">目前本地引擎：'+escapeHtml(f.cloud.translate_label||'')+'</span>':'');
 const eg=document.getElementById('engineGuide');
 if(eg&&f.stt_engines)eg.innerHTML=f.stt_engines.map(e=>
  `<div class="cue"><b>${escapeHtml(e.label)}</b><br>${escapeHtml(e.why)}</div>`).join('');
 const stt=f.stt.configured?`語音辨識已設定（${f.stt.provider}）`:'語音辨識未設定';
 const tr=f.translate.configured?'翻譯已設定':'翻譯未設定';
 document.getElementById('featureStatus').textContent=
  `${stt} · ${tr} · OCR 推薦路線：${f.ocr.recommended_route==='cloud'?'雲端視覺模型':'本機 tesseract'}`+
  (f.stt.configured&&f.translate.configured?'':'。未設定項目點進功能會告訴你下一步，不會假裝可用。');
 document.getElementById('entryVideoStatus').textContent=f.stt.configured&&f.translate.configured?'狀態：可開始（無官方字幕時還需 yt-dlp/ffmpeg 串流擷取元件）':(f.translate.configured?'狀態：② 文字翻譯已設定（雲端不需下載）；官方字幕/聊天可用，無官方字幕需選本地辨識下載或雲端辨識':'狀態：還缺設定，點進去看下一步');
 document.getElementById('entryDialogStatus').textContent=f.stt.configured?'狀態：錄音與文字都可用':'狀態：文字可用；錄音需先設定 STT';
 document.getElementById('entryVoiceStatus').textContent=f.stt.configured?'狀態：可錄音':'狀態：需先設定 STT';
 document.getElementById('entryScreenStatus').textContent='狀態：貼文字可用；OCR 推薦 '+(f.ocr.recommended_route==='cloud'?'雲端視覺':'本機 tesseract');
 const ds=document.getElementById('dialogStatus');
 if(ds)ds.innerHTML=f.stt.configured?escapeHtml(f.mic_note)
  :'<span class="err">STT 尚未設定，錄音還不能用（文字輸入可先用）。</span>'+escapeHtml(f.stt.next_step);
 const vs=document.getElementById('voiceStatus');
 if(vs)vs.innerHTML=f.stt.configured?escapeHtml(f.mic_note)
  :'<span class="err">STT 尚未設定，錄音還不能用。</span>'+escapeHtml(f.stt.next_step);
 const os=document.getElementById('ocrStatus');
 if(os){const t=f.ocr.tesseract;
  os.innerHTML=`推薦路線：<b>${f.ocr.recommended_route==='cloud'?'雲端視覺模型':'本機 tesseract'}</b>。${escapeHtml(f.ocr.recommend_reason)}<br>`+
   `本機 tesseract：${t.found?'已安裝（'+escapeHtml(t.path||'')+'），語言包 '+escapeHtml(t.packs_label):'未安裝'}；雲端視覺：${f.ocr.cloud_configured?'已設定':'未設定'}。<br>`+
   (t.found&&t.packs_have.length?'':escapeHtml(t.install_hint)+'<br>')+
   (f.ocr.cloud_configured?'':escapeHtml(f.ocr.cloud_hint));}}
async function loadFeatureStatus(){try{renderFeatureStatus(await api('/api/features/status'))}catch(e){}}
// v1.6.16 錯誤白話化：只顯示原因＋下一步，原始訊息收進診斷詳情
function errHtml(e){const d=(e&&e.data)||{};let h='<span class="err">'+escapeHtml(e.message||'失敗')+'</span>';
 if(d.next_step)h+='<br>'+escapeHtml(d.next_step);
 if(d.error_detail)h+='<details><summary>診斷詳情</summary><span class="mut">'+escapeHtml(d.error_detail)+'</span></details>';
 return h}
async function copyText(t){if(!t)return;
 try{await navigator.clipboard.writeText(t);alert('已複製')}
 catch(e){const ta=document.createElement('textarea');ta.value=t;document.body.appendChild(ta);
  ta.select();document.execCommand('copy');ta.remove();alert('已複製')}}
function blobToBase64(blob){return new Promise((res,rej)=>{const r=new FileReader();
 r.onload=()=>res(String(r.result).split(',')[1]);r.onerror=rej;r.readAsDataURL(blob)})}
// 錄音共用：按一下開始、再按一下停止並上傳後端 STT。麥克風被封鎖時白話明示。
async function toggleRecord(btn,statusEl,onDone){
 if(recState){recState.mr.stop();return}
 if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia||typeof MediaRecorder==='undefined'){
  statusEl.innerHTML='<span class="err">這個瀏覽器不支援麥克風錄音，或目前網址不是 localhost/https 而被封鎖。請改在電腦本機（127.0.0.1）開啟本頁，或改用文字輸入。</span>';return}
 let stream;
 try{stream=await navigator.mediaDevices.getUserMedia({audio:true})}
 catch(e){statusEl.innerHTML='<span class="err">拿不到麥克風權限（'+escapeHtml(e.name||e.message)+'）。請允許麥克風權限；區網 http 可能被瀏覽器封鎖，請改在電腦本機（127.0.0.1）使用，或改用文字輸入。</span>';return}
 const chunks=[];const mr=new MediaRecorder(stream);
 recState={mr,btn};
 mr.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};
 mr.onstop=async()=>{stream.getTracks().forEach(t=>t.stop());
  btn.classList.remove('recording');btn.textContent=btn.dataset.label||'🎙 錄音翻譯';recState=null;
  const blob=new Blob(chunks,{type:mr.mimeType||'audio/webm'});
  if(blob.size<1000){statusEl.innerHTML='<span class="err">錄音太短，沒有收到聲音，請再錄一次。</span>';return}
  statusEl.textContent='辨識＋翻譯中…';
  try{onDone(await blobToBase64(blob),blob.type||'audio/webm')}
  catch(e){statusEl.innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>'}};
 btn.dataset.label=btn.textContent;btn.classList.add('recording');btn.textContent='⏹ 錄音中…按一下停止';
 statusEl.textContent='錄音中，說完按一下停止。';mr.start()}
// 對話
function dialogLangs(){return{a:document.getElementById('dialogLangA').value,
 b:document.getElementById('dialogLangB').value}}
function dialogLangChanged(save=true){const{a,b}=dialogLangs();
 document.getElementById('dialogNameA').textContent=LANGS[a];
 document.getElementById('dialogNameA2').textContent=LANGS[a];
 document.getElementById('dialogNameB').textContent=LANGS[b];
 document.getElementById('dialogNameB2').textContent=LANGS[b];
 if(save)api('/api/settings',{method:'POST',body:JSON.stringify({dialog_lang_a:a,dialog_lang_b:b})}).catch(()=>{})}
function swapDialogLangs(){const a=document.getElementById('dialogLangA'),b=document.getElementById('dialogLangB');
 [a.value,b.value]=[b.value,a.value];dialogLangChanged()}
function toggleRotate(){document.getElementById('dialogPanelB').classList.toggle('rotated')}
function dialogShow(side,original,translated,warning){
 const el=document.getElementById('dialogResult'+side);
 el.innerHTML=`<span class="orig">${escapeHtml(original)}</span>${escapeHtml(translated)}`;
 const{a,b}=dialogLangs();
 dialogHistory.push({side,from:side==='A'?LANGS[a]:LANGS[b],to:side==='A'?LANGS[b]:LANGS[a],original,translated});
 document.getElementById('dialogHistory').innerHTML=dialogHistory.map(h=>
  `<div class="cue"><div class="t">${h.from} → ${h.to}</div><div>${escapeHtml(h.translated)}</div><div class="mut">${escapeHtml(h.original)}</div></div>`).join('');
 document.getElementById('dialogStatus').textContent=warning||'完成。'}
function dialogHistoryText(){return dialogHistory.map(h=>`${h.from}→${h.to}\n${h.original}\n${h.translated}`).join('\n\n')}
function clearDialogHistory(){dialogHistory=[];document.getElementById('dialogHistory').textContent='尚無紀錄'}
async function dialogTextTranslate(side){const{a,b}=dialogLangs();
 const text=document.getElementById('dialogText'+side).value.trim();
 const st=document.getElementById('dialogStatus');
 if(!text){st.textContent='請先輸入文字。';return}
 st.textContent='翻譯中…';
 try{const d=await api('/api/dialog/translate',{method:'POST',body:JSON.stringify(
   {text,source_lang:side==='A'?a:b,target_lang:side==='A'?b:a})});
  dialogShow(side,d.source_text,d.translated,d.warning)}
 catch(e){st.innerHTML=errHtml(e)}}
function dialogRecord(side){const{a,b}=dialogLangs();
 toggleRecord(document.getElementById('dialogRec'+side),document.getElementById('dialogStatus'),
  async(b64,mime)=>{const st=document.getElementById('dialogStatus');
   try{const d=await api('/api/dialog/voice',{method:'POST',body:JSON.stringify(
     {audio_base64:b64,mime,source_lang:side==='A'?a:b,target_lang:side==='A'?b:a})});
    if(!d.text){st.textContent=d.note||'沒有辨識到語音，請再錄一次。';return}
    dialogShow(side,d.text,d.translated,[d.warning,d.stt_engine?'辨識引擎：'+d.stt_engine:''].filter(Boolean).join(' '))}
   catch(e){st.innerHTML=errHtml(e)}})}
// 語音
function voiceRecord(){const st=document.getElementById('voiceStatus');
 toggleRecord(document.getElementById('voiceRecBtn'),st,async(b64,mime)=>{
  try{const d=await api('/api/voice/translate',{method:'POST',body:JSON.stringify(
    {audio_base64:b64,mime,source_lang:document.getElementById('voiceSource').value,
     target_lang:document.getElementById('voiceTarget').value})});
   if(!d.text){st.textContent=d.note||'沒有辨識到語音，請再錄一次。';return}
   document.getElementById('voiceResult').innerHTML=
    `<span class="orig">${escapeHtml(d.text)}</span>${escapeHtml(d.translated)}`;
   st.textContent=[d.warning,d.stt_engine?'辨識引擎：'+d.stt_engine:''].filter(Boolean).join(' ')||'完成。'}
  catch(e){st.innerHTML=errHtml(e)}})}
// 畫面/截圖/文字
async function screenTextTranslate(){const text=document.getElementById('screenText').value.trim();
 const el=document.getElementById('screenTextResult');
 if(!text){el.textContent='請先貼上要翻譯的文字。';return}
 el.textContent='翻譯中…';
 try{const d=await api('/api/text/translate',{method:'POST',body:JSON.stringify(
   {text,source_lang:document.getElementById('screenSource').value,
    target_lang:document.getElementById('screenTarget').value})});
  el.innerHTML=escapeHtml(d.translated)+(d.warning?`<span class="orig">${escapeHtml(d.warning)}</span>`:'')}
 catch(e){el.innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>'}}
document.addEventListener('change',e=>{if(e.target.id==='ocrFile'&&e.target.files[0]){
 const img=document.getElementById('ocrPreview');
 img.src=URL.createObjectURL(e.target.files[0]);img.style.display='block'}});
async function runOcr(){const f=document.getElementById('ocrFile').files[0];
 const msg=document.getElementById('ocrMsg');
 if(!f){msg.textContent='請先選一張截圖/圖片。';return}
 msg.textContent='OCR 辨識中…（雲端路線會把圖片送到你設定的服務）';
 try{const b64=await blobToBase64(f);
  const d=await api('/api/ocr',{method:'POST',body:JSON.stringify(
   {image_base64:b64,mime:f.type||'image/png',mode:document.getElementById('ocr_mode').value,
    source_lang:document.getElementById('screenSource').value,
    target_lang:document.getElementById('screenTarget').value,translate:true})});
  document.getElementById('ocrText').value=d.text||'';
  document.getElementById('ocrResult').textContent=d.translated||'（尚無譯文，見上方提示）';
  msg.textContent=`完成，路線：${d.route==='cloud'?'雲端視覺模型':'本機 tesseract'}。`+(d.note||'')+(d.warning||'')}
 catch(e){msg.innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>';loadFeatureStatus()}}
async function ocrRetranslate(){const text=document.getElementById('ocrText').value.trim();
 const el=document.getElementById('ocrResult');
 if(!text){el.textContent='上方沒有文字可翻譯。';return}
 el.textContent='翻譯中…';
 try{const d=await api('/api/text/translate',{method:'POST',body:JSON.stringify(
   {text,source_lang:document.getElementById('screenSource').value,
    target_lang:document.getElementById('screenTarget').value})});
  el.innerHTML=escapeHtml(d.translated)+(d.warning?`<span class="orig">${escapeHtml(d.warning)}</span>`:'')}
 catch(e){el.innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>'}}
// 雲端 / 推薦
async function testCloud(){const msg=document.getElementById('cloudMsg');msg.textContent='連線測試中…';
 try{const d=await api('/api/cloud/test',{method:'POST',body:JSON.stringify(collectSettings())});
  msg.innerHTML='<span class="'+((d.model_found===false||(d.text_test&&!d.text_test.ok))?'err':'ok')+'">'+escapeHtml(d.note)+'</span>'+checksHtml(d.checks)}
 catch(e){msg.innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>'+
  checksHtml(e.data&&e.data.checks)}}
async function loadRecommendation(){const el=document.getElementById('recommendBox');if(!el)return;
 try{const d=await api('/api/recommend?source_lang='+encodeURIComponent(document.getElementById('source_lang').value));
  currentRec=d.recommendation;
  el.innerHTML=`<b>${escapeHtml(currentRec.label)}</b><br>${escapeHtml(currentRec.why)}`+
   (currentRec.engine_reason?`<br>引擎理由：${escapeHtml(currentRec.engine_reason)}`:'')+
   `<br>下一步：${escapeHtml(currentRec.next_step)}`}
 catch(e){el.textContent='推薦載入失敗：'+e.message}}
async function applyRecommendation(){if(!currentRec)return;
 document.getElementById('stt_provider').value=currentRec.provider;
 if(currentRec.provider==='faster-whisper')document.getElementById('stt_model').value=currentRec.model;
 await saveSettings();
 document.getElementById('recommendBox').innerHTML+='<br><span class="ok">已套用並儲存。</span>'+escapeHtml(currentRec.next_step)}

// ---------- v1.6.1 聊天室翻譯（直播/重播/無聊天室三狀態） ----------
let chatCursor=0,chatLines=new Map(),chatRunning=false,chatPaused=false,chatTimer=null;
let chatEpoch=-1,chatKind='unknown',chatFollow=true,chatPendingNew=0,replayMode='follow';
let ytPlayer=null,ytApiReady=false,lastPositionSent=0,lastPositionMs=-1;
function detectChatPlatform(url){url=(url||'').toLowerCase();
 if(url.includes('youtube.com')||url.includes('youtu.be'))return'YouTube';
 if(url.includes('twitch.tv'))return'Twitch';
 if(url.includes('live.bilibili.com'))return'Bilibili';return''}
function isBiliUrl(url){url=(url||'').toLowerCase();
 return url.includes('bilibili.com')||url.includes('b23.tv')}
function updateChatHint(url){const plat=detectChatPlatform(url);
 const el=document.getElementById('chatStatus');
 if(!chatRunning)el.textContent=plat?`已辨識為 ${plat} 連結，按「開啟聊天室翻譯」開始讀公開聊天（免登入、免金鑰）。直播中連即時聊天、已結束存檔連聊天重播、一般影片會明講沒有聊天室。`
  :isBiliUrl(url)?'Bilibili 影片/番劇沒有即時彈幕流可接；彈幕翻譯只支援直播房間連結。影片請載入官方字幕或按開始翻譯。'
  :'聊天室翻譯支援 YouTube／Twitch 公開直播與存檔、Bilibili 直播彈幕；目前連結辨識不到這些平台。'}
async function toggleChat(){if(chatRunning){await stopChat()}else{await startChat()}}
function playerTimeMs(){try{
  if(ytPlayer&&ytPlayer.getCurrentTime)return Math.round(ytPlayer.getCurrentTime()*1000);
  const v=document.getElementById('hlsv');if(v)return Math.round(v.currentTime*1000);
 }catch(e){}return 0}
async function startChat(){const url=document.getElementById('url').value.trim()||currentUrl;
 if(!url){alert('請先搜尋點選直播，或在「貼連結」貼上 YouTube／Twitch／Bilibili 直播連結');return}
 if(!detectChatPlatform(url)){alert('聊天室翻譯支援 YouTube／Twitch 公開直播與存檔、Bilibili 直播彈幕（直播房間連結），請確認連結');return}
 await saveDisplaySilent();await chatSettingsChanged(true);
 try{const d=await api('/api/chat/start',{method:'POST',body:JSON.stringify(
   {url,offset_ms:playerTimeMs(),replay_mode:replayMode})});
  chatCursor=0;chatEpoch=-1;chatLines.clear();chatFollow=true;chatPendingNew=0;
  document.getElementById('chatList').innerHTML=
   '<div id="chatEmpty" class="mut">連接中…確認是直播中聊天、存檔重播，還是沒有聊天室。</div>';
  chatRunning=true;chatPaused=false;updateChatButtons();renderChatStatus(d.chat);
  clearInterval(chatTimer);chatTimer=setInterval(pollChat,2000);pollChat()}
 catch(e){document.getElementById('chatStatus').innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>'}}
async function stopChat(){try{await api('/api/chat/stop',{method:'POST',body:'{}'})}catch(e){}
 chatRunning=false;clearInterval(chatTimer);updateChatButtons();pollChatStatus()}
async function toggleChatPause(){try{const d=await api('/api/chat/pause',{method:'POST',
  body:JSON.stringify({paused:!chatPaused})});chatPaused=d.chat.paused;
  updateChatButtons();renderChatStatus(d.chat)}catch(e){alert(e.message)}}
function updateChatButtons(){document.getElementById('chatToggleBtn').textContent=
  chatRunning?'停止聊天室翻譯':'開啟聊天室翻譯';
 document.getElementById('chatPauseBtn').textContent=chatPaused?'繼續接收':'暫停接收'}
async function chatSettingsChanged(silent){try{await api('/api/settings',{method:'POST',
  body:JSON.stringify({chat_translate_mode:document.getElementById('chatMode').value,
   chat_translate_langs:document.getElementById('chatLangs').value,
   chat_only_translated:document.getElementById('chatOnlyTranslated').value==='1'})});
  if(chatRunning&&!silent)document.getElementById('chatStatus').textContent+='（翻譯範圍已更新，之後的新訊息適用；已顯示的不重翻）'}
 catch(e){if(!silent)alert(e.message)}}
function chatDisplayChanged(){chatSettingsChanged(true);renderAllChat()}
async function chatUiSettingsChanged(){applyChatUiSettings();
 try{await api('/api/settings',{method:'POST',body:JSON.stringify({
  chat_font_size:+document.getElementById('chatFontSize').value||15,
  chat_panel_height:+document.getElementById('chatPanelHeight').value,
  chat_overlay_enabled:document.getElementById('chatOverlayEnabled').value==='1',
  chat_overlay_opacity:+document.getElementById('chatOverlayOpacity').value||0.85,
  chat_overlay_font_size:+document.getElementById('chatOverlayFontSize').value||14,
  chat_send_lang:document.getElementById('chatSendLang').value,
  chat_send_tone:document.getElementById('chatSendTone').value})})}catch(e){}}
function applyChatUiSettings(){
 const list=document.getElementById('chatList');
 list.style.fontSize=(+document.getElementById('chatFontSize').value||15)+'px';
 const h=+document.getElementById('chatPanelHeight').value;
 list.style.display=h===0?'none':'';list.style.maxHeight=(h||440)+'px';
 const ov=document.getElementById('chatOverlay');
 ov.style.background=`rgba(8,12,20,${+document.getElementById('chatOverlayOpacity').value||0.85})`;
 ov.style.fontSize=(+document.getElementById('chatOverlayFontSize').value||14)+'px';
 updateOverlayVisibility()}
function overlayWanted(){return document.getElementById('chatOverlayEnabled').value==='1'}
function updateOverlayVisibility(){
 const ov=document.getElementById('chatOverlay'),wrap=document.getElementById('playerWrap');
 const show=overlayWanted();
 ov.style.display=show?'flex':'none';
 wrap.classList.toggle('overlay-on',show);
 document.getElementById('overlayToggleBtn').textContent='聊天疊加：'+(show?'開':'關');
 const dockBtn=document.getElementById('overlayDockBtn');
 if(dockBtn)dockBtn.textContent='聊天疊加：'+(show?'開':'關');
 if(show)renderOverlay()}
function toggleChatOverlay(){const el=document.getElementById('chatOverlayEnabled');
 el.value=el.value==='1'?'0':'1';fsPrevOverlay=null;chatUiSettingsChanged()}
/* v1.6.12 全螢幕防卡住（空間版同型問題查證後修正）：
   - iframe 不給 fullscreen 是 v1.6.10 刻意設計（播放器內全螢幕會把字幕/聊天
     疊加留在跨來源 iframe 外）；我方全螢幕對本頁 playerWrap 呼叫，不需要
     iframe 的 fullscreen 權限，補上反而讓疊加消失，故不補。
   - 同型問題在舊按鈕：裸 await requestFullscreen/exitFullscreen 無逾時、
     無防連按、無進入驗證，拒絕只在頁面下方留字、全螢幕內無退出按鈕、
     強制開啟聊天疊加後退出不還原。
   - 修正：2.5 秒逾時、防連按、進入/退出驗證、webkit/moz 前綴（Edge/Chrome/
     Firefox 標準 API 為主，舊版與 Safari 走前綴，無 Promise 時輪詢驗證）、
     拒絕/逾時降級頁內放大（只加 CSS class、不移動或重載 iframe，播放不
     中斷，字幕/聊天疊加保留，明示非系統全螢幕，可退出/Esc 還原）。 */
let fsBusy=false,fsZoom=false,fsPrevOverlay=null;
/* v1.6.18 右側中段可收合控制列：進全螢幕/放大先展開、約 6 秒自動收合，
   只留「愛翻譯」把手（右邊中間，不壓四角）；點把手再展開，退出鈕在列內。 */
let fsDockTimer=null,fsWasOn=false;
function setFsDock(expanded){
 const dock=document.getElementById('fsDock');if(!dock)return;
 dock.classList.toggle('expanded',!!expanded);
 const t=document.getElementById('fsDockToggle');
 if(t){t.setAttribute('aria-expanded',expanded?'true':'false');
  t.textContent=expanded?'愛翻譯 ‹':'愛翻譯 ›'}}
function scheduleFsDockCollapse(){
 clearTimeout(fsDockTimer);
 fsDockTimer=setTimeout(()=>setFsDock(false),6000)}
function toggleFsDock(){
 const dock=document.getElementById('fsDock');if(!dock)return;
 const next=!dock.classList.contains('expanded');
 setFsDock(next);
 if(next)scheduleFsDockCollapse();else clearTimeout(fsDockTimer)}
let fsFlip=false;try{fsFlip=localStorage.getItem('ailt_fs_flip')==='1'}catch(e){}
/* v1.6.17 翻面：整個 playerStage（播放器＋字幕＋聊天疊加＋控制鈕）一起轉，
   不重載 iframe。直式視窗放大轉橫向（+90°/-90° 兩邊切換，手機區網連入用），
   橫式翻面 180°；記住方向，退出還原。 */
function fsApplyFlip(){
 const stage=document.getElementById('playerStage');if(!stage)return;
 const on=!!fsElement()||fsZoom;
 const btn=document.getElementById('fsFlipBtn');
 if(btn)btn.textContent='⇋ 翻面（目前：'+(fsFlip?'另一邊':'原方向')+'）';
 if(!on){stage.style.cssText='';return}
 if(window.innerHeight>window.innerWidth){
  stage.style.width=window.innerHeight+'px';stage.style.height=window.innerWidth+'px';
  stage.style.left='50%';stage.style.top='50%';stage.style.position='absolute';
  stage.style.transform='translate(-50%,-50%) rotate('+(fsFlip?-90:90)+'deg)';
 }else{
  stage.style.width='100%';stage.style.height='100%';
  stage.style.left='0';stage.style.top='0';stage.style.position='absolute';
  stage.style.transform='rotate('+(fsFlip?180:0)+'deg)';
 }}
function toggleFsFlip(){
 if(!fsElement()&&!fsZoom){togglePageZoom();
  fsSetStatus('畫面：頁內放大中（'+(window.innerHeight>window.innerWidth?'直式視窗已轉橫向，':'')+'目前'+(fsFlip?'另一邊':'原方向')+'）。按右側「愛翻譯」控制列「⇋ 翻面」換另一邊；按「✕ 退出放大」或 Esc 還原。');
  fsApplyFlip();return}
 fsFlip=!fsFlip;
 try{localStorage.setItem('ailt_fs_flip',fsFlip?'1':'0')}catch(e){}
 fsApplyFlip();
 fsSetStatus('畫面：已翻到'+(fsFlip?'另一邊':'原方向')+'（字幕/聊天疊加跟著翻、播放不中斷）。再按「⇋ 翻面」換回；退出全螢幕/放大還原。')}
window.addEventListener('resize',()=>{if(fsElement()||fsZoom)fsApplyFlip()});
const FS_TIMEOUT_MS=2500;
function fsElement(){return document.fullscreenElement||document.webkitFullscreenElement||document.mozFullScreenElement||null}
function fsWithTimeout(p,ms){return Promise.race([Promise.resolve(p),
 new Promise((_,rej)=>setTimeout(()=>rej(new Error('全螢幕要求逾時（'+(ms/1000)+' 秒未回應）')),ms))])}
function fsWaitFor(cond,ms){return new Promise(res=>{const t0=Date.now();
 const iv=setInterval(()=>{if(cond()||Date.now()-t0>=ms){clearInterval(iv);res(cond())}},50);
 if(cond()){clearInterval(iv);res(true)}})}
function fsRequest(wrap){
 if(wrap.requestFullscreen)return wrap.requestFullscreen();
 if(wrap.webkitRequestFullscreen)return wrap.webkitRequestFullscreen();
 if(wrap.mozRequestFullScreen)return wrap.mozRequestFullScreen();
 throw new Error('此瀏覽器不支援全螢幕 API')}
function fsExit(){
 if(document.exitFullscreen)return document.exitFullscreen();
 if(document.webkitExitFullscreen)return document.webkitExitFullscreen();
 if(document.mozCancelFullScreen)return document.mozCancelFullScreen();
 throw new Error('此瀏覽器不支援退出全螢幕 API')}
function fsRestoreOverlay(){
 if(fsPrevOverlay===null)return;
 const prev=fsPrevOverlay;fsPrevOverlay=null;
 const el=document.getElementById('chatOverlayEnabled');
 if(el.value!==prev){el.value=prev;chatUiSettingsChanged()}else updateOverlayVisibility()}
function fsSetStatus(t){const el=document.getElementById('fsStatus');if(el)el.textContent=t}
function fsSyncUi(){
 const wrap=document.getElementById('playerWrap');
 const fsOn=!!fsElement()||fsZoom;
 wrap.classList.toggle('fs-on',fsOn);
 if(fsOn&&!fsWasOn){setFsDock(true);scheduleFsDockCollapse()}
 if(!fsOn){setFsDock(false);clearTimeout(fsDockTimer);
  const pp=document.getElementById('playbackPanel');
  if(pp&&!pp.classList.contains('hidden')&&pp.dataset.fromFs==='1')pp.classList.add('hidden')}
 fsWasOn=fsOn;
 const btn=document.getElementById('fsToggleBtn');
 if(btn)btn.textContent=fsZoom?'退出放大':(fsElement()?'退出全螢幕':'⛶ 全螢幕（字幕＋聊天）');
 const zoomBtn=document.getElementById('fsZoomBtn');
 if(zoomBtn)zoomBtn.textContent=fsZoom?'退出放大':'頁內放大（含字幕）';
 const exitBtn=document.getElementById('fsExitBtn');
 if(exitBtn)exitBtn.textContent=fsZoom?'✕ 退出放大':'✕ 退出全螢幕';
 if(fsElement())fsSetStatus('畫面：系統全螢幕中（字幕＋聊天疊加保留）。按右側「愛翻譯」控制列的「✕ 退出全螢幕」或 Esc 還原（控制列不壓 CC/齒輪）。');
 else if(fsZoom)fsSetStatus('畫面：頁內放大中（不是系統全螢幕，瀏覽器工具列仍會顯示；字幕＋聊天疊加保留、播放不中斷）。按右側「愛翻譯」控制列的「✕ 退出放大」或 Esc 還原（控制列不壓 CC/齒輪）。');
 else fsSetStatus('畫面：一般大小。按「⛶ 全螢幕（字幕＋聊天）」進系統全螢幕；瀏覽器不允許時會自動改頁內放大，也可直接按「頁內放大（含字幕）」。');
 fsApplyFlip();updateOverlayVisibility()}
function togglePageZoom(){
 if(fsZoom){fsExitZoom();return}
 if(fsElement()){togglePlayerFullscreen();return}
 if(fsPrevOverlay===null)fsPrevOverlay=document.getElementById('chatOverlayEnabled').value;
 document.getElementById('chatOverlayEnabled').value='1';chatUiSettingsChanged();
 fsEnterZoom('你直接選擇頁內放大')}
function fsEnterZoom(reason){
 fsZoom=true;
 document.getElementById('playerWrap').classList.add('page-zoom');
 document.body.classList.add('fs-zoom-lock');
 const note=document.getElementById('fsZoomNote');
 note.textContent='頁內放大中（'+reason+'）——這不是系統全螢幕，瀏覽器工具列仍會顯示。播放不中斷，翻譯字幕與聊天疊加保留；按右側「愛翻譯」控制列「退出放大」或 Esc 還原。'+(window.innerHeight>window.innerWidth?' 目前是直式視窗，橫向（把視窗拉寬/裝置橫放）畫面會更大。':'');
 note.classList.remove('hidden');
 fsSyncUi()}
function fsExitZoom(){
 fsZoom=false;
 document.getElementById('playerWrap').classList.remove('page-zoom');
 document.body.classList.remove('fs-zoom-lock');
 document.getElementById('fsZoomNote').classList.add('hidden');
 fsRestoreOverlay();fsSyncUi()}
async function togglePlayerFullscreen(){
 if(fsBusy)return; // 防連按：進入/退出進行中忽略重複點擊，避免競態卡死
 fsBusy=true;
 const wrap=document.getElementById('playerWrap');
 const btns=['fsToggleBtn','fsExitBtn'].map(id=>document.getElementById(id)).filter(Boolean);
 btns.forEach(b=>{b.disabled=true;b.setAttribute('aria-busy','true')});
 try{
  if(fsZoom){fsExitZoom();return}
  if(fsElement()){
   // 退出保護：逾時/拒絕不假裝已退出，驗證真的離開全螢幕才還原疊加開關
   try{await fsWithTimeout(fsExit(),FS_TIMEOUT_MS)}catch(e){}
   if(await fsWaitFor(()=>!fsElement(),500))fsRestoreOverlay();
   else document.getElementById('embedNote').textContent='退出全螢幕未完成，請按 Esc 退出；播放與字幕不受影響。';
   return}
  if(fsPrevOverlay===null)fsPrevOverlay=document.getElementById('chatOverlayEnabled').value;
  document.getElementById('chatOverlayEnabled').value='1';chatUiSettingsChanged();
  try{
   const r=fsRequest(wrap);
   const hasPromise=!!(r&&typeof r.then==='function');
   if(hasPromise)await fsWithTimeout(r,FS_TIMEOUT_MS);
   // 進入驗證：以 fullscreenElement 實際狀態為準（前綴 API 無 Promise 靠輪詢）
   if(!await fsWaitFor(()=>fsElement()===wrap,hasPromise?500:FS_TIMEOUT_MS))
    throw new Error('瀏覽器未進入全螢幕');
  }catch(e){
   if(fsElement()!==wrap)fsEnterZoom(e&&e.message?e.message:String(e));
  }
 }finally{
  fsBusy=false;
  btns.forEach(b=>{b.disabled=false;b.removeAttribute('aria-busy')});
  fsSyncUi()}}
function fsOnChange(){
 // 逾時降級頁內放大後系統全螢幕才進入：以系統全螢幕接管，收掉頁內放大
 if(fsElement()&&fsZoom){
  fsZoom=false;
  document.getElementById('playerWrap').classList.remove('page-zoom');
  document.body.classList.remove('fs-zoom-lock');
  document.getElementById('fsZoomNote').classList.add('hidden')}
 // 用 Esc/瀏覽器介面退出：還原進全螢幕前的聊天疊加開關
 if(!fsElement()&&!fsZoom&&!fsBusy)fsRestoreOverlay();
 fsSyncUi()}
['fullscreenchange','webkitfullscreenchange','mozfullscreenchange'].forEach(ev=>
 document.addEventListener(ev,fsOnChange));
(function(){const dock=document.getElementById('fsDock');if(!dock)return;
 dock.addEventListener('pointerenter',()=>clearTimeout(fsDockTimer));
 dock.addEventListener('focusin',()=>clearTimeout(fsDockTimer));
 dock.addEventListener('pointerleave',()=>{
  if(dock.classList.contains('expanded'))scheduleFsDockCollapse()});
 dock.addEventListener('click',e=>{
  if(e.target.id!=='fsDockToggle'&&e.target.id!=='fsExitBtn'&&
     dock.classList.contains('expanded'))scheduleFsDockCollapse()})})();
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'&&fsZoom&&!fsElement())fsExitZoom()});
function renderChatStatus(c){if(!c)return;chatKind=c.chat_kind||'unknown';
 if(c.running!==undefined&&!c.running&&chatKind==='none')chatRunning=false;
 else if(c.running)chatRunning=true;
 chatPaused=c.paused;updateChatButtons();
 const st=c.stats||{},rp=c.replay||{};
 /* v1.6.18 減雜：聊天狀態只留一行摘要，統計收進展開區 */
 document.getElementById('chatStatus').innerHTML=
  `<b>${escapeHtml(c.chat_kind_label||'聊天狀態確認中')}</b>｜來源：${escapeHtml(c.source)}${c.channel?'（'+escapeHtml(c.channel)+'）':''}｜連線：${escapeHtml(c.status)}｜每分鐘約 ${st.msgs_per_minute||0} 則`+
  `<details><summary>聊天統計與下一步</summary>抽樣丟棄 ${st.dropped||0} 則｜刷屏合併 ${st.merged||0} 則`+
  (c.refine&&c.refine.available?`<br>雙軌精修：${escapeHtml(c.refine.engine)}批次精修俚語（已精修 ${(c.refine.stats||{}).refined||0} 則、佇列 ${c.refine.pending||0}），快速譯文先顯示。`
   :c.refine?'<br>'+escapeHtml(c.refine.reason||''):'')+
  (c.provider_note?'<br><span class="err">'+escapeHtml(c.provider_note)+'</span>':'')+
  (c.error?'<br><span class="err">錯誤：'+escapeHtml(c.error)+'</span>':'')+
  '<br>下一步：'+escapeHtml(c.next_step||'')+'</details>';
 const bar=document.getElementById('replayBar');
 bar.classList.toggle('hidden',chatKind!=='replay');
 if(chatKind==='replay'){replayMode=rp.mode||replayMode;
  document.getElementById('replayFollowBtn').className=replayMode==='follow'?'':'ghost';
  document.getElementById('replayBrowseBtn').className=replayMode==='browse'?'':'ghost';
  document.getElementById('replayInfo').textContent=
   `播放位置 ${rp.player_offset_label||'0:00'}｜已載入 ${rp.loaded_count||0} 則`+
   (rp.loaded_up_to_label?`（到 ${rp.loaded_up_to_label}）`:'')+
   (rp.complete?'｜已全部載入':'｜載入中…')+
   (replayMode==='follow'?'｜跟隨播放進度，seek 會跳到對應位置':'｜全部載入瀏覽，不跟隨播放')}
 const empty=document.getElementById('chatEmpty');
 if(empty&&chatLines.size===0){
  empty.textContent=chatKind==='none'
   ?(c.next_step||'此影片沒有聊天室。下一步：換直播中或有聊天重播的存檔連結。')
   :chatKind==='replay'?'聊天重播載入中，訊息會依播放進度出現；也可切「全部載入瀏覽」。'
   :chatRunning?'已連線，等待聊天訊息…（冷門台可能要等一下；翻譯中的訊息會先顯示原文）'
   :'還沒有聊天訊息。下一步：貼上直播或直播存檔連結，按「開啟聊天室翻譯」。'}}
async function pollChatStatus(){try{const d=await api('/api/chat/status');renderChatStatus(d.chat)}catch(e){}}
async function pollChat(){try{
  // 重播跟隨：回報播放位置（seek 立即送、一般每 2 秒）
  if(chatKind==='replay'&&replayMode==='follow'){
   const ms=playerTimeMs(),now=Date.now();
   if(ms>0&&(Math.abs(ms-lastPositionMs)>10000||now-lastPositionSent>=2000)){
    lastPositionSent=now;lastPositionMs=ms;
    api('/api/chat/position',{method:'POST',body:JSON.stringify({offset_ms:ms,mode:'follow'})}).catch(()=>{})}}
  const d=await api('/api/chat/messages?since='+chatCursor);
  if(d.reset||(chatEpoch>=0&&d.epoch!==chatEpoch)){
   chatLines.clear();document.getElementById('chatList').innerHTML=
    '<div id="chatEmpty" class="mut">已跳到新的播放位置，聊天重新對齊中…</div>';
   /* v1.6.18 重播 seek 重新對齊不強制跳底：正在上滑看歷史就保留手動捲動，
      新位置訊息以「回到底部（N則）」提示；原本跟隨中才繼續跟隨。 */
   chatPendingNew=0;updateBackButton()}
  chatEpoch=d.epoch;chatCursor=d.next;renderChatStatus(d.chat);
  (d.lines||[]).forEach(l=>{const isNew=!chatLines.has(l.index);
   chatLines.set(l.index,l);renderChatLine(l,isNew)});
  if(!d.chat.running&&chatRunning&&d.chat.chat_kind!=='replay'){
   chatRunning=false;clearInterval(chatTimer);updateChatButtons()}
 }catch(e){document.getElementById('chatStatus').innerHTML='<span class="err">聊天狀態讀取失敗：'+escapeHtml(e.message)+'</span>'}}
function chatLineHtml(l){const only=document.getElementById('chatOnlyTranslated').value==='1';
 const pri=l.kind_label?`<span class="pri">${escapeHtml(l.kind_label)}</span> `:'';
 const repeat=l.repeat_count>1?` <span class="repeat">×${l.repeat_count}</span>`:'';
 const tag=l.lang_label?`<span class="langtag">[${escapeHtml(l.lang_label)}]</span> `:'';
 const time=l.time_label||l.offset_label||'';
 let main='',orig='';
 if(l.status==='deleted'){main='<span class="mut">（已被版主刪除）</span>'}
 else if(l.translated){main=tag+escapeHtml(l.translated)
   +(l.refine_status==='refined'?' <span class="langtag">精修</span>'
     :l.refine_status==='pending'?' <span class="langtag">精修中…</span>':'');
  if(!only&&l.text!==l.translated)orig=`<div class="orig">原文：${escapeHtml(l.text)}</div>`;
  if(l.refine_status==='refined'&&l.fast_translated&&l.fast_translated!==l.translated)
   orig+=`<div class="orig">快速譯文：${escapeHtml(l.fast_translated)}</div>`}
 else{main=escapeHtml(l.text);
  if(l.status==='pending')orig='<div class="pending">翻譯中…先看原文</div>';
  else if(l.note)orig=`<div class="orig">${escapeHtml(l.note)}</div>`}
 return `<div class="meta"><span class="ctime">${escapeHtml(time)}</span>`+
  `<span class="author">${escapeHtml(l.author||'')}</span> ${pri}${repeat}</div>${main}${orig}`}
function renderChatLine(l,isNew){const list=document.getElementById('chatList');
 const empty=document.getElementById('chatEmpty');if(empty)empty.remove();
 let el=document.getElementById('chatmsg-'+l.index);
 if(!el){el=document.createElement('div');el.id='chatmsg-'+l.index;list.appendChild(el);
  while(list.children.length>300)list.removeChild(list.firstChild)}
 el.className='chatmsg'+(l.priority?' priority':'');
 el.innerHTML=chatLineHtml(l);
 if(chatFollow){list.scrollTop=list.scrollHeight}
 else if(isNew){chatPendingNew++;updateBackButton()}
 renderOverlay(isNew)}
function renderAllChat(){const list=document.getElementById('chatList');
 const keepTop=list.scrollTop;list.innerHTML='';
 [...chatLines.values()].sort((a,b)=>a.index-b.index).forEach(l=>renderChatLine(l,false));
 if(chatFollow)list.scrollTop=list.scrollHeight;else list.scrollTop=keepTop}
function chatListScrolled(){const list=document.getElementById('chatList');
 const nearBottom=list.scrollHeight-list.scrollTop-list.clientHeight<120;
 chatFollow=nearBottom;
 if(nearBottom){chatPendingNew=0}
 updateBackButton()}
function updateBackButton(){const btn=document.getElementById('chatBackBtn');
 btn.classList.toggle('hidden',chatFollow);
 btn.textContent=chatPendingNew>0?`↓ 回到底部（${chatPendingNew}則新訊息）`:'↓ 回到底部'}
function chatBackToLatest(){const list=document.getElementById('chatList');
 chatFollow=true;chatPendingNew=0;list.scrollTop=list.scrollHeight;updateBackButton()}
/* v1.6.18 全螢幕聊天疊加可捲動：上滑看歷史不強制跳底，新訊息以回到底部鈕提示 */
let overlayFollow=true,overlayPendingNew=0;
function updateOverlayBackButton(){
 const btn=document.getElementById('chatOverlayBack');if(!btn)return;
 btn.classList.toggle('hidden',overlayFollow);
 btn.textContent=overlayPendingNew>0?`↓ 回到底部（${overlayPendingNew}則新訊息）`:'↓ 回到底部'}
function chatOverlayScrolled(){const list=document.getElementById('chatOverlayList');
 const nearBottom=list.scrollHeight-list.scrollTop-list.clientHeight<80;
 overlayFollow=nearBottom;
 if(nearBottom)overlayPendingNew=0;
 updateOverlayBackButton()}
function chatOverlayBackToLatest(){const list=document.getElementById('chatOverlayList');
 overlayFollow=true;overlayPendingNew=0;list.scrollTop=list.scrollHeight;
 updateOverlayBackButton()}
function renderOverlay(isNew){const ov=document.getElementById('chatOverlay');
 const list=document.getElementById('chatOverlayList');
 if(!list||ov.style.display==='none')return;
 const keepTop=list.scrollTop;
 const lines=[...chatLines.values()].sort((a,b)=>a.index-b.index).slice(-100);
 list.innerHTML=lines.length?lines.map(l=>
  `<div class="chatmsg${l.priority?' priority':''}">${chatLineHtml(l)}</div>`).join('')
  :'<div class="mut">聊天疊加：等待訊息…（可捲動看歷史）</div>';
 if(overlayFollow){list.scrollTop=list.scrollHeight;overlayPendingNew=0}
 else{list.scrollTop=keepTop;if(isNew)overlayPendingNew++}
 updateOverlayBackButton()}
async function setReplayMode(mode){replayMode=mode;
 try{const d=await api('/api/chat/position',{method:'POST',
   body:JSON.stringify({offset_ms:playerTimeMs(),mode})});
  renderChatStatus(d.chat);chatCursor=0;pollChat()}catch(e){alert(e.message)}}
async function manualReplayPosition(){
 const sec=+document.getElementById('replayPosSec').value;
 if(isNaN(sec)||sec<0){alert('請填秒數，例如 3600');return}
 try{const d=await api('/api/chat/position',{method:'POST',
   body:JSON.stringify({offset_ms:Math.round(sec*1000),mode:replayMode})});
  lastPositionMs=Math.round(sec*1000);renderChatStatus(d.chat);pollChat()}
 catch(e){alert(e.message)}}
// YouTube IFrame API：讀播放時間供重播跟隨/seek 對齊（讀不到就用手動同步）
function setupYtPlayer(){ytPlayer=null;
 const frame=document.getElementById('ytPlayerFrame');if(!frame)return;
 if(!window.YT||!YT.Player){const tag=document.createElement('script');
  tag.src='https://www.youtube.com/iframe_api';document.head.appendChild(tag);
  window.onYouTubeIframeAPIReady=()=>setupYtPlayer();return}
 try{ytPlayer=new YT.Player('ytPlayerFrame',{events:{onReady:()=>refreshPlaybackPanel()}})}catch(e){ytPlayer=null}}

/* v1.6.18 播放設定面板：能控制才啟用，不能控制明示、不假裝。
   YouTube 嵌入走 IFrame API（enablejsapi 已帶）；HLS 直接控制 <video>；
   Twitch/Bilibili 嵌入無可用控制 API，速度/音量停用並引導播放器設定/官方頁。
   畫質：自動畫質依網速降檔，setPlaybackQuality 已棄用不生效，無法強制鎖定。 */
function playbackKind(){
 if(document.getElementById('hlsv'))return'hls';
 if(embedPlatform==='youtube')return'youtube';
 if(embedPlatform)return embedPlatform;
 return'none'}
function playbackControllable(){
 const k=playbackKind();
 if(k==='hls')return{ok:true,why:'HLS 影片可直接控制速度與音量。'};
 if(k==='youtube')return ytPlayer&&ytPlayer.setPlaybackRate
  ?{ok:true,why:'YouTube 嵌入可透過官方 IFrame API 控制速度與音量（直播速度選項依直播狀態，設定後會讀回確認）。'}
  :{ok:false,why:'YouTube 播放器 API 尚未就緒，速度/音量暫時不能調；稍等播放開始後再開面板，或用播放器齒輪調整。'};
 if(k==='twitch'||k==='bilibili')return{ok:false,
  why:(k==='twitch'?'Twitch':'Bilibili')+' 嵌入播放器沒有提供給本頁的速度/音量控制 API，這裡不能調（不假裝能調）；請用播放器自己的設定，或開啟官方頁面調整。翻譯字幕、聊天疊加、全螢幕/翻面仍可用。'};
 return{ok:false,why:'尚未載入影片。貼連結載入後，這裡會依平台明示速度/音量能不能調。'}}
function togglePlaybackPanel(force){
 const panel=document.getElementById('playbackPanel');if(!panel)return;
 const show=force!==undefined?!!force:panel.classList.contains('hidden');
 panel.classList.toggle('hidden',!show);
 if(show){panel.dataset.fromFs=(fsElement()||fsZoom)?'1':'0';refreshPlaybackPanel()}}
function refreshPlaybackPanel(){
 const cap=playbackControllable(),k=playbackKind();
 const note=document.getElementById('playbackCapNote');
 if(note)note.textContent=cap.why;
 const rate=document.getElementById('playbackRate');
 const vol=document.getElementById('playbackVolume');
 const mute=document.getElementById('playbackMuteBtn');
 if(rate)rate.disabled=!cap.ok;
 if(vol)vol.disabled=!cap.ok;
 if(mute)mute.disabled=!cap.ok;
 try{
  if(k==='hls'){const v=document.getElementById('hlsv');
   if(rate)rate.value=String(v.playbackRate);
   if(vol)vol.value=String(Math.round(v.volume*100));
   if(mute)mute.textContent=v.muted?'取消靜音':'靜音'}
  else if(k==='youtube'&&ytPlayer&&ytPlayer.getPlaybackRate){
   if(rate)rate.value=String(ytPlayer.getPlaybackRate());
   if(vol&&ytPlayer.getVolume)vol.value=String(ytPlayer.getVolume());
   if(mute&&ytPlayer.isMuted)mute.textContent=ytPlayer.isMuted()?'取消靜音':'靜音'}
 }catch(e){}
 const sub=document.getElementById('playbackSubtitleBtn');
 if(sub)sub.textContent='翻譯字幕：'+(subtitleVisible?'開':'關');
 const ovb=document.getElementById('playbackOverlayBtn');
 if(ovb)ovb.textContent='聊天疊加：'+(overlayWanted()?'開':'關');
 const cc=document.getElementById('playbackCcNote');
 if(cc)cc.textContent=k==='youtube'
  ?'官方字幕（CC）：YouTube 嵌入已帶字幕語言偏好（cc_load_policy）；開/關官方字幕請按播放器自己的 CC 按鈕（我方按鈕已移開、不會擋住），或開啟官方頁面設定。'
  :k==='bilibili'
  ?'官方字幕（CC）：Bilibili 官方字幕在播放器自己的字幕選單開/關（我方按鈕已移開、不會擋住）；本頁翻譯字幕另走官方軌翻譯或音訊辨識。'
  :k==='twitch'
  ?'官方字幕（CC）：Twitch 嵌入的字幕開關在播放器自己的設定裡（我方按鈕已移開、不會擋住）。'
  :'官方字幕（CC）：開關在播放器自己的 CC 按鈕（我方按鈕已移開、不會擋住）。';
 const qn=document.getElementById('playbackQualityNow');
 if(qn){let now='';
  try{
   if(k==='youtube'&&ytPlayer&&ytPlayer.getPlaybackQuality){
    const q=ytPlayer.getPlaybackQuality();
    if(q&&q!=='unknown')now='目前嵌入畫質（播放器回報）：'+q+'（自動畫質會依網速變動）'}
   else if(k==='hls'){const v=document.getElementById('hlsv');
    if(v&&v.videoWidth)now='目前影片解析度：'+v.videoWidth+'×'+v.videoHeight}
  }catch(e){}
  qn.textContent=now||'目前畫質/解析度讀不到（嵌入播放器未回報），不假造數字；以播放器齒輪顯示為準。'}}
function setPlaybackRate(v){
 const rate=parseFloat(v),k=playbackKind();
 try{
  if(k==='hls'){document.getElementById('hlsv').playbackRate=rate}
  else if(k==='youtube'&&ytPlayer&&ytPlayer.setPlaybackRate){
   ytPlayer.setPlaybackRate(rate);
   setTimeout(()=>{try{
    const now=ytPlayer.getPlaybackRate();
    if(now&&Math.abs(now-rate)>0.01)
     document.getElementById('playbackCapNote').textContent=
      '已要求 '+rate+'×，播放器目前回報 '+now+'×（直播可能不支援此速度）；以播放器實際速度為準。';
    refreshPlaybackPanel()}catch(e){}},400);return}
 }catch(e){}
 refreshPlaybackPanel()}
function setPlaybackVolume(v){
 const vol=Math.max(0,Math.min(100,parseInt(v,10)||0)),k=playbackKind();
 try{
  if(k==='hls'){const el=document.getElementById('hlsv');
   el.volume=vol/100;if(vol>0)el.muted=false}
  else if(k==='youtube'&&ytPlayer&&ytPlayer.setVolume){
   ytPlayer.setVolume(vol);if(vol>0&&ytPlayer.unMute)ytPlayer.unMute()}
 }catch(e){}}
function togglePlaybackMute(){
 const k=playbackKind();
 try{
  if(k==='hls'){const el=document.getElementById('hlsv');el.muted=!el.muted}
  else if(k==='youtube'&&ytPlayer&&ytPlayer.isMuted){
   if(ytPlayer.isMuted())ytPlayer.unMute();else ytPlayer.mute()}
 }catch(e){}
 setTimeout(refreshPlaybackPanel,200)}
function openOfficialPage(){
 const u=(document.getElementById('url').value||'').trim()||currentUrl;
 if(!u){alert('尚未載入影片，先貼連結載入，再開啟官方頁面調畫質/CC');return}
 window.open(u,'_blank','noopener')}
// 發言三條路：①複製譯文 ②複製並開啟官方平台 ③登入發言本版未內建（見卡片說明）
async function translateChatSend(){const text=document.getElementById('chatSendText').value.trim();
 const msg=document.getElementById('chatSendMsg');
 if(!text){msg.textContent='請先輸入要說的話。';return}
 msg.textContent='翻譯草稿中…（只預覽，不會自動送出）';
 try{const d=await api('/api/chat/draft',{method:'POST',body:JSON.stringify(
   {text,source_lang:document.getElementById('chatSendSource').value,
    target_lang:document.getElementById('chatSendLang').value,
    tone:document.getElementById('chatSendTone').value})});
  document.getElementById('chatSendTranslated').value=d.translated||'';
  msg.textContent=`草稿預覽完成（語氣：${d.tone_label||''}，引擎：${d.via||''}）。確認/編輯後按「複製譯文」或「複製並開啟官方平台」貼上送出；不會自動送出。`+(d.warning||'')}
 catch(e){msg.innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>'}}
async function copyChatSend(){const t=document.getElementById('chatSendTranslated').value.trim()
  ||document.getElementById('chatSendText').value.trim();
 if(!t){document.getElementById('chatSendMsg').textContent='還沒有譯文，請先翻譯預覽。';return false}
 await copyText(t);
 document.getElementById('chatSendMsg').textContent='已複製譯文，貼到官方聊天室送出即可。';
 return true}
async function copyAndOpenOfficial(){const url=document.getElementById('url').value.trim()||currentUrl;
 if(!url){alert('請先貼上或搜尋點選直播連結');return}
 if(await copyChatSend()){window.open(url,'_blank','noopener');
  document.getElementById('chatSendMsg').textContent=
   '已複製並開啟官方平台新分頁，在官方聊天室貼上送出即可（免登入本程式）。'}}


/* v1.6.17 一鍵本地模型自我測試 */
let selftestTimer=null;
function renderSelftest(st){
 const box=document.getElementById('selftestResult');if(!box||!st)return;
 const icons={ok:'✅',fail:'❌',running:'⏳',pending:'•',skipped:'⏭'};
 let html='';
 if(st.verdict_label)html+='<div style="font-size:1.1em;font-weight:700;margin:6px 0">'+escapeHtml(st.verdict_label)+'</div>';
 (st.steps||[]).forEach(step=>{
  html+='<div class="step">'+(icons[step.status]||'•')+' <b>'+escapeHtml(step.name||step.label||'')+'</b>'
   +(step.ms!=null?'（'+(step.ms/1000).toFixed(1)+' 秒）':'')
   +((step.detail||step.message)?'<br>'+escapeHtml(step.detail||step.message):'');
  if(step.text)html+='<br>辨識原文：'+escapeHtml(step.text);
  if(step.expected)html+='<br>預期內容：'+escapeHtml(step.expected);
  if(step.translated)html+='<br>譯文：'+escapeHtml(step.translated);
  if(step.error_detail)html+='<details><summary>診斷詳情（原始錯誤）</summary>'+escapeHtml(step.error_detail)+'</details>';
  html+='</div>'});
 box.innerHTML=html||'測試準備中…';
 document.getElementById('selftestBtn').disabled=!!st.running;
 document.getElementById('selftestCancelBtn').classList.toggle('hidden',!st.running);
 if(!st.running&&selftestTimer){clearInterval(selftestTimer);selftestTimer=null}}
async function pollSelftest(){
 try{const d=await api('/api/selftest/status');renderSelftest(d.selftest)}
 catch(e){if(selftestTimer){clearInterval(selftestTimer);selftestTimer=null}
  document.getElementById('selftestResult').innerHTML='<span class="err">自我測試狀態讀取失敗（'+escapeHtml(e.message)+'）。下一步：確認本地版還在執行，重新整理後再測。</span>'}}
async function startSelftest(){
 const box=document.getElementById('selftestResult');
 box.textContent='自我測試啟動中…（不需麥克風；模型載入可能要幾秒到幾十秒）';
 try{const d=await api('/api/selftest/start',{method:'POST',body:'{}'});
  if(d.ok===false){box.innerHTML='<span class="err">'+escapeHtml(d.message||'無法開始自我測試')+'</span>';return}
  renderSelftest(d.selftest||{running:true,steps:[]});
  clearInterval(selftestTimer);selftestTimer=setInterval(pollSelftest,800);pollSelftest();
 }catch(e){box.innerHTML='<span class="err">自我測試啟動失敗（'+escapeHtml(e.message)+'）。下一步：確認本地版還在執行後重試。</span>'}}
async function cancelSelftest(){
 try{const d=await api('/api/selftest/cancel',{method:'POST',body:'{}'});
  document.getElementById('selftestResult').innerHTML+='<br>'+escapeHtml(d.message||'已要求取消');
  pollSelftest();
 }catch(e){alert('取消失敗：'+e.message)}}

/* v1.6.17 影片留言讀取＋翻譯 */
let commentsLoading=false;
let commentsState={platform:'',url:'',sort:'hot',token:'',nextCursor:null,emptyNote:'',
 apiKey:'',clientVersion:'',aid:null,showTranslated:true,items:[]};
function commentsPlatform(url){
 if(/youtube\.com|youtu\.be/i.test(url))return 'youtube';
 if(/bilibili\.com|b23\.tv|^BV[0-9A-Za-z]+$|^av\d+$/i.test(url.trim()))return 'bilibili';
 if(/twitch\.tv/i.test(url))return 'twitch';
 return embedPlatform||''}
function commentHtml(c,idx){
 const showTr=commentsState.showTranslated&&c.translated;
 const main=showTr?c.translated:c.text;
 let h='<div class="comment"><div class="meta"><span class="author">'+escapeHtml(c.author||'（未知作者）')+'</span>'
  +(c.pinned?' <span class="pin">置頂</span>':'')+(c.creator?' <span class="pin">作者</span>':'')
  +(c.time_label?' · '+escapeHtml(c.time_label):'')
  +(c.likes!==''&&c.likes!=null?' · 👍 '+escapeHtml(String(c.likes)):'')
  +(c.reply_count?' · '+c.reply_count+' 則回覆':'')+'</div>'
  +'<div class="ctext">'+escapeHtml(main||'')+'</div>';
 if(showTr&&c.text&&c.text!==c.translated)h+='<div class="orig">原文：'+escapeHtml(c.text)+'</div>';
 if(!commentsState.showTranslated&&c.translated)h+='<div class="orig">譯文：'+escapeHtml(c.translated)+'</div>';
 if((c.reply_count>0||c.replies_token||c.root_id)&&idx!=null)
  h+='<button class="ghost" style="margin-top:6px" onclick="loadCommentReplies('+idx+',this)">展開回覆串</button>'
   +'<div class="replies hidden" id="commentReplies'+idx+'"></div>';
 return h+'</div>'}
function renderComments(){
 document.getElementById('commentsList').innerHTML=commentsState.items.length?
  commentsState.items.map((c,i)=>commentHtml(c,i)).join('')
  :'<div class="mut" style="padding:10px 6px">'+escapeHtml(commentsState.emptyNote||'目前沒有留言可顯示。')+'</div>';
 document.getElementById('commentsLangBtn').textContent=
  '顯示：'+(commentsState.showTranslated?'譯文':'原文')}
function toggleCommentsLang(){
 commentsState.showTranslated=!commentsState.showTranslated;renderComments()}
async function loadComments(reset){
 if(commentsLoading)return;commentsLoading=true;
 try{await loadCommentsInner(reset)}finally{commentsLoading=false}}
async function translateCommentsLater(items){
 if(!items||!items.length)return;
 try{const d=await api('/api/comments/translate',{method:'POST',
   body:JSON.stringify({comments:items.map(c=>({id:c.id,text:c.text}))})});
  const byId={};(d.comments||[]).forEach(c=>{byId[c.id]=c.translated||''});
  let changed=false;
  commentsState.items.forEach(c=>{if(byId[c.id]&&c.translated!==byId[c.id]){c.translated=byId[c.id];changed=true}});
  commentsState.items.forEach(c=>{(c._replies||[]).forEach(r=>{if(byId[r.id]){r.translated=byId[r.id];changed=true}})});
  if(changed)renderComments();
  const st=document.getElementById('commentsStatus');
  if(d.translate&&d.translate.note)st.textContent=st.textContent.replace(/原文已載入，譯文翻譯中… ?/,'')+' '+d.translate.note;
 }catch(e){const st=document.getElementById('commentsStatus');
  st.textContent=st.textContent.replace(/原文已載入，譯文翻譯中… ?/,'')+' 譯文補翻失敗（'+e.message+'），原文保留，可重新載入留言再試。'}}
async function loadCommentsInner(reset){
 const st=document.getElementById('commentsStatus');
 const url=document.getElementById('url').value.trim()||currentUrl;
 if(reset){commentsState={platform:commentsPlatform(url),url,
   sort:document.getElementById('commentsSort').value,token:'',
   nextCursor:null,apiKey:'',clientVersion:'',aid:null,emptyNote:'',
   showTranslated:commentsState.showTranslated,items:[]};
  document.getElementById('commentsList').innerHTML=''}
 if(!url){st.innerHTML='<span class="err">還沒有載入影片：請先在上方貼上 YouTube/Bilibili 連結並載入，再讀留言。</span>';
  document.getElementById('url').focus();return}
 if(commentsState.platform==='twitch'){
  st.textContent='Twitch 沒有影片留言區，不適用留言讀取；直播聊天請用上方聊天室翻譯。';return}
 if(!commentsState.platform){
  st.innerHTML='<span class="err">辨識不到平台：留言支援 YouTube 與 Bilibili 影片連結。</span>';return}
 st.textContent='讀取留言中…（原文先顯示，譯文後補）';
 try{const d=await api('/api/comments',{method:'POST',body:JSON.stringify({
   platform:commentsState.platform,url:commentsState.url,sort:commentsState.sort,
   token:reset?'':commentsState.token,
   next_cursor:reset?null:commentsState.nextCursor,translate:false,
   api_key:commentsState.apiKey,client_version:commentsState.clientVersion})});
  const page=d.page||{};
  commentsState.token=page.next_token||'';
  commentsState.nextCursor=page.next_cursor;
  commentsState.apiKey=page.api_key||commentsState.apiKey;
  commentsState.clientVersion=page.client_version||commentsState.clientVersion;
  if(page.aid)commentsState.aid=page.aid;
  const _seen=new Set(commentsState.items.map(c=>c.id));
  const _new=(page.comments||[]).filter(c=>c.text&&!_seen.has(c.id));
  commentsState.items=commentsState.items.concat(_new);
  commentsState.emptyNote=page.note||'目前沒有讀到留言（可能尚無留言，或留言區已關閉/審核中）。';
  renderComments();translateCommentsLater(_new);
  const total=page.total_label||(page.all_count!=null?'共 '+page.all_count+' 則':'');
  st.textContent=(page.note||('已載入 '+commentsState.items.length+' 則留言'+(total?'（'+total+'）':'')+'。'))
   +((page.translate&&page.translate.note)?' '+page.translate.note:'');
  const more=!!(commentsState.token||commentsState.nextCursor!=null);
  document.getElementById('commentsMoreBtn').classList.toggle('hidden',!more);
 }catch(e){st.innerHTML='<span class="err">留言讀取失敗：'+escapeHtml(e.message)+'</span><br>下一步：確認連結是公開影片、稍後重試；Bilibili 412/風控時可到官方頁看留言，本程式不繞風控。'}}
async function loadCommentReplies(idx,btn){
 const c=commentsState.items[idx];const box=document.getElementById('commentReplies'+idx);
 if(!c||!box)return;
 if(!box.classList.contains('hidden')){box.classList.add('hidden');btn.textContent='展開回覆串';return}
 box.classList.remove('hidden');btn.textContent='收合回覆串';
 if(c._replies){box.innerHTML=c._replies.map(r=>commentHtml(r,null)).join('');return}
 box.innerHTML='<span class="mut">讀取回覆中…</span>';
 try{const d=await api('/api/comments/replies',{method:'POST',body:JSON.stringify({
   platform:commentsState.platform,token:c.replies_token||'',
   api_key:commentsState.apiKey,client_version:commentsState.clientVersion,
   aid:commentsState.aid,root_id:c.root_id||c.id,translate:false})});
  const page=d.page||{};const _rs=new Set();c._replies=(page.comments||[]).filter(r=>r.text&&!_rs.has(r.id)&&_rs.add(r.id));
  box.innerHTML=c._replies.length?c._replies.map(r=>commentHtml(r,null)).join('')
   :'<span class="mut">'+escapeHtml(page.note||'這串目前沒有可讀的回覆。')+'</span>';
  if(c._replies.length)translateCommentsLater(c._replies).then(()=>{
   if(!box.classList.contains('hidden'))box.innerHTML=c._replies.map(r=>commentHtml(r,null)).join('')});
 }catch(e){box.innerHTML='<span class="err">回覆讀取失敗：'+escapeHtml(e.message)+'。下一步：稍後再展開一次。</span>'}}
async function commentPostPreview(){
 const msg=document.getElementById('commentPostMsg');
 const text=document.getElementById('commentPostText').value.trim();
 if(!text){msg.textContent='請先輸入要發的留言。';return}
 if(commentsState.platform!=='bilibili'||!commentsState.aid){
  msg.innerHTML='<span class="err">發留言目前支援 Bilibili：請先載入 Bilibili 影片並按「載入留言」，再發留言。YouTube 發言請用上方聊天發言①②複製開官方。</span>';return}
 if(!confirm('預覽確認：將以你的 Bilibili 帳號發表留言：\n\n'+text+'\n\n確定送出？')){msg.textContent='已取消，沒有送出。';return}
 msg.textContent='留言送出中…';
 try{const d=await api('/api/comments/post',{method:'POST',body:JSON.stringify(
   {aid:commentsState.aid,message:text,confirm:true})});
  msg.textContent=d.note||'留言已送出。';document.getElementById('commentPostText').value='';
 }catch(e){msg.innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>'}}

/* v1.6.17 Bilibili QR 掃碼登入 */
let biliQrTimer=null,biliQrDeadline=0;
function renderBiliAuth(a){
 if(!a)return;
 const st=document.getElementById('biliAuthStatus');
 const state=a.state||(a.logged_in?'unverified':'logged_out');
 st.textContent=state==='logged_in'?('Bilibili 已登入'+(a.uname?'（'+a.uname+'）':'')
   +'：官方 CC/AI 字幕軌、留言/彈幕發言可用（嵌入播放器不受 QR 登入影響）。session 保存：'+(a.storage||'本機')+'。'+(a.note||''))
  :state==='expired'?('Bilibili 登入已失效，需重新掃碼登入。'+(a.note||''))
  :state==='unverified'?('Bilibili 登入狀態未確認（不宣稱已登入）：'+(a.note||'按「重新確認登入狀態」。'))
  :(a.note||'尚未登入 Bilibili：掃碼登入後可用官方字幕軌與留言/彈幕發言；不登入也能匿名播放、搜尋、讀留言與彈幕。');
 document.getElementById('biliLogoutBtn').classList.toggle('hidden',!(a.logged_in||a.state==='unverified'));
 document.getElementById('biliQrBtn').textContent=a.logged_in?'重新掃碼登入 Bilibili':'QR 掃碼登入 Bilibili'}
async function loadBiliAuth(verify){
 try{const d=await api('/api/bilibili/auth/status'+(verify?'?verify=1':''));
  renderBiliAuth(d.auth)}
 catch(e){document.getElementById('biliAuthStatus').innerHTML=
  '<span class="err">Bilibili 登入狀態讀取失敗（'+escapeHtml(e.message)+'）。</span>下一步：重新整理頁面；匿名播放/搜尋/留言仍可先用。'}}
async function biliQrStart(){
 const area=document.getElementById('biliQrArea');
 const msg=document.getElementById('biliQrMsg');
 area.classList.remove('hidden');msg.textContent='產生登入 QR 中…';
 try{const d=await api('/api/bilibili/auth/qr',{method:'POST',body:'{}'});
  document.getElementById('biliQrSvg').innerHTML=d.qr.qr_svg||'';
  biliQrDeadline=Date.now()+(d.qr.expires_in||180)*1000;
  msg.textContent=(d.qr.note||'')+'（剩餘 '+Math.round((biliQrDeadline-Date.now())/1000)+' 秒）';
  clearInterval(biliQrTimer);biliQrTimer=setInterval(biliQrPoll,2000);
 }catch(e){msg.innerHTML='<span class="err">QR 產生失敗：'+escapeHtml(e.message)+'</span>'}}
async function biliQrPoll(){
 const msg=document.getElementById('biliQrMsg');
 const left=Math.max(0,Math.round((biliQrDeadline-Date.now())/1000));
 try{const d=await api('/api/bilibili/auth/poll',{method:'POST',body:'{}'});
  const poll=d.poll||{};
  msg.textContent=(poll.message||'')+(poll.status==='waiting_scan'||poll.status==='waiting_confirm'
   ?'（QR 剩餘 '+left+' 秒）':'');
  if(poll.status==='done'){clearInterval(biliQrTimer);
   document.getElementById('biliQrArea').classList.add('hidden');
   renderBiliAuth(poll.auth);loadBiliAuth(true)}
  else if(poll.status==='expired'||poll.status==='error'||poll.status==='idle'||poll.status==='unverified'){
   clearInterval(biliQrTimer);if(poll.auth)renderBiliAuth(poll.auth);loadBiliAuth(true)}
 }catch(e){msg.innerHTML='<span class="err">登入狀態查詢失敗（'+escapeHtml(e.message)+'）：下一輪自動重試；若持續失敗，請重新產生 QR。</span>'}}
async function reloadBiliPlayer(){
 if(!biliInfo){alert('還沒有載入 Bilibili 影片：請先貼上連結載入，再重載播放器。');return}
 try{await reloadBiliEmbed();
  document.getElementById('biliSubMsg').textContent='播放器已重載（以目前計時位置）。若仍跳登入/30 秒試看：確認同一瀏覽器已登入 bilibili.com，或在播放器降 480P/360P，或改官方頁播放。'}
 catch(e){alert('重載播放器失敗：'+e.message+'。下一步：稍後再按一次，或官方頁播放。')}}
async function biliLogout(){
 if(!confirm('登出 Bilibili？本機 session 會清除，回到匿名模式（播放/搜尋/留言/彈幕照常）。'))return;
 try{const d=await api('/api/bilibili/auth/logout',{method:'POST',body:'{}'});
  alert(d.note||'已登出。');loadBiliAuth(false);
 }catch(e){alert('登出失敗：'+e.message+'。下一步：重新整理後再試。')}}
async function biliDanmakuPreview(){
 const msg=document.getElementById('biliDanmakuMsg');
 const text=document.getElementById('biliDanmakuText').value.trim();
 if(!text){msg.textContent='請先輸入要發的彈幕。';return}
 const cid=biliInfo&&(biliInfo.cid||(biliInfo.pages&&biliInfo.pages[0]&&biliInfo.pages[0].cid));
 if(!cid){msg.innerHTML='<span class="err">讀不到目前影片 cid：請先載入 Bilibili 影片再發彈幕。</span>';return}
 const sec=Math.floor(typeof biliClockPos==='function'?biliClockPos():0);
 if(!confirm('預覽確認：將以你的 Bilibili 帳號在影片 '+sec+' 秒位置發彈幕：\n\n'+text+'\n\n確定送出？')){
  msg.textContent='已取消，沒有送出。';return}
 msg.textContent='彈幕送出中…';
 try{const d=await api('/api/bilibili/danmaku/post',{method:'POST',body:JSON.stringify(
   {cid,message:text,progress_ms:sec*1000,confirm:true})});
  msg.textContent=d.note||'彈幕已送出。';document.getElementById('biliDanmakuText').value='';
 }catch(e){msg.innerHTML='<span class="err">'+escapeHtml(e.message)+'</span>'}}
function chatLoginSendInfo(){
 const msg=document.getElementById('chatSendMsg');
 msg.innerHTML='③ 登入發言各平台狀態：<b>YouTube/Google</b> 直接發言未內建（需自建 Google OAuth 用戶端＋審核，本版不內建共用憑證）→請用①複製譯文或②複製並開啟官方平台貼上；'
  +'<b>Twitch</b> 官方登入可用於搜尋（搜尋卡逐步引導自建 Client ID），直接發言尚未接上→請用①②；'
  +'<b>Bilibili</b> 已可 QR 掃碼登入（影片頁 Bilibili 列），登入後在留言區發留言、彈幕列發彈幕，皆預覽確認才送出。';
 msg.scrollIntoView({behavior:'smooth',block:'center'})}


init().catch(e=>document.getElementById('pipeStatus').textContent='初始化失敗：'+e.message);
</script></body></html>"""

HTML = HTML.replace("__VERSION__", VERSION)  # 版號單一真相來源

# ---------- HTTP 伺服器 ----------
class App:
    def __init__(self, lan=False, token=""):
        self.lan = lan; self.token = token

def make_handler(app):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        # 空間版（https 頁面）瀏覽器直連本地 Whisper 的端點：允許任意 Origin，
        # 安全性靠 X-Lan-Token（--lan 一律驗、localhost 不豁免），不靠 Origin 白名單。
        CORS_ANY_ORIGIN_PATHS = {"/api/extension/translate",
                                 "/api/extension/transcribe", "/api/status",
                                 "/api/extension/stream/start",
                                 "/api/extension/stream/subtitles",
                                 "/api/extension/stream/stop",
                                 "/api/extension/chat/start",
                                 "/api/extension/chat/messages",
                                 "/api/extension/chat/stop",
                                 "/api/extension/chat/position",
                                 "/api/extension/comments"}
        def _cors_origin(self):
            origin = self.headers.get("Origin") or ""
            if not origin:
                return ""
            path = urllib.parse.urlparse(self.path).path
            if path in self.CORS_ANY_ORIGIN_PATHS:
                return origin
            if origin.startswith(("moz-extension://", "chrome-extension://")):
                return origin
            return ""
        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            data = body if isinstance(body, bytes) else body.encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            origin = self._cors_origin()
            if origin:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Lan-Token, X-Token")
                # Private Network Access：https 頁面連 127.0.0.1/區網 IP 的 preflight 需此回應
                self.send_header("Access-Control-Allow-Private-Network", "true")
                self.send_header("Access-Control-Max-Age", "86400")
                self.send_header("Vary", "Origin, Access-Control-Request-Private-Network")
            self.end_headers(); self.wfile.write(data)
        def _json(self, obj, code=200):
            self._send(code, json.dumps(obj, ensure_ascii=False))
        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if not n: return {}
            try: return json.loads(self.rfile.read(n).decode("utf-8", "ignore"))
            except Exception: return {}
        def _authed(self, qs):
            if not app.lan: return True
            if self.client_address[0] in ("127.0.0.1", "::1"): return True
            tok = self.headers.get("X-Lan-Token") or self.headers.get("X-Token") or (qs.get("token") or [""])[0]
            return secrets.compare_digest(tok, app.token)
        def _ext_authed(self):
            # 插件端點在 --lan 模式一律驗 token（不因 localhost 放行），避免區網他人冒用供應商額度
            if not app.lan: return True
            tok = self.headers.get("X-Lan-Token") or self.headers.get("X-Token") or ""
            return bool(app.token) and secrets.compare_digest(tok, app.token)
        def _status_authed(self, qs):
            # /api/status 開放任意 Origin CORS 後：跨來源請求（空間版/插件，Origin 與
            # Host 不同）一律驗 token、localhost 不豁免，避免任意網站讀取設定狀態；
            # 同源本地 UI（Origin 與 Host 相同或無 Origin）維持原 _authed 行為。
            origin = self.headers.get("Origin") or ""
            if origin:
                host = self.headers.get("Host") or ""
                if urllib.parse.urlparse(origin).netloc != host:
                    return self._ext_authed()
            return self._authed(qs)
        def do_OPTIONS(self):
            u = urllib.parse.urlparse(self.path)
            if (u.path in self.CORS_ANY_ORIGIN_PATHS or self._cors_origin()
                    or u.path.startswith("/api/extension/")):
                return self._send(204, b"")
            return self._json({"error": "not found"}, 404)
        def _ext_cfg(self, body, cfg):
            cfg = dict(cfg)
            target = body.get("target_lang") or cfg.get("target_lang")
            if target not in LANGS:
                raise ValueError(f"不支援的目標語言：{target}")
            cfg["target_lang"] = target
            source = body.get("source_lang") or cfg.get("source_lang") or "auto"
            if source != "auto" and source not in LANGS and not re.fullmatch(r"[a-z]{2,3}(-[A-Za-z]{2,4})?", str(source)):
                raise ValueError(f"不支援的來源語言：{source}")
            cfg["source_lang"] = source
            return cfg
        def _ext_translate(self, body, cfg):
            text = (body.get("text") or "").strip()
            if not text: return self._json({"error": "沒有要翻譯的文字"}, 400)
            try: cfg = self._ext_cfg(body, cfg)
            except ValueError as e: return self._json({"error": str(e)}, 400)
            if not translate_available(cfg):
                return self._json({"error": "尚未設定翻譯供應商：請在本地版設定頁選擇 OpenAI 相容端點（含 Ollama/LM Studio）或 LibreTranslate 後再用插件翻譯"}, 400)
            EXT_DIAG.begin(cfg); t0 = time.time()
            try: translated = translate_watchdog(text, cfg)
            except WatchdogTimeout as e:
                return self._json({"ok": False, "error": str(e), "timeout": True,
                                   "diagnostics": EXT_DIAG.snapshot()}, 504)
            except Exception as e:
                EXT_DIAG.update(last_error=str(e))
                return self._json({"ok": False, "error": f"翻譯失敗：{e}",
                                   "diagnostics": EXT_DIAG.snapshot()}, 502)
            if not translated: return self._json({"error": "翻譯供應商回傳空譯文"}, 502)
            return self._json({"ok": True, "translated": translated, "translation": translated,
                               "source_text": text, "target_lang": cfg["target_lang"],
                               "source_lang": cfg["source_lang"],
                               "translate_provider": cfg.get("translate_provider"),
                               "diagnostics": EXT_DIAG.snapshot(),
                               "ms": int((time.time() - t0) * 1000)})
        def _ext_index_translate(self, body, cfg):
            """插件 Index-Translate 代理：插件直連會被 extension Origin
            WAF 412 擋下，改由本地版後端以自訂 UA 呼叫（不移除 Origin、
            不繞風控；區網 token 保護）。文字會送 Bilibili。"""
            try:
                cfg = self._ext_cfg(body, cfg)
            except ValueError as e:
                return self._json({"error": str(e)}, 400)
            if body.get("ping"):
                return self._json({"ok": True, "endpoint":
                    "https://index-translate.bilibili.com/v1",
                    "model": "Index-Translate-35B-A3B", "key_required": False,
                    "note": "代理就緒：文字會送 Bilibili，額度/限流/可用性"
                            "無保證，失敗退回既有引擎。"})
            texts = body.get("texts")
            if isinstance(texts, list):
                texts = [str(t).strip() for t in texts if str(t).strip()][:20]
            else:
                text = (body.get("text") or "").strip()
                texts = [text] if text else []
            if not texts:
                return self._json({"error": "沒有要翻譯的文字"}, 400)
            prompt_kind = body.get("prompt_kind") or "subtitle"
            if prompt_kind not in ("subtitle", "chat", "text"):
                prompt_kind = "subtitle"
            index_cfg = apply_provider_template(dict(cfg), "bilibili-index")
            index_cfg["target_lang"] = cfg["target_lang"]
            index_cfg["source_lang"] = cfg["source_lang"]
            index_cfg["fallback_order"] = "cloud_only"
            t0 = time.time()
            try:
                if len(texts) == 1:
                    translated = [translate_with_fallback(
                        texts[0], cfg["source_lang"], cfg["target_lang"],
                        index_cfg, prompt_kind=prompt_kind)[0]]
                else:
                    translated = TRANSLATOR.translate_batch(texts, index_cfg)
                via, warning = "index-translate", ""
            except Exception as e:
                if is_index_translate(cfg) or not translate_available(cfg):
                    return self._json({"ok": False,
                        "error": f"Index-Translate 代理翻譯失敗：{e}。"
                                 "額度/限流/可用性無保證；請稍後再試或在"
                                 "本地版設定既有翻譯引擎作備援。"}, 502)
                try:
                    translated = [translate_with_fallback(
                        t, cfg["source_lang"], cfg["target_lang"], cfg,
                        prompt_kind=prompt_kind)[0] for t in texts]
                except Exception as e2:
                    return self._json({"ok": False,
                        "error": f"Index-Translate 失敗（{e}），退回既有"
                                 f"引擎也失敗：{e2}"}, 502)
                via = "existing"
                warning = f"Index-Translate 失敗（{e}），已退回既有引擎"
            return self._json({"ok": True, "translated": translated[0]
                               if len(translated) == 1 else translated,
                               "translations": translated, "via": via,
                               "warning": warning,
                               "target_lang": cfg["target_lang"],
                               "note": "文字已送 Bilibili Index-Translate"
                                       "（免金鑰公開 API，額度/限流/可用性無保證）"
                                       if via == "index-translate" else "",
                               "ms": int((time.time() - t0) * 1000)})
        def _ext_transcribe(self, body, cfg):
            try: cfg = effective_stt_cfg(self._ext_cfg(body, cfg))
            except ValueError as e: return self._json({"error": str(e)}, 400)
            if cfg.get("stt_provider") in (None, "none", ""):
                return self._json({"error": "尚未設定 STT 語音辨識供應商：請在本地版設定頁選擇 faster-whisper / whisper.cpp / OpenAI 相容端點後再用插件辨識"}, 400)
            if not translate_available(cfg):
                return self._json({"error": "尚未設定翻譯供應商：請在本地版設定頁選擇 OpenAI 相容端點（含 Ollama/LM Studio）或 LibreTranslate 後再用插件翻譯"}, 400)
            b64 = body.get("audio_base64") or ""
            if isinstance(b64, str) and b64.startswith("data:") and "," in b64:
                b64 = b64.split(",", 1)[1]
            if not b64: return self._json({"error": "沒有收到音訊（audio_base64 為空）"}, 400)
            try: audio = base64.b64decode(b64, validate=True)
            except Exception: return self._json({"error": "audio_base64 不是有效的 base64"}, 400)
            if not audio: return self._json({"error": "音訊為空"}, 400)
            if len(audio) > 15 * 1024 * 1024:
                return self._json({"error": "音訊塊過大（上限 15MB），請縮短切塊秒數"}, 400)
            mime = (body.get("mime") or "audio/webm").split(";")[0].strip().lower()
            ext = {"audio/webm": ".webm", "audio/ogg": ".ogg", "audio/wav": ".wav",
                   "audio/x-wav": ".wav", "audio/mpeg": ".mp3", "audio/mp3": ".mp3",
                   "audio/mp4": ".m4a", "audio/x-m4a": ".m4a"}.get(mime, ".webm")
            EXT_DIAG.begin(cfg)
            _rms = int(wav_rms(audio) * 32768) if ext == ".wav" else 0
            EXT_DIAG.update(capture_rms=_rms, capture_rms_max=_rms,
                            captured_seconds=5.0, speech_seconds=5.0 if _rms else 0.0)
            EXT_DIAG.add(chunks_sent=1)
            t0 = time.time()
            with tempfile.TemporaryDirectory(prefix="ailt-ext-") as td:
                src = Path(td) / ("chunk" + ext); src.write_bytes(audio)
                path = str(src)
                if ext != ".wav":
                    ffmpeg = find_tool("ffmpeg")
                    if ffmpeg:
                        wav = Path(td) / "chunk.wav"
                        r = subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(src),
                                            "-ar", "16000", "-ac", "1", str(wav)],
                                           capture_output=True, text=True, timeout=60)
                        if r.returncode == 0 and wav.exists(): path = str(wav)
                        elif cfg.get("stt_provider") != "openai":
                            return self._json({"error": "ffmpeg 無法轉換插件音訊：" + (r.stderr or "")[:200]}, 400)
                    elif cfg.get("stt_provider") != "openai":
                        return self._json({"error": "插件音訊不是 wav 且本地版找不到 ffmpeg 轉換：請到本地版元件頁下載 ffmpeg，或把 STT 改為 OpenAI 相容端點"}, 400)
                # 無聲把關：插件擷取到錯誤頁/靜音時不送辨識，防幻覺字幕
                if path.endswith(".wav"):
                    _stats = wav_speech_stats(Path(path).read_bytes())
                    _rms = int(_stats["rms"] * 32768)
                    EXT_DIAG.update(capture_rms=_rms, capture_rms_max=_rms,
                                    captured_seconds=_stats["duration_s"],
                                    speech_seconds=_stats["speech_s"])
                    if not chunk_has_speech(_stats):
                        EXT_DIAG.add(chunks_skipped_silence=1)
                        EXT_DIAG.update(last_error=(
                            "音訊塊語音活動不足（語音約 %.2f 秒），已略過"
                            "不送辨識（防無聲幻覺字幕）" % _stats["speech_s"]))
                        return self._json({
                            "ok": True, "text": "", "translated": "",
                            "translation": "", "partial": False,
                            "silence": True,
                            "note": "本塊幾乎無聲（播放器可能未播放/錯誤頁"
                                    "/靜音），已略過不辨識，不產生幻覺字幕。",
                            "diagnostics": EXT_DIAG.snapshot(),
                            "ms": int((time.time() - t0) * 1000)})
                try: text, lang = stt_watchdog(path, cfg, seg_seconds=5.0)
                except WatchdogTimeout as e:
                    return self._json({"ok": False, "error": str(e), "timeout": True,
                                       "diagnostics": EXT_DIAG.snapshot()}, 504)
                except Exception as e:
                    EXT_DIAG.update(last_error=str(e))
                    return self._json({"ok": False, "error": f"語音辨識失敗：{e}",
                                       "diagnostics": EXT_DIAG.snapshot()}, 502)
            ms = int((time.time() - t0) * 1000)
            # v1.6.8 斷句：插件帶 segment_session 時碎片先合併，partial 先回
            # 原文（不加句點、不送翻譯），定稿才翻譯；未帶者維持整塊定稿。
            seg_info = body.get("segment") or {}
            segmenter = None
            if seg_info.get("session"):
                segmenter = ext_segmenter(str(seg_info["session"])[:64])
                now_s = time.time()
                emitted = segmenter.feed(
                    text, start=now_s - float(seg_info.get("duration_s") or 5),
                    end=now_s,
                    pause_after=seg_info.get("pause_after_s"),
                    final=bool(seg_info.get("final")))
                EXT_DIAG.update(**segmenter.diagnostics())
                if not emitted:
                    return self._json({
                        "ok": True, "partial": True,
                        "text": segmenter.partial, "partial_text": segmenter.partial,
                        "translated": "", "translation": "",
                        "language": lang or "", "target_lang": cfg["target_lang"],
                        "segment": segmenter.diagnostics(),
                        "note": "未完句碎片已合併等待下一塊（partial 原文先顯示）",
                        "diagnostics": EXT_DIAG.snapshot(), "ms": ms})
                text = " ".join(d["text"] for d in emitted)
                seg_reason = emitted[-1]["reason"]
            else:
                seg_reason = "整塊定稿"
            if not text:
                return self._json({"ok": True, "text": "", "translated": "", "translation": "",
                                   "language": lang or "", "target_lang": cfg["target_lang"],
                                   "stt_provider": cfg.get("stt_provider"),
                                   "translate_provider": cfg.get("translate_provider"),
                                   "ms": ms, "note": "未辨識到語音（本塊回傳 0 字）",
                                   "diagnostics": EXT_DIAG.snapshot()})
            try: translated = translate_watchdog(text, cfg)
            except WatchdogTimeout as e:
                return self._json({"ok": False, "error": str(e), "timeout": True, "text": text,
                                   "diagnostics": EXT_DIAG.snapshot()}, 504)
            except Exception as e:
                EXT_DIAG.update(last_error=str(e))
                return self._json({"ok": False, "error": f"翻譯失敗：{e}", "text": text,
                                   "diagnostics": EXT_DIAG.snapshot()}, 502)
            if not translated: return self._json({"error": "翻譯供應商回傳空譯文", "text": text}, 502)
            return self._json({"ok": True, "text": text, "translated": translated,
                               "translated_display": strip_terminal_period(translated),
                               "segment_reason": seg_reason,
                               "segment": segmenter.diagnostics() if segmenter else None,
                               "translation": translated, "language": lang or cfg["source_lang"],
                               "target_lang": cfg["target_lang"], "source_lang": cfg["source_lang"],
                               "stt_provider": cfg.get("stt_provider"),
                               "translate_provider": cfg.get("translate_provider"),
                               "diagnostics": EXT_DIAG.snapshot(),
                               "ms": int((time.time() - t0) * 1000)})
        def _ext_stream_start(self, body, cfg):
            # App 本地版串流模式：電腦抓公開直播音訊辨識翻譯，App 輪詢字幕，不用麥克風
            url = (body.get("url") or "").strip()
            if not valid_url(url):
                return self._json({"ok": False, "error": "連結格式不正確：請貼公開直播連結（http/https）"}, 400)
            try: cfg = self._ext_cfg(body, cfg)  # 複製 cfg 套用語言，不污染全域設定檔
            except ValueError as e: return self._json({"ok": False, "error": str(e)}, 400)
            if PIPE.running:
                return self._json({"ok": False,
                                   "error": "已有一場串流翻譯工作階段進行中，請先停止後再開始",
                                   "session_id": PIPE.session, "status": PIPE.status}, 409)
            missing = provider_readiness(cfg)
            if missing:
                return self._json({"ok": False, "missing": missing,
                                   "error": "還缺：" + "、".join(missing) +
                                            "。請在本地版元件／設定頁補齊後再開始，不會產生假字幕。"}, 400)
            try:
                session = PIPE.start(url, cfg)
            except RuntimeError as e:
                code = 409 if "進行中" in str(e) else 400
                return self._json({"ok": False, "error": str(e)}, code)
            add_history("session", url=url)
            return self._json({"ok": True, "session_id": session,
                               "status": PIPE.status or "啟動中…",
                               "diagnostics": PIPE.diagnostics()})
        def _ext_stream_subtitles(self, qs):
            # 空間版瀏覽器輪詢協定：GET ?since=N（session_id 可選）
            # 回 lines[{index,source,translated,latency_ms}]、next、running、diagnostics
            if not load_config().get("space_stream_enabled", True):
                return self._json({"ok": False,
                                   "error": "本地串流已在本地版「配對」頁關閉，請開啟後再輪詢"}, 403)
            session_id = (qs.get("session_id") or [""])[0]
            if session_id and session_id != PIPE.session:
                return self._json({"ok": False,
                                   "error": "找不到這個工作階段（session_id 不符目前／最近的工作階段），請重新開始串流"}, 404)
            raw_since = (qs.get("since") or ["0"])[0]
            try: since = max(0, int(raw_since))
            except (TypeError, ValueError):
                return self._json({"ok": False, "error": "since 必須是整數（已讀到的行數）"}, 400)
            cues = list(PIPE.cues)  # 快照；工作階段結束後保留到下一個 start，可讀完剩餘字幕
            reset = since > len(cues)  # 新工作階段已開始，輪詢端應把 since 歸零重讀
            lines = [{"index": c.get("index", i), "start": c.get("start", 0),
                      "end": c.get("end", 0), "source": c.get("source", ""),
                      "translated": c.get("translated", ""),
                      "fast_translated": c.get("fast_translated", ""),
                      "refine_status": c.get("refine_status", "fast"),
                      "refine_engine": c.get("refine_engine", ""),
                      "lang": c.get("lang", ""),
                      "latency": c.get("latency"),
                      "latency_ms": int((c.get("latency") or 0) * 1000)}
                     for i, c in enumerate(cues) if i >= since]
            return self._json({"ok": True, "session_id": PIPE.session or "",
                               "running": PIPE.running, "status": PIPE.status,
                               "error": PIPE.error or "", "next": len(cues),
                               "reset": reset, "lines": lines,
                               "diagnostics": PIPE.diagnostics()})
        def _ext_stream_stop(self, body):
            session_id = body.get("session_id") or ""
            if not session_id:
                return self._json({"ok": False, "error": "缺少 session_id"}, 400)
            if not PIPE.session or session_id != PIPE.session:
                return self._json({"ok": False,
                                   "error": "找不到這個工作階段（session_id 不符目前／最近的工作階段）"}, 404)
            if PIPE.running:
                PIPE.stop()  # 保留 session/cues，停止後仍可讀完剩餘字幕
            return self._json({"ok": True, "session_id": PIPE.session, "status": PIPE.status,
                               "diagnostics": PIPE.diagnostics()})
        def _chat_messages(self, qs, extension=False):
            if extension and not load_config().get("space_stream_enabled", True):
                return self._json({"ok": False,
                                   "error": "本地串流已在本地版「配對」頁關閉，請開啟後再輪詢聊天"}, 403)
            session_id = (qs.get("session_id") or [""])[0]
            if session_id and session_id != CHAT.session:
                return self._json({"ok": False,
                                   "error": "找不到這個聊天工作階段（session_id 不符目前／最近的工作階段），請重新開始"}, 404)
            raw_since = (qs.get("since") or ["0"])[0]
            try: since = max(0, int(raw_since))
            except (TypeError, ValueError):
                return self._json({"ok": False, "error": "since 必須是整數（上次回應的 next 游標）"}, 400)
            result = CHAT.messages_since(since)
            snap = CHAT.snapshot()
            return self._json({"ok": True, "session_id": CHAT.session or "",
                               "running": snap["running"], "paused": snap["paused"],
                               "status": snap["status"], "error": snap["error"],
                               "next": result["next"], "reset": result["reset"],
                               "epoch": result["epoch"],
                               "chat_kind": result["chat_kind"],
                               "chat_kind_label": result["chat_kind_label"],
                               "player_offset_ms": result["player_offset_ms"],
                               "replay_mode": result["replay_mode"],
                               "lines": result["lines"], "stats": snap["stats"],
                               "chat": snap})
        def _chat_start(self, body, cfg, extension=False):
            url = (body.get("url") or "").strip()
            if not valid_url(url) and not extract_bilibili_input(url):
                return self._json({"ok": False, "error": "連結格式不正確：請貼 YouTube／Twitch 公開直播或 Bilibili 直播房間連結"}, 400)
            try: cfg = self._ext_cfg(body, cfg)
            except ValueError as e: return self._json({"ok": False, "error": str(e)}, 400)
            if extension and CHAT.running:
                return self._json({"ok": False,
                                   "error": "已有一場聊天翻譯進行中，請先停止後再開始",
                                   "session_id": CHAT.session, "chat": CHAT.snapshot()}, 409)
            try:
                session = CHAT.start(url, cfg, offset_ms=body.get("offset_ms") or 0,
                                     replay_mode=body.get("replay_mode"))
            except ChatSourceError as e:
                return self._json({"ok": False, "error": str(e)}, 400)
            add_history("chat", url=url)
            snap = CHAT.snapshot()
            return self._json({"ok": True, "session_id": session, "chat": snap,
                               "chat_kind": snap["chat_kind"],
                               "chat_kind_label": snap["chat_kind_label"]})
        def _chat_position(self, body, extension=False):
            # 重播播放位置回報：{offset_ms, mode: follow|browse, session_id?}
            if extension and not load_config().get("space_stream_enabled", True):
                return self._json({"ok": False,
                                   "error": "本地串流已在本地版「配對」頁關閉，請開啟後再回報播放位置"}, 403)
            session_id = body.get("session_id") or ""
            if session_id and CHAT.session and session_id != CHAT.session:
                return self._json({"ok": False,
                                   "error": "找不到這個聊天工作階段（session_id 不符），請重新開始"}, 404)
            try:
                result = CHAT.set_position(body.get("offset_ms"), body.get("mode"))
            except ChatSourceError as e:
                return self._json({"ok": False, "error": str(e)}, 400)
            return self._json({"ok": True, **result, "chat": CHAT.snapshot()})
        def _chat_stop(self, body, extension=False):
            session_id = body.get("session_id") or ""
            if extension:
                if not session_id:
                    return self._json({"ok": False, "error": "缺少 session_id"}, 400)
                if not CHAT.session or session_id != CHAT.session:
                    return self._json({"ok": False,
                                       "error": "找不到這個聊天工作階段（session_id 不符目前／最近的工作階段）"}, 404)
            CHAT.stop()
            return self._json({"ok": True, "session_id": CHAT.session, "chat": CHAT.snapshot()})
        def do_GET(self):
            u = urllib.parse.urlparse(self.path); qs = urllib.parse.parse_qs(u.query)
            if u.path == "/api/extension/chat/messages":
                if not self._ext_authed():
                    return self._json({"ok": False, "error": "區網 token 錯誤或未填：請把本地版以 --lan 啟動時主控台顯示的 token 填入 App／插件的本地版設定"}, 401)
                return self._chat_messages(qs, extension=True)
            if u.path == "/api/extension/stream/subtitles":
                if not self._ext_authed():
                    return self._json({"ok": False, "error": "區網 token 錯誤或未填：請把本地版以 --lan 啟動時主控台顯示的 token 填入 App 的本地版設定"}, 401)
                return self._ext_stream_subtitles(qs)
            if u.path == "/":
                return self._send(200, HTML, "text/html; charset=utf-8")
            if u.path == "/api/status" and not self._status_authed(qs):
                return self._json({"error": "區網 token 錯誤或未填：空間版／插件連本地版請帶 X-Lan-Token（本地版以 --lan 啟動時主控台顯示的 token）"}, 401)
            if not self._authed(qs):
                return self._json({"error": "需要區網 token，請用主控台顯示的完整網址開啟"}, 401)
            cfg = load_config()
            try:
                if u.path == "/api/status":
                    return self._json({"version": VERSION, "config": mask_config(cfg),
                                       "missing": provider_readiness(cfg),
                                       "features": feature_status(cfg),
                                       "pipeline": {"running": PIPE.running, "status": PIPE.status,
                                                    "diagnostics": PIPE.diagnostics()},
                                       "chat": CHAT.snapshot()})
                if u.path == "/api/chat/status":
                    return self._json({"ok": True, "chat": CHAT.snapshot()})
                if u.path == "/api/chat/messages":
                    return self._chat_messages(qs)
                if u.path == "/api/features/status":
                    return self._json(feature_status(cfg))
                if u.path == "/api/recommend":
                    src = (qs.get("source_lang") or [cfg.get("source_lang") or "auto"])[0]
                    return self._json({"source_lang": src,
                                       "recommendation": recommend_stt_model(src)})
                if u.path == "/api/components":
                    return self._json(components_status(cfg))
                if u.path == "/api/components/download/status":
                    return self._json(_dl_state)
                if u.path == "/api/models/breeze/status":
                    return self._json(breeze_status())
                if u.path == "/api/history":
                    con = db(); rows = con.execute("SELECT * FROM history ORDER BY id DESC LIMIT 50").fetchall(); con.close()
                    return self._json({"history": [dict(r) for r in rows]})
                if u.path == "/api/cues":
                    return self._json({"cues": PIPE.cues, "session": PIPE.session,
                                       "diagnostics": PIPE.diagnostics()})
                if u.path == "/api/settings/export":
                    return self._json(export_config(cfg))
                if u.path == "/api/cloud/templates":
                    return self._json({"templates": PROVIDER_TEMPLATES,
                                       "fallback_labels": FALLBACK_LABELS,
                                       "cost_note": CLOUD_COST_NOTE})
                if u.path == "/api/models/inventory":
                    return self._json(models_inventory(cfg))
                if u.path == "/api/models/catalog":
                    return self._json({"version": VERSION, "catalog": model_catalog_status(cfg),
                                       "hardware": hardware_profile(cfg),
                                       "vulkan": vulkan_probe(cfg),
                                       "download": dict(_sherpa_dl_state)})
                if u.path == "/api/update/status":
                    return self._json({"ok": True, "update": update_status_snapshot()})
                if u.path == "/api/changelog":
                    return self._json({"version": VERSION, "changelog": CHANGELOG})
                if u.path == "/api/twitch/auth/status":
                    return self._json({"ok": True, "auth": twitch_auth_status(cfg)})
                if u.path == "/api/selftest/status":
                    return self._json({"ok": True, "selftest": selftest_snapshot()})
                if u.path == "/api/bilibili/auth/status":
                    # 預設驗證（60 秒快取）：失效不假裝已登入
                    verify = (qs.get("verify") or ["1"])[0] in ("1", "true")
                    return self._json({"ok": True,
                                       "auth": bilibili_auth_status(verify=verify)})
                if u.path == "/api/bridge/export":
                    return self._json({"kind": "ailt-bridge-v1", "target_lang": cfg["target_lang"],
                                       "cues": [{"start": c["start"], "end": c["end"], "source": c["source"],
                                                 "translated": c.get("translated", "")} for c in PIPE.cues]})
                if u.path == "/api/export":
                    fmt = (qs.get("format") or ["srt"])[0]
                    text = format_vtt(PIPE.cues, cfg.get("bilingual", True)) if fmt == "vtt" \
                        else format_srt(PIPE.cues, cfg.get("bilingual", True))
                    return self._send(200, text, "text/plain; charset=utf-8")
                if u.path in ("/api/events", "/api/subtitles/stream"):
                    return self._sse()
                return self._json({"error": "not found"}, 404)
            except Exception as e:
                return self._json({"error": str(e)}, 500)
        def _sse(self):
            q = queue.Queue(); PIPE.subscribers.append(q)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache"); self.end_headers()
            try:
                self.wfile.write(b"data: " + json.dumps(
                    {"type": "status", "status": PIPE.status, "running": PIPE.running,
                     "diagnostics": PIPE.diagnostics()},
                    ensure_ascii=False).encode() + b"\n\n"); self.wfile.flush()
                while True:
                    try:
                        ev = q.get(timeout=15)
                        self.wfile.write(b"data: " + json.dumps(ev, ensure_ascii=False).encode() + b"\n\n")
                    except queue.Empty:
                        self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                if q in PIPE.subscribers: PIPE.subscribers.remove(q)

        def _lang_pair(self, body, cfg, default_source="auto", default_target=None):
            source = body.get("source_lang") or default_source
            target = body.get("target_lang") or default_target or cfg.get("target_lang") or "zh-TW"
            if source != "auto" and source not in LANGS:
                raise ValueError(f"不支援的來源語言：{source}")
            if target not in LANGS:
                raise ValueError(f"不支援的目標語言：{target}")
            return source, target
        def _decode_b64(self, body, field, max_bytes, label):
            b64 = body.get(field) or ""
            if isinstance(b64, str) and b64.startswith("data:") and "," in b64:
                b64 = b64.split(",", 1)[1]
            if not b64:
                raise ValueError(f"沒有收到{label}（{field} 為空）")
            try:
                data = base64.b64decode(b64, validate=True)
            except Exception:
                raise ValueError(f"{field} 不是有效的 base64")
            if not data:
                raise ValueError(f"{label}為空")
            if len(data) > max_bytes:
                raise ValueError(f"{label}過大（上限 {max_bytes // 1024 // 1024}MB），請縮短或壓縮後再試")
            return data
        def _one_shot_translate(self, body, cfg):
            # 對話文字 / 貼文字翻譯
            text = (body.get("text") or "").strip()
            if not text:
                return self._json({"error": "請先輸入要翻譯的文字"}, 400)
            try:
                source, target = self._lang_pair(body, cfg)
                translated, via, warning = translate_with_fallback(text, source, target, cfg, prompt_kind="text")
            except ValueError as e:
                return self._json({"error": str(e)}, 400)
            except Exception as e:
                return self._json({"ok": False, "error": str(e)}, 502)
            if not translated:
                return self._json({"error": "翻譯供應商回傳空譯文"}, 502)
            return self._json({"ok": True, "source_text": text, "text": text,
                               "translated": translated, "translation": translated,
                               "source_lang": source, "target_lang": target,
                               "via": via, "warning": warning})
        def _voice_translate(self, body, cfg):
            # 語音翻譯 / 對話錄音：瀏覽器麥克風錄音上傳 -> 後端 STT -> 翻譯
            try:
                source, target = self._lang_pair(body, cfg)
                audio = self._decode_b64(body, "audio_base64", 15 * 1024 * 1024, "錄音")
            except ValueError as e:
                return self._json({"error": str(e)}, 400)
            cfg2 = dict(cfg); cfg2["source_lang"] = source; cfg2["target_lang"] = target
            try:
                _r = transcribe_audio_bytes_meta(audio, body.get("mime") or "audio/webm", cfg2)
                text, lang = _r["text"], _r["language"]
            except Exception as e:
                info = stt_error_info(e, cfg2)
                return self._json({"ok": False, "error": info["error"],
                                   "next_step": info["next_step"],
                                   "error_detail": info["error_detail"]}, 502)
            if not text:
                return self._json({"ok": True, "text": "", "translated": "",
                                   "language": lang or "", "source_lang": source,
                                   "target_lang": target,
                                   "stt_engine": _r["engine"],
                                   "warning": _r["warning"],
                                   "note": "沒有辨識到語音：請靠近麥克風、說大聲一點再錄一次。"})
            try:
                translated, via, warning = translate_with_fallback(text, source, target, cfg, prompt_kind="text")
            except Exception as e:
                return self._json({"ok": False, "text": text,
                                   "error": "已辨識到原文，但翻譯失敗。",
                                   "next_step": TRANSLATE_SETUP_HINT,
                                   "error_detail": str(e)[:500]}, 502)
            warning = " ".join(x for x in (_r["warning"], warning) if x)
            return self._json({"ok": True, "text": text, "source_text": text,
                               "translated": translated, "translation": translated,
                               "language": lang or source, "source_lang": source,
                               "target_lang": target, "via": via, "warning": warning,
                               "stt_engine": _r["engine"],
                               "stt_fallback_used": _r["fallback_used"]})

        def _mic_subtitle_chunk(self, body, cfg):
            # 官方開啟＋麥克風字幕：一塊錄音→辨識＋翻譯（無聲不送辨識）
            try:
                source, target = self._lang_pair(body, cfg)
                audio = self._decode_b64(body, "audio_base64",
                                         15 * 1024 * 1024, "錄音")
            except ValueError as e:
                return self._json({"error": str(e)}, 400)
            try:
                with _MIC_LOCK:
                    out = mic_subtitle_chunk(
                        audio, body.get("mime") or "audio/webm", cfg,
                        source_lang=source, target_lang=target,
                        pause_after=body.get("pause_after"),
                        elapsed=body.get("elapsed"),
                        final=bool(body.get("final")))
            except Exception as e:
                info = stt_error_info(e, cfg)
                return self._json({"ok": False, "error": info["error"],
                                   "next_step": info["next_step"],
                                   "error_detail": info["error_detail"],
                                   **mic_engine_labels(cfg)}, 502)
            return self._json(out)
        def _ocr(self, body, cfg):
            mime = (body.get("mime") or "image/png").split(";")[0].strip().lower()
            if mime not in ("image/png", "image/jpeg", "image/webp", "image/gif", "image/bmp"):
                return self._json({"error": f"不支援的圖片格式：{mime}，請用 PNG/JPEG/WebP 截圖"}, 400)
            try:
                source, target = self._lang_pair(body, cfg)
                image = self._decode_b64(body, "image_base64", 10 * 1024 * 1024, "圖片")
            except ValueError as e:
                return self._json({"error": str(e)}, 400)
            mode = body.get("mode") or cfg.get("ocr_mode") or "auto"
            if mode not in ("auto", "tesseract", "cloud"):
                return self._json({"error": f"不支援的 OCR 模式：{mode}"}, 400)
            try:
                text, route = ocr_image(image, mime, cfg, mode)
            except Exception as e:
                return self._json({"ok": False, "error": str(e),
                                   "ocr": ocr_status(cfg)}, 502)
            translated, via, warning = "", "", ""
            if text and body.get("translate", True):
                if translate_available(cfg):
                    try:
                        translated, via, warning = translate_with_fallback(text, source, target, cfg, prompt_kind="text")
                    except Exception as e:
                        warning = f"OCR 已完成但翻譯失敗：{e}。可編輯上方文字後按「翻譯文字」重試。"
                else:
                    warning = "OCR 已完成；尚未設定翻譯供應商，所以還沒有譯文。" + TRANSLATE_SETUP_HINT
            return self._json({"ok": True, "text": text, "translated": translated,
                               "route": route, "via": via, "warning": warning,
                               "source_lang": source, "target_lang": target,
                               "note": "" if text else "沒有辨識到文字：請換一張較清晰、文字較大的截圖。"})
        def do_POST(self):
            u = urllib.parse.urlparse(self.path); qs = urllib.parse.parse_qs(u.query)
            if u.path in ("/api/extension/translate", "/api/extension/transcribe",
                          "/api/extension/index-translate",
                          "/api/extension/stream/start", "/api/extension/stream/stop",
                          "/api/extension/chat/start", "/api/extension/chat/stop",
                          "/api/extension/chat/position",
                          "/api/extension/comments"):
                if not self._ext_authed():
                    return self._json({"error": "區網 token 錯誤或未填：請把本地版以 --lan 啟動時主控台顯示的 token 填入 App／插件設定的 localToken"}, 401)
                body = self._body(); cfg = load_config()
                if u.path == "/api/extension/translate":
                    return self._ext_translate(body, cfg)
                if u.path == "/api/extension/index-translate":
                    return self._ext_index_translate(body, cfg)
                if u.path == "/api/extension/stream/start":
                    return self._ext_stream_start(body, cfg)
                if u.path == "/api/extension/stream/stop":
                    return self._ext_stream_stop(body)
                if u.path == "/api/extension/chat/start":
                    return self._chat_start(body, cfg, extension=True)
                if u.path == "/api/extension/chat/stop":
                    return self._chat_stop(body, extension=True)
                if u.path == "/api/extension/chat/position":
                    return self._chat_position(body, extension=True)
                if u.path == "/api/extension/comments":
                    try:
                        return self._json(extension_comments(body))
                    except BilibiliError as e:
                        code = 412 if e.kind == "risk" else 502
                        return self._json(
                            {"ok": False, "error": str(e),
                             "error_code": e.kind, "code": e.code,
                             "comments": []}, code)
                    except ValueError as e:
                        return self._json({"ok": False, "error": str(e),
                                           "error_code": "bad_request",
                                           "comments": []}, 400)
                return self._ext_transcribe(body, cfg)
            if not self._authed(qs):
                return self._json({"error": "需要區網 token"}, 401)
            body = self._body(); cfg = load_config()
            try:
                if u.path in ("/api/dialog/translate", "/api/text/translate"):
                    return self._one_shot_translate(body, cfg)
                if u.path in ("/api/voice/translate", "/api/dialog/voice"):
                    return self._voice_translate(body, cfg)
                if u.path == "/api/mic-subtitle/start":
                    with _MIC_LOCK:
                        snap = MIC_SESSION.start()
                    return self._json({"ok": True, **mic_engine_labels(cfg),
                                       "session": snap})
                if u.path == "/api/mic-subtitle/stop":
                    with _MIC_LOCK:
                        snap = MIC_SESSION.stop()
                    return self._json({"ok": True, "session": snap})
                if u.path == "/api/mic-subtitle/chunk":
                    return self._mic_subtitle_chunk(body, cfg)
                if u.path == "/api/ocr":
                    return self._ocr(body, cfg)
                if u.path in ("/api/cloud/test", "/api/cloud/models"):
                    # 用表單值測試但不儲存；金鑰欄是遮罩值時改用已存金鑰
                    test_cfg = merge_config(cfg, {k: body[k] for k in
                        ("cloud_provider", "cloud_endpoint", "cloud_model",
                         "cloud_translate_model", "cloud_vision_model",
                         "cloud_stt_model", "cloud_key", "cloud_timeout")
                        if k in body})
                    try:
                        fn = cloud_models if u.path == "/api/cloud/models" else cloud_test
                        return self._json(fn(test_cfg))
                    except ServiceTestError as e:
                        return self._json({"ok": False, "error": str(e),
                                           "checks": e.checks}, 502)
                    except Exception as e:
                        return self._json({"ok": False, "error": str(e)}, 502)
                if u.path == "/api/local/test":
                    # 本地服務位址測試（Ollama/LM Studio/自架服務）：分項回報位址/金鑰/模型
                    kind = body.get("kind") or "translate"
                    if kind == "stt":
                        endpoint = body.get("endpoint") or cfg.get("stt_endpoint") or ""
                        key = body.get("key")
                        if not key or "•" in str(key): key = cfg.get("stt_key") or ""
                        wanted = {"stt": body.get("model") or cfg.get("stt_model") or ""}
                    else:
                        endpoint = body.get("endpoint") or cfg.get("translate_endpoint") or ""
                        key = body.get("key")
                        if not key or "•" in str(key): key = cfg.get("translate_key") or ""
                        wanted = {"translate": body.get("model") or cfg.get("translate_model") or ""}
                    result = service_test(endpoint, key or "", wanted=wanted,
                                          key_required=False, label="本地服務")
                    result["kind"] = kind
                    return self._json(result, 200 if result["ok"] else 502)
                if u.path in ("/api/cloud/template",
                              "/api/cloud/translate-template"):
                    # 範本原子套用：後端套用＋寫入＋讀回驗證，失敗明示不假裝
                    tid = body.get("template_id") or ""
                    tpl0 = PROVIDER_TEMPLATES.get(tid) or {}
                    try:
                        if tpl0.get("text_only"):
                            enabled = body.get("enabled") is not False
                            new_cfg = set_translate_template(
                                cfg, tid, enabled,
                                model=body.get("model") or None,
                                endpoint=body.get("endpoint") or None)
                            key = body.get("cloud_key")
                            if enabled and isinstance(key, str) \
                                    and key.strip() and "•" not in key:
                                new_cfg = merge_config(
                                    new_cfg, {"cloud_key": key.strip()})
                        elif tid == "bilibili-index":
                            new_cfg = set_index_translate(cfg, True)
                        else:
                            new_cfg = apply_provider_template(cfg, tid)
                    except ValueError as e:
                        return self._json({"ok": False, "error": str(e)}, 400)
                    save_config(new_cfg); TRANSLATOR.clear()
                    verified, disk, bad = verify_saved_config(new_cfg)
                    tpl = PROVIDER_TEMPLATES[tid]
                    if tpl.get("text_only") and body.get("enabled") is False:
                        note = (f"{tpl['label']} 已停用，不再送出；目前引擎："
                                + engine_overview(disk)["translate"]["engine"])
                    else:
                        note = (f"供應商「{tpl['label']}」端點 {disk.get('cloud_endpoint') or '（自訂）'}"
                                f"、翻譯模型 {cloud_model_for(disk, 'translate') or '（未填）'}"
                                + ("、免金鑰" if not tpl["key_required"]
                                   else "、金鑰已設定（遮罩保存）"
                                   if disk.get("cloud_key")
                                   else "、尚未填金鑰（填自己的金鑰後才會啟用，目前退回原引擎）")
                                + "；目前引擎：" + engine_overview(disk)["translate"]["engine"])
                    return self._json({"ok": True, "verified": verified,
                                       "verify_bad": bad,
                                       "config": mask_config(disk),
                                       "features": feature_status(disk),
                                       "note": note})
                if u.path == "/api/cloud/index-translate":
                    enabled = body.get("enabled") is True
                    new_cfg = set_index_translate(cfg, enabled)
                    save_config(new_cfg); TRANSLATOR.clear()
                    verified, disk, bad = verify_saved_config(new_cfg)
                    if enabled:
                        note = ("B站 AI 翻譯已啟用為主要翻譯引擎"
                                "（Index-Translate-35B-A3B，免金鑰、不需下載；"
                                "文字/圖片送 Bilibili，失敗退回既有引擎）")
                    else:
                        note = ("B站 AI 翻譯已停用，不再送出；目前引擎："
                                + engine_overview(disk)["translate"]["engine"])
                    return self._json({"ok": True, "verified": verified,
                                       "verify_bad": bad, "enabled": enabled,
                                       "config": mask_config(disk),
                                       "features": feature_status(disk),
                                       "note": note})
                if u.path == "/api/update/check":
                    return self._json({"ok": True, "update": check_for_update(
                        channel=cfg.get("update_channel"))})
                if u.path == "/api/update/channel":
                    channel = body.get("channel")
                    if channel not in UPDATE_CHANNELS:
                        return self._json({"ok": False,
                            "error": "更新頻道只能選正式版或測試版"}, 400)
                    cfg = merge_config(cfg, {"update_channel": channel})
                    save_config(cfg)
                    info = check_for_update(channel=channel)
                    return self._json({"ok": True, "channel": channel,
                                       "update": info,
                                       "note": f"更新頻道已切換為{UPDATE_CHANNELS[channel]}，"
                                               "已立即重新檢查：" + info["message"]})
                if u.path == "/api/update/apply":
                    if body.get("confirm") is not True:
                        return self._json({"ok": False,
                            "error": "下載更新前請先確認（確認後才會下載，不會背景偷下載）"}, 400)
                    info = check_for_update(channel=cfg.get("update_channel"))
                    if not info.get("ok"):
                        return self._json({"ok": False, "update": info,
                            "error": info["message"] + "。未下載、未覆蓋任何檔案"}, 502)
                    if not info.get("update_available"):
                        return self._json({"ok": False, "update": info,
                            "error": info["message"] + "，不需更新"}, 409)
                    try:
                        prepared = prepare_update(info["asset"],
                                                  info["latest_version"])
                    except UpdateError as e:
                        return self._json({"ok": False, "error": str(e)}, 502)
                    launch_prepared_update(prepared)
                    return self._json({"ok": True, "update": info,
                        "note": f"新版 v{info['latest_version']} 已下載並驗證完成，"
                                "設定已備份。程式即將關閉、自動覆蓋更新（保留設定與金鑰）"
                                "並重新啟動；若更新失敗會還原備份，結果寫在 "
                                "data/update_result.json。請稍候新視窗開啟後重新整理頁面。"})
                if u.path == "/api/settings":
                    cfg = merge_config(cfg, body); save_config(cfg); TRANSLATOR.clear()
                    verified, disk, bad = verify_saved_config(cfg)
                    return self._json({"ok": True, "verified": verified,
                                       "verify_bad": bad,
                                       "config": mask_config(disk),
                                       "features": feature_status(disk),
                                       "missing": provider_readiness(disk)})
                if u.path == "/api/settings/import":
                    try:
                        cfg, applied = import_config(cfg, body.get("settings", body))
                    except ValueError as e:
                        return self._json({"ok": False, "error": str(e)}, 400)
                    save_config(cfg); TRANSLATOR.clear()
                    return self._json({"ok": True, "applied": applied,
                                       "config": mask_config(cfg),
                                       "features": feature_status(cfg),
                                       "note": f"已匯入 {applied} 個設定欄位並立即套用；"
                                               "金鑰未匯入（保留本機現有金鑰），需要時請在設定頁重新填寫。"})
                if u.path == "/api/settings/reset":
                    if body.get("confirm") is not True:
                        return self._json({"ok": False,
                                           "error": "恢復預設會清除全部設定與金鑰，請確認後再執行"}, 400)
                    cfg = reset_config(); save_config(cfg); TRANSLATOR.clear()
                    return self._json({"ok": True, "config": mask_config(cfg),
                                       "features": feature_status(cfg),
                                       "note": "已恢復預設（金鑰已清除），請重新設定供應商。"})
                if u.path == "/api/models/delete":
                    try:
                        result = delete_local_model(body.get("id") or "", cfg)
                    except ValueError as e:
                        return self._json({"ok": False, "error": str(e)}, 400)
                    return self._json({"ok": True, **result,
                                       "inventory": models_inventory(cfg)})
                if u.path == "/api/search/keyword-translate":
                    try:
                        return self._json({"ok": True, **translate_search_keyword(
                            body.get("query") or "",
                            body.get("target_lang") or "zh-CN", cfg)})
                    except ValueError as e:
                        return self._json({"ok": False, "error": str(e)}, 400)
                    except Exception as e:
                        return self._json({"ok": False,
                            "error": f"關鍵字翻譯失敗：{e}。原關鍵字未被修改，"
                                     "可直接用原文搜尋"}, 502)
                if u.path == "/api/search":
                    query = (body.get("query") or "").strip()
                    if not query: return self._json({"error": "請輸入關鍵字"}, 400)
                    platform = body.get("platform") if body.get("platform") in ("youtube", "twitch", "bilibili") else "youtube"
                    if not body.get("continuation"):
                        add_history("search", query=query)
                    result = do_search(query, platform, bool(body.get("live_only", True)),
                                                body.get("sort", "relevance"), cfg,
                                                continuation=body.get("continuation") or None,
                                                api_key=body.get("api_key") or "",
                                                client_version=body.get("client_version") or "",
                                                bili_kind=body.get("bili_kind") or "video")
                    # v1.6.7 搜尋結果翻譯：失敗保留原文不擋搜尋播放
                    search_cfg = dict(cfg)
                    if body.get("translate_results") is not None:
                        search_cfg["search_translate_enabled"] = \
                            bool(body.get("translate_results"))
                    translated_results, st_info = translate_search_results(
                        result.get("results") or [], search_cfg)
                    result["results"] = translated_results
                    result["search_translate"] = st_info
                    return self._json(result)
                if u.path == "/api/chat/draft":
                    try:
                        source, target = self._lang_pair(
                            body, cfg, default_target=cfg.get("chat_send_lang"))
                        return self._json({"ok": True, **draft_translate(
                            body.get("text") or "", source, target,
                            body.get("tone") or cfg.get("chat_send_tone")
                            or "casual", cfg),
                            "source_lang": source, "target_lang": target})
                    except ValueError as e:
                        return self._json({"ok": False, "error": str(e)}, 400)
                    except Exception as e:
                        return self._json({"ok": False, "error": str(e)}, 502)
                if u.path == "/api/refine/cues":
                    indexes = body.get("indexes") or []
                    if not isinstance(indexes, list):
                        return self._json({"ok": False,
                                           "error": "indexes 必須是陣列"}, 400)
                    return self._json({"ok": True,
                                       **PIPE.submit_refine_window(
                                           indexes, cfg)})
                if u.path == "/api/twitch/auth/start":
                    # 裝置代碼登入：可同時存入引導頁貼回的 Client ID（非密鑰）
                    cid = (body.get("client_id") or "").strip()
                    if cid and cid != (cfg.get("twitch_id") or ""):
                        cfg = merge_config(cfg, {"twitch_id": cid})
                        save_config(cfg)
                    try:
                        return self._json({"ok": True,
                                           **twitch_device_start(cfg, cid)})
                    except RuntimeError as e:
                        return self._json({"ok": False, "error": str(e),
                                           "auth": twitch_auth_status(cfg)}, 400)
                if u.path == "/api/twitch/auth/poll":
                    return self._json({"ok": True, **twitch_device_poll(cfg)})
                if u.path == "/api/selftest/start":
                    ok, message = start_selftest(cfg)
                    return self._json({"ok": ok, "message": message,
                                       "selftest": selftest_snapshot()})
                if u.path == "/api/selftest/cancel":
                    cancelled = cancel_selftest()
                    return self._json(
                        {"ok": True, "cancelled": cancelled,
                         "message": ("已要求取消自我測試（目前這步跑完即停）"
                                     if cancelled else "目前沒有進行中的自我測試"),
                         "selftest": selftest_snapshot()})
                if u.path == "/api/comments":
                    return self._json({"ok": True, "page": video_comments(
                        body.get("platform") or "", cfg,
                        url=body.get("url") or "",
                        sort=body.get("sort") or "hot",
                        token=body.get("token") or "",
                        next_cursor=body.get("next_cursor"),
                        api_key=body.get("api_key") or "",
                        client_version=body.get("client_version") or "",
                        translate=body.get("translate") is not False)})
                if u.path == "/api/comments/translate":
                    _items = body.get("comments") or []
                    if not isinstance(_items, list):
                        raise ValueError("comments 必須是陣列")
                    _items = [c for c in _items[:60]
                              if isinstance(c, dict)]
                    _out, _tinfo = translate_comments(_items, cfg)
                    return self._json({"ok": True, "comments": _out,
                                       "translate": _tinfo})
                if u.path == "/api/comments/replies":
                    platform = (body.get("platform") or "").lower()
                    if platform == "youtube":
                        page = youtube_comment_replies(
                            body.get("token") or "", body.get("api_key") or "",
                            body.get("client_version") or "")
                    elif platform == "bilibili":
                        page = bilibili_comment_replies(
                            body.get("aid"), body.get("root_id"),
                            pn=body.get("pn") or 1)
                    else:
                        raise ValueError("此平台不支援留言回覆串")
                    if body.get("translate") is not False:
                        comments, tinfo = translate_comments(
                            page.get("comments") or [], cfg)
                        page["comments"] = comments
                        page["translate"] = tinfo
                    else:
                        page["translate"] = {"note": "原文已載入，譯文翻譯中…",
                                             "pending": True}
                    page["platform"] = platform
                    return self._json({"ok": True, "page": page})
                if u.path == "/api/comments/post":
                    if not body.get("confirm"):
                        raise ValueError("留言送出前需先預覽確認（confirm=true）")
                    return self._json(bilibili_post_comment(
                        body.get("aid"), body.get("message") or "",
                        root_id=body.get("root_id") or ""))
                if u.path == "/api/bilibili/danmaku/post":
                    if not body.get("confirm"):
                        raise ValueError("彈幕送出前需先預覽確認（confirm=true）")
                    return self._json(bilibili_post_danmaku(
                        body.get("cid"), body.get("message") or "",
                        progress_ms=body.get("progress_ms") or 0))
                if u.path == "/api/bilibili/auth/qr":
                    return self._json({"ok": True, "qr": bilibili_qr_generate()})
                if u.path == "/api/bilibili/auth/poll":
                    return self._json({"ok": True, "poll": bilibili_qr_poll()})
                if u.path == "/api/bilibili/auth/logout":
                    return self._json(bilibili_logout())
                if u.path == "/api/twitch/auth/logout":
                    return self._json({"ok": True, "auth": twitch_logout(cfg),
                                       "note": "已登出：本機 token 已清除並向 Twitch 撤銷；"
                                               "Client ID 保留，搜尋退回免金鑰公開目錄。"})
                if u.path == "/api/embed":
                    url = (body.get("url") or "").strip()
                    if extract_bilibili_input(url):
                        try:
                            info = resolve_bilibili(
                                url, p_override=body.get("p"))
                        except BilibiliError as e:
                            return self._json({"ok": False, "error": str(e),
                                               "platform": "bilibili"}, 400)
                        danmaku = body.get("danmaku")
                        if danmaku is None:
                            danmaku = cfg.get("bilibili_danmaku", True)
                        if (info.get("playback") or {}).get("level") \
                                != "blocked":
                            info["embed"] = bilibili_embed_url(
                                info, danmaku=bool(danmaku),
                                t=body.get("t"))
                        note = "；".join(info.get("notes") or [])
                        pb = info.get("playback") or {}
                        if pb.get("level") in ("blocked", "warn"):
                            note = (pb.get("message", "") + " 下一步："
                                    + pb.get("next_step", "")
                                    + ("；" + note if note else ""))
                        if info.get("error"):
                            note = (note + "；" if note else "") + info["error"]
                        return self._json({
                            "ok": True, "platform": "bilibili",
                            "embed": info["embed"], "bilibili": info,
                            "embed_note": note,
                            "login_note": BILI_LOGIN_NOTE})
                    if not valid_url(url): return self._json({"error": "連結格式不正確"}, 400)
                    hostport = self.headers.get("Host", "127.0.0.1:8772")
                    host = hostport.split(":")[0]
                    origin = self.headers.get("Origin") or f"http://{hostport}"
                    plat = detect_platform(url)
                    note = ""
                    if plat == "youtube":
                        note = (f"YouTube 嵌入來源識別：origin={origin}，瀏覽器會以 Referer 送出此來源"
                                "（2025-10 起規範）。localhost／區網 IP 是否被 YouTube 接受依其政策，"
                                "若播放器仍拒絕（錯誤 153 等），請改用外部開啟觀看；"
                                "本地版抓音訊翻譯不依賴嵌入播放。")
                    return self._json({"platform": plat,
                                       "embed": embed_url(url, host, origin, cfg.get("target_lang")),
                                       "embed_origin": origin, "embed_note": note})
                if u.path == "/api/bilibili/rights":
                    bvids = body.get("bvids") or []
                    if not isinstance(bvids, list):
                        return self._json({"ok": False,
                                           "error": "bvids 必須是陣列"}, 400)
                    return self._json({"ok": True,
                                       "rights": bilibili_rights_batch(bvids)})
                if u.path == "/api/bilibili/subtitles":
                    url = (body.get("url") or "").strip()
                    if not extract_bilibili_input(url):
                        return self._json({"ok": False, "error":
                            "解析不到 Bilibili 連結"}, 400)
                    try:
                        info = resolve_bilibili(url, p_override=body.get("p"))
                    except BilibiliError as e:
                        return self._json({"ok": False, "error": str(e)}, 400)
                    result = bilibili_official_subtitles(info, cfg)
                    if result.get("cues"):
                        PIPE.cues = result["cues"]
                        PIPE.cfg = dict(cfg)
                    return self._json({"ok": True, "bilibili": info,
                                       **result})
                if u.path == "/api/session/start":
                    url = body.get("url") or ""
                    if extract_bilibili_input(url):
                        try:
                            _info = resolve_bilibili(url)
                        except BilibiliError as e:
                            return self._json({"ok": False,
                                               "error": str(e)}, 400)
                        _pb = _info.get("playback") or {}
                        if _pb.get("level") == "blocked":
                            return self._json({
                                "ok": False,
                                "error": _pb.get("message", "")
                                + " 下一步：" + _pb.get("next_step", "")
                                + "（字幕管線未啟動，不產生幻覺字幕）",
                                "bilibili": _info}, 400)
                    session = PIPE.start(url, cfg)
                    add_history("session", url=url)
                    return self._json({"ok": True, "session": session, "status": "啟動中…",
                                       "diagnostics": PIPE.diagnostics()})
                if u.path == "/api/session/stop":
                    PIPE.stop(); return self._json({"ok": True})
                if u.path == "/api/chat/start":
                    return self._chat_start(body, cfg)
                if u.path == "/api/chat/stop":
                    return self._chat_stop(body)
                if u.path == "/api/chat/position":
                    return self._chat_position(body)
                if u.path == "/api/chat/pause":
                    CHAT.set_paused(bool(body.get("paused")))
                    return self._json({"ok": True, "chat": CHAT.snapshot()})
                if u.path == "/api/components/download":
                    tool = body.get("tool")
                    if tool not in DOWNLOADS: return self._json({"error": "未知元件"}, 400)
                    if not download_component(tool):
                        return self._json({"error": "已有下載進行中"}, 409)
                    return self._json({"ok": True, "source": DOWNLOADS[tool]["url"]})
                if u.path == "/api/models/breeze/download":
                    if not download_breeze():
                        return self._json({"error": "Breeze-ASR 模型下載已在進行中"}, 409)
                    return self._json({"ok": True, "source": breeze_file_url("model.bin"),
                                       "size_label": BREEZE["size_label"], "license": BREEZE["license"]})
                if u.path == "/api/models/breeze/apply":
                    if not breeze_status()["downloaded"]:
                        return self._json({"error": "Breeze-ASR-25 模型尚未下載，請先在元件頁下載"}, 400)
                    apply_breeze_config()
                    return self._json({"ok": True, "config": mask_config(load_config())})
                if u.path == "/api/models/breeze/delete":
                    if not delete_breeze():
                        return self._json({"error": "模型下載進行中，無法刪除"}, 409)
                    return self._json({"ok": True})
                if u.path == "/api/pairing/new":
                    cfg["pairing_code"] = "-".join(secrets.token_hex(2).upper() for _ in range(3))
                    save_config(cfg)
                    return self._json({"pairing_code": cfg["pairing_code"],
                                       "note": "預留介面：尚未連上空間伺服器"})
                if u.path == "/api/bridge/import":
                    updated = 0
                    incoming = body.get("cues") or []
                    for i, c in enumerate(incoming):
                        if i < len(PIPE.cues) and c.get("translated"):
                            PIPE.cues[i]["translated"] = c["translated"]; updated += 1
                            PIPE.broadcast({"type": "cue", "cue": PIPE.cues[i]})
                    return self._json({"ok": True, "updated": updated})
                if u.path == "/api/subtitles/parse":
                    cues = parse_srt(body.get("text") or "")
                    return self._json({"cues": cues})
                if u.path == "/api/video/plan":
                    url = (body.get("url") or "").strip()
                    if not valid_url(url) and not extract_bilibili_input(url):
                        return self._json({"error": "連結格式不正確：請貼公開直播連結"}, 400)
                    plan = recommend_subtitle_source(url, cfg)
                    if plan["recommended"]["kind"] == "official":
                        # 官方字幕路徑不被本地辨識模型/擷取元件下載提示擋
                        plan["missing"] = [] if translate_available(cfg) \
                            else ["② 文字翻譯供應商（設定頁選擇並填寫；"
                                  "雲端翻譯不需下載模型，官方字幕軌已取得，"
                                  "設定後即可翻譯）"]
                    elif plan["recommended"]["kind"] == "choose":
                        plan["missing"] = [m for m in provider_readiness(cfg)
                                           if "文字翻譯" in m]
                    else:
                        plan["missing"] = provider_readiness(cfg)
                    plan["plain_status"] = (f"推薦來源：{plan['recommended']['label']}。"
                                            f"{plan['recommended']['why']} "
                                            f"下一步：{plan['recommended']['next_step']}")
                    return self._json(plan)
                if u.path == "/api/subtitles/translate":
                    cues = UploadedSubtitleAdapter().parse(body.get("text") or "")
                    if not cues:
                        return self._json({"error": "解析不到字幕：請上傳 SRT/VTT 內容"}, 400)
                    if not translate_available(cfg):
                        return self._json({"error": "尚未設定翻譯供應商。" + TRANSLATE_SETUP_HINT}, 400)
                    texts = [c["source"] for c in cues]
                    translated = []
                    _bs = translate_batch_size(cfg)
                    for i in range(0, len(texts), _bs):
                        translated += TRANSLATOR.translate_batch(texts[i:i+_bs], cfg)
                    events = [subtitle_event(i, c["start"], c["end"], c["source"],
                                             translated[i] if i < len(translated) else "",
                                             "upload")
                              for i, c in enumerate(cues)]
                    PIPE.cues = events
                    PIPE.cfg = dict(cfg)
                    return self._json({"ok": True, "cues": events, "count": len(events),
                                       "refine": REFINE_SUBTITLE.status(cfg)})
                if u.path == "/api/models/sherpa/download":
                    try:
                        started = download_sherpa_model(body.get("id") or "")
                    except ValueError as e:
                        return self._json({"ok": False, "error": str(e)}, 400)
                    if not started:
                        return self._json({"ok": False, "error": "已有模型下載進行中"}, 409)
                    return self._json({"ok": True, "download": dict(_sherpa_dl_state)})
                if u.path == "/api/models/sherpa/status":
                    return self._json({"download": dict(_sherpa_dl_state),
                                       "catalog": model_catalog_status(cfg)})
                return self._json({"error": "not found"}, 404)
            except RuntimeError as e:
                return self._json({"error": str(e)}, 400)
            except Exception as e:
                return self._json({"error": str(e)}, 500)
    return H

def make_server(host="127.0.0.1", port=8772, lan=False, token=""):
    return ThreadingHTTPServer((host, port), make_handler(App(lan=lan, token=token)))

def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80)); ip = s.getsockname()[0]; s.close(); return ip
    except Exception:
        return "127.0.0.1"

def main():
    ap = argparse.ArgumentParser(description="愛翻譯（AI 翻譯）（本地版）")
    ap.add_argument("--lan", action="store_true", help="開放區網存取（手機看字幕，需 token）")
    ap.add_argument("--port", type=int, default=8772)
    args = ap.parse_args()
    token = secrets.token_urlsafe(12) if args.lan else ""
    host = "0.0.0.0" if args.lan else "127.0.0.1"
    server = make_server(host, args.port, lan=args.lan, token=token)
    print(f"愛翻譯（AI 翻譯）本地版 v{VERSION}")
    print(f"本機開啟：http://127.0.0.1:{args.port}")
    if args.lan:
        print(f"手機區網開啟（含 token，請勿外流）：http://{lan_ip()}:{args.port}/?token={token}")
        print(f"瀏覽器插件後端：插件設定選「本地版」，位址填 http://{lan_ip()}:{args.port}，localToken 填上方 token")
        print(f"App 本地版串流模式：App 位址填 http://{lan_ip()}:{args.port}，token 填上方 token，貼直播連結即可（不用麥克風）")
        print(f"空間版連本地版 Whisper：空間版設定填位址 http://{lan_ip()}:{args.port} 與上方 token（瀏覽器直連，CORS/PNA 已開放，token 一律驗證）")
        print("聊天室翻譯：在影片頁貼 YouTube/Twitch 公開直播連結，按「開啟聊天室翻譯」（免登入免金鑰）；空間/App/插件可輪詢 /api/extension/chat/messages（帶 token）")
    start_background_update_check()  # 背景查更新，不擋啟動；有新版才在介面提示
    print("按 Ctrl+C 結束")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        PIPE.stop(); print("已結束")

if __name__ == "__main__":
    main()
