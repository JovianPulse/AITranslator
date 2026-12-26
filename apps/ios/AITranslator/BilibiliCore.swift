import Foundation

// 愛翻譯 iOS v0.4.0 — Bilibili 純邏輯（可單元測試，純 Foundation）。
// 連結解析（BV／av／b23 短連結／多 P／ep／ss／直播房間，含分享文字
// 夾帶連結）、自寫最小 WBI 簽名（MD5 自行實作，不用 GPL 函式庫）、
// 搜尋（影片／直播／番劇）與影片／番劇／直播資訊解析、官方 CC／AI
// 字幕軌與字幕內容解析、字幕同步計時（可校正）、官方外鏈播放器
// URL 組裝、錯誤白話分類。
// 邊界：免登入、不用主站 Cookie、不要求貼 SESSDATA、不讀 WKWebView
// Cookie、不偽造瀏覽器指紋、不繞 DRM／地區／會員／付費／風控。
// 2026-12-21 沙盒真連線（程式相同 headers）：nav 匿名取得 wbi_img
// 金鑰、WBI 簽名搜尋影片／直播／番劇皆 code 0、view／pgc season／
// live room info 皆可匿名取得；player/wbi/v2 匿名字幕軌為空陣列
// （官方 CC／AI 字幕多半需登入才回傳，介面如實明示，不假裝有字幕）。

// ---------- 連結解析 ----------

public enum BiliLink: Equatable {
    case video(bvid: String?, aid: Int64?, page: Int)
    case episode(id: Int64)
    case season(id: Int64)
    case live(roomId: Int64)
    case shortLink(String)   // b23.tv，需連線跟隨轉址解析

    public var canonicalURL: String {
        switch self {
        case .video(let bvid, let aid, let page):
            let base = bvid.map { "https://www.bilibili.com/video/\($0)" }
                ?? "https://www.bilibili.com/video/av\(aid ?? 0)"
            return page > 1 ? base + "?p=\(page)" : base
        case .episode(let id):
            return "https://www.bilibili.com/bangumi/play/ep\(id)"
        case .season(let id):
            return "https://www.bilibili.com/bangumi/play/ss\(id)"
        case .live(let roomId):
            return "https://live.bilibili.com/\(roomId)"
        case .shortLink(let url):
            return url
        }
    }

    public var label: String {
        switch self {
        case .video(let bvid, let aid, let page):
            let id = bvid ?? "av\(aid ?? 0)"
            return page > 1 ? "Bilibili 影片 \(id)（第 \(page) P）"
                            : "Bilibili 影片 \(id)"
        case .episode(let id): return "Bilibili 番劇 ep\(id)"
        case .season(let id): return "Bilibili 番劇 ss\(id)"
        case .live(let roomId): return "Bilibili 直播房間 \(roomId)"
        case .shortLink: return "Bilibili 短連結（解析中）"
        }
    }

    public var isLive: Bool {
        if case .live = self { return true }
        return false
    }
}

public enum BilibiliCore {

    // 分享文字夾帶連結也可解析（例：「【標題】 https://b23.tv/xxxx」）。
    // 順序：番劇 ep/ss → 直播 → BV → av → b23 短連結。
    public static func parseLink(_ raw: String?) -> BiliLink? {
        guard let raw = raw else { return nil }
        let text = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        if text.isEmpty { return nil }
        if let g = LiveChatCore.regexGroup(
            "[?&]ep_id=(\\d+)", in: text, group: 1),
           text.lowercased().contains("bilibili"),
           let id = Int64(g) {
            return .episode(id: id)
        }
        if let g = LiveChatCore.regexGroup(
            "bilibili\\.com/bangumi/play/ep(\\d+)", in: text, group: 1),
           let id = Int64(g) {
            return .episode(id: id)
        }
        if let g = LiveChatCore.regexGroup(
            "bilibili\\.com/bangumi/play/ss(\\d+)", in: text, group: 1),
           let id = Int64(g) {
            return .season(id: id)
        }
        if let g = LiveChatCore.regexGroup(
            "live\\.bilibili\\.com/(?:blanc/)?(\\d+)", in: text, group: 1),
           let id = Int64(g), id > 0 {
            return .live(roomId: id)
        }
        let page = pageParam(text)
        if let bv = LiveChatCore.regexGroup(
            "(BV[0-9A-Za-z]{10})", in: text, group: 1) {
            return .video(bvid: bv, aid: nil, page: page)
        }
        if let g = LiveChatCore.regexGroup(
            "bilibili\\.com/video/av(\\d+)", in: text, group: 1),
           let aid = Int64(g) {
            return .video(bvid: nil, aid: aid, page: page)
        }
        if let g = LiveChatCore.regexGroup(
            "player\\.bilibili\\.com/player\\.html\\?[^\\s#]*aid=(\\d+)",
            in: text, group: 1), let aid = Int64(g) {
            return .video(bvid: nil, aid: aid, page: page)
        }
        // 裸 av 號（分享文字常見「av170001」）；要求前後非英數字，
        // 避免把一般單字裡的 av 誤認。
        if let g = LiveChatCore.regexGroup(
            "(?<![A-Za-z0-9])av(\\d{2,})(?![0-9])", in: text, group: 1),
           let aid = Int64(g) {
            return .video(bvid: nil, aid: aid, page: page)
        }
        if let g = LiveChatCore.regexGroup(
            "(?<![A-Za-z0-9])ep(\\d{3,})(?![0-9])", in: text, group: 1),
           text.lowercased().contains("bilibili") || text.count < 24,
           let id = Int64(g) {
            return .episode(id: id)
        }
        if let g = LiveChatCore.regexGroup(
            "(?<![A-Za-z0-9])ss(\\d{3,})(?![0-9])", in: text, group: 1),
           text.lowercased().contains("bilibili") || text.count < 24,
           let id = Int64(g) {
            return .season(id: id)
        }
        if let code = LiveChatCore.regexGroup(
            "b23\\.tv/([A-Za-z0-9]+)", in: text, group: 1) {
            return .shortLink("https://b23.tv/\(code)")
        }
        return nil
    }

    private static func pageParam(_ text: String) -> Int {
        if let g = LiveChatCore.regexGroup(
            "[?&]p=(\\d+)", in: text, group: 1), let p = Int(g), p > 0 {
            return p
        }
        return 1
    }

