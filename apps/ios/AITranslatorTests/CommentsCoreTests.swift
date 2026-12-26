import XCTest
@testable import AITranslator

// v0.4.5 影片留言：YouTube Innertube 解析（入口／排序／
// 主留言／置頂／回覆 token／下一頁／關閉）與 Bilibili
// 公開評論解析（置頂／分頁／回覆／412 白話），翻譯計畫去重。
final class CommentsCoreTests: XCTestCase {

    private func ytEntryFixture() -> [String: Any] {
        [
            "contents": [
                "twoColumnWatchNextResults": [
                    "results": ["results": ["contents": [
                        ["itemSectionRenderer": [
                            "sectionIdentifier": "comment-item-section",
                            "contents": [
                                ["continuationItemRenderer": [
                                    "continuationEndpoint": [
                                        "continuationCommand": [
                                            "token": "TOP_TOKEN"]]]],
                            ],
                        ]],
                        ["commentsHeaderRenderer": [
                            "countText": ["simpleText": "1,234 則留言"],
                            "sortMenu": ["sortFilterSubMenuRenderer": [
                                "subMenuItems": [
                                    ["title": "熱門",
                                     "serviceEndpoint": [
                                        "continuationCommand": [
                                            "token": "TOP_TOKEN"]]],
                                    ["title": "最新",
                                     "serviceEndpoint": [
                                        "continuationCommand": [
                                            "token": "NEW_TOKEN"]]],
                                ]]],
                        ]],
                    ]]],
                ],
            ],
        ]
    }

    func testYtEntryAndSortTokens() {
        let entry = CommentsCore.ytCommentsEntry(ytEntryFixture())
        XCTAssertEqual(entry.defaultToken, "TOP_TOKEN")
        XCTAssertEqual(entry.token(for: .top), "TOP_TOKEN")
        XCTAssertEqual(entry.token(for: .newest), "NEW_TOKEN")
        XCTAssertFalse(entry.disabled)
    }

    func testYtCommentsDisabled() {
        let fixture: [String: Any] = ["contents": [
            ["messageRenderer": [
                "text": ["runs": [["text": "留言功能已關閉"]]]]],
        ]]
        XCTAssertTrue(CommentsCore.ytCommentsEntry(fixture).disabled)
    }

    private func ytPageFixture() -> [String: Any] {
        func comment(_ id: String, _ author: String, _ text: String,
                     pinned: Bool = false) -> [String: Any] {
            var r: [String: Any] = [
                "commentId": id,
                "authorText": ["simpleText": author],
                "contentText": ["runs": [["text": text]]],
                "publishedTimeText": ["simpleText": "2 天前"],
                "voteCount": ["simpleText": "1.2萬"],
                "replyCount": 3,
            ]
            if pinned {
                r["pinnedCommentBadgeRenderer"] = [
                    "label": ["simpleText": "由頻道置頂"]]
            }
            return r
        }
        return [
            "onResponseReceivedEndpoints": [[
                "reloadContinuationItemsCommand": [
                    "continuationItems": [
                        ["commentsHeaderRenderer": [
                            "countText": ["simpleText": "1,234 則留言"]]],
                        ["commentThreadRenderer": [
                            "comment": ["commentRenderer": comment(
                                "c1", "@up", "置頂留言です", pinned: true)],
                            "replies": ["commentRepliesRenderer": [
                                "contents": [
                                    ["continuationItemRenderer": [
                                        "continuationEndpoint": [
                                            "continuationCommand": [
                                                "token": "REPLY_TOKEN"]]]],
                                ]]],
                        ]],
                        ["commentThreadRenderer": [
                            "comment": ["commentRenderer": comment(
                                "c2", "@fan", "太好聽了")],
                        ]],
                        ["continuationItemRenderer": [
                            "continuationEndpoint": [
                                "continuationCommand": [
                                    "token": "NEXT_TOKEN"]]]],
                    ],
                ],
            ]],
        ]
    }

