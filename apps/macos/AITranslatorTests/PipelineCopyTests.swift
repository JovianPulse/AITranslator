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
