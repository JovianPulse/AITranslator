import Foundation
import AVFoundation
import Speech
import ScreenCaptureKit
import CoreMedia

// macOS 系統音訊擷取（ScreenCaptureKit，macOS 13+）：擷取系統播放
// 音訊餵 Apple Speech 即時辨識，譯文由呼叫端翻譯後疊加。
// 邊界：需「螢幕錄製」權限（系統設定 → 隱私權與安全性 → 螢幕錄製），
// 權限被拒給白話引導；不繞 DRM（受保護內容音訊可能靜音或擷取不到）；
// 只在本機辨識，不錄檔、不上傳音訊。ad-hoc 簽章每次建置身分不同，
// 更新後可能需重新授權（Release 說明明示）。
@MainActor
public final class SystemAudioRecognizer: NSObject, ObservableObject {
    @Published public var transcript: String = ""
    @Published public var isRunning: Bool = false
    @Published public var statusText: String = "系統音訊字幕未啟動"
    /// 每句定稿回呼（原文、前1–2句上下文、斷句原因）。
    public var onFinalLine: ((String, [String], String) -> Void)?
    @Published public var segmentDiagnostic: String = ""
    private var segmenter = SentenceSegmenter()
    private var audioGate = AudioGate()
    private var silentSince: Date?
    private var tickTask: Task<Void, Never>?

    private var stream: SCStream?
    private var recognizer: SFSpeechRecognizer?
    private var request: SFSpeechAudioBufferRecognitionRequest?
    private var task: SFSpeechRecognitionTask?
    private var localeCode: String = "ja-JP"
    private var lastFinal: String = ""
    private var taskStartedAt = Date.distantPast

    private var activityRegistered = false
    public func start(localeCode: String) async {
        if RecognitionActivity.isActive && !activityRegistered {
            statusText = "已有辨識進行中（麥克風或本地模型"
                + "自我測試），請先停止再啟動系統音訊字幕。"
            return
        }
        stop()
        self.localeCode = localeCode
        transcript = ""
        lastFinal = ""
        segmenter.reset()
        audioGate.reset(); silentSince = nil
        let auth = await withCheckedContinuation { cont in
            SFSpeechRecognizer.requestAuthorization { cont.resume(returning: $0) }
        }
        guard auth == .authorized else {
            statusText = "未取得語音辨識權限：請到「系統設定 → 隱私權與安全性 → 語音辨識」允許愛翻譯後再試。"
            return
        }
        recognizer = SFSpeechRecognizer(locale: Locale(identifier: localeCode))
        guard let recognizer, recognizer.isAvailable else {
            statusText = PipelineCopy.speechUnavailable
            return
        }
        do {
            let content = try await SCShareableContent
                .excludingDesktopWindows(false, onScreenWindowsOnly: true)
            guard let display = content.displays.first else {
                statusText = "找不到可擷取的顯示器。"
                return
            }
            let filter = SCContentFilter(display: display,
                                         excludingApplications: [],
                                         exceptingWindows: [])
            let config = SCStreamConfiguration()
            config.capturesAudio = true
            // 必須擷取本 App 內 WKWebView 播放的聲音，故不排除自己。
            config.excludesCurrentProcessAudio = false
            config.sampleRate = 16000
            config.channelCount = 1
            // 只要音訊：畫面縮到最小降低負擔（仍需螢幕錄製權限）。
            config.width = 2
            config.height = 2
            config.minimumFrameInterval = CMTime(value: 1, timescale: 1)
            let stream = SCStream(filter: filter, configuration: config,
                                  delegate: self)
            try stream.addStreamOutput(self, type: .audio,
                                       sampleHandlerQueue: .global(qos: .userInitiated))
            try await stream.startCapture()
            self.stream = stream
            beginRecognition()
            isRunning = true
            if !activityRegistered {
                activityRegistered = true
                RecognitionActivity.begin()
            }
            tickTask?.cancel()
            tickTask = Task { @MainActor [weak self] in
                while let self = self, self.isRunning {
                    try? await Task.sleep(nanoseconds: 250_000_000)
                    // SFSpeechRecognizer 約 1 分鐘上限：分段重啟
                    // （先前只靠 error/final 重啟，長時間直播會停字）。
                    if Date().timeIntervalSince(self.taskStartedAt) > 50 {
                        self.beginRecognition()
                    }
                    for seg in self.segmenter.tick(
                        now: Date().timeIntervalSince1970) {
                        self.emit(seg)
                    }
                    self.transcript = self.segmenter.displayText
                    self.segmentDiagnostic = self.segmenter.diagnostic
                }
            }
            statusText = "系統音訊字幕擷取中（ScreenCaptureKit → Apple Speech，本機辨識）"
        } catch {
            statusText = "系統音訊擷取啟動失敗：\(error.localizedDescription)。"
                + "多半是未授權「螢幕錄製」：請到「系統設定 → 隱私權與安全性 → 螢幕錄製」"
                + "勾選愛翻譯，完全結束 App 後重開再試。"
        }
    }

