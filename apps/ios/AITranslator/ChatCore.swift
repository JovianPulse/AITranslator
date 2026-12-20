import Foundation

// 愛翻譯 iOS 原型 v0.1.0 — 聊天核心邏輯（純 Foundation，可單元測試）。
// YouTube 為自寫最小 Innertube live chat 解析，不引入 NewPipeExtractor
// 或任何 GPL 程式碼；Twitch 為匿名 IRC 唯讀（justinfan）。只讀公開聊天，
// 不登入、不用金鑰，不繞過會員限定／私人／地區／年齡限制，不產生假訊息。
// 語系偵測／不翻規則／節流抽樣與其他版（Android／Windows／插件）統一預設。

public struct ChatMessage: Identifiable, Equatable {
    public var id: String
    public var author: String
    public var text: String
    public var timestampMs: Int64
    public var priority: Bool   // Super Chat／會員／置頂／版主，永遠翻譯、不抽樣丟棄
    public var badge: String    // 顯示標籤，如「Super Chat NT$75」「版主」「會員」「置頂」

    public init(id: String = "", author: String = "", text: String = "",
                timestampMs: Int64 = 0, priority: Bool = false, badge: String = "") {
        self.id = id
        self.author = author
        self.text = text
        self.timestampMs = timestampMs
        self.priority = priority
        self.badge = badge
    }
}

public struct YtChatInfo {
    public var continuation: String?
    public var isReplay: Bool = false
    public var hasRenderer: Bool = false
}

public enum LiveChatCore {

    // ---------- 連結辨識 ----------
    public static func youtubeId(_ url: String?) -> String? {
        guard let url = url else { return nil }
        let pattern = "(?:youtube\\.com/(?:watch\\?v=|live/|shorts/|embed/)|youtu\\.be/)([A-Za-z0-9_-]{6,})"
        guard let re = try? NSRegularExpression(pattern: pattern),
              let m = re.firstMatch(in: url, range: NSRange(url.startIndex..., in: url)),
              let r = Range(m.range(at: 1), in: url) else { return nil }
        return String(url[r])
    }

    public static func twitchChannel(_ url: String?) -> String? {
        guard let url = url else { return nil }
        let pattern = "twitch\\.tv/([A-Za-z0-9_]{2,25})(?:[/?#]|$)"
        guard let re = try? NSRegularExpression(pattern: pattern),
              let m = re.firstMatch(in: url, range: NSRange(url.startIndex..., in: url)),
              let r = Range(m.range(at: 1), in: url) else { return nil }
        let ch = String(url[r]).lowercased()
        // 保留路徑不是頻道
        if ["videos", "directory", "settings", "subscriptions", "search"].contains(ch) {
            return nil
        }
        return ch
    }

    // ---------- JSON 小工具 ----------
    static func dict(_ v: Any?) -> [String: Any]? { v as? [String: Any] }
    static func arr(_ v: Any?) -> [Any]? { v as? [Any] }
    static func str(_ v: Any?) -> String { (v as? String) ?? "" }

    public static func parseJSON(_ data: Data) -> [String: Any]? {
        (try? JSONSerialization.jsonObject(with: data)) as? [String: Any]
    }

    // ---------- YouTube Innertube ----------
    // 從 /next 回應遞迴找 liveChatRenderer 的 continuation 與 isReplay。
    public static func findYtChatInfo(_ nextResponse: [String: Any]) -> YtChatInfo {
        var info = YtChatInfo()
        _ = findYtChatInfo(nextResponse, &info)
        return info
    }

    private static func findYtChatInfo(_ o: Any, _ info: inout YtChatInfo) -> Bool {
        if let j = o as? [String: Any] {
            if let r = dict(j["liveChatRenderer"]) {
                info.hasRenderer = true
                info.isReplay = (r["isReplay"] as? Bool) ?? false
                info.continuation = firstContinuation(arr(r["continuations"]))
                return true
            }
            for v in j.values {
                if findYtChatInfo(v, &info) { return true }
            }
        } else if let a = o as? [Any] {
            for v in a {
                if findYtChatInfo(v, &info) { return true }
            }
        }
        return false
    }

    private static func firstContinuation(_ conts: [Any]?) -> String? {
        guard let conts = conts else { return nil }
        for c in conts {
            guard let cd = dict(c) else { continue }
            for v in cd.values {
                if let vd = dict(v) {
                    let cont = str(vd["continuation"])
                    if !cont.isEmpty { return cont }
                }
            }
        }
        return nil
    }

