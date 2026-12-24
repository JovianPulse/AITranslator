import Foundation

// PLaMo 3 Translate＋Hy-MT3 純邏輯（iOS v0.4.8／macOS v0.1.9
// 鏡像，同一份檔案；平台差異只在 #if 內的目錄文案與本地端點
// 預設主機）。對齊 Android v1.6.27 TranslateTemplatesCore。
// 官方規格 2026-12-24 查證：PLaMo 雲端翻譯參數放
// chat_template_kwargs、不可 system role；本地 GGUF 用
// [plamo-translate] leading system。Hy-MT3 用官方中文 prompt、
// 語言寫全稱。兩者純文字，無圖片/OCR/語音。mock 驗證，
// 不宣稱真 API 已通；本地 GGUF 未實跑。
public enum TranslateTemplatesCore {
    public enum Kind: Equatable {
        case generic, plamoCloud, hymtCloud, plamoLocal, hymtLocal
        public var isTextOnly: Bool { self != .generic }
        public var isCloud: Bool {
            self == .plamoCloud || self == .hymtCloud
        }
        public var displayName: String {
            switch self {
            case .plamoCloud, .plamoLocal: return "PLaMo"
            case .hymtCloud, .hymtLocal: return "Hy-MT3"
            case .generic: return "雲端翻譯"
            }
        }
    }

    public static let plamoEndpoint =
        "https://api.platform.preferredai.jp/v1"
    public static let plamoModel = "plamo-3.0-translate"
    public static let plamoTrialModel = "plamo-3.0-translate-trial"
    public static let hymtEndpointGZ =
        "https://tokenhub.tencentmaas.com/v1"
    public static let hymtEndpointSG =
        "https://tokenhub-intl.tencentmaas.com/v1"
    public static let hymtModel = "hy-mt3-pro"
    public static let hymtPlusModel = "hy-mt3-plus"
    public static let hymtLiteModel = "hy-mt3-lite"

    public static let templatePlamo = "plamo-cloud"
    public static let templateHymt = "hymt-cloud"
    public static let templatePlamoLocal = "plamo-local"
    public static let templateHymtLocal = "hymt-local"

    // 說明精簡：價格/授權/資料送出各一句（2026-12-24 查證）。
    // 與 Android 差異：本兩版無 ML Kit，失敗退回原引擎或原文。
    public static let plamoPriceNote =
        "價格（2026-12-24 查證）：正式版輸入 66、輸出 275 日圓/百萬 token（含稅）；試用版至 2027-01-31 免費，之後價格未公布。"
    public static let plamoLicenseNote =
        "授權：PLaMo Community License，個人/非商用免費免登記，商用依營收登記或另簽約。"
    public static let plamoDataNote =
        "資料：翻譯文字送 Preferred Networks，失敗退回原引擎或原文。"
    public static let hymtPriceNote =
        "價格（2026-12-24 查證）：pro/plus 輸入 0.5、輸出 2 元人民幣/百萬 token，lite 輸入 0.3、輸出 1.2 元。"
    public static let hymtLicenseNote =
        "授權：Apache-2.0 可商用再散布（保留授權聲明）；需騰訊雲帳號開通，台灣註冊/付款請以官方為準。"
    public static let hymtDataNote =
        "資料：翻譯文字送騰訊混元 TokenHub，失敗退回原引擎或原文。"
    public static let textOnlyNote =
        "純文字模型：只翻文字，圖片先經 OCR。"

    static func norm(_ endpoint: String) -> String {
        var e = endpoint.trimmingCharacters(in: .whitespaces)
        while e.hasSuffix("/") { e.removeLast() }
        return e
    }
    public static func isPlamoEndpoint(_ endpoint: String) -> Bool {
        norm(endpoint).lowercased() == plamoEndpoint
    }
    public static func isHymtEndpoint(_ endpoint: String) -> Bool {
        let e = norm(endpoint).lowercased()
        return e == hymtEndpointGZ || e == hymtEndpointSG
    }
    public static func isLocalEndpoint(_ url: String) -> Bool {
        let u = url.lowercased()
        if u.contains("://localhost") || u.contains("://127.")
            || u.contains("://192.168.") || u.contains("://10.") {
            return true
        }
        // 172.16.0.0/12
        guard let r = u.range(of: "://172.") else { return false }
        let rest = u[r.upperBound...]
        let second = Int(rest.prefix(while: { $0.isNumber })) ?? -1
        return (16...31).contains(second)
    }

