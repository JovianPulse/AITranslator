import XCTest
@testable import AITranslator

// PLaMo 3 Translate＋Hy-MT3（iOS v0.4.8／macOS v0.1.9 鏡像）：
// mock/fixture 驗範本套用讀回、官方 prompt、退回明示、錯誤
// 白話、目錄。無真金鑰，不宣稱真 API 已通；本地 GGUF 未實跑。
final class TranslateTemplatesTests: XCTestCase {
    typealias Core = TranslateTemplatesCore

    func testKindDetection() {
        XCTAssertEqual(Core.kindOf(endpoint: Core.plamoEndpoint,
                                   model: Core.plamoModel),
                       .plamoCloud)
        XCTAssertEqual(Core.kindOf(endpoint: Core.hymtEndpointSG,
                                   model: Core.hymtModel),
                       .hymtCloud)
        XCTAssertEqual(Core.kindOf(endpoint: Core.hymtEndpointGZ,
                                   model: Core.hymtLiteModel),
                       .hymtCloud)
        XCTAssertEqual(Core.kindOf(
            endpoint: "http://localhost:11434/v1",
            model: "hf.co/pfnet/plamo-3-translate-8b-GGUF:Q4_K_M"),
            .plamoLocal)
        XCTAssertEqual(Core.kindOf(
            endpoint: "http://192.168.1.10:8080/v1",
            model: "hy-mt3-7b"), .hymtLocal)
        XCTAssertEqual(Core.kindOf(
            endpoint: "https://api.openai.com/v1", model: "gpt-4o-mini"),
            .generic)
        // 手改端點後範本旗標失效
        XCTAssertFalse(Core.templateMatches(
            Core.templatePlamo, endpoint: "https://api.openai.com/v1",
            model: Core.plamoModel))
        XCTAssertTrue(Core.templateMatches(
            Core.templateHymt, endpoint: Core.hymtEndpointSG,
            model: Core.hymtPlusModel))
    }

    func testPlamoCloudBodyOfficialFormat() {
        let body = Core.buildBody(
            kind: .plamoCloud, model: Core.plamoModel,
            text: "こんにちは", targetCode: "zh-TW",
            glossary: "原神=Genshin", context: "前文")
        XCTAssertEqual(body["model"] as? String, Core.plamoModel)
        let kwargs = body["chat_template_kwargs"] as? [String: Any]
        XCTAssertEqual(kwargs?["target_lang"] as? String, "zh-hant")
        XCTAssertNil(kwargs?["source_lang"])  // 省略=自動偵測
        XCTAssertEqual(kwargs?["context"] as? String, "前文")
        let glossary = kwargs?["glossary"] as? [[String: String]]
        XCTAssertEqual(glossary?.first?["source"], "原神")
        XCTAssertEqual(glossary?.first?["target"], "Genshin")
        let msgs = body["messages"] as? [[String: Any]]
        XCTAssertEqual(msgs?.count, 1)
        XCTAssertEqual(msgs?.first?["role"] as? String, "user")
        XCTAssertEqual(msgs?.first?["content"] as? String, "こんにちは")
        XCTAssertFalse(msgs?.contains {
            ($0["role"] as? String) == "system" } ?? true)
    }

    func testPlamoLocalBodySystemFormat() {
        let body = Core.buildBody(
            kind: .plamoLocal, model: "plamo-3-translate-8b",
            text: "ありがとう", targetCode: "zh-TW",
            glossary: "推し=推", context: "直播中")
        let msgs = body["messages"] as? [[String: Any]]
        let sys = msgs?.first?["content"] as? String ?? ""
        XCTAssertTrue(sys.hasPrefix("[plamo-translate]"), sys)
        XCTAssertTrue(sys.contains("target_lang=zh-hant"), sys)
        XCTAssertTrue(sys.contains("glossary=推し => 推"), sys)
        XCTAssertTrue(sys.contains("---\n直播中"), sys)
        XCTAssertEqual(msgs?.last?["content"] as? String, "ありがとう")
        XCTAssertNil(body["chat_template_kwargs"])
    }

    func testHymtPromptOfficialFormat() {
        let plain = Core.hymtPrompt(
            text: "こんにちは", targetCode: "zh-TW",
            terms: [], context: "")
        XCTAssertEqual(plain,
            "将以下文本翻译为 繁体中文，注意只需要输出翻译后的结果，不要额外解释：\nこんにちは")
        let withTerms = Core.hymtPrompt(
            text: "原神", targetCode: "zh-TW",
            terms: [(source: "原神", target: "Genshin")],
            context: "遊戲直播")
        XCTAssertTrue(withTerms.hasPrefix(
            "参考下面的翻译：\n原神 翻译成 Genshin\n"), withTerms)
        XCTAssertTrue(withTerms.contains("【背景信息】\n遊戲直播"), withTerms)
        XCTAssertTrue(withTerms.contains("【待翻译文本】\n原神"), withTerms)
        XCTAssertEqual(Core.hymtTargetName("ja"), "日语")
        XCTAssertEqual(Core.plamoTargetLang("zh-CN"), "zh-hans")
    }