    private static func liveChatContinuation(_ resp: [String: Any]?) -> [String: Any]? {
        guard let resp = resp, let cc = dict(resp["continuationContents"]) else { return nil }
        return dict(cc["liveChatContinuation"])
    }

    // get_live_chat 回應的下一段 continuation 與建議輪詢間隔（毫秒，0＝未知）。
    public static func nextContinuation(_ resp: [String: Any]) -> String? {
        guard let cc = liveChatContinuation(resp) else { return nil }
        return firstContinuation(arr(cc["continuations"]))
    }

    public static func nextTimeoutMs(_ resp: [String: Any]) -> Int64 {
        guard let cc = liveChatContinuation(resp),
              let conts = arr(cc["continuations"]) else { return 0 }
        for c in conts {
            guard let cd = dict(c) else { continue }
            for v in cd.values {
                if let vd = dict(v), let t = vd["timeoutMs"] as? NSNumber {
                    return t.int64Value
                }
            }
        }
        return 0
    }

    // 解析 get_live_chat 的 actions：一般訊息、Super Chat、Super Sticker、
    // 會員里程碑、置頂橫幅。佔位／系統提示等非聊天項目略過，不產生假訊息。
    public static func parseYouTubeActions(_ resp: [String: Any]) -> [ChatMessage] {
        var out: [ChatMessage] = []
        guard let cc = liveChatContinuation(resp),
              let actions = arr(cc["actions"]) else { return out }
        for a in actions {
            guard let ad = dict(a) else { continue }
            if let add = dict(ad["addChatItemAction"]) {
                if let m = parseYtItem(dict(add["item"])) { out.append(m) }
                continue
            }
            if let banner = dict(ad["addBannerToLiveChatCommand"]),
               let br = dict(banner["bannerRenderer"]),
               let inner = dict(br["liveChatBannerRenderer"]),
               let contents = dict(inner["contents"]),
               var m = parseYtRenderer(dict(contents["liveChatTextMessageRenderer"])) {
                m.priority = true
                m.badge = m.badge.isEmpty ? "置頂" : "置頂・" + m.badge
                out.append(m)
            }
        }
        return out
    }

    private static func parseYtItem(_ item: [String: Any]?) -> ChatMessage? {
        guard let item = item else { return nil }
        if let m = parseYtRenderer(dict(item["liveChatTextMessageRenderer"])) { return m }
        if let paid = dict(item["liveChatPaidMessageRenderer"]) {
            guard var m = parseYtRenderer(paid) else { return nil }
            let amount = str(dict(paid["purchaseAmountText"])?["simpleText"])
            m.priority = true
            m.badge = "Super Chat" + (amount.isEmpty ? "" : " " + amount)
            if m.text.trimmingCharacters(in: .whitespaces).isEmpty {
                m.text = "（Super Chat，無留言）"
            }
            return m
        }
        if let sticker = dict(item["liveChatPaidStickerRenderer"]) {
            var m = ChatMessage()
            m.id = str(sticker["id"])
            m.author = simpleText(dict(sticker["authorName"]))
            let amount = str(dict(sticker["purchaseAmountText"])?["simpleText"])
            m.text = "（Super Sticker）"
            m.priority = true
            m.badge = "Super Sticker" + (amount.isEmpty ? "" : " " + amount)
            m.timestampMs = usecToMs(str(sticker["timestampUsec"]))
            return m.author.isEmpty ? nil : m
        }
        if let member = dict(item["liveChatMembershipItemRenderer"]) {
            var m = ChatMessage()
            m.id = str(member["id"])
            m.author = simpleText(dict(member["authorName"]))
            let head = runsToText(arr(dict(member["headerSubtext"])?["runs"]))
            let body = runsToText(arr(dict(member["message"])?["runs"]))
            m.text = (head + (body.isEmpty ? "" : "：" + body))
                .trimmingCharacters(in: .whitespaces)
            if m.text.isEmpty { m.text = "（會員里程碑）" }
            m.priority = true
            m.badge = "會員"
            m.timestampMs = usecToMs(str(member["timestampUsec"]))
            return m.author.isEmpty ? nil : m
        }
        return nil
    }