    /// 依端點＋模型辨識翻譯格式；本地靠模型名含 plamo/hy-mt。
    public static func kindOf(endpoint: String,
                              model: String) -> Kind {
        if isPlamoEndpoint(endpoint) { return .plamoCloud }
        if isHymtEndpoint(endpoint) { return .hymtCloud }
        if isLocalEndpoint(endpoint) {
            let m = model.lowercased()
            if m.contains("plamo") { return .plamoLocal }
            if m.contains("hy-mt") { return .hymtLocal }
        }
        return .generic
    }

    /// 範本旗標是否仍對應目前端點/模型（手改走自動失效）。
    public static func templateMatches(_ templateId: String,
                                       endpoint: String,
                                       model: String) -> Bool {
        let kind = kindOf(endpoint: endpoint, model: model)
        switch templateId {
        case templatePlamo: return kind == .plamoCloud
        case templateHymt: return kind == .hymtCloud
        case templatePlamoLocal: return kind == .plamoLocal
        case templateHymtLocal: return kind == .hymtLocal
        default: return false
        }
    }
    public static func templateId(for kind: Kind) -> String {
        switch kind {
        case .plamoCloud: return templatePlamo
        case .hymtCloud: return templateHymt
        case .plamoLocal: return templatePlamoLocal
        case .hymtLocal: return templateHymtLocal
        case .generic: return ""
        }
    }

    public static func hostOf(_ url: String) -> String {
        var u = url.trimmingCharacters(in: .whitespaces)
        if let r = u.range(of: "://") { u = String(u[r.upperBound...]) }
        if let i = u.firstIndex(of: "/") { u = String(u[..<i]) }
        if let i = u.firstIndex(of: ":") { u = String(u[..<i]) }
        return u
    }
    /// 同主機才保留舊金鑰，換供應商不把別家金鑰送過去。
    public static func keepKeyFor(currentEndpoint: String,
                                  newEndpoint: String) -> Bool {
        let a = hostOf(currentEndpoint), b = hostOf(newEndpoint)
        return !a.isEmpty && a.lowercased() == b.lowercased()
    }

    /// PLaMo target_lang：繁中 zh-hant（不可 zh-TW）、簡中 zh-hans。
    public static func plamoTargetLang(_ targetCode: String) -> String {
        switch targetCode {
        case "zh-TW": return "zh-hant"
        case "zh-CN": return "zh-hans"
        case "": return "zh-hant"
        default: return targetCode
        }
    }
    /// Hy-MT3 語言全稱（不用代碼）：繁中寫繁体中文、日文寫日语。
    public static func hymtTargetName(_ targetCode: String) -> String {
        switch targetCode {
        case "zh-TW": return "繁体中文"
        case "zh-CN": return "简体中文"
        case "ja": return "日语"
        case "en": return "英语"
        case "ko": return "韩语"
        case "es": return "西班牙语"
        case "fr": return "法语"
        case "de": return "德语"
        case "vi": return "越南语"
        case "th": return "泰语"
        case "id": return "印度尼西亚语"
        case "ar": return "阿拉伯语"
        case "ru": return "俄语"
        case "yue": return "粤语"
        default: return "繁体中文"
        }
    }

    /// 術語表解析：每行「原文=譯文」，逗號/分號/換行分隔，
    /// 也支援 =>（與既有術語表格式一致）。
    public static func parseGlossary(
        _ glossary: String) -> [(source: String, target: String)] {
        var out: [(source: String, target: String)] = []
        for part in glossary.split(
            whereSeparator: { ",，;；\n".contains($0) }) {
            let p = part.trimmingCharacters(in: .whitespaces)
            if p.isEmpty { continue }
            var src = "", dst = ""
            if let r = p.range(of: "=>") {
                src = String(p[..<r.lowerBound])
                dst = String(p[r.upperBound...])
            } else if let i = p.firstIndex(of: "=") {
                src = String(p[..<i])
                dst = String(p[p.index(after: i)...])
            } else { continue }
            src = src.trimmingCharacters(in: .whitespaces)
            dst = dst.trimmingCharacters(in: .whitespaces)
            if !src.isEmpty && !dst.isEmpty { out.append((src, dst)) }
        }
        return out
    }

