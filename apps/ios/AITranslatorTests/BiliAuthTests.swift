import XCTest
@testable import AITranslator

// v0.4.5 Bilibili QR 掃碼登入：狀態機（generate／poll
// 86101・86090・0・86038）、session 解析與 Keychain
// 儲存／清除。測試用假值，不輸出任何 session 值；
// 真帳號掃碼與真機未驗證（使用者無 iPhone）。
final class BiliAuthTests: XCTestCase {

    func testParseGenerate() {
        let parsed = BiliAuthCore.parseGenerate([
            "code": 0,
            "data": ["url": "https://passport.bilibili.com/x",
                     "qrcode_key": "fake-key"],
        ])
        XCTAssertEqual(parsed?.key, "fake-key")
        XCTAssertNil(BiliAuthCore.parseGenerate(["code": -1]))
        XCTAssertNil(BiliAuthCore.parseGenerate(nil))
    }

    func testPollStateMachine() {
        func poll(_ code: Int) -> BiliAuthCore.PollOutcome {
            BiliAuthCore.parsePoll(
                ["code": 0, "data": ["code": code,
                                     "url": "https://example.invalid/?x=1",
                                     "message": ""]])
        }
        XCTAssertEqual(poll(86101), .waitingScan)
        XCTAssertEqual(poll(86090), .scannedWaitingConfirm)
        XCTAssertEqual(poll(86038), .expired)
        if case .success = poll(0) {} else {
            XCTFail("code 0 應為成功")
        }
        if case .failed = poll(99999) {} else {
            XCTFail("未知 code 應為失敗白話")
        }
        if case .failed = BiliAuthCore.parsePoll(nil) {} else {
            XCTFail("空回應應為失敗白話")
        }
    }

    func testStateLabelsPlain() {
        XCTAssertTrue(BiliQrState.waitingScan(secondsLeft: 179)
            .label.contains("179"))
        XCTAssertTrue(BiliQrState.scannedWaitingConfirm(secondsLeft: 60)
            .label.contains("確認登入"))
        XCTAssertTrue(BiliQrState.expired.label.contains("重新產生"))
        XCTAssertEqual(BiliAuthCore.qrLifetimeSeconds, 180)
    }

    func testParseSessionFromURLAndCookies() {
        // 假值僅驗解析，不輸出
        let session = BiliAuthCore.parseSession(
            fromSuccessURL: "https://www.bilibili.com/?SESSDATA=fake-a"
                + "&bili_jct=fake-b&DedeUserID=123&sid=fake-c")
        XCTAssertNotNil(session)
        XCTAssertTrue(session?.isUsable == true)
        XCTAssertTrue(session?.cookieHeader
            .contains("SESSDATA=") == true)
        let fromCookie = BiliAuthCore.parseSession(
            fromSuccessURL: "",
            setCookieHeaders: ["SESSDATA=fake-a; Path=/; HttpOnly",
                               "bili_jct=fake-b; Path=/"])
        XCTAssertTrue(fromCookie?.isUsable == true)
        XCTAssertNil(BiliAuthCore.parseSession(fromSuccessURL: ""))
    }

    @MainActor
    func testSessionKeychainSaveAndClear() {
        let auth = BiliAuthService()
        // 先清乾淨，避免受先前狀態影響
        auth.logout()
        XCTAssertFalse(auth.isLoggedIn)
        var session = BiliAuthCore.Session()
        session.sessdata = "fake-session-for-test"
        session.biliJct = "fake-csrf-for-test"
        session.dedeUserId = "123"
        XCTAssertTrue(auth.saveSession(session))
        XCTAssertTrue(auth.isLoggedIn)
        XCTAssertNotNil(auth.cookieHeader())
        XCTAssertNotNil(auth.csrfToken())
        auth.logout()
        XCTAssertFalse(auth.isLoggedIn)
        XCTAssertNil(auth.cookieHeader())
        XCTAssertNil(auth.csrfToken())
        XCTAssertTrue(auth.statusText.contains("已清除"))
    }

    // v0.4.9 播放器 cookie 欄位＋host 檢查＋hdslb 放行＋buvid
    func testWebViewCookiesAndHosts() {
        var s = BiliAuthCore.Session()
        s.sessdata = "fake"; s.biliJct = "j"; s.dedeUserId = "1"
        XCTAssertEqual(s.webViewCookies.map { $0.name },
                       ["SESSDATA", "bili_jct", "DedeUserID"])
        XCTAssertTrue(BilibiliCore.isBilibiliHost(
            URL(string: "https://api.bilibili.com/x")!))
        XCTAssertFalse(BilibiliCore.isBilibiliHost(
            URL(string: "https://evilbilibili.com/x")!))
        XCTAssertTrue(BilibiliCore.subtitleFileAllowedHost(
            "https://aisubtitle.hdslb.com/a.json"))
        XCTAssertFalse(BilibiliCore.subtitleFileAllowedHost(
            "https://evilhdslb.com/a.json"))
        XCTAssertFalse(BilibiliCore.subtitleFileAllowedHost(
            "http://aisubtitle.hdslb.com/a.json"))
        let buvid = BilibiliCore.parseBuvid(
            ["data": ["b_3": "B3", "b_4": "B4"]])
        XCTAssertEqual(buvid?.b3, "B3")
        XCTAssertEqual(BilibiliCore.buvidCookieHeader(b3: "B3", b4: "B4"),
                       "buvid3=B3; buvid4=B4")
    }

    func testRiskNoteMentionsUnofficialEndpoint() {
        XCTAssertTrue(BiliAuthCore.riskNote
            .contains("非官方文件端點"))
        XCTAssertTrue(BiliAuthCore.riskNote.contains("Keychain"))
        XCTAssertTrue(BiliAuthCore.riskNote
            .contains("只送往 bilibili.com"))
    }
}
