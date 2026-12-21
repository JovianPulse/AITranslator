import XCTest
@testable import AITranslator

// iOS v0.4.0 Bilibili 單元測試（模擬器執行）。
// fixture 依 2026-12-21 沙盒真連線回應結構修剪（程式相同 headers）：
// nav 匿名 wbi_img 金鑰、WBI 搜尋影片／直播／番劇 code 0、
// view BV1xx411c7mD、pgc season ss28747、live room 6、
// player/wbi/v2 匿名字幕軌空陣列。Index-Translate 免費公開 API
// 沙盒低量實測 2/2 成功（約 7～8 秒），只測範本常數與文案，
// 不在 CI 打真 API（避免限流／不穩定）。
final class BilibiliCoreTests: XCTestCase {

    // ---------- 連結解析 ----------
    func testParseVideoLinks() {
        XCTAssertEqual(
            BilibiliCore.parseLink(
                "https://www.bilibili.com/video/BV1xx411c7mD"),
            .video(bvid: "BV1xx411c7mD", aid: nil, page: 1))
        XCTAssertEqual(
            BilibiliCore.parseLink(
                "https://m.bilibili.com/video/BV1xx411c7mD?p=3"),
            .video(bvid: "BV1xx411c7mD", aid: nil, page: 3))
        XCTAssertEqual(
            BilibiliCore.parseLink(
                "https://www.bilibili.com/video/av170001"),
            .video(bvid: nil, aid: 170001, page: 1))
        XCTAssertEqual(BilibiliCore.parseLink("BV1xx411c7mD"),
                       .video(bvid: "BV1xx411c7mD", aid: nil, page: 1))
        XCTAssertEqual(BilibiliCore.parseLink("av170001"),
                       .video(bvid: nil, aid: 170001, page: 1))
    }

    func testParseShareTextAndShortLink() {
        XCTAssertEqual(
            BilibiliCore.parseLink(
                "【字幕君交流场所】 https://www.bilibili.com/video/BV1xx411c7mD/?share_source=copy_web"),
            .video(bvid: "BV1xx411c7mD", aid: nil, page: 1))
        XCTAssertEqual(
            BilibiliCore.parseLink("快看這個 https://b23.tv/AbC123x 好看"),
            .shortLink("https://b23.tv/AbC123x"))
        // b23 裡夾 BV 號直接解析，不必轉址
        XCTAssertEqual(
            BilibiliCore.parseLink("https://b23.tv/BV1xx411c7mD"),
            .video(bvid: "BV1xx411c7mD", aid: nil, page: 1))
    }

    func testParseBangumiAndLive() {
        XCTAssertEqual(
            BilibiliCore.parseLink(
                "https://www.bilibili.com/bangumi/play/ep733316"),
            .episode(id: 733316))
        XCTAssertEqual(
            BilibiliCore.parseLink(
                "https://www.bilibili.com/bangumi/play/ss28747"),
            .season(id: 28747))
        XCTAssertEqual(
            BilibiliCore.parseLink("https://live.bilibili.com/7734200"),
            .live(roomId: 7734200))
        XCTAssertEqual(
            BilibiliCore.parseLink("https://live.bilibili.com/blanc/6"),
            .live(roomId: 6))
        XCTAssertEqual(BilibiliCore.parseLink("ep733316"),
                       .episode(id: 733316))
        XCTAssertEqual(BilibiliCore.parseLink("ss28747"),
                       .season(id: 28747))
    }

    func testParseRejectsNonBilibili() {
        XCTAssertNil(BilibiliCore.parseLink(
            "https://www.youtube.com/watch?v=gCNeDWCI0vo"))
        XCTAssertNil(BilibiliCore.parseLink("hello world"))
        XCTAssertNil(BilibiliCore.parseLink(""))
        XCTAssertNil(BilibiliCore.parseLink(nil))
    }

    func testCanonicalURL() {
        XCTAssertEqual(
            BiliLink.video(bvid: "BV1xx411c7mD", aid: nil, page: 2)
                .canonicalURL,
            "https://www.bilibili.com/video/BV1xx411c7mD?p=2")
        XCTAssertEqual(BiliLink.live(roomId: 6).canonicalURL,
                       "https://live.bilibili.com/6")
        XCTAssertEqual(BiliLink.season(id: 28747).canonicalURL,
                       "https://www.bilibili.com/bangumi/play/ss28747")
    }

