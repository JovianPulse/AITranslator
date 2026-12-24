"""v1.6.18：疊加按鈕不壓播放器四角＋聊天可捲動不強制跳底＋播放設定面板。
fixture 只查 HTML/CSS/JS 標記與版號，不連網、不宣稱真機手感。"""
import os, sys, tempfile, unittest
from pathlib import Path
os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v1618-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402


class TestVersion(unittest.TestCase):
    def test_version_changelog(self):
        self.assertEqual(app.VERSION, "1.6.20")
        self.assertEqual(app.CHANGELOG[0]["version"], "1.6.20")
        j = " ".join(next(c for c in app.CHANGELOG if c["version"] == "1.6.18")["items"])
        for k in ("不再壓播放器四角", "可收合", "回到底部", "播放設定",
                  "自動畫質依即時網速降檔", "已被 YouTube 棄用",
                  "無法強制鎖定", "不假造"):
            self.assertIn(k, j)


class TestDockNotCorners(unittest.TestCase):
    def setUp(self):
        self.h = app.HTML

    def test_no_corner_positioned_buttons(self):
        # 舊版壓角落的定位必須消失（左上字幕鈕/右上退出鈕/上中翻面鈕）
        for bad in ("#subtitleToggleBtn{position:absolute;top:8px;left:8px",
                    "#fsExitBtn{position:absolute;top:8px;right:8px",
                    "#fsFlipBtn{position:absolute;top:8px;left:50%",
                    "#chatOverlay{position:absolute;top:8px;right:8px"):
            self.assertNotIn(bad, self.h, bad)

    def test_dock_right_middle_collapsible(self):
        for k in ('id="fsDock"', 'id="fsDockToggle"', "toggleFsDock()",
                  "right:8px;top:50%", "#playerWrap.fs-on #fsDock{display:flex}",
                  "#fsDock .dock-item{display:none}",
                  "#fsDock.expanded .dock-item{display:block}",
                  "scheduleFsDockCollapse", "aria-expanded"):
            self.assertIn(k, self.h, k)
        # dock 只在全螢幕/放大顯示；一般畫面字幕開關在播放器下方控制列
        dock = self.h.index('id="fsDock"')
        for bid in ('id="subtitleToggleBtn"', 'id="fsFlipBtn"',
                    'id="overlayDockBtn"', 'id="playbackDockBtn"',
                    'id="fsExitBtn"'):
            self.assertLess(dock, self.h.index(bid), bid)
        self.assertIn('id="subtitleToggleBtn2"', self.h)
        self.assertIn('id="playbackBtn"', self.h)

    def test_chat_overlay_left_middle_scrollable(self):
        for k in ("#chatOverlay{position:absolute;top:72px;left:8px;bottom:84px",
                  'id="chatOverlayList"', 'id="chatOverlayBack"',
                  "chatOverlayScrolled()", "chatOverlayBackToLatest()",
                  "#playerWrap.overlay-on #subtitle{left:37%;right:4%}"):
            self.assertIn(k, self.h, k)


class TestChatScroll(unittest.TestCase):
    def setUp(self):
        self.h = app.HTML

    def test_list_scroll_isolation_and_follow(self):
        for k in ("overscroll-behavior:contain", "touch-action:pan-y",
                  "chatListScrolled()", "chatBackToLatest()",
                  "回到底部（${chatPendingNew}則新訊息）"):
            self.assertIn(k, self.h, k)

    def test_overlay_follow_logic(self):
        for k in ("overlayFollow", "overlayPendingNew",
                  "回到底部（${overlayPendingNew}則新訊息）",
                  "slice(-100)"):
            self.assertIn(k, self.h, k)

    def test_replay_seek_does_not_force_bottom(self):
        seg = self.h[self.h.index("已跳到新的播放位置"):]
        seg = seg[:seg.index("chatEpoch=d.epoch")]
        self.assertNotIn("chatFollow=true", seg)
        self.assertIn("不強制跳底", seg)

    def test_render_all_preserves_scroll(self):
        seg = self.h[self.h.index("function renderAllChat"):]
        seg = seg[:seg.index("function chatListScrolled")]
        self.assertIn("keepTop", seg)


class TestPlaybackPanel(unittest.TestCase):
    def setUp(self):
        self.h = app.HTML

    def test_panel_contents(self):
        for k in ('id="playbackPanel"', 'id="playbackRate"',
                  'id="playbackVolume"', 'id="playbackMuteBtn"',
                  'id="playbackSubtitleBtn"', 'id="playbackCcNote"',
                  'id="playbackQualityNote"', 'id="playbackQualityNow"',
                  "togglePlaybackPanel()", "refreshPlaybackPanel()",
                  "setPlaybackRate", "setPlaybackVolume",
                  "togglePlaybackMute()", "openOfficialPage()",
                  "開啟官方頁面調畫質/CC"):
            self.assertIn(k, self.h, k)

    def test_capability_honesty(self):
        for k in ("沒有提供給本頁的速度/音量控制 API",
                  "不假裝能調", "ytPlayer.setPlaybackRate",
                  "playbackRate=rate", "cc_load_policy",
                  "自動畫質依即時網速降檔", "設定齒輪手動選較高畫質",
                  "嵌入播放器的畫質選項有限",
                  "程式指定/鎖定畫質的 API 已被 YouTube 棄用",
                  "無法強制鎖定高畫質", "開啟官方頁面/App",
                  "讀不到（嵌入播放器未回報），不假造數字",
                  "getPlaybackQuality", "videoWidth"):
            self.assertIn(k, self.h, k)

    def test_panel_centered_not_corners(self):
        self.assertIn("#playbackPanel{position:absolute;left:50%;top:50%",
                      self.h)
        self.assertIn("max-height:calc(100% - 150px)", self.h)


class TestDeclutter(unittest.TestCase):
    def setUp(self):
        self.h = app.HTML

    def test_collapsed_explanations(self):
        for k in ("<summary>說明：全螢幕／字幕開關／播放設定</summary>",
                  "<summary>聊天室翻譯說明（平台／狀態／邊界）</summary>",
                  "<summary>診斷（延遲分段",
                  "<summary>聊天統計與下一步</summary>",
                  "聊天狀態只留一行摘要",
                  "white-space:normal"):
            self.assertIn(k, self.h, k)
        # 功能入口仍在（不刪功能）：引擎一行摘要與主要控制
        for k in ('id="engineBar"', 'id="pipeStatus"', 'id="startBtn"',
                  'id="chatToggleBtn"', 'id="refineStatus"'):
            self.assertIn(k, self.h, k)

    def test_entry_order_unchanged(self):
        idx = [self.h.index(m) for m in
               ("1. 影片即時翻譯", "2. 對話翻譯", "3. 語音翻譯",
                "4. 畫面 / 截圖 / 文字翻譯")]
        self.assertEqual(idx, sorted(idx))

if __name__ == "__main__":
    unittest.main()
