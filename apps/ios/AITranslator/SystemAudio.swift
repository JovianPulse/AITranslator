import SwiftUI
import ReplayKit
import AVFoundation
import Speech
import UIKit

// 愛翻譯 iOS v0.3.0 — 系統音訊（ReplayKit）主 App 端骨架。
// 流程：使用者在影片頁按系統廣播按鈕、手動從系統面板啟動（系統
// 顯示錄製指示，無法背景偷錄）；Broadcast Extension 把 .audioApp
// 轉 16kHz mono 寫 App Group ring buffer；本服務讀取 PCM 餵 Apple
// Speech 辨識，原文顯示、譯文走既有翻譯後端（無後端只原文）。
// DRM/FairPlay 與通話音訊由 iOS 靜音（音量會是 0，明講不繞過）。
// 真機廣播流程需簽章＋iPhone，未驗證；模擬器只能驗建置與邏輯。

@MainActor
public final class SystemAudioService: ObservableObject {
    @Published public var isCapturing = false
    @Published public var statusText =
        "尚未啟動系統音訊。按下方系統廣播按鈕，選「愛翻譯系統音訊」開始。"
    @Published public var level: Float = 0
    @Published public var transcript = ""
    @Published public var translated = ""
    @Published public var droppedSamples: UInt64 = 0
    @Published public var receivedSamples: UInt64 = 0

    private var ring: SharedAudioRingBuffer?
    private var readSeq: UInt64 = 0
    private var pollTimer: Timer?
    private var recognizer: SFSpeechRecognizer?
    private var request: SFSpeechAudioBufferRecognitionRequest?
    private var task: SFSpeechRecognitionTask?
    private var taskStartedAt = Date.distantPast
    private var lastSeqChange = Date.distantPast
    private var sourceLang = "ja"
    private var settings: SettingsStore?
    private var lastTranslatedSource = ""
    private var segmenter = SentenceSegmenter()
    private var audioGate = AudioGate()
    @Published public var segmentDiagnostic = ""
    private var translatedLines: [String] = []
    // 翻譯序號：後端慢時舊句譯文晚回來不可覆蓋新句（延遲感來源）。
    private var translateSeq = 0
    private var lastSubtitleAt = Date.distantPast
    private var subtitleQueue: [String] = []
    private var darwinObserver: UnsafeMutableRawPointer?

    public init() {}

    public func configure(settings: SettingsStore, sourceLang: String) {
        self.settings = settings
        self.sourceLang = sourceLang
    }

    /// 使用者已在系統面板啟動廣播後按「開始接收」呼叫。
    public func startReceiving() {
        stopReceiving(clearStatus: false)
        ring = SharedAudioRingBuffer(url: SharedAudio.ringBufferURL())
        guard ring != nil else {
            statusText = "無法開啟共享緩衝（App Group 需簽章 entitlement）。未簽章／模擬器無法驗證廣播流程。"
            return
        }
        readSeq = ring?.writeSeq ?? 0
        droppedSamples = 0
        receivedSamples = 0
        transcript = ""
        translated = ""
        segmenter.reset(); audioGate.reset(); translatedLines = []; subtitleQueue = []
        lastTranslatedSource = ""
        isCapturing = true
        lastSeqChange = Date()
        statusText = "接收中：等待系統音訊樣本（請確認已從系統面板啟動廣播，狀態列會顯示錄製指示）。"
        startRecognition()
        observeDarwin()
        pollTimer = Timer.scheduledTimer(withTimeInterval: 0.25,
                                         repeats: true) { [weak self] _ in
            Task { @MainActor in self?.drain() }
        }
    }

    public func stopReceiving(clearStatus: Bool = true) {
        pollTimer?.invalidate()
        pollTimer = nil
        removeDarwinObserver()
        request?.endAudio()
        task?.cancel()
        request = nil
        task = nil
        isCapturing = false
        level = 0
        if clearStatus {
            statusText = "已停止接收。廣播本身請點系統錄製指示停止；停止後不留存錄音。"
        }
    }

    private func drain() {
        guard isCapturing, let ring = ring else { return }
        // SFSpeechRecognizer 約 1 分鐘上限：分段重啟辨識任務。
        if Date().timeIntervalSince(taskStartedAt) > 50 {
            restartRecognition()
        }
        let segs = segmenter.tick(now: Date().timeIntervalSince1970)
        for seg in segs { translateSegment(seg) }
        transcript = segmenter.displayText
        segmentDiagnostic = segmenter.diagnostic
        let result = ring.read(fromSeq: readSeq, maxSamples: 16000)
        readSeq = result.nextSeq
        if result.dropped > 0 {
            droppedSamples += result.dropped
        }
        if result.samples.isEmpty {
            if Date().timeIntervalSince(lastSeqChange) > 5 {
                statusText = "接收中但 5 秒無音訊樣本：可能尚未啟動廣播、播放已暫停，或內容為 DRM／通話被 iOS 靜音（不繞過）。"
                level = 0
            }
            return
        }
        lastSeqChange = Date()
        receivedSamples += UInt64(result.samples.count)
        level = AudioConvert.rms(result.samples)
        if audioGate.shouldFeed(rms: level) {
            statusText = "系統音訊擷取中（音量 \(Int(level * 100))%），辨識原文與譯文如下。"
            appendToRecognition(result.samples)
        } else {
            // 錯誤頁／暫停／DRM 靜音：不送辨識，避免日文亂碼幻覺。
            statusText = "擷取中但音量接近 0（已暫停送辨識，避免幻覺字幕）：可能播放器顯示錯誤頁、播放靜音／暫停，或 DRM／通話內容被 iOS 靜音（不繞過）。確認影片正常播放出聲後會自動恢復。"
        }
    }