    // ---------- 官方嵌入 ----------
    func testEmbedURLs() {
        XCTAssertEqual(
            BilibiliCore.embedURL(bvid: "BV1xx411c7mD", aid: nil,
                                  cid: 62131, page: 1, danmaku: true),
            "https://player.bilibili.com/player.html"
                + "?isOutside=true&bvid=BV1xx411c7mD&cid=62131&p=1&danmaku=true&danmakuClosed=false&autoplay=false")
        // 官方分享碼格式：aid＋bvid＋cid＋page 一併帶
        XCTAssertEqual(
            BilibiliCore.embedURL(bvid: "BV19AngzXEaF",
                                  aid: 115270228117861,
                                  cid: 32650169373, page: 1,
                                  danmaku: true),
            "https://player.bilibili.com/player.html"
                + "?isOutside=true&aid=115270228117861"
                + "&bvid=BV19AngzXEaF&cid=32650169373&p=1"
                + "&danmaku=true&danmakuClosed=false&autoplay=false")
        XCTAssertEqual(
            BilibiliCore.embedURL(bvid: nil, aid: 170001, cid: nil,
                                  page: 2, danmaku: false),
            "https://player.bilibili.com/player.html"
                + "?isOutside=true&aid=170001&p=2&danmaku=false&danmakuClosed=true&autoplay=false")
        XCTAssertNil(BilibiliCore.embedURL(bvid: nil, aid: nil,
                                           cid: 1, page: 1,
                                           danmaku: true))
        XCTAssertEqual(
            BilibiliCore.liveEmbedURL(roomId: 7734200),
            "https://www.bilibili.com/blackboard/live/"
                + "live-activity-player.html?cid=7734200&quality=0")
    }

    // ---------- WBI 簽名 ----------
    func testMD5Vectors() {
        XCTAssertEqual(BilibiliCore.md5Hex(""),
                       "d41d8cd98f00b204e9800998ecf8427e")
        XCTAssertEqual(BilibiliCore.md5Hex("abc"),
                       "900150983cd24fb0d6963f7d28e17f72")
        XCTAssertEqual(BilibiliCore.md5Hex("愛翻譯"),
                       "93d0deb6319bae274e743707a069a175")
    }

    func testMixinKeyFromRealNavKeys() {
        // 2026-12-21 沙盒 nav 匿名回應的 wbi_img 檔名
        let img = BilibiliCore.wbiKey(
            fromURL: "https://i0.hdslb.com/bfs/wbi/7cd084941338484aae1ad9425b84077c.png")
        let sub = BilibiliCore.wbiKey(
            fromURL: "https://i0.hdslb.com/bfs/wbi/4932caff0ff746eab6f01bf08b70ac45.png")
        XCTAssertEqual(img, "7cd084941338484aae1ad9425b84077c")
        XCTAssertEqual(BilibiliCore.mixinKey(imgKey: img, subKey: sub),
                       "ea1db124af3c7062474693fa704f4ff8")
        XCTAssertEqual(BilibiliCore.mixinKey(imgKey: "short",
                                             subKey: "keys"), "")
    }

    func testSignedQueryVector() {
        // 與沙盒 Python 相同算法的固定向量（wts 固定）
        let q = BilibiliCore.signedQuery(
            params: [("search_type", "video"), ("keyword", "初音ミク"),
                     ("page", "1"), ("order", "totalrank")],
            mixin: "ea1db124af3c7062474693fa704f4ff8",
            wts: 1797786000)
        XCTAssertTrue(q.hasPrefix(
            "keyword=%E5%88%9D%E9%9F%B3%E3%83%9F%E3%82%AF"
                + "&order=totalrank&page=1&search_type=video"
                + "&wts=1797786000"))
        XCTAssertTrue(q.hasSuffix(
            "&w_rid=7eb0ec42ff13823e6f09696daec06cdb"))
    }

