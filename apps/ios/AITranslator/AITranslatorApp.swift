import SwiftUI

// 愛翻譯（AI 翻譯）iOS 原型 v0.1.0
// 四入口：影片 → 對話 → 語音 → 畫面/截圖/文字，目標語言預設繁體中文。
@main
struct AITranslatorApp: App {
    @StateObject private var settings = SettingsStore()

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(settings)
        }
    }
}
