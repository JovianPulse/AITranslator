import base64, io, json, os, queue, struct, sys, tempfile, threading, time, unittest, urllib.request, wave
from pathlib import Path

os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-sync-test-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402


def make_wav(amplitude=0.5, seconds=1.0, rate=16000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(32767 * amplitude))
                                for _ in range(int(rate * seconds))))
    return buf.getvalue()


class TestTraditional(unittest.TestCase):
    def test_screenshot_sentence(self):
        self.assertEqual(
            app.to_traditional("我认为这是一个四个月的差异，但它是一个重要的，四个月的差异。"),
            "我認為這是一個四個月的差異，但它是一個重要的，四個月的差異。")

    def test_taiwan_terms_and_only_zh_tw(self):
        self.assertEqual(app.to_traditional("软件网络视频"), "軟體網路影片")
        self.assertEqual(app.maybe_traditional("软件", "zh-CN"), "软件")
        self.assertEqual(app.maybe_traditional("软件", "ja"), "软件")


class TestEmbedOrigin(unittest.TestCase):
    def test_origin_and_cc_params(self):
        u = app.embed_url("https://www.youtube.com/watch?v=abc123XYZ09", "127.0.0.1",
                          "http://127.0.0.1:8772", "zh-TW")
        self.assertIn("origin=http%3A%2F%2F127.0.0.1%3A8772", u)
        self.assertIn("cc_load_policy=1", u); self.assertIn("cc_lang_pref=zh-TW", u)
        self.assertIn("enablejsapi=1", u)


class TestDiagnosticsAndWatchdog(unittest.TestCase):
    def test_snapshot_fields_and_summary(self):
        d = app.Diagnostics(); d.reset(dict(app.DEFAULTS, stt_provider="openai",
                                            translate_provider="openai"))
        d.update(capture_rms=2158, capture_rms_max=7566, last_error="")
        d.add(chunks_sent=3, total_chars=91, captured_seconds=24.0, speech_seconds=19.0)
        snap = d.snapshot(running=True, status="翻譯中")
        for k in app.DIAG_FIELDS:
            self.assertIn(k, snap)
        self.assertIn("RMS 2158", snap["summary"])
        self.assertIn("送辨識 3 塊", snap["summary"])
        self.assertIn("翻譯逾時跳句 0 次", snap["summary"])
        self.assertIn("最近錯誤：無", snap["summary"])

    def test_watchdog_timeout_skips_and_counts(self):
        orig_t, orig_fn = app.TRANSLATE_TIMEOUT, app.translate_text
        app.TRANSLATE_TIMEOUT = 0.2
        app.translate_text = lambda text, cfg: time.sleep(2) or "太慢"
        diag = app.Diagnostics()
        try:
            with self.assertRaises(app.WatchdogTimeout):
                app.translate_watchdog("hello", dict(app.DEFAULTS), diag=diag)
        finally:
            app.TRANSLATE_TIMEOUT, app.translate_text = orig_t, orig_fn
        snap = diag.snapshot()
        self.assertEqual(snap["translate_timeouts"], 1)
        self.assertIn("逾時", snap["last_error"])

    def test_stt_watchdog_counts_chars(self):
        orig = app.stt_transcribe
        app.stt_transcribe = lambda path, cfg: ("hello world", "en")
        diag = app.Diagnostics()
        try:
            text, lang = app.stt_watchdog("x.wav", dict(app.DEFAULTS), diag=diag)
        finally:
            app.stt_transcribe = orig
        self.assertEqual((text, lang), ("hello world", "en"))
        self.assertEqual(diag.snapshot()["total_chars"], 11)


class TestExtensionSyncEndpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = app.make_server("127.0.0.1", 0, lan=True, token="sync-token")
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.orig_translate, cls.orig_stt = app.translate_text, app.stt_transcribe

    @classmethod
    def tearDownClass(cls):
        app.translate_text, app.stt_transcribe = cls.orig_translate, cls.orig_stt
        cls.server.shutdown()

    def req(self, path, body=None, headers=None):
        data = json.dumps(body).encode() if body is not None else None
        h = {"Content-Type": "application/json", "Origin": "moz-extension://test-id"}
        h.update(headers or {})
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}",
                                   data=data, headers=h)
        try:
            with urllib.request.urlopen(r, timeout=10) as resp:
                return resp.status, json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def test_translate_simplified_to_traditional_with_diagnostics(self):
        self.req("/api/settings", {"stt_provider": "openai", "translate_provider": "openai"})
        # 供應商回簡體，目標繁體時端點必須轉繁體
        app.translate_text = lambda text, cfg: "我认为这是软件的差异"
        try:
            code, d = self.req("/api/extension/translate",
                               {"text": "hello", "target_lang": "zh-TW"},
                               {"X-Lan-Token": "sync-token"})
        finally:
            app.translate_text = self.orig_translate
        self.assertEqual(code, 200)
        self.assertEqual(d["translated"], "我認為這是軟體的差異")
        self.assertIn("diagnostics", d)
        self.assertIn("summary", d["diagnostics"])

    def test_translate_timeout_504_not_silent(self):
        self.req("/api/settings", {"translate_provider": "openai"})
        orig_t = app.TRANSLATE_TIMEOUT
        app.TRANSLATE_TIMEOUT = 0.2
        app.translate_text = lambda text, cfg: time.sleep(2) or "太慢"
        try:
            code, d = self.req("/api/extension/translate",
                               {"text": "hello", "target_lang": "zh-TW"},
                               {"X-Lan-Token": "sync-token"})
        finally:
            app.TRANSLATE_TIMEOUT = orig_t
            app.translate_text = self.orig_translate
        self.assertEqual(code, 504); self.assertTrue(d["timeout"])
        self.assertGreaterEqual(d["diagnostics"]["translate_timeouts"], 1)

    def test_transcribe_diagnostics_rms_and_chars(self):
        self.req("/api/settings", {"stt_provider": "openai", "translate_provider": "openai"})
        app.stt_transcribe = lambda path, cfg: ("hello", "en")
        app.translate_text = lambda text, cfg: "你好"
        try:
            code, d = self.req("/api/extension/transcribe",
                               {"audio_base64": base64.b64encode(make_wav()).decode(),
                                "mime": "audio/wav", "target_lang": "zh-TW"},
                               {"X-Lan-Token": "sync-token"})
        finally:
            app.stt_transcribe, app.translate_text = self.orig_stt, self.orig_translate
        self.assertEqual(code, 200)
        self.assertGreater(d["diagnostics"]["capture_rms"], 0)
        self.assertGreaterEqual(d["diagnostics"]["chunks_sent"], 1)
        self.assertGreaterEqual(d["diagnostics"]["total_chars"], 5)

    def test_embed_endpoint_origin_note(self):
        code, d = self.req("/api/embed", {"url": "https://youtu.be/abc123XYZ09"})
        self.assertEqual(code, 200)
        self.assertIn("origin=", d["embed"])
        self.assertIn("Referer", d["embed_note"])
        self.assertIn("不依賴嵌入", d["embed_note"])

    def test_status_pipeline_diagnostics(self):
        code, d = self.req("/api/status", headers={"X-Lan-Token": "sync-token"})
        self.assertEqual(code, 200)
        self.assertIn("diagnostics", d["pipeline"])
        self.assertIn("summary", d["pipeline"]["diagnostics"])


class TestParallelWorkers(unittest.TestCase):
    def test_stt_and_translate_workers_pipeline(self):
        pipe = app.Pipeline(); pipe.running = True; pipe.session = "t1"
        pipe.diag.reset(dict(app.DEFAULTS, stt_provider="openai", translate_provider="openai"))
        orig_stt, orig_tr = app.stt_transcribe, app.translate_text
        app.stt_transcribe = lambda path, cfg: ("hello", "en")
        app.translate_text = lambda text, cfg: "你好"
        in_q, out_q = queue.Queue(maxsize=2), queue.Queue(maxsize=2)
        cfg = dict(app.DEFAULTS)
        t1 = threading.Thread(target=pipe._stt_worker, args=(cfg, 4, in_q, out_q), daemon=True)
        t2 = threading.Thread(target=pipe._translate_worker, args=(cfg, 4, out_q), daemon=True)
        tmp = Path(tempfile.mkdtemp()) / "chunk.wav"; tmp.write_bytes(make_wav())
        try:
            t1.start(); t2.start()
            in_q.put({"idx": 0, "path": str(tmp), "t0": time.time()})
            in_q.put(None)
            t1.join(timeout=5); t2.join(timeout=5)
        finally:
            app.stt_transcribe, app.translate_text = orig_stt, orig_tr
            pipe.running = False
        self.assertEqual(len(pipe.cues), 1)
        self.assertEqual(pipe.cues[0]["translated"], "你好")
        snap = pipe.diagnostics()
        self.assertEqual(snap["chunks_sent"], 1); self.assertEqual(snap["total_chars"], 5)


