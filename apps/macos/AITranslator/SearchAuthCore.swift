// macOS 版複製自 apps/ios/AITranslator/SearchAuthCore.swift（iOS v0.4.1），純 Foundation 未改邏輯。
// 同步方式：核心修正先改 iOS 版並跑其測試，再複製覆蓋本檔。
import Foundation

// 愛翻譯 iOS 原型 v0.2.2 — 免金鑰搜尋解析與登入發言純邏輯（可單元測試）。
// 同步 Android v1.6.15 Twitch 搜尋（v1.6.13 搜尋／v1.6.12 發言三條路
// 沿用），Swift 自行實作，不引入 NewPipeExtractor 或任何 GPL 程式碼。
// 搜尋：YouTube 自寫最小 Innertube search 解析（搜尋結果頁 ytInitialData
// 的 videoRenderer＋continuation 下一頁）；Twitch 兩層：①已登入走官方
// Helix search/channels（共用登入 token，scope 只 user:write:chat，
// 搜尋不需額外 scope）；②未登入免金鑰公開目錄 GraphQL（searchFor 已被
// integrity check 擋下、真連線實測，不偽造 integrity／不冒充登入，改
// 精確頻道 user(login)＋精確分類 game(name) 直播＋熱門與中／日／英／韓
// 目錄首頁各 30 筆關鍵字過濾，非全站搜尋、呼叫端明講、零結果誠實）。
// 發言：免登入複製貼上為主要方式；登入發言用使用者自建 OAuth 用戶端，
// App 不內建共用 Client ID。Google 在 iOS 用「iOS」類型用戶端＋PKCE＋
// reversed client ID scheme 回呼（無 client secret，不用桌面類型 loopback）；
// Twitch 用官方 device code flow。token 存 Keychain，不進 repo。

// ---------- 免金鑰搜尋 ----------
public struct SearchResultItem: Identifiable, Equatable {
    public var platform: String = ""   // youtube / twitch / bilibili
    public var id: String = ""         // YouTube videoId / Twitch login
                                       // bilibili：canonical 連結
    public var title: String = ""
    public var channel: String = ""
    public var meta: String = ""       // 收看人數／觀看次數／時間／長度等顯示文字
    public var desc: String = ""       // 簡介（Bilibili 搜尋結果翻譯用）
    public var live: Bool = false
    public var viewers: Int64 = -1     // 解析出的收看／觀看數（排序用，-1 未知）
    public var ageMinutes: Int64 = -1  // 發布距今約略分鐘（排序用，-1 未知／直播）

    public var url: String {
        switch platform {
        case "twitch": return "https://www.twitch.tv/\(id)"
        case "bilibili": return id
        default: return "https://www.youtube.com/watch?v=\(id)"
        }
    }
}

public struct SearchPage {
    public var results: [SearchResultItem] = []
    public var continuation: String?   // 下一頁 token（YouTube）／cursor（Twitch Helix）
}

public enum SearchCore {

    // YouTube 搜尋篩選／排序參數（sp）：真連線驗證 EgJAAQ== 只看直播
    // （20/20 直播徽章）、CAM= 觀看次數排序。
    public static func youtubeSp(liveOnly: Bool, sortIdx: Int) -> String? {
        if liveOnly { return "EgJAAQ==" }
        if sortIdx == 1 { return "CAM=" }
        return nil
    }

    private static func dict(_ v: Any?) -> [String: Any]? { v as? [String: Any] }
    private static func arr(_ v: Any?) -> [Any]? { v as? [Any] }
    private static func str(_ v: Any?) -> String { (v as? String) ?? "" }

    // 從搜尋結果頁 ytInitialData 或 Innertube search 回應遞迴收集
    // videoRenderer 與 continuationItemRenderer token。
    public static func parseYouTube(_ root: [String: Any]) -> SearchPage {
        var page = SearchPage()
        var seen = Set<String>()
        collectYouTube(root, &page, &seen)
        return page
    }

    private static func collectYouTube(_ o: Any, _ page: inout SearchPage,
                                       _ seen: inout Set<String>) {
        if let j = o as? [String: Any] {
            if let vr = dict(j["videoRenderer"]),
               let r = parseVideoRenderer(vr), !seen.contains(r.id) {
                seen.insert(r.id)
                page.results.append(r)
            }
            if page.continuation == nil,
               let cir = dict(j["continuationItemRenderer"]),
               let ep = dict(cir["continuationEndpoint"]),
               let cmd = dict(ep["continuationCommand"]) {
                let token = str(cmd["token"])
                if !token.isEmpty { page.continuation = token }
            }
            for v in j.values { collectYouTube(v, &page, &seen) }
        } else if let a = o as? [Any] {
            for v in a { collectYouTube(v, &page, &seen) }
        }
    }

