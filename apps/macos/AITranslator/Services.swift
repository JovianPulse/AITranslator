import Foundation
import Combine
import Security
import AVFoundation
import Speech
import Network
import AuthenticationServices
import CryptoKit
import AppKit

// 愛翻譯 macOS v0.1.0（自 iOS v0.4.1 Services.swift 複製並適配；
// 同步方式：核心邏輯修正先改 iOS 版，再複製覆蓋本檔並重套 macOS 適配
// ——AppKit presentation anchor、AVAudioSession 條件編譯、文案平台名） — 設定、金鑰（Keychain）、翻譯後端、語音辨識、
// 聊天連線（直播／聊天重播／無聊天室三狀態）、免金鑰搜尋、登入發言。
// 同步 Android v1.6.12／v1.6.13，Swift 自行實作，不碰 GPL。
// 邊界：macOS 版不能直接連 Muse（Muse 沒有給 App 用的公開 API）；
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

    // v0.1.5：回傳是否真的寫入。先前忽略 SecItemAdd 結果，
    // 寫入失敗介面仍顯示已設定、重啟後金鑰消失卻無提示。
    @discardableResult
    static func save(_ value: String, account: String) -> Bool {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
        ]
        SecItemDelete(query as CFDictionary)
        if value.isEmpty {
            return load(account: account).isEmpty
        }
        var add = query
        add[kSecValueData as String] = Data(value.utf8)
        add[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlock
        guard SecItemAdd(add as CFDictionary, nil) == errSecSuccess
        else { return false }
        // 讀回驗證：寫入後讀不到就不算保存成功
        return load(account: account) == value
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

// ---------- 辨識活動互斥（v0.1.6 自我測試） ----------
// 系統音訊／麥克風辨識與一鍵自我測試共用同一引擎資源，
// 同時跑會互相干擾；以計數登記，任一方進行中另一方拒絕
// 啟動並白話說明，不靜默衝突。
public enum RecognitionActivity {
    private static var count = 0
    public static var isActive: Bool { count > 0 }
    public static func begin() { count += 1 }
    public static func end() { count = max(0, count - 1) }
}

// ---------- 設定 ----------
public enum BackendType: String, CaseIterable {
    case none
    case openAICompatible
    case windowsLocal
    // v0.4.0 可選範本（非預設）：Bilibili Index-Translate 免費
    // 公開 API，免金鑰、非 SLA、文字送 Bilibili，失敗退回既有後端。
    case indexTranslate

    public var label: String {
        switch self {
        case .none: return "未設定（只顯示原文）"
        case .openAICompatible: return "OpenAI 相容端點"
        case .windowsLocal: return "Windows 本地版（區網）"
        case .indexTranslate:
            return BilibiliCore.indexTranslateTemplateName
        }
    }
}


// ---------- 兩步管線文案（iOS／macOS 同步，改一邊須同步另一邊） ----------
// ① 語音轉文字（辨識）與 ② 文字翻譯是兩件事：雲端翻譯只翻文字、
// 不需下載模型；Apple Speech 是系統辨識服務，缺語系時要下載的是
// 系統語音辨識資產，不是翻譯模型。官方字幕／聊天／彈幕／搜尋結果／
// 純文字不經語音辨識，不得被辨識資產提示擋住。
public enum PipelineCopy {
    public static let recognitionStep =
        "① 語音轉文字（辨識）：Apple Speech；缺語系時下載的是系統語音辨識資產，不是翻譯模型。"
    public static let ocrNote =
        "圖片文字：Apple Vision 本機 OCR（免下載），不使用語音辨識。"
    public static let textOnlyPathsNote =
        "官方字幕、聊天／彈幕、搜尋結果、純文字直接翻譯，不經 ① 語音辨識。"
    public static let speechUnavailable =
        "此語系 Apple Speech 不可用（可能需下載系統語音辨識資產，不是翻譯模型）；② 文字翻譯不受影響。"
    public static func translationDownloadNote(_ type: BackendType) -> String {
        switch type {
        case .none:
            return "② 文字翻譯：未設定；雲端翻譯不需下載模型。"
        case .openAICompatible:
            return "② 文字翻譯：雲端（OpenAI 相容），不需下載模型。"
        case .indexTranslate:
            return "② 文字翻譯：B站 AI（雲端），不需下載模型、免金鑰。"
        case .windowsLocal:
            return "② 文字翻譯：Windows 本地版（區網）；本裝置不需下載翻譯模型。"
        }
    }
    public static func twoStepNote(_ type: BackendType) -> String {
        recognitionStep + translationDownloadNote(type)
    }
}



// ---------- 翻譯延遲診斷（iOS／macOS 同步） ----------
// 「翻譯略延遲」要能分清是斷句等待、排隊還是後端本身慢：記錄
// 每次單句翻譯的總耗時（自送出到譯文回來，含 Index 併發 1 排隊）
// 與近 20 次平均，介面顯示在系統音訊字幕旁。只記耗時不記內容。
public struct TranslationLatencyStats {
    public private(set) var samples: [Double] = []
    public private(set) var lastSeconds: Double = 0
    public private(set) var lastPurpose: String = ""
    public private(set) var failures: Int = 0
    public init() {}
    public var averageSeconds: Double {
        samples.isEmpty ? 0
            : samples.reduce(0, +) / Double(samples.count)
    }
    public mutating func record(seconds: Double, purpose: String,
                                success: Bool) {
        lastSeconds = max(0, seconds)
        lastPurpose = purpose
        if success {
            samples.append(lastSeconds)
            if samples.count > 20 {
                samples.removeFirst(samples.count - 20)
            }
        } else {
            failures += 1
        }
    }
    public var summary: String {
        if samples.isEmpty && failures == 0 {
            return "翻譯延遲：尚無紀錄（翻譯第一句後顯示耗時）"
        }
        var text = "翻譯延遲：上一句（\(lastPurpose)）"
            + String(format: "%.1f", lastSeconds) + " 秒"
        if !samples.isEmpty {
            text += "・近 \(samples.count) 句平均 "
                + String(format: "%.1f", averageSeconds) + " 秒"
        }
        if failures > 0 { text += "・失敗 \(failures) 次" }
        if averageSeconds >= 4 {
            text += "（偏慢：多半是雲端後端／Index 排隊，"
                + "可換後端或關雙軌精修）"
        }
        return text
    }
}

@MainActor
public final class TranslationDiagnostics: ObservableObject {
    public static let shared = TranslationDiagnostics()
    @Published public private(set) var summary: String =
        TranslationLatencyStats().summary
    private var stats = TranslationLatencyStats()
    public init() {}
    public func record(seconds: Double,
                       purpose: BilibiliCore.IndexPurpose,
                       success: Bool) {
        let label: String
        switch purpose {
        case .chat: label = "聊天"
        case .subtitle: label = "字幕"
        case .image: label = "圖文"
        }
        stats.record(seconds: seconds, purpose: label,
                     success: success)
        summary = stats.summary
    }
}

// ---------- 無聲／幻覺字幕門檻（iOS／macOS 同步） ----------
// 播放器錯誤頁／暫停／DRM 靜音時音量接近 0，Apple Speech 仍可能
// 對噪聲吐出日文亂碼幻覺。對策：音量過低的音訊不送辨識（帶
// hangover，句中短停頓不切斷），且低信心＋重複的辨識結果丟棄。
public struct AudioGate {
    public static let silenceRMS: Float = 0.0015   // 約 -56 dBFS
    public static let hangoverBuffers = 4          // 約 1 秒（0.25 秒/段）
    private var hangover = 0
    public private(set) var silentBuffers = 0
    public init() {}
    public mutating func shouldFeed(rms: Float) -> Bool {
        if rms >= Self.silenceRMS {
            hangover = Self.hangoverBuffers
            silentBuffers = 0
            return true
        }
        silentBuffers += 1
        if hangover > 0 { hangover -= 1; return true }
        return false
    }
    public mutating func reset() { hangover = 0; silentBuffers = 0 }

    public static func rmsFloat(_ samples: [Float]) -> Float {
        guard !samples.isEmpty else { return 0 }
        var sum: Float = 0
        for v in samples { sum += v * v }
        return (sum / Float(samples.count)).squareRoot()
    }

    // 平均信心 0 表示系統未提供信心，不單獨丟棄；低信心且
    // （重複率高或過長）才判幻覺，避免誤殺正常小聲說話。
    public static func isLikelyHallucination(
        text: String, avgConfidence: Float) -> Bool {
        let t = text.trimmingCharacters(in: .whitespacesAndNewlines)
        if t.isEmpty { return true }
        guard avgConfidence > 0, avgConfidence < 0.25 else {
            return false
        }
        let chars = Array(t.filter { !$0.isWhitespace })
        guard chars.count >= 4 else { return true }
        let unique = Set(chars).count
        let repetition = 1.0 - Double(unique) / Double(chars.count)
        if repetition > 0.6 { return true }
        // 同一短語連續重複（幻覺常見：同じ同じ同じ…）
        for len in 1...4 where chars.count >= len * 3 {
            let unit = Array(chars.prefix(len))
            var repeated = true
            for i in 0..<(len * 3) where chars[i] != unit[i % len] {
                repeated = false; break
            }
            if repeated { return true }
        }
        return avgConfidence < 0.12 && chars.count >= 12
    }

    public static func avgConfidence(
        _ confidences: [Float]) -> Float {
        let valid = confidences.filter { $0 > 0 }
        guard !valid.isEmpty else { return 0 }
        return valid.reduce(0, +) / Float(valid.count)
    }
}

// ---------- 斷句管線（iOS／macOS 同步，改一邊須同步另一邊） ----------
// Apple Speech partial 只顯示未完句、不翻譯；定稿以「句末標點＋停頓
// 約 0.8 秒＋最大累積約 7 秒」為準，不每段強制成句。短碎片與連接詞
// 結尾（日文は・が・を・に・て形、中文因為／但是／所以等）延續合併，
// 直到下一段或最大等待。只套用語音辨識路徑（系統音訊／對話／語音），
// 官方字幕／聊天／彈幕／搜尋／純文字不套用。
public struct SpeechSegment: Equatable {
    public let text: String
    public let reason: String   // 句末標點／停頓／最大等待／停止定稿
    public let waitedSeconds: Double
    public let context: [String]  // 前 1–2 句（只供理解，不重翻）
}
public struct SentenceSegmenter {
    public static let pauseSeconds = 0.8
    public static let maxWaitSeconds = 7.0
    private var pending = ""       // 已定稿但未成句的累積（碎片合併）
    private var current = ""       // 目前辨識任務的 partial 全文
    private var pendingSince: Double?
    private var lastChangeAt: Double = 0
    public private(set) var finalized: [String] = []
    public init() {}
    public var partialText: String {
        Self.join(pending, current, stripTerminal: true)
    }
    public var displayText: String {
        Self.join(finalized.joined(separator: " "), partialText,
                  stripTerminal: false)
    }
    public var diagnostic: String {
        if partialText.isEmpty { return "斷句：等待語音" }
        if Self.endsWithContinuation(partialText) {
            return "斷句：連接詞／助詞結尾，延續合併中（最長等 \(Int(Self.maxWaitSeconds)) 秒）"
        }
        if Self.isShortFragment(partialText) {
            return "斷句：短碎片，合併下一段中（最長等 \(Int(Self.maxWaitSeconds)) 秒）"
        }
        return "斷句：未完句顯示中，停頓 \(Self.pauseSeconds) 秒或句末標點定稿"
    }
    private static func join(_ a: String, _ b: String,
                             stripTerminal: Bool) -> String {
        let x = a.trimmingCharacters(in: .whitespacesAndNewlines)
        let y = b.trimmingCharacters(in: .whitespacesAndNewlines)
        if x.isEmpty { return y }
        if y.isEmpty { return x }
        let needSpace = x.last.map { $0.isASCII && $0.isLetter } ?? false
            || (y.first.map { $0.isASCII && $0.isLetter } ?? false)
        let head = stripTerminal
            ? SubtitlePunctuation.stripForcedTerminal(x) : x
        return head + (needSpace ? " " : "") + y
    }
    private mutating func emit(_ text: String, reason: String,
                               now: Double) -> SpeechSegment {
        let seg = SpeechSegment(
            text: text, reason: reason,
            waitedSeconds: max(0, now - (pendingSince ?? now)),
            context: Array(finalized.suffix(2)))
        finalized.append(text)
        return seg
    }
    /// 餵入辨識結果（partial 為目前任務累積全文）。回傳新定稿句。
    public mutating func ingest(_ text: String, isFinal: Bool,
                                now: Double) -> [SpeechSegment] {
        let t = text.trimmingCharacters(in: .whitespacesAndNewlines)
        if t != current { lastChangeAt = now }
        current = t
        if pendingSince == nil && !partialText.isEmpty {
            pendingSince = now
        }
        var out: [SpeechSegment] = []
        // 句末標點後已有後續文字＝該句已穩定，立即定稿（不等停頓）
        while let (sentence, rest) = Self.splitFirstSentence(partialText),
              !rest.isEmpty {
            out.append(emit(sentence, reason: "句末標點", now: now))
            pending = rest
            current = ""
            pendingSince = now
        }
        if isFinal {
            pending = partialText
            current = ""
            // 定稿段尾若是完整句（標點結尾且非連接詞）直接定稿；
            // 否則留待停頓／合併，不強制成句。
            if Self.endsWithSentencePunctuation(pending)
                && !Self.endsWithContinuation(pending) {
                while let (sentence, rest) =
                        Self.splitFirstSentence(pending) {
                    out.append(emit(sentence, reason: "句末標點",
                                    now: now))
                    pending = rest
                }
                if pending.isEmpty { pendingSince = nil }
            }
        }
        return out
    }
    /// 週期呼叫：停頓或最大等待到期時定稿未完句。
    public mutating func tick(now: Double) -> [SpeechSegment] {
        let text = partialText
        guard !text.isEmpty, let since = pendingSince else { return [] }
        let maxed = now - since >= Self.maxWaitSeconds
        let paused = now - lastChangeAt >= Self.pauseSeconds
        let hold = Self.endsWithContinuation(text)
            || Self.isShortFragment(text)
        guard maxed || (paused && !hold) else { return [] }
        pending = ""; current = ""; pendingSince = nil
        return [emit(text, reason: maxed ? "最大等待" : "停頓", now: now)]
    }
    /// 使用者停止時定稿剩餘文字（完整句進逐字稿）。
    public mutating func flush(now: Double) -> [SpeechSegment] {
        let text = partialText
        guard !text.isEmpty else { return [] }
        pending = ""; current = ""; pendingSince = nil
        return [emit(text, reason: "停止定稿", now: now)]
    }
    public mutating func reset() {
        pending = ""; current = ""; pendingSince = nil; finalized = []
    }
    static func splitFirstSentence(_ text: String)
        -> (String, String)? {
        let enders: Set<Character> = ["。", "！", "？", "!", "?", "…"]
        var idx = text.startIndex
        while idx < text.endIndex {
            let ch = text[idx]
            if enders.contains(ch)
                || (ch == "." && text.distance(
                    from: text.startIndex, to: idx) > 2) {
                var end = text.index(after: idx)
                while end < text.endIndex
                        && "」』）)\"'".contains(text[end]) {
                    end = text.index(after: end)
                }
                let sentence = String(text[..<end])
                    .trimmingCharacters(in: .whitespaces)
                let rest = String(text[end...])
                    .trimmingCharacters(in: .whitespaces)
                if sentence.count >= 2 { return (sentence, rest) }
            }
            idx = text.index(after: idx)
        }
        return nil
    }
    static func endsWithSentencePunctuation(_ text: String) -> Bool {
        guard let last = text.trimmingCharacters(
            in: .whitespaces).last else { return false }
        return "。！？!?…".contains(last)
    }
    static func isShortFragment(_ text: String) -> Bool {
        let t = text.trimmingCharacters(in: .whitespacesAndNewlines)
        if t.contains(" ") {
            return t.split(separator: " ").count < 3
        }
        return t.count < 6
    }
    static func endsWithContinuation(_ text: String) -> Bool {
        let t = text.trimmingCharacters(
            in: .whitespacesAndNewlines)
            .trimmingCharacters(in: CharacterSet(charactersIn: "、，,"))
        let ja = ["は", "が", "を", "に", "へ", "と", "で", "や", "も",
                  "て", "し", "けど", "から", "ので", "のに", "ながら",
                  "たり", "つつ", "ば", "たら", "ても", "てもら",
                  "について", "として", "にとって"]
        let zh = ["因為", "但是", "所以", "而且", "然後", "如果", "雖然",
                  "不過", "就是", "那個", "這個", "的", "和", "與",
                  "跟", "把", "被", "在", "是", "會", "要", "想",
                  "可以", "因為這樣", "然後呢"]
        let en = [" and", " but", " so", " because", " the", " a",
                  " to", " of", " if", " when", " that"]
        let lower = t.lowercased()
        return ja.contains { t.hasSuffix($0) }
            || zh.contains { t.hasSuffix($0) }
            || en.contains { lower.hasSuffix($0) }
    }
    /// 上下文 prompt：只翻新句，前文僅供理解與術語一致。
    public static func contextInstruction(context: [String]) -> String {
        guard !context.isEmpty else { return "" }
        return "\n未完句不要補成完整句、不要加句尾句點（。或 .），保留原語氣與問號／驚嘆。"
            + "\n前文（僅供理解代詞、省略與術語一致，不要翻譯、不要重複輸出前文）：\n"
            + context.joined(separator: "\n")
            + "\n只輸出新句的譯文。"
    }
}
/// 字幕顯示：語意斷行、最多兩行（逐字稿保留完整句，不在此截斷）。
public enum SubtitleWrap {
    public static func wrap(_ text: String,
                            maxCharsPerLine: Int = 20) -> String {
        let t = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard t.count > maxCharsPerLine else { return t }
        let chars = Array(t)
        let mid = chars.count / 2
        var best: Int? = nil
        for i in chars.indices where i > 4 && i < chars.count - 4 {
            if "、，,。！？!?；;：: ".contains(chars[i]) {
                if best == nil
                    || abs(i - mid) < abs((best ?? mid) - mid) {
                    best = i
                }
            }
        }
        let cut = (best.map { $0 + 1 }) ?? min(maxCharsPerLine,
                                               chars.count - 1)
        return String(chars[..<cut]).trimmingCharacters(in: .whitespaces)
            + "\n"
            + String(chars[cut...]).trimmingCharacters(in: .whitespaces)
    }
    public static let minDwellSeconds = 1.2
}
/// 字幕標點顯示層：移除強制句尾「。」/「.」，問號／驚嘆／省略號保留；
/// 逐字稿與匯出保留完整標點（不經此處理）。小數點與縮寫不誤刪。
public enum SubtitlePunctuation {
    public static func display(_ text: String) -> String {
        var t = text.trimmingCharacters(in: .whitespacesAndNewlines)
        while t.hasSuffix("。") { t.removeLast() }
        if t.hasSuffix(".") && !t.hasSuffix("..") {
            let before = t.dropLast().last
            let isDecimal = before?.isNumber ?? false
            let isAbbreviation = before.map {
                $0.isUppercase && $0.isASCII
            } ?? false
            if !isDecimal && !isAbbreviation { t.removeLast() }
        }
        return t.trimmingCharacters(in: .whitespaces)
    }
    /// 碎片合併前去除前段強制句尾句點，避免假句點夾在句中。
    public static func stripForcedTerminal(_ text: String) -> String {
        display(text)
    }
}

// ---------- 繁體中文（台灣）保障（iOS／macOS 同步） ----------
// 目標 zh-TW 時所有雲端翻譯結果必經此後處理：Apple 系統 Hans-Hant
// 轉換（系統內建、免下載、無第三方授權問題；不引入 OpenCC 函式庫）
// ＋台灣詞彙表。zh-CN 目標不轉換；原文不經此處理。
public enum TraditionalChinese {
    public private(set) static var lastDiagnostic: String = ""
    static let taiwanVocabulary: [(String, String)] = [
        ("軟件", "軟體"), ("視頻", "影片"), ("網絡", "網路"),
        ("信息", "資訊"), ("數據", "資料"), ("服務器", "伺服器"),
        ("用戶", "使用者"), ("屏幕", "螢幕"), ("鼠標", "滑鼠"),
        ("硬盤", "硬碟"), ("內存", "記憶體"), ("程序", "程式"),
        ("代碼", "程式碼"), ("文件夾", "資料夾"), ("默認", "預設"),
        ("質量", "品質"), ("點贊", "按讚"), ("關注", "追蹤"),
        ("訂閱", "訂閱"), ("頻道", "頻道"), ("評論", "留言"),
        ("搜索", "搜尋"), ("識別", "辨識"), ("截圖", "截圖"),
        ("打印", "列印"), ("複製", "複製"), ("粘貼", "貼上"),
        ("剪切", "剪下"), ("保存", "儲存"), ("刪除", "刪除"),
        ("創建", "建立"), ("打開", "開啟"), ("關閉", "關閉"),
        ("設置", "設定"), ("選項", "選項"), ("菜單", "選單"),
        ("窗口", "視窗"), ("界面", "介面"), ("登錄", "登入"),
        ("註冊", "註冊"), ("賬號", "帳號"), ("密碼", "密碼"),
        ("在線", "線上"), ("離線", "離線"), ("鏈接", "連結"),
        ("分享", "分享"), ("轉發", "轉發"), ("粉絲", "粉絲"),
        ("主播", "主播"), ("觀眾", "觀眾"), ("直播間", "直播間"),
        ("彈幕", "彈幕"), ("字幕", "字幕"), ("翻譯", "翻譯"),
        ("語音", "語音"), ("畫面", "畫面"), ("圖片", "圖片"),
        ("手機", "手機"), ("電腦", "電腦"), ("電視", "電視"),
        ("電影", "電影"), ("音樂", "音樂"), ("遊戲", "遊戲"),
        ("質量", "品質"), ("進行", "進行"), ("喜歡", "喜歡"), ("謝謝", "謝謝"),
        ("什麼", "什麼"), ("怎麼", "怎麼"), ("還有", "還有"),
        ("沒有", "沒有"), ("我們", "我們"), ("他們", "他們"),
        ("這個", "這個"), ("那個", "那個"), ("時間", "時間"),
        ("問題", "問題"), ("開始", "開始"), ("結束", "結束"),
        ("覺得", "覺得"), ("語言", "語言"), ("學習", "學習"),
        ("韓國", "韓國"), ("美國", "美國"), ("英國", "英國"),
        ("法國", "法國"), ("德國", "德國"), ("台灣", "台灣"),
        ("中國", "中國"), ("日本", "日本"), ("朋友", "朋友"),
        ("視頻網站", "影音網站"), ("短視頻", "短影音"),
        ("人工智能", "人工智慧"), ("機器學習", "機器學習"),
        ("雲計算", "雲端運算"), ("大數據", "大數據"),
        ("互聯網", "網際網路"), ("網站", "網站"), ("網頁", "網頁"),
        ("瀏覽器", "瀏覽器"), ("應用程序", "應用程式"),
        ("操作系統", "作業系統"), ("硬件", "硬體"), ("軟件包", "軟體包"),
        ("鼠標墊", "滑鼠墊"), ("鍵盤", "鍵盤"), ("耳機", "耳機"),
        ("麥克風", "麥克風"), ("攝像頭", "攝影機"), ("錄像", "錄影"),
        ("拍照", "拍照"), ("照片", "照片"), ("相冊", "相簿"),
        ("短信", "簡訊"), ("郵件", "郵件"), ("電話", "電話"),
        ("地址", "地址"), ("位置", "位置"), ("地圖", "地圖"),
        ("導航", "導航"), ("交通", "交通"), ("天氣", "天氣"),
        ("新聞", "新聞"), ("廣告", "廣告"), ("價格", "價格"),
        ("免費", "免費"), ("付費", "付費"), ("購買", "購買"),
        ("銷售", "銷售"), ("產品", "產品"), ("服務", "服務"),
        ("公司", "公司"), ("學校", "學校"), ("老師", "老師"),
        ("學生", "學生"), ("孩子", "孩子"), ("媽媽", "媽媽"),
        ("爸爸", "爸爸"), ("哥哥", "哥哥"), ("姐姐", "姐姐"),
        ("弟弟", "弟弟"), ("妹妹", "妹妹"),
        // 簡體詞彙先轉繁體字形再套台灣詞（順序：長詞優先在 normalize 排序）
        ("软件", "軟體"), ("视频", "影片"), ("网络", "網路"),
        ("信息", "資訊"), ("数据", "資料"), ("服务器", "伺服器"),
        ("用户", "使用者"), ("屏幕", "螢幕"), ("鼠标", "滑鼠"),
        ("硬盘", "硬碟"), ("内存", "記憶體"), ("程序", "程式"),
        ("代码", "程式碼"), ("文件夹", "資料夾"), ("默认", "預設"),
        ("质量", "品質"), ("点赞", "按讚"), ("关注", "追蹤"),
        ("搜索", "搜尋"), ("识别", "辨識"),
        ("打印", "列印"), ("粘贴", "貼上"), ("剪切", "剪下"),
        ("保存", "儲存"), ("创建", "建立"), ("打开", "開啟"),
        ("设置", "設定"), ("菜单", "選單"), ("窗口", "視窗"),
        ("界面", "介面"), ("登录", "登入"), ("账号", "帳號"),
        ("在线", "線上"), ("链接", "連結"), ("观众", "觀眾"),
        ("粉丝", "粉絲"), ("手机", "手機"), ("电脑", "電腦"),
        ("电视", "電視"), ("电影", "電影"), ("音乐", "音樂"),
        ("游戏", "遊戲"), ("通过", "透過"), ("喜欢", "喜歡"),
        ("谢谢", "謝謝"), ("什么", "什麼"), ("怎么", "怎麼"),
        ("还有", "還有"), ("没有", "沒有"), ("我们", "我們"),
        ("他们", "他們"), ("这个", "這個"), ("那个", "那個"),
        ("时间", "時間"), ("问题", "問題"), ("开始", "開始"),
        ("结束", "結束"), ("觉得", "覺得"), ("语言", "語言"),
        ("学习", "學習"), ("韩国", "韓國"), ("美国", "美國"),
        ("英国", "英國"), ("法国", "法國"), ("德国", "德國"),
        ("台湾", "台灣"), ("中国", "中國"), ("人工智能", "人工智慧"),
        ("互联网", "網際網路"), ("应用程序", "應用程式"),
        ("操作系统", "作業系統"), ("硬件", "硬體"),
        ("摄像头", "攝影機"), ("录像", "錄影"), ("相册", "相簿"),
        ("短信", "簡訊"), ("导航", "導航"), ("天气", "天氣"),
        ("新闻", "新聞"), ("广告", "廣告"), ("价格", "價格"),
        ("免费", "免費"), ("付费", "付費"), ("购买", "購買"),
        ("销售", "銷售"), ("产品", "產品"), ("服务", "服務"),
        ("学校", "學校"), ("老师", "老師"), ("学生", "學生"),
        ("妈妈", "媽媽"), ("视频网站", "影音網站"),
        ("短视频", "短影音"), ("云计算", "雲端運算"),
    ]
    /// 簡體專用字（繁體不用此形）：偵測後處理是否仍殘留簡體。
    static let simplifiedOnly = Set(
        "这么们个为与时过还进远运达选适遗邓郑刘张陈杨黄吴徐孙朱罗谢韩冯萧许吕苏卢蒋贾魏薛叶阎钟姜谭邹陆顾龙万钱汤贺赖龚国爱华东车马风云电头买卖书长门问间关开听见说话语读谁识证评词试诚询该详误诱请诸课调谈谊谋谎谓谣谦谨谬谱谴贝贞负贡财责贤败账货质贩贪贫贬购贮贯贰贱贴贵贷贸费贼贿赁赂赃资赊赋赌赎赏赐赘赚赛赞赠赡赢赣软视频网资讯数务户屏鼠硬盘内码档默认质点赞关搜识别截图打印粘贴剪创设菜单窗界登录账线链观丝机脑视乐戏过欢谢么怎还么没时问题开结觉语学习韩美英法德湾国")
    public static func containsSimplifiedOnly(_ text: String) -> Bool {
        text.contains { simplifiedOnly.contains($0) }
    }
    public static func normalize(_ text: String,
                                 targetLang: String) -> String {
        guard targetLang == "zh-TW" else { return text }
        var out = text
        // 保護「台灣」：Hans-Hant 可能把台→臺誤轉成「臺灣」；
        // 本 App 台灣用語一律「台灣」，先佔位、後還原，
        // 模型輸出「臺灣」也統一回「台灣」。
        out = out.replacingOccurrences(of: "臺灣", with: "台灣")
        let taiwanPlaceholder = "\u{E000}TW\u{E001}"
        out = out.replacingOccurrences(
            of: "台灣", with: taiwanPlaceholder)
        // 長詞優先，避免短詞先替換破壞長詞
        for (from, to) in taiwanVocabulary
            .sorted(by: { $0.0.count > $1.0.count }) where from != to {
            out = out.replacingOccurrences(of: from, with: to)
        }
        out = out.applyingTransform(
            StringTransform(rawValue: "Hans-Hant"), reverse: false)
            ?? out
        for (from, to) in taiwanVocabulary
            .sorted(by: { $0.0.count > $1.0.count }) where from != to {
            out = out.replacingOccurrences(of: from, with: to)
        }
        out = out.replacingOccurrences(
            of: taiwanPlaceholder, with: "台灣")
        out = out.replacingOccurrences(of: "臺灣", with: "台灣")
        if containsSimplifiedOnly(out) {
            lastDiagnostic =
                "繁體保障：後處理後仍偵測到簡體專用字，已加強 prompt 重試一次；若仍出現請回報樣句。"
        } else if BilibiliCore.containsCantonese(out) {
            lastDiagnostic =
                "繁體保障：譯文仍有粵語書面語字詞，已加強 prompt 重試一次；若仍出現請回報樣句。"
        }
        return out
    }
    public static let promptRequirement =
        "輸出必須是繁體中文（台灣）——嚴禁簡體字、嚴禁簡體中文詞彙"
        + "（例如軟體不是软件、影片不是视频、網路不是网络），"
        + "嚴禁粵語書面語（不要用嘅、咗、喺、唔係等粵語字詞）；"
        + "每一個漢字都要用繁體字形，台灣寫作「台灣」。"
}

// 雲端供應商範本（v0.1.5）：只預填端點，金鑰／模型由使用者
// 填（本地端點免金鑰）；套用後讀回驗證，失敗明示、不假裝。
public struct CloudProviderPreset: Identifiable {
    public let id: String
    public let name: String
    public let endpoint: String
    public let note: String
    public static let all: [CloudProviderPreset] = [
        CloudProviderPreset(
            id: "openai", name: "OpenAI",
            endpoint: "https://api.openai.com/v1",
            note: "需自備 API 金鑰（存 Keychain、遮罩）"),
        CloudProviderPreset(
            id: "openrouter", name: "OpenRouter",
            endpoint: "https://openrouter.ai/api/v1",
            note: "需自備 API 金鑰（存 Keychain、遮罩）"),
        CloudProviderPreset(
            id: "ollama", name: "Ollama（自己電腦）",
            endpoint: "http://192.168.1.10:11434/v1",
            note: "IP 改成自己電腦區網 IP；本地端點免金鑰"),
        CloudProviderPreset(
            id: "lmstudio", name: "LM Studio（自己電腦）",
            endpoint: "http://192.168.1.10:1234/v1",
            note: "IP 改成自己電腦區網 IP；本地端點免金鑰"),
    ]
}

public final class SettingsStore: ObservableObject {
    // 保存失敗明示（v0.1.5）：Keychain／UserDefaults 寫入或
    // 讀回驗證失敗時顯示，不再看起來已設定、實際用舊設定。
    @Published public var lastSaveError: String = ""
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
        didSet {
            if !KeychainStore.save(apiKey, account: "apiKey") {
                lastSaveError = "金鑰保存失敗，請重新輸入。"
            } else if lastSaveError.hasPrefix("金鑰保存失敗") {
                lastSaveError = ""
            }
        }
    }
    @Published public var lanToken: String {
        didSet {
            if !KeychainStore.save(lanToken, account: "lanToken") {
                lastSaveError = "金鑰保存失敗，請重新輸入。"
            } else if lastSaveError.hasPrefix("金鑰保存失敗") {
                lastSaveError = ""
            }
        }
    }
    // 發言三條路：自建 Client ID（不內建共用 ID）；token 存 Keychain。
    @Published public var googleClientId: String {
        didSet { UserDefaults.standard.set(googleClientId, forKey: "googleClientId") }
    }
    @Published public var twitchClientId: String {
        didSet { UserDefaults.standard.set(twitchClientId, forKey: "twitchClientId") }
    }
    // 搜尋官方 API 金鑰備援（選填，Keychain 保存、遮罩顯示）
    @Published public var ytApiKey: String {
        didSet {
            if !KeychainStore.save(ytApiKey, account: "ytApiKey") {
                lastSaveError = "金鑰保存失敗，請重新輸入。"
            } else if lastSaveError.hasPrefix("金鑰保存失敗") {
                lastSaveError = ""
            }
        }
    }
    @Published public var chatFontSize: Double {
        didSet { UserDefaults.standard.set(chatFontSize, forKey: "chatFontSize") }
    }
    @Published public var chatPanelHeightIdx: Int {
        didSet { UserDefaults.standard.set(chatPanelHeightIdx, forKey: "chatPanelHeightIdx") }
    }
    // 全螢幕（橫向 App 內畫面）聊天疊加
    @Published public var overlayEnabled: Bool {
        didSet { UserDefaults.standard.set(overlayEnabled, forKey: "chatOverlayEnabled") }
    }
    @Published public var overlayAlphaIdx: Int {
        didSet { UserDefaults.standard.set(overlayAlphaIdx, forKey: "chatOverlayAlphaIdx") }
    }
    @Published public var overlayFontSize: Double {
        didSet { UserDefaults.standard.set(overlayFontSize, forKey: "chatOverlayFontSize") }
    }
    // 免金鑰搜尋
    @Published public var searchLiveOnly: Bool {
        didSet { UserDefaults.standard.set(searchLiveOnly, forKey: "searchLiveOnly") }
    }
    @Published public var searchPlatformIdx: Int {
        didSet { UserDefaults.standard.set(searchPlatformIdx, forKey: "searchPlatformIdx") }
    }
    @Published public var searchSortIdx: Int {
        didSet { UserDefaults.standard.set(searchSortIdx, forKey: "searchSortIdx") }
    }
    @Published public var searchHistory: [String] {
        didSet { UserDefaults.standard.set(searchHistory, forKey: "searchHistory") }
    }
    // 發言翻譯
    @Published public var chatSendLang: String {
        didSet { UserDefaults.standard.set(chatSendLang, forKey: "chatSendLang") }
    }
    @Published public var chatSendTranslate: Bool {
        didSet { UserDefaults.standard.set(chatSendTranslate, forKey: "chatSendTranslate") }
    }
    @Published public var replayFollow: Bool {
        didSet { UserDefaults.standard.set(replayFollow, forKey: "chatReplayFollow") }
    }
    // v0.2.1 同步 Android v1.6.14：翻譯字幕顯示偏好（播放器左上
    // 「字幕：開/關」，記住偏好；隱藏只藏 App 翻譯字幕疊加，
    // 聊天面板不受影響；官方字幕在播放器內 CC 控制，App 無法代切）
    @Published public var subtitleVisible: Bool {
        didSet { UserDefaults.standard.set(subtitleVisible,
                                           forKey: "subtitleVisible") }
    }
    // 搜尋預設收合（播放後自動收合），偏好記住
    @Published public var searchCollapsed: Bool {
        didSet { UserDefaults.standard.set(searchCollapsed,
                                           forKey: "searchCollapsed") }
    }
    // v0.4.0 Bilibili：彈幕開關（官方外鏈播放器 danmaku 參數，
    // 偏好記住）、搜尋類型（0 影片／1 直播／2 番劇）。
    // searchPlatformIdx：0 YouTube／1 Twitch／2 Bilibili。
    @Published public var biliDanmaku: Bool {
        didSet { UserDefaults.standard.set(biliDanmaku,
                                           forKey: "biliDanmaku") }
    }
    @Published public var biliSearchTypeIdx: Int {
        didSet { UserDefaults.standard.set(biliSearchTypeIdx,
                                           forKey: "biliSearchTypeIdx") }
    }
    // 雙軌精修開關（只有已啟用 Index 範本才送出精修）
    @Published public var refineEnabled: Bool {
        didSet { UserDefaults.standard.set(refineEnabled,
                                           forKey: "refineEnabled") }
    }
    // 翻譯術語表（每行「原文=譯文」），字幕／聊天 prompt 套用
    @Published public var translationGlossary: String {
        didSet { UserDefaults.standard.set(translationGlossary,
                                           forKey: "translationGlossary") }
    }
    // PLaMo/Hy-MT3 範本（非預設，不改 ① 辨識）：範本 id＋套用前
    // 原引擎快照（停用還原／失敗退回用）；金鑰只存 Keychain。
    @Published public var translateTemplateId: String {
        didSet { UserDefaults.standard.set(translateTemplateId,
                                           forKey: "translateTemplateId") }
    }
    @Published public var prevBackendRaw: String {
        didSet { UserDefaults.standard.set(prevBackendRaw,
                                           forKey: "prevBackendRaw") }
    }
    @Published public var prevEndpoint: String {
        didSet { UserDefaults.standard.set(prevEndpoint,
                                           forKey: "prevEndpoint") }
    }
    @Published public var prevModel: String {
        didSet { UserDefaults.standard.set(prevModel,
                                           forKey: "prevModel") }
    }
    // 最近一次範本失敗退回明示（介面顯示，不持久化）
    @Published public var lastFallbackNote: String = ""
    // 畫面翻面方向（v0.1.6）：0 正常／1 180°／2 左右鏡像，
    // 記住偏好；離開影片頁畫面還原、下次自動套用。
    @Published public var displayFlipMode: Int {
        didSet { UserDefaults.standard.set(displayFlipMode,
                                           forKey: "displayFlipMode") }
    }
    public var flipMode: DisplayFlipMode {
        DisplayFlipMode(rawValue: displayFlipMode) ?? .normal
    }
    public func cycleFlipMode() {
        displayFlipMode = flipMode.next.rawValue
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
        googleClientId = d.string(forKey: "googleClientId") ?? ""
        twitchClientId = d.string(forKey: "twitchClientId") ?? ""
        ytApiKey = KeychainStore.load(account: "ytApiKey")
        chatFontSize = d.object(forKey: "chatFontSize") as? Double ?? 14
        chatPanelHeightIdx = d.object(forKey: "chatPanelHeightIdx") as? Int ?? 1
        overlayEnabled = d.object(forKey: "chatOverlayEnabled") as? Bool ?? true
        overlayAlphaIdx = d.object(forKey: "chatOverlayAlphaIdx") as? Int ?? 1
        overlayFontSize = d.object(forKey: "chatOverlayFontSize") as? Double ?? 13
        searchLiveOnly = d.object(forKey: "searchLiveOnly") as? Bool ?? true
        searchPlatformIdx = d.object(forKey: "searchPlatformIdx") as? Int ?? 0
        searchSortIdx = d.object(forKey: "searchSortIdx") as? Int ?? 0
        searchHistory = d.array(forKey: "searchHistory") as? [String] ?? []
        chatSendLang = d.string(forKey: "chatSendLang") ?? "ja"
        chatSendTranslate = d.object(forKey: "chatSendTranslate") as? Bool ?? true
        replayFollow = d.object(forKey: "chatReplayFollow") as? Bool ?? true
        subtitleVisible = d.object(forKey: "subtitleVisible") as? Bool ?? true
        searchCollapsed = d.object(forKey: "searchCollapsed") as? Bool ?? true
        biliDanmaku = d.object(forKey: "biliDanmaku") as? Bool ?? true
        biliSearchTypeIdx = d.object(forKey: "biliSearchTypeIdx") as? Int ?? 0
        translationGlossary = d.string(forKey: "translationGlossary") ?? ""
        translateTemplateId = d.string(forKey: "translateTemplateId") ?? ""
        prevBackendRaw = d.string(forKey: "prevBackendRaw") ?? ""
        prevEndpoint = d.string(forKey: "prevEndpoint") ?? ""
        prevModel = d.string(forKey: "prevModel") ?? ""
        refineEnabled = d.object(forKey: "refineEnabled") as? Bool ?? true
        displayFlipMode = d.object(forKey: "displayFlipMode") as? Int ?? 0
    }

    // 字幕開關標籤（與 Android/Windows/空間版一致）
    public static func subtitleToggleLabel(visible: Bool) -> String {
        visible ? "字幕：開" : "字幕：關"
    }
    public var subtitleToggleLabel: String {
        Self.subtitleToggleLabel(visible: subtitleVisible)
    }

    // 範本套用＋讀回驗證（v0.1.5）：寫入後從 UserDefaults
    // 讀回比對，成功才回 true；介面依此顯示已套用／失敗，
    // 不再無條件宣稱已套用、實際仍用舊引擎。
    @discardableResult
    public func applyBackend(_ type: BackendType) -> Bool {
        if !translateTemplateId.isEmpty { translateTemplateId = "" }
        backendType = type
        let ok = UserDefaults.standard.string(forKey: "backendType")
            == type.rawValue && backendType == type
        if !ok {
            lastSaveError = "翻譯引擎保存失敗（讀回不一致），目前仍是舊引擎；請再試一次或重新啟動 App 後檢查。"
        }
        return ok
    }
    @discardableResult
    public func applyIndexTemplate() -> Bool {
        applyBackend(.indexTranslate)
    }
    @discardableResult
    public func disableIndexTemplate() -> Bool {
        // 停用後退回既有設定：有端點＋模型用 OpenAI 相容，
        // 有 Windows 位址用區網，否則未設定（只顯示原文）。
        if !endpoint.trimmingCharacters(in: .whitespaces).isEmpty
            && !model.trimmingCharacters(in: .whitespaces).isEmpty {
            return applyBackend(.openAICompatible)
        }
        if !windowsURL.trimmingCharacters(in: .whitespaces).isEmpty {
            return applyBackend(.windowsLocal)
        }
        return applyBackend(.none)
    }
    @discardableResult
    public func applyProviderPreset(
        _ preset: CloudProviderPreset) -> Bool {
        endpoint = preset.endpoint
        let endpointOK = UserDefaults.standard.string(
            forKey: "endpoint") == preset.endpoint
        let backendOK = applyBackend(.openAICompatible)
        let ok = endpointOK && backendOK
        if !ok {
            lastSaveError = "供應商範本套用失敗（保存讀回不一致），端點可能仍是舊值；請檢查後再試。"
        }
        return ok
    }
    // 目前範本種類：旗標與端點/模型對不上（手改）視為一般端點。
    public var currentTemplateKind: TranslateTemplatesCore.Kind {
        guard backendType == .openAICompatible,
              TranslateTemplatesCore.templateMatches(
                translateTemplateId, endpoint: endpoint,
                model: model) else { return .generic }
        return TranslateTemplatesCore.kindOf(
            endpoint: endpoint, model: model)
    }
    public var hasPrevEngine: Bool {
        switch BackendType(rawValue: prevBackendRaw) {
        case .indexTranslate: return true
        case .windowsLocal:
            return !windowsURL.trimmingCharacters(
                in: .whitespaces).isEmpty
        case .openAICompatible:
            return !prevEndpoint.trimmingCharacters(
                    in: .whitespaces).isEmpty
                && !prevModel.trimmingCharacters(
                    in: .whitespaces).isEmpty
        default: return false
        }
    }
    // 一鍵範本套用＋讀回驗證：快照原引擎、換供應商不帶舊金鑰
    // （舊金鑰存 Keychain 供停用還原，範本金鑰分開存）。
    @discardableResult
    public func applyTranslateTemplate(id: String, endpoint newEndpoint: String,
                                       model newModel: String) -> Bool {
        let oldEndpoint = endpoint
        if currentTemplateKind == .generic {
            prevBackendRaw = backendType.rawValue
            prevEndpoint = endpoint
            prevModel = model
            KeychainStore.save(apiKey, account: "prevApiKey")
        } else if !apiKey.isEmpty {
            KeychainStore.save(apiKey,
                               account: "tplKey-" + translateTemplateId)
        }
        endpoint = newEndpoint
        model = newModel
        if !TranslateTemplatesCore.keepKeyFor(
            currentEndpoint: oldEndpoint, newEndpoint: newEndpoint) {
            apiKey = KeychainStore.load(account: "tplKey-" + id)
        }
        let backendOK = applyBackend(.openAICompatible)
        translateTemplateId = id
        lastFallbackNote = ""
        let d = UserDefaults.standard
        let ok = backendOK
            && d.string(forKey: "endpoint") == newEndpoint
            && d.string(forKey: "model") == newModel
            && d.string(forKey: "translateTemplateId") == id
            && currentTemplateKind != .generic
        if !ok {
            lastSaveError = "範本套用失敗（保存讀回不一致），目前可能仍是舊引擎；請檢查後再試。"
        }
        return ok
    }
    @discardableResult
    public func applyPlamoTemplate(trial: Bool) -> Bool {
        applyTranslateTemplate(
            id: TranslateTemplatesCore.templatePlamo,
            endpoint: TranslateTemplatesCore.plamoEndpoint,
            model: trial ? TranslateTemplatesCore.plamoTrialModel
                         : TranslateTemplatesCore.plamoModel)
    }
    @discardableResult
    public func applyHymtTemplate(model hymtModel: String,
                                  singapore: Bool) -> Bool {
        applyTranslateTemplate(
            id: TranslateTemplatesCore.templateHymt,
            endpoint: singapore
                ? TranslateTemplatesCore.hymtEndpointSG
                : TranslateTemplatesCore.hymtEndpointGZ,
            model: hymtModel)
    }
    @discardableResult
    public func applyLocalTemplate(
        _ tpl: TranslateTemplatesCore.LocalTemplate,
        host: String) -> Bool {
        applyTranslateTemplate(
            id: tpl.templateId,
            endpoint: TranslateTemplatesCore.localEndpoint(
                host: host, port: tpl.port),
            model: tpl.model)
    }
    // 停用還原套用前引擎（含端點/模型/金鑰）；無快照退回既有邏輯。
    @discardableResult
    public func disableTranslateTemplate() -> Bool {
        if !translateTemplateId.isEmpty && !apiKey.isEmpty {
            KeychainStore.save(apiKey,
                               account: "tplKey-" + translateTemplateId)
        }
        guard let prev = BackendType(rawValue: prevBackendRaw),
              !prevBackendRaw.isEmpty else {
            translateTemplateId = ""
            return disableIndexTemplate()
        }
        if !prevEndpoint.isEmpty { endpoint = prevEndpoint }
        model = prevModel
        apiKey = KeychainStore.load(account: "prevApiKey")
        let ok = applyBackend(prev)
        prevBackendRaw = ""; prevEndpoint = ""; prevModel = ""
        lastFallbackNote = ""
        return ok
    }
    // 目前有效設定（介面顯示用）：引擎＋實際端點／模型／金鑰狀態
    public var effectiveEngineSummary: String {
        let kind = currentTemplateKind
        if kind != .generic {
            var out = "引擎："
                + TranslateTemplatesCore.engineName(
                    kind: kind, endpoint: endpoint, model: model,
                    keyPresent: !apiKey.isEmpty)
            if kind.isCloud {
                out += "／金鑰 " + maskedSecret(apiKey)
            }
            return out
        }
        switch backendType {
        case .none:
            return "引擎：未設定（只顯示原文）"
        case .indexTranslate:
            return "引擎：" + BilibiliCore.indexTranslateTemplateName
                + "（免金鑰，文字送 Bilibili）"
        case .openAICompatible:
            return "引擎：OpenAI 相容"
                + "（\(endpoint.isEmpty ? "端點未填" : endpoint)"
                + "／模型 \(model.isEmpty ? "未填" : model)"
                + "／金鑰 \(maskedSecret(apiKey))）"
        case .windowsLocal:
            return "引擎：Windows 本地版（區網）"
                + "（\(windowsURL.isEmpty ? "位址未填" : windowsURL)）"
        }
    }

    public var hasBackend: Bool {
        switch backendType {
        case .none: return false
        case .openAICompatible:
            if currentTemplateKind.isCloud && apiKey.isEmpty {
                return false
            }
            return !endpoint.trimmingCharacters(in: .whitespaces).isEmpty
                && !model.trimmingCharacters(in: .whitespaces).isEmpty
        case .windowsLocal:
            return !windowsURL.trimmingCharacters(in: .whitespaces).isEmpty
        case .indexTranslate:
            return true   // 免金鑰公開 API，預填 base URL 與模型
        }
    }

    public var backendDescription: String {
        let kind = currentTemplateKind
        if kind != .generic {
            return "翻譯：" + TranslateTemplatesCore.engineName(
                kind: kind, endpoint: endpoint, model: model,
                keyPresent: !apiKey.isEmpty)
                + "（純文字，只翻文字；失敗退回原引擎或原文）"
        }
        switch backendType {
        case .none:
            return "未設定翻譯引擎，只顯示原文（到設定填端點／模型／金鑰）。"
        case .openAICompatible:
            return hasBackend ? "翻譯：OpenAI 相容（模型 \(model)）"
                : "端點／模型未填完整，只顯示原文。"
        case .windowsLocal:
            return hasBackend ? "翻譯：Windows 本地版（區網）"
                : "Windows 本地版位址未填，只顯示原文。"
        case .indexTranslate:
            return "翻譯：B站 AI（免金鑰，文字送 Bilibili）。"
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
            return "未設定翻譯引擎，只顯示原文（到設定填寫）。"
        case .badURL:
            return "後端位址格式不正確，請檢查設定。"
        case .http(let code, let body):
            // 412：端點 WAF 擋下非瀏覽器身分請求（Index-Translate
            // 已查證）；白話明示、不無限重試，呼叫端退回既有後端。
            if code == 412 {
                return "翻譯端點暫時擋下請求（HTTP 412，網站防護 WAF）。"
                    + "已自動退回既有後端（有設定時）或顯示原文，"
                    + "不會無限重試；稍後再試，或改用其他翻譯引擎。"
            }
            if code == 429 {
                return "翻譯端點要求放慢請求（HTTP 429 限流）。"
                    + "已退回既有後端或顯示原文，稍後再試。"
            }
            if code == 401 || code == 403 {
                return "翻譯端點拒絕存取（HTTP \(code)），"
                    + "請檢查 API 金鑰與模型名稱是否正確。"
            }
            return "後端回應 HTTP \(code)\(body.isEmpty ? "" : "：\(body)")"
        case .badResponse:
            return "後端回傳格式不符，無法取得譯文。"
        case .network(let msg):
            return "連不上翻譯後端：\(msg)"
        }
    }
}

