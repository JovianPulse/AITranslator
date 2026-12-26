import SwiftUI
import WebKit
import Vision
import PhotosUI
import Photos
import CoreImage
import UIKit

// 愛翻譯 iOS 原型 v0.4.6 — 繁體中文介面，四入口順序：
// v0.4.6 播放器整理：移除播放器左上重複「字幕：開/關」疊加鈕
// （下方控制列／播放設定／設定頁同步）；聊天疊加改左側垂直置中
// （allowsHitTesting false、不擋控制）；聊天捲動降低暫停門檻、
// 捲回底部自動恢復跟隨、全螢幕明示僅最近 8 則；新增「播放設定」
// 面板（速度／音量僅 YouTube 嵌入可送指令、其餘明示不支援；
// 我方字幕／聊天疊加開關、官方 CC 引導、畫質自動降檔白話說明
// 與官方頁面入口、全螢幕／翻面集中）；首屏減雜（系統音訊與
// 長說明收合、聊天統計一行、顯示控制進選單，功能不刪）。
// v0.4.1 新增
// v0.4.1 新增雙軌精修（快速＋Index 精修）、搜尋結果翻譯＋關鍵字
// 翻譯搜尋、Bilibili 直播彈幕唯讀接入與發言草稿（不自動送出）。
// v0.4.0 新增 Bilibili：BV／av／b23 短連結／多 P／ep／ss／直播房間
// 解析（含分享文字）、WKWebView 官方外鏈播放器＋官方直播嵌入、
// 彈幕開關、免登入 WBI 簽名搜尋（影片／直播／番劇，排序／下一頁／
// 歷史，412 明示＋搜尋頁備援）、官方 CC／AI 字幕軌匿名可取得時
// 解析翻譯同步（需登入時明示，不貼 SESSDATA、不讀 Cookie），
// 無字幕用既有 ReplayKit 系統音訊／Apple Speech 路徑。官方外鏈
// 播放器無可靠進度 postMessage，字幕用可校正計時並明示；
// WKWebView 系統全螢幕不能疊加的既有限制照舊明示。
// v0.3.0 新增 ReplayKit 系統音訊骨架（Broadcast Extension 擷取
// .audioApp→App Group ring buffer→Apple Speech 辨識→既有翻譯後端；
// 使用者手動系統面板啟動、錄製指示、DRM/通話靜音明講；真機廣播
// 流程需簽章＋iPhone，未驗證）。
// v0.2.2 同步 Android v1.6.15：Twitch 搜尋兩層（未登入免金鑰公開
// 目錄備援、非全站明講；官方登入共用 token 走 Helix 完整搜尋）＋
// 搜尋頁直接給 Twitch 官方登入逐步引導入口。
// v0.2.1 同步 Android v1.6.14：翻譯字幕隱藏開關（播放器左上
// 「字幕：開/關」＋控制列同步、記住偏好、聊天不受影響；WKWebView
// 系統全螢幕無法疊加/切換，橫向 App 內畫面可切，介面明講）、
// 頁面順序重排（連結→播放器首屏→控制列→聊天→搜尋預設收合→設定
// 分頁最後）、依裝置閱讀（觸控≥44pt、行距、鍵盤不遮、平板限寬）。
// v0.2.0 同步 Android v1.6.12／v1.6.13：聊天重播三狀態、聊天介面改善、
// 發言三條路、免金鑰搜尋、橫向聊天疊加。
// 影片 → 對話 → 語音 → 畫面/截圖/文字（設定為第五分頁）。
// 邊界明示：iOS 沒有 Android 的內部音訊擷取；v0.3.0 起有 ReplayKit
// 系統音訊骨架（需簽章真機，未驗證），其餘靠官方字幕／聊天翻譯／
// 麥克風或 Windows 本地版。
// 未簽章 IPA 無法直接裝真 iPhone，需 Apple Developer 簽章／TestFlight；未真機實測。

// 版號讀 bundle（MARKETING_VERSION），不寫死在設定底部
// （v0.4.6，與 macOS 鏡像）；設定頁頂部與關於區都顯示。
var appVersionText: String {
    let version = Bundle.main.infoDictionary?[
        "CFBundleShortVersionString"] as? String ?? "0.4.9"
    let build = Bundle.main.infoDictionary?[
        "CFBundleVersion"] as? String ?? ""
    return "愛翻譯（AI 翻譯）iOS v\(version)"
        + (build.isEmpty ? "" : "（build \(build)）")
        + "・未簽章版，無法直接裝真 iPhone"
}

struct ContentView: View {
    @EnvironmentObject var settings: SettingsStore

    var body: some View {
        TabView {
            VideoView(settings: settings)
                .tabItem { Label("影片翻譯", systemImage: "play.rectangle") }
            ConversationView()
                .tabItem { Label("對話翻譯", systemImage: "person.2.wave.2") }
            VoiceView()
                .tabItem { Label("語音翻譯", systemImage: "mic") }
            TextImageView()
                .tabItem { Label("畫面・文字", systemImage: "text.viewfinder") }
            SettingsView()
                .tabItem { Label("設定", systemImage: "gearshape") }
        }
    }
}

// ---------- 共用小元件 ----------
struct BoundaryNote: View {
    let text: String
    var body: some View {
        Text(text)
            .font(.footnote)
            .foregroundColor(.secondary)
            .fixedSize(horizontal: false, vertical: true)
    }
}

struct LanguagePicker: View {
    let title: String
    @Binding var code: String
    var body: some View {
        Picker(title, selection: $code) {
            ForEach(languageOptions) { opt in
                Text(opt.name).tag(opt.code)
            }
        }
        .pickerStyle(.menu)
    }
}

// ---------- 1. 影片翻譯 ----------
struct DisplayChatMessage: Identifiable {
    let id: String
    var author: String
    var original: String
    var translated: String?
    var lang: String
    var badge: String
    var priority: Bool
    var repeatCount: Int = 1
    var note: String?
    var normalizedKey: String
    var timeText: String = ""       // 直播時鐘或重播時間戳
    var translating: Bool = false   // 翻譯中先顯示原文
    var fastTranslated: String?     // 快速軌譯文（精修後保留可查）
    var refined: Bool = false       // 已由 Index 精修軌替換
}

@MainActor
final class ChatViewModel: ObservableObject {
    @Published var messages: [DisplayChatMessage] = []
    @Published var status: String = "尚未連線聊天室"
    @Published var kind: ChatKind = .unknown
    @Published var droppedCount: Int = 0
    @Published var msgsPerMinute: Int = 0
    @Published var paused: Bool = false {
        didSet { connection.setReplayPaused(paused) }
    }
    @Published var translationOnly: Bool = false
    @Published var followingScroll: Bool = true
    @Published var newWhileAway: Int = 0
    @Published var replayLoadedCount: Int = 0
    @Published var replayLoadedTo: String = "—"
    @Published var replayExhausted: Bool = false

    let connection = ChatConnection()
    let danmaku = DanmakuClient()
    private var refinePending: [String] = []  // message ids
    private var refineInFlight = false
    private var refineDegraded = false
    private var pipeline = ChatPipeline()
    private var settings: SettingsStore?
    private var counter = 0
    private var replayLoaded: [ChatMessage] = []
    private var currentVideoId: String?
    private var currentChannel: String?

    var isReplay: Bool { kind == .replay }
    var canSend: Bool { kind == .live || kind == .twitch }

    func configure(settings: SettingsStore) {
        self.settings = settings
        pipeline = ChatPipeline(targetLang: settings.targetLang,
                                mode: settings.chatMode,
                                selectedLangs: settings.selectedLangs)
        connection.onStatus = { [weak self] s in self?.status = s }
        connection.onKind = { [weak self] k in
            guard let self = self else { return }
            self.kind = k
            if k == .none { self.messages = [] }
        }
        connection.onMessage = { [weak self] msg in self?.ingest(msg) }
        connection.onReplayLoaded = { [weak self] msgs in
            guard let self = self else { return }
            self.replayLoaded = msgs
            self.replayLoadedCount = msgs.count
            self.replayLoadedTo = self.connection.replayLoadedToText
            self.replayExhausted = self.connection.replayExhausted
        }
        connection.onReplayReset = { [weak self] msgs in
            guard let self = self else { return }
            self.messages = []
            self.pipeline.resetDisplayCounters()
            self.droppedCount = 0
            self.followingScroll = true
            self.newWhileAway = 0
            for m in msgs { self.ingest(m) }
        }
    }

    func startYouTube(videoId: String) {
        guard let settings = settings else { return }
        messages = []
        droppedCount = 0
        msgsPerMinute = 0
        followingScroll = true
        newWhileAway = 0
        paused = false
        currentVideoId = videoId
        currentChannel = nil
        replayLoaded = []
        replayLoadedCount = 0
        configure(settings: settings)
        connection.startYouTube(videoId: videoId,
                                followMode: settings.replayFollow)
    }

    func startTwitch(channel: String) {
        guard let settings = settings else { return }
        messages = []
        droppedCount = 0
        msgsPerMinute = 0
        followingScroll = true
        newWhileAway = 0
        paused = false
        currentVideoId = nil
        currentChannel = channel
        configure(settings: settings)
        connection.startTwitch(channel: channel)
    }

    // v0.4.0 Bilibili：彈幕在官方播放器內顯示，App 不另連聊天室、
    // 不實作彈幕發送（需登入）；面板如實說明，不留空白。
    func showBilibili() {
        connection.stop()
        danmaku.stop()
        messages = []
        droppedCount = 0
        msgsPerMinute = 0
        kind = .bilibili
        status = "Bilibili 彈幕在上方官方播放器內（可用彈幕開關）；"
            + "App 不另連聊天室。彈幕／留言發言需先 B站 QR 掃碼"
            + "登入（設定 → Bilibili），送出前預覽確認。"
            + "翻譯字幕見播放器下方區塊，"
            + "無官方字幕時用系統音訊字幕（ReplayKit）。"
    }

    // Bilibili 直播彈幕唯讀接入：依聊天預設管線（語言偵測／
    // 去重／抽樣／重要優先／原文＋譯文），接不到照實降級。
    func startBiliDanmaku(roomId: Int64) {
        connection.stop()
        messages = []
        droppedCount = 0
        msgsPerMinute = 0
        kind = .bilibili
        refinePending = []
        refineDegraded = false
        if let settings = settings {
            configure(settings: settings)
            kind = .bilibili
        }
        danmaku.onStatus = { [weak self] s in self?.status = s }
        danmaku.onMessage = { [weak self] user, text in
            guard let self = self else { return }
            self.counter += 1
            self.ingest(ChatMessage(
                id: "bili-\(self.counter)", author: user, text: text,
                timestampMs: Int64(Date().timeIntervalSince1970 * 1000)))
        }
        danmaku.start(roomId: roomId)
    }

    func stopDanmaku() { danmaku.stop() }

    // 雙軌精修（聊天／彈幕）：快速譯文先顯示，累積 10 則後
    // Index 批次精修（俚語／前後文／術語表），只替換對應句
    // 不跳動；只有已啟用 Index 範本才送出，失敗降載保留快速。
    private func queueRefine(id: String) {
        guard let settings = settings,
              settings.backendType == .indexTranslate,
              settings.refineEnabled, !refineDegraded else { return }
        refinePending.append(id)
        if refinePending.count >= 10 { flushRefine() }
    }

    func flushRefine() {
        guard let settings = settings, !refineInFlight,
              !refinePending.isEmpty else { return }
        let ids = Array(refinePending.prefix(15))
        refinePending.removeFirst(ids.count)
        let targets = messages.filter { ids.contains($0.id) }
        if targets.isEmpty { return }
        refineInFlight = true
        let context = messages.suffix(20)
            .map { "\($0.author)：\($0.original)" }
            .joined(separator: "\n")
        let service = TranslationService(settings: settings)
        let lines = targets.map { $0.original }
        Task {
            let refined = await service.refineBatch(
                lines, context: context,
                targetLang: settings.targetLang)
            await MainActor.run {
                refineInFlight = false
                if let refined = refined {
                    for (target, out) in zip(targets, refined) {
                        if let idx = messages.firstIndex(
                            where: { $0.id == target.id }) {
                            if messages[idx].fastTranslated == nil {
                                messages[idx].fastTranslated =
                                    messages[idx].translated
                            }
                            messages[idx].translated = out
                            messages[idx].refined = true
                        }
                    }
                } else {
                    // 限流／逾時／不一致：降載，本場保留快速譯文
                    refineDegraded = true
                    refinePending = []
                    status += "（精修軌失敗已降載，保留快速譯文）"
                }
                if refinePending.count >= 10 { flushRefine() }
            }
        }
    }

    func reconnect() {
        if let id = currentVideoId {
            startYouTube(videoId: id)
        } else if let ch = currentChannel {
            startTwitch(channel: ch)
        }
    }

    func stop() {
        connection.stop()
        status = "聊天室已停止"
    }

    private func ingest(_ msg: ChatMessage) {
        // 直播暫停期間訊息不顯示（計丟棄）；重播暫停只是暫停跟隨，
        // 訊息保留在緩衝、繼續後依進度補顯示，不丟棄（連線層處理）。
        if paused && kind != .replay {
            droppedCount += 1
            return
        }
        guard let settings = settings else { return }
        let isReplayMsg = kind == .replay && msg.videoOffsetMs >= 0
        // 重播以影片時間軸為「現在」：刷屏窗／抽樣間隔都以影片時間計，
        // 密度以時間軸前 60 秒則數計，整頁載入不誤判熱門。
        let now = isReplayMsg
            ? Date(timeIntervalSince1970: Double(msg.videoOffsetMs) / 1000)
            : Date()
        let rate = isReplayMsg
            ? LiveChatCore.densityPerMinute(replayLoaded, msg.videoOffsetMs)
            : nil
        let outcome = pipeline.ingest(msg, now: now,
                                      ratePerMinuteOverride: rate)
        droppedCount = pipeline.droppedCount
        msgsPerMinute = rate ?? pipeline.msgsPerMinute
        let key = LiveChatCore.normalizeRepeat(msg.text)

        switch outcome {
        case .merged(let count):
            if let idx = messages.lastIndex(
                where: { $0.normalizedKey == key && !key.isEmpty }) {
                messages[idx].repeatCount = count
            }
            return
        case .droppedSampling:
            return
        default:
            break
        }

        counter += 1
        var display = DisplayChatMessage(
            id: msg.id.isEmpty ? "local-\(counter)" : msg.id,
            author: msg.author, original: msg.text, translated: nil,
            lang: LiveChatCore.detectLang(msg.text), badge: msg.badge,
            priority: msg.priority, note: nil, normalizedKey: key,
            timeText: isReplayMsg
                ? LiveChatCore.formatVideoTime(msg.videoOffsetMs)
                : LiveChatCore.formatClockTime(msg.timestampMs))

        switch outcome {
        case .originalOnly(let reason, let lang):
            display.lang = lang
            display.note = reason
            append(display)
        case .convertedTraditional(let converted, let lang):
            display.lang = lang
            display.translated = converted
            display.note = "簡體轉繁體（本地轉換）"
            append(display)
        case .cached(let translation, let lang):
            display.lang = lang
            display.translated = translation
            append(display)
            queueRefine(id: display.id)
        case .translate(let lang):
            display.lang = lang
            if !settings.hasBackend {
                display.note = "未設定翻譯後端，只顯示原文（到「設定」填端點或 Windows 本地版）"
                append(display)
                return
            }
            display.translating = true
            append(display)
            let displayId = display.id
            let original = msg.text
            pipeline.beginTranslation()
            let service = TranslationService(settings: settings)
            Task { [weak self] in
                do {
                    let translated = try await service.translate(
                        original, sourceLang: lang,
                        targetLang: settings.targetLang)
                    await MainActor.run {
                        guard let self = self else { return }
                        self.pipeline.recordTranslation(
                            original: original, translation: translated,
                            now: now)
                        self.pipeline.endTranslation()
                        if let idx = self.messages.firstIndex(
                            where: { $0.id == displayId }) {
                            self.messages[idx].translated = translated
                            self.messages[idx].translating = false
                            self.queueRefine(id: displayId)
                        }
                    }
                } catch {
                    await MainActor.run {
                        guard let self = self else { return }
                        self.pipeline.endTranslation()
                        if let idx = self.messages.firstIndex(
                            where: { $0.id == displayId }) {
                            self.messages[idx].translating = false
                            self.messages[idx].note = "翻譯失敗，只顯示原文：\((error as? LocalizedError)?.errorDescription ?? error.localizedDescription)"
                        }
                    }
                }
            }
        case .merged, .droppedSampling:
            break
        }
    }

    private func append(_ display: DisplayChatMessage) {
        messages.append(display)
        let cap = (kind == .replay && !connection.replayFollowMode) ? 300 : 150
        if messages.count > cap {
            messages.removeFirst(messages.count - cap)
        }
        if !followingScroll {
            newWhileAway += 1
        }
    }
}

// 播放器進度橋：WKWebView 內 IFrame infoDelivery 追蹤 currentTime，
// 聊天重播跟隨／seek 對齊靠它（與 Android 版相同作法）。
final class PlayerBridge {
    weak var webView: WKWebView?
    // 已載入的 embed HTML：版面切換（直向／橫向／App 內全螢幕）
    // 重用同一 WKWebView 時靠它避免重載播放器（重載會中斷播放、
    // 聊天重播進度歸零，是全螢幕整合不順的根因之一）。
    var lastHTML: String = ""
    // 播放器導向 Bilibili 登入頁時通知介面顯示提示（已攔下）。
    var onLoginRedirect: (() -> Void)?

    func currentTimeSeconds() async -> Double? {
        guard let webView = webView else { return nil }
        let result = try? await webView.evaluateJavaScript(
            "(function(){var y=window.__ailiveYt;return y?y.time:-1;})()")
        if let n = result as? NSNumber {
            let v = n.doubleValue
            return v >= 0 ? v : nil
        }
        return nil
    }

    // 播放設定（v0.4.6）：YouTube 嵌入以 IFrame postMessage 指令
    // 控制速度／音量／靜音（enablejsapi=1）。指令送出不等於
    // 播放器一定接受（直播／內容限制可能忽略），介面如實明示；
    // Twitch／Bilibili 嵌入不送指令、不假裝可調。
    func sendYouTubeCommand(_ funcName: String, argsJS: String) {
        guard let webView = webView else { return }
        let js = "(function(){var f=document.getElementById('yt');"
            + "if(f&&f.contentWindow)f.contentWindow.postMessage("
            + "JSON.stringify({event:'command',func:'" + funcName
            + "',args:[" + argsJS + "]}),'*');})()"
        webView.evaluateJavaScript(js, completionHandler: nil)
    }

    // 讀嵌入播放器回報的速度／音量／畫質（infoDelivery 有回報
    // 才有值；讀不到回空字串，介面明示未回報、不假造畫質）。
    func playbackInfoText() async -> String {
        guard let webView = webView else { return "" }
        let result = try? await webView.evaluateJavaScript(
            "(function(){var y=window.__ailiveYt;"
            + "return y?JSON.stringify({rate:y.rate,vol:y.vol,"
            + "muted:y.muted,quality:y.quality}):'';})()")
        return result as? String ?? ""
    }

    // Bilibili 官方外鏈播放器查證：player.html 未提供可靠的進度
    // postMessage 協定（不像 YouTube IFrame infoDelivery）。這裡
    // 被動收集任何帶 currentTime 的訊息供介面顯示／一鍵校正，
    // 沒有訊息時回 nil，字幕改用可校正計時，不假裝自動同步。
    func biliReportedTimeSeconds() async -> Double? {
        guard let webView = webView else { return nil }
        let result = try? await webView.evaluateJavaScript(
            "(function(){var b=window.__ailiveBili;return b?b.time:-1;})()")
        if let n = result as? NSNumber {
            let v = n.doubleValue
            return v >= 0 ? v : nil
        }
        return nil
    }
}

struct WebEmbedView: UIViewRepresentable {
    let html: String
    let bridge: PlayerBridge

    func makeUIView(context: Context) -> WKWebView {
        // 重用既有 WKWebView：旋轉／展開全螢幕不重載播放器。
        if let existing = bridge.webView {
            existing.navigationDelegate = context.coordinator
            return existing
        }
        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        config.mediaTypesRequiringUserActionForPlayback = []
        let webView = WKWebView(frame: .zero, configuration: config)
        webView.scrollView.isScrollEnabled = false
        webView.navigationDelegate = context.coordinator
        bridge.webView = webView
        return webView
    }

    func updateUIView(_ webView: WKWebView, context: Context) {
        bridge.webView = webView
        webView.navigationDelegate = context.coordinator
        if bridge.lastHTML != html {
            bridge.lastHTML = html
            webView.loadHTMLString(html, baseURL: URL(string: "https://localhost/"))
        }
    }

    func makeCoordinator() -> Coordinator { Coordinator(bridge: bridge) }
    final class Coordinator: NSObject, WKNavigationDelegate {
        let bridge: PlayerBridge
        init(bridge: PlayerBridge) { self.bridge = bridge }
        // Bilibili 登入導向攔截：不在播放器裡開登入視窗，
        // 取消導向並讓介面顯示白話提示＋下一步。
        func webView(_ webView: WKWebView,
                     decidePolicyFor navigationAction: WKNavigationAction,
                     decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
            if let url = navigationAction.request.url?.absoluteString,
               BilibiliCore.isBilibiliLoginURL(url) {
                decisionHandler(.cancel)
                bridge.onLoginRedirect?()
                return
            }
            decisionHandler(.allow)
        }
    }
}

