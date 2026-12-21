"""v1.6.13：Bilibili 嵌入播放器被覆寫 bug 修正＋搜尋轉載標示。fixture 不連網。

根因（Node DOM stub 實跑舊版 loadPlayer 證實）：Bilibili 分支把官方嵌入
iframe（或禁止轉載白話說明）放進播放器區後，後段平台 if/else 對
Bilibili 也落入最後 else，覆寫成「此平台無法嵌入播放」——可嵌入影片
看不到播放器、禁止轉載也看不到原因與替代路。
本版：Bilibili 分支完整處理不再被覆寫；搜尋結果分批查證 no_reprint
標示；view 失敗缺 aid/cid 時 pagelist 補 cid、仍缺明示參數不完整。
"""
import os, sys, tempfile, unittest
from pathlib import Path
os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v1613-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

class TestV1613(unittest.TestCase):
    def test_version_changelog(self):
        self.assertEqual(app.VERSION, "1.6.18")
        self.assertEqual(app.CHANGELOG[0]["version"], "1.6.18")
        joined = " ".join(next(c for c in app.CHANGELOG if c["version"]=="1.6.13")["items"])
        for k in ("覆寫", "禁止轉載 · 嵌入不能播", "可嵌入播放",
                  "pagelist", "嵌入參數不完整"):
            self.assertIn(k, joined)
    def test_loadplayer_bilibili_not_overwritten(self):
        h = app.HTML
        seg = h[h.index("async function loadPlayer"):
                h.index("async function loadPlan")]
        self.assertIn("renderBiliBar(null);renderMicSubPanel(null);", seg)
        self.assertIn('id="biliPlayerFrame"', seg)
        self.assertIn("在 Bilibili 開啟", seg)
        self.assertNotIn("else renderBiliBar(null);\n if(d.platform!=='bilibili'",
                         seg)
    def test_search_rights_badge(self):
        h = app.HTML
        for k in ("markBiliRights", "/api/bilibili/rights",
                  "禁止轉載 · 嵌入不能播", "可嵌入播放",
                  "轉載狀態未知（點開查證）", "轉載狀態查證中"):
            self.assertIn(k, h)
    def test_rights_batch_fixture(self):
        orig = app._bili_json
        def fake(url, timeout=20):
            if "BV19AngzXEaF" in url:
                return {"code": 0, "data": {"rights": {"no_reprint": 1}}}
            if "BV1bbUNzBEBQ" in url:
                return {"code": 0, "data": {"rights": {"no_reprint": 0}}}
            raise app.BilibiliError("Bilibili 回 412", "risk", code=-412)
        app._bili_json = fake
        try:
            out = app.bilibili_rights_batch(
                ["BV19AngzXEaF", "BV1bbUNzBEBQ", "BV0000000000", "bad"])
        finally:
            app._bili_json = orig
        self.assertTrue(out["BV19AngzXEaF"]["no_reprint"])
        self.assertFalse(out["BV1bbUNzBEBQ"]["no_reprint"])
        self.assertIsNone(out["BV0000000000"]["no_reprint"])
        self.assertNotIn("bad", out)
    def test_embed_params_incomplete_warn(self):
        orig = app._bili_json
        def fake(url, timeout=20):
            if "pagelist" in url:
                return {"code": 0, "data": [
                    {"cid": 44466309579, "page": 1, "part": "x",
                     "duration": 10}]}
            raise app.BilibiliError("Bilibili 回 412", "risk", code=-412)
        app._bili_json = fake
        try:
            info = app.resolve_bilibili(
                "https://www.bilibili.com/video/BV1bbUNzBEBQ/")
        finally:
            app._bili_json = orig
        self.assertEqual(info["cid"], 44466309579)
        self.assertEqual(info["playback"]["category"],
                         "embed_params_incomplete")
        self.assertIn("cid=44466309579", info["embed"])
    def test_no_reprint_blocked_unchanged(self):
        pb = app.bilibili_playback_status(
            kind="video", code=0, rights={"no_reprint": 1})
        self.assertEqual(pb["level"], "blocked")
        self.assertFalse(pb["can_embed"])
        self.assertFalse(pb["can_start_subtitles"])

if __name__ == "__main__":
    unittest.main()