    /// 組官方格式 request body。context 只供理解、不重翻；
    /// 省略 source_lang=自動偵測。temperature 0（PLaMo 官方
    /// 預設；Hy-MT3 官方建議 0.7，字幕穩定採 0，非官方建議值）。
    public static func buildBody(kind: Kind, model: String,
                                 text: String, targetCode: String,
                                 glossary: String,
                                 context: String) -> [String: Any] {
        var body: [String: Any] = [
            "model": model.trimmingCharacters(in: .whitespaces),
            "temperature": 0,
        ]
        let terms = parseGlossary(glossary)
        let ctx = context.trimmingCharacters(
            in: .whitespacesAndNewlines)
        var msgs: [[String: Any]] = []
        switch kind {
        case .plamoCloud:
            // 不可 system role；原文放最後 user message。
            var kwargs: [String: Any] = [
                "target_lang": plamoTargetLang(targetCode)]
            if !ctx.isEmpty { kwargs["context"] = ctx }
            if !terms.isEmpty {
                kwargs["glossary"] = terms.map {
                    ["source": $0.source, "target": $0.target]
                }
            }
            body["chat_template_kwargs"] = kwargs
            msgs.append(["role": "user", "content": text])
        case .plamoLocal:
            // 本地 GGUF 無法傳 chat_template_kwargs，用
            // [plamo-translate] leading system 寫法。
            var sys = "[plamo-translate]\n"
            sys += "target_lang=\(plamoTargetLang(targetCode))\n"
            for t in terms {
                sys += "glossary=\(t.source) => \(t.target)\n"
            }
            if !ctx.isEmpty { sys += "---\n" + ctx }
            msgs.append(["role": "system",
                         "content": sys.trimmingCharacters(
                            in: .whitespacesAndNewlines)])
            msgs.append(["role": "user", "content": text])
        case .hymtCloud, .hymtLocal, .generic:
            msgs.append(["role": "user", "content": hymtPrompt(
                text: text, targetCode: targetCode,
                terms: terms, context: ctx)])
        }
        body["messages"] = msgs
        return body
    }

    public static func hymtPrompt(
        text: String, targetCode: String,
        terms: [(source: String, target: String)],
        context: String) -> String {
        let target = hymtTargetName(targetCode)
        var sb = ""
        if !terms.isEmpty {
            sb += "参考下面的翻译：\n"
            for t in terms {
                sb += "\(t.source) 翻译成 \(t.target)\n"
            }
        }
        let ctx = context.trimmingCharacters(
            in: .whitespacesAndNewlines)
        if !ctx.isEmpty {
            sb += "【背景信息】\n\(ctx)\n"
                + "请结合背景信息将以下文本翻译为 \(target)。\n"
                + "【待翻译文本】\n\(text)"
        } else {
            sb += "将以下文本翻译为 \(target)，"
                + "注意只需要输出翻译后的结果，不要额外解释：\n\(text)"
        }
        return sb
    }

    /// 實際引擎白話名稱（設定卡/診斷/狀態共用同一真相）。
    public static func engineName(kind: Kind, endpoint: String,
                                  model: String,
                                  keyPresent: Bool) -> String {
        let m = model.trimmingCharacters(in: .whitespaces)
        switch kind {
        case .plamoCloud:
            return keyPresent
                ? "PLaMo 3 Translate（\(m)）"
                : "PLaMo 3 Translate（\(m)）範本已套用，未填金鑰（目前退回原引擎或原文）"
        case .hymtCloud:
            let node = norm(endpoint).lowercased() == hymtEndpointSG
                ? "新加坡" : "廣州"
            return keyPresent
                ? "Hy-MT3（\(m)／\(node)）"
                : "Hy-MT3（\(m)／\(node)）範本已套用，未填金鑰（目前退回原引擎或原文）"
        case .plamoLocal:
            return "本地 PLaMo（電腦後端／\(m)）"
        case .hymtLocal:
            return "本地 Hy-MT3（電腦後端／\(m)）"
        case .generic:
            return ""
        }
    }

    public static func fallbackNote(kind: Kind,
                                    fellBack: Bool) -> String {
        let who = kind.displayName
        return fellBack
            ? "\(who) 失敗，已退回原引擎。"
            : "\(who) 失敗，無原引擎可退回，顯示原文。"
    }