func embedHTML(youtubeId: String?, twitchChannel: String?,
               biliSrc: String? = nil) -> String? {
    let src: String
    if let id = youtubeId {
        src = "https://www.youtube.com/embed/\(id)?playsinline=1&rel=0&enablejsapi=1"
    } else if let ch = twitchChannel {
        src = "https://player.twitch.tv/?channel=\(ch)&parent=localhost&muted=false"
    } else if let bili = biliSrc {
        // Bilibili 官方外鏈播放器／官方直播嵌入頁（地區／會員／
        // 付費由官方播放器如實顯示，App 不繞過）
        src = bili
    } else {
        return nil
    }
    // IFrame infoDelivery：訂閱播放狀態取得 currentTime（聊天重播跟隨用）
    let script = """
    window.__ailiveYt={state:-99,time:-1,dur:0,rate:1,vol:-1,muted:false,quality:''};
    window.addEventListener('message',function(e){try{
    var d=typeof e.data==='string'?JSON.parse(e.data):e.data;
    if(d&&d.event==='infoDelivery'&&d.info){var y=window.__ailiveYt;
    if(typeof d.info.playerState==='number')y.state=d.info.playerState;
    if(typeof d.info.duration==='number')y.dur=d.info.duration;
    if(typeof d.info.currentTime==='number')y.time=d.info.currentTime;
    if(typeof d.info.playbackRate==='number')y.rate=d.info.playbackRate;
    if(typeof d.info.volume==='number')y.vol=d.info.volume;
    if(typeof d.info.muted==='boolean')y.muted=d.info.muted;
    if(typeof d.info.playbackQuality==='string')y.quality=d.info.playbackQuality;}
    if(d&&d.event==='onPlaybackQualityChange'&&typeof d.info==='string')
    window.__ailiveYt.quality=d.info;}catch(err){}});
    setInterval(function(){var f=document.getElementById('yt');
    if(f&&f.contentWindow)f.contentWindow.postMessage(
    JSON.stringify({event:'listening',id:1}),'*');},2000);
    window.__ailiveBili={time:-1};
    window.addEventListener('message',function(e){try{
    var d=typeof e.data==='string'?JSON.parse(e.data):e.data;
    if(!d)return;
    var t=null;
    if(typeof d.currentTime==='number')t=d.currentTime;
    else if(d.data&&typeof d.data.currentTime==='number')
    t=d.data.currentTime;
    else if(d.info&&typeof d.info.currentTime==='number')
    t=d.info.currentTime;
    if(t!==null&&t>=0)window.__ailiveBili.time=t;
    }catch(err){}});
    """
    return """
    <!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1">
    <style>html,body{margin:0;padding:0;background:#000;height:100%}iframe{border:0;width:100%;height:100%}</style>
    </head><body><iframe id="yt" src="\(src)" scrolling="no" border="0" frameborder="no" framespacing="0" allowfullscreen="true" allow="autoplay; encrypted-media; picture-in-picture; fullscreen"></iframe>
    <script>\(script)</script></body></html>
    """
}

// ---------- Bilibili 官方字幕翻譯同步 ----------
// 官方 CC／AI 字幕軌匿名可取得時解析＋翻譯＋同步顯示；需登入時
// 如實明示（不要求貼 SESSDATA、不讀 Cookie），無字幕改用既有
// ReplayKit 系統音訊／Apple Speech 路徑（下方區塊）。
// 進度同步：官方外鏈播放器無可靠 postMessage 進度，用可校正計時
// （開始同步／±1／±5 秒／暫停繼續），介面明示，不假裝自動同步。
@MainActor
final class BiliSubtitleViewModel: ObservableObject {
    @Published var status: String = ""
    @Published var tracks: [BilibiliCore.SubtitleTrack] = []
    @Published var selectedTrackId: String = ""
    @Published var cueCount: Int = 0
    @Published var currentOriginal: String = ""
    @Published var currentTranslated: String = ""
    @Published var clockText: String = "0:00"
    @Published var clockRunning: Bool = false
    @Published var clockStarted: Bool = false
    @Published var reportedTimeText: String?
    @Published var currentFast: String = ""
    @Published var refineStatus: String = ""
    // 官方字幕軌需登入（匿名取得不到）：介面顯示登入提示卡，
    // 不只藏在狀態小字裡。
    @Published var needsLoginForSubtitles: Bool = false
    private var refined: [String: String] = [:]
    private var refineDegraded = false

    private var cues: [BilibiliCore.SubtitleCue] = []
    private var clock = BilibiliCore.SubtitleClock()
    private var settings: SettingsStore?
    private var translations: [String: String] = [:]
    private var translating: Set<String> = []
    private var batchInFlight: Set<Int> = []
    private var refineTranslating: Set<String> = []
    private var loadGeneration = 0

    func configure(settings: SettingsStore) {
        self.settings = settings
    }

    func reset(note: String = "") {
        loadGeneration += 1
        tracks = []
        selectedTrackId = ""
        cues = []
        cueCount = 0
        currentOriginal = ""
        currentTranslated = ""
        clock = BilibiliCore.SubtitleClock()
        clockText = "0:00"
        clockRunning = false
        clockStarted = false
        reportedTimeText = nil
        currentFast = ""
        refineStatus = ""
        refined = [:]
        refineDegraded = false
        needsLoginForSubtitles = false
        status = note
    }

    func loadTracks(bvid: String, cid: Int64) {
        reset(note: BiliAuthService.shared.isLoggedIn
            ? "查詢官方 CC／AI 字幕軌中（已 QR 登入，帶登入查詢）…"
            : "查詢官方 CC／AI 字幕軌中（免登入）…")
        let gen = loadGeneration
        Task {
            do {
                let found = try await BilibiliService.shared
                    .subtitleTracks(bvid: bvid, cid: cid)
                guard gen == loadGeneration else { return }
                if found.isEmpty {
                    needsLoginForSubtitles = true
                    status = BiliAuthService.shared.isLoggedIn
                        ? "官方字幕軌取得不到（已 QR 登入仍無軌："
                            + "可能此影片無官方字幕、會員／地區限制，"
                            + "只用帳號權限不繞過）。請用下方「系統音訊"
                            + "字幕（ReplayKit）」擷取播放聲音辨識翻譯，"
                            + "或在官方播放器內開字幕看原文。"
                        : "官方字幕軌匿名取得不到（Bilibili 多半需登入"
                            + "才回傳 CC／AI 字幕軌）。下一步：到「設定 → "
                            + "Bilibili」QR 掃碼登入後重新載入影片；"
                            + "App 不要求貼 SESSDATA、不讀播放器 Cookie。"
                            + "或用下方「系統音訊字幕（ReplayKit）」"
                            + "擷取播放聲音辨識翻譯。"
                    return
                }
                tracks = found
                // 優先中文軌，其次第一軌
                let preferred = found.first {
                    $0.lan.lowercased().hasPrefix("zh")
                } ?? found[0]
                status = "取得 \(found.count) 條官方字幕軌，載入「"
                    + preferred.label + "」中…"
                select(track: preferred)
            } catch {
                guard gen == loadGeneration else { return }
                let msg = (error as? LocalizedError)?.errorDescription
                    ?? error.localizedDescription
                status = "官方字幕軌查詢失敗：\(msg)"
                    + "可改用下方系統音訊字幕（ReplayKit）。"
            }
        }
    }

    func select(track: BilibiliCore.SubtitleTrack) {
        selectedTrackId = track.id
        cues = []
        cueCount = 0
        currentOriginal = ""
        currentTranslated = ""
        clock = BilibiliCore.SubtitleClock()
        clockStarted = false
        clockRunning = false
        clockText = "0:00"
        let gen = loadGeneration
        Task {
            do {
                let loaded = try await BilibiliService.shared
                    .subtitleCues(url: track.url)
                guard gen == loadGeneration else { return }
                cues = loaded
                cueCount = loaded.count
                status = "官方字幕「\(track.label)」共 \(loaded.count) 句。"
                    + "按播放器播放的同時按「開始同步」，譯文會跟著顯示；"
                    + "不同步時用 ±1／±5 秒校正（官方外鏈播放器不回報"
                    + "可靠進度，無法自動同步）。"
            } catch {
                guard gen == loadGeneration else { return }
                let msg = (error as? LocalizedError)?.errorDescription
                    ?? error.localizedDescription
                status = "字幕內容載入失敗：\(msg)"
                    + "可改用下方系統音訊字幕（ReplayKit）。"
            }
        }
    }

    func startSync() {
        clock.start(from: 0, at: Date())
        syncClockState()
        tick()
    }

    func togglePause() {
        if clock.running {
            clock.pause(at: Date())
        } else if clock.started {
            clock.resume(at: Date())
        } else {
            clock.start(from: 0, at: Date())
        }
        syncClockState()
        tick()
    }

    func nudge(_ delta: Double) {
        if !clock.started { clock.start(from: 0, at: Date()) }
        clock.nudge(delta, at: Date())
        syncClockState()
        tick()
    }

    func calibrate(to seconds: Double) {
        clock.calibrate(to: seconds, at: Date())
        if !clock.running { clock.resume(at: Date()) }
        syncClockState()
        tick()
    }

    private func syncClockState() {
        clockRunning = clock.running
        clockStarted = clock.started
    }

    // 每 0.5 秒由影片頁呼叫：更新目前句＋預翻下一句。
    func tick(reportedTime: Double? = nil) {
        if let reported = reportedTime {
            reportedTimeText = "播放器回報進度 "
                + BilibiliCore.formatClock(reported)
                + "（未驗證可靠，可按「用回報進度校正」）"
            lastReportedTime = reported
        }
        let now = Date()
        let t = clock.time(at: now)
        clockText = BilibiliCore.formatClock(t)
        guard !cues.isEmpty else { return }
        let cue = BilibiliCore.cue(at: t, in: cues)
        let original = cue?.content ?? ""
        if original != currentOriginal {
            currentOriginal = original
            currentTranslated = translations[original] ?? ""
            if !original.isEmpty { translate(original) }
        } else if currentTranslated.isEmpty,
                  let cached = translations[original] {
            currentTranslated = cached
        }
        // 雙軌：快速軌即時逐句顯示；精修軌（只有已啟用 Index
        // 範本）批次依前後文精修，回來只替換對應句不跳動。
        if let cue = cue, let idx = cues.firstIndex(of: cue) {
            if idx + 1 < cues.count {
                translate(cues[idx + 1].content)
            }
            if settings?.backendType == .indexTranslate,
               settings?.refineEnabled ?? false, !refineDegraded {
                batchWindow(from: idx)
            }
        }
        // 目前句顯示精修優先，快速譯文保留可查
        if !currentOriginal.isEmpty {
            currentFast = translations[currentOriginal] ?? ""
            if let r = refined[currentOriginal] {
                currentTranslated = r
                refineStatus = "Index 精修（快速譯文保留下方）"
            } else if settings?.backendType == .indexTranslate,
                      settings?.refineEnabled ?? false {
                refineStatus = refineDegraded
                    ? "精修軌已降載，顯示快速譯文"
                    : "快速譯文（精修中…）"
            } else {
                refineStatus = ""
            }
        }
    }

    private(set) var lastReportedTime: Double?

    private func batchWindow(from idx: Int) {
        guard let settings = settings,
              !batchInFlight.contains(idx) else { return }
        let end = min(cues.count, idx + 15)
        let window = Array(cues[idx..<end])
        let pending = window.filter {
            refined[$0.content] == nil
                && !refineTranslating.contains($0.content)
        }
        if pending.isEmpty { return }
        batchInFlight.insert(idx)
        for cue in pending { refineTranslating.insert(cue.content) }
        let service = TranslationService(settings: settings)
        let lines = pending.map { $0.content }
        let contextStart = max(0, idx - 3)
        let context = cues[contextStart..<min(cues.count, idx + 18)]
            .map { $0.content }.joined(separator: "\n")
        Task {
            let results = await service.refineBatch(
                lines, context: context,
                targetLang: settings.targetLang)
            if let results = results {
                for (cue, out) in zip(pending, results) {
                    refined[cue.content] = out
                    refineTranslating.remove(cue.content)
                    if currentOriginal == cue.content {
                        currentTranslated = out
                    }
                }
            } else {
                // 限流／逾時／不一致：降載保留快速譯文
                refineDegraded = true
                for cue in pending {
                    refineTranslating.remove(cue.content)
                }
                refineStatus = "精修軌失敗已降載，顯示快速譯文"
            }
            batchInFlight.remove(idx)
        }
    }

    private func translate(_ text: String) {
        guard let settings = settings, !text.isEmpty,
              translations[text] == nil,
              !translating.contains(text) else { return }
        // 已是目標語言（繁中）只顯示原文；簡體走本地轉繁體
        let lang = LiveChatCore.detectLang(text)
        if settings.targetLang == "zh-TW"
            && (lang == "zh-TW" || lang == "zh") {
            translations[text] = text
            if currentOriginal == text { currentTranslated = text }
            return
        }
        translating.insert(text)
        let service = TranslationService(settings: settings)
        Task {
            do {
                let out = try await service.translate(
                    text, sourceLang: lang,
                    targetLang: settings.targetLang,
                    purpose: .subtitle)
                translations[text] = out
                if currentOriginal == text { currentTranslated = out }
            } catch {
                if currentOriginal == text && currentTranslated.isEmpty {
                    status = "字幕翻譯失敗，只顯示原文："
                        + ((error as? LocalizedError)?.errorDescription
                           ?? error.localizedDescription)
                }
            }
            translating.remove(text)
        }
    }
}


struct VideoView: View {
    @EnvironmentObject var settings: SettingsStore
    @Environment(\.verticalSizeClass) var verticalSizeClass
    @StateObject private var chat = ChatViewModel()
    @StateObject private var comments = CommentsViewModel()
    @State private var engineSwitchStatus: String = ""
    @StateObject private var auth: ChatAuthService
    @State private var link: String = ""
    @State private var embed: String?
    @State private var loadedYtId: String?
    @State private var loadedTwitchChannel: String?
    // v0.4.0 Bilibili 狀態
    @StateObject private var biliSubs = BiliSubtitleViewModel()
    @State private var biliLink: BiliLink?
    @State private var biliTitle: String = ""
    @State private var biliInfoText: String = ""
    @State private var biliPages: [BilibiliCore.BiliPage] = []
    @State private var biliEpisodes: [BilibiliCore.BiliEpisode] = []
    @State private var biliBvid: String?
    @State private var biliAid: Int64?
    @State private var biliCid: Int64?
    @State private var biliPage: Int = 1
    @State private var biliEpId: Int64?
    @State private var biliBlocked = false   // 播放前檢查判定不可播：不載錯誤頁
    @State private var errorText: String?
    @State private var bridge = PlayerBridge()
    @State private var showWizard: String?
    @State private var showBiliQrLogin: Bool = false
    @State private var biliSendPreview: Bool = false
    @ObservedObject private var biliAuth = BiliAuthService.shared
    // 搜尋
    @State private var searchKeyword: String = ""
    @State private var searchResults: [SearchResultItem] = []
    @State private var searchStatus: String =
        "免金鑰搜尋：點結果直接播放並連聊天。"
    @State private var searchContinuation: String?
    @State private var searchState: (key: String, version: String,
                                     usingDataApi: Bool) =
        ("", "2.20240101.00.00", false)
    @State private var searching: Bool = false
    // 搜尋結果翻譯（Bilibili 標題／簡介／UP 主，原文切換、快取去重）
    @State private var searchTranslated: [String: String] = [:]
    @State private var showSearchTranslation: Bool = false
    @State private var keywordTargetIdx: Int = 0  // 0不翻 1簡中 2日 3英
    @State private var draftToneIdx: Int = 1      // 禮貌/口語/粉絲
    @State private var biliDraft: String = ""
    // 發言
    @State private var composeText: String = ""
    @State private var composeStatus: String = ""
    @State private var composeBusy: Bool = false
    @State private var previewPair: (original: String, translated: String)?
    // App 內全螢幕：播放器填滿畫面、翻譯字幕／聊天疊加保留
    // （WKWebView 系統全螢幕由 iOS 接管、疊不了字幕的替代路）。
    @State private var playerExpanded: Bool = false
    // 播放設定面板（v0.4.6）
    @State private var showPlaybackSettings: Bool = false
    @State private var playbackRate: Double = 1.0
    @State private var playbackVolume: Double = 100
    @State private var playbackMuted: Bool = false
    @State private var playbackQualityText: String = ""
    @State private var playbackPanelStatus: String = ""

    init(settings: SettingsStore) {
        _auth = StateObject(wrappedValue: ChatAuthService(settings: settings))
    }

    var body: some View {
        NavigationStack {
            GeometryReader { geo in
                if playerExpanded && embed != nil {
                    expandedBody(geo: geo)
                } else if verticalSizeClass == .compact && embed != nil {
                    landscapeBody(geo: geo)
                } else {
                    portraitBody
                }
            }
            .navigationTitle("影片翻譯")
            .onAppear {
                chat.configure(settings: settings)
                comments.configure(settings: settings)
                biliSubs.configure(settings: settings)
                bridge.onLoginRedirect = {
                    biliInfoText = BilibiliCore.loginRedirectPrompt
                    errorText = BilibiliCore.loginRedirectPrompt
                }
            }
            .toolbar(playerExpanded ? .hidden : .automatic,
                     for: .navigationBar)
            .toolbar(playerExpanded ? .hidden : .automatic,
                     for: .tabBar)
            .statusBarHidden(playerExpanded)
            .task { await playerTimeLoop() }
            .sheet(isPresented: $showBiliQrLogin) {
                BiliQrLoginView(auth: biliAuth)
            }
            .sheet(isPresented: $showPlaybackSettings) {
                playbackSettingsPanel
            }
            .sheet(item: Binding(
                get: { showWizard.map { WizardPlatform(id: $0) } },
                set: { showWizard = $0?.id })) { item in
                ChatAuthWizardView(platform: item.id, auth: auth)
                    .environmentObject(settings)
            }
            .alert("翻譯預覽", isPresented: Binding(
                get: { previewPair != nil },
                set: { if !$0 { previewPair = nil } })) {
                Button("送出譯文") {
                    if let pair = previewPair { sendDirect(pair.translated) }
                    previewPair = nil
                }
                Button("送出原文") {
                    if let pair = previewPair { sendDirect(pair.original) }
                    previewPair = nil
                }
                Button("取消", role: .cancel) { previewPair = nil }
            } message: {
                if let pair = previewPair {
                    Text("原文：\(pair.original)\n譯文：\(pair.translated)")
                }
            }
        }
    }