    private static func parseVideoRenderer(_ vr: [String: Any]) -> SearchResultItem? {
        let id = str(vr["videoId"])
        if id.isEmpty { return nil }
        var r = SearchResultItem()
        r.platform = "youtube"
        r.id = id
        r.title = runsText(dict(vr["title"]))
        r.channel = runsText(dict(vr["ownerText"]))
        if r.channel.isEmpty { r.channel = runsText(dict(vr["shortBylineText"])) }
        let views = textOf(dict(vr["viewCountText"]))
        let published = textOf(dict(vr["publishedTimeText"]))
        let length = textOf(dict(vr["lengthText"]))
        let badges = String(describing: vr["badges"] ?? "")
            + String(describing: vr["thumbnailOverlays"] ?? "")
        r.live = badges.contains("LIVE") || badges.contains("直播")
            || views.contains("正在收看") || views.contains("watching")
        r.viewers = parseCount(views)
        r.ageMinutes = r.live ? -1 : parseAgeMinutes(published)
        var parts: [String] = []
        if r.live { parts.append("🔴直播中") }
        if !views.isEmpty { parts.append(views) }
        if !published.isEmpty { parts.append(published) }
        if !length.isEmpty && !r.live { parts.append(length) }
        r.meta = parts.joined(separator: "・")
        if r.title.isEmpty { r.title = "（無標題）" }
        return r
    }

    private static func textOf(_ o: [String: Any]?) -> String {
        guard let o = o else { return "" }
        let simple = str(o["simpleText"])
        return simple.isEmpty ? runsText(o) : simple
    }

    private static func runsText(_ o: [String: Any]?) -> String {
        guard let o = o else { return "" }
        guard let runs = arr(o["runs"]) else { return str(o["simpleText"]) }
        var sb = ""
        for run in runs {
            if let rd = dict(run) { sb += str(rd["text"]) }
        }
        return sb.trimmingCharacters(in: .whitespaces)
    }

    // "6,910 人正在收看" / "觀看次數：466,899次" / "1.2萬" / "3.4M" -> 數字
    public static func parseCount(_ text: String?) -> Int64 {
        guard let text = text else { return -1 }
        let t = text.replacingOccurrences(of: ",", with: "")
            .replacingOccurrences(of: "，", with: "")
        guard let m = firstMatch("([0-9]+(?:\\.[0-9]+)?)\\s*([萬万億亿KMBkmb]?)", in: t),
              let v0 = Double(m[1]) else { return -1 }
        var v = v0
        switch m[2] {
        case "萬", "万": v *= 10000
        case "億", "亿": v *= 100000000
        case "K", "k": v *= 1000
        case "M", "m": v *= 1000000
        case "B", "b": v *= 1000000000
        default: break
        }
        return Int64(v)
    }

    // "4 小時前" / "5 天前" / "3 個月前" / "2 年前" -> 約略分鐘
    public static func parseAgeMinutes(_ text: String?) -> Int64 {
        guard let text = text, !text.isEmpty else { return -1 }
        let pattern = "([0-9]+)\\s*(分鐘|分|小時|天|週|星期|個月|月|年|minute|hour|day|week|month|year)"
        guard let m = firstMatch(pattern, in: text.lowercased()),
              let n = Int64(m[1]) else { return -1 }
        let unit = m[2]
        if unit.hasPrefix("分") || unit.hasPrefix("minute") { return n }
        if unit.hasPrefix("小時") || unit.hasPrefix("hour") { return n * 60 }
        if unit.hasPrefix("天") || unit.hasPrefix("day") { return n * 1440 }
        if unit.hasPrefix("週") || unit.hasPrefix("星期") || unit.hasPrefix("week") {
            return n * 10080
        }
        if unit.contains("月") || unit.hasPrefix("month") { return n * 43200 }
        return n * 525600
    }

    private static func firstMatch(_ pattern: String, in text: String) -> [String]? {
        guard let re = try? NSRegularExpression(pattern: pattern),
              let m = re.firstMatch(in: text,
                                    range: NSRange(text.startIndex..., in: text))
        else { return nil }
        var out: [String] = []
        for i in 0..<m.numberOfRanges {
            if let r = Range(m.range(at: i), in: text) {
                out.append(String(text[r]))
            } else {
                out.append("")
            }
        }
        return out
    }

    // 排序：0 相關性（伺服器順序）1 收看／觀看人數多→少 2 最新（直播優先）
    public static func sortResults(_ results: [SearchResultItem],
                                   sortIdx: Int) -> [SearchResultItem] {
        switch sortIdx {
        case 1:
            return results.sorted { $0.viewers > $1.viewers }
        case 2:
            return results.sorted {
                if $0.live != $1.live { return $0.live }
                let av = $0.ageMinutes < 0 ? Int64.max : $0.ageMinutes
                let bv = $1.ageMinutes < 0 ? Int64.max : $1.ageMinutes
                return av < bv
            }
        default:
            return results
        }
    }