    private static func parseYtRenderer(_ r: [String: Any]?) -> ChatMessage? {
        guard let r = r else { return nil }
        var m = ChatMessage()
        m.id = str(r["id"])
        m.author = simpleText(dict(r["authorName"]))
        m.text = runsToText(arr(dict(r["message"])?["runs"]))
        m.timestampMs = usecToMs(str(r["timestampUsec"]))
        if let badges = arr(r["authorBadges"]) {
            for b in badges {
                guard let bd = dict(b),
                      let br = dict(bd["liveChatAuthorBadgeRenderer"]) else { continue }
                let tip = str(br["tooltip"])
                let low = tip.lowercased()
                if low.contains("moderator") || tip.contains("版主") || tip.contains("管理員") {
                    m.priority = true; m.badge = "版主"
                } else if low.contains("owner") || tip.contains("擁有者") || tip.contains("頻道主") {
                    m.priority = true; m.badge = "頻道主"
                } else if low.contains("member") || tip.contains("會員") {
                    m.priority = true
                    if m.badge.isEmpty { m.badge = "會員" }
                }
            }
        }
        if m.author.isEmpty && m.text.trimmingCharacters(in: .whitespaces).isEmpty {
            return nil
        }
        return m
    }

    private static func simpleText(_ o: [String: Any]?) -> String {
        str(o?["simpleText"])
    }

    private static func usecToMs(_ usec: String) -> Int64 {
        (Int64(usec) ?? 0) / 1000
    }

    // runs：文字原樣；標準表情 emojiId 即 Unicode 字元；自訂表情（emojiId 含 /）
    // 用 :shortcut: 保留，不翻。連結 run 的文字保留原文。
    public static func runsToText(_ runs: [Any]?) -> String {
        guard let runs = runs else { return "" }
        var sb = ""
        for run in runs {
            guard let rd = dict(run) else { continue }
            if let text = rd["text"] as? String {
                sb += text
            } else if let emoji = dict(rd["emoji"]) {
                let id = str(emoji["emojiId"])
                if !id.isEmpty && !id.contains("/") {
                    sb += id
                } else if let sc = arr(emoji["shortcuts"]), let first = sc.first as? String,
                          !first.isEmpty {
                    sb += first
                } else if !id.isEmpty {
                    sb += ":" + id + ":"
                }
            }
        }
        return sb
    }

    // ---------- Twitch 匿名 IRC ----------
    public static func isTwitchPing(_ line: String?) -> Bool {
        line?.hasPrefix("PING") ?? false
    }

    // 解析一行 IRC（可含 @tags）：只回 PRIVMSG，其餘（JOIN/NOTICE/ROOMSTATE…）回 nil。
    public static func parseTwitchLine(_ line: String?) -> ChatMessage? {
        guard let line = line else { return nil }
        var rest = line.trimmingCharacters(in: .whitespacesAndNewlines)
        var tags = ""
        if rest.hasPrefix("@") {
            guard let sp = rest.firstIndex(of: " ") else { return nil }
            tags = String(rest[rest.index(after: rest.startIndex)..<sp])
            rest = String(rest[rest.index(after: sp)...])
        }
        // :nick!nick@nick.tmi.twitch.tv PRIVMSG #channel :text
        guard rest.hasPrefix(":"),
              let sp1 = rest.firstIndex(of: " ") else { return nil }
        let prefix = String(rest[rest.index(after: rest.startIndex)..<sp1])
        let after = String(rest[rest.index(after: sp1)...])
        guard after.hasPrefix("PRIVMSG "),
              let colonRange = after.range(of: " :") else { return nil }
        let text = String(after[colonRange.upperBound...])
        var nick = prefix
        if let bang = prefix.firstIndex(of: "!") {
            nick = String(prefix[..<bang])
        }

        var m = ChatMessage()
        m.author = nick
        m.text = text
        for kv in tags.split(separator: ";") {
            guard let eq = kv.firstIndex(of: "=") else { continue }
            let k = String(kv[..<eq])
            let v = String(kv[kv.index(after: eq)...])
            switch k {
            case "id":
                m.id = v
            case "display-name":
                if !v.isEmpty { m.author = unescapeTag(v) }
            case "tmi-sent-ts":
                m.timestampMs = Int64(v) ?? 0
            case "badges":
                let b = v.lowercased()
                if b.contains("broadcaster/") { m.priority = true; m.badge = "頻道主" }
                else if b.contains("moderator/") { m.priority = true; m.badge = "版主" }
                else if b.contains("subscriber/") || b.contains("founder/") {
                    m.priority = true; m.badge = "訂閱者"
                } else if b.contains("vip/") { m.priority = true; m.badge = "VIP" }
            default:
                break
            }
        }
        if m.text.isEmpty { return nil }
        return m
    }

