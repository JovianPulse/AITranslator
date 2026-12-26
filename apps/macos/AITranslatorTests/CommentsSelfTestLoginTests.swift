import XCTest
@testable import AITranslator

// v0.1.6：影片留言解析／翻譯判定、一鍵自我測試判定、
// 翻面模式、登入入口狀態（無死按鈕）。與 iOS 鏡像共用
// 邏輯的測試；macOS 介面形態差異不在此測。
final class CommentsCoreTests: XCTestCase {
    private func json(_ s: String) -> [String: Any] {
        LiveChatCore.parseJSON(Data(s.utf8)) ?? [:]
    }

    func testYouTubeEntityCommentsAndSortTokens() {
        let resp = json("""
        {"frameworkUpdates":{"entityBatchUpdate":{"mutations":[
          {"entityKey":"k1","payload":{"commentEntityPayload":{
            "key":"k1",
            "properties":{"commentId":"c1",
              "content":{"content":"すごい！"},
              "publishedTime":"2 days ago"},
            "author":{"displayName":"@fan"},
            "toolbar":{"likeCountNotliked":"1.2K",
                       "replyCount":"3"}}}}
        ]}},
         "onResponseReceivedEndpoints":[
          {"reloadContinuationItemsCommand":{"continuationItems":[
            {"commentsHeaderRenderer":{
              "countText":{"simpleText":"123 則留言"},
              "sortMenu":{"sortFilterSubMenuRenderer":{
                "subMenuItems":[
                  {"title":"熱門","serviceEndpoint":{
                    "continuationCommand":{"token":"HOT"}}},
                  {"title":"最新","serviceEndpoint":{
                    "continuationCommand":{"token":"NEW"}}}
                ]}}}},
            {"commentThreadRenderer":{
              "commentViewModel":{"commentViewModel":{
                "commentId":"c1","commentKey":"k1"}},
              "replies":{"commentRepliesRenderer":{
                "contents":[{"continuationItemRenderer":{
                  "continuationEndpoint":{
                    "continuationCommand":{
                      "token":"REPLIES"}}}}]}}}},
            {"continuationItemRenderer":{
              "continuationEndpoint":{"continuationCommand":{
                "token":"NEXTPAGE"}}}}
          ]}}
         ]}
        """)
        let page = CommentsCore.parseYouTubeComments(resp)
        XCTAssertEqual(page.comments.count, 1)
        XCTAssertEqual(page.comments.first?.author, "@fan")
        XCTAssertEqual(page.comments.first?.text, "すごい！")
        XCTAssertEqual(page.comments.first?.likeText, "1.2K")
        XCTAssertEqual(page.comments.first?.replyCount, 3)
        XCTAssertEqual(page.comments.first?.replyToken, "REPLIES")
        XCTAssertEqual(page.nextToken, "NEXTPAGE")
        XCTAssertEqual(page.sortTokens[.hot], "HOT")
        XCTAssertEqual(page.sortTokens[.newest], "NEW")
        XCTAssertEqual(page.totalText, "123 則留言")
    }

    func testYouTubeOldRendererPinned() {
        let resp = json("""
        {"onResponseReceivedEndpoints":[
          {"appendContinuationItemsAction":{"continuationItems":[
            {"commentThreadRenderer":{"comment":{
              "commentRenderer":{
                "commentId":"old1",
                "authorText":{"simpleText":"@owner"},
                "contentText":{"runs":[{"text":"置頂說明"}]},
                "publishedTimeText":{"simpleText":"1 週前"},
                "voteCount":{"simpleText":"42"},
                "replyCount":2,
                "pinnedCommentBadge":{
                  "pinnedCommentBadgeRenderer":{}}}}}}
          ]}}
        ]}
        """)
        let page = CommentsCore.parseYouTubeComments(resp)
        XCTAssertEqual(page.comments.first?.pinned, true)
        XCTAssertEqual(page.comments.first?.text, "置頂說明")
        XCTAssertNil(page.nextToken)
    }

