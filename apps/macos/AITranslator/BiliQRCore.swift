import Foundation
import Combine
import WebKit

// 愛翻譯 macOS v0.1.10 — Bilibili QR 掃碼登入＋session
// 套用播放器（WKWebView cookie，只限 .bilibili.com）＋
// nav 驗證防假成功／失效偵測（鏡像 Android v1.6.28）。
// v0.1.6 起 QR 掃碼登入。
// 與 iOS 共享邏輯鏡像同步：狀態機／poll 代碼判定／session
// 解析與儲存為共用邏輯；差異在 QR 顯示形態（mac 顯示 QR
// 用手機 B站 App 掃；iOS 同機掃碼路徑由 iOS 版說明）。
// 流程：passport QR generate（180 秒）→ 顯示 QR → poll
// 86101 未掃／86090 已掃待確認／0 成功／86038 過期。
// session 只存 Keychain、不進匯出／log／聊天、絕不輸出
// session 值；只送 bilibili.com 網域；登出清除；過期引導
// 重新掃碼。用途：官方 CC／AI 字幕取得、留言／彈幕發言
// 預覽確認身分、帳號顯示／登出。明示：passport QR 為
// 非官方文件端點（官方開放平台 OAuth 需合作審核），可能
// 隨時變動／風控；會員／地區／付費只用帳號本身權限，
// 不繞過。登入按鈕按下即時回饋（產生中狀態）。

public enum BiliQRState: Equatable {
    case idle
    case generating
    case waitingScan(secondsLeft: Int)
    case scannedWaitingConfirm(secondsLeft: Int)
    case expired
    case success(accountLabel: String)
    // 已取得憑證但 nav 驗證因網路/風控未完成：不宣稱驗證
    // 通過，稍後自動再驗（防假成功）。
    case successUnverified(accountLabel: String)
    case sessionExpired(accountLabel: String)
    case failed(String)
    case cancelled

    public var statusText: String {
        switch self {
        case .idle:
            return "尚未登入 Bilibili。按「QR 掃碼登入」"
                + "產生 QR 碼，用手機 B站 App 掃描確認。"
        case .generating:
            return "正在向 Bilibili 產生登入 QR 碼…"
        case .waitingScan(let s):
            return "請用手機 B站 App 掃描 QR 碼並確認登入"
                + "（\(s) 秒後過期）。"
        case .scannedWaitingConfirm(let s):
            return "已掃描，請在手機 B站 App 按確認登入"
                + "（\(s) 秒後過期）。"
        case .expired:
            return "QR 碼已過期（180 秒）。下一步：按"
                + "「重新產生 QR 碼」再掃一次。"
        case .success(let label):
            return "Bilibili 已登入（\(label)）：播放器已套用"
                + "登入狀態，官方字幕／留言用你的帳號權限。"
        case .successUnverified(let label):
            return "已取得 Bilibili 登入憑證（\(label)），帳號"
                + "驗證暫未完成（網路或風控），稍後自動再驗；"
                + "播放器已套用登入狀態。"
        case .sessionExpired(let label):
            return "Bilibili 登入已失效"
                + (label.isEmpty ? "" : "（帳號 \(label)）")
                + "，需重新登入：按「QR 掃碼登入」再掃一次；"
                + "未登入播 B站影片可能只試看 30 秒。"
        case .failed(let why):
            return "Bilibili 登入失敗：\(why)"
        case .cancelled:
            return "已取消 Bilibili 登入（未保存 session）。"
        }
    }
    public var isBusy: Bool {
        switch self {
        case .generating, .waitingScan,
             .scannedWaitingConfirm:
            return true
        default:
            return false
        }
    }
}

public enum BiliQRCore {
    public static let generateURL =
        "https://passport.bilibili.com/x/passport-login/web/qrcode/generate"
    public static let pollBaseURL =
        "https://passport.bilibili.com/x/passport-login/web/qrcode/poll"
    public static let validitySeconds = 180

    public enum PollOutcome: Equatable {
        case waitingScan      // 86101
        case scanned          // 86090
        case success          // 0
        case expired          // 86038
        case unknown(Int)
    }
    public static func pollOutcome(code: Int) -> PollOutcome {
        switch code {
        case 86101: return .waitingScan
        case 86090: return .scanned
        case 0: return .success
        case 86038: return .expired
        default: return .unknown(code)
        }
    }
    public static func pollPlainText(code: Int) -> String {
        switch pollOutcome(code: code) {
        case .waitingScan: return "尚未掃描"
        case .scanned: return "已掃描、等待手機確認"
        case .success: return "登入成功"
        case .expired: return "QR 碼已過期，請重新產生"
        case .unknown(let c):
            return "Bilibili 回應未知狀態（code \(c)），"
                + "稍後重新產生 QR 碼再試；不假裝已登入。"
        }
    }

