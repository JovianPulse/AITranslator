import Foundation

// 愛翻譯 iOS v0.3.0 — ReplayKit 系統音訊共享環形緩衝（主 App 與
// Broadcast Upload Extension 共用，純 Foundation 可單元測試）。
// 架構：extension 只處理 .audioApp，轉 16kHz mono Int16 寫入 App
// Group 容器內的 mmap ring buffer（約 30 秒）；主 App 讀取餵 Apple
// Speech 辨識。extension 程序記憶體上限約 50MB，不跑模型、不連網路。
// 溢位（讀取落後超過容量）由讀取端偵測序號缺口並回報丟棄樣本數，
// 不假裝完整。真機廣播流程需簽章＋iPhone，未驗證（見 README）。

public enum SharedAudio {
    public static let appGroupId = "group.com.ailivetranslate.app"
    public static let broadcastBundleId = "com.ailivetranslate.app.broadcast"
    public static let sampleRate = 16000
    public static let capacitySamples = 16000 * 30  // 約 30 秒
    public static let fileName = "system-audio-ring.bin"
    public static let darwinNotification = "com.ailivetranslate.app.system-audio"

    /// App Group 容器內的 ring buffer 檔；無 entitlement（未簽章／
    /// 模擬器）時退回暫存目錄，僅供建置與單元測試，真機需簽章。
    public static func ringBufferURL() -> URL {
        if let container = FileManager.default
            .containerURL(forSecurityApplicationGroupIdentifier: appGroupId) {
            return container.appendingPathComponent(fileName)
        }
        return FileManager.default.temporaryDirectory
            .appendingPathComponent(fileName)
    }
}

// 檔頭 64 bytes：magic(8) version(4) capacity(4) sampleRate(4)
// reserved(4) writeSeq(8, 已寫入總樣本數) startedAt(8, epoch 秒)
// 其餘保留。樣本區緊接檔頭，Int16 小端，序號 s 存在 s % capacity。
public final class SharedAudioRingBuffer {
    public static let headerBytes = 64
    private static let magic: UInt64 = 0x4149_5452_5249_4E47  // "AITRRING"

    public let capacity: Int
    private var base: UnsafeMutableRawPointer?
    private var mapLength: Int = 0
    private var fd: Int32 = -1
    private let lock = NSLock()

    public init?(url: URL, capacity: Int = SharedAudio.capacitySamples) {
        self.capacity = capacity
        let length = Self.headerBytes + capacity * MemoryLayout<Int16>.size
        mapLength = length
        fd = open(url.path, O_CREAT | O_RDWR, 0o600)
        guard fd >= 0 else { return nil }
        // 檔案不足長度時擴充（新檔）；已存在且較大則沿用。
        var st = stat()
        if fstat(fd, &st) == 0, st.st_size < off_t(length) {
            guard ftruncate(fd, off_t(length)) == 0 else { close(fd); return nil }
        }
        let ptr = mmap(nil, length, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0)
        guard ptr != MAP_FAILED, let ptr = ptr else { close(fd); return nil }
        base = ptr
        if readUInt64(offset: 0) != Self.magic
            || readUInt32(offset: 12) != UInt32(capacity) {
            resetLocked()
        }
    }

    deinit {
        if let base = base { munmap(base, mapLength) }
        if fd >= 0 { close(fd) }
    }

    private func readUInt64(offset: Int) -> UInt64 {
        base!.loadUnaligned(fromByteOffset: offset, as: UInt64.self)
    }
    private func readUInt32(offset: Int) -> UInt32 {
        base!.loadUnaligned(fromByteOffset: offset, as: UInt32.self)
    }
    private func writeUInt64(_ v: UInt64, offset: Int) {
        base!.storeBytes(of: v, toByteOffset: offset, as: UInt64.self)
    }
    private func writeUInt32(_ v: UInt32, offset: Int) {
        base!.storeBytes(of: v, toByteOffset: offset, as: UInt32.self)
    }

    /// 已寫入總樣本數（序號上界）。
    public var writeSeq: UInt64 {
        lock.lock(); defer { lock.unlock() }
        return readUInt64(offset: 24)
    }

    /// 廣播開始時間（epoch 秒，0 = 未開始）。
    public var startedAt: UInt64 {
        lock.lock(); defer { lock.unlock() }
        return readUInt64(offset: 32)
    }

    public func reset() {
        lock.lock(); defer { lock.unlock() }
        resetLocked()
    }

    private func resetLocked() {
        writeUInt64(Self.magic, offset: 0)
        writeUInt32(1, offset: 8)
        writeUInt32(UInt32(capacity), offset: 12)
        writeUInt32(UInt32(SharedAudio.sampleRate), offset: 16)
        writeUInt32(0, offset: 20)
        writeUInt64(0, offset: 24)
        writeUInt64(0, offset: 32)
    }

