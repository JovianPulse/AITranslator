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
    /// 每段定稿原文回呼（呼叫端翻譯成字幕行）。
    public var onFinalLine: ((String) -> Void)?

    private var stream: SCStream?
    private var recognizer: SFSpeechRecognizer?
    private var request: SFSpeechAudioBufferRecognitionRequest?
    private var task: SFSpeechRecognitionTask?
    private var localeCode: String = "ja-JP"
    private var lastFinal: String = ""

    public func start(localeCode: String) async {
        stop()
        self.localeCode = localeCode
        transcript = ""
        lastFinal = ""
        let auth = await withCheckedContinuation { cont in
            SFSpeechRecognizer.requestAuthorization { cont.resume(returning: $0) }
        }
        guard auth == .authorized else {
            statusText = "未取得語音辨識權限：請到「系統設定 → 隱私權與安全性 → 語音辨識」允許愛翻譯後再試。"
            return
        }
        recognizer = SFSpeechRecognizer(locale: Locale(identifier: localeCode))
        guard let recognizer, recognizer.isAvailable else {
            statusText = "此語系的 Apple 語音辨識目前不可用（可能需在系統設定下載語言）。"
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
            statusText = "系統音訊字幕擷取中（ScreenCaptureKit → Apple Speech，本機辨識）"
        } catch {
            statusText = "系統音訊擷取啟動失敗：\(error.localizedDescription)。"
                + "多半是未授權「螢幕錄製」：請到「系統設定 → 隱私權與安全性 → 螢幕錄製」"
                + "勾選愛翻譯，完全結束 App 後重開再試。"
        }
    }

    public func stop() {
        if let stream {
            Task { try? await stream.stopCapture() }
        }
        stream = nil
        request?.endAudio()
        task?.cancel()
        request = nil
        task = nil
        isRunning = false
        if statusText.hasPrefix("系統音訊字幕擷取中") {
            statusText = "系統音訊字幕已停止"
        }
    }

    private func beginRecognition() {
        guard let recognizer else { return }
        let req = SFSpeechAudioBufferRecognitionRequest()
        req.shouldReportPartialResults = true
        request = req
        task = recognizer.recognitionTask(with: req) { [weak self] result, error in
            Task { @MainActor in
                guard let self else { return }
                if let result {
                    let text = result.bestTranscription.formattedString
                    self.transcript = text
                    if result.isFinal {
                        let line = text.trimmingCharacters(
                            in: .whitespacesAndNewlines)
                        if !line.isEmpty, line != self.lastFinal {
                            self.lastFinal = line
                            self.onFinalLine?(line)
                        }
                        if self.isRunning { self.beginRecognition() }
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
            self.statusText = "系統音訊擷取已中斷：\(error.localizedDescription)"
        }
    }
}

extension SystemAudioRecognizer: SCStreamOutput {
    nonisolated public func stream(_ stream: SCStream,
                                   didOutputSampleBuffer sampleBuffer: CMSampleBuffer,
                                   of type: SCStreamOutputType) {
        guard type == .audio, sampleBuffer.isValid else { return }
        Task { @MainActor in
            self.request?.appendAudioSampleBuffer(sampleBuffer)
        }
    }
}
