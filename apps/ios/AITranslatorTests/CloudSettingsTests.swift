import XCTest
@testable import AITranslator

// v0.4.5 雲端翻譯設定一致性（與 macOS v0.1.5 鏡像）（對照空間版已查證問題）：
// 範本套用讀回驗證、WAF 412 白話退回、全中文 prompt＋
// 簡體/粵語把關、台灣用語後處理、供應商範本與有效設定顯示。
final class CloudSettingsTests: XCTestCase {
    func testIndexHeadersAreBrowserIdentity() {
        let h = BilibiliCore.indexTranslateHeaders
        XCTAssertTrue((h["User-Agent"] ?? "").contains("Mozilla/5.0"))
        XCTAssertTrue((h["User-Agent"] ?? "").contains("Safari"))
        XCTAssertEqual(h["Referer"],
                       "https://index-translate.bilibili.com/")
        XCTAssertEqual(h["Origin"],
                       "https://index-translate.bilibili.com")
    }
    func test412And429PlainMessages() {
        let m412 = TranslationError.http(412, "<html>waf</html>")
            .errorDescription ?? ""
        XCTAssertTrue(m412.contains("412"), m412)
        XCTAssertTrue(m412.contains("退回"), m412)
        XCTAssertTrue(m412.contains("不會無限重試"), m412)
        XCTAssertFalse(m412.contains("<html>"), m412)
        let m429 = TranslationError.http(429, "")
            .errorDescription ?? ""
        XCTAssertTrue(m429.contains("限流"), m429)
    }
    func testPromptChineseNamesAndNoCantonese() {
        for purpose in [BilibiliCore.IndexPurpose.chat, .subtitle,
                        .image] {
            let p = BilibiliCore.indexPrompt(
                purpose: purpose, targetLang: "zh-TW")
            XCTAssertTrue(p.contains("繁體中文（台灣）"), p)
            XCTAssertTrue(p.contains("嚴禁粵語書面語"), p)
            XCTAssertFalse(p.contains("Traditional Chinese"), p)
            XCTAssertFalse(p.contains("Taiwanese"), p)
        }
        // 代碼輸入也映射中文名，不混英文語言名
        XCTAssertEqual(BilibiliCore.promptTargetName("ja"), "日文")
        XCTAssertEqual(BilibiliCore.promptTargetName("en"), "英文")
        let refine = BilibiliCore.refinePrompt(
            targetLang: "zh-TW", context: "", glossary: "")
        XCTAssertTrue(refine.contains("嚴禁粵語書面語"), refine)
        XCTAssertTrue(TraditionalChinese.promptRequirement
            .contains("嚴禁粵語書面語"))
    }
    func testCantoneseDetection() {
        XCTAssertTrue(BilibiliCore.containsCantonese("佢哋去咗邊度"))
        XCTAssertTrue(BilibiliCore.containsCantonese("唔係咁樣"))
        XCTAssertFalse(BilibiliCore.containsCantonese(
            "他們去哪裡了，今天天氣很好"))
    }
    func testTaiwanNotConvertedToTaiWanVariant() {
        XCTAssertEqual(TraditionalChinese.normalize(
            "我愛台灣，台灣的軟體很好用", targetLang: "zh-TW"),
            "我愛台灣，台灣的軟體很好用")
        XCTAssertTrue(TraditionalChinese.normalize(
            "臺灣的视频", targetLang: "zh-TW").contains("台灣的影片"))
        XCTAssertFalse(TraditionalChinese.normalize(
            "台湾的软件", targetLang: "zh-TW").contains("臺灣"))
    }
    func testTemplateApplyReadbackAndEffectiveSummary() {
        let d = UserDefaults.standard
        let old = d.object(forKey: "backendType")
        defer {
            if let old = old { d.set(old, forKey: "backendType") }
            else { d.removeObject(forKey: "backendType") }
        }
        let s = SettingsStore()
        XCTAssertTrue(s.applyIndexTemplate())
        XCTAssertEqual(d.string(forKey: "backendType"),
                       BackendType.indexTranslate.rawValue)
        // 重啟讀回：新實例讀到同一引擎
        XCTAssertEqual(SettingsStore().backendType, .indexTranslate)
        XCTAssertTrue(s.effectiveEngineSummary
            .contains("B站 AI 翻譯"), s.effectiveEngineSummary)
        XCTAssertTrue(s.effectiveEngineSummary.contains("免金鑰"))
        XCTAssertTrue(s.disableIndexTemplate())
        XCTAssertNotEqual(s.backendType, .indexTranslate)
    }
    func testProviderPresetsApplyAndVerify() {
        let d = UserDefaults.standard
        let oldBackend = d.object(forKey: "backendType")
        let oldEndpoint = d.object(forKey: "endpoint")
        defer {
            if let v = oldBackend { d.set(v, forKey: "backendType") }
            else { d.removeObject(forKey: "backendType") }
            if let v = oldEndpoint { d.set(v, forKey: "endpoint") }
            else { d.removeObject(forKey: "endpoint") }
        }
        let s = SettingsStore()
        let preset = CloudProviderPreset.all.first {
            $0.id == "openrouter"
        }!
        XCTAssertTrue(s.applyProviderPreset(preset))
        XCTAssertEqual(s.backendType, .openAICompatible)
        XCTAssertEqual(d.string(forKey: "endpoint"),
                       "https://openrouter.ai/api/v1")
        XCTAssertTrue(s.effectiveEngineSummary
            .contains("openrouter.ai"), s.effectiveEngineSummary)
        // 金鑰遮罩：不顯示原文
        XCTAssertEqual(maskedSecret(""), "未設定")
        XCTAssertFalse(maskedSecret("sk-secretvalue1234")
            .contains("secretvalue"))
    }
    func testIndexNotDefault() {
        let d = UserDefaults.standard
        let old = d.object(forKey: "backendType")
        d.removeObject(forKey: "backendType")
        defer { if let old = old { d.set(old, forKey: "backendType") } }
        XCTAssertNotEqual(SettingsStore().backendType, .indexTranslate)
    }

