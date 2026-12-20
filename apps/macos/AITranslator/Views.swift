import SwiftUI
import AppKit
import WebKit
import AVFoundation
import Vision
import UniformTypeIdentifiers

// 愛翻譯 macOS v0.1.1 介面：四入口（影片 → 對話 → 語音 →
// 畫面/截圖/文字）＋設定，順序與其他版一致。核心邏輯重用自 iOS 版
// 複製的 BilibiliCore／ChatCore／SearchAuthCore／BilibiliService／
// Services；本檔為 macOS 原生介面（側邊欄、NSViewRepresentable 播放器、
// 檔案選取、截圖 OCR）。邊界：不能直接連 Muse；官方播放器全螢幕由
// 系統接管時無法疊加翻譯字幕；會員／地區／付費限制不繞過。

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
            .frame(minWidth: 190)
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
    func currentTimeSeconds() async -> Double? {
        guard let webView else { return nil }
        let result = try? await webView.evaluateJavaScript(
            "(function(){var y=window.__ailiveYt;return y?y.time:-1;})()")
        if let n = result as? NSNumber, n.doubleValue >= 0 {
            return n.doubleValue
        }
        return nil
    }
}

struct WebEmbedView: NSViewRepresentable {
    let html: String
    let bridge: PlayerBridge

