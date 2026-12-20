import Foundation
import Security
import AVFoundation
import Speech
import Network

// 愛翻譯 iOS 原型 v0.1.0 — 設定、金鑰（Keychain）、翻譯後端、語音辨識、聊天連線。
// 邊界：iOS 版不能直接連 Muse（Muse 沒有給 App 用的公開 API）；
// 翻譯靠使用者自備的 OpenAI 相容端點，或 Windows 本地版區網端點。
// 沒有後端時只顯示原文並引導到設定，不假裝已翻譯。

public struct LanguageOption: Identifiable {
    public let code: String
    public let name: String
    public var id: String { code }
}

public let languageOptions: [LanguageOption] = [
    LanguageOption(code: "zh-TW", name: "繁體中文"),
    LanguageOption(code: "ja", name: "日文"),
    LanguageOption(code: "en", name: "英文"),
    LanguageOption(code: "ko", name: "韓文"),
    LanguageOption(code: "zh-CN", name: "簡體中文"),
    LanguageOption(code: "es", name: "西班牙文"),
    LanguageOption(code: "fr", name: "法文"),
    LanguageOption(code: "de", name: "德文"),
    LanguageOption(code: "vi", name: "越南文"),
    LanguageOption(code: "th", name: "泰文"),
    LanguageOption(code: "id", name: "印尼文"),
]

public func languageName(_ code: String) -> String {
    languageOptions.first { $0.code == code }?.name ?? LiveChatCore.langLabel(code)
}

// ---------- Keychain ----------
enum KeychainStore {
    private static let service = "com.ailivetranslate.app"

    static func save(_ value: String, account: String) {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
        ]
        SecItemDelete(query as CFDictionary)
        if value.isEmpty { return }
        var add = query
        add[kSecValueData as String] = Data(value.utf8)
        add[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlock
        SecItemAdd(add as CFDictionary, nil)
    }

    static func load(account: String) -> String {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
            kSecReturnData as String: true,
            kSecMatchLimit as String: kSecMatchLimitOne,
        ]
        var item: CFTypeRef?
        guard SecItemCopyMatching(query as CFDictionary, &item) == errSecSuccess,
              let data = item as? Data else { return "" }
        return String(data: data, encoding: .utf8) ?? ""
    }
}

func maskedSecret(_ value: String) -> String {
    if value.isEmpty { return "未設定" }
    return "已設定（••••" + String(value.suffix(4)) + "）"
}

// ---------- 設定 ----------
public enum BackendType: String, CaseIterable {
    case none
    case openAICompatible
    case windowsLocal

    public var label: String {
        switch self {
        case .none: return "未設定（只顯示原文）"
        case .openAICompatible: return "OpenAI 相容端點"
        case .windowsLocal: return "Windows 本地版（區網）"
        }
    }
}

public final class SettingsStore: ObservableObject {
    @Published public var backendType: BackendType {
        didSet { UserDefaults.standard.set(backendType.rawValue, forKey: "backendType") }
    }
    @Published public var endpoint: String {
        didSet { UserDefaults.standard.set(endpoint, forKey: "endpoint") }
    }
    @Published public var model: String {
        didSet { UserDefaults.standard.set(model, forKey: "model") }
    }
    @Published public var windowsURL: String {
        didSet { UserDefaults.standard.set(windowsURL, forKey: "windowsURL") }
    }
    @Published public var targetLang: String {
        didSet { UserDefaults.standard.set(targetLang, forKey: "targetLang") }
    }
    @Published public var chatMode: ChatTranslateMode {
        didSet { UserDefaults.standard.set(chatMode.rawValue, forKey: "chatMode") }
    }
    @Published public var selectedLangs: Set<String> {
        didSet {
            UserDefaults.standard.set(Array(selectedLangs), forKey: "selectedLangs")
        }
    }
    // 金鑰只存 Keychain，不進 UserDefaults、不進 repo、介面遮罩顯示。
    @Published public var apiKey: String {
        didSet { KeychainStore.save(apiKey, account: "apiKey") }
    }
    @Published public var lanToken: String {
        didSet { KeychainStore.save(lanToken, account: "lanToken") }
    }

