import Foundation
import Compression

// 愛翻譯 iOS v0.4.0 — Bilibili 連線服務（免登入）。
// 自寫最小 WBI 簽名搜尋（影片／直播／番劇，排序／分頁）、b23 短
// 連結轉址解析、影片／番劇／直播公開資訊、官方 CC／AI 字幕軌
// （匿名可取得時才有；需登入時如實回空＋介面明示）。
// 安全邊界：ephemeral session 不存不送 Cookie、不讀 WKWebView
// Cookie、不要求 SESSDATA、不偽造瀏覽器指紋（不產生假 buvid）；
// 412／風控如實 throw 白話訊息＋呼叫端給搜尋頁備援，不假結果。
// 快取：搜尋結果 5 分鐘、WBI 金鑰 30 分鐘；限流：請求間隔至少
// 1.2 秒，避免觸發風控。

@MainActor
public final class BilibiliService {
    public static let shared = BilibiliService()

    private let session: URLSession
    private var mixinCache: (key: String, at: Date)?
    private var searchCache: [String: (at: Date, page: SearchPage,
                                       numPages: Int)] = [:]
    private var lastRequestAt: Date?

    private static let userAgent =
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
        + "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
        + "Mobile/15E148 Safari/604.1"

    public init() {
        let config = URLSessionConfiguration.ephemeral
        config.httpCookieStorage = nil
        config.httpShouldSetCookies = false
        config.httpCookieAcceptPolicy = .never
        config.timeoutIntervalForRequest = 20
        session = URLSession(configuration: config)
    }

    // ---------- 搜尋 ----------
    // 回傳 (page, 總頁數, 來源說明)；page.continuation 為下一頁頁碼。
    public func search(keyword: String, typeIdx: Int, sortIdx: Int,
                       page: Int)
        async throws -> (page: SearchPage, numPages: Int, source: String) {
        let cacheKey = "\(typeIdx)|\(sortIdx)|\(page)|\(keyword)"
        if let hit = searchCache[cacheKey],
           Date().timeIntervalSince(hit.at) < 300 {
            return (hit.page, hit.numPages,
                    "Bilibili 免登入搜尋（快取，5 分鐘內）")
        }

        let mixin = try await wbiMixin()
        var params: [(String, String)] = [
            ("search_type", BilibiliCore.searchType(typeIdx)),
            ("keyword", keyword),
            ("page", String(max(1, page))),
        ]
        if let order = BilibiliCore.searchOrder(typeIdx: typeIdx,
                                                sortIdx: sortIdx) {
            params.append(("order", order))
        }
        let url = BilibiliCore.signedURL(
            base: "https://api.bilibili.com/x/web-interface/wbi/search/type",
            params: params, mixin: mixin,
            wts: Int64(Date().timeIntervalSince1970))
        let root = try await getJSON(url, referer: "https://search.bilibili.com/")
        let parsed = BilibiliCore.parseSearch(root, typeIdx: typeIdx)
        var searchPage = SearchPage()
        searchPage.results = parsed.results
        if page < parsed.numPages {
            searchPage.continuation = String(page + 1)
        }
        searchCache[cacheKey] = (Date(), searchPage, parsed.numPages)
        if searchCache.count > 40 {
            searchCache.removeAll()
            searchCache[cacheKey] = (Date(), searchPage, parsed.numPages)
        }
        let typeName = ["影片", "直播", "番劇"][min(max(typeIdx, 0), 2)]
        var source = "Bilibili 免登入搜尋（\(typeName)，WBI 簽名）"
        if typeIdx != 0 && sortIdx != 0 {
            source += "；直播／番劇官方搜尋不支援排序參數，已用預設排序"
        }
        return (searchPage, parsed.numPages, source)
    }

