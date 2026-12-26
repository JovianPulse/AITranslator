import Foundation
import Combine

// 愛翻譯 macOS v0.1.10 — B站留言 WBI 簽名＋官方匿名
// buvid 修 -352（未簽名回 -352、簽名＋buvid code 0，
// 2026-12-26 真連線驗證，鏡像 Android v1.6.28）、
// -352 刷新金鑰重試一次、空頁／需登入白話明示。
// v0.1.6 起影片留言讀取＋翻譯（YouTube／Bilibili）。
// 與 iOS 版共享邏輯鏡像同步：本檔為純 Foundation 核心＋連線＋
// ViewModel，iOS 同名檔應保持相同解析／判定邏輯；差異只在介面
// （macOS 右欄分頁、iOS 影片頁下方區塊）與翻面形態。
// YouTube：自寫最小 Innertube 留言解析（continuation 分頁、
// commentEntityPayload 新格式與 commentRenderer 舊格式並行），
// 不碰 GPL、不登入、不讀使用者 Cookie。Bilibili：公開評論介面
// （oid=aid、mode 熱門/最新、cursor 分頁、回覆串），412 白話
// 退路、不偽造指紋。留言關閉／無留言如實明示，不假造。
// 翻譯走目前引擎（後端／雲端／Index）批次＋快取去重；繁中
// 不重翻、簡體本地轉繁；無後端只顯示原文並明示。留言載入
// 失敗不影響播放與字幕。

public enum CommentSort: String, CaseIterable {
    case hot
    case newest
    public var label: String {
        self == .hot ? "熱門" : "最新"
    }
}

public struct VideoComment: Identifiable, Equatable {
    public var id: String
    public var author: String
    public var text: String
    public var timeText: String
    public var likeText: String
    public var pinned: Bool
    public var replyCount: Int
    // YouTube 回覆串 continuation；Bilibili 用 rootId（rpid）。
    public var replyToken: String?
    public var rootId: Int64
    public var replies: [VideoComment]
    public var repliesNextToken: String?
    public var repliesNextPage: Int
    public var repliesExhausted: Bool

    public init(id: String, author: String = "", text: String = "",
                timeText: String = "", likeText: String = "",
                pinned: Bool = false, replyCount: Int = 0,
                replyToken: String? = nil, rootId: Int64 = 0,
                replies: [VideoComment] = [],
                repliesNextToken: String? = nil,
                repliesNextPage: Int = 1,
                repliesExhausted: Bool = false) {
        self.id = id
        self.author = author
        self.text = text
        self.timeText = timeText
        self.likeText = likeText
        self.pinned = pinned
        self.replyCount = replyCount
        self.replyToken = replyToken
        self.rootId = rootId
        self.replies = replies
        self.repliesNextToken = repliesNextToken
        self.repliesNextPage = repliesNextPage
        self.repliesExhausted = repliesExhausted
    }
    public var hasReplies: Bool {
        replyCount > 0 || !replies.isEmpty || replyToken != nil
    }
}

public struct CommentPage {
    public var comments: [VideoComment] = []
    public var nextToken: String?
    public var sortTokens: [CommentSort: String] = [:]
    public var totalText: String = ""
    public var disabled: Bool = false
    // Bilibili cursor
    public var biliNext: Int?
    public var biliOffset: String?
    public var biliIsEnd: Bool = false
    public var biliAllCount: Int64 = 0
    public init() {}
}

// 留言翻譯判定（純邏輯）：已是目標語言不翻、簡體本地轉繁、
// 純表情/連結不翻、其餘送目前引擎。
public enum CommentTranslateDecision: Equatable {
    case originalOnly
    case convertSimplified(String)
    case translate
}

public enum CommentsCore {
    public static func decision(text: String,
                                targetLang: String)
        -> CommentTranslateDecision {
        let t = text.trimmingCharacters(in: .whitespacesAndNewlines)
        if t.isEmpty || LiveChatCore.isSkippable(t) {
            return .originalOnly
        }
        let detected = LiveChatCore.detectLang(t)
        if targetLang == "zh-TW" && detected == "zh-CN" {
            return .convertSimplified(
                TraditionalChinese.normalize(t, targetLang: "zh-TW"))
        }
        if LiveChatCore.isTargetLang(detected, targetLang) {
            return .originalOnly
        }
        return .translate
    }

    // 批次去重：同文只送一次（快取鍵為原文）。
    public static func uniqueTexts(_ texts: [String]) -> [String] {
        var seen = Set<String>()
        var out: [String] = []
        for t in texts where !seen.contains(t) {
            seen.insert(t)
            out.append(t)
        }
        return out
    }

    // ---------- JSON 小工具 ----------
    static func dict(_ v: Any?) -> [String: Any]? {
        v as? [String: Any]
    }
    static func arr(_ v: Any?) -> [Any]? { v as? [Any] }
    static func str(_ v: Any?) -> String { (v as? String) ?? "" }
    static func num(_ v: Any?) -> Int64 {
        if let n = v as? NSNumber { return n.int64Value }
        if let s = v as? String { return Int64(s) ?? 0 }
        return 0
    }
    static func simpleText(_ v: Any?) -> String {
        if let s = v as? String { return s }
        guard let d = dict(v) else { return "" }
        let s = str(d["simpleText"])
        if !s.isEmpty { return s }
        return LiveChatCore.runsToText(arr(d["runs"]))
    }
    // 遞迴找第一個符合 key 的 dict 值。
    static func findFirst(_ o: Any, key: String) -> [String: Any]? {
        if let d = o as? [String: Any] {
            if let hit = dict(d[key]) { return hit }
            for v in d.values {
                if let hit = findFirst(v, key: key) { return hit }
            }
        } else if let a = o as? [Any] {
            for v in a {
                if let hit = findFirst(v, key: key) { return hit }
            }
        }
        return nil
    }
    static func collectStrings(_ o: Any, into: inout [String],
                               limit: Int = 4000) {
        if into.count >= limit { return }
        if let s = o as? String {
            into.append(s)
        } else if let d = o as? [String: Any] {
            for v in d.values { collectStrings(v, into: &into, limit: limit) }
        } else if let a = o as? [Any] {
            for v in a { collectStrings(v, into: &into, limit: limit) }
        }
    }
    static func continuationToken(in o: Any) -> String? {
        // continuationCommand.token 或 continuationEndpoint 同型
        if let cmd = findFirst(o, key: "continuationCommand") {
            let t = str(cmd["token"])
            if !t.isEmpty { return t }
        }
        return nil
    }

