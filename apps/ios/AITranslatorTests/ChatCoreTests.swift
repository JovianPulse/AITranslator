import XCTest
@testable import AITranslator

// iOS 原型 v0.1.0 聊天核心單元測試（模擬器執行）。
// YouTube fixture 依公開直播（Al Jazeera English／三立新聞 24 小時直播）
// 真連線錄製的 get_live_chat 結構修剪（與 Android LiveChatTest 同源）；
// 2026-12-20 建置沙盒再次真連兩台公開直播，各取得 66／70 則真實聊天並
// 正確解析作者／訊息。Twitch fixture 依匿名 IRC（tags）格式錄製；沙盒
// 直連 TCP 被政策擋下，Twitch 真連線未在此驗證，以 fixture 補齊解析、
// 真機再驗。不以假訊息冒充真連線。
final class ChatCoreTests: XCTestCase {

    func testYoutubeIdAndTwitchChannel() {
        XCTAssertEqual("gCNeDWCI0vo",
                       LiveChatCore.youtubeId("https://www.youtube.com/watch?v=gCNeDWCI0vo"))
        XCTAssertEqual("yeYC0mbSIOo",
                       LiveChatCore.youtubeId("https://youtube.com/live/yeYC0mbSIOo?si=x"))
        XCTAssertEqual("abc123XYZ_-",
                       LiveChatCore.youtubeId("https://youtu.be/abc123XYZ_-"))
        XCTAssertNil(LiveChatCore.youtubeId("https://example.com/watch?v=gCNeDWCI0vo"))
        XCTAssertEqual("riotgames",
                       LiveChatCore.twitchChannel("https://www.twitch.tv/riotgames"))
        XCTAssertEqual("some_channel",
                       LiveChatCore.twitchChannel("https://m.twitch.tv/Some_Channel?x=1"))
        XCTAssertNil(LiveChatCore.twitchChannel("https://www.twitch.tv/videos/123456"))
    }

    func testParseYouTubeActionsRecorded() throws {
        let json = """
        {"continuationContents":{"liveChatContinuation":{
        "continuations":[{"invalidationContinuationData":{"timeoutMs":10000,"continuation":"CONT2"}}],
        "actions":[
        {"addChatItemAction":{"item":{"liveChatTextMessageRenderer":{
        "id":"m1","timestampUsec":"1797732595575450",
        "authorName":{"simpleText":"@AnaMae69"},
        "message":{"runs":[{"text":"Felipe"},
        {"emoji":{"emojiId":"♾","shortcuts":[":infinity:"]}},
        {"text":"Jade"}]}}}}},
        {"addChatItemAction":{"item":{"liveChatPlaceholderItemRenderer":{"id":"p1"}}}},
        {"addChatItemAction":{"item":{"liveChatTextMessageRenderer":{
        "id":"m2","authorName":{"simpleText":"@mod"},
        "authorBadges":[{"liveChatAuthorBadgeRenderer":{"tooltip":"Moderator"}}],
        "message":{"runs":[{"text":"こんにちは"},
        {"emoji":{"emojiId":"UCabc/custom1","shortcuts":[":_wave:"]}}]}}}}},
        {"addChatItemAction":{"item":{"liveChatPaidMessageRenderer":{
        "id":"m3","authorName":{"simpleText":"@fan"},
        "purchaseAmountText":{"simpleText":"NT$75.00"},
        "message":{"runs":[{"text":"応援しています！"}]}}}}},
        {"addBannerToLiveChatCommand":{"bannerRenderer":
        {"liveChatBannerRenderer":{"contents":
        {"liveChatTextMessageRenderer":{"id":"m4",
        "authorName":{"simpleText":"@owner"},
        "message":{"runs":[{"text":"置頂公告 hello"}]}}}}}}}
        ]}}}
        """
        let resp = try XCTUnwrap(LiveChatCore.parseJSON(Data(json.utf8)))
        let msgs = LiveChatCore.parseYouTubeActions(resp)
        XCTAssertEqual(4, msgs.count)
        XCTAssertEqual("@AnaMae69", msgs[0].author)
        XCTAssertEqual("Felipe♾Jade", msgs[0].text)
        XCTAssertEqual(1797732595575, msgs[0].timestampMs)
        XCTAssertFalse(msgs[0].priority)
        XCTAssertTrue(msgs[1].priority)
        XCTAssertEqual("版主", msgs[1].badge)
        XCTAssertEqual("こんにちは:_wave:", msgs[1].text)
        XCTAssertTrue(msgs[2].priority)
        XCTAssertEqual("Super Chat NT$75.00", msgs[2].badge)
        XCTAssertTrue(msgs[3].priority)
        XCTAssertTrue(msgs[3].badge.contains("置頂"))
        XCTAssertEqual("CONT2", LiveChatCore.nextContinuation(resp))
        XCTAssertEqual(10000, LiveChatCore.nextTimeoutMs(resp))
    }