    // ---------- 官方嵌入播放器 ----------
    // 影片／番劇集：官方外鏈播放器 player.bilibili.com/player.html
    // （danmaku=1/0 控制彈幕、autoplay=0 不自動播放由使用者按）。
    // 直播：官方直播嵌入頁 live-activity-player.html（cid＝房間號）。
    // 地區／會員／付費限制由官方播放器如實顯示，App 不繞過。
    public static func embedURL(bvid: String?, aid: Int64?, cid: Int64?,
                                page: Int, danmaku: Bool) -> String? {
        // 官方分享碼格式：aid＋bvid＋cid＋page 一併帶（已知多少帶
        // 多少）；只帶 bvid 時外鏈播放器在部分影片會顯示「視頻
        // 連結失效」錯誤頁，cid 必須是該分 P 的 cid（由 view API
        // pages 對應取得，不可拿其他 P／其他影片的 cid）。
        var params: [String] = ["isOutside=true"]
        if let aid = aid, aid > 0 { params.append("aid=\(aid)") }
        if let bvid = bvid, !bvid.isEmpty {
            params.append("bvid=\(bvid)")
        }
        if params.count == 1 { return nil }   // 只有 isOutside，無 aid/bvid
        if let cid = cid, cid > 0 { params.append("cid=\(cid)") }
        params.append("p=\(max(1, page))")
        params.append("danmaku=\(danmaku ? "true" : "false")")
        params.append("danmakuClosed=\(danmaku ? "false" : "true")")
        params.append("autoplay=false")
        return "https://player.bilibili.com/player.html?"
            + params.joined(separator: "&")
    }

    public static func liveEmbedURL(roomId: Int64) -> String {
        "https://www.bilibili.com/blackboard/live/"
            + "live-activity-player.html?cid=\(roomId)&quality=0"
    }

    public static func platformSearchURL(keyword: String) -> String {
        "https://search.bilibili.com/all?keyword="
            + ChatAuthCore.enc(keyword)
    }

    // ---------- WBI 簽名（自寫最小實作） ----------
    // 金鑰來自 nav 回應 wbi_img 的 img_url／sub_url 檔名；mixin key
    // 以固定置換表取前 32 字元；簽名＝MD5(排序後 query + mixin)。
    // 這是公開的請求簽名算法自行實作，不引入 GPL 函式庫，
    // 也不偽造瀏覽器指紋（不產生假 buvid／Cookie）。
    private static let mixinTable: [Int] = [
        46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35,
        27, 43, 5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13,
        37, 48, 7, 16, 24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4,
        22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36, 20, 34, 44, 52,
    ]

    public static func wbiKey(fromURL url: String) -> String {
        let file = url.split(separator: "/").last.map(String.init) ?? ""
        return file.split(separator: ".").first.map(String.init) ?? ""
    }

    public static func mixinKey(imgKey: String, subKey: String) -> String {
        let joined = Array(imgKey + subKey)
        guard joined.count >= 64 else { return "" }
        var out = ""
        for i in mixinTable.prefix(32) { out.append(joined[i]) }
        return out
    }

    // 產生已簽名 query（不含 ?）：參數加 wts 後依 key 排序，
    // 值先移除 !'()* 再 percent-encode，w_rid＝MD5(query+mixin)。
    public static func signedQuery(params: [(String, String)],
                                   mixin: String, wts: Int64) -> String {
        var all = params
        all.append(("wts", String(wts)))
        all.sort { $0.0 < $1.0 }
        let query = all.map { pair in
            let cleaned = pair.1.filter { !"!'()*".contains($0) }
            return "\(pair.0)=\(ChatAuthCore.enc(cleaned))"
        }.joined(separator: "&")
        return query + "&w_rid=" + md5Hex(query + mixin)
    }

    public static func signedURL(base: String,
                                 params: [(String, String)],
                                 mixin: String, wts: Int64) -> String {
        base + "?" + signedQuery(params: params, mixin: mixin, wts: wts)
    }

    // MD5 自行實作（RFC 1321），避免引入第三方／GPL 函式庫。
    public static func md5Hex(_ text: String) -> String {
        let digest = md5(Array(text.utf8))
        return digest.map { String(format: "%02x", $0) }.joined()
    }

    static func md5(_ input: [UInt8]) -> [UInt8] {
        let s: [UInt32] = [
            7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22,
            5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20,
            4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23,
            6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21,
        ]
        let k: [UInt32] = [
            0xd76aa478, 0xe8c7b756, 0x242070db, 0xc1bdceee,
            0xf57c0faf, 0x4787c62a, 0xa8304613, 0xfd469501,
            0x698098d8, 0x8b44f7af, 0xffff5bb1, 0x895cd7be,
            0x6b901122, 0xfd987193, 0xa679438e, 0x49b40821,
            0xf61e2562, 0xc040b340, 0x265e5a51, 0xe9b6c7aa,
            0xd62f105d, 0x02441453, 0xd8a1e681, 0xe7d3fbc8,
            0x21e1cde6, 0xc33707d6, 0xf4d50d87, 0x455a14ed,
            0xa9e3e905, 0xfcefa3f8, 0x676f02d9, 0x8d2a4c8a,
            0xfffa3942, 0x8771f681, 0x6d9d6122, 0xfde5380c,
            0xa4beea44, 0x4bdecfa9, 0xf6bb4b60, 0xbebfbc70,
            0x289b7ec6, 0xeaa127fa, 0xd4ef3085, 0x04881d05,
            0xd9d4d039, 0xe6db99e5, 0x1fa27cf8, 0xc4ac5665,
            0xf4292244, 0x432aff97, 0xab9423a7, 0xfc93a039,
            0x655b59c3, 0x8f0ccc92, 0xffeff47d, 0x85845dd1,
            0x6fa87e4f, 0xfe2ce6e0, 0xa3014314, 0x4e0811a1,
            0xf7537e82, 0xbd3af235, 0x2ad7d2bb, 0xeb86d391,
        ]
        var msg = input
        let bitLen = UInt64(input.count) * 8
        msg.append(0x80)
        while msg.count % 64 != 56 { msg.append(0) }
        for i in 0..<8 {
            msg.append(UInt8((bitLen >> UInt64(i * 8)) & 0xff))
        }
        var a0: UInt32 = 0x67452301
        var b0: UInt32 = 0xefcdab89
        var c0: UInt32 = 0x98badcfe
        var d0: UInt32 = 0x10325476
        for chunkStart in stride(from: 0, to: msg.count, by: 64) {
            var m: [UInt32] = []
            for j in 0..<16 {
                let o = chunkStart + j * 4
                m.append(UInt32(msg[o])
                    | (UInt32(msg[o + 1]) << 8)
                    | (UInt32(msg[o + 2]) << 16)
                    | (UInt32(msg[o + 3]) << 24))
            }
            var a = a0, b = b0, c = c0, d = d0
            for i in 0..<64 {
                var f: UInt32
                var g: Int
                switch i / 16 {
                case 0:
                    f = (b & c) | (~b & d); g = i
                case 1:
                    f = (d & b) | (~d & c); g = (5 * i + 1) % 16
                case 2:
                    f = b ^ c ^ d; g = (3 * i + 5) % 16
                default:
                    f = c ^ (b | ~d); g = (7 * i) % 16
                }
                f = f &+ a &+ k[i] &+ m[g]
                a = d; d = c; c = b
                let rotated = (f << s[i]) | (f >> (32 - s[i]))
                b = b &+ rotated
            }
            a0 = a0 &+ a; b0 = b0 &+ b; c0 = c0 &+ c; d0 = d0 &+ d
        }
        var out: [UInt8] = []
        for v in [a0, b0, c0, d0] {
            for i in 0..<4 {
                out.append(UInt8((v >> UInt32(i * 8)) & 0xff))
            }
        }
        return out
    }