    // ---------- YouTube ----------
    // 從觀看頁 ytInitialData 找留言區 continuation；留言關閉
    // 時回 disabled（不假造留言）。
    public static func parseYouTubeInitial(
        _ root: [String: Any]?)
        -> (token: String?, disabled: Bool) {
        guard let root else { return (nil, false) }
        var strings: [String] = []
        collectStrings(root, into: &strings)
        let disabledMarkers = [
            "Comments are turned off", "留言功能已關閉",
            "已關閉留言", "コメントはオフ",
        ]
        let disabled = strings.contains { s in
            disabledMarkers.contains { s.contains($0) }
        }
        // 留言區 itemSection（targetId=comment-item-section）
        if let section = findSection(root) {
            if let token = continuationToken(in: section) {
                return (token, false)
            }
            return (nil, disabled)
        }
        return (nil, disabled)
    }
    private static func findSection(_ o: Any) -> [String: Any]? {
        if let d = o as? [String: Any] {
            if str(d["targetId"]) == "comment-item-section" {
                return d
            }
            for v in d.values {
                if let hit = findSection(v) { return hit }
            }
        } else if let a = o as? [Any] {
            for v in a {
                if let hit = findSection(v) { return hit }
            }
        }
        return nil
    }

    // mutations：commentId 與 entityKey 雙索引（新格式資料在
    // frameworkUpdates，順序在 continuationItems，以 id 對接）。
    static func entityMap(_ resp: [String: Any])
        -> [String: VideoComment] {
        var map: [String: VideoComment] = [:]
        guard let fw = dict(resp["frameworkUpdates"]),
              let batch = dict(fw["entityBatchUpdate"]),
              let mutations = arr(batch["mutations"]) else {
            return map
        }
        for m in mutations {
            guard let md = dict(m),
                  let payload = dict(md["payload"]),
                  let ep = dict(payload["commentEntityPayload"])
            else { continue }
            let props = dict(ep["properties"]) ?? [:]
            let author = dict(ep["author"]) ?? [:]
            let toolbar = dict(ep["toolbar"]) ?? [:]
            var c = VideoComment(id: str(props["commentId"]))
            if c.id.isEmpty { c.id = str(ep["key"]) }
            c.author = str(author["displayName"])
            if let content = dict(props["content"]) {
                c.text = str(content["content"])
            }
            c.timeText = str(props["publishedTime"])
            c.likeText = str(toolbar["likeCountNotliked"])
            c.replyCount = Int(parseAbbreviated(
                str(toolbar["replyCount"])))
            if (author["isCreator"] as? Bool) == true {
                // 頻道主留言不自動等於置頂，只在 thread 有
                // pinned 標記時標置頂（見 parseThread）。
            }
            if !c.id.isEmpty { map[c.id] = c }
            let entityKey = str(md["entityKey"])
            if !entityKey.isEmpty { map[entityKey] = c }
            let key = str(ep["key"])
            if !key.isEmpty { map[key] = c }
        }
        return map
    }
    public static func parseAbbreviated(_ s: String) -> Int64 {
        let t = s.trimmingCharacters(in: .whitespaces)
            .replacingOccurrences(of: ",", with: "")
        if t.isEmpty { return 0 }
        let mult: Double
        var numPart = t
        if t.hasSuffix("K") || t.hasSuffix("k") {
            mult = 1_000; numPart = String(t.dropLast())
        } else if t.hasSuffix("M") {
            mult = 1_000_000; numPart = String(t.dropLast())
        } else if t.hasSuffix("萬") {
            mult = 10_000; numPart = String(t.dropLast())
        } else {
            mult = 1
        }
        return Int64((Double(numPart) ?? 0) * mult)
    }

    static func parseOldRenderer(_ r: [String: Any]) -> VideoComment? {
        var c = VideoComment(id: str(r["commentId"]))
        c.author = simpleText(r["authorText"])
        c.text = simpleText(r["contentText"])
        c.timeText = simpleText(r["publishedTimeText"])
        c.likeText = simpleText(r["voteCount"])
        c.replyCount = Int(num(r["replyCount"]))
        if dict(r["pinnedCommentBadge"]) != nil { c.pinned = true }
        if c.id.isEmpty && c.text.isEmpty { return nil }
        if c.id.isEmpty {
            c.id = "yt-" + String(abs((c.author + c.text).hashValue))
        }
        return c
    }

    static func threadPinned(_ thread: [String: Any]) -> Bool {
        var strings: [String] = []
        collectStrings(thread, into: &strings, limit: 600)
        return strings.contains {
            $0.contains("Pinned by") || $0.contains("置頂留言")
                || $0.contains("由") && $0.contains("置頂")
        } || findFirst(thread, key: "pinnedCommentBadge") != nil
    }