// Index-Translate 併發固定 1（免費公開 API 無官方限流明示，
/// 序列化請求避免觸發 WAF／限流，失敗退回既有後端）。
@MainActor
final class IndexTranslateQueue {
    static let shared = IndexTranslateQueue()
    private var chain: Task<Void, Never>?

    func enqueue<T>(_ op: @escaping () async throws -> T)
        async throws -> T {
        let prev = chain
        let task = Task<T, Error> {
            await prev?.value
            return try await op()
        }
        chain = Task { _ = try? await task.value }
        return try await task.value
    }
}

public struct TranslationService {
    public let settings: SettingsStore

    public func translate(_ text: String, sourceLang: String? = nil,
                          targetLang: String? = nil,
                          purpose: BilibiliCore.IndexPurpose = .chat,
                          context: [String] = [])
        async throws -> String {
        let startedAt = Date()
        let raw: String
        do {
            raw = try await translateRaw(
                text, sourceLang: sourceLang, targetLang: targetLang,
                purpose: purpose, context: context)
        } catch {
            await TranslationDiagnostics.shared.record(
                seconds: Date().timeIntervalSince(startedAt),
                purpose: purpose, success: false)
            throw error
        }
        await TranslationDiagnostics.shared.record(
            seconds: Date().timeIntervalSince(startedAt),
            purpose: purpose, success: true)
        // 目標繁體中文：所有後端結果統一簡→繁＋台灣詞彙（原文不轉）
        return TraditionalChinese.normalize(
            raw, targetLang: targetLang ?? settings.targetLang)
    }
    private func translateRaw(_ text: String, sourceLang: String? = nil,
                          targetLang: String? = nil,
                          purpose: BilibiliCore.IndexPurpose = .chat,
                          context: [String] = [])
        async throws -> String {
        let target = targetLang ?? settings.targetLang
        // 簡體→繁體本地轉換，不送後端
        if target == "zh-TW" && LiveChatCore.detectLang(text) == "zh-CN" {
            return LiveChatCore.simplifiedToTraditional(text)
        }
        switch settings.backendType {
        case .none:
            throw TranslationError.noBackend
        case .openAICompatible:
            return try await translateWithTemplateFallback(
                text, sourceLang: sourceLang, target: target,
                purpose: purpose, context: context)
        case .windowsLocal:
            return try await translateWindows(text, sourceLang: sourceLang, target: target, context: context)
        case .indexTranslate:
            do {
                return try await IndexTranslateQueue.shared.enqueue {
                    try await translateOpenAI(
                        text, target: target,
                        baseOverride: BilibiliCore.indexTranslateBaseURL,
                        modelOverride: BilibiliCore.indexTranslateModel,
                        useKey: false, indexTemplate: true,
                        purpose: purpose, context: context)
                }
            } catch {
                // 失敗退回既有後端（有設定時），不假裝成功
                let firstError = error
                if !settings.endpoint.trimmingCharacters(
                        in: .whitespaces).isEmpty
                    && !settings.model.trimmingCharacters(
                        in: .whitespaces).isEmpty {
                    return try await translateOpenAI(text, target: target, context: context)
                }
                if !settings.windowsURL.trimmingCharacters(
                        in: .whitespaces).isEmpty {
                    return try await translateWindows(
                        text, sourceLang: sourceLang, target: target,
                        context: context)
                }
                throw firstError
            }
        }
    }