    // ---------- 搜尋 ----------
    // typeIdx：0 影片、1 直播、2 番劇。sortIdx 沿用搜尋列排序：
    // 0 相關性（totalrank）、1 播放／人氣（click）、2 最新（pubdate，
    // 僅影片；直播／番劇官方搜尋不支援排序參數時明示用預設）。
    public static func searchType(_ typeIdx: Int) -> String {
        switch typeIdx {
        case 1: return "live"
        case 2: return "media_bangumi"
        default: return "video"
        }
    }

    public static func searchOrder(typeIdx: Int, sortIdx: Int) -> String? {
        guard typeIdx == 0 else { return nil }
        switch sortIdx {
        case 1: return "click"
        case 2: return "pubdate"
        default: return "totalrank"
        }
    }

    public static func stripTags(_ text: String) -> String {
        var out = ""
        var inTag = false
        for ch in text {
            if ch == "<" { inTag = true }
            else if ch == ">" { inTag = false }
            else if !inTag { out.append(ch) }
        }
        return out
            .replacingOccurrences(of: "&amp;", with: "&")
            .replacingOccurrences(of: "&quot;", with: "\"")
            .replacingOccurrences(of: "&#39;", with: "'")
            .trimmingCharacters(in: .whitespacesAndNewlines)
    }

    public static func formatCount(_ n: Int64) -> String {
        if n < 0 { return "" }
        if n >= 100_000_000 {
            return String(format: "%.1f億", Double(n) / 100_000_000)
        }
        if n >= 10_000 {
            return String(format: "%.1f萬", Double(n) / 10_000)
        }
        return String(n)
    }

    private static func dict(_ v: Any?) -> [String: Any]? {
        v as? [String: Any]
    }
    private static func arr(_ v: Any?) -> [Any]? { v as? [Any] }
    private static func str(_ v: Any?) -> String { (v as? String) ?? "" }
    private static func int(_ v: Any?) -> Int64 {
        if let n = v as? NSNumber { return n.int64Value }
        if let s = v as? String { return Int64(s) ?? 0 }
        if let b = v as? Bool { return b ? 1 : 0 }
        return 0
    }

    // 回傳 (結果, 總頁數)。解析失敗回空，不假造結果。
    public static func parseSearch(_ root: [String: Any]?,
                                   typeIdx: Int,
                                   now: Date = Date())
        -> (results: [SearchResultItem], numPages: Int) {
        guard let data = dict(root?["data"]) else { return ([], 0) }
        let numPages = Int(int(data["numPages"]))
        var results: [SearchResultItem] = []
        switch typeIdx {
        case 1:
            let rooms = arr(dict(data["result"])?["live_room"]) ?? []
            for raw in rooms {
                guard let r = dict(raw) else { continue }
                let roomId = int(r["roomid"])
                if roomId <= 0 { continue }
                var item = SearchResultItem()
                item.platform = "bilibili"
                item.id = "https://live.bilibili.com/\(roomId)"
                item.title = stripTags(str(r["title"]))
                item.channel = str(r["uname"])
                item.desc = stripTags(str(r["tags"]))
                item.live = int(r["live_status"]) == 1
                item.viewers = int(r["online"])
                var parts: [String] = []
                if item.live { parts.append("🔴直播中") }
                if item.viewers > 0 {
                    parts.append("\(formatCount(item.viewers)) 人在看")
                }
                let cate = str(r["cate_name"])
                if !cate.isEmpty { parts.append(cate) }
                item.meta = parts.joined(separator: "・")
                if item.title.isEmpty { item.title = "（無標題）" }
                results.append(item)
            }
        case 2:
            for raw in arr(data["result"]) ?? [] {
                guard let r = dict(raw) else { continue }
                var seasonId = int(r["pgc_season_id"])
                if seasonId <= 0 { seasonId = int(r["season_id"]) }
                var item = SearchResultItem()
                item.platform = "bilibili"
                if seasonId > 0 {
                    item.id = "https://www.bilibili.com/bangumi/play/ss\(seasonId)"
                } else if let ep = dict(arr(r["eps"])?.first) {
                    item.id = str(ep["url"])
                }
                if item.id.isEmpty { continue }
                item.title = stripTags(str(r["title"]))
                item.channel = str(r["season_type_name"])
                item.desc = stripTags(str(r["desc"]))
                var parts: [String] = []
                let indexShow = str(r["index_show"])
                if !indexShow.isEmpty { parts.append(indexShow) }
                let areas = str(r["areas"])
                if !areas.isEmpty { parts.append(areas) }
                if let badges = arr(r["badges"]) {
                    for b in badges {
                        let t = str(dict(b)?["text"])
                        if !t.isEmpty { parts.append(t) }
                    }
                }
                item.meta = parts.joined(separator: "・")
                if item.title.isEmpty { item.title = "（無標題）" }
                results.append(item)
            }
        default:
            for raw in arr(data["result"]) ?? [] {
                guard let r = dict(raw) else { continue }
                let bvid = str(r["bvid"])
                if bvid.isEmpty { continue }
                var item = SearchResultItem()
                item.platform = "bilibili"
                item.id = "https://www.bilibili.com/video/\(bvid)"
                item.title = stripTags(str(r["title"]))
                item.channel = str(r["author"])
                item.desc = stripTags(str(r["description"]))
                item.viewers = int(r["play"])
                let pubdate = int(r["pubdate"])
                if pubdate > 0 {
                    item.ageMinutes = max(
                        0, Int64(now.timeIntervalSince1970
                                 - Double(pubdate)) / 60)
                }
                var parts: [String] = []
                if item.viewers > 0 {
                    parts.append("▶\(formatCount(item.viewers))")
                }
                let duration = str(r["duration"])
                if !duration.isEmpty { parts.append(duration) }
                if int(r["badgepay"]) == 1 {
                    parts.append("付費")
                }
                item.meta = parts.joined(separator: "・")
                if item.title.isEmpty { item.title = "（無標題）" }
                results.append(item)
            }
        }
        return (results, numPages)
    }

    // ---------- 影片／番劇／直播資訊 ----------

    public struct BiliPage: Equatable, Identifiable {
        public var cid: Int64 = 0
        public var page: Int = 1
        public var part: String = ""
        public var duration: Int64 = 0
        public var id: Int64 { cid }
        public init() {}
    }

