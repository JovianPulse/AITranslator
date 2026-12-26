import json, os, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
from pathlib import Path
from unittest import mock

os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v161-test-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

CFG = {**app.DEFAULTS, "target_lang": "zh-TW"}


def yt_html(renderer=None, details=None, status="OK", reason=""):
    data = {"contents": {}}
    if renderer is not None:
        data = {"contents": {"x": {"liveChatRenderer": renderer}}}
    player = {"playabilityStatus": {"status": status, "reason": reason},
              "videoDetails": details or {}}
    return ("<html><script>var ytInitialData = " + json.dumps(data) + ";</script>"
            '<script>var cfg={"INNERTUBE_API_KEY":"KEY123",'
            '"INNERTUBE_CLIENT_VERSION":"2.20261220.00.00"};</script>'
            "<script>var ytInitialPlayerResponse = " + json.dumps(player) +
            ";var x=1;</script></html>")


def replay_action(offset, mid, text, author="@a", kind_renderer="liveChatTextMessageRenderer"):
    return {"replayChatItemAction": {"videoOffsetTimeMsec": str(offset), "actions": [
        {"addChatItemAction": {"item": {kind_renderer: {
            "id": mid, "authorName": {"simpleText": author},
            "message": {"runs": [{"text": text}]},
            "timestampUsec": "1797696368167681"}}}}]}}


class TestVersionSettings(unittest.TestCase):
    def test_version_and_defaults(self):
        self.assertEqual(app.VERSION, "1.6.21")
        self.assertEqual(app.CHANGELOG[0]["version"], "1.6.21")
        cfg = app.normalize_config({})
        self.assertEqual(cfg["chat_replay_mode"], "follow")
        self.assertEqual(cfg["chat_font_size"], 15)
        self.assertFalse(cfg["chat_overlay_enabled"])
        bad = app.normalize_config({"chat_replay_mode": "bogus", "chat_font_size": 99,
                                    "chat_overlay_opacity": 5, "chat_send_lang": "xx"})
        self.assertEqual(bad["chat_replay_mode"], "follow")
        self.assertEqual(bad["chat_font_size"], 24)
        self.assertEqual(bad["chat_overlay_opacity"], 1.0)
        self.assertEqual(bad["chat_send_lang"], "ja")


class TestThreeStates(unittest.TestCase):
    def test_live(self):
        boot = app.youtube_chat_bootstrap(yt_html(
            {"continuations": [{"reloadContinuationData": {"continuation": "C1"}}]},
            {"isLive": True, "isLiveContent": True}), "vid")
        self.assertEqual(boot["kind"], "live"); self.assertFalse(boot["is_replay"])

    def test_replay(self):
        boot = app.youtube_chat_bootstrap(yt_html(
            {"isReplay": True,
             "continuations": [{"liveChatReplayContinuationData": {"continuation": "R1"}}]},
            {"isLive": False, "isLiveContent": True, "lengthSeconds": "7200"}), "vid")
        self.assertEqual(boot["kind"], "replay"); self.assertTrue(boot["is_replay"])
        self.assertEqual(boot["continuation"], "R1")
        self.assertEqual(boot["length_seconds"], 7200)

    def test_none_general_video(self):
        boot = app.youtube_chat_bootstrap(yt_html(None, {"isLiveContent": False}), "vid")
        self.assertEqual(boot["kind"], "none")
        self.assertIn("一般影片", boot["none_reason"])

    def test_none_ended_archive_without_replay(self):
        boot = app.youtube_chat_bootstrap(yt_html(None, {"isLiveContent": True}), "vid")
        self.assertEqual(boot["kind"], "none")
        self.assertIn("沒有公開聊天重播", boot["none_reason"])

    def test_kind_labels(self):
        self.assertEqual(app.CHAT_KIND_LABELS["live"], "直播中聊天")
        self.assertIn("聊天重播", app.CHAT_KIND_LABELS["replay"])
        self.assertIn("沒有聊天室", app.CHAT_KIND_LABELS["none"])


