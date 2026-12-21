"""v1.6.3 同步 Android v1.6.15：Twitch 公開目錄備援＋官方登入 Helix 搜尋。

fixture 依 2026-12-20 沙盒真連線錄製結構修剪（gql.twitch.tv 目錄/
user(login)/game(name) 皆 200、id.twitch.tv device 假 Client ID 回
400 invalid client、Helix 無 token 回 401）；登入成功路徑以 mock 驗證，
真帳號登入待使用者真機實測。
"""
import json, os, sys, tempfile, threading, time, unittest, urllib.request
from pathlib import Path
from unittest import mock

os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v163-test-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

CFG = {**app.DEFAULTS}
CID = "abcdefghijklmnopqrstuvwxyz1234"


def dir_resp():
    return {"data": {"streams": {"edges": [
        {"node": {"title": "新聞直播中", "viewersCount": 500,
                  "broadcaster": {"login": "newschan", "displayName": "新聞台"},
                  "game": {"displayName": "Just Chatting"}}},
        {"node": {"title": "Ranked grind", "viewersCount": 900,
                  "broadcaster": {"login": "prochan", "displayName": "Pro"},
                  "game": {"displayName": "VALORANT"}}}]}}}


class TestVersion(unittest.TestCase):
    def test_version(self):
        self.assertEqual(app.VERSION, "1.6.12")
        self.assertEqual(app.CHANGELOG[0]["version"], "1.6.12")
        self.assertEqual(app.TWITCH_SCOPE, "user:write:chat")


class TestParse(unittest.TestCase):
    def test_directory_filter_and_game(self):
        self.assertEqual(len(app.parse_twitch_directory(dir_resp(), "新聞")), 1)
        self.assertEqual(len(app.parse_twitch_directory(dir_resp())), 2)
        r = app.parse_twitch_directory(dir_resp(), "valorant")[0]
        self.assertEqual(r["id"], "prochan")
        self.assertTrue(r["live"])
        self.assertEqual(r["viewers_count"], 900)
        self.assertIn("VALORANT", r["meta"])
        game = {"data": {"game": {"streams": dir_resp()["data"]["streams"]}}}
        self.assertEqual(app.parse_twitch_directory(game)[0]["id"], "newschan")

    def test_user_exact(self):
        live = {"data": {"user": {"login": "xqc", "displayName": "xQc",
                "stream": {"title": "Live", "viewersCount": 10,
                           "game": {"displayName": "Just Chatting"}}}}}
        self.assertEqual(app.parse_twitch_user(live, True)[0]["id"], "xqc")
        off = {"data": {"user": {"login": "xqc", "displayName": "xQc",
                                 "stream": None}}}
        self.assertEqual(app.parse_twitch_user(off, True), [])
        self.assertEqual(app.parse_twitch_user(off, False)[0]["meta"], "未開播")
        self.assertEqual(app.parse_twitch_user({"data": {"user": None}}, False), [])

    def test_helix_cursor(self):
        resp = {"data": [{"broadcaster_login": "chan1", "display_name": "Chan1",
                          "title": "Live now", "game_name": "VALORANT",
                          "is_live": True, "thumbnail_url": "https://x/y.jpg"},
                         {"broadcaster_login": "off1", "display_name": "Off",
                          "title": "", "game_name": "", "is_live": False}],
                "pagination": {"cursor": "CURSOR1"}}
        results, cursor = app.parse_twitch_helix(resp, True)
        self.assertEqual([r["id"] for r in results], ["chan1"])
        self.assertEqual(cursor, "CURSOR1")
        results, _ = app.parse_twitch_helix(resp, False)
        self.assertEqual(len(results), 2)