    // v0.2.1 順序（觀眾體感）：舊順序搜尋大區塊在播放器之前，播放
    // 畫面被推到首屏外。新順序：連結→播放器（首屏可見）→開始/字幕
    // 開關控制列緊鄰播放器→聊天→發言→搜尋（預設收合）→設定分頁
    // 最後。四入口順序維持影片→對話→語音→畫面截圖文字（不改）。
    private var portraitBody: some View {
        ScrollView {
            VStack(spacing: 10) {
                linkRow
                if let errorText = errorText {
                    Text(errorText).font(.footnote).foregroundColor(.red)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                playerArea
                playerControls
                engineRow
                if biliLink != nil {
                    biliSection
                }
                // 首屏減雜（v0.4.6）：系統音訊與長說明收合，
                // 首屏只留播放器＋字幕＋主要控制；功能不刪，
                // 需要時展開（系統音訊啟動入口在展開區內）。
                DisclosureGroup("系統音訊字幕（ReplayKit，需要時展開）") {
                    SystemAudioSection()
                }
                DisclosureGroup("播放與字幕說明") {
                    VStack(alignment: .leading, spacing: 6) {
                        BoundaryNote(text: PipelineCopy.twoStepNote(settings.backendType) + PipelineCopy.textOnlyPathsNote + "無官方字幕時請用系統音訊字幕（需簽章真機、未驗證）或聊天翻譯。")
                        BoundaryNote(text: "字幕來源：系統音訊（ReplayKit，需簽章真機）、官方 CC、Bilibili 字幕軌、聊天／麥克風翻譯或 Windows 本地版。官方字幕請在播放器內按 CC；系統全螢幕無法疊加字幕，請用 App 內全螢幕。不繞 DRM／會員／付費／地區限制。")
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
                if !settings.hasBackend {
                    Text(settings.backendDescription)
                        .font(.footnote).foregroundColor(.orange)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                chatPanel
                composeSection
                commentsSection
                searchSection
            }
            .padding(.horizontal)
            .padding(.bottom, 12)
            // 平板/大螢幕限寬置中，不拉太寬難讀
            .frame(maxWidth: 640)
            .frame(maxWidth: .infinity)
        }
        // 鍵盤不遮輸入框：可互動收鍵盤，捲動自動避開焦點欄位
        .scrollDismissesKeyboard(.interactively)
    }

    // 播放器正下方控制列（拇指可及、觸控≥44pt）：字幕開關在
    // 這裡與播放設定／設定頁同步（v0.4.6 移除播放器左上重複
    // 疊加鈕，不壓四角）；按鈕多時橫向捲動、不擠壓文字。
    private var playerControls: some View {
        ScrollView(.horizontal, showsIndicators: false) {
        HStack(spacing: 8) {
            Button(settings.subtitleToggleLabel) {
                settings.subtitleVisible.toggle()
            }
            .buttonStyle(.borderedProminent)
            .frame(minHeight: 44)
            .accessibilityLabel(settings.subtitleVisible
                                ? "隱藏翻譯字幕" : "顯示翻譯字幕")
            Button(settings.overlayEnabled ? "聊天疊加：開" : "聊天疊加：關") {
                settings.overlayEnabled.toggle()
            }
            .buttonStyle(.bordered)
            .frame(minHeight: 44)
            if biliLink != nil && !(biliLink?.isLive ?? false) {
                Button(settings.biliDanmaku ? "彈幕：開" : "彈幕：關") {
                    settings.biliDanmaku.toggle()
                    refreshBiliEmbed()
                }
                .buttonStyle(.bordered)
                .frame(minHeight: 44)
                .accessibilityLabel(settings.biliDanmaku
                                    ? "關閉 Bilibili 彈幕"
                                    : "開啟 Bilibili 彈幕")
            }
            if embed != nil {
                Button(playerExpanded ? "退出全螢幕" : "App 內全螢幕") {
                    playerExpanded.toggle()
                    // 進入用記住的橫向方向，退出還原直向
                    requestOrientation(landscape: playerExpanded)
                }
                .buttonStyle(.bordered)
                .frame(minHeight: 44)
                .accessibilityLabel(playerExpanded
                                    ? "退出 App 內全螢幕"
                                    : "App 內全螢幕（保留翻譯字幕疊加）")
            }
            if playerExpanded && embed != nil {
                // 全螢幕翻面（v0.4.5）：切換橫向兩方向，字幕／
                // 聊天疊加在 playerArea 內跟著翻、不重疊、
                // 不重載播放器；方向記住，退出還原直向。
                Button("翻面") {
                    settings.fullscreenLandscapeRight.toggle()
                    requestOrientation(landscape: true)
                }
                .buttonStyle(.bordered)
                .frame(minWidth: 64, minHeight: 44)
                .accessibilityLabel("翻面：切換全螢幕橫向方向（目前"
                    + (settings.fullscreenLandscapeRight
                        ? "向右橫向" : "向左橫向") + "）")
            }
            Button("播放設定") {
                showPlaybackSettings = true
                refreshPlaybackInfo()
            }
            .buttonStyle(.bordered)
            .frame(minHeight: 44)
            .accessibilityLabel("播放設定：速度、音量、字幕、官方 CC、畫質、全螢幕與翻面")
        }
        .fixedSize(horizontal: true, vertical: false)
        }
    }

    // 橫向：左播放器＋聊天疊加、右聊天面板（不擋控制、字幕在播放器
    // 底部，聊天疊加在播放器左側垂直置中）。WKWebView 系統全螢幕無法疊加
    // App 介面，誠實標示：請橫向使用 App 內畫面看疊加。
    private func landscapeBody(geo: GeometryProxy) -> some View {
        HStack(spacing: 8) {
            VStack(spacing: 6) {
                playerArea
                playerControls
                engineRow
                BoundaryNote(text: "聊天疊加在左側（最近 8 則），捲動請用右側面板；系統全螢幕無法疊加，請退出後再切字幕開關。")
            }
            .frame(width: geo.size.width * 0.58)
            VStack(spacing: 6) {
                chatPanel
                composeSection
            }
            .frame(width: geo.size.width * 0.40)
        }
        .padding(.horizontal, 8)
    }

    // App 內全螢幕：黑底填滿、播放器置中、控制列在下方，
    // 翻譯字幕與聊天疊加照常（playerArea 內建）。與系統全螢幕
    // 不同，這裡 App 介面還在，所以字幕疊加不會消失；播放器
    // 重用同一 WKWebView，展開／退出不重載、不中斷播放。
    private func expandedBody(geo: GeometryProxy) -> some View {
        VStack(spacing: 6) {
            playerArea
                .frame(maxWidth: geo.size.width,
                       maxHeight: geo.size.height - 96)
            playerControls
            Text("聊天疊加僅最近 8 則・捲動聊天請退出全螢幕")
                .font(.caption).foregroundColor(.white.opacity(0.8))
        }
        .padding(.horizontal, 8)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Color.black)
    }

    private func requestOrientation(landscape: Bool) {
        guard let scene = UIApplication.shared.connectedScenes
            .first(where: { $0.activationState == .foregroundActive })
            as? UIWindowScene else { return }
        // 翻面：指定單一橫向方向（記住的偏好），不是 .landscape
        // 兩方向任選，否則按翻面可能沒反應
        let mask: UIInterfaceOrientationMask = landscape
            ? (settings.fullscreenLandscapeRight
                ? .landscapeRight : .landscapeLeft)
            : .portrait
        scene.requestGeometryUpdate(
            .iOS(interfaceOrientations: mask)) { _ in }
    }

    // 影片頁播放區引擎顯示＋切換入口（v0.4.5，macOS v0.1.5
    // 鏡像）：不用進設定才知道現在用哪個引擎；切換即保存驗證，
    // 失敗就地明示。顯示與實際呼叫一致（effectiveEngineSummary）。
    private var engineRow: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 8) {
                Text(settings.effectiveEngineSummary)
                    .font(.footnote).foregroundColor(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
                Spacer()
                Menu("切換翻譯引擎") {
                    ForEach(BackendType.allCases, id: \.self) { type in
                        Button(type.label) {
                            let ok = type == .indexTranslate
                                ? settings.applyIndexTemplate()
                                : settings.applyBackend(type)
                            engineSwitchStatus = ok
                                ? "已切換並保存："
                                    + settings.effectiveEngineSummary
                                : "切換失敗：" + settings.lastSaveError
                        }
                    }
                }
                .fixedSize()
                .frame(minHeight: 44)
            }
            if !engineSwitchStatus.isEmpty {
                Text(engineSwitchStatus).font(.caption)
                    .foregroundColor(.secondary)
            }
            if !settings.lastSaveError.isEmpty {
                Text("⚠️ " + settings.lastSaveError)
                    .font(.caption).foregroundColor(.red)
            }
        }
    }

    private var linkRow: some View {
        HStack {
            TextField("貼 YouTube／Twitch／Bilibili 連結（BV／b23／直播）",
                      text: $link)
                .textFieldStyle(.roundedBorder)
                .autocorrectionDisabled()
                .textInputAutocapitalization(.never)
                .keyboardType(.URL)
                .frame(minHeight: 44)
                .submitLabel(.go)
                .onSubmit { load(link) }
            Button("載入") { load(link) }
                .buttonStyle(.borderedProminent)
                .frame(minWidth: 64, minHeight: 44)
        }
    }

    private var playerArea: some View {
        ZStack(alignment: .topTrailing) {
            if let embed = embed {
                WebEmbedView(html: embed, bridge: bridge)
                    .aspectRatio(16.0 / 9.0, contentMode: .fit)
                    .background(Color.black)
            } else {
                BoundaryNote(text: "貼直播／影片連結按「載入」，或下方搜尋；皆官方播放器並自動連聊天／彈幕翻譯，免登入、免金鑰。")
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .frame(minHeight: 120)
            }
            // Bilibili 翻譯字幕疊加（播放器底部；系統全螢幕無法疊加）
            if biliLink != nil && settings.subtitleVisible
                && !biliSubs.currentOriginal.isEmpty {
                VStack {
                    Spacer()
                    VStack(spacing: 2) {
                        if !biliSubs.currentTranslated.isEmpty
                            && biliSubs.currentTranslated
                                != biliSubs.currentOriginal {
                            Text(SubtitleWrap.wrap(SubtitlePunctuation.display(biliSubs.currentTranslated))).lineLimit(2)
                                .font(.headline).bold()
                                .foregroundColor(.white)
                                .multilineTextAlignment(.center)
                        }
                        Text(SubtitlePunctuation.display(biliSubs.currentOriginal)).lineLimit(2)
                            .font(.subheadline)
                            .foregroundColor(.white.opacity(0.85))
                            .multilineTextAlignment(.center)
                    }
                    .padding(.horizontal, 10)
                    .padding(.vertical, 6)
                    .background(Color.black.opacity(0.65))
                    .cornerRadius(10)
                    .padding(.horizontal, 12)
                    .padding(.bottom, 28)
                }
                .allowsHitTesting(false)
            }
        }
        // 聊天疊加（v0.4.6）：播放器左側垂直置中、不接收觸控、
        // 不壓四角；只受聊天疊加開關控制，隱藏翻譯字幕不影響
        // 聊天。WKWebView 系統全螢幕由 iOS 接管、無法疊加。
        .overlay(alignment: .leading) {
            if embed != nil && settings.overlayEnabled
                && !chat.messages.isEmpty {
                overlayChat
            }
        }
    }

    // 半透明聊天疊加（左側垂直置中）：最近 8 則、作者＋譯文（只看譯文
    // 沿用；無譯文顯示原文），不接收觸控、不擋播放器控制。
    private var overlayChat: some View {
        let alphas: [Double] = [0.35, 0.55, 0.75]
        let alpha = alphas[min(max(settings.overlayAlphaIdx, 0), 2)]
        return VStack(alignment: .leading, spacing: 3) {
            ForEach(chat.messages.suffix(8)) { msg in
                Text("\(msg.author)：\(overlayText(msg))")
                    .font(.system(size: settings.overlayFontSize))
                    .foregroundColor(.white)
                    .lineLimit(2)
            }
            if playerExpanded {
                Text("僅最近 8 則・捲動聊天請退出全螢幕")
                    .font(.caption2).foregroundColor(.white.opacity(0.85))
            }
        }
        .padding(8)
        .frame(maxWidth: 300, alignment: .leading)
        .background(Color(red: 0.02, green: 0.04, blue: 0.09).opacity(alpha))
        .cornerRadius(10)
        .padding(8)
        .allowsHitTesting(false)
    }

    private func overlayText(_ msg: DisplayChatMessage) -> String {
        if let t = msg.translated { return t }
        return msg.original
    }

    // ---------- 播放設定面板（v0.4.6） ----------
    // 集中速度／音量／我方字幕／官方 CC 引導／畫質／全螢幕／
    // 翻面，不壓播放器四角。能控制才給控制：YouTube 嵌入送
    // IFrame 指令；Twitch／Bilibili 明示不支援程式控制。
    private var officialPlaybackURL: URL? {
        if let id = loadedYtId {
            return URL(string: "https://www.youtube.com/watch?v=" + id)
        }
        if let ch = loadedTwitchChannel {
            return URL(string: "https://www.twitch.tv/" + ch)
        }
        if let link = biliLink {
            return URL(string: link.canonicalURL)
        }
        return nil
    }

    private func refreshPlaybackInfo() {
        playbackPanelStatus = ""
        guard loadedYtId != nil else {
            playbackQualityText = ""
            return
        }
        Task {
            let text = await bridge.playbackInfoText()
            guard let data = text.data(using: .utf8),
                  let obj = try? JSONSerialization.jsonObject(
                    with: data) as? [String: Any] else { return }
            if let rate = obj["rate"] as? Double, rate > 0 {
                playbackRate = rate
            }
            if let vol = obj["vol"] as? Double, vol >= 0 {
                playbackVolume = vol
            }
            if let muted = obj["muted"] as? Bool {
                playbackMuted = muted
            }
            if let q = obj["quality"] as? String, !q.isEmpty {
                playbackQualityText = Self.qualityLabel(q)
            }
        }
    }

    static func qualityLabel(_ raw: String) -> String {
        switch raw {
        case "hd2160": return "2160p（4K）"
        case "hd1440": return "1440p"
        case "hd1080": return "1080p"
        case "hd720": return "720p"
        case "large": return "480p"
        case "medium": return "360p"
        case "small": return "240p"
        case "tiny": return "144p"
        case "auto": return "自動"
        default: return raw
        }
    }

    private var playbackSettingsPanel: some View {
        NavigationStack {
            Form {
                Section("字幕") {
                    Toggle("我方翻譯字幕（字幕：開/關）",
                           isOn: $settings.subtitleVisible)
                    Toggle("聊天疊加（播放器左側）",
                           isOn: $settings.overlayEnabled)
                    BoundaryNote(text: "官方字幕請在播放器控制列按 CC；Bilibili 字幕軌在影片頁下方選軌。")
                    if let url = officialPlaybackURL {
                        Button("開啟官方頁面（調 CC／畫質）") {
                            UIApplication.shared.open(url)
                        }
                    }
                }
                Section("播放速度與音量") {
                    if loadedYtId != nil {
                        Picker("播放速度", selection: Binding(
                            get: { playbackRate },
                            set: { rate in
                                playbackRate = rate
                                bridge.sendYouTubeCommand(
                                    "setPlaybackRate",
                                    argsJS: String(rate))
                                playbackPanelStatus =
                                    "已送出速度指令；直播或播放器不支援時可能不生效，以播放器顯示為準。"
                            })) {
                            ForEach([0.5, 0.75, 1.0, 1.25, 1.5, 2.0],
                                    id: \.self) { rate in
                                Text(rate == 1.0 ? "正常（1×）"
                                     : "\(rate, specifier: "%.2g")×")
                                    .tag(rate)
                            }
                        }
                        HStack {
                            Text("音量")
                            Slider(value: Binding(
                                get: { playbackVolume },
                                set: { vol in
                                    playbackVolume = vol
                                    bridge.sendYouTubeCommand(
                                        "setVolume",
                                        argsJS: String(Int(vol)))
                                }), in: 0...100, step: 5)
                            Text("\(Int(playbackVolume))")
                                .font(.caption)
                                .frame(width: 36, alignment: .trailing)
                        }
                        Toggle("靜音", isOn: Binding(
                            get: { playbackMuted },
                            set: { muted in
                                playbackMuted = muted
                                bridge.sendYouTubeCommand(
                                    muted ? "mute" : "unMute",
                                    argsJS: "")
                            }))
                        if !playbackPanelStatus.isEmpty {
                            BoundaryNote(text: playbackPanelStatus)
                        }
                    } else if embed != nil {
                        BoundaryNote(text: "Twitch／Bilibili 不支援 App 控制速度／音量，請用播放器自己的控制列。")
                    } else {
                        BoundaryNote(text: "先載入影片／直播，速度與音量控制才會依平台顯示。")
                    }
                }
                Section("畫質") {
                    if !playbackQualityText.isEmpty {
                        Text("目前畫質（播放器回報）：\(playbackQualityText)")
                    } else {
                        Text("目前畫質：嵌入播放器未回報，無法顯示（不假造）。")
                            .foregroundColor(.secondary)
                    }
                    BoundaryNote(text: "畫質變差多半是自動畫質依網速降檔。可點播放器齒輪手動選高畫質，但程式無法鎖定畫質；要穩定高畫質請開官方 App 並確認網路。")
                    if let url = officialPlaybackURL {
                        Button("開啟官方頁面調畫質") {
                            UIApplication.shared.open(url)
                        }
                    }
                }
                Section("畫面") {
                    if embed != nil {
                        Button(playerExpanded
                               ? "退出 App 內全螢幕" : "App 內全螢幕") {
                            showPlaybackSettings = false
                            playerExpanded.toggle()
                            requestOrientation(
                                landscape: playerExpanded)
                        }
                        if playerExpanded {
                            Button("翻面（切換橫向方向）") {
                                settings.fullscreenLandscapeRight
                                    .toggle()
                                requestOrientation(landscape: true)
                            }
                        }
                        BoundaryNote(text: "App 內全螢幕保留字幕與聊天疊加（最近 8 則）；系統全螢幕由 iOS 接管、無法疊加。")
                    } else {
                        BoundaryNote(text: "載入影片後這裡會有全螢幕與翻面入口。")
                    }
                }
            }
            .navigationTitle("播放設定")
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("完成") { showPlaybackSettings = false }
                }
            }
        }
        .presentationDetents([.medium, .large])
    }

    // ---------- Bilibili 區塊 ----------
    private var biliSection: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(biliTitle.isEmpty
                 ? (biliLink?.label ?? "Bilibili")
                 : biliTitle)
                .font(.headline)
                .frame(maxWidth: .infinity, alignment: .leading)
            if !biliInfoText.isEmpty {
                Text(biliInfoText).font(.footnote)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            if biliBlocked || biliSubs.needsLoginForSubtitles {
                VStack(alignment: .leading, spacing: 4) {
                    Text("🔒 這支內容可能需要 Bilibili 登入／會員")
                        .font(.subheadline).bold()
                    Text("不要求貼 SESSDATA、不讀播放器 Cookie；"
                         + "播放器若跳登入頁會被攔下並顯示這裡。"
                         + "下一步：B站 QR 掃碼登入後重新載入"
                         + "（官方字幕軌帶登入嘗試取得，會員／地區／"
                         + "付費只用帳號權限），或按下方「在 "
                         + "Bilibili 開啟」到官方頁面確認，或用下方"
                         + "系統音訊字幕（ReplayKit）翻譯播放聲音。")
                        .font(.footnote)
                    Button(biliAuth.isLoggedIn
                           ? "Bilibili 已登入：帳號／登出"
                           : "B站 QR 掃碼登入") {
                        showBiliQrLogin = true
                    }
                    .buttonStyle(.borderedProminent)
                    .frame(minHeight: 44)
                }
                .padding(8)
                .background(Color.orange.opacity(0.12))
                .cornerRadius(10)
            }
            if let link = biliLink, !link.isLive,
               let url = URL(string: link.canonicalURL) {
                Button(biliBlocked
                       ? "在 Bilibili 開啟（確認官方狀態）"
                       : "在 Bilibili 開啟") {
                    UIApplication.shared.open(url)
                }
                .buttonStyle(.bordered)
                .frame(minHeight: 44)
            }
            if biliPages.count > 1 {
                Text("分 P（共 \(biliPages.count) P）：")
                    .font(.caption).foregroundColor(.secondary)
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 6) {
                        ForEach(biliPages) { page in
                            Button(page.part.isEmpty
                                   ? "P\(page.page)"
                                   : "P\(page.page) \(page.part)") {
                                selectBiliPage(page)
                            }
                            .font(.caption)
                            .buttonStyle(.bordered)
                            .tint(page.page == biliPage
                                  ? .accentColor : .secondary)
                            .frame(minHeight: 44)
                        }
                    }
                }
            }
            if biliEpisodes.count > 1 {
                Text("選集（共 \(biliEpisodes.count) 集）：")
                    .font(.caption).foregroundColor(.secondary)
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 6) {
                        ForEach(biliEpisodes) { ep in
                            Button(ep.badge.isEmpty
                                   ? ep.title
                                   : "\(ep.title)（\(ep.badge)）") {
                                selectBiliEpisode(ep)
                            }
                            .font(.caption)
                            .buttonStyle(.bordered)
                            .tint(ep.epId == biliEpId
                                  ? .accentColor : .secondary)
                            .frame(minHeight: 44)
                        }
                    }
                }
            }
            // 官方字幕翻譯同步
            Text("📝 Bilibili 官方字幕翻譯").font(.subheadline).bold()
            if !biliSubs.status.isEmpty {
                Text(biliSubs.status).font(.footnote)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            if biliSubs.tracks.count > 1 {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 6) {
                        ForEach(biliSubs.tracks) { track in
                            Button(track.label) {
                                biliSubs.select(track: track)
                            }
                            .font(.caption)
                            .buttonStyle(.bordered)
                            .tint(track.id == biliSubs.selectedTrackId
                                  ? .accentColor : .secondary)
                            .frame(minHeight: 44)
                        }
                    }
                }
            }
            if !biliSubs.refineStatus.isEmpty {
                Text(biliSubs.refineStatus).font(.caption)
                    .foregroundColor(.pink)
                if !biliSubs.currentFast.isEmpty,
                   biliSubs.currentFast != biliSubs.currentTranslated {
                    Text("快速譯文：\(biliSubs.currentFast)")
                        .font(.caption).foregroundColor(.secondary)
                }
            }
            Toggle("雙軌精修（Index 精修軌）",
                   isOn: $settings.refineEnabled)
                .font(.caption)
            BoundaryNote(text: "快速軌即時顯示；啟用 Index 範本時精修軌批次替換對應句，限流／逾時保留快速譯文。")
            if biliSubs.cueCount > 0 {
                HStack(spacing: 8) {
                    Button(biliSubs.clockStarted
                           ? "重新同步（從 0:00）" : "開始同步") {
                        biliSubs.startSync()
                    }
                    .buttonStyle(.borderedProminent)
                    .frame(minHeight: 44)
                    Button(biliSubs.clockRunning ? "暫停計時" : "繼續計時") {
                        biliSubs.togglePause()
                    }
                    .buttonStyle(.bordered)
                    .frame(minHeight: 44)
                    Text("字幕時間 \(biliSubs.clockText)")
                        .font(.caption).foregroundColor(.secondary)
                    Spacer()
                }
                HStack(spacing: 8) {
                    Text("校正：").font(.caption)
                        .foregroundColor(.secondary)
                    ForEach([-5.0, -1.0, 1.0, 5.0], id: \.self) { delta in
                        Button(delta < 0
                               ? "\(Int(delta)) 秒" : "+\(Int(delta)) 秒") {
                            biliSubs.nudge(delta)
                        }
                        .font(.caption)
                        .buttonStyle(.bordered)
                        .frame(minWidth: 56, minHeight: 44)
                    }
                    Spacer()
                }
                if let reported = biliSubs.reportedTimeText {
                    HStack(spacing: 8) {
                        Text(reported).font(.caption)
                            .foregroundColor(.secondary)
                        Button("用回報進度校正") {
                            if let t = biliSubs.lastReportedTime {
                                biliSubs.calibrate(to: t)
                            }
                        }
                        .font(.caption)
                        .buttonStyle(.bordered)
                        .frame(minHeight: 44)
                    }
                }
                BoundaryNote(text: "同步：播放器不回報進度，按播放同時按「開始同步」，用 ±1／±5 秒校正，暫停時按「暫停計時」。系統全螢幕無法疊加譯文，請用 App 內畫面。")
            }
            BoundaryNote(text: BilibiliCore.loginBoundaryNote)
        }
        .padding(10)
        .background(Color.secondary.opacity(0.06))
        .cornerRadius(12)
    }

    private func refreshBiliEmbed() {
        guard let link = biliLink else { return }
        if case .live(let roomId) = link {
            embed = embedHTML(
                youtubeId: nil, twitchChannel: nil,
                biliSrc: BilibiliCore.liveEmbedURL(roomId: roomId))
            return
        }
        if let src = BilibiliCore.embedURL(
            bvid: biliBvid, aid: biliAid, cid: biliCid,
            page: biliPage, danmaku: settings.biliDanmaku) {
            embed = embedHTML(youtubeId: nil, twitchChannel: nil,
                              biliSrc: src)
        }
    }

    private func selectBiliPage(_ page: BilibiliCore.BiliPage) {
        biliPage = page.page
        biliCid = page.cid
        refreshBiliEmbed()
        if let bvid = biliBvid {
            biliSubs.loadTracks(bvid: bvid, cid: page.cid)
        }
    }

    private func selectBiliEpisode(_ ep: BilibiliCore.BiliEpisode) {
        biliEpId = ep.epId
        biliBvid = ep.bvid.isEmpty ? nil : ep.bvid
        biliAid = ep.aid > 0 ? ep.aid : nil
        biliCid = ep.cid > 0 ? ep.cid : nil
        biliBlocked = biliBvid == nil && biliAid == nil
        if biliBlocked {
            embed = nil
            biliInfoText = "此集查不到可嵌入的影片編號（bvid／aid），"
                + "官方播放器會顯示錯誤頁，故不載入。下一步：按"
                + "「在 Bilibili 開啟」到官方頁面觀看（地區／會員／"
                + "付費以官方為準，App 不繞過），字幕辨識不啟動。"
        }
        biliPage = 1
        biliTitle = ep.title
        refreshBiliEmbed()
        if let bvid = biliBvid, let cid = biliCid {
            biliSubs.loadTracks(bvid: bvid, cid: cid)
        } else {
            biliSubs.reset(note: "此集沒有可用的影片 ID，官方字幕軌"
                + "查詢不到；請用下方系統音訊字幕（ReplayKit）。")
        }
    }

    private func loadBili(_ link: BiliLink) {
        biliLink = link
        biliTitle = ""
        biliInfoText = ""
        biliPages = []
        biliEpisodes = []
        biliBvid = nil
        biliAid = nil
        biliCid = nil
        biliPage = 1
        biliEpId = nil
        biliBlocked = false
        loadedYtId = nil
        loadedTwitchChannel = nil
        if case .live(let roomId) = link {
            chat.startBiliDanmaku(roomId: roomId)
            comments.setSource(.bilibiliUnsupported("直播"))
        } else {
            chat.showBilibili()
        }
        biliSubs.configure(settings: settings)
        switch link {
        case .video(let bvid, let aid, let page):
            biliBvid = bvid
            biliAid = aid
            biliPage = page
            if let aid = aid, aid > 0 {
                comments.setSource(.bilibili(aid: aid, bvid: bvid))
            }
            // 播放前先查公開 view API 狀態，確認可播才載入嵌入；
            // 已刪除／編號錯誤等不載官方錯誤頁、字幕管線不啟動。
            embed = nil
            biliInfoText = "檢查影片狀態中（免登入公開資訊）…"
            biliSubs.reset(note: "確認影片可播放後查詢官方字幕軌…")
            Task {
                do {
                    let (info, verdict) = try await BilibiliService
                        .shared.videoPlayback(
                            bvid: bvid, aid: aid, requestedPage: page)
                    guard biliLink == link else { return }
                    if let info = info {
                        biliTitle = info.title
                        biliBvid = info.bvid.isEmpty ? bvid : info.bvid
                        biliAid = info.aid > 0 ? info.aid : aid
                        biliPages = info.pages
                        if let aidValue = biliAid, aidValue > 0 {
                            comments.setSource(.bilibili(
                                aid: aidValue, bvid: biliBvid))
                        }
                    }
                    biliPage = verdict.selectedPage
                    biliCid = verdict.selectedCid
                    biliBlocked = !verdict.canEmbed
                    if verdict.canEmbed {
                        var notes: [String] = []
                        if let info = info, !info.owner.isEmpty {
                            notes.append("UP 主：\(info.owner)")
                        }
                        if biliPages.count > 1 {
                            notes.append("共 \(biliPages.count) P")
                        }
                        if !verdict.message.isEmpty {
                            notes.append(verdict.message)
                        }
                        biliInfoText = notes.joined(separator: "・")
                        refreshBiliEmbed()
                        if let bv = biliBvid, let cid = biliCid {
                            biliSubs.loadTracks(bvid: bv, cid: cid)
                        } else {
                            biliSubs.reset(note: "查不到此影片的 cid，"
                                + "官方字幕軌查詢不到；請用下方系統音訊"
                                + "字幕（ReplayKit）。")
                        }
                    } else {
                        embed = nil
                        biliInfoText = verdict.message
                        biliSubs.reset(note: "影片不可播放，官方字幕與"
                            + "系統音訊辨識都不啟動，避免無聲幻覺字幕。"
                            + "若系統音訊字幕正在接收，請按停止。")
                    }
                } catch {
                    guard biliLink == link else { return }
                    // 風控／網路查不到狀態：不假裝已確認，仍試嵌入
                    // ＋明示＋官方頁備援（嵌入頁本身可能可播）。
                    let msg = (error as? LocalizedError)?
                        .errorDescription ?? error.localizedDescription
                    biliBlocked = false
                    biliInfoText = "影片狀態檢查未完成：\(msg)"
                        + "無法先確認可否播放，仍載入官方播放器嘗試；"
                        + "若顯示「視頻連結失效」等錯誤頁，請按"
                        + "「在 Bilibili 開啟」確認，並停止系統音訊"
                        + "字幕避免無聲幻覺。"
                    refreshBiliEmbed()
                    biliSubs.reset(note: "影片資訊失敗，官方字幕軌"
                        + "查詢不到；請用下方系統音訊字幕（ReplayKit）。")
                }
            }
        case .episode(let epId):
            comments.setSource(.bilibiliUnsupported("番劇"))
            loadBiliSeason(seasonId: nil, episodeId: epId, link: link)
        case .season(let seasonId):
            comments.setSource(.bilibiliUnsupported("番劇"))
            loadBiliSeason(seasonId: seasonId, episodeId: nil, link: link)
        case .live(let roomId):
            refreshBiliEmbed()
            biliInfoText = "載入直播房間資訊中（免登入）…"
            biliSubs.reset(note: "直播沒有官方 CC 字幕軌；翻譯字幕"
                + "請用下方「系統音訊字幕（ReplayKit）」擷取播放聲音"
                + "辨識翻譯（需簽章真 iPhone，未驗證）。彈幕在官方"
                + "直播播放器內顯示。")
            Task {
                do {
                    let info = try await BilibiliService.shared
                        .liveInfo(roomId: roomId)
                    guard biliLink == link else { return }
                    biliTitle = info.title
                    var notes = [info.statusText]
                    if info.online > 0 {
                        notes.append("\(BilibiliCore.formatCount(info.online)) 人在看")
                    }
                    if !info.areaName.isEmpty {
                        notes.append(info.areaName)
                    }
                    biliInfoText = notes.joined(separator: "・")
                } catch {
                    guard biliLink == link else { return }
                    let msg = (error as? LocalizedError)?
                        .errorDescription ?? error.localizedDescription
                    biliInfoText = "直播資訊取得失敗：\(msg)"
                        + "播放器已載入，可直接按播放。"
                }
            }
        case .shortLink:
            break   // load() 已先解析短連結，不會走到這裡
        }
    }

    private func loadBiliSeason(seasonId: Int64?, episodeId: Int64?,
                                link: BiliLink) {
        embed = nil
        biliInfoText = "載入番劇資訊中（免登入）…"
        biliSubs.reset(note: "取得番劇集數後查詢官方字幕軌…")
        Task {
            do {
                let info = try await BilibiliService.shared
                    .seasonInfo(seasonId: seasonId, episodeId: episodeId)
                guard biliLink == link else { return }
                biliEpisodes = info.episodes
                let selected = info.episodes.first {
                    $0.epId == episodeId
                } ?? info.episodes.first
                var notes: [String] = []
                if !info.title.isEmpty { notes.append(info.title) }
                notes.append("共 \(info.episodes.count) 集")
                if let restriction = info.restrictionNote {
                    notes.append(restriction)
                }
                biliInfoText = notes.joined(separator: "・")
                if let selected = selected {
                    selectBiliEpisode(selected)
                    if !info.title.isEmpty {
                        biliTitle = "\(info.title)・\(selected.title)"
                    }
                } else {
                    biliSubs.reset(note: "此番劇沒有可播放的集數"
                        + "（可能需登入／地區限制／尚未開播），"
                        + "App 不繞過。")
                }
            } catch {
                guard biliLink == link else { return }
                let msg = (error as? LocalizedError)?.errorDescription
                    ?? error.localizedDescription
                biliBlocked = true
                embed = nil
                biliInfoText = "番劇資訊取得失敗：\(msg)"
                    + "下一步：按「在 Bilibili 開啟」到官方頁面確認"
                    + "地區／會員／付費狀態；字幕辨識不啟動。"
                biliSubs.reset(note: "番劇資訊失敗，無法載入播放器；"
                    + "可開官方頁面確認地區／會員／付費狀態。")
            }
        }
    }


    // ---------- 免金鑰搜尋 ----------
    private var searchSection: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text("🔍 搜尋直播／影片（免金鑰）").font(.headline)
                Spacer()
                Button(settings.searchCollapsed ? "展開" : "收合") {
                    settings.searchCollapsed.toggle()
                }
                .font(.subheadline)
                .frame(minWidth: 56, minHeight: 44)
            }
            if !settings.searchCollapsed {
                HStack {
                    TextField("輸入關鍵字，例：新聞直播、歌回、初音ミク",
                              text: $searchKeyword)
                        .textFieldStyle(.roundedBorder)
                        .autocorrectionDisabled()
                        .submitLabel(.search)
                        .onSubmit { doSearch(append: false) }
                    Button("搜尋") { doSearch(append: false) }
                        .buttonStyle(.borderedProminent)
                        .frame(minWidth: 64, minHeight: 44)
                        .disabled(searching)
                }
                HStack(spacing: 12) {
                    Picker("平台", selection: $settings.searchPlatformIdx) {
                        Text("YouTube").tag(0)
                        Text("Twitch").tag(1)
                        Text("Bilibili").tag(2)
                    }
                    .pickerStyle(.segmented)
                    if settings.searchPlatformIdx != 2 {
                        Toggle("只看直播", isOn: $settings.searchLiveOnly)
                            .fixedSize()
                    }
                    Spacer()
                }
                if settings.searchPlatformIdx == 2 {
                    Picker("Bilibili 類型",
                           selection: $settings.biliSearchTypeIdx) {
                        Text("影片").tag(0)
                        Text("直播").tag(1)
                        Text("番劇").tag(2)
                    }
                    .pickerStyle(.segmented)
                }
                HStack(spacing: 12) {
                    Picker("排序", selection: $settings.searchSortIdx) {
                        Text("排序：相關性").tag(0)
                        Text(settings.searchPlatformIdx == 2
                             ? "排序：播放／人氣"
                             : "排序：收看／觀看人數").tag(1)
                        Text(settings.searchPlatformIdx == 2
                             ? "排序：最新（僅影片）"
                             : "排序：最新（直播優先）").tag(2)
                    }
                    .pickerStyle(.menu)
                    Button("開平台搜尋") { openPlatformSearch() }
                    Spacer()
                }
                .font(.subheadline)
                HStack(spacing: 8) {
                    Picker("關鍵字翻譯", selection: $keywordTargetIdx) {
                        Text("關鍵字不翻").tag(0)
                        Text("翻成簡中再搜").tag(1)
                        Text("翻成日文再搜").tag(2)
                        Text("翻成英文再搜").tag(3)
                    }
                    .pickerStyle(.menu)
                    .font(.caption)
                    if keywordTargetIdx != 0 {
                        Button("翻譯關鍵字") { translateKeyword() }
                            .font(.caption)
                            .buttonStyle(.bordered)
                            .frame(minHeight: 44)
                    }
                    Spacer()
                }
                if !searchResults.isEmpty {
                    HStack(spacing: 8) {
                        Button(showSearchTranslation
                               ? "顯示原文" : "翻譯搜尋結果") {
                            if showSearchTranslation {
                                showSearchTranslation = false
                            } else {
                                translateSearchResults()
                            }
                        }
                        .font(.caption)
                        .buttonStyle(.bordered)
                        .frame(minHeight: 44)
                        Text(showSearchTranslation
                             ? "顯示譯文（標題／簡介／UP 主）"
                             : "顯示原文")
                            .font(.caption).foregroundColor(.secondary)
                        Spacer()
                    }
                }
                if !settings.searchHistory.isEmpty {
                    HStack(spacing: 6) {
                        Text("搜尋歷史：").font(.caption)
                            .foregroundColor(.secondary)
                        ScrollView(.horizontal, showsIndicators: false) {
                            HStack(spacing: 6) {
                                ForEach(settings.searchHistory, id: \.self) { h in
                                    Button(h) {
                                        searchKeyword = h
                                        doSearch(append: false)
                                    }
                                    .font(.caption)
                                    .buttonStyle(.bordered)
                                }
                                Button("清除") {
                                    settings.searchHistory = []
                                }
                                .font(.caption)
                            }
                        }
                    }
                }
                Text(searchStatus).font(.footnote)
                    .frame(maxWidth: .infinity, alignment: .leading)
                // v0.2.2 同步 Android v1.6.15：搜尋頁直接給 Twitch 官方
                // 登入引導入口（未設定不用去發言框找）；登入後搜尋共用
                // token 走 Helix 完整搜尋，未登入走免金鑰公開目錄備援。
                if settings.searchPlatformIdx == 1 {
                    Text(ChatAuthCore.loginEntryGuidance(
                        platform: "twitch",
                        state: ChatAuthCore.loginEntryState(
                            configured: auth.isConfigured("twitch"),
                            loggedIn: auth.isLoggedIn("twitch"))))
                        .font(.caption).foregroundColor(.secondary)
                    Button(auth.isLoggedIn("twitch")
                           ? "Twitch 已登入：登入設定／測試連線／登出"
                           : "Twitch 官方登入搜尋（逐步引導 5 步）") {
                        showWizard = "twitch"
                    }
                    .buttonStyle(.bordered)
                    .frame(maxWidth: .infinity, minHeight: 44)
                }
                if settings.searchPlatformIdx == 2 {
                    BoundaryNote(text: BilibiliCore.loginBoundaryNote)
                    Button(biliAuth.isLoggedIn
                           ? "Bilibili 已登入：帳號／登出"
                           : "B站 QR 掃碼登入") {
                        showBiliQrLogin = true
                        searchStatus = "開啟 B站 QR 登入（用於官方字幕軌與發言；搜尋免登入）。"
                    }
                    .buttonStyle(.bordered)
                    .frame(maxWidth: .infinity, minHeight: 44)
                }
                ForEach(SearchCore.sortResults(searchResults,
                                               sortIdx: settings.searchSortIdx)) { r in
                    Button {
                        link = r.url
                        load(r.url)
                        searchStatus = "已載入：\(r.title)"
                    } label: {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(displaySearchText(r.title))
                                .font(.subheadline).bold()
                                .lineLimit(2)
                                .frame(maxWidth: .infinity, alignment: .leading)
                            Text("\(r.meta.isEmpty ? "" : r.meta + "・")\(displaySearchText(r.channel))（\(r.platform == "bilibili" ? "點按播放" : "點按播放並連聊天")）")
                                .font(.caption).foregroundColor(.secondary)
                                .frame(maxWidth: .infinity, alignment: .leading)
                            if !r.desc.isEmpty {
                                Text(displaySearchText(r.desc))
                                    .font(.caption2)
                                    .foregroundColor(.secondary)
                                    .lineLimit(2)
                                    .frame(maxWidth: .infinity,
                                           alignment: .leading)
                            }
                        }
                        .padding(8)
                        .background(Color.secondary.opacity(0.08))
                        .cornerRadius(10)
                    }
                    .buttonStyle(.plain)
                }
                if searchContinuation != nil {
                    Button("下一頁") { doSearch(append: true) }
                        .frame(maxWidth: .infinity)
                        .disabled(searching)
                }
                BoundaryNote(text: "YouTube／Bilibili 免金鑰搜尋；Twitch 未登入為公開目錄（非全站），登入後完整搜尋。被風控（412）會明示，可用「開平台搜尋」備援。")
            }
        }
        .padding(10)
        .background(Color.secondary.opacity(0.06))
        .cornerRadius(12)
    }

    private func displaySearchText(_ text: String) -> String {
        if showSearchTranslation, let t = searchTranslated[text] {
            return t
        }
        return text
    }

    // 搜尋結果批次翻譯：標題／簡介／UP 主去重＋快取，
    // 失敗保留原文。
    private func translateSearchResults() {
        var texts: [String] = []
        for r in searchResults {
            for t in [r.title, r.channel, r.desc]
            where !t.isEmpty && searchTranslated[t] == nil
                && !texts.contains(t) {
                texts.append(t)
            }
        }
        if texts.isEmpty {
            showSearchTranslation = true
            return
        }
        if !settings.hasBackend {
            searchStatus = "尚未設定翻譯後端，搜尋結果保留原文。"
                + "到「設定」一鍵套用 Index-Translate 範本或填後端。"
            return
        }
        searchStatus = "翻譯搜尋結果中（\(texts.count) 段，批次）…"
        let service = TranslationService(settings: settings)
        Task {
            // 分批 15 段，編號行對齊，不一致逐句（translateBatch）
            var done = 0
            for start in stride(from: 0, to: texts.count, by: 15) {
                let chunk = Array(
                    texts[start..<min(texts.count, start + 15)])
                let results = await service.translateBatch(
                    chunk, targetLang: settings.targetLang)
                await MainActor.run {
                    for (original, out) in zip(chunk, results) {
                        searchTranslated[original] = out
                    }
                    done += chunk.count
                    searchStatus = "搜尋結果翻譯 \(done)/\(texts.count)"
                }
            }
            await MainActor.run {
                showSearchTranslation = true
                searchStatus = "搜尋結果已翻譯（快取保留），"
                    + "可切換顯示原文。"
            }
        }
    }

    // 關鍵字先翻成簡中／日／英再搜尋（可見可改，失敗保留原文）
    private func translateKeyword() {
        let kw = searchKeyword.trimmingCharacters(in: .whitespaces)
        if kw.isEmpty {
            searchStatus = "先輸入搜尋關鍵字。"
            return
        }
        let targets = ["", "zh-CN", "ja", "en"]
        let target = targets[min(max(keywordTargetIdx, 0), 3)]
        if target.isEmpty { return }
        if !settings.hasBackend {
            searchStatus = "尚未設定翻譯後端，關鍵字保留原文搜尋。"
            return
        }
        searchStatus = "翻譯關鍵字中：「\(kw)」…"
        let service = TranslationService(settings: settings)
        Task {
            do {
                let out = try await service.translate(
                    kw, targetLang: target, purpose: .chat)
                await MainActor.run {
                    searchKeyword = out
                    searchStatus = "關鍵字已翻為「\(out)」"
                        + "（原「\(kw)」），可修改後按搜尋。"
                }
            } catch {
                await MainActor.run {
                    searchStatus = "關鍵字翻譯失敗，保留原文「\(kw)」搜尋。"
                }
            }
        }
    }

    private func openPlatformSearch() {
        let kw = searchKeyword.trimmingCharacters(in: .whitespaces)
        let urlString = SearchService.platformSearchURL(
            platformIdx: settings.searchPlatformIdx, keyword: kw)
        if let url = URL(string: urlString) {
            UIApplication.shared.open(url)
        }
    }

    private func doSearch(append: Bool) {
        let kw = searchKeyword.trimmingCharacters(in: .whitespaces)
        if kw.isEmpty {
            searchStatus = "先輸入搜尋關鍵字。"
            return
        }
        let twitch = settings.searchPlatformIdx == 1
        let bilibili = settings.searchPlatformIdx == 2
        let biliType = settings.biliSearchTypeIdx
        let liveOnly = settings.searchLiveOnly
        let sortIdx = settings.searchSortIdx
        if !append {
            searchContinuation = nil
            searchState.usingDataApi = false
            searchResults = []
            settings.searchHistory =
                SearchCore.mergeHistory(settings.searchHistory, kw)
        }
        let continuation = append ? searchContinuation : nil
        searching = true
        let platformName = bilibili ? "Bilibili"
            : (twitch ? "Twitch" : "YouTube")
        let biliTypeName = ["影片", "直播", "番劇"][min(max(biliType, 0), 2)]
        searchStatus = "搜尋中（\(platformName)"
            + (bilibili ? "・\(biliTypeName)"
               : (liveOnly ? "・只看直播" : ""))
            + "）：「\(kw)」…"
        let service = SearchService(settings: settings, auth: auth)
        Task {
            do {
                let result: (page: SearchPage, source: String)
                if bilibili {
                    let pageNum = Int(continuation ?? "1") ?? 1
                    let r = try await BilibiliService.shared.search(
                        keyword: kw, typeIdx: biliType,
                        sortIdx: sortIdx, page: pageNum)
                    result = (r.page, r.source)
                } else if twitch {
                    result = try await service.searchTwitch(
                        keyword: kw, liveOnly: liveOnly, cursor: continuation)
                } else {
                    var state = searchState
                    result = try await service.searchYouTube(
                        keyword: kw, liveOnly: liveOnly, sortIdx: sortIdx,
                        continuation: continuation, state: &state)
                    searchState = state
                }
                await MainActor.run {
                    var seen = Set(searchResults.map { "\($0.platform):\($0.id)" })
                    for r in result.page.results
                    where !seen.contains("\(r.platform):\(r.id)") {
                        seen.insert("\(r.platform):\(r.id)")
                        searchResults.append(r)
                    }
                    searchContinuation = result.page.continuation
                    searching = false
                    searchStatus = searchResults.isEmpty
                        ? (twitch && result.source.contains("公開目錄")
                            ? "公開目錄裡沒有找到\(liveOnly ? "直播" : "")結果：「\(kw)」。這是非全站搜尋的免金鑰備援，不代表 Twitch 上沒有。下一步：換關鍵字\(liveOnly ? "、關閉「只看直播」" : "")、輸入精確頻道 ID 或分類名（如 VALORANT）、按「開平台搜尋」，或完成上方 Twitch 官方登入用完整搜尋。"
                            : "沒有找到\(liveOnly ? "直播" : "")結果：「\(kw)」。下一步：換關鍵字\(liveOnly ? "、關閉「只看直播」" : "")，或按「開平台搜尋」。")
                        : "找到 \(searchResults.count) 個結果（\(result.source)），點結果直接播放\(bilibili ? "" : "並連聊天")。"
                }
            } catch {
                await MainActor.run {
                    searching = false
                    searchContinuation = nil
                    let msg = (error as? LocalizedError)?.errorDescription
                        ?? error.localizedDescription
                    searchStatus = "搜尋失敗／被擋：\(msg)"
                        + (bilibili
                            ? "（搜尋頁備援：按「開平台搜尋」到 Bilibili 官方搜尋頁，找到後複製連結貼回上方播放。）"
                            : "這不代表沒有結果。下一步：按「開平台搜尋」，"
                              + (twitch
                                  ? "或完成上方 Twitch 官方登入設定後用完整搜尋。"
                                  : "或在「設定」填 YouTube Data API 金鑰備援後重搜。"))
                }
            }
        }
    }

    // ---------- 聊天面板 ----------
    private var panelHeight: CGFloat? {
        switch settings.chatPanelHeightIdx {
        case 0: return 0          // 收合
        case 2: return 520        // 高
        default: return 300       // 中
        }
    }

    // ---------- 影片留言區（v0.4.5） ----------
    // YouTube／Bilibili 公開留言＋翻譯；不擋播放，載入失敗
    // 只顯示狀態。Twitch／B站直播・番劇明示不適用。
    private var commentsSection: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 8) {
                Text("影片留言").font(.subheadline).bold()
                if !comments.totalText.isEmpty {
                    Text(comments.totalText).font(.caption)
                        .foregroundColor(.secondary)
                }
                Spacer()
                if comments.isApplicable {
                    Picker("排序", selection: Binding(
                        get: { comments.sort },
                        set: { comments.changeSort($0) })) {
                        ForEach(CommentSort.allCases, id: \.self) { s in
                            Text(s.rawValue).tag(s)
                        }
                    }
                    .pickerStyle(.segmented)
                    .fixedSize()
                    Button("重新整理") { comments.reload() }
                        .font(.caption)
                        .frame(minHeight: 44)
                }
            }
            if comments.isApplicable {
                HStack(spacing: 8) {
                    Toggle("顯示譯文（原文＋譯文）",
                           isOn: $comments.showTranslation)
                        .fixedSize().font(.caption)
                    Text(settings.effectiveEngineSummary)
                        .font(.caption2).foregroundColor(.secondary)
                        .lineLimit(2)
                    Spacer()
                }
            }
            Text(comments.status).font(.footnote)
                .foregroundColor(.secondary)
                .frame(maxWidth: .infinity, alignment: .leading)
            if comments.loading && comments.comments.isEmpty {
                HStack { ProgressView(); Text("留言載入中…")
                    .font(.footnote) }
            }
            ForEach(comments.comments) { comment in
                commentRow(comment, isReply: false)
                if comments.expandedReplies.contains(comment.id) {
                    let replies = comments.repliesById[comment.id]
                    if let replies = replies {
                        if replies.isEmpty {
                            Text("回覆串讀不到或沒有回覆（可能已刪除／"
                                 + "需登入；不讀 Cookie）。")
                                .font(.caption)
                                .foregroundColor(.secondary)
                                .padding(.leading, 16)
                        }
                        ForEach(replies) { reply in
                            commentRow(reply, isReply: true)
                                .padding(.leading, 16)
                        }
                        if comments.hasMoreReplies(comment) {
                            Button("載入更多回覆") {
                                comments.loadMoreReplies(comment)
                            }
                            .font(.caption)
                            .frame(minHeight: 44)
                            .padding(.leading, 16)
                        }
                    } else {
                        HStack { ProgressView()
                            Text("回覆載入中…").font(.caption) }
                            .padding(.leading, 16)
                    }
                }
            }
            if comments.hasMore {
                Button(comments.loading ? "載入中…" : "載入更多留言") {
                    comments.loadMore()
                }
                .buttonStyle(.bordered)
                .frame(maxWidth: .infinity, minHeight: 44)
                .disabled(comments.loading)
            }
            BoundaryNote(text: "留言只讀公開內容，不讀 Cookie、不登入；無留言會明示。無翻譯後端只顯示原文。")
        }
        .padding(10)
        .background(Color.secondary.opacity(0.06))
        .cornerRadius(12)
    }

    private func commentRow(_ comment: VideoComment,
                            isReply: Bool) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            HStack(spacing: 6) {
                if comment.pinned {
                    Text("置頂").font(.caption2).bold()
                        .padding(.horizontal, 5).padding(.vertical, 1)
                        .background(Color.orange.opacity(0.25))
                        .cornerRadius(4)
                }
                Text(comment.author).font(.caption).bold()
                if !comment.timeText.isEmpty {
                    Text(comment.timeText).font(.caption2)
                        .foregroundColor(.secondary)
                }
                if !comment.likeText.isEmpty {
                    Text("👍 \(comment.likeText)").font(.caption2)
                        .foregroundColor(.secondary)
                }
                Spacer()
            }
            let translatedText = comments.translated[comment.text]
            if comments.showTranslation,
               let translatedText = translatedText,
               translatedText != comment.text {
                Text(translatedText).font(.subheadline)
                    .fixedSize(horizontal: false, vertical: true)
                Text(comment.text).font(.caption)
                    .foregroundColor(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            } else {
                Text(comment.text).font(.subheadline)
                    .fixedSize(horizontal: false, vertical: true)
                if comments.showTranslation && translatedText == nil
                    && comments.isApplicable {
                    Text("翻譯中…").font(.caption2)
                        .foregroundColor(.secondary)
                }
            }
            if !isReply && comment.replyCount > 0 {
                Button(comments.expandedReplies.contains(comment.id)
                       ? "收起回覆"
                       : "展開回覆（\(comment.replyCount)）") {
                    comments.toggleReplies(comment)
                }
                .font(.caption)
                .frame(minHeight: 44)
            }
        }
        .padding(8)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.secondary.opacity(0.08))
        .cornerRadius(10)
    }

    private var chatPanel: some View {
        VStack(spacing: 4) {
            HStack(spacing: 6) {
                Text(chat.kind.label)
                    .font(.caption).bold()
                    .padding(.horizontal, 6).padding(.vertical, 2)
                    .background(kindColor.opacity(0.2))
                    .cornerRadius(6)
                Text(chat.status).font(.footnote).lineLimit(3)
                Spacer()
                Button("重新連線") { chat.reconnect() }
                    .font(.caption)
                    .disabled(loadedYtId == nil && loadedTwitchChannel == nil)
            }
            if chat.kind == .replay {
                HStack(spacing: 8) {
                    Picker("重播模式", selection: Binding(
                        get: { settings.replayFollow },
                        set: { follow in
                            settings.replayFollow = follow
                            chat.connection.setReplayFollowMode(follow)
                        })) {
                        Text("跟隨播放進度").tag(true)
                        Text("全部載入瀏覽").tag(false)
                    }
                    .pickerStyle(.segmented)
                    if !settings.replayFollow && !chat.replayExhausted {
                        Button("載入更多") { chat.connection.replayLoadMore() }
                            .font(.caption)
                    }
                }
                Text("聊天重播：已載入 \(chat.replayLoadedCount) 則（到影片 \(chat.replayLoadedTo)）\(chat.replayExhausted ? "・已到聊天結尾" : "")")
                    .font(.caption).foregroundColor(.secondary)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            HStack(spacing: 10) {
                // 統計收合一行（v0.4.6 減雜）
                Text((chat.kind == .replay
                      ? "時間軸密度 \(chat.msgsPerMinute) 則/分"
                      : "每分鐘 \(chat.msgsPerMinute) 則")
                     + (chat.droppedCount > 0
                        ? "・熱門抽樣丟棄 \(chat.droppedCount) 則"
                        : ""))
                    .font(.caption).lineLimit(1)
                Spacer()
                Button(chat.paused
                       ? (chat.kind == .replay ? "▶ 繼續跟隨" : "▶ 繼續")
                       : (chat.kind == .replay ? "⏸ 暫停跟隨" : "⏸ 暫停")) {
                    chat.paused.toggle()
                }
                .font(.caption)
                Toggle("只看譯文", isOn: $chat.translationOnly)
                    .fixedSize().font(.caption)
            }
            HStack(spacing: 10) {
                // 顯示控制收進選單（v0.4.6 減雜，功能不刪）
                Menu("聊天顯示") {
                    Button("字體−") {
                        settings.chatFontSize =
                            max(11, settings.chatFontSize - 1)
                    }
                    Button("字體＋") {
                        settings.chatFontSize =
                            min(20, settings.chatFontSize + 1)
                    }
                    Button(panelHeightLabel) {
                        settings.chatPanelHeightIdx =
                            (settings.chatPanelHeightIdx + 1) % 3
                    }
                }
                Menu("疊加") {
                    Toggle("橫向聊天疊加", isOn: $settings.overlayEnabled)
                    Button("疊加透明度：\(overlayAlphaLabel)") {
                        settings.overlayAlphaIdx =
                            (settings.overlayAlphaIdx + 1) % 3
                    }
                    Button("疊加字體−") {
                        settings.overlayFontSize =
                            max(10, settings.overlayFontSize - 1)
                    }
                    Button("疊加字體＋") {
                        settings.overlayFontSize =
                            min(18, settings.overlayFontSize + 1)
                    }
                }
                Spacer()
            }
            .font(.caption)
            if let height = panelHeight, height > 0 {
                chatList.frame(height: height)
            } else {
                BoundaryNote(text: "聊天面板已收合，按「面板高度」展開。")
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
        }
    }

    private var kindColor: Color {
        switch chat.kind {
        case .live, .twitch: return .green
        case .replay: return .blue
        case .none: return .gray
        case .unknown: return .orange
        case .bilibili: return .pink
        }
    }

    private var panelHeightLabel: String {
        switch settings.chatPanelHeightIdx {
        case 0: return "面板：收合"
        case 2: return "面板：高"
        default: return "面板：中"
        }
    }

    private var overlayAlphaLabel: String {
        ["淡", "中", "濃"][min(max(settings.overlayAlphaIdx, 0), 2)]
    }

    private var chatList: some View {
        ScrollViewReader { proxy in
            ZStack(alignment: .bottomTrailing) {
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 6) {
                        if chat.messages.isEmpty {
                            Text(emptyChatText)
                                .font(.subheadline)
                                .foregroundColor(.secondary)
                                .frame(maxWidth: .infinity, alignment: .leading)
                                .padding(.vertical, 8)
                        }
                        ForEach(chat.messages) { msg in
                            chatRow(msg).id(msg.id)
                                .lineSpacing(3)
                                // 捲回底部（最後一則重新可見）自動
                                // 恢復跟隨；最後一則被捲出畫面則
                                // 暫停（v0.4.6）。只認目前最後一則，
                                // 重播 seek 換批訊息不誤觸。
                                .onAppear {
                                    if msg.id
                                        == chat.messages.last?.id {
                                        chat.followingScroll = true
                                        chat.newWhileAway = 0
                                    }
                                }
                                .onDisappear {
                                    if msg.id
                                        == chat.messages.last?.id
                                        && !chat.messages.isEmpty {
                                        chat.followingScroll = false
                                    }
                                }
                        }
                    }
                    .padding(.vertical, 4)
                }
                .simultaneousGesture(
                    DragGesture(minimumDistance: 6)
                        .onChanged { value in
                            // 手指往下拖＝往上看舊訊息，暫停自動
                            // 跟隨（v0.4.6 門檻 30→8，反應更靈敏；
                            // 捲回底部由最後一則 onAppear 恢復）
                            if value.translation.height > 8
                                && chat.followingScroll {
                                chat.followingScroll = false
                            }
                        })
                .onChange(of: chat.messages.count) { _ in
                    if chat.followingScroll, let last = chat.messages.last {
                        proxy.scrollTo(last.id, anchor: .bottom)
                    }
                }
                if !chat.followingScroll {
                    Button("↓ 回最新\(chat.newWhileAway > 0 ? "（\(chat.newWhileAway) 則新訊息）" : "")") {
                        chat.followingScroll = true
                        chat.newWhileAway = 0
                        if let last = chat.messages.last {
                            proxy.scrollTo(last.id, anchor: .bottom)
                        }
                    }
                    .font(.caption)
                    .buttonStyle(.borderedProminent)
                    .padding(8)
                }
            }
        }
    }

    private var emptyChatText: String {
        switch chat.kind {
        case .none:
            return "此影片沒有聊天室（原因與下一步見上方狀態列）。播放與官方字幕不受影響；想看聊天翻譯，貼進行中的直播或已結束直播存檔連結。"
        case .replay:
            return "聊天重播載入中…一直空白請按「重新連線」。"
        case .live, .twitch:
            return "已連線，等待聊天訊息（暫無新訊息或聊天室很安靜；持續接收中）。"
        case .bilibili:
            return "彈幕在官方播放器內顯示（開關在播放器下方）；App 不另連聊天室、不能代發彈幕。"
        case .unknown:
            return "尚未連線：貼直播連結載入或搜尋，聊天會自動連上。"
        }
    }

    @ViewBuilder
    private func chatRow(_ msg: DisplayChatMessage) -> some View {
        VStack(alignment: .leading, spacing: 1) {
            HStack(spacing: 4) {
                if !msg.timeText.isEmpty {
                    Text(msg.timeText).font(.caption2)
                        .foregroundColor(.secondary)
                }
                Text(msg.author).font(.caption).bold()
                if !msg.badge.isEmpty {
                    Text(msg.badge).font(.caption2)
                        .padding(.horizontal, 4).padding(.vertical, 1)
                        .background(Color.orange.opacity(0.3))
                        .cornerRadius(4)
                }
                Text("[\(LiveChatCore.langLabel(msg.lang))]")
                    .font(.caption2).foregroundColor(.secondary)
                if msg.repeatCount > 1 {
                    Text("×\(msg.repeatCount)")
                        .font(.caption2).foregroundColor(.secondary)
                }
            }
            if !chat.translationOnly || msg.translated == nil {
                Text(msg.original)
                    .font(.system(size: settings.chatFontSize))
            }
            if let translated = msg.translated {
                HStack(spacing: 4) {
                    Text(translated)
                        .font(.system(size: settings.chatFontSize))
                        .foregroundColor(.accentColor)
                    if msg.refined {
                        Text("Index 精修").font(.caption2)
                            .padding(.horizontal, 4)
                            .background(Color.pink.opacity(0.25))
                            .cornerRadius(4)
                    }
                }
                if msg.refined, let fast = msg.fastTranslated,
                   fast != translated {
                    Text("快速譯文：\(fast)").font(.caption2)
                        .foregroundColor(.secondary)
                }
            } else if msg.translating {
                Text("翻譯中…")
                    .font(.caption2).foregroundColor(.secondary)
            }
            if let note = msg.note {
                Text(note).font(.caption2).foregroundColor(.secondary)
            }
        }
        .padding(.horizontal, 8)
        .padding(.vertical, 5)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(msg.priority
                    ? Color.orange.opacity(0.14)
                    : Color.secondary.opacity(0.06))
        .overlay(
            RoundedRectangle(cornerRadius: 10)
                .stroke(msg.priority ? Color.orange.opacity(0.7)
                        : Color.clear, lineWidth: 1))
        .cornerRadius(10)
    }

    // ---------- 發言三條路 ----------
    private var sendPlatform: String? {
        if loadedYtId != nil { return "google" }
        if loadedTwitchChannel != nil { return "twitch" }
        return nil
    }

    private var composeSection: some View {
        VStack(alignment: .leading, spacing: 6) {
            if biliLink != nil {
                // 發言草稿：中文→直播語言（語氣三選一），預覽確認後
                // 複製／開官方，不自動送出（彈幕發送需登入邊界）
                Text("✍️ 發言草稿（不自動送出）").font(.subheadline).bold()
                HStack(spacing: 8) {
                    Picker("語氣", selection: $draftToneIdx) {
                        Text("禮貌").tag(0)
                        Text("口語").tag(1)
                        Text("粉絲語氣").tag(2)
                    }
                    .pickerStyle(.segmented)
                    LanguagePicker(title: "翻成",
                                   code: $settings.chatSendLang)
                        .font(.caption)
                }
                HStack(spacing: 8) {
                    TextField("輸入中文草稿", text: $composeText)
                        .textFieldStyle(.roundedBorder)
                        .frame(minHeight: 44)
                    Button("生成草稿") { makeBiliDraft() }
                        .buttonStyle(.borderedProminent)
                        .frame(minHeight: 44)
                        .disabled(composeBusy)
                }
                if !biliDraft.isEmpty {
                    Text("草稿預覽：\(biliDraft)")
                        .font(.subheadline)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(8)
                        .background(Color.secondary.opacity(0.08))
                        .cornerRadius(10)
                    HStack(spacing: 8) {
                        Button("複製草稿") {
                            UIPasteboard.general.string = biliDraft
                            composeStatus = "已複製草稿，到官方 App／頁面貼上送出。"
                        }
                        .buttonStyle(.bordered)
                        .frame(minHeight: 44)
                        Button("複製並開啟官方") {
                            UIPasteboard.general.string = biliDraft
                            if let url = URL(string:
                                biliLink?.canonicalURL ?? "") {
                                UIApplication.shared.open(url)
                            }
                            composeStatus = "已複製草稿並開啟官方頁面，貼上送出（App 不自動送出）。"
                        }
                        .buttonStyle(.bordered)
                        .frame(minHeight: 44)
                    }
                    // 登入後發言：預覽確認才送出（留言／彈幕）
                    Button(biliLink?.isLive == true
                           ? "預覽並送出彈幕（需 QR 登入）"
                           : "預覽並送出留言（需 QR 登入）") {
                        if biliAuth.isLoggedIn {
                            biliSendPreview = true
                        } else {
                            composeStatus = "尚未 B站登入：掃碼登入後才能在 App 內送出，或複製草稿到官方頁面。"
                            showBiliQrLogin = true
                        }
                    }
                    .buttonStyle(.borderedProminent)
                    .frame(maxWidth: .infinity, minHeight: 44)
                    .confirmationDialog(
                        "送出預覽確認",
                        isPresented: $biliSendPreview,
                        titleVisibility: .visible) {
                        Button("確認送出") { sendBiliDraft() }
                        Button("取消", role: .cancel) {}
                    } message: {
                        Text("將以你的 Bilibili 帳號送出"
                             + (biliLink?.isLive == true ? "彈幕" : "留言")
                             + "：「\(biliDraft)」")
                    }
                }
                if !composeStatus.isEmpty {
                    Text(composeStatus).font(.footnote)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                BoundaryNote(text: "Bilibili 發言需 QR 掃碼登入，送出前預覽確認、不自動送出；未登入可複製草稿到官方頁面。")
                HStack(spacing: 8) {
                    Button(biliAuth.isLoggedIn
                           ? "Bilibili 已登入：帳號／登出"
                           : "B站 QR 掃碼登入") {
                        showBiliQrLogin = true
                    }
                    .buttonStyle(.bordered)
                    .frame(minHeight: 44)
                    Button("在 Bilibili 開啟（官方頁面）") {
                        if let url = URL(string:
                            biliLink?.canonicalURL
                                ?? "https://www.bilibili.com/") {
                            UIApplication.shared.open(url)
                        }
                        composeStatus = "已開啟 Bilibili 官方頁面。"
                    }
                    .buttonStyle(.bordered)
                    .frame(minHeight: 44)
                }
            } else if chat.kind == .replay {
                BoundaryNote(text: "發言：聊天重播不能發言（直播已結束），只能看重播訊息與翻譯。")
            } else if chat.kind == .none {
                BoundaryNote(text: "發言：此影片沒有聊天室，無法發言。")
            } else {
                Text(composeHint).font(.footnote)
                    .frame(maxWidth: .infinity, alignment: .leading)
                HStack(spacing: 8) {
                    Toggle("先翻譯", isOn: $settings.chatSendTranslate)
                        .fixedSize().font(.caption)
                    LanguagePicker(title: "翻成", code: $settings.chatSendLang)
                        .font(.caption)
                    Spacer()
                }
                HStack(spacing: 8) {
                    TextField("輸入要發送的聊天訊息（中文）",
                              text: $composeText)
                        .textFieldStyle(.roundedBorder)
                    if let platform = sendPlatform,
                       auth.isConfigured(platform),
                       auth.isLoggedIn(platform) {
                        Button("送出") { sendClicked() }
                            .buttonStyle(.borderedProminent)
                            .disabled(composeBusy)
                    }
                }
                HStack(spacing: 8) {
                    Button("複製譯文") { copyTranslated(openApp: false) }
                        .buttonStyle(.bordered)
                        .disabled(composeBusy)
                    Button("複製並開啟官方 App") {
                        copyTranslated(openApp: true)
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled(composeBusy)
                }
                .font(.subheadline)
                if let platform = sendPlatform {
                    // 登入入口盤點（v0.4.5）：每顆按鈕按下都有
                    // 可見結果（開引導／授權），狀態白話顯示，
                    // 不留死按鈕；觸控 ≥44pt。
                    Text(ChatAuthCore.loginEntryGuidance(
                        platform: platform,
                        state: ChatAuthCore.loginEntryState(
                            configured: auth.isConfigured(platform),
                            loggedIn: auth.isLoggedIn(platform))))
                        .font(.caption).foregroundColor(.secondary)
                    if !auth.isConfigured(platform) {
                        Button("進階：設定登入直接發言（\(platform == "google" ? "Google／YouTube" : "Twitch") 逐步引導）") {
                            showWizard = platform
                        }
                        .buttonStyle(.bordered)
                        .frame(minHeight: 44)
                    } else if !auth.isLoggedIn(platform) {
                        Button("登入\(platform == "google" ? " Google／YouTube" : " Twitch") 發言（逐步引導）") {
                            showWizard = platform
                        }
                        .buttonStyle(.bordered)
                        .frame(minHeight: 44)
                    } else {
                        HStack(spacing: 8) {
                            Button("登入設定／測試連線（\(platform == "google" ? "Google" : "Twitch")）") {
                                showWizard = platform
                            }
                            .buttonStyle(.bordered)
                            .frame(minHeight: 44)
                            Button("登出") {
                                auth.logout(platform)
                                composeStatus = auth.statusText
                            }
                            .buttonStyle(.bordered)
                            .frame(minHeight: 44)
                        }
                    }
                } else {
                    Text("登入直接發言是進階選項：先選平台開逐步引導"
                         + "（未設定 Client ID 時按了會先引導設定，"
                         + "不會沒反應）。")
                        .font(.caption).foregroundColor(.secondary)
                    HStack(spacing: 8) {
                        Button("設定 Google／YouTube 登入發言") {
                            showWizard = "google"
                        }
                        .buttonStyle(.bordered)
                        .frame(minHeight: 44)
                        Button("設定 Twitch 登入發言") {
                            showWizard = "twitch"
                        }
                        .buttonStyle(.bordered)
                        .frame(minHeight: 44)
                    }
                }
                if !composeStatus.isEmpty {
                    Text(composeStatus).font(.footnote)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                BoundaryNote(text: "發言三條路：①免登入複製貼上（預設）②自建 Client ID 登入直接發言（進階引導）③官方 App／插件頁面發言。讀聊天不用登入。")
            }
        }
    }

    private var composeHint: String {
        guard let platform = sendPlatform else {
            return "發言：貼直播連結後免登入複製貼上即可；直接發言需進階登入設定。"
        }
        let appName = platform == "google" ? "YouTube" : "Twitch"
        if !auth.isConfigured(platform) {
            return "發言（免登入）：輸入中文→「複製並開啟官方 App」→在 \(appName) 聊天室貼上送出。App 內直接送出需進階登入設定（免費，約 \(platform == "google" ? "5～10" : "3") 分鐘）。"
        }
        if !auth.isLoggedIn(platform) {
            return "發言：\(appName) 已設定，尚未登入。按下方登入後即可發言；免登入複製貼上也可用。"
        }
        return "發言：\(appName) \(auth.tokenState(platform))，可直接送出；免登入複製貼上也可用。"
    }

    // 發言翻譯：勾選先翻譯且目標語言非中文時，中文→目標語言。
    // iOS 無 Android 的裝置端 ML Kit，翻譯走設定頁後端；無後端明講，
    // 可改複製／送出原文，不假裝已翻譯。
    private func translateForSend(
        _ text: String,
        completion: @escaping ((original: String, translated: String?)?) -> Void
    ) {
        let target = settings.chatSendLang
        if !settings.chatSendTranslate || target.hasPrefix("zh") {
            completion((text, nil))
            return
        }
        if !settings.hasBackend {
            composeStatus = "尚未設定翻譯後端，無法先翻譯。下一步：到「設定」填翻譯後端，或取消「先翻譯」複製／送出原文。"
            completion(nil)
            return
        }
        composeBusy = true
        let service = TranslationService(settings: settings)
        Task {
            do {
                let out = try await service.translate(
                    text, sourceLang: "zh-TW", targetLang: target)
                await MainActor.run {
                    composeBusy = false
                    completion((text, out))
                }
            } catch {
                await MainActor.run {
                    composeBusy = false
                    composeStatus = "翻譯失敗：\((error as? LocalizedError)?.errorDescription ?? error.localizedDescription)（可取消「先翻譯」，複製／送出原文）"
                    completion(nil)
                }
            }
        }
    }

    private func copyTranslated(openApp: Bool) {
        if chat.kind == .replay {
            composeStatus = "聊天重播不能發言（直播已結束）。"
            return
        }
        guard loadedYtId != nil || loadedTwitchChannel != nil else {
            composeStatus = "先貼上 YouTube／Twitch 直播連結並載入。"
            return
        }
        let text = composeText.trimmingCharacters(in: .whitespaces)
        if text.isEmpty {
            composeStatus = "先輸入要發送的訊息。"
            return
        }
        translateForSend(text) { pair in
            guard let pair = pair else { return }
            let out = pair.translated ?? pair.original
            UIPasteboard.general.string = out
            composeStatus = "已複製\(pair.translated != nil ? "譯文" : "原文")：「\(out)」，"
                + (openApp ? "開啟官方 App 後在聊天室貼上送出。"
                           : "到官方 App 聊天室貼上送出。")
            if openApp { openOfficialApp() }
        }
    }

    // 深連結開啟官方 App 到該直播；App 未安裝／失敗退回瀏覽器。
    private func openOfficialApp() {
        guard let links = ChatAuthCore.officialAppLinks(
            youtubeId: loadedYtId, twitchChannel: loadedTwitchChannel)
        else { return }
        guard let appURL = URL(string: links.app) else { return }
        UIApplication.shared.open(appURL, options: [:]) { success in
            if !success, let webURL = URL(string: links.web) {
                Task { @MainActor in
                    composeStatus += "（找不到官方 App，已改用瀏覽器開啟，譯文已複製，貼上送出）"
                }
                UIApplication.shared.open(webURL)
            }
        }
    }

    private func sendClicked() {
        let text = composeText.trimmingCharacters(in: .whitespaces)
        if text.isEmpty {
            composeStatus = "先輸入要發送的訊息。"
            return
        }
        translateForSend(text) { pair in
            guard let pair = pair else { return }
            if let translated = pair.translated {
                previewPair = (pair.original, translated)
            } else {
                sendDirect(pair.original)
            }
        }
    }

    private func sendDirect(_ text: String) {
        composeBusy = true
        Task {
            let result: String
            if let id = loadedYtId {
                result = await auth.sendYouTube(videoId: id, text: text)
            } else if let ch = loadedTwitchChannel {
                result = await auth.sendTwitch(channel: ch, text: text)
            } else {
                result = "先載入直播連結。"
            }
            await MainActor.run {
                composeBusy = false
                composeStatus = "發言：\(result)"
                if result.hasPrefix("已送出") { composeText = "" }
            }
        }
    }

    private func sendBiliDraft() {
        let draft = biliDraft
        guard !draft.isEmpty else { return }
        composeBusy = true
        composeStatus = "送出中…"
        Task {
            do {
                let result: String
                if let link = biliLink, case .live(let roomId) = link {
                    result = try await BilibiliService.shared
                        .postDanmaku(roomId: roomId, message: draft)
                } else if let aid = biliAid, aid > 0 {
                    result = try await BilibiliService.shared
                        .postComment(aid: aid, message: draft)
                    comments.reload()
                } else {
                    throw TranslationError.network(
                        "還不知道這支影片的 aid，無法發留言；"
                        + "等影片資訊載入後再試，或複製草稿到官方頁面。")
                }
                await MainActor.run {
                    composeBusy = false
                    composeStatus = result
                }
            } catch {
                await MainActor.run {
                    composeBusy = false
                    composeStatus = (error as? LocalizedError)?
                        .errorDescription
                        ?? error.localizedDescription
                }
            }
        }
    }

    private func makeBiliDraft() {
        let text = composeText.trimmingCharacters(in: .whitespaces)
        if text.isEmpty {
            composeStatus = "先輸入中文草稿。"
            return
        }
        if !settings.hasBackend {
            composeStatus = "尚未設定翻譯後端，無法生成草稿。"
                + "到「設定」一鍵套用 Index-Translate 範本或填後端；"
                + "也可直接複製中文到官方 App。"
            biliDraft = text
            return
        }
        composeBusy = true
        let tones: [BilibiliCore.DraftTone] = [.polite, .casual, .fan]
        let tone = tones[min(max(draftToneIdx, 0), 2)]
        let service = TranslationService(settings: settings)
        Task {
            do {
                let out = try await service.translateDraft(
                    text, tone: tone,
                    targetLang: settings.chatSendLang)
                await MainActor.run {
                    composeBusy = false
                    biliDraft = out
                    composeStatus = "草稿已生成（\(tone.rawValue)），"
                        + "確認預覽後複製到官方送出。"
                }
            } catch {
                await MainActor.run {
                    composeBusy = false
                    composeStatus = "草稿生成失敗："
                        + ((error as? LocalizedError)?
                            .errorDescription
                           ?? error.localizedDescription)
                        + "（保留中文原文可複製）"
                    biliDraft = text
                }
            }
        }
    }

    private func load(_ raw: String) {
        // 播放後自動收合搜尋，播放畫面回到首屏（同步 Android v1.6.14）
        settings.searchCollapsed = true
        errorText = nil
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        // Bilibili 先判（BV／av／ep／ss／直播／b23，含分享文字）
        if let bili = BilibiliCore.parseLink(trimmed) {
            if case .shortLink(let url) = bili {
                biliLink = bili
                biliTitle = ""
                biliInfoText = "解析 b23 短連結中…"
                embed = nil
                chat.showBilibili()
                Task {
                    do {
                        let final = try await BilibiliService.shared
                            .resolveShortLink(url)
                        if let resolved = BilibiliCore.parseLink(final),
                           resolved != bili {
                            load(final)
                        } else {
                            errorText = "短連結解析結果看不懂：\(final)。"
                                + "請在官方 App 複製完整連結再貼。"
                            biliLink = nil
                        }
                    } catch {
                        let msg = (error as? LocalizedError)?
                            .errorDescription
                            ?? error.localizedDescription
                        errorText = msg
                        biliLink = nil
                    }
                }
                return
            }
            loadBili(bili)
            return
        }
        biliLink = nil
        biliSubs.reset()
        chat.stopDanmaku()
        if let id = LiveChatCore.youtubeId(trimmed) {
            loadedYtId = id
            loadedTwitchChannel = nil
            embed = embedHTML(youtubeId: id, twitchChannel: nil)
            chat.startYouTube(videoId: id)
            comments.setSource(.youtube(videoId: id))
        } else if let ch = LiveChatCore.twitchChannel(trimmed) {
            loadedYtId = nil
            loadedTwitchChannel = ch
            embed = embedHTML(youtubeId: nil, twitchChannel: ch)
            chat.startTwitch(channel: ch)
            comments.setSource(.twitch)
        } else {
            embed = nil
            loadedYtId = nil
            loadedTwitchChannel = nil
            comments.setSource(.none)
            errorText = "看不懂這個連結：支援 YouTube、Twitch 頻道與 Bilibili（BV／直播／番劇等，含分享文字）。"
        }
    }

    // 每秒讀播放器進度供聊天重播跟隨／seek 對齊；只在播放器載入同一支
    // YouTube 影片時才信任進度。
    private func playerTimeLoop() async {
        var tickCount = 0
        while !Task.isCancelled {
            try? await Task.sleep(nanoseconds: 500_000_000)
            tickCount += 1
            if biliLink != nil {
                // 每 2 秒查一次播放器是否有回報進度（多半沒有，
                // 查證無可靠協定；有才顯示供一鍵校正）
                if tickCount % 4 == 0 {
                    let reported = await bridge
                        .biliReportedTimeSeconds()
                    biliSubs.tick(reportedTime: reported)
                } else {
                    biliSubs.tick()
                }
            }
            if tickCount % 2 == 0, chat.kind == .replay,
               loadedYtId != nil {
                if let sec = await bridge.currentTimeSeconds() {
                    chat.connection.updatePlayerTime(
                        ms: Int64(sec * 1000), known: true)
                } else {
                    chat.connection.updatePlayerTime(ms: -1, known: false)
                }
            }
        }
    }
}

struct WizardPlatform: Identifiable {
    let id: String
}

// ---------- 登入發言逐步引導精靈 ----------
// 一步一畫面、白話說明、每步有開啟主控台與要填的值一鍵複製、完成打勾、
// 最後登入＋測試連線。Google 與 Twitch 分開引導；不內建共用 Client ID。
struct ChatAuthWizardView: View {
    @EnvironmentObject var settings: SettingsStore
    @Environment(\.dismiss) var dismiss
    let platform: String
    @ObservedObject var auth: ChatAuthService

    @State private var stepIdx: Int = 0
    @State private var doneChecked: Bool = false
    @State private var idField: String = ""
    @State private var resultText: String = ""
    @State private var busy: Bool = false
    @State private var copiedLabel: String = ""
    @State private var loginTask: Task<Void, Never>?

    private var steps: [ChatAuthCore.WizardStep] {
        ChatAuthCore.wizardSteps(platform: platform)
    }
    private var step: ChatAuthCore.WizardStep {
        steps[min(stepIdx, steps.count - 1)]
    }
    private var isLast: Bool { stepIdx == steps.count - 1 }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    Text("\(platform == "google" ? "Google／YouTube 登入發言設定" : "Twitch 登入發言設定")　第 \(stepIdx + 1) / \(steps.count) 步")
                        .font(.caption).foregroundColor(.secondary)
                    Text(step.title).font(.title3).bold()
                    Text(step.body).font(.body)
                        .fixedSize(horizontal: false, vertical: true)
                    if let openLabel = step.openLabel,
                       let openURL = step.openURL,
                       let url = URL(string: openURL) {
                        Button(openLabel) {
                            UIApplication.shared.open(url)
                        }
                        .buttonStyle(.borderedProminent)
                        .frame(maxWidth: .infinity)
                    }
                    ForEach(step.copies.indices, id: \.self) { copyIdx in
                        let copy = step.copies[copyIdx]
                        VStack(alignment: .leading, spacing: 4) {
                            Text("\(copy.label)：").font(.caption)
                                .foregroundColor(.secondary)
                            HStack {
                                Text(copy.value).font(.subheadline)
                                    .textSelection(.enabled)
                                    .frame(maxWidth: .infinity,
                                           alignment: .leading)
                                Button(copiedLabel == copy.label
                                       ? "已複製" : "複製") {
                                    UIPasteboard.general.string = copy.value
                                    copiedLabel = copy.label
                                }
                                .buttonStyle(.bordered)
                            }
                            .padding(8)
                            .background(Color.secondary.opacity(0.08))
                            .cornerRadius(10)
                        }
                    }
                    if step.input == 1 || step.input == 2 {
                        TextField(platform == "google"
                                  ? "貼上 Google Client ID"
                                  : "貼上 Twitch Client ID",
                                  text: $idField)
                            .textFieldStyle(.roundedBorder)
                            .autocorrectionDisabled()
                            .textInputAutocapitalization(.never)
                        Button("儲存 Client ID") { saveClientId() }
                            .buttonStyle(.borderedProminent)
                            .frame(maxWidth: .infinity)
                        if !resultText.isEmpty {
                            Text(resultText).font(.footnote)
                        }
                    }
                    if step.input == 3 {
                        Text(auth.isLoggedIn(platform)
                             ? "目前狀態：已登入。按測試連線確認有效。"
                             : "目前狀態：尚未登入。")
                            .font(.subheadline)
                        if !auth.isConfigured(platform) {
                            Text("⚠️ 尚未設定 Client ID：現在按登入"
                                 + "只會顯示需先設定的說明，不會開啟"
                                 + "授權。請先回填 Client ID 那一步。")
                                .font(.footnote).foregroundColor(.orange)
                            Button("回到填 Client ID 那一步") {
                                if let idx = steps.firstIndex(
                                    where: { $0.input == 1
                                        || $0.input == 2 }) {
                                    stepIdx = idx
                                    refreshStep()
                                }
                            }
                            .buttonStyle(.bordered)
                            .frame(maxWidth: .infinity, minHeight: 44)
                        }
                        Button(platform == "google"
                               ? "登入 Google／YouTube" : "登入 Twitch") {
                            login()
                        }
                        .buttonStyle(.borderedProminent)
                        .frame(maxWidth: .infinity)
                        .disabled(busy)
                        Button("測試連線") { testConnection() }
                            .buttonStyle(.bordered)
                            .frame(maxWidth: .infinity)
                            .disabled(busy)
                        if auth.isLoggedIn(platform) {
                            Button("登出（清除保存的登入 token）") {
                                auth.logout(platform)
                                resultText = auth.statusText
                                doneChecked = false
                            }
                            .buttonStyle(.bordered)
                            .frame(maxWidth: .infinity, minHeight: 44)
                            .disabled(busy)
                        }
                        if !resultText.isEmpty {
                            Text(resultText).font(.footnote)
                        }
                    }
                    Toggle(isLast ? "我完成了（登入並測試成功）"
                                  : "我完成了這一步",
                           isOn: $doneChecked)
                    if !doneChecked {
                        Text("勾選上方「我完成了這一步」後，"
                             + "「下一步」才會啟用（中途可關閉，"
                             + "下次接續進度）。")
                            .font(.caption).foregroundColor(.secondary)
                    }
                    HStack {
                        Button("上一步") {
                            if stepIdx > 0 { stepIdx -= 1; refreshStep() }
                        }
                        .disabled(stepIdx == 0)
                        Spacer()
                        Button("關閉（下次接續）") { dismiss() }
                        Spacer()
                        Button(isLast ? "完成" : "下一步") {
                            if isLast {
                                UserDefaults.standard.set(
                                    0, forKey: "wizard_\(platform)_step")
                                dismiss()
                            } else {
                                stepIdx += 1
                                refreshStep()
                            }
                        }
                        .buttonStyle(.borderedProminent)
                        .disabled(!doneChecked)
                    }
                }
                .padding()
            }
            .navigationTitle("設定登入發言")
            .navigationBarTitleDisplayMode(.inline)
            .onAppear { initialStep() }
            .onDisappear {
                // 關閉精靈取消 Twitch 裝置碼等待，避免背景
                // 繼續輪詢、之後默默登入成功卻無畫面回饋
                loginTask?.cancel()
            }
        }
    }

    private func initialStep() {
        var saved = UserDefaults.standard.integer(
            forKey: "wizard_\(platform)_step")
        // 已設定好就直接跳到登入＋測試那步，不重跑前面
        if auth.isConfigured(platform) { saved = steps.count - 1 }
        stepIdx = max(0, min(saved, steps.count - 1))
        idField = platform == "google"
            ? settings.googleClientId : settings.twitchClientId
        refreshStep()
    }

    private func refreshStep() {
        UserDefaults.standard.set(stepIdx, forKey: "wizard_\(platform)_step")
        copiedLabel = ""
        resultText = ""
        var done = UserDefaults.standard.bool(
            forKey: "wizard_\(platform)_done_\(stepIdx)")
        if step.input == 1 || step.input == 2 {
            done = done || auth.isConfigured(platform)
            idField = platform == "google"
                ? settings.googleClientId : settings.twitchClientId
        }
        if step.input == 3 {
            done = done || auth.isLoggedIn(platform)
        }
        doneChecked = done
    }

    private func saveClientId() {
        let id = idField.trimmingCharacters(in: .whitespaces)
        if id.isEmpty {
            resultText = "⚠ 先貼上 Client ID（建立用戶端後顯示的那串）。"
            return
        }
        if platform == "google" {
            settings.googleClientId = id
            resultText = id.hasSuffix(".apps.googleusercontent.com")
                ? "✓ 已儲存。格式看起來正確，按下一步登入測試。"
                : "已儲存，但 Client ID 通常以 .apps.googleusercontent.com 結尾，請核對是否貼錯欄位或選錯用戶端類型（要選「iOS」）。"
        } else {
            settings.twitchClientId = id
            let ok = id.range(of: "^[A-Za-z0-9]{20,40}$",
                              options: .regularExpression) != nil
            resultText = ok
                ? "✓ 已儲存。格式看起來正確，按下一步登入測試。"
                : "已儲存，但 Client ID 通常是約 30 個英數字，請核對。"
        }
        doneChecked = true
        UserDefaults.standard.set(true,
                                  forKey: "wizard_\(platform)_done_\(stepIdx)")
    }

    private func login() {
        busy = true
        resultText = auth.isConfigured(platform)
            ? "開啟授權中…"
            : "尚未設定 Client ID：請先回填 Client ID 那一步，"
                + "或關閉精靈改用免登入複製貼上發言。"
        guard auth.isConfigured(platform) else {
            busy = false
            return
        }
        loginTask = Task {
            do {
                if platform == "google" {
                    try await auth.googleLogin()
                    await MainActor.run {
                        busy = false
                        resultText = "✓ Google／YouTube 登入成功。按「測試連線」確認。"
                    }
                } else {
                    try await auth.twitchLogin { userCode, verify in
                        Task { @MainActor in
                            resultText = "Twitch 登入代碼：\(userCode)（已開啟 twitch.tv/activate，輸入代碼授權後自動完成）"
                            UIPasteboard.general.string = userCode
                            if let url = URL(string: verify) {
                                UIApplication.shared.open(url)
                            }
                        }
                    }
                    await MainActor.run {
                        busy = false
                        resultText = "✓ Twitch 登入成功。按「測試連線」確認。"
                    }
                }
            } catch is CancellationError {
                await MainActor.run {
                    busy = false
                    resultText = "已取消登入等待，尚未登入。"
                        + "想登入再按一次。"
                }
            } catch {
                await MainActor.run {
                    busy = false
                    resultText = (error as? LocalizedError)?.errorDescription
                        ?? error.localizedDescription
                }
            }
        }
    }

    private func testConnection() {
        busy = true
        resultText = "測試連線中…"
        Task {
            let result = await auth.testConnection(platform)
            await MainActor.run {
                busy = false
                resultText = result.message
                if result.ok {
                    doneChecked = true
                    UserDefaults.standard.set(
                        true, forKey: "wizard_\(platform)_done_\(stepIdx)")
                }
            }
        }
    }
}

