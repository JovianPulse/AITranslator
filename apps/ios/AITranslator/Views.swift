import SwiftUI
import WebKit
import Vision
import PhotosUI
import UIKit

// 愛翻譯 iOS 原型 v0.3.0 — 繁體中文介面，四入口順序：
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
}

struct WebEmbedView: UIViewRepresentable {
    let html: String
    let bridge: PlayerBridge

    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        config.mediaTypesRequiringUserActionForPlayback = []
        let webView = WKWebView(frame: .zero, configuration: config)
        webView.scrollView.isScrollEnabled = false
        bridge.webView = webView
        return webView
    }

    func updateUIView(_ webView: WKWebView, context: Context) {
        bridge.webView = webView
        if context.coordinator.lastHTML != html {
            context.coordinator.lastHTML = html
            webView.loadHTMLString(html, baseURL: URL(string: "https://localhost/"))
        }
    }

    func makeCoordinator() -> Coordinator { Coordinator() }

    final class Coordinator {
        var lastHTML: String = ""
    }
}

func embedHTML(youtubeId: String?, twitchChannel: String?) -> String? {
    let src: String
    if let id = youtubeId {
        src = "https://www.youtube.com/embed/\(id)?playsinline=1&rel=0&enablejsapi=1"
    } else if let ch = twitchChannel {
        src = "https://player.twitch.tv/?channel=\(ch)&parent=localhost&muted=false"
    } else {
        return nil
    }
    // IFrame infoDelivery：訂閱播放狀態取得 currentTime（聊天重播跟隨用）
    let script = """
    window.__ailiveYt={state:-99,time:-1,dur:0};
    window.addEventListener('message',function(e){try{
    var d=typeof e.data==='string'?JSON.parse(e.data):e.data;
    if(d&&d.event==='infoDelivery'&&d.info){var y=window.__ailiveYt;
    if(typeof d.info.playerState==='number')y.state=d.info.playerState;
    if(typeof d.info.duration==='number')y.dur=d.info.duration;
    if(typeof d.info.currentTime==='number')y.time=d.info.currentTime;}}catch(err){}});
    setInterval(function(){var f=document.getElementById('yt');
    if(f&&f.contentWindow)f.contentWindow.postMessage(
    JSON.stringify({event:'listening',id:1}),'*');},2000);
    """
    return """
    <!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1">
    <style>html,body{margin:0;padding:0;background:#000;height:100%}iframe{border:0;width:100%;height:100%}</style>
    </head><body><iframe id="yt" src="\(src)" allowfullscreen allow="autoplay; encrypted-media; picture-in-picture"></iframe>
    <script>\(script)</script></body></html>
    """
}

struct VideoView: View {
    @EnvironmentObject var settings: SettingsStore
    @Environment(\.verticalSizeClass) var verticalSizeClass
    @StateObject private var chat = ChatViewModel()
    @StateObject private var auth: ChatAuthService
    @State private var link: String = ""
    @State private var embed: String?
    @State private var loadedYtId: String?
    @State private var loadedTwitchChannel: String?
    @State private var errorText: String?
    @State private var bridge = PlayerBridge()
    @State private var showWizard: String?
    // 搜尋
    @State private var searchKeyword: String = ""
    @State private var searchResults: [SearchResultItem] = []
    @State private var searchStatus: String =
        "免金鑰搜尋：輸入關鍵字按搜尋，點結果直接播放並連聊天。只看直播預設開。"
    @State private var searchContinuation: String?
    @State private var searchState: (key: String, version: String,
                                     usingDataApi: Bool) =
        ("", "2.20240101.00.00", false)
    @State private var searching: Bool = false
    // 發言
    @State private var composeText: String = ""
    @State private var composeStatus: String = ""
    @State private var composeBusy: Bool = false
    @State private var previewPair: (original: String, translated: String)?

    init(settings: SettingsStore) {
        _auth = StateObject(wrappedValue: ChatAuthService(settings: settings))
    }

