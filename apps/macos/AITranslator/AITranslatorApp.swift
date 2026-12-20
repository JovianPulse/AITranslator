import SwiftUI
import AppKit

// 愛翻譯（AI 翻譯）macOS v0.1.1 — 原生 SwiftUI。
// 四入口：影片 → 對話 → 語音 → 畫面/截圖/文字（順序與其他版一致）。
// 邊界：macOS 版不能直接連 Muse；翻譯靠使用者自備 OpenAI 相容端點、
// Windows 本地版區網端點，或選用的 Index-Translate 免費公開 API。
@main
struct AITranslatorApp: App {
    @StateObject private var settings = ChatAuthServiceHolder.shared.settings
    @StateObject private var auth = ChatAuthServiceHolder.shared.service

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(settings)
                .environmentObject(auth)
                .frame(minWidth: 980, minHeight: 640)
        }
        .windowStyle(.titleBar)
        .commands {
            CommandGroup(replacing: .newItem) {}
        }
        Settings {
            SettingsView()
                .environmentObject(settings)
                .environmentObject(auth)
                .frame(width: 640, height: 720)
        }
        // 選單列常駐：快速開字幕開關與回到主視窗（低成本加值）。
        MenuBarExtra("愛翻譯", systemImage: "captions.bubble") {
            Button(settings.subtitleToggleLabel) {
                settings.subtitleVisible.toggle()
            }
            Divider()
            Button("顯示主視窗") {
                NSApp.activate(ignoringOtherApps: true)
                NSApp.windows.first { $0.canBecomeMain }?
                    .makeKeyAndOrderFront(nil)
            }
            Divider()
            Button("結束愛翻譯") { NSApp.terminate(nil) }
        }
    }
}

// ChatAuthService 需要 SettingsStore；以 holder 避免 @StateObject 互依。
final class ChatAuthServiceHolder {
    static let shared = ChatAuthServiceHolder()
    let settings = SettingsStore()
    lazy var service: ChatAuthService = MainActor.assumeIsolated {
        ChatAuthService(settings: settings)
    }
    private init() {}
}