    // ---------- 短連結 ----------
    // 跟隨 b23.tv 轉址取得最終 URL（不送 Cookie）。
    public func resolveShortLink(_ urlString: String) async throws -> String {
        guard let url = URL(string: urlString) else {
            throw TranslationError.network("短連結格式不正確：\(urlString)")
        }
        try await throttle()
        var req = URLRequest(url: url)
        req.setValue(Self.userAgent, forHTTPHeaderField: "User-Agent")
        do {
            let (_, response) = try await session.data(for: req)
            if let final = response.url?.absoluteString,
               final != urlString {
                return final
            }
            throw TranslationError.network(
                "短連結沒有轉址到影片頁，請確認連結是否正確，"
                + "或在官方 App 複製完整連結再貼。")
        } catch let e as TranslationError {
            throw e
        } catch {
            throw TranslationError.network(
                "短連結解析失敗：\(error.localizedDescription)")
        }
    }

    // ---------- 公開資訊 ----------
    public func videoInfo(bvid: String?, aid: Int64?)
        async throws -> BilibiliCore.BiliVideoInfo {
        let mixin = try await wbiMixin()
        var params: [(String, String)] = []
        if let bvid = bvid { params.append(("bvid", bvid)) }
        else if let aid = aid { params.append(("aid", String(aid))) }
        let url = BilibiliCore.signedURL(
            base: "https://api.bilibili.com/x/web-interface/wbi/view",
            params: params, mixin: mixin,
            wts: Int64(Date().timeIntervalSince1970))
        let root = try await getJSON(
            url, referer: "https://www.bilibili.com/")
        guard let info = BilibiliCore.parseView(root) else {
            throw TranslationError.network(
                "影片資訊解析失敗（格式可能已變），播放器仍可嘗試播放。")
        }
        return info
    }

    // 播放前狀態檢查：view API 的 code／state／pages 先判定，
    // 刪除（-404）／編號錯誤（-400）／地區／登入等回 blocked，
    // 呼叫端不載入官方錯誤頁。風控 412／網路錯誤仍 throw，
    // 呼叫端降級為 unknown（可試嵌入＋明示＋官方頁備援）。
    public func videoPlayback(bvid: String?, aid: Int64?,
                              requestedPage: Int) async throws
        -> (info: BilibiliCore.BiliVideoInfo?,
            verdict: BilibiliCore.PlaybackVerdict) {
        let mixin = try await wbiMixin()
        var params: [(String, String)] = []
        if let bvid = bvid { params.append(("bvid", bvid)) }
        else if let aid = aid { params.append(("aid", String(aid))) }
        let url = BilibiliCore.signedURL(
            base: "https://api.bilibili.com/x/web-interface/wbi/view",
            params: params, mixin: mixin,
            wts: Int64(Date().timeIntervalSince1970))
        let root = try await getJSON(
            url, referer: "https://www.bilibili.com/",
            allowApiError: true)
        let code = (root?["code"] as? NSNumber)?.intValue
        let message = (root?["message"] as? String) ?? ""
        let info = (code == 0) ? BilibiliCore.parseView(root) : nil
        return (info, BilibiliCore.verdict(
            apiCode: code, message: message, info: info,
            requestedPage: requestedPage))
    }

    public func seasonInfo(seasonId: Int64?, episodeId: Int64?)
        async throws -> BilibiliCore.BiliSeasonInfo {
        var url = "https://api.bilibili.com/pgc/view/web/season?"
        if let episodeId = episodeId {
            url += "ep_id=\(episodeId)"
        } else {
            url += "season_id=\(seasonId ?? 0)"
        }
        let root = try await getJSON(
            url, referer: "https://www.bilibili.com/bangumi/")
        guard let info = BilibiliCore.parseSeason(root) else {
            throw TranslationError.network(
                "番劇資訊解析失敗（格式可能已變，或此番劇需登入／地區限制）。")
        }
        return info
    }

    public func liveInfo(roomId: Int64)
        async throws -> BilibiliCore.BiliLiveInfo {
        let url = "https://api.live.bilibili.com/room/v1/Room/get_info"
            + "?room_id=\(roomId)"
        let root = try await getJSON(
            url, referer: "https://live.bilibili.com/\(roomId)")
        guard let info = BilibiliCore.parseLiveInfo(root) else {
            throw TranslationError.network(
                "直播房間資訊解析失敗（房間可能不存在）。")
        }
        return info
    }