    public init() {
        let d = UserDefaults.standard
        backendType = BackendType(rawValue: d.string(forKey: "backendType") ?? "") ?? .none
        endpoint = d.string(forKey: "endpoint") ?? "https://api.openai.com/v1"
        model = d.string(forKey: "model") ?? ""
        windowsURL = d.string(forKey: "windowsURL") ?? ""
        targetLang = d.string(forKey: "targetLang") ?? "zh-TW"
        chatMode = ChatTranslateMode(rawValue: d.string(forKey: "chatMode") ?? "") ?? .smart
        if let arr = d.array(forKey: "selectedLangs") as? [String] {
            selectedLangs = Set(arr)
        } else {
            selectedLangs = ["ja", "en", "ko"]
        }
        apiKey = KeychainStore.load(account: "apiKey")
        lanToken = KeychainStore.load(account: "lanToken")
    }

    public var hasBackend: Bool {
        switch backendType {
        case .none: return false
        case .openAICompatible:
            return !endpoint.trimmingCharacters(in: .whitespaces).isEmpty
                && !model.trimmingCharacters(in: .whitespaces).isEmpty
        case .windowsLocal:
            return !windowsURL.trimmingCharacters(in: .whitespaces).isEmpty
        }
    }

    public var backendDescription: String {
        switch backendType {
        case .none:
            return "尚未設定翻譯後端：目前只顯示原文。請到「設定」填 OpenAI 相容端點／模型／金鑰，或 Windows 本地版區網位址。iOS 版不能直接連 Muse。"
        case .openAICompatible:
            return hasBackend ? "翻譯後端：OpenAI 相容端點（\(model)）"
                : "OpenAI 相容端點尚未填完整（需要端點＋模型）：目前只顯示原文。"
        case .windowsLocal:
            return hasBackend ? "翻譯後端：Windows 本地版區網端點"
                : "Windows 本地版位址未填：目前只顯示原文。"
        }
    }
}

// ---------- 翻譯後端 ----------
public enum TranslationError: LocalizedError {
    case noBackend
    case badURL
    case http(Int, String)
    case badResponse
    case network(String)

    public var errorDescription: String? {
        switch self {
        case .noBackend:
            return "尚未設定翻譯後端，只顯示原文。請到「設定」填端點／模型／金鑰，或 Windows 本地版區網位址。"
        case .badURL:
            return "後端位址格式不正確，請檢查設定。"
        case .http(let code, let body):
            return "後端回應 HTTP \(code)\(body.isEmpty ? "" : "：\(body)")"
        case .badResponse:
            return "後端回傳格式不符，無法取得譯文。"
        case .network(let msg):
            return "連不上翻譯後端：\(msg)"
        }
    }
}

public struct TranslationService {
    public let settings: SettingsStore

    public func translate(_ text: String, sourceLang: String? = nil,
                          targetLang: String? = nil) async throws -> String {
        let target = targetLang ?? settings.targetLang
        // 簡體→繁體本地轉換，不送後端
        if target == "zh-TW" && LiveChatCore.detectLang(text) == "zh-CN" {
            return LiveChatCore.simplifiedToTraditional(text)
        }
        switch settings.backendType {
        case .none:
            throw TranslationError.noBackend
        case .openAICompatible:
            return try await translateOpenAI(text, target: target)
        case .windowsLocal:
            return try await translateWindows(text, sourceLang: sourceLang, target: target)
        }
    }