    func testSearchTypeAndOrder() {
        XCTAssertEqual(BilibiliCore.searchType(0), "video")
        XCTAssertEqual(BilibiliCore.searchType(1), "live")
        XCTAssertEqual(BilibiliCore.searchType(2), "media_bangumi")
        XCTAssertEqual(BilibiliCore.searchOrder(typeIdx: 0, sortIdx: 0),
                       "totalrank")
        XCTAssertEqual(BilibiliCore.searchOrder(typeIdx: 0, sortIdx: 1),
                       "click")
        XCTAssertEqual(BilibiliCore.searchOrder(typeIdx: 0, sortIdx: 2),
                       "pubdate")
        XCTAssertNil(BilibiliCore.searchOrder(typeIdx: 1, sortIdx: 1))
        XCTAssertNil(BilibiliCore.searchOrder(typeIdx: 2, sortIdx: 2))
    }

    // ---------- 搜尋解析（真連線 fixture 修剪） ----------
    func testParseSearchVideo() throws {
        let json = """
        {"code":0,"data":{"page":1,"numPages":50,"result":[
        {"type":"video","author":"佐倉流星_official","bvid":"BV1omUGzBEZG",
         "title":"【本家投稿】<em class=\\"keyword\\">初音ミク</em>・重音テト",
         "play":42182,"pubdate":1797674429,"duration":"2:34",
         "badgepay":false},
        {"type":"video","author":"某UP","bvid":"BV1xx411c7mD",
         "title":"付費影片","play":100,"pubdate":1797674429,
         "duration":"10:00","badgepay":true}]}}
        """
        let root = LiveChatCore.parseJSON(Data(json.utf8))
        let parsed = BilibiliCore.parseSearch(
            root, typeIdx: 0,
            now: Date(timeIntervalSince1970: 1797786000))
        XCTAssertEqual(parsed.numPages, 50)
        XCTAssertEqual(parsed.results.count, 2)
        XCTAssertEqual(parsed.results[0].platform, "bilibili")
        XCTAssertEqual(parsed.results[0].id,
                       "https://www.bilibili.com/video/BV1omUGzBEZG")
        XCTAssertEqual(parsed.results[0].url, parsed.results[0].id)
        XCTAssertEqual(parsed.results[0].title,
                       "【本家投稿】初音ミク・重音テト")
        XCTAssertEqual(parsed.results[0].channel, "佐倉流星_official")
        XCTAssertTrue(parsed.results[0].meta.contains("4.2萬"))
        XCTAssertTrue(parsed.results[1].meta.contains("付費"))
    }

    func testParseSearchLive() throws {
        let json = """
        {"code":0,"data":{"page":1,"numPages":11,"result":{"live_room":[
        {"roomid":1791269118,"title":"【歌】双旦活动中","uname":"水奈Rin",
         "online":27247,"live_status":1,"cate_name":"虚拟Singer"}],
        "live_user":[]}}}
        """
        let parsed = BilibiliCore.parseSearch(
            LiveChatCore.parseJSON(Data(json.utf8)), typeIdx: 1)
        XCTAssertEqual(parsed.results.count, 1)
        XCTAssertTrue(parsed.results[0].live)
        XCTAssertEqual(parsed.results[0].id,
                       "https://live.bilibili.com/1791269118")
        XCTAssertTrue(parsed.results[0].meta.contains("直播中"))
        XCTAssertTrue(parsed.results[0].meta.contains("虚拟Singer"))
    }

    func testParseSearchBangumi() throws {
        let json = """
        {"code":0,"data":{"page":1,"numPages":1,"result":[
        {"type":"media_bangumi","media_id":28223043,
         "title":"<em class=\\"keyword\\">凡人修仙传</em>",
         "season_id":28747,"pgc_season_id":28747,
         "season_type_name":"国创","areas":"中国大陆",
         "index_show":"更新至第205话",
         "badges":[{"text":"出品"}]}]}}
        """
        let parsed = BilibiliCore.parseSearch(
            LiveChatCore.parseJSON(Data(json.utf8)), typeIdx: 2)
        XCTAssertEqual(parsed.results.count, 1)
        XCTAssertEqual(
            parsed.results[0].id,
            "https://www.bilibili.com/bangumi/play/ss28747")
        XCTAssertEqual(parsed.results[0].title, "凡人修仙传")
        XCTAssertTrue(parsed.results[0].meta.contains("更新至第205话"))
    }

