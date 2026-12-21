import base64, json, os, stat, sys, tempfile, threading, unittest, urllib.request, urllib.error
from pathlib import Path

os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-test140-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

PNG_B64 = base64.b64encode(b"\x89PNG\r\n\x1a\nfake-image-bytes").decode()
WAV_B64 = base64.b64encode(b"RIFFfake-wav-bytes").decode()

def fake_tesseract(langs, text="こんにちは世界"):
    d = tempfile.mkdtemp(prefix="ailt-tess-")
    script = Path(d) / "tesseract"
    script.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "--list-langs" ]; then echo "List of available languages:"; '
        + "".join(f'echo "{l}"; ' for l in langs)
        + f'else echo "{text}"; fi\n', encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return str(script)


class TestV140Units(unittest.TestCase):
    def test_recommend_only_one_per_language(self):
        ja = app.recommend_stt_model("ja")
        self.assertEqual(ja["provider"], "faster-whisper"); self.assertEqual(ja["model"], "small")
        zh = app.recommend_stt_model("zh-TW")
        self.assertEqual(zh["provider"], "breeze-asr")
        en = app.recommend_stt_model("en")
        self.assertEqual(en["model"], "base")
        for r in (ja, zh, en):
            self.assertIn("只下載", r["why"] + r["label"] + "只下載這一個")

    def test_cloud_key_masked_and_not_exported(self):
        cfg = dict(app.DEFAULTS, cloud_key="sk-cloudsecret9876")
        masked = app.mask_config(cfg)
        self.assertNotIn("cloudsecret", masked["cloud_key"])
        self.assertTrue(masked["cloud_key"].endswith("9876"))
        self.assertNotIn("cloud_key", app.export_config(cfg))
        merged = app.merge_config(cfg, {"cloud_key": "••••9876"})
        self.assertEqual(merged["cloud_key"], "sk-cloudsecret9876")

    def test_effective_stt_from_cloud(self):
        cfg = dict(app.DEFAULTS, cloud_endpoint="https://api.example.com/v1",
                   cloud_stt_model="whisper-1", cloud_key="k")
        eff = app.effective_stt_cfg(cfg)
        self.assertEqual(eff["stt_provider"], "openai")
        self.assertEqual(eff["stt_model"], "whisper-1")
        # 沒填 STT 模型不假設 chat 模型能辨識
        cfg2 = dict(app.DEFAULTS, cloud_endpoint="https://api.example.com/v1",
                    cloud_model="gpt-x")
        self.assertEqual(app.effective_stt_cfg(cfg2)["stt_provider"], "none")

    def test_ocr_recommendation_one_route(self):
        orig = app.find_tesseract
        try:
            app.find_tesseract = lambda cfg=None: None
            cfg = dict(app.DEFAULTS, cloud_endpoint="https://x/v1", cloud_model="vision-1")
            st = app.ocr_status(cfg)
            self.assertEqual(st["recommended_route"], "cloud")
            st2 = app.ocr_status(dict(app.DEFAULTS))
            self.assertEqual(st2["recommended_route"], "tesseract")
            self.assertIn("沒有內建 OCR", st2["note"])
        finally:
            app.find_tesseract = orig