    // 範本翻譯＋失敗退回原引擎明示（lastFallbackNote 介面顯示）。
    private func translateWithTemplateFallback(
        _ text: String, sourceLang: String?, target: String,
        purpose: BilibiliCore.IndexPurpose,
        context: [String]) async throws -> String {
        let kind = settings.currentTemplateKind
        do {
            let out = try await translateOpenAI(
                text, target: target, purpose: purpose,
                context: context)
            if kind != .generic { settings.lastFallbackNote = "" }
            return out
        } catch {
            guard kind != .generic else { throw error }
            if let out = try? await fallbackToPrevious(
                text, sourceLang: sourceLang, target: target,
                purpose: purpose, context: context) {
                settings.lastFallbackNote =
                    TranslateTemplatesCore.fallbackNote(
                        kind: kind, fellBack: true)
                return out
            }
            settings.lastFallbackNote =
                TranslateTemplatesCore.fallbackNote(
                    kind: kind, fellBack: false)
            throw error
        }
    }
    private func fallbackToPrevious(
        _ text: String, sourceLang: String?, target: String,
        purpose: BilibiliCore.IndexPurpose,
        context: [String]) async throws -> String {
        switch BackendType(rawValue: settings.prevBackendRaw) {
        case .indexTranslate:
            return try await IndexTranslateQueue.shared.enqueue {
                try await translateOpenAI(
                    text, target: target,
                    baseOverride: BilibiliCore.indexTranslateBaseURL,
                    modelOverride: BilibiliCore.indexTranslateModel,
                    useKey: false, indexTemplate: true,
                    purpose: purpose, context: context)
            }
        case .windowsLocal:
            return try await translateWindows(
                text, sourceLang: sourceLang, target: target,
                context: context)
        case .openAICompatible:
            guard !settings.prevEndpoint.isEmpty,
                  !settings.prevModel.isEmpty else {
                throw TranslationError.noBackend
            }
            return try await translateOpenAI(
                text, target: target,
                baseOverride: settings.prevEndpoint,
                modelOverride: settings.prevModel,
                keyOverride: KeychainStore.load(
                    account: "prevApiKey"),
                purpose: purpose, context: context)
        default:
            throw TranslationError.noBackend
        }
    }

