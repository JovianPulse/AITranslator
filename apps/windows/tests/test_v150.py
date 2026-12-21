import json, os, sys, tempfile, threading, unittest, urllib.request, urllib.error
from pathlib import Path
from unittest import mock

os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-test150-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

class TestV150Units(unittest.TestCase):
    def test_version_catalog_and_state_machine(self):
        self.assertEqual(app.VERSION, "1.6.16")
        ids = [m["id"] for m in app.MODEL_CATALOG]
        for mid in ("breeze-asr-25", "sensevoice-int8", "moonshine-base-ja", "zipformer-8lang"):
            self.assertIn(mid, ids)
        sense = app.catalog_entry("sensevoice-int8")
        self.assertIn("archive_url", sense)
        self.assertIn("缺口明示", app.catalog_entry("moonshine-base-ja")["download"])
        sm = app.PipelineStateMachine()
        snap = sm.transition("failed", source="local", error="連不上服務", next_step="檢查位址")
        self.assertEqual(snap["state_label"], "失敗")
        self.assertIn("檢查位址", snap["plain_status"])
        with self.assertRaises(ValueError):
            sm.transition("bogus")

    def test_recommend_one_source(self):
        cfg = dict(app.DEFAULTS, stt_provider="faster-whisper", stt_model="small")
        official = app.recommend_subtitle_source(
            "https://youtube.com/watch?v=x", cfg,
            official_probe={"available": True, "tracks": ["ja", "zh-Hant"], "reason": "有官方字幕軌。"})
        self.assertEqual(official["recommended"]["kind"], "official")
        local = app.recommend_subtitle_source(
            "https://youtube.com/watch?v=x", cfg,
            official_probe={"available": False, "tracks": [], "reason": "沒有官方字幕軌。"})
        self.assertEqual(local["recommended"]["kind"], "local")
        self.assertEqual(len(local["steps"]), 3)

    def test_translation_cache_context_glossary_batch_dedupe(self):
        calls = []
        orig = app.translate_with_fallback
        def fake(text, source, target, cfg, context=None, glossary=None):
            calls.append((text, context, glossary))
            if text.startswith("1."):
                return "1. 你好\n2. 世界", "existing", ""
            return "譯:" + text, "existing", ""
        app.translate_with_fallback = fake
        try:
            eng = app.TranslationEngine()
            cfg = dict(app.DEFAULTS, translate_provider="openai", glossary_text="推し=我推")
            self.assertEqual(eng.translate("推し 推し 推し", cfg), "譯:我推")  # 術語表套用
            self.assertEqual(eng.translate("推し", cfg), "譯:我推")
            self.assertEqual(len(calls), 1)  # 第二次快取命中
            self.assertEqual(calls[0][2], {"推し": "我推"})
            self.assertEqual(eng.translate_batch(["a", "b"], cfg), ["你好", "世界"])
            self.assertEqual(app.normalize_asr_text("謝謝 謝謝 謝謝 。"), "謝謝。")
        finally:
            app.translate_with_fallback = orig

    def test_hardware_vulkan_and_error_classification(self):
        hw = app.hardware_profile(dict(app.DEFAULTS, hardware_tier="entry"))
        self.assertEqual(hw["tier"], "entry"); self.assertEqual(hw["queue_size"], 1)
        probe = app.vulkan_probe(dict(app.DEFAULTS, gpu_backend="vulkan",
                                      whisper_cpp_path="/nonexistent/whisper-cli.exe"))
        self.assertFalse(probe["available"])
        self.assertEqual(probe["actual_backend"], "CPU")
        self.assertIn("不假裝加速", probe["note"])
        self.assertEqual(app.classify_error("連不上 127.0.0.1")["kind"], "network")
        self.assertEqual(app.classify_error("模型尚未下載")["kind"], "download")

    def test_settings_migration_preserves_keys(self):
        cfg = app.normalize_config(app._migrate_legacy(
            {"cloud_key": "secret", "cloud_model": "m1", "breeze_device": "cpu"}))
        self.assertEqual(cfg["cloud_key"], "secret")
        self.assertEqual(cfg["settings_version"], app.SETTINGS_VERSION)
        self.assertEqual(cfg["gpu_backend"], "cpu")
        self.assertNotIn("cloud_key", app.export_config(cfg))

    def test_sherpa_language_gate_and_missing_runtime_honest(self):
        cfg = dict(app.DEFAULTS, stt_provider="sherpa-onnx",
                   stt_model="moonshine-base-ja", source_lang="ko")
        with self.assertRaises(RuntimeError) as cm:
            app.sherpa_transcribe("x.wav", cfg)
        self.assertIn("不支援來源語言", str(cm.exception))

class TestV150Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = app.make_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.orig = (app.translate_text, app.OfficialCaptionAdapter.probe)
    @classmethod
    def tearDownClass(cls):
        app.translate_text, app.OfficialCaptionAdapter.probe = cls.orig
        cls.server.shutdown()
    def req(self, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data,
                                   headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(r, timeout=15) as resp:
                return resp.status, resp.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()
    def test_ui_flow_markers(self):
        code, body = self.req("/")
        self.assertEqual(code, 200)
        for marker in ("v1.6.1", "只推薦一個來源", "其他方式", "上傳 SRT/VTT",
                       "診斷（延遲分段", "常用設定", "模型目錄", "更新紀錄",
                       "術語表", "Vulkan（實驗"):
            self.assertIn(marker, body)
        idx = [body.index(x) for x in ("1. 影片即時翻譯", "2. 對話翻譯",
                                       "3. 語音翻譯", "4. 畫面 / 截圖 / 文字翻譯")]
        self.assertEqual(idx, sorted(idx))
    def test_video_plan_and_catalog_endpoints(self):
        app.OfficialCaptionAdapter.probe = lambda self, url: {
            "available": True, "tracks": ["zh-Hant"], "reason": "有官方字幕軌。"}
        try:
            code, body = self.req("/api/video/plan",
                                  {"url": "https://www.youtube.com/watch?v=abc"})
            d = json.loads(body)
            self.assertEqual(code, 200)
            self.assertEqual(d["recommended"]["kind"], "official")
            self.assertIn("推薦來源", d["plain_status"])
        finally:
            app.OfficialCaptionAdapter.probe = self.orig[1]
        code, body = self.req("/api/models/catalog")
        d = json.loads(body)
        self.assertEqual(code, 200)
        self.assertTrue(any(m["id"] == "sensevoice-int8" for m in d["catalog"]))
        self.assertEqual(d["vulkan"]["actual_backend"], "CPU")
    def test_subtitle_upload_batch_translate(self):
        self.req("/api/settings", {"translate_provider": "openai",
                                   "translate_endpoint": "http://127.0.0.1:11434/v1",
                                   "translate_model": "qwen2.5:7b", "fallback_order": "local_only"})
        app.translate_text = lambda text, cfg, **kw: "1. 你好\n2. 世界" if text.startswith("1.") else "譯文"
        try:
            srt = "1\n00:00:01,000 --> 00:00:02,000\nhello\n\n2\n00:00:03,000 --> 00:00:04,000\nworld\n"
            code, body = self.req("/api/subtitles/translate", {"text": srt})
            d = json.loads(body)
            self.assertEqual(code, 200); self.assertEqual(d["count"], 2)
            self.assertEqual(d["cues"][0]["source_kind"], "upload")
            self.assertEqual(d["cues"][1]["translated"], "世界")
        finally:
            app.translate_text = self.orig[0]
            self.req("/api/settings", {"translate_provider": "none", "fallback_order": "local_first"})

if __name__ == "__main__":
    unittest.main()