    private static func unescapeTag(_ v: String) -> String {
        v.replacingOccurrences(of: "\\s", with: " ")
            .replacingOccurrences(of: "\\:", with: ";")
            .replacingOccurrences(of: "\\\\", with: "\\")
    }

    // ---------- 語系偵測與不翻規則（四版統一預設） ----------
    private static let simpOnly = Set("这们国个为来时过还进远运达选边连迟适让认讲谢识记论设访证评词试诚话语说读谁课调谈请诸诺谋谣谢谦谨变贝负贡财责贤败账货质贩贪贫购贴贵贷贸费贺贾资贼宾赏赐赔赖赚赛赞赠赢赵赶趋跃践车轨转轮软轰轴轻载较辅辆辉辈辑输辖辔边辽达迁过迈运还这进远违连迟适选逊递逻遗邓邹郑邻郁郏郎郑")
    private static let tradOnly = Set("這們國個為來時過還進遠運達選邊連遲適讓認講謝識記論設訪證評詞試誠話語說讀誰課調談請諸諾謀謠謙謹變貝負貢財責賢敗賬貨質販貪貧購貼貴貸貿費賀賈資賊賓賞賜賠賴賺賽贊贈贏趙趕趨躍踐車軌轉輪軟轟軸輕載較輔輛輝輩輯輸轄轡遼邁違遜遞邏遺鄧鄒鄭鄰鬱郟鄭麼裡")

    // 回傳語系代碼：ja/ko/th/ar/ru/he/hi/zh-TW/zh-CN/zh（漢字但簡繁不明）/
    // en/es/fr/de/id/vi/unknown。短句偵測僅供「是否需要翻譯」判斷，不宣稱精確。
    public static func detectLang(_ text: String?) -> String {
        guard let text = text else { return "unknown" }
        var kana = 0, hangul = 0, han = 0, thai = 0, arabic = 0, cyrillic = 0
        var hebrew = 0, deva = 0, latin = 0, simp = 0, trad = 0
        for scalar in text.unicodeScalars {
            let c = scalar.value
            if (0x3040...0x30FF).contains(c) || (0x31F0...0x31FF).contains(c) { kana += 1 }
            else if (0xAC00...0xD7AF).contains(c) { hangul += 1 }
            else if (0x0E00...0x0E7F).contains(c) { thai += 1 }
            else if (0x0600...0x06FF).contains(c) { arabic += 1 }
            else if (0x0400...0x04FF).contains(c) { cyrillic += 1 }
            else if (0x0590...0x05FF).contains(c) { hebrew += 1 }
            else if (0x0900...0x097F).contains(c) { deva += 1 }
            else if (0x4E00...0x9FFF).contains(c) {
                han += 1
                let ch = Character(scalar)
                if simpOnly.contains(ch) { simp += 1 }
                if tradOnly.contains(ch) { trad += 1 }
            } else if (0x41...0x5A).contains(c) || (0x61...0x7A).contains(c)
                        || (0x00C0...0x024F).contains(c) || (0x1E00...0x1EFF).contains(c) {
                latin += 1
            }
        }
        if kana > 0 { return "ja" }
        if hangul > 0 { return "ko" }
        if thai > 0 { return "th" }
        if arabic > 0 { return "ar" }
        if cyrillic > 0 { return "ru" }
        if hebrew > 0 { return "he" }
        if deva > 0 { return "hi" }
        if han > 0 && han >= latin {
            if simp > trad { return "zh-CN" }
            if trad > simp { return "zh-TW" }
            return "zh"
        }
        if latin == 0 { return "unknown" }
        return detectLatin(text.lowercased())
    }

    private static func detectLatin(_ t: String) -> String {
        // 越南文聲調字母很具鑑別度
        var viMarks = 0
        for scalar in t.unicodeScalars where (0x1EA0...0x1EF9).contains(scalar.value) {
            viMarks += 1
        }
        if viMarks >= 1 { return "vi" }
        if containsWord(t, ["yang", "dan", "tidak", "ini", "itu", "dengan", "untuk",
                            "saya", "kamu", "banget", "wkwk", "mantap", "terima kasih"]) { return "id" }
        if containsWord(t, ["hola", "gracias", "bueno", "muy", "porque", "también",
                            "feliz", "vamos", "jaja", "qué", "está"]) { return "es" }
        if containsWord(t, ["bonjour", "merci", "très", "avec", "pour", "c'est",
                            "oui", "salut", "bonsoir", "mdr"]) { return "fr" }
        if containsWord(t, ["und", "ist", "nicht", "danke", "hallo", "gut",
                            "ich", "das", "auch", "sehr"]) { return "de" }
        return "en"
    }