class TestReplayParsing(unittest.TestCase):
    def test_replay_offsets_and_continuations(self):
        data = {"continuationContents": {"liveChatContinuation": {
            "continuations": [
                {"playerSeekContinuationData": {"continuation": "SEEK1"}},
                {"liveChatReplayContinuationData": {"continuation": "NEXT1", "timeoutMs": 0}}],
            "actions": [replay_action(61000, "m1", "こんにちは"),
                        replay_action(125000, "m2", "すごい",
                                      kind_renderer="liveChatPaidMessageRenderer")]}}}
        r = app.parse_youtube_chat_response(data)
        self.assertEqual(r["next_continuation"], "NEXT1")  # 不誤拿 seek 當下一頁
        self.assertEqual(r["seek_continuation"], "SEEK1")
        self.assertEqual([m["video_offset_ms"] for m in r["messages"]], [61000, 125000])
        self.assertEqual(r["messages"][1]["kind"], "superchat")
        self.assertTrue(r["messages"][1]["priority"])

    def test_replace_action(self):
        data = {"continuationContents": {"liveChatContinuation": {"actions": [
            {"replaceChatItemAction": {"replacementItem": {"liveChatTextMessageRenderer": {
                "id": "x", "authorName": {"simpleText": "@b"},
                "message": {"runs": [{"text": "hello"}]}}}}}]}}}
        msgs = app.parse_youtube_chat_response(data)["messages"]
        self.assertEqual(len(msgs), 1); self.assertEqual(msgs[0]["text"], "hello")

    def test_helpers(self):
        self.assertEqual(app.format_video_time(0), "0:00")
        self.assertEqual(app.format_video_time(61000), "1:01")
        self.assertEqual(app.format_video_time(3661000), "1:01:01")
        self.assertEqual(app.count_up_to_offset([0, 1000, 5000, 9000], 5000), 3)
        self.assertTrue(app.is_seek_jump(1000, 60000))
        self.assertFalse(app.is_seek_jump(1000, 3000))
        self.assertFalse(app.is_seek_jump(-1, 60000))


class TestReplayPipeline(unittest.TestCase):
    def make_pipe(self):
        pipe = app.ChatPipeline()
        pipe.cfg = dict(CFG); pipe.chat_kind = "replay"; pipe.platform = "youtube"
        pipe.translate_fn = lambda text, cfg: "譯:" + text
        return pipe

    def msgs(self):
        return [{"id": f"m{i}", "platform": "youtube", "author": "@a",
                 "text": f"こんにちは{i}", "emotes": [], "ts": time.time(),
                 "kind": "normal", "priority": False,
                 "video_offset_ms": i * 60000} for i in range(5)]

    def test_follow_emit_up_to_position(self):
        pipe = self.make_pipe()
        pipe.replay_add(self.msgs())
        self.assertEqual(len(pipe.lines), 0)  # 位置 0 只發 offset 0? 尚未 emit
        pipe.set_position(120000)
        offsets = sorted(l["video_offset_ms"] for l in pipe.lines)
        self.assertEqual(offsets, [0, 60000, 120000])
        self.assertEqual(pipe.lines[0]["offset_label"], "0:00")
        self.assertEqual(pipe.lines[-1]["time_label"], "2:00")

    def test_browse_emits_all_loaded(self):
        pipe = self.make_pipe(); pipe.replay_mode = "browse"
        pipe.replay_add(self.msgs())
        self.assertEqual(len(pipe.lines), 5)

    def test_seek_resets_and_reemits_window(self):
        pipe = self.make_pipe()
        pipe.replay_add(self.msgs())
        pipe.set_position(60000)
        epoch = pipe.epoch
        result = pipe.set_position(240000)  # seek 跳 180 秒
        self.assertTrue(result["seek"])
        self.assertGreater(pipe.epoch, epoch)
        offsets = sorted(l["video_offset_ms"] for l in pipe.lines)
        self.assertEqual(offsets, [0, 60000, 120000, 180000, 240000])

    def test_seek_to_uncovered_requests_jump(self):
        pipe = self.make_pipe()
        pipe.replay_add(self.msgs())
        pipe.set_position(0)
        pipe.set_position(3600000)
        self.assertEqual(pipe._replay_seek_request, 3600000)

    def test_snapshot_replay_fields(self):
        pipe = self.make_pipe()
        pipe.replay_add(self.msgs()); pipe.set_position(60000)
        snap = pipe.snapshot()
        self.assertEqual(snap["chat_kind"], "replay")
        self.assertEqual(snap["replay"]["loaded_count"], 5)
        self.assertEqual(snap["replay"]["player_offset_ms"], 60000)
        self.assertFalse(snap["send"]["login_send"])
        self.assertIn("未內建", snap["send"]["login_send_note"])

    def test_messages_since_epoch_and_offset(self):
        pipe = self.make_pipe()
        pipe.replay_add(self.msgs()); pipe.set_position(0)
        out = pipe.messages_since(0)
        self.assertEqual(out["chat_kind"], "replay")
        self.assertIn("epoch", out)
        self.assertEqual(out["lines"][0]["video_offset_ms"], 0)