    func testParseSearchEmpty() {
        let parsed = BilibiliCore.parseSearch(
            ["code": 0, "data": ["numResults": 0, "numPages": 0]],
            typeIdx: 2)
        XCTAssertTrue(parsed.results.isEmpty)
        XCTAssertEqual(parsed.numPages, 0)
        XCTAssertTrue(BilibiliCore.parseSearch(nil, typeIdx: 0)
            .results.isEmpty)
    }

    // ---------- 資訊解析 ----------
    func testParseView() throws {
        let json = """
        {"code":0,"data":{"bvid":"BV1xx411c7mD","aid":2,
         "title":"字幕君交流场所","duration":2055,
         "owner":{"name":"碧诗"},
         "rights":{"pay":0,"ugc_pay":0,"arc_pay":0},
         "pages":[{"cid":62131,"page":1,"part":"","duration":2055},
                  {"cid":62132,"page":2,"part":"第二P","duration":60}]}}
        """
        let info = BilibiliCore.parseView(
            LiveChatCore.parseJSON(Data(json.utf8)))
        XCTAssertEqual(info?.bvid, "BV1xx411c7mD")
        XCTAssertEqual(info?.owner, "碧诗")
        XCTAssertEqual(info?.pages.count, 2)
        XCTAssertEqual(info?.pages[1].part, "第二P")
        XCTAssertNil(info?.payNote)
    }

    func testParseViewPayNote() throws {
        let json = """
        {"code":0,"data":{"bvid":"BV1xx411c7mD","aid":2,"title":"x",
         "rights":{"pay":0,"ugc_pay":1,"arc_pay":0},
         "pages":[{"cid":1,"page":1,"part":"","duration":1}]}}
        """
        let info = BilibiliCore.parseView(
            LiveChatCore.parseJSON(Data(json.utf8)))
        XCTAssertTrue(info?.payNote?.contains("不繞過") ?? false)
    }

    func testParseSeason() throws {
        let json = """
        {"code":0,"result":{"season_id":28747,"title":"凡人修仙传",
         "payment":{"tip":"大会员专享观看特权哦~"},
         "rights":{"area_limit":1846,"ban_area_show":1,
                   "can_watch":1,"is_preview":1},
         "episodes":[
          {"id":733316,"bvid":"BV1vT411d7QE","cid":1022370693,
           "long_title":"凡人风起天南1重制版","badge":""},
          {"id":733317,"bvid":"BV1vT411d7QF","cid":1022370694,
           "long_title":"凡人风起天南2重制版","badge":"限免"}]}}
        """
        let info = BilibiliCore.parseSeason(
            LiveChatCore.parseJSON(Data(json.utf8)))
        XCTAssertEqual(info?.title, "凡人修仙传")
        XCTAssertEqual(info?.episodes.count, 2)
        XCTAssertEqual(info?.episodes[0].epId, 733316)
        XCTAssertEqual(info?.episodes[1].badge, "限免")
        XCTAssertTrue(info?.areaLimit ?? false)
        XCTAssertTrue(info?.restrictionNote?.contains("地區限制") ?? false)
        XCTAssertTrue((info?.restrictionNote?.contains("大會員") ?? false)
                      || (info?.restrictionNote?.contains("大会员")
                          ?? false))
    }

    func testParseLiveInfo() throws {
        let json = """
        {"code":0,"data":{"room_id":7734200,"short_id":6,
         "title":"恭喜GBS获得冠军","live_status":1,"online":35188,
         "area_name":"游戏赛事"}}
        """
        let info = BilibiliCore.parseLiveInfo(
            LiveChatCore.parseJSON(Data(json.utf8)))
        XCTAssertEqual(info?.roomId, 7734200)
        XCTAssertEqual(info?.shortId, 6)
        XCTAssertTrue(info?.statusText.contains("直播中") ?? false)
    }