    func testYtParsePagePinnedRepliesNext() {
        let page = CommentsCore.parseYtComments(ytPageFixture())
        XCTAssertEqual(page.comments.count, 2)
        XCTAssertEqual(page.comments[0].author, "@up")
        XCTAssertTrue(page.comments[0].pinned)
        XCTAssertEqual(page.comments[0].likeText, "1.2萬")
        XCTAssertEqual(page.comments[0].timeText, "2 天前")
        XCTAssertEqual(page.comments[0].replyCount, 3)
        XCTAssertEqual(page.comments[0].replyToken, "REPLY_TOKEN")
        XCTAssertFalse(page.comments[1].pinned)
        XCTAssertEqual(page.nextToken, "NEXT_TOKEN")
        XCTAssertEqual(page.totalText, "1,234 則留言")
    }

    func testYtParseEmptyMessage() {
        let page = CommentsCore.parseYtComments(["contents": []])
        XCTAssertTrue(page.comments.isEmpty)
        XCTAssertTrue(page.message.contains("沒有可讀的公開留言"))
        XCTAssertTrue(page.message.contains("播放與字幕不受影響"))
    }

    private func biliFixture() -> [String: Any] {
        [
            "code": 0,
            "data": [
                "page": ["num": 1, "size": 2, "count": 5],
                "upper": ["top": [
                    "rpid": 99, "like": 100, "rcount": 2,
                    "ctime": 1735689600,
                    "member": ["uname": "UP主"],
                    "content": ["message": "置頂：謝謝大家"],
                ]],
                "replies": [
                    ["rpid": 1, "like": 12345, "rcount": 4,
                     "ctime": 1735689600,
                     "member": ["uname": "小明"],
                     "content": ["message": "这个视频太好看了"]],
                    ["rpid": 2, "like": 3, "rcount": 0,
                     "ctime": 1735689600,
                     "member": ["uname": "小華"],
                     "content": ["message": "繁體留言不用翻"]],
                ],
            ],
        ]
    }

    func testBiliParsePinnedPagingReplies() {
        let page = CommentsCore.parseBiliComments(
            biliFixture(), page: 1)
        XCTAssertEqual(page.comments.count, 3)
        XCTAssertTrue(page.comments[0].pinned)
        XCTAssertEqual(page.comments[0].author, "UP主")
        XCTAssertEqual(page.comments[1].replyToken, "1")
        XCTAssertEqual(page.comments[1].replyCount, 4)
        XCTAssertFalse(page.comments[1].likeText.isEmpty)
        XCTAssertEqual(page.nextToken, "2")
        XCTAssertEqual(page.totalText, "共 5 則留言")
        // 最後一頁無下一頁
        let last = CommentsCore.parseBiliComments(
            biliFixture(), page: 3)
        XCTAssertNil(last.nextToken)
    }

    func testBiliEmptyAndErrors() {
        let empty = CommentsCore.parseBiliComments(
            ["code": 0, "data": ["page": ["count": 0],
                                 "replies": NSNull()]], page: 1)
        XCTAssertTrue(empty.comments.isEmpty)
        XCTAssertTrue(empty.message.contains("沒有公開留言"))
        let e412 = CommentsCore.biliCommentError(
            httpCode: 412, apiCode: nil, message: "")
        XCTAssertTrue(e412.contains("風控"), e412)
        XCTAssertTrue(e412.contains("播放與字幕不受影響"), e412)
        XCTAssertFalse(e412.contains("開平台搜尋"), e412)
        let closed = CommentsCore.biliCommentError(
            httpCode: 200, apiCode: 12002, message: "")
        XCTAssertTrue(closed.contains("留言已關閉"), closed)
    }

    func testTranslationPlanDedup() {
        let plan = CommentsCore.translationPlan(
            texts: ["太好聽了，謝謝分享", "这个视频太好看了",
                    "すごい！最高です", "すごい！最高です",
                    "👍👍👍", "https://example.com"],
            targetLang: "zh-TW")
        XCTAssertEqual(plan.count, 5, "重複文字只計一次")
        XCTAssertEqual(plan["すごい！最高です"], .translate)
        XCTAssertEqual(plan["这个视频太好看了"], .convertSimplified)
        XCTAssertEqual(plan["👍👍👍"], .skip)
        // 繁中不重翻（明確繁體字）
        let trad = CommentsCore.translationPlan(
            texts: ["這首歌真的很好聽，謝謝你"], targetLang: "zh-TW")
        XCTAssertEqual(trad["這首歌真的很好聽，謝謝你"], .skip)
    }

