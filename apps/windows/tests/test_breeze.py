import json, os, sys, tempfile, threading, unittest, urllib.request
from pathlib import Path
from unittest import mock

os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-breeze-test-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

class TestBreezeMetadata(unittest.TestCase):
    def test_metadata_source_size_license(self):
        b = app.BREEZE
        self.assertEqual(b["upstream"], "MediaTek-Research/Breeze-ASR-25")
        self.assertEqual(b["repo"], "shdennlin/breeze-asr-25-ct2")
        self.assertEqual(b["license"], "Apache-2.0")
        self.assertIn("1.5 GB", b["size_label"])
        self.assertIn("台灣華語", b["note"])
        self.assertIn("日文", b["note"])  # 明示不適用範圍
        for f in b["files"]:
            url = app.breeze_file_url(f)
            self.assertTrue(url.startswith(
                "https://huggingface.co/shdennlin/breeze-asr-25-ct2/resolve/main/int8_float16/"), url)
            self.assertTrue(url.endswith("/" + f))

    def test_default_not_breeze(self):
        self.assertEqual(app.DEFAULTS["stt_provider"], "none")
        self.assertEqual(app.DEFAULTS["breeze_device"], "auto")

    def test_config_roundtrip_breeze_device(self):
        cfg = app.merge_config(dict(app.DEFAULTS),
                               {"stt_provider": "breeze-asr", "breeze_device": "cuda",
                                "stt_model": app.BREEZE["model_label"]})
        self.assertEqual(cfg["stt_provider"], "breeze-asr")
        self.assertEqual(cfg["breeze_device"], "cuda")
        exported = app.export_config(cfg)
        self.assertEqual(exported["breeze_device"], "cuda")

    def test_language_gate(self):
        for ok in ("auto", "", None, "zh-TW", "zh-CN", "en"):
            self.assertTrue(app.breeze_language_ok(ok), ok)
        for ng in ("ja", "ko", "es", "th"):
            self.assertFalse(app.breeze_language_ok(ng), ng)

class TestBreezeMissingModel(unittest.TestCase):
    def setUp(self):
        self._models = app.MODELS
        app.MODELS = Path(tempfile.mkdtemp(prefix="ailt-models-"))
    def tearDown(self):
        app.MODELS = self._models

    def test_status_not_downloaded(self):
        st = app.breeze_status()
        self.assertFalse(st["downloaded"])
        self.assertEqual(st["license"], "Apache-2.0")
        self.assertIn("download", st)

    def test_partial_model_not_ready(self):
        d = app.breeze_dir(); d.mkdir(parents=True)
        for f in app.BREEZE["files"]:
            (d / f).write_bytes(b"x" * 1024)  # 半成品 model.bin 太小
        self.assertFalse(app.breeze_status()["downloaded"])

    def test_transcribe_missing_model_explicit_error(self):
        cfg = dict(app.DEFAULTS, stt_provider="breeze-asr", source_lang="zh-TW")
        with self.assertRaises(RuntimeError) as cm:
            app.stt_transcribe("whatever.wav", cfg)
        self.assertIn("尚未下載", str(cm.exception))

    def test_transcribe_wrong_language_explicit_error(self):
        cfg = dict(app.DEFAULTS, stt_provider="breeze-asr", source_lang="ja")
        with self.assertRaises(RuntimeError) as cm:
            app.stt_transcribe("whatever.wav", cfg)
        self.assertIn("台灣華語", str(cm.exception))

    def test_readiness_lists_missing_model_and_language(self):
        cfg = dict(app.DEFAULTS, stt_provider="breeze-asr",
                   translate_provider="openai", source_lang="ja")
        with mock.patch.object(app, "find_tool", return_value="/bin/true"):
            missing = app.provider_readiness(cfg)
        self.assertTrue(any("Breeze-ASR-25 模型" in m for m in missing), missing)
        self.assertTrue(any("不適用目前來源語言" in m for m in missing), missing)

    def test_components_includes_breeze(self):
        c = app.components_status(dict(app.DEFAULTS))
        self.assertIn("breeze", c)
        self.assertFalse(c["breeze"]["downloaded"])
        self.assertEqual(c["breeze"]["upstream"], "MediaTek-Research/Breeze-ASR-25")

    def test_apply_requires_download(self):
        srv = app.make_server("127.0.0.1", 0)
        t = threading.Thread(target=srv.serve_forever, daemon=True); t.start()
        try:
            port = srv.server_address[1]
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/models/breeze/apply",
                data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(cm.exception.code, 400)
            body = json.loads(cm.exception.read().decode())
            self.assertIn("尚未下載", body["error"])
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/models/breeze/status",
                                        timeout=5) as r:
                st = json.loads(r.read().decode())
            self.assertFalse(st["downloaded"])
            self.assertEqual(st["size_label"], app.BREEZE["size_label"])
        finally:
            srv.shutdown()

    def test_delete_removes_dir(self):
        d = app.breeze_dir(); d.mkdir(parents=True)
        (d / "model.bin").write_bytes(b"x")
        self.assertTrue(app.delete_breeze())
        self.assertFalse(d.exists())

if __name__ == "__main__":
    unittest.main()