    // /next 留言回應（首頁 reload／後續 append 兩型都收）。
    public static func parseYouTubeComments(
        _ resp: [String: Any]) -> CommentPage {
        var page = CommentPage()
        let entities = entityMap(resp)
        var items: [Any] = []
        if let endpoints = arr(resp["onResponseReceivedEndpoints"]) {
            for ep in endpoints {
                guard let d = dict(ep) else { continue }
                for key in ["reloadContinuationItemsCommand",
                            "appendContinuationItemsAction"] {
                    if let cmd = dict(d[key]),
                       let list = arr(cmd["continuationItems"]) {
                        items.append(contentsOf: list)
                    }
                }
            }
        }
        for item in items {
            guard let d = dict(item) else { continue }
            if let header = dict(d["commentsHeaderRenderer"]) {
                page.totalText = simpleText(header["countText"])
                if let sortMenu = dict(header["sortMenu"]),
                   let sub = dict(sortMenu[
                       "sortFilterSubMenuRenderer"]),
                   let subs = arr(sub["subMenuItems"]) {
                    for (i, s) in subs.enumerated() {
                        guard let sd = dict(s),
                              let token = continuationToken(in: sd)
                        else { continue }
                        let title = str(sd["title"])
                        let sort: CommentSort
                        if title.contains("最新")
                            || title.lowercased().contains("newest") {
                            sort = .newest
                        } else if title.contains("熱門")
                            || title.lowercased().contains("top") {
                            sort = .hot
                        } else {
                            sort = i == 0 ? .hot : .newest
                        }
                        page.sortTokens[sort] = token
                    }
                }
                continue
            }
            if let cont = dict(d["continuationItemRenderer"]) {
                if let token = continuationToken(in: cont) {
                    page.nextToken = token
                }
                continue
            }
            if let thread = dict(d["commentThreadRenderer"]) {
                if var c = parseThread(thread, entities: entities) {
                    c.pinned = c.pinned || threadPinned(thread)
                    page.comments.append(c)
                }
                continue
            }
            if let c = parseViewModel(d, entities: entities) {
                page.comments.append(c)
            }
        }
        return page
    }

    static func parseThread(_ thread: [String: Any],
                            entities: [String: VideoComment])
        -> VideoComment? {
        var comment: VideoComment?
        if let old = dict(dict(thread["comment"])?[
            "commentRenderer"]) {
            comment = parseOldRenderer(old)
        } else if let vm = dict(thread["commentViewModel"]) {
            comment = parseViewModel(
                ["commentViewModel": vm], entities: entities)
        }
        guard var c = comment else { return nil }
        if let replies = dict(thread["replies"]),
           let renderer = dict(replies["commentRepliesRenderer"]) {
            c.replyToken = continuationToken(in: renderer)
            if c.replyCount == 0, c.replyToken != nil {
                c.replyCount = 1
            }
        }
        return c
    }

    static func parseViewModel(_ d: [String: Any],
                               entities: [String: VideoComment])
        -> VideoComment? {
        guard let outer = dict(d["commentViewModel"]) else {
            return nil
        }
        let inner = dict(outer["commentViewModel"]) ?? outer
        for key in ["commentId", "commentKey"] {
            let k = str(inner[key])
            if !k.isEmpty, var hit = entities[k] {
                if hit.id.isEmpty { hit.id = k }
                return hit
            }
        }
        // entities 以 commentId 索引時 inner 可能只有 commentKey
        // 對不到：退回找唯一未用者不在此猜測，回 nil 明示缺漏
        // 由呼叫端狀態說明（不假造）。
        return nil
    }

    // 回覆串回應：commentViewModel／commentRenderer 混排，
    // 末尾 continuationItemRenderer 為回覆下一頁。
    public static func parseYouTubeReplies(
        _ resp: [String: Any])
        -> (comments: [VideoComment], nextToken: String?) {
        let page = parseYouTubeComments(resp)
        var comments = page.comments
        // 回覆頁的 thread 型項目已由 parseYouTubeComments 收；
        // 若回應只有 append 且項目為 viewModel 亦同。
        comments = comments.map { c in
            var c = c
            c.replyToken = nil
            c.replyCount = 0
            return c
        }
        return (comments, page.nextToken)
    }

    // ---------- Bilibili ----------
    public static func biliCommentsURL(aid: Int64, sort: CommentSort,
                                       next: Int,
                                       offset: String?) -> String {
        let mode = sort == .hot ? 3 : 2
        var url = "https://api.bilibili.com/x/v2/reply/main"
            + "?type=1&oid=\(aid)&mode=\(mode)&next=\(next)"
            + "&ps=20&plat=1"
        if let offset, !offset.isEmpty {
            let json = "{\"offset\":\"\(offset)\"}"
            let enc = json.addingPercentEncoding(
                withAllowedCharacters: .alphanumerics) ?? json
            url += "&pagination_str=\(enc)"
        }
        return url
    }
    public static func biliRepliesURL(aid: Int64, root: Int64,
                                      page: Int) -> String {
        "https://api.bilibili.com/x/v2/reply/reply"
            + "?type=1&oid=\(aid)&root=\(root)&ps=20&pn=\(page)"
    }
    // WBI 簽名參數（v0.1.10）：留言介面未簽名回 -352。
    public static func biliCommentsParams(
        aid: Int64, sort: CommentSort, next: Int,
        offset: String?) -> [(String, String)] {
        var params: [(String, String)] = [
            ("type", "1"), ("oid", String(aid)),
            ("mode", sort == .hot ? "3" : "2"),
            ("next", String(next)), ("ps", "20"), ("plat", "1"),
        ]
        if let offset, !offset.isEmpty {
            params.append(("pagination_str",
                           "{\"offset\":\"\(offset)\"}"))
        }
        return params
    }
    public static func biliRepliesParams(
        aid: Int64, root: Int64, page: Int)
        -> [(String, String)] {
        [("type", "1"), ("oid", String(aid)),
         ("root", String(root)), ("ps", "20"),
         ("pn", String(page))]
    }
    // 空頁（非關閉）白話原因，避免留言區空白無說明。
    public static func emptyReason(platform: String,
                                   totalCount: Int64) -> String {
        if totalCount > 0 {
            return "\(platform) 顯示有 \(totalCount) 則留言，"
                + "但這次未回傳內容（可能需登入或暫時限制）。"
                + "下一步：重新載入，或到官方頁面確認；"
                + "B站可先 QR 掃碼登入再讀。"
        }
        return "\(platform) 這次沒有回傳留言（可能已關閉、"
            + "僅限會員，或暫時限制）。下一步：重新載入，"
            + "或到官方頁面確認。"
    }
    // 留言去重（跨頁／置頂重複只留第一次，原順序）。
    public static func dedupeComments(
        _ list: [VideoComment],
        seen: inout Set<String>) -> [VideoComment] {
        list.filter { seen.insert($0.id).inserted }
    }