class TestDirectorySearch(unittest.TestCase):
    def fake_gql(self, query, variables=None):
        if "user(login" in query:
            return {"data": {"user": {"login": "newschan",
                    "displayName": "新聞台",
                    "stream": {"title": "新聞直播中", "viewersCount": 500,
                               "game": {"displayName": "Just Chatting"}}}}}
        if "game(name" in query:
            return {"data": {"game": {"streams": {"edges": []}}}}
        return dir_resp()

    def test_merge_dedupe_filter(self):
        with mock.patch.object(app, "twitch_gql", side_effect=self.fake_gql):
            results = app.search_twitch_directory("新聞", True)
        self.assertEqual([r["id"] for r in results], ["newschan"])

    def test_zero_honest_with_guide(self):
        empty = {"data": {"streams": {"edges": []}, "game": None, "user": None}}
        with mock.patch.object(app, "twitch_gql", return_value=empty):
            out = app.do_search("不存在的關鍵字xyz", "twitch", True,
                                "relevance", CFG)
        self.assertEqual(out["results"], [])
        self.assertTrue(out["guide"])
        self.assertIn("不是全站搜尋", out["error"])
        self.assertIn("官方登入", out["error"])
        self.assertFalse(out["twitch_auth"]["logged_in"])

    def test_directory_engine_label_and_note(self):
        with mock.patch.object(app, "twitch_gql", side_effect=self.fake_gql):
            out = app.do_search("新聞", "twitch", True, "relevance", CFG)
        self.assertIn("免金鑰公開目錄（非全站搜尋", out["engine"])
        self.assertIn("不是全站搜尋", out["note"])
        self.assertTrue(out["guide"])  # 未登入仍給引導入口
        self.assertEqual(out["continuation"], "")

    def test_continuation_without_login_honest(self):
        out = app.do_search("新聞", "twitch", True, "relevance", CFG,
                            continuation="CURSOR")
        self.assertEqual(out["results"], [])
        self.assertIn("沒有下一頁", out["error"])
        self.assertTrue(out["guide"])


class TestHelixSearch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_data = app.DATA
        app.DATA = Path(self.tmp.name)
        app.save_twitch_token(
            {"access_token": "ACC", "refresh_token": "REF",
             "expires_in": 3600, "scope": ["user:write:chat"]},
            CID, login="me")
        self.cfg = {**CFG, "twitch_id": CID}

    def tearDown(self):
        app.DATA = self.old_data
        app._twitch_device_pending.clear()
        self.tmp.cleanup()

    def test_logged_in_helix_and_pagination(self):
        page = ([app._twitch_result("chan1", "Chan1", "Live", True)], "CUR2")
        with mock.patch.object(app, "_helix_search_channels",
                               return_value=page) as helix:
            out = app.do_search("chan", "twitch", True, "relevance", self.cfg)
            self.assertIn("官方 Helix", out["engine"])
            self.assertEqual(out["continuation"], "CUR2")
            self.assertTrue(out["twitch_auth"]["logged_in"])
            out2 = app.do_search("chan", "twitch", True, "relevance",
                                 self.cfg, continuation="CUR2")
            self.assertIn("下一頁", out2["engine"])
            # live_only 與 cursor 有傳給 Helix
            args = helix.call_args_list[1][0]
            self.assertEqual(args[1], True)
            self.assertEqual(args[4], "CUR2")
            self.assertEqual(args[3], "ACC")  # 共用登入 token

    def test_helix_failure_falls_back_to_directory_with_note(self):
        with mock.patch.object(app, "_helix_search_channels",
                               side_effect=RuntimeError("登入已失效")), \
             mock.patch.object(app, "search_twitch_directory",
                               return_value=[app._twitch_result(
                                   "newschan", "新聞台", "新聞直播中", True)]):
            out = app.do_search("新聞", "twitch", True, "relevance", self.cfg)
        self.assertIn("公開目錄", out["engine"])
        self.assertIn("官方層失敗已退回", out["note"])
        self.assertTrue(out["attempts"])

    def test_refresh_expired_token(self):
        app.save_twitch_token(
            {"access_token": "OLD", "refresh_token": "REF",
             "expires_in": -10}, CID, login="me")
        with mock.patch.object(app, "_http_form", return_value=(
                200, {"access_token": "NEW", "refresh_token": "REF2",
                      "expires_in": 3600})) as form:
            self.assertEqual(app.valid_twitch_access_token(self.cfg), "NEW")
            fields = form.call_args[0][1]
            self.assertEqual(fields["grant_type"], "refresh_token")
            self.assertNotIn("client_secret", fields)  # device flow 免 secret
        self.assertEqual(app.load_twitch_token()["access"], "NEW")


