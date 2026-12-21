import Foundation
import Combine
import AVFoundation
import Speech

// 愛翻譯 macOS v0.1.6 — 一鍵本地模型自我測試＋畫面翻面模式。
// 與 iOS 版共享邏輯鏡像同步：已知答案樣句、相似度判定、
// 結論分類與翻面模式為共用邏輯；iOS 差異在全螢幕方向形態
// （iOS 旋轉畫面、macOS 內容區 180°／左右鏡像等效翻轉）。
// 自我測試不需麥克風：以系統語音合成（AVSpeechSynthesizer）
// 在本機產生已知答案測試音（自製合成、零下載、零檔案體積），
// 直接餵目前辨識引擎（Apple Speech，明示實際引擎與是否
// 裝置端），再以目前翻譯引擎翻繁中逐步對照。不改任何設定、
// 可取消、與進行中辨識互斥（RecognitionActivity）。

// ---------- 畫面翻面（等效方向切換） ----------
public enum DisplayFlipMode: Int, CaseIterable {
    case normal = 0
    case rotate180 = 1
    case mirrorHorizontal = 2
    public var label: String {
        switch self {
        case .normal: return "正常"
        case .rotate180: return "180° 翻轉"
        case .mirrorHorizontal: return "左右鏡像"
        }
    }
    public var next: DisplayFlipMode {
        DisplayFlipMode(rawValue: (rawValue + 1) % 3) ?? .normal
    }
    public static let note =
        "桌面版翻面為等效畫面方向切換（正常 → 180° 翻轉 → "
        + "左右鏡像），供投影／鏡像情境；播放器與字幕疊加"
        + "一起翻、不重載播放器。方向會記住，離開影片頁或"
        + "關閉浮動視窗時畫面還原正常，下次回來自動套用。"
}

// ---------- 已知答案樣句與判定（純邏輯） ----------
public struct SelfTestSample: Equatable {
    public var locale: String
    public var languageLabel: String
    public var expected: String
    public var keywords: [String]
}

public enum SelfTestVerdict: Equatable {
    case allPassed
    case recognitionPassedTranslationFailed
    case recognitionPassedTranslationNotSet
    case recognitionFailed
    case notReady(String)
    case cancelled
    public var headline: String {
        switch self {
        case .allPassed:
            return "✅ 全部通過：辨識與翻譯管線正常"
        case .recognitionPassedTranslationFailed:
            return "⚠️ 辨識通過、翻譯失敗：辨識引擎正常，"
                + "請檢查翻譯引擎設定／連線"
        case .recognitionPassedTranslationNotSet:
            return "⚠️ 辨識通過、翻譯未設定：不是模型故障，"
                + "到下方 ② 設定翻譯引擎後再測"
        case .recognitionFailed:
            return "❌ 辨識失敗：請看失敗步驟的下一步"
        case .notReady(let why):
            return "⏸ 未就緒：\(why)"
        case .cancelled:
            return "已取消自我測試（未改任何設定）"
        }
    }
}

public enum SelfTestCore {
    public static let japaneseSample = SelfTestSample(
        locale: "ja-JP", languageLabel: "日文",
        expected: "こんにちは、今日はいい天気ですね。",
        keywords: ["こんにちは", "天気"])
    public static let chineseSample = SelfTestSample(
        locale: "zh-TW", languageLabel: "中文",
        expected: "你好，今天天氣很好。",
        keywords: ["你好", "天氣"])
    public static let passThreshold = 0.45