    func testFriendlyErrorsAndFallback() {
        let e402 = Core.friendlyHttpError(
            kind: .hymtCloud, code: 402, body: "<html>x</html>")
        XCTAssertTrue(e402.contains("尚未在騰訊雲控制台開通"), e402)
        XCTAssertFalse(e402.contains("<html>"), e402)
        let e401 = Core.friendlyHttpError(
            kind: .plamoCloud, code: 401, body: "")
        XCTAssertTrue(e401.contains("金鑰無效"), e401)
        XCTAssertTrue(e401.contains("退回原引擎"), e401)
        XCTAssertTrue(Core.fallbackNote(kind: .plamoCloud,
                                        fellBack: true)
            .contains("已退回原引擎"))
        XCTAssertTrue(Core.fallbackNote(kind: .hymtLocal,
                                        fellBack: false)
            .contains("顯示原文"))
        // 純文字把關：視覺路徑拒送圖片
        XCTAssertNotNil(Core.visionGuardNote(kind: .plamoCloud))
        XCTAssertTrue(Core.visionGuardNote(kind: .hymtLocal)?
            .contains("OCR") ?? false)
        XCTAssertNil(Core.visionGuardNote(kind: .generic))
    }

    func testCatalogTiersAndAdvice() {
        let tiers = Set(Core.localCatalog.map { $0.tier })
        XCTAssertEqual(tiers, ["快速", "平衡", "品質", "旗艦"])
        let recommended = Core.localCatalog.filter { $0.recommended }
        XCTAssertEqual(recommended.count, 2)
        XCTAssertTrue(recommended.allSatisfy { $0.tier == "品質" })
        XCTAssertTrue(Core.localCatalog.allSatisfy {
            $0.url.hasPrefix("https://huggingface.co/") })
        XCTAssertTrue(Core.localCatalog.contains {
            $0.name.contains("0.8B") && $0.scenario.contains("備選") })
        XCTAssertTrue(Core.memoryAdvice(memoryGB: 16).contains("品質"))
        XCTAssertTrue(Core.memoryAdvice(memoryGB: 8).contains("降"))
        XCTAssertTrue(Core.memoryAdvice(memoryGB: 4).contains("0.8B"))
        XCTAssertTrue(Core.hymtOllamaNote.contains("未實機驗證"))
        #if os(macOS)
        XCTAssertEqual(Core.defaultLocalHost, "localhost")
        XCTAssertTrue(Core.localCatalog.allSatisfy {
            $0.ollamaPull.hasPrefix("ollama pull hf.co/") })
        #else
        XCTAssertTrue(Core.localCatalogNote.contains("不塞 LLM"))
        XCTAssertTrue(Core.localCatalogNote.contains("區網"))
        #endif
        XCTAssertEqual(Core.localEndpoint(host: "192.168.1.10",
                                          port: "8080"),
                       "http://192.168.1.10:8080/v1")
        XCTAssertEqual(Core.localTemplates.count, 4)
    }

    func testTemplateApplyReadbackAndRestore() {
        let d = UserDefaults.standard
        let keys = ["backendType", "endpoint", "model",
                    "translateTemplateId", "prevBackendRaw",
                    "prevEndpoint", "prevModel"]
        let old = keys.map { ($0, d.object(forKey: $0)) }
        defer {
            for (k, v) in old {
                if let v = v { d.set(v, forKey: k) }
                else { d.removeObject(forKey: k) }
            }
        }
        let s = SettingsStore()
        // 原引擎：自訂端點
        s.endpoint = "https://api.openai.com/v1"
        s.model = "gpt-4o-mini"
        XCTAssertTrue(s.applyBackend(.openAICompatible))
        // 套 PLaMo 正式版：讀回驗證、實際引擎顯示、未填金鑰明示
        XCTAssertTrue(s.applyPlamoTemplate(trial: false))
        XCTAssertEqual(s.currentTemplateKind, .plamoCloud)
        XCTAssertEqual(d.string(forKey: "endpoint"), Core.plamoEndpoint)
        XCTAssertEqual(SettingsStore().currentTemplateKind, .plamoCloud)
        XCTAssertTrue(s.effectiveEngineSummary.contains("PLaMo"),
                      s.effectiveEngineSummary)
        // 換 Hy-MT3 新加坡 pro：原引擎快照不被覆寫
        XCTAssertTrue(s.applyHymtTemplate(
            model: Core.hymtModel, singapore: true))
        XCTAssertEqual(s.currentTemplateKind, .hymtCloud)
        XCTAssertEqual(s.prevEndpoint, "https://api.openai.com/v1")
        XCTAssertTrue(s.effectiveEngineSummary.contains("新加坡"),
                      s.effectiveEngineSummary)
        // 停用還原原引擎
        XCTAssertTrue(s.disableTranslateTemplate())
        XCTAssertEqual(s.backendType, .openAICompatible)
        XCTAssertEqual(s.endpoint, "https://api.openai.com/v1")
        XCTAssertEqual(s.model, "gpt-4o-mini")
        XCTAssertEqual(s.currentTemplateKind, .generic)
        // 本地範本
        let tpl = Core.localTemplates[0]
        XCTAssertTrue(s.applyLocalTemplate(tpl, host: "localhost"))
        XCTAssertEqual(s.currentTemplateKind, .plamoLocal)
        XCTAssertTrue(s.disableTranslateTemplate())
    }

    func testNotesConciseAndDated() {
        for note in [Core.plamoPriceNote, Core.hymtPriceNote] {
            XCTAssertTrue(note.contains("2026-12-24 查證"), note)
        }
        XCTAssertTrue(Core.plamoPriceNote.contains("2027-01-31"))
        XCTAssertTrue(Core.hymtLicenseNote.contains("台灣註冊/付款"))
        XCTAssertTrue(Core.textOnlyNote.contains("只翻文字"))
        XCTAssertTrue(Core.keepKeyFor(
            currentEndpoint: Core.hymtEndpointSG,
            newEndpoint: Core.hymtEndpointSG + "/"))
        XCTAssertFalse(Core.keepKeyFor(
            currentEndpoint: Core.plamoEndpoint,
            newEndpoint: Core.hymtEndpointSG))
    }
}
