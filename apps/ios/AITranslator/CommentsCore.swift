import Foundation

// 愛翻譯 iOS v0.4.5 — 影片留言核心邏輯（純 Foundation，可單元
// 測試；macOS 版直接複製本檔鏡像，差異只在介面與播放器）。
// YouTube：自寫最小 Innertube 留言解析（/next 的留言區入口
// continuation、commentThreadRenderer／commentRenderer、
// continuationItemRenderer 載入更多、回覆 continuation），
// 不引入 NewPipeExtractor 或任何 GPL 程式碼。
// Bilibili：公開評論介面 x/v2/reply（oid=aid、sort 熱門/最新、
// pn 分頁）與 x/v2/reply/reply（root 回覆串）回應解析。
// 邊界：只讀公開留言，不讀不送 Cookie、不登入、不繞留言關閉／
// 會員／地區限制；留言關閉／無留言如實明示，不假造留言。

public enum CommentSort: String, CaseIterable {
    case top = "熱門"
    case newest = "最新"
    // Bilibili x/v2/reply sort：2=熱門、0=最新（時間）
    public var biliSortValue: Int { self == .top ? 2 : 0 }
}

public struct VideoComment: Identifiable, Equatable {
    public var id: String = ""
    public var author: String = ""
    public var text: String = ""
    public var likeText: String = ""     // 顯示用（如「1.2萬」）
    public var timeText: String = ""     // 相對時間或日期文字
    public var pinned: Bool = false
    public var replyCount: Int = 0
    // 回覆串入口：YouTube 為 continuation token，
    // Bilibili 為 root rpid（字串形式）
    public var replyToken: String?
    public init() {}
}

public struct CommentPage: Equatable {
    public var comments: [VideoComment] = []
    public var nextToken: String?        // 載入更多（YT token／B站頁碼）
    public var totalText: String = ""    // 如「共 1,234 則留言」
    public var disabled: Bool = false    // 留言已關閉
    public var message: String = ""      // 關閉／無留言的白話說明
    public init() {}
}

// YouTube 留言區入口（/next 回應）：預設（熱門）continuation
// 與排序選單各選項 token（有給才切得過去，不假裝支援）。
public struct YtCommentsEntry: Equatable {
    public var defaultToken: String?
    public var topToken: String?
    public var newestToken: String?
    public var disabled: Bool = false
    public init() {}
    public func token(for sort: CommentSort) -> String? {
        switch sort {
        case .top: return topToken ?? defaultToken
        case .newest: return newestToken
        }
    }
}

public enum CommentsCore {

    static func dict(_ v: Any?) -> [String: Any]? { v as? [String: Any] }
    static func arr(_ v: Any?) -> [Any]? { v as? [Any] }
    static func str(_ v: Any?) -> String { (v as? String) ?? "" }
    static func int(_ v: Any?) -> Int64 {
        if let n = v as? NSNumber { return n.int64Value }
        if let s = v as? String { return Int64(s) ?? 0 }
        return 0
    }

    // simpleText 或 runs[] 串接
    static func textOf(_ v: Any?) -> String {
        guard let d = dict(v) else { return str(v) }
        if let s = d["simpleText"] as? String { return s }
        if let runs = arr(d["runs"]) {
            return runs.map { str(dict($0)?["text"]) }.joined()
        }
        return ""
    }

    // ---------- YouTube Innertube 留言 ----------

    // 從 /next 回應找留言區：itemSectionRenderer
    // （sectionIdentifier=comment-item-section）的
    // continuationItemRenderer token＋commentsHeaderRenderer
    // 排序選單 token；留言關閉時找關閉訊息文字。
    public static func ytCommentsEntry(
        _ nextResponse: [String: Any]?) -> YtCommentsEntry {
        var entry = YtCommentsEntry()
        guard let root = nextResponse else { return entry }
        walk(root) { d in
            if let section = dict(d["itemSectionRenderer"]),
               str(section["sectionIdentifier"])
                   == "comment-item-section",
               entry.defaultToken == nil {
                entry.defaultToken = firstContinuationToken(section)
            }
            if let header = dict(d["commentsHeaderRenderer"]) {
                collectSortTokens(header, &entry)
            }
            if !entry.disabled, isYtCommentsDisabledText(d) {
                entry.disabled = true
            }
        }
        if entry.defaultToken == nil && !entry.disabled {
            // 部分版面留言區沒有 sectionIdentifier：退而找
            // commentsEntryPointHeaderRenderer 附近的 token 不可靠，
            // 改找 targetId 含 comments 的 continuation。
            walk(root) { d in
                guard entry.defaultToken == nil,
                      let cir = dict(d["continuationItemRenderer"]),
                      let ep = dict(cir["continuationEndpoint"]),
                      str(ep["targetId"]).contains("comment")
                else { return }
                entry.defaultToken = continuationToken(ep)
            }
        }
        return entry
    }

