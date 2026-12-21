import Foundation
import Combine

// 愛翻譯 iOS v0.4.5 — 影片留言讀取＋翻譯（YouTube／Bilibili）。
// YouTube：自寫最小 Innertube（/next 留言區 continuation），
// 不碰 GPL；Bilibili：公開評論介面（oid=aid），412 白話退路。
// 翻譯走目前引擎批次快取去重（CommentsCore.translationPlan）：
// 繁中不重翻、簡體本地簡轉繁、無後端只顯示原文並明示。
// 留言區不擋播放：載入失敗只顯示留言區訊息，不影響播放字幕。
// 不讀不送 Cookie（YouTube 沿用聊天公開入口 headers，
// Bilibili 走 ephemeral session）；留言關閉／無留言如實明示。
// Twitch 明示不適用（直播聊天走聊天面板）。

@MainActor
public final class CommentsViewModel: ObservableObject {
    public enum Source: Equatable {
        case none
        case youtube(videoId: String)
        case bilibili(aid: Int64, bvid: String?)
        case twitch
        case bilibiliUnsupported(String)  // 直播／番劇
    }

    @Published public private(set) var comments: [VideoComment] = []
    @Published public private(set) var repliesById:
        [String: [VideoComment]] = [:]
    @Published public private(set) var expandedReplies: Set<String> = []
    @Published public private(set) var translated: [String: String] = [:]
    @Published public var showTranslation: Bool = true
    @Published public var sort: CommentSort = .top
    @Published public private(set) var status: String =
        "載入影片後可讀公開留言（YouTube／Bilibili）並翻譯。"
    @Published public private(set) var totalText: String = ""
    @Published public private(set) var loading: Bool = false
    @Published public private(set) var hasMore: Bool = false
    @Published public private(set) var source: Source = .none

    private var settings: SettingsStore?
    private var nextToken: String?
    private var replyNextToken: [String: String] = [:]
    private var ytKey: String = ""
    private var ytVersion: String = "2.20240101.00.00"
    private var ytEntry: YtCommentsEntry?
    private var generation = 0
    private var loadTask: Task<Void, Never>?

    public init() {}

    public func configure(settings: SettingsStore) {
        self.settings = settings
    }

    public var isApplicable: Bool {
        switch source {
        case .youtube, .bilibili: return true
        default: return false
        }
    }

    // 換影片時呼叫：重置並自動載入第一頁（不擋播放，
    // 失敗只寫 status）。同一支影片重複呼叫不重載。
    public func setSource(_ newSource: Source) {
        if newSource == source { return }
        source = newSource
        generation += 1
        loadTask?.cancel()
        comments = []
        repliesById = [:]
        expandedReplies = []
        replyNextToken = [:]
        nextToken = nil
        hasMore = false
        totalText = ""
        ytEntry = nil
        sort = .top
        switch newSource {
        case .none:
            status = "載入影片後可讀公開留言（YouTube／Bilibili）並翻譯。"
        case .twitch:
            status = "Twitch 不適用影片留言：直播聊天請看上方聊天面板"
                + "（已含翻譯）；Twitch VOD 留言本版未接。"
        case .bilibiliUnsupported(let what):
            status = "Bilibili \(what)不適用影片留言區："
                + "直播請看彈幕／聊天，番劇留言介面型別不同本版未接；"
                + "一般影片（BV／av）可讀留言。播放不受影響。"
        case .youtube, .bilibili:
            status = "留言載入中…"
            loadFirstPage()
        }
    }

    public func reload() {
        guard isApplicable else { return }
        generation += 1
        comments = []
        repliesById = [:]
        expandedReplies = []
        replyNextToken = [:]
        nextToken = nil
        hasMore = false
        if case .youtube = source { ytEntry = nil }
        status = "留言重新載入中…"
        loadFirstPage()
    }

    public func changeSort(_ newSort: CommentSort) {
        guard newSort != sort, isApplicable else { return }
        sort = newSort
        generation += 1
        comments = []
        repliesById = [:]
        expandedReplies = []
        replyNextToken = [:]
        nextToken = nil
        hasMore = false
        status = "以「\(newSort.rawValue)」排序載入留言中…"
        loadFirstPage()
    }

    public func loadMore() {
        guard isApplicable, !loading, let token = nextToken else { return }
        let gen = generation
        loading = true
        loadTask = Task {
            defer { if gen == generation { loading = false } }
            do {
                let page = try await fetchPage(token: token)
                guard gen == generation, !Task.isCancelled else { return }
                appendPage(page)
                await translateComments(page.comments, gen: gen)
            } catch {
                guard gen == generation, !Task.isCancelled else { return }
                status = "載入更多留言失敗：\(plainMessage(error))"
                    + "已載入的留言與播放不受影響，可再按一次。"
            }
        }
    }