    public struct BiliVideoInfo: Equatable {
        public var bvid: String = ""
        public var aid: Int64 = 0
        public var title: String = ""
        public var owner: String = ""
        public var duration: Int64 = 0
        public var pages: [BiliPage] = []
        public var payNote: String?   // 付費／充電專屬等如實標示
        public var state: Int64 = 0   // view data.state：0 正常、<0 審核／鎖定／回收站等不可播
        public var noReprint = false  // rights.no_reprint=1：UP 主禁止轉載，外鏈嵌入會回官方錯誤頁（主站可正常播）
        public init() {}
    }

    public static func parseView(_ root: [String: Any]?) -> BiliVideoInfo? {
        guard let d = dict(root?["data"]) else { return nil }
        var info = BiliVideoInfo()
        info.bvid = str(d["bvid"])
        info.aid = int(d["aid"])
        info.title = str(d["title"])
        info.owner = str(dict(d["owner"])?["name"])
        info.duration = int(d["duration"])
        info.state = int(d["state"])
        for raw in arr(d["pages"]) ?? [] {
            guard let p = dict(raw) else { continue }
            var page = BiliPage()
            page.cid = int(p["cid"])
            page.page = Int(int(p["page"]))
            page.part = str(p["part"])
            page.duration = int(p["duration"])
            if page.cid > 0 { info.pages.append(page) }
        }
        if info.pages.isEmpty, int(d["cid"]) > 0 {
            var page = BiliPage()
            page.cid = int(d["cid"])
            info.pages.append(page)
        }
        let rights = dict(d["rights"])
        info.noReprint = int(rights?["no_reprint"]) == 1
        if int(rights?["pay"]) == 1 || int(rights?["arc_pay"]) == 1 {
            info.payNote = "此影片為付費內容，官方播放器會如實顯示付費牆，App 不繞過。"
        } else if int(rights?["ugc_pay"]) == 1 {
            info.payNote = "此影片為充電／付費專屬內容，未購買時官方播放器只給試看或付費牆，App 不繞過。"
        }
        return info.bvid.isEmpty && info.aid == 0 ? nil : info
    }


    // ---------- 播放前狀態判定 ----------
    // 官方外鏈播放器錯誤頁（「視頻連結失效／不和諧／UP 主刪除／
    // 侵犯著作權」）在嵌入頁 JS 內渲染，HTTP 一律 200，無法靠
    // 嵌入回應偵測（2026-12-21 沙盒實測：正常／已刪除／錯誤 BV
    // 的 player.html 皆 200 同一殼）。故播放前先以公開 view API
    // （WBI 簽名；未簽名沙盒回 412）查狀態，異常白話明示＋下一步
    // ＋「在 Bilibili 開啟」備援，不載入錯誤頁、不啟動字幕管線。
    public struct PlaybackVerdict: Equatable {
        public enum Kind: Equatable {
            case playable        // 可嵌入播放
            case blocked         // 影片本身不可播（刪除／審核／地區等）
            case unknown         // 查不到狀態（風控／網路），可試嵌入
        }
        public var kind: Kind
        public var message: String   // 白話說明（含下一步），可播時可空
        public var selectedPage: Int = 1
        public var selectedCid: Int64? = nil
        public init(kind: Kind, message: String) {
            self.kind = kind; self.message = message
        }
        public var canEmbed: Bool { kind != .blocked }
    }

    public static func verdict(apiCode: Int?, message: String,
                               info: BiliVideoInfo?,
                               requestedPage: Int) -> PlaybackVerdict {
        if let code = apiCode, code != 0 {
            switch code {
            case -404, 62002:
                return .init(kind: .blocked, message:
                    "這支影片在 Bilibili 已不存在或不可見（code \(code)"
                    + (message.isEmpty ? "" : "：\(message)")
                    + "）：可能已被 UP 主刪除、下架或設為僅自己可見。"
                    + "下一步：確認連結是否正確，或按「在 Bilibili 開啟」"
                    + "到官方頁面確認；App 不會載入官方錯誤頁，"
                    + "字幕辨識也不會啟動（避免無聲幻覺字幕）。")
            case -400:
                return .init(kind: .blocked, message:
                    "這個 Bilibili 連結格式或編號不正確（code -400"
                    + (message.isEmpty ? "" : "：\(message)")
                    + "）。下一步：重新複製完整連結（BV／av／b23）再貼，"
                    + "或按「在 Bilibili 開啟」確認。")
            case -10403:
                return .init(kind: .blocked, message:
                    "這支影片有地區限制（code -10403），你所在地區"
                    + "無法播放，App 不繞地區限制。下一步：按"
                    + "「在 Bilibili 開啟」看官方說明，或換一支影片。")
            case -101, -403:
                return .init(kind: .blocked, message:
                    "這支影片需要登入或權限（code \(code)"
                    + (message.isEmpty ? "" : "：\(message)")
                    + "），可能為會員／付費／私人內容。App 不實作主站"
                    + " Cookie 登入、不要求貼 SESSDATA、不繞付費。"
                    + "下一步：按「在 Bilibili 開啟」到官方 App／網頁"
                    + "登入觀看。")
            case 62004:
                return .init(kind: .blocked, message:
                    "這支影片還在審核中（code 62004），目前無法播放。"
                    + "下一步：稍後再試，或按「在 Bilibili 開啟」確認。")
            default:
                return .init(kind: .unknown, message:
                    "Bilibili 狀態查詢回應錯誤（code \(code)"
                    + (message.isEmpty ? "" : "：\(message)")
                    + "），無法先確認可否播放。仍會載入官方播放器嘗試；"
                    + "若顯示錯誤頁，請按「在 Bilibili 開啟」確認，"
                    + "並停止系統音訊字幕避免無聲幻覺。")
            }
        }
        guard let info = info else {
            return .init(kind: .unknown, message:
                "查不到這支影片的公開資訊（格式可能已變或被風控），"
                + "無法先確認可否播放。仍會載入官方播放器嘗試；"
                + "若顯示錯誤頁，請按「在 Bilibili 開啟」確認，"
                + "並停止系統音訊字幕避免無聲幻覺。")
        }
        if info.state < 0 {
            return .init(kind: .blocked, message:
                "這支影片目前不可播放（狀態 state=\(info.state)，"
                + "可能審核中、被鎖定或已進回收站）。"
                + "下一步：稍後再試，或按「在 Bilibili 開啟」到官方"
                + "頁面確認；App 不載入官方錯誤頁、字幕辨識不啟動。")
        }
        if info.noReprint {
            // 複現案例 BV19AngzXEaF（2026-12-21 沙盒實測）：view
            // code 0／state 0、playurl code 0 主站可播，但
            // rights.no_reprint=1，官方外鏈播放器回「視頻連結
            // 失效…」錯誤頁。不是影片失效，是禁止外鏈嵌入。
            return .init(kind: .blocked, message:
                "UP 主設定"
                + "禁止轉載，嵌入播放器無法播放，"
                + "故不載入。"
                + "下一步：按「在 Bilibili 開啟」到官方 App／網頁"
                + "觀看；字幕辨識不啟動。App 不繞"
                + "禁止轉載設定。")
        }
        if info.pages.isEmpty {
            return .init(kind: .blocked, message:
                "這支影片查不到可播放的分 P（cid），官方播放器多半"
                + "會顯示錯誤頁，故不載入。下一步：按「在 Bilibili"
                + " 開啟」到官方頁面確認是否需登入／地區／付費。")
        }
        var v = PlaybackVerdict(kind: .playable, message: "")
        let wanted = max(1, requestedPage)
        if let page = info.pages.first(where: { $0.page == wanted }) {
            v.selectedPage = page.page; v.selectedCid = page.cid
        } else {
            let first = info.pages[0]
            v.selectedPage = first.page; v.selectedCid = first.cid
            v.message = "連結指定的第 \(wanted) P 不存在"
                + "（共 \(info.pages.count) P），已改播第 "
                + "\(first.page) P；可用下方分 P 選單切換。"
        }
        if let pay = info.payNote {
            v.message = [v.message, pay]
                .filter { !$0.isEmpty }.joined(separator: " ")
        }
        return v
    }