    // ---------- 字幕 ----------
    func testParseSubtitleTracksAnonymousEmpty() throws {
        // 沙盒真連線：匿名 player/wbi/v2 字幕軌為空陣列
        let json = """
        {"code":0,"data":{"subtitle":{"allow_submit":false,"lan":"",
         "lan_doc":"","subtitles":[]}}}
        """
        XCTAssertTrue(BilibiliCore.parseSubtitleTracks(
            LiveChatCore.parseJSON(Data(json.utf8))).isEmpty)
    }

    func testParseSubtitleTracksAndBody() throws {
        let json = """
        {"code":0,"data":{"subtitle":{"subtitles":[
         {"lan":"zh-CN","lan_doc":"中文（简体）","ai_type":1,
          "subtitle_url":"//aisubtitle.hdslb.com/bfs/ai_subtitle/x.json"},
         {"lan":"ja","lan_doc":"日本語","ai_type":0,
          "subtitle_url":"https://example.com/ja.json"}]}}}
        """
        let tracks = BilibiliCore.parseSubtitleTracks(
            LiveChatCore.parseJSON(Data(json.utf8)))
        XCTAssertEqual(tracks.count, 2)
        XCTAssertEqual(tracks[0].url,
                       "https://aisubtitle.hdslb.com/bfs/ai_subtitle/x.json")
        XCTAssertTrue(tracks[0].label.contains("AI 字幕"))

        let body = """
        {"body":[{"from":3.4,"to":5.0,"content":"第二句"},
                  {"from":1.2,"to":3.0,"content":"第一句"},
                  {"from":6.0,"to":7.0,"content":"  "}]}
        """
        let cues = BilibiliCore.parseSubtitleBody(
            LiveChatCore.parseJSON(Data(body.utf8)))
        XCTAssertEqual(cues.count, 2)
        XCTAssertEqual(cues[0].content, "第一句")
        XCTAssertEqual(BilibiliCore.cue(at: 2.0, in: cues)?.content,
                       "第一句")
        XCTAssertEqual(BilibiliCore.cue(at: 4.0, in: cues)?.content,
                       "第二句")
        XCTAssertNil(BilibiliCore.cue(at: 0.5, in: cues))
        XCTAssertNil(BilibiliCore.cue(at: 99, in: cues))
    }

    func testSubtitleClockCalibration() {
        var clock = BilibiliCore.SubtitleClock()
        let t0 = Date(timeIntervalSince1970: 1000)
        XCTAssertEqual(clock.time(at: t0), 0)
        clock.start(from: 0, at: t0)
        XCTAssertEqual(clock.time(at: t0.addingTimeInterval(10)), 10,
                       accuracy: 0.001)
        clock.nudge(5, at: t0.addingTimeInterval(10))
        XCTAssertEqual(clock.time(at: t0.addingTimeInterval(10)), 15,
                       accuracy: 0.001)
        clock.pause(at: t0.addingTimeInterval(12))
        XCTAssertEqual(clock.time(at: t0.addingTimeInterval(60)), 17,
                       accuracy: 0.001)
        clock.resume(at: t0.addingTimeInterval(60))
        XCTAssertEqual(clock.time(at: t0.addingTimeInterval(63)), 20,
                       accuracy: 0.001)
        clock.calibrate(to: 120, at: t0.addingTimeInterval(63))
        XCTAssertEqual(clock.time(at: t0.addingTimeInterval(64)), 121,
                       accuracy: 0.001)
        XCTAssertEqual(BilibiliCore.formatClock(65), "1:05")
        XCTAssertEqual(BilibiliCore.formatClock(3661), "1:01:01")
    }

    // ---------- 錯誤分類與邊界文案 ----------
    func testClassifyError412() {
        let msg = BilibiliCore.classifyError(
            httpCode: 412, apiCode: nil, message: "")
        XCTAssertTrue(msg.contains("風控"))
        XCTAssertTrue(msg.contains("開平台搜尋"))
        XCTAssertTrue(msg.contains("不偽造指紋"))
    }