    private func translateOpenAI(_ text: String, target: String,
                                 baseOverride: String? = nil,
                                 modelOverride: String? = nil,
                                 useKey: Bool = true,
                                 keyOverride: String? = nil,
                                 indexTemplate: Bool = false,
                                 purpose: BilibiliCore.IndexPurpose = .chat,
                                 systemPromptOverride: String? = nil,
                                 context: [String] = [],
                                 isZhRetry: Bool = false)
        async throws -> String {
        if baseOverride == nil {
            let kind0 = settings.currentTemplateKind
            if kind0.isCloud && settings.apiKey.isEmpty {
                throw TranslationError.network(
                    kind0.displayName
                    + " 範本已套用但未填金鑰：請到設定填自己金鑰（Keychain 遮罩保存），目前退回原引擎或原文。")
            }
            guard settings.hasBackend else {
                throw TranslationError.noBackend
            }
        }
        var base = (baseOverride ?? settings.endpoint)
            .trimmingCharacters(in: .whitespaces)
        while base.hasSuffix("/") { base.removeLast() }
        let urlString = base.hasSuffix("/chat/completions") ? base : base + "/chat/completions"
        guard let url = URL(string: urlString) else { throw TranslationError.badURL }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.timeoutInterval = 30
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        if indexTemplate {
            // WAF：帶瀏覽器 UA＋Referer/Origin（非瀏覽器身分
            // 可能回 HTTP 412）；412 白話明示退回、不重試。
            for (field, value) in BilibiliCore.indexTranslateHeaders {
                req.setValue(value, forHTTPHeaderField: field)
            }
        }
        let effKey = keyOverride ?? settings.apiKey
        if useKey && !effKey.isEmpty {
            req.setValue("Bearer \(effKey)", forHTTPHeaderField: "Authorization")
        }
        let effModel = modelOverride ?? settings.model
        let kind = indexTemplate ? TranslateTemplatesCore.Kind.generic
            : TranslateTemplatesCore.kindOf(
                endpoint: base, model: effModel)
        var body: [String: Any]
        if kind != .generic && systemPromptOverride == nil {
            // 官方格式：PLaMo chat_template_kwargs（無 system）／
            // 本地 [plamo-translate] system／Hy-MT3 官方中文 prompt。
            // 上下文/術語走官方欄位；簡轉繁把關在回傳後處理。
            var ctxParts = context
            if isZhRetry {
                ctxParts.append("上一版仍有簡體字或粵語書面語，這次全部改用繁體中文（台灣）字形與詞彙。")
            }
            body = TranslateTemplatesCore.buildBody(
                kind: kind, model: effModel, text: text,
                targetCode: target,
                glossary: settings.translationGlossary,
                context: ctxParts.joined(separator: "\n"))
        } else {
            var systemPrompt: String
            if let override = systemPromptOverride {
                systemPrompt = override
            } else if indexTemplate {
                systemPrompt = BilibiliCore.indexPrompt(
                    purpose: purpose, targetLang: target,
                    glossary: settings.translationGlossary)
            } else {
                systemPrompt = "你是即時翻譯。把使用者給的文字翻成"
                    + languageName(target)
                    + "，只輸出譯文，不要解釋、不要加引號。"
                    + "表情符號、連結與 @提及保留原文。"
                    + "未完句不要補成完整句、不要加句尾句點（。或 .），"
                    + "保留原語氣與問號／驚嘆。"
            }
            if target == "zh-TW" {
                systemPrompt += "\n"
                    + TraditionalChinese.promptRequirement
                if isZhRetry {
                    systemPrompt += "上一版仍有簡體字或粵語書面語，"
                        + "這次逐字檢查，全部改用繁體字形與台灣詞彙，"
                        + "不要用嘅、咗、喺、唔係等粵語字詞。"
                }
            }
            systemPrompt += SentenceSegmenter.contextInstruction(
                context: context)
            body = [
                "model": effModel,
                "temperature": indexTemplate ? 0 : 0.2,
                "messages": [
                    ["role": "system", "content": systemPrompt],
                    ["role": "user", "content": text],
                ],
            ]
            if indexTemplate {
                body["chat_template_kwargs"] = ["enable_thinking": false]
            }
        }
        req.httpBody = try JSONSerialization.data(withJSONObject: body)
        let data: Data
        do {
            data = try await perform(req)
        } catch TranslationError.http(let code, let errBody)
            where kind != .generic {
            throw TranslationError.network(
                TranslateTemplatesCore.friendlyHttpError(
                    kind: kind, code: code, body: errBody))
        }
        guard let json = LiveChatCore.parseJSON(data),
              let choices = json["choices"] as? [Any],
              let first = choices.first as? [String: Any],
              let message = first["message"] as? [String: Any],
              let content = message["content"] as? String,
              !content.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            throw TranslationError.badResponse
        }
        var out = content.trimmingCharacters(in: .whitespacesAndNewlines)
        out = TraditionalChinese.normalize(out, targetLang: target)
        if target == "zh-TW" && !isZhRetry
            && (TraditionalChinese.containsSimplifiedOnly(out)
                || BilibiliCore.containsCantonese(out)) {
            // 仍有簡體專用字：加強 prompt 重試一次（診斷已記錄）
            if let retry = try? await translateOpenAI(
                text, target: target, baseOverride: baseOverride,
                modelOverride: modelOverride, useKey: useKey,
                keyOverride: keyOverride,
                indexTemplate: indexTemplate, purpose: purpose,
                systemPromptOverride: systemPromptOverride,
                context: context, isZhRetry: true) {
                return retry
            }
        }
        return out
    }


    // 字幕批次翻譯（Index-Translate 併發 1、編號行保留行數順序）：
    // 批次回傳行數不一致時逐句重試；非 Index 後端直接逐句。
    // 任一句失敗該句回原文，不整批假裝成功。
    public func translateBatch(_ lines: [String],
                               targetLang: String? = nil)
        async -> [String] {
        let target = targetLang ?? settings.targetLang
        if settings.backendType == .indexTranslate, lines.count > 1 {
            let numbered = BilibiliCore.numberedBatchText(lines)
            if let out = try? await IndexTranslateQueue.shared.enqueue({
                try await translateOpenAI(
                    numbered, target: target,
                    baseOverride: BilibiliCore.indexTranslateBaseURL,
                    modelOverride: BilibiliCore.indexTranslateModel,
                    useKey: false, indexTemplate: true,
                    purpose: .subtitle)
            }), let parsed = BilibiliCore.parseNumberedBatch(
                out, count: lines.count) {
                return parsed
            }
            // 批次不一致／失敗：逐句重試（translate 內含退回後端）
        }
        var results: [String] = []
        for line in lines {
            if let out = try? await translate(
                line, targetLang: target, purpose: .subtitle) {
                results.append(out)
            } else {
                results.append(line)
            }
        }
        return results
    }

    // 雙軌精修批次：只有已啟用 Index 範本才送出；編號行 ID 對齊
    // 驗證，不一致逐句重試，仍失敗回 nil（呼叫端保留快速譯文）。
    // 限流／逾時由佇列併發 1＋呼叫端降載處理。
    public func refineBatch(_ lines: [String], context: String,
                            targetLang: String? = nil)
        async -> [String]? {
        guard settings.refineEnabled, !lines.isEmpty,
              settings.backendType == .indexTranslate
                || settings.currentTemplateKind != .generic
        else { return nil }
        if settings.currentTemplateKind != .generic {
            // 雙軌精修走範本官方格式，context 供理解、術語套用；
            // 編號行對齊不一致逐句，任一失敗保留快速譯文。
            let target0 = targetLang ?? settings.targetLang
            let numbered0 = BilibiliCore.numberedBatchText(lines)
            if let out = try? await translateOpenAI(
                numbered0, target: target0, purpose: .subtitle,
                context: context.isEmpty ? [] : [context]),
               let parsed = BilibiliCore.parseNumberedBatch(
                   out, count: lines.count) {
                return parsed
            }
            var results0: [String] = []
            for line in lines {
                guard let out = try? await translateOpenAI(
                    line, target: target0, purpose: .subtitle,
                    context: context.isEmpty ? [] : [context])
                else { return nil }
                results0.append(out)
            }
            return results0
        }
        let target = targetLang ?? settings.targetLang
        let numbered = BilibiliCore.numberedBatchText(lines)
        let prompt = BilibiliCore.refinePrompt(
            targetLang: target == "zh-TW"
                ? "zh-TW" : languageName(target),
            context: context,
            glossary: settings.translationGlossary)
        if let out = try? await IndexTranslateQueue.shared.enqueue({
            try await translateOpenAI(
                numbered, target: target,
                baseOverride: BilibiliCore.indexTranslateBaseURL,
                modelOverride: BilibiliCore.indexTranslateModel,
                useKey: false, indexTemplate: true,
                purpose: .subtitle, systemPromptOverride: prompt)
        }), let parsed = BilibiliCore.parseNumberedBatch(
            out, count: lines.count) {
            return parsed
        }
        // 不一致／失敗：逐句重試精修，任一失敗整批保留快速譯文
        var results: [String] = []
        for line in lines {
            guard let out = try? await IndexTranslateQueue.shared
                .enqueue({
                    try await translateOpenAI(
                        line, target: target,
                        baseOverride:
                            BilibiliCore.indexTranslateBaseURL,
                        modelOverride:
                            BilibiliCore.indexTranslateModel,
                        useKey: false, indexTemplate: true,
                        purpose: .subtitle,
                        systemPromptOverride: prompt)
                }) else { return nil }
            results.append(out)
        }
        return results
    }

    // 發言草稿：中文→直播語言，語氣三選一；只產生草稿供預覽，
    // 不自動送出（沿用複製／官方 App 邊界）。
    public func translateDraft(_ text: String,
                               tone: BilibiliCore.DraftTone,
                               targetLang: String)
        async throws -> String {
        let prompt = BilibiliCore.draftPrompt(
            tone: tone, targetLangName: languageName(targetLang))
        if settings.currentTemplateKind != .generic {
            // 發言草稿走範本官方格式，語氣放 context；只產生草稿。
            return try await translateOpenAI(
                text, target: targetLang, purpose: .chat,
                context: [prompt])
        }
        if settings.backendType == .indexTranslate {
            return try await IndexTranslateQueue.shared.enqueue {
                try await translateOpenAI(
                    text, target: targetLang,
                    baseOverride: BilibiliCore.indexTranslateBaseURL,
                    modelOverride: BilibiliCore.indexTranslateModel,
                    useKey: false, indexTemplate: true,
                    purpose: .chat, systemPromptOverride: prompt)
            }
        }
        // 其他後端：用一般翻譯（語氣提示僅 Index 範本保證套用，
        // 介面明示）
        return try await translate(text, sourceLang: "zh-TW",
                                   targetLang: targetLang,
                                   purpose: .chat)
    }


    // 圖文視覺翻譯（Index-Translate，圖片以 base64 data URL 送
    // Bilibili；只接受 data URL，不送圖片網址）。OCR 本機辨識
    // 不受影響，STT 不改。失敗 throw，呼叫端退回本機 OCR 路徑。
    public func translateImageIndex(jpegData: Data,
                                    targetLang: String? = nil)
        async throws -> String {
        let target = targetLang ?? settings.targetLang
        return try await IndexTranslateQueue.shared.enqueue {
            let base = BilibiliCore.indexTranslateBaseURL
            guard let url = URL(string: base + "/chat/completions")
            else { throw TranslationError.badURL }
            var req = URLRequest(url: url)
            req.httpMethod = "POST"
            req.timeoutInterval = 60
            req.setValue("application/json",
                         forHTTPHeaderField: "Content-Type")
            for (field, value) in BilibiliCore.indexTranslateHeaders {
                req.setValue(value, forHTTPHeaderField: field)
            }
            let dataURL = "data:image/jpeg;base64,"
                + jpegData.base64EncodedString()
            let body: [String: Any] = [
                "model": BilibiliCore.indexTranslateModel,
                "temperature": 0,
                "chat_template_kwargs": ["enable_thinking": false],
                "messages": [
                    ["role": "system",
                     "content": BilibiliCore.indexPrompt(
                         purpose: .image,
                         targetLang: target == "zh-TW"
                             ? "zh-TW" : languageName(target),
                         glossary: settings.translationGlossary)
                         + (target == "zh-TW"
                             ? "\n" + TraditionalChinese.promptRequirement
                             : "")],
                    ["role": "user", "content": [
                        ["type": "image_url",
                         "image_url": ["url": dataURL]],
                        ["type": "text",
                         "text": "請翻譯圖片中的文字。"],
                    ]],
                ],
            ]
            req.httpBody = try JSONSerialization.data(
                withJSONObject: body)
            let data = try await perform(req)
            guard let json = LiveChatCore.parseJSON(data),
                  let choices = json["choices"] as? [Any],
                  let first = choices.first as? [String: Any],
                  let message = first["message"] as? [String: Any],
                  let content = message["content"] as? String,
                  !content.trimmingCharacters(
                      in: .whitespacesAndNewlines).isEmpty else {
                throw TranslationError.badResponse
            }
            let out = content.trimmingCharacters(
                in: .whitespacesAndNewlines)
            return TraditionalChinese.normalize(out, targetLang: target)
        }
    }

    // 模型清單（v0.1.5）：GET {端點}/models；Index 範本帶
    // 瀏覽器身分標頭、免金鑰；自訂端點帶使用者金鑰（有填時）。
    public func fetchModels() async throws -> [String] {
        let base: String
        var headers: [String: String] = [:]
        if settings.backendType == .indexTranslate {
            base = BilibiliCore.indexTranslateBaseURL
            headers = BilibiliCore.indexTranslateHeaders
        } else {
            base = settings.endpoint
                .trimmingCharacters(in: .whitespaces)
            if !settings.apiKey.isEmpty {
                headers["Authorization"] = "Bearer \(settings.apiKey)"
            }
        }
        var trimmed = base
        while trimmed.hasSuffix("/") { trimmed.removeLast() }
        guard !trimmed.isEmpty,
              let url = URL(string: trimmed + "/models") else {
            throw TranslationError.badURL
        }
        var req = URLRequest(url: url)
        req.timeoutInterval = 20
        for (field, value) in headers {
            req.setValue(value, forHTTPHeaderField: field)
        }
        let data = try await perform(req)
        guard let json = LiveChatCore.parseJSON(data),
              let list = json["data"] as? [Any] else {
            throw TranslationError.badResponse
        }
        return list.compactMap {
            ($0 as? [String: Any])?["id"] as? String
        }.sorted()
    }
    public func testModels() async -> String {
        let start = Date()
        do {
            let models = try await fetchModels()
            let sec = Date().timeIntervalSince(start)
            if models.isEmpty {
                return String(format: "模型清單測試：端點有回應"
                    + "（%.1f 秒）但清單是空的，請確認端點正確。", sec)
            }
            return String(format: "模型清單測試成功（%.1f 秒，"
                + "共 %d 個）：%@", sec, models.count,
                models.prefix(8).joined(separator: "、"))
        } catch {
            let msg = (error as? LocalizedError)?.errorDescription
                ?? error.localizedDescription
            return "模型清單測試失敗：\(msg)"
        }
    }
    // 連線分項測試（v0.1.5）：文字／模型清單／圖文分開測，
    // 各自白話結果含延遲；不要求假金鑰、不無限重試。
    public func testText() async -> String {
        if settings.backendType == .indexTranslate {
            return await testIndexText()
        }
        let start = Date()
        do {
            let out = try await translate(
                "こんにちは、今日の配信へようこそ！",
                targetLang: "zh-TW", purpose: .chat)
            let sec = Date().timeIntervalSince(start)
            return String(format: "文字測試成功（%.1f 秒）：%@",
                          sec, out)
        } catch {
            let msg = (error as? LocalizedError)?.errorDescription
                ?? error.localizedDescription
            return "文字測試失敗：\(msg)"
        }
    }
    // 範本連線測試分項：端點/金鑰/模型/實際翻譯（日文→繁中
    // 一句），不經退回、不假裝成功；無金鑰明示未測真 API。
    public func testTemplate() async -> String {
        let kind = settings.currentTemplateKind
        guard kind != .generic else {
            return "範本測試：目前未啟用 PLaMo/Hy-MT3 範本。"
        }
        var lines: [String] = []
        let ep = settings.endpoint
        lines.append("端點：" + ep
            + (URL(string: ep) != nil ? "（格式正確）" : "（格式不正確）"))
        if kind.isCloud {
            lines.append("金鑰：" + maskedSecret(settings.apiKey)
                + "（Keychain 遮罩保存、不匯出）")
        } else {
            lines.append("金鑰：本地端點免金鑰")
        }
        lines.append("模型：" + settings.model)
        if kind.isCloud && settings.apiKey.isEmpty {
            lines.append("實際翻譯：未填金鑰，未測真 API。")
            return lines.joined(separator: "\n")
        }
        let start = Date()
        do {
            let out = try await translateOpenAI(
                "こんにちは、今日の配信へようこそ！",
                target: "zh-TW", purpose: .chat)
            lines.append(String(
                format: "實際翻譯成功（%.1f 秒）：%@",
                Date().timeIntervalSince(start), out))
        } catch {
            let msg = (error as? LocalizedError)?.errorDescription
                ?? error.localizedDescription
            lines.append("實際翻譯失敗：\(msg)")
        }
        return lines.joined(separator: "\n")
    }

    public func testIndexText() async -> String {
        let start = Date()
        do {
            let out = try await IndexTranslateQueue.shared.enqueue {
                try await translateOpenAI(
                    "こんにちは、今日の配信へようこそ！",
                    target: "zh-TW",
                    baseOverride: BilibiliCore.indexTranslateBaseURL,
                    modelOverride: BilibiliCore.indexTranslateModel,
                    useKey: false, indexTemplate: true, purpose: .chat)
            }
            let sec = Date().timeIntervalSince(start)
            return String(
                format: "文字測試成功（%.1f 秒）：%@", sec, out)
        } catch {
            let msg = (error as? LocalizedError)?.errorDescription
                ?? error.localizedDescription
            return "文字測試失敗：\(msg)"
                + "（免費公開端點無可用性保證，翻譯會退回既有後端）"
        }
    }

    public func testIndexImage(jpegData: Data) async -> String {
        let start = Date()
        do {
            let out = try await translateImageIndex(
                jpegData: jpegData, targetLang: "zh-TW")
            let sec = Date().timeIntervalSince(start)
            return String(
                format: "圖文測試成功（%.1f 秒）：%@", sec, out)
        } catch {
            let msg = (error as? LocalizedError)?.errorDescription
                ?? error.localizedDescription
            return "圖文測試失敗：\(msg)"
                + "（可改用本機 OCR＋文字翻譯）"
        }
    }

    private func translateWindows(_ text: String, sourceLang: String?,
                                  target: String,
                                  context: [String] = [])
        async throws -> String {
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
        var body: [String: Any] = [
            "text": text,
            "target_lang": target,
            "source_lang": sourceLang ?? "auto",
        ]
        if !context.isEmpty { body["context"] = context }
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
    @Published public var segmentDiagnostic: String = ""
    public private(set) var segmenter = SentenceSegmenter()
    private var segmentTimer: Timer?
    @Published public var isRecording: Bool = false
    @Published public var errorMessage: String?

    private let audioEngine = AVAudioEngine()
    private var audioGate = AudioGate()
    private var request: SFSpeechAudioBufferRecognitionRequest?
    private var task: SFSpeechRecognitionTask?
    private var recognizer: SFSpeechRecognizer?
    private var activityRegistered = false

    public func requestPermissions(completion: @escaping (Bool) -> Void) {
        SFSpeechRecognizer.requestAuthorization { status in
            #if os(iOS)
            AVAudioSession.sharedInstance().requestRecordPermission { mic in
                DispatchQueue.main.async {
                    completion(status == .authorized && mic)
                }
            }
            #else
            AVCaptureDevice.requestAccess(for: .audio) { mic in
                DispatchQueue.main.async {
                    completion(status == .authorized && mic)
                }
            }
            #endif
        }
    }

    public func start(localeCode: String) {
        if RecognitionActivity.isActive && !activityRegistered {
            errorMessage = "已有辨識進行中（系統音訊字幕或"
                + "本地模型自我測試），請先停止再開始麥克風辨識。"
            return
        }
        stop()
        errorMessage = nil
        transcript = ""
        segmenter.reset()
        segmentDiagnostic = segmenter.diagnostic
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
            errorMessage = PipelineCopy.speechUnavailable
            return
        }
        requestPermissions { [weak self] ok in
            guard let self = self else { return }
            if !ok {
                self.errorMessage = "未取得麥克風／語音辨識權限，請到「系統設定 → 隱私權與安全性」開啟。"
                return
            }
            self.beginRecognition(recognizer: recognizer)
        }
    }

    private func beginRecognition(recognizer: SFSpeechRecognizer) {
        do {
            #if os(iOS)
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.record, mode: .measurement, options: .duckOthers)
            try session.setActive(true, options: .notifyOthersOnDeactivation)
            #endif
            let req = SFSpeechAudioBufferRecognitionRequest()
            req.shouldReportPartialResults = true
            request = req
            let input = audioEngine.inputNode
            let format = input.outputFormat(forBus: 0)
            input.removeTap(onBus: 0)
            input.installTap(onBus: 0, bufferSize: 1024, format: format) { [weak self] buffer, _ in
                guard let self = self else { return }
                // 音量過低（錯誤頁／靜音／無人說話）不送辨識，
                // 避免噪聲幻覺；hangover 保留句中短停頓。
                var rms: Float = 0
                if let ch = buffer.floatChannelData?[0],
                   buffer.frameLength > 0 {
                    let n = Int(buffer.frameLength)
                    var sum: Float = 0
                    for i in 0..<n { sum += ch[i] * ch[i] }
                    rms = (sum / Float(n)).squareRoot()
                }
                if self.audioGate.shouldFeed(rms: rms) {
                    self.request?.append(buffer)
                }
            }
            audioEngine.prepare()
            try audioEngine.start()
            isRecording = true
            if !activityRegistered {
                activityRegistered = true
                RecognitionActivity.begin()
            }
            segmentTimer?.invalidate()
            segmentTimer = Timer.scheduledTimer(
                withTimeInterval: 0.25, repeats: true) { [weak self] _ in
                guard let self = self else { return }
                _ = self.segmenter.tick(
                    now: Date().timeIntervalSince1970)
                self.transcript = self.segmenter.displayText
                self.segmentDiagnostic = self.segmenter.diagnostic
            }
            task = recognizer.recognitionTask(with: req) { [weak self] result, error in
                DispatchQueue.main.async {
                    guard let self = self else { return }
                    if let result = result {
                        let conf = AudioGate.avgConfidence(
                            result.bestTranscription.segments
                                .map { $0.confidence })
                        if AudioGate.isLikelyHallucination(
                            text: result.bestTranscription
                                .formattedString,
                            avgConfidence: conf) {
                            self.segmentDiagnostic =
                                "已丟棄低信心疑似幻覺辨識（無聲／噪聲）"
                        } else {
                        _ = self.segmenter.ingest(
                            result.bestTranscription.formattedString,
                            isFinal: result.isFinal,
                            now: Date().timeIntervalSince1970)
                        self.transcript = self.segmenter.displayText
                        self.segmentDiagnostic =
                            self.segmenter.diagnostic
                        }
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
        segmentTimer?.invalidate(); segmentTimer = nil
        _ = segmenter.flush(now: Date().timeIntervalSince1970)
        if !segmenter.displayText.isEmpty {
            transcript = segmenter.displayText
        }
        if audioEngine.isRunning {
            audioEngine.stop()
            audioEngine.inputNode.removeTap(onBus: 0)
        }
        request?.endAudio()
        task?.cancel()
        request = nil
        task = nil
        isRecording = false
        if activityRegistered {
            activityRegistered = false
            RecognitionActivity.end()
        }
        #if os(iOS)
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
        #endif
    }
}

// ---------- 共用 HTTP（與 Android 版相同 headers，降低 consent／機器人牆） ----------
enum ChatHTTP {
    static func request(_ urlString: String, method: String = "GET",
                        jsonBody: [String: Any]? = nil,
                        formBody: String? = nil,
                        extraHeaders: [String: String] = [:]) async throws
        -> (code: Int, text: String) {
        guard let url = URL(string: urlString) else { throw TranslationError.badURL }
        var req = URLRequest(url: url)
        req.httpMethod = method
        req.timeoutInterval = 25
        req.setValue("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
                     forHTTPHeaderField: "User-Agent")
        req.setValue("zh-TW,zh;q=0.9,en;q=0.8", forHTTPHeaderField: "Accept-Language")
        req.setValue("application/json, text/html;q=0.9", forHTTPHeaderField: "Accept")
        req.setValue("https://www.youtube.com/", forHTTPHeaderField: "Referer")
        req.setValue("CONSENT=YES+cb; SOCS=CAI", forHTTPHeaderField: "Cookie")
        req.setValue("1", forHTTPHeaderField: "X-YouTube-Client-Name")
        if let jsonBody = jsonBody {
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.setValue("https://www.youtube.com", forHTTPHeaderField: "Origin")
            req.httpBody = try JSONSerialization.data(withJSONObject: jsonBody)
        }
        if let formBody = formBody {
            req.setValue("application/x-www-form-urlencoded",
                         forHTTPHeaderField: "Content-Type")
            req.httpBody = Data(formBody.utf8)
        }
        for (k, v) in extraHeaders { req.setValue(v, forHTTPHeaderField: k) }
        let (data, response) = try await URLSession.shared.data(for: req)
        let code = (response as? HTTPURLResponse)?.statusCode ?? 0
        return (code, String(data: data, encoding: .utf8) ?? "")
    }

    static func innertubeContext(_ version: String) -> [String: Any] {
        ["client": ["clientName": "WEB", "clientVersion": version,
                    "hl": "zh-TW", "gl": "TW"]]
    }
}

// ---------- 聊天連線（YouTube 三狀態／Twitch 匿名 IRC） ----------
// 直播中：雙路徑取得入口（觀看頁 ytInitialData／首頁抓 key→/next）後
// 輪詢 get_live_chat，失敗自動重取入口。已結束存檔：get_live_chat_replay
// 逐頁載入＋playerSeek 跳窗，跟隨播放進度或全部載入瀏覽。一般影片：
// 明講沒有聊天室與下一步，不留空白。只讀公開聊天，不繞限制、不產生假訊息。
@MainActor
public final class ChatConnection {
    public var onMessage: ((ChatMessage) -> Void)?
    public var onStatus: ((String) -> Void)?
    public var onKind: ((ChatKind) -> Void)?
    // 重播顯示重排（seek／切換模式／首次對齊）：清單為要重新顯示的訊息
    public var onReplayReset: (([ChatMessage]) -> Void)?
    // 重播已載入清單（供密度計算），每次載入新頁後更新
    public var onReplayLoaded: (([ChatMessage]) -> Void)?

    public private(set) var kind: ChatKind = .unknown
    public private(set) var replayFollowMode: Bool = true
    public private(set) var replayExhausted: Bool = false
    public private(set) var replayLoading: Bool = false

    private var gen = 0
    private var ytTask: Task<Void, Never>?
    private var twitchConnection: NWConnection?
    private var twitchBuffer = Data()
    private var stopped = false
    private var seenIds: Set<String> = []

    // 重播狀態
    private var replayMsgs: [ChatMessage] = []
    private var replayIds: Set<String> = []
    private var replayKey = ""
    private var replayVer = ""
    private var replayNextCont: String?
    private var replaySeekCont: String?
    private var replayShownCount = 0
    private var replayPlayerMs: Int64 = -1
    private var replayLastPlayerMs: Int64 = -1
    private var replayPlayerKnown = false
    private var replayPaused = false

    public init() {}

    public func startYouTube(videoId: String, followMode: Bool) {
        stop()
        stopped = false
        gen += 1
        let g = gen
        seenIds = []
        replayFollowMode = followMode
        setKind(.unknown)
        onStatus?("連線中（確認直播中／聊天重播／無聊天室）…")
        ytTask = Task { [weak self] in
            await self?.youtubeLoop(gen: g, videoId: videoId)
        }
    }

    public func startTwitch(channel: String) {
        stop()
        stopped = false
        gen += 1
        seenIds = []
        twitchBuffer = Data()
        setKind(.twitch)
        let host = NWEndpoint.Host("irc.chat.twitch.tv")
        let port = NWEndpoint.Port(rawValue: 6697)!
        let params = NWParameters(tls: NWProtocolTLS.Options())
        let conn = NWConnection(host: host, port: port, using: params)
        twitchConnection = conn
        conn.stateUpdateHandler = { [weak self] state in
            Task { @MainActor in
                guard let self = self, !self.stopped else { return }
                switch state {
                case .ready:
                    self.onStatus?("Twitch 直播聊天已連線（匿名唯讀，不用登入）")
                    let nick = "justinfan" + String(Int.random(in: 10000...99999))
                    let hello = "CAP REQ :twitch.tv/tags\r\nPASS SCHMOOPIIE\r\nNICK \(nick)\r\nJOIN #\(channel)\r\n"
                    conn.send(content: Data(hello.utf8),
                              completion: .contentProcessed { _ in })
                    self.twitchReceive(conn)
                case .failed(let error):
                    self.onStatus?("Twitch 聊天連線失敗，確認直播中後按「重新連線」。")
                default:
                    break
                }
            }
        }
        onStatus?("Twitch 聊天連線中…")
        conn.start(queue: .global(qos: .utility))
    }

    public func stop() {
        stopped = true
        gen += 1
        ytTask?.cancel()
        ytTask = nil
        twitchConnection?.cancel()
        twitchConnection = nil
    }

    private func setKind(_ k: ChatKind) {
        kind = k
        onKind?(k)
    }

    private func twitchReceive(_ conn: NWConnection) {
        conn.receive(minimumIncompleteLength: 1, maximumLength: 65536) { [weak self] data, _, isComplete, error in
            Task { @MainActor in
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
                            self.emit(msg)
                        }
                    }
                }
                if isComplete || error != nil {
                    if !self.stopped {
                        self.onStatus?("Twitch 聊天已中斷，確認直播中後按「重新連線」。")
                    }
                    return
                }
                self.twitchReceive(conn)
            }
        }
    }

    private func emit(_ msg: ChatMessage) {
        if !msg.id.isEmpty {
            if seenIds.contains(msg.id) { return }
            seenIds.insert(msg.id)
            if seenIds.count > 2000 { seenIds = [msg.id] }
        }
        onMessage?(msg)
    }

    // ---------- YouTube 入口（雙路徑） ----------
    private struct YtEntry {
        var key: String
        var version: String
        var continuation: String
    }

    // 回傳直播輪詢入口；重播／無聊天室已另行處理時回 nil；
    // 暫時性失敗 throw 供外層重試。
    private func ytChatEntry(gen g: Int, videoId: String) async throws -> YtEntry? {
        // 路徑①：觀看頁 ytInitialData 內含 liveChatRenderer
        if let watch = try? await ChatHTTP.request(
            "https://www.youtube.com/watch?v=\(videoId)"),
           watch.code == 200,
           let key = LiveChatCore.innertubeApiKey(watch.text),
           let initial = LiveChatCore.extractYtInitialData(watch.text) {
            let ver = LiveChatCore.innertubeClientVersion(watch.text)
                ?? "2.20240101.00.00"
            let info = LiveChatCore.findYtChatInfo(initial)
            if info.hasRenderer {
                return entryResult(gen: g, key: key, version: ver, info: info)
            }
        }
        // 路徑②：首頁抓 key → /next
        let home = try await ChatHTTP.request("https://www.youtube.com/")
        guard let key = LiveChatCore.innertubeApiKey(home.text) else {
            throw TranslationError.network(
                "無法取得 YouTube 公開聊天入口（HTTP \(home.code)，頁面可能被 consent／機器人檢查擋下）")
        }
        let ver = LiveChatCore.innertubeClientVersion(home.text)
            ?? "2.20240101.00.00"
        let r = try await ChatHTTP.request(
            "https://www.youtube.com/youtubei/v1/next?key=\(key)",
            method: "POST",
            jsonBody: ["context": ChatHTTP.innertubeContext(ver),
                       "videoId": videoId])
        guard r.code == 200, let json = LiveChatCore.parseJSON(Data(r.text.utf8))
        else {
            throw TranslationError.http(r.code, "/next")
        }
        let info = LiveChatCore.findYtChatInfo(json)
        return entryResult(gen: g, key: key, version: ver, info: info)
    }

    private func entryResult(gen g: Int, key: String, version: String,
                             info: YtChatInfo) -> YtEntry? {
        guard g == gen else { return nil }
        let k = LiveChatCore.classify(info)
        setKind(k)
        switch k {
        case .replay:
            // 已結束直播／首播存檔真的載入聊天重播，不再叫使用者換直播。
            replayKey = key
            replayVer = version
            replayNextCont = info.continuation
            replaySeekCont = nil
            replayExhausted = false
            replayShownCount = 0
            replayMsgs = []
            replayIds = []
            replayPlayerMs = -1
            replayLastPlayerMs = -1
            replayPlayerKnown = false
            for m in info.initialActions { replayAppend(m) }
            onStatus?("聊天重播載入中（跟隨播放進度）…")
            replayFetchPages(gen: g, maxPages: replayFollowMode ? 2 : 8,
                             targetOffsetMs: -1)
            return nil
        case .none:
            if info.hasRenderer && info.isReplay {
                onStatus?("沒有聊天室：聊天重播未開放。")
            } else if info.hasRenderer {
                onStatus?("沒有聊天室：聊天關閉／未開播／會員限定，不繞過。")
            } else {
                onStatus?("沒有聊天室：這是一般影片。")
            }
            return nil
        default:
            onStatus?("直播中聊天已連線，接收公開聊天中")
            for m in info.initialActions {
                if g != gen { break }
                emit(m)
            }
            return YtEntry(key: key, version: version,
                           continuation: info.continuation ?? "")
        }
    }

    private func youtubeLoop(gen g: Int, videoId: String) async {
        var failures = 0
        while g == gen && !stopped {
            do {
                guard let entry = try await ytChatEntry(gen: g, videoId: videoId)
                else { return }  // 重播已另行載入，或確定無聊天室
                var continuation: String? = entry.continuation
                var firstBatch = true
                while g == gen && !stopped, let cont = continuation {
                    let r = try await ChatHTTP.request(
                        "https://www.youtube.com/youtubei/v1/live_chat/get_live_chat?key=\(entry.key)",
                        method: "POST",
                        jsonBody: ["context": ChatHTTP.innertubeContext(entry.version),
                                   "continuation": cont])
                    if g != gen { return }
                    if r.code == 429 {
                        onStatus?("YouTube 要求放慢請求（429），30 秒後自動重試…")
                        try await Task.sleep(nanoseconds: 30_000_000_000)
                        continue
                    }
                    guard r.code == 200,
                          let resp = LiveChatCore.parseJSON(Data(r.text.utf8))
                    else { throw TranslationError.http(r.code, "get_live_chat") }
                    var msgs = LiveChatCore.parseYouTubeActions(resp)
                    failures = 0
                    if firstBatch && msgs.count > 12 {
                        msgs = Array(msgs.suffix(12))
                    }
                    firstBatch = false
                    for m in msgs {
                        if g != gen { return }
                        emit(m)
                    }
                    continuation = LiveChatCore.nextContinuation(resp)
                    if continuation == nil { break }
                    var waitMs = LiveChatCore.nextTimeoutMs(resp)
                    if waitMs < 2000 { waitMs = 3000 }
                    if waitMs > 10000 { waitMs = 10000 }
                    try await Task.sleep(
                        nanoseconds: UInt64(waitMs) * 1_000_000)
                }
                if g != gen { return }
                failures += 1
                if failures > 3 {
                    onStatus?("聊天連線已結束，按「重新連線」。")
                    return
                }
                onStatus?("聊天連線中斷，自動重新取得入口（第 \(failures) 次）…")
                try await Task.sleep(nanoseconds: UInt64(3 * failures) * 1_000_000_000)
            } catch is CancellationError {
                return
            } catch {
                if g != gen { return }
                failures += 1
                let msg = (error as? LocalizedError)?.errorDescription
                    ?? error.localizedDescription
                if failures > 4 {
                    onStatus?("聊天連線失敗：\(msg)，按「重新連線」。")
                    return
                }
                onStatus?("YouTube 聊天連線失敗（\(msg)），\(3 * failures) 秒後自動重試（第 \(failures)/4 次）…")
                try? await Task.sleep(nanoseconds: UInt64(3 * failures) * 1_000_000_000)
            }
        }
    }

    // ---------- 聊天重播引擎 ----------
    // Innertube live_chat/get_live_chat_replay：continuation 逐頁載入
    // （liveChatReplayContinuationData），seek 用 playerSeekContinuationData
    // ＋currentPlayerState.playerOffsetMs。真連線驗證（2026-12-20 沙盒）：
    // 存檔首頁 offset 0～97.9 秒、逐頁遞增，seek 跳窗 offset 對齊目標。
    private func replayAppend(_ m: ChatMessage) {
        let id = m.id.isEmpty
            ? "\(m.author)|\(m.videoOffsetMs)|\(m.text)" : m.id
        if replayIds.contains(id) { return }
        replayIds.insert(id)
        var i = replayMsgs.count
        while i > 0 && replayMsgs[i - 1].videoOffsetMs > m.videoOffsetMs { i -= 1 }
        replayMsgs.insert(m, at: i)
        while replayMsgs.count > 5000 {
            let old = replayMsgs.removeFirst()
            replayIds.remove(old.id.isEmpty
                ? "\(old.author)|\(old.videoOffsetMs)|\(old.text)" : old.id)
            if replayShownCount > 0 { replayShownCount -= 1 }
        }
    }

    private func replayLoadedToMs() -> Int64 {
        replayMsgs.last?.videoOffsetMs ?? -1
    }

    public var replayLoadedCount: Int { replayMsgs.count }
    public var replayLoadedToText: String {
        replayMsgs.isEmpty ? "—"
            : LiveChatCore.formatVideoTime(replayLoadedToMs())
    }

    // 背景逐頁載入；targetOffsetMs>=0 時載入到該影片時間為止（最多 maxPages 頁）。
    private func replayFetchPages(gen g: Int, maxPages: Int,
                                  targetOffsetMs: Int64) {
        if replayLoading || replayExhausted || replayNextCont == nil { return }
        replayLoading = true
        Task { [weak self] in
            guard let self = self else { return }
            var pages = 0
            do {
                while g == self.gen && self.kind == .replay
                    && pages < maxPages && self.replayNextCont != nil
                    && (targetOffsetMs < 0
                        || self.replayLoadedToMs() < targetOffsetMs) {
                    let offset = max(0, self.replayLoadedToMs())
                    let r = try await ChatHTTP.request(
                        "https://www.youtube.com/youtubei/v1/live_chat/get_live_chat_replay?key=\(self.replayKey)",
                        method: "POST",
                        jsonBody: [
                            "context": ChatHTTP.innertubeContext(self.replayVer),
                            "continuation": self.replayNextCont ?? "",
                            "currentPlayerState": [
                                "playerOffsetMs": String(offset)],
                        ])
                    if g != self.gen { self.replayLoading = false; return }
                    guard r.code == 200,
                          let resp = LiveChatCore.parseJSON(Data(r.text.utf8))
                    else {
                        throw TranslationError.http(r.code, "get_live_chat_replay")
                    }
                    for m in LiveChatCore.parseYouTubeActions(resp) {
                        self.replayAppend(m)
                    }
                    if let seek = LiveChatCore.replaySeekContinuation(resp) {
                        self.replaySeekCont = seek
                    }
                    self.replayNextCont =
                        LiveChatCore.replayNextContinuation(resp)
                    if self.replayNextCont == nil { self.replayExhausted = true }
                    pages += 1
                    self.onReplayLoaded?(self.replayMsgs)
                    if !self.replayFollowMode {
                        self.replayFeedBrowseNew()
                    } else {
                        self.handleReplayPlayerTime()
                    }
                }
                if g == self.gen && self.kind == .replay {
                    self.onStatus?(self.replayExhausted
                        ? "聊天重播已全部載入。"
                        : "聊天重播模式：訊息依播放進度同步顯示，也可切「全部載入瀏覽」。")
                }
            } catch {
                if g == self.gen {
                    let msg = (error as? LocalizedError)?.errorDescription
                        ?? error.localizedDescription
                    self.onStatus?("聊天重播載入失敗：\(msg)。下一步：確認網路後按「重新連線」。")
                }
            }
            self.replayLoading = false
        }
    }

    public func replayLoadMore() {
        guard kind == .replay else { return }
        if replayExhausted {
            onStatus?("聊天重播已全部載入。")
            return
        }
        replayFetchPages(gen: gen, maxPages: 10, targetOffsetMs: -1)
    }

    public func setReplayFollowMode(_ follow: Bool) {
        replayFollowMode = follow
        guard kind == .replay else { return }
        replayPaused = false
        if follow {
            replayResetDisplayTo(replayPlayerKnown ? replayPlayerMs + 2000 : -1)
            onStatus?("聊天重播模式：跟隨播放進度同步顯示。")
        } else {
            replayResetDisplayTo(Int64.max)
            replayFetchPages(gen: gen, maxPages: 8, targetOffsetMs: -1)
            onStatus?("聊天重播模式：全部載入瀏覽（不跟隨播放進度），可捲動看已載入訊息，按「載入更多」繼續。")
        }
    }

    public func setReplayPaused(_ paused: Bool) {
        replayPaused = paused
    }

    // 重排顯示：offset <= upToMs 的訊息（-1＝開頭前 60 則；
    // Int64.max＝全部已載入的最近 300 則）。
    private func replayResetDisplayTo(_ upToMs: Int64) {
        let snapshot = replayMsgs
        let target: Int
        if upToMs == Int64.max {
            target = snapshot.count
        } else if upToMs < 0 {
            target = min(60, snapshot.count)
        } else {
            target = LiveChatCore.countUpToOffset(snapshot, upToMs)
        }
        replayShownCount = target
        let from = max(0, target - (upToMs == Int64.max ? 300 : 80))
        onReplayReset?(Array(snapshot[from..<target]))
    }

    private func replayFeedBrowseNew() {
        if replayFollowMode { return }
        if replayShownCount > replayMsgs.count {
            replayShownCount = replayMsgs.count
        }
        for i in replayShownCount..<replayMsgs.count {
            onMessage?(replayMsgs[i])
        }
        replayShownCount = replayMsgs.count
    }

    // 播放器進度回報（View 每秒讀 WKWebView 內 IFrame infoDelivery）。
    // 只信任播放器實際載入同一支影片時的進度（由 View 保證 known）。
    public func updatePlayerTime(ms: Int64, known: Bool) {
        guard kind == .replay && replayFollowMode else { return }
        if known && ms >= 0 {
            let firstKnown = !replayPlayerKnown
            replayPlayerKnown = true
            replayPlayerMs = ms
            if firstKnown {
                let target = LiveChatCore.countUpToOffset(replayMsgs, ms + 2000)
                if target < replayShownCount - 5 || target > replayShownCount + 30 {
                    replayResetDisplayTo(ms + 2000)
                }
            } else if LiveChatCore.isSeekJump(replayLastPlayerMs, ms) {
                replayOnSeek(targetMs: ms)
            }
            replayLastPlayerMs = ms
            handleReplayPlayerTime()
        } else if !replayPlayerKnown && replayShownCount == 0
                    && !replayMsgs.isEmpty {
            // 尚未播放／未載入播放器時先顯示開頭訊息不空白
            replayResetDisplayTo(-1)
        }
    }

    private func replayOnSeek(targetMs: Int64) {
        let loadedTo = replayLoadedToMs()
        let loadedFrom = replayMsgs.first?.videoOffsetMs ?? -1
        if targetMs <= loadedTo && (loadedFrom < 0 || targetMs >= loadedFrom - 60000) {
            replayResetDisplayTo(targetMs + 2000)
            onStatus?("聊天重播模式：已跳到影片 \(LiveChatCore.formatVideoTime(targetMs)) 附近的訊息。")
            return
        }
        // 跳到已載入範圍外：用 playerSeek continuation 直接跳抓該時間窗
        guard let seekCont = replaySeekCont else {
            replayFetchPages(gen: gen, maxPages: 20,
                             targetOffsetMs: targetMs + 180000)
            replayResetDisplayTo(targetMs + 2000)
            return
        }
        if replayLoading { return }
        replayLoading = true
        let g = gen
        onStatus?("聊天重播模式：跳轉到影片 \(LiveChatCore.formatVideoTime(targetMs))，載入該時間附近訊息…")
        Task { [weak self] in
            guard let self = self else { return }
            do {
                let r = try await ChatHTTP.request(
                    "https://www.youtube.com/youtubei/v1/live_chat/get_live_chat_replay?key=\(self.replayKey)",
                    method: "POST",
                    jsonBody: [
                        "context": ChatHTTP.innertubeContext(self.replayVer),
                        "continuation": seekCont,
                        "currentPlayerState": [
                            "playerOffsetMs": String(targetMs)],
                    ])
                if g != self.gen { self.replayLoading = false; return }
                guard r.code == 200,
                      let resp = LiveChatCore.parseJSON(Data(r.text.utf8))
                else {
                    throw TranslationError.http(r.code, "get_live_chat_replay")
                }
                self.replayMsgs = []
                self.replayIds = []
                for m in LiveChatCore.parseYouTubeActions(resp) {
                    self.replayAppend(m)
                }
                if let seek = LiveChatCore.replaySeekContinuation(resp) {
                    self.replaySeekCont = seek
                }
                self.replayNextCont = LiveChatCore.replayNextContinuation(resp)
                self.replayExhausted = self.replayNextCont == nil
                self.onReplayLoaded?(self.replayMsgs)
                self.replayResetDisplayTo(targetMs + 2000)
                self.onStatus?("聊天重播模式：已跳到影片 \(LiveChatCore.formatVideoTime(targetMs)) 附近的訊息，跟隨播放進度同步顯示。")
            } catch {
                if g == self.gen {
                    let msg = (error as? LocalizedError)?.errorDescription
                        ?? error.localizedDescription
                    self.onStatus?("聊天重播跳轉載入失敗：\(msg)。下一步：按「重新連線」或切「全部載入瀏覽」。")
                }
            }
            self.replayLoading = false
            if g == self.gen {
                self.replayFetchPages(gen: g, maxPages: 2,
                                      targetOffsetMs: targetMs + 600000)
            }
        }
    }

    // 跟隨模式：顯示到目前播放進度為止的訊息，並預載前方緩衝。
    private func handleReplayPlayerTime() {
        guard kind == .replay && replayFollowMode && !replayPaused else { return }
        if !replayPlayerKnown {
            if replayShownCount == 0 && !replayMsgs.isEmpty {
                replayResetDisplayTo(-1)
            }
            return
        }
        let target = LiveChatCore.countUpToOffset(replayMsgs, replayPlayerMs + 2000)
        if target < replayShownCount {
            replayResetDisplayTo(replayPlayerMs + 2000)
        } else {
            let feedTo = min(target, replayShownCount + 60)
            if feedTo > replayShownCount {
                for i in replayShownCount..<feedTo {
                    onMessage?(replayMsgs[i])
                }
                replayShownCount = feedTo
            }
        }
        if !replayExhausted && replayLoadedToMs() < replayPlayerMs + 300000 {
            replayFetchPages(gen: gen, maxPages: 3,
                             targetOffsetMs: replayPlayerMs + 600000)
        }
    }
}