    // ---------- Twitch 解析 ----------
    // 免金鑰 GraphQL searchFor 回應；integrity check 被擋時由呼叫端以
    // twitchGqlBlocked 判定明講，不假裝無結果。
    public static func twitchGqlBlocked(_ resp: [String: Any]?) -> Bool {
        guard let resp = resp else { return true }
        guard let errors = arr(resp["errors"]) else { return false }
        for e in errors {
            guard let ed = dict(e) else { continue }
            let msg = str(ed["message"])
            let code = str(dict(ed["extensions"])?["code"])
            if msg.contains("integrity") || code.contains("Integrity") { return true }
        }
        return false
    }

    public static func parseTwitchGql(_ resp: [String: Any]?,
                                      liveOnly: Bool) -> SearchPage {
        var page = SearchPage()
        let channels = dict(dict(dict(resp?["data"])?["searchFor"])?["channels"])
        guard let items = arr(channels?["items"]) else { return page }
        for item in items {
            guard let it = dict(item) else { continue }
            let login = str(it["login"])
            if login.isEmpty { continue }
            let stream = dict(it["stream"])
            let live = stream != nil
            if liveOnly && !live { continue }
            var r = SearchResultItem()
            r.platform = "twitch"
            r.id = login
            r.channel = str(it["displayName"]).isEmpty ? login : str(it["displayName"])
            r.live = live
            if let stream = stream {
                r.title = str(stream["title"])
                r.viewers = (stream["viewersCount"] as? NSNumber)?.int64Value ?? -1
                let gameName = str(dict(stream["game"])?["displayName"])
                var parts = ["🔴直播中"]
                if r.viewers >= 0 { parts.append("\(r.viewers) 人正在收看") }
                if !gameName.isEmpty { parts.append(gameName) }
                r.meta = parts.joined(separator: "・")
            } else {
                r.title = r.channel
                r.meta = "未開播"
            }
            if r.title.isEmpty { r.title = r.channel }
            page.results.append(r)
        }
        return page
    }

    // v0.2.2 Twitch 公開目錄解析（免金鑰備援，同步 Android v1.6.15）：
    // streams／game streams edges{node{title viewersCount
    // broadcaster{login displayName} game{displayName}}}。filterKw 非空時
    // 只留標題／頻道／login／分類含關鍵字者（目錄首頁過濾，非全站搜尋）。
    public static func parseTwitchDirectory(_ resp: [String: Any]?,
                                            filterKw: String?) -> SearchPage {
        var page = SearchPage()
        let data = dict(resp?["data"])
        var holder = dict(data?["streams"])
        if holder == nil {
            holder = dict(dict(data?["game"])?["streams"])
        }
        guard let edges = arr(holder?["edges"]) else { return page }
        let kw = (filterKw ?? "").trimmingCharacters(in: .whitespaces)
            .lowercased()
        var seen = Set<String>()
        for edge in edges {
            guard let node = dict(dict(edge)?["node"]) else { continue }
            let bc = dict(node["broadcaster"])
            let login = str(bc?["login"])
            if login.isEmpty || seen.contains(login) { continue }
            seen.insert(login)
            let channel = str(bc?["displayName"]).isEmpty
                ? login : str(bc?["displayName"])
            let title = str(node["title"])
            let gameName = str(dict(node["game"])?["displayName"])
            if !kw.isEmpty {
                let hay = (title + " " + channel + " " + login + " "
                    + gameName).lowercased()
                if !hay.contains(kw) { continue }
            }
            var r = SearchResultItem()
            r.platform = "twitch"
            r.id = login
            r.channel = channel
            r.title = title.isEmpty ? channel : title
            r.live = true
            r.viewers = (node["viewersCount"] as? NSNumber)?.int64Value ?? -1
            var parts = ["🔴直播中"]
            if r.viewers >= 0 { parts.append("\(r.viewers) 人正在收看") }
            if !gameName.isEmpty { parts.append(gameName) }
            r.meta = parts.joined(separator: "・")
            page.results.append(r)
        }
        return page
    }

    // 精確頻道查詢 user(login:)：關鍵字剛好是頻道 login 時命中。
    public static func parseTwitchUser(_ resp: [String: Any]?,
                                       liveOnly: Bool) -> SearchPage {
        var page = SearchPage()
        guard let user = dict(dict(resp?["data"])?["user"]) else {
            return page
        }
        let login = str(user["login"])
        if login.isEmpty { return page }
        let stream = dict(user["stream"])
        let live = stream != nil
        if liveOnly && !live { return page }
        var r = SearchResultItem()
        r.platform = "twitch"
        r.id = login
        r.channel = str(user["displayName"]).isEmpty
            ? login : str(user["displayName"])
        r.live = live
        if let stream = stream {
            r.title = str(stream["title"])
            r.viewers = (stream["viewersCount"] as? NSNumber)?.int64Value ?? -1
            let gameName = str(dict(stream["game"])?["displayName"])
            var parts = ["🔴直播中"]
            if r.viewers >= 0 { parts.append("\(r.viewers) 人正在收看") }
            if !gameName.isEmpty { parts.append(gameName) }
            r.meta = parts.joined(separator: "・")
        } else {
            r.title = r.channel
            r.meta = "未開播"
        }
        if r.title.isEmpty { r.title = r.channel }
        page.results.append(r)
        return page
    }