class TestTokenStorage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_data = app.DATA
        app.DATA = Path(self.tmp.name)

    def tearDown(self):
        app.DATA = self.old_data
        app._twitch_device_pending.clear()
        self.tmp.cleanup()

    def test_save_status_no_token_leak_and_logout(self):
        cfg = {**CFG, "twitch_id": CID}
        self.assertFalse(app.twitch_auth_status(cfg)["logged_in"])
        app.save_twitch_token({"access_token": "SECRETACC",
                               "refresh_token": "SECRETREF",
                               "expires_in": 3600}, CID, login="me")
        st = app.twitch_auth_status(cfg)
        self.assertTrue(st["logged_in"])
        self.assertEqual(st["login"], "me")
        self.assertNotIn("SECRETACC", json.dumps(st))
        self.assertNotIn("SECRETACC", json.dumps(app.export_config(cfg)))
        self.assertNotIn("SECRETACC", json.dumps(app.mask_config(cfg)))
        # Client ID 不符視為未登入（不冒充）
        other = {**CFG, "twitch_id": "otherclientid000000000000000"}
        self.assertFalse(app.twitch_auth_status(other)["logged_in"])
        with mock.patch.object(app, "_http_form", return_value=(200, {})):
            st = app.twitch_logout(cfg)
        self.assertFalse(st["logged_in"])
        self.assertFalse(app.twitch_auth_path().exists())

    def test_device_flow_start_poll(self):
        cfg = {**CFG, "twitch_id": CID}
        with mock.patch.object(app, "_http_form", side_effect=[
                (200, {"device_code": "DEV", "user_code": "ABCD-EFGH",
                       "verification_uri": "https://www.twitch.tv/activate",
                       "expires_in": 1800, "interval": 5}),
                (400, {"message": "authorization_pending"}),
                (200, {"access_token": "ACC", "refresh_token": "REF",
                       "expires_in": 3600})]), \
             mock.patch.object(app, "_twitch_fetch_login", return_value="me"):
            start = app.twitch_device_start(cfg)
            self.assertEqual(start["user_code"], "ABCD-EFGH")
            self.assertNotIn("device_code", start)  # 不回傳前端
            self.assertEqual(app.twitch_device_poll(cfg)["status"], "pending")
            done = app.twitch_device_poll(cfg)
            self.assertEqual(done["status"], "done")
            self.assertTrue(done["auth"]["logged_in"])

    def test_device_start_bad_client_plain_error(self):
        cfg = {**CFG, "twitch_id": "bad"}
        with mock.patch.object(app, "_http_form", return_value=(
                400, {"status": 400, "message": "invalid client"})):
            with self.assertRaises(RuntimeError) as ctx:
                app.twitch_device_start(cfg)
        self.assertIn("Client ID", str(ctx.exception))

    def test_device_start_no_client_id(self):
        with self.assertRaises(RuntimeError):
            app.twitch_device_start(CFG)


class TestHtmlGuide(unittest.TestCase):
    def test_search_page_guide_entry(self):
        h = app.HTML
        for marker in ('id="twitchAuthBox"', 'id="twitchGuide"',
                       "Twitch 官方登入設定（逐步引導）",
                       "dev.twitch.tv/console/apps/register",
                       "http://localhost", "user:write:chat",
                       "不需要 Client Secret", "twitch.tv/activate",
                       "openTwitchGuide", "twitchLoginStart",
                       "/api/twitch/auth/start", "/api/twitch/auth/poll",
                       "/api/twitch/auth/logout", "非全站搜尋"):
            self.assertIn(marker, h, marker)


class TestEndpoints(unittest.TestCase):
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
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode())

    def test_auth_status_and_logout(self):
        code, d = self.call("/api/twitch/auth/status")
        self.assertEqual(code, 200)
        self.assertIn("configured", d["auth"])
        self.assertNotIn("access", json.dumps(d))
        code, d = self.call("/api/twitch/auth/logout", {})
        self.assertEqual(code, 200)
        self.assertFalse(d["auth"]["logged_in"])

    def test_search_twitch_directory_via_endpoint(self):
        empty = {"data": {"streams": {"edges": []}, "game": None,
                          "user": None}}
        with mock.patch.object(app, "twitch_gql", return_value=empty):
            code, d = self.call("/api/search", {
                "query": "xyz不存在", "platform": "twitch",
                "live_only": True, "sort": "relevance"})
        self.assertEqual(code, 200)
        self.assertEqual(d["results"], [])
        self.assertTrue(d["guide"])
        self.assertIn("不是全站搜尋", d["error"])


if __name__ == "__main__":
    unittest.main()