    private static func isYtCommentsDisabledText(
        _ d: [String: Any]) -> Bool {
        // messageRenderer／backgroundPromoRenderer 的文字
        for key in ["messageRenderer", "backgroundPromoRenderer"] {
            guard let r = dict(d[key]) else { continue }
            let text = textOf(r["text"]) + textOf(r["title"])
                + textOf(r["subtitle"])
            if text.contains("留言功能已關閉")
                || text.contains("留言已關閉")
                || text.contains("Comments are turned off")
                || text.contains("comments are turned off") {
                return true
            }
        }
        return false
    }

    private static func collectSortTokens(
        _ header: [String: Any], _ entry: inout YtCommentsEntry) {
        walk(header) { d in
            guard let item = dict(d["sortFilterSubMenuRenderer"])
                    ?? (d["title"] != nil && d["serviceEndpoint"] != nil
                        ? d : nil),
                  let ep = dict(item["serviceEndpoint"]),
                  let token = continuationToken(ep)
            else { return }
            let title = textOf(item["title"])
            if title.contains("熱門") || title.contains("Top") {
                if entry.topToken == nil { entry.topToken = token }
            } else if title.contains("最新") || title.contains("Newest") {
                if entry.newestToken == nil { entry.newestToken = token }
            }
        }
    }

    static func continuationToken(
        _ endpoint: [String: Any]) -> String? {
        if let cmd = dict(endpoint["continuationCommand"]) {
            let t = str(cmd["token"])
            if !t.isEmpty { return t }
        }
        return nil
    }

    private static func firstContinuationToken(
        _ subtree: Any) -> String? {
        var found: String?
        walk(subtree) { d in
            guard found == nil,
                  let cir = dict(d["continuationItemRenderer"]),
                  let ep = dict(cir["continuationEndpoint"])
            else { return }
            found = continuationToken(ep)
        }
        return found
    }

    // 解析一頁留言（/next continuation 回應）：主留言串＋
    // 下一頁 token＋總數。回覆串內的 continuation 不當下一頁。
    public static func parseYtComments(
        _ response: [String: Any]?) -> CommentPage {
        var page = CommentPage()
        guard let root = response else { return page }
        var seen = Set<String>()
        // v0.4.9 新格式：frameworkUpdates 的 commentEntityPayload
        // （舊版只解析 commentRenderer，新格式留言全空白）
        for c in entityComments(root) where seen.insert(c.id).inserted {
            page.comments.append(c)
        }
        collectYtComments(root, inReplies: false,
                          page: &page, seen: &seen)
        if page.comments.isEmpty {
            page.message = "這支影片目前沒有可讀的公開留言"
                + "（可能留言已關閉、尚無留言，或需登入才看得到；"
                + "App 不讀 Cookie、不繞限制）。播放與字幕不受影響。"
        }
        return page
    }

    // 解析回覆串一頁（commentRenderer 列表＋下一頁 token）
    public static func parseYtReplies(
        _ response: [String: Any]?) -> CommentPage {
        parseYtComments(response)
    }

    private static func collectYtComments(
        _ node: Any, inReplies: Bool,
        page: inout CommentPage, seen: inout Set<String>) {
        if let d = node as? [String: Any] {
            if let header = dict(d["commentsHeaderRenderer"]),
               page.totalText.isEmpty {
                let count = textOf(header["countText"])
                if !count.isEmpty { page.totalText = count }
            }
            if let thread = dict(d["commentThreadRenderer"]) {
                if let comment = parseYtCommentRenderer(
                    dict(dict(thread["comment"])?["commentRenderer"])) {
                    var c = comment
                    if let replies = dict(thread["replies"]) {
                        c.replyToken = firstContinuationToken(replies)
                    }
                    if seen.insert(c.id).inserted {
                        page.comments.append(c)
                    }
                }
                // 主留言串的 replies 子樹不展開（按展開才載入），
                // 避免把回覆混進主列表；其餘欄位繼續走。
                for (k, v) in thread where k != "replies" && k != "comment" {
                    collectYtComments(v, inReplies: inReplies,
                                      page: &page, seen: &seen)
                }
                return
            }
            if let renderer = dict(d["commentRenderer"]),
               let comment = parseYtCommentRenderer(renderer) {
                if seen.insert(comment.id).inserted {
                    page.comments.append(comment)
                }
                return
            }
            if let cir = dict(d["continuationItemRenderer"]),
               !inReplies, page.nextToken == nil,
               let ep = dict(cir["continuationEndpoint"]) {
                page.nextToken = continuationToken(ep)
            }
            for (k, v) in d {
                collectYtComments(
                    v, inReplies: inReplies || k == "replies",
                    page: &page, seen: &seen)
            }
        } else if let a = node as? [Any] {
            for v in a {
                collectYtComments(v, inReplies: inReplies,
                                  page: &page, seen: &seen)
            }
        }
    }