class TestV140Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = app.make_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.orig = (app.translate_text, app.stt_transcribe, app._http_json, app.find_tesseract)

    @classmethod
    def tearDownClass(cls):
        app.translate_text, app.stt_transcribe, app._http_json, app.find_tesseract = cls.orig
        cls.server.shutdown()

    def setUp(self):
        self.req("/api/settings", {
            "stt_provider": "none", "translate_provider": "none",
            "cloud_endpoint": "", "cloud_model": "", "cloud_stt_model": "",
            "cloud_translate_model": "", "cloud_vision_model": "",
            "cloud_key": "", "fallback_order": "cloud_first",
            "tesseract_path": "", "ocr_mode": "auto",
            "source_lang": "auto", "target_lang": "zh-TW"})

    def tearDown(self):
        app.translate_text, app.stt_transcribe, app._http_json, app.find_tesseract = self.orig
        self.setUp()

    def req(self, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data,
                                   headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(r, timeout=15) as resp:
                return resp.status, resp.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def test_home_four_entries_in_order(self):
        code, body = self.req("/")
        self.assertEqual(code, 200)
        idx = [body.index(x) for x in ("1. 影片即時翻譯", "2. 對話翻譯",
                                       "3. 語音翻譯", "4. 畫面 / 截圖 / 文字翻譯")]
        self.assertEqual(idx, sorted(idx))
        for marker in ('id="dialog"', 'id="voice"', 'id="screen"',
                       "旋轉對方區", "交換語言", "stickybar", "bigbtn",
                       "供應商範本", "連線測試（位址/金鑰/模型分項）", "進階：字幕顯示",
                       "沒有內建 OCR"):
            self.assertIn(marker, body)

    def test_features_status_and_recommend_endpoint(self):
        code, body = self.req("/api/features/status")
        d = json.loads(body)
        self.assertEqual(code, 200); self.assertEqual(d["version"], "1.6.13")
        self.assertFalse(d["stt"]["configured"])
        self.assertIn("下一步", d["stt"]["next_step"])
        self.assertIn("localhost", d["mic_note"])
        code, body = self.req("/api/recommend?source_lang=ja")
        rec = json.loads(body)["recommendation"]
        self.assertEqual(rec["model"], "small")

    def test_dialog_text_translate_existing_provider(self):
        self.req("/api/settings", {"translate_provider": "openai",
                                   "translate_endpoint": "http://127.0.0.1:11434/v1",
                                   "translate_model": "qwen2.5:7b"})
        app.translate_text = lambda text, cfg: "こんにちは（" + cfg["target_lang"] + "）"
        code, body = self.req("/api/dialog/translate",
                              {"text": "你好", "source_lang": "zh-TW", "target_lang": "ja"})
        d = json.loads(body)
        self.assertEqual(code, 200); self.assertEqual(d["translated"], "こんにちは（ja）")
        self.assertEqual(d["via"], "existing")
        code, body = self.req("/api/text/translate", {"text": "  "})
        self.assertEqual(code, 400)

    def test_voice_translate_mock_and_stt_missing_honest(self):
        # STT 未設定：明示下一步，不假裝
        code, body = self.req("/api/voice/translate",
                              {"audio_base64": WAV_B64, "mime": "audio/wav",
                               "source_lang": "ja", "target_lang": "zh-TW"})
        self.assertEqual(code, 502)
        self.assertIn("STT", body); self.assertIn("下一步", body)
        # 設定後 mock 辨識＋翻譯
        self.req("/api/settings", {"stt_provider": "faster-whisper", "stt_model": "small",
                                   "translate_provider": "openai",
                                   "translate_endpoint": "http://127.0.0.1:11434/v1",
                                   "translate_model": "qwen2.5:7b"})
        app.stt_transcribe = lambda path, cfg: ("こんにちは", "ja")
        app.translate_text = lambda text, cfg: "你好"
        code, body = self.req("/api/dialog/voice",
                              {"audio_base64": WAV_B64, "mime": "audio/wav",
                               "source_lang": "ja", "target_lang": "zh-TW"})
        d = json.loads(body)
        self.assertEqual(code, 200)
        self.assertEqual(d["text"], "こんにちは"); self.assertEqual(d["translated"], "你好")

    def test_cloud_translate_and_fallback(self):
        self.req("/api/settings", {"cloud_endpoint": "https://api.example.com/v1",
                                   "cloud_model": "chat-1", "cloud_key": "sk-test1234",
                                   "translate_provider": "openai",
                                   "translate_endpoint": "http://127.0.0.1:11434/v1",
                                   "translate_model": "qwen2.5:7b"})
        seen = {}
        def ok_http(url, data=None, headers=None, timeout=30):
            seen["url"] = url; seen["auth"] = (headers or {}).get("Authorization")
            return {"choices": [{"message": {"content": "雲端譯文"}}]}
        app._http_json = ok_http
        code, body = self.req("/api/text/translate",
                              {"text": "hello", "source_lang": "en", "target_lang": "zh-TW"})
        d = json.loads(body)
        self.assertEqual(code, 200); self.assertEqual(d["via"], "cloud")
        self.assertEqual(d["translated"], "雲端譯文")
        self.assertTrue(seen["url"].endswith("/chat/completions"))
        # 雲端失敗 -> 退回既有翻譯並明示
        def fail_http(url, data=None, headers=None, timeout=30):
            raise RuntimeError("connection refused")
        app._http_json = fail_http
        app.translate_text = lambda text, cfg: "本地譯文"
        code, body = self.req("/api/text/translate",
                              {"text": "hello", "source_lang": "en", "target_lang": "zh-TW"})
        d = json.loads(body)
        self.assertEqual(code, 200); self.assertEqual(d["via"], "existing")
        self.assertEqual(d["translated"], "本地譯文"); self.assertIn("退回", d["warning"])
        # 雲端失敗且無既有供應商 -> 明確錯誤
        self.req("/api/settings", {"translate_provider": "none"})
        code, body = self.req("/api/text/translate",
                              {"text": "hello", "source_lang": "en", "target_lang": "zh-TW"})
        self.assertEqual(code, 502); self.assertIn("雲端翻譯失敗", body)

    def test_cloud_test_endpoint(self):
        app._http_json = lambda url, data=None, headers=None, timeout=30: \
            {"data": [{"id": "chat-1"}, {"id": "vision-1"}]}
        code, body = self.req("/api/cloud/test",
                              {"cloud_endpoint": "https://api.example.com/v1",
                               "cloud_model": "chat-1", "cloud_key": "sk-x"})
        d = json.loads(body)
        self.assertEqual(code, 200); self.assertTrue(d["ok"]); self.assertTrue(d["model_found"])
        def fail_http(url, data=None, headers=None, timeout=30):
            raise RuntimeError("401 Unauthorized")
        app._http_json = fail_http
        code, body = self.req("/api/cloud/test",
                              {"cloud_endpoint": "https://api.example.com/v1",
                               "cloud_model": "chat-1"})
        self.assertEqual(code, 502); self.assertIn("連線測試失敗", body)

    def test_ocr_tesseract_fake_and_missing_packs(self):
        self.req("/api/settings", {"tesseract_path": fake_tesseract(
            ["chi_tra", "jpn", "kor", "eng"]),
            "translate_provider": "openai",
            "translate_endpoint": "http://127.0.0.1:11434/v1",
            "translate_model": "qwen2.5:7b"})
        app.translate_text = lambda text, cfg: "你好世界"
        code, body = self.req("/api/ocr",
                              {"image_base64": PNG_B64, "mime": "image/png",
                               "mode": "auto", "target_lang": "zh-TW"})
        d = json.loads(body)
        self.assertEqual(code, 200); self.assertEqual(d["route"], "tesseract")
        self.assertEqual(d["text"], "こんにちは世界"); self.assertEqual(d["translated"], "你好世界")
        # 缺語言包：明示安裝步驟
        self.req("/api/settings", {"tesseract_path": fake_tesseract(["fra"])})
        code, body = self.req("/api/ocr",
                              {"image_base64": PNG_B64, "mime": "image/png",
                               "mode": "tesseract", "target_lang": "zh-TW"})
        self.assertEqual(code, 502); self.assertIn("語言包", body)

    def test_ocr_cloud_vision_and_neither_route(self):
        self.req("/api/settings", {"cloud_endpoint": "https://api.example.com/v1",
                                   "cloud_model": "vision-1", "cloud_key": "sk-x"})
        seen = {}
        def vision_http(url, data=None, headers=None, timeout=30):
            seen["content"] = data["messages"][1]["content"]
            return {"choices": [{"message": {"content": "안녕하세요"}}]}
        app._http_json = vision_http
        code, body = self.req("/api/ocr",
                              {"image_base64": PNG_B64, "mime": "image/png",
                               "mode": "cloud", "target_lang": "zh-TW", "translate": False})
        d = json.loads(body)
        self.assertEqual(code, 200); self.assertEqual(d["route"], "cloud")
        self.assertEqual(d["text"], "안녕하세요")
        self.assertTrue(seen["content"][1]["image_url"]["url"].startswith("data:image/png;base64,"))
        # 兩條都沒就緒：明示安裝或設定步驟，不假裝內建 OCR
        self.setUp()
        app.find_tesseract = lambda cfg=None: None
        code, body = self.req("/api/ocr",
                              {"image_base64": PNG_B64, "mime": "image/png",
                               "mode": "auto", "target_lang": "zh-TW"})
        self.assertEqual(code, 502)
        self.assertIn("沒有內建 OCR", body); self.assertIn("tesseract", body)
        # 不支援格式
        code, body = self.req("/api/ocr",
                              {"image_base64": PNG_B64, "mime": "application/pdf"})
        self.assertEqual(code, 400)


if __name__ == "__main__":
    unittest.main()