    /// extension 端：標記廣播開始（不清樣本，序號歸零重新計）。
    public func markStarted(epochSeconds: UInt64) {
        lock.lock(); defer { lock.unlock() }
        resetLocked()
        writeUInt64(epochSeconds, offset: 32)
    }

    /// 寫入 16kHz mono Int16 樣本（SPSC 寫入端）。
    public func write(_ samples: [Int16]) {
        guard !samples.isEmpty else { return }
        lock.lock(); defer { lock.unlock() }
        var seq = readUInt64(offset: 24)
        let sampleBase = base!.advanced(by: Self.headerBytes)
        for s in samples {
            let idx = Int(seq % UInt64(capacity))
            sampleBase.storeBytes(of: s, toByteOffset: idx * 2, as: Int16.self)
            seq += 1
        }
        // 樣本先寫、序號後更新，讀取端看到新序號時樣本已就緒。
        writeUInt64(seq, offset: 24)
    }

    public struct ReadResult {
        public let samples: [Int16]
        public let nextSeq: UInt64
        /// 因讀取落後超過容量而被覆寫丟棄的樣本數（誠實回報）。
        public let dropped: UInt64
    }

    /// 主 App 端：自 fromSeq 讀到目前 writeSeq（最多 maxSamples）。
    public func read(fromSeq: UInt64, maxSamples: Int = 16000) -> ReadResult {
        lock.lock(); defer { lock.unlock() }
        let head = readUInt64(offset: 24)
        guard head > fromSeq else {
            return ReadResult(samples: [], nextSeq: fromSeq, dropped: 0)
        }
        var start = fromSeq
        var dropped: UInt64 = 0
        if head - start > UInt64(capacity) {
            dropped = (head - UInt64(capacity)) - start
            start = head - UInt64(capacity)
        }
        let count = min(Int(head - start), maxSamples)
        let sampleBase = base!.advanced(by: Self.headerBytes)
        var out: [Int16] = []
        out.reserveCapacity(count)
        for i in 0..<count {
            let idx = Int((start + UInt64(i)) % UInt64(capacity))
            out.append(sampleBase.loadUnaligned(fromByteOffset: idx * 2,
                                                as: Int16.self))
        }
        return ReadResult(samples: out, nextSeq: start + UInt64(count),
                          dropped: dropped)
    }
}

// ---------- 音訊格式轉換（純邏輯，可單元測試） ----------
public enum AudioConvert {
    /// 交錯多聲道 Float32 → 16kHz mono Int16（線性重取樣＋下混）。
    public static func toMono16kInt16(interleaved: [Float], channels: Int,
                                      sourceRate: Double) -> [Int16] {
        guard channels > 0, sourceRate > 0, !interleaved.isEmpty else {
            return []
        }
        let frames = interleaved.count / channels
        guard frames > 0 else { return [] }
        var mono = [Float](repeating: 0, count: frames)
        for f in 0..<frames {
            var sum: Float = 0
            for c in 0..<channels { sum += interleaved[f * channels + c] }
            mono[f] = sum / Float(channels)
        }
        return resampleTo16k(mono: mono, sourceRate: sourceRate)
    }

    /// 交錯多聲道 Int16 → 16kHz mono Int16。
    public static func toMono16kInt16(interleaved: [Int16], channels: Int,
                                      sourceRate: Double) -> [Int16] {
        let floats = interleaved.map { Float($0) / 32768.0 }
        return toMono16kInt16(interleaved: floats, channels: channels,
                              sourceRate: sourceRate)
    }

    private static func resampleTo16k(mono: [Float],
                                      sourceRate: Double) -> [Int16] {
        let target = Double(SharedAudio.sampleRate)
        if abs(sourceRate - target) < 0.5 {
            return mono.map(clampToInt16)
        }
        let outCount = Int((Double(mono.count) * target / sourceRate)
            .rounded(.down))
        guard outCount > 0 else { return [] }
        var out: [Int16] = []
        out.reserveCapacity(outCount)
        let step = sourceRate / target
        for i in 0..<outCount {
            let pos = Double(i) * step
            let idx = Int(pos)
            let frac = Float(pos - Double(idx))
            let a = mono[min(idx, mono.count - 1)]
            let b = mono[min(idx + 1, mono.count - 1)]
            out.append(clampToInt16(a + (b - a) * frac))
        }
        return out
    }

    private static func clampToInt16(_ v: Float) -> Int16 {
        let clamped = max(-1.0, min(1.0, v))
        return Int16((clamped * 32767.0).rounded())
    }

    /// RMS 音量（0~1），供介面顯示擷取音量、判斷靜音（如 DRM）。
    public static func rms(_ samples: [Int16]) -> Float {
        guard !samples.isEmpty else { return 0 }
        var sum: Double = 0
        for s in samples {
            let v = Double(s) / 32768.0
            sum += v * v
        }
        return Float((sum / Double(samples.count)).squareRoot())
    }
}