    // 新格式 entity payload 解析（鏡像 macOS entityMap）
    static func entityComments(
        _ root: [String: Any]) -> [VideoComment] {
        var out: [VideoComment] = []
        guard let fw = dict(root["frameworkUpdates"]),
              let batch = dict(fw["entityBatchUpdate"]),
              let mutations = arr(batch["mutations"]) else { return out }
        for m in mutations {
            guard let md = dict(m),
                  let payload = dict(md["payload"]),
                  let ep = dict(payload["commentEntityPayload"])
            else { continue }
            let props = dict(ep["properties"]) ?? [:]
            let author = dict(ep["author"]) ?? [:]
            let toolbar = dict(ep["toolbar"]) ?? [:]
            var c = VideoComment()
            c.id = str(props["commentId"])
            if c.id.isEmpty { c.id = str(ep["key"]) }
            c.author = str(author["displayName"])
            if let content = dict(props["content"]) {
                c.text = str(content["content"])
                    .trimmingCharacters(in: .whitespacesAndNewlines)
            }
            c.timeText = str(props["publishedTime"])
            c.likeText = str(toolbar["likeCountNotliked"])
            c.replyCount = Int(str(toolbar["replyCount"])
                .replacingOccurrences(of: ",", with: "")) ?? 0
            c.pinned = (props["isPinned"] as? Bool) ?? false
            if c.id.isEmpty { c.id = c.author + "|" + c.text }
            if !c.text.isEmpty || !c.author.isEmpty { out.append(c) }
        }
        return out
    }

    static func parseYtCommentRenderer(
        _ r: [String: Any]?) -> VideoComment? {
        guard let r = r else { return nil }
        var c = VideoComment()
        c.id = str(r["commentId"])
        c.author = textOf(r["authorText"])
        c.text = textOf(r["contentText"])
            .trimmingCharacters(in: .whitespacesAndNewlines)
        c.timeText = textOf(r["publishedTimeText"])
        c.likeText = textOf(r["voteCount"])
        c.replyCount = Int(int(r["replyCount"]))
        // 置頂：pinnedCommentBadgeRenderer（位置依版面不一，
        // 在留言子樹內找）或徽章文字含「置頂/Pinned」
        var pinned = false
        walk(r) { d in
            if d["pinnedCommentBadgeRenderer"] != nil { pinned = true }
        }
        c.pinned = pinned
        if c.id.isEmpty { c.id = c.author + "|" + c.text }
        return c.text.isEmpty && c.author.isEmpty ? nil : c
    }

    // ---------- Bilibili 公開評論 ----------

    // x/v2/reply 回應：data.replies[]＋置頂
    // （data.upper.top 或 data.top_replies）＋data.page.count。
    // code/message 由呼叫端先判（關閉／風控），這裡只解析內容；
    // replies 為 null 且 count=0 視為無留言。
    public static func parseBiliComments(
        _ root: [String: Any]?, page requestedPage: Int) -> CommentPage {
        var page = CommentPage()
        guard let data = dict(root?["data"]) else {
            page.message = "Bilibili 留言回應格式不符，暫時讀不到留言；"
                + "播放與字幕不受影響，稍後再試。"
            return page
        }
        let pageInfo = dict(data["page"])
        let count = int(pageInfo?["count"])
        let size = max(1, int(pageInfo?["size"]))
        if count > 0 {
            page.totalText = "共 \(count) 則留言"
        }
        var seen = Set<String>()
        // 置頂先放最前並標記
        var pinnedList: [VideoComment] = []
        if let top = dict(dict(data["upper"])?["top"]),
           var c = parseBiliReply(top) {
            c.pinned = true
            pinnedList.append(c)
        }
        for raw in arr(data["top_replies"]) ?? [] {
            if var c = parseBiliReply(dict(raw)) {
                c.pinned = true
                pinnedList.append(c)
            }
        }
        for c in pinnedList where seen.insert(c.id).inserted {
            page.comments.append(c)
        }
        for raw in arr(data["replies"]) ?? [] {
            if let c = parseBiliReply(dict(raw)),
               seen.insert(c.id).inserted {
                page.comments.append(c)
            }
        }
        // 還有下一頁：已載入主留言數 < 總數（置頂不計）
        let mainCount = page.comments.filter { !$0.pinned }.count
        if count > 0, Int64(requestedPage) * size < count,
           mainCount > 0 {
            page.nextToken = String(requestedPage + 1)
        }
        if page.comments.isEmpty {
            page.message = "這支影片目前沒有公開留言"
                + "（可能尚無留言或留言已關閉；App 不讀 Cookie、"
                + "不繞限制）。播放與字幕不受影響。"
        }
        return page
    }

