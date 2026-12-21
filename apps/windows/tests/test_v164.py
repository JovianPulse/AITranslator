"""v1.6.4 Bilibili：連結解析/官方播放器/搜尋 WBI/官方字幕/Index-Translate 範本。

fixture 依 2026-12-21 沙盒匿名真連線結構修剪（搜尋 video/live/ft
code 0、番劇分類此 IP 回 0 筆、view/season/live get_info code 0、
player/wbi/v2 匿名 subtitles=[]、b23 302、Index-Translate /models 與
chat/completions 免金鑰 200）。真機播放/彈幕/同步待實測。
"""
import json, os, sys, tempfile, threading, unittest, urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v164-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

CFG = {**app.DEFAULTS}
app.BILI_MIN_INTERVAL = 0


class TestVersion(unittest.TestCase):
    def test_version(self):
        self.assertEqual(app.VERSION, "1.6.10")
        self.assertEqual(app.CHANGELOG[0]["version"], "1.6.10")
        self.assertTrue(CFG["bilibili_danmaku"])


class TestParseInput(unittest.TestCase):
    def test_share_text_and_ids(self):
        p = app.extract_bilibili_input(
            "【原神】 https://www.bilibili.com/video/BV1JGCQzMECs/?p=2 分享")
        self.assertEqual((p["kind"], p["bvid"], p["p"]),
                         ("video", "BV1JGCQzMECs", 2))
        self.assertEqual(app.extract_bilibili_input("BV1xx411c7mD")["bvid"],
                         "BV1xx411c7mD")
        self.assertEqual(app.extract_bilibili_input("av2")["aid"], 2)
        self.assertEqual(app.extract_bilibili_input(
            "https://www.bilibili.com/video/av170001?p=3")["p"], 3)
        self.assertEqual(app.extract_bilibili_input(
            "https://b23.tv/abc123")["kind"], "short")
        self.assertEqual(app.extract_bilibili_input(
            "https://www.bilibili.com/bangumi/play/ep84340")["episode_id"],
            84340)
        self.assertEqual(app.extract_bilibili_input(
            "https://www.bilibili.com/bangumi/play/ss425")["season_id"], 425)
        self.assertEqual(app.extract_bilibili_input(
            "https://live.bilibili.com/6")["room_id"], 6)
        p = app.extract_bilibili_input(
            "https://player.bilibili.com/player.html?bvid=BV1xx411c7mD&cid=62131&p=1")
        self.assertEqual((p["cid"], p["p"]), (62131, 1))
        self.assertIsNone(app.extract_bilibili_input("https://example.com/x"))
        self.assertEqual(app.detect_platform("https://live.bilibili.com/6"),
                         "bilibili")

    def test_embed_urls(self):
        url = app.bilibili_embed_url(
            {"kind": "video", "bvid": "BV1xx411c7mD", "aid": 2,
             "cid": 62131, "p": 2}, danmaku=False, t=30)
        for part in ("player.bilibili.com/player.html", "bvid=BV1xx411c7mD",
                     "aid=2", "cid=62131", "p=2", "danmaku=0", "t=30"):
            self.assertIn(part, url)
        url = app.bilibili_embed_url(
            {"kind": "bangumi", "episode_id": 84340, "season_id": 425})
        self.assertIn("episodeId=84340", url)
        self.assertIn("seasonId=425", url)
        self.assertEqual(
            app.bilibili_embed_url({"kind": "live", "room_id": 7734200}),
            "https://live.bilibili.com/blanc/7734200?liteVersion=true")


class TestWbi(unittest.TestCase):
    def test_sign_deterministic(self):
        mixin = app.bili_wbi_mixin("7cd084941338484aae1ad9425b84077c",
                                   "4932caff0ff746eab6f01bf08b70ac45")
        self.assertEqual(mixin, "ea1db124af3c7062474693fa704f4ff8")
        signed = app.bili_wbi_sign(
            {"keyword": "原神", "search_type": "video"}, mixin,
            wts=1700000000)
        self.assertEqual(signed["wts"], "1700000000")
        self.assertEqual(len(signed["w_rid"]), 32)


