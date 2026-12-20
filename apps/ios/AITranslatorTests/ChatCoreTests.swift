import XCTest
@testable import AITranslator

// iOS 原型 v0.2.2 聊天核心單元測試（模擬器執行）。
// v0.2.2 新增：Twitch 公開目錄／精確頻道解析（同步 Android v1.6.15
// fixture）、精靈文案明講搜尋共用登入。2026-12-20 沙盒真連線：
// user(riotgames) 200、game(VALORANT) 28 edges、熱門／ZH／JA／EN／KO
// 目錄各 29–30 edges、searchFor 仍 IntegrityCheckFailed、Helix 無
// token 401、device 無效 Client ID 400（不偽造 integrity／登入）。
// v0.2.1 新增：字幕開關標籤/偏好持久化、搜尋收合預設。
// v0.2.0 新增：重播解析／三狀態／seek 對齊／搜尋解析／發言連結組裝。
// 2026-12-20 沙盒真連線（與程式相同 headers/body）：直播 get_live_chat
// 74 actions、存檔重播逐頁 offset 遞增＋seek 跳窗對齊、一般影片無
// renderer、搜尋只看直播 20/20 直播徽章；Twitch GQL integrity 被擋、
// IRC 沙盒 TLS 被擋，以 fixture 驗證解析。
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
    private func json(_ text: String) throws -> [String: Any] {
        try XCTUnwrap(LiveChatCore.parseJSON(Data(text.utf8)))
    }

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

    // ---------- v0.2.0 同步 Android v1.6.12／v1.6.13 ----------

    func testYoutubeIdShareFormats() {
        // 分享連結 v 不是第一個參數也要認
        XCTAssertEqual("gCNeDWCI0vo", LiveChatCore.youtubeId(
            "https://www.youtube.com/watch?si=abc&v=gCNeDWCI0vo"))
        XCTAssertEqual("gCNeDWCI0vo", LiveChatCore.youtubeId(
            "看這個 https://m.youtube.com/watch?feature=share&v=gCNeDWCI0vo 好看"))
        XCTAssertEqual("gCNeDWCI0vo", LiveChatCore.youtubeId(
            "https://www.youtube-nocookie.com/embed/gCNeDWCI0vo"))
    }

    func testClassifyThreeStates() throws {
        // 直播中：renderer + continuation + isReplay=false
        let live = LiveChatCore.findYtChatInfo(try json("""
        {"contents":{"liveChatRenderer":{"isReplay":false,
        "continuations":[{"invalidationContinuationData":{"continuation":"LIVE1"}}]}}}
        """))
        XCTAssertEqual(.live, LiveChatCore.classify(live))
        XCTAssertEqual("直播中聊天", ChatKind.live.label)
        // 已結束存檔：isReplay=true
        let replay = LiveChatCore.findYtChatInfo(try json("""
        {"contents":{"liveChatRenderer":{"isReplay":true,
        "continuations":[{"liveChatReplayContinuationData":{"continuation":"REP1"}}]}}}
        """))
        XCTAssertEqual(.replay, LiveChatCore.classify(replay))
        XCTAssertEqual("直播存檔・聊天重播", ChatKind.replay.label)
        // 一般影片：無 renderer
        let none = LiveChatCore.findYtChatInfo(try json("""
        {"contents":{"twoColumnWatchNextResults":{}}}
        """))
        XCTAssertEqual(.none, LiveChatCore.classify(none))
        XCTAssertEqual("此影片沒有聊天室", ChatKind.none.label)
        // renderer 但無 continuation（重播未開放／聊天關閉）也判無聊天室
        let closed = LiveChatCore.findYtChatInfo(try json("""
        {"contents":{"liveChatRenderer":{"isReplay":true,"continuations":[]}}}
        """))
        XCTAssertEqual(.none, LiveChatCore.classify(closed))
    }

    func testParseReplayActionsOffsets() throws {
        // fixture 依 2026-12-20 真連線 get_live_chat_replay 結構修剪：
        // replayChatItemAction.videoOffsetTimeMsec 為字串
        let resp = try json("""
        {"continuationContents":{"liveChatContinuation":{
        "continuations":[
          {"liveChatReplayContinuationData":{"continuation":"NEXT1"}},
          {"playerSeekContinuationData":{"continuation":"SEEK1"}}],
        "actions":[
          {"replayChatItemAction":{"videoOffsetTimeMsec":"12345","actions":[
            {"addChatItemAction":{"item":{"liveChatTextMessageRenderer":{
              "id":"r1","authorName":{"simpleText":"@fan"},
              "message":{"runs":[{"text":"こんにちは"}]},
              "timestampUsec":"1700000000000000"}}}}]}},
          {"replayChatItemAction":{"videoOffsetTimeMsec":"67890","actions":[
            {"addChatItemAction":{"item":{"liveChatPaidMessageRenderer":{
              "id":"r2","authorName":{"simpleText":"@rich"},
              "message":{"runs":[{"text":"great!"}]},
              "purchaseAmountText":{"simpleText":"NT$75"},
              "timestampUsec":"1700000001000000"}}}}]}},
          {"replayChatItemAction":{"videoOffsetTimeMsec":"70000","actions":[
            {"replaceChatItemAction":{"replacementItem":{
              "liveChatTextMessageRenderer":{
              "id":"r3","authorName":{"simpleText":"@mod"},
              "message":{"runs":[{"text":"edited"}]},
              "timestampUsec":"1700000002000000"}}}}]}}
        ]}}}
        """)
        let msgs = LiveChatCore.parseYouTubeActions(resp)
        XCTAssertEqual(3, msgs.count)
        XCTAssertEqual(12345, msgs[0].videoOffsetMs)
        XCTAssertEqual("こんにちは", msgs[0].text)
        XCTAssertEqual(67890, msgs[1].videoOffsetMs)
        XCTAssertTrue(msgs[1].priority)
        XCTAssertEqual("Super Chat NT$75", msgs[1].badge)
        XCTAssertEqual(70000, msgs[2].videoOffsetMs)
        // typed continuation 不混淆：下一頁 vs seek
        XCTAssertEqual("NEXT1", LiveChatCore.replayNextContinuation(resp))
        XCTAssertEqual("SEEK1", LiveChatCore.replaySeekContinuation(resp))
        XCTAssertEqual("NEXT1", LiveChatCore.nextContinuation(resp))
    }

    func testReplayAlignmentMath() {
        func m(_ offset: Int64) -> ChatMessage {
            var msg = ChatMessage(id: "\(offset)", author: "a", text: "t")
            msg.videoOffsetMs = offset
            return msg
        }
        let sorted = [m(0), m(10000), m(30000), m(61000), m(120000)]
        XCTAssertEqual(0, LiveChatCore.countUpToOffset(sorted, -1))
        XCTAssertEqual(1, LiveChatCore.countUpToOffset(sorted, 0))
        XCTAssertEqual(3, LiveChatCore.countUpToOffset(sorted, 30000))
        XCTAssertEqual(3, LiveChatCore.countUpToOffset(sorted, 45000))
        XCTAssertEqual(5, LiveChatCore.countUpToOffset(sorted, 999999))
        // seek 判定：>10 秒跳動
        XCTAssertTrue(LiveChatCore.isSeekJump(60000, 180000))
        XCTAssertTrue(LiveChatCore.isSeekJump(180000, 60000))
        XCTAssertFalse(LiveChatCore.isSeekJump(60000, 61000))
        XCTAssertFalse(LiveChatCore.isSeekJump(-1, 60000))
        // 密度：offset 前 60 秒內則數
        XCTAssertEqual(3, LiveChatCore.densityPerMinute(sorted, 61000))
        XCTAssertEqual(2, LiveChatCore.densityPerMinute(sorted, 120000))
        // 時間格式
        XCTAssertEqual("0:00", LiveChatCore.formatVideoTime(0))
        XCTAssertEqual("1:05", LiveChatCore.formatVideoTime(65000))
        XCTAssertEqual("1:02:03", LiveChatCore.formatVideoTime(3723000))
    }

    func testPipelineReplayDensityOverride() {
        // 整頁載入（到達速度快）不誤判熱門：密度低時全翻
        let p = ChatPipeline()
        let now = Date()
        for i in 0..<50 {
            let outcome = p.ingest(msg("message number \(i) hello"),
                                   now: now, ratePerMinuteOverride: 10)
            if case .droppedSampling = outcome {
                XCTFail("重播密度低不應抽樣丟棄")
            }
        }
        XCTAssertEqual(0, p.droppedCount)
        // 密度高時抽樣丟棄計數、優先訊息不丟
        let p2 = ChatPipeline()
        _ = p2.ingest(msg("first hot message"), now: now,
                      ratePerMinuteOverride: 200)
        if case .droppedSampling = p2.ingest(
            msg("second hot message"), now: now,
            ratePerMinuteOverride: 200) {} else {
            XCTFail("重播熱門密度應抽樣")
        }
        XCTAssertEqual(1, p2.droppedCount)
        XCTAssertEqual(.translate(lang: "ja"),
                       p2.ingest(msg("こんにちは", priority: true), now: now,
                                 ratePerMinuteOverride: 200))
    }

    func testSearchParseYouTube() throws {
        let root = try json("""
        {"contents":{"sectionListRenderer":{"contents":[
        {"itemSectionRenderer":{"contents":[
          {"videoRenderer":{"videoId":"live1234567",
            "title":{"runs":[{"text":"新聞直播"}]},
            "ownerText":{"runs":[{"text":"新聞台"}]},
            "viewCountText":{"simpleText":"6,910 人正在收看"},
            "badges":[{"metadataBadgeRenderer":{"label":"LIVE"}}]}},
          {"videoRenderer":{"videoId":"vod12345678",
            "title":{"runs":[{"text":"歌回存檔"}]},
            "shortBylineText":{"runs":[{"text":"歌手"}]},
            "viewCountText":{"simpleText":"觀看次數：466,899次"},
            "publishedTimeText":{"simpleText":"5 天前"},
            "lengthText":{"simpleText":"1:23:45"}}},
          {"videoRenderer":{"videoId":"live1234567",
            "title":{"runs":[{"text":"重複應去重"}]}}}
        ]}},
        {"continuationItemRenderer":{"continuationEndpoint":{
          "continuationCommand":{"token":"CONT_TOKEN"}}}}
        ]}}}
        """)
        let page = SearchCore.parseYouTube(root)
        XCTAssertEqual(2, page.results.count)
        XCTAssertEqual("CONT_TOKEN", page.continuation)
        let live = page.results[0]
        XCTAssertTrue(live.live)
        XCTAssertEqual(6910, live.viewers)
        XCTAssertTrue(live.meta.contains("直播中"))
        XCTAssertEqual("https://www.youtube.com/watch?v=live1234567", live.url)
        let vod = page.results[1]
        XCTAssertFalse(vod.live)
        XCTAssertEqual(466899, vod.viewers)
        XCTAssertEqual(5 * 1440, vod.ageMinutes)
        // sp 參數
        XCTAssertEqual("EgJAAQ==", SearchCore.youtubeSp(liveOnly: true, sortIdx: 0))
        XCTAssertEqual("CAM=", SearchCore.youtubeSp(liveOnly: false, sortIdx: 1))
        XCTAssertNil(SearchCore.youtubeSp(liveOnly: false, sortIdx: 0))
        // 排序與歷史
        let byViewers = SearchCore.sortResults(page.results, sortIdx: 1)
        XCTAssertEqual("vod12345678", byViewers[0].id)
        let byNewest = SearchCore.sortResults(page.results, sortIdx: 2)
        XCTAssertEqual("live1234567", byNewest[0].id)
        XCTAssertEqual(["歌回", "新聞"],
                       SearchCore.mergeHistory(["新聞", "歌回"], "歌回"))
        XCTAssertEqual(10, SearchCore.mergeHistory(
            (1...15).map { "k\($0)" }, "new").count)
        // 數量解析
        XCTAssertEqual(12000, SearchCore.parseCount("1.2萬"))
        XCTAssertEqual(3400000, SearchCore.parseCount("3.4M"))
        XCTAssertEqual(-1, SearchCore.parseCount("沒有數字"))
    }

    func testSearchParseTwitchAndDataApi() throws {
        // integrity check 被擋要能判定（誠實標示、不假裝結果）
        let blocked = try json("""
        {"errors":[{"message":"failed integrity check",
        "extensions":{"code":"IntegrityCheckFailed"}}]}
        """)
        XCTAssertTrue(SearchCore.twitchGqlBlocked(blocked))
        let gql = try json("""
        {"data":{"searchFor":{"channels":{"items":[
          {"login":"valorant","displayName":"VALORANT",
           "stream":{"viewersCount":12345,"title":"比賽直播",
                     "game":{"displayName":"VALORANT"}}},
          {"login":"offline_ch","displayName":"Offline","stream":null}
        ]}}}}
        """)
        XCTAssertFalse(SearchCore.twitchGqlBlocked(gql))
        let liveOnly = SearchCore.parseTwitchGql(gql, liveOnly: true)
        XCTAssertEqual(1, liveOnly.results.count)
        XCTAssertTrue(liveOnly.results[0].live)
        XCTAssertEqual(12345, liveOnly.results[0].viewers)
        XCTAssertEqual("https://www.twitch.tv/valorant",
                       liveOnly.results[0].url)
        XCTAssertEqual(2, SearchCore.parseTwitchGql(gql, liveOnly: false)
            .results.count)
        // Helix 官方搜尋
        let helix = try json("""
        {"data":[{"broadcaster_login":"shroud","display_name":"shroud",
        "title":"live now","is_live":true,"game_name":"VALORANT"}],
        "pagination":{"cursor":"CURSOR1"}}
        """)
        let helixPage = SearchCore.parseTwitchHelix(helix, liveOnly: true)
        XCTAssertEqual(1, helixPage.results.count)
        XCTAssertEqual("CURSOR1", helixPage.continuation)
        // Data API 備援
        let dataApi = try json("""
        {"items":[{"id":{"videoId":"abc12345678"},
        "snippet":{"title":"直播標題","channelTitle":"頻道",
        "liveBroadcastContent":"live"}}],"nextPageToken":"PAGE2"}
        """)
        let apiPage = SearchCore.parseYouTubeDataApi(dataApi)
        XCTAssertEqual(1, apiPage.results.count)
        XCTAssertTrue(apiPage.results[0].live)
        XCTAssertEqual("PAGE2", apiPage.continuation)
    }

    // v0.2.2 Twitch 公開目錄備援（同步 Android v1.6.15 fixture；
    // 2026-12-20 沙盒真連線結構）
    func testSearchParseTwitchDirectoryAndUser() throws {
        let dir = try json("""
        {"data":{"streams":{"edges":[
          {"node":{"title":"新聞直播中","viewersCount":500,
           "broadcaster":{"login":"newschan","displayName":"新聞台"},
           "game":{"displayName":"Just Chatting"}}},
          {"node":{"title":"Ranked","viewersCount":900,
           "broadcaster":{"login":"prochan","displayName":"Pro"},
           "game":{"displayName":"VALORANT"}}},
          {"node":{"title":"Ranked again","viewersCount":100,
           "broadcaster":{"login":"prochan","displayName":"Pro"},
           "game":{"displayName":"VALORANT"}}}
        ]}}}
        """)
        // 目錄首頁關鍵字過濾（標題／頻道／login／分類）＋同頻道去重
        let filtered = SearchCore.parseTwitchDirectory(dir, filterKw: "新聞")
        XCTAssertEqual(1, filtered.results.count)
        XCTAssertEqual("newschan", filtered.results[0].id)
        XCTAssertTrue(filtered.results[0].live)
        XCTAssertEqual(500, filtered.results[0].viewers)
        XCTAssertEqual(2, SearchCore.parseTwitchDirectory(dir, filterKw: nil)
            .results.count)
        XCTAssertEqual(1, SearchCore.parseTwitchDirectory(dir,
            filterKw: "valorant").results.count)
        // 零結果誠實：過濾不到就是 0，不假裝有結果
        XCTAssertEqual(0, SearchCore.parseTwitchDirectory(dir,
            filterKw: "不存在的關鍵字xyz").results.count)
        // 精確分類 game(name) streams
        let game = try json("""
        {"data":{"game":{"streams":{"edges":[
          {"node":{"title":"match","viewersCount":10,
           "broadcaster":{"login":"g1","displayName":"G1"},
           "game":{"displayName":"VALORANT"}}}
        ]}}}}
        """)
        XCTAssertEqual("g1", SearchCore.parseTwitchDirectory(game,
            filterKw: nil).results[0].id)
        // 精確頻道 user(login)：未開播時只看直播要濾掉
        let user = try json("""
        {"data":{"user":{"login":"xqc","displayName":"xQc","stream":null}}}
        """)
        XCTAssertEqual(0, SearchCore.parseTwitchUser(user, liveOnly: true)
            .results.count)
        let offline = SearchCore.parseTwitchUser(user, liveOnly: false)
        XCTAssertEqual(1, offline.results.count)
        XCTAssertEqual("未開播", offline.results[0].meta)
        let liveUser = try json("""
        {"data":{"user":{"login":"riotgames","displayName":"Riot Games",
         "stream":{"title":"比賽","viewersCount":777,
                   "game":{"displayName":"League of Legends"}}}}}
        """)
        let live = SearchCore.parseTwitchUser(liveUser, liveOnly: true)
        XCTAssertEqual(1, live.results.count)
        XCTAssertTrue(live.results[0].live)
        XCTAssertEqual(777, live.results[0].viewers)
        // 查無頻道（user null）誠實回 0
        let none = try json("{\"data\":{\"user\":null}}")
        XCTAssertEqual(0, SearchCore.parseTwitchUser(none, liveOnly: false)
            .results.count)
    }

    func testChatAuthCore() throws {
        let clientId = "123456789-abcdef.apps.googleusercontent.com"
        XCTAssertEqual("com.googleusercontent.apps.123456789-abcdef",
                       ChatAuthCore.reversedClientScheme(clientId))
        XCTAssertNil(ChatAuthCore.reversedClientScheme("not-a-client-id"))
        let authURL = ChatAuthCore.googleAuthURL(
            clientId: clientId, challenge: "CHAL", state: "STATE")
        XCTAssertTrue(authURL?.contains("code_challenge=CHAL") ?? false)
        XCTAssertTrue(authURL?.contains("youtube.force-ssl") ?? false)
        let tokenBody = ChatAuthCore.googleTokenBody(
            clientId: clientId, code: "CODE", verifier: "VER")
        XCTAssertTrue(tokenBody?.contains("code_verifier=VER") ?? false)
        XCTAssertFalse(tokenBody?.contains("client_secret") ?? true)
        // 回呼解析
        let cb = URL(string: "com.googleusercontent.apps.123456789-abcdef:/oauth2redirect?code=CODE&state=STATE")!
        let parsed = ChatAuthCore.parseCallback(cb)
        XCTAssertEqual("CODE", parsed.code)
        XCTAssertEqual("STATE", parsed.state)
        // Twitch device flow body
        XCTAssertTrue(ChatAuthCore.twitchDeviceBody(clientId: "CID")
            .contains("user%3Awrite%3Achat"))
        // 送出組裝
        let insert = ChatAuthCore.youtubeInsertBody(
            liveChatId: "LC1", text: "hello")
        let snippet = insert["snippet"] as? [String: Any]
        XCTAssertEqual("LC1", snippet?["liveChatId"] as? String)
        let videos = try json("""
        {"items":[{"liveStreamingDetails":{"activeLiveChatId":"LC9"}}]}
        """)
        XCTAssertEqual("LC9", ChatAuthCore.activeLiveChatId(videos))
        XCTAssertNil(ChatAuthCore.activeLiveChatId(try json("{\"items\":[]}")))
        let sendBody = ChatAuthCore.twitchSendBody(
            broadcasterId: "B1", senderId: "S1", message: "hi")
        XCTAssertEqual("B1", sendBody["broadcaster_id"] as? String)
        let dropped = try json("""
        {"data":[{"is_sent":false,"drop_reason":{"message":"slow mode"}}]}
        """)
        XCTAssertEqual("slow mode", ChatAuthCore.twitchDropReason(dropped))
        let sent = try json("{\"data\":[{\"is_sent\":true}]}")
        XCTAssertNil(ChatAuthCore.twitchDropReason(sent))
        // 官方 App 深連結（免登入複製貼上）
        let yt = ChatAuthCore.officialAppLinks(
            youtubeId: "abc12345678", twitchChannel: nil)
        XCTAssertEqual("youtube://watch?v=abc12345678", yt?.app)
        XCTAssertEqual("https://www.youtube.com/watch?v=abc12345678", yt?.web)
        let tw = ChatAuthCore.officialAppLinks(
            youtubeId: nil, twitchChannel: "valorant")
        XCTAssertEqual("twitch://stream/valorant", tw?.app)
        XCTAssertEqual("https://www.twitch.tv/valorant", tw?.web)
        // 錯誤分類白話
        XCTAssertTrue(ChatAuthCore.classifySendError(
            platform: "YouTube", httpCode: 401, body: "")
            .contains("重新登入"))
        XCTAssertTrue(ChatAuthCore.classifySendError(
            platform: "Twitch", httpCode: 403, body: "forbidden")
            .contains("403"))
    }

    func testWizardSteps() {
        let google = ChatAuthCore.wizardSteps(platform: "google")
        XCTAssertEqual(7, google.count)
        // iOS 類型用戶端步驟要給 Bundle ID 一鍵複製
        let bundleCopy = google.flatMap { $0.copies }
            .first { $0.label == "Bundle ID" }
        XCTAssertEqual("com.ailivetranslate.app", bundleCopy?.value)
        XCTAssertEqual(1, google[5].input)
        XCTAssertEqual(3, google[6].input)
        let twitch = ChatAuthCore.wizardSteps(platform: "twitch")
        XCTAssertEqual(5, twitch.count)
        // v0.2.2：精靈明講登入後搜尋共用 token、scope 最小
        XCTAssertTrue(twitch[0].body.contains("官方完整搜尋"))
        XCTAssertTrue(twitch[4].body.contains("搜尋也會改走官方完整搜尋"))
        XCTAssertEqual("user:write:chat", ChatAuthCore.twitchScope)
        XCTAssertTrue(ChatAuthCore.twitchDeviceBody(clientId: "CID")
            .contains("scopes=user%3Awrite%3Achat"))
        XCTAssertEqual(2, twitch[3].input)
        XCTAssertEqual(3, twitch[4].input)
        // 每步都有標題與白話內文
        for step in google + twitch {
            XCTAssertFalse(step.title.isEmpty)
            XCTAssertFalse(step.body.isEmpty)
        }
    }

    func testExtractYtInitialData() {
        let html = "<script>var ytInitialData = {\"a\":{\"b\":\"}not end\"},\"c\":1};</script>"
        let data = LiveChatCore.extractYtInitialData(html)
        XCTAssertEqual(1, (data?["c"] as? NSNumber)?.intValue)
        let keyHtml = "\"INNERTUBE_API_KEY\":\"KEY123\",\"INNERTUBE_CLIENT_VERSION\":\"2.20261217.11.00\""
        XCTAssertEqual("KEY123", LiveChatCore.innertubeApiKey(keyHtml))
        XCTAssertEqual("2.20261217.11.00",
                       LiveChatCore.innertubeClientVersion(keyHtml))
    }

    // v0.2.1 同步 Android v1.6.14：字幕開關
    func testSubtitleToggleLabel() {
        XCTAssertEqual("字幕：開",
                       SettingsStore.subtitleToggleLabel(visible: true))
        XCTAssertEqual("字幕：關",
                       SettingsStore.subtitleToggleLabel(visible: false))
    }

    func testSubtitleVisiblePreferencePersists() {
        let d = UserDefaults.standard
        let oldSub = d.object(forKey: "subtitleVisible")
        let oldSearch = d.object(forKey: "searchCollapsed")
        defer {
            if let v = oldSub { d.set(v, forKey: "subtitleVisible") }
            else { d.removeObject(forKey: "subtitleVisible") }
            if let v = oldSearch { d.set(v, forKey: "searchCollapsed") }
            else { d.removeObject(forKey: "searchCollapsed") }
        }
        // 未設定時預設：字幕顯示、搜尋收合
        d.removeObject(forKey: "subtitleVisible")
        d.removeObject(forKey: "searchCollapsed")
        let s1 = SettingsStore()
        XCTAssertTrue(s1.subtitleVisible)
        XCTAssertTrue(s1.searchCollapsed)
        XCTAssertEqual("字幕：開", s1.subtitleToggleLabel)
        // 切換後新實例讀回偏好（記住）
        s1.subtitleVisible = false
        s1.searchCollapsed = false
        let s2 = SettingsStore()
        XCTAssertFalse(s2.subtitleVisible)
        XCTAssertFalse(s2.searchCollapsed)
        XCTAssertEqual("字幕：關", s2.subtitleToggleLabel)
    }
}