class TestSearchInnertube(unittest.TestCase):
    PAGE = None

    def page_html(self):
        data = {"contents": {"x": [
            {"videoRenderer": {"videoId": "live1", "title": {"runs": [{"text": "直播台"}]},
                               "ownerText": {"runs": [{"text": "頻道A"}]},
                               "badges": [{"metadataBadgeRenderer": {"label": "LIVE"}}],
                               "viewCountText": {"simpleText": "1,234 人正在收看"},
                               "thumbnail": {"thumbnails": [{"url": "http://t/1.jpg"}]}}},
            {"videoRenderer": {"videoId": "vod1", "title": {"runs": [{"text": "存檔"}]},
                               "ownerText": {"runs": [{"text": "頻道B"}]},
                               "viewCountText": {"simpleText": "觀看次數：5萬次"},
                               "publishedTimeText": {"simpleText": "2 天前"},
                               "lengthText": {"simpleText": "1:02:03"}}},
            {"continuationItemRenderer": {"continuationEndpoint":
                                          {"continuationCommand": {"token": "CONT2"}}}}]}}
        return ("<script>var ytInitialData = " + json.dumps(data) + ";</script>"
                '<script>var cfg={"INNERTUBE_API_KEY":"K9",'
                '"INNERTUBE_CLIENT_VERSION":"2.0"};</script>')

    def test_parse_page(self):
        page = app.parse_youtube_search_page(self.page_html())
        self.assertEqual(page["continuation"], "CONT2")
        self.assertEqual(page["api_key"], "K9")
        live = [r for r in page["results"] if r["live"]]
        self.assertEqual(len(live), 1); self.assertEqual(live[0]["viewers_count"], 1234)
        vod = [r for r in page["results"] if not r["live"]][0]
        self.assertEqual(vod["viewers_count"], 50000)
        self.assertEqual(vod["age_minutes"], 2880)

    def test_sp_and_sort(self):
        self.assertEqual(app.youtube_search_sp(True, "views"), "EgJAAQ==")
        self.assertEqual(app.youtube_search_sp(False, "views"), "CAM=")
        self.assertEqual(app.youtube_search_sp(False, "date"), "")
        rs = [{"live": False, "viewers_count": 10, "age_minutes": 5},
              {"live": True, "viewers_count": 1, "age_minutes": -1},
              {"live": False, "viewers_count": 99, "age_minutes": 500}]
        self.assertEqual(app.sort_search_results(rs, "views")[0]["viewers_count"], 99)
        self.assertTrue(app.sort_search_results(rs, "date")[0]["live"])

    def test_innertube_live_only_filter(self):
        with mock.patch.object(app, "_yt_fetch", return_value=self.page_html()):
            page = app.search_youtube_innertube("test", True, "relevance")
        self.assertEqual(len(page["results"]), 1)
        self.assertTrue(page["results"][0]["live"])

    def test_next_page_continuation(self):
        resp = {"onResponseReceivedCommands": [{"appendContinuationItemsAction": {
            "continuationItems": [
                {"videoRenderer": {"videoId": "live2", "title": {"runs": [{"text": "第二頁"}]},
                                   "badges": [{"metadataBadgeRenderer": {"label": "LIVE"}}]}},
                {"continuationItemRenderer": {"continuationEndpoint":
                                              {"continuationCommand": {"token": "CONT3"}}}}]}}]}
        with mock.patch.object(app, "_yt_fetch", return_value=json.dumps(resp)) as fetch:
            out = app.do_search("test", "youtube", True, "relevance", CFG,
                                continuation="CONT2", api_key="K9", client_version="2.0")
        self.assertEqual(out["results"][0]["id"], "live2")
        self.assertEqual(out["continuation"], "CONT3")
        self.assertIn("youtubei/v1/search", fetch.call_args[0][0])

    def test_search_failure_honest(self):
        with mock.patch.object(app, "_yt_fetch", side_effect=RuntimeError("boom")), \
             mock.patch.object(app, "search_ytdlp", side_effect=RuntimeError("no yt-dlp")), \
             mock.patch.object(app, "search_headless", side_effect=RuntimeError("no browser")), \
             mock.patch.object(app, "search_official", side_effect=RuntimeError("no key")):
            out = app.do_search("test", "youtube", True, "relevance", CFG)
        self.assertEqual(out["results"], [])
        self.assertIn("不會顯示假結果", out["error"])
        self.assertEqual(len(out["attempts"]), 4)