def video_search_resp():
    return {"code": 0, "data": {"page": 1, "numPages": 50, "result": [
        {"type": "video", "bvid": "BV1JGCQzMECs", "aid": 117782280675027,
         "title": "《<em class=\"keyword\">原神</em>》角色预告",
         "author": "原神", "pic": "//i0.hdslb.com/x.jpg",
         "duration": "4:07", "play": 123456, "typename": "手机游戏"}]}}


class TestSearchParse(unittest.TestCase):
    def test_video_live_bangumi(self):
        r = app.parse_bilibili_search(video_search_resp(), "video")[0]
        self.assertEqual(r["platform"], "bilibili")
        self.assertNotIn("<em", r["title"])
        self.assertTrue(r["thumbnail"].startswith("https://"))
        live = {"code": 0, "data": {"result": {
            "live_room": [{"roomid": 4898018, "title": "把痛苦号端上来",
                           "uname": "大白", "cate_name": "原神",
                           "live_status": 1, "online": 202761,
                           "cover": "//i0.hdslb.com/c.jpg"}],
            "live_user": [{"roomid": 21987615, "uname": "原神",
                           "live_status": 0}]}}}
        rs = app.parse_bilibili_search(live, "live")
        self.assertTrue(rs[0]["live"])
        self.assertFalse(rs[1]["live"])
        ft = {"code": 0, "data": {"result": [
            {"season_id": 48706, "title": "流浪地球3",
             "season_type_name": "电影", "ep_size": 2,
             "cover": "https://i0.hdslb.com/f.jpg"}]}}
        r = app.parse_bilibili_search(ft, "ft")[0]
        self.assertEqual(r["url"],
                         "https://www.bilibili.com/bangumi/play/ss48706")
        self.assertEqual(app.parse_bilibili_search(
            {"code": 0, "data": {"numResults": 0}}, "bangumi"), [])

    def test_search_pagination_and_cache(self):
        app._bili_cache.clear()
        with mock.patch.object(app, "_bili_signed_json",
                               return_value=video_search_resp()) as m:
            out = app.bilibili_search("原神", "video", "views", 1)
            self.assertEqual(out["continuation"], "2")
            out2 = app.bilibili_search("原神", "video", "views", 1)
            self.assertEqual(m.call_count, 1)
            self.assertEqual(out2["results"], out["results"])
            self.assertEqual(m.call_args[0][1]["order"], "click")

    def test_search_risk_fallback_no_fake(self):
        with mock.patch.object(app, "bilibili_search",
                               side_effect=app.BilibiliError(
                                   "Bilibili 回 412（風控攔截）", "risk")):
            out = app._do_search_bilibili("原神", "relevance")
        self.assertEqual(out["results"], [])
        self.assertIn("412", out["error"])
        self.assertIn("search.bilibili.com", out["fallback_url"])
        self.assertIn("不會顯示假結果", out["error"])