// ---------- 免金鑰搜尋服務 ----------
@MainActor
public struct SearchService {
    public let settings: SettingsStore
    public let auth: ChatAuthService

    public init(settings: SettingsStore, auth: ChatAuthService) {
        self.settings = settings
        self.auth = auth
    }

    // 回傳 (page, 來源說明)；失敗 throw 白話訊息（不假裝結果）。
    public func searchYouTube(keyword: String, liveOnly: Bool, sortIdx: Int,
                              continuation: String?,
                              state: inout (key: String, version: String,
                                            usingDataApi: Bool))
        async throws -> (page: SearchPage, source: String) {
        let apiKey = settings.ytApiKey
        if let continuation = continuation, state.usingDataApi {
            let page = try await searchYouTubeDataApi(
                keyword: keyword, liveOnly: liveOnly, sortIdx: sortIdx,
                pageToken: continuation, apiKey: apiKey)
            return (page, "官方 Data API（金鑰備援）")
        }
        do {
            if let continuation = continuation {
                let r = try await ChatHTTP.request(
                    "https://www.youtube.com/youtubei/v1/search?key=\(state.key)",
                    method: "POST",
                    jsonBody: ["context": ChatHTTP.innertubeContext(state.version),
                               "continuation": continuation])
                guard r.code == 200,
                      let json = LiveChatCore.parseJSON(Data(r.text.utf8))
                else {
                    throw TranslationError.network("Innertube search HTTP \(r.code)")
                }
                let page = SearchCore.parseYouTube(json)
                if page.results.isEmpty {
                    throw TranslationError.network("下一頁沒有解析到結果（格式可能已變）")
                }
                return (page, "免金鑰 Innertube")
            }
            let sp = SearchCore.youtubeSp(liveOnly: liveOnly, sortIdx: sortIdx)
            var url = "https://www.youtube.com/results?search_query="
                + ChatAuthCore.enc(keyword)
            if let sp = sp { url += "&sp=" + ChatAuthCore.enc(sp) }
            let r = try await ChatHTTP.request(url)
            guard r.code == 200 else {
                throw TranslationError.network(
                    "搜尋頁 HTTP \(r.code)"
                    + (r.code == 429 ? "（YouTube 要求放慢請求，稍後再試）" : ""))
            }
            guard let initial = LiveChatCore.extractYtInitialData(r.text) else {
                throw TranslationError.network(
                    "搜尋頁解析失敗（可能被 consent／機器人檢查擋下）")
            }
            if let key = LiveChatCore.innertubeApiKey(r.text) { state.key = key }
            state.version = LiveChatCore.innertubeClientVersion(r.text)
                ?? "2.20240101.00.00"
            var page = SearchCore.parseYouTube(initial)
            if liveOnly {
                page.results = page.results.filter { $0.live }
            }
            return (page, "免金鑰 Innertube")
        } catch {
            if !apiKey.isEmpty && continuation == nil {
                state.usingDataApi = true
                let page = try await searchYouTubeDataApi(
                    keyword: keyword, liveOnly: liveOnly, sortIdx: sortIdx,
                    pageToken: nil, apiKey: apiKey)
                let msg = (error as? LocalizedError)?.errorDescription
                    ?? error.localizedDescription
                return (page, "官方 Data API（金鑰備援，免金鑰失敗：\(msg)）")
            }
            throw error
        }
    }