// ---------- 2. 對話翻譯（雙區，可旋轉 180 度） ----------
struct ConversationView: View {
    @EnvironmentObject var settings: SettingsStore
    @StateObject private var speech = SpeechRecognizer()
    @State private var langA: String = "zh-TW"
    @State private var langB: String = "ja"
    @State private var textA: String = ""
    @State private var textB: String = ""
    @State private var resultA: String = ""
    @State private var resultB: String = ""
    @State private var rotated: Bool = true
    @State private var activeSide: Int = 0
    @State private var errorText: String?

    var body: some View {
        NavigationStack {
            VStack(spacing: 8) {
                sideView(side: 1, lang: $langB, text: $textB, result: resultB,
                         otherLang: langA)
                    .rotationEffect(.degrees(rotated ? 180 : 0))
                HStack {
                    Button(rotated ? "取消旋轉對方區" : "旋轉對方區 180 度") {
                        rotated.toggle()
                    }
                    Spacer()
                    Button("交換語言") {
                        let tmp = langA
                        langA = langB
                        langB = tmp
                    }
                }
                .font(.subheadline)
                sideView(side: 0, lang: $langA, text: $textA, result: resultA,
                         otherLang: langB)
                if let errorText = errorText {
                    Text(errorText).font(.footnote).foregroundColor(.red)
                }
                if !settings.hasBackend {
                    BoundaryNote(text: settings.backendDescription)
                }
            }
            .padding()
            .frame(maxWidth: 640)
            .frame(maxWidth: .infinity)
            .navigationTitle("對話翻譯")
            .safeAreaInset(edge: .bottom) { BoundaryNote(text: PipelineCopy.twoStepNote(settings.backendType)).padding(.horizontal) }
            .onChange(of: speech.transcript) { newValue in
                if activeSide == 0 { textA = newValue } else { textB = newValue }
            }
        }
    }