    func testYouTubeInitialDisabledAndToken() {
        let disabled = json("""
        {"contents":[{"itemSectionRenderer":{
          "targetId":"comment-item-section",
          "contents":[{"messageRenderer":{"text":{
            "runs":[{"text":"Comments are turned off."}]}}}]}}]}
        """)
        let r1 = CommentsCore.parseYouTubeInitial(disabled)
        XCTAssertTrue(r1.disabled)
        XCTAssertNil(r1.token)
        let enabled = json("""
        {"contents":[{"itemSectionRenderer":{
          "targetId":"comment-item-section",
          "contents":[{"continuationItemRenderer":{
            "continuationEndpoint":{"continuationCommand":{
              "token":"INIT"}}}}]}}]}
        """)
        let r2 = CommentsCore.parseYouTubeInitial(enabled)
        XCTAssertEqual(r2.token, "INIT")
        XCTAssertFalse(r2.disabled)
    }

    func testBilibiliCommentsPinnedCursorReplies() {
        let root = json("""
        {"code":0,"data":{
          "cursor":{"is_end":false,"next":2,"all_count":99,
            "pagination_reply":{"next_offset":"off2"}},
          "top":{"upper":{
            "rpid":10,"member":{"uname":"UP主"},
            "content":{"message":"置顶说明"},
            "like":100,"ctime":1700000000,"rcount":1,
            "reply_control":{"time_desc":"1天前"}}},
          "replies":[
            {"rpid":11,"member":{"uname":"观众"},
             "content":{"message":"太好看了"},
             "like":5,"ctime":1700000100,"rcount":2,
             "reply_control":{"time_desc":"2小時前"},
             "replies":[
               {"rpid":12,"member":{"uname":"路人"},
                "content":{"message":"同意"},
                "like":1,"ctime":1700000200,"rcount":0}]}
          ]}}
        """)
        let page = CommentsCore.parseBilibiliComments(root)
        XCTAssertEqual(page.comments.count, 2)
        XCTAssertEqual(page.comments.first?.pinned, true)
        XCTAssertEqual(page.comments.first?.author, "UP主")
        XCTAssertEqual(page.biliNext, 2)
        XCTAssertEqual(page.biliOffset, "off2")
        XCTAssertEqual(page.biliAllCount, 99)
        XCTAssertEqual(page.comments.last?.replies.count, 1)
        XCTAssertEqual(page.comments.last?.rootId, 11)
        // URL 模式：熱門 mode=3、最新 mode=2、oid=aid
        XCTAssertTrue(CommentsCore.biliCommentsURL(
            aid: 123, sort: .hot, next: 0, offset: nil)
            .contains("oid=123"))
        XCTAssertTrue(CommentsCore.biliCommentsURL(
            aid: 123, sort: .hot, next: 0, offset: nil)
            .contains("mode=3"))
        XCTAssertTrue(CommentsCore.biliCommentsURL(
            aid: 123, sort: .newest, next: 0, offset: nil)
            .contains("mode=2"))
        XCTAssertTrue(CommentsCore.biliRepliesURL(
            aid: 123, root: 11, page: 1).contains("root=11"))
    }

    func testBilibiliDisabledNullReplies() {
        let root = json("""
        {"code":0,"data":{"cursor":{"is_end":true,
          "all_count":0},"replies":null}}
        """)
        let page = CommentsCore.parseBilibiliComments(root)
        XCTAssertTrue(page.comments.isEmpty)
        XCTAssertTrue(page.disabled)
    }

    func testCommentTranslateDecision() {
        // 繁中不重翻
        XCTAssertEqual(CommentsCore.decision(
            text: "這支影片真的很好看", targetLang: "zh-TW"),
            .originalOnly)
        // 簡體本地轉繁（不送後端）
        if case .convertSimplified(let out) =
            CommentsCore.decision(
                text: "这个视频真好看", targetLang: "zh-TW") {
            XCTAssertTrue(out.contains("這"), out)
            XCTAssertFalse(out.contains("这个"), out)
        } else {
            XCTFail("簡體應本地轉繁")
        }
        // 日文送翻譯
        XCTAssertEqual(CommentsCore.decision(
            text: "すごいですね", targetLang: "zh-TW"),
            .translate)
        // 純表情不翻
        XCTAssertEqual(CommentsCore.decision(
            text: "😀😀😀", targetLang: "zh-TW"), .originalOnly)
        // 去重
        XCTAssertEqual(CommentsCore.uniqueTexts(
            ["a", "b", "a", "c", "b"]), ["a", "b", "c"])
    }
}

