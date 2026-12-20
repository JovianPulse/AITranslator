import json, os, sys, tempfile, threading, unittest, urllib.error, urllib.request
from pathlib import Path

os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-stream-test-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

TOKEN = "stream-token-456"
AUTH = {"X-Lan-Token": TOKEN}


def reset_pipe():
    app.PIPE.running = False
    app.PIPE.session = None
    app.PIPE.url = ""
    app.PIPE.cues = []
    app.PIPE.procs = []
    app.PIPE.status = "閒置"
    app.PIPE.error = ""


class TestStreamEndpoints(unittest.TestCase):
    """App 本地版串流模式：mock 管線/provider，不需真 yt-dlp。"""
    @classmethod
    def setUpClass(cls):
        cls.server = app.make_server("127.0.0.1", 0, lan=True, token=TOKEN)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        reset_pipe()
        cls.server.shutdown()

    def setUp(self):
        reset_pipe()
        self.orig_readiness = app.provider_readiness
        self.addCleanup(self._restore)
        # 本機 UI 設定走 localhost 放行（非 extension 端點）
        self.req("/api/settings", {"stt_provider": "openai", "translate_provider": "openai",
                                   "target_lang": "ko", "source_lang": "auto"})

    def _restore(self):
        app.provider_readiness = self.orig_readiness
        if "start" in app.PIPE.__dict__:
            del app.PIPE.__dict__["start"]
        reset_pipe()

    def req(self, path, body=None, headers=None, method=None, port=None):
        data = json.dumps(body).encode() if body is not None else None
        h = {"Content-Type": "application/json", "Origin": "moz-extension://test-id"}
        h.update(headers or {})
        r = urllib.request.Request(f"http://127.0.0.1:{port or self.port}{path}",
                                   data=data, headers=h, method=method)
        try:
            with urllib.request.urlopen(r, timeout=10) as resp:
                return resp.status, resp.read().decode(), resp.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode(), e.headers

    def mock_start(self, captured=None):
        def fake_start(url, cfg):
            if captured is not None:
                captured.update(url=url, cfg=dict(cfg))
            app.PIPE.running = True
            app.PIPE.session = "mock-session-1"
            app.PIPE.url = url
            app.PIPE.cues = []
            app.PIPE.error = ""
            app.PIPE.status = "翻譯中（mock）"
            return "mock-session-1"
        app.PIPE.start = fake_start

    def test_start_success_applies_lang_without_polluting_config(self):
        app.provider_readiness = lambda cfg: []
        captured = {}
        self.mock_start(captured)
        code, body, _ = self.req("/api/extension/stream/start",
                                 {"url": "https://www.youtube.com/watch?v=abc123XYZ09",
                                  "target_lang": "ja", "source_lang": "en"}, AUTH)
        d = json.loads(body)
        self.assertEqual(code, 200)
        self.assertTrue(d["ok"]); self.assertEqual(d["session_id"], "mock-session-1")
        self.assertIn("翻譯中", d["status"])
        self.assertEqual(captured["cfg"]["target_lang"], "ja")
        self.assertEqual(captured["cfg"]["source_lang"], "en")
        # 全域設定檔不被工作階段語言污染（仍為 setUp 的 ko）
        code, body, _ = self.req("/api/status", headers=AUTH)
        self.assertEqual(json.loads(body)["config"]["target_lang"], "ko")

    def test_start_invalid_url_and_missing_provider_400(self):
        code, body, _ = self.req("/api/extension/stream/start",
                                 {"url": "not-a-url", "target_lang": "zh-TW"}, AUTH)
        self.assertEqual(code, 400); self.assertIn("連結格式不正確", body)
        # 真 provider_readiness：供應商未設定要明示缺什麼
        self.req("/api/settings", {"stt_provider": "none", "translate_provider": "none"})
        code, body, _ = self.req("/api/extension/stream/start",
                                 {"url": "https://www.youtube.com/watch?v=abc123XYZ09",
                                  "target_lang": "zh-TW"}, AUTH)
        d = json.loads(body)
        self.assertEqual(code, 400); self.assertIn("還缺", body)
        self.assertTrue(any("STT" in m for m in d["missing"]))
        self.assertTrue(any("翻譯" in m for m in d["missing"]))
        self.assertFalse(app.PIPE.running)

    def test_start_conflict_409(self):
        app.provider_readiness = lambda cfg: []
        app.PIPE.running = True
        app.PIPE.session = "existing-session"
        app.PIPE.status = "翻譯中"
        code, body, _ = self.req("/api/extension/stream/start",
                                 {"url": "https://www.youtube.com/watch?v=abc123XYZ09",
                                  "target_lang": "zh-TW"}, AUTH)
        d = json.loads(body)
        self.assertEqual(code, 409); self.assertIn("進行中", body)
        self.assertEqual(d["session_id"], "existing-session")

    def inject_cues(self):
        app.PIPE.session = "sess-1"
        app.PIPE.running = True
        app.PIPE.status = "翻譯中"
        app.PIPE.cues = [
            {"index": 0, "start": 0, "end": 4, "source": "hello",
             "translated": "你好", "lang": "en", "latency": 5.1},
            {"start": 4, "end": 8, "source": "world",  # 無 index：應以位置補
             "translated": "世界", "lang": "en", "latency": 5.2},
            {"index": 2, "start": 8, "end": 12, "source": "again",
             "translated": "再來", "lang": "en", "latency": 5.3},
        ]

    def test_subtitles_since_pagination_and_read_after_stop(self):
        self.inject_cues()
        code, body, headers = self.req(
            "/api/extension/stream/subtitles?session_id=sess-1&since=0", None, AUTH)
        d = json.loads(body)
        self.assertEqual(code, 200); self.assertTrue(d["ok"]); self.assertTrue(d["running"])
        self.assertEqual(d["next"], 3); self.assertEqual(d["error"], "")
        self.assertEqual([l["index"] for l in d["lines"]], [0, 1, 2])
        self.assertEqual(d["lines"][1]["translated"], "世界")
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "moz-extension://test-id")

        code, body, _ = self.req(
            "/api/extension/stream/subtitles?session_id=sess-1&since=2", None, AUTH)
        d = json.loads(body)
        self.assertEqual([l["index"] for l in d["lines"]], [2]); self.assertEqual(d["next"], 3)

        code, body, _ = self.req(
            "/api/extension/stream/subtitles?session_id=sess-1&since=3", None, AUTH)
        d = json.loads(body)
        self.assertEqual(d["lines"], []); self.assertEqual(d["next"], 3)

        code, body, _ = self.req(
            "/api/extension/stream/subtitles?session_id=wrong&since=0", None, AUTH)
        self.assertEqual(code, 404); self.assertIn("找不到這個工作階段", body)

        # stop 後仍可讀完剩餘字幕
        code, body, _ = self.req("/api/extension/stream/stop",
                                 {"session_id": "sess-1"}, AUTH)
        d = json.loads(body)
        self.assertEqual(code, 200); self.assertTrue(d["ok"]); self.assertEqual(d["status"], "已停止")
        code, body, _ = self.req(
            "/api/extension/stream/subtitles?session_id=sess-1&since=1", None, AUTH)
        d = json.loads(body)
        self.assertEqual(code, 200); self.assertFalse(d["running"])
        self.assertEqual([l["index"] for l in d["lines"]], [1, 2])

    def test_stop_mismatch_404_and_missing_400(self):
        self.inject_cues()
        code, body, _ = self.req("/api/extension/stream/stop",
                                 {"session_id": "wrong"}, AUTH)
        self.assertEqual(code, 404)
        code, body, _ = self.req("/api/extension/stream/stop", {}, AUTH)
        self.assertEqual(code, 400)
        self.assertTrue(app.PIPE.running)  # 錯誤的 stop 不得停掉進行中的工作階段

    def test_error_status_visible_via_subtitles(self):
        app.PIPE.session = "sess-err"
        app.PIPE.running = False
        app.PIPE.error = "取不到公開音訊串流（可能是會員限定、DRM 或平台限制）"
        app.PIPE.status = "錯誤：" + app.PIPE.error
        app.PIPE.cues = [{"index": 0, "start": 0, "end": 4, "source": "hi",
                          "translated": "嗨", "lang": "en", "latency": 5.0}]
        code, body, _ = self.req(
            "/api/extension/stream/subtitles?session_id=sess-err&since=0", None, AUTH)
        d = json.loads(body)
        self.assertEqual(code, 200); self.assertFalse(d["running"])
        self.assertIn("取不到公開音訊串流", d["error"])
        self.assertIn("錯誤", d["status"]); self.assertEqual(len(d["lines"]), 1)

    def test_token_required_localhost_not_exempt(self):
        # server 為 --lan 模式、client 是 127.0.0.1：三端點仍須 token
        for path, body in [("/api/extension/stream/start",
                            {"url": "https://www.youtube.com/watch?v=abc123XYZ09"}),
                           ("/api/extension/stream/stop", {"session_id": "x"})]:
            code, resp, _ = self.req(path, body)
            self.assertEqual(code, 401, path); self.assertIn("token", resp)
        code, resp, _ = self.req("/api/extension/stream/subtitles?session_id=x&since=0")
        self.assertEqual(code, 401); self.assertIn("token", resp)
        code, resp, _ = self.req("/api/extension/stream/start",
                                 {"url": "https://www.youtube.com/watch?v=abc123XYZ09"},
                                 {"X-Lan-Token": "wrong"})
        self.assertEqual(code, 401)

    def test_cors_preflight(self):
        for path in ["/api/extension/stream/start",
                     "/api/extension/stream/subtitles",
                     "/api/extension/stream/stop"]:
            code, body, headers = self.req(path, None, method="OPTIONS")
            self.assertEqual(code, 204, path)
            self.assertEqual(headers.get("Access-Control-Allow-Origin"),
                             "moz-extension://test-id")
            self.assertIn("X-Lan-Token", headers.get("Access-Control-Allow-Headers", ""))
            self.assertIn("GET", headers.get("Access-Control-Allow-Methods", ""))
            self.assertIn("POST", headers.get("Access-Control-Allow-Methods", ""))

    def test_non_lan_no_token_needed(self):
        server = app.make_server("127.0.0.1", 0)  # 非 lan：免 token
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            app.provider_readiness = lambda cfg: []
            self.mock_start()
            code, body, _ = self.req("/api/extension/stream/start",
                                     {"url": "https://www.youtube.com/watch?v=abc123XYZ09",
                                      "target_lang": "zh-TW"}, port=port)
            self.assertEqual(code, 200)
            self.assertEqual(json.loads(body)["session_id"], "mock-session-1")
        finally:
            server.shutdown(); server.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
