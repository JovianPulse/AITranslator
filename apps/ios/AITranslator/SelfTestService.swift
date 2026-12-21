import Foundation
import Combine
import AVFoundation
import Speech

// 愛翻譯 iOS v0.4.5 — 一鍵本地模型自我測試執行器。
// 流程逐步顯示：①引擎就緒檢查→②載入（系統語音合成測試音）
// →③辨識原文對照→④目前翻譯引擎翻繁中→判定。
// 測試音由 AVSpeechSynthesizer 在裝置上合成已知答案句子
// （合法自製、零體積、不內建音檔），直接餵 SFSpeechRecognizer
// 的 buffer request，不需麥克風、不錄音。可取消。
// 邊界：模擬器／未授權／缺語系資產時明示未就緒引導，
// 不假裝通過；翻譯未設定明示、不誤判。

@MainActor
public final class SelfTestRunner: ObservableObject {
    @Published public private(set) var running: Bool = false
    @Published public private(set) var stepLines: [String] = []
    @Published public private(set) var verdict: SelfTestVerdict?

    private var task: Task<Void, Never>?
    private let synthesizer = AVSpeechSynthesizer()
    private var recognitionTask: SFSpeechRecognitionTask?

    public init() {}

    public func run(settings: SettingsStore) {
        guard !running else { return }
        running = true
        verdict = nil
        stepLines = ["自我測試開始（測試音由系統語音合成，"
            + "不需麥克風、不錄音）…"]
        task = Task {
            var verdicts: [SelfTestVerdict] = []
            for testCase in SelfTestCase.all {
                if Task.isCancelled { break }
                verdicts.append(await runCase(
                    testCase, settings: settings))
            }
            if Task.isCancelled {
                stepLines.append("已取消自我測試。")
                verdict = .cancelled
            } else {
                let overall = SelfTestCore.overallVerdict(verdicts)
                verdict = overall
                stepLines.append("判定：\(overall.label)。"
                    + verdictAdvice(overall, settings: settings))
            }
            running = false
        }
    }

    public func cancel() {
        task?.cancel()
        synthesizer.stopSpeaking(at: .immediate)
        recognitionTask?.cancel()
    }

    private func verdictAdvice(_ verdict: SelfTestVerdict,
                               settings: SettingsStore) -> String {
        switch verdict {
        case .allPassed:
            return "①辨識與②翻譯（\(settings.effectiveEngineSummary)）"
                + "都可用。"
        case .recognitionPassedTranslationNotConfigured:
            return "①辨識可用；②翻譯尚未設定，到「設定」啟用"
                + " B站 AI 翻譯或填後端後再測一次即可判定翻譯。"
        case .recognitionPassedTranslationFailed:
            return "①辨識可用，但②翻譯失敗：檢查目前引擎"
                + "（\(settings.effectiveEngineSummary)）與網路，"
                + "或用設定頁連線分項測試定位。"
        case .recognitionFailed:
            return "①辨識未通過：確認語音辨識權限與該語系資產"
                + "已下載、網路正常後再測；②翻譯可用設定頁"
                + "連線測試分開驗證。"
        case .notReady(let guidance):
            return guidance
        case .cancelled:
            return ""
        }
    }