    public static func normalize(_ text: String) -> String {
        var out = ""
        for ch in text.lowercased() {
            if ch.isLetter || ch.isNumber { out.append(ch) }
        }
        return out
    }
    // Levenshtein 相似度 0...1（正規化後逐字比對）
    public static func similarity(_ a: String, _ b: String)
        -> Double {
        let x = Array(normalize(a)), y = Array(normalize(b))
        if x.isEmpty && y.isEmpty { return 1 }
        if x.isEmpty || y.isEmpty { return 0 }
        var prev = Array(0...y.count)
        for i in 1...x.count {
            var cur = [i] + Array(repeating: 0, count: y.count)
            for j in 1...y.count {
                cur[j] = min(prev[j] + 1, cur[j - 1] + 1,
                             prev[j - 1] + (x[i - 1] == y[j - 1]
                                            ? 0 : 1))
            }
            prev = cur
        }
        let dist = prev[y.count]
        return 1.0 - Double(dist) / Double(max(x.count, y.count))
    }
    public static func recognitionPassed(
        recognized: String, sample: SelfTestSample) -> Bool {
        if similarity(recognized, sample.expected)
            >= passThreshold { return true }
        let hits = sample.keywords.filter {
            recognized.contains($0)
        }.count
        return hits >= sample.keywords.count
            && !recognized.trimmingCharacters(
                in: .whitespaces).isEmpty
    }
    public enum TranslationOutcome: Equatable {
        case passed, failed, notSet, notRun
    }
    public static func verdict(
        recognitionPassed: Bool,
        translation: TranslationOutcome) -> SelfTestVerdict {
        guard recognitionPassed else { return .recognitionFailed }
        switch translation {
        case .passed: return .allPassed
        case .failed: return .recognitionPassedTranslationFailed
        case .notSet, .notRun:
            return .recognitionPassedTranslationNotSet
        }
    }
    public static func engineLabel(locale: String,
                                   onDevice: Bool,
                                   available: Bool) -> String {
        "Apple Speech 系統語音辨識（\(locale)）"
            + (available
               ? (onDevice
                  ? "，裝置端辨識（本機，不上傳音訊）"
                  : "，此語系不支援裝置端、走 Apple 伺服器辨識")
               : "，目前不可用")
    }
}

// ---------- 執行器 ----------
public enum SelfTestStepStatus: Equatable {
    case pending, running, passed, failed, skipped
    public var icon: String {
        switch self {
        case .pending: return "○"
        case .running: return "◐"
        case .passed: return "✅"
        case .failed: return "❌"
        case .skipped: return "⏭"
        }
    }
}
public struct SelfTestStep: Identifiable, Equatable {
    public var id: String
    public var title: String
    public var status: SelfTestStepStatus = .pending
    public var detail: String = ""
    public var seconds: Double?
}

@MainActor
public final class LocalModelSelfTest: ObservableObject {
    @Published public var steps: [SelfTestStep] = []
    @Published public var verdict: SelfTestVerdict?
    @Published public var running = false
    @Published public var diagnostic = ""

    private var task: Task<Void, Never>?
    private var synthesizer: AVSpeechSynthesizer?
    private var recognitionTask: SFSpeechRecognitionTask?
    private var cancelled = false

    public init() {}

    public func cancel() {
        cancelled = true
        synthesizer?.stopSpeaking(at: .immediate)
        recognitionTask?.cancel()
        task?.cancel()
    }

    public func run(settings: SettingsStore) {
        guard !running else { return }
        cancelled = false
        verdict = nil
        diagnostic = ""
        steps = [
            SelfTestStep(id: "ready", title: "① 引擎就緒檢查"),
            SelfTestStep(id: "synth", title: "② 產生已知答案測試音（本機合成）"),
            SelfTestStep(id: "ja", title: "③ 辨識日文樣句並對照預期"),
            SelfTestStep(id: "zh", title: "④ 辨識中文樣句並對照預期"),
            SelfTestStep(id: "translate", title: "⑤ 目前翻譯引擎翻繁體中文"),
        ]
        if RecognitionActivity.isActive {
            setStep("ready", .failed,
                    detail: "已有辨識進行中（系統音訊字幕／"
                        + "麥克風），為避免衝突不啟動測試。"
                        + "下一步：先停止進行中的辨識再測。")
            verdict = .notReady("辨識進行中，先停止再測")
            return
        }
        running = true
        RecognitionActivity.begin()
        task = Task { [weak self] in
            await self?.execute(settings: settings)
            RecognitionActivity.end()
            self?.running = false
        }
    }

    private func setStep(_ id: String,
                         _ status: SelfTestStepStatus,
                         detail: String = "",
                         seconds: Double? = nil) {
        guard let i = steps.firstIndex(where: { $0.id == id })
        else { return }
        steps[i].status = status
        if !detail.isEmpty { steps[i].detail = detail }
        if let seconds { steps[i].seconds = seconds }
    }