    static func parseBiliItem(_ d: [String: Any],
                              pinned: Bool = false) -> VideoComment? {
        let rpid = num(d["rpid"])
        let member = dict(d["member"]) ?? [:]
        let content = dict(d["content"]) ?? [:]
        var c = VideoComment(
            id: rpid > 0 ? "bili-\(rpid)"
                : "bili-" + String(abs(str(content["message"])
                    .hashValue)))
        c.author = str(member["uname"])
        c.text = BilibiliCore.stripTags(str(content["message"]))
        let control = dict(d["reply_control"]) ?? [:]
        c.timeText = str(control["time_desc"])
        if c.timeText.isEmpty, num(d["ctime"]) > 0 {
            let f = DateFormatter()
            f.dateFormat = "yyyy-MM-dd HH:mm"
            c.timeText = f.string(from: Date(
                timeIntervalSince1970: Double(num(d["ctime"]))))
        }
        let like = num(d["like"])
        c.likeText = like > 0 ? BilibiliCore.formatCount(like) : ""
        c.pinned = pinned
        c.replyCount = Int(num(d["rcount"]))
        c.rootId = rpid
        if let subs = arr(d["replies"]) {
            c.replies = subs.compactMap {
                dict($0).flatMap { parseBiliItem($0) }
            }
        }
        if c.text.isEmpty && c.author.isEmpty { return nil }
        return c
    }

    public static func parseBilibiliComments(
        _ root: [String: Any]?) -> CommentPage {
        var page = CommentPage()
        guard let data = dict(root?["data"]) else { return page }
        if let cursor = dict(data["cursor"]) {
            page.biliIsEnd = (cursor["is_end"] as? Bool) ?? false
            page.biliAllCount = num(cursor["all_count"])
            let next = num(cursor["next"])
            page.biliNext = page.biliIsEnd ? nil : Int(next)
            if let pr = dict(cursor["pagination_reply"]) {
                let off = str(pr["next_offset"])
                if !off.isEmpty { page.biliOffset = off }
            }
            if page.biliAllCount > 0 {
                page.totalText = "\(page.biliAllCount) 則留言"
            }
        }
        var seen = Set<String>()
        func append(_ c: VideoComment?) {
            guard let c, !seen.contains(c.id) else { return }
            seen.insert(c.id)
            page.comments.append(c)
        }
        // 置頂：top.upper（UP 主）／top.admin（管理員）／
        // top_replies（舊欄位）
        if let top = dict(data["top"]) {
            for key in ["upper", "admin"] {
                if let item = dict(top[key]) {
                    append(parseBiliItem(item, pinned: true))
                }
            }
        }
        if let tops = arr(data["top_replies"]) {
            for t in tops {
                if let d = dict(t) {
                    append(parseBiliItem(d, pinned: true))
                }
            }
        }
        if let replies = arr(data["replies"]) {
            for r in replies {
                if let d = dict(r) { append(parseBiliItem(d)) }
            }
        } else if data["replies"] is NSNull {
            // replies=null：留言關閉或無留言（呼叫端依
            // all_count 分辨文案）
            page.disabled = page.biliAllCount == 0
        }
        return page
    }

    public static func parseBilibiliReplies(
        _ root: [String: Any]?)
        -> (comments: [VideoComment], exhausted: Bool) {
        guard let data = dict(root?["data"]) else {
            return ([], true)
        }
        var out: [VideoComment] = []
        if let replies = arr(data["replies"]) {
            for r in replies {
                if let d = dict(r),
                   let c = parseBiliItem(d) {
                    var c = c
                    c.replies = []
                    c.replyCount = 0
                    out.append(c)
                }
            }
        }
        let pageInfo = dict(data["page"]) ?? [:]
        let count = num(pageInfo["count"])
        let size = max(1, num(pageInfo["size"]))
        let numPage = max(1, num(pageInfo["num"]))
        let exhausted = out.isEmpty
            || (count > 0 && numPage * size >= count)
            || out.count < Int(size)
        return (out, exhausted)
    }
}