    private func runCase(_ testCase: SelfTestCase,
                         settings: SettingsStore)
        async -> SelfTestVerdict {
        let started = Date()
        func elapsed() -> String {
            String(format: "%.1f 秒", Date().timeIntervalSince(started))
        }
        stepLines.append("— \(testCase.label)測試句："
            + "「\(testCase.expectedText)」")
        // ① 引擎就緒
        let recognizer = SFSpeechRecognizer(
            locale: Locale(identifier: testCase.localeId))
        guard let recognizer = recognizer, recognizer.isAvailable else {
            stepLines.append("① 引擎就緒：未就緒（\(elapsed())）")
            return .notReady(SelfTestCore.notReadyGuidance(
                localeId: testCase.localeId))
        }
        let authStatus = SFSpeechRecognizer.authorizationStatus()
        if authStatus == .notDetermined {
            stepLines.append("① 引擎就緒：請求語音辨識授權中…")
            let granted = await withCheckedContinuation { cont in
                SFSpeechRecognizer.requestAuthorization { status in
                    cont.resume(returning: status == .authorized)
                }
            }
            if !granted {
                stepLines.append("① 引擎就緒：未授權（\(elapsed())）")
                return .notReady(
                    "尚未授權語音辨識：請到系統設定開啟本 App 的"
                    + "語音辨識權限後再測（不需麥克風權限）。"
                    + "② 文字翻譯不受影響。")
            }
        } else if authStatus != .authorized {
            stepLines.append("① 引擎就緒：未授權（\(elapsed())）")
            return .notReady(
                "語音辨識權限未開啟：請到系統設定開啟本 App 的"
                + "語音辨識權限後再測（不需麥克風權限）。"
                + "② 文字翻譯不受影響。")
        }
        stepLines.append("① 引擎就緒：Apple Speech "
            + "\(testCase.localeId) 可用（\(elapsed())）")
        if Task.isCancelled { return .cancelled }

        // ② 載入：合成測試音 buffers
        guard let voice = AVSpeechSynthesisVoice(
            language: testCase.localeId) else {
            stepLines.append("② 載入：找不到 \(testCase.localeId) "
                + "系統語音（\(elapsed())）")
            return .notReady(
                "找不到 \(testCase.localeId) 系統語音，無法合成"
                + "測試音；請到系統設定下載該語系語音後再測。"
                + "這不代表辨識引擎壞掉。")
        }
        let buffers = await synthesize(
            text: testCase.expectedText, voice: voice)
        if Task.isCancelled { return .cancelled }
        guard !buffers.isEmpty else {
            stepLines.append("② 載入：測試音合成失敗（\(elapsed())）")
            return .notReady(
                "測試音合成失敗（系統語音未回傳音訊），稍後再試；"
                + "這不代表辨識引擎壞掉。")
        }
        stepLines.append("② 載入：測試音合成完成"
            + "（\(buffers.count) 段音訊，\(elapsed())）")

        // ③ 辨識原文對照
        let recognized = await recognize(
            buffers: buffers, recognizer: recognizer)
        if Task.isCancelled { return .cancelled }
        guard let recognized = recognized, !recognized.isEmpty else {
            stepLines.append("③ 辨識：沒有辨識結果（\(elapsed())）")
            return .recognitionFailed
        }
        let judge = SelfTestCore.judgeRecognition(
            recognized: recognized, testCase: testCase)
        stepLines.append("③ 辨識原文：「\(recognized)」"
            + "（關鍵詞命中 \(judge.keywordHits)/"
            + "\(testCase.keywords.count)，相似度 "
            + String(format: "%.0f%%", judge.similarity * 100)
            + "，\(elapsed())）")
        guard judge.passed else {
            stepLines.append("③ 辨識判定：未通過（與已知答案差異過大）")
            return .recognitionFailed
        }
        stepLines.append("③ 辨識判定：通過")

        // ④ 目前翻譯引擎翻繁中
        if testCase.langCode == "zh-TW" {
            stepLines.append("④ 翻譯：中文測試句已是繁體中文，"
                + "不需送翻譯（\(elapsed())）")
            return .allPassed
        }
        guard settings.hasBackend else {
            stepLines.append("④ 翻譯：尚未設定翻譯引擎，"
                + "未判定翻譯（不算失敗，\(elapsed())）")
            return .recognitionPassedTranslationNotConfigured
        }
        stepLines.append("④ 翻譯：使用目前引擎翻譯中"
            + "（\(settings.effectiveEngineSummary)）…")
        do {
            let translated = try await TranslationService(
                settings: settings).translate(
                    recognized, targetLang: "zh-TW", purpose: .chat)
            if Task.isCancelled { return .cancelled }
            let ok = SelfTestCore.judgeTranslation(
                translated: translated, recognized: recognized,
                testCase: testCase)
            stepLines.append("④ 譯文：「\(translated)」"
                + "（\(elapsed())）")
            return ok ? .allPassed
                : .recognitionPassedTranslationFailed
        } catch {
            if Task.isCancelled { return .cancelled }
            let msg = (error as? LocalizedError)?.errorDescription
                ?? error.localizedDescription
            stepLines.append("④ 翻譯失敗：\(msg)（\(elapsed())）")
            return .recognitionPassedTranslationFailed
        }
    }

    // 系統語音合成 → PCM buffers（不播放、不存檔）
    private func synthesize(text: String,
                            voice: AVSpeechSynthesisVoice)
        async -> [AVAudioPCMBuffer] {
        let utterance = AVSpeechUtterance(string: text)
        utterance.voice = voice
        utterance.rate = AVSpeechUtteranceDefaultSpeechRate
        return await withCheckedContinuation { cont in
            var buffers: [AVAudioPCMBuffer] = []
            var resumed = false
            synthesizer.write(utterance) { buffer in
                if let pcm = buffer as? AVAudioPCMBuffer {
                    if pcm.frameLength > 0 {
                        buffers.append(pcm)
                    } else if !resumed {
                        // frameLength 0 = 合成結束
                        resumed = true
                        cont.resume(returning: buffers)
                    }
                }
            }
            // 保險逾時：合成沒回結束訊號也不卡死
            Task {
                try? await Task.sleep(nanoseconds: 15_000_000_000)
                if !resumed {
                    resumed = true
                    cont.resume(returning: buffers)
                }
            }
        }
    }

    // buffers 餵辨識（不需麥克風）；逾時 25 秒回目前最佳結果
    private func recognize(buffers: [AVAudioPCMBuffer],
                           recognizer: SFSpeechRecognizer)
        async -> String? {
        let request = SFSpeechAudioBufferRecognitionRequest()
        request.shouldReportPartialResults = true
        if recognizer.supportsOnDeviceRecognition {
            request.requiresOnDeviceRecognition = false
        }
        return await withCheckedContinuation { cont in
            var resumed = false
            var best = ""
            func finish(_ value: String?) {
                if !resumed {
                    resumed = true
                    cont.resume(returning: value)
                }
            }
            recognitionTask = recognizer.recognitionTask(
                with: request) { result, error in
                if let result = result {
                    best = result.bestTranscription.formattedString
                    if result.isFinal { finish(best) }
                }
                if error != nil {
                    finish(best.isEmpty ? nil : best)
                }
            }
            for buffer in buffers {
                request.append(buffer)
            }
            request.endAudio()
            Task {
                try? await Task.sleep(nanoseconds: 25_000_000_000)
                finish(best.isEmpty ? nil : best)
            }
        }
    }
}