    private func translateOpenAI(_ text: String, target: String) async throws -> String {
        guard settings.hasBackend else { throw TranslationError.noBackend }
        var base = settings.endpoint.trimmingCharacters(in: .whitespaces)
        while base.hasSuffix("/") { base.removeLast() }
        let urlString = base.hasSuffix("/chat/completions") ? base : base + "/chat/completions"
        guard let url = URL(string: urlString) else { throw TranslationError.badURL }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.timeoutInterval = 30
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        if !settings.apiKey.isEmpty {
            req.setValue("Bearer \(settings.apiKey)", forHTTPHeaderField: "Authorization")
        }
        let body: [String: Any] = [
            "model": settings.model,
            "temperature": 0.2,
            "messages": [
                ["role": "system",
                 "content": "你是即時翻譯。把使用者給的文字翻成\(languageName(target))，只輸出譯文，不要解釋、不要加引號。表情符號、連結與 @提及保留原文。"],
                ["role": "user", "content": text],
            ],
        ]
        req.httpBody = try JSONSerialization.data(withJSONObject: body)
        let data = try await perform(req)
        guard let json = LiveChatCore.parseJSON(data),
              let choices = json["choices"] as? [Any],
              let first = choices.first as? [String: Any],
              let message = first["message"] as? [String: Any],
              let content = message["content"] as? String,
              !content.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            throw TranslationError.badResponse
        }
        var out = content.trimmingCharacters(in: .whitespacesAndNewlines)
        if target == "zh-TW" { out = LiveChatCore.simplifiedToTraditional(out) }
        return out
    }

    private func translateWindows(_ text: String, sourceLang: String?,
                                  target: String) async throws -> String {
        guard settings.hasBackend else { throw TranslationError.noBackend }
        var base = settings.windowsURL.trimmingCharacters(in: .whitespaces)
        while base.hasSuffix("/") { base.removeLast() }
        guard let url = URL(string: base + "/api/extension/translate") else {
            throw TranslationError.badURL
        }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.timeoutInterval = 30
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        if !settings.lanToken.isEmpty {
            req.setValue(settings.lanToken, forHTTPHeaderField: "X-Lan-Token")
        }
        let body: [String: Any] = [
            "text": text,
            "target_lang": target,
            "source_lang": sourceLang ?? "auto",
        ]
        req.httpBody = try JSONSerialization.data(withJSONObject: body)
        let data = try await perform(req)
        guard let json = LiveChatCore.parseJSON(data) else {
            throw TranslationError.badResponse
        }
        let out = (json["translated"] as? String) ?? (json["translation"] as? String)
            ?? (json["text"] as? String) ?? ""
        guard !out.isEmpty else { throw TranslationError.badResponse }
        return out
    }

    private func perform(_ req: URLRequest) async throws -> Data {
        do {
            let (data, response) = try await URLSession.shared.data(for: req)
            if let http = response as? HTTPURLResponse, http.statusCode != 200 {
                let body = String(data: data, encoding: .utf8) ?? ""
                throw TranslationError.http(http.statusCode, String(body.prefix(200)))
            }
            return data
        } catch let e as TranslationError {
            throw e
        } catch {
            throw TranslationError.network(error.localizedDescription)
        }
    }
}

// ---------- 語音辨識（Apple Speech 框架） ----------
public final class SpeechRecognizer: ObservableObject {
    @Published public var transcript: String = ""
    @Published public var isRecording: Bool = false
    @Published public var errorMessage: String?

    private let audioEngine = AVAudioEngine()
    private var request: SFSpeechAudioBufferRecognitionRequest?
    private var task: SFSpeechRecognitionTask?
    private var recognizer: SFSpeechRecognizer?

    public func requestPermissions(completion: @escaping (Bool) -> Void) {
        SFSpeechRecognizer.requestAuthorization { status in
            AVAudioSession.sharedInstance().requestRecordPermission { mic in
                DispatchQueue.main.async {
                    completion(status == .authorized && mic)
                }
            }
        }
    }

    public func start(localeCode: String) {
        stop()
        errorMessage = nil
        transcript = ""
        let localeId: String
        switch localeCode {
        case "zh-TW": localeId = "zh-TW"
        case "zh-CN": localeId = "zh-CN"
        case "ja": localeId = "ja-JP"
        case "ko": localeId = "ko-KR"
        case "en": localeId = "en-US"
        default: localeId = localeCode
        }
        recognizer = SFSpeechRecognizer(locale: Locale(identifier: localeId))
        guard let recognizer = recognizer, recognizer.isAvailable else {
            errorMessage = "此語系的 Apple 語音辨識目前不可用（可能需下載語言或裝置不支援）。"
            return
        }
        requestPermissions { [weak self] ok in
            guard let self = self else { return }
            if !ok {
                self.errorMessage = "未取得麥克風／語音辨識權限，請到 iOS 設定開啟。"
                return
            }
            self.beginRecognition(recognizer: recognizer)
        }
    }