class TestResolve(unittest.TestCase):
    def test_video_multip_and_pay_note(self):
        view = {"code": 0, "data": {
            "bvid": "BV1xx411c7mD", "aid": 2, "cid": 62131,
            "title": "字幕君交流场所", "pic": "https://i0.hdslb.com/p.jpg",
            "duration": 2055, "state": 0, "owner": {"name": "up"},
            "rights": {"pay": 1},
            "pages": [{"page": 1, "cid": 62131, "part": "上", "duration": 10},
                      {"page": 2, "cid": 62132, "part": "下",
                       "duration": 20}]}}
        with mock.patch.object(app, "_bili_json", return_value=view):
            info = app.resolve_bilibili(
                "https://www.bilibili.com/video/BV1xx411c7mD?p=2")
        self.assertEqual((info["p"], info["cid"]), (2, 62132))
        self.assertEqual(len(info["pages"]), 2)
        self.assertTrue(any("付費" in n for n in info["notes"]))
        self.assertIn("p=2", info["embed"])

    def test_bangumi_and_live(self):
        season = {"code": 0, "result": {
            "season_id": 425, "title": "某科学的超电磁炮",
            "cover": "http://i0.hdslb.com/c.jpg",
            "rights": {"area_limit": 328, "ban_area_show": 1,
                       "can_watch": 1},
            "episodes": [{"id": 84340, "aid": 3934631,
                          "bvid": "BV1cs411Q71j", "cid": 745913430,
                          "title": "1", "long_title": "电击使",
                          "badge": "限免", "duration": 1440000}]}}
        with mock.patch.object(app, "_bili_json", return_value=season):
            info = app.resolve_bilibili(
                "https://www.bilibili.com/bangumi/play/ss425")
        self.assertEqual(info["episode_id"], 84340)
        self.assertIn("episodeId=84340", info["embed"])
        self.assertTrue(any("地區" in n for n in info["notes"]))
        live = {"code": 0, "data": {"room_id": 7734200, "short_id": 6,
                "title": "赛事", "live_status": 1, "online": 35188,
                "parent_area_name": "赛事", "user_cover": ""}}
        with mock.patch.object(app, "_bili_json", return_value=live):
            info = app.resolve_bilibili("https://live.bilibili.com/6")
        self.assertTrue(info["live"])
        self.assertEqual(info["room_id"], 7734200)

    def test_short_redirect_and_notfound(self):
        with mock.patch.object(app, "_bili_http", return_value=(
                302, {"Location":
                      "https://www.bilibili.com/video/BV1xx411c7mD"}, b"")):
            info = app.resolve_bilibili("分享 https://b23.tv/xyz 好看",
                                        enrich=False)
        self.assertEqual(info["bvid"], "BV1xx411c7mD")
        with mock.patch.object(app, "_bili_json",
                               return_value={"code": -404,
                                             "message": "啥都木有"}):
            info = app.resolve_bilibili(
                "https://www.bilibili.com/video/BV1GJ411x7h7")
        self.assertIn("下架", info["error"])
        # v1.6.9：下架不再載入官方錯誤頁，embed 為空、狀態 blocked
        self.assertEqual(info["embed"], "")
        self.assertEqual(info["playback"]["level"], "blocked")


class TestSubtitles(unittest.TestCase):
    INFO = {"kind": "video", "bvid": "BV1xx411c7mD", "aid": 2,
            "cid": 62131, "p": 1}

    def test_anonymous_unavailable_honest(self):
        with mock.patch.object(app, "bilibili_subtitle_tracks",
                               return_value=[]):
            out = app.bilibili_official_subtitles(dict(self.INFO), CFG)
        self.assertEqual(out["status"], "unavailable_anonymous")
        self.assertIn("SESSDATA", out["note"])
        self.assertIn("不要求貼", out["note"])
        self.assertEqual(out["cues"], [])

    def test_official_track_translated(self):
        tracks = [{"lan": "ai-zh", "lan_doc": "中文（AI）",
                   "url": "https://i0.hdslb.com/sub.json", "ai": True}]
        cues = [{"start": 1.0, "end": 3.0, "source": "软件视频",
                 "translated": ""}]
        with mock.patch.object(app, "bilibili_subtitle_tracks",
                               return_value=tracks), \
             mock.patch.object(app, "_bili_fetch_subtitle_cues",
                               return_value=cues):
            out = app.bilibili_official_subtitles(dict(self.INFO), CFG)
        self.assertEqual(out["status"], "official")
        self.assertEqual(out["cues"][0]["translated"], "軟體影片")
        self.assertIn("本地計時", out["note"])

    def test_parse_body_and_host_guard(self):
        cues = app.parse_bilibili_subtitle_body({"body": [
            {"from": 0.5, "to": 2.0, "content": "こんにちは"},
            {"from": 2.0, "to": 3.0, "content": "  "}]})
        self.assertEqual(len(cues), 1)
        self.assertEqual(cues[0]["start"], 0.5)
        with self.assertRaises(app.BilibiliError):
            app._bili_fetch_subtitle_cues(
                {"url": "https://evil.example.com/sub.json"})

    def test_live_no_official(self):
        out = app.bilibili_official_subtitles(
            {"kind": "live", "room_id": 6}, CFG)
        self.assertEqual(out["status"], "live_no_official")