    func testClassifyErrorLoginAndArea() {
        XCTAssertTrue(BilibiliCore.classifyError(
            httpCode: 200, apiCode: -101, message: "账号未登录")
            .contains("SESSDATA"))
        XCTAssertTrue(BilibiliCore.classifyError(
            httpCode: 200, apiCode: -10403, message: "")
            .contains("地區限制"))
        XCTAssertTrue(BilibiliCore.loginBoundaryNote
            .contains("不要求你貼 SESSDATA"))
        XCTAssertTrue(BilibiliCore.loginBoundaryNote
            .contains("OAuth"))
    }

    func testIndexTranslateTemplate() {
        XCTAssertEqual(BilibiliCore.indexTranslateBaseURL,
                       "https://index-translate.bilibili.com/v1")
        XCTAssertEqual(BilibiliCore.indexTranslateModel,
                       "Index-Translate-35B-A3B")
        XCTAssertTrue(BilibiliCore.indexTranslateNote
            .contains("文字會送 Bilibili"))
        XCTAssertTrue(BilibiliCore.indexTranslateNote.contains("非 SLA"))
        XCTAssertTrue(BilibiliCore.indexTranslateNote
            .contains("不能取得站內 AI 字幕"))
        // 範本內建台灣用語 prompt（只寫「中文」會輸出簡體）
        let prompt = BilibiliCore.indexTranslateSystemPrompt(
            targetLang: "zh-TW")
        XCTAssertTrue(prompt.contains("繁體中文（台灣）"))
        XCTAssertTrue(prompt.contains("嚴禁簡體字"))
        // v0.4.5：瀏覽器 UA＋Referer/Origin（WAF 412 對策）
        XCTAssertTrue(BilibiliCore.indexTranslateUserAgent
            .contains("Mozilla/5.0"))
        XCTAssertTrue(BilibiliCore.indexTranslateUserAgent
            .contains("Safari"))
        XCTAssertEqual(BilibiliCore.indexTranslateHeaders["Referer"],
                       "https://index-translate.bilibili.com/")
        XCTAssertEqual(BilibiliCore.indexTranslateHeaders["Origin"],
                       "https://index-translate.bilibili.com")
        XCTAssertEqual(BilibiliCore.indexTranslateTemplateName,
                       "B站 AI 翻譯（Index-Translate，免費免金鑰）")
        // 用途分開 prompt＋術語表
        let sub = BilibiliCore.indexPrompt(
            purpose: .subtitle, targetLang: "zh-TW",
            glossary: "配信=直播")
        XCTAssertTrue(sub.contains("保留行數與順序"))
        XCTAssertTrue(sub.contains("配信=直播"))
        XCTAssertTrue(BilibiliCore.indexPrompt(
            purpose: .chat, targetLang: "zh-TW").contains("彈幕"))
        XCTAssertTrue(BilibiliCore.indexPrompt(
            purpose: .image, targetLang: "zh-TW").contains("圖片"))
        // 字幕批次編號行解析：一致才接受，不一致回 nil 逐句重試
        XCTAssertEqual(
            BilibiliCore.numberedBatchText(["你好", "世界"]),
            "1. 你好\n2. 世界")
        XCTAssertEqual(
            BilibiliCore.parseNumberedBatch("1. 哈囉\n2. 世界啊",
                                            count: 2),
            ["哈囉", "世界啊"])
        XCTAssertNil(BilibiliCore.parseNumberedBatch(
            "只有一行沒有編號", count: 2))
        XCTAssertNil(BilibiliCore.parseNumberedBatch(
            "1. 只有第一句", count: 2))
        // 非預設：新安裝預設後端不是 Index-Translate
        let d = UserDefaults.standard
        let old = d.object(forKey: "backendType")
        d.removeObject(forKey: "backendType")
        XCTAssertNotEqual(SettingsStore().backendType, .indexTranslate)
        if let old = old { d.set(old, forKey: "backendType") }
    }

    func testStripTagsAndFormatCount() {
        XCTAssertEqual(
            BilibiliCore.stripTags(
                "a<em class=\"keyword\">b</em>c&amp;d"), "abc&d")
        XCTAssertEqual(BilibiliCore.formatCount(42182), "4.2萬")
        XCTAssertEqual(BilibiliCore.formatCount(35188), "3.5萬")
        XCTAssertEqual(BilibiliCore.formatCount(999), "999")
    }

