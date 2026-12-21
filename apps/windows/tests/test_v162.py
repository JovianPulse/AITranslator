"""v1.6.2 同步 Android v1.6.14：字幕開關／頁面順序／依裝置閱讀。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import app  # noqa: E402


class TestV162VersionSettings(unittest.TestCase):
    def test_version_and_defaults(self):
        self.assertEqual(app.VERSION, "1.6.18")
        self.assertEqual(app.CHANGELOG[0]["version"], "1.6.18")
        self.assertTrue(app.DEFAULTS["subtitle_visible"])
        self.assertTrue(app.DEFAULTS["search_collapsed"])

    def test_subtitle_visible_persist_roundtrip(self):
        cfg = app.merge_config(app.normalize_config({}),
                               {"subtitle_visible": False})
        self.assertFalse(cfg["subtitle_visible"])
        # 舊設定缺欄位 -> 預設顯示；非 False 值不誤判隱藏
        self.assertTrue(app.normalize_config({})["subtitle_visible"])
        self.assertTrue(app.normalize_config(
            {"subtitle_visible": "x"})["subtitle_visible"])
        # 匯出含偏好、不含金鑰
        out = app.export_config(cfg)
        self.assertFalse(out["subtitle_visible"])
        for k in app.SECRET_KEYS:
            self.assertNotIn(k, out)

    def test_search_collapsed_default(self):
        self.assertTrue(app.normalize_config({})["search_collapsed"])
        self.assertFalse(app.normalize_config(
            {"search_collapsed": False})["search_collapsed"])


class TestV162HtmlOrder(unittest.TestCase):
    def setUp(self):
        self.h = app.HTML

    def test_entry_order_unchanged(self):
        idx = [self.h.index(m) for m in
               ("1. 影片即時翻譯", "2. 對話翻譯", "3. 語音翻譯",
                "4. 畫面 / 截圖 / 文字翻譯")]
        self.assertEqual(idx, sorted(idx))

    def test_watch_order(self):
        # 連結 -> 播放器 -> 字幕開關/開始翻譯 -> 聊天 -> 搜尋 -> 字幕設定
        markers = ['id="url"', 'id="playerWrap"', 'id="subtitleToggleBtn"',
                   'id="startBtn"', 'id="chatCard"', 'id="searchCard"',
                   "進階：字幕顯示", "逐字稿與匯出"]
        idx = [self.h.index(m) for m in markers]
        self.assertEqual(idx, sorted(idx), markers)

    def test_subtitle_toggle_three_places_synced(self):
        for marker in ('id="subtitleToggleBtn"', 'id="subtitleToggleBtn2"',
                       'id="subtitleVisibleSel"', "字幕：開",
                       "toggleSubtitleVisible", "applySubtitleVisible",
                       "subtitle_visible", "聊天不受影響",
                       "#playerWrap.sub-off #subtitle{display:none}"):
            self.assertIn(marker, self.h, marker)
        # 開關在 playerWrap 內（本頁全螢幕可切）；iframe 全螢幕邊界明講
        wrap = self.h.index('id="playerWrap"')
        btn = self.h.index('id="subtitleToggleBtn"')
        self.assertLess(wrap, btn)
        self.assertIn("已停用播放器內全螢幕", self.h)  # v1.6.10

    def test_search_collapsed_and_auto_collapse(self):
        self.assertIn('id="paneSearch" class="hidden"', self.h)
        self.assertIn("collapseSearchAndShowStage", self.h)
        self.assertIn("search_collapsed", self.h)

    def test_device_reading_css(self):
        for marker in ("min-height:48px", "scroll-padding-bottom:45vh",
                       "@media(min-width:1100px)", "orientation:landscape",
                       "entrygrid"):
            self.assertIn(marker, self.h, marker)


if __name__ == "__main__":
    unittest.main()
