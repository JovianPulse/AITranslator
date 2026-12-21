"""v1.6.10：全螢幕整合/Bilibili 登入提示明示/延遲診斷誠實化。fixture 不連網。"""
import os, sys, tempfile, unittest
from pathlib import Path
os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v1610-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

class TestV1610(unittest.TestCase):
    def test_version_changelog(self):
        self.assertEqual(app.VERSION, "1.6.17")
        self.assertEqual(app.CHANGELOG[0]["version"], "1.6.17")
        joined = " ".join(next(c for c in app.CHANGELOG if c["version"]=="1.6.10")["items"])
        for k in ("全螢幕", "登入提示", "延遲"):
            self.assertIn(k, joined)
    def test_embed_iframes_no_allowfullscreen(self):
        # 播放器內全螢幕會把字幕/聊天疊加留在 iframe 外；改本頁全螢幕
        self.assertNotIn("allowfullscreen allow=", app.HTML)
        self.assertIn('controlslist="nofullscreen"', app.HTML)
        self.assertIn("已停用播放器內全螢幕", app.HTML)
        self.assertIn("togglePlayerFullscreen", app.HTML)
    def test_bili_login_prompt_note(self):
        self.assertIn("登入提示", app.BILI_LOGIN_NOTE)
        self.assertIn("關閉提示繼續匿名播放", app.BILI_LOGIN_NOTE)
        self.assertIn("不讀瀏覽器 Cookie", app.BILI_LOGIN_NOTE)
        self.assertIn("QR 掃碼", app.BILI_LOGIN_NOTE)
    def test_diag_latency_honest(self):
        d = app.Diagnostics()
        d.update(last_latency_s=3.2, capture_latency_ms=2000,
                 stt_latency_ms=800, translate_latency_ms=400)
        s = d.snapshot()["summary"]
        self.assertIn("延遲估算上限約 3.2 秒", s)
        self.assertIn("切塊 2000ms", s)
        self.assertIn("顯示延遲未量測", s)
        self.assertNotIn("顯示 0ms", s)

if __name__ == "__main__":
    unittest.main()