    // ---------- v0.4.1 雙軌精修／搜尋翻譯／彈幕／草稿 ----------
    func testRefineAndDraftPrompts() {
        let refine = BilibiliCore.refinePrompt(
            targetLang: "zh-TW", context: "前一句\n後一句",
            glossary: "配信=直播")
        XCTAssertTrue(refine.contains("精修"))
        XCTAssertTrue(refine.contains("前後文"))
        XCTAssertTrue(refine.contains("配信=直播"))
        XCTAssertTrue(refine.contains("保留行數"))
        XCTAssertTrue(BilibiliCore.draftPrompt(
            tone: .polite, targetLangName: "日文").contains("禮貌"))
        XCTAssertTrue(BilibiliCore.draftPrompt(
            tone: .fan, targetLangName: "日文").contains("粉絲"))
    }

    func testDanmakuPacketRoundTrip() {
        let body = Data("{\"cmd\":\"DANMU_MSG\"}".utf8)
        let packet = BilibiliCore.danmakuPacket(op: 5, body: body)
        let parsed = BilibiliCore.parseDanmakuPackets(packet)
        XCTAssertEqual(parsed.count, 1)
        XCTAssertEqual(parsed[0].op, 5)
        XCTAssertEqual(parsed[0].body, body)
        // 兩包連接
        let two = BilibiliCore.parseDanmakuPackets(packet + packet)
        XCTAssertEqual(two.count, 2)
        XCTAssertTrue(BilibiliCore.parseDanmakuPackets(Data([1, 2]))
            .isEmpty)
    }

    func testParseDanmuMessage() throws {
        let json = """
        {"cmd":"DANMU_MSG:4:0:2:2:2:0","info":[[0,1,25,16777215],
         "こんばんは！",[12345,"テストユーザー"],[]]}
        """
        let msg = BilibiliCore.parseDanmuMessage(
            LiveChatCore.parseJSON(Data(json.utf8)))
        XCTAssertEqual(msg?.user, "テストユーザー")
        XCTAssertEqual(msg?.text, "こんばんは！")
        XCTAssertNil(BilibiliCore.parseDanmuMessage(
            ["cmd": "SEND_GIFT", "info": []]))
    }

    func testSearchDescParsed() throws {
        let json = """
        {"code":0,"data":{"numPages":1,"result":[
         {"bvid":"BV1xx411c7mD","title":"標題","author":"UP主",
          "description":"這是簡介","play":10,"duration":"1:00"}]}}
        """
        let parsed = BilibiliCore.parseSearch(
            LiveChatCore.parseJSON(Data(json.utf8)), typeIdx: 0)
        XCTAssertEqual(parsed.results[0].desc, "這是簡介")
    }

    // ---------- 播放前狀態判定 ----------
    func testVerdictDeletedAndBadLink() {
        let deleted = BilibiliCore.verdict(
            apiCode: -404, message: "啥都木有", info: nil,
            requestedPage: 1)
        XCTAssertEqual(deleted.kind, .blocked)
        XCTAssertFalse(deleted.canEmbed)
        XCTAssertTrue(deleted.message.contains("在 Bilibili 開啟"))
        let bad = BilibiliCore.verdict(
            apiCode: -400, message: "请求错误", info: nil,
            requestedPage: 1)
        XCTAssertEqual(bad.kind, .blocked)
        let area = BilibiliCore.verdict(
            apiCode: -10403, message: "", info: nil, requestedPage: 1)
        XCTAssertEqual(area.kind, .blocked)
        let unknown = BilibiliCore.verdict(
            apiCode: -999, message: "x", info: nil, requestedPage: 1)
        XCTAssertEqual(unknown.kind, .unknown)
        XCTAssertTrue(unknown.canEmbed)
    }

