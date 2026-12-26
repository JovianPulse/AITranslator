"""v1.6.15：全螢幕有感＋嵌入同頁 AI 語音翻譯（麥克風聽喇叭）。
fixture 不連網。"""
import os, sys, tempfile, unittest
from pathlib import Path
os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v1615-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

class TestV1615(unittest.TestCase):
    def test_version_changelog(self):
        self.assertEqual(app.VERSION, "1.6.21")
        self.assertEqual(app.CHANGELOG[0]["version"], "1.6.21")
        j = " ".join(next(c for c in app.CHANGELOG if c["version"] == "1.6.15")["items"])  # v1.6.15 內容
        for k in ("全螢幕（字幕＋聊天）", "頁內放大", "同頁麥克風",
                  "不要戴耳機", "WASAPI", "不假裝", "iframe"):
            self.assertIn(k, j)
    def test_embed_mic_offer_modes(self):
        for plat in ("youtube", "twitch", "bilibili", "hls"):
            o = app.embed_mic_offer(plat, True)
            self.assertTrue(o["available"], plat)
            self.assertEqual(o["mode"], "same_page")
            self.assertIn("同一畫面", o["steps"][1])
            self.assertIn("不要戴耳機", o["note"])
        o = app.embed_mic_offer("bilibili", False,
                                {"level": "blocked", "category": "no_reprint"})
        self.assertEqual(o["mode"], "official")  # 禁止轉載維持官方開啟
        self.assertFalse(app.embed_mic_offer("bilibili", False,
                         {"level": "blocked", "category": "not_found"})["available"])
        self.assertFalse(app.embed_mic_offer("youtube", False)["available"])
        self.assertFalse(app.embed_mic_offer("other", True)["available"])
    def test_engine_labels_missing_and_download(self):
        lab = app.mic_engine_labels({"stt_provider": "none",
                                     "translate_provider": "none"})
        self.assertFalse(lab["stt_configured"])
        self.assertTrue(any("①" in m for m in lab["missing"]))
        self.assertTrue(any("不需下載" in m for m in lab["missing"]))
        lab2 = app.mic_engine_labels(
            {"stt_provider": "faster-whisper", "stt_model": "small",
             "translate_provider": "ollama", "translate_model": "qwen",
             "translate_endpoint": "http://127.0.0.1:11434/v1"})
        self.assertIn("faster-whisper", lab2["stt_engine"])
        self.assertIn("語音辨識模型", lab2["stt_download_label"])
        self.assertEqual(lab2["missing"], [])
    def test_fullscreen_felt_ui(self):
        h = app.HTML
        for k in ("⛶ 全螢幕（字幕＋聊天）", "頁內放大（含字幕）",
                  'id="fsStatus"', "togglePageZoom", "fsSetStatus",
                  "用我們的全螢幕／放大才有字幕",
                  "bottom:5%;z-index:5", "橫向（把視窗拉寬"):
            self.assertIn(k, h)
        # 全螢幕鈕在播放器控制列（stickybar 內、緊鄰開始翻譯）
        bar = h[h.index('class="row stickybar"'):h.index('id="fsZoomBtn"')]
        self.assertIn('id="startBtn"', bar); self.assertIn('id="fsToggleBtn"', bar)
        # iframe 仍不給全螢幕權限（取捨不變、介面講清）
        self.assertIn('allow="autoplay;encrypted-media"', h)
    def test_same_page_mic_ui(self):
        h = app.HTML
        for k in ("AI 語音翻譯（同頁麥克風字幕", "開始 AI 語音翻譯（麥克風聽喇叭）",
                  "micMode", "embedPlayable", "renderMicSubPanel(null)",
                  "showCue({translated:c.translated_display",
                  "開始翻譯失敗", "scrollToMicSub()",
                  "stt_download_label", "translate_download_label"):
            self.assertIn(k, h)
        # 官方模式保留
        self.assertIn("官方開啟＋麥克風字幕（嵌入播不了的替代路）", h)
        self.assertIn('id="micOfficialBtn"', h)
    def test_plan_mentions_same_page(self):
        rec = app.recommend_subtitle_source(
            "https://www.youtube.com/watch?v=x",
            {"stt_provider": "none", "translate_provider": "none"},
            official_probe={"available": False, "tracks": [],
                            "reason": "無官方字幕軌。"})
        self.assertEqual(rec["recommended"]["kind"], "choose")
        self.assertIn("同頁麥克風字幕", rec["recommended"]["next_step"])
        self.assertEqual(len(rec["options"]), 3)
if __name__ == "__main__":
    unittest.main()