    func makeNSView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.mediaTypesRequiringUserActionForPlayback = []
        let webView = WKWebView(frame: .zero, configuration: config)
        bridge.webView = webView
        return webView
    }

    func updateNSView(_ webView: WKWebView, context: Context) {
        bridge.webView = webView
        if context.coordinator.lastHTML != html {
            context.coordinator.lastHTML = html
            webView.loadHTMLString(
                html, baseURL: URL(string: "https://localhost/"))
        }
    }

    func makeCoordinator() -> Coordinator { Coordinator() }
    final class Coordinator { var lastHTML: String = "" }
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

    private let settings: SettingsStore
    private let connection = ChatConnection()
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
            Task { @MainActor in self?.kindLabel = kind.label }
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
        connection.startYouTube(videoId: videoId,
                                followMode: settings.replayFollow)
    }

    func startTwitch(channel: String) {
        stop()
        messages = []
        connection.startTwitch(channel: channel)
    }

    func startBilibili(roomId: Int64) {
        stop()
        messages = []
        kindLabel = ChatKind.bilibili.label
        danmaku.start(roomId: roomId)
    }

    func stop() {
        connection.stop()
        danmaku.stop()
    }

    func updatePlayerTime(seconds: Double) {
        connection.updatePlayerTime(ms: Int64(seconds * 1000), known: true)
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
        guard settings.hasBackend,
              !LiveChatCore.isTargetLang(detected, settings.targetLang)
        else { return }
        let id = display.id
        Task {
            let service = TranslationService(settings: settings)
            if let out = try? await service.translate(
                msg.text, purpose: .chat) {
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
    @StateObject private var systemAudio = SystemAudioRecognizer()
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
    private let bridge = PlayerBridge()

    init() {
        _chat = StateObject(wrappedValue: ChatViewModel(
            settings: ChatAuthServiceHolder.shared.settings))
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
                        .padding(.bottom, 12)
                    }
                }
                .aspectRatio(16 / 9, contentMode: .fit)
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
                    Toggle("Bilibili 彈幕", isOn: $settings.biliDanmaku)
                        .toggleStyle(.checkbox)
                }
                Text(systemAudio.statusText).font(.footnote)
                    .foregroundColor(.secondary)
                if !systemAudio.segmentDiagnostic.isEmpty {
                    Text(systemAudio.segmentDiagnostic).font(.caption).foregroundColor(.secondary)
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
                BoundaryNote(text: PipelineCopy.twoStepNote(settings.backendType) + PipelineCopy.textOnlyPathsNote + "影片沒有官方字幕時，雲端翻譯無法辨識語音：下一步是啟動系統音訊字幕（ScreenCaptureKit 擷取播放聲音 → ① Apple Speech 辨識 → ② 翻譯；需螢幕錄製權限），或改看官方字幕／聊天翻譯。")
                BoundaryNote(text: "字幕來源：系統音訊擷取（ScreenCaptureKit，需螢幕錄製權限）＋Apple Speech 本機辨識、播放器內官方字幕（CC）、聊天／彈幕翻譯。Bilibili 官方字幕軌匿名多半需主站登入才回傳，App 如實明示、不要求貼 Cookie。會員／地區／付費限制不繞過；播放器全螢幕由系統接管時無法疊加翻譯字幕。macOS 版不能直接連 Muse。")
                SearchSection(onPick: { url in
                    linkText = url
                    loadLink(url)
                })
                Spacer()
            }
            .padding(14)
            .frame(minWidth: 560)

            VStack(alignment: .leading, spacing: 8) {
                HStack {
                    Text("聊天／彈幕翻譯").font(.headline)
                    Spacer()
                    Text(chat.kindLabel).font(.footnote)
                        .foregroundColor(.secondary)
                }
                Text(chat.statusText).font(.footnote)
                    .foregroundColor(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
                ScrollViewReader { proxy in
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
                            }
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .onChange(of: chat.messages.count) { _ in
                        if let last = chat.messages.last {
                            proxy.scrollTo(last.id, anchor: .bottom)
                        }
                    }
                }
                Divider()
                Text("發言草稿（先翻譯預覽，不自動送出）").font(.headline)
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
                        }
                    }
                }
                if !draftResult.isEmpty {
                    Text(draftResult).textSelection(.enabled)
                }
            }
            .padding(14)
            .frame(minWidth: 320, maxWidth: 420)
        }
        .onAppear {
            systemAudio.onFinalLine = { line, context, _ in
                subtitleOriginal = line
                Task {
                    let service = TranslationService(settings: settings)
                    if let out = try? await service.translate(
                        line, purpose: .subtitle, context: context) {
                        subtitleLine = out
                    } else {
                        subtitleLine = line
                    }
                }
            }
        }
        .onDisappear { chat.stop() }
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
                draftResult = "翻譯失敗：\(error.localizedDescription)（請先在設定啟用翻譯後端或 Index-Translate 範本）"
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
            embed = embedHTML(youtubeId: id, twitchChannel: nil)
            statusText = "已載入 YouTube 官方嵌入播放器；聊天連接中…"
            chat.startYouTube(videoId: id)
            return
        }
        if let channel = LiveChatCore.twitchChannel(text) {
            platformLabel = "Twitch"
            embed = embedHTML(youtubeId: nil, twitchChannel: channel)
            statusText = "已載入 Twitch 官方嵌入播放器；聊天連接中…"
            chat.startTwitch(channel: channel)
            return
        }
        statusText = "無法辨識連結：支援 YouTube／Twitch／Bilibili 影片、直播與分享文字。"
    }

    private func loadBilibili(_ link: BiliLink) {
        platformLabel = "Bilibili"
        biliLoadToken += 1
        let token = biliLoadToken
        biliOpenURL = link.isLive ? nil : link.canonicalURL
        switch link {
        case .live(let roomId):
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
                    embed = embedHTML(
                        youtubeId: nil, twitchChannel: nil,
                        biliSrc: BilibiliCore.embedURL(
                            bvid: bvid, aid: aid, cid: nil, page: page,
                            danmaku: settings.biliDanmaku))
                    statusText = "影片狀態檢查未完成："
                        + "\(error.localizedDescription)"
                        + "無法先確認可否播放，仍載入官方播放器嘗試；"
                        + "若顯示「視頻連結失效」等錯誤頁，請按"
                        + "「在 Bilibili 開啟」確認，並停止系統音訊"
                        + "字幕避免無聲幻覺。"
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
                    // ep 連結要播指定集，不可誤播第一集。
                    let ep = info.episodes.first {
                        $0.epId == wantedEp
                    } ?? info.episodes.first
                    if let ep = ep,
                       ep.bvid.isEmpty == false || ep.aid > 0 {
                        embed = embedHTML(
                            youtubeId: nil, twitchChannel: nil,
                            biliSrc: BilibiliCore.embedURL(
                                bvid: ep.bvid.isEmpty ? nil : ep.bvid,
                                aid: ep.aid > 0 ? ep.aid : nil,
                                cid: ep.cid > 0 ? ep.cid : nil, page: 1,
                                danmaku: settings.biliDanmaku))
                        statusText = "已載入番劇《\(info.title)》"
                            + "\(ep.title)（官方外鏈播放器；地區／會員"
                            + "限制由官方如實顯示）。"
                            + (info.restrictionNote.map { " " + $0 }
                               ?? "")
                    } else {
                        embed = nil
                        if systemAudio.isRunning { systemAudio.stop() }
                        statusText = "番劇解析不到可嵌入的集數（可能"
                            + "地區限制、需會員或禁止外鏈），不繞過。"
                            + "下一步：按「在 Bilibili 開啟」到官方"
                            + "頁面觀看；字幕辨識不啟動。"
                    }
                } catch {
                    guard token == biliLoadToken else { return }
                    embed = nil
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
            BoundaryNote(text: PipelineCopy.twoStepNote(settings.backendType) + "未設定 ② 翻譯後端時只顯示原文。")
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
            BoundaryNote(text: PipelineCopy.twoStepNote(settings.backendType) + "影片翻譯請用影片頁的系統音訊字幕，不要用麥克風收喇叭聲。")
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
                BoundaryNote(text: PipelineCopy.textOnlyPathsNote + PipelineCopy.ocrNote + PipelineCopy.translationDownloadNote(settings.backendType))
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
            statusText = "截圖失敗：請到「系統設定 → 隱私權與安全性 → 螢幕錄製」允許愛翻譯，完全結束 App 後重開再試。"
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
                    statusText = "OCR 沒有辨識到文字（不產生假文字），可換更清晰的截圖。"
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
                statusText = "未設定翻譯後端，只顯示原文。請到設定啟用後端或 Index-Translate 範本。"
            }
        }
    }
}