    // x/v2/reply/reply 回應（回覆串分頁，結構同上但無置頂）
    public static func parseBiliReplies(
        _ root: [String: Any]?, page requestedPage: Int) -> CommentPage {
        parseBiliComments(root, page: requestedPage)
    }

    static func parseBiliReply(_ r: [String: Any]?) -> VideoComment? {
        guard let r = r else { return nil }
        var c = VideoComment()
        let rpid = int(r["rpid"])
        c.id = rpid > 0 ? "bili-\(rpid)" : ""
        c.author = str(dict(r["member"])?["uname"])
        c.text = str(dict(r["content"])?["message"])
            .trimmingCharacters(in: .whitespacesAndNewlines)
        let like = int(r["like"])
        c.likeText = like > 0 ? BilibiliCore.formatCount(like) : ""
        c.timeText = formatBiliTime(int(r["ctime"]))
        c.replyCount = Int(int(r["rcount"]))
        if rpid > 0 && c.replyCount > 0 {
            c.replyToken = String(rpid)
        }
        if c.id.isEmpty { c.id = c.author + "|" + c.text }
        return c.text.isEmpty && c.author.isEmpty ? nil : c
    }

    public static func formatBiliTime(_ epoch: Int64) -> String {
        guard epoch > 0 else { return "" }
        let f = DateFormatter()
        f.locale = Locale(identifier: "zh_TW")
        f.dateFormat = "yyyy-MM-dd HH:mm"
        return f.string(from: Date(timeIntervalSince1970: TimeInterval(epoch)))
    }

    // Bilibili 留言介面錯誤白話（412 風控退路與搜尋不同：
    // 留言讀不到不影響播放，不叫使用者去搜尋頁）
    public static func biliCommentError(
        httpCode: Int, apiCode: Int?, message: String) -> String {
        if httpCode == 412 || apiCode == -412 || apiCode == -352 {
            return "Bilibili 風控暫時擋下留言請求（HTTP \(httpCode)）。"
                + "這不代表沒有留言；App 不偽造指紋、不繞風控。"
                + "播放與字幕不受影響，稍等再按重新整理，"
                + "或到官方頁面看留言。"
        }
        if message.contains("關閉") || message.contains("关闭")
            || apiCode == 12002 {
            return "這支影片的留言已關閉，讀不到留言；"
                + "播放與字幕不受影響。"
        }
        if apiCode == -404 || apiCode == -400 {
            return "Bilibili 回報找不到這支影片的留言（code \(apiCode ?? 0)），"
                + "影片可能已刪除或留言不公開；播放不受影響。"
        }
        return BilibiliCore.classifyError(
            httpCode: httpCode, apiCode: apiCode, message: message)
    }

    // ---------- 留言翻譯計畫（批次快取去重） ----------

    public enum TranslationAction: Equatable {
        case skip            // 已是目標語言／純表情連結，不送翻譯
        case convertSimplified  // 簡體→繁體本地轉換，不送後端
        case translate       // 送目前翻譯引擎
    }

    // 對一頁留言文字做去重計畫：回傳唯一文字→動作。
    // 繁中留言不重翻；簡體只本地簡轉繁；其餘送引擎批次翻譯。
    public static func translationPlan(
        texts: [String], targetLang: String)
        -> [String: TranslationAction] {
        var plan: [String: TranslationAction] = [:]
        for text in texts where plan[text] == nil {
            let trimmed = text.trimmingCharacters(
                in: .whitespacesAndNewlines)
            if trimmed.isEmpty || LiveChatCore.isSkippable(trimmed) {
                plan[text] = .skip
                continue
            }
            let lang = LiveChatCore.detectLang(trimmed)
            if targetLang == "zh-TW" && lang == "zh-CN" {
                plan[text] = .convertSimplified
            } else if LiveChatCore.isTargetLang(lang, targetLang) {
                plan[text] = .skip
            } else {
                plan[text] = .translate
            }
        }
        return plan
    }

    // ---------- 遞迴走訪 ----------

    static func walk(_ node: Any, _ visit: ([String: Any]) -> Void) {
        if let d = node as? [String: Any] {
            visit(d)
            for v in d.values { walk(v, visit) }
        } else if let a = node as? [Any] {
            for v in a { walk(v, visit) }
        }
    }
}
