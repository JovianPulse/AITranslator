import json, os, sys, tempfile, threading, unittest, urllib.request, urllib.error
from pathlib import Path
from unittest import mock

os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-test141-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

RESET = {
    "stt_provider": "none", "translate_provider": "none",
    "cloud_provider": "custom", "cloud_endpoint": "", "cloud_model": "",
    "cloud_translate_model": "", "cloud_vision_model": "", "cloud_stt_model": "",
    "cloud_key": "", "cloud_timeout": 60, "cloud_retries": 1,
    "cloud_temperature": 0.2, "cloud_stream": False,
    "fallback_order": "local_first", "stt_threads": 0, "stt_device": "auto",
    "tesseract_path": "", "ocr_mode": "auto",
    "source_lang": "auto", "target_lang": "zh-TW",
}


class TestV141Units(unittest.TestCase):
    def test_templates_and_apply(self):
        for tid in ("ollama", "lmstudio", "openai", "openrouter", "custom"):
            self.assertIn(tid, app.PROVIDER_TEMPLATES)
        self.assertTrue(app.PROVIDER_TEMPLATES["ollama"]["local"])
        self.assertFalse(app.PROVIDER_TEMPLATES["ollama"]["key_required"])
        self.assertTrue(app.PROVIDER_TEMPLATES["openrouter"]["key_required"])
        cfg = app.apply_provider_template(dict(app.DEFAULTS, cloud_key="keep-me"), "ollama")
        self.assertEqual(cfg["cloud_endpoint"], "http://127.0.0.1:11434/v1")
        self.assertEqual(cfg["cloud_translate_model"], "qwen2.5:7b")
        self.assertEqual(cfg["cloud_stt_model"], "")  # Ollama 沒有辨識，不亂填
        self.assertEqual(cfg["cloud_key"], "keep-me")  # 範本不動金鑰
        # 已填模型不覆寫
        cfg2 = app.apply_provider_template(
            dict(app.DEFAULTS, cloud_translate_model="my-model"), "openrouter")
        self.assertEqual(cfg2["cloud_endpoint"], "https://openrouter.ai/api/v1")
        self.assertEqual(cfg2["cloud_translate_model"], "my-model")
        with self.assertRaises(ValueError):
            app.apply_provider_template(dict(app.DEFAULTS), "nope")

    def test_separate_models_per_purpose(self):
        cfg = dict(app.DEFAULTS, cloud_endpoint="https://x/v1",
                   cloud_translate_model="chat-1", cloud_vision_model="vision-1",
                   cloud_stt_model="whisper-1")
        self.assertEqual(app.cloud_model_for(cfg, "translate"), "chat-1")
        self.assertEqual(app.cloud_model_for(cfg, "vision"), "vision-1")
        self.assertEqual(app.cloud_model_for(cfg, "stt"), "whisper-1")
        # 視覺留空用翻譯模型；舊版 cloud_model 相容
        cfg2 = dict(app.DEFAULTS, cloud_endpoint="https://x/v1", cloud_model="legacy-1")
        self.assertEqual(app.cloud_model_for(cfg2, "vision"), "legacy-1")
        self.assertTrue(app.cloud_configured(cfg2, "vision"))
        # OCR 實際送視覺模型、翻譯送翻譯模型
        seen = []
        orig = app._http_json
        try:
            app._http_json = lambda url, data=None, headers=None, timeout=30: (
                seen.append(data["model"]),
                {"choices": [{"message": {"content": "ok"}}]})[1]
            app.ocr_cloud(b"img", "image/png", cfg)
            app.translate_with_fallback("hi", "en", "zh-TW",
                                        dict(cfg, fallback_order="cloud_only"))
        finally:
            app._http_json = orig
        self.assertEqual(seen, ["vision-1", "chat-1"])

    def test_normalize_clamps_and_syncs(self):
        cfg = app.normalize_config(dict(
            app.DEFAULTS, cloud_timeout=9999, cloud_retries=99,
            cloud_temperature=9, stt_threads=999, fallback_order="bogus",
            cloud_provider="bogus", stt_device="bogus",
            cloud_translate_model="chat-1"))
        self.assertEqual(cfg["cloud_timeout"], 300)
        self.assertEqual(cfg["cloud_retries"], 5)
        self.assertEqual(cfg["cloud_temperature"], 2)
        self.assertEqual(cfg["stt_threads"], 64)
        self.assertEqual(cfg["fallback_order"], "local_first")
        self.assertEqual(cfg["cloud_provider"], "custom")
        self.assertEqual(cfg["stt_device"], "auto")
        self.assertEqual(cfg["breeze_device"], "auto")
        self.assertEqual(cfg["cloud_model"], "chat-1")  # 相容欄位同步
        cfg2 = app.normalize_config(dict(app.DEFAULTS, cloud_timeout="abc",
                                         cloud_retries=-3, stt_threads=-1))
        self.assertEqual(cfg2["cloud_timeout"], 60)
        self.assertEqual(cfg2["cloud_retries"], 0)
        self.assertEqual(cfg2["stt_threads"], 0)

    def test_merge_legacy_and_clear_not_resurrected(self):
        cfg = app.merge_config(dict(app.DEFAULTS),
                               {"cloud_model": "legacy-1", "breeze_device": "cuda"})
        self.assertEqual(cfg["cloud_translate_model"], "legacy-1")
        self.assertEqual(cfg["stt_device"], "cuda")
        self.assertEqual(cfg["breeze_device"], "cuda")
        cleared = app.merge_config(cfg, {"cloud_translate_model": "", "cloud_model": ""})
        self.assertEqual(app.cloud_model_for(cleared, "translate"), "")
        self.assertEqual(cleared["cloud_model"], "")

    def test_export_import_reset_no_keys(self):
        cfg = dict(app.DEFAULTS, cloud_key="sk-cloud-1234", stt_key="sk-stt-5678",
                   cloud_endpoint="http://127.0.0.1:11434/v1",
                   cloud_translate_model="qwen2.5:7b", fallback_order="cloud_first")
        exported = app.export_config(cfg)
        blob = json.dumps(exported)
        self.assertNotIn("sk-cloud-1234", blob)
        self.assertNotIn("cloud_key", exported)
        self.assertEqual(exported["kind"], "ailt-settings-v1")
        # 匯入：保留本機金鑰、忽略匯入檔裡的金鑰欄位
        old = dict(app.DEFAULTS, cloud_key="sk-local-9999")
        poisoned = dict(exported, cloud_key="sk-evil-0000", unknown_field=1)
        merged, applied = app.import_config(old, poisoned)
        self.assertGreater(applied, 0)
        self.assertEqual(merged["cloud_key"], "sk-local-9999")
        self.assertEqual(merged["cloud_translate_model"], "qwen2.5:7b")
        self.assertEqual(merged["fallback_order"], "cloud_first")
        # 舊版平面匯出（只有 cloud_model）可匯入並遷移
        merged2, _ = app.import_config(old, {"cloud_model": "legacy-1",
                                             "cloud_endpoint": "https://x/v1"})
        self.assertEqual(merged2["cloud_translate_model"], "legacy-1")
        with self.assertRaises(ValueError):
            app.import_config(old, {"nothing": 1})
        with self.assertRaises(ValueError):
            app.import_config(old, "not-a-dict")
        reset = app.reset_config()
        self.assertEqual(reset["cloud_key"], "")
        self.assertEqual(reset["fallback_order"], "local_first")

    def test_fallback_order_default_local_first(self):
        cfg = dict(app.DEFAULTS, cloud_endpoint="https://x/v1",
                   cloud_translate_model="chat-1",
                   translate_provider="openai",
                   translate_endpoint="http://127.0.0.1:11434/v1",
                   translate_model="qwen2.5:7b")
        self.assertEqual(app.DEFAULTS["fallback_order"], "local_first")
        self.assertEqual(app.fallback_sequence(cfg), ["existing", "cloud"])
        self.assertEqual(app.fallback_sequence(dict(cfg, fallback_order="cloud_first")),
                         ["cloud", "existing"])
        self.assertEqual(app.fallback_sequence(dict(cfg, fallback_order="cloud_only")),
                         ["cloud"])
        self.assertEqual(app.fallback_sequence(dict(cfg, fallback_order="local_only")),
                         ["existing"])
        orig_http, orig_tr = app._http_json, app.translate_text
        try:
            app.translate_text = lambda text, c: "本地譯文"
            app._http_json = lambda *a, **k: (_ for _ in ()).throw(
                RuntimeError("should not be called"))
            out, via, warning = app.translate_with_fallback("hi", "en", "zh-TW", cfg)
            self.assertEqual((out, via, warning), ("本地譯文", "existing", ""))
            # 本地失敗退回雲端並明示
            app.translate_text = lambda text, c: (_ for _ in ()).throw(
                RuntimeError("ollama down"))
            app._http_json = lambda url, data=None, headers=None, timeout=30: \
                {"choices": [{"message": {"content": "雲端譯文"}}]}
            out, via, warning = app.translate_with_fallback("hi", "en", "zh-TW", cfg)
            self.assertEqual((out, via), ("雲端譯文", "cloud"))
            self.assertIn("退回雲端", warning)
            # cloud_only 不退回本地
            app._http_json = lambda *a, **k: (_ for _ in ()).throw(
                RuntimeError("401 Unauthorized"))
            with self.assertRaises(RuntimeError) as cm:
                app.translate_with_fallback(
                    "hi", "en", "zh-TW", dict(cfg, fallback_order="cloud_only",
                                              cloud_retries=0))
            self.assertIn("只用雲端", str(cm.exception))
        finally:
            app._http_json, app.translate_text = orig_http, orig_tr

    def test_cloud_retry_temperature_timeout(self):
        cfg = dict(app.DEFAULTS, cloud_endpoint="https://x/v1",
                   cloud_translate_model="chat-1", cloud_timeout=17,
                   cloud_retries=2, cloud_temperature=0.7)
        calls = []
        orig = app._http_json
        try:
            def flaky(url, data=None, headers=None, timeout=30):
                calls.append((data, timeout))
                if len(calls) < 3:
                    raise RuntimeError("503 Service Unavailable")
                return {"choices": [{"message": {"content": "好"}}]}
            app._http_json = flaky
            out = app._cloud_chat([{"role": "user", "content": "hi"}], cfg)
            self.assertEqual(out, "好")
            self.assertEqual(len(calls), 3)
            self.assertEqual(calls[0][0]["temperature"], 0.7)
            self.assertEqual(calls[0][1], 17)
            # 401 不重試
            calls.clear()
            def unauthorized(url, data=None, headers=None, timeout=30):
                calls.append(1)
                raise RuntimeError("401 Unauthorized")
            app._http_json = unauthorized
            with self.assertRaises(RuntimeError):
                app._cloud_chat([{"role": "user", "content": "hi"}], cfg)
            self.assertEqual(len(calls), 1)
        finally:
            app._http_json = orig

    def test_cloud_stream_parse_and_chat(self):
        lines = ['data: {"choices":[{"delta":{"content":"你"}}]}',
                 'data: {"choices":[{"delta":{"content":"好"}}]}',
                 "data: [DONE]"]
        self.assertEqual(app.parse_sse_chat(lines), "你好")
        cfg = dict(app.DEFAULTS, cloud_endpoint="https://x/v1",
                   cloud_translate_model="chat-1", cloud_stream=True)
        orig = app._http_sse_lines
        try:
            seen = {}
            def fake_sse(url, data, headers=None, timeout=60):
                seen.update(data)
                return lines
            app._http_sse_lines = fake_sse
            out = app._cloud_chat([{"role": "user", "content": "hi"}], cfg)
            self.assertEqual(out, "你好")
            self.assertTrue(seen["stream"])
        finally:
            app._http_sse_lines = orig

    def test_service_test_checks(self):
        orig = app._http_json
        try:
            app._http_json = lambda url, data=None, headers=None, timeout=30: \
                {"data": [{"id": "chat-1"}, {"id": "vision-1"}]}
            r = app.service_test("https://x/v1", "k",
                                 wanted={"translate": "chat-1", "vision": "nope-1",
                                         "stt": "whisper-1"})
            self.assertTrue(r["ok"])
            self.assertTrue(r["checks"]["endpoint"]["ok"])
            self.assertTrue(r["checks"]["key"]["ok"])
            self.assertTrue(r["checks"]["models"]["translate"]["found"])
            self.assertFalse(r["checks"]["models"]["vision"]["found"])
            self.assertIn("不在服務清單", r["checks"]["models"]["vision"]["detail"])
            # 401：位址通、金鑰被拒
            app._http_json = lambda *a, **k: (_ for _ in ()).throw(
                RuntimeError("401 Unauthorized"))
            r = app.service_test("https://x/v1", "bad", wanted={"translate": "chat-1"})
            self.assertFalse(r["ok"])
            self.assertTrue(r["checks"]["endpoint"]["ok"])
            self.assertFalse(r["checks"]["key"]["ok"])
            # 連不上：位址失敗、金鑰未知
            app._http_json = lambda *a, **k: (_ for _ in ()).throw(
                RuntimeError("connection refused"))
            r = app.service_test("http://127.0.0.1:11434/v1", "",
                                 wanted={"translate": "qwen2.5:7b"})
            self.assertFalse(r["checks"]["endpoint"]["ok"])
            self.assertIsNone(r["checks"]["key"]["ok"])
            # 位址格式錯誤不打網路
            r = app.service_test("not-a-url", "")
            self.assertFalse(r["ok"])
            self.assertIn("位址格式不正確", r["checks"]["endpoint"]["detail"])
            # 需要金鑰但沒填
            app._http_json = lambda url, data=None, headers=None, timeout=30: {"data": []}
            r = app.service_test("https://x/v1", "", key_required=True)
            self.assertFalse(r["ok"])
            self.assertIn("尚未填金鑰", r["checks"]["key"]["detail"])
        finally:
            app._http_json = orig

    def test_recommend_engine_reason(self):
        rec = app.recommend_stt_model("ja")
        self.assertIn("faster-whisper", rec["engine_label"])
        self.assertTrue(rec["engine_reason"])
        self.assertEqual(len(rec["engines"]), 5)
        ids = [e["id"] for e in app.STT_ENGINES]
        self.assertEqual(ids, ["faster-whisper", "breeze-asr", "whisper-cpp", "sherpa-onnx", "openai"])

    def test_readiness_cloud_only_and_cloud_stt(self):
        cfg = dict(app.DEFAULTS, cloud_endpoint="https://x/v1",
                   cloud_translate_model="chat-1", cloud_stt_model="whisper-1",
                   fallback_order="cloud_only")
        with mock.patch.object(app, "find_tool", return_value="/bin/true"):
            missing = app.provider_readiness(cfg)
        self.assertEqual(missing, [])  # 雲端辨識+雲端翻譯就緒，不誤判缺供應商
        cfg2 = dict(cfg, fallback_order="local_only")
        with mock.patch.object(app, "find_tool", return_value="/bin/true"):
            missing2 = app.provider_readiness(cfg2)
        self.assertTrue(any("翻譯供應商" in m for m in missing2), missing2)

    def test_models_inventory_and_delete_guard(self):
        models = Path(tempfile.mkdtemp(prefix="ailt-models141-"))
        hub = Path(tempfile.mkdtemp(prefix="ailt-hub141-"))
        (models / "breeze-asr-25-ct2-int8_float16").mkdir()
        (models / "breeze-asr-25-ct2-int8_float16" / "model.bin").write_bytes(b"x" * 2048)
        fw = hub / "models--Systran--faster-whisper-small"
        fw.mkdir()
        (fw / "model.bin").write_bytes(b"y" * 4096)
        orig_models = app.MODELS
        orig_env = os.environ.get("HUGGINGFACE_HUB_CACHE")
        try:
            app.MODELS = models
            os.environ["HUGGINGFACE_HUB_CACHE"] = str(hub)
            cfg = dict(app.DEFAULTS, stt_provider="faster-whisper", stt_model="small")
            inv = app.models_inventory(cfg)
            by_id = {i["id"]: i for i in inv["items"]}
            self.assertIn("breeze", by_id)
            self.assertTrue(by_id["hf:models--Systran--faster-whisper-small"]["in_use"])
            self.assertFalse(by_id["breeze"]["in_use"])
            self.assertIn("可刪除釋放", by_id["breeze"]["suggestion"])
            self.assertGreater(inv["unused_deletable_bytes"], 0)
            # 使用中拒絕刪除
            with self.assertRaises(ValueError):
                app.delete_local_model("hf:models--Systran--faster-whisper-small", cfg)
            # 任意 id/路徑拒絕
            with self.assertRaises(ValueError):
                app.delete_local_model("../../etc", cfg)
            # 未使用可刪除
            result = app.delete_local_model("breeze", cfg)
            self.assertIn("已刪除", result["note"])
            self.assertFalse((models / "breeze-asr-25-ct2-int8_float16").exists())
        finally:
            app.MODELS = orig_models
            if orig_env is None:
                os.environ.pop("HUGGINGFACE_HUB_CACHE", None)
            else:
                os.environ["HUGGINGFACE_HUB_CACHE"] = orig_env


