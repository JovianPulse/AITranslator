import ReplayKit
import AVFoundation
import CoreMedia

// 愛翻譯 iOS v0.3.0 — Broadcast Upload Extension（ReplayKit 系統音訊）。
// 只處理 .audioApp（裝置正在播放的乾淨數位音訊，含主 App WKWebView
// 的 YouTube/Twitch、切到其他 App 也行、耳機播放照樣擷取）；忽略
// .video（省電/記憶體）與 .audioMic（預設不錄麥克風，避免環境聲
// 混入）。轉 16kHz mono Int16 寫 App Group ring buffer 後以 Darwin
// notification 通知主 App；extension 記憶體上限約 50MB，不跑辨識
// 模型、不連網路。DRM/FairPlay 與通話/VoIP 音訊由 iOS 靜音，
// 不繞過。使用者必須手動從系統面板啟動，系統顯示錄製指示，
// 無法背景偷錄。真機流程需簽章＋iPhone，未驗證（見 README）。

final class SampleHandler: RPBroadcastSampleHandler {
    private var ring: SharedAudioRingBuffer?
    private var lastNotify = Date.distantPast

    override func broadcastStarted(
        withSetupInfo setupInfo: [String: NSObject]?) {
        ring = SharedAudioRingBuffer(url: SharedAudio.ringBufferURL())
        ring?.markStarted(epochSeconds: UInt64(Date().timeIntervalSince1970))
        notifyApp()
    }

    override func broadcastPaused() {
        // 暫停期間系統不再送樣本；主 App 以音量/序號停滯顯示狀態。
        notifyApp()
    }

    override func broadcastResumed() {
        notifyApp()
    }

    override func broadcastFinished() {
        // 停止即清寫入端狀態（序號歸零），不留存錄音檔。
        ring?.reset()
        ring = nil
        notifyApp()
    }

    override func processSampleBuffer(_ sampleBuffer: CMSampleBuffer,
                                      with sampleBufferType: RPSampleBufferType) {
        guard sampleBufferType == .audioApp else { return }
        guard let ring = ring,
              let format = CMSampleBufferGetFormatDescription(sampleBuffer),
              let asbd = CMAudioFormatDescriptionGetStreamBasicDescription(format)
        else { return }
        let channels = max(1, Int(asbd.pointee.mChannelsPerFrame))
        let rate = asbd.pointee.mSampleRate
        let isFloat = asbd.pointee.mFormatFlags & kAudioFormatFlagIsFloat != 0
        let isInt16 = !isFloat
            && asbd.pointee.mBitsPerChannel == 16

        var blockBuffer: CMBlockBuffer?
        var bufferList = AudioBufferList()
        let status = CMSampleBufferGetAudioBufferListWithRetainedBlockBuffer(
            sampleBuffer, bufferListSizeNeededOut: nil,
            bufferListOut: &bufferList,
            bufferListSize: MemoryLayout<AudioBufferList>.size,
            blockBufferAllocator: nil, blockBufferMemoryAllocator: nil,
            flags: 0, blockBufferOut: &blockBuffer)
        guard status == noErr,
              let data = bufferList.mBuffers.mData,
              bufferList.mBuffers.mDataByteSize > 0 else { return }
        let byteCount = Int(bufferList.mBuffers.mDataByteSize)

        let converted: [Int16]
        if isFloat {
            let count = byteCount / MemoryLayout<Float>.size
            let ptr = data.bindMemory(to: Float.self, capacity: count)
            converted = AudioConvert.toMono16kInt16(
                interleaved: Array(UnsafeBufferPointer(start: ptr, count: count)),
                channels: channels, sourceRate: rate)
        } else if isInt16 {
            let count = byteCount / MemoryLayout<Int16>.size
            let ptr = data.bindMemory(to: Int16.self, capacity: count)
            converted = AudioConvert.toMono16kInt16(
                interleaved: Array(UnsafeBufferPointer(start: ptr, count: count)),
                channels: channels, sourceRate: rate)
        } else {
            // 不支援的格式不假裝擷取：直接略過，主 App 會顯示無音訊。
            return
        }
        ring.write(converted)
        // 通知節流：最多每 0.25 秒一次，主 App 另有輪詢備援。
        if Date().timeIntervalSince(lastNotify) > 0.25 {
            lastNotify = Date()
            notifyApp()
        }
    }

    private func notifyApp() {
        let center = CFNotificationCenterGetDarwinNotifyCenter()
        CFNotificationCenterPostNotification(
            center,
            CFNotificationName(SharedAudio.darwinNotification as CFString),
            nil, nil, true)
    }
}
