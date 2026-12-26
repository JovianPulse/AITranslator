"""v1.6.12：全螢幕防卡住（空間版同型問題查證）。fixture 不連網。

查證結論：
- iframe 不給 fullscreen/allowfullscreen 是 v1.6.10 刻意設計（播放器內全螢幕
  會把字幕/聊天疊加留在跨來源 iframe 外）；我方全螢幕對本頁 playerWrap
  呼叫，不需要 iframe 權限，補上反而讓疊加消失——維持不補。
- 同型問題在舊按鈕：裸 await requestFullscreen/exitFullscreen 無逾時、
  無防連按、無進入驗證、拒絕只留字、全螢幕內無退出按鈕、疊加不還原。
本版：2.5 秒逾時、防連按、進入/退出驗證、webkit/moz 前綴、拒絕/逾時
降級頁內放大（不重載 iframe、字幕/聊天保留、明示非系統全螢幕、可退出）。
JS 狀態機另以 Node DOM stub 實跑（拒絕/逾時/連按/webkit/退出失敗/
遲到接管/反覆進出）於建置驗證，不進 CI（CI 無 Node 保證）。
"""
import os, sys, tempfile, unittest
from pathlib import Path
os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v1612-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

class TestV1612(unittest.TestCase):
    def test_version_changelog(self):
        self.assertEqual(app.VERSION, "1.6.21")
        self.assertEqual(next(c for c in app.CHANGELOG if c["version"] == "1.6.12")["version"], "1.6.12")
        joined = " ".join(next(c for c in app.CHANGELOG if c["version"] == "1.6.12")["items"])
        for k in ("全螢幕", "逾時", "防連按", "頁內放大", "不是系統全螢幕",
                  "不給 fullscreen", "webkit"):
            self.assertIn(k, joined)
    def test_iframe_fullscreen_intentionally_not_granted(self):
        # 三平台 iframe 維持不給 fullscreen：我方全螢幕不靠它，給了疊加消失
        self.assertNotIn("allowfullscreen", app.HTML.split("已停用播放器內全螢幕")[0]
                         .split("togglePlayerFullscreen")[0].replace(
                             "不給 fullscreen/allowfullscreen", ""))
        self.assertIn('allow="autoplay;encrypted-media"', app.HTML)
        self.assertIn('controlslist="nofullscreen"', app.HTML)
        self.assertIn("已停用播放器內全螢幕", app.HTML)
    def test_fullscreen_robustness(self):
        h = app.HTML
        for k in ("FS_TIMEOUT_MS=2500", "fsWithTimeout", "fsWaitFor",
                  "if(fsBusy)return", "webkitRequestFullscreen",
                  "mozRequestFullScreen", "webkitExitFullscreen",
                  "mozCancelFullScreen", "webkitfullscreenchange",
                  "mozfullscreenchange", "fsElement()===wrap",
                  "fsRestoreOverlay", "fsPrevOverlay"):
            self.assertIn(k, h)
        # 不再裸 await（舊卡死路徑）
        self.assertNotIn("await wrap.requestFullscreen()", h)
        self.assertNotIn("await document.exitFullscreen()", h)
    def test_page_zoom_degrade(self):
        h = app.HTML
        for k in ("page-zoom", "fsEnterZoom", "fsExitZoom", "fsZoomNote",
                  "這不是系統全螢幕", "播放不中斷", "退出放大",
                  "e.key==='Escape'", "fs-zoom-lock", "100dvh"):
            self.assertIn(k, h)
        # 降級只加 CSS class，不重載/移動 iframe（播放不中斷）
        seg = h[h.index("function fsEnterZoom"):h.index("async function togglePlayerFullscreen")]
        self.assertNotIn("innerHTML", seg)
        self.assertNotIn("appendChild", seg)
    def test_exit_button_inside_wrap(self):
        h = app.HTML
        wrap = h[h.index('id="playerWrap"'):h.index('id="chatCard"')]
        self.assertIn('id="fsExitBtn"', wrap)       # 全螢幕內可按退出
        self.assertIn('id="fsZoomNote"', wrap)
        self.assertIn('id="subtitleToggleBtn"', wrap)
        self.assertIn('id="chatOverlay"', wrap)     # 字幕/聊天同框保留
        self.assertIn('id="subtitle"', wrap)
        self.assertIn('id="fsToggleBtn"', h)
        self.assertIn("#playerWrap.fs-on #fsDock{display:flex}", h)  # v1.6.18 右側中段控制列
        self.assertIn(":-webkit-full-screen", h)
        self.assertIn(":-moz-full-screen", h)

if __name__ == "__main__":
    unittest.main()