    // ---------- 直播彈幕資訊（唯讀） ----------
    // getDanmuInfo 匿名可取得 token 與 host（2026-12-21 沙盒實測
    // code 0）；接不到時呼叫端照實降級，不假裝有彈幕。
    public func danmuInfo(roomId: Int64)
        async throws -> (token: String, host: String) {
        let mixin = try await wbiMixin()
        let url = BilibiliCore.signedURL(
            base: "https://api.live.bilibili.com/xlive/web-room/v1/index/getDanmuInfo",
            params: [("id", String(roomId)), ("type", "0")],
            mixin: mixin, wts: Int64(Date().timeIntervalSince1970))
        let root = try await getJSON(
            url, referer: "https://live.bilibili.com/\(roomId)")
        let data = root?["data"] as? [String: Any]
        let token = (data?["token"] as? String) ?? ""
        let hosts = data?["host_list"] as? [Any] ?? []
        let host = ((hosts.first as? [String: Any])?["host"]
            as? String) ?? "broadcastlv.chat.bilibili.com"
        if token.isEmpty {
            throw TranslationError.network(
                "彈幕 token 取得失敗（可能需登入或風控），"
                + "彈幕翻譯降級為只看官方播放器彈幕。")
        }
        return (token, host)
    }

    // ---------- 官方字幕 ----------
    // 匿名可取得時回傳軌道；需登入時多半回空陣列（呼叫端明示，
    // 不要求貼 SESSDATA、不讀 Cookie）。
    public func subtitleTracks(bvid: String, cid: Int64)
        async throws -> [BilibiliCore.SubtitleTrack] {
        let mixin = try await wbiMixin()
        let url = BilibiliCore.signedURL(
            base: "https://api.bilibili.com/x/player/wbi/v2",
            params: [("bvid", bvid), ("cid", String(cid))],
            mixin: mixin, wts: Int64(Date().timeIntervalSince1970))
        let root = try await getJSON(
            url, referer: "https://www.bilibili.com/video/\(bvid)",
            useSession: true)
        return BilibiliCore.parseSubtitleTracks(root)
    }

    public func subtitleCues(url: String)
        async throws -> [BilibiliCore.SubtitleCue] {
        guard BilibiliCore.subtitleFileAllowedHost(url) else {
            throw TranslationError.network(
                "官方字幕檔位址不在允許網域（hdslb.com／bilibili.com），已中止抓取。")
        }
        let root = try await getJSON(
            url, referer: "https://www.bilibili.com/")
        let cues = BilibiliCore.parseSubtitleBody(root)
        if cues.isEmpty {
            throw TranslationError.network(
                "字幕檔解析不到內容（格式可能已變）。")
        }
        return cues
    }

    // ---------- 影片留言（公開評論介面，v0.4.5） ----------
    // x/v2/reply?type=1&oid=aid&sort=2熱門/0最新&pn 分頁；
    // 回覆串 x/v2/reply/reply?root=rpid。免登入、不送 Cookie；
    // 412 風控白話退路（不影響播放），留言關閉如實明示。
    // v0.4.9 鏡像 macOS：留言 WBI 簽名＋buvid（未簽名回 -352），
    // 已登入帶 session 登入讀取；-352 刷新金鑰重簽一次。
    public func comments(aid: Int64, bvid: String?,
                         sort: CommentSort, page: Int)
        async throws -> CommentPage {
        let mode = sort == .top ? 3 : 2
        let next = max(0, page - 1)
        let root = try await signedCommentJSON(
            base: "https://api.bilibili.com/x/v2/reply/main",
            params: [("type", "1"), ("oid", String(aid)),
                     ("mode", String(mode)), ("next", String(next)),
                     ("ps", "20"), ("plat", "1")], bvid: bvid)
        return CommentsCore.parseBiliComments(root, page: page)
    }

    public func commentReplies(aid: Int64, bvid: String?,
                               root rootId: Int64, page: Int)
        async throws -> CommentPage {
        let root = try await signedCommentJSON(
            base: "https://api.bilibili.com/x/v2/reply/reply",
            params: [("type", "1"), ("oid", String(aid)),
                     ("root", String(rootId)), ("ps", "20"),
                     ("pn", String(max(1, page)))], bvid: bvid)
        return CommentsCore.parseBiliReplies(root, page: page)
    }