    private func execute(settings: SettingsStore) async {
        let ja = SelfTestCore.japaneseSample
        // ① 就緒：授權＋辨識器＋合成語音（明示實際引擎）
        var t0 = Date()
        setStep("ready", .running)
        let auth = SFSpeechRecognizer.authorizationStatus()
        var authStatus = auth
        if auth == .notDetermined {
            authStatus = await withCheckedContinuation { cont in
                SFSpeechRecognizer.requestAuthorization {
                    cont.resume(returning: $0)
                }
            }
        }
        if cancelled { return finishCancelled() }
        guard authStatus == .authorized else {
            setStep("ready", .failed,
                    detail: "未取得語音辨識權限。下一步：到"
                        + "「系統設定 → 隱私權與安全性 → "
                        + "語音辨識」允許愛翻譯後再測。"
                        + "（測試不需麥克風權限）",
                    seconds: elapsed(t0))
            diagnostic = "SFSpeechRecognizer authorization="
                + "\(authStatus.rawValue)"
            verdict = .notReady("語音辨識權限未允許")
            return
        }
        guard let recognizer = SFSpeechRecognizer(
            locale: Locale(identifier: ja.locale)),
              recognizer.isAvailable else {
            setStep("ready", .failed,
                    detail: SelfTestCore.engineLabel(
                        locale: ja.locale, onDevice: false,
                        available: false)
                        + "。下一步：確認網路，或到「系統設定"
                        + " → 鍵盤 → 聽寫」下載日文語音辨識"
                        + "資產（系統辨識資產、不是翻譯模型）"
                        + "後再測；② 文字翻譯不受影響。",
                    seconds: elapsed(t0))
            verdict = .notReady("Apple Speech 日文目前不可用")
            return
        }
        let onDevice = recognizer.supportsOnDeviceRecognition
        guard AVSpeechSynthesisVoice(language: ja.locale) != nil
        else {
            setStep("ready", .failed,
                    detail: "找不到日文系統合成語音，無法產生"
                        + "測試音。下一步：到「系統設定 → "
                        + "輔助使用 → 朗讀內容 → 系統語音」"
                        + "下載日文語音後再測。",
                    seconds: elapsed(t0))
            verdict = .notReady("缺日文系統合成語音")
            return
        }
        setStep("ready", .passed,
                detail: "實際辨識引擎："
                    + SelfTestCore.engineLabel(
                        locale: ja.locale, onDevice: onDevice,
                        available: true)
                    + "。翻譯引擎："
                    + settings.effectiveEngineSummary,
                seconds: elapsed(t0))

        // ②＋③ 日文合成→辨識
        guard let jaText = await synthesizeAndRecognize(
            sample: ja, synthStep: "synth", recogStep: "ja")
        else { return }  // 步驟內已設失敗／取消與結論
        let jaPassed = SelfTestCore.recognitionPassed(
            recognized: jaText, sample: ja)
        if !jaPassed {
            setStep("ja", .failed,
                    detail: "辨識結果「\(jaText)」與預期"
                        + "「\(ja.expected)」相似度 "
                        + String(format: "%.0f%%",
                                 SelfTestCore.similarity(
                                    jaText, ja.expected) * 100)
                        + "，未達門檻。下一步：確認日文辨識"
                        + "資產已下載、網路正常後重測；若影片"
                        + "字幕也辨識不準，多半是同一原因。")
            verdict = .recognitionFailed
            return
        }

        // ④ 中文樣句（缺語音／辨識器時跳過、不判失敗）
        let zh = SelfTestCore.chineseSample
        if AVSpeechSynthesisVoice(language: zh.locale) == nil
            || SFSpeechRecognizer(
                locale: Locale(identifier: zh.locale))?
                .isAvailable != true {
            setStep("zh", .skipped,
                    detail: "此 Mac 缺中文合成語音或中文辨識"
                        + "目前不可用，跳過（不影響日文結論）。")
        } else {
            t0 = Date()
            setStep("zh", .running)
            if let zhText = await synthesizeAndRecognize(
                sample: zh, synthStep: nil, recogStep: "zh",
                quietSynth: true) {
                let ok = SelfTestCore.recognitionPassed(
                    recognized: zhText, sample: zh)
                setStep("zh", ok ? .passed : .failed,
                        detail: "預期「\(zh.expected)」"
                            + "辨識「\(zhText)」相似度 "
                            + String(format: "%.0f%%",
                                     SelfTestCore.similarity(
                                        zhText, zh.expected)
                                        * 100)
                            + (ok ? "" : "（中文未達門檻，"
                               + "不影響日文主結論）"),
                        seconds: elapsed(t0))
            } else if cancelled {
                return finishCancelled()
            }
            // 中文辨識內部失敗已在步驟顯示，不擋翻譯步驟
        }
        if cancelled { return finishCancelled() }

        // ⑤ 翻譯（未設定明示、不誤判模型故障）
        t0 = Date()
        setStep("translate", .running)
        guard settings.hasBackend else {
            setStep("translate", .skipped,
                    detail: "翻譯引擎未設定（"
                        + settings.effectiveEngineSummary
                        + "），跳過翻譯。這不是辨識模型故障；"
                        + "下一步：到下方 ② 啟用 B站 AI 翻譯"
                        + "或填雲端端點後再測。",
                    seconds: elapsed(t0))
            verdict = SelfTestCore.verdict(
                recognitionPassed: true, translation: .notSet)
            return
        }
        do {
            let out = try await TranslationService(
                settings: settings).translate(
                    jaText, sourceLang: "ja",
                    targetLang: "zh-TW", purpose: .chat)
            if cancelled { return finishCancelled() }
            let ok = !out.trimmingCharacters(
                in: .whitespacesAndNewlines).isEmpty
                && out != jaText
            setStep("translate", ok ? .passed : .failed,
                    detail: ok
                        ? "「\(jaText)」→「\(out)」"
                        : "翻譯引擎回傳空或原文。下一步："
                            + "檢查下方 ② 引擎設定與連線測試。",
                    seconds: elapsed(t0))
            verdict = SelfTestCore.verdict(
                recognitionPassed: true,
                translation: ok ? .passed : .failed)
        } catch {
            if cancelled { return finishCancelled() }
            diagnostic = "翻譯原始錯誤：\(error)"
            setStep("translate", .failed,
                    detail: "翻譯失敗："
                        + ((error as? LocalizedError)?
                            .errorDescription
                           ?? error.localizedDescription)
                        + "。辨識本身已通過；下一步：用下方"
                        + "「測試文字翻譯」分項確認引擎。",
                    seconds: elapsed(t0))
            verdict = SelfTestCore.verdict(
                recognitionPassed: true, translation: .failed)
        }
    }