    private func sideView(side: Int, lang: Binding<String>, text: Binding<String>,
                          result: String, otherLang: String) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                LanguagePicker(title: side == 0 ? "我方語言" : "對方語言", code: lang)
                Spacer()
                Button {
                    if speech.isRecording && activeSide == side {
                        speech.stop()
                    } else {
                        activeSide = side
                        speech.start(localeCode: lang.wrappedValue)
                    }
                } label: {
                    Label(speech.isRecording && activeSide == side ? "停止" : "說話",
                          systemImage: "mic.fill")
                }
                .buttonStyle(.bordered)
            }
            TextField("輸入或說話…", text: text, axis: .vertical)
                .textFieldStyle(.roundedBorder)
                .lineLimit(2...3)
            HStack {
                Button("翻譯給對方") {
                    translate(side: side, text: text.wrappedValue,
                              from: lang.wrappedValue, to: otherLang)
                }
                .buttonStyle(.borderedProminent)
                Spacer()
            }
            if !result.isEmpty {
                Text(result).font(.title3).bold()
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
        }
        .padding(8)
        .background(Color.secondary.opacity(0.08))
        .cornerRadius(10)
    }

    private func translate(side: Int, text: String, from: String, to: String) {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return }
        errorText = nil
        let service = TranslationService(settings: settings)
        Task {
            do {
                let out = try await service.translate(trimmed, sourceLang: from,
                                                      targetLang: to)
                await MainActor.run {
                    // 譯文顯示在對方區
                    if side == 0 { resultB = out } else { resultA = out }
                }
            } catch {
                await MainActor.run {
                    errorText = (error as? LocalizedError)?.errorDescription
                        ?? error.localizedDescription
                }
            }
        }
    }
}