class TestSpaceCorsPna(unittest.TestCase):
    """空間版 https 頁面瀏覽器直連本地 Whisper：任意 Origin CORS + PNA，token 一律驗。"""
    ORIGIN = "https://space.example.com"
    @classmethod
    def setUpClass(cls):
        cls.server = app.make_server("127.0.0.1", 0, lan=True, token="space-token")
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.orig_translate, cls.orig_stt = app.translate_text, app.stt_transcribe

    @classmethod
    def tearDownClass(cls):
        app.translate_text, app.stt_transcribe = cls.orig_translate, cls.orig_stt
        cls.server.shutdown()

    def req(self, path, body=None, headers=None, method=None):
        data = json.dumps(body).encode() if body is not None else None
        h = {"Content-Type": "application/json", "Origin": self.ORIGIN}
        h.update(headers or {})
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}",
                                   data=data, headers=h, method=method)
        try:
            with urllib.request.urlopen(r, timeout=10) as resp:
                raw = resp.read().decode()
                return resp.status, (json.loads(raw) if raw else {}), resp.headers
        except urllib.error.HTTPError as e:
            raw = e.read().decode()
            return e.code, (json.loads(raw) if raw else {}), e.headers

    def assert_cors(self, headers):
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), self.ORIGIN)
        self.assertIn("X-Lan-Token", headers.get("Access-Control-Allow-Headers", ""))
        self.assertIn("Content-Type", headers.get("Access-Control-Allow-Headers", ""))
        self.assertEqual(headers.get("Access-Control-Allow-Private-Network"), "true")

    def test_preflight_all_space_endpoints(self):
        for path in ("/api/extension/translate", "/api/extension/transcribe", "/api/status"):
            code, _, headers = self.req(path, None, method="OPTIONS", headers={
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,x-lan-token",
                "Access-Control-Request-Private-Network": "true"})
            self.assertEqual(code, 204, path)
            self.assert_cors(headers)
            self.assertIn("POST", headers.get("Access-Control-Allow-Methods", ""))

    def test_translate_https_origin_token_still_required(self):
        self.req("/api/settings", {"stt_provider": "openai", "translate_provider": "openai"})
        code, _, headers = self.req("/api/extension/translate", {"text": "hello"})
        self.assertEqual(code, 401)  # localhost 不豁免
        self.assert_cors(headers)  # 錯誤回應也要帶 CORS，瀏覽器才讀得到原因
        app.translate_text = lambda text, cfg: "你好"
        try:
            code, d, headers = self.req("/api/extension/translate",
                                        {"text": "hello", "target_lang": "zh-TW"},
                                        {"X-Lan-Token": "space-token"})
        finally:
            app.translate_text = self.orig_translate
        self.assertEqual(code, 200); self.assertEqual(d["translated"], "你好")
        self.assert_cors(headers)

    def test_transcribe_https_origin_with_token(self):
        self.req("/api/settings", {"stt_provider": "openai", "translate_provider": "openai"})
        app.stt_transcribe = lambda path, cfg: ("hello", "en")
        app.translate_text = lambda text, cfg: "你好"
        try:
            code, d, headers = self.req("/api/extension/transcribe",
                                        {"audio_base64": base64.b64encode(make_wav()).decode(),
                                         "mime": "audio/wav", "target_lang": "zh-TW"},
                                        {"X-Lan-Token": "space-token"})
        finally:
            app.stt_transcribe, app.translate_text = self.orig_stt, self.orig_translate
        self.assertEqual(code, 200); self.assertEqual(d["text"], "hello")
        self.assert_cors(headers)

    def test_status_https_origin_token_required(self):
        code, _, headers = self.req("/api/status")
        self.assertEqual(code, 401); self.assert_cors(headers)
        code, d, headers = self.req("/api/status", headers={"X-Lan-Token": "space-token"})
        self.assertEqual(code, 200); self.assertEqual(d["version"], "1.6.17")
        self.assert_cors(headers)

    def test_arbitrary_origin_not_allowed_elsewhere(self):
        # 任意 Origin 只開放空間直連三端點，其他端點不回 ACAO
        code, _, headers = self.req("/api/components")
        self.assertEqual(code, 200)
        self.assertIsNone(headers.get("Access-Control-Allow-Origin"))

if __name__ == "__main__":
    unittest.main(verbosity=2)
