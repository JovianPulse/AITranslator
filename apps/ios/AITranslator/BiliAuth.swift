import Foundation
import Combine
import WebKit

// 愛翻譯 iOS v0.4.5 — Bilibili QR 掃碼登入。
// 流程：passport QR generate（180 秒有效）→顯示 QR→poll
// （86101 未掃碼／86090 已掃碼待確認／0 成功／86038 過期）
// →成功 session 存 iOS Keychain，登出清除。
// 安全邊界：session 只存 Keychain、不進匯出/log/聊天/介面，
// 絕不輸出 session 值；只送往 bilibili.com 網域（官方字幕軌、
// 留言／彈幕發言、帳號資訊）；不讀 WKWebView Cookie、不要求
// 貼 SESSDATA。passport QR 是非官方文件端點（官方開放平台
// OAuth 需合作審核、無一般第三方公開登入），隨時可能失效，
// 介面明示風險；會員／地區／付費只用帳號本身權限，不繞過。
// macOS 版複製本檔鏡像（Keychain 帳號名相同邏輯）。

public enum BiliQrState: Equatable {
    case idle
    case generating
    case waitingScan(secondsLeft: Int)     // 86101
    case scannedWaitingConfirm(secondsLeft: Int)  // 86090
    case success
    case expired                            // 86038／倒數結束
    case failed(String)
    case cancelled

    public var label: String {
        switch self {
        case .idle: return "尚未開始掃碼登入"
        case .generating: return "產生 QR 碼中…"
        case .waitingScan(let s):
            return "請用 Bilibili App 掃碼（\(s) 秒內有效）"
        case .scannedWaitingConfirm(let s):
            return "已掃碼，請在 Bilibili App 按確認登入（\(s) 秒內）"
        case .success: return "登入成功"
        case .expired:
            return "QR 碼已過期，請按「重新產生」再掃一次"
        case .failed(let msg): return msg
        case .cancelled: return "已取消掃碼登入"
        }
    }
}

public enum BiliAuthCore {
    public static let qrLifetimeSeconds = 180
    public static let generateURL =
        "https://passport.bilibili.com/x/passport-login/web/qrcode/generate"
    public static func pollURL(qrcodeKey: String) -> String {
        "https://passport.bilibili.com/x/passport-login/web/qrcode/poll"
            + "?qrcode_key="
            + qrcodeKey.addingPercentEncoding(
                withAllowedCharacters: .urlQueryAllowed)!
    }

    // generate 回應：data.url（QR 內容）＋data.qrcode_key
    public static func parseGenerate(
        _ root: [String: Any]?) -> (url: String, key: String)? {
        guard let data = root?["data"] as? [String: Any],
              let url = data["url"] as? String, !url.isEmpty,
              let key = data["qrcode_key"] as? String, !key.isEmpty
        else { return nil }
        return (url, key)
    }

    public enum PollOutcome: Equatable {
        case waitingScan
        case scannedWaitingConfirm
        case success(sessionURL: String)
        case expired
        case failed(String)
    }

    // poll 回應 data.code：0 成功（data.url 帶 session 參數）、
    // 86101 未掃碼、86090 已掃碼待確認、86038 QR 過期。
    public static func parsePoll(_ root: [String: Any]?) -> PollOutcome {
        guard let data = root?["data"] as? [String: Any],
              let code = (data["code"] as? NSNumber)?.intValue else {
            let message = (root?["message"] as? String) ?? ""
            return .failed("掃碼登入回應格式不符"
                + (message.isEmpty ? "" : "：\(message)")
                + "。請重新產生 QR 碼再試；播放與免登入功能不受影響。")
        }
        switch code {
        case 0:
            return .success(sessionURL: (data["url"] as? String) ?? "")
        case 86101:
            return .waitingScan
        case 86090:
            return .scannedWaitingConfirm
        case 86038:
            return .expired
        default:
            let message = (data["message"] as? String) ?? ""
            return .failed("掃碼登入失敗（code \(code)"
                + (message.isEmpty ? "" : "：\(message)")
                + "）。請重新產生 QR 碼再試。")
        }
    }