// ---------- 3. 語音翻譯 ----------
struct VoiceView: View {
    @EnvironmentObject var settings: SettingsStore
    @StateObject private var speech = SpeechRecognizer()
    @State private var sourceLang: String = "ja"
    @State private var translated: String = ""
    @State private var errorText: String?

    var body: some View {
        NavigationStack {
            VStack(spacing: 14) {
                HStack {
                    LanguagePicker(title: "說話語言", code: $sourceLang)
                    Image(systemName: "arrow.right")
                    LanguagePicker(title: "目標語言", code: $settings.targetLang)
                }
                Button {
                    if speech.isRecording {
                        speech.stop()
                    } else {
                        translated = ""
                        errorText = nil
                        speech.start(localeCode: sourceLang)
                    }
                } label: {
                    Image(systemName: speech.isRecording ? "stop.circle.fill" : "mic.circle.fill")
                        .font(.system(size: 72))
                        .foregroundColor(speech.isRecording ? .red : .accentColor)
                }
                Text(speech.isRecording ? "聆聽中…再按一次停止" : "按麥克風開始說話（① Apple Speech 語音轉文字）")
                    .font(.subheadline).foregroundColor(.secondary)
                if let err = speech.errorMessage {
                    Text(err).font(.footnote).foregroundColor(.red)
                }
                if !speech.transcript.isEmpty {
                    Text(speech.transcript).font(.title3)
                        .frame(maxWidth: .infinity, alignment: .leading)
                    Button("翻譯") { translate() }
                        .buttonStyle(.borderedProminent)
                }
                if !translated.isEmpty {
                    Text(translated).font(.title2).bold()
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                if let errorText = errorText {
                    Text(errorText).font(.footnote).foregroundColor(.red)
                }
                Spacer()
                if !settings.hasBackend {
                    BoundaryNote(text: settings.backendDescription)
                }
            }
            .padding()
            .frame(maxWidth: 640)
            .frame(maxWidth: .infinity)
            .navigationTitle("語音翻譯")
            .safeAreaInset(edge: .bottom) { BoundaryNote(text: PipelineCopy.twoStepNote(settings.backendType)).padding(.horizontal) }
        }
    }

    private func translate() {
        let text = speech.transcript
        guard !text.isEmpty else { return }
        errorText = nil
        let service = TranslationService(settings: settings)
        Task {
            do {
                let out = try await service.translate(text, sourceLang: sourceLang,
                                                      targetLang: settings.targetLang)
                await MainActor.run { translated = out }
            } catch {
                await MainActor.run {
                    errorText = (error as? LocalizedError)?.errorDescription
                        ?? error.localizedDescription
                }
            }
        }
    }
}

// ---------- 4. 畫面／截圖／文字 ----------
struct TextImageView: View {
    @EnvironmentObject var settings: SettingsStore
    @State private var inputText: String = ""
    @State private var ocrText: String = ""
    @State private var translated: String = ""
    @State private var errorText: String?
    @State private var pickerItem: PhotosPickerItem?
    @State private var busy: Bool = false
    @State private var pickedImageData: Data?

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    BoundaryNote(text: PipelineCopy.textOnlyPathsNote)
                    BoundaryNote(text: PipelineCopy.ocrNote)
                    BoundaryNote(text: PipelineCopy.translationDownloadNote(settings.backendType))
                }
                Section("貼文字翻譯（直接 ② 文字翻譯）") {
                    TextEditor(text: $inputText)
                        .frame(minHeight: 90)
                    Button("翻譯文字") { translate(inputText) }
                        .disabled(inputText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                }
                Section("選圖 OCR 翻譯（Apple Vision，免下載）") {
                    PhotosPicker(selection: $pickerItem, matching: .images) {
                        Label("從相簿選截圖／圖片", systemImage: "photo.on.rectangle")
                    }
                    if busy {
                        ProgressView("辨識中…")
                    }
                    if !ocrText.isEmpty {
                        Text(ocrText).font(.subheadline)
                        Button("翻譯 OCR 文字") { translate(ocrText) }
                    }
                    if settings.backendType == .indexTranslate {
                        Button("圖文視覺翻譯（圖片送 Bilibili）") {
                            translateImage()
                        }
                        .disabled(pickedImageData == nil || busy)
                        BoundaryNote(text: "圖片會送 Bilibili 翻譯（可用性無保證），失敗退回本機 OCR＋文字翻譯；不改語音辨識。")
                    }
                    if let note = TranslateTemplatesCore.visionGuardNote(
                        kind: settings.currentTemplateKind) {
                        BoundaryNote(text: note)
                    }
                    BoundaryNote(text: "相簿選圖 OCR；即時畫面翻譯請用 Windows 本地版。")
                }
                if !translated.isEmpty {
                    Section("譯文（\(languageName(settings.targetLang))）") {
                        Text(translated).font(.title3)
                    }
                }
                if let errorText = errorText {
                    Section {
                        Text(errorText).font(.footnote).foregroundColor(.red)
                    }
                }
                if !settings.hasBackend {
                    Section {
                        BoundaryNote(text: settings.backendDescription)
                    }
                }
            }
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle("畫面・截圖・文字")
            .onChange(of: pickerItem) { item in
                guard let item = item else { return }
                Task { await runOCR(item: item) }
            }
        }
    }

    private func translate(_ text: String) {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return }
        errorText = nil
        let service = TranslationService(settings: settings)
        Task {
            do {
                let out = try await service.translate(
                    trimmed, targetLang: settings.targetLang,
                    purpose: .image)
                await MainActor.run { translated = out }
            } catch {
                await MainActor.run {
                    errorText = (error as? LocalizedError)?.errorDescription
                        ?? error.localizedDescription
                }
            }
        }
    }

    private func runOCR(item: PhotosPickerItem) async {
        await MainActor.run { busy = true; errorText = nil }
        defer { Task { @MainActor in busy = false } }
        do {
            guard let data = try await item.loadTransferable(type: Data.self),
                  let image = UIImage(data: data),
                  let cgImage = image.cgImage else {
                await MainActor.run { errorText = "讀不到這張圖片，請換一張。" }
                return
            }
            await MainActor.run { pickedImageData = data }
            let text = try await recognizeText(cgImage: cgImage)
            await MainActor.run {
                ocrText = text
                if text.isEmpty {
                    errorText = "OCR 沒有辨識到文字，請換一張較清楚的截圖。"
                }
            }
        } catch {
            await MainActor.run {
                errorText = "OCR 失敗：\(error.localizedDescription)"
            }
        }
    }

    // 圖文視覺翻譯（Index-Translate）：壓縮 JPEG 後 base64 送出，
    // 圖片送 Bilibili；失敗退回本機 OCR 文字翻譯並明示。
    private func translateImage() {
        guard let data = pickedImageData,
              let image = UIImage(data: data) else { return }
        busy = true
        errorText = nil
        let service = TranslationService(settings: settings)
        Task {
            // 壓到最長邊 1280，減少流量
            let maxSide: CGFloat = 1280
            let scale = min(1, maxSide / max(image.size.width,
                                             image.size.height))
            let target = CGSize(width: image.size.width * scale,
                                height: image.size.height * scale)
            let resized = UIGraphicsImageRenderer(size: target)
                .image { _ in
                    image.draw(in: CGRect(origin: .zero, size: target))
                }
            let jpeg = resized.jpegData(compressionQuality: 0.8)
                ?? data
            do {
                let out = try await service.translateImageIndex(
                    jpegData: jpeg,
                    targetLang: settings.targetLang)
                await MainActor.run {
                    busy = false
                    translated = out
                }
            } catch {
                let msg = (error as? LocalizedError)?.errorDescription
                    ?? error.localizedDescription
                await MainActor.run {
                    busy = false
                    errorText = "圖文視覺翻譯失敗：\(msg)"
                        + "已退回本機 OCR，請按「翻譯 OCR 文字」。"
                    if !ocrText.isEmpty {
                        translate(ocrText)
                    }
                }
            }
        }
    }

    private func recognizeText(cgImage: CGImage) async throws -> String {
        try await withCheckedThrowingContinuation { continuation in
            let request = VNRecognizeTextRequest { req, error in
                if let error = error {
                    continuation.resume(throwing: error)
                    return
                }
                let lines = (req.results as? [VNRecognizedTextObservation] ?? [])
                    .compactMap { $0.topCandidates(1).first?.string }
                continuation.resume(returning: lines.joined(separator: "\n"))
            }
            request.recognitionLevel = .accurate
            request.recognitionLanguages = ["zh-Hant", "ja-JP", "en-US", "ko-KR", "zh-Hans"]
            request.usesLanguageCorrection = true
            let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
            do {
                try handler.perform([request])
            } catch {
                continuation.resume(throwing: error)
            }
        }
    }
}