    var body: some View {
        NavigationStack {
            GeometryReader { geo in
                if verticalSizeClass == .compact && embed != nil {
                    landscapeBody(geo: geo)
                } else {
                    portraitBody
                }
            }
            .navigationTitle("影片翻譯")
            .onAppear { chat.configure(settings: settings) }
            .task { await playerTimeLoop() }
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
                SystemAudioSection()
                BoundaryNote(text: "影片字幕來源：下方系統音訊（ReplayKit，需簽章真 iPhone，未驗證）、播放器內官方字幕（CC）、聊天翻譯、麥克風語音翻譯，或 Windows 本地版。「字幕：開/關」控制 App 翻譯字幕疊加與系統音訊譯文，隱藏時聊天不受影響；官方字幕 App 無法代切。會員限定／私人聊天讀不到，不繞 DRM、會員或地區限制。")
                    .frame(maxWidth: .infinity, alignment: .leading)
                if !settings.hasBackend {
                    Text(settings.backendDescription)
                        .font(.footnote).foregroundColor(.orange)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                chatPanel
                composeSection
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

    // 播放器正下方控制列（拇指可及、觸控≥44pt）：字幕開關與
    // 播放器左上按鈕同步，偏好記住；聊天疊加開關緊鄰。
    private var playerControls: some View {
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
            Spacer()
            Text(settings.subtitleVisible
                 ? "翻譯字幕顯示中" : "翻譯字幕已隱藏（聊天不受影響）")
                .font(.caption).foregroundColor(.secondary)
        }
    }

    // 橫向：左播放器＋聊天疊加、右聊天面板（不擋控制、字幕在播放器
    // 底部，疊加靠右上避開）。WKWebView 系統全螢幕（AVPlayer）無法疊加
    // App 介面，誠實標示：請橫向使用 App 內畫面看疊加。
    private func landscapeBody(geo: GeometryProxy) -> some View {
        HStack(spacing: 8) {
            VStack(spacing: 6) {
                playerArea
                playerControls
                BoundaryNote(text: "橫向 App 內畫面可切字幕開關；按播放器全螢幕（WKWebView 系統全螢幕）由 iOS 接管，App 無法疊加或切換，請退出全螢幕再切。")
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

    private var linkRow: some View {
        HStack {
            TextField("貼 YouTube／Twitch 直播連結", text: $link)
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
                BoundaryNote(text: "貼上公開直播連結後按「載入」，或用下方搜尋找直播：以官方嵌入播放器播放，並自動連公開聊天室翻譯（免登入、免金鑰）。已結束直播／首播存檔會自動載入聊天重播。")
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .frame(minHeight: 120)
            }
            // 翻譯字幕疊加：字幕開關關閉時隱藏，聊天面板不受影響。
            // 直向與橫向 App 內畫面都顯示；WKWebView 系統全螢幕
            // 由 iOS 接管，無法疊加（介面明講，不假裝可切）。
            if settings.subtitleVisible && settings.overlayEnabled
                && !chat.messages.isEmpty {
                overlayChat
            }
            // v0.2.1 字幕開關：播放器左上角明顯按鈕（觸控≥44pt）
            VStack {
                HStack {
                    Button(settings.subtitleToggleLabel) {
                        settings.subtitleVisible.toggle()
                    }
                    .font(.subheadline).bold()
                    .foregroundColor(.white)
                    .padding(.horizontal, 12)
                    .frame(minHeight: 44)
                    .background(Color.black.opacity(0.65))
                    .cornerRadius(10)
                    .accessibilityLabel(settings.subtitleVisible
                                        ? "隱藏翻譯字幕" : "顯示翻譯字幕")
                    Spacer()
                }
                Spacer()
            }
            .padding(8)
        }
    }

    // 全螢幕（橫向）半透明聊天疊加：最近 8 則、作者＋譯文（只看譯文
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

    // ---------- 免金鑰搜尋 ----------
    private var searchSection: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text("🔍 搜尋直播（免金鑰）").font(.headline)
                Spacer()
                Button(settings.searchCollapsed ? "展開" : "收合") {
                    settings.searchCollapsed.toggle()
                }
                .font(.subheadline)
                .frame(minWidth: 56, minHeight: 44)
            }
            if !settings.searchCollapsed {
                HStack {
                    TextField("輸入關鍵字，例：新聞直播、歌回、VALORANT",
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
                    }
                    .pickerStyle(.segmented)
                    .frame(maxWidth: 180)
                    Toggle("只看直播", isOn: $settings.searchLiveOnly)
                        .fixedSize()
                    Spacer()
                }
                HStack(spacing: 12) {
                    Picker("排序", selection: $settings.searchSortIdx) {
                        Text("排序：相關性").tag(0)
                        Text("排序：收看／觀看人數").tag(1)
                        Text("排序：最新（直播優先）").tag(2)
                    }
                    .pickerStyle(.menu)
                    Button("開平台搜尋") { openPlatformSearch() }
                    Spacer()
                }
                .font(.subheadline)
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
                Button("Twitch 官方登入搜尋（逐步引導 5 步）") {
                    showWizard = "twitch"
                }
                .frame(maxWidth: .infinity, minHeight: 44)
                ForEach(SearchCore.sortResults(searchResults,
                                               sortIdx: settings.searchSortIdx)) { r in
                    Button {
                        link = r.url
                        load(r.url)
                        searchStatus = "已載入：\(r.title)"
                    } label: {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(r.title).font(.subheadline).bold()
                                .lineLimit(2)
                                .frame(maxWidth: .infinity, alignment: .leading)
                            Text("\(r.meta.isEmpty ? "" : r.meta + "・")\(r.channel)（點按播放並連聊天）")
                                .font(.caption).foregroundColor(.secondary)
                                .frame(maxWidth: .infinity, alignment: .leading)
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
                BoundaryNote(text: "YouTube 免金鑰自寫 Innertube 解析。Twitch 兩層：未登入走免金鑰公開目錄（精確頻道／分類＋熱門與中／日／英／韓目錄首頁過濾，非全站搜尋、找不到不代表 Twitch 上沒有）；完成上方 Twitch 官方登入後，搜尋共用登入走官方完整搜尋（可分頁）。官方 API 金鑰備援在「設定」選填。")
            }
        }
        .padding(10)
        .background(Color.secondary.opacity(0.06))
        .cornerRadius(12)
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
        searchStatus = "搜尋中（\(twitch ? "Twitch" : "YouTube")\(liveOnly ? "・只看直播" : "")）：「\(kw)」…"
        let service = SearchService(settings: settings, auth: auth)
        Task {
            do {
                let result: (page: SearchPage, source: String)
                if twitch {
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
                        : "找到 \(searchResults.count) 個結果（\(result.source)），點結果直接播放並連聊天。"
                }
            } catch {
                await MainActor.run {
                    searching = false
                    searchContinuation = nil
                    let msg = (error as? LocalizedError)?.errorDescription
                        ?? error.localizedDescription
                    searchStatus = "搜尋失敗／被擋：\(msg)。這不代表沒有結果。下一步：按「開平台搜尋」，"
                        + (twitch
                            ? "或完成上方 Twitch 官方登入設定後用完整搜尋。"
                            : "或在「設定」填 YouTube Data API 金鑰備援後重搜。")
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
                Text(chat.kind == .replay
                     ? "時間軸密度 \(chat.msgsPerMinute) 則/分"
                     : "每分鐘 \(chat.msgsPerMinute) 則")
                    .font(.caption)
                if chat.droppedCount > 0 {
                    Text("熱門抽樣丟棄 \(chat.droppedCount) 則")
                        .font(.caption).foregroundColor(.orange)
                }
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
                Button("字體−") {
                    settings.chatFontSize = max(11, settings.chatFontSize - 1)
                }
                Button("字體＋") {
                    settings.chatFontSize = min(20, settings.chatFontSize + 1)
                }
                Button(panelHeightLabel) {
                    settings.chatPanelHeightIdx =
                        (settings.chatPanelHeightIdx + 1) % 3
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
                        }
                    }
                    .padding(.vertical, 4)
                }
                .simultaneousGesture(
                    DragGesture(minimumDistance: 12)
                        .onChanged { value in
                            // 手指往下拖＝往上看舊訊息，暫停自動跟隨
                            if value.translation.height > 30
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
            return "聊天重播載入中…若一直空白，按「重新連線」；也可切「全部載入瀏覽」先看已載入訊息。"
        case .live, .twitch:
            return "已連線，等待聊天訊息（暫無新訊息或聊天室很安靜；持續接收中）。"
        case .unknown:
            return "尚未連線：貼直播連結按「載入」，或用上方搜尋找直播，聊天會自動連上翻譯。"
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
                Text(translated)
                    .font(.system(size: settings.chatFontSize))
                    .foregroundColor(.accentColor)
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
            if chat.kind == .replay {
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
                    if !auth.isConfigured(platform) {
                        Button("進階：設定登入直接發言（\(platform == "google" ? "Google／YouTube" : "Twitch") 逐步引導）") {
                            showWizard = platform
                        }
                        .font(.caption)
                    } else if !auth.isLoggedIn(platform) {
                        Button("登入\(platform == "google" ? " Google／YouTube" : " Twitch") 發言（逐步引導）") {
                            showWizard = platform
                        }
                        .font(.caption)
                    } else {
                        Button("登入設定／測試連線（\(platform == "google" ? "Google" : "Twitch")）") {
                            showWizard = platform
                        }
                        .font(.caption)
                    }
                } else {
                    Button("進階：設定登入直接發言（Google／Twitch 逐步引導）") {
                        showWizard = "google"
                    }
                    .font(.caption)
                }
                if !composeStatus.isEmpty {
                    Text(composeStatus).font(.footnote)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                BoundaryNote(text: "發言有三條路：①免登入複製貼上（上方「複製譯文／複製並開啟官方 App」，不用設定，未設定時這是主要方式）②自建 Client ID 登入直接發言（進階，逐步引導，App 不內建共用 ID）③在官方 App／瀏覽器插件頁面直接發言。讀聊天不用登入。")
            }
        }
    }

    private var composeHint: String {
        guard let platform = sendPlatform else {
            return "發言：貼上 YouTube／Twitch 直播連結後，免登入複製貼上即可發言；登入直接發言是進階選項（讀聊天不用設定）。"
        }
        let appName = platform == "google" ? "YouTube" : "Twitch"
        if !auth.isConfigured(platform) {
            return "發言（免登入）：輸入中文→按「複製並開啟官方 App」→在 \(appName) App 聊天室貼上送出，不用設定。想在 App 內直接送出，再做進階登入設定（免費，約 \(platform == "google" ? "5～10" : "3") 分鐘）。"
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

    private func load(_ raw: String) {
        // 播放後自動收合搜尋，播放畫面回到首屏（同步 Android v1.6.14）
        settings.searchCollapsed = true
        errorText = nil
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        if let id = LiveChatCore.youtubeId(trimmed) {
            loadedYtId = id
            loadedTwitchChannel = nil
            embed = embedHTML(youtubeId: id, twitchChannel: nil)
            chat.startYouTube(videoId: id)
        } else if let ch = LiveChatCore.twitchChannel(trimmed) {
            loadedYtId = nil
            loadedTwitchChannel = ch
            embed = embedHTML(youtubeId: nil, twitchChannel: ch)
            chat.startTwitch(channel: ch)
        } else {
            embed = nil
            loadedYtId = nil
            loadedTwitchChannel = nil
            errorText = "看不懂這個連結：目前支援 YouTube（watch／live／shorts／youtu.be，含分享格式）與 Twitch 頻道連結。"
        }
    }

    // 每秒讀播放器進度供聊天重播跟隨／seek 對齊；只在播放器載入同一支
    // YouTube 影片時才信任進度。
    private func playerTimeLoop() async {
        while !Task.isCancelled {
            try? await Task.sleep(nanoseconds: 1_000_000_000)
            if chat.kind == .replay, loadedYtId != nil {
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
                        if !resultText.isEmpty {
                            Text(resultText).font(.footnote)
                        }
                    }
                    Toggle(isLast ? "我完成了（登入並測試成功）"
                                  : "我完成了這一步",
                           isOn: $doneChecked)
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
        resultText = "開啟授權中…"
        Task {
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
                Text(speech.isRecording ? "聆聽中…再按一次停止" : "按麥克風開始說話（Apple 語音辨識）")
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

    var body: some View {
        NavigationStack {
            Form {
                Section("貼文字翻譯") {
                    TextEditor(text: $inputText)
                        .frame(minHeight: 90)
                    Button("翻譯文字") { translate(inputText) }
                        .disabled(inputText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                }
                Section("選圖 OCR 翻譯（Apple Vision）") {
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
                    BoundaryNote(text: "原型用相簿選圖做 OCR，不做 ReplayKit 螢幕擷取；即時畫面翻譯請用 Windows 本地版。")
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
                let out = try await service.translate(trimmed,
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

// ---------- 設定 ----------
struct SettingsView: View {
    @EnvironmentObject var settings: SettingsStore
    @State private var wizardPlatform: String?
    @StateObject private var authHolder = AuthHolder()

    final class AuthHolder: ObservableObject {
        var auth: ChatAuthService?
    }

    var body: some View {
        NavigationStack {
            Form {
                Section("翻譯後端") {
                    Picker("後端", selection: $settings.backendType) {
                        ForEach(BackendType.allCases, id: \.self) { type in
                            Text(type.label).tag(type)
                        }
                    }
                    if settings.backendType == .openAICompatible {
                        TextField("端點（例 https://api.openai.com/v1）",
                                  text: $settings.endpoint)
                            .autocorrectionDisabled()
                            .textInputAutocapitalization(.never)
                            .keyboardType(.URL)
                        TextField("模型（例 gpt-4o-mini）", text: $settings.model)
                            .autocorrectionDisabled()
                            .textInputAutocapitalization(.never)
                        SecureField("API 金鑰（\(maskedSecret(settings.apiKey))）",
                                    text: $settings.apiKey)
                        BoundaryNote(text: "金鑰只存 iPhone Keychain、遮罩顯示，不進 repo。雲端服務會收到要翻譯的文字，可能依用量收費。")
                    }
                    if settings.backendType == .windowsLocal {
                        TextField("Windows 本地版位址（例 http://192.168.1.10:8772）",
                                  text: $settings.windowsURL)
                            .autocorrectionDisabled()
                            .textInputAutocapitalization(.never)
                            .keyboardType(.URL)
                        SecureField("區網 token（\(maskedSecret(settings.lanToken))）",
                                    text: $settings.lanToken)
                        BoundaryNote(text: "電腦以 --lan 啟動 Windows 本地版，填主控台顯示的區網位址與 token（token 存 Keychain）。手機與電腦需同一個 Wi-Fi。")
                    }
                    BoundaryNote(text: settings.backendDescription)
                    BoundaryNote(text: "iOS 版不能直接連 Muse：Muse 沒有給 App 用的公開 API，翻譯必須用上面的自備後端。")
                }
                Section("語言與聊天翻譯") {
                    LanguagePicker(title: "目標語言", code: $settings.targetLang)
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
                    BoundaryNote(text: "推薦預設：已是目標語言只顯示原文、其他語系才翻（簡體自動轉繁體）；純表情／連結／數字／刷屏不送翻譯並合併 ×N；熱門台抽樣並顯示丟棄數；Super Chat／會員／置頂／版主優先永遠翻譯。")
                }
                Section("發言三條路") {
                    BoundaryNote(text: "發言有三條路：①免登入複製貼上（影片頁發言框「複製譯文／複製並開啟官方 App」，不用設定，未設定時這是主要方式）②自建 Client ID 登入直接發言（進階，逐步引導，App 不內建共用 ID，token 存 Keychain）③在官方 App／瀏覽器插件頁面直接發言。讀聊天不用登入。")
                    Text("Google／YouTube：\(settings.googleClientId.isEmpty ? "未填 Client ID，不能登入發言" : "已填 Client ID（\(ChatAuthCore.mask(settings.googleClientId))）")")
                        .font(.footnote)
                    Text("Twitch：\(settings.twitchClientId.isEmpty ? "未填 Client ID，不能登入發言" : "已填 Client ID（\(ChatAuthCore.mask(settings.twitchClientId))）")")
                        .font(.footnote)
                    Button("逐步引導設定 Google／YouTube 登入發言") {
                        wizardPlatform = "google"
                    }
                    Button("逐步引導設定 Twitch 登入發言") {
                        wizardPlatform = "twitch"
                    }
                    BoundaryNote(text: "iOS 的 Google 用戶端要選「iOS」類型並填 Bundle ID \(ChatAuthCore.bundleId)（無 Client Secret）；Twitch 用裝置代碼登入。登入與測試連線在引導最後一步。")
                }
                Section("搜尋進階設定（官方 API 金鑰備援）") {
                    SecureField("YouTube Data API 金鑰（\(maskedSecret(settings.ytApiKey))）",
                                text: $settings.ytApiKey)
                    BoundaryNote(text: "免金鑰搜尋失效時的備援（選填）：填了會在免金鑰失敗時自動改用官方 Data API 搜尋。金鑰只存 Keychain、遮罩顯示。Twitch 搜尋備援走登入後的官方 Helix（見發言設定）。")
                }
                Section("聊天顯示與疊加") {
                    Toggle("翻譯字幕顯示（字幕：開/關）",
                           isOn: $settings.subtitleVisible)
                    BoundaryNote(text: "與影片頁播放器左上角「字幕：開/關」同步，偏好記住；隱藏只藏 App 翻譯字幕疊加，聊天不受影響。官方字幕在播放器內 CC 控制，App 無法代切；WKWebView 系統全螢幕無法疊加或切換，請用橫向 App 內畫面。")
                    Toggle("聊天疊加（半透明，不擋播放器控制）",
                           isOn: $settings.overlayEnabled)
                    BoundaryNote(text: "橫向使用 App 內畫面時，聊天疊加在播放器右上（避開底部官方字幕與控制列），透明度與字體在影片頁聊天面板「疊加」選單調整。WKWebView 系統全螢幕（播放器全螢幕按鈕）由 iOS 接管畫面，App 無法在上面疊加介面；要看疊加請橫向使用 App 內畫面，不要按播放器全螢幕。")
                }
                Section("邊界與版本") {
                    BoundaryNote(text: "愛翻譯 iOS 原型 v0.3.0（新增 ReplayKit 系統音訊骨架：Broadcast Extension 擷取裝置播放音訊→共享 ring buffer→Apple Speech 辨識→翻譯後端；使用者手動系統面板啟動、系統顯示錄製指示、預設不錄麥克風、DRM／通話靜音明講。真機廣播流程需 Apple Developer 簽章＋iPhone，未驗證；未簽章版無法直接裝真 iPhone。沿用 v0.2.2 Twitch 搜尋兩層、v0.2.1 字幕開關／頁面順序、v0.2.0 聊天重播三狀態、發言三條路、免金鑰搜尋、聊天疊加）。")
                    BoundaryNote(text: "會員限定／私人聊天讀不到，不繞 DRM、會員或地區限制。")
                    BoundaryNote(text: "未簽章 IPA 無法直接裝真 iPhone，需 Apple Developer 簽章／TestFlight；本原型未真機實測（開發者沒有 iPhone），僅模擬器建置與單元測試。")
                }
            }
            .navigationTitle("設定")
            .sheet(item: Binding(
                get: { wizardPlatform.map { WizardPlatform(id: $0) } },
                set: { wizardPlatform = $0?.id })) { item in
                ChatAuthWizardView(
                    platform: item.id,
                    auth: authHolder.auth ?? ChatAuthService(settings: settings))
                    .environmentObject(settings)
            }
            .onAppear {
                if authHolder.auth == nil {
                    authHolder.auth = ChatAuthService(settings: settings)
                }
            }
        }
    }
}