    public func toggleReplies(_ comment: VideoComment) {
        if expandedReplies.contains(comment.id) {
            expandedReplies.remove(comment.id)
            return
        }
        expandedReplies.insert(comment.id)
        if repliesById[comment.id] != nil { return }
        guard let token = comment.replyToken else {
            repliesById[comment.id] = []
            return
        }
        let gen = generation
        Task {
            do {
                let page = try await fetchReplies(token: token, page: 1)
                guard gen == generation, !Task.isCancelled else { return }
                repliesById[comment.id] = page.comments
                if let next = page.nextToken {
                    replyNextToken[comment.id] = next
                }
                await translateComments(page.comments, gen: gen)
            } catch {
                guard gen == generation, !Task.isCancelled else { return }
                repliesById[comment.id] = []
                status = "回覆串載入失敗：\(plainMessage(error))"
                    + "主留言與播放不受影響。"
            }
        }
    }

    public func loadMoreReplies(_ comment: VideoComment) {
        guard let token = replyNextToken[comment.id] else { return }
        let gen = generation
        let pageNum = Int(token) ?? 2
        Task {
            do {
                let page = try await fetchReplies(
                    token: comment.replyToken ?? token, page: pageNum,
                    continuation: token)
                guard gen == generation, !Task.isCancelled else { return }
                var existing = repliesById[comment.id] ?? []
                let seen = Set(existing.map { $0.id })
                existing.append(contentsOf:
                    page.comments.filter { !seen.contains($0.id) })
                repliesById[comment.id] = existing
                replyNextToken[comment.id] = page.nextToken
                await translateComments(page.comments, gen: gen)
            } catch {
                guard gen == generation, !Task.isCancelled else { return }
                status = "載入更多回覆失敗：\(plainMessage(error))"
            }
        }
    }

    public func hasMoreReplies(_ comment: VideoComment) -> Bool {
        replyNextToken[comment.id] != nil
    }

    // ---------- 內部 ----------

    private func loadFirstPage() {
        let gen = generation
        loading = true
        loadTask = Task {
            defer { if gen == generation { loading = false } }
            do {
                let page: CommentPage
                switch source {
                case .youtube(let videoId):
                    page = try await fetchYouTubeFirst(videoId: videoId)
                case .bilibili(let aid, let bvid):
                    page = try await BilibiliService.shared.comments(
                        aid: aid, bvid: bvid, sort: sort, page: 1)
                default:
                    return
                }
                guard gen == generation, !Task.isCancelled else { return }
                appendPage(page, first: true)
                await translateComments(page.comments, gen: gen)
            } catch {
                guard gen == generation, !Task.isCancelled else { return }
                comments = []
                hasMore = false
                status = "留言載入失敗：\(plainMessage(error))"
                    + "播放與字幕不受影響，可按重新整理再試。"
            }
        }
    }

    private func appendPage(_ page: CommentPage, first: Bool = false) {
        let seen = Set(comments.map { $0.id })
        comments.append(contentsOf:
            page.comments.filter { !seen.contains($0.id) })
        nextToken = page.nextToken
        hasMore = page.nextToken != nil
        if !page.totalText.isEmpty { totalText = page.totalText }
        if first && comments.isEmpty {
            status = page.message.isEmpty
                ? "這支影片目前沒有可讀的公開留言。播放與字幕不受影響。"
                : page.message
        } else {
            status = "已載入 \(comments.count) 則留言"
                + (totalText.isEmpty ? "" : "（\(totalText)）")
                + (hasMore ? "，可載入更多。" : "。")
        }
    }

    private func fetchPage(token: String) async throws -> CommentPage {
        switch source {
        case .youtube:
            return try await ytNextPage(token: token)
        case .bilibili(let aid, let bvid):
            return try await BilibiliService.shared.comments(
                aid: aid, bvid: bvid, sort: sort,
                page: Int(token) ?? 2)
        default:
            return CommentPage()
        }
    }

    private func fetchReplies(token: String, page: Int,
                              continuation: String? = nil)
        async throws -> CommentPage {
        switch source {
        case .youtube:
            // 回覆下一頁用 continuation token 本身
            return try await ytNextPage(token: continuation ?? token)
        case .bilibili(let aid, let bvid):
            return try await BilibiliService.shared.commentReplies(
                aid: aid, bvid: bvid, root: Int64(token) ?? 0,
                page: page)
        default:
            return CommentPage()
        }
    }

    // ---------- YouTube Innertube ----------

    private func fetchYouTubeFirst(
        videoId: String) async throws -> CommentPage {
        if ytEntry == nil {
            ytEntry = try await ytFetchEntry(videoId: videoId)
        }
        guard let entry = ytEntry else { return CommentPage() }
        if entry.disabled {
            var page = CommentPage()
            page.disabled = true
            page.message = "這支影片的留言已關閉，讀不到留言；"
                + "播放與字幕不受影響。"
            return page
        }
        guard let token = entry.token(for: sort) else {
            var page = CommentPage()
            if sort == .newest {
                page.message = "YouTube 未提供「最新」排序的留言入口"
                    + "（版面可能已變），請切回「熱門」；"
                    + "播放與字幕不受影響。"
            } else {
                page.message = "找不到 YouTube 留言入口"
                    + "（留言可能已關閉、需登入，或版面已變；"
                    + "App 不讀 Cookie、不繞限制）。"
                    + "播放與字幕不受影響。"
            }
            return page
        }
        return try await ytNextPage(token: token)
    }