    public struct BiliEpisode: Equatable, Identifiable {
        public var epId: Int64 = 0
        public var bvid: String = ""
        public var aid: Int64 = 0
        public var cid: Int64 = 0
        public var title: String = ""
        public var badge: String = ""   // 例：會員／限免／預告
        public var id: Int64 { epId }
        public init() {}
    }

    public struct BiliSeasonInfo: Equatable {
        public var seasonId: Int64 = 0
        public var title: String = ""
        public var episodes: [BiliEpisode] = []
        public var payTip: String = ""
        public var areaLimit: Bool = false
        public var canWatch: Bool = true
        public var isPreview: Bool = false
        public init() {}

        // 地區／會員／付費如實顯示，不繞過。
        public var restrictionNote: String? {
            var notes: [String] = []
            if areaLimit {
                notes.append("此番劇有地區限制，你所在地區可能無法播放，官方播放器會如實顯示，App 不繞地區。")
            }
            if !canWatch || isPreview {
                notes.append("此番劇目前只能預覽或需會員／付費，官方播放器會如實顯示，App 不繞會員或付費。")
            }
            if !payTip.isEmpty { notes.append(payTip) }
            return notes.isEmpty ? nil : notes.joined(separator: " ")
        }
    }

    public static func parseSeason(_ root: [String: Any]?)
        -> BiliSeasonInfo? {
        guard let r = dict(root?["result"]) else { return nil }
        var info = BiliSeasonInfo()
        info.seasonId = int(r["season_id"])
        info.title = str(r["title"])
        if info.title.isEmpty { info.title = str(r["season_title"]) }
        info.payTip = str(dict(r["payment"])?["tip"])
        let rights = dict(r["rights"])
        info.areaLimit = int(rights?["area_limit"]) != 0
            && int(rights?["ban_area_show"]) == 1
        info.canWatch = int(rights?["can_watch"]) != 0
        info.isPreview = int(rights?["is_preview"]) == 1
        for raw in arr(r["episodes"]) ?? [] {
            guard let e = dict(raw) else { continue }
            var ep = BiliEpisode()
            ep.epId = int(e["id"])
            if ep.epId == 0 { ep.epId = int(e["ep_id"]) }
            ep.bvid = str(e["bvid"])
            ep.aid = int(e["aid"])
            ep.cid = int(e["cid"])
            let longTitle = str(e["long_title"])
            let share = str(e["share_copy"])
            ep.title = !longTitle.isEmpty ? longTitle
                : (!share.isEmpty ? share : "ep\(ep.epId)")
            ep.badge = str(e["badge"])
            if ep.epId > 0 { info.episodes.append(ep) }
        }
        return info.episodes.isEmpty && info.title.isEmpty ? nil : info
    }

    public struct BiliLiveInfo: Equatable {
        public var roomId: Int64 = 0
        public var shortId: Int64 = 0
        public var title: String = ""
        public var liveStatus: Int = 0   // 1 直播中、0 未開播、2 輪播
        public var online: Int64 = 0
        public var areaName: String = ""
        public init() {}

        public var statusText: String {
            switch liveStatus {
            case 1: return "🔴直播中"
            case 2: return "輪播中"
            default: return "未開播（官方播放器會顯示未開播畫面）"
            }
        }
    }

    public static func parseLiveInfo(_ root: [String: Any]?)
        -> BiliLiveInfo? {
        guard let d = dict(root?["data"]) else { return nil }
        var info = BiliLiveInfo()
        info.roomId = int(d["room_id"])
        info.shortId = int(d["short_id"])
        info.title = str(d["title"])
        info.liveStatus = Int(int(d["live_status"]))
        info.online = int(d["online"])
        info.areaName = str(d["area_name"])
        return info.roomId > 0 ? info : nil
    }

    // ---------- 官方字幕 ----------

    public struct SubtitleTrack: Equatable, Identifiable {
        public var lan: String = ""
        public var lanDoc: String = ""
        public var url: String = ""
        public var aiType: Int = 0   // >0 為 AI 字幕
        public var id: String { lan + "|" + url }
        public init() {}

        public var label: String {
            let name = lanDoc.isEmpty ? lan : lanDoc
            return aiType > 0 ? "\(name)（AI 字幕）" : name
        }
    }

    // player/wbi/v2 回應 data.subtitle.subtitles[]。
    // 匿名多半回空陣列（需登入才給軌道），呼叫端如實明示。
    public static func parseSubtitleTracks(_ root: [String: Any]?)
        -> [SubtitleTrack] {
        let subs = arr(dict(dict(root?["data"])?["subtitle"])?["subtitles"])
            ?? []
        var tracks: [SubtitleTrack] = []
        for raw in subs {
            guard let s = dict(raw) else { continue }
            var track = SubtitleTrack()
            track.lan = str(s["lan"])
            track.lanDoc = str(s["lan_doc"])
            var url = str(s["subtitle_url"])
            if url.hasPrefix("//") { url = "https:" + url }
            track.url = url
            track.aiType = Int(int(s["ai_type"]))
            if !track.url.isEmpty { tracks.append(track) }
        }
        return tracks
    }

    public struct SubtitleCue: Equatable, Identifiable {
        public var from: Double = 0
        public var to: Double = 0
        public var content: String = ""
        public var id: String { "\(from)-\(to)-\(content)" }
        public init() {}
        public init(from: Double, to: Double, content: String) {
            self.from = from
            self.to = to
            self.content = content
        }
    }

    // 字幕檔 JSON：{"body":[{"from":1.2,"to":3.4,"content":"…"}]}
    public static func parseSubtitleBody(_ root: [String: Any]?)
        -> [SubtitleCue] {
        var cues: [SubtitleCue] = []
        for raw in arr(root?["body"]) ?? [] {
            guard let c = dict(raw) else { continue }
            var cue = SubtitleCue()
            cue.from = (c["from"] as? NSNumber)?.doubleValue ?? 0
            cue.to = (c["to"] as? NSNumber)?.doubleValue ?? cue.from
            cue.content = str(c["content"])
                .trimmingCharacters(in: .whitespacesAndNewlines)
            if !cue.content.isEmpty { cues.append(cue) }
        }
        return cues.sorted { $0.from < $1.from }
    }