    private var buvidCache: String = ""
    private func ensureBuvid(force: Bool = false) async {
        if !force && !buvidCache.isEmpty { return }
        let saved3 = UserDefaults.standard.string(forKey: "biliBuvid3") ?? ""
        let saved4 = UserDefaults.standard.string(forKey: "biliBuvid4") ?? ""
        if !force && !saved3.isEmpty {
            buvidCache = BilibiliCore.buvidCookieHeader(b3: saved3, b4: saved4)
            return
        }
        if let root = try? await getJSON(
            "https://api.bilibili.com/x/frontend/finger/spi",
            referer: "https://www.bilibili.com/", allowApiError: true),
           let buvid = BilibiliCore.parseBuvid(root) {
            UserDefaults.standard.set(buvid.b3, forKey: "biliBuvid3")
            UserDefaults.standard.set(buvid.b4, forKey: "biliBuvid4")
            buvidCache = BilibiliCore.buvidCookieHeader(
                b3: buvid.b3, b4: buvid.b4)
        }
    }

    private func signedCommentJSON(
        base: String, params: [(String, String)], bvid: String?)
        async throws -> [String: Any]? {
        await ensureBuvid()
        do {
            return try await signedCommentOnce(
                base: base, params: params, bvid: bvid)
        } catch {
            // -352/風控：刷新金鑰＋buvid 重簽一次，仍失敗白話明示
            mixinCache = nil
            await ensureBuvid(force: true)
            return try await signedCommentOnce(
                base: base, params: params, bvid: bvid)
        }
    }
    private func signedCommentOnce(
        base: String, params: [(String, String)], bvid: String?)
        async throws -> [String: Any]? {
        let mixin = try await wbiMixin()
        let url = BilibiliCore.signedURL(
            base: base, params: params, mixin: mixin,
            wts: Int64(Date().timeIntervalSince1970))
        return try await commentJSON(url, bvid: bvid)
    }

    private func commentJSON(_ url: String, bvid: String?)
        async throws -> [String: Any]? {
        let referer = bvid.map {
            "https://www.bilibili.com/video/\($0)"
        } ?? "https://www.bilibili.com/"
        do {
            let root = try await getJSON(
                url, referer: referer, allowApiError: true,
                useSession: true)
            let code = (root?["code"] as? NSNumber)?.intValue ?? 0
            if code != 0 {
                let message = (root?["message"] as? String) ?? ""
                throw TranslationError.network(
                    CommentsCore.biliCommentError(
                        httpCode: 200, apiCode: code, message: message))
            }
            return root
        } catch let e as TranslationError {
            // getJSON 的 412 文案是搜尋退路，留言改專屬白話退路
            let msg = e.errorDescription ?? ""
            if msg.contains("412") || msg.contains("風控") {
                throw TranslationError.network(
                    CommentsCore.biliCommentError(
                        httpCode: 412, apiCode: nil, message: ""))
            }
            throw e
        }
    }

    // ---------- 發言（QR 登入後，預覽確認才送出） ----------
    // 留言 x/v2/reply/add、直播彈幕 msg/send；需 session＋
    // bili_jct csrf。未登入／失敗白話明示，不自動重送。
    // 只送 bilibili.com；session 值不顯示不記錄。
    public func postComment(aid: Int64, message: String)
        async throws -> String {
        guard let cookie = BiliAuthService.shared.cookieHeader(),
              let csrf = BiliAuthService.shared.csrfToken() else {
            throw TranslationError.network(
                "尚未 B站 QR 掃碼登入（或登入已過期），無法發留言。"
                + "下一步：到「設定 → Bilibili」掃碼登入，"
                + "或複製草稿到官方頁面貼上。")
        }
        let body = "type=1&oid=\(aid)&message="
            + ChatAuthCore.enc(message)
            + "&plat=1&csrf=" + ChatAuthCore.enc(csrf)
        let root = try await postForm(
            "https://api.bilibili.com/x/v2/reply/add",
            body: body, referer: "https://www.bilibili.com/",
            cookie: cookie)
        let code = (root?["code"] as? NSNumber)?.intValue ?? -1
        if code == 0 { return "留言已送出。" }
        let messageText = (root?["message"] as? String) ?? ""
        throw TranslationError.network(
            "留言送出失敗（code \(code)"
            + (messageText.isEmpty ? "" : "：\(messageText)")
            + "）。可能登入過期或內容被擋；請重新掃碼登入後再試，"
            + "草稿已保留可複製到官方頁面。")
    }