    func testVerdictNoReprintReproCase() throws {
        // 複現 BV19AngzXEaF：主站可播、state 0，但 no_reprint=1
        // 外鏈嵌入回官方錯誤頁，必須判定不嵌入＋官方開啟備援。
        let json = """
        {"code":0,"data":{"bvid":"BV19AngzXEaF",
        "aid":115270228117861,"cid":32650169373,"state":0,
        "title":"我玩了最有趣的解谜益智游戏！结果！？",
        "rights":{"no_reprint":1,"pay":0},
        "pages":[{"cid":32650169373,"page":1,"part":"x"}]}}
        """
        let root = try XCTUnwrap(
            JSONSerialization.jsonObject(
                with: Data(json.utf8)) as? [String: Any])
        let info = try XCTUnwrap(BilibiliCore.parseView(root))
        XCTAssertTrue(info.noReprint)
        let v = BilibiliCore.verdict(
            apiCode: 0, message: "OK", info: info, requestedPage: 1)
        XCTAssertEqual(v.kind, .blocked)
        XCTAssertTrue(v.message.contains("禁止轉載"))
        XCTAssertTrue(v.message.contains("在 Bilibili 開啟"))
    }

    func testVerdictPlayablePageAndCid() throws {
        let json = """
        {"code":0,"data":{"bvid":"BV1xx411c7mD","aid":2,"state":0,
        "rights":{"no_reprint":0},
        "pages":[{"cid":111,"page":1},{"cid":222,"page":2}]}}
        """
        let root = try XCTUnwrap(
            JSONSerialization.jsonObject(
                with: Data(json.utf8)) as? [String: Any])
        let info = try XCTUnwrap(BilibiliCore.parseView(root))
        let v2 = BilibiliCore.verdict(
            apiCode: 0, message: "", info: info, requestedPage: 2)
        XCTAssertEqual(v2.kind, .playable)
        XCTAssertEqual(v2.selectedPage, 2)
        XCTAssertEqual(v2.selectedCid, 222)
        let v9 = BilibiliCore.verdict(
            apiCode: 0, message: "", info: info, requestedPage: 9)
        XCTAssertEqual(v9.selectedPage, 1)
        XCTAssertTrue(v9.message.contains("第 9 P 不存在"))
    }

    func testVerdictStateLocked() throws {
        var info = BilibiliCore.BiliVideoInfo()
        info.bvid = "BV1xx411c7mD"; info.state = -4
        var page = BilibiliCore.BiliPage(); page.cid = 1
        info.pages = [page]
        let v = BilibiliCore.verdict(
            apiCode: 0, message: "", info: info, requestedPage: 1)
        XCTAssertEqual(v.kind, .blocked)
    }

    func testParseEpIdParam() {
        XCTAssertEqual(
            BilibiliCore.parseLink(
                "https://www.bilibili.com/bangumi/play/ss28747?ep_id=733316"),
            .episode(id: 733316))
    }

    // ---------- 無聲／幻覺門檻 ----------
    func testAudioGateSilence() {
        var gate = AudioGate()
        XCTAssertFalse(gate.shouldFeed(rms: 0))
        XCTAssertFalse(gate.shouldFeed(rms: 0.0005))
        XCTAssertTrue(gate.shouldFeed(rms: 0.05))
        // hangover：句中短停頓仍送，持續無聲後停送
        XCTAssertTrue(gate.shouldFeed(rms: 0))
        for _ in 0..<AudioGate.hangoverBuffers {
            _ = gate.shouldFeed(rms: 0)
        }
        XCTAssertFalse(gate.shouldFeed(rms: 0))
    }

    func testHallucinationDiscard() {
        XCTAssertTrue(AudioGate.isLikelyHallucination(
            text: "ああああああああ", avgConfidence: 0.1))
        XCTAssertTrue(AudioGate.isLikelyHallucination(
            text: "同じ同じ同じ同じ", avgConfidence: 0.2))
        XCTAssertFalse(AudioGate.isLikelyHallucination(
            text: "今日はいい天気ですね", avgConfidence: 0.9))
        // 無信心資料（0）不單獨丟棄，避免誤殺
        XCTAssertFalse(AudioGate.isLikelyHallucination(
            text: "今日はいい天気ですね", avgConfidence: 0))
        XCTAssertEqual(AudioGate.avgConfidence([0, 0.5, 1.0]), 0.75)
        XCTAssertEqual(AudioGate.avgConfidence([0, 0]), 0)
    }
}
