import Foundation
import Combine

// 愛翻譯 macOS v0.1.6 — Bilibili QR 掃碼登入。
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
            return "Bilibili 已登入（\(label)）。可用於"
                + "官方 CC／AI 字幕取得與發言預覽確認；"
                + "登出會清除本機 session。"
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
        // 只送 bilibili.com 的 Cookie 標頭（呼叫端須驗網域）
        public var cookieHeader: String {
            ["SESSDATA", "bili_jct", "DedeUserID",
             "DedeUserID__ckMd5", "sid"]
                .compactMap { key in
                    guard let v = fields[key], !v.isEmpty
                    else { return nil }
                    return "\(key)=\(v)"
                }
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
    public static var isLoggedIn: Bool { load() != nil }
    // 供 bilibili.com 請求附 Cookie；非 bilibili 網域回 nil
    public static func cookieHeader(for url: URL) -> String? {
        guard BiliQRCore.isBilibiliHost(url),
              let session = load() else { return nil }
        let header = session.cookieHeader
        return header.isEmpty ? nil : header
    }
}

@MainActor
public final class BiliQRLogin: ObservableObject {
    @Published public var state: BiliQRState = .idle
    @Published public var qrURL: String = ""
    @Published public var accountName: String = ""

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
        if isLoggedIn {
            state = .success(accountLabel: accountLabel)
            Task { await fetchAccountName() }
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
        accountName = ""
        state = .idle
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
                    state = .success(
                        accountLabel: sess.maskedAccountLabel)
                    await fetchAccountName()
                    if !accountName.isEmpty {
                        state = .success(
                            accountLabel: accountName)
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
                "產生 QR 碼失敗（code \(code)）。"
                + "passport 為非官方文件端點，可能風控／"
                + "變動；下一步：稍後重試，或按「在 "
                + "Bilibili 開啟」用官方頁面。")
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

    // 帳號顯示：nav 只送 bilibili.com、帶 Keychain session
    private func fetchAccountName() async {
        guard let url = URL(string:
            "https://api.bilibili.com/x/web-interface/nav"),
              let cookie = BiliSessionStore.cookieHeader(
                for: url) else { return }
        var req = URLRequest(url: url)
        req.setValue(Self.ua, forHTTPHeaderField: "User-Agent")
        req.setValue(cookie, forHTTPHeaderField: "Cookie")
        guard let (data, response) = try? await session
            .data(for: req),
              (response as? HTTPURLResponse)?.statusCode == 200,
              let json = LiveChatCore.parseJSON(data),
              let d = json["data"] as? [String: Any],
              (d["isLogin"] as? Bool) == true,
              let uname = d["uname"] as? String,
              !uname.isEmpty else {
            // session 可能已過期：引導重登、不假裝有效
            if isLoggedIn {
                state = .failed(
                    "保存的 Bilibili session 可能已過期"
                    + "（帳號查詢未確認登入）。下一步："
                    + "登出後重新 QR 掃碼登入。")
            }
            return
        }
        accountName = uname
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
                    "Bilibili 風控擋下 QR 登入請求"
                    + "（HTTP 412）。App 不偽造指紋；"
                    + "下一步：稍等再試，或用官方頁面。")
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