    // 官方 Helix search/channels 回應（使用者自建 Client ID＋登入 token；
    // 與發言共用同一 token，搜尋不需額外 scope）
    public static func parseTwitchHelix(_ resp: [String: Any]?,
                                        liveOnly: Bool) -> SearchPage {
        var page = SearchPage()
        if let data = arr(resp?["data"]) {
            for item in data {
                guard let it = dict(item) else { continue }
                let login = str(it["broadcaster_login"])
                if login.isEmpty { continue }
                let live = (it["is_live"] as? Bool) ?? false
                if liveOnly && !live { continue }
                var r = SearchResultItem()
                r.platform = "twitch"
                r.id = login
                r.channel = str(it["display_name"])
                r.title = str(it["title"])
                if r.title.isEmpty { r.title = r.channel }
                r.live = live
                let game = str(it["game_name"])
                var parts = [live ? "🔴直播中" : "未開播"]
                if !game.isEmpty { parts.append(game) }
                r.meta = parts.joined(separator: "・")
                page.results.append(r)
            }
        }
        let cursor = str(dict(resp?["pagination"])?["cursor"])
        if !cursor.isEmpty { page.continuation = cursor }
        return page
    }

    // 官方 YouTube Data API search.list 回應（使用者選填 API 金鑰備援）
    public static func parseYouTubeDataApi(_ resp: [String: Any]?) -> SearchPage {
        var page = SearchPage()
        if let items = arr(resp?["items"]) {
            for item in items {
                guard let it = dict(item) else { continue }
                let videoId = str(dict(it["id"])?["videoId"])
                if videoId.isEmpty { continue }
                let snippet = dict(it["snippet"])
                var r = SearchResultItem()
                r.platform = "youtube"
                r.id = videoId
                r.title = str(snippet?["title"])
                r.channel = str(snippet?["channelTitle"])
                let liveState = str(snippet?["liveBroadcastContent"])
                r.live = liveState == "live"
                r.meta = r.live ? "🔴直播中"
                    : (liveState == "upcoming" ? "即將直播" : "")
                if r.title.isEmpty { r.title = "（無標題）" }
                page.results.append(r)
            }
        }
        let next = str(resp?["nextPageToken"])
        if !next.isEmpty { page.continuation = next }
        return page
    }

    // 搜尋歷史：新關鍵字放最前、去重、上限 10。
    public static func mergeHistory(_ history: [String], _ keyword: String) -> [String] {
        var out: [String] = []
        let kw = keyword.trimmingCharacters(in: .whitespaces)
        if !kw.isEmpty { out.append(kw) }
        for h in history {
            let t = h.trimmingCharacters(in: .whitespaces)
            if !t.isEmpty && !out.contains(t) && out.count < 10 { out.append(t) }
        }
        return out
    }
}

// ---------- 登入發言（官方 OAuth，自建 Client ID） ----------
public enum ChatAuthCore {
    public static let googleScope =
        "https://www.googleapis.com/auth/youtube.force-ssl"
    public static let twitchScope = "user:write:chat"
    public static let bundleId = "com.ailivetranslate.mac"

    public static func enc(_ s: String) -> String {
        var allowed = CharacterSet.alphanumerics
        allowed.insert(charactersIn: "-._~")
        return s.addingPercentEncoding(withAllowedCharacters: allowed) ?? s
    }

    // iOS 用戶端回呼 scheme：com.googleusercontent.apps.<Client ID 前段>。
    // Client ID 格式 <前段>.apps.googleusercontent.com 時才成立。
    public static func reversedClientScheme(_ clientId: String) -> String? {
        let suffix = ".apps.googleusercontent.com"
        guard clientId.hasSuffix(suffix) else { return nil }
        let head = String(clientId.dropLast(suffix.count))
        if head.isEmpty { return nil }
        return "com.googleusercontent.apps.\(head)"
    }

    public static func googleRedirectURI(_ clientId: String) -> String? {
        guard let scheme = reversedClientScheme(clientId) else { return nil }
        return "\(scheme):/oauth2redirect"
    }

    public static func googleAuthURL(clientId: String, challenge: String,
                                     state: String) -> String? {
        guard let redirect = googleRedirectURI(clientId) else { return nil }
        return "https://accounts.google.com/o/oauth2/v2/auth"
            + "?client_id=\(enc(clientId))"
            + "&redirect_uri=\(enc(redirect))"
            + "&response_type=code"
            + "&scope=\(enc(googleScope))"
            + "&code_challenge=\(enc(challenge))"
            + "&code_challenge_method=S256"
            + "&state=\(enc(state))"
    }