class TestV141Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = app.make_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.orig = (app._http_json, app.translate_text, app.find_tesseract)

    @classmethod
    def tearDownClass(cls):
        app._http_json, app.translate_text, app.find_tesseract = cls.orig
        cls.server.shutdown()

    def setUp(self):
        self.req("/api/settings", RESET)

    def tearDown(self):
        app._http_json, app.translate_text, app.find_tesseract = self.orig
        self.req("/api/settings", RESET)

    def req(self, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data,
                                   headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(r, timeout=15) as resp:
                return resp.status, resp.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def test_home_settings_ui_markers(self):
        code, body = self.req("/")
        self.assertEqual(code, 200)
        for marker in ("v1.6.1", "供應商範本", "Ollama（本地，推薦先試）", "OpenRouter",
                       "LM Studio", "翻譯模型", "視覺 OCR 模型", "語音辨識模型",
                       "取得模型清單", "連線測試（位址/金鑰/模型分項）",
                       "逾時（秒", "失敗重試次數", "溫度", "串流回傳", "備援順序",
                       "本機/既有優先", "本地模型容量", "執行緒", "運算裝置",
                       "測試本地翻譯服務位址", "匯入設定", "恢復預設",
                       "變更自動套用", "費用與隱私"):
            self.assertIn(marker, body)

    def test_settings_auto_apply_state_consistent(self):
        code, body = self.req("/api/settings", {
            "cloud_provider": "ollama",
            "cloud_endpoint": "http://127.0.0.1:11434/v1",
            "cloud_translate_model": "qwen2.5:7b",
            "cloud_vision_model": "llava:7b",
            "fallback_order": "cloud_first", "cloud_timeout": 9999})
        d = json.loads(body)
        self.assertEqual(code, 200)
        self.assertEqual(d["config"]["cloud_timeout"], 300)  # 夾範圍後回傳一致狀態
        self.assertEqual(d["features"]["cloud"]["vision_model"], "llava:7b")
        self.assertEqual(d["features"]["translate"]["fallback_order"], "cloud_first")
        self.assertIn("provider_templates", d["features"])
        self.assertIn("stt_engines", d["features"])
        code, body = self.req("/api/features/status")
        f = json.loads(body)
        self.assertEqual(f["version"], "1.6.15")
        self.assertEqual(f["cloud"]["translate_model"], "qwen2.5:7b")
        self.assertTrue(f["translate"]["configured"])

    def test_cloud_test_models_and_local_test_checks(self):
        app._http_json = lambda url, data=None, headers=None, timeout=30: \
            {"data": [{"id": "qwen2.5:7b"}, {"id": "llava:7b"}]}
        code, body = self.req("/api/cloud/test", {
            "cloud_provider": "ollama",
            "cloud_endpoint": "http://127.0.0.1:11434/v1",
            "cloud_translate_model": "qwen2.5:7b",
            "cloud_vision_model": "llava:7b", "cloud_stt_model": "whisper-1"})
        d = json.loads(body)
        self.assertEqual(code, 200)
        self.assertTrue(d["checks"]["endpoint"]["ok"])
        self.assertTrue(d["checks"]["models"]["translate"]["found"])
        self.assertFalse(d["checks"]["models"]["stt"]["found"])
        code, body = self.req("/api/cloud/models", {
            "cloud_endpoint": "http://127.0.0.1:11434/v1",
            "cloud_translate_model": "qwen2.5:7b"})
        d = json.loads(body)
        self.assertEqual(code, 200)
        self.assertEqual(d["models"], ["qwen2.5:7b", "llava:7b"])
        code, body = self.req("/api/local/test", {
            "kind": "translate", "endpoint": "http://127.0.0.1:11434/v1",
            "model": "qwen2.5:7b"})
        d = json.loads(body)
        self.assertEqual(code, 200)
        self.assertTrue(d["checks"]["models"]["translate"]["found"])
        # 401 分項
        app._http_json = lambda *a, **k: (_ for _ in ()).throw(
            RuntimeError("401 Unauthorized"))
        code, body = self.req("/api/cloud/test", {
            "cloud_provider": "openai",
            "cloud_endpoint": "https://api.example.com/v1",
            "cloud_translate_model": "chat-1", "cloud_key": "bad"})
        d = json.loads(body)
        self.assertEqual(code, 502)
        self.assertTrue(d["checks"]["endpoint"]["ok"])
        self.assertFalse(d["checks"]["key"]["ok"])

    def test_templates_and_inventory_endpoints(self):
        code, body = self.req("/api/cloud/templates")
        d = json.loads(body)
        self.assertEqual(code, 200)
        self.assertEqual(d["templates"]["lmstudio"]["endpoint"],
                         "http://127.0.0.1:1234/v1")
        self.assertIn("費用", d["cost_note"])
        code, body = self.req("/api/models/inventory")
        d = json.loads(body)
        self.assertEqual(code, 200)
        self.assertIn("items", d)
        self.assertIn("total_label", d)
        code, body = self.req("/api/models/delete", {"id": "../../etc"})
        self.assertEqual(code, 400)

    def test_import_export_reset_endpoints(self):
        self.req("/api/settings", {"cloud_key": "sk-local-9999",
                                   "cloud_endpoint": "https://x/v1",
                                   "cloud_translate_model": "chat-1"})
        code, body = self.req("/api/settings/export")
        exported = json.loads(body)
        self.assertNotIn("sk-local-9999", body)
        self.assertNotIn("cloud_key", exported)
        # 匯入改模型、金鑰保留本機的（遮罩回傳看不到原值）
        poisoned = dict(exported, cloud_translate_model="chat-2",
                        cloud_key="sk-evil-0000")
        code, body = self.req("/api/settings/import", {"settings": poisoned})
        d = json.loads(body)
        self.assertEqual(code, 200)
        self.assertEqual(d["config"]["cloud_translate_model"], "chat-2")
        self.assertTrue(d["config"]["cloud_key"].endswith("9999"))
        self.assertIn("金鑰未匯入", d["note"])
        code, body = self.req("/api/settings/import", {"settings": {"nope": 1}})
        self.assertEqual(code, 400)
        # 恢復預設需確認
        code, body = self.req("/api/settings/reset", {})
        self.assertEqual(code, 400)
        code, body = self.req("/api/settings/reset", {"confirm": True})
        d = json.loads(body)
        self.assertEqual(code, 200)
        self.assertEqual(d["config"]["cloud_endpoint"], "")
        self.assertFalse(d["config"]["cloud_key_set"])
        self.assertEqual(d["config"]["fallback_order"], "local_first")


if __name__ == "__main__":
    unittest.main()