    public func postDanmaku(roomId: Int64, message: String)
        async throws -> String {
        guard let cookie = BiliAuthService.shared.cookieHeader(),
              let csrf = BiliAuthService.shared.csrfToken() else {
            throw TranslationError.network(
                "尚未 B站 QR 掃碼登入（或登入已過期），無法發彈幕。"
                + "下一步：到「設定 → Bilibili」掃碼登入，"
                + "或複製草稿到官方頁面貼上。")
        }
        let rnd = Int64(Date().timeIntervalSince1970)
        let body = "bubble=0&msg=" + ChatAuthCore.enc(message)
            + "&color=16777215&fontsize=25&mode=1&rnd=\(rnd)"
            + "&roomid=\(roomId)&csrf=" + ChatAuthCore.enc(csrf)
            + "&csrf_token=" + ChatAuthCore.enc(csrf)
        let root = try await postForm(
            "https://api.live.bilibili.com/msg/send",
            body: body,
            referer: "https://live.bilibili.com/\(roomId)",
            cookie: cookie)
        let code = (root?["code"] as? NSNumber)?.intValue ?? -1
        if code == 0 { return "彈幕已送出。" }
        let messageText = (root?["message"] as? String)
            ?? (root?["msg"] as? String) ?? ""
        throw TranslationError.network(
            "彈幕送出失敗（code \(code)"
            + (messageText.isEmpty ? "" : "：\(messageText)")
            + "）。可能登入過期、房間禁言或內容被擋；"
            + "請重新掃碼登入後再試，草稿已保留。")
    }

    private func postForm(_ urlString: String, body: String,
                          referer: String, cookie: String)
        async throws -> [String: Any]? {
        guard let url = URL(string: urlString),
              BilibiliCore.isBilibiliHost(url) else {
            throw TranslationError.network(
                "發言請求位址不正確，已中止（session 只送 bilibili.com）。")
        }
        try await throttle()
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.setValue(Self.userAgent, forHTTPHeaderField: "User-Agent")
        req.setValue(referer, forHTTPHeaderField: "Referer")
        req.setValue("application/x-www-form-urlencoded",
                     forHTTPHeaderField: "Content-Type")
        req.setValue(cookie, forHTTPHeaderField: "Cookie")
        req.httpBody = Data(body.utf8)
        let data: Data
        let response: URLResponse
        do {
            (data, response) = try await session.data(for: req)
        } catch {
            throw TranslationError.network(
                "連不上 Bilibili：\(error.localizedDescription)")
        }
        let httpCode = (response as? HTTPURLResponse)?.statusCode ?? 0
        if httpCode == 412 {
            throw TranslationError.network(
                "Bilibili 風控擋下發言請求（HTTP 412）。"
                + "App 不繞風控；稍等再試或到官方頁面發言。")
        }
        if httpCode != 200 {
            throw TranslationError.network(
                "發言失敗（HTTP \(httpCode)）。請稍後再試。")
        }
        return LiveChatCore.parseJSON(data)
    }

    // ---------- 內部 ----------
    private func wbiMixin() async throws -> String {
        if let cached = mixinCache,
           Date().timeIntervalSince(cached.at) < 1800 {
            return cached.key
        }
        // nav 匿名回 code -101（未登入）但仍附 wbi_img 金鑰；
        // 這裡只取金鑰，不把 -101 當錯誤。
        let root = try await getJSON(
            "https://api.bilibili.com/x/web-interface/nav",
            referer: "https://www.bilibili.com/", allowApiError: true)
        let wbi = (root?["data"] as? [String: Any])?["wbi_img"]
            as? [String: Any]
        let imgKey = BilibiliCore.wbiKey(
            fromURL: (wbi?["img_url"] as? String) ?? "")
        let subKey = BilibiliCore.wbiKey(
            fromURL: (wbi?["sub_url"] as? String) ?? "")
        let mixin = BilibiliCore.mixinKey(imgKey: imgKey, subKey: subKey)
        if mixin.isEmpty {
            throw TranslationError.network(
                "取得 Bilibili WBI 金鑰失敗（nav 未回 wbi_img），"
                + "搜尋暫時不可用；可按「開平台搜尋」備援。")
        }
        mixinCache = (mixin, Date())
        return mixin
    }