    public static func cue(at time: Double,
                           in cues: [SubtitleCue]) -> SubtitleCue? {
        // 二分搜尋最後一個 from <= time，再檢查 to（容許 0.3 秒尾巴）
        var lo = 0, hi = cues.count - 1, found: SubtitleCue?
        while lo <= hi {
            let mid = (lo + hi) / 2
            if cues[mid].from <= time {
                found = cues[mid]
                lo = mid + 1
            } else {
                hi = mid - 1
            }
        }
        guard let cue = found, time <= cue.to + 0.3 else { return nil }
        return cue
    }

    // 字幕同步計時：官方外鏈播放器沒有可靠的進度 postMessage API
    // （沙盒查證 player.html 未提供 currentTime 回報協定），因此用
    // 可校正計時：使用者按播放時按「開始同步」，可用 ±1／±5 秒
    // 校正、暫停／繼續；若播放器偶有 postMessage 進度，介面會
    // 顯示並可一鍵校正，不假裝自動同步。
    public struct SubtitleClock: Equatable {
        public var anchorVideoTime: Double = 0
        public var anchorDate: Date = Date()
        public var running: Bool = false
        public var started: Bool = false

        public init() {}

        public func time(at now: Date) -> Double {
            guard started else { return 0 }
            if !running { return anchorVideoTime }
            return anchorVideoTime + now.timeIntervalSince(anchorDate)
        }

        public mutating func start(from videoTime: Double, at now: Date) {
            anchorVideoTime = max(0, videoTime)
            anchorDate = now
            running = true
            started = true
        }

        public mutating func calibrate(to videoTime: Double, at now: Date) {
            anchorVideoTime = max(0, videoTime)
            anchorDate = now
            started = true
        }

        public mutating func nudge(_ delta: Double, at now: Date) {
            calibrate(to: time(at: now) + delta, at: now)
        }

        public mutating func pause(at now: Date) {
            anchorVideoTime = time(at: now)
            anchorDate = now
            running = false
        }

        public mutating func resume(at now: Date) {
            anchorDate = now
            running = true
            started = true
        }
    }

    public static func formatClock(_ seconds: Double) -> String {
        let s = max(0, Int(seconds))
        if s >= 3600 {
            return String(format: "%d:%02d:%02d", s / 3600,
                          (s % 3600) / 60, s % 60)
        }
        return String(format: "%d:%02d", s / 60, s % 60)
    }

    // ---------- 錯誤白話分類 ----------
    // 412／-352 等風控如實明示＋搜尋頁備援，不假造結果、不繞風控。
    public static func classifyError(httpCode: Int, apiCode: Int?,
                                     message: String) -> String {
        if httpCode == 412 || apiCode == -412 || apiCode == -352 {
            return "Bilibili 風控擋下請求（HTTP \(httpCode)"
                + (apiCode.map { "／code \($0)" } ?? "")
                + "）。這不代表沒有結果；App 不偽造指紋、不繞風控。"
                + "下一步：稍等再試，或按「開平台搜尋」到官方搜尋頁找，"
                + "複製連結貼回來播放。"
        }
        if httpCode == 429 || apiCode == -509 {
            return "Bilibili 要求放慢請求（HTTP \(httpCode)），稍等幾秒再試。"
        }
        switch apiCode {
        case -101:
            return "此內容需登入 Bilibili 才取得（code -101）。"
                + "App 不實作主站 Cookie 登入、不要求貼 SESSDATA；"
                + "請在官方播放器／官方 App 觀看，或改用系統音訊字幕。"
        case -404, -400:
            return "Bilibili 回報找不到或參數錯誤（code \(apiCode ?? 0)"
                + (message.isEmpty ? "" : "：\(message)")
                + "）。請確認連結是否正確、影片是否已刪除。"
        case -10403:
            return "此內容有地區限制（code -10403），你所在地區無法取得，"
                + "App 不繞地區限制。"
        case -403:
            return "Bilibili 拒絕存取（code -403"
                + (message.isEmpty ? "" : "：\(message)")
                + "），可能需會員／付費或權限不足，App 不繞過。"
        default:
            if httpCode != 200 && httpCode != 0 {
                return "Bilibili 回應 HTTP \(httpCode)"
                    + (message.isEmpty ? "" : "：\(message)")
                    + "。下一步：稍後重試或開平台搜尋。"
            }
            return "Bilibili 回應錯誤（code \(apiCode ?? 0)"
                + (message.isEmpty ? "" : "：\(message)") + "）。"
        }
    }

    // Bilibili 官方開源 Index-Translate 免費公開 OpenAI 相容 API
    // （可選雲端翻譯供應商範本，非預設）：2026-12-21 沙盒低量實測
    // GET /v1/models 200（列 Index-Translate-2B／9B／35B-A3B）、
    // POST chat/completions 免金鑰 2/2 成功（日→繁中、英→繁中，
    // 各約 7～8 秒，延遲偏高）。非 SLA、隨時可能限流或下線；
    // 文字會送到 Bilibili 伺服器。它只能翻譯文字，不能取得站內
    // AI 字幕或影片音訊。
    public static let indexTranslateBaseURL =
        "https://index-translate.bilibili.com/v1"
    public static let indexTranslateModel = "Index-Translate-35B-A3B"
    // v0.4.5：端點 WAF 對非瀏覽器身分請求可能回 HTTP 412
    // （空間版已查證）；改帶瀏覽器 UA＋Referer/Origin（與 macOS
    // v0.1.5 鏡像，UA 用 iPhone Safari）。412 時白話明示並退回
    // 既有後端，不無限重試（見 TranslationError）。
    public static let indexTranslateUserAgent =
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
        + "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
        + "Mobile/15E148 Safari/604.1"
    public static let indexTranslateReferer =
        "https://index-translate.bilibili.com/"
    public static let indexTranslateOrigin =
        "https://index-translate.bilibili.com"
    public static var indexTranslateHeaders: [String: String] {
        ["User-Agent": indexTranslateUserAgent,
         "Referer": indexTranslateReferer,
         "Origin": indexTranslateOrigin]
    }
    public static let indexTranslateTemplateName =
        "B站 AI 翻譯（Index-Translate，免費免金鑰）"
    // 粵語書面語殘留標記（繁體台灣目標不得出現）：偵測後加強
    // prompt 重試一次，仍殘留則明示診斷，不假裝台灣繁體。
    public static let cantoneseMarkers: [String] = [
        "嘅", "咗", "喺", "唔係", "唔好", "冇", "佢哋", "我哋",
        "你哋", "點解", "乜嘢", "咁樣", "嗰個", "呢個", "嚟",
        "畀", "睇", "瞓", "食咗", "去咗", "係咪", "唔該",
    ]
    public static func containsCantonese(_ text: String) -> Bool {
        cantoneseMarkers.contains { text.contains($0) }
    }
    // prompt 語言名一律中文：英文語言名混入 prompt 曾造成
    // 粵語書面語輸出（空間版已查證）；代碼先映射中文名。
    public static func promptTargetName(_ targetLang: String) -> String {
        switch targetLang {
        case "zh-TW":
            return "繁體中文（台灣）——嚴禁簡體字、嚴禁簡體中文詞彙"
                + "（軟體不是软件、影片不是视频、網路不是网络），"
                + "嚴禁粵語書面語（不要用嘅、咗、喺、唔係等粵語字詞），"
                + "使用台灣慣用詞彙與標點，每一個漢字都要用繁體字形"
        case "zh-CN": return "簡體中文"
        case "ja": return "日文"
        case "en": return "英文"
        case "ko": return "韓文"
        case "es": return "西班牙文"
        case "fr": return "法文"
        case "de": return "德文"
        case "vi": return "越南文"
        case "th": return "泰文"
        case "id": return "印尼文"
        default: return targetLang
        }
    }