    private static func containsWord(_ t: String, _ words: [String]) -> Bool {
        for w in words {
            let pattern = "(^|[^a-zà-ÿ])" + NSRegularExpression.escapedPattern(for: w) + "([^a-zà-ÿ]|$)"
            if let re = try? NSRegularExpression(pattern: pattern),
               re.firstMatch(in: t, range: NSRange(t.startIndex..., in: t)) != nil {
                return true
            }
        }
        return false
    }

    public static func langLabel(_ code: String?) -> String {
        guard let code = code else { return "未知" }
        switch code {
        case "ja": return "日文"
        case "ko": return "韓文"
        case "en": return "英文"
        case "zh-TW": return "繁體中文"
        case "zh-CN": return "簡體中文"
        case "zh": return "中文"
        case "yue": return "粵語"
        case "es": return "西班牙文"
        case "fr": return "法文"
        case "de": return "德文"
        case "vi": return "越南文"
        case "th": return "泰文"
        case "id": return "印尼文"
        case "ar": return "阿拉伯文"
        case "ru": return "俄文"
        case "he": return "希伯來文"
        case "hi": return "印地文"
        default: return code
        }
    }

    // 已是目標語言（不需送翻譯）。漢字簡繁不明（zh）對中文目標視為已是目標；
    // zh-CN 對 zh-TW 不算（需簡→繁轉換，本地轉換、不送後端）。
    public static func isTargetLang(_ detected: String?, _ target: String?) -> Bool {
        guard let detected = detected, let target = target else { return false }
        if detected == target { return true }
        if detected == "zh" && target.hasPrefix("zh") { return true }
        if detected.hasPrefix("zh") && target == "zh" { return true }
        return false
    }

    // 簡體→繁體本地轉換（ICU Hans-Hant），失敗回原文。
    public static func simplifiedToTraditional(_ text: String) -> String {
        text.applyingTransform(StringTransform(rawValue: "Hans-Hant"), reverse: false) ?? text
    }

    private static func removingMatches(_ pattern: String, in text: String,
                                        options: NSRegularExpression.Options = []) -> String {
        guard let re = try? NSRegularExpression(pattern: pattern, options: options) else {
            return text
        }
        return re.stringByReplacingMatches(
            in: text, range: NSRange(text.startIndex..., in: text), withTemplate: " ")
    }

    // 純表情／純連結／純數字／純符號不送翻譯。
    public static func isSkippable(_ text: String?) -> Bool {
        guard let text = text else { return true }
        var t = removingMatches("(https?://|www\\.)\\S+", in: text, options: [.caseInsensitive])
        t = removingMatches(":[A-Za-z0-9_]{2,}:", in: t)
        t = removingMatches("@\\S+", in: t)
        for scalar in t.unicodeScalars {
            if CharacterSet.letters.contains(scalar) { return false }
        }
        return true
    }

    // 重複刷屏合併鍵：去空白/標點/表情後的小寫文字。
    public static func normalizeRepeat(_ text: String?) -> String {
        guard let text = text else { return "" }
        let t = removingMatches(":[A-Za-z0-9_]{2,}:", in: text.lowercased())
        var sb = ""
        for scalar in t.unicodeScalars {
            if CharacterSet.alphanumerics.contains(scalar) {
                sb.unicodeScalars.append(scalar)
            }
        }
        return sb
    }
}

// ---------- 聊天翻譯管線：語系過濾、刷屏合併、快取、熱門抽樣 ----------

public enum ChatTranslateMode: String, CaseIterable {
    case smart     // 推薦預設：已是目標語言只顯示原文、其他才翻；熱門抽樣
    case selected  // 只翻選定語系
    case all       // 全翻：所有非目標語系都翻，熱門也不抽樣

    public var label: String {
        switch self {
        case .smart: return "推薦（自動判斷）"
        case .selected: return "只翻選定語系"
        case .all: return "全翻（熱門不抽樣）"
        }
    }
}