    func testVocabularyDedupedAndNoIdentityPairs() {
        let vocab = TraditionalChinese.taiwanVocabulary
        let keys = vocab.map { $0.0 }
        XCTAssertEqual(Set(keys).count, keys.count,
                       "詞彙表不得有重複鍵")
        XCTAssertTrue(vocab.allSatisfy { $0.0 != $0.1 },
                      "詞彙表不得有恆等對")
        XCTAssertEqual(TraditionalChinese.normalize(
            "这个视频的软件", targetLang: "zh-TW"),
            "這個影片的軟體")
    }
    func testFlipPreferencePersists() {
        let d = UserDefaults.standard
        let old = d.object(forKey: "fullscreenLandscapeRight")
        defer {
            if let old = old {
                d.set(old, forKey: "fullscreenLandscapeRight")
            } else {
                d.removeObject(forKey: "fullscreenLandscapeRight")
            }
        }
        let s = SettingsStore()
        s.fullscreenLandscapeRight = false
        XCTAssertFalse(SettingsStore().fullscreenLandscapeRight)
        s.fullscreenLandscapeRight = true
        XCTAssertTrue(SettingsStore().fullscreenLandscapeRight)
    }
}

final class LoginEntryTests: XCTestCase {
    // v0.4.5 登入入口盤點：每個狀態都有白話引導，不留死按鈕
    func testLoginEntryStatesAndGuidance() {
        XCTAssertEqual(ChatAuthCore.loginEntryState(
            configured: false, loggedIn: false), .notConfigured)
        XCTAssertEqual(ChatAuthCore.loginEntryState(
            configured: true, loggedIn: false),
            .configuredNotLoggedIn)
        XCTAssertEqual(ChatAuthCore.loginEntryState(
            configured: true, loggedIn: true), .loggedIn)
        XCTAssertEqual(ChatAuthCore.loginEntryState(
            configured: false, loggedIn: true), .loggedIn)
        for platform in ["google", "twitch"] {
            let notConfigured = ChatAuthCore.loginEntryGuidance(
                platform: platform, state: .notConfigured)
            XCTAssertTrue(notConfigured.contains("Client ID"),
                          notConfigured)
            XCTAssertTrue(notConfigured.contains("引導")
                          || notConfigured.contains("複製貼上"),
                          notConfigured)
            let configured = ChatAuthCore.loginEntryGuidance(
                platform: platform, state: .configuredNotLoggedIn)
            XCTAssertTrue(configured.contains("按登入"), configured)
            let loggedIn = ChatAuthCore.loginEntryGuidance(
                platform: platform, state: .loggedIn)
            XCTAssertTrue(loggedIn.contains("已登入"), loggedIn)
            XCTAssertTrue(loggedIn.contains("登出"), loggedIn)
        }
    }
    func testBilibiliLoginNotImplementedGuidance() {
        let note = BilibiliCore.loginBoundaryNote
        XCTAssertTrue(note.contains("沒有給一般第三方 App 的公開登入"))
        XCTAssertTrue(note.contains("QR 掃碼"))
        XCTAssertTrue(note.contains("Keychain"))
        XCTAssertTrue(BilibiliCore.loginRedirectPrompt
            .contains("QR 掃碼登入"))
    }
    func testWizardStepsHaveLoginStep() {
        for platform in ["google", "twitch"] {
            let steps = ChatAuthCore.wizardSteps(platform: platform)
            XCTAssertTrue(steps.contains { $0.input == 3 }, platform)
            XCTAssertTrue(steps.contains {
                $0.input == 1 || $0.input == 2
            }, platform)
        }
    }
}