    // 用途分開 prompt：聊天／彈幕、字幕、圖文各自模板。
    public enum IndexPurpose: String {
        case chat       // 聊天／彈幕：短句、保留表情與提及
        case subtitle   // 字幕：保留行數／順序／專名／術語表
        case image      // 圖文：保留版面順序
    }

    public static func indexPrompt(purpose: IndexPurpose,
                                   targetLang: String,
                                   glossary: String = "") -> String {
        let target = promptTargetName(targetLang)
        var prompt: String
        switch purpose {
        case .chat:
            prompt = "請將以下聊天／彈幕文本翻譯為\(target)，"
                + "只輸出譯文，不要解釋、不要加引號；"
                + "保留表情符號、連結與 @提及，語氣口語自然。"
        case .subtitle:
            prompt = "請將以下字幕翻譯為\(target)，只輸出譯文，"
                + "不要解釋；保留行數與順序、專有名詞與人名，"
                + "每行一句、行首編號與原文一致。未完句不要補成完整句、"
                + "不要加句尾句點（。或 .），保留原語氣與問號／驚嘆。"
        case .image:
            prompt = "請辨識圖片中的文字並翻譯為\(target)，"
                + "只輸出譯文，不要解釋；保留版面閱讀順序與專有名詞，"
                + "沒有文字時只輸出「（圖片中沒有可翻譯文字）」。"
        }
        let g = glossary.trimmingCharacters(
            in: .whitespacesAndNewlines)
        if !g.isEmpty {
            prompt += "術語表（原文=譯文，必須照用）：\n\(g)"
        }
        return prompt
    }

    // 字幕批次：編號行送出，解析回同行數；不一致回 nil，
    // 呼叫端逐句重試或退回既有後端。
    public static func numberedBatchText(_ lines: [String]) -> String {
        lines.enumerated()
            .map { "\($0.offset + 1). \($0.element)" }
            .joined(separator: "\n")
    }

    public static func parseNumberedBatch(_ text: String,
                                          count: Int) -> [String]? {
        var out: [Int: String] = [:]
        for rawLine in text.split(separator: "\n",
                                  omittingEmptySubsequences: true) {
            let line = String(rawLine)
                .trimmingCharacters(in: .whitespaces)
            guard let dot = line.firstIndex(of: "."),
                  let n = Int(line[line.startIndex..<dot]
                      .trimmingCharacters(in: .whitespaces)),
                  n >= 1, n <= count else { continue }
            let rest = String(line[line.index(after: dot)...])
                .trimmingCharacters(in: .whitespaces)
            if !rest.isEmpty { out[n] = rest }
        }
        guard out.count == count else { return nil }
        return (1...count).map { out[$0] ?? "" }
    }

    // 範本內建 prompt 模板（不能只預填 URL＋模型名）：官方範例只寫
    // 「中文」會輸出簡體；目標繁中時必須明寫繁體中文（台灣用語）。
    // 固定參數 temperature 0、enable_thinking=false、併發 1，
    // 由呼叫端套用；無官方限流／條款／SLA 明示。
    public static func indexTranslateSystemPrompt(
        targetLang: String) -> String {
        indexPrompt(purpose: .chat, targetLang: targetLang)
    }
    public static let indexTranslateNote =
        "B站 AI 翻譯（Index-Translate，免費公開 API，文字會送 Bilibili）："
        + "免金鑰、非 SLA，可能限流／下線；"
        + ""
        + ""
        + "文字／圖片會送 Bilibili，請勿送敏感內容；"
        + "可用性無保證。"
        + "它只能翻譯文字，不能取得站內 AI 字幕或影片音訊。"
        + "失敗退回既有後端"
        + "（有設定時）；非預設，需自行選用。"

    // ---------- 雙軌精修 ----------
    // 快速軌：既有引擎即時顯示。精修軌：Index-Translate 批次依
    // 前後文／角色名／術語表精修，回來只替換對應句（ID 對齊驗證，
    // 不一致逐句重試或保留快速譯文），保留原文與快速譯文可查。
    // 只有已啟用 Index 範本才送出精修；限流／逾時自動降載停用。
    public static func refinePrompt(targetLang: String,
                                    context: String,
                                    glossary: String = "") -> String {
        let target = promptTargetName(targetLang)
        var prompt = "你是字幕／彈幕精修翻譯。依前後文、角色名與"
            + "術語表，把編號行精修翻譯為\(target)，只輸出譯文，"
            + "保留行數、順序與行首編號，專有名詞與人名一致，"
            + "俚語與梗翻成自然的台灣說法，不要解釋。"
        if !context.isEmpty {
            prompt += "\n前後文（僅供理解，不要翻譯這段）：\n\(context)"
        }
        let g = glossary.trimmingCharacters(
            in: .whitespacesAndNewlines)
        if !g.isEmpty {
            prompt += "\n術語表（原文=譯文，必須照用）：\n\(g)"
        }
        return prompt
    }

    // ---------- 發言草稿語氣 ----------
    public enum DraftTone: String, CaseIterable {
        case polite = "禮貌"
        case casual = "口語"
        case fan = "粉絲語氣"
    }

    public static func draftPrompt(tone: DraftTone,
                                   targetLangName: String) -> String {
        let toneText: String
        switch tone {
        case .polite: toneText = "禮貌、敬語、適合初次留言"
        case .casual: toneText = "口語、自然、像一般聊天"
        case .fan: toneText = "粉絲語氣、熱情、可用直播圈常見說法"
        }
        return "把使用者的中文發言草稿翻譯為\(targetLangName)，"
            + "語氣：\(toneText)。只輸出譯文，不要解釋、不要加引號；"
            + "保留表情符號與 @提及。"
    }