    /// HTTP 錯誤白話化（不顯示整段 HTML、不含金鑰）。
    public static func friendlyHttpError(kind: Kind, code: Int,
                                         body: String) -> String {
        let who = kind.displayName
        let tail = "已退回原引擎（有設定時）或顯示原文。"
        if code == 402 && kind == .hymtCloud {
            return "HTTP 402：Hy-MT3 模型尚未在騰訊雲控制台開通"
                + "（或額度不足），" + tail
        }
        if code == 401 || code == 403 {
            return "HTTP \(code)：\(who) 金鑰無效或無權限，"
                + "請檢查金鑰（遮罩欄位）與節點是否對應，" + tail
        }
        if code == 404 {
            return "HTTP 404：\(who) 端點或模型名不存在，"
                + "請檢查模型名，" + tail
        }
        if code == 429 {
            return "HTTP 429：\(who) 請求太頻繁/額度受限，"
                + tail + "稍後再試。"
        }
        if code == 400 {
            return "HTTP 400：\(who) 請求參數或模型不支援，"
                + "請檢查模型名，" + tail
        }
        if code >= 500 {
            return "HTTP \(code)：\(who) 服務暫時異常，" + tail
        }
        var b = body.trimmingCharacters(in: .whitespacesAndNewlines)
        if b.hasPrefix("<") { b = "" }
        if b.count > 160 { b = String(b.prefix(160)) }
        return b.isEmpty
            ? "HTTP \(code)：\(who) 請求失敗，" + tail
            : "HTTP \(code)：\(b)"
    }

    /// 圖文視覺路徑把關：純文字模型拒送圖片，退回本機 OCR。
    public static func visionGuardNote(kind: Kind) -> String? {
        kind.isTextOnly
            ? "\(kind.displayName) 是純文字模型，不送圖片；"
                + "圖片先經本機 OCR（Vision），文字再翻譯。"
            : nil
    }

    // ---------- 本地模型目錄 ----------
    public struct CatalogEntry: Identifiable {
        public let tier: String
        public let name: String
        public let size: String
        public let license: String
        public let url: String
        public let scenario: String
        public let ram: String
        public let recommended: Bool
        public let ollamaPull: String
        public var id: String { name }
        public var line: String {
            "\(tier)\(recommended ? "（推薦）" : "")｜\(name)｜"
                + "\(size)｜\(license)｜\(scenario)｜推估 RAM \(ram)"
        }
    }
    public static let localCatalog: [CatalogEntry] = [
        CatalogEntry(
            tier: "快速", name: "PLaMo 3 Translate 0.8B",
            size: "0.57GB", license: "PLaMo Community License",
            url: "https://huggingface.co/pfnet/plamo-3-translate-0.8b-GGUF",
            scenario: "低階電腦/短句備選", ram: "約 1.2–1.8GB",
            recommended: false,
            ollamaPull: "ollama pull hf.co/pfnet/plamo-3-translate-0.8b-GGUF:Q4_K_M"),
        CatalogEntry(
            tier: "快速", name: "Hy-MT3 1.8B", size: "1.35GB",
            license: "Apache-2.0",
            url: "https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF",
            scenario: "低階電腦/短句", ram: "約 2–2.8GB",
            recommended: false,
            ollamaPull: "ollama pull hf.co/tencent/Hy-MT3-1.8B-GGUF:Q4_K_M"),
        CatalogEntry(
            tier: "平衡", name: "PLaMo 3 Translate 2B",
            size: "1.81GB", license: "PLaMo Community License",
            url: "https://huggingface.co/pfnet/plamo-3-translate-2b-GGUF",
            scenario: "記憶體不足時降級", ram: "約 2.4–3.2GB",
            recommended: false,
            ollamaPull: "ollama pull hf.co/pfnet/plamo-3-translate-2b-GGUF:Q4_K_M"),
        CatalogEntry(
            tier: "品質", name: "PLaMo 3 Translate 8B",
            size: "5.28GB", license: "PLaMo Community License",
            url: "https://huggingface.co/pfnet/plamo-3-translate-8b-GGUF",
            scenario: "日常字幕/聊天", ram: "約 6–7GB，建議 16GB",
            recommended: true,
            ollamaPull: "ollama pull hf.co/pfnet/plamo-3-translate-8b-GGUF:Q4_K_M"),
        CatalogEntry(
            tier: "品質", name: "Hy-MT3 7B", size: "5.15GB",
            license: "Apache-2.0",
            url: "https://huggingface.co/tencent/Hy-MT3-7B-GGUF",
            scenario: "日常字幕/聊天", ram: "約 5.8–6.8GB，建議 16GB",
            recommended: true,
            ollamaPull: "ollama pull hf.co/tencent/Hy-MT3-7B-GGUF:Q4_K_M"),
        CatalogEntry(
            tier: "旗艦", name: "PLaMo 3 Translate 31B",
            size: "19.53GB", license: "PLaMo Community License",
            url: "https://huggingface.co/pfnet/plamo-3-translate-31b-GGUF",
            scenario: "進階可選", ram: "約 21–23GB，建議 32GB",
            recommended: false,
            ollamaPull: "ollama pull hf.co/pfnet/plamo-3-translate-31b-GGUF:Q4_K_M"),
        CatalogEntry(
            tier: "旗艦", name: "Hy-MT3 30B-A3B", size: "19.50GB",
            license: "Apache-2.0",
            url: "https://huggingface.co/tencent/Hy-MT3-30B-A3B-GGUF",
            scenario: "進階可選", ram: "約 20–22GB，建議 32GB",
            recommended: false,
            ollamaPull: "ollama pull hf.co/tencent/Hy-MT3-30B-A3B-GGUF:Q4_K_M"),
    ]
    #if os(macOS)
    public static let localCatalogNote =
        "本地模型在這台 Mac 跑（llama.cpp/Ollama），權重由你確認後從官方連結下載，App 不打包。"
    public static let defaultLocalHost = "localhost"
    #else
    public static let localCatalogNote =
        "手機裝置端不塞 LLM 翻譯，本地模型需連電腦本地後端（同 Wi-Fi 區網，IP 你填）。"
    public static let defaultLocalHost = "192.168.1.10"
    #endif
    public static let localCatalogHint =
        "預設推薦品質級；記憶體不足降平衡/快速，0.8B 只作低階備選。小模型短句夠用，但俚語/上下文/專有名詞弱於 8B。"
    public static let hymtOllamaNote =
        "Hy-MT3 Ollama 無官方 library 條目，hf.co 拉法未實機驗證。"