// ---------- 連線（ephemeral、不存不送使用者 Cookie） ----------
@MainActor
public final class CommentsService {
    public static let shared = CommentsService()
    private let session: URLSession
    private var lastBiliAt: Date?
    private var mixinCache: (key: String, at: Date)?
    private static let ua =
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) "
        + "AppleWebKit/605.1.15 (KHTML, like Gecko) "
        + "Version/17.0 Safari/605.1.15"

    public init() {
        let config = URLSessionConfiguration.ephemeral
        config.httpCookieStorage = nil
        config.httpShouldSetCookies = false
        config.httpCookieAcceptPolicy = .never
        config.timeoutIntervalForRequest = 25
        session = URLSession(configuration: config)
    }

    public struct YtSession {
        public var apiKey: String
        public var clientVersion: String
        public var initialToken: String?
        public var disabled: Bool
    }

    public func youtubeSession(videoId: String)
        async throws -> YtSession {
        let url = "https://www.youtube.com/watch?v=\(videoId)"
        let (code, text) = try await get(url, referer: nil)
        if code == 429 || code == 403 {
            throw TranslationError.network(
                "留言暫時被擋（HTTP \(code)），稍後重新載入。")
        }
        guard code == 200,
              let data = LiveChatCore.extractYtInitialData(text)
        else {
            throw TranslationError.network(
                "讀不到留言入口（HTTP \(code)），確認連結可公開觀看。")
        }
        let parsed = CommentsCore.parseYouTubeInitial(data)
        return YtSession(
            apiKey: LiveChatCore.innertubeApiKey(text) ?? "",
            clientVersion:
                LiveChatCore.innertubeClientVersion(text)
                ?? "2.20241201.00.00",
            initialToken: parsed.token,
            disabled: parsed.disabled)
    }

    public func youtubeNext(token: String, session yt: YtSession)
        async throws -> [String: Any] {
        guard !yt.apiKey.isEmpty else {
            throw TranslationError.network(
                "留言暫時讀不到，稍後重新載入。")
        }
        let url = "https://www.youtube.com/youtubei/v1/next"
            + "?key=\(yt.apiKey)&prettyPrint=false"
        guard let u = URL(string: url) else {
            throw TranslationError.badURL
        }
        var req = URLRequest(url: u)
        req.httpMethod = "POST"
        req.setValue(Self.ua, forHTTPHeaderField: "User-Agent")
        req.setValue("application/json",
                     forHTTPHeaderField: "Content-Type")
        req.setValue("https://www.youtube.com",
                     forHTTPHeaderField: "Origin")
        req.setValue("https://www.youtube.com/",
                     forHTTPHeaderField: "Referer")
        let body: [String: Any] = [
            "context": ChatHTTP.innertubeContext(
                yt.clientVersion),
            "continuation": token,
        ]
        req.httpBody = try JSONSerialization.data(
            withJSONObject: body)
        let (data, response) = try await session.data(for: req)
        let code = (response as? HTTPURLResponse)?.statusCode ?? 0
        if code != 200 {
            throw TranslationError.network(
                "留言請求失敗（HTTP \(code)），稍後重新載入。")
        }
        guard let json = LiveChatCore.parseJSON(data) else {
            throw TranslationError.network(
                "留言暫時讀不到。")
        }
        return json
    }

    public func bilibiliComments(aid: Int64, sort: CommentSort,
                                 next: Int, offset: String?)
        async throws -> CommentPage {
        let root = try await biliSignedJSON(
            base: "https://api.bilibili.com/x/v2/reply/main",
            params: CommentsCore.biliCommentsParams(
                aid: aid, sort: sort, next: next, offset: offset),
            aid: aid)
        return CommentsCore.parseBilibiliComments(root)
    }
    public func bilibiliReplies(aid: Int64, root: Int64,
                                page: Int)
        async throws -> (comments: [VideoComment],
                         exhausted: Bool) {
        let json = try await biliSignedJSON(
            base: "https://api.bilibili.com/x/v2/reply/reply",
            params: CommentsCore.biliRepliesParams(
                aid: aid, root: root, page: page),
            aid: aid)
        return CommentsCore.parseBilibiliReplies(json)
    }

    // 留言 WBI 簽名 GET（v0.1.10）：未簽名回 -352；回 -352
    // 時刷新金鑰＋buvid 重簽一次，仍失敗白話明示不假造。
    // 已登入帶 session（只送 bilibili.com）登入讀取。
    private func biliSignedJSON(base: String,
                                params: [(String, String)],
                                aid: Int64)
        async throws -> [String: Any]? {
        await ensureBuvid()
        var root = try await biliSignedOnce(
            base: base, params: params, aid: aid)
        if (root?["code"] as? NSNumber)?.intValue == -352 {
            mixinCache = nil
            await ensureBuvid(force: true)
            root = try await biliSignedOnce(
                base: base, params: params, aid: aid)
        }
        return try checkBiliRoot(root, aid: aid)
    }

    private func biliSignedOnce(base: String,
                                params: [(String, String)],
                                aid: Int64)
        async throws -> [String: Any]? {
        let mixin = try await wbiMixin()
        let url = BilibiliCore.signedURL(
            base: base, params: params, mixin: mixin,
            wts: Int64(Date().timeIntervalSince1970))
        // 限流至少 1.2 秒，避免觸發風控（與 BilibiliService 同）
        if let last = lastBiliAt {
            let wait = 1.2 - Date().timeIntervalSince(last)
            if wait > 0 {
                try await Task.sleep(nanoseconds:
                    UInt64(wait * 1_000_000_000))
            }
        }
        lastBiliAt = Date()
        let (code, text) = try await get(
            url,
            referer: "https://www.bilibili.com/video/av\(aid)")
        if code == 412 {
            throw TranslationError.network(
                "Bilibili 風控擋下留言請求（HTTP 412），"
                + "不繞風控；稍等再重新載入，或到官方頁面看留言。"
                + "播放與字幕不受影響。")
        }
        if code != 200 {
            throw TranslationError.network(
                BilibiliCore.classifyError(
                    httpCode: code, apiCode: nil, message: ""))
        }
        return LiveChatCore.parseJSON(Data(text.utf8))
    }

    private func checkBiliRoot(_ root: [String: Any]?,
                               aid: Int64)
        throws -> [String: Any]? {
        let apiCode = (root?["code"] as? NSNumber)?.intValue
        let message = (root?["message"] as? String) ?? ""
        if apiCode == -352 || apiCode == -412 {
            throw TranslationError.network(
                "Bilibili 留言驗證未通過（code \(apiCode ?? -352)）："
                + "已自動更新簽名重試仍失敗，可能是暫時風控。"
                + "下一步：稍後重新載入，或到官方頁面看留言；"
                + "播放與字幕不受影響。")
        }
        if apiCode == -101 {
            throw TranslationError.network(
                BiliSessionStore.isLoggedIn
                ? "Bilibili 登入可能已失效，留言需重新登入"
                    + "（code -101）。下一步：到設定重新 QR "
                    + "掃碼登入後再讀留言。"
                : "Bilibili 回應需登入才能看這支影片的留言"
                    + "（code -101）。下一步：到設定 QR 掃碼"
                    + "登入後再讀，或到官方頁面看留言。")
        }
        if let apiCode, apiCode != 0 {
            // 12002 等留言區關閉類代碼：如實明示不假造
            if message.contains("评论") || message.contains("留言")
                || apiCode == 12002 || apiCode == -404 {
                throw TranslationError.network(
                    "此影片留言區可能已關閉或不存在"
                    + "（code \(apiCode)"
                    + (message.isEmpty ? "" : "：\(message)")
                    + "）。播放與字幕不受影響。")
            }
            throw TranslationError.network(
                BilibiliCore.classifyError(
                    httpCode: 200, apiCode: apiCode,
                    message: message))
        }
        return root
    }

    private func wbiMixin() async throws -> String {
        if let cached = mixinCache,
           Date().timeIntervalSince(cached.at) < 1800 {
            return cached.key
        }
        let (_, text) = try await get(
            "https://api.bilibili.com/x/web-interface/nav",
            referer: "https://www.bilibili.com/")
        let root = LiveChatCore.parseJSON(Data(text.utf8))
        let wbi = (root?["data"] as? [String: Any])?["wbi_img"]
            as? [String: Any]
        let mixin = BilibiliCore.mixinKey(
            imgKey: BilibiliCore.wbiKey(
                fromURL: (wbi?["img_url"] as? String) ?? ""),
            subKey: BilibiliCore.wbiKey(
                fromURL: (wbi?["sub_url"] as? String) ?? ""))
        if mixin.isEmpty {
            throw TranslationError.network(
                "取得 Bilibili 留言簽名金鑰失敗，稍後重新載入；"
                + "播放與字幕不受影響。")
        }
        mixinCache = (mixin, Date())
        return mixin
    }

    // 官方匿名 buvid（finger/spi，一次保存重用；失敗不擋
    // 留言）。非登入憑證，只送 bilibili.com。
    private func ensureBuvid(force: Bool = false) async {
        let defaults = UserDefaults.standard
        if !force,
           !(defaults.string(forKey: "biliBuvid3") ?? "").isEmpty {
            return
        }
        guard let (_, text) = try? await get(
            "https://api.bilibili.com/x/frontend/finger/spi",
            referer: "https://www.bilibili.com/"),
              let buvid = BilibiliCore.parseBuvid(
                LiveChatCore.parseJSON(Data(text.utf8)))
        else { return }
        defaults.set(buvid.b3, forKey: "biliBuvid3")
        defaults.set(buvid.b4, forKey: "biliBuvid4")
    }

    private func get(_ urlString: String, referer: String?)
        async throws -> (code: Int, text: String) {
        guard let url = URL(string: urlString) else {
            throw TranslationError.badURL
        }
        var req = URLRequest(url: url)
        req.setValue(Self.ua, forHTTPHeaderField: "User-Agent")
        req.setValue("zh-TW,zh;q=0.9,en;q=0.8",
                     forHTTPHeaderField: "Accept-Language")
        if let referer {
            req.setValue(referer, forHTTPHeaderField: "Referer")
        }
        // Bilibili 留言：匿名 buvid＋QR 登入 session 只送
        // bilibili.com（已登入登入讀取）；其他網域不送。
        if BiliQRCore.isBilibiliHost(url) {
            var parts: [String] = []
            let buvid = BilibiliCore.buvidCookieHeader(
                b3: UserDefaults.standard.string(
                    forKey: "biliBuvid3") ?? "",
                b4: UserDefaults.standard.string(
                    forKey: "biliBuvid4") ?? "")
            if !buvid.isEmpty { parts.append(buvid) }
            if let cookie = BiliSessionStore.cookieHeader(
                for: url) {
                parts.append(cookie)
            }
            if !parts.isEmpty {
                req.setValue(parts.joined(separator: "; "),
                             forHTTPHeaderField: "Cookie")
            }
        }
        do {
            let (data, response) = try await session.data(for: req)
            let code = (response as? HTTPURLResponse)?
                .statusCode ?? 0
            return (code, String(data: data, encoding: .utf8) ?? "")
        } catch let e as TranslationError {
            throw e
        } catch {
            throw TranslationError.network(
                "連不上留言服務：\(error.localizedDescription)。"
                + "播放與字幕不受影響。")
        }
    }
}