    private func searchYouTubeDataApi(keyword: String, liveOnly: Bool,
                                      sortIdx: Int, pageToken: String?,
                                      apiKey: String) async throws -> SearchPage {
        if apiKey.isEmpty {
            throw TranslationError.network("尚未填 YouTube Data API 金鑰備援")
        }
        let order = sortIdx == 1 ? "viewCount" : (sortIdx == 2 ? "date" : "relevance")
        var url = "https://www.googleapis.com/youtube/v3/search"
            + "?part=snippet&type=video&maxResults=20"
            + "&q=" + ChatAuthCore.enc(keyword)
            + (liveOnly ? "&eventType=live" : "")
            + "&order=" + order
            + "&key=" + ChatAuthCore.enc(apiKey)
        if let pageToken = pageToken {
            url += "&pageToken=" + ChatAuthCore.enc(pageToken)
        }
        let r = try await ChatHTTP.request(url)
        guard r.code == 200 else {
            throw TranslationError.network(
                "Data API HTTP \(r.code)（金鑰／配額可能有問題）")
        }
        return SearchCore.parseYouTubeDataApi(
            LiveChatCore.parseJSON(Data(r.text.utf8)))
    }

    public func searchTwitch(keyword: String, liveOnly: Bool,
                             cursor: String?)
        async throws -> (page: SearchPage, source: String) {
        // 已設定 Client ID＋登入：官方 Helix search/channels 完整搜尋
        // （可分頁；與發言共用同一登入 token，scope 只 user:write:chat，
        // 搜尋不需額外 scope）
        if auth.isConfigured("twitch") && auth.isLoggedIn("twitch"),
           let token = try? await auth.validAccessToken("twitch") {
            var url = "https://api.twitch.tv/helix/search/channels"
                + "?query=" + ChatAuthCore.enc(keyword)
                + "&live_only=\(liveOnly)&first=20"
            if let cursor = cursor {
                url += "&after=" + ChatAuthCore.enc(cursor)
            }
            let r = try await ChatHTTP.request(url, extraHeaders: [
                "Authorization": "Bearer \(token)",
                "Client-Id": settings.twitchClientId,
            ])
            guard r.code == 200 else {
                throw TranslationError.network(
                    "Twitch 官方搜尋 HTTP \(r.code)（登入可能過期，請重新登入）")
            }
            return (SearchCore.parseTwitchHelix(
                        LiveChatCore.parseJSON(Data(r.text.utf8)),
                        liveOnly: liveOnly),
                    "官方 Helix（你的 Client ID 登入）")
        }
        if cursor != nil {
            throw TranslationError.network(
                "免金鑰 Twitch 目錄搜尋不支援下一頁，"
                + "完成登入設定後可用官方搜尋分頁")
        }
        // 免金鑰備援（v0.2.2 同步 Android v1.6.15）：searchFor 已被
        // integrity check 擋下（真連線實測 IntegrityCheckFailed），
        // 不偽造 integrity、不冒充登入，改公開目錄 GraphQL：精確頻道
        // user(login)＋精確分類 game(name) 直播＋熱門／中文／日文／
        // 英文／韓文目錄首頁（各 30）關鍵字過濾。非全站搜尋，來源
        // 說明明講、零結果誠實；完整搜尋請完成官方登入走上方 Helix。
        // Client-Id 為 Twitch 網頁公開識別（非使用者憑證、只讀公開
        // 目錄、不用於登入發言，與 Android 版相同）。
        var found: [String: SearchResultItem] = [:]
        var order: [String] = []
        func add(_ page: SearchPage) {
            for r in page.results where found[r.id] == nil {
                found[r.id] = r
                order.append(r.id)
            }
        }
        let loginKw = keyword.lowercased()
        if loginKw.range(of: "^[a-z0-9_]{3,25}$",
                         options: .regularExpression) != nil {
            let resp = try await twitchGql(
                "query($login:String!){user(login:$login)"
                + "{login displayName stream{title viewersCount "
                + "game{displayName}}}}",
                variables: ["login": loginKw])
            add(SearchCore.parseTwitchUser(resp, liveOnly: liveOnly))
        }
        let gameResp = try await twitchGql(
            "query($name:String!){game(name:$name)"
            + "{streams(first:30){edges{node{title viewersCount "
            + "broadcaster{login displayName} game{displayName}}}}}}",
            variables: ["name": keyword])
        add(SearchCore.parseTwitchDirectory(gameResp, filterKw: nil))
        for lang in ["", "ZH", "JA", "EN", "KO"] {
            let q = "query{streams(first:30"
                + (lang.isEmpty
                    ? "" : ",options:{languages:[" + lang + "]}")
                + "){edges{node{title viewersCount "
                + "broadcaster{login displayName} game{displayName}}}}}"
            let resp = try await twitchGql(q, variables: nil)
            add(SearchCore.parseTwitchDirectory(resp, filterKw: keyword))
        }
        var page = SearchPage()
        page.results = order.compactMap { found[$0] }
        return (page,
                "免金鑰公開目錄（非全站搜尋；完整搜尋請完成 Twitch 官方登入）")
    }

