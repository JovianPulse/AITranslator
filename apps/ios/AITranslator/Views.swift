import SwiftUI
import WebKit
import Vision
import PhotosUI
import UIKit

// 愛翻譯 iOS 原型 v0.1.0 — 繁體中文介面，四入口順序：
// 影片 → 對話 → 語音 → 畫面/截圖/文字（設定為第五分頁）。
// 邊界明示：iOS 沒有 Android 的內部音訊擷取，原型不做 ReplayKit；
// 影片字幕靠官方字幕／聊天翻譯／麥克風或 Windows 本地版。
// 未簽章 IPA 無法直接裝真 iPhone，需 Apple Developer 簽章／TestFlight；未真機實測。

struct ContentView: View {
    @EnvironmentObject var settings: SettingsStore

    var body: some View {
        TabView {
            VideoView()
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
}

@MainActor
final class ChatViewModel: ObservableObject {
    @Published var messages: [DisplayChatMessage] = []
    @Published var status: String = "尚未連線聊天室"
    @Published var droppedCount: Int = 0
    @Published var msgsPerMinute: Int = 0
    @Published var paused: Bool = false
    @Published var translationOnly: Bool = false

    private let connection = ChatConnection()
    private var pipeline = ChatPipeline()
    private var settings: SettingsStore?
    private var counter = 0

    func configure(settings: SettingsStore) {
        self.settings = settings
        pipeline = ChatPipeline(targetLang: settings.targetLang,
                                mode: settings.chatMode,
                                selectedLangs: settings.selectedLangs)
        connection.onStatus = { [weak self] s in
            Task { @MainActor in self?.status = s }
        }
        connection.onMessage = { [weak self] msg in
            Task { @MainActor in self?.ingest(msg) }
        }
    }

    func startYouTube(videoId: String) {
        messages = []
        droppedCount = 0
        if let settings = settings { configure(settings: settings) }
        connection.startYouTube(videoId: videoId)
    }

    func startTwitch(channel: String) {
        messages = []
        droppedCount = 0
        if let settings = settings { configure(settings: settings) }
        connection.startTwitch(channel: channel)
    }

    func stop() {
        connection.stop()
        status = "聊天室已停止"
    }

    private func ingest(_ msg: ChatMessage) {
        if paused { return }
        guard let settings = settings else { return }
        let outcome = pipeline.ingest(msg)
        droppedCount = pipeline.droppedCount
        msgsPerMinute = pipeline.msgsPerMinute
        let key = LiveChatCore.normalizeRepeat(msg.text)

        switch outcome {
        case .merged(let count):
            if let idx = messages.lastIndex(where: { $0.normalizedKey == key && !key.isEmpty }) {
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
            priority: msg.priority, note: nil, normalizedKey: key)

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
            append(display)
            let displayId = display.id
            let original = msg.text
            pipeline.beginTranslation()
            let service = TranslationService(settings: settings)
            Task { [weak self] in
                do {
                    let translated = try await service.translate(
                        original, sourceLang: lang, targetLang: settings.targetLang)
                    await MainActor.run {
                        guard let self = self else { return }
                        self.pipeline.recordTranslation(original: original,
                                                        translation: translated)
                        self.pipeline.endTranslation()
                        if let idx = self.messages.firstIndex(where: { $0.id == displayId }) {
                            self.messages[idx].translated = translated
                        }
                    }
                } catch {
                    await MainActor.run {
                        guard let self = self else { return }
                        self.pipeline.endTranslation()
                        if let idx = self.messages.firstIndex(where: { $0.id == displayId }) {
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
        if messages.count > 300 {
            messages.removeFirst(messages.count - 300)
        }
    }
}

struct WebEmbedView: UIViewRepresentable {
    let html: String

    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        config.mediaTypesRequiringUserActionForPlayback = []
        let webView = WKWebView(frame: .zero, configuration: config)
        webView.scrollView.isScrollEnabled = false
        return webView
    }

    func updateUIView(_ webView: WKWebView, context: Context) {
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
        src = "https://www.youtube.com/embed/\(id)?playsinline=1&rel=0"
    } else if let ch = twitchChannel {
        src = "https://player.twitch.tv/?channel=\(ch)&parent=localhost&muted=false"
    } else {
        return nil
    }
    return """
    <!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1">
    <style>html,body{margin:0;padding:0;background:#000;height:100%}iframe{border:0;width:100%;height:100%}</style>
    </head><body><iframe src="\(src)" allowfullscreen allow="autoplay; encrypted-media; picture-in-picture"></iframe></body></html>
    """
}

struct VideoView: View {
    @EnvironmentObject var settings: SettingsStore
    @StateObject private var chat = ChatViewModel()
    @State private var link: String = ""
    @State private var embed: String?
    @State private var errorText: String?

    var body: some View {
        NavigationStack {
            VStack(spacing: 8) {
                HStack {
                    TextField("貼 YouTube／Twitch 直播連結", text: $link)
                        .textFieldStyle(.roundedBorder)
                        .autocorrectionDisabled()
                        .textInputAutocapitalization(.never)
                        .keyboardType(.URL)
                    Button("載入") { load() }
                        .buttonStyle(.borderedProminent)
                }
                if let errorText = errorText {
                    Text(errorText).font(.footnote).foregroundColor(.red)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                if let embed = embed {
                    WebEmbedView(html: embed)
                        .aspectRatio(16.0 / 9.0, contentMode: .fit)
                        .background(Color.black)
                } else {
                    BoundaryNote(text: "貼上公開直播連結後按「載入」：以官方嵌入播放器播放，並自動連公開聊天室翻譯（免登入、免金鑰）。")
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                BoundaryNote(text: "iOS 沒有 Android 的內部音訊擷取，原型不做 ReplayKit：影片字幕請用播放器內官方字幕、下方聊天翻譯、麥克風語音翻譯，或 Windows 本地版。會員限定／私人聊天讀不到，不繞 DRM、會員或地區限制。")
                    .frame(maxWidth: .infinity, alignment: .leading)
                if !settings.hasBackend {
                    Text(settings.backendDescription)
                        .font(.footnote).foregroundColor(.orange)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                chatPanel
            }
            .padding(.horizontal)
            .navigationTitle("影片翻譯")
            .onAppear { chat.configure(settings: settings) }
        }
    }

    private var chatPanel: some View {
        VStack(spacing: 4) {
            HStack {
                Text(chat.status).font(.footnote).lineLimit(2)
                Spacer()
            }
            HStack(spacing: 12) {
                Text("每分鐘 \(chat.msgsPerMinute) 則").font(.caption)
                if chat.droppedCount > 0 {
                    Text("熱門抽樣丟棄 \(chat.droppedCount) 則").font(.caption)
                        .foregroundColor(.orange)
                }
                Spacer()
                Toggle("暫停", isOn: $chat.paused).fixedSize()
                Toggle("只看譯文", isOn: $chat.translationOnly).fixedSize()
            }
            .font(.caption)
            ScrollViewReader { proxy in
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 6) {
                        ForEach(chat.messages) { msg in
                            chatRow(msg).id(msg.id)
                        }
                    }
                    .padding(.vertical, 4)
                }
                .onChange(of: chat.messages.count) { _ in
                    if let last = chat.messages.last {
                        proxy.scrollTo(last.id, anchor: .bottom)
                    }
                }
            }
        }
    }

    @ViewBuilder
    private func chatRow(_ msg: DisplayChatMessage) -> some View {
        VStack(alignment: .leading, spacing: 1) {
            HStack(spacing: 4) {
                Text(msg.author).font(.caption).bold()
                if !msg.badge.isEmpty {
                    Text(msg.badge).font(.caption2)
                        .padding(.horizontal, 4).padding(.vertical, 1)
                        .background(Color.orange.opacity(0.25))
                        .cornerRadius(4)
                }
                Text("[\(LiveChatCore.langLabel(msg.lang))]")
                    .font(.caption2).foregroundColor(.secondary)
                if msg.repeatCount > 1 {
                    Text("×\(msg.repeatCount)").font(.caption2).foregroundColor(.secondary)
                }
            }
            if !chat.translationOnly || msg.translated == nil {
                Text(msg.original).font(.subheadline)
            }
            if let translated = msg.translated {
                Text(translated).font(.subheadline).foregroundColor(.accentColor)
            }
            if let note = msg.note {
                Text(note).font(.caption2).foregroundColor(.secondary)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func load() {
        errorText = nil
        let trimmed = link.trimmingCharacters(in: .whitespacesAndNewlines)
        if let id = LiveChatCore.youtubeId(trimmed) {
            embed = embedHTML(youtubeId: id, twitchChannel: nil)
            chat.startYouTube(videoId: id)
        } else if let ch = LiveChatCore.twitchChannel(trimmed) {
            embed = embedHTML(youtubeId: nil, twitchChannel: ch)
            chat.startTwitch(channel: ch)
        } else {
            embed = nil
            errorText = "看不懂這個連結：目前支援 YouTube（watch／live／shorts／youtu.be）與 Twitch 頻道連結。"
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
                Section("邊界與版本") {
                    BoundaryNote(text: "愛翻譯 iOS 原型 v0.1.0。iOS 沒有 Android 的內部音訊擷取，原型不做 ReplayKit：影片字幕靠官方字幕／聊天翻譯／麥克風或 Windows 本地版。")
                    BoundaryNote(text: "會員限定／私人聊天讀不到，不繞 DRM、會員或地區限制。")
                    BoundaryNote(text: "未簽章 IPA 無法直接裝真 iPhone，需 Apple Developer 簽章／TestFlight；本原型未真機實測（開發者沒有 iPhone），僅模擬器建置與單元測試。")
                }
            }
            .navigationTitle("設定")
        }
    }
}