// PLaMo 3 Translate＋Hy-MT3 範本卡（非預設、不改 ① 辨識）：
// 一鍵套用讀回、價格/授權/資料各一句、金鑰 Keychain 遮罩、
// 連線測試分項、停用還原原引擎、本地模型目錄。
struct TranslateTemplateCard: View {
    @EnvironmentObject var settings: SettingsStore
    @Binding var status: String
    @State private var plamoTrial = false
    @State private var hymtModel = TranslateTemplatesCore.hymtModel
    @State private var hymtSingapore = true
    @State private var localHost =
        TranslateTemplatesCore.defaultLocalHost
    @State private var testing = false

    private var kind: TranslateTemplatesCore.Kind {
        settings.currentTemplateKind
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("PLaMo 3 Translate／Hy-MT3（② 文字翻譯範本）")
                .font(.headline)
            BoundaryNote(text: "非預設、需主動套用；只改 ② 文字翻譯，不改 ① 語音辨識。\(TranslateTemplatesCore.textOnlyNote)")
            if kind != .generic {
                Text("狀態：已啟用 \(settings.effectiveEngineSummary)")
                    .font(.footnote).foregroundColor(.green)
                    .fixedSize(horizontal: false, vertical: true)
                if kind.isCloud {
                    SecureField(
                        "API 金鑰（\(maskedSecret(settings.apiKey))，存 Keychain、遮罩、不匯出）",
                        text: $settings.apiKey)
                    Text("金鑰狀態：" + maskedSecret(settings.apiKey))
                        .font(.footnote)
                }
                HStack(spacing: 8) {
                    Button(testing ? "測試中…" : "連線測試（分項）") {
                        testing = true
                        Task {
                            status = await TranslationService(
                                settings: settings).testTemplate()
                            testing = false
                        }
                    }
                    .buttonStyle(.bordered).frame(minHeight: 44)
                    .disabled(testing)
                    Button("停用並還原原引擎") {
                        let ok = settings.disableTranslateTemplate()
                        status = ok
                            ? "已停用並還原：" + settings.effectiveEngineSummary
                            : "停用失敗：" + settings.lastSaveError
                    }
                    .buttonStyle(.bordered).frame(minHeight: 44)
                }
            }
            if !settings.lastFallbackNote.isEmpty {
                Text("⚠️ " + settings.lastFallbackNote)
                    .font(.footnote).foregroundColor(.orange)
                    .fixedSize(horizontal: false, vertical: true)
            }
            Divider()
            Text("PLaMo 3 Translate").font(.subheadline).bold()
            Picker("PLaMo 版本", selection: $plamoTrial) {
                Text("正式版 plamo-3.0-translate").tag(false)
                Text("試用版（至 2027-01-31 免費）").tag(true)
            }
            Button("套用 PLaMo 範本") {
                let ok = settings.applyPlamoTemplate(trial: plamoTrial)
                status = ok
                    ? "已套用並保存：" + settings.effectiveEngineSummary
                        + "。請填自己金鑰後做連線測試。"
                    : "套用失敗：" + settings.lastSaveError
            }
            .buttonStyle(.borderedProminent).frame(minHeight: 44)
            BoundaryNote(text: TranslateTemplatesCore.plamoPriceNote)
            BoundaryNote(text: TranslateTemplatesCore.plamoLicenseNote)
            BoundaryNote(text: TranslateTemplatesCore.plamoDataNote)
            Divider()
            Text("Hy-MT3（騰訊混元 TokenHub）")
                .font(.subheadline).bold()
            Picker("Hy-MT3 模型", selection: $hymtModel) {
                Text("hy-mt3-pro（預設）")
                    .tag(TranslateTemplatesCore.hymtModel)
                Text("hy-mt3-plus")
                    .tag(TranslateTemplatesCore.hymtPlusModel)
                Text("hy-mt3-lite")
                    .tag(TranslateTemplatesCore.hymtLiteModel)
            }
            Picker("Hy-MT3 節點", selection: $hymtSingapore) {
                Text("新加坡（優先）").tag(true)
                Text("廣州").tag(false)
            }
            BoundaryNote(text: "兩節點金鑰不互通，以控制台顯示為準。")
            Button("套用 Hy-MT3 範本") {
                let ok = settings.applyHymtTemplate(
                    model: hymtModel, singapore: hymtSingapore)
                status = ok
                    ? "已套用並保存：" + settings.effectiveEngineSummary
                        + "。請填自己金鑰後做連線測試。"
                    : "套用失敗：" + settings.lastSaveError
            }
            .buttonStyle(.borderedProminent).frame(minHeight: 44)
            BoundaryNote(text: TranslateTemplatesCore.hymtPriceNote)
            BoundaryNote(text: TranslateTemplatesCore.hymtLicenseNote)
            BoundaryNote(text: TranslateTemplatesCore.hymtDataNote)
            Divider()
            DisclosureGroup("本地模型目錄（品質級推薦）") {
                BoundaryNote(text: TranslateTemplatesCore.localCatalogNote)
                BoundaryNote(text: TranslateTemplatesCore.localCatalogHint)
                BoundaryNote(text: TranslateTemplatesCore.memoryAdvice(
                    memoryGB: Double(
                        ProcessInfo.processInfo.physicalMemory)
                        / 1_073_741_824))
                ForEach(TranslateTemplatesCore.localCatalog) { e in
                    VStack(alignment: .leading, spacing: 2) {
                        Text(e.line).font(.footnote)
                            .fixedSize(horizontal: false, vertical: true)
                        if let url = URL(string: e.url) {
                            Link("官方來源（Hugging Face）", destination: url)
                                .font(.footnote)
                        }
                        #if os(macOS)
                        Text(e.ollamaPull).font(.caption)
                            .textSelection(.enabled)
                        #endif
                    }
                }
                BoundaryNote(text: TranslateTemplatesCore.hymtOllamaNote)
                #if os(iOS)
                TextField("電腦區網 IP（例 192.168.1.10）",
                          text: $localHost)
                    .autocorrectionDisabled()
                    .textInputAutocapitalization(.never)
                    .keyboardType(.numbersAndPunctuation)
                #endif
                ForEach(TranslateTemplatesCore.localTemplates) { tpl in
                    Button("套用本地範本：\(tpl.name)") {
                        let ok = settings.applyLocalTemplate(
                            tpl, host: localHost)
                        status = ok
                            ? "已套用並保存："
                                + settings.effectiveEngineSummary
                                + "。請確認電腦端服務已啟動後做連線測試。"
                            : "套用失敗：" + settings.lastSaveError
                    }
                    .buttonStyle(.bordered).frame(minHeight: 44)
                }
                BoundaryNote(text: "下載權重需你確認後自行從官方連結下載，App 不打包權重；本地 GGUF 未實跑驗證。")
            }
        }
        .padding(10)
        .background(Color.accentColor.opacity(0.08))
        .cornerRadius(10)
    }
}

// ---------- 設定 ----------
struct SettingsView: View {
    @EnvironmentObject var settings: SettingsStore
    @State private var wizardPlatform: String?
    @State private var indexTestStatus: String = ""
    @State private var indexTesting: Bool = false
    @State private var advancedExpanded: Bool = false
    @State private var fetchedModels: [String] = []
    @State private var loginStatus: String = ""
    @State private var loginBusy: Bool = false
    @StateObject private var selfTest = SelfTestRunner()
    @ObservedObject private var biliAuth = BiliAuthService.shared
    @State private var showBiliQrLogin: Bool = false
    @StateObject private var authHolder = AuthHolder()

    final class AuthHolder: ObservableObject {
        var auth: ChatAuthService?
    }

    private func ensureAuth() -> ChatAuthService {
        if let auth = authHolder.auth { return auth }
        let auth = ChatAuthService(settings: settings)
        authHolder.auth = auth
        return auth
    }