// ---------- ViewModel ----------
public enum CommentsPlatform: Equatable {
    case none
    case youtube(String)
    case bilibili(Int64)
    case notApplicable(String)
}

@MainActor
public final class CommentsViewModel: ObservableObject {
    @Published public var comments: [VideoComment] = []
    @Published public var statusText: String =
        "載入影片後這裡顯示留言（YouTube／Bilibili）。"
    @Published public var loading = false
    @Published public var loadingMore = false
    @Published public var sort: CommentSort = .hot
    // 0 原文+譯文／1 只看譯文／2 只看原文
    @Published public var displayMode: Int {
        didSet {
            UserDefaults.standard.set(
                displayMode, forKey: "commentsDisplayMode")
        }
    }
    @Published public var translations: [String: String] = [:]
    @Published public var expanded: Set<String> = []
    @Published public var replyLoading: Set<String> = []
    @Published public var hasMore = false
    @Published public var totalText = ""
    // 原文先顯示、譯文後補：翻譯中明示，不留空白。
    @Published public var translating = false

    private let settings: SettingsStore
    private var platform: CommentsPlatform = .none
    private var gen = 0
    private var ytSession: CommentsService.YtSession?
    private var ytNextToken: String?
    private var ytSortTokens: [CommentSort: String] = [:]
    private var biliNext: Int?
    private var biliOffset: String?
    private var translationCache: [String: String] = [:]
    private var loadTask: Task<Void, Never>?

    public init(settings: SettingsStore) {
        self.settings = settings
        displayMode = UserDefaults.standard.object(
            forKey: "commentsDisplayMode") as? Int ?? 0
    }

