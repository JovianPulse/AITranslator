import XCTest
@testable import AITranslator

// 斷句／繁體保障／字幕句點（iOS v0.4.2／macOS v0.1.2 同步）
final class SegmentationZhTests: XCTestCase {
    func testShortFragmentMerged() {
        var s = SentenceSegmenter()
        XCTAssertTrue(s.ingest("今日は", isFinal: true, now: 0).isEmpty)
        XCTAssertTrue(s.tick(now: 1).isEmpty)  // 短碎片不強制成句
        let out = s.ingest("とても暑いです", isFinal: true, now: 2)
            + s.tick(now: 3)
        XCTAssertEqual(out.map(\.text), ["今日はとても暑いです"])
    }
    func testContinuationEndingsHeld() {
        for tail in ["彼は学校に行って", "今日は雨が", "因為今天下雨所以",
                     "我想去但是"] {
            var s = SentenceSegmenter()
            _ = s.ingest(tail, isFinal: true, now: 0)
            XCTAssertTrue(s.tick(now: 2).isEmpty, tail)
            XCTAssertFalse(s.tick(now: 8).isEmpty, tail)  // 最大等待
        }
    }
    func testPauseAndPunctuation() {
        var s = SentenceSegmenter()
        let out = s.ingest("こんにちは。今日は暑いですね",
                           isFinal: false, now: 0)
        XCTAssertEqual(out.map(\.text), ["こんにちは。"])
        XCTAssertEqual(out.first?.reason, "句末標點")
        XCTAssertTrue(s.tick(now: 0.5).isEmpty)
        let paused = s.tick(now: 1.0)
        XCTAssertEqual(paused.map(\.text), ["今日は暑いですね"])
        XCTAssertEqual(paused.first?.reason, "停頓")
        XCTAssertEqual(paused.first?.context, ["こんにちは。"])
    }
    func testPartialToFinalNoForcedSentence() {
        var s = SentenceSegmenter()
        XCTAssertTrue(s.ingest("今日はとても", isFinal: false,
                               now: 0).isEmpty)
        XCTAssertEqual(s.partialText, "今日はとても")
        XCTAssertFalse(s.partialText.hasSuffix("。"))
        _ = s.ingest("今日はとても暑いです", isFinal: true, now: 1)
        XCTAssertEqual(s.tick(now: 2).map(\.text),
                       ["今日はとても暑いです"])
    }
    func testContextInstructionOnlyNewSentence() {
        let c = SentenceSegmenter.contextInstruction(
            context: ["前の文です。"])
        XCTAssertTrue(c.contains("不要翻譯"))
        XCTAssertTrue(c.contains("只輸出新句"))
        XCTAssertTrue(c.contains("不要加句尾句點"))
    }
    func testSubtitlePunctuation() {
        XCTAssertEqual(SubtitlePunctuation.display("今天很熱。"), "今天很熱")
        XCTAssertEqual(SubtitlePunctuation.display("Hello world."),
                       "Hello world")
        XCTAssertEqual(SubtitlePunctuation.display("真的嗎？"), "真的嗎？")
        XCTAssertEqual(SubtitlePunctuation.display("太好了！"), "太好了！")
        XCTAssertEqual(SubtitlePunctuation.display("等一下…"), "等一下…")
        XCTAssertEqual(SubtitlePunctuation.display("價格是 3.5 元"),
                       "價格是 3.5 元")
        XCTAssertEqual(SubtitlePunctuation.display("U.S. 是美國"),
                       "U.S. 是美國")
        // 合併無假句點
        var s = SentenceSegmenter()
        _ = s.ingest("今日は暑い。", isFinal: false, now: 0)
        // 句末標點後無後續不立即定稿；partial 顯示保留原文標點，
        // 字幕層移除句尾句點
        XCTAssertEqual(SubtitlePunctuation.display(s.partialText),
                       "今日は暑い")
    }
    func testTraditionalChinese() {
        let out = TraditionalChinese.normalize(
            "这个软件的视频和网络信息", targetLang: "zh-TW")
        XCTAssertTrue(out.contains("軟體"), out)
        XCTAssertTrue(out.contains("影片"), out)
        XCTAssertTrue(out.contains("網路"), out)
        XCTAssertTrue(out.contains("資訊"), out)
        XCTAssertFalse(TraditionalChinese.containsSimplifiedOnly(out), out)
        // zh-CN 不誤轉
        XCTAssertEqual(TraditionalChinese.normalize(
            "这个软件", targetLang: "zh-CN"), "这个软件")
        // 已是繁體不破壞
        XCTAssertEqual(TraditionalChinese.normalize(
            "這個軟體的影片", targetLang: "zh-TW"), "這個軟體的影片")
    }
    func testSubtitleWrapTwoLines() {
        let w = SubtitleWrap.wrap("今天天氣很好，我們一起去公園散步吧好嗎")
        XCTAssertLessThanOrEqual(w.split(separator: "\n").count, 2)
    }
}