    // ---------- 直播彈幕協定（唯讀） ----------
    // 官方直播彈幕 WebSocket 二進位封包：16 bytes header
    // （總長／header 長／協定版／操作碼／序號，big-endian）。
    // op 7 認證、8 認證回覆、2 心跳、3 心跳回覆、5 訊息；
    // protover 2 為 zlib 壓縮批次。只讀公開彈幕，不登入、
    // 不發送彈幕；接不到時呼叫端照實降級明示。
    public static func danmakuPacket(op: Int, body: Data) -> Data {
        var packet = Data()
        func append32(_ v: UInt32) {
            packet.append(UInt8((v >> 24) & 0xff))
            packet.append(UInt8((v >> 16) & 0xff))
            packet.append(UInt8((v >> 8) & 0xff))
            packet.append(UInt8(v & 0xff))
        }
        func append16(_ v: UInt16) {
            packet.append(UInt8((v >> 8) & 0xff))
            packet.append(UInt8(v & 0xff))
        }
        append32(UInt32(16 + body.count))
        append16(16)
        append16(1)
        append32(UInt32(op))
        append32(1)
        packet.append(body)
        return packet
    }

    public struct DanmakuPacket: Equatable {
        public var op: Int = 0
        public var protoVer: Int = 0
        public var body: Data = Data()
        public init() {}
    }

    public static func parseDanmakuPackets(_ data: Data)
        -> [DanmakuPacket] {
        var packets: [DanmakuPacket] = []
        var offset = 0
        let bytes = [UInt8](data)
        func u32(_ i: Int) -> Int {
            (Int(bytes[i]) << 24) | (Int(bytes[i + 1]) << 16)
                | (Int(bytes[i + 2]) << 8) | Int(bytes[i + 3])
        }
        func u16(_ i: Int) -> Int {
            (Int(bytes[i]) << 8) | Int(bytes[i + 1])
        }
        while offset + 16 <= bytes.count {
            let total = u32(offset)
            let header = u16(offset + 4)
            guard total >= header, header >= 16,
                  offset + total <= bytes.count else { break }
            var packet = DanmakuPacket()
            packet.protoVer = u16(offset + 6)
            packet.op = u32(offset + 8)
            packet.body = Data(bytes[(offset + header)..<(offset + total)])
            packets.append(packet)
            offset += total
        }
        return packets
    }

    public static func danmakuAuthBody(roomId: Int64,
                                       token: String) -> Data {
        let obj: [String: Any] = [
            "uid": 0,
            "roomid": roomId,
            "protover": 2,
            "platform": "web",
            "type": 2,
            "key": token,
        ]
        return (try? JSONSerialization.data(withJSONObject: obj))
            ?? Data()
    }

    // DANMU_MSG：info[1] 文字、info[2][1] 使用者名
    public static func parseDanmuMessage(_ root: [String: Any]?)
        -> (user: String, text: String)? {
        guard let root = root,
              str(root["cmd"]).hasPrefix("DANMU_MSG"),
              let info = arr(root["info"]), info.count > 2,
              let text = info[1] as? String, !text.isEmpty else {
            return nil
        }
        var user = ""
        if let userInfo = arr(info[2]), userInfo.count > 1 {
            user = str(userInfo[1])
        }
        return (user, text)
    }


    // 登入邊界文案（搜尋／影片／設定共用，單一真相來源）。
    // 系統音訊名稱依平台（iOS ReplayKit／macOS ScreenCaptureKit），
    // 複製核心時不可把 iOS 文案原樣帶到 macOS。
    public static var systemAudioName: String {
        #if os(macOS)
        return "ScreenCaptureKit 系統音訊字幕"
        #else
        return "ReplayKit 系統音訊字幕"
        #endif
    }
    public static var loginBoundaryNote: String {
        "B站登入：QR 掃碼（passport 非官方端點，可能失效；官方 OAuth 沒有給一般第三方 App 的公開登入），"
        + ""
        + "見設定"
        + "「Bilibili」區；不要求你貼 SESSDATA、不讀 "
        + "Cookie，session 只存 Keychain、只送 bilibili.com。"
        + "搜尋／公開資訊免登入，不繞會員／付費／地區；"
        + "字幕軌取得不到請用"
        + "" + systemAudioName + "。"
    }
    // 播放器內若導向 Bilibili 登入頁（passport／login），App 攔下
    // 不在播放器裡開登入視窗（登入 session 也解鎖不了官方字幕軌，
    // 且容易卡在登入牆看不到下一步）；改顯示白話提示＋官方開啟備援。
    public static func isBilibiliLoginURL(_ urlString: String) -> Bool {
        guard let url = URL(string: urlString),
              let host = url.host?.lowercased(),
              host == "bilibili.com" || host.hasSuffix(".bilibili.com")
        else { return false }
        if host.hasPrefix("passport.") { return true }
        let path = url.path.lowercased()
        return path.contains("/login") || path.contains("signin")
    }
    // 官方字幕檔網域放行（v0.4.9 鏡像 macOS v0.1.10）：
    // subtitle_url 在 aisubtitle.hdslb.com 等 CDN；只准
    // https＋hdslb.com／bilibili.com，session 不送 hdslb。
    public static func subtitleFileAllowedHost(_ urlString: String)
        -> Bool {
        guard let url = URL(string: urlString),
              url.scheme?.lowercased() == "https",
              let host = url.host?.lowercased() else { return false }
        return host == "hdslb.com" || host.hasSuffix(".hdslb.com")
            || host == "bilibili.com"
            || host.hasSuffix(".bilibili.com")
    }
    public static func isBilibiliHost(_ url: URL) -> Bool {
        guard let host = url.host?.lowercased() else { return false }
        return host == "bilibili.com" || host.hasSuffix(".bilibili.com")
    }
    // finger/spi 匿名 buvid（v0.4.9）：留言介面除 WBI 簽名外
    // 檢查此官方裝置 cookie，缺了回 -352。非登入憑證。
    public static func parseBuvid(_ root: [String: Any]?)
        -> (b3: String, b4: String)? {
        guard let d = root?["data"] as? [String: Any] else { return nil }
        let b3 = (d["b_3"] as? String) ?? ""
        var b4 = (d["b_4"] as? String) ?? ""
        if b3.isEmpty || b3.contains(";") || b3.contains(" ") { return nil }
        if b4.contains(";") || b4.contains(" ") { b4 = "" }
        return (b3: b3, b4: b4)
    }
    public static func buvidCookieHeader(b3: String, b4: String) -> String {
        if b3.isEmpty { return "" }
        return "buvid3=\(b3)" + (b4.isEmpty ? "" : "; buvid4=\(b4)")
    }
    public static var loginRedirectPrompt: String {
        "已攔下不在播放器裡登入。"
        + "到「設定 → Bilibili」QR 掃碼登入後重新載入"
        + "，或按「在 Bilibili 開啟」"
        + "，或改用"
        + systemAudioName + "翻譯播放聲音。"
    }
}