    public func startYouTube(videoId: String) {
        reset(platform: .youtube(videoId))
        statusText = "留言載入中…"
        let g = gen
        loadTask = Task { [weak self] in
            guard let self else { return }
            do {
                let yt = try await CommentsService.shared
                    .youtubeSession(videoId: videoId)
                guard g == self.gen else { return }
                self.ytSession = yt
                if yt.disabled {
                    self.statusText =
                        "此影片留言已關閉。"
                    self.loading = false
                    return
                }
                guard let token = yt.initialToken else {
                    self.statusText =
                        "找不到留言入口（可能已關閉或需登入）。"
                    self.loading = false
                    return
                }
                try await self.fetchYouTubePage(
                    token: token, gen: g, append: false)
            } catch {
                guard g == self.gen else { return }
                self.loading = false
                self.statusText = Self.plainError(error)
            }
        }
    }

    public func startBilibili(aid: Int64) {
        reset(platform: .bilibili(aid))
        statusText = "留言載入中…"
        let g = gen
        loadTask = Task { [weak self] in
            await self?.fetchBiliPage(gen: g, append: false)
        }
    }

    public func startNotApplicable(_ note: String) {
        reset(platform: .notApplicable(note))
        loading = false
        statusText = note
    }

    public func stop() {
        gen += 1
        loadTask?.cancel()
        loading = false
        loadingMore = false
    }

    private func reset(platform: CommentsPlatform) {
        gen += 1
        loadTask?.cancel()
        self.platform = platform
        comments = []
        translations = [:]
        expanded = []
        replyLoading = []
        hasMore = false
        totalText = ""
        sort = .hot
        ytSession = nil
        ytNextToken = nil
        ytSortTokens = [:]
        biliNext = nil
        biliOffset = nil
        loading = true
    }

    public func reload() {
        switch platform {
        case .youtube(let id): startYouTube(videoId: id)
        case .bilibili(let aid): startBilibili(aid: aid)
        case .notApplicable(let note): startNotApplicable(note)
        case .none: break
        }
    }

    public func setSort(_ newSort: CommentSort) {
        guard newSort != sort, !loading else { return }
        sort = newSort
        let g = gen + 1
        gen = g
        comments = []
        expanded = []
        hasMore = false
        loading = true
        statusText = "留言載入中（\(newSort.label)）…"
        loadTask?.cancel()
        loadTask = Task { [weak self] in
            guard let self else { return }
            switch self.platform {
            case .youtube:
                if let token = self.ytSortTokens[newSort],
                   self.ytSession != nil {
                    do {
                        try await self.fetchYouTubePage(
                            token: token, gen: g, append: false)
                    } catch {
                        guard g == self.gen else { return }
                        self.loading = false
                        self.statusText = Self.plainError(error)
                    }
                } else {
                    // 尚無排序 token（首頁未回 header）：重抓
                    // 入口後用初始 token，排序以官方回應為準
                    self.statusText =
                        "排序切換需先載入留言清單，請稍候再試；"
                        + "目前顯示熱門。"
                    self.sort = .hot
                    self.loading = false
                }
            case .bilibili:
                self.biliNext = nil
                self.biliOffset = nil
                await self.fetchBiliPage(gen: g, append: false)
            default:
                self.loading = false
            }
        }
    }

    public func loadMore() {
        guard hasMore, !loading, !loadingMore else { return }
        loadingMore = true
        let g = gen
        loadTask = Task { [weak self] in
            guard let self else { return }
            switch self.platform {
            case .youtube:
                if let token = self.ytNextToken {
                    do {
                        try await self.fetchYouTubePage(
                            token: token, gen: g, append: true)
                    } catch {
                        guard g == self.gen else { return }
                        self.statusText = Self.plainError(error)
                    }
                }
            case .bilibili:
                await self.fetchBiliPage(gen: g, append: true)
            default:
                break
            }
            if g == self.gen { self.loadingMore = false }
        }
    }

    private func fetchYouTubePage(token: String, gen g: Int,
                                  append: Bool) async throws {
        guard let yt = ytSession else { return }
        let resp = try await CommentsService.shared
            .youtubeNext(token: token, session: yt)
        guard g == gen else { return }
        let page = CommentsCore.parseYouTubeComments(resp)
        if !page.sortTokens.isEmpty {
            ytSortTokens = page.sortTokens
        }
        ytNextToken = page.nextToken
        hasMore = page.nextToken != nil
        if !page.totalText.isEmpty { totalText = page.totalText }
        let fresh = dedupe(page.comments, append: append)
        if append { comments.append(contentsOf: fresh) }
        else { comments = fresh }
        loading = false
        updateStatusAfterLoad()
        await translateComments(fresh, gen: g)
    }

    private func fetchBiliPage(gen g: Int, append: Bool) async {
        guard case .bilibili(let aid) = platform else { return }
        do {
            let page = try await CommentsService.shared
                .bilibiliComments(
                    aid: aid, sort: sort,
                    next: append ? (biliNext ?? 0) : 0,
                    offset: append ? biliOffset : nil)
            guard g == gen else { return }
            biliNext = page.biliNext
            biliOffset = page.biliOffset
            hasMore = !page.biliIsEnd
                && (page.biliNext != nil || page.biliOffset != nil)
                && !page.comments.isEmpty
            if !page.totalText.isEmpty {
                totalText = page.totalText
            }
            let fresh = dedupe(page.comments, append: append)
            if append { comments.append(contentsOf: fresh) }
            else { comments = fresh }
            loading = false
            if comments.isEmpty {
                statusText = page.disabled
                    ? "沒有留言或留言區已關閉。"
                    : CommentsCore.emptyReason(
                        platform: "Bilibili",
                        totalCount: page.biliAllCount)
            } else {
                updateStatusAfterLoad()
            }
            await translateComments(fresh, gen: g)
        } catch {
            guard g == gen else { return }
            loading = false
            statusText = Self.plainError(error)
        }
    }

    private func dedupe(_ list: [VideoComment],
                        append: Bool) -> [VideoComment] {
        var seen = append
            ? Set(comments.map { $0.id }) : Set<String>()
        return CommentsCore.dedupeComments(list, seen: &seen)
    }