    func testFindYtChatInfoAndReplay() throws {
        let live = """
        {"contents":{"x":{"liveChatRenderer":{"isReplay":false,
        "continuations":[{"invalidationContinuationData":{"continuation":"ABC","timeoutMs":5000}}]}}}}
        """
        let info = LiveChatCore.findYtChatInfo(
            try XCTUnwrap(LiveChatCore.parseJSON(Data(live.utf8))))
        XCTAssertTrue(info.hasRenderer)
        XCTAssertFalse(info.isReplay)
        XCTAssertEqual("ABC", info.continuation)

        let replay = """
        {"contents":{"liveChatRenderer":{"isReplay":true,
        "continuations":[{"reloadContinuationData":{"continuation":"XYZ"}}]}}}
        """
        let r = LiveChatCore.findYtChatInfo(
            try XCTUnwrap(LiveChatCore.parseJSON(Data(replay.utf8))))
        XCTAssertTrue(r.isReplay)

        let none = LiveChatCore.findYtChatInfo(
            try XCTUnwrap(LiveChatCore.parseJSON(Data("{\"a\":1}".utf8))))
        XCTAssertFalse(none.hasRenderer)
        XCTAssertNil(none.continuation)
    }

    func testParseTwitchLines() throws {
        let line = "@badge-info=subscriber/12;badges=moderator/1,subscriber/12;"
            + "display-name=ModUser;id=abc-123;tmi-sent-ts=1797732595575 "
            + ":moduser!moduser@moduser.tmi.twitch.tv PRIVMSG #somechannel "
            + ":こんにちは Kappa こんにちは"
        let m = try XCTUnwrap(LiveChatCore.parseTwitchLine(line))
        XCTAssertEqual("abc-123", m.id)
        XCTAssertEqual("ModUser", m.author)
        XCTAssertEqual("こんにちは Kappa こんにちは", m.text)
        XCTAssertTrue(m.priority)
        XCTAssertEqual("版主", m.badge)
        XCTAssertEqual(1797732595575, m.timestampMs)

        let sub = try XCTUnwrap(LiveChatCore.parseTwitchLine(
            "@badges=subscriber/3;display-name=Fan;id=x1 "
                + ":fan!fan@fan.tmi.twitch.tv PRIVMSG #ch :hola gracias"))
        XCTAssertTrue(sub.priority)
        XCTAssertEqual("訂閱者", sub.badge)

        let plain = try XCTUnwrap(LiveChatCore.parseTwitchLine(
            ":viewer!viewer@viewer.tmi.twitch.tv PRIVMSG #ch :hello world"))
        XCTAssertFalse(plain.priority)
        XCTAssertEqual("viewer", plain.author)

        XCTAssertNil(LiveChatCore.parseTwitchLine(":tmi.twitch.tv ROOMSTATE #ch"))
        XCTAssertNil(LiveChatCore.parseTwitchLine(
            ":justinfan123!justinfan123@justinfan123.tmi.twitch.tv JOIN #ch"))
        XCTAssertTrue(LiveChatCore.isTwitchPing("PING :tmi.twitch.tv"))
        XCTAssertFalse(LiveChatCore.isTwitchPing(":x PRIVMSG #ch :PING"))
    }

    func testDetectLangAndTarget() {
        XCTAssertEqual("ja", LiveChatCore.detectLang("こんにちは、元気ですか"))
        XCTAssertEqual("ko", LiveChatCore.detectLang("안녕하세요"))
        XCTAssertEqual("zh-TW", LiveChatCore.detectLang("這個直播真的很好看，我們一起看"))
        XCTAssertEqual("zh-CN", LiveChatCore.detectLang("这个直播真的很好看，我们一起看"))
        XCTAssertEqual("en", LiveChatCore.detectLang("hello everyone, great stream"))
        XCTAssertEqual("es", LiveChatCore.detectLang("hola, muchas gracias"))
        XCTAssertEqual("th", LiveChatCore.detectLang("สวัสดีครับ"))
        XCTAssertEqual("ru", LiveChatCore.detectLang("привет всем"))
        XCTAssertTrue(LiveChatCore.isTargetLang("zh-TW", "zh-TW"))
        XCTAssertTrue(LiveChatCore.isTargetLang("zh", "zh-TW"))
        XCTAssertFalse(LiveChatCore.isTargetLang("zh-CN", "zh-TW"))
        XCTAssertFalse(LiveChatCore.isTargetLang("ja", "zh-TW"))
        XCTAssertEqual("日文", LiveChatCore.langLabel("ja"))
    }

    func testSkippableAndRepeat() {
        XCTAssertTrue(LiveChatCore.isSkippable("😂😂😂"))
        XCTAssertTrue(LiveChatCore.isSkippable("https://example.com/abc"))
        XCTAssertTrue(LiveChatCore.isSkippable("12345"))
        XCTAssertTrue(LiveChatCore.isSkippable(":_wave: :_wave:"))
        XCTAssertTrue(LiveChatCore.isSkippable("@someone"))
        XCTAssertFalse(LiveChatCore.isSkippable("hello 😂"))
        XCTAssertFalse(LiveChatCore.isSkippable("好看 https://example.com"))
        XCTAssertEqual(LiveChatCore.normalizeRepeat("GG！ GG"),
                       LiveChatCore.normalizeRepeat("gg gg"))
        XCTAssertEqual("草草草", LiveChatCore.normalizeRepeat("草 草 草！"))
    }