    // 成功回應 data.url 查詢參數含 session 欄位；只解析
    // 存入 Keychain，絕不輸出／記錄其值。
    public struct Session: Equatable {
        public var fields: [String: String]
        public var refreshToken: String
        public init(fields: [String: String] = [:],
                    refreshToken: String = "") {
            self.fields = fields
            self.refreshToken = refreshToken
        }
        public var isUsable: Bool {
            !(fields["SESSDATA"] ?? "").isEmpty
        }
        // 只送 bilibili.com 的 Cookie 標頭（呼叫端須驗網域）；
        // 值含分號／空白／換行者略過，防 cookie 注入。
        public var cookieHeader: String {
            BiliQRCore.webViewCookies(self)
                .map { "\($0.name)=\($0.value)" }
                .joined(separator: "; ")
        }
        public var maskedAccountLabel: String {
            let uid = fields["DedeUserID"] ?? ""
            if uid.count >= 4 {
                return "UID ••••" + String(uid.suffix(4))
            }
            return "帳號已登入"
        }
    }
    public static func parseSuccessURL(_ urlString: String,
                                       refreshToken: String)
        -> Session? {
        guard let comps = URLComponents(string: urlString),
              let items = comps.queryItems else { return nil }
        var fields: [String: String] = [:]
        for item in items {
            if let v = item.value, !v.isEmpty {
                fields[item.name] = v
            }
        }
        let session = Session(fields: fields,
                              refreshToken: refreshToken)
        return session.isUsable ? session : nil
    }
    public static func isBilibiliHost(_ url: URL) -> Bool {
        guard let host = url.host?.lowercased() else {
            return false
        }
        return host == "bilibili.com"
            || host.hasSuffix(".bilibili.com")
    }

    // ---------- v0.1.10 nav 驗證／失效判定 ----------
    public enum NavState: Equatable {
        case loggedIn   // code 0 且 isLogin
        case expired    // 明確未登入（-101 或 isLogin=false）
        case unknown    // 網路／風控等，不能判失效、不誤殺
    }
    public static func navState(_ root: [String: Any]?)
        -> NavState {
        guard let root,
              let code = (root["code"] as? NSNumber)?.intValue
        else { return .unknown }
        let data = root["data"] as? [String: Any]
        if code == 0, (data?["isLogin"] as? Bool) == true {
            return .loggedIn
        }
        if code == -101 { return .expired }
        if code == 0, let data,
           (data["isLogin"] as? Bool) == false {
            return .expired
        }
        return .unknown
    }
    public static func navUname(_ root: [String: Any]?)
        -> String {
        guard navState(root) == .loggedIn,
              let uname = (root?["data"] as? [String: Any])?["uname"]
                as? String else { return "" }
        return uname
    }
    // 登入狀態一行文案（未登入／已登入／已失效），無假成功。
    public static func statusLine(loggedIn: Bool,
                                  expired: Bool,
                                  uname: String) -> String {
        if loggedIn {
            return "Bilibili 已登入"
                + (uname.isEmpty ? "" : "（帳號 \(uname)）")
                + "：播放器／官方字幕／留言用你的帳號權限。"
        }
        if expired {
            return "Bilibili 登入已失效"
                + (uname.isEmpty ? "" : "（帳號 \(uname)）")
                + "，需重新 QR 掃碼登入；未登入播 B站影片"
                + "可能只試看 30 秒。"
        }
        return "Bilibili 未登入：QR 掃碼登入後播放器解除試看"
            + "限制、可用官方字幕；不登入也能看公開留言。"
    }

    public static let sessionCookieNames = [
        "SESSDATA", "bili_jct", "DedeUserID",
        "DedeUserID__ckMd5", "sid",
    ]
    // session → WKWebView cookie（只限 .bilibili.com 由
    // BiliWebCookieStore 設定網域）；只輸出已知欄位，
    // uname 等非 cookie 欄位不外送。
    public static func webViewCookies(_ session: Session)
        -> [(name: String, value: String)] {
        sessionCookieNames.compactMap { name in
            guard let v = session.fields[name], !v.isEmpty,
                  !v.contains(";"), !v.contains(" "),
                  !v.contains("\n"), !v.contains("\r")
            else { return nil }
            return (name: name, value: v)
        }
    }
}