public enum PipelineOutcome: Equatable {
    case translate(lang: String)
    case originalOnly(reason: String, lang: String)
    case convertedTraditional(String, lang: String)
    case merged(count: Int)
    case cached(translation: String, lang: String)
    case droppedSampling(totalDropped: Int)
}

public final class ChatPipeline {
    public var targetLang: String
    public var mode: ChatTranslateMode
    public var selectedLangs: Set<String>
    // 熱門門檻：每分鐘超過此則數視為熱門台，抽樣只翻最新幾則。
    public var hotThresholdPerMinute: Int = 40
    public var sampleMinInterval: TimeInterval = 2.0
    public var repeatWindow: TimeInterval = 60
    public var cacheTTL: TimeInterval = 600
    public var maxPending: Int = 40   // 翻譯佇列上限

    public private(set) var receivedCount: Int = 0
    public private(set) var droppedCount: Int = 0
    public private(set) var mergedCount: Int = 0
    public private(set) var cacheHits: Int = 0
    public private(set) var pendingCount: Int = 0

    private var arrivalTimes: [Date] = []
    private var repeatSeen: [String: (count: Int, last: Date)] = [:]
    private var cache: [String: (translation: String, at: Date)] = [:]
    private var lastSampledTranslate: Date?

    public init(targetLang: String = "zh-TW", mode: ChatTranslateMode = .smart,
                selectedLangs: Set<String> = ["ja", "en", "ko"]) {
        self.targetLang = targetLang
        self.mode = mode
        self.selectedLangs = selectedLangs
    }

    public var msgsPerMinute: Int { arrivalTimes.count }

    public func beginTranslation() { pendingCount += 1 }
    public func endTranslation() { pendingCount = max(0, pendingCount - 1) }

    public func recordTranslation(original: String, translation: String, now: Date = Date()) {
        let key = LiveChatCore.normalizeRepeat(original)
        guard !key.isEmpty else { return }
        cache[key] = (translation, now)
    }

    public func ingest(_ msg: ChatMessage, now: Date = Date()) -> PipelineOutcome {
        receivedCount += 1
        arrivalTimes.append(now)
        arrivalTimes.removeAll { now.timeIntervalSince($0) > 60 }

        let key = LiveChatCore.normalizeRepeat(msg.text)

        // 重複刷屏合併 ×N（優先訊息不合併）
        if !key.isEmpty && !msg.priority {
            if let seen = repeatSeen[key], now.timeIntervalSince(seen.last) <= repeatWindow {
                let count = seen.count + 1
                repeatSeen[key] = (count, now)
                mergedCount += 1
                return .merged(count: count)
            }
            repeatSeen[key] = (1, now)
        }

        // 純表情／連結／數字不送翻譯
        if LiveChatCore.isSkippable(msg.text) {
            return .originalOnly(reason: "純表情／連結／數字，不送翻譯",
                                 lang: LiveChatCore.detectLang(msg.text))
        }

        let lang = LiveChatCore.detectLang(msg.text)

        // 只翻選定語系
        if mode == .selected && !selectedLangs.contains(lang) {
            return .originalOnly(reason: "不在選定語系，只顯示原文", lang: lang)
        }

        // 已是目標語言只顯示原文
        if LiveChatCore.isTargetLang(lang, targetLang) {
            return .originalOnly(reason: "已是目標語言，只顯示原文", lang: lang)
        }

        // 簡體→繁體本地轉換，不送後端
        if lang == "zh-CN" && targetLang == "zh-TW" {
            return .convertedTraditional(
                LiveChatCore.simplifiedToTraditional(msg.text), lang: lang)
        }

        // 同句快取
        if !key.isEmpty, let hit = cache[key], now.timeIntervalSince(hit.at) <= cacheTTL {
            cacheHits += 1
            return .cached(translation: hit.translation, lang: lang)
        }

        // 佇列上限（優先訊息不受限）
        if !msg.priority && pendingCount >= maxPending {
            droppedCount += 1
            return .droppedSampling(totalDropped: droppedCount)
        }

        // 熱門抽樣：超過門檻時只翻最新幾則，丟棄計數；全翻模式與優先訊息不抽樣
        let hot = arrivalTimes.count > hotThresholdPerMinute
        if hot && mode != .all && !msg.priority {
            if let last = lastSampledTranslate,
               now.timeIntervalSince(last) < sampleMinInterval {
                droppedCount += 1
                return .droppedSampling(totalDropped: droppedCount)
            }
            lastSampledTranslate = now
        }

        return .translate(lang: lang)
    }
}