final class SelfTestCoreTests: XCTestCase {
    func testSimilarityAndPass() {
        let ja = SelfTestCore.japaneseSample
        XCTAssertGreaterThan(SelfTestCore.similarity(
            "こんにちは今日はいい天気ですね", ja.expected), 0.8)
        XCTAssertTrue(SelfTestCore.recognitionPassed(
            recognized: "こんにちは、今日はいい天気ですね",
            sample: ja))
        XCTAssertFalse(SelfTestCore.recognitionPassed(
            recognized: "全然違う文章です", sample: ja))
        XCTAssertFalse(SelfTestCore.recognitionPassed(
            recognized: "", sample: ja))
        let zh = SelfTestCore.chineseSample
        XCTAssertTrue(SelfTestCore.recognitionPassed(
            recognized: "你好今天天氣很好", sample: zh))
    }
    func testVerdicts() {
        XCTAssertEqual(SelfTestCore.verdict(
            recognitionPassed: true, translation: .passed),
            .allPassed)
        XCTAssertEqual(SelfTestCore.verdict(
            recognitionPassed: true, translation: .failed),
            .recognitionPassedTranslationFailed)
        // 翻譯未設定不誤判模型故障
        XCTAssertEqual(SelfTestCore.verdict(
            recognitionPassed: true, translation: .notSet),
            .recognitionPassedTranslationNotSet)
        XCTAssertEqual(SelfTestCore.verdict(
            recognitionPassed: false, translation: .passed),
            .recognitionFailed)
        XCTAssertTrue(SelfTestVerdict
            .recognitionPassedTranslationNotSet.headline
            .contains("不是模型故障"))
    }
    func testEngineLabelHonest() {
        XCTAssertTrue(SelfTestCore.engineLabel(
            locale: "ja-JP", onDevice: true, available: true)
            .contains("裝置端"))
        XCTAssertTrue(SelfTestCore.engineLabel(
            locale: "ja-JP", onDevice: false, available: true)
            .contains("Apple 伺服器"))
        XCTAssertTrue(SelfTestCore.engineLabel(
            locale: "ja-JP", onDevice: false, available: false)
            .contains("不可用"))
    }
    func testFlipCycle() {
        XCTAssertEqual(DisplayFlipMode.normal.next, .rotate180)
        XCTAssertEqual(DisplayFlipMode.rotate180.next,
                       .mirrorHorizontal)
        XCTAssertEqual(DisplayFlipMode.mirrorHorizontal.next,
                       .normal)
        XCTAssertTrue(DisplayFlipMode.note.contains("記住"))
        XCTAssertTrue(DisplayFlipMode.note.contains("還原"))
    }
}

final class LoginEntryTests: XCTestCase {
    func testEmptyClientIdNotDeadButton() {
        let g = ChatAuthCore.clientIdProblem(
            platform: "google", clientId: "")
        XCTAssertNotNil(g)
        XCTAssertTrue(g?.contains("逐步引導") ?? false)
        XCTAssertTrue(g?.contains("iOS") ?? false)
        let t = ChatAuthCore.clientIdProblem(
            platform: "twitch", clientId: "  ")
        XCTAssertNotNil(t)
        XCTAssertTrue(t?.contains("逐步引導") ?? false)
    }
    func testBadGoogleFormat() {
        let p = ChatAuthCore.clientIdProblem(
            platform: "google", clientId: "desktop-client-id")
        XCTAssertNotNil(p)
        XCTAssertTrue(p?.contains("桌面") ?? false)
        XCTAssertNil(ChatAuthCore.clientIdProblem(
            platform: "google",
            clientId: "123-abc.apps.googleusercontent.com"))
        XCTAssertNil(ChatAuthCore.clientIdProblem(
            platform: "twitch",
            clientId: "abcdefghijklmnopqrst"))
    }
    func testLoginEntryStates() {
        let unconfigured = ChatAuthCore.loginEntryState(
            platform: "google", clientId: "", loggedIn: false)
        XCTAssertFalse(unconfigured.configured)
        XCTAssertFalse(unconfigured.nextStep.isEmpty)
        let ready = ChatAuthCore.loginEntryState(
            platform: "twitch",
            clientId: "abcdefghijklmnopqrst",
            loggedIn: false)
        XCTAssertTrue(ready.configured)
        XCTAssertTrue(ready.nextStep.contains("裝置代碼"))
        let logged = ChatAuthCore.loginEntryState(
            platform: "twitch",
            clientId: "abcdefghijklmnopqrst",
            loggedIn: true)
        XCTAssertTrue(logged.loggedIn)
        XCTAssertTrue(logged.nextStep.contains("登出"))
    }
    func testBilibiliLoginBoundary() {
        XCTAssertTrue(BilibiliCore.loginBoundaryNote
            .contains("QR 掃碼"))
        XCTAssertTrue(BilibiliCore.loginBoundaryNote
            .contains("非官方文件"))
        XCTAssertTrue(BilibiliCore.loginBoundaryNote
            .contains("SESSDATA"))
    }
}