// session 儲存：只存 Keychain、不匯出、登出清除。
public enum BiliSessionStore {
    private static let account = "bili-session"
    public static func save(_ session: BiliQRCore.Session)
        -> Bool {
        let obj: [String: Any] = [
            "fields": session.fields,
            "refresh": session.refreshToken,
        ]
        guard let data = try? JSONSerialization.data(
            withJSONObject: obj),
              let text = String(data: data, encoding: .utf8)
        else { return false }
        return KeychainStore.save(text, account: account)
    }
    public static func load() -> BiliQRCore.Session? {
        let raw = KeychainStore.load(account: account)
        if raw.isEmpty { return nil }
        guard let json = LiveChatCore.parseJSON(Data(raw.utf8)),
              let fields = json["fields"] as? [String: String]
        else { return nil }
        let session = BiliQRCore.Session(
            fields: fields,
            refreshToken: (json["refresh"] as? String) ?? "")
        return session.isUsable ? session : nil
    }
    public static func clear() {
        KeychainStore.save("", account: account)
    }
    // 失效標記＋上次帳號名（非憑證，只供狀態文案；登出清除）
    private static let expiredKey = "biliSessionExpired"
    private static let lastUnameKey = "biliUnameLast"
    public static var sessionExpired: Bool {
        UserDefaults.standard.bool(forKey: expiredKey)
    }
    public static var lastUname: String {
        UserDefaults.standard.string(forKey: lastUnameKey) ?? ""
    }
    public static func markExpired(uname: String) {
        UserDefaults.standard.set(true, forKey: expiredKey)
        if !uname.isEmpty {
            UserDefaults.standard.set(uname, forKey: lastUnameKey)
        }
    }
    public static func saveLastUname(_ uname: String) {
        if !uname.isEmpty {
            UserDefaults.standard.set(uname, forKey: lastUnameKey)
        }
    }
    public static func clearExpiredMark() {
        UserDefaults.standard.removeObject(forKey: expiredKey)
        UserDefaults.standard.removeObject(forKey: lastUnameKey)
    }
    public static var isLoggedIn: Bool { load() != nil }
    // 供 bilibili.com 請求附 Cookie；非 bilibili 網域回 nil
    public static func cookieHeader(for url: URL) -> String? {
        guard BiliQRCore.isBilibiliHost(url),
              let session = load() else { return nil }
        let header = session.cookieHeader
        return header.isEmpty ? nil : header
    }
}

// session 套用到播放器 WKWebView（v0.1.10）：寫入預設
// WKWebsiteDataStore 的 httpCookieStore，只限
// .bilibili.com、Secure、Path=/，官方嵌入／官方頁播放器
// 呈登入狀態解除未登入 30 秒試看。登出／失效清除。
// 變更後發通知，播放器重載套用新狀態。
public enum BiliWebCookieStore {
    public static let changedNotification =
        Notification.Name("biliSessionChanged")

