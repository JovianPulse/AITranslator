import json, os, sys, tempfile, threading, unittest, urllib.error, urllib.request
from pathlib import Path

os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-space-test-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

TOKEN = "test-token-123"
SPACE_ORIGIN = "https://muse.example"


class TestSpacePolling(unittest.TestCase):
    """空間版瀏覽器輪詢本地串流：https Origin + X-Lan-Token。"""
    @classmethod
    def setUpClass(cls):
        cls.server = app.make_server("127.0.0.1", 0, lan=True, token=TOKEN)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        app.PIPE.running = True
        app.PIPE.session = "sess1"
        app.PIPE.status = "翻譯中"
        app.PIPE.error = ""
        app.PIPE.cues = [
            {"index": 0, "start": 0, "end": 4, "source": "hello",
             "translated": "你好", "lang": "en", "latency": 5.2},
            {"index": 1, "start": 4, "end": 8, "source": "world",
             "translated": "世界", "lang": "en", "latency": 4.8},
        ]
        cfg = app.load_config(); cfg["space_stream_enabled"] = True
        app.save_config(cfg)

    def req(self, path, headers=None, method=None, body=None):
        h = {"Origin": SPACE_ORIGIN, "Content-Type": "application/json"}
        h.update(headers or {})
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}",
                                   data=data, headers=h, method=method)
        try:
            with urllib.request.urlopen(r, timeout=10) as resp:
                return resp.status, resp.read().decode(), resp.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode(), e.headers

    def test_poll_without_session_id(self):
        code, body, hdrs = self.req("/api/extension/stream/subtitles?since=1",
                                    {"X-Lan-Token": TOKEN})
        self.assertEqual(code, 200)
        d = json.loads(body)
        self.assertTrue(d["ok"]); self.assertEqual(d["next"], 2)
        self.assertEqual(len(d["lines"]), 1)
        self.assertEqual(d["lines"][0]["translated"], "世界")
        self.assertEqual(d["lines"][0]["latency_ms"], 4800)
        self.assertIn("diagnostics", d)
        self.assertEqual(hdrs.get("Access-Control-Allow-Origin"), SPACE_ORIGIN)
        self.assertEqual(hdrs.get("Access-Control-Allow-Private-Network"), "true")

    def test_preflight(self):
        code, _, hdrs = self.req("/api/extension/stream/subtitles", method="OPTIONS")
        self.assertEqual(code, 204)
        self.assertEqual(hdrs.get("Access-Control-Allow-Origin"), SPACE_ORIGIN)

    def test_no_token_401_with_cors(self):
        code, body, hdrs = self.req("/api/extension/stream/subtitles?since=0")
        self.assertEqual(code, 401)
        self.assertEqual(hdrs.get("Access-Control-Allow-Origin"), SPACE_ORIGIN)

    def test_reset_hint(self):
        code, body, _ = self.req("/api/extension/stream/subtitles?since=99",
                                 {"X-Lan-Token": TOKEN})
        d = json.loads(body)
        self.assertEqual(code, 200); self.assertTrue(d["reset"])
        self.assertEqual(d["lines"], []); self.assertEqual(d["next"], 2)

    def test_toggle_off_403(self):
        cfg = app.load_config(); cfg["space_stream_enabled"] = False
        app.save_config(cfg)
        code, body, _ = self.req("/api/extension/stream/subtitles?since=0",
                                 {"X-Lan-Token": TOKEN})
        self.assertEqual(code, 403)
        self.assertIn("關閉", json.loads(body)["error"])

    def test_wrong_session_404(self):
        code, _, _ = self.req("/api/extension/stream/subtitles?since=0&session_id=nope",
                              {"X-Lan-Token": TOKEN})
        self.assertEqual(code, 404)


if __name__ == "__main__":
    unittest.main()
