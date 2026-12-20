import base64, io, json, os, struct, sys, tempfile, threading, unittest, urllib.request, wave
from pathlib import Path

os.environ["AILT_DATA_DIR"] = tempfile.mkdtemp(prefix="ailt-test-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

YT_HTML = """<html><script>var ytInitialData = {"contents":[
 {"videoRenderer":{"videoId":"abc123XYZ09","title":{"runs":[{"text":"lofi radio"}]},
  "ownerText":{"runs":[{"text":"Lofi Girl"}]},"badges":[{"metadataBadgeRenderer":{"label":"LIVE"}}],
  "viewCountText":{"runs":[{"text":"1.2K watching"}]},
  "thumbnail":{"thumbnails":[{"url":"https://i.ytimg.com/x.jpg"}]}}},
 {"videoRenderer":{"videoId":"def456XYZ09","title":{"runs":[{"text":"old video"}]},
  "ownerText":{"runs":[{"text":"Someone"}]},"badges":[]}}
]};</script></html>"""

def make_wav(amplitude=0.5, seconds=1.0, rate=16000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        frames = b"".join(struct.pack("<h", int(32767 * amplitude)) for _ in range(int(rate * seconds)))
        w.writeframes(frames)
    return buf.getvalue()

class TestParsing(unittest.TestCase):
    def test_youtube_search_parse_live(self):
        r = app.parse_youtube_html(YT_HTML)
        self.assertEqual(len(r), 2)
        self.assertTrue(r[0]["live"]); self.assertEqual(r[0]["title"], "lofi radio")
        self.assertEqual(r[0]["channel"], "Lofi Girl"); self.assertFalse(r[1]["live"])
    def test_twitch_parse_no_fake(self):
        self.assertEqual(app.parse_twitch_html("<html>empty shell</html>"), [])
        r = app.parse_twitch_html('<a href="/shroud">shroud live now</a>')
        self.assertEqual(r[0]["channel"], "shroud")
    def test_embed(self):
        self.assertIn("abc123XYZ09", app.embed_url("https://www.youtube.com/watch?v=abc123XYZ09"))
        self.assertIn("channel=shroud", app.embed_url("https://www.twitch.tv/shroud", "localhost"))
        self.assertEqual(app.detect_platform("https://x.example/live.m3u8"), "hls")
    def test_srt_roundtrip(self):
        cues = app.parse_srt("1\n00:00:01,000 --> 00:00:03,500\nHello\n\n2\n00:00:04,000 --> 00:00:05,000\nWorld\n")
        self.assertEqual(len(cues), 2); self.assertEqual(cues[0]["end"], 3.5)
        cues[0]["translated"] = "你好"
        srt = app.format_srt(cues); self.assertIn("你好", srt); self.assertIn("00:00:01,000", srt)
        vtt = app.format_vtt(cues); self.assertTrue(vtt.startswith("WEBVTT")); self.assertIn("00:00:01.000", vtt)

class TestAudioAndConfig(unittest.TestCase):
    def test_vad(self):
        self.assertTrue(app.should_transcribe(make_wav(0.5)))
        self.assertFalse(app.should_transcribe(make_wav(0.0)))
    def test_chunk_plan(self):
        plan = app.chunk_plan(12, chunk=5, overlap=0.5)
        self.assertEqual(plan[0], (0.0, 5.0)); self.assertEqual(plan[-1][1], 12)
        self.assertTrue(all(plan[i][1] > plan[i + 1][0] for i in range(len(plan) - 1)))
    def test_mask_and_export(self):
        cfg = dict(app.DEFAULTS, stt_key="sk-secret1234", youtube_key="AIzaXYZ9999")
        masked = app.mask_config(cfg)
        self.assertNotIn("secret", masked["stt_key"]); self.assertTrue(masked["stt_key"].endswith("1234"))
        exported = app.export_config(cfg)
        self.assertNotIn("stt_key", exported); self.assertNotIn("youtube_key", exported)
    def test_merge_keeps_key_on_mask(self):
        old = dict(app.DEFAULTS, stt_key="real-key-7777")
        merged = app.merge_config(old, {"stt_key": "••••7777", "target_lang": "ja"})
        self.assertEqual(merged["stt_key"], "real-key-7777"); self.assertEqual(merged["target_lang"], "ja")

class TestServer(unittest.TestCase):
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
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data,
                                   headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(r, timeout=10) as resp:
                return resp.status, resp.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()
    def test_home_and_status(self):
        code, body = self.req("/"); self.assertEqual(code, 200); self.assertIn("搜尋直播", body)
        code, body = self.req("/api/status"); d = json.loads(body)
        self.assertEqual(code, 200); self.assertIn("missing", d)
    def test_settings_masked_via_api(self):
        self.req("/api/settings", {"stt_key": "sk-topsecret4242", "target_lang": "ko"})
        code, body = self.req("/api/status")
        self.assertNotIn("topsecret", body); self.assertIn("4242", body)
        code, body = self.req("/api/settings/export")
        self.assertNotIn("stt_key", body)
    def test_embed_and_parse_api(self):
        code, body = self.req("/api/embed", {"url": "https://youtu.be/abc123XYZ09"})
        self.assertIn("abc123XYZ09", body)
        code, body = self.req("/api/subtitles/parse", {"text": "1\n00:00:00,000 --> 00:00:01,000\nHi\n"})
        self.assertEqual(len(json.loads(body)["cues"]), 1)
    def test_start_without_provider_honest_error(self):
        self.req("/api/settings", {"stt_provider": "none", "translate_provider": "none"})
        code, body = self.req("/api/session/start", {"url": "https://www.youtube.com/watch?v=abc123XYZ09"})
        self.assertEqual(code, 400); self.assertIn("還缺", body)
    def test_components(self):
        code, body = self.req("/api/components")
        d = json.loads(body); self.assertIn("yt_dlp", d); self.assertIn("browser", d)

class TestExtensionEndpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = app.make_server("127.0.0.1", 0, lan=True, token="test-token-123")
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.orig_translate, cls.orig_stt = app.translate_text, app.stt_transcribe
    @classmethod
    def tearDownClass(cls):
        app.translate_text, app.stt_transcribe = cls.orig_translate, cls.orig_stt
        cls.server.shutdown()
    def req(self, path, body=None, headers=None, method=None):
        data = json.dumps(body).encode() if body is not None else None
        h = {"Content-Type": "application/json", "Origin": "moz-extension://test-id"}
        h.update(headers or {})
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, headers=h, method=method)
        try:
            with urllib.request.urlopen(r, timeout=10) as resp:
                return resp.status, resp.read().decode(), resp.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode(), e.headers
    def set_providers(self, stt="openai", translate="openai"):
        # 本機 UI 設定走 localhost 放行
        self.req("/api/settings", {"stt_provider": stt, "translate_provider": translate})
    def test_token_required_and_cors(self):
        code, body, headers = self.req("/api/extension/translate", {"text": "hello"})
        self.assertEqual(code, 401); self.assertIn("token", body)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "moz-extension://test-id")
        code, body, headers = self.req("/api/extension/translate", None, method="OPTIONS")
        self.assertEqual(code, 204)
        self.assertIn("X-Lan-Token", headers.get("Access-Control-Allow-Headers", ""))
        code, body, _ = self.req("/api/extension/translate", {"text": "hello"},
                                 {"X-Lan-Token": "wrong"})
        self.assertEqual(code, 401)
    def test_translate_mock_and_missing_provider(self):
        self.set_providers(translate="none")
        code, body, _ = self.req("/api/extension/translate",
                                 {"text": "hello", "target_lang": "zh-TW"},
                                 {"X-Lan-Token": "test-token-123"})
        self.assertEqual(code, 400); self.assertIn("尚未設定翻譯供應商", body)
        self.set_providers()
        app.translate_text = lambda text, cfg: "你好（" + cfg["target_lang"] + "）"
        try:
            code, body, _ = self.req("/api/extension/translate",
                                     {"text": "hello", "target_lang": "zh-TW", "source_lang": "en"},
                                     {"X-Lan-Token": "test-token-123"})
        finally:
            app.translate_text = self.orig_translate
        d = json.loads(body)
        self.assertEqual(code, 200); self.assertEqual(d["translated"], "你好（zh-TW）")
    def test_transcribe_mock(self):
        self.set_providers()
        app.stt_transcribe = lambda path, cfg: ("hello world", "en")
        app.translate_text = lambda text, cfg: "你好世界"
        try:
            code, body, _ = self.req("/api/extension/transcribe",
                {"audio_base64": base64.b64encode(make_wav()).decode(), "mime": "audio/wav",
                 "target_lang": "zh-TW", "source_lang": "auto"},
                {"X-Lan-Token": "test-token-123"})
        finally:
            app.stt_transcribe, app.translate_text = self.orig_stt, self.orig_translate
        d = json.loads(body)
        self.assertEqual(code, 200); self.assertEqual(d["text"], "hello world")
        self.assertEqual(d["translated"], "你好世界"); self.assertEqual(d["language"], "en")
        code, body, _ = self.req("/api/extension/transcribe",
                                 {"audio_base64": "!!!not-base64!!!"},
                                 {"X-Lan-Token": "test-token-123"})
        self.assertEqual(code, 400)

if __name__ == "__main__":
    unittest.main(verbosity=2)