    // session 欄位（只存 Keychain；介面／log 絕不顯示值）
    public struct Session: Equatable {
        public var sessdata: String = ""
        public var biliJct: String = ""
        public var dedeUserId: String = ""
        public var sid: String = ""
        public var savedAt: Double = 0
        public var isUsable: Bool { !sessdata.isEmpty }
        public init() {}
        // 只供送往 bilibili.com 的請求組 Cookie header
        public var cookieHeader: String {
            var parts = ["SESSDATA=\(sessdata)"]
            if !biliJct.isEmpty { parts.append("bili_jct=\(biliJct)") }
            if !dedeUserId.isEmpty {
                parts.append("DedeUserID=\(dedeUserId)")
            }
            if !sid.isEmpty { parts.append("sid=\(sid)") }
            return parts.joined(separator: "; ")
        }
        // 播放器 WKWebView cookie（v0.4.9 鏡像 macOS）
        public var webViewCookies: [(name: String, value: String)] {
            var out: [(String, String)] = [("SESSDATA", sessdata)]
            if !biliJct.isEmpty { out.append(("bili_jct", biliJct)) }
            if !dedeUserId.isEmpty { out.append(("DedeUserID", dedeUserId)) }
            if !sid.isEmpty { out.append(("sid", sid)) }
            return out.filter { !$0.1.isEmpty }
        }
        public static let cookieNames: Set<String> =
            ["SESSDATA", "bili_jct", "DedeUserID", "sid"]
        public func toJSONData() -> Data? {
            let dict: [String: Any] = [
                "sessdata": sessdata, "biliJct": biliJct,
                "dedeUserId": dedeUserId, "sid": sid,
                "savedAt": savedAt,
            ]
            return try? JSONSerialization.data(withJSONObject: dict)
        }
        public static func fromJSONData(_ data: Data) -> Session? {
            guard let dict = (try? JSONSerialization.jsonObject(
                    with: data)) as? [String: Any] else { return nil }
            var s = Session()
            s.sessdata = (dict["sessdata"] as? String) ?? ""
            s.biliJct = (dict["biliJct"] as? String) ?? ""
            s.dedeUserId = (dict["dedeUserId"] as? String) ?? ""
            s.sid = (dict["sid"] as? String) ?? ""
            s.savedAt = (dict["savedAt"] as? NSNumber)?.doubleValue ?? 0
            return s.isUsable ? s : nil
        }
    }

    // 從 poll 成功回傳的 URL query 取 session 參數
    // （SESSDATA／bili_jct／DedeUserID／sid）。不輸出值。
    public static func parseSession(
        fromSuccessURL urlString: String,
        setCookieHeaders: [String] = []) -> Session? {
        var session = Session()
        if let components = URLComponents(string: urlString) {
            for item in components.queryItems ?? [] {
                switch item.name {
                case "SESSDATA": session.sessdata = item.value ?? ""
                case "bili_jct": session.biliJct = item.value ?? ""
                case "DedeUserID":
                    session.dedeUserId = item.value ?? ""
                case "sid": session.sid = item.value ?? ""
                default: break
                }
            }
        }
        // URL 沒帶齊時補 Set-Cookie（同樣只存 Keychain）
        for header in setCookieHeaders {
            for pair in header.split(separator: ";") {
                let kv = pair.split(separator: "=", maxSplits: 1)
                guard kv.count == 2 else { continue }
                let name = kv[0].trimmingCharacters(in: .whitespaces)
                let value = String(kv[1])
                    .trimmingCharacters(in: .whitespaces)
                switch name {
                case "SESSDATA" where session.sessdata.isEmpty:
                    session.sessdata = value
                case "bili_jct" where session.biliJct.isEmpty:
                    session.biliJct = value
                case "DedeUserID" where session.dedeUserId.isEmpty:
                    session.dedeUserId = value
                case "sid" where session.sid.isEmpty:
                    session.sid = value
                default: break
                }
            }
        }
        session.savedAt = Date().timeIntervalSince1970
        return session.isUsable ? session : nil
    }