    private func updateStatusAfterLoad() {
        if comments.isEmpty {
            statusText = CommentsCore.emptyReason(
                platform: "留言", totalCount: 0)
                + "播放與字幕不受影響。"
            return
        }
        var note = "已載入 \(comments.count) 則留言"
            + (totalText.isEmpty ? "" : "（\(totalText)）")
            + "・\(sort.label)排序"
        if !settings.hasBackend {
            note += "。未設定翻譯後端：只顯示原文"
                + "（簡體自動轉繁體）；到「設定」啟用翻譯後"
                + "重新載入即可翻譯。"
        }
        statusText = note
    }

    // 回覆串展開／收合；首次展開才抓（YT token／B站 root）。
    public func toggleReplies(_ comment: VideoComment) {
        if expanded.contains(comment.id) {
            expanded.remove(comment.id)
            return
        }
        expanded.insert(comment.id)
        guard let idx = comments.firstIndex(
            where: { $0.id == comment.id }) else { return }
        let current = comments[idx]
        if current.repliesExhausted { return }
        if current.replies.isEmpty
            || current.replyToken != nil
            || (current.rootId > 0
                && current.replies.count < current.replyCount) {
            loadReplies(id: comment.id)
        }
    }

    public func loadMoreReplies(_ comment: VideoComment) {
        loadReplies(id: comment.id)
    }

    private func loadReplies(id: String) {
        guard !replyLoading.contains(id),
              let idx = comments.firstIndex(
                where: { $0.id == id }) else { return }
        replyLoading.insert(id)
        let g = gen
        let snapshot = comments[idx]
        Task { [weak self] in
            guard let self else { return }
            defer {
                if g == self.gen {
                    self.replyLoading.remove(id)
                }
            }
            do {
                var fresh: [VideoComment] = []
                var exhausted = true
                var nextToken: String?
                switch self.platform {
                case .youtube:
                    guard let yt = self.ytSession,
                          let token = snapshot.repliesNextToken
                            ?? snapshot.replyToken else {
                        throw TranslationError.network(
                            "此留言回覆串沒有可用的載入入口"
                            + "（官方未回 token）；原文留言"
                            + "仍可看，或到官方頁面展開。")
                    }
                    let resp = try await CommentsService.shared
                        .youtubeNext(token: token, session: yt)
                    let parsed = CommentsCore
                        .parseYouTubeReplies(resp)
                    fresh = parsed.comments
                    nextToken = parsed.nextToken
                    exhausted = nextToken == nil
                case .bilibili(let aid):
                    guard snapshot.rootId > 0 else { return }
                    let parsed = try await CommentsService.shared
                        .bilibiliReplies(
                            aid: aid, root: snapshot.rootId,
                            page: snapshot.repliesNextPage)
                    fresh = parsed.comments
                    exhausted = parsed.exhausted
                default:
                    return
                }
                guard g == self.gen,
                      let i = self.comments.firstIndex(
                        where: { $0.id == id }) else { return }
                // B站預覽回覆與正式回覆可能重疊：以 id 去重，
                // 首次正式載入取代預覽順序。
                if snapshot.repliesNextPage == 1
                    && snapshot.repliesNextToken == nil
                    && !fresh.isEmpty {
                    self.comments[i].replies = fresh
                } else {
                    let existing = Set(
                        self.comments[i].replies.map { $0.id })
                    self.comments[i].replies.append(
                        contentsOf: fresh.filter {
                            !existing.contains($0.id)
                        })
                }
                self.comments[i].repliesNextToken = nextToken
                self.comments[i].repliesNextPage += 1
                self.comments[i].repliesExhausted = exhausted
                if self.comments[i].replyCount
                    < self.comments[i].replies.count {
                    self.comments[i].replyCount =
                        self.comments[i].replies.count
                }
                await self.translateComments(
                    self.comments[i].replies, gen: g)
            } catch {
                guard g == self.gen else { return }
                self.statusText = Self.plainError(error)
            }
        }
    }

    // 批次翻譯：去重＋快取；繁中不重翻、簡體本地轉繁；
    // 無後端只做簡轉繁並在狀態明示（見 updateStatusAfterLoad）。
    private func translateComments(_ list: [VideoComment],
                                   gen g: Int) async {
        translating = true
        defer { if g == gen { translating = false } }
        var all: [VideoComment] = []
        for c in list {
            all.append(c)
            all.append(contentsOf: c.replies)
        }
        var toTranslate: [String] = []
        for c in all {
            switch CommentsCore.decision(
                text: c.text, targetLang: settings.targetLang) {
            case .originalOnly:
                break
            case .convertSimplified(let converted):
                translations[c.id] = converted
            case .translate:
                if let cached = translationCache[c.text] {
                    translations[c.id] = cached
                } else {
                    toTranslate.append(c.text)
                }
            }
        }
        guard settings.hasBackend else { return }
        let unique = CommentsCore.uniqueTexts(toTranslate)
        guard !unique.isEmpty else { return }
        let service = TranslationService(settings: settings)
        var failed = false
        for chunkStart in stride(from: 0, to: unique.count,
                                 by: 10) {
            guard g == gen else { return }
            let chunk = Array(unique[chunkStart
                ..< min(chunkStart + 10, unique.count)])
            let results = await service.translateBatch(
                chunk, targetLang: settings.targetLang)
            for (text, out) in zip(chunk, results) {
                if out != text
                    && !out.trimmingCharacters(
                        in: .whitespacesAndNewlines).isEmpty {
                    if translationCache.count > 800 {
                        translationCache.removeAll()
                    }
                    translationCache[text] = out
                } else {
                    failed = true
                }
            }
        }
        guard g == gen else { return }
        for c in all {
            if let cached = translationCache[c.text] {
                translations[c.id] = cached
            }
        }
        if failed {
            statusText += "（部分留言翻譯未回傳譯文，已顯示"
                + "原文；可稍後重新載入）"
        }
    }

    static func plainError(_ error: Error) -> String {
        (error as? LocalizedError)?.errorDescription
            ?? error.localizedDescription
    }
}