    private func twitchGql(_ query: String,
                           variables: [String: Any]?)
        async throws -> [String: Any]? {
        var body: [String: Any] = ["query": query]
        if let variables = variables { body["variables"] = variables }
        let r = try await ChatHTTP.request(
            "https://gql.twitch.tv/gql", method: "POST", jsonBody: body,
            extraHeaders: ["Client-Id": "kimne78kx3ncx6brgo4mv6wki5h1ko"])
        guard r.code == 200 else {
            throw TranslationError.network("Twitch 公開目錄 HTTP \(r.code)")
        }
        return LiveChatCore.parseJSON(Data(r.text.utf8))
    }

    public static func platformSearchURL(platformIdx: Int,
                                         keyword: String) -> String {
        switch platformIdx {
        case 1:
            return "https://www.twitch.tv/search?term="
                + ChatAuthCore.enc(keyword)
        case 2:
            return BilibiliCore.platformSearchURL(keyword: keyword)
        default:
            return "https://www.youtube.com/results?search_query="
                + ChatAuthCore.enc(keyword)
        }
    }
}

// ---------- 登入發言服務（官方 OAuth，自建 Client ID） ----------
// Google：iOS 類型用戶端＋PKCE＋ASWebAuthenticationSession 系統授權頁
// （不用 WebView 登入），reversed client ID scheme 回呼，無 client secret。
// Twitch：官方 device code flow。token 只存 Keychain、遮罩顯示，不進 repo。
@MainActor
public final class ChatAuthService: ObservableObject {
    @Published public var statusText: String = ""
    // 登入進行中平台（google／twitch），介面顯示忙碌與取消，
    // 避免連按產生多個授權流程看起來像沒反應。
    @Published public var busyPlatform: String?
    private var loginCancelled = false

    private let settings: SettingsStore
    private var authSession: ASWebAuthenticationSession?
    private var presentationProvider = AuthPresentationProvider()

    public init(settings: SettingsStore) {
        self.settings = settings
    }

    public func isConfigured(_ platform: String) -> Bool {
        platform == "google"
            ? !settings.googleClientId.isEmpty
            : !settings.twitchClientId.isEmpty
    }