    // iOS 用戶端 token 交換：PKCE，無 client secret。
    public static func googleTokenBody(clientId: String, code: String,
                                       verifier: String) -> String? {
        guard let redirect = googleRedirectURI(clientId) else { return nil }
        return "client_id=\(enc(clientId))"
            + "&code=\(enc(code))"
            + "&code_verifier=\(enc(verifier))"
            + "&grant_type=authorization_code"
            + "&redirect_uri=\(enc(redirect))"
    }

    public static func googleRefreshBody(clientId: String,
                                         refreshToken: String) -> String {
        "client_id=\(enc(clientId))"
            + "&refresh_token=\(enc(refreshToken))"
            + "&grant_type=refresh_token"
    }

    // 授權回呼 URL 解析：回傳 (code, state, error)，缺項為空字串。
    public static func parseCallback(_ url: URL) -> (code: String, state: String,
                                                     error: String) {
        let items = URLComponents(url: url, resolvingAgainstBaseURL: false)?
            .queryItems ?? []
        func value(_ name: String) -> String {
            items.first { $0.name == name }?.value ?? ""
        }
        return (value("code"), value("state"), value("error"))
    }

    // ---------- Twitch device code flow ----------
    public static func twitchDeviceBody(clientId: String) -> String {
        "client_id=\(enc(clientId))&scopes=\(enc(twitchScope))"
    }

    public static func twitchDeviceTokenBody(clientId: String,
                                             deviceCode: String) -> String {
        "client_id=\(enc(clientId))"
            + "&device_code=\(enc(deviceCode))"
            + "&grant_type=\(enc("urn:ietf:params:oauth:grant-type:device_code"))"
    }

    public static func twitchRefreshBody(clientId: String,
                                         refreshToken: String) -> String {
        "client_id=\(enc(clientId))"
            + "&refresh_token=\(enc(refreshToken))"
            + "&grant_type=refresh_token"
    }

    // ---------- 送出請求組裝 ----------
    // YouTube Data API v3 liveChatMessages.insert（part=snippet）
    public static func youtubeInsertBody(liveChatId: String,
                                         text: String) -> [String: Any] {
        ["snippet": [
            "liveChatId": liveChatId,
            "type": "textMessageEvent",
            "textMessageDetails": ["messageText": text],
        ]]
    }

    // videos.list 回應取 activeLiveChatId（無直播聊天回 nil）
    public static func activeLiveChatId(_ videosList: [String: Any]?) -> String? {
        guard let items = videosList?["items"] as? [Any],
              let first = items.first as? [String: Any],
              let details = first["liveStreamingDetails"] as? [String: Any],
              let id = details["activeLiveChatId"] as? String,
              !id.isEmpty else { return nil }
        return id
    }

    // Twitch Helix Send Chat Message
    public static func twitchSendBody(broadcasterId: String, senderId: String,
                                      message: String) -> [String: Any] {
        ["broadcaster_id": broadcasterId,
         "sender_id": senderId,
         "message": message]
    }

    // Helix users 回應取第一筆 id
    public static func helixUserId(_ users: [String: Any]?) -> String? {
        guard let data = users?["data"] as? [Any],
              let first = data.first as? [String: Any],
              let id = first["id"] as? String,
              !id.isEmpty else { return nil }
        return id
    }

    // Helix send 回應：data[0].is_sent / drop_reason（送出成功回 nil）
    public static func twitchDropReason(_ resp: [String: Any]?) -> String? {
        guard let data = resp?["data"] as? [Any],
              let first = data.first as? [String: Any] else {
            return "回應格式異常"
        }
        if (first["is_sent"] as? Bool) ?? false { return nil }
        let msg = ((first["drop_reason"] as? [String: Any])?["message"] as? String) ?? ""
        return msg.isEmpty
            ? "訊息被 Twitch 丟棄（慢速模式／追隨者限定／封鎖詞等）" : msg
    }

    // ---------- 免登入複製貼上：官方 App 深連結 ----------
    // 深連結開啟官方 App 到該直播；App 未安裝／失敗退回瀏覽器（web）。
    public static func officialAppLinks(youtubeId: String?,
                                        twitchChannel: String?)
        -> (app: String, web: String)? {
        if let id = youtubeId {
            return ("youtube://watch?v=\(id)",
                    "https://www.youtube.com/watch?v=\(id)")
        }
        if let ch = twitchChannel {
            return ("twitch://stream/\(ch)", "https://www.twitch.tv/\(ch)")
        }
        return nil
    }