    private func throttle() async throws {
        let now = Date()
        var wait: TimeInterval = 0
        if let last = lastRequestAt {
            wait = max(0, 1.2 - now.timeIntervalSince(last))
        }
        lastRequestAt = now.addingTimeInterval(wait)
        if wait > 0 {
            try await Task.sleep(
                nanoseconds: UInt64(wait * 1_000_000_000))
        }
    }

    private func getJSON(_ urlString: String, referer: String,
                         allowApiError: Bool = false,
                         useSession: Bool = false)
        async throws -> [String: Any]? {
        guard let url = URL(string: urlString) else {
            throw TranslationError.network("網址格式不正確。")
        }
        try await throttle()
        var req = URLRequest(url: url)
        req.setValue(Self.userAgent, forHTTPHeaderField: "User-Agent")
        req.setValue(referer, forHTTPHeaderField: "Referer")
        req.setValue("application/json", forHTTPHeaderField: "Accept")
        // QR 登入 session 只送 bilibili.com、只用於官方字幕軌
        // 與留言（useSession 明確開啟才帶，不顯示不記錄值）
        if BilibiliCore.isBilibiliHost(url) {
            var parts: [String] = []
            if useSession,
               let cookie = BiliAuthService.shared.cookieHeader() {
                parts.append(cookie)
            }
            if !buvidCache.isEmpty { parts.append(buvidCache) }
            if !parts.isEmpty {
                req.setValue(parts.joined(separator: "; "),
                             forHTTPHeaderField: "Cookie")
            }
        }
        let data: Data
        let response: URLResponse
        do {
            (data, response) = try await session.data(for: req)
        } catch {
            throw TranslationError.network(
                "連不上 Bilibili：\(error.localizedDescription)")
        }
        let httpCode = (response as? HTTPURLResponse)?.statusCode ?? 0
        let root = LiveChatCore.parseJSON(data)
        let apiCode = (root?["code"] as? NSNumber)?.intValue
        let message = (root?["message"] as? String)
            ?? (root?["msg"] as? String) ?? ""
        if httpCode == 412 || apiCode == -352 || apiCode == -412 {
            // 風控：清金鑰快取，下次重取；不重試轟炸、不偽造指紋。
            mixinCache = nil
            throw TranslationError.network(BilibiliCore.classifyError(
                httpCode: httpCode, apiCode: apiCode, message: message))
        }
        if httpCode != 200 {
            throw TranslationError.network(BilibiliCore.classifyError(
                httpCode: httpCode, apiCode: apiCode, message: message))
        }
        if !allowApiError, let code = apiCode, code != 0 {
            throw TranslationError.network(BilibiliCore.classifyError(
                httpCode: httpCode, apiCode: code, message: message))
        }
        return root
    }
}


// ---------- 直播彈幕唯讀客戶端 ----------
// 官方直播彈幕 WebSocket（wss host:443/sub），匿名 token 認證、
// 心跳、zlib 批次解壓、DANMU_MSG 解析。只讀不發送；連不上／
// 被拒時 onStatus 照實降級說明，不假裝有彈幕、不繞風控。
@MainActor
public final class DanmakuClient {
    public var onMessage: ((String, String) -> Void)?  // (user, text)
    public var onStatus: ((String) -> Void)?

    private var task: URLSessionWebSocketTask?
    private var heartbeatTask: Task<Void, Never>?
    private var generation = 0
    private let session: URLSession

    public init() {
        let config = URLSessionConfiguration.ephemeral
        config.httpCookieStorage = nil
        config.httpShouldSetCookies = false
        config.httpCookieAcceptPolicy = .never
        session = URLSession(configuration: config)
    }

