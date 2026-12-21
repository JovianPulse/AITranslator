"""v1.6.11：B站 AI 翻譯入口/範本讀回驗證/WAF 標頭/412/粵語把關/雲端設定檢查。
fixture 不連網（真 Index-Translate 由沙盒探針另行實打）。"""
import json, os, sys, tempfile, threading, unittest, urllib.request
from pathlib import Path
os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v1611-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

class TestV1611Units(unittest.TestCase):
    def test_version_changelog(self):
        self.assertEqual(app.VERSION, "1.6.15")
        self.assertEqual(app.CHANGELOG[0]["version"], "1.6.15")
        joined = " ".join(next(c for c in app.CHANGELOG if c["version"]=="1.6.11")["items"])
        for k in ("B站 AI 翻譯", "讀回驗證", "412", "粵語"):
            self.assertIn(k, joined)

    def test_entry_card_and_engine_bar(self):
        h = app.HTML
        self.assertIn("B站 AI 翻譯（Index-Translate，免費免金鑰）", h)
        self.assertIn('id="indexCardStatus"', h)
        self.assertIn("啟用 B站 AI 翻譯", h)
        self.assertIn("停用（退回既有引擎）", h)
        self.assertIn('id="engineBar"', h)  # 影片頁播放器附近目前引擎
        self.assertIn("目前翻譯引擎", h)
        self.assertIn("本地版 v" + app.VERSION, h)  # 版號可見

    def test_enable_disable_and_honest_engine(self):
        cfg = dict(app.DEFAULTS, translate_provider="openai",
                   translate_endpoint="http://127.0.0.1:11434/v1",
                   translate_model="qwen2.5:7b", stt_provider="faster-whisper",
                   cloud_key="keep-me")
        on = app.set_index_translate(cfg, True)
        self.assertTrue(app.is_index_translate(on))
        self.assertEqual(on["fallback_order"], "cloud_first")  # 主要引擎
        self.assertEqual(app.fallback_sequence(on), ["cloud", "existing"])
        self.assertEqual(on["stt_provider"], "faster-whisper")  # 不改 STT
        self.assertEqual(on["cloud_key"], "keep-me")  # 不動金鑰
        self.assertIn("B站 AI 翻譯",
                      app.engine_overview(on)["translate"]["engine"])
        off = app.set_index_translate(on, False)
        self.assertFalse(app.is_index_translate(off))
        self.assertEqual(app.fallback_sequence(off), ["existing"])  # 退回
        self.assertNotIn("B站", app.engine_overview(off)["translate"]["engine"])
        # 無既有引擎啟用＝只用雲端；停用＝無翻譯（誠實未設定）
        solo = app.set_index_translate(dict(app.DEFAULTS), True)
        self.assertEqual(solo["fallback_order"], "cloud_only")
        self.assertEqual(app.fallback_sequence(
            app.set_index_translate(solo, False)), [])

    def test_label_endpoint_mismatch_not_index(self):
        # 範本套用失敗殘留：標籤 bilibili-index 但端點是 Ollama → 不冒充
        cfg = dict(app.DEFAULTS, cloud_provider="bilibili-index",
                   cloud_endpoint="http://127.0.0.1:11434/v1",
                   cloud_translate_model="qwen2.5:7b",
                   index_translate_enabled=True)
        self.assertFalse(app.is_index_translate(cfg))
        self.assertNotIn("B站", app.engine_overview(
            dict(cfg, fallback_order="cloud_only"))["translate"]["engine"])

    def test_existing_primary_label_not_claim_index(self):
        cfg = app.apply_provider_template(
            dict(app.DEFAULTS, translate_provider="openai",
                 translate_endpoint="http://127.0.0.1:11434/v1",
                 translate_model="qwen2.5:7b", fallback_order="local_first"),
            "bilibili-index")
        engine = app.engine_overview(cfg)["translate"]["engine"]
        self.assertTrue(engine.startswith("既有翻譯供應商"))
        self.assertIn("備援/精修：B站 AI 翻譯", engine)

    def test_index_headers_browser_identity(self):
        h = app._request_headers(
            "https://index-translate.bilibili.com/v1/chat/completions",
            {"Authorization": "Bearer x"})
        self.assertIn("Mozilla/5.0", h["User-Agent"])
        self.assertEqual(h["Referer"], "https://www.bilibili.com/")
        self.assertEqual(h["Origin"], "https://www.bilibili.com")
        h2 = app._request_headers("http://127.0.0.1:11434/v1/chat/completions")
        self.assertIn("AILiveTranslate", h2["User-Agent"])
        self.assertNotIn("Origin", h2)

    def test_412_plain_no_retry(self):
        e = app.HttpStatusError(412)
        self.assertEqual(e.code, 412)
        self.assertIn("流量管制", str(e))
        self.assertFalse(app._retryable(e))
        # service_test 分項：412 不是金鑰問題
        orig = app._http_json
        try:
            app._http_json = lambda *a, **k: (_ for _ in ()).throw(
                app.HttpStatusError(412))
            r = app.service_test("https://index-translate.bilibili.com/v1", "")
        finally:
            app._http_json = orig
        self.assertFalse(r["ok"])
        self.assertIn("412", r["checks"]["endpoint"]["detail"])
        self.assertTrue(r["checks"]["key"]["ok"])

    def test_cantonese_and_taiwan_vocab(self):
        self.assertEqual(app.to_traditional("这个软件可以实时翻译视频"),
                         "這個軟體可以即時翻譯影片")
        self.assertTrue(app.cantonese_residual("佢哋唔係咁講嘅"))
        self.assertFalse(app.cantonese_residual("他們不是這樣說的"))
        # finalize 重試粵語
        out = app.finalize_traditional(
            "佢哋唔知", "zh-TW", retry_fn=lambda: "他們不知道")
        self.assertEqual(out, "他們不知道")
        # 雲端粵語→退回既有引擎
        cfg = app.set_index_translate(
            dict(app.DEFAULTS, translate_provider="openai",
                 translate_endpoint="http://127.0.0.1:11434/v1",
                 translate_model="q"), True)
        orig_http, orig_tr = app._http_json, app.translate_text
        try:
            app._http_json = lambda *a, **k: {
                "choices": [{"message": {"content": "佢哋唔係咁講嘅"}}]}
            app.translate_text = lambda text, c, **k: "他們不是這樣說的"
            out, via, warning = app.translate_with_fallback(
                "彼らはそう言っていない", "ja", "zh-TW", cfg)
        finally:
            app._http_json, app.translate_text = orig_http, orig_tr
        self.assertEqual((out, via), ("他們不是這樣說的", "existing"))
        self.assertIn("退回", warning)

    def test_endpoint_normalize_and_stale_model(self):
        self.assertEqual(app._normalize_endpoint(
            "https://api.openai.com/v1/chat/completions"),
            "https://api.openai.com/v1")
        self.assertEqual(app._normalize_endpoint("api.openai.com/v1"),
                         "https://api.openai.com/v1")
        self.assertEqual(app._normalize_endpoint("127.0.0.1:11434/v1/models"),
                         "http://127.0.0.1:11434/v1")
        # Ollama 建議模型不殘留到 OpenAI；使用者自填模型保留
        cfg = app.apply_provider_template(dict(app.DEFAULTS), "ollama")
        cfg = app.apply_provider_template(cfg, "openai")
        self.assertEqual(cfg["cloud_translate_model"], "")
        self.assertEqual(cfg["cloud_stt_model"], "whisper-1")
        cfg2 = app.apply_provider_template(
            dict(app.DEFAULTS, cloud_translate_model="my-model"), "openrouter")
        self.assertEqual(cfg2["cloud_translate_model"], "my-model")

    def test_legacy_migration_and_manual_endpoint(self):
        old = {"cloud_provider": "bilibili-index",
               "cloud_endpoint": "https://index-translate.bilibili.com/v1",
               "cloud_translate_model": "Index-Translate-35B-A3B"}
        cfg = app.normalize_config(app._migrate_legacy(old))
        self.assertTrue(app.is_index_translate(cfg))  # 升級不默默關掉
        # 手動把端點改成 Index 主機＝啟用
        merged = app.merge_config(dict(app.DEFAULTS), {
            "cloud_endpoint": "https://index-translate.bilibili.com/v1",
            "cloud_translate_model": "Index-Translate-35B-A3B"})
        self.assertTrue(app.is_index_translate(merged))

    def test_save_readback_verify(self):
        cfg = app.set_index_translate(dict(app.DEFAULTS), True)
        app.save_config(cfg)
        ok, disk, bad = app.verify_saved_config(cfg)
        self.assertTrue(ok, bad)
        self.assertTrue(app.is_index_translate(app.load_config()))  # 重啟保留