    private func elapsed(_ t0: Date) -> Double {
        Date().timeIntervalSince(t0)
    }
    private func finishCancelled() {
        for i in steps.indices
        where steps[i].status == .running {
            steps[i].status = .skipped
            steps[i].detail = "已取消"
        }
        verdict = .cancelled
    }

    // 合成測試音並餵辨識器；成功回辨識文字，失敗回 nil
    // 且已寫入步驟狀態（日文主流程同時設結論）。
    private func synthesizeAndRecognize(
        sample: SelfTestSample, synthStep: String?,
        recogStep: String, quietSynth: Bool = false)
        async -> String? {
        var t0 = Date()
        if let synthStep { setStep(synthStep, .running) }
        let buffers: [AVAudioPCMBuffer]
        do {
            buffers = try await synthesize(sample: sample)
        } catch {
            if cancelled {
                finishCancelled()
                return nil
            }
            diagnostic = "合成原始錯誤：\(error)"
            if let synthStep {
                setStep(synthStep, .failed,
                        detail: "產生測試音失敗："
                            + error.localizedDescription
                            + "。下一步：確認系統日文語音"
                            + "已下載後重測。",
                        seconds: elapsed(t0))
                verdict = .notReady("測試音產生失敗")
            } else {
                setStep(recogStep, .failed,
                        detail: "產生中文測試音失敗："
                            + error.localizedDescription)
            }
            return nil
        }
        if cancelled { finishCancelled(); return nil }
        if let synthStep {
            setStep(synthStep, .passed,
                    detail: "已知答案「\(sample.expected)」"
                        + "（系統語音本機合成，零下載、"
                        + "不需麥克風）",
                    seconds: elapsed(t0))
        }
        t0 = Date()
        setStep(recogStep, .running)
        do {
            let text = try await recognize(
                buffers: buffers, locale: sample.locale)
            if cancelled { finishCancelled(); return nil }
            let sim = SelfTestCore.similarity(
                text, sample.expected)
            setStep(recogStep,
                    SelfTestCore.recognitionPassed(
                        recognized: text, sample: sample)
                        ? .passed : .failed,
                    detail: "預期「\(sample.expected)」"
                        + "辨識「\(text)」相似度 "
                        + String(format: "%.0f%%", sim * 100),
                    seconds: elapsed(t0))
            return text
        } catch {
            if cancelled { finishCancelled(); return nil }
            diagnostic = "辨識原始錯誤：\(error)"
            setStep(recogStep, .failed,
                    detail: "辨識失敗："
                        + error.localizedDescription
                        + "。下一步：確認網路與"
                        + sample.languageLabel
                        + "辨識資產後重測；原始錯誤在"
                        + "下方診斷詳情。",
                    seconds: elapsed(t0))
            if recogStep == "ja" {
                verdict = .recognitionFailed
            }
            return nil
        }
    }