    @MainActor
    public static func applyCurrent() async {
        guard let session = BiliSessionStore.load() else {
            await clear()
            return
        }
        let store = WKWebsiteDataStore.default().httpCookieStore
        for cookie in BiliQRCore.webViewCookies(session) {
            let props: [HTTPCookiePropertyKey: Any] = [
                .name: cookie.name,
                .value: cookie.value,
                .domain: ".bilibili.com",
                .path: "/",
                .secure: "TRUE",
                .expires: Date().addingTimeInterval(
                    180 * 24 * 3600),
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
        let cookies = await store.allCookies()
        for cookie in cookies
        where BiliQRCore.sessionCookieNames.contains(cookie.name)
            && (cookie.domain == "bilibili.com"
                || cookie.domain.hasSuffix(".bilibili.com")) {
            await store.deleteCookie(cookie)
        }
        NotificationCenter.default.post(
            name: changedNotification, object: nil)
    }
}

@MainActor
public final class BiliQRLogin: ObservableObject {
    @Published public var state: BiliQRState = .idle
    @Published public var qrURL: String = ""
    @Published public var accountName: String = ""
    @Published public var sessionExpired: Bool =
        BiliSessionStore.sessionExpired
    private var lastVerifiedAt: Date?

    private let session: URLSession
    private var task: Task<Void, Never>?
    private var cancelled = false
    private static let ua =
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) "
        + "AppleWebKit/605.1.15 (KHTML, like Gecko) "
        + "Version/17.0 Safari/605.1.15"

    public init() {
        let config = URLSessionConfiguration.ephemeral
        config.httpCookieStorage = nil
        config.httpShouldSetCookies = false
        config.httpCookieAcceptPolicy = .never
        config.timeoutIntervalForRequest = 20
        session = URLSession(configuration: config)
        refreshAccountState()
    }

    public var isLoggedIn: Bool { BiliSessionStore.isLoggedIn }
    public var accountLabel: String {
        if !accountName.isEmpty { return accountName }
        return BiliSessionStore.load()?.maskedAccountLabel
            ?? "未登入"
    }

    public func refreshAccountState() {
        sessionExpired = BiliSessionStore.sessionExpired
        if isLoggedIn {
            if accountName.isEmpty {
                accountName = BiliSessionStore.lastUname
            }
            if !state.isBusy {
                state = .success(accountLabel: accountLabel)
            }
            Task {
                await BiliWebCookieStore.applyCurrent()
                await verifySession(force: false)
            }
        } else if sessionExpired {
            if !state.isBusy {
                state = .sessionExpired(
                    accountLabel: BiliSessionStore.lastUname)
            }
            Task { await BiliWebCookieStore.clear() }
        } else if !state.isBusy {
            state = .idle
        }
    }

    // 按下即時回饋：先進 generating 再發請求
    public func start() {
        guard !state.isBusy else { return }
        cancelled = false
        state = .generating
        qrURL = ""
        task?.cancel()
        task = Task { [weak self] in
            await self?.runFlow()
        }
    }
    public func cancel() {
        cancelled = true
        task?.cancel()
        qrURL = ""
        state = .cancelled
    }
    public func logout() {
        cancel()
        BiliSessionStore.clear()
        BiliSessionStore.clearExpiredMark()
        sessionExpired = false
        accountName = ""
        state = .idle
        Task { await BiliWebCookieStore.clear() }
    }

    private func runFlow() async {
        do {
            let (url, key) = try await generate()
            if cancelled { return }
            qrURL = url
            let deadline = Date().addingTimeInterval(
                Double(BiliQRCore.validitySeconds))
            state = .waitingScan(
                secondsLeft: BiliQRCore.validitySeconds)
            while Date() < deadline {
                if cancelled { return }
                try await Task.sleep(
                    nanoseconds: 2_000_000_000)
                if cancelled { return }
                let left = max(0, Int(
                    deadline.timeIntervalSinceNow))
                let result = try await poll(key: key)
                switch result.outcome {
                case .waitingScan:
                    state = .waitingScan(secondsLeft: left)
                case .scanned:
                    state = .scannedWaitingConfirm(
                        secondsLeft: left)
                case .expired:
                    qrURL = ""
                    state = .expired
                    return
                case .unknown(let code):
                    qrURL = ""
                    state = .failed(
                        BiliQRCore.pollPlainText(code: code))
                    return
                case .success:
                    guard let sess = result.session else {
                        qrURL = ""
                        state = .failed(
                            "登入回應缺少 session 資料，"
                            + "未保存。下一步：重新產生 "
                            + "QR 碼再掃；不假裝已登入。")
                        return
                    }
                    guard BiliSessionStore.save(sess) else {
                        qrURL = ""
                        state = .failed(
                            "session 保存到 Keychain 失敗，"
                            + "未登入。下一步：檢查鑰匙圈"
                            + "權限後重新掃碼。")
                        return
                    }
                    qrURL = ""
                    BiliSessionStore.clearExpiredMark()
                    sessionExpired = false
                    await BiliWebCookieStore.applyCurrent()
                    // 防假成功：nav 驗證帳號；明確失效不宣稱
                    // 成功，網路未知保留憑證並明示待再驗。
                    let nav = await verifySession(force: true)
                    if nav == .expired {
                        state = .failed(
                            "掃碼完成但帳號驗證未通過（登入未"
                            + "生效）。下一步：重新產生 QR "
                            + "再確認。")
                    } else if nav == .unknown {
                        state = .successUnverified(
                            accountLabel: sess.maskedAccountLabel)
                    } else {
                        state = .success(
                            accountLabel: accountLabel)
                    }
                    return
                }
            }
            qrURL = ""
            state = .expired
        } catch {
            if cancelled { return }
            qrURL = ""
            state = .failed(
                (error as? LocalizedError)?.errorDescription
                ?? error.localizedDescription)
        }
    }

    private func generate() async throws
        -> (url: String, key: String) {
        let json = try await getJSON(BiliQRCore.generateURL)
        let code = (json?["code"] as? NSNumber)?.intValue ?? -1
        guard code == 0,
              let data = json?["data"] as? [String: Any],
              let url = data["url"] as? String, !url.isEmpty,
              let key = data["qrcode_key"] as? String,
              !key.isEmpty else {
            throw TranslationError.network(
                "產生 QR 碼失敗（code \(code)），稍後重試。")
        }
        return (url, key)
    }

    private func poll(key: String) async throws
        -> (outcome: BiliQRCore.PollOutcome,
            session: BiliQRCore.Session?) {
        let url = BiliQRCore.pollBaseURL
            + "?qrcode_key="
            + (key.addingPercentEncoding(
                withAllowedCharacters: .alphanumerics) ?? key)
        let json = try await getJSON(url)
        guard let data = json?["data"] as? [String: Any],
              let code = (data["code"] as? NSNumber)?.intValue
        else {
            throw TranslationError.network(
                "查詢掃碼狀態失敗（回應格式不符）。"
                + "下一步：重新產生 QR 碼再掃。")
        }
        let outcome = BiliQRCore.pollOutcome(code: code)
        var sess: BiliQRCore.Session?
        if outcome == .success,
           let urlString = data["url"] as? String {
            sess = BiliQRCore.parseSuccessURL(
                urlString,
                refreshToken:
                    (data["refresh_token"] as? String) ?? "")
        }
        return (outcome, sess)
    }

    // 帳號驗證（nav，只送 bilibili.com、帶 Keychain
    // session）：明確失效才清 session＋播放器 cookie 並
    // 引導重登；網路／風控未知不誤判失效。5 分鐘內不重複
    // 驗（force 除外）。
    @discardableResult
    public func verifySession(force: Bool) async
        -> BiliQRCore.NavState {
        guard isLoggedIn else {
            return sessionExpired ? .expired : .unknown
        }
        if !force, let last = lastVerifiedAt,
           Date().timeIntervalSince(last) < 300 {
            return .loggedIn
        }
        guard let url = URL(string:
            "https://api.bilibili.com/x/web-interface/nav"),
              let cookie = BiliSessionStore.cookieHeader(
                for: url) else { return .unknown }
        var req = URLRequest(url: url)
        req.setValue(Self.ua, forHTTPHeaderField: "User-Agent")
        req.setValue(cookie, forHTTPHeaderField: "Cookie")
        guard let (data, response) = try? await session
            .data(for: req),
              (response as? HTTPURLResponse)?.statusCode == 200,
              let json = LiveChatCore.parseJSON(data)
        else { return .unknown }
        switch BiliQRCore.navState(json) {
        case .loggedIn:
            lastVerifiedAt = Date()
            let uname = BiliQRCore.navUname(json)
            if !uname.isEmpty { accountName = uname }
            BiliSessionStore.clearExpiredMark()
            BiliSessionStore.saveLastUname(accountName)
            sessionExpired = false
            if !state.isBusy {
                state = .success(accountLabel: accountLabel)
            }
            return .loggedIn
        case .expired:
            let label = accountName.isEmpty
                ? BiliSessionStore.lastUname : accountName
            BiliSessionStore.clear()
            BiliSessionStore.markExpired(uname: label)
            sessionExpired = true
            accountName = ""
            state = .sessionExpired(accountLabel: label)
            await BiliWebCookieStore.clear()
            return .expired
        case .unknown:
            return .unknown
        }
    }

    private func getJSON(_ urlString: String)
        async throws -> [String: Any]? {
        guard let url = URL(string: urlString),
              BiliQRCore.isBilibiliHost(url) else {
            throw TranslationError.badURL
        }
        var req = URLRequest(url: url)
        req.setValue(Self.ua, forHTTPHeaderField: "User-Agent")
        req.setValue("https://www.bilibili.com/",
                     forHTTPHeaderField: "Referer")
        do {
            let (data, response) = try await session
                .data(for: req)
            let code = (response as? HTTPURLResponse)?
                .statusCode ?? 0
            if code == 412 {
                throw TranslationError.network(
                    "風控擋下 QR 登入（HTTP 412），稍等再試。")
            }
            if code != 200 {
                throw TranslationError.network(
                    "Bilibili QR 登入請求失敗"
                    + "（HTTP \(code)），稍後重試。")
            }
            return LiveChatCore.parseJSON(data)
        } catch let e as TranslationError {
            throw e
        } catch {
            throw TranslationError.network(
                "連不上 Bilibili 登入服務："
                + error.localizedDescription)
        }
    }
}