    public static let riskNote =
        "B站 QR 登入用 passport 非官方文件端點，可能失效；"
        + ""
        + "失效不影響免登入搜尋／播放／"
        + "公開留言。session 只存裝置 Keychain、只送往 "
        + "bilibili.com，登出即清除。"
        + "不繞會員／地區／付費。"
}

// session 套用到播放器 WKWebView（v0.4.9）：寫入預設
// WKWebsiteDataStore，只限 .bilibili.com、Secure、Path=/，
// 解除未登入 30 秒試看。登出／失效清除並發通知重載。
public enum BiliWebCookieStore {
    public static let changedNotification =
        Notification.Name("biliSessionChanged")
    @MainActor
    public static func apply(session: BiliAuthCore.Session) async {
        let store = WKWebsiteDataStore.default().httpCookieStore
        for cookie in session.webViewCookies {
            let props: [HTTPCookiePropertyKey: Any] = [
                .name: cookie.name, .value: cookie.value,
                .domain: ".bilibili.com", .path: "/",
                .secure: "TRUE",
                .expires: Date().addingTimeInterval(180 * 24 * 3600),
            ]
            if let httpCookie = HTTPCookie(properties: props) {
                await store.setCookie(httpCookie)
            }
        }
        NotificationCenter.default.post(
            name: changedNotification, object: nil)
    }
    @MainActor
    public static func clear() async {
        let store = WKWebsiteDataStore.default().httpCookieStore
        for cookie in await store.allCookies()
        where BiliAuthCore.Session.cookieNames.contains(cookie.name)
            && (cookie.domain == "bilibili.com"
                || cookie.domain.hasSuffix(".bilibili.com")) {
            await store.deleteCookie(cookie)
        }
        NotificationCenter.default.post(
            name: changedNotification, object: nil)
    }
}

@MainActor
public final class BiliAuthService: ObservableObject {
    public static let shared = BiliAuthService()

    @Published public private(set) var state: BiliQrState = .idle
    @Published public private(set) var qrContent: String = ""
    @Published public private(set) var accountName: String = ""
    @Published public private(set) var statusText: String = ""