    // ---------- 錯誤分類（白話原因＋下一步） ----------
    public static func classifySendError(platform: String, httpCode: Int,
                                         body: String) -> String {
        let low = body.lowercased()
        if httpCode == 401 || low.contains("invalid_grant")
            || low.contains("unauthorized") || low.contains("invalid token") {
            return "登入已失效或權限不足（HTTP \(httpCode)）。下一步：到發言設定重新登入\(platform)。"
        }
        if low.contains("quota") || low.contains("ratelimitexceeded")
            || low.contains("rate limit") || httpCode == 429 {
            return "\(platform) 配額／速率限制（HTTP \(httpCode)）。下一步：稍等再送；YouTube Data API 每日配額用完需等重置或到 Google Cloud 申請提高配額。"
        }
        if low.contains("livechatdisabled") || low.contains("chat is disabled")
            || low.contains("live chat is disabled") {
            return "這場直播聊天室已關閉，無法發言。下一步：換一場聊天開啟的直播。"
        }
        if low.contains("livechatnotfound") || low.contains("livechatended")
            || low.contains("not found") {
            return "找不到進行中的聊天室（直播可能已結束）。下一步：確認直播進行中後重送。"
        }
        if low.contains("forbidden") || httpCode == 403 {
            return "被拒絕（HTTP 403）：可能會員限定聊天、慢速模式、需訂閱／追隨一段時間、或帳號被禁言。下一步：確認聊天室發言資格後再送。"
        }
        if low.contains("slow") || low.contains("follower")
            || low.contains("subscriber") {
            return "聊天室有限制（慢速模式／追隨者或訂閱者限定）。下一步：等冷卻時間或符合資格後再送。"
        }
        if httpCode >= 500 {
            return "\(platform) 伺服器錯誤（HTTP \(httpCode)）。下一步：稍後重送。"
        }
        let detail = body.isEmpty ? "" : "：\(String(body.prefix(160)))"
        return "\(platform) 發送失敗（HTTP \(httpCode)）\(detail)。下一步：確認登入狀態與直播進行中後重送。"
    }

    public static func mask(_ secret: String) -> String {
        if secret.isEmpty { return "（未設定）" }
        if secret.count <= 6 { return "••••••" }
        return String(secret.prefix(3)) + "••••" + String(secret.suffix(2))
    }

    // ---------- 逐步引導精靈文案 ----------
    // 一般用戶不知道 Client ID 是什麼：一步一畫面、白話說明、每步有
    // 開啟主控台按鈕與要填的值一鍵複製、完成打勾、最後登入＋測試連線。
    // Google 與 Twitch 分開引導；不內建共用 Client ID 冒充已設定
    // （共用 ID 會被濫用／配額共用且違反平台政策，必須用自己的免費用戶端）。
    // iOS 差異：Google 用「iOS」類型用戶端（填 bundle ID、無 secret），
    // 不是 Android 的桌面類型＋loopback。
    public struct WizardStep {
        public var title: String
        public var body: String
        public var openLabel: String?
        public var openURL: String?
        public var copies: [(label: String, value: String)]
        public var input: Int  // 0 無 1 Google ID 2 Twitch ID 3 登入＋測試

        public init(title: String, body: String, openLabel: String? = nil,
                    openURL: String? = nil,
                    copies: [(label: String, value: String)] = [],
                    input: Int = 0) {
            self.title = title
            self.body = body
            self.openLabel = openLabel
            self.openURL = openURL
            self.copies = copies
            self.input = input
        }
    }

    // 裝置名依平台：macOS 複製核心時文案不可寫「手機」。
    public static var deviceNoun: String {
        #if os(macOS)
        return "這台 Mac"
        #else
        return "你手機"
        #endif
    }
    // Google 用戶端類型說明（設定頁與引導共用）：iOS 與 macOS 版
    // 都用「iOS」類型用戶端＋Bundle ID＋PKCE＋reversed client ID
    // 回呼（無 secret）；桌面類型＋loopback 是 Windows／Android 版
    // 的路，填到本版會登入失敗。macOS 不是選「桌面應用程式」。
    public static var googleClientTypeNote: String {
        "Google 用戶端要選「iOS」類型並填 Bundle ID \(bundleId)"
        + "（無 Client Secret、不用填 redirect URI）；不要選"
        + "「桌面應用程式」（那是電腦桌面版 loopback 登入用的，"
        + "填到本版會登入失敗）。"
    }