class TestEndpointsAndUi(unittest.TestCase):
    TOKEN = "chat-test-token-161"
    ORIGIN = "https://example-space.test"

    @classmethod
    def setUpClass(cls):
        cls.server = app.make_server(host="127.0.0.1", port=0, lan=True, token=cls.TOKEN)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        app.CHAT.stop()
        cls.server.shutdown(); cls.server.server_close()

    def req(self, path, headers=None, method="GET", body=None):
        h = {"Origin": self.ORIGIN, **(headers or {})}
        data = json.dumps(body).encode() if body is not None else None
        if data:
            h["Content-Type"] = "application/json"
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}",
                                   data=data, headers=h, method=method)
        try:
            with urllib.request.urlopen(r, timeout=10) as resp:
                return resp.status, resp.read().decode(), resp.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode(), e.headers

    def test_extension_position_requires_token(self):
        code, _, hdrs = self.req("/api/extension/chat/position", method="POST",
                                 body={"offset_ms": 1000})
        self.assertEqual(code, 401)
        self.assertEqual(hdrs.get("Access-Control-Allow-Origin"), self.ORIGIN)
        code, body, _ = self.req("/api/extension/chat/position",
                                 {"X-Lan-Token": self.TOKEN}, method="POST",
                                 body={"offset_ms": 61000, "mode": "follow"})
        self.assertEqual(code, 200)
        d = json.loads(body)
        self.assertEqual(d["offset_ms"], 61000)
        self.assertIn("chat_kind", d)

    def test_ui_markers(self):
        for marker in ("直播存檔・聊天重播", "此影片沒有聊天室", "回到底部",
                       "跟隨播放進度", "全部載入瀏覽", "複製譯文",
                       "複製並開啟官方平台", "登入發言：YouTube/Google 與 Twitch 直接發言本版未內建",
                       "全螢幕＋聊天疊加", "聊天疊加", "載入下一頁",
                       "聊天字體大小", "面板高度", "翻譯中…先看原文",
                       "點結果會直接播放並自動連聊天", "v1.6.1"):
            self.assertIn(marker, app.HTML, marker)


if __name__ == "__main__":
    unittest.main()
