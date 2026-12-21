import Foundation

// 愛翻譯 iOS v0.4.5 — 一鍵本地模型自我測試核心邏輯（純
// Foundation，可單元測試；macOS 版直接複製本檔鏡像）。
// 測試音不內建音檔：用系統語音合成（AVSpeechSynthesizer）
// 在裝置上即時合成已知答案句子（合法自製、零體積），餵給
// Apple Speech 辨識（不需麥克風），再走目前翻譯引擎翻繁中。
// 判定分開：全部通過／辨識通過翻譯失敗／辨識失敗／未就緒；
// 翻譯未設定明示、不誤判為失敗。

public struct SelfTestCase: Equatable {
    public let id: String
    public let langCode: String        // ja / zh-TW
    public let localeId: String        // ja-JP / zh-TW（合成＋辨識）
    public let expectedText: String    // 已知答案
    public let keywords: [String]      // 辨識命中判定關鍵詞
    public let label: String
    public init(id: String, langCode: String, localeId: String,
                expectedText: String, keywords: [String],
                label: String) {
        self.id = id
        self.langCode = langCode
        self.localeId = localeId
        self.expectedText = expectedText
        self.keywords = keywords
        self.label = label
    }
    public static let all: [SelfTestCase] = [
        SelfTestCase(
            id: "ja", langCode: "ja", localeId: "ja-JP",
            expectedText: "こんにちは、今日はいい天気ですね",
            keywords: ["こんにちは", "今日", "天気"],
            label: "日文"),
        SelfTestCase(
            id: "zh", langCode: "zh-TW", localeId: "zh-TW",
            expectedText: "你好，今天天氣很好",
            keywords: ["你好", "今天", "天氣"],
            label: "中文"),
    ]
}

public enum SelfTestVerdict: Equatable {
    case allPassed                 // 辨識＋翻譯都通過
    case recognitionPassedTranslationNotConfigured  // 辨識過、翻譯未設定（不誤判）
    case recognitionPassedTranslationFailed
    case recognitionFailed
    case notReady(String)          // 引擎未就緒＋引導
    case cancelled

    public var label: String {
        switch self {
        case .allPassed: return "全部通過"
        case .recognitionPassedTranslationNotConfigured:
            return "辨識通過（翻譯未設定，未判定翻譯）"
        case .recognitionPassedTranslationFailed:
            return "辨識通過、翻譯失敗"
        case .recognitionFailed: return "辨識失敗"
        case .notReady: return "未就緒"
        case .cancelled: return "已取消"
        }
    }
}

public enum SelfTestCore {
    // 正規化：去標點空白、全半形，方便比對辨識結果
    public static func normalize(_ text: String) -> String {
        var out = ""
        for ch in text {
            if ch.isWhitespace { continue }
            if "、。！？,.!?・「」『』（）()".contains(ch) { continue }
            out.append(ch)
        }
        return out
    }

    // 辨識判定：關鍵詞命中率＋字元 bigram 相似度。
    // 合成音辨識不要求逐字相同，命中多數關鍵詞即通過。
    public static func judgeRecognition(
        recognized: String, testCase: SelfTestCase)
        -> (passed: Bool, keywordHits: Int, similarity: Double) {
        let rec = normalize(recognized)
        guard !rec.isEmpty else { return (false, 0, 0) }
        let hits = testCase.keywords.filter {
            rec.contains(normalize($0))
        }.count
        let sim = bigramSimilarity(
            rec, normalize(testCase.expectedText))
        let passed = hits >= max(1, testCase.keywords.count - 1)
            || sim >= 0.5
        return (passed, hits, sim)
    }

    public static func bigramSimilarity(_ a: String, _ b: String) -> Double {
        let ca = Array(a), cb = Array(b)
        guard ca.count > 1, cb.count > 1 else {
            return a == b && !a.isEmpty ? 1 : 0
        }
        func bigrams(_ c: [Character]) -> Set<String> {
            var out = Set<String>()
            guard c.count > 1 else { return out }
            for i in 0..<(c.count - 1) {
                out.insert(String(c[i]) + String(c[i + 1]))
            }
            return out
        }
        let sa = bigrams(ca), sb = bigrams(cb)
        let inter = sa.intersection(sb).count
        return Double(2 * inter) / Double(sa.count + sb.count)
    }

    // 翻譯判定：譯文非空、不是原文照抄、含漢字（繁中目標）。
    // 中文測試句已是繁中時不送翻譯，視為不需判定。
    public static func judgeTranslation(
        translated: String, recognized: String,
        testCase: SelfTestCase) -> Bool {
        let t = translated.trimmingCharacters(
            in: .whitespacesAndNewlines)
        guard !t.isEmpty else { return false }
        if testCase.langCode == "zh-TW" { return true }
        if normalize(t) == normalize(recognized) { return false }
        return t.unicodeScalars.contains {
            (0x4E00...0x9FFF).contains($0.value)
        }
    }

    // 總判定彙總（多個測試句）：任一未就緒且無通過→未就緒；
    // 辨識全過＋翻譯全過→全部通過；翻譯未設定不誤判。
    public static func overallVerdict(
        _ verdicts: [SelfTestVerdict]) -> SelfTestVerdict {
        if verdicts.contains(.cancelled) { return .cancelled }
        if verdicts.isEmpty {
            return .notReady("尚未執行自我測試。")
        }
        if verdicts.allSatisfy({ $0 == .allPassed }) {
            return .allPassed
        }
        let anyRecognitionFailed = verdicts.contains(.recognitionFailed)
        if anyRecognitionFailed { return .recognitionFailed }
        if verdicts.contains(.recognitionPassedTranslationFailed) {
            return .recognitionPassedTranslationFailed
        }
        if verdicts.contains(
            .recognitionPassedTranslationNotConfigured) {
            // 其餘皆通過、只有翻譯未設定未判定
            return .recognitionPassedTranslationNotConfigured
        }
        for v in verdicts {
            if case .notReady = v { return v }
        }
        return .allPassed
    }

    public static func notReadyGuidance(localeId: String) -> String {
        "① 語音轉文字引擎未就緒（\(localeId) 的 Apple Speech "
            + "目前不可用）：可能需由系統下載該語系的系統語音辨識"
            + "資產（不是翻譯模型），或尚未授權語音辨識。"
            + "下一步：到系統設定開啟語音辨識權限、連上網路後"
            + "再按一次自我測試；② 文字翻譯不受影響。"
    }
}