// ---------- 設定 ----------

struct SettingsView: View {
    @EnvironmentObject var settings: SettingsStore
    @EnvironmentObject var auth: ChatAuthService
    @State private var testResult: String = ""

    var body: some View {
        Form {
            Section("① 語音轉文字（辨識）") {
                BoundaryNote(text: PipelineCopy.recognitionStep)
                BoundaryNote(text: PipelineCopy.ocrNote)
                BoundaryNote(text: PipelineCopy.textOnlyPathsNote)
            }
            Section("② 文字翻譯（翻譯後端）") {
                BoundaryNote(text: PipelineCopy.translationDownloadNote(settings.backendType))
                Picker("後端", selection: $settings.backendType) {
                    ForEach(BackendType.allCases, id: \.self) { type in
                        Text(type.label).tag(type)
                    }
                }
                Button("一鍵套用 Index-Translate 範本（免費公開 API，免申請）") {
                    settings.backendType = .indexTranslate
                    testResult = "已套用：只設定 ② 文字翻譯的雲端端點與模型名稱，不需下載模型、不改 ① 語音辨識；文字／圖片會送 Bilibili，免費額度與限流無保證，失敗退回既有後端。不是預設，需你主動啟用。"
                }
                if settings.backendType == .openAICompatible {
                    TextField("端點（OpenAI 相容）", text: $settings.endpoint)
                    TextField("雲端模型名稱（只填名稱、不需下載模型）", text: $settings.model)
                    SecureField("API 金鑰（存 Keychain，遮罩）",
                                text: $settings.apiKey)
                    Text(maskedSecret(settings.apiKey)).font(.footnote)
                }
                if settings.backendType == .windowsLocal {
                    TextField("Windows 本地版區網位址", text: $settings.windowsURL)
                    SecureField("區網 token（存 Keychain，遮罩）",
                                text: $settings.lanToken)
                }
                Text(settings.backendDescription).font(.footnote)
                    .foregroundColor(.secondary)
                Button("測試連線") { testConnection() }
                if !testResult.isEmpty {
                    Text(testResult).font(.footnote)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            Section("字幕與精修") {
                Toggle("顯示翻譯字幕", isOn: $settings.subtitleVisible)
                Toggle("雙軌精修（需啟用 Index 範本）",
                       isOn: $settings.refineEnabled)
                TextField("術語表（每行 原文=譯文）",
                          text: $settings.translationGlossary, axis: .vertical)
                    .lineLimit(3...6)
            }
            Section("搜尋與登入發言（自建 Client ID，不內建共用）") {
                TextField("Google Client ID", text: $settings.googleClientId)
                TextField("Twitch Client ID", text: $settings.twitchClientId)
                SecureField("YouTube Data API 金鑰（選填，Keychain）",
                            text: $settings.ytApiKey)
                HStack {
                    Button("Google 登入") {
                        Task { try? await auth.googleLogin() }
                    }
                    Button("Twitch 登入") {
                        Task {
                            try? await auth.twitchLogin { _, _ in }
                        }
                    }
                }
                Text(auth.statusText).font(.footnote)
                    .foregroundColor(.secondary)
                BoundaryNote(text: "登入只用於發言與 Twitch 官方搜尋；配額與身分記在你自己的專案／帳號。Bilibili 登入不實作：官方 OAuth 非主站登入，不能解鎖字幕／會員。")
            }
            Section("關於") {
                Text("愛翻譯（AI 翻譯）macOS v0.1.3（修正 Bilibili 播放錯誤與幻覺字幕：播放前查狀態、禁止轉載／刪除等明示＋「在 Bilibili 開啟」備援、不載錯誤頁；無聲不送辨識、低信心幻覺丟棄。沿用 v0.1.2 修正雲端翻譯下載提示）")
                BoundaryNote(text: "macOS 版不能直接連 Muse。系統音訊字幕需螢幕錄製權限；ad-hoc 簽章未公證，更新後權限可能需重新授權。金鑰只存 Keychain、遮罩顯示、不進匯出。")
            }
        }
        .formStyle(.grouped)
        .padding(12)
    }

    private func testConnection() {
        testResult = "測試中…"
        Task {
            let service = TranslationService(settings: settings)
            if settings.backendType == .indexTranslate {
                testResult = await service.testIndexText()
            } else if let out = try? await service.translate(
                "こんにちは", targetLang: "zh-TW", purpose: .chat) {
                testResult = "連線成功，測試譯文：\(out)"
            } else {
                testResult = "連線失敗或未設定後端，請檢查端點／模型／金鑰。"
            }
        }
    }
}