    private func appendToRecognition(_ samples: [Int16]) {
        guard let format = AVAudioFormat(
            commonFormat: .pcmFormatFloat32,
            sampleRate: Double(SharedAudio.sampleRate),
            channels: 1, interleaved: false),
            let buffer = AVAudioPCMBuffer(
                pcmFormat: format,
                frameCapacity: AVAudioFrameCount(samples.count)),
            let channel = buffer.floatChannelData?[0] else { return }
        buffer.frameLength = AVAudioFrameCount(samples.count)
        for (i, s) in samples.enumerated() {
            channel[i] = Float(s) / 32768.0
        }
        request?.append(buffer)
    }

    private func localeId(for code: String) -> String {
        switch code {
        case "zh-TW": return "zh-TW"
        case "zh-CN": return "zh-CN"
        case "ja": return "ja-JP"
        case "ko": return "ko-KR"
        case "en": return "en-US"
        default: return code
        }
    }

    private func startRecognition() {
        SFSpeechRecognizer.requestAuthorization { [weak self] status in
            Task { @MainActor in
                guard let self = self else { return }
                guard status == .authorized else {
                    self.statusText = "未取得語音辨識權限，請到 iOS 設定開啟後再試。音訊仍在擷取，但不會出字。"
                    return
                }
                self.beginRecognitionTask()
            }
        }
    }

    private func beginRecognitionTask() {
        recognizer = SFSpeechRecognizer(
            locale: Locale(identifier: localeId(for: sourceLang)))
        guard let recognizer = recognizer, recognizer.isAvailable else {
            statusText = PipelineCopy.speechUnavailable + "音訊擷取狀態仍會顯示。"
            return
        }
        let req = SFSpeechAudioBufferRecognitionRequest()
        req.shouldReportPartialResults = true
        request = req
        taskStartedAt = Date()
        task = recognizer.recognitionTask(with: req) { [weak self] result, _ in
            Task { @MainActor in
                guard let self = self, let result = result else { return }
                let text = result.bestTranscription.formattedString
                let conf = AudioGate.avgConfidence(
                    result.bestTranscription.segments
                        .map { $0.confidence })
                if AudioGate.isLikelyHallucination(
                    text: text, avgConfidence: conf) {
                    self.segmentDiagnostic =
                        "已丟棄低信心疑似幻覺辨識（無聲／噪聲）"
                } else if !text.isEmpty {
                    let segs = self.segmenter.ingest(
                        text, isFinal: result.isFinal,
                        now: Date().timeIntervalSince1970)
                    self.transcript = self.segmenter.displayText
                    self.segmentDiagnostic = self.segmenter.diagnostic
                    for seg in segs { self.translateSegment(seg) }
                }
            }
        }
    }

    private func restartRecognition() {
        request?.endAudio()
        task?.cancel()
        request = nil
        task = nil
        beginRecognitionTask()
    }

    private func translateSegment(_ seg: SpeechSegment) {
        let text = seg.text
        segmentDiagnostic = "斷句：\(seg.reason)，等待 \(String(format: "%.1f", seg.waitedSeconds)) 秒"
        guard let settings = settings, text != lastTranslatedSource else {
            return
        }
        lastTranslatedSource = text
        guard settings.hasBackend else {
            translated = "（未設定翻譯後端，只顯示原文；到「設定」填後端後譯文會出現在這裡）"
            return
        }
        let service = TranslationService(settings: settings)
        let source = sourceLang
        translateSeq += 1
        let seq = translateSeq
        Task { @MainActor in
            do {
                let out = try await service.translate(
                    text, sourceLang: source,
                    targetLang: settings.targetLang,
                    purpose: .subtitle, context: seg.context)
                // 已有更新的句子送翻：這句過時，丟棄不覆蓋。
                guard seq == translateSeq else { return }
                // 字幕穩定：最短停留 1.2 秒、最多兩行、語意斷行、
                // 移除強制句尾句點（逐字稿 transcript 保留完整標點）
                let wait = SubtitleWrap.minDwellSeconds
                    - Date().timeIntervalSince(lastSubtitleAt)
                if wait > 0 {
                    try? await Task.sleep(
                        nanoseconds: UInt64(wait * 1_000_000_000))
                }
                lastSubtitleAt = Date()
                translatedLines.append(
                    SubtitleWrap.wrap(
                        SubtitlePunctuation.display(out)))
                translated = translatedLines.suffix(2)
                    .joined(separator: "\n")
            } catch {
                guard seq == translateSeq else { return }
                translated = "翻譯失敗：\(error.localizedDescription)"
            }
        }
    }