    private func beginRecognition(recognizer: SFSpeechRecognizer) {
        do {
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.record, mode: .measurement, options: .duckOthers)
            try session.setActive(true, options: .notifyOthersOnDeactivation)
            let req = SFSpeechAudioBufferRecognitionRequest()
            req.shouldReportPartialResults = true
            request = req
            let input = audioEngine.inputNode
            let format = input.outputFormat(forBus: 0)
            input.removeTap(onBus: 0)
            input.installTap(onBus: 0, bufferSize: 1024, format: format) { [weak self] buffer, _ in
                self?.request?.append(buffer)
            }
            audioEngine.prepare()
            try audioEngine.start()
            isRecording = true
            task = recognizer.recognitionTask(with: req) { [weak self] result, error in
                DispatchQueue.main.async {
                    guard let self = self else { return }
                    if let result = result {
                        self.transcript = result.bestTranscription.formattedString
                    }
                    if error != nil || (result?.isFinal ?? false) {
                        self.stop()
                    }
                }
            }
        } catch {
            errorMessage = "啟動麥克風失敗：\(error.localizedDescription)"
            stop()
        }
    }

    public func stop() {
        if audioEngine.isRunning {
            audioEngine.stop()
            audioEngine.inputNode.removeTap(onBus: 0)
        }
        request?.endAudio()
        task?.cancel()
        request = nil
        task = nil
        isRecording = false
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
    }
}

// ---------- 聊天連線（YouTube Innertube 輪詢／Twitch 匿名 IRC） ----------
public final class ChatConnection {
    public var onMessage: ((ChatMessage) -> Void)?
    public var onStatus: ((String) -> Void)?

    private var ytTask: Task<Void, Never>?
    private var twitchConnection: NWConnection?
    private var twitchBuffer = Data()
    private var stopped = false
    private var seenIds: Set<String> = []

    public func startYouTube(videoId: String) {
        stop()
        stopped = false
        seenIds = []
        ytTask = Task { [weak self] in
            await self?.youtubeLoop(videoId: videoId)
        }
    }

    public func startTwitch(channel: String) {
        stop()
        stopped = false
        seenIds = []
        twitchBuffer = Data()
        let host = NWEndpoint.Host("irc.chat.twitch.tv")
        let port = NWEndpoint.Port(rawValue: 6697)!
        let params = NWParameters(tls: NWProtocolTLS.Options())
        let conn = NWConnection(host: host, port: port, using: params)
        twitchConnection = conn
        conn.stateUpdateHandler = { [weak self] state in
            guard let self = self else { return }
            switch state {
            case .ready:
                self.onStatus?("Twitch 聊天已連線（匿名唯讀）")
                let nick = "justinfan" + String(Int.random(in: 10000...99999))
                let hello = "CAP REQ :twitch.tv/tags\r\nPASS SCHMOOPIIE\r\nNICK \(nick)\r\nJOIN #\(channel)\r\n"
                conn.send(content: Data(hello.utf8), completion: .contentProcessed { _ in })
                self.twitchReceive(conn)
            case .failed(let error):
                if !self.stopped {
                    self.onStatus?("Twitch 聊天連線失敗：\(error.localizedDescription)。請檢查網路後重試。")
                }
            case .cancelled:
                break
            default:
                break
            }
        }
        onStatus?("Twitch 聊天連線中…")
        conn.start(queue: .global(qos: .utility))
    }