    // ---------- 管線 ----------
    private func msg(_ text: String, priority: Bool = false) -> ChatMessage {
        ChatMessage(id: UUID().uuidString, author: "@u", text: text, priority: priority)
    }

    func testPipelineSmartDefaults() {
        let p = ChatPipeline()  // 目標繁體中文、推薦模式
        let now = Date()
        // 已是目標語言只顯示原文
        if case .originalOnly = p.ingest(msg("這個直播真的很好看"), now: now) {} else {
            XCTFail("繁中應只顯示原文")
        }
        // 其他語系才翻
        XCTAssertEqual(.translate(lang: "ja"),
                       p.ingest(msg("こんにちは、元気ですか"), now: now))
        // 純表情不送翻譯
        if case .originalOnly = p.ingest(msg("😂😂😂"), now: now) {} else {
            XCTFail("純表情應不送翻譯")
        }
    }

    func testPipelineSimplifiedConverted() {
        let p = ChatPipeline()
        let outcome = p.ingest(msg("这个直播真的很好看"), now: Date())
        if case .convertedTraditional(let converted, let lang) = outcome {
            XCTAssertEqual("zh-CN", lang)
            XCTAssertTrue(converted.contains("這"), "簡轉繁結果：\(converted)")
        } else {
            XCTFail("簡體應本地轉繁體，得到 \(outcome)")
        }
    }

    func testPipelineSelectedMode() {
        let p = ChatPipeline(mode: .selected, selectedLangs: ["ja"])
        let now = Date()
        XCTAssertEqual(.translate(lang: "ja"),
                       p.ingest(msg("こんにちは、元気ですか"), now: now))
        if case .originalOnly = p.ingest(msg("hello everyone, great stream"), now: now) {} else {
            XCTFail("未選定語系應只顯示原文")
        }
    }

    func testPipelineRepeatMergeAndCache() {
        let p = ChatPipeline()
        let t0 = Date()
        XCTAssertEqual(.translate(lang: "en"),
                       p.ingest(msg("great stream everyone"), now: t0))
        p.recordTranslation(original: "great stream everyone",
                            translation: "大家，這直播很棒", now: t0)
        // 刷屏合併 ×N
        XCTAssertEqual(.merged(count: 2),
                       p.ingest(msg("great stream everyone"), now: t0.addingTimeInterval(5)))
        XCTAssertEqual(.merged(count: 3),
                       p.ingest(msg("Great stream everyone!"), now: t0.addingTimeInterval(9)))
        XCTAssertEqual(2, p.mergedCount)
        // 超過合併窗、同句走快取不重送翻譯
        XCTAssertEqual(.cached(translation: "大家，這直播很棒", lang: "en"),
                       p.ingest(msg("great stream everyone"), now: t0.addingTimeInterval(120)))
        XCTAssertEqual(1, p.cacheHits)
    }

    func testPipelineHotSamplingDropsAndPriorityBypasses() {
        let p = ChatPipeline()
        p.hotThresholdPerMinute = 40
        let t0 = Date()
        var dropped = 0
        for i in 0..<50 {
            let outcome = p.ingest(msg("hello message number \(i)"), now: t0)
            if case .droppedSampling = outcome { dropped += 1 }
        }
        XCTAssertGreaterThan(dropped, 0, "熱門應抽樣丟棄")
        XCTAssertEqual(dropped, p.droppedCount)
        XCTAssertEqual(50, p.msgsPerMinute)
        // 優先訊息（Super Chat／版主）永遠翻譯、不抽樣丟棄
        XCTAssertEqual(.translate(lang: "ja"),
                       p.ingest(msg("応援しています", priority: true), now: t0))
    }

    func testPipelineAllModeNoSampling() {
        let p = ChatPipeline(mode: .all)
        let t0 = Date()
        for i in 0..<50 {
            let outcome = p.ingest(msg("hello message number \(i)"), now: t0)
            XCTAssertEqual(.translate(lang: "en"), outcome, "全翻模式不抽樣（第 \(i) 則）")
        }
        XCTAssertEqual(0, p.droppedCount)
    }

    func testPipelinePendingCap() {
        let p = ChatPipeline()
        p.maxPending = 2
        p.beginTranslation()
        p.beginTranslation()
        let now = Date()
        if case .droppedSampling = p.ingest(msg("hello everyone"), now: now) {} else {
            XCTFail("佇列滿應丟棄計數")
        }
        XCTAssertEqual(.translate(lang: "ja"),
                       p.ingest(msg("こんにちは", priority: true), now: now))
        p.endTranslation()
        p.endTranslation()
        XCTAssertEqual(.translate(lang: "en"),
                       p.ingest(msg("great stream"), now: now))
    }
}