    // Darwin notification：extension 寫入後通知（節流 0.25 秒）；
    // 輪詢 timer 為備援，通知遺失也不會停擺。
    private func observeDarwin() {
        removeDarwinObserver()
        let center = CFNotificationCenterGetDarwinNotifyCenter()
        let observer = Unmanaged.passUnretained(self).toOpaque()
        darwinObserver = observer
        CFNotificationCenterAddObserver(
            center, observer,
            { _, observer, _, _, _ in
                guard let observer = observer else { return }
                let service = Unmanaged<SystemAudioService>
                    .fromOpaque(observer).takeUnretainedValue()
                Task { @MainActor in service.drain() }
            },
            SharedAudio.darwinNotification as CFString,
            nil, .deliverImmediately)
    }

    private func removeDarwinObserver() {
        guard let observer = darwinObserver else { return }
        CFNotificationCenterRemoveObserver(
            CFNotificationCenterGetDarwinNotifyCenter(), observer,
            CFNotificationName(SharedAudio.darwinNotification as CFString),
            nil)
        darwinObserver = nil
    }
}

// 系統廣播啟動按鈕（RPSystemBroadcastPickerView）：使用者手動點選
// 啟動，App 無法程式自動啟動或背景偷錄。
struct BroadcastPickerView: UIViewRepresentable {
    func makeUIView(context: Context) -> RPSystemBroadcastPickerView {
        let view = RPSystemBroadcastPickerView(
            frame: CGRect(x: 0, y: 0, width: 56, height: 56))
        view.preferredExtension = SharedAudio.broadcastBundleId
        view.showsMicrophoneButton = false
        return view
    }
    func updateUIView(_ uiView: RPSystemBroadcastPickerView,
                      context: Context) {}
}

// 影片頁「系統音訊（ReplayKit）」區塊：啟動引導＋狀態＋原文/譯文。
struct SystemAudioSection: View {
    @EnvironmentObject var settings: SettingsStore
    @StateObject private var service = SystemAudioService()
    @ObservedObject private var latency = TranslationDiagnostics.shared
    @State private var sourceLang: String = "ja"

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text("🎙 系統音訊字幕（ReplayKit）").font(.headline)
            BoundaryNote(text: "iOS 取得播放聲音的官方路徑：按右邊系統廣播按鈕，在系統面板選「愛翻譯系統音訊」手動啟動（系統會顯示錄製指示，App 無法自動啟動或背景偷錄），再按「開始接收」。擷取的是裝置正在播放的乾淨數位音訊，戴耳機也行；預設不錄麥克風、不存檔，停止即清緩衝。DRM／付費影片與通話音訊會被 iOS 靜音，不繞過。需簽章安裝的真 iPhone 才能用，未簽章／模擬器無法驗證廣播流程。")
            HStack(spacing: 12) {
                LanguagePicker(title: "直播語言", code: $sourceLang)
                    .frame(maxWidth: 180)
                BroadcastPickerView()
                    .frame(width: 56, height: 56)
                    .accessibilityLabel("系統廣播啟動按鈕")
                if service.isCapturing {
                    Button("停止接收") { service.stopReceiving() }
                        .buttonStyle(.bordered)
                        .frame(minHeight: 44)
                } else {
                    Button("開始接收") {
                        service.configure(settings: settings,
                                          sourceLang: sourceLang)
                        service.startReceiving()
                    }
                    .buttonStyle(.borderedProminent)
                    .frame(minHeight: 44)
                }
                Spacer()
            }
            Text(service.statusText)
                .font(.footnote)
                .frame(maxWidth: .infinity, alignment: .leading)
            if !service.segmentDiagnostic.isEmpty {
                Text(service.segmentDiagnostic).font(.caption).foregroundColor(.secondary)
            }
            Text(latency.summary).font(.caption).foregroundColor(.secondary)
            if service.isCapturing || service.receivedSamples > 0 {
                Text("已接收 \(service.receivedSamples / 16000) 秒音訊・丟棄 \(service.droppedSamples) 樣本（落後覆寫會誠實顯示）")
                    .font(.caption).foregroundColor(.secondary)
            }
            if !service.transcript.isEmpty {
                Text("原文：\(service.transcript)")
                    .font(.subheadline)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            if !service.translated.isEmpty && settings.subtitleVisible {
                Text("譯文：\(service.translated)")
                    .font(.headline).lineLimit(2)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
        }
        .onDisappear { service.stopReceiving() }
    }
}