    private func twitchReceive(_ conn: NWConnection) {
        conn.receive(minimumIncompleteLength: 1, maximumLength: 65536) { [weak self] data, _, isComplete, error in
            guard let self = self, !self.stopped else { return }
            if let data = data, !data.isEmpty {
                self.twitchBuffer.append(data)
                while let nl = self.twitchBuffer.firstIndex(of: 0x0A) {
                    let lineData = self.twitchBuffer[..<nl]
                    self.twitchBuffer.removeSubrange(...nl)
                    let line = String(data: Data(lineData), encoding: .utf8) ?? ""
                    if LiveChatCore.isTwitchPing(line) {
                        conn.send(content: Data("PONG :tmi.twitch.tv\r\n".utf8),
                                  completion: .contentProcessed { _ in })
                    } else if let msg = LiveChatCore.parseTwitchLine(line) {
                        DispatchQueue.main.async { self.onMessage?(msg) }
                    }
                }
            }
            if isComplete || error != nil {
                if !self.stopped {
                    DispatchQueue.main.async {
                        self.onStatus?("Twitch 聊天已中斷。頻道可能未直播或聊天已關閉；會員／私人聊天匿名讀不到，不繞限制。")
                    }
                }
                return
            }
            self.twitchReceive(conn)
        }
    }

    private func innertubePost(path: String, body: [String: Any]) async throws -> [String: Any] {
        guard let url = URL(string: "https://www.youtube.com/youtubei/v1/" + path + "?prettyPrint=false") else {
            throw TranslationError.badURL
        }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.timeoutInterval = 20
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.setValue("Mozilla/5.0", forHTTPHeaderField: "User-Agent")
        req.httpBody = try JSONSerialization.data(withJSONObject: body)
        let (data, response) = try await URLSession.shared.data(for: req)
        if let http = response as? HTTPURLResponse, http.statusCode != 200 {
            throw TranslationError.http(http.statusCode, "")
        }
        guard let json = LiveChatCore.parseJSON(data) else {
            throw TranslationError.badResponse
        }
        return json
    }

    private func youtubeLoop(videoId: String) async {
        let context: [String: Any] = [
            "client": ["clientName": "WEB", "clientVersion": "2.20241201.00.00",
                       "hl": "zh-TW", "gl": "TW"],
        ]
        await MainActor.run { onStatus?("YouTube 聊天連線中…") }
        do {
            let next = try await innertubePost(
                path: "next", body: ["context": context, "videoId": videoId])
            let info = LiveChatCore.findYtChatInfo(next)
            guard info.hasRenderer, var continuation = info.continuation else {
                await MainActor.run {
                    onStatus?("讀不到公開聊天：可能未在直播、聊天已關閉，或為會員限定／私人直播。會員與私人聊天讀不到，本 App 不繞過登入、DRM 或地區限制。")
                }
                return
            }
            if info.isReplay {
                await MainActor.run {
                    onStatus?("這是已結束直播的聊天重播，不是即時聊天；原型不播放重播聊天。")
                }
                return
            }
            await MainActor.run { onStatus?("YouTube 聊天已連線（公開聊天，免登入）") }
            while !stopped && !Task.isCancelled {
                let resp = try await innertubePost(
                    path: "live_chat/get_live_chat",
                    body: ["context": context, "continuation": continuation])
                let msgs = LiveChatCore.parseYouTubeActions(resp)
                for msg in msgs {
                    if !msg.id.isEmpty {
                        if seenIds.contains(msg.id) { continue }
                        seenIds.insert(msg.id)
                        if seenIds.count > 2000 { seenIds = [msg.id] }
                    }
                    let m = msg
                    await MainActor.run { onMessage?(m) }
                }
                guard let nextCont = LiveChatCore.nextContinuation(resp) else {
                    await MainActor.run {
                        onStatus?("YouTube 聊天已結束或中斷（直播可能已結束）。")
                    }
                    return
                }
                continuation = nextCont
                let timeoutMs = LiveChatCore.nextTimeoutMs(resp)
                let delaySec = min(10.0, max(2.0, Double(timeoutMs) / 1000.0))
                try await Task.sleep(nanoseconds: UInt64(delaySec * 1_000_000_000))
            }
        } catch is CancellationError {
            return
        } catch {
            if !stopped {
                let msg = (error as? LocalizedError)?.errorDescription
                    ?? error.localizedDescription
                await MainActor.run {
                    onStatus?("YouTube 聊天連線失敗：\(msg)。請檢查網路與連結後重試。")
                }
            }
        }
    }

    public func stop() {
        stopped = true
        ytTask?.cancel()
        ytTask = nil
        twitchConnection?.cancel()
        twitchConnection = nil
    }
}