    private func ytFetchEntry(
        videoId: String) async throws -> YtCommentsEntry {
        // 路徑①：觀看頁取 key／version／ytInitialData 留言入口
        if let watch = try? await ChatHTTP.request(
            "https://www.youtube.com/watch?v=\(videoId)"),
           watch.code == 200,
           let key = LiveChatCore.innertubeApiKey(watch.text) {
            ytKey = key
            ytVersion = LiveChatCore.innertubeClientVersion(watch.text)
                ?? ytVersion
            if let initial = LiveChatCore.extractYtInitialData(watch.text) {
                let entry = CommentsCore.ytCommentsEntry(initial)
                if entry.defaultToken != nil || entry.disabled {
                    return entry
                }
            }
        }
        // 路徑②：首頁抓 key → /next
        let home = try await ChatHTTP.request("https://www.youtube.com/")
        guard let key = LiveChatCore.innertubeApiKey(home.text) else {
            throw TranslationError.network(
                "無法取得 YouTube 公開留言入口（HTTP \(home.code)，"
                + "頁面可能被 consent／機器人檢查擋下）")
        }
        ytKey = key
        ytVersion = LiveChatCore.innertubeClientVersion(home.text)
            ?? ytVersion
        let r = try await ChatHTTP.request(
            "https://www.youtube.com/youtubei/v1/next?key=\(key)",
            method: "POST",
            jsonBody: ["context": ChatHTTP.innertubeContext(ytVersion),
                       "videoId": videoId])
        guard r.code == 200,
              let json = LiveChatCore.parseJSON(Data(r.text.utf8)) else {
            throw TranslationError.network(
                "YouTube 留言入口取得失敗（HTTP \(r.code)）")
        }
        return CommentsCore.ytCommentsEntry(json)
    }

    private func ytNextPage(token: String) async throws -> CommentPage {
        let r = try await ChatHTTP.request(
            "https://www.youtube.com/youtubei/v1/next?key=\(ytKey)",
            method: "POST",
            jsonBody: ["context": ChatHTTP.innertubeContext(ytVersion),
                       "continuation": token])
        if r.code == 429 {
            throw TranslationError.network(
                "YouTube 要求放慢請求（HTTP 429 限流），稍後再試。")
        }
        guard r.code == 200,
              let json = LiveChatCore.parseJSON(Data(r.text.utf8)) else {
            throw TranslationError.network(
                "YouTube 留言載入失敗（HTTP \(r.code)），"
                + "版面或入口可能已變。")
        }
        return CommentsCore.parseYtComments(json)
    }

    // ---------- 翻譯（批次快取去重） ----------

    private func translateComments(
        _ newComments: [VideoComment], gen: Int) async {
        guard let settings = settings, !newComments.isEmpty else { return }
        let target = settings.targetLang
        let texts = newComments.map { $0.text }
            .filter { translated[$0] == nil }
        guard !texts.isEmpty else { return }
        let plan = CommentsCore.translationPlan(
            texts: texts, targetLang: target)
        var toTranslate: [String] = []
        for (text, action) in plan {
            switch action {
            case .skip:
                translated[text] = text
            case .convertSimplified:
                translated[text] = TraditionalChinese.normalize(
                    LiveChatCore.simplifiedToTraditional(text),
                    targetLang: target)
            case .translate:
                toTranslate.append(text)
            }
        }
        guard !toTranslate.isEmpty else { return }
        guard settings.hasBackend else {
            status += " 目前未設定翻譯引擎，留言只顯示原文"
                + "（繁中留言不需翻、簡體已本地轉繁）；"
                + "到「設定」啟用 B站 AI 翻譯或填後端即可翻譯。"
            return
        }
        let service = TranslationService(settings: settings)
        // 分批 10 則，避免單批過長；快取去重已在 plan 完成
        var failures = 0
        for chunkStart in stride(from: 0, to: toTranslate.count, by: 10) {
            if gen != generation || Task.isCancelled { return }
            let chunk = Array(toTranslate[
                chunkStart..<min(chunkStart + 10, toTranslate.count)])
            let results = await service.translateBatch(
                chunk, targetLang: target)
            guard gen == generation else { return }
            for (i, text) in chunk.enumerated() {
                let out = i < results.count ? results[i] : text
                if out == text { failures += 1 }
                translated[text] = out
            }
        }
        if failures > 0 && gen == generation {
            status += " 有 \(failures) 則留言翻譯失敗已保留原文"
                + "（引擎：\(settings.effectiveEngineSummary)）。"
        }
    }

    private func plainMessage(_ error: Error) -> String {
        (error as? LocalizedError)?.errorDescription
            ?? error.localizedDescription
    }
}