    var body: some View {
        NavigationStack {
            Form {
                Section("① 語音轉文字（辨識）") {
                    Text(appVersionText).font(.footnote)
                        .foregroundColor(.secondary)
                    BoundaryNote(text: PipelineCopy.recognitionStep)
                    // 一鍵本地模型自我測試（v0.4.5）：合成已知答案
                    // 測試音→辨識對照→目前引擎翻繁中，逐步判定；
                    // 不需麥克風、可取消，翻譯未設定不誤判。
                    Button(selfTest.running
                           ? "自我測試進行中…"
                           : "一鍵自我測試（辨識＋翻譯）") {
                        selfTest.run(settings: settings)
                    }
                    .buttonStyle(.borderedProminent)
                    .frame(maxWidth: .infinity, minHeight: 44)
                    .disabled(selfTest.running)
                    if selfTest.running {
                        Button("取消自我測試") { selfTest.cancel() }
                            .buttonStyle(.bordered)
                            .frame(minHeight: 44)
                    }
                    ForEach(Array(selfTest.stepLines.enumerated()),
                            id: \.offset) { _, line in
                        Text(line).font(.footnote)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    if let verdict = selfTest.verdict {
                        Text("自我測試判定：\(verdict.label)")
                            .font(.subheadline).bold()
                    }
                    BoundaryNote(text: "自我測試：合成已知答案句走辨識＋翻譯判定（不錄音）；翻譯未設定只判定辨識、不算失敗。")
                    BoundaryNote(text: PipelineCopy.ocrNote)
                    BoundaryNote(text: PipelineCopy.textOnlyPathsNote)
                }
                Section("② 文字翻譯（翻譯後端）") {
                    // 目前有效引擎常駐顯示（與實際呼叫一致）
                    Text(settings.effectiveEngineSummary)
                        .font(.subheadline).bold()
                        .fixedSize(horizontal: false, vertical: true)
                    if !settings.lastSaveError.isEmpty {
                        Text("⚠️ " + settings.lastSaveError)
                            .font(.footnote).foregroundColor(.red)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    BoundaryNote(text: PipelineCopy.translationDownloadNote(settings.backendType))
                    // B站 AI 翻譯卡片常駐可見（非預設）：啟用／停用
                    // 讀回驗證，失敗明示、不假裝已套用。
                    VStack(alignment: .leading, spacing: 6) {
                        Text(BilibiliCore.indexTranslateTemplateName)
                            .font(.headline)
                        Text("免金鑰、不需下載模型；文字／圖片會送 Bilibili，請勿送敏感內容。非預設，需主動啟用；失敗退回既有後端。")
                            .font(.footnote).foregroundColor(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                        HStack(spacing: 8) {
                            if settings.backendType == .indexTranslate {
                                Text("狀態：已啟用").font(.footnote)
                                    .foregroundColor(.green)
                                Button("停用") {
                                    let ok = settings.disableIndexTemplate()
                                    indexTestStatus = ok
                                        ? "已停用 B站 AI 翻譯。"
                                            + settings.effectiveEngineSummary
                                        : "停用失敗："
                                            + settings.lastSaveError
                                }
                                .buttonStyle(.bordered)
                                .frame(minHeight: 44)
                            } else {
                                Text("狀態：未啟用").font(.footnote)
                                    .foregroundColor(.secondary)
                                Button("啟用 B站 AI 翻譯") {
                                    let ok = settings.applyIndexTemplate()
                                    indexTestStatus = ok
                                        ? "已啟用並保存："
                                            + settings.effectiveEngineSummary
                                            + "。文字／圖片會送 Bilibili，失敗退回既有後端。"
                                        : "啟用失敗："
                                            + settings.lastSaveError
                                            + "目前仍是舊引擎。"
                                }
                                .buttonStyle(.borderedProminent)
                                .frame(minHeight: 44)
                            }
                        }
                        if settings.backendType == .indexTranslate {
                            BoundaryNote(text: BilibiliCore.indexTranslateNote)
                            BoundaryNote(text: "退回後端即下方進階設定的端點／本地版位址（有填才退回，不會被覆寫）。")
                        }
                    }
                    .padding(10)
                    .background(Color.accentColor.opacity(0.08))
                    .cornerRadius(10)
                    TranslateTemplateCard(status: $indexTestStatus)
                    Picker("翻譯引擎", selection: Binding(
                        get: { settings.backendType },
                        set: { type in
                            let ok = settings.applyBackend(type)
                            indexTestStatus = ok
                                ? "已切換並保存："
                                    + settings.effectiveEngineSummary
                                : "切換失敗：" + settings.lastSaveError
                        })) {
                        ForEach(BackendType.allCases, id: \.self) { type in
                            Text(type.label).tag(type)
                        }
                    }
                    // 供應商範本：套用後讀回驗證，失敗明示
                    Menu("套用雲端供應商範本（預填端點）") {
                        ForEach(CloudProviderPreset.all) { preset in
                            Button("\(preset.name) — \(preset.note)") {
                                let ok = settings.applyProviderPreset(preset)
                                advancedExpanded = true
                                indexTestStatus = ok
                                    ? "已套用 \(preset.name) 範本並保存：端點 \(preset.endpoint)。\(preset.note)；請再填模型名稱（可用下方模型清單測試取得）。"
                                    : "範本套用失敗："
                                        + settings.lastSaveError
                            }
                        }
                    }
                    .frame(minHeight: 44)
                    // 進階設定收合：自訂端點／模型／金鑰
                    DisclosureGroup("進階設定（自訂端點／模型／金鑰）",
                                    isExpanded: $advancedExpanded) {
                        TextField("端點（例 https://api.openai.com/v1）",
                                  text: $settings.endpoint)
                            .autocorrectionDisabled()
                            .textInputAutocapitalization(.never)
                            .keyboardType(.URL)
                        TextField("雲端模型名稱（例 gpt-4o-mini，只填名稱、不需下載模型）", text: $settings.model)
                            .autocorrectionDisabled()
                            .textInputAutocapitalization(.never)
                        SecureField("API 金鑰（\(maskedSecret(settings.apiKey))）",
                                    text: $settings.apiKey)
                        Text("金鑰狀態：" + maskedSecret(settings.apiKey)
                             + "（只存 Keychain、遮罩顯示）")
                            .font(.footnote)
                        TextField("Windows 本地版位址（例 http://192.168.1.10:8772）",
                                  text: $settings.windowsURL)
                            .autocorrectionDisabled()
                            .textInputAutocapitalization(.never)
                            .keyboardType(.URL)
                        SecureField("區網 token（\(maskedSecret(settings.lanToken))）",
                                    text: $settings.lanToken)
                        Text("區網 token 狀態："
                             + maskedSecret(settings.lanToken))
                            .font(.footnote)
                        if !fetchedModels.isEmpty {
                            Picker("從模型清單選模型",
                                   selection: $settings.model) {
                                ForEach(fetchedModels, id: \.self) { name in
                                    Text(name).tag(name)
                                }
                            }
                        }
                        BoundaryNote(text: "雲端翻譯只翻文字、不需下載模型，可能依用量收費；Windows 本地版需電腦 --lan 啟動且同一 Wi-Fi。")
                    }
                    // 連線分項測試：文字／模型清單／圖文分開測，
                    // 非 Index 後端也測；未設定明示不誤判。
                    HStack(spacing: 8) {
                        Button("連線測試：文字") {
                            runConnectionTest(kind: .text)
                        }
                        .buttonStyle(.bordered)
                        .frame(minHeight: 44)
                        .disabled(indexTesting)
                        Button("連線測試：模型清單") {
                            runConnectionTest(kind: .models)
                        }
                        .buttonStyle(.bordered)
                        .frame(minHeight: 44)
                        .disabled(indexTesting)
                        if settings.backendType == .indexTranslate {
                            Button("連線測試：圖文") {
                                runConnectionTest(kind: .image)
                            }
                            .buttonStyle(.bordered)
                            .frame(minHeight: 44)
                            .disabled(indexTesting)
                        }
                        if indexTesting { ProgressView() }
                    }
                    if !indexTestStatus.isEmpty {
                        Text(indexTestStatus).font(.footnote)
                            .frame(maxWidth: .infinity,
                                   alignment: .leading)
                    }
                    BoundaryNote(text: settings.backendDescription)
                    BoundaryNote(text: "iOS 版不能直接連 Muse，翻譯請用上方後端。")
                }
                Section("語言與聊天翻譯") {
                    LanguagePicker(title: "目標語言", code: $settings.targetLang)
                    TextField("術語表（每行 原文=譯文，字幕／聊天套用）",
                              text: $settings.translationGlossary,
                              axis: .vertical)
                        .lineLimit(2...4)
                        .autocorrectionDisabled()
                    Picker("聊天翻譯模式", selection: $settings.chatMode) {
                        ForEach(ChatTranslateMode.allCases, id: \.self) { mode in
                            Text(mode.label).tag(mode)
                        }
                    }
                    if settings.chatMode == .selected {
                        ForEach(languageOptions) { opt in
                            Toggle(opt.name, isOn: Binding(
                                get: { settings.selectedLangs.contains(opt.code) },
                                set: { on in
                                    if on {
                                        settings.selectedLangs.insert(opt.code)
                                    } else {
                                        settings.selectedLangs.remove(opt.code)
                                    }
                                }))
                        }
                    }
                    BoundaryNote(text: "預設：已是目標語言只顯示原文；純表情／連結／刷屏不翻並合併計數；Super Chat／會員／置頂優先翻譯。")
                }
                Section("發言三條路與登入") {
                    BoundaryNote(text: "發言三條路：①免登入複製貼上（預設）②自建 Client ID 登入直接發言（進階引導，token 存 Keychain）③官方 App／插件頁面發言。讀聊天不用登入。")
                    // 登入入口盤點（v0.4.5）：狀態＋登入／登出／
                    // 測試都在這裡；未設定按登入開引導並白話說明，
                    // 不留死按鈕。
                    ForEach(["google", "twitch"], id: \.self) { platform in
                        let auth = ensureAuth()
                        let name = platform == "google"
                            ? "Google／YouTube" : "Twitch"
                        VStack(alignment: .leading, spacing: 4) {
                            Text("\(name)：\(auth.isConfigured(platform) ? "已填 Client ID（\(ChatAuthCore.mask(platform == "google" ? settings.googleClientId : settings.twitchClientId))）" : "未填 Client ID")・\(auth.tokenState(platform))")
                                .font(.footnote)
                            Text(ChatAuthCore.loginEntryGuidance(
                                platform: platform,
                                state: ChatAuthCore.loginEntryState(
                                    configured: auth.isConfigured(platform),
                                    loggedIn: auth.isLoggedIn(platform))))
                                .font(.caption).foregroundColor(.secondary)
                            HStack(spacing: 8) {
                                if auth.isLoggedIn(platform) {
                                    Button("測試連線") {
                                        testLogin(platform)
                                    }
                                    .buttonStyle(.bordered)
                                    .frame(minHeight: 44)
                                    .disabled(loginBusy)
                                    Button("登出 \(name)") {
                                        auth.logout(platform)
                                        loginStatus = auth.statusText
                                    }
                                    .buttonStyle(.bordered)
                                    .frame(minHeight: 44)
                                } else {
                                    Button("登入 \(name)") {
                                        loginFromSettings(platform)
                                    }
                                    .buttonStyle(.borderedProminent)
                                    .frame(minHeight: 44)
                                    .disabled(loginBusy)
                                }
                                Button("逐步引導") {
                                    wizardPlatform = platform
                                }
                                .buttonStyle(.bordered)
                                .frame(minHeight: 44)
                            }
                        }
                    }
                    if loginBusy { ProgressView() }
                    if !loginStatus.isEmpty {
                        Text(loginStatus).font(.footnote)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    BoundaryNote(text: "B站 QR 掃碼登入（非官方端點，可能失效）；session 只存 Keychain。搜尋與公開留言免登入。")
                    Button(biliAuth.isLoggedIn
                           ? "Bilibili 已登入：帳號／登出"
                           : "B站 QR 掃碼登入") {
                        showBiliQrLogin = true
                    }
                    .buttonStyle(.bordered)
                    .frame(minHeight: 44)
                    BoundaryNote(text: ChatAuthCore.googleClientTypeNote + "Twitch 用裝置代碼登入。登入與測試連線也在引導最後一步。")
                }
                Section("搜尋進階設定（官方 API 金鑰備援）") {
                    SecureField("YouTube Data API 金鑰（\(maskedSecret(settings.ytApiKey))）",
                                text: $settings.ytApiKey)
                    BoundaryNote(text: "選填備援：免金鑰搜尋失敗時改用官方 Data API；金鑰只存 Keychain。Twitch 完整搜尋需登入。")
                }
                Section("聊天顯示與疊加") {
                    Toggle("翻譯字幕顯示（字幕：開/關）",
                           isOn: $settings.subtitleVisible)
                    BoundaryNote(text: "「字幕：開/關」三處同步並記住偏好；隱藏不影響聊天。官方字幕請在播放器內按 CC；系統全螢幕無法疊加，請用 App 內全螢幕。")
                    Toggle("聊天疊加（半透明，不擋播放器控制）",
                           isOn: $settings.overlayEnabled)
                    BoundaryNote(text: "聊天疊加在播放器左側（最近 8 則、不擋觸控），透明度／字體在聊天面板「疊加」選單調整；系統全螢幕無法疊加，請用 App 內全螢幕。")
                }
                Section("Bilibili") {
                    // QR 掃碼登入入口（v0.4.5）：按下即時回饋，
                    // 帳號顯示／登出；session 只存 Keychain。
                    Text(biliAuth.isLoggedIn
                         ? (biliAuth.accountName.isEmpty
                            ? "Bilibili：已登入"
                            : "Bilibili：已登入（\(biliAuth.accountName)）")
                         : "Bilibili：未登入（搜尋／播放／公開留言免登入）")
                        .font(.footnote)
                    if biliAuth.isLoggedIn {
                        HStack(spacing: 8) {
                            Button("帳號／重新掃碼") {
                                showBiliQrLogin = true
                            }
                            .buttonStyle(.bordered)
                            .frame(minHeight: 44)
                            Button("登出 Bilibili") {
                                biliAuth.logout()
                                loginStatus = biliAuth.statusText
                            }
                            .buttonStyle(.bordered)
                            .frame(minHeight: 44)
                        }
                    } else {
                        Button("B站 QR 掃碼登入") {
                            showBiliQrLogin = true
                        }
                        .buttonStyle(.borderedProminent)
                        .frame(maxWidth: .infinity, minHeight: 44)
                    }
                    if !biliAuth.statusText.isEmpty {
                        Text(biliAuth.statusText).font(.caption)
                            .foregroundColor(.secondary)
                    }
                    BoundaryNote(text: BiliAuthCore.riskNote)
                    Toggle("彈幕顯示（官方播放器）",
                           isOn: $settings.biliDanmaku)
                    Toggle("雙軌精修字幕／聊天（Index／PLaMo／Hy-MT3 精修軌）",
                           isOn: $settings.refineEnabled)
                    BoundaryNote(text: "精修軌在啟用 Index／PLaMo／Hy-MT3 範本時送出，依前後文精修後只替換對應句；限流／逾時自動降載。")
                    BoundaryNote(text: "貼 Bilibili 連結以官方播放器播放；搜尋免登入，官方字幕軌取得時翻譯同步，需登入時改用系統音訊字幕。")
                    BoundaryNote(text: BilibiliCore.loginBoundaryNote)
                }
                Section("邊界與版本") {
                    BoundaryNote(text: appVersionText + "（v0.4.9：新增 PLaMo 3 Translate／Hy-MT3 範本與本地模型目錄；詳細見 docs/FEATURES.md。）未簽章版無法直接裝真 iPhone。")
                    BoundaryNote(text: "會員限定／私人聊天讀不到，不繞 DRM、會員或地區限制。")
                    BoundaryNote(text: "未簽章 IPA 無法裝真 iPhone，需 Apple Developer 簽章／TestFlight；僅模擬器與單元測試，未真機實測。")
                }
            }
            .navigationTitle("設定")
            .sheet(item: Binding(
                get: { wizardPlatform.map { WizardPlatform(id: $0) } },
                set: { wizardPlatform = $0?.id })) { item in
                ChatAuthWizardView(
                    platform: item.id,
                    auth: ensureAuth())
                    .environmentObject(settings)
            }
            .sheet(isPresented: $showBiliQrLogin) {
                BiliQrLoginView(auth: biliAuth)
            }
            .onAppear {
                if authHolder.auth == nil {
                    authHolder.auth = ChatAuthService(settings: settings)
                }
            }
        }
    }

    // 連線分項測試（v0.4.5）：文字／模型清單／圖文分開測，
    // 非 Index 後端也測；圖文測試圖在本機產生（含日文文字），
    // 圖片會送 Bilibili（僅 Index 範本）。
    private enum ConnectionTestKind { case text, models, image }
    private func runConnectionTest(kind: ConnectionTestKind) {
        indexTesting = true
        indexTestStatus = switch kind {
        case .text: "文字測試中…"
        case .models: "模型清單測試中…"
        case .image: "圖文測試中（測試圖片送 Bilibili）…"
        }
        let service = TranslationService(settings: settings)
        Task {
            let result: String
            switch kind {
            case .text:
                result = await service.testText()
            case .models:
                result = await service.testModels()
                let models = (try? await service.fetchModels()) ?? []
                await MainActor.run {
                    if !models.isEmpty { fetchedModels = models }
                }
            case .image:
                result = await service.testIndexImage(
                    jpegData: Self.makeTestImageJPEG())
            }
            await MainActor.run {
                indexTesting = false
                indexTestStatus = result
            }
        }
    }

    // 設定頁直接登入（v0.4.5 盤點）：未設定 Client ID 時
    // 開引導＋白話說明，不假裝開啟授權；已設定開啟授權／
    // 裝置碼，失敗／取消白話回饋。
    private func loginFromSettings(_ platform: String) {
        let auth = ensureAuth()
        guard auth.isConfigured(platform) else {
            loginStatus = ChatAuthCore.loginEntryGuidance(
                platform: platform, state: .notConfigured)
            wizardPlatform = platform
            return
        }
        loginBusy = true
        loginStatus = "開啟授權中…"
        Task {
            do {
                if platform == "google" {
                    try await auth.googleLogin()
                } else {
                    try await auth.twitchLogin { userCode, verify in
                        Task { @MainActor in
                            loginStatus = "Twitch 登入代碼：\(userCode)（已開啟 twitch.tv/activate，輸入代碼授權後自動完成）"
                            UIPasteboard.general.string = userCode
                            if let url = URL(string: verify) {
                                UIApplication.shared.open(url)
                            }
                        }
                    }
                }
                await MainActor.run {
                    loginBusy = false
                    loginStatus = auth.statusText.isEmpty
                        ? "登入成功。按「測試連線」確認。"
                        : auth.statusText
                }
            } catch is CancellationError {
                await MainActor.run {
                    loginBusy = false
                    loginStatus = "已取消登入等待，尚未登入。"
                }
            } catch {
                await MainActor.run {
                    loginBusy = false
                    loginStatus = (error as? LocalizedError)?
                        .errorDescription
                        ?? error.localizedDescription
                }
            }
        }
    }

    private func testLogin(_ platform: String) {
        loginBusy = true
        loginStatus = "測試連線中…"
        let auth = ensureAuth()
        Task {
            let result = await auth.testConnection(platform)
            await MainActor.run {
                loginBusy = false
                loginStatus = result.message
            }
        }
    }

    private static func makeTestImageJPEG() -> Data {
        let size = CGSize(width: 600, height: 200)
        let renderer = UIGraphicsImageRenderer(size: size)
        let image = renderer.image { context in
            UIColor.white.setFill()
            context.fill(CGRect(origin: .zero, size: size))
            let text = "こんにちは、世界！" as NSString
            text.draw(at: CGPoint(x: 30, y: 70), withAttributes: [
                .font: UIFont.systemFont(ofSize: 48),
                .foregroundColor: UIColor.black,
            ])
        }
        return image.jpegData(compressionQuality: 0.85) ?? Data()
    }
}

// ---------- Bilibili QR 掃碼登入（v0.4.5） ----------
// generate（180 秒倒數）→QR 顯示→poll 狀態白話→成功存
// Keychain。同機三路：①點 QR 跳 B站 App ②儲存 QR 圖到相簿
// 用 B站 App 掃相簿 ③另一裝置掃本機 QR。至少一條可用並明示。
struct BiliQrLoginView: View {
    @Environment(\.dismiss) var dismiss
    @ObservedObject var auth: BiliAuthService
    @State private var saveStatus: String = ""

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 12) {
                    Text(auth.statusText.isEmpty
                         ? auth.state.label : auth.statusText)
                        .font(.subheadline)
                        .multilineTextAlignment(.center)
                    if auth.isLoggedIn {
                        Text(auth.accountName.isEmpty
                             ? "已登入（session 存 Keychain，不顯示）"
                             : "已登入：\(auth.accountName)")
                            .font(.headline)
                        Button("登出（清除 Keychain session）") {
                            auth.logout()
                        }
                        .buttonStyle(.bordered)
                        .frame(minHeight: 44)
                    } else if !auth.qrContent.isEmpty,
                              let image = Self.qrImage(auth.qrContent) {
                        Image(uiImage: image)
                            .interpolation(.none)
                            .resizable()
                            .frame(width: 240, height: 240)
                            .accessibilityLabel("Bilibili 登入 QR 碼，點按嘗試開啟 B站 App")
                            .onTapGesture { openBiliApp() }
                        Text("同機掃碼三路（至少一條可用）：")
                            .font(.subheadline).bold()
                        Button("① 點 QR／按此開啟 B站 App 確認") {
                            openBiliApp()
                        }
                        .buttonStyle(.borderedProminent)
                        .frame(maxWidth: .infinity, minHeight: 44)
                        Button("② 儲存 QR 圖到相簿，再用 B站 App 掃相簿") {
                            saveQrToPhotos(image)
                        }
                        .buttonStyle(.bordered)
                        .frame(maxWidth: .infinity, minHeight: 44)
                        Text("③ 另一裝置掃：用另一支手機的 Bilibili App 掃上方 QR 碼，再按確認登入。")
                            .font(.footnote).foregroundColor(.secondary)
                        if !saveStatus.isEmpty {
                            Text(saveStatus).font(.footnote)
                        }
                    }
                    HStack(spacing: 8) {
                        Button(auth.qrContent.isEmpty
                               ? "產生 QR 碼登入" : "重新產生 QR 碼") {
                            saveStatus = ""
                            auth.startQrLogin()
                        }
                        .buttonStyle(.borderedProminent)
                        .frame(minHeight: 44)
                        if !auth.qrContent.isEmpty {
                            Button("取消") { auth.cancelQrLogin() }
                                .buttonStyle(.bordered)
                                .frame(minHeight: 44)
                        }
                        Button("關閉") { dismiss() }
                            .buttonStyle(.bordered)
                            .frame(minHeight: 44)
                    }
                    BoundaryNote(text: BiliAuthCore.riskNote)
                    BoundaryNote(text: "用途：官方字幕軌、留言／彈幕發言（預覽確認）、帳號顯示／登出。")
                }
                .padding()
            }
            .navigationTitle("Bilibili QR 掃碼登入")
            .navigationBarTitleDisplayMode(.inline)
            .onAppear {
                if !auth.isLoggedIn && auth.qrContent.isEmpty {
                    auth.startQrLogin()
                }
            }
            .onDisappear {
                // 關閉視窗停止輪詢，避免背景默默登入無回饋；
                // 已成功登入的 session 不受影響
                if !auth.isLoggedIn { auth.cancelPolling() }
            }
        }
    }

    private func openBiliApp() {
        // 同機路徑①（v0.4.9）：開 QR 內容的 passport 連結帶
        // qrcode_key 跳 B站 App 確認（舊版只開裸 bilibili://
        // 沒帶 QR 內容，跳過去也確認不了）；打不開明示改走②③
        let target = auth.qrContent.isEmpty
            ? "https://passport.bilibili.com/login" : auth.qrContent
        guard let url = URL(string: target) else {
            saveStatus = "QR 連結格式不正確，請改用②儲存 QR 圖到相簿掃描，或③另一裝置掃上方 QR。"
            return
        }
        UIApplication.shared.open(url) { ok in
            Task { @MainActor in
                saveStatus = ok
                    ? "已開啟 B站確認登入：請在 B站 App 按確認，再回到本 App（180 秒內有效）。"
                    : "打不開 B站 App，請改用②儲存 QR 圖掃相簿，或③另一裝置掃。"
            }
        }
    }

    private func saveQrToPhotos(_ image: UIImage) {
        PHPhotoLibrary.requestAuthorization(for: .addOnly) { status in
            Task { @MainActor in
                guard status == .authorized || status == .limited else {
                    saveStatus = "相簿權限未開啟，無法儲存 QR 圖。請到系統設定開啟相簿權限，或改用③另一裝置掃。"
                    return
                }
                PHPhotoLibrary.shared().performChanges({
                    PHAssetChangeRequest.creationRequestForAsset(
                        from: image)
                }) { ok, _ in
                    Task { @MainActor in
                        saveStatus = ok
                            ? "QR 圖已存相簿：用 Bilibili App 掃相簿 QR 確認登入後回本 App（180 秒內有效）。"
                            : "QR 圖儲存失敗，請改用③另一裝置掃，或重新產生再試。"
                    }
                }
            }
        }
    }

    static func qrImage(_ content: String) -> UIImage? {
        guard let filter = CIFilter(name: "CIQRCodeGenerator") else {
            return nil
        }
        filter.setValue(Data(content.utf8), forKey: "inputMessage")
        filter.setValue("M", forKey: "inputCorrectionLevel")
        guard let output = filter.outputImage else { return nil }
        let scaled = output.transformed(
            by: CGAffineTransform(scaleX: 10, y: 10))
        let context = CIContext()
        guard let cg = context.createCGImage(
            scaled, from: scaled.extent) else { return nil }
        return UIImage(cgImage: cg)
    }
}