    // ---------- 登入入口狀態（v0.1.6 盤點：無死按鈕） ----------
    // 每個登入按鈕按下必須有可見結果；此純邏輯決定介面
    // 顯示的下一步文案，iOS／macOS 鏡像共用。
    public struct LoginEntryState: Equatable {
        public var configured: Bool
        public var loggedIn: Bool
        public var nextStep: String
    }
    public static func clientIdProblem(platform: String,
                                       clientId: String)
        -> String? {
        let id = clientId.trimmingCharacters(
            in: .whitespacesAndNewlines)
        if platform == "google" {
            if id.isEmpty {
                return "尚未設定 Google Client ID，所以還不能"
                    + "登入（不是按鈕壞掉）。下一步：照逐步"
                    + "引導建立「iOS」類型用戶端（Bundle ID "
                    + "填 \(bundleId)），把 Client ID 貼回來"
                    + "再登入；不想設定可用免登入複製貼上發言。"
            }
            if reversedClientScheme(id) == nil {
                return "Google Client ID 格式不對：iOS 類型"
                    + "用戶端的 ID 以 .apps.googleusercontent.com"
                    + " 結尾。下一步：確認建立時選「iOS」類型"
                    + "（不要選桌面應用程式）、Bundle ID 填 "
                    + "\(bundleId)，重新複製 Client ID 貼回來。"
            }
            return nil
        }
        if id.isEmpty {
            return "尚未設定 Twitch Client ID，所以還不能登入"
                + "（不是按鈕壞掉）。下一步：照逐步引導在 "
                + "Twitch 開發者主控台註冊應用程式，把 "
                + "Client ID 貼回來再登入；不想設定可用免"
                + "登入複製貼上發言、搜尋走公開目錄。"
        }
        if id.count < 10 || id.contains(" ") {
            return "Twitch Client ID 看起來不完整。下一步："
                + "回開發者主控台複製完整的「用戶端 ID」"
                + "（不需要 Client Secret）再貼回來。"
        }
        return nil
    }
    public static func loginEntryState(platform: String,
                                       clientId: String,
                                       loggedIn: Bool)
        -> LoginEntryState {
        let problem = clientIdProblem(
            platform: platform, clientId: clientId)
        if let problem {
            return LoginEntryState(
                configured: false, loggedIn: false,
                nextStep: problem)
        }
        if loggedIn {
            return LoginEntryState(
                configured: true, loggedIn: true,
                nextStep: "已登入：可直接發言"
                    + (platform == "twitch"
                       ? "，搜尋走官方完整搜尋" : "")
                    + "；可測試連線或登出（清除本機 token）。")
        }
        return LoginEntryState(
            configured: true, loggedIn: false,
            nextStep: platform == "google"
                ? "Client ID 已設定，按「Google 登入」開啟"
                    + "系統授權頁（iOS 類型用戶端，macOS "
                    + "尚未真機驗證）。"
                : "Client ID 已設定，按「Twitch 登入」取得"
                    + "裝置代碼並開啟啟用頁。")
    }