    func testSortValues() {
        XCTAssertEqual(CommentSort.top.biliSortValue, 2)
        XCTAssertEqual(CommentSort.newest.biliSortValue, 0)
    }
}

final class SelfTestCoreTests: XCTestCase {
    func testJudgeRecognition() {
        let ja = SelfTestCase.all[0]
        XCTAssertTrue(SelfTestCore.judgeRecognition(
            recognized: "こんにちは、今日はいい天気ですね",
            testCase: ja).passed)
        XCTAssertTrue(SelfTestCore.judgeRecognition(
            recognized: "こんにちは今日は天気",
            testCase: ja).passed)
        XCTAssertFalse(SelfTestCore.judgeRecognition(
            recognized: "全然違う文章です", testCase: ja).passed)
        XCTAssertFalse(SelfTestCore.judgeRecognition(
            recognized: "", testCase: ja).passed)
        let zh = SelfTestCase.all[1]
        XCTAssertTrue(SelfTestCore.judgeRecognition(
            recognized: "你好，今天天氣很好", testCase: zh).passed)
    }

    func testJudgeTranslation() {
        let ja = SelfTestCase.all[0]
        XCTAssertTrue(SelfTestCore.judgeTranslation(
            translated: "你好，今天天氣真好",
            recognized: ja.expectedText, testCase: ja))
        XCTAssertFalse(SelfTestCore.judgeTranslation(
            translated: ja.expectedText,
            recognized: ja.expectedText, testCase: ja))
        XCTAssertFalse(SelfTestCore.judgeTranslation(
            translated: "", recognized: ja.expectedText,
            testCase: ja))
        XCTAssertFalse(SelfTestCore.judgeTranslation(
            translated: "Hello nice weather",
            recognized: ja.expectedText, testCase: ja))
    }

    func testOverallVerdict() {
        XCTAssertEqual(SelfTestCore.overallVerdict(
            [.allPassed, .allPassed]), .allPassed)
        // 翻譯未設定不誤判為失敗
        XCTAssertEqual(SelfTestCore.overallVerdict(
            [.recognitionPassedTranslationNotConfigured, .allPassed]),
            .recognitionPassedTranslationNotConfigured)
        XCTAssertEqual(SelfTestCore.overallVerdict(
            [.recognitionPassedTranslationFailed, .allPassed]),
            .recognitionPassedTranslationFailed)
        XCTAssertEqual(SelfTestCore.overallVerdict(
            [.allPassed, .recognitionFailed]), .recognitionFailed)
        XCTAssertEqual(SelfTestCore.overallVerdict(
            [.cancelled, .allPassed]), .cancelled)
        if case .notReady = SelfTestCore.overallVerdict(
            [.notReady("x")]) {} else {
            XCTFail("應為未就緒")
        }
    }

    func testCasesHaveKnownAnswers() {
        XCTAssertEqual(SelfTestCase.all.count, 2)
        XCTAssertEqual(SelfTestCase.all[0].langCode, "ja")
        XCTAssertEqual(SelfTestCase.all[1].langCode, "zh-TW")
        for c in SelfTestCase.all {
            XCTAssertFalse(c.expectedText.isEmpty)
            XCTAssertFalse(c.keywords.isEmpty)
        }
    }

    // v0.4.9 YouTube 新格式 commentEntityPayload 不空白
    func testYtEntityPayload() {
        let resp: [String: Any] = ["frameworkUpdates": [
            "entityBatchUpdate": ["mutations": [[
                "entityKey": "K1",
                "payload": ["commentEntityPayload": [
                    "key": "K1",
                    "properties": ["commentId": "C1",
                        "content": ["content": "新格式留言"],
                        "publishedTime": "1 天前"],
                    "author": ["displayName": "@甲"],
                    "toolbar": ["likeCountNotliked": "12",
                                "replyCount": "3"],
                ]],
            ]]],
        ]]
        let page = CommentsCore.parseYtComments(resp)
        XCTAssertEqual(page.comments.count, 1)
        XCTAssertEqual(page.comments.first?.text, "新格式留言")
        XCTAssertEqual(page.comments.first?.author, "@甲")
        XCTAssertEqual(page.comments.first?.replyCount, 3)
    }
}
