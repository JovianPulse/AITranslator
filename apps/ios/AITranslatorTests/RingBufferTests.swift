import XCTest
@testable import AITranslator

// v0.3.0 ReplayKit 骨架單元測試（模擬器執行）：ring buffer 寫讀、
// 溢位丟棄回報、格式轉換。真機廣播流程需簽章＋iPhone，未驗證。
final class RingBufferTests: XCTestCase {
    private func tempURL() -> URL {
        FileManager.default.temporaryDirectory
            .appendingPathComponent("ring-test-\(UUID().uuidString).bin")
    }

    func testWriteReadRoundTrip() {
        let url = tempURL()
        defer { try? FileManager.default.removeItem(at: url) }
        let ring = SharedAudioRingBuffer(url: url, capacity: 1024)
        XCTAssertNotNil(ring)
        ring?.write([1, 2, 3, -4, 5])
        XCTAssertEqual(ring?.writeSeq, 5)
        let result = ring?.read(fromSeq: 0)
        XCTAssertEqual(result?.samples, [1, 2, 3, -4, 5])
        XCTAssertEqual(result?.nextSeq, 5)
        XCTAssertEqual(result?.dropped, 0)
        // 無新資料時回空、序號不動
        let empty = ring?.read(fromSeq: 5)
        XCTAssertEqual(empty?.samples.count, 0)
        XCTAssertEqual(empty?.nextSeq, 5)
    }

    func testWrapAroundAndOverflowDropped() {
        let url = tempURL()
        defer { try? FileManager.default.removeItem(at: url) }
        let ring = SharedAudioRingBuffer(url: url, capacity: 8)
        XCTAssertNotNil(ring)
        ring?.write((0..<20).map { Int16($0) })
        XCTAssertEqual(ring?.writeSeq, 20)
        // 落後超過容量：只剩最後 8 個，丟棄 12 誠實回報
        let result = ring?.read(fromSeq: 0)
        XCTAssertEqual(result?.dropped, 12)
        XCTAssertEqual(result?.samples, (12..<20).map { Int16($0) })
        XCTAssertEqual(result?.nextSeq, 20)
    }

    func testMarkStartedResetsSeq() {
        let url = tempURL()
        defer { try? FileManager.default.removeItem(at: url) }
        let ring = SharedAudioRingBuffer(url: url, capacity: 64)
        ring?.write([9, 9, 9])
        ring?.markStarted(epochSeconds: 12345)
        XCTAssertEqual(ring?.writeSeq, 0)
        XCTAssertEqual(ring?.startedAt, 12345)
        ring?.write([7])
        XCTAssertEqual(ring?.read(fromSeq: 0).samples, [7])
    }

    func testConvertStereo48kToMono16k() {
        // 48kHz 立體聲 480 frames（10ms）→ 16kHz mono 約 160 樣本
        var interleaved: [Float] = []
        for _ in 0..<480 { interleaved.append(0.5); interleaved.append(0.5) }
        let out = AudioConvert.toMono16kInt16(
            interleaved: interleaved, channels: 2, sourceRate: 48000)
        XCTAssertEqual(out.count, 160)
        XCTAssertTrue(out.allSatisfy { abs(Int($0) - 16384) <= 1 })
    }

    func testConvertInt16Mono16kPassthrough() {
        let input: [Int16] = [0, 16384, -16384, 32767]
        let out = AudioConvert.toMono16kInt16(
            interleaved: input, channels: 1, sourceRate: 16000)
        XCTAssertEqual(out.count, 4)
        XCTAssertEqual(out[0], 0)
        XCTAssertTrue(abs(Int(out[1]) - 16384) <= 1)
        XCTAssertTrue(abs(Int(out[2]) + 16384) <= 1)
    }

    func testConvertEmptyAndRms() {
        XCTAssertEqual(AudioConvert.toMono16kInt16(
            interleaved: [Float](), channels: 2, sourceRate: 48000).count, 0)
        XCTAssertEqual(AudioConvert.rms([]), 0)
        XCTAssertEqual(AudioConvert.rms([0, 0, 0]), 0)
        XCTAssertGreaterThan(AudioConvert.rms([16384, -16384]), 0.49)
    }
}