class TestIndexTranslateTemplate(unittest.TestCase):
    def test_template_optional_not_default(self):
        tpl = app.PROVIDER_TEMPLATES["bilibili-index"]
        self.assertEqual(tpl["endpoint"],
                         "https://index-translate.bilibili.com/v1")
        self.assertFalse(tpl["key_required"])
        self.assertEqual(tpl["label"], "Bilibili Index-Translate（免費公開 API，免申請）")
        self.assertIn("文字/圖片會送到 Bilibili", tpl["note"])
        self.assertIn("可用性無保證", tpl["note"])
        self.assertIn("不能取得站內 AI 字幕", tpl["note"])
        self.assertNotEqual(app.DEFAULTS["cloud_provider"], "bilibili-index")
        cfg = app.apply_provider_template(dict(CFG), "bilibili-index")
        self.assertEqual(cfg["cloud_translate_model"],
                         "Index-Translate-35B-A3B")
        self.assertTrue(app.cloud_configured(cfg))
        cfg2 = app.apply_provider_template(
            {**CFG, "cloud_translate_model": "my-model",
             "cloud_stt_model": "whisper-1"}, "bilibili-index")
        # 一鍵設定翻譯+圖文視覺模型，不改 STT
        self.assertEqual(cfg2["cloud_translate_model"],
                         "Index-Translate-35B-A3B")
        self.assertEqual(cfg2["cloud_vision_model"],
                         "Index-Translate-35B-A3B")
        self.assertEqual(cfg2["cloud_stt_model"], "whisper-1")


class TestHtmlAndEndpoints(unittest.TestCase):
    def test_html_markers(self):
        h = app.HTML
        for marker in ('value="bilibili"', 'id="biliKind"', 'id="biliBar"',
                       'id="danmakuBtn"', "toggleDanmaku",
                       "loadBiliSubtitles", "/api/bilibili/subtitles",
                       "計時開始", "不要貼 SESSDATA",
                       "Bilibili Index-Translate（免費公開 API，免申請）",
                       "關鍵字會送到 Bilibili"):
            self.assertIn(marker, h, marker)

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.old_data = app.DATA
        app.DATA = Path(cls.tmp.name)
        cls.server = app.make_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever,
                                      daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        app.DATA = cls.old_data
        cls.tmp.cleanup()

    def call(self, path, body=None):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def test_embed_and_search_endpoints(self):
        view = {"code": 0, "data": {"bvid": "BV1xx411c7mD", "aid": 2,
                "cid": 62131, "title": "t", "duration": 10, "state": 0,
                "owner": {"name": "up"}, "rights": {},
                "pages": [{"page": 1, "cid": 62131, "part": "",
                           "duration": 10}]}}
        with mock.patch.object(app, "_bili_json", return_value=view):
            code, d = self.call("/api/embed", {
                "url": "分享 https://www.bilibili.com/video/BV1xx411c7mD",
                "danmaku": False})
        self.assertEqual(code, 200)
        self.assertEqual(d["platform"], "bilibili")
        self.assertIn("danmaku=0", d["embed"])
        self.assertIn("OAuth 不等於主站登入", d["login_note"])
        app._bili_cache.clear()
        with mock.patch.object(app, "_bili_signed_json",
                               return_value=video_search_resp()):
            code, d = self.call("/api/search", {
                "query": "原神", "platform": "bilibili",
                "bili_kind": "video", "sort": "relevance"})
        self.assertEqual(code, 200)
        self.assertEqual(d["results"][0]["platform"], "bilibili")
        self.assertEqual(d["continuation"], "2")
        # v1.6.7：Bilibili 直播彈幕可接（匿名只讀）；影片連結仍拒絕
        code, d = self.call("/api/chat/start",
                            {"url": "https://www.bilibili.com/video/BV1xx411c7mD"})
        self.assertEqual(code, 400)
        self.assertIn("只支援直播房間", d["error"])
        with mock.patch.object(app.ChatPipeline, "_run_bilibili_danmaku",
                               lambda self: None):
            code, d = self.call("/api/chat/start",
                                {"url": "https://live.bilibili.com/6"})
        self.assertEqual(code, 200)
        self.assertEqual(d["chat_kind"], "danmaku")
        app.CHAT.stop()


