import SwiftUI
import AppKit
import WebKit
import AVFoundation
import Vision
import UniformTypeIdentifiers

// 愛翻譯 macOS v0.1.7 介面：四入口（影片 → 對話 → 語音 →
// v0.1.7 播放器整理（鏡像 iOS v0.4.6）：字幕疊加不擋點擊
// （allowsHitTesting false）＋底部留白約 48 避開播放器控制列；
// 字幕浮動視窗預設位置上移；聊天鏡像 followingScroll＋
// newWhileAway（捲動暫停、捲回底部自動恢復、回最新按鈕、
// 重播 seek 重置）；新增「播放設定」面板（速度／音量僅
// YouTube 嵌入可送指令、其餘明示不支援；我方字幕開關、官方
// CC 引導、畫質自動降檔白話說明與官方頁面入口、全螢幕／翻面／
// 浮動視窗集中）；首屏減雜（長說明與診斷收合、控制列分兩列
// 不擠壓、引擎狀態一行，功能不刪）。
// 畫面/截圖/文字）＋設定，順序與其他版一致。核心邏輯重用自 iOS 版
// 複製的 BilibiliCore／ChatCore／SearchAuthCore／BilibiliService／
// Services；本檔為 macOS 原生介面（側邊欄、NSViewRepresentable 播放器、
// 檔案選取、截圖 OCR）。邊界：不能直接連 Muse；官方播放器全螢幕由
// 系統接管時無法疊加翻譯字幕；會員／地區／付費限制不繞過。

// 版號可見（v0.1.5 起）：側邊欄底部＋設定頁頂部顯示，
// 不用捲到「關於」才看得到。
 var appVersionText: String {
    let v = Bundle.main.infoDictionary?[
        "CFBundleShortVersionString"] as? String ?? "0.1.10"
    return "愛翻譯 macOS v\(v)（ad-hoc 簽章、未公證）"
}

struct ContentView: View {
    @EnvironmentObject var settings: SettingsStore
    @State private var selection: String? = "video"

    var body: some View {
        NavigationSplitView {
            List(selection: $selection) {
                Label("影片翻譯", systemImage: "play.rectangle")
                    .tag("video")
                Label("對話翻譯", systemImage: "person.2.wave.2")
                    .tag("conversation")
                Label("語音翻譯", systemImage: "mic")
                    .tag("voice")
                Label("畫面・截圖・文字", systemImage: "text.viewfinder")
                    .tag("textimage")
                Divider()
                Label("設定", systemImage: "gearshape")
                    .tag("settings")
            }
            .navigationTitle("愛翻譯")
            .frame(minWidth: 170)
            .safeAreaInset(edge: .bottom) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(appVersionText).font(.caption2)
                        .foregroundColor(.secondary)
                    Text(settings.effectiveEngineSummary)
                        .font(.caption2).foregroundColor(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(8)
            }
        } detail: {
            switch selection ?? "video" {
            case "conversation": ConversationView()
            case "voice": VoiceView()
            case "textimage": TextImageView()
            case "settings": SettingsView()
            default: VideoView()
            }
        }
    }
}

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
        .fixedSize()
    }
}

// ---------- 播放器（WKWebView 官方嵌入） ----------

final class PlayerBridge {
    weak var webView: WKWebView?
    // 已載入 embed HTML：版面切換重用 WKWebView 時避免重載播放器。
    var lastHTML: String = ""
    // 目前 embed HTML（B站登入狀態變更時重載套用 cookie）。
    var currentHTML: String = ""
    var onLoginRedirect: (() -> Void)?
    func currentTimeSeconds() async -> Double? {
        guard let webView else { return nil }
        let result = try? await webView.evaluateJavaScript(
            "(function(){var y=window.__ailiveYt;return y?y.time:-1;})()")
        if let n = result as? NSNumber, n.doubleValue >= 0 {
            return n.doubleValue
        }
        return nil
    }

    // 播放設定（v0.1.7）：YouTube 嵌入以 IFrame postMessage
    // 指令控制速度／音量／靜音；指令送出不等於播放器一定
    // 接受，介面明示。Twitch／Bilibili 不送指令、不假裝可調。
    func sendYouTubeCommand(_ funcName: String, argsJS: String) {
        guard let webView else { return }
        let js = "(function(){var f=document.getElementById('yt');"
            + "if(f&&f.contentWindow)f.contentWindow.postMessage("
            + "JSON.stringify({event:'command',func:'" + funcName
            + "',args:[" + argsJS + "]}),'*');})()"
        webView.evaluateJavaScript(js, completionHandler: nil)
    }

    // 讀嵌入播放器回報的速度／音量／畫質；讀不到回空字串，
    // 介面明示未回報、不假造畫質。
    func playbackInfoText() async -> String {
        guard let webView else { return "" }
        let result = try? await webView.evaluateJavaScript(
            "(function(){var y=window.__ailiveYt;"
            + "return y?JSON.stringify({rate:y.rate,vol:y.vol,"
            + "muted:y.muted,quality:y.quality}):'';})()")
        return result as? String ?? ""
    }
}

struct WebEmbedView: NSViewRepresentable {
    let html: String
    let bridge: PlayerBridge

    func makeNSView(context: Context) -> WKWebView {
        if let existing = bridge.webView {
            existing.navigationDelegate = context.coordinator
            return existing
        }
        let config = WKWebViewConfiguration()
        // 預設 data store：B站 session cookie 寫入此 store
        // （BiliWebCookieStore），播放器呈登入狀態。
        config.websiteDataStore = .default()
        config.mediaTypesRequiringUserActionForPlayback = []
        let webView = WKWebView(frame: .zero, configuration: config)
        webView.navigationDelegate = context.coordinator
        bridge.webView = webView
        return webView
    }

    func updateNSView(_ webView: WKWebView, context: Context) {
        bridge.webView = webView
        webView.navigationDelegate = context.coordinator
        bridge.currentHTML = html
        if bridge.lastHTML != html {
            bridge.lastHTML = html
            if html.contains("bilibili.com") {
                // 載入 B站播放器前先套 session cookie（已登入
                // 解除 30 秒試看；未登入清除殘留），再載入。
                Task { @MainActor in
                    await BiliWebCookieStore.applyCurrent()
                    if bridge.currentHTML == html {
                        webView.loadHTMLString(
                            html,
                            baseURL: URL(
                                string: "https://localhost/"))
                    }
                }
            } else {
                webView.loadHTMLString(
                    html, baseURL: URL(string: "https://localhost/"))
            }
        }
    }