    public func start(roomId: Int64) {
        stop()
        generation += 1
        let gen = generation
        onStatus?("Bilibili 彈幕連線中（唯讀，免登入）…")
        Task {
            do {
                let info = try await BilibiliService.shared
                    .danmuInfo(roomId: roomId)
                guard gen == generation else { return }
                guard let url = URL(
                    string: "wss://\(info.host)/sub") else {
                    onStatus?("彈幕主機位址不正確，彈幕翻譯降級："
                        + "只看官方播放器內彈幕。")
                    return
                }
                var req = URLRequest(url: url)
                req.setValue(
                    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 "
                        + "like Mac OS X) AppleWebKit/605.1.15",
                    forHTTPHeaderField: "User-Agent")
                let ws = session.webSocketTask(with: req)
                task = ws
                ws.resume()
                let auth = BilibiliCore.danmakuPacket(
                    op: 7,
                    body: BilibiliCore.danmakuAuthBody(
                        roomId: roomId, token: info.token))
                try await ws.send(.data(auth))
                guard gen == generation else { return }
                onStatus?("Bilibili 彈幕已連線（唯讀）："
                    + "依聊天預設翻譯（語言偵測／去重／抽樣／"
                    + "重要優先／原文＋譯文）。發言請用下方草稿"
                    + "複製到官方 App，App 不自動送出。")
                heartbeatTask = Task { [weak self] in
                    while !Task.isCancelled {
                        try? await Task.sleep(
                            nanoseconds: 30_000_000_000)
                        guard let self = self,
                              gen == self.generation else { return }
                        try? await self.task?.send(.data(
                            BilibiliCore.danmakuPacket(
                                op: 2, body: Data())))
                    }
                }
                receiveLoop(gen: gen)
            } catch {
                guard gen == generation else { return }
                let msg = (error as? LocalizedError)?
                    .errorDescription ?? error.localizedDescription
                onStatus?("Bilibili 彈幕接不到，照實降級：\(msg)"
                    + "彈幕仍可在官方播放器內看，翻譯字幕用"
                    + BilibiliCore.systemAudioName + "。")
            }
        }
    }

    public func stop() {
        generation += 1
        heartbeatTask?.cancel()
        heartbeatTask = nil
        task?.cancel(with: .goingAway, reason: nil)
        task = nil
    }

    private func receiveLoop(gen: Int) {
        task?.receive { [weak self] result in
            Task { @MainActor in
                guard let self = self, gen == self.generation
                else { return }
                switch result {
                case .success(let message):
                    if case .data(let data) = message {
                        self.handle(data)
                    }
                    self.receiveLoop(gen: gen)
                case .failure(let error):
                    self.onStatus?("Bilibili 彈幕已中斷，照實降級："
                        + "\(error.localizedDescription)。"
                        + "確認直播中後重新載入連結可重連；"
                        + "彈幕仍可在官方播放器內看。")
                }
            }
        }
    }

    private func handle(_ data: Data) {
        for packet in BilibiliCore.parseDanmakuPackets(data) {
            guard packet.op == 5 else { continue }
            if packet.protoVer == 2 {
                if let inflated = Self.inflateZlib(packet.body) {
                    handle(inflated)
                }
            } else if let root = LiveChatCore.parseJSON(packet.body),
                      let msg = BilibiliCore.parseDanmuMessage(root) {
                onMessage?(msg.user, msg.text)
            }
        }
    }

    // zlib（RFC1950）解壓：跳過 2 bytes header 後 raw deflate。
    static func inflateZlib(_ data: Data) -> Data? {
        guard data.count > 2 else { return nil }
        let raw = data.dropFirst(2)
        let capacity = max(raw.count * 20, 65536)
        var dst = [UInt8](repeating: 0, count: capacity)
        let written = raw.withUnsafeBytes { src -> Int in
            guard let base = src.baseAddress else { return 0 }
            return compression_decode_buffer(
                &dst, capacity,
                base.assumingMemoryBound(to: UInt8.self),
                raw.count, nil, COMPRESSION_ZLIB)
        }
        guard written > 0 else { return nil }
        return Data(dst.prefix(written))
    }
}