    /// 依電腦記憶體給降級建議（推估，8K ctx）。
    public static func memoryAdvice(memoryGB: Double) -> String {
        if memoryGB >= 32 {
            return "記憶體約 \(Int(memoryGB))GB：品質級順跑，旗艦級進階可選。"
        }
        if memoryGB >= 16 {
            return "記憶體約 \(Int(memoryGB))GB：推薦品質級（8B/7B）。"
        }
        if memoryGB >= 8 {
            return "記憶體約 \(Int(memoryGB))GB：品質級吃緊，建議降平衡級 2B。"
        }
        return "記憶體約 \(Int(memoryGB))GB：建議快速級（0.8B 低階備選/1.8B）。"
    }

    /// 本地端點範本：名稱/埠/建議模型名/範本 id。
    /// macOS 主機 localhost；iOS 區網 IP 使用者填。
    public struct LocalTemplate: Identifiable {
        public let name: String
        public let port: String
        public let model: String
        public let templateId: String
        public var id: String { name }
    }
    public static let localTemplates: [LocalTemplate] = [
        LocalTemplate(name: "PLaMo 8B（llama.cpp）", port: "8080",
                      model: "plamo-3-translate-8b",
                      templateId: templatePlamoLocal),
        LocalTemplate(
            name: "PLaMo 8B（Ollama）", port: "11434",
            model: "hf.co/pfnet/plamo-3-translate-8b-GGUF:Q4_K_M",
            templateId: templatePlamoLocal),
        LocalTemplate(name: "Hy-MT3 7B（llama.cpp）", port: "8080",
                      model: "hy-mt3-7b",
                      templateId: templateHymtLocal),
        LocalTemplate(
            name: "Hy-MT3 7B（Ollama，未實機驗證）", port: "11434",
            model: "hf.co/tencent/Hy-MT3-7B-GGUF:Q4_K_M",
            templateId: templateHymtLocal),
    ]
    public static func localEndpoint(host: String,
                                     port: String) -> String {
        var h = host.trimmingCharacters(in: .whitespaces)
        if h.hasPrefix("http://") { h = String(h.dropFirst(7)) }
        if h.hasPrefix("https://") { h = String(h.dropFirst(8)) }
        if let i = h.firstIndex(of: "/") { h = String(h[..<i]) }
        if let i = h.firstIndex(of: ":") { h = String(h[..<i]) }
        if h.isEmpty { h = defaultLocalHost }
        return "http://\(h):\(port.trimmingCharacters(in: .whitespaces))/v1"
    }
}