    func makeCoordinator() -> Coordinator { Coordinator(bridge: bridge) }
    final class Coordinator: NSObject, WKNavigationDelegate {
        let bridge: PlayerBridge
        private var observer: NSObjectProtocol?
        init(bridge: PlayerBridge) {
            self.bridge = bridge
            // B站登入／登出／失效後重載播放器套用新 cookie 狀態
            observer = NotificationCenter.default.addObserver(
                forName: BiliWebCookieStore.changedNotification,
                object: nil, queue: .main) { [weak bridge] _ in
                guard let bridge, let webView = bridge.webView,
                      bridge.currentHTML.contains("bilibili.com")
                else { return }
                bridge.lastHTML = bridge.currentHTML
                webView.loadHTMLString(
                    bridge.currentHTML,
                    baseURL: URL(string: "https://localhost/"))
            }
        }
        deinit {
            if let observer {
                NotificationCenter.default.removeObserver(observer)
            }
        }
        // Bilibili 登入導向攔截：不在播放器裡開登入視窗。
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
        src = bili
    } else {
        return nil
    }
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
    """
    return """
    <!DOCTYPE html><html><head><meta charset="utf-8">
    <style>html,body{margin:0;padding:0;background:#000;height:100%}iframe{border:0;width:100%;height:100%}</style>
    </head><body><iframe id="yt" src="\(src)" scrolling="no" border="0" frameborder="no" framespacing="0" allowfullscreen="true" allow="autoplay; encrypted-media; picture-in-picture; fullscreen"></iframe>
    <script>\(script)</script></body></html>
    """
}

// ---------- 聊天／彈幕顯示 ----------

struct DisplayChatMessage: Identifiable {
    let id: String
    var author: String
    var original: String
    var translated: String?
    var badge: String = ""
    var refined: Bool = false
}

@MainActor
final class ChatViewModel: ObservableObject {
    @Published var messages: [DisplayChatMessage] = []
    @Published var statusText: String = "尚未連接聊天"
    @Published var kindLabel: String = ""
    @Published var kind: ChatKind = .unknown
    @Published var replayLoadedCount: Int = 0
    @Published var replayLoadedTo: String = "—"
    @Published var replayExhausted: Bool = false
    @Published var paused: Bool = false {
        didSet { connection.setReplayPaused(paused) }
    }
    // 聊天捲動跟隨（v0.1.7 鏡像 iOS）：捲離底部暫停、新訊息
    // 計數、捲回底部或按「回最新」恢復；重播 seek 重置。
    @Published var followingScroll: Bool = true
    @Published var newWhileAway: Int = 0
    private var translationCache: [String: String] = [:]

    private let settings: SettingsStore
    let connection = ChatConnection()
    private let danmaku = DanmakuClient()
    private var seenKeys: [String: Int] = [:]
    private var refineBuffer: [(id: String, text: String)] = []
    private var refineTask: Task<Void, Never>?

    init(settings: SettingsStore) {
        self.settings = settings
        connection.onMessage = { [weak self] msg in
            Task { @MainActor in self?.ingest(msg) }
        }
        connection.onStatus = { [weak self] text in
            Task { @MainActor in self?.statusText = text }
        }
        connection.onKind = { [weak self] kind in
            Task { @MainActor in
                self?.kind = kind
                self?.kindLabel = kind.label
                if kind == .none { self?.messages = [] }
            }
        }
        connection.onReplayLoaded = { [weak self] msgs in
            Task { @MainActor in
                guard let self = self else { return }
                self.replayLoadedCount = msgs.count
                self.replayLoadedTo = self.connection.replayLoadedToText
                self.replayExhausted = self.connection.replayExhausted
            }
        }
        connection.onReplayReset = { [weak self] msgs in
            Task { @MainActor in
                guard let self = self else { return }
                self.messages = []
                self.seenKeys = [:]
                // 重播 seek 重置跟隨（v0.1.7）
                self.followingScroll = true
                self.newWhileAway = 0
                for m in msgs { self.ingest(m) }
            }
        }
        danmaku.onMessage = { [weak self] user, text in
            Task { @MainActor in
                self?.ingest(ChatMessage(
                    id: UUID().uuidString, author: user, text: text,
                    timestampMs: Int64(Date().timeIntervalSince1970 * 1000)))
            }
        }
        danmaku.onStatus = { [weak self] text in
            Task { @MainActor in self?.statusText = text }
        }
    }

    func startYouTube(videoId: String) {
        stop()
        messages = []
        paused = false
        followingScroll = true
        newWhileAway = 0
        replayLoadedCount = 0
        replayExhausted = false
        connection.startYouTube(videoId: videoId,
                                followMode: settings.replayFollow)
    }

    func startTwitch(channel: String) {
        stop()
        messages = []
        followingScroll = true
        newWhileAway = 0
        connection.startTwitch(channel: channel)
    }

    func startBilibili(roomId: Int64) {
        stop()
        messages = []
        followingScroll = true
        newWhileAway = 0
        kind = .bilibili
        kindLabel = ChatKind.bilibili.label
        danmaku.start(roomId: roomId)
    }

    func stop() {
        connection.stop()
        danmaku.stop()
    }

    func updatePlayerTime(seconds: Double?) {
        if let seconds = seconds {
            connection.updatePlayerTime(
                ms: Int64(seconds * 1000), known: true)
        } else {
            connection.updatePlayerTime(ms: -1, known: false)
        }
    }

    private func ingest(_ msg: ChatMessage) {
        if LiveChatCore.isSkippable(msg.text), !msg.priority { return }
        let key = LiveChatCore.normalizeRepeat(msg.text)
        if seenKeys[key] != nil, !msg.priority { return }
        seenKeys[key] = 1
        if seenKeys.count > 400 { seenKeys.removeAll() }
        let detected = LiveChatCore.detectLang(msg.text)
        let display = DisplayChatMessage(
            id: msg.id.isEmpty ? UUID().uuidString : msg.id,
            author: msg.author, original: msg.text, badge: msg.badge)
        messages.append(display)
        if messages.count > 200 { messages.removeFirst(messages.count - 200) }
        if !followingScroll { newWhileAway += 1 }
        guard settings.hasBackend,
              !LiveChatCore.isTargetLang(detected, settings.targetLang)
        else { return }
        let id = display.id
        // 譯文快取：重播 seek 重顯示／刷屏同句不重送後端，
        // 減少排隊延遲與免費額度消耗。
        if let cached = translationCache[key] {
            if let idx = messages.firstIndex(where: { $0.id == id }) {
                messages[idx].translated = cached
            }
            return
        }
        Task {
            let service = TranslationService(settings: settings)
            if let out = try? await service.translate(
                msg.text, purpose: .chat) {
                if translationCache.count > 500 {
                    translationCache.removeAll()
                }
                translationCache[key] = out
                if let idx = messages.firstIndex(where: { $0.id == id }) {
                    messages[idx].translated = out
                }
                queueRefine(id: id, text: msg.text)
            }
        }
    }

    // 雙軌精修：快速譯文先顯示，Index 批次回來只替換對應句。
    private func queueRefine(id: String, text: String) {
        guard settings.backendType == .indexTranslate,
              settings.refineEnabled else { return }
        refineBuffer.append((id, text))
        refineTask?.cancel()
        refineTask = Task {
            try? await Task.sleep(nanoseconds: 2_500_000_000)
            guard !Task.isCancelled, !refineBuffer.isEmpty else { return }
            let batch = refineBuffer
            refineBuffer = []
            let service = TranslationService(settings: settings)
            let context = messages.suffix(6)
                .map { $0.original }.joined(separator: "\n")
            if let refined = await service.refineBatch(
                batch.map { $0.text }, context: context) {
                for (item, out) in zip(batch, refined) {
                    if let idx = messages.firstIndex(
                        where: { $0.id == item.id }) {
                        messages[idx].translated = out
                        messages[idx].refined = true
                    }
                }
            }
        }
    }
}

// ---------- 1. 影片翻譯 ----------

struct VideoView: View {
    @EnvironmentObject var settings: SettingsStore
    @EnvironmentObject var auth: ChatAuthService
    @StateObject private var chat: ChatViewModel
    @StateObject private var comments: CommentsViewModel
    @StateObject private var systemAudio = SystemAudioRecognizer()
    @State private var rightTab: Int = 0  // 0 聊天／1 留言
    @State private var flipApplied: Bool = true
    @State private var loadedTwitchChannel: String? = nil
    @State private var sendResult: String = ""
    @State private var showLoginWizard: String? = nil
    @State private var linkText: String = ""
    @State private var embed: String? = nil
    @State private var platformLabel: String = ""
    @State private var subtitleLine: String = ""
    @State private var subtitleOriginal: String = ""
    @State private var statusText: String = "貼上 YouTube／Twitch／Bilibili 連結，或用下方搜尋。"
    @State private var biliOpenURL: String? = nil   // 「在 Bilibili 開啟」備援
    @State private var biliLoadToken = 0
    @State private var sourceLang: String = "ja"
    @State private var draftText: String = ""
    @State private var draftResult: String = ""
    @State private var draftToneIdx: Int = 1
    // Bilibili 分 P／番劇選集（先前 macOS 只能播第一集／指定集，
    // 無選單可換集）與目前影片識別（換集／彈幕開關重載用）。
    @State private var biliPages: [BilibiliCore.BiliPage] = []
    @State private var biliEpisodes: [BilibiliCore.BiliEpisode] = []
    @State private var biliBvid: String? = nil
    @State private var biliAid: Int64? = nil
    @State private var biliCid: Int64? = nil
    @State private var biliPage: Int = 1
    @State private var biliEpId: Int64? = nil
    @State private var biliBlocked: Bool = false
    @State private var biliTitle: String = ""
    @State private var loadedYtId: String? = nil
    @State private var subtitleSeq: Int = 0
    @State private var overlayPanelOn: Bool = false
    // 播放設定面板（v0.1.7）
    @State private var showPlaybackSettings: Bool = false
    @State private var playbackRate: Double = 1.0
    @State private var playbackVolume: Double = 100
    @State private var playbackMuted: Bool = false
    @State private var playbackQualityText: String = ""
    @State private var playbackPanelStatus: String = ""
    @ObservedObject private var latency = TranslationDiagnostics.shared
    private let bridge = PlayerBridge()
    private let overlayPanel = SubtitleOverlayPanel()

    init() {
        _chat = StateObject(wrappedValue: ChatViewModel(
            settings: ChatAuthServiceHolder.shared.settings))
        _comments = StateObject(wrappedValue: CommentsViewModel(
            settings: ChatAuthServiceHolder.shared.settings))
    }
    // 翻面有效模式：記住方向，離開影片頁還原（flipApplied
    // 關閉），下次回來自動套用記住的方向。
    private var effectiveFlip: DisplayFlipMode {
        flipApplied ? settings.flipMode : .normal
    }

    var body: some View {
        HSplitView {
            VStack(alignment: .leading, spacing: 10) {
                HStack {
                    TextField("貼上影片／直播連結（YouTube／Twitch／Bilibili，含分享文字）",
                              text: $linkText)
                        .textFieldStyle(.roundedBorder)
                        .onSubmit { loadLink(linkText) }
                    Button("載入播放") { loadLink(linkText) }
                        .keyboardShortcut(.return, modifiers: .command)
                    Button(settings.subtitleToggleLabel) {
                        settings.subtitleVisible.toggle()
                    }
                }
                // 播放器優先：首屏先看到播放畫面，搜尋收在下方。
                ZStack(alignment: .bottom) {
                    if let embed {
                        WebEmbedView(html: embed, bridge: bridge)
                    } else {
                        Rectangle().fill(Color.black.opacity(0.85))
                            .overlay(Text("播放器").foregroundColor(.white))
                    }
                    if settings.subtitleVisible, !subtitleLine.isEmpty {
                        VStack(spacing: 2) {
                            if !subtitleOriginal.isEmpty {
                                Text(SubtitlePunctuation.display(subtitleOriginal))
                                    .font(.callout).lineLimit(2)
                                    .foregroundColor(.white.opacity(0.85))
                            }
                            Text(SubtitleWrap.wrap(SubtitlePunctuation.display(subtitleLine)))
                                .font(.title3.bold()).lineLimit(2)
                                .foregroundColor(.white)
                        }
                        .padding(.horizontal, 14).padding(.vertical, 8)
                        .background(Color.black.opacity(0.65))
                        .cornerRadius(8)
                        // 底部留白約 48 避開播放器控制列，且
                        // 不擋點擊（v0.1.7）
                        .padding(.bottom, 48)
                        .allowsHitTesting(false)
                    }
                }
                .aspectRatio(16 / 9, contentMode: .fit)
                // 翻面（v0.1.6）：內容區等效方向切換，播放器
                // 與字幕疊加一起翻、transform 不重載播放器。
                .rotationEffect(.degrees(
                    effectiveFlip == .rotate180 ? 180 : 0))
                .scaleEffect(
                    x: effectiveFlip == .mirrorHorizontal
                        ? -1 : 1, y: 1)
                // 控制列分兩列（v0.1.7 減雜）：按鈕大小一致、
                // 不擠壓文字；主要控制在第二列。
                HStack(spacing: 10) {
                    LanguagePicker(title: "來源語言", code: $sourceLang)
                    LanguagePicker(title: "目標語言",
                                   code: $settings.targetLang)
                    if systemAudio.isRunning {
                        Button("停止系統音訊字幕") { systemAudio.stop() }
                    } else {
                        Button("啟動系統音訊字幕") {
                            Task {
                                await systemAudio.start(
                                    localeCode: speechLocale(sourceLang))
                            }
                        }
                    }
                    Toggle("Bilibili 彈幕", isOn: Binding(
                        get: { settings.biliDanmaku },
                        set: { settings.biliDanmaku = $0
                               refreshBiliEmbed() }))
                        .toggleStyle(.checkbox)
                    Spacer()
                }
                HStack(spacing: 10) {
                    Button("播放設定") {
                        showPlaybackSettings = true
                        refreshPlaybackInfo()
                    }
                    .help("速度、音量、字幕、官方 CC、畫質、全螢幕與翻面")
                    Button(overlayPanelOn
                           ? "關閉字幕浮動視窗" : "字幕浮動視窗") {
                        overlayPanelOn.toggle()
                        if overlayPanelOn {
                            overlayPanel.show(
                                original: subtitleOriginal,
                                translated: subtitleLine,
                                flip: effectiveFlip)
                        } else {
                            overlayPanel.hide()
                        }
                    }
                    .help("置頂小視窗顯示字幕")
                    Button("視窗全螢幕") {
                        NSApp.keyWindow?.toggleFullScreen(nil)
                    }
                    .help("視窗全螢幕（保留字幕）")
                    Button("翻面：\(effectiveFlip.label)") {
                        settings.cycleFlipMode()
                        flipApplied = true
                        if overlayPanelOn {
                            overlayPanel.applyFlip(
                                settings.flipMode)
                        }
                        statusText = "畫面方向："
                            + settings.flipMode.label
                            + "。" + DisplayFlipMode.note
                    }
                    .help(DisplayFlipMode.note)
                }
                // 目前翻譯引擎＋切換入口（播放器附近，v0.1.5）：
                // 不用進設定才知道現在用哪個引擎；切換即保存驗證。
                HStack(spacing: 8) {
                    Text(settings.effectiveEngineSummary)
                        .font(.footnote).foregroundColor(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                    Spacer()
                    Menu("切換翻譯引擎") {
                        ForEach(BackendType.allCases, id: \.self) { type in
                            Button(type.label) {
                                if type == .indexTranslate {
                                    _ = settings.applyIndexTemplate()
                                } else {
                                    _ = settings.applyBackend(type)
                                }
                                statusText = settings.lastSaveError.isEmpty
                                    ? settings.effectiveEngineSummary
                                    : settings.lastSaveError
                            }
                        }
                    }
                    .fixedSize()
                }
                if biliBlocked {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("🔒 這支內容可能需要 Bilibili 登入／會員，或禁止轉載")
                            .font(.subheadline).bold()
                        Text("禁止轉載／會員內容嵌入播不了、不繞過；可到設定 QR 掃碼登入，或按「在 Bilibili 開啟」。")
                            .font(.footnote)
                    }
                    .padding(8)
                    .background(Color.orange.opacity(0.12))
                    .cornerRadius(10)
                }
                if !biliTitle.isEmpty {
                    Text(biliTitle).font(.headline).lineLimit(2)
                }
                if biliPages.count > 1 {
                    HStack(spacing: 6) {
                        Text("分 P：").font(.caption)
                            .foregroundColor(.secondary)
                        Picker("分 P", selection: Binding(
                            get: { biliPage },
                            set: { page in
                                if let p = biliPages.first(
                                    where: { $0.page == page }) {
                                    selectBiliPage(p)
                                }
                            })) {
                            ForEach(biliPages) { page in
                                Text(page.part.isEmpty
                                     ? "P\(page.page)"
                                     : "P\(page.page) \(page.part)")
                                    .tag(page.page)
                            }
                        }
                        .labelsHidden().frame(maxWidth: 320)
                    }
                }
                if biliEpisodes.count > 1 {
                    HStack(spacing: 6) {
                        Text("選集（共 \(biliEpisodes.count) 集）：")
                            .font(.caption).foregroundColor(.secondary)
                        Picker("選集", selection: Binding(
                            get: { biliEpId ?? -1 },
                            set: { epId in
                                if let ep = biliEpisodes.first(
                                    where: { $0.epId == epId }) {
                                    selectBiliEpisode(ep)
                                }
                            })) {
                            ForEach(biliEpisodes) { ep in
                                Text(ep.badge.isEmpty
                                     ? ep.title
                                     : "\(ep.title)（\(ep.badge)）")
                                    .tag(ep.epId)
                            }
                        }
                        .labelsHidden().frame(maxWidth: 360)
                    }
                }
                Text(systemAudio.statusText).font(.footnote)
                    .foregroundColor(.secondary)
                    .lineLimit(2)
                // 診斷收合（v0.1.7 減雜）：詳細進展開區
                DisclosureGroup("診斷（延遲／分段）") {
                    VStack(alignment: .leading, spacing: 4) {
                        if !systemAudio.segmentDiagnostic.isEmpty {
                            Text(systemAudio.segmentDiagnostic)
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                        Text(latency.summary).font(.caption)
                            .foregroundColor(.secondary)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
                if !systemAudio.transcript.isEmpty {
                    Text("辨識中：\(systemAudio.transcript)")
                        .font(.footnote).lineLimit(2)
                }
                Text(statusText).font(.footnote)
                    .foregroundColor(.secondary)
                if let biliOpenURL, let url = URL(string: biliOpenURL) {
                    Button("在 Bilibili 開啟") {
                        NSWorkspace.shared.open(url)
                    }
                }
                // 長說明收合（v0.1.7 減雜）：首屏只留播放器＋
                // 字幕＋主要控制，說明需要時展開。
                DisclosureGroup("播放與字幕說明") {
                    VStack(alignment: .leading, spacing: 6) {
                        BoundaryNote(text: "無官方字幕時，啟動系統音訊字幕（需螢幕錄製權限）辨識播放聲音再翻譯。")
                        BoundaryNote(text: "會員／地區／付費／禁止轉載不繞過；播放器全螢幕看不到疊加字幕，請用字幕浮動視窗。")
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
                SearchSection(onPick: { url in
                    linkText = url
                    loadLink(url)
                })
                Spacer()
            }
            .padding(14)
            .frame(minWidth: 460)

            VStack(alignment: .leading, spacing: 8) {
                Picker("右欄", selection: $rightTab) {
                    Text("聊天／彈幕").tag(0)
                    Text("留言").tag(1)
                }
                .pickerStyle(.segmented).labelsHidden()
                if rightTab == 1 {
                    CommentsView(vm: comments)
                } else {
                HStack {
                    Text("聊天／彈幕翻譯").font(.headline)
                    Spacer()
                    Text(chat.kindLabel).font(.footnote)
                        .foregroundColor(.secondary)
                }
                Text(chat.statusText).font(.footnote)
                    .foregroundColor(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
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
                        .pickerStyle(.segmented).labelsHidden()
                        if !settings.replayFollow
                            && !chat.replayExhausted {
                            Button("載入更多") {
                                chat.connection.replayLoadMore()
                            }
                        }
                        Button(chat.paused ? "▶ 繼續跟隨" : "⏸ 暫停跟隨") {
                            chat.paused.toggle()
                        }
                    }
                    Text("聊天重播：已載入 \(chat.replayLoadedCount) 則"
                         + "（到影片 \(chat.replayLoadedTo)）"
                         + (chat.replayExhausted ? "・已到聊天結尾" : ""))
                        .font(.caption).foregroundColor(.secondary)
                }
                ScrollViewReader { proxy in
                    ZStack(alignment: .bottomTrailing) {
                    ScrollView {
                        LazyVStack(alignment: .leading, spacing: 8) {
                            ForEach(chat.messages) { msg in
                                VStack(alignment: .leading, spacing: 2) {
                                    HStack(spacing: 6) {
                                        Text(msg.author).font(.caption.bold())
                                        if !msg.badge.isEmpty {
                                            Text(msg.badge).font(.caption2)
                                                .foregroundColor(.orange)
                                        }
                                        if msg.refined {
                                            Text("已精修").font(.caption2)
                                                .foregroundColor(.green)
                                        }
                                    }
                                    Text(msg.original)
                                    if let t = msg.translated, t != msg.original {
                                        Text(t).foregroundColor(.secondary)
                                    }
                                }
                                .id(msg.id)
                                // 捲回底部（最後一則重新可見）自動
                                // 恢復跟隨；捲離底部暫停（v0.1.7
                                // 鏡像 iOS，只認目前最後一則，
                                // 重播 seek 換批不誤觸）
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
                        .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .onChange(of: chat.messages.count) { _ in
                        if chat.followingScroll,
                           let last = chat.messages.last {
                            proxy.scrollTo(last.id, anchor: .bottom)
                        }
                    }
                    if !chat.followingScroll {
                        Button("↓ 回最新\(chat.newWhileAway > 0 ? "（\(chat.newWhileAway) 則新訊息）" : "")") {
                            chat.followingScroll = true
                            chat.newWhileAway = 0
                            if let last = chat.messages.last {
                                proxy.scrollTo(last.id,
                                               anchor: .bottom)
                            }
                        }
                        .buttonStyle(.borderedProminent)
                        .padding(8)
                    }
                    }
                }
                Divider()
                Text("發言草稿（不自動送出）").font(.headline)
                HStack {
                    Picker("語氣", selection: $draftToneIdx) {
                        Text("禮貌").tag(0)
                        Text("口語").tag(1)
                        Text("粉絲聊天").tag(2)
                    }
                    .pickerStyle(.segmented).fixedSize()
                    LanguagePicker(title: "送出語言",
                                   code: $settings.chatSendLang)
                }
                TextField("輸入想說的話（中文）", text: $draftText)
                    .textFieldStyle(.roundedBorder)
                HStack {
                    Button("翻譯草稿") { translateDraft() }
                    if !draftResult.isEmpty {
                        Button("複製譯文") {
                            NSPasteboard.general.clearContents()
                            NSPasteboard.general.setString(
                                draftResult, forType: .string)
                            sendResult = "已複製譯文，可貼到"
                                + "官方聊天室（免登入）。"
                        }
                    }
                }
                // 登入發言入口（v0.1.6 盤點修正：先前送出
                // 函式存在但介面無入口、精靈無入口）。
                HStack(spacing: 8) {
                    Button("登入發言送出") { sendDraft() }
                    Button("複製並開啟官方頁面") {
                        copyAndOpenOfficial()
                    }
                    Button("設定登入發言") {
                        showLoginWizard =
                            platformLabel == "Twitch"
                            ? "twitch" : "google"
                    }
                }
                Text(loginSendHint).font(.caption)
                    .foregroundColor(.secondary)
                    .fixedSize(horizontal: false,
                               vertical: true)
                if !sendResult.isEmpty {
                    Text(sendResult).font(.footnote)
                        .fixedSize(horizontal: false,
                                   vertical: true)
                }
                if !draftResult.isEmpty {
                    Text(draftResult).textSelection(.enabled)
                }
                }
            }
            .padding(14)
            .frame(minWidth: 300, maxWidth: 400)
        }
        .onAppear {
            flipApplied = true
            overlayPanel.onFlip = {
                settings.cycleFlipMode()
                flipApplied = true
                overlayPanel.applyFlip(settings.flipMode)
            }
            bridge.onLoginRedirect = {
                biliBlocked = true
                statusText = BilibiliCore.loginRedirectPrompt
            }
            systemAudio.onFinalLine = { line, context, _ in
                subtitleOriginal = line
                subtitleSeq += 1
                let seq = subtitleSeq
                Task {
                    let service = TranslationService(settings: settings)
                    let out = try? await service.translate(
                        line, purpose: .subtitle, context: context)
                    // 舊句譯文晚回來不覆蓋新句（延遲感來源）。
                    guard seq == subtitleSeq else { return }
                    subtitleLine = out ?? line
                    if overlayPanelOn {
                        overlayPanel.show(
                            original: subtitleOriginal,
                            translated: subtitleLine,
                            flip: effectiveFlip)
                    }
                }
            }
        }
        .task { await playerTimeLoop() }
        .onDisappear {
            chat.stop()
            comments.stop()
            overlayPanel.hide()
            overlayPanelOn = false
            flipApplied = false  // 退出還原，方向仍記住
        }
        .sheet(isPresented: $showPlaybackSettings) {
            playbackSettingsPanel
        }
        .sheet(item: Binding(
            get: { showLoginWizard.map {
                LoginWizardItem(id: $0) } },
            set: { showLoginWizard = $0?.id })) { item in
            LoginWizardView(platform: item.id)
                .environmentObject(settings)
                .environmentObject(auth)
                .frame(width: 560, height: 640)
        }
    }


    // ---------- 播放設定面板（v0.1.7，鏡像 iOS v0.4.6） ----------
    // 集中速度／音量／我方字幕／官方 CC 引導／畫質／全螢幕／
    // 翻面／浮動視窗。能控制才給控制：YouTube 嵌入送 IFrame
    // 指令；Twitch／Bilibili 明示不支援程式控制。
    private var officialPlaybackURL: URL? {
        if let id = loadedYtId {
            return URL(string: "https://www.youtube.com/watch?v=" + id)
        }
        if let ch = loadedTwitchChannel {
            return URL(string: "https://www.twitch.tv/" + ch)
        }
        if let biliOpenURL {
            return URL(string: biliOpenURL)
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
        VStack(alignment: .leading, spacing: 0) {
            HStack {
                Text("播放設定").font(.headline)
                Spacer()
                Button("完成") { showPlaybackSettings = false }
                    .keyboardShortcut(.defaultAction)
            }
            .padding(12)
            Form {
                Section("字幕") {
                    Toggle("我方翻譯字幕（字幕：開/關）",
                           isOn: $settings.subtitleVisible)
                    BoundaryNote(text: "官方 CC 請在播放器控制列開關，App 無法代切。")
                    if let url = officialPlaybackURL {
                        Button("開啟官方頁面（調 CC／畫質）") {
                            NSWorkspace.shared.open(url)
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
                                    "已送出；不支援時可能不生效。"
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
                        BoundaryNote(text: "此平台請用播放器自己的控制列調速度／音量。")
                    } else {
                        BoundaryNote(text: "先載入影片。")
                    }
                }
                Section("畫質") {
                    if !playbackQualityText.isEmpty {
                        Text("目前畫質（播放器回報）：\(playbackQualityText)")
                    } else {
                        Text("目前畫質：播放器未回報。")
                            .foregroundColor(.secondary)
                    }
                    BoundaryNote(text: "畫質變差多半是自動依網速降檔；程式無法鎖定畫質，可點齒輪手動選或開官方頁面。")
                    if let url = officialPlaybackURL {
                        Button("開啟官方頁面調畫質") {
                            NSWorkspace.shared.open(url)
                        }
                    }
                }
                Section("畫面") {
                    HStack(spacing: 10) {
                        Button("視窗全螢幕") {
                            showPlaybackSettings = false
                            NSApp.keyWindow?.toggleFullScreen(nil)
                        }
                        Button("翻面：\(effectiveFlip.label)") {
                            settings.cycleFlipMode()
                            flipApplied = true
                            if overlayPanelOn {
                                overlayPanel.applyFlip(
                                    settings.flipMode)
                            }
                        }
                        Button(overlayPanelOn
                               ? "關閉字幕浮動視窗"
                               : "字幕浮動視窗") {
                            overlayPanelOn.toggle()
                            if overlayPanelOn {
                                overlayPanel.show(
                                    original: subtitleOriginal,
                                    translated: subtitleLine,
                                    flip: effectiveFlip)
                            } else {
                                overlayPanel.hide()
                            }
                        }
                    }
                    BoundaryNote(text: "播放器全螢幕疊不了字幕，請用字幕浮動視窗。")
                }
            }
            .formStyle(.grouped)
        }
        .frame(width: 540, height: 660)
    }

    // 每秒讀播放器進度供聊天重播跟隨／seek 對齊（先前 macOS
    // 有進度橋與連線層支援，卻沒有任何地方呼叫，介面跟隨失效）。
    private func playerTimeLoop() async {
        while !Task.isCancelled {
            try? await Task.sleep(nanoseconds: 1_000_000_000)
            guard chat.kind == .replay, loadedYtId != nil else {
                continue
            }
            chat.updatePlayerTime(
                seconds: await bridge.currentTimeSeconds())
        }
    }

    private func refreshBiliEmbed() {
        guard platformLabel == "Bilibili", !biliBlocked else { return }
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
        statusText = "已切換到 P\(page.page)"
            + (page.part.isEmpty ? "" : " \(page.part)")
            + "（官方外鏈播放器）。"
    }

    private func selectBiliEpisode(_ ep: BilibiliCore.BiliEpisode) {
        biliEpId = ep.epId
        biliBvid = ep.bvid.isEmpty ? nil : ep.bvid
        biliAid = ep.aid > 0 ? ep.aid : nil
        if let aid = biliAid {
            comments.startBilibili(aid: aid)
        } else {
            comments.startNotApplicable(
                "此集查不到 aid，留言暫時讀不到；播放與"
                + "字幕不受影響。")
        }
        biliCid = ep.cid > 0 ? ep.cid : nil
        biliPage = 1
        biliTitle = ep.title
        biliBlocked = biliBvid == nil && biliAid == nil
        if biliBlocked {
            embed = nil
            if systemAudio.isRunning { systemAudio.stop() }
            statusText = "此集無法嵌入，請按「在 Bilibili 開啟」觀看（不繞過）。"
            return
        }
        refreshBiliEmbed()
        statusText = "已載入番劇 \(ep.title)。"
    }

    private func speechLocale(_ code: String) -> String {
        switch code {
        case "ja": return "ja-JP"
        case "ko": return "ko-KR"
        case "en": return "en-US"
        case "zh-TW": return "zh-TW"
        case "zh-CN": return "zh-CN"
        default: return code
        }
    }

    private struct LoginWizardItem: Identifiable {
        var id: String
    }
    private var loginSendHint: String {
        switch platformLabel {
        case "YouTube":
            return ChatAuthCore.loginEntryState(
                platform: "google",
                clientId: settings.googleClientId,
                loggedIn: auth.isLoggedIn("google")).nextStep
        case "Twitch":
            return ChatAuthCore.loginEntryState(
                platform: "twitch",
                clientId: settings.twitchClientId,
                loggedIn: auth.isLoggedIn("twitch")).nextStep
        case "Bilibili":
            return "Bilibili 發言請複製到官方頁面送出，App 不自動送出。"
        default:
            return "載入直播後可登入發言，或免登入複製貼上。"
        }
    }
    private func sendDraft() {
        let text = draftResult.isEmpty ? draftText : draftResult
        guard !text.trimmingCharacters(
            in: .whitespaces).isEmpty else {
            sendResult = "先輸入並翻譯草稿，再按登入發言送出。"
            return
        }
        switch platformLabel {
        case "YouTube":
            guard let id = loadedYtId else {
                sendResult = "尚未載入 YouTube 直播，無法送出。"
                return
            }
            if let problem = ChatAuthCore.clientIdProblem(
                platform: "google",
                clientId: settings.googleClientId) {
                sendResult = problem
                showLoginWizard = "google"
                return
            }
            sendResult = "送出中（YouTube）…"
            Task {
                sendResult = await auth.sendYouTube(
                    videoId: id, text: text)
            }
        case "Twitch":
            guard let channel = loadedTwitchChannel else {
                sendResult = "尚未載入 Twitch 直播，無法送出。"
                return
            }
            if let problem = ChatAuthCore.clientIdProblem(
                platform: "twitch",
                clientId: settings.twitchClientId) {
                sendResult = problem
                showLoginWizard = "twitch"
                return
            }
            sendResult = "送出中（Twitch）…"
            Task {
                sendResult = await auth.sendTwitch(
                    channel: channel, text: text)
            }
        case "Bilibili":
            sendResult = "已複製譯文，請到官方頁面貼上發言。"
            copyAndOpenOfficial()
        default:
            sendResult = "先載入 YouTube／Twitch 直播，"
                + "或按「設定登入發言」先完成引導。"
            showLoginWizard = "google"
        }
    }
    private func copyAndOpenOfficial() {
        let text = draftResult.isEmpty ? draftText : draftResult
        if !text.isEmpty {
            NSPasteboard.general.clearContents()
            NSPasteboard.general.setString(text, forType: .string)
        }
        let urlString: String?
        if let id = loadedYtId {
            urlString = "https://www.youtube.com/watch?v=\(id)"
        } else if let channel = loadedTwitchChannel {
            urlString = "https://www.twitch.tv/\(channel)"
        } else {
            urlString = biliOpenURL
        }
        if let urlString, let url = URL(string: urlString) {
            NSWorkspace.shared.open(url)
            sendResult = "已複製譯文並開啟官方頁面，貼到"
                + "聊天室即可（免登入）。"
        } else {
            sendResult = "已複製譯文；先載入影片後再開啟"
                + "官方頁面貼上。"
        }
    }

    private func translateDraft() {
        let tones: [BilibiliCore.DraftTone] = [.polite, .casual, .fan]
        let tone = tones[min(max(draftToneIdx, 0), 2)]
        Task {
            let service = TranslationService(settings: settings)
            do {
                draftResult = try await service.translateDraft(
                    draftText, tone: tone,
                    targetLang: settings.chatSendLang)
            } catch {
                draftResult = "翻譯失敗：\(error.localizedDescription)"
            }
        }
    }

    private func loadLink(_ raw: String) {
        let text = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty else { return }
        if let bili = BilibiliCore.parseLink(text) {
            loadBilibili(bili)
            return
        }
        if let id = LiveChatCore.youtubeId(text) {
            platformLabel = "YouTube"
            loadedYtId = id
            loadedTwitchChannel = nil
            comments.startYouTube(videoId: id)
            biliBlocked = false; biliPages = []; biliEpisodes = []
            biliTitle = ""
            embed = embedHTML(youtubeId: id, twitchChannel: nil)
            statusText = "已載入 YouTube 官方嵌入播放器；聊天連接中…"
            chat.startYouTube(videoId: id)
            return
        }
        if let channel = LiveChatCore.twitchChannel(text) {
            platformLabel = "Twitch"
            loadedYtId = nil
            loadedTwitchChannel = channel
            comments.startNotApplicable(
                "Twitch 不適用影片留言。")
            biliBlocked = false; biliPages = []; biliEpisodes = []
            biliTitle = ""
            embed = embedHTML(youtubeId: nil, twitchChannel: channel)
            statusText = "已載入 Twitch 官方嵌入播放器；聊天連接中…"
            chat.startTwitch(channel: channel)
            return
        }
        statusText = "無法辨識連結：支援 YouTube／Twitch／Bilibili 影片、直播與分享文字。"
    }

    private func loadBilibili(_ link: BiliLink) {
        platformLabel = "Bilibili"
        loadedYtId = nil
        loadedTwitchChannel = nil
        biliBlocked = false; biliPages = []; biliEpisodes = []
        biliBvid = nil; biliAid = nil; biliCid = nil
        biliPage = 1; biliEpId = nil; biliTitle = ""
        biliLoadToken += 1
        let token = biliLoadToken
        biliOpenURL = link.isLive ? nil : link.canonicalURL
        switch link {
        case .live(let roomId):
            comments.startNotApplicable(
                "Bilibili 直播不適用影片留言。")
            embed = embedHTML(youtubeId: nil, twitchChannel: nil,
                              biliSrc: BilibiliCore.liveEmbedURL(roomId: roomId))
            statusText = "已載入 Bilibili 官方直播嵌入；彈幕唯讀連接中…"
            chat.startBilibili(roomId: roomId)
        case .video(let bvid, let aid, let page):
            // 播放前先查公開 view API 狀態（刪除／禁止轉載／地區／
            // 登入等不載官方錯誤頁），確認可播才以 aid＋bvid＋
            // 該分 P cid＋page 嵌入。
            embed = nil
            chat.stop()
            statusText = "檢查 Bilibili 影片狀態中（免登入公開資訊）…"
            Task {
                do {
                    let (info, verdict) = try await BilibiliService
                        .shared.videoPlayback(
                            bvid: bvid, aid: aid, requestedPage: page)
                    guard token == biliLoadToken else { return }
                    biliPages = info?.pages ?? []
                    biliTitle = info?.title ?? ""
                    biliBvid = info?.bvid.isEmpty == false
                        ? info?.bvid : bvid
                    biliAid = (info?.aid ?? 0) > 0 ? info?.aid : aid
                    biliCid = verdict.selectedCid
                    biliPage = verdict.selectedPage
                    biliBlocked = !verdict.canEmbed
                    if let aid = biliAid {
                        comments.startBilibili(aid: aid)
                    } else {
                        comments.startNotApplicable(
                            "查不到此影片 aid，留言暫時讀不到；"
                            + "播放與字幕不受影響。")
                    }
                    if verdict.canEmbed {
                        embed = embedHTML(
                            youtubeId: nil, twitchChannel: nil,
                            biliSrc: BilibiliCore.embedURL(
                                bvid: info?.bvid.isEmpty == false
                                    ? info?.bvid : bvid,
                                aid: (info?.aid ?? 0) > 0
                                    ? info?.aid : aid,
                                cid: verdict.selectedCid,
                                page: verdict.selectedPage,
                                danmaku: settings.biliDanmaku))
                        statusText = "已載入 Bilibili 官方外鏈播放器"
                            + (info.map { "《\($0.title)》" } ?? "")
                            + "。官方字幕軌匿名多半需主站登入；"
                            + "無字幕請啟動系統音訊字幕。"
                            + (verdict.message.isEmpty
                               ? "" : " " + verdict.message)
                    } else {
                        embed = nil
                        if systemAudio.isRunning { systemAudio.stop() }
                        subtitleLine = ""; subtitleOriginal = ""
                        statusText = verdict.message
                    }
                } catch {
                    guard token == biliLoadToken else { return }
                    if let aid {
                        biliAid = aid
                        comments.startBilibili(aid: aid)
                    }
                    embed = embedHTML(
                        youtubeId: nil, twitchChannel: nil,
                        biliSrc: BilibiliCore.embedURL(
                            bvid: bvid, aid: aid, cid: nil, page: page,
                            danmaku: settings.biliDanmaku))
                    statusText = "影片狀態檢查未完成："
                        + "\(error.localizedDescription)"
                        + "仍嘗試播放；錯誤時按「在 Bilibili 開啟」。"
                }
            }
        case .episode, .season:
            embed = nil
            statusText = "番劇連結：解析集數中…"
            Task {
                let service = BilibiliService.shared
                do {
                    let info: BilibiliCore.BiliSeasonInfo
                    var wantedEp: Int64? = nil
                    if case .episode(let id) = link {
                        wantedEp = id
                        info = try await service.seasonInfo(
                            seasonId: nil, episodeId: id)
                    } else if case .season(let id) = link {
                        info = try await service.seasonInfo(
                            seasonId: id, episodeId: nil)
                    } else { return }
                    guard token == biliLoadToken else { return }
                    biliEpisodes = info.episodes
                    // ep 連結要播指定集，不可誤播第一集；其後可用
                    // 上方選集選單換集（先前 macOS 無選集選單）。
                    let ep = info.episodes.first {
                        $0.epId == wantedEp
                    } ?? info.episodes.first
                    if let ep = ep {
                        selectBiliEpisode(ep)
                        if !info.title.isEmpty {
                            biliTitle = "\(info.title)・\(ep.title)"
                        }
                        if !biliBlocked {
                            statusText = "已載入番劇《\(info.title)》\(ep.title)。"
                                + (info.restrictionNote.map { " " + $0 }
                                   ?? "")
                        }
                    } else {
                        embed = nil
                        biliBlocked = true
                        if systemAudio.isRunning { systemAudio.stop() }
                        statusText = "番劇無法嵌入（不繞過），請按「在 Bilibili 開啟」。"
                    }
                } catch {
                    guard token == biliLoadToken else { return }
                    embed = nil
                    biliBlocked = true
                    statusText = "番劇解析失敗："
                        + "\(error.localizedDescription)"
                        + "下一步：按「在 Bilibili 開啟」確認地區／"
                        + "會員／付費狀態。"
                }
            }
        case .shortLink(let url):
            statusText = "解析 b23.tv 短連結中…"
            Task {
                do {
                    let resolved = try await BilibiliService.shared
                        .resolveShortLink(url)
                    guard token == biliLoadToken else { return }
                    linkText = resolved
                    loadLink(resolved)
                } catch {
                    statusText = "短連結解析失敗：\(error.localizedDescription)"
                }
            }
        }
    }
}

// ---------- 字幕浮動視窗（全螢幕疊加替代路） ----------
// 播放器自己的全螢幕由系統接管、App 疊不了字幕；浮動面板
// 永遠置頂且可出現在全螢幕 Space 上（fullScreenAuxiliary），
// 使用者把播放器全螢幕時仍看得到翻譯字幕。面板不搶焦點、
// 可拖動；關閉即隱藏，不留常駐視窗。
@MainActor
final class SubtitleOverlayPanel {
    private var panel: NSPanel?
    private let label = NSTextField(wrappingLabelWithString: "")
    private let flipButton = NSButton(
        title: "翻面：正常", target: nil, action: nil)
    var onFlip: (() -> Void)?
    private var flipMode: DisplayFlipMode = .normal

    func applyFlip(_ mode: DisplayFlipMode) {
        flipMode = mode
        flipButton.title = "翻面：" + mode.label
        label.wantsLayer = true
        guard let layer = label.layer else { return }
        layer.anchorPoint = CGPoint(x: 0.5, y: 0.5)
        switch mode {
        case .normal:
            layer.transform = CATransform3DIdentity
        case .rotate180:
            layer.transform = CATransform3DMakeRotation(
                .pi, 0, 0, 1)
        case .mirrorHorizontal:
            layer.transform = CATransform3DMakeScale(-1, 1, 1)
        }
    }
    @objc private func flipTapped() { onFlip?() }

    func show(original: String, translated: String,
              flip: DisplayFlipMode = .normal) {
        let text = [original, translated]
            .filter { !$0.isEmpty }.joined(separator: "\n")
        label.stringValue = text.isEmpty
            ? "（等待字幕…系統音訊字幕啟動後顯示在這裡）" : text
        if panel == nil {
            let p = NSPanel(
                contentRect: NSRect(x: 0, y: 0, width: 640, height: 124),
                styleMask: [.titled, .closable, .resizable,
                            .nonactivatingPanel],
                backing: .buffered, defer: false)
            p.title = "愛翻譯字幕"
            p.level = .floating
            p.collectionBehavior = [.canJoinAllSpaces,
                                    .fullScreenAuxiliary]
            p.isReleasedWhenClosed = false
            p.hidesOnDeactivate = false
            label.font = .boldSystemFont(ofSize: 20)
            label.textColor = .white
            label.alignment = .center
            label.maximumNumberOfLines = 3
            let bg = NSView()
            bg.wantsLayer = true
            bg.layer?.backgroundColor =
                NSColor.black.withAlphaComponent(0.72).cgColor
            label.translatesAutoresizingMaskIntoConstraints = false
            bg.addSubview(label)
            // 翻面按鈕（v0.1.6）：只翻字幕文字、按鈕保持
            // 可讀可按；方向與播放器共用同一設定並記住。
            flipButton.target = self
            flipButton.action = #selector(flipTapped)
            flipButton.bezelStyle = .rounded
            flipButton.translatesAutoresizingMaskIntoConstraints
                = false
            bg.addSubview(flipButton)
            NSLayoutConstraint.activate([
                label.leadingAnchor.constraint(
                    equalTo: bg.leadingAnchor, constant: 14),
                label.trailingAnchor.constraint(
                    equalTo: bg.trailingAnchor, constant: -14),
                label.topAnchor.constraint(
                    equalTo: bg.topAnchor, constant: 10),
                flipButton.topAnchor.constraint(
                    equalTo: label.bottomAnchor, constant: 6),
                flipButton.trailingAnchor.constraint(
                    equalTo: bg.trailingAnchor, constant: -10),
                flipButton.bottomAnchor.constraint(
                    equalTo: bg.bottomAnchor, constant: -8),
            ])
            p.contentView = bg
            if let screen = NSScreen.main {
                let f = screen.visibleFrame
                // 預設位置上移（v0.1.7）：避開底部 Dock／
                // 播放器控制列，仍可拖動到想要的位置。
                p.setFrameOrigin(NSPoint(
                    x: f.midX - 320, y: f.minY + 140))
            }
            panel = p
        }
        applyFlip(flip)
        panel?.orderFrontRegardless()
    }

    func hide() {
        // 退出還原：關閉浮動視窗時字幕方向回正常，
        // 記住的方向下次開啟自動套用。
        applyFlip(.normal)
        panel?.orderOut(nil)
    }
}

// ---------- 搜尋（YouTube／Twitch／Bilibili） ----------

struct SearchSection: View {
    @EnvironmentObject var settings: SettingsStore
    @EnvironmentObject var auth: ChatAuthService
    let onPick: (String) -> Void
    @State private var keyword: String = ""
    @State private var results: [SearchResultItem] = []
    @State private var translatedTitles: [String: String] = [:]
    @State private var showOriginal: Bool = false
    @State private var statusText: String = ""
    @State private var page: Int = 1
    @State private var continuation: String? = nil
    @State private var ytState: (key: String, version: String,
                                 usingDataApi: Bool) = ("", "", false)
    @State private var searching: Bool = false

    var body: some View {
        DisclosureGroup("搜尋影片／直播", isExpanded: Binding(
            get: { !settings.searchCollapsed },
            set: { settings.searchCollapsed = !$0 })) {
            VStack(alignment: .leading, spacing: 8) {
                HStack {
                    Picker("平台", selection: $settings.searchPlatformIdx) {
                        Text("YouTube").tag(0)
                        Text("Twitch").tag(1)
                        Text("Bilibili").tag(2)
                    }
                    .pickerStyle(.segmented).fixedSize()
                    if settings.searchPlatformIdx == 2 {
                        Picker("類型", selection: $settings.biliSearchTypeIdx) {
                            Text("影片").tag(0)
                            Text("直播").tag(1)
                            Text("番劇").tag(2)
                        }
                        .pickerStyle(.segmented).fixedSize()
                    } else {
                        Toggle("只看直播", isOn: $settings.searchLiveOnly)
                            .toggleStyle(.checkbox)
                    }
                    Picker("排序", selection: $settings.searchSortIdx) {
                        Text("相關").tag(0)
                        Text("熱門").tag(1)
                        Text("最新").tag(2)
                    }
                    .pickerStyle(.menu).fixedSize()
                }
                HStack {
                    TextField("關鍵字", text: $keyword)
                        .textFieldStyle(.roundedBorder)
                        .onSubmit { search(reset: true) }
                    Button(searching ? "搜尋中…" : "搜尋") {
                        search(reset: true)
                    }
                    .disabled(searching || keyword.isEmpty)
                    Menu("關鍵字翻譯後搜尋") {
                        Button("翻成簡體中文") { translateKeyword("zh-CN") }
                        Button("翻成日文") { translateKeyword("ja") }
                        Button("翻成英文") { translateKeyword("en") }
                    }
                    .fixedSize()
                    if continuation != nil || page > 1 {
                        Button("下一頁") { search(reset: false) }
                    }
                    Toggle("顯示原文標題", isOn: $showOriginal)
                        .toggleStyle(.checkbox)
                }
                if !settings.searchHistory.isEmpty {
                    HStack {
                        Text("歷史：").font(.footnote)
                        ForEach(settings.searchHistory.prefix(6), id: \.self) { h in
                            Button(h) { keyword = h; search(reset: true) }
                                .buttonStyle(.link).font(.footnote)
                        }
                    }
                }
                if !statusText.isEmpty {
                    Text(statusText).font(.footnote)
                        .foregroundColor(.secondary)
                }
                ForEach(results) { item in
                    Button {
                        settings.searchCollapsed = true
                        onPick(item.url)
                    } label: {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(showOriginal
                                 ? item.title
                                 : (translatedTitles[item.id] ?? item.title))
                                .lineLimit(2)
                            Text("\(item.channel)　\(item.meta)")
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .buttonStyle(.plain)
                    Divider()
                }
            }
            .padding(.top, 6)
        }
    }

    private func translateKeyword(_ lang: String) {
        Task {
            let service = TranslationService(settings: settings)
            if let out = try? await service.translate(
                keyword, targetLang: lang, purpose: .chat) {
                keyword = out
                statusText = "關鍵字已翻成\(languageName(lang))，可修改後再搜尋。"
            } else {
                statusText = "關鍵字翻譯失敗（需先啟用翻譯後端或 Index 範本），保留原關鍵字。"
            }
        }
    }

    private func search(reset: Bool) {
        let kw = keyword.trimmingCharacters(in: .whitespaces)
        guard !kw.isEmpty else { return }
        if reset { page = 1; continuation = nil }
        searching = true
        statusText = "搜尋中…"
        Task {
            do {
                let found: SearchPage
                let source: String
                switch settings.searchPlatformIdx {
                case 1:
                    let r = try await SearchService(
                        settings: settings, auth: auth).searchTwitch(
                        keyword: kw, liveOnly: settings.searchLiveOnly,
                        cursor: reset ? nil : continuation)
                    found = r.page; source = r.source
                    continuation = r.page.continuation
                case 2:
                    let r = try await BilibiliService.shared.search(
                        keyword: kw, typeIdx: settings.biliSearchTypeIdx,
                        sortIdx: settings.searchSortIdx, page: page)
                    found = r.page; source = r.source
                    page += 1
                    continuation = page <= r.numPages ? "next" : nil
                default:
                    var state = ytState
                    let r = try await SearchService(
                        settings: settings, auth: auth).searchYouTube(
                        keyword: kw, liveOnly: settings.searchLiveOnly,
                        sortIdx: settings.searchSortIdx,
                        continuation: reset ? nil : continuation,
                        state: &state)
                    ytState = state
                    found = r.page; source = r.source
                    continuation = r.page.continuation
                }
                results = reset ? found.results
                    : results + found.results
                statusText = found.results.isEmpty
                    ? "沒有結果（\(source)）。Bilibili 番劇可能有地區限制；可改關鍵字或到平台搜尋頁。"
                    : "來源：\(source)，共 \(results.count) 筆，點結果播放。"
                if !settings.searchHistory.contains(kw) {
                    settings.searchHistory = [kw]
                        + settings.searchHistory.prefix(9)
                }
                translateTitles(found.results)
            } catch {
                statusText = "搜尋失敗：\(error.localizedDescription)（不顯示假結果，可改用貼連結）"
            }
            searching = false
        }
    }

    // 搜尋結果翻譯：批次＋快取，失敗保留原文。
    private func translateTitles(_ items: [SearchResultItem]) {
        guard settings.hasBackend else { return }
        let pending = items.filter { translatedTitles[$0.id] == nil }
        guard !pending.isEmpty else { return }
        Task {
            let service = TranslationService(settings: settings)
            let lines = pending.map {
                $0.desc.isEmpty ? $0.title
                    : $0.title + "｜" + $0.channel
            }
            let out = await service.translateBatch(lines)
            for (item, text) in zip(pending, out) {
                translatedTitles[item.id] = text
            }
        }
    }
}

// ---------- 2. 對話翻譯 ----------

struct ConversationView: View {
    @EnvironmentObject var settings: SettingsStore
    @StateObject private var recognizer = SpeechRecognizer()
    @State private var langA: String = "zh-TW"
    @State private var langB: String = "ja"
    @State private var speakingA: Bool = true
    @State private var translated: String = ""
    @State private var history: [String] = []
    private let synthesizer = AVSpeechSynthesizer()

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("對話翻譯").font(.title2.bold())
            HStack(spacing: 16) {
                LanguagePicker(title: "語言 A", code: $langA)
                Button("⇄") { swap(&langA, &langB) }
                LanguagePicker(title: "語言 B", code: $langB)
                Picker("說話者", selection: $speakingA) {
                    Text("A 說").tag(true)
                    Text("B 說").tag(false)
                }
                .pickerStyle(.segmented).fixedSize()
            }
            if recognizer.isRecording {
                Button("停止並翻譯") { stopAndTranslate() }
            } else {
                Button("開始說話（麥克風）") {
                    recognizer.start(localeCode: speakingA ? langA : langB)
                }
            }
            if let err = recognizer.errorMessage {
                Text(err).foregroundColor(.red)
            }
            GroupBox("辨識原文") {
                Text(recognizer.transcript.isEmpty
                     ? "（尚未辨識）" : recognizer.transcript)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .textSelection(.enabled)
            }
            GroupBox("譯文") {
                VStack(alignment: .leading, spacing: 8) {
                    Text(translated.isEmpty ? "（尚無譯文）" : translated)
                        .font(.title3)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .textSelection(.enabled)
                    Button("朗讀譯文") { speak(translated) }
                        .disabled(translated.isEmpty)
                }
            }
            if !history.isEmpty {
                Text("紀錄").font(.headline)
                List(history, id: \.self) { Text($0) }
            }
            BoundaryNote(text: "麥克風辨識後翻譯；未設定翻譯引擎只顯示原文。")
            Spacer()
        }
        .padding(18)
    }

    private func stopAndTranslate() {
        recognizer.stop()
        let text = recognizer.transcript
        guard !text.isEmpty else { return }
        let target = speakingA ? langB : langA
        Task {
            let service = TranslationService(settings: settings)
            if let out = try? await service.translate(
                text, targetLang: target, purpose: .chat) {
                translated = out
                history.insert("\(text) → \(out)", at: 0)
            } else {
                translated = "（未設定翻譯後端，只顯示原文）"
            }
        }
    }

    private func speak(_ text: String) {
        let utterance = AVSpeechUtterance(string: text)
        utterance.voice = AVSpeechSynthesisVoice(
            language: speakingA ? langB : langA)
        synthesizer.speak(utterance)
    }
}

// ---------- 3. 語音翻譯 ----------

struct VoiceView: View {
    @EnvironmentObject var settings: SettingsStore
    @StateObject private var recognizer = SpeechRecognizer()
    @State private var sourceLang: String = "ja"
    @State private var translated: String = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("語音翻譯").font(.title2.bold())
            HStack(spacing: 16) {
                LanguagePicker(title: "來源語言", code: $sourceLang)
                LanguagePicker(title: "目標語言",
                               code: $settings.targetLang)
            }
            if recognizer.isRecording {
                Button("停止並翻譯") {
                    recognizer.stop()
                    translate(recognizer.transcript)
                }
            } else {
                Button("開始說話（麥克風）") {
                    recognizer.start(localeCode: sourceLang)
                }
            }
            if let err = recognizer.errorMessage {
                Text(err).foregroundColor(.red)
            }
            Text(recognizer.transcript.isEmpty
                 ? "（辨識原文會顯示在這裡）" : recognizer.transcript)
                .font(.title3).textSelection(.enabled)
            Divider()
            Text(translated.isEmpty ? "（譯文）" : translated)
                .font(.title2.bold()).textSelection(.enabled)
            BoundaryNote(text: "影片請用影片頁的系統音訊字幕，不要用麥克風收喇叭聲。")
            Spacer()
        }
        .padding(18)
    }

    private func translate(_ text: String) {
        guard !text.isEmpty else { return }
        Task {
            let service = TranslationService(settings: settings)
            translated = (try? await service.translate(
                text, purpose: .chat))
                ?? "（未設定翻譯後端，只顯示原文）"
        }
    }
}

// ---------- 4. 畫面／截圖／文字 ----------

struct TextImageView: View {
    @EnvironmentObject var settings: SettingsStore
    @State private var inputText: String = ""
    @State private var resultText: String = ""
    @State private var statusText: String = ""
    @State private var image: NSImage? = nil

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                Text("畫面・截圖・文字翻譯").font(.title2.bold())
                BoundaryNote(text: PipelineCopy.ocrNote)
                HStack {
                    Button("選擇圖片…") { pickImage() }
                    Button("擷取全螢幕截圖") { captureScreen() }
                    if image != nil {
                        Button("OCR 辨識並翻譯") { runOCR() }
                        if settings.backendType == .indexTranslate {
                            Button("Index 圖文直翻") { runIndexImage() }
                        }
                    }
                }
                if let note = TranslateTemplatesCore.visionGuardNote(
                    kind: settings.currentTemplateKind) {
                    BoundaryNote(text: note)
                }
                if let image {
                    Image(nsImage: image)
                        .resizable().scaledToFit()
                        .frame(maxHeight: 320)
                        .border(Color.secondary.opacity(0.4))
                }
                Text("或貼上文字：").font(.headline)
                TextEditor(text: $inputText)
                    .frame(minHeight: 110)
                    .border(Color.secondary.opacity(0.4))
                HStack {
                    LanguagePicker(title: "目標語言",
                                   code: $settings.targetLang)
                    Button("翻譯文字") { translateText(inputText) }
                    if !resultText.isEmpty {
                        Button("複製結果") {
                            NSPasteboard.general.clearContents()
                            NSPasteboard.general.setString(
                                resultText, forType: .string)
                        }
                    }
                }
                if !statusText.isEmpty {
                    Text(statusText).font(.footnote)
                        .foregroundColor(.secondary)
                }
                GroupBox("結果") {
                    Text(resultText.isEmpty ? "（尚無結果）" : resultText)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .textSelection(.enabled)
                }
            }
            .padding(18)
        }
    }

    private func pickImage() {
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [.image]
        panel.allowsMultipleSelection = false
        if panel.runModal() == .OK, let url = panel.url {
            image = NSImage(contentsOf: url)
            statusText = image == nil ? "圖片讀取失敗" : "已載入圖片，按「OCR 辨識並翻譯」。"
        }
    }

    private func captureScreen() {
        // 全螢幕擷取需「螢幕錄製」權限；被拒時回傳 nil，如實引導。
        guard let cg = CGDisplayCreateImage(CGMainDisplayID()) else {
            statusText = "截圖失敗：請在系統設定允許螢幕錄製，重開 App 再試。"
            return
        }
        image = NSImage(cgImage: cg,
                        size: NSSize(width: cg.width, height: cg.height))
        statusText = "已擷取全螢幕，按「OCR 辨識並翻譯」。"
    }

    private func runOCR() {
        guard let image,
              let cg = image.cgImage(forProposedRect: nil,
                                     context: nil, hints: nil)
        else { return }
        statusText = "Vision OCR 辨識中（本機）…"
        let request = VNRecognizeTextRequest { req, error in
            Task { @MainActor in
                if let error {
                    statusText = "OCR 失敗：\(error.localizedDescription)"
                    return
                }
                let lines = (req.results as? [VNRecognizedTextObservation] ?? [])
                    .compactMap { $0.topCandidates(1).first?.string }
                let text = lines.joined(separator: "\n")
                if text.isEmpty {
                    statusText = "沒有辨識到文字，換張清晰的圖再試。"
                    return
                }
                inputText = text
                statusText = "OCR 完成（\(lines.count) 行，Apple Vision 本機），翻譯中…"
                translateText(text)
            }
        }
        request.recognitionLevel = .accurate
        request.recognitionLanguages = ["zh-Hant", "zh-Hans", "ja-JP",
                                        "ko-KR", "en-US"]
        request.usesLanguageCorrection = true
        let handler = VNImageRequestHandler(cgImage: cg, options: [:])
        DispatchQueue.global(qos: .userInitiated).async {
            try? handler.perform([request])
        }
    }

    private func runIndexImage() {
        guard let image,
              let tiff = image.tiffRepresentation,
              let rep = NSBitmapImageRep(data: tiff),
              let jpeg = rep.representation(
                using: .jpeg, properties: [.compressionFactor: 0.85])
        else { return }
        statusText = "Index-Translate 圖文直翻中（圖片會送 Bilibili）…"
        Task {
            let service = TranslationService(settings: settings)
            do {
                resultText = try await service.translateImageIndex(
                    jpegData: jpeg)
                statusText = "完成（Index-Translate 圖文直翻）。"
            } catch {
                statusText = "圖文直翻失敗：\(error.localizedDescription)，可改用本機 OCR。"
            }
        }
    }

    private func translateText(_ text: String) {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return }
        Task {
            let service = TranslationService(settings: settings)
            if let out = try? await service.translate(
                trimmed, purpose: .subtitle) {
                resultText = out
                statusText = "翻譯完成（\(settings.backendDescription)）"
            } else {
                resultText = trimmed
                statusText = "未設定翻譯引擎，只顯示原文（到設定啟用）。"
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
    @EnvironmentObject var auth: ChatAuthService
    @State private var testResult: String = ""
    @State private var advancedExpanded: Bool = false
    @State private var fetchedModels: [String] = []

    var body: some View {
        Form {
            Section("① 語音轉文字（辨識）") {
                BoundaryNote(text: PipelineCopy.recognitionStep)
                SelfTestView()
            }
            Section("② 文字翻譯（翻譯後端）") {
                Text(appVersionText).font(.footnote)
                    .foregroundColor(.secondary)
                // 目前有效設定直接顯示（v0.1.5）
                Text(settings.effectiveEngineSummary)
                    .font(.subheadline).bold()
                    .fixedSize(horizontal: false, vertical: true)
                if !settings.lastSaveError.isEmpty {
                    Text("⚠️ " + settings.lastSaveError)
                        .font(.footnote).foregroundColor(.red)
                        .fixedSize(horizontal: false, vertical: true)
                }
                BoundaryNote(text: PipelineCopy.translationDownloadNote(settings.backendType))
                // B站 AI 翻譯卡片直接顯示、啟用/停用（非預設）
                VStack(alignment: .leading, spacing: 6) {
                    Text(BilibiliCore.indexTranslateTemplateName)
                        .font(.headline)
                    Text("免金鑰；文字／圖片會送 Bilibili，勿送敏感內容，失敗退回既有引擎。")
                        .font(.footnote).foregroundColor(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                    HStack {
                        if settings.backendType == .indexTranslate {
                            Text("狀態：已啟用").font(.footnote)
                                .foregroundColor(.green)
                            Button("停用") {
                                let ok = settings.disableIndexTemplate()
                                testResult = ok
                                    ? "已停用 B站 AI 翻譯。" + settings.effectiveEngineSummary
                                    : "停用失敗：" + settings.lastSaveError
                            }
                        } else {
                            Text("狀態：未啟用").font(.footnote)
                                .foregroundColor(.secondary)
                            Button("啟用 B站 AI 翻譯") {
                                let ok = settings.applyIndexTemplate()
                                testResult = ok
                                    ? "已啟用：" + settings.effectiveEngineSummary
                                    : "啟用失敗：" + settings.lastSaveError + "目前仍是舊引擎。"
                            }
                        }
                    }
                }
                .padding(10)
                .background(Color.accentColor.opacity(0.08))
                .cornerRadius(10)
                TranslateTemplateCard(status: $testResult)
                Picker("翻譯引擎", selection: Binding(
                    get: { settings.backendType },
                    set: { type in
                        let ok = settings.applyBackend(type)
                        testResult = ok
                            ? "已切換並保存：" + settings.effectiveEngineSummary
                            : "切換失敗：" + settings.lastSaveError
                    })) {
                    ForEach(BackendType.allCases, id: \.self) { type in
                        Text(type.label).tag(type)
                    }
                }
                // 供應商範本：套用後讀回驗證，失敗明示
                Menu("套用雲端供應商範本") {
                    ForEach(CloudProviderPreset.all) { preset in
                        Button("\(preset.name) — \(preset.note)") {
                            let ok = settings.applyProviderPreset(preset)
                            advancedExpanded = true
                            testResult = ok
                                ? "已套用 \(preset.name)；請再填模型名稱。"
                                : "範本套用失敗：" + settings.lastSaveError
                        }
                    }
                }
                // 進階收合：自訂端點／模型／金鑰
                DisclosureGroup("進階設定（自訂端點／模型／金鑰）",
                                isExpanded: $advancedExpanded) {
                    TextField("端點（OpenAI 相容）", text: $settings.endpoint)
                    TextField("雲端模型名稱", text: $settings.model)
                    SecureField("API 金鑰（存 Keychain）",
                                text: $settings.apiKey)
                    Text("金鑰狀態：" + maskedSecret(settings.apiKey))
                        .font(.footnote)
                    TextField("Windows 本地版區網位址", text: $settings.windowsURL)
                    SecureField("區網 token（存 Keychain）",
                                text: $settings.lanToken)
                    Text("區網 token 狀態：" + maskedSecret(settings.lanToken))
                        .font(.footnote)
                    if !fetchedModels.isEmpty {
                        Picker("從模型清單選模型", selection: $settings.model) {
                            ForEach(fetchedModels, id: \.self) { name in
                                Text(name).tag(name)
                            }
                        }
                    }
                }
                Text(settings.backendDescription).font(.footnote)
                    .foregroundColor(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
                // 連線分項測試：文字／模型清單／圖文分開
                HStack {
                    Button("測試文字翻譯") { testConnection() }
                    Button("測試模型清單") {
                        testResult = "模型清單測試中…"
                        Task {
                            let service = TranslationService(settings: settings)
                            testResult = await service.testModels()
                            fetchedModels = (try? await service.fetchModels()) ?? fetchedModels
                        }
                    }
                    if settings.backendType == .indexTranslate {
                        Button("測試圖文翻譯") {
                            testResult = "圖文測試中…"
                            Task {
                                let service = TranslationService(settings: settings)
                                testResult = await service.testIndexImage(
                                    jpegData: Self.testImageJPEG())
                            }
                        }
                    }
                }
                if !testResult.isEmpty {
                    Text(testResult).font(.footnote)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            Section("字幕與精修") {
                Toggle("顯示翻譯字幕", isOn: $settings.subtitleVisible)
                Toggle("雙軌精修（需啟用 Index／PLaMo／Hy-MT3 範本）",
                       isOn: $settings.refineEnabled)
                TextField("術語表（每行 原文=譯文）",
                          text: $settings.translationGlossary, axis: .vertical)
                    .lineLimit(3...6)
            }
            Section("搜尋與登入發言") {
                SecureField("YouTube Data API 金鑰（選填，Keychain）",
                            text: $settings.ytApiKey)
                LoginSectionView()
            }
            Section("關於") {
                Text(appVersionText + "：新增 PLaMo 3 Translate／Hy-MT3 範本與本地模型目錄。")
                BoundaryNote(text: "首次開啟請右鍵「打開」（ad-hoc 未公證）；系統音訊需螢幕錄製、語音需麥克風權限，更新後可能要重新授權。")
            }
        }
        .formStyle(.grouped)
        .padding(12)
    }

    private func testConnection() {
        testResult = "文字測試中…"
        Task {
            let service = TranslationService(settings: settings)
            testResult = await service.testText()
        }
    }

    // 圖文分項測試用內建小圖（文字會送 Bilibili，僅測試字樣）
    static func testImageJPEG() -> Data {
        let size = NSSize(width: 320, height: 120)
        let image = NSImage(size: size)
        image.lockFocus()
        NSColor.white.setFill()
        NSRect(origin: .zero, size: size).fill()
        let attrs: [NSAttributedString.Key: Any] = [
            .font: NSFont.systemFont(ofSize: 28),
            .foregroundColor: NSColor.black,
        ]
        ("こんにちは" as NSString).draw(
            at: NSPoint(x: 30, y: 45), withAttributes: attrs)
        image.unlockFocus()
        guard let tiff = image.tiffRepresentation,
              let rep = NSBitmapImageRep(data: tiff),
              let jpeg = rep.representation(
                using: .jpeg, properties: [:]) else { return Data() }
        return jpeg
    }
}