    public func stop() {
        tickTask?.cancel(); tickTask = nil
        for seg in segmenter.flush(now: Date().timeIntervalSince1970) {
            emit(seg)
        }
        if let stream {
            Task { try? await stream.stopCapture() }
        }
        stream = nil
        request?.endAudio()
        task?.cancel()
        request = nil
        task = nil
        isRunning = false
        if activityRegistered {
            activityRegistered = false
            RecognitionActivity.end()
        }
        if statusText.hasPrefix("系統音訊字幕擷取中") {
            statusText = "系統音訊字幕已停止"
        }
    }

    private func emit(_ seg: SpeechSegment) {
        guard seg.text != lastFinal else { return }
        lastFinal = seg.text
        segmentDiagnostic = "斷句：\(seg.reason)，等待 "
            + String(format: "%.1f", seg.waitedSeconds) + " 秒"
        onFinalLine?(seg.text, seg.context, seg.reason)
    }
    private func beginRecognition() {
        guard let recognizer else { return }
        request?.endAudio()
        task?.cancel()
        taskStartedAt = Date()
        let req = SFSpeechAudioBufferRecognitionRequest()
        req.shouldReportPartialResults = true
        request = req
        task = recognizer.recognitionTask(with: req) { [weak self] result, error in
            Task { @MainActor in
                guard let self else { return }
                if let result {
                    let text = result.bestTranscription.formattedString
                    let conf = AudioGate.avgConfidence(
                        result.bestTranscription.segments
                            .map { $0.confidence })
                    if AudioGate.isLikelyHallucination(
                        text: text, avgConfidence: conf) {
                        self.segmentDiagnostic =
                            "已丟棄低信心疑似幻覺辨識（無聲／噪聲）"
                        if result.isFinal, self.isRunning {
                            self.beginRecognition()
                        }
                        return
                    }
                    let segs = self.segmenter.ingest(
                        text, isFinal: result.isFinal,
                        now: Date().timeIntervalSince1970)
                    self.transcript = self.segmenter.displayText
                    self.segmentDiagnostic = self.segmenter.diagnostic
                    for seg in segs { self.emit(seg) }
                    if result.isFinal, self.isRunning {
                        self.beginRecognition()
                    }
                }
                if error != nil, self.isRunning {
                    // 長時間串流常見逾時：自動重開一段，不假裝還在收。
                    self.beginRecognition()
                }
            }
        }
    }
}

extension SystemAudioRecognizer: SCStreamDelegate {
    nonisolated public func stream(_ stream: SCStream,
                                   didStopWithError error: Error) {
        Task { @MainActor in
            self.isRunning = false
            if self.activityRegistered {
                self.activityRegistered = false
                RecognitionActivity.end()
            }
            self.statusText = "系統音訊擷取已中斷：\(error.localizedDescription)"
        }
    }
}

extension SystemAudioRecognizer: SCStreamOutput {
    nonisolated static func rms(of sampleBuffer: CMSampleBuffer)
        -> Float {
        guard let block = CMSampleBufferGetDataBuffer(sampleBuffer)
        else { return 0 }
        var length = 0
        var pointer: UnsafeMutablePointer<Int8>?
        guard CMBlockBufferGetDataPointer(
            block, atOffset: 0, lengthAtOffsetOut: nil,
            totalLengthOut: &length,
            dataPointerOut: &pointer) == kCMBlockBufferNoErr,
            let pointer = pointer, length >= 4 else { return 0 }
        // ScreenCaptureKit 設定 16kHz mono，樣本為 Float32。
        let count = length / 4
        var sum: Float = 0
        pointer.withMemoryRebound(to: Float.self, capacity: count) {
            for i in 0..<count { sum += $0[i] * $0[i] }
        }
        return (sum / Float(count)).squareRoot()
    }

    nonisolated public func stream(_ stream: SCStream,
                                   didOutputSampleBuffer sampleBuffer: CMSampleBuffer,
                                   of type: SCStreamOutputType) {
        guard type == .audio, sampleBuffer.isValid else { return }
        let rms = Self.rms(of: sampleBuffer)
        Task { @MainActor in
            // 錯誤頁／暫停／靜音：音量過低不送辨識，避免幻覺。
            if self.audioGate.shouldFeed(rms: rms) {
                if self.silentSince != nil {
                    // 聲音回來：狀態文字也要恢復（先前永遠停在
                    // 「音量接近 0」，使用者以為還沒恢復）。
                    self.statusText = "系統音訊字幕擷取中"
                        + "（ScreenCaptureKit → Apple Speech，本機辨識）"
                }
                self.silentSince = nil
                self.request?.appendAudioSampleBuffer(sampleBuffer)
            } else {
                if self.silentSince == nil {
                    self.silentSince = Date()
                    self.statusText = "系統音訊音量接近 0（已暫停送辨識，避免幻覺字幕）：可能播放器錯誤頁、靜音／暫停或 DRM 靜音（不繞過）；正常出聲後自動恢復。"
                }
            }
        }
    }
}