    public func isLoggedIn(_ platform: String) -> Bool {
        loadToken(platform) != nil
    }

    public func tokenState(_ platform: String) -> String {
        guard let tok = loadToken(platform) else { return "未登入" }
        let exp = (tok["expiresAt"] as? NSNumber)?.doubleValue ?? 0
        let access = (tok["access"] as? String) ?? ""
        let valid = exp > Date().timeIntervalSince1970 * 1000
        return "已登入（token \(ChatAuthCore.mask(access))，"
            + (valid ? "有效中" : "已過期將自動刷新") + "）"
    }

    public func cancelLogin() {
        loginCancelled = true
        authSession?.cancel()
        statusText = "已取消登入（未保存任何 token）。"
    }

    public func logout(_ platform: String) {
        KeychainStore.save("", account: "token-\(platform)")
        statusText = "\(platform == "google" ? "Google" : "Twitch") 已登出，保存的登入 token 已清除。"
        objectWillChange.send()
    }

    private func saveToken(_ platform: String, _ resp: [String: Any],
                           oldRefresh: String?) {
        var tok: [String: Any] = [:]
        tok["access"] = (resp["access_token"] as? String) ?? ""
        let refresh = (resp["refresh_token"] as? String) ?? oldRefresh ?? ""
        tok["refresh"] = refresh
        let expiresIn = (resp["expires_in"] as? NSNumber)?.doubleValue ?? 3600
        tok["expiresAt"] = (Date().timeIntervalSince1970 + expiresIn) * 1000
        if let data = try? JSONSerialization.data(withJSONObject: tok) {
            KeychainStore.save(String(data: data, encoding: .utf8) ?? "",
                               account: "token-\(platform)")
        }
        objectWillChange.send()
    }

    private func loadToken(_ platform: String) -> [String: Any]? {
        let raw = KeychainStore.load(account: "token-\(platform)")
        if raw.isEmpty { return nil }
        return LiveChatCore.parseJSON(Data(raw.utf8))
    }

    // 取得有效 access token（過期自動 refresh）；未登入回 nil
    public func validAccessToken(_ platform: String) async throws -> String? {
        guard let tok = loadToken(platform) else { return nil }
        let exp = (tok["expiresAt"] as? NSNumber)?.doubleValue ?? 0
        if exp > Date().timeIntervalSince1970 * 1000 + 60000 {
            return (tok["access"] as? String) ?? ""
        }
        let refresh = (tok["refresh"] as? String) ?? ""
        if refresh.isEmpty { return nil }
        let r: (code: Int, text: String)
        if platform == "google" {
            r = try await ChatHTTP.request(
                "https://oauth2.googleapis.com/token", method: "POST",
                formBody: ChatAuthCore.googleRefreshBody(
                    clientId: settings.googleClientId, refreshToken: refresh))
        } else {
            r = try await ChatHTTP.request(
                "https://id.twitch.tv/oauth2/token", method: "POST",
                formBody: ChatAuthCore.twitchRefreshBody(
                    clientId: settings.twitchClientId, refreshToken: refresh))
        }
        guard r.code == 200,
              let json = LiveChatCore.parseJSON(Data(r.text.utf8)) else {
            throw TranslationError.network(ChatAuthCore.classifySendError(
                platform: platform == "google" ? "Google" : "Twitch",
                httpCode: r.code, body: r.text))
        }
        saveToken(platform, json, oldRefresh: refresh)
        return (loadToken(platform)?["access"] as? String) ?? ""
    }

    // ---------- Google 登入 ----------
    public func googleLogin() async throws {
        if busyPlatform != nil {
            throw TranslationError.network(
                "已有登入進行中，請先完成或按取消登入。")
        }
        let clientId = settings.googleClientId
            .trimmingCharacters(in: .whitespaces)
        if let problem = ChatAuthCore.clientIdProblem(
            platform: "google", clientId: clientId) {
            statusText = problem
            throw TranslationError.network(problem)
        }
        guard let scheme = ChatAuthCore.reversedClientScheme(
            clientId) else {
            throw TranslationError.network(
                "Google Client ID 格式不對。")
        }
        busyPlatform = "google"
        loginCancelled = false
        statusText = "正在開啟 Google 系統授權頁…"
        defer { busyPlatform = nil }
        let verifier = Self.randomBase64URL(bytes: 48)
        let state = Self.randomBase64URL(bytes: 16)
        let challenge = Self.codeChallenge(verifier)
        guard let urlString = ChatAuthCore.googleAuthURL(
                clientId: clientId, challenge: challenge, state: state),
              let url = URL(string: urlString) else {
            throw TranslationError.badURL
        }
        let callbackURL: URL = try await withCheckedThrowingContinuation { cont in
            var resumed = false
            func resumeOnce(_ result: Result<URL, Error>) {
                if resumed { return }
                resumed = true
                cont.resume(with: result)
            }
            let session = ASWebAuthenticationSession(
                url: url, callbackURLScheme: scheme) { cbURL, error in
                if let cbURL = cbURL {
                    resumeOnce(.success(cbURL))
                } else {
                    resumeOnce(.failure(TranslationError.network(
                        "授權被取消或失敗（\(error?.localizedDescription ?? "無回應")）。下一步：確認 Client ID 類型為「iOS」、同意畫面已加測試使用者，再重新登入。")))
                }
            }
            session.presentationContextProvider = presentationProvider
            session.prefersEphemeralWebBrowserSession = false
            authSession = session
            if !session.start() {
                resumeOnce(.failure(TranslationError.network(
                    "無法開啟系統授權頁（可能沒有可用的視窗）。"
                    + "下一步：把主視窗移到前景後重新按登入。")))
            }
        }
        if loginCancelled {
            throw TranslationError.network("已取消登入。")
        }
        let parsed = ChatAuthCore.parseCallback(callbackURL)
        guard parsed.error.isEmpty, !parsed.code.isEmpty,
              parsed.state == state else {
            throw TranslationError.network(
                "授權被取消或 state 不符（\(parsed.error.isEmpty ? "無回應" : parsed.error)）。下一步：重新登入。")
        }
        guard let body = ChatAuthCore.googleTokenBody(
            clientId: clientId, code: parsed.code, verifier: verifier) else {
            throw TranslationError.badURL
        }
        let r = try await ChatHTTP.request(
            "https://oauth2.googleapis.com/token", method: "POST",
            formBody: body)
        guard r.code == 200,
              let json = LiveChatCore.parseJSON(Data(r.text.utf8)) else {
            throw TranslationError.network(ChatAuthCore.classifySendError(
                platform: "Google", httpCode: r.code, body: r.text))
        }
        saveToken("google", json, oldRefresh: nil)
        statusText = "Google／YouTube 登入成功。"
    }

    private static func randomBase64URL(bytes: Int) -> String {
        var data = Data(count: bytes)
        _ = data.withUnsafeMutableBytes { ptr in
            SecRandomCopyBytes(kSecRandomDefault, bytes, ptr.baseAddress!)
        }
        return data.base64EncodedString()
            .replacingOccurrences(of: "+", with: "-")
            .replacingOccurrences(of: "/", with: "_")
            .replacingOccurrences(of: "=", with: "")
    }

    private static func codeChallenge(_ verifier: String) -> String {
        let digest = SHA256.hash(data: Data(verifier.utf8))
        return Data(digest).base64EncodedString()
            .replacingOccurrences(of: "+", with: "-")
            .replacingOccurrences(of: "/", with: "_")
            .replacingOccurrences(of: "=", with: "")
    }

    // ---------- Twitch 登入（device code） ----------
    // onCode(userCode, verificationURI)：顯示代碼並開啟啟用頁。
    public func twitchLogin(onCode: (String, String) -> Void) async throws {
        if busyPlatform != nil {
            throw TranslationError.network(
                "已有登入進行中，請先完成或按取消登入。")
        }
        let clientId = settings.twitchClientId
            .trimmingCharacters(in: .whitespaces)
        if let problem = ChatAuthCore.clientIdProblem(
            platform: "twitch", clientId: clientId) {
            statusText = problem
            throw TranslationError.network(problem)
        }
        busyPlatform = "twitch"
        loginCancelled = false
        statusText = "正在向 Twitch 取得裝置代碼…"
        defer { busyPlatform = nil }
        let r = try await ChatHTTP.request(
            "https://id.twitch.tv/oauth2/device", method: "POST",
            formBody: ChatAuthCore.twitchDeviceBody(clientId: clientId))
        guard r.code == 200,
              let d = LiveChatCore.parseJSON(Data(r.text.utf8)) else {
            throw TranslationError.network(ChatAuthCore.classifySendError(
                platform: "Twitch", httpCode: r.code, body: r.text))
        }
        let userCode = (d["user_code"] as? String) ?? ""
        let verify = (d["verification_uri"] as? String)
            ?? "https://www.twitch.tv/activate"
        let deviceCode = (d["device_code"] as? String) ?? ""
        let interval = max(5, (d["interval"] as? NSNumber)?.intValue ?? 5)
        let deadline = Date().addingTimeInterval(
            (d["expires_in"] as? NSNumber)?.doubleValue ?? 1800)
        onCode(userCode, verify)
        while Date() < deadline {
            if loginCancelled {
                throw TranslationError.network("已取消登入。")
            }
            try await Task.sleep(nanoseconds: UInt64(interval) * 1_000_000_000)
            let tr = try await ChatHTTP.request(
                "https://id.twitch.tv/oauth2/token", method: "POST",
                formBody: ChatAuthCore.twitchDeviceTokenBody(
                    clientId: clientId, deviceCode: deviceCode))
            if tr.code == 200,
               let json = LiveChatCore.parseJSON(Data(tr.text.utf8)) {
                saveToken("twitch", json, oldRefresh: nil)
                statusText = "Twitch 登入成功。"
                return
            }
            if !tr.text.contains("authorization_pending")
                && !tr.text.contains("slow_down") {
                throw TranslationError.network(ChatAuthCore.classifySendError(
                    platform: "Twitch", httpCode: tr.code, body: tr.text))
            }
        }
        throw TranslationError.network("裝置代碼已過期，請重新登入。")
    }

    // 測試連線：驗證 token 有效與權限（不送訊息、不耗發言配額）。
    public func testConnection(_ platform: String) async -> (ok: Bool, message: String) {
        do {
            guard let token = try await validAccessToken(platform) else {
                return (false, "尚未登入：先按上方登入按鈕授權，再測試連線。")
            }
            if platform == "google" {
                let r = try await ChatHTTP.request(
                    "https://oauth2.googleapis.com/tokeninfo?access_token="
                    + ChatAuthCore.enc(token))
                if r.code == 200,
                   let o = LiveChatCore.parseJSON(Data(r.text.utf8)) {
                    let scopeOk = ((o["scope"] as? String) ?? "")
                        .contains("youtube.force-ssl")
                    let expires = (o["expires_in"] as? NSNumber)?.intValue ?? 0
                    return scopeOk
                        ? (true, "✓ 連線成功：Google 登入有效，權限包含送聊天訊息（約 \(expires) 秒後過期，App 會自動刷新）。")
                        : (false, "登入有效但權限缺少送聊天訊息，請重新登入授權。")
                }
                return (false, "測試失敗（HTTP \(r.code)）：登入可能已過期，請重新登入。")
            }
            let r = try await ChatHTTP.request(
                "https://id.twitch.tv/oauth2/validate",
                extraHeaders: ["Authorization": "OAuth \(token)"])
            if r.code == 200,
               let o = LiveChatCore.parseJSON(Data(r.text.utf8)) {
                let login = (o["login"] as? String) ?? ""
                return (true, "✓ 連線成功：Twitch 登入有效（帳號 \(login)），可送聊天訊息，搜尋共用此登入走官方完整搜尋。")
            }
            return (false, "測試失敗（HTTP \(r.code)）：登入可能已過期，請重新登入。")
        } catch {
            return (false, "測試連線失敗：\(error.localizedDescription)。確認網路後再試，或重新登入。")
        }
    }

    // ---------- 送出 ----------
    public func sendYouTube(videoId: String, text: String) async -> String {
        if settings.googleClientId.isEmpty {
            return "尚未設定 Google 登入發言（按發言框旁「設定登入發言」逐步引導）"
        }
        do {
            guard let token = try await validAccessToken("google") else {
                return "尚未登入 Google／YouTube（登入後再送）"
            }
            let v = try await ChatHTTP.request(
                "https://www.googleapis.com/youtube/v3/videos"
                + "?part=liveStreamingDetails&id=" + ChatAuthCore.enc(videoId),
                extraHeaders: ["Authorization": "Bearer \(token)"])
            guard v.code == 200 else {
                return ChatAuthCore.classifySendError(
                    platform: "YouTube", httpCode: v.code, body: v.text)
            }
            guard let liveChatId = ChatAuthCore.activeLiveChatId(
                LiveChatCore.parseJSON(Data(v.text.utf8))) else {
                return "找不到進行中的聊天室：直播未開始／已結束／聊天關閉，無法發言"
            }
            let r = try await ChatHTTP.request(
                "https://www.googleapis.com/youtube/v3/liveChat/messages?part=snippet",
                method: "POST",
                jsonBody: ChatAuthCore.youtubeInsertBody(
                    liveChatId: liveChatId, text: text),
                extraHeaders: ["Authorization": "Bearer \(token)"])
            guard r.code == 200 else {
                return ChatAuthCore.classifySendError(
                    platform: "YouTube", httpCode: r.code, body: r.text)
            }
            return "已送出到 YouTube 聊天室"
        } catch {
            return (error as? LocalizedError)?.errorDescription
                ?? error.localizedDescription
        }
    }

    public func sendTwitch(channel: String, text: String) async -> String {
        let clientId = settings.twitchClientId
        if clientId.isEmpty {
            return "尚未設定 Twitch 登入發言（按發言框旁「設定登入發言」逐步引導）"
        }
        do {
            guard let token = try await validAccessToken("twitch") else {
                return "尚未登入 Twitch（登入後再送）"
            }
            let headers = ["Authorization": "Bearer \(token)",
                           "Client-Id": clientId]
            let me = try await ChatHTTP.request(
                "https://api.twitch.tv/helix/users", extraHeaders: headers)
            guard me.code == 200 else {
                return ChatAuthCore.classifySendError(
                    platform: "Twitch", httpCode: me.code, body: me.text)
            }
            let senderId = ChatAuthCore.helixUserId(
                LiveChatCore.parseJSON(Data(me.text.utf8)))
            let bc = try await ChatHTTP.request(
                "https://api.twitch.tv/helix/users?login="
                + ChatAuthCore.enc(channel), extraHeaders: headers)
            guard bc.code == 200 else {
                return ChatAuthCore.classifySendError(
                    platform: "Twitch", httpCode: bc.code, body: bc.text)
            }
            let broadcasterId = ChatAuthCore.helixUserId(
                LiveChatCore.parseJSON(Data(bc.text.utf8)))
            guard let senderId = senderId, let broadcasterId = broadcasterId
            else {
                return "找不到 Twitch 頻道或登入帳號，無法發言"
            }
            let r = try await ChatHTTP.request(
                "https://api.twitch.tv/helix/chat/messages", method: "POST",
                jsonBody: ChatAuthCore.twitchSendBody(
                    broadcasterId: broadcasterId, senderId: senderId,
                    message: text),
                extraHeaders: headers)
            guard r.code == 200 else {
                return ChatAuthCore.classifySendError(
                    platform: "Twitch", httpCode: r.code, body: r.text)
            }
            let drop = ChatAuthCore.twitchDropReason(
                LiveChatCore.parseJSON(Data(r.text.utf8)))
            return drop == nil
                ? "已送出到 Twitch 聊天室（#\(channel)）"
                : "Twitch 未送出：\(drop ?? "")"
        } catch {
            return (error as? LocalizedError)?.errorDescription
                ?? error.localizedDescription
        }
    }
}

final class AuthPresentationProvider: NSObject,
    ASWebAuthenticationPresentationContextProviding {
    func presentationAnchor(for session: ASWebAuthenticationSession)
        -> ASPresentationAnchor {
        // 設定視窗／主視窗任一可見視窗；全無時回空 anchor
        // 會讓 start() 失敗，呼叫端已白話提示移主視窗前景。
        return NSApp.keyWindow ?? NSApp.mainWindow
            ?? NSApp.windows.first { $0.isVisible }
            ?? ASPresentationAnchor()
    }
}