    public static func wizardSteps(platform: String) -> [WizardStep] {
        if platform == "google" {
            return [
                WizardStep(
                    title: "先講清楚：為什麼要自己設定？",
                    body: "讀聊天不用登入；想在 App 裡直接發言，Google 要求每個 App 用自己的「用戶端 ID」（Client ID）證明身分。\n\n這是免費的，不用付費、不用信用卡，只需做一次，約 5～10 分鐘。App 不能內建共用 ID（會被濫用、配額共用、可能被 Google 封鎖），所以要你用自己的 Google 帳號建一個。\n\n不想設定也沒關係：發言框的「複製譯文／複製並開啟官方 App」免登入就能用（複製貼上到官方 App 聊天室）。\n\n準備好就按下一步，中途可關閉，下次會接著上次進度。",
                    openLabel: "開啟 Google Cloud Console",
                    openURL: "https://console.cloud.google.com/"),
                WizardStep(
                    title: "建立一個專案",
                    body: "1. 按下方按鈕開啟「建立專案」頁（要用你自己的 Google 帳號登入）。\n2. 專案名稱貼上下面複製的值（或自己取也行）。\n3. 按「建立」，等幾秒專案建好。\n4. 確認畫面上方選的是這個新專案。",
                    openLabel: "開啟建立專案頁",
                    openURL: "https://console.cloud.google.com/projectcreate",
                    copies: [("專案名稱", "AITranslator Chat")]),
                WizardStep(
                    title: "啟用 YouTube Data API v3",
                    body: "1. 按下方按鈕開啟 YouTube Data API v3 頁面。\n2. 確認上方專案是剛建的那個。\n3. 按「啟用」（Enable）。\n\n這是讓 App 能用官方方式送聊天訊息的開關，免費額度一般發言用不完。",
                    openLabel: "開啟 YouTube Data API v3 頁",
                    openURL: "https://console.cloud.google.com/apis/library/youtube.googleapis.com"),
                WizardStep(
                    title: "設定 OAuth 同意畫面＋加入自己為測試使用者",
                    body: "1. 按下方按鈕開啟同意畫面設定。\n2. User Type 選「外部」（External），按建立。\n3. 應用程式名稱貼下面複製的值；支援電子郵件與開發人員聯絡資訊填你自己的信箱。\n4. 範圍（Scopes）可跳過不加（App 登入時會自己要求下面這個權限，只用於送聊天訊息）。\n5. 最重要：到「測試使用者」把你自己的 Google 帳號加進去，否則登入會被擋。\n6. 儲存完成。",
                    openLabel: "開啟 OAuth 同意畫面設定",
                    openURL: "https://console.cloud.google.com/apis/credentials/consent",
                    copies: [("應用程式名稱", "愛翻譯聊天發言"),
                             ("權限 scope（核對用）", googleScope)]),
                WizardStep(
                    title: "建立 OAuth 用戶端 ID（iOS 類型）",
                    body: "1. 按下方按鈕開啟「憑證」頁。\n2. 按「建立憑證」→「OAuth 用戶端 ID」。\n3. 應用程式類型選「iOS」，這一步選錯會登入失敗（不要選桌面應用程式；macOS 版也一樣選「iOS」類型＋本 App 的 Bundle ID）。\n4. 名稱貼下面複製的值。\n5. Bundle ID 欄位貼下面複製的值（本 App 的識別碼，必須一字不差）。\n6. 按建立，畫面會顯示 Client ID，下一步貼回 App。\n\niOS 類型沒有 Client Secret，不用填 redirect URI，App 登入後會自動跳回來。",
                    openLabel: "開啟憑證頁",
                    openURL: "https://console.cloud.google.com/apis/credentials",
                    copies: [("用戶端名稱", "愛翻譯聊天發言"),
                             ("Bundle ID", bundleId)]),
                WizardStep(
                    title: "把 Client ID 貼回來",
                    body: "把上一步畫面顯示的 Client ID 貼到下面欄位，按「儲存」。\n\nClient ID 通常以 .apps.googleusercontent.com 結尾。只存在\(deviceNoun)裡，不會上傳，也不要貼給任何人。",
                    input: 1),
                WizardStep(
                    title: "登入＋測試連線",
                    body: "1. 按「登入 Google／YouTube」，會開啟系統授權頁用你的帳號授權（只要求送聊天訊息的權限）。\n2. 授權後自動回到 App。\n3. 按「測試連線」確認登入有效。\n\n完成後就能在聊天面板直接送出訊息；免登入複製貼上也還是可以用。",
                    input: 3),
            ]
        }
        return [
            WizardStep(
                title: "先講清楚：為什麼要自己設定？",
                body: "讀聊天不用登入；想在 App 裡直接發言、或用官方完整搜尋（Twitch 全站搜尋），Twitch 要求每個 App 用自己的「用戶端 ID」（Client ID）證明身分。\n\n免費、不用信用卡、不用 secret，只需做一次，約 3 分鐘。App 不能內建共用 ID（會被濫用、可能被 Twitch 封鎖），所以要你用自己的 Twitch 帳號建一個。登入後發言與搜尋共用同一個登入，只要求送聊天訊息的權限（搜尋不需額外權限）。\n\n不想設定也沒關係：發言框的「複製譯文／複製並開啟官方 App」免登入就能用；搜尋未登入時走免金鑰公開目錄（非全站搜尋，介面會明講）。",
                openLabel: "開啟 Twitch 開發者主控台",
                openURL: "https://dev.twitch.tv/console/apps"),
            WizardStep(
                title: "註冊一個應用程式",
                body: "1. 按下方按鈕開啟註冊頁（用你的 Twitch 帳號登入，需先完成信箱驗證）。\n2. 名稱貼下面複製的值（若說名稱已被使用，後面加幾個數字）。\n3. OAuth 重新導向 URL 貼下面複製的值（表格必填；本 App 用裝置代碼登入，實際不會用到它）。\n4. 類別選 Chat Bot 或 Application Integration。\n5. 通過驗證後按「建立」。",
                openLabel: "開啟註冊應用程式頁",
                openURL: "https://dev.twitch.tv/console/apps/register",
                copies: [("應用程式名稱", "愛翻譯聊天發言"),
                         ("OAuth 重新導向 URL", "http://localhost")]),
            WizardStep(
                title: "複製 Client ID",
                body: "1. 回到應用程式清單，點剛建的那個「管理」。\n2. 複製「用戶端 ID」（Client ID）那串英數字。\n3. 不需要 Client Secret，不要按產生 secret。\n\n登入時 App 只要求下面這個權限（送聊天訊息）。",
                openLabel: "開啟應用程式清單",
                openURL: "https://dev.twitch.tv/console/apps",
                copies: [("權限 scope（核對用）", twitchScope)]),
            WizardStep(
                title: "把 Client ID 貼回來",
                body: "把 Client ID 貼到下面欄位，按「儲存」。\n\n只存在\(deviceNoun)裡，不會上傳。",
                input: 2),
            WizardStep(
                title: "登入＋測試連線",
                body: "1. 按「登入 Twitch」，App 會顯示代碼並開啟 twitch.tv/activate。\n2. 輸入代碼授權（只要求送聊天訊息的權限，搜尋共用這個登入、不需額外權限）。\n3. 回到 App 按「測試連線」確認登入有效。\n\n完成後就能在聊天面板直接送出訊息，搜尋也會改走官方完整搜尋（可分頁）；免登入複製貼上也還是可以用。登出會清除\(deviceNoun)裡保存的登入 token。",
                input: 3),
        ]
    }
}