if __name__ == "__main__":
    unittest.main()


class TestIndexTranslateIntegration(unittest.TestCase):
    def test_prompt_temperature_thinking_ua(self):
        cfg = app.apply_provider_template(dict(CFG), "bilibili-index")
        cfg["fallback_order"] = "cloud_only"
        captured = {}

        def fake_http(url, data=None, headers=None, timeout=30):
            captured.update(url=url, data=data, headers=headers or {})
            return {"choices": [{"message": {"content": "這場直播超好看。"}}]}

        with mock.patch.object(app, "_http_json", side_effect=fake_http):
            out, via, _warn = app.translate_with_fallback(
                "昨日の配信、超面白かった", "ja", "zh-TW", cfg)
        self.assertEqual(out, "這場直播超好看。")
        self.assertEqual(via, "cloud")
        payload = captured["data"]
        self.assertEqual(payload["temperature"], 0)
        self.assertEqual(payload["chat_template_kwargs"],
                         {"enable_thinking": False})
        system = payload["messages"][0]["content"]
        self.assertIn("繁體中文（台灣）", system)
        self.assertIn("不要使用簡體字", system)
        self.assertIn("AILiveTranslate", captured["headers"]["User-Agent"])
        self.assertEqual(app.translate_batch_size(cfg), 15)
        self.assertTrue(app.is_index_translate(
            {"cloud_endpoint": "https://index-translate.bilibili.com/v1"}))
        self.assertFalse(app.is_index_translate(
            {"cloud_endpoint": "https://api.openai.com/v1",
             "cloud_provider": "openai"}))


class TestIndexProxyAndPrompts(unittest.TestCase):
    def test_prompt_kinds(self):
        sub = app.index_translate_system_prompt("zh-TW", prompt_kind="subtitle")
        chat = app.index_translate_system_prompt("zh-TW", prompt_kind="chat")
        self.assertIn("保留相同行數", sub)
        self.assertIn("聊天/彈幕", chat)
        self.assertNotEqual(sub, chat)

    def test_proxy_endpoint_mock(self):
        tmp = tempfile.TemporaryDirectory()
        old = app.DATA
        app.DATA = Path(tmp.name)
        server = app.make_server("127.0.0.1", 0)
        port = server.server_address[1]
        th = threading.Thread(target=server.serve_forever, daemon=True)
        th.start()
        try:
            def call(body):
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/extension/index-translate",
                    data=json.dumps(body).encode(),
                    headers={"Content-Type": "application/json",
                             "Origin": "chrome-extension://abc"})
                with urllib.request.urlopen(req, timeout=10) as r:
                    return r.status, json.loads(r.read().decode())
            code, d = call({"ping": True})
            self.assertEqual(code, 200)
            self.assertFalse(d["key_required"])
            with mock.patch.object(
                    app, "_http_json",
                    return_value={"choices": [{"message":
                                               {"content": "超好看。"}}]}):
                code, d = call({"text": "超面白かった", "target_lang": "zh-TW",
                                "prompt_kind": "chat"})
            self.assertEqual(code, 200)
            self.assertEqual(d["translated"], "超好看。")
            self.assertEqual(d["via"], "index-translate")
        finally:
            server.shutdown()
            app.DATA = old
            tmp.cleanup()