    private func synthesize(sample: SelfTestSample)
        async throws -> [AVAudioPCMBuffer] {
        let synth = AVSpeechSynthesizer()
        synthesizer = synth
        let utterance = AVSpeechUtterance(string: sample.expected)
        utterance.voice = AVSpeechSynthesisVoice(
            language: sample.locale)
        utterance.rate = AVSpeechUtteranceDefaultSpeechRate
        return try await withCheckedThrowingContinuation {
            (cont: CheckedContinuation<[AVAudioPCMBuffer],
                                       Error>) in
            var buffers: [AVAudioPCMBuffer] = []
            var resumed = false
            let lock = NSLock()
            func finish(_ result: Result<[AVAudioPCMBuffer],
                                          Error>) {
                lock.lock()
                defer { lock.unlock() }
                guard !resumed else { return }
                resumed = true
                cont.resume(with: result)
            }
            synth.write(utterance) { buffer in
                if let pcm = buffer as? AVAudioPCMBuffer,
                   pcm.frameLength > 0 {
                    buffers.append(pcm)
                } else {
                    // 空 buffer＝合成結束
                    if buffers.isEmpty {
                        finish(.failure(TranslationError.network(
                            "系統語音合成未產生音訊")))
                    } else {
                        finish(.success(buffers))
                    }
                }
            }
            Task {
                try? await Task.sleep(
                    nanoseconds: 20_000_000_000)
                finish(.failure(TranslationError.network(
                    "系統語音合成逾時（20 秒）")))
            }
        }
    }

    private func recognize(buffers: [AVAudioPCMBuffer],
                           locale: String) async throws -> String {
        guard let recognizer = SFSpeechRecognizer(
            locale: Locale(identifier: locale)),
              recognizer.isAvailable else {
            throw TranslationError.network(
                "Apple Speech（\(locale)）目前不可用")
        }
        let request = SFSpeechAudioBufferRecognitionRequest()
        request.shouldReportPartialResults = true
        if recognizer.supportsOnDeviceRecognition {
            request.requiresOnDeviceRecognition = true
        }
        // 轉 16kHz mono Float32，與系統音訊管線一致格式
        let target = AVAudioFormat(
            commonFormat: .pcmFormatFloat32, sampleRate: 16000,
            channels: 1, interleaved: false)!
        var converter: AVAudioConverter?
        for buffer in buffers {
            if buffer.format == target {
                request.append(buffer)
                continue
            }
            if converter == nil {
                converter = AVAudioConverter(
                    from: buffer.format, to: target)
            }
            guard let converter else {
                request.append(buffer)
                continue
            }
            let ratio = target.sampleRate
                / buffer.format.sampleRate
            let capacity = AVAudioFrameCount(
                Double(buffer.frameLength) * ratio) + 1024
            guard let out = AVAudioPCMBuffer(
                pcmFormat: target, frameCapacity: capacity)
            else { continue }
            var fed = false
            var convError: NSError?
            converter.convert(to: out, error: &convError) {
                _, status in
                if fed {
                    status.pointee = .noDataNow
                    return nil
                }
                fed = true
                status.pointee = .haveData
                return buffer
            }
            if out.frameLength > 0 { request.append(out) }
        }
        request.endAudio()
        return try await withCheckedThrowingContinuation {
            (cont: CheckedContinuation<String, Error>) in
            var best = ""
            var resumed = false
            let lock = NSLock()
            func finish(_ result: Result<String, Error>) {
                lock.lock()
                defer { lock.unlock() }
                guard !resumed else { return }
                resumed = true
                cont.resume(with: result)
            }
            recognitionTask = recognizer.recognitionTask(
                with: request) { result, error in
                if let result {
                    best = result.bestTranscription
                        .formattedString
                    if result.isFinal {
                        finish(.success(best))
                        return
                    }
                }
                if let error {
                    if best.isEmpty {
                        finish(.failure(error))
                    } else {
                        finish(.success(best))
                    }
                }
            }
            Task {
                try? await Task.sleep(
                    nanoseconds: 30_000_000_000)
                if best.isEmpty {
                    finish(.failure(TranslationError.network(
                        "辨識逾時（30 秒未回結果）")))
                } else {
                    finish(.success(best))
                }
            }
        }
    }
}