class TestV1611Http(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = app.make_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
    def req(self, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}",
            data=data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(r, timeout=10) as resp:
                return resp.status, json.loads(resp.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())
    def test_template_and_index_routes(self):
        app.save_config(dict(app.DEFAULTS))
        code, d = self.req("/api/cloud/index-translate", {"enabled": True})
        self.assertEqual(code, 200)
        self.assertTrue(d["verified"])
        self.assertTrue(d["features"]["cloud"]["index_active"])
        self.assertIn("B站 AI 翻譯", d["features"]["cloud"]["primary_engine"])
        self.assertEqual(d["config"]["cloud_endpoint"],
                         "https://index-translate.bilibili.com/v1")
        self.assertFalse(d["config"]["cloud_key_set"])  # 免金鑰不填假金鑰
        code, d = self.req("/api/cloud/index-translate", {"enabled": False})
        self.assertTrue(d["verified"])
        self.assertFalse(d["features"]["cloud"]["index_active"])
        code, d = self.req("/api/cloud/template", {"template_id": "ollama"})
        self.assertEqual(code, 200); self.assertTrue(d["verified"])
        self.assertEqual(d["config"]["cloud_endpoint"],
                         "http://127.0.0.1:11434/v1")
        code, d = self.req("/api/cloud/template", {"template_id": "nope"})
        self.assertEqual(code, 400)
        code, d = self.req("/api/settings", {"cloud_timeout": 45})
        self.assertEqual(code, 200); self.assertTrue(d["verified"])

if __name__ == "__main__":
    unittest.main()