final class BiliQRTests: XCTestCase {
    func testPollCodeMapping() {
        XCTAssertEqual(BiliQRCore.pollOutcome(code: 86101),
                       .waitingScan)
        XCTAssertEqual(BiliQRCore.pollOutcome(code: 86090),
                       .scanned)
        XCTAssertEqual(BiliQRCore.pollOutcome(code: 0),
                       .success)
        XCTAssertEqual(BiliQRCore.pollOutcome(code: 86038),
                       .expired)
        XCTAssertTrue(BiliQRCore.pollPlainText(code: 86038)
            .contains("重新產生"))
        XCTAssertTrue(BiliQRState.waitingScan(secondsLeft: 179)
            .statusText.contains("手機 B站 App"))
        XCTAssertTrue(BiliQRState.expired.statusText
            .contains("180"))
    }
    func testParseSuccessAndCookieScope() {
        // 假值測試解析，不含真 session
        let sess = BiliQRCore.parseSuccessURL(
            "https://passport.biligame.com/x/passport-login"
            + "/web/crossDomain?DedeUserID=12345678"
            + "&SESSDATA=fake-session-value&bili_jct=fake-jct",
            refreshToken: "fake-refresh")
        XCTAssertNotNil(sess)
        XCTAssertTrue(sess?.isUsable ?? false)
        XCTAssertTrue(sess?.cookieHeader
            .contains("SESSDATA=") ?? false)
        XCTAssertEqual(sess?.maskedAccountLabel, "UID ••••5678")
        // 缺 SESSDATA 不算成功
        XCTAssertNil(BiliQRCore.parseSuccessURL(
            "https://example.com/?DedeUserID=1",
            refreshToken: ""))
        // 網域守門：只送 bilibili.com
        XCTAssertTrue(BiliQRCore.isBilibiliHost(
            URL(string: "https://api.bilibili.com/x")!))
        XCTAssertFalse(BiliQRCore.isBilibiliHost(
            URL(string: "https://evil-bilibili.com/x")!))
        XCTAssertFalse(BiliQRCore.isBilibiliHost(
            URL(string: "https://example.com/x")!))
    }
    func testNavStateAndStatusLine() {
        // 明確失效才判 expired，網路/風控未知不誤殺
        XCTAssertEqual(BiliQRCore.navState(
            ["code": 0, "data": ["isLogin": true,
                                 "uname": "測試帳號"]]),
            .loggedIn)
        XCTAssertEqual(BiliQRCore.navUname(
            ["code": 0, "data": ["isLogin": true,
                                 "uname": "測試帳號"]]),
            "測試帳號")
        XCTAssertEqual(BiliQRCore.navState(["code": -101]),
                       .expired)
        XCTAssertEqual(BiliQRCore.navState(
            ["code": 0, "data": ["isLogin": false]]),
            .expired)
        XCTAssertEqual(BiliQRCore.navState(["code": -352]),
                       .unknown)
        XCTAssertEqual(BiliQRCore.navState(nil), .unknown)
        XCTAssertTrue(BiliQRCore.statusLine(
            loggedIn: false, expired: true, uname: "甲")
            .contains("已失效"))
        XCTAssertTrue(BiliQRCore.statusLine(
            loggedIn: true, expired: false, uname: "甲")
            .contains("已登入"))
        XCTAssertTrue(BiliQRState.sessionExpired(
            accountLabel: "甲").statusText.contains("重新"))
        XCTAssertTrue(BiliQRState.successUnverified(
            accountLabel: "甲").statusText.contains("驗證暫未完成"))
    }
    func testWebViewCookiesSanitized() {
        let sess = BiliQRCore.Session(fields: [
            "SESSDATA": "fake-session", "bili_jct": "fake;jct",
            "DedeUserID": "12345678", "uname": "不該外送",
        ], refreshToken: "fake")
        let cookies = BiliQRCore.webViewCookies(sess)
        XCTAssertEqual(cookies.map { $0.name },
                       ["SESSDATA", "DedeUserID"])
        XCTAssertFalse(sess.cookieHeader.contains("uname"))
        XCTAssertFalse(sess.cookieHeader.contains("fake;jct"))
    }
    func testBiliCommentSigningParamsAndBuvid() {
        let params = CommentsCore.biliCommentsParams(
            aid: 170001, sort: .hot, next: 0, offset: "abc")
        let dict = Dictionary(uniqueKeysWithValues: params)
        XCTAssertEqual(dict["oid"], "170001")
        XCTAssertEqual(dict["mode"], "3")
        XCTAssertEqual(dict["pagination_str"],
                       "{\"offset\":\"abc\"}")
        let signed = BilibiliCore.signedURL(
            base: "https://api.bilibili.com/x/v2/reply/main",
            params: params, mixin: String(repeating: "a",
                                           count: 32),
            wts: 1700000000)
        XCTAssertTrue(signed.contains("w_rid="))
        XCTAssertTrue(signed.contains("wts=1700000000"))
        let buvid = BilibiliCore.parseBuvid(
            ["data": ["b_3": "fake3", "b_4": "fake4"]])
        XCTAssertEqual(buvid?.b3, "fake3")
        XCTAssertEqual(BilibiliCore.buvidCookieHeader(
            b3: "fake3", b4: "fake4"),
            "buvid3=fake3; buvid4=fake4")
        XCTAssertNil(BilibiliCore.parseBuvid(
            ["data": ["b_3": "bad;value"]]))
        XCTAssertTrue(BilibiliCore.subtitleFileAllowedHost(
            "https://aisubtitle.hdslb.com/bfs/subtitle/x.json"))
        XCTAssertFalse(BilibiliCore.subtitleFileAllowedHost(
            "https://evil-hdslb.com/x.json"))
        XCTAssertFalse(BilibiliCore.subtitleFileAllowedHost(
            "http://aisubtitle.hdslb.com/x.json"))
    }
    func testCommentDedupeAndEmptyReason() {
        var seen = Set<String>()
        let a = VideoComment(id: "1", text: "甲")
        let b = VideoComment(id: "2", text: "乙")
        XCTAssertEqual(CommentsCore.dedupeComments(
            [a, b, a], seen: &seen).count, 2)
        // 跨頁重複只留第一次
        XCTAssertEqual(CommentsCore.dedupeComments(
            [b], seen: &seen).count, 0)
        XCTAssertTrue(CommentsCore.emptyReason(
            platform: "Bilibili", totalCount: 10)
            .contains("未回傳"))
        XCTAssertTrue(CommentsCore.emptyReason(
            platform: "Bilibili", totalCount: 0)
            .contains("已關閉"))
    }
    func testSessionStoreSaveClear() {
        BiliSessionStore.clear()
        XCTAssertFalse(BiliSessionStore.isLoggedIn)
        let sess = BiliQRCore.Session(
            fields: ["SESSDATA": "fake", "DedeUserID": "42"],
            refreshToken: "fake")
        // Keychain 在 CI 測試主機可能不可用；保存成功才驗
        // 讀回與清除，失敗則只驗清除後未登入（不假裝）。
        if BiliSessionStore.save(sess) {
            XCTAssertTrue(BiliSessionStore.isLoggedIn)
            XCTAssertNotNil(BiliSessionStore.cookieHeader(
                for: URL(string:
                    "https://api.bilibili.com/x")!))
            XCTAssertNil(BiliSessionStore.cookieHeader(
                for: URL(string: "https://example.com/x")!))
        }
        BiliSessionStore.clear()
        XCTAssertFalse(BiliSessionStore.isLoggedIn)
    }
}