    private let session: URLSession
    private var pollTask: Task<Void, Never>?
    private static let keychainAccount = "bilibili-session"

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
        if let saved = loadSession() {
            statusText = "Bilibili 已登入（session 存 Keychain）。"
            Task {
                await BiliWebCookieStore.apply(session: saved)
                await refreshAccount()
            }
        }
    }

    public var isLoggedIn: Bool { loadSession() != nil }

    public func loadSession() -> BiliAuthCore.Session? {
        let raw = KeychainStore.load(account: Self.keychainAccount)
        guard !raw.isEmpty, let data = raw.data(using: .utf8)
        else { return nil }
        return BiliAuthCore.Session.fromJSONData(data)
    }

    @discardableResult
    public func saveSession(_ session: BiliAuthCore.Session) -> Bool {
        guard let data = session.toJSONData(),
              let text = String(data: data, encoding: .utf8)
        else { return false }
        let ok = KeychainStore.save(
            text, account: Self.keychainAccount)
        objectWillChange.send()
        return ok && loadSession() != nil
    }

    public func logout() {
        cancelPolling()
        KeychainStore.save("", account: Self.keychainAccount)
        accountName = ""
        state = .idle
        qrContent = ""
        statusText = "Bilibili 已登出，保存的 session 已清除（Keychain）。"
        objectWillChange.send()
        Task { await BiliWebCookieStore.clear() }
    }

    // 只供 bilibili.com 請求使用；呼叫端不得顯示或記錄此值
    public func cookieHeader() -> String? {
        loadSession()?.cookieHeader
    }
    public func csrfToken() -> String? {
        let token = loadSession()?.biliJct ?? ""
        return token.isEmpty ? nil : token
    }

    // ---------- QR 流程 ----------
    public func startQrLogin() {
        cancelPolling()
        state = .generating
        qrContent = ""
        statusText = "產生 QR 碼中…"
        pollTask = Task { await runQrFlow() }
    }

    public func cancelPolling() {
        pollTask?.cancel()
        pollTask = nil
        if state != .success && isLoggedIn == false {
            // 取消不改已登入狀態顯示
        }
    }

    public func cancelQrLogin() {
        cancelPolling()
        state = .cancelled
        statusText = "已取消掃碼登入。免登入功能不受影響。"
    }

    private func runQrFlow() async {
        do {
            let (data, response) = try await get(
                BiliAuthCore.generateURL,
                referer: "https://passport.bilibili.com/login")
            try checkHTTP(response, what: "產生 QR 碼")
            guard let parsed = BiliAuthCore.parseGenerate(
                LiveChatCore.parseJSON(data)) else {
                state = .failed("QR 碼產生失敗（回應格式不符，"
                    + "非官方端點可能已變）。請稍後再試，"
                    + "或到官方頁面登入；免登入功能不受影響。")
                statusText = state.label
                return
            }
            qrContent = parsed.url
            let deadline = Date().addingTimeInterval(
                TimeInterval(BiliAuthCore.qrLifetimeSeconds))
            state = .waitingScan(
                secondsLeft: BiliAuthCore.qrLifetimeSeconds)
            statusText = state.label
            while Date() < deadline {
                if Task.isCancelled { return }
                try await Task.sleep(nanoseconds: 2_000_000_000)
                if Task.isCancelled { return }
                let left = max(0, Int(deadline.timeIntervalSinceNow))
                let (pollData, pollResponse) = try await get(
                    BiliAuthCore.pollURL(qrcodeKey: parsed.key),
                    referer: "https://passport.bilibili.com/login")
                try checkHTTP(pollResponse, what: "查詢掃碼狀態")
                switch BiliAuthCore.parsePoll(
                    LiveChatCore.parseJSON(pollData)) {
                case .waitingScan:
                    state = .waitingScan(secondsLeft: left)
                    statusText = state.label
                case .scannedWaitingConfirm:
                    state = .scannedWaitingConfirm(secondsLeft: left)
                    statusText = state.label
                case .expired:
                    state = .expired
                    statusText = state.label
                    return
                case .failed(let message):
                    state = .failed(message)
                    statusText = message
                    return
                case .success(let sessionURL):
                    let cookies = setCookieHeaders(from: pollResponse)
                    guard let biliSession = BiliAuthCore.parseSession(
                        fromSuccessURL: sessionURL,
                        setCookieHeaders: cookies) else {
                        state = .failed("掃碼成功但 session 解析不到，"
                            + "未保存任何登入資訊。請重新產生 QR "
                            + "碼再試。")
                        statusText = state.label
                        return
                    }
                    guard saveSession(biliSession) else {
                        state = .failed("掃碼成功但 session 保存失敗"
                            + "（Keychain 寫入後讀回不一致）。"
                            + "請重新掃碼登入。")
                        statusText = state.label
                        return
                    }
                    // v0.4.9 poll 成功先 nav 複驗才宣稱登入（防假成功）
                    let verified = await refreshAccount()
                    guard verified else {
                        KeychainStore.save(
                            "", account: Self.keychainAccount)
                        await BiliWebCookieStore.clear()
                        state = .failed("掃碼已確認，但登入複驗未通過"
                            + "（nav 未顯示登入），未宣稱登入成功。"
                            + "請重新產生 QR 碼再試。")
                        statusText = state.label
                        return
                    }
                    await BiliWebCookieStore.apply(session: biliSession)
                    state = .success
                    qrContent = ""
                    statusText = "Bilibili 登入成功（已複驗），session 已存 "
                        + "Keychain 並套用到播放器（不顯示、不匯出）。"
                    return
                }
            }
            state = .expired
            statusText = state.label
        } catch is CancellationError {
            return
        } catch {
            if Task.isCancelled { return }
            let msg = (error as? LocalizedError)?.errorDescription
                ?? error.localizedDescription
            state = .failed(msg)
            statusText = msg
        }
    }

    // 帳號顯示＋過期檢查：nav isLogin 為 false 時明示過期引導重登
    @discardableResult
    public func refreshAccount() async -> Bool {
        guard let cookie = cookieHeader() else {
            accountName = ""
            return false
        }
        do {
            let (data, _) = try await get(
                "https://api.bilibili.com/x/web-interface/nav",
                referer: "https://www.bilibili.com/",
                cookie: cookie)
            let root = LiveChatCore.parseJSON(data)
            let info = root?["data"] as? [String: Any]
            let isLogin = (info?["isLogin"] as? Bool) ?? false
            if isLogin {
                accountName = (info?["uname"] as? String) ?? ""
                statusText = accountName.isEmpty
                    ? "Bilibili 已登入。"
                    : "Bilibili 已登入：\(accountName)"
                return true
            } else {
                accountName = ""
                statusText = "Bilibili 登入已過期，請重新掃碼登入"
                    + "（舊 session 已清除）。"
                KeychainStore.save("", account: Self.keychainAccount)
                objectWillChange.send()
                await BiliWebCookieStore.clear()
                return false
            }
        } catch {
            // 查不到帳號不清除 session、不假裝過期
            statusText = "Bilibili 已登入（帳號資訊暫時查不到，"
                + "不影響已保存的登入）。"
            return true
        }
    }

    // ---------- 內部 ----------
    private func get(_ urlString: String, referer: String,
                     cookie: String? = nil)
        async throws -> (Data, URLResponse) {
        guard let url = URL(string: urlString),
              BilibiliCore.isBilibiliHost(url) else {
            throw TranslationError.network(
                "Bilibili 登入請求位址不正確，已中止（session 只送 bilibili.com）。")
        }
        var req = URLRequest(url: url)
        req.setValue(Self.userAgent, forHTTPHeaderField: "User-Agent")
        req.setValue(referer, forHTTPHeaderField: "Referer")
        req.setValue("application/json", forHTTPHeaderField: "Accept")
        if let cookie = cookie {
            req.setValue(cookie, forHTTPHeaderField: "Cookie")
        }
        do {
            return try await session.data(for: req)
        } catch {
            throw TranslationError.network(
                "連不上 Bilibili 登入服務：\(error.localizedDescription)。請確認網路後重新產生 QR 碼。")
        }
    }

    private func checkHTTP(_ response: URLResponse,
                           what: String) throws {
        let code = (response as? HTTPURLResponse)?.statusCode ?? 0
        if code == 412 {
            throw TranslationError.network(
                "Bilibili 風控擋下\(what)請求（HTTP 412）。"
                + "App 不偽造指紋、不繞風控；稍等再試，"
                + "或到官方頁面登入。免登入功能不受影響。")
        }
        if code != 200 {
            throw TranslationError.network(
                "\(what)失敗（HTTP \(code)）。請稍後再試，"
                + "或到官方頁面登入。")
        }
    }

    private func setCookieHeaders(
        from response: URLResponse) -> [String] {
        guard let http = response as? HTTPURLResponse else { return [] }
        // allHeaderFields 的 Set-Cookie 可能合併；逐一拆開供解析
        var headers: [String] = []
        for (key, value) in http.allHeaderFields {
            if (key as? String)?.lowercased() == "set-cookie",
               let text = value as? String {
                headers.append(text)
            }
        }
        return headers
    }
}
