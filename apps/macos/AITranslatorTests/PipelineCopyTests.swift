import XCTest
@testable import AITranslator

// 雲端翻譯下載提示修正（iOS v0.4.2／macOS v0.1.2 同步）：
// ① 語音轉文字與 ② 文字翻譯分清；雲端/Index 不需下載模型；
// 系統語音辨識資產不是翻譯模型；免下載文字路徑不被辨識提示擋住。
final class PipelineCopyTests: XCTestCase {
    func testCloudAndIndexSayNoDownload() {
        for type in [BackendType.openAICompatible, .indexTranslate] {
            let note = PipelineCopy.translationDownloadNote(type)
            XCTAssertTrue(note.contains("② 文字翻譯"), note)
            XCTAssertTrue(note.contains("不需下載模型"), note)
            XCTAssertFalse(note.contains("下載語言"), note)
        }
        XCTAssertTrue(PipelineCopy.translationDownloadNote(.windowsLocal)
            .contains("本裝置不需下載翻譯模型"))
        XCTAssertTrue(PipelineCopy.translationDownloadNote(.none)
            .contains("不需下載模型"))
    }
    func testRecognitionAssetIsNotTranslationModel() {
        XCTAssertTrue(PipelineCopy.recognitionStep
            .contains("① 語音轉文字（辨識）"))
        XCTAssertTrue(PipelineCopy.recognitionStep
            .contains("系統語音辨識資產"))
        XCTAssertTrue(PipelineCopy.recognitionStep
            .contains("不是翻譯模型"))
        XCTAssertTrue(PipelineCopy.speechUnavailable
            .contains("不是翻譯模型"))
        XCTAssertTrue(PipelineCopy.speechUnavailable
            .contains("② 文字翻譯不受影響"))
    }
    func testTextOnlyPathsBypassRecognition() {
        for path in ["官方字幕", "聊天／彈幕", "搜尋結果", "純文字"] {
            XCTAssertTrue(PipelineCopy.textOnlyPathsNote.contains(path))
        }
        XCTAssertTrue(PipelineCopy.textOnlyPathsNote
            .contains("不經 ① 語音辨識"))
        XCTAssertTrue(PipelineCopy.ocrNote.contains("Apple Vision"))
        XCTAssertTrue(PipelineCopy.ocrNote.contains("免下載"))
        XCTAssertTrue(PipelineCopy.ocrNote.contains("不使用語音辨識"))
    }
    func testTwoStepNoteKeepsBothSteps() {
        let note = PipelineCopy.twoStepNote(.indexTranslate)
        XCTAssertTrue(note.contains("① 語音轉文字"))
        XCTAssertTrue(note.contains("② 文字翻譯"))
        XCTAssertTrue(note.contains("不需下載模型"))
    }
}

// v0.4.4／v0.1.4 問題盤點：Bilibili 登入導向攔截、翻譯延遲診斷、
// Google 用戶端類型與平台文案（iOS／macOS 同步）。
final class IssueFixTests: XCTestCase {
    func testBilibiliLoginURLDetection() {
        XCTAssertTrue(BilibiliCore.isBilibiliLoginURL(
            "https://passport.bilibili.com/login?gourl=x"))
        XCTAssertTrue(BilibiliCore.isBilibiliLoginURL(
            "https://www.bilibili.com/login"))
        XCTAssertFalse(BilibiliCore.isBilibiliLoginURL(
            "https://player.bilibili.com/player.html?bvid=BV1"))
        XCTAssertFalse(BilibiliCore.isBilibiliLoginURL(
            "https://www.bilibili.com/video/BV1xx"))
        XCTAssertFalse(BilibiliCore.isBilibiliLoginURL(
            "https://passport.example.com/login"))
        XCTAssertTrue(BilibiliCore.loginRedirectPrompt
            .contains("已攔下不在播放器內"))
        XCTAssertTrue(BilibiliCore.loginRedirectPrompt
            .contains("QR 掃碼登入"))
        XCTAssertTrue(BilibiliCore.loginRedirectPrompt
            .contains(BilibiliCore.systemAudioName))
    }
    func testLoginBoundaryUsesPlatformAudioName() {
        // v0.1.6 QR 登入後邊界文案改掃碼/Keychain，
        // 平台音訊名仍在導向提示中（上一測試驗證）。
        XCTAssertTrue(BilibiliCore.loginBoundaryNote
            .contains("QR 掃碼登入"))
        XCTAssertTrue(BilibiliCore.loginBoundaryNote
            .contains("Keychain"))
        XCTAssertTrue(BilibiliCore.loginBoundaryNote
            .contains("非官方文件"))
        #if os(macOS)
        XCTAssertFalse(BilibiliCore.loginBoundaryNote
            .contains("ReplayKit"))
        #endif
    }
    func testLatencyStatsSummary() {
        var stats = TranslationLatencyStats()
        XCTAssertTrue(stats.summary.contains("尚無紀錄"))
        stats.record(seconds: 1.2, purpose: "字幕", success: true)
        stats.record(seconds: 2.8, purpose: "字幕", success: true)
        stats.record(seconds: 9, purpose: "聊天", success: false)
        XCTAssertEqual(stats.averageSeconds, 2.0, accuracy: 0.001)
        XCTAssertTrue(stats.summary.contains("平均 2.0 秒"))
        XCTAssertTrue(stats.summary.contains("失敗 1 次"))
        for _ in 0..<30 {
            stats.record(seconds: 5, purpose: "字幕", success: true)
        }
        XCTAssertEqual(stats.samples.count, 20)
        XCTAssertTrue(stats.summary.contains("偏慢"))
    }
    func testGoogleClientTypeNote() {
        let note = ChatAuthCore.googleClientTypeNote
        XCTAssertTrue(note.contains("「iOS」類型"), note)
        XCTAssertTrue(note.contains(ChatAuthCore.bundleId), note)
        XCTAssertTrue(note.contains("不要選"), note)
        XCTAssertTrue(note.contains("桌面應用程式"), note)
        for step in ChatAuthCore.wizardSteps(platform: "google")
            + ChatAuthCore.wizardSteps(platform: "twitch") {
            #if os(macOS)
            XCTAssertFalse(step.body.contains("你手機"), step.body)
            XCTAssertFalse(step.body.contains("清除手機"), step.body)
            #endif
        }
    }
}
