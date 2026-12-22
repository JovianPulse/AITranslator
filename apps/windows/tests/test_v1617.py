"""v1.6.17：自我測試＋雲端檢查＋翻面＋留言＋登入盤點＋Bilibili QR
＋插件留言代理端點。fixture 不連網（真連線證據見 Release 說明）。"""
import json, os, sys, tempfile, unittest, wave
from pathlib import Path
from unittest import mock
os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v1617-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

BASE_CFG = dict(app.DEFAULTS)

class TestVersion(unittest.TestCase):
    def test_version_changelog(self):
        self.assertEqual(app.VERSION, "1.6.19")
        self.assertEqual(app.CHANGELOG[0]["version"], "1.6.19")
        j = " ".join(next(c for c in app.CHANGELOG if c["version"] == "1.6.17")["items"])  # v1.6.17 條目
        for k in ("一鍵測試本地模型", "翻面", "影片留言", "QR 掃碼登入",
                  "登入入口盤點", "Index-Translate"):
            self.assertIn(k, j)

class TestSelftest(unittest.TestCase):
    def test_wav_files(self):
        for case in app.SELFTEST_CASES:
            f = app.SELFTEST_DIR / case["file"]
            self.assertTrue(f.exists(), f)
            with wave.open(str(f)) as w:
                self.assertEqual(w.getframerate(), 16000)
                self.assertEqual(w.getnchannels(), 1)
                self.assertEqual(w.getsampwidth(), 2)
    def test_score(self):
        ja = app.SELFTEST_CASES[0]
        self.assertTrue(app.selftest_score(
            "うちの中学は便当生で持っていきない場合は50円の学校販売のパンを買う。",
            ja)["ok"])
        self.assertFalse(app.selftest_score("完全無關的內容", ja)["ok"])
        self.assertFalse(app.selftest_score("", ja)["ok"])
    def test_readiness_none(self):
        r = app.stt_readiness({**BASE_CFG, "stt_provider": "none"})
        self.assertFalse(r["ready"])
        self.assertIn("239 MB", r["next_step"])
    def _run(self, cfg, stt_texts, translate=None):
        texts = iter(stt_texts)
        def fake_stt(path, c):
            return {"text": next(texts), "engine": "fake", "warning": ""}
        with mock.patch.object(app, "stt_readiness", return_value={
                "ready": True, "engine": "fake", "provider": "sherpa-onnx",
                "model": "x", "missing": [], "next_step": "",
                "size_label": ""}), \
             mock.patch.object(app, "stt_transcribe_with_fallback", fake_stt):
            if translate is None:
                return app.run_selftest(cfg)
            with mock.patch.object(app, "translate_with_fallback",
                                   return_value=translate):
                return app.run_selftest(cfg)
    def test_verdict_translate_unset_not_model_failure(self):
        cfg = {**BASE_CFG, "translate_provider": "none",
               "cloud_endpoint": "", "fallback_order": "local_first"}
        with mock.patch.object(app, "translate_available", return_value=False):
            v = self._run(cfg, [app.SELFTEST_CASES[0]["expected"],
                                app.SELFTEST_CASES[1]["expected"]])
        self.assertEqual(v, "stt_pass_translate_unset")
        snap = app.selftest_snapshot()
        self.assertIn("不是本地模型故障", snap["steps"][-1]["detail"])
        self.assertIn("B站 AI 翻譯", snap["steps"][-1]["detail"])
    def test_verdict_all_pass_and_stt_fail(self):
        cfg = {**BASE_CFG}
        with mock.patch.object(app, "translate_available", return_value=True):
            v = self._run(cfg, [app.SELFTEST_CASES[0]["expected"],
                                app.SELFTEST_CASES[1]["expected"]],
                          translate=("我中學是便當制，買學校賣的麵包。", "cloud", ""))
        self.assertEqual(v, "all_pass")
        v = self._run(cfg, ["無關內容", "也無關"])
        self.assertEqual(v, "stt_fail")
    def test_start_conflict_and_cancel(self):
        with mock.patch.object(app.PIPE, "running", True):
            ok, msg = app.start_selftest(BASE_CFG)
        self.assertFalse(ok); self.assertIn("停止", msg)
        self.assertFalse(app.cancel_selftest())
    def test_ui(self):
        for k in ("一鍵測試本地模型", "startSelftest()", "cancelSelftest()",
                  "/api/selftest/start", "/api/selftest/status"):
            self.assertIn(k, app.HTML)

class TestCloud(unittest.TestCase):
    def test_index_save_readback_overview(self):
        cfg = app.set_index_translate(BASE_CFG, True)
        self.assertTrue(app.is_index_translate(cfg))
        self.assertIn("cloud", app.fallback_sequence(cfg))
        ov = app.engine_overview(cfg)["translate"]
        self.assertIn("Index-Translate", ov["engine"])
        self.assertFalse(ov["needs_download"])
        off = app.set_index_translate(cfg, False)
        self.assertNotIn("cloud", app.fallback_sequence(off))
    def test_412_plain(self):
        err = app.HttpStatusError(412, "x")
        self.assertIn("412", str(err))

class TestFlip(unittest.TestCase):
    def test_ui(self):
        for k in ("playerStage", "fsFlipBtn", "toggleFsFlip()",
                  "ailt_fs_flip", "fsFlip?-90:90", "fsFlip?180:0", "⇋ 翻面"):
            self.assertIn(k, app.HTML)

YT_FIXTURE = {"contents": [
    {"commentThreadRenderer": {
        "commentViewModel": {"commentViewModel": {"commentId": "c1"}},
        "replies": {"commentRepliesRenderer": {"contents": [
            {"continuationItemRenderer": {"continuationEndpoint":
                {"continuationCommand": {"token": "reply-tok"}}}}]}}}},
    {"commentEntityPayload": {
        "properties": {"commentId": "c1",
                       "content": {"content": "すごい動画！"},
                       "publishedTime": "2 天前"},
        "author": {"displayName": "@fan", "isCreator": False},
        "toolbar": {"likeCountNotliked": "123", "replyCount": "4"}}},
    {"commentsHeaderRenderer": {
        "countText": {"runs": [{"text": "1,234 則留言"}]},
        "sortFilterSubMenuRenderer": {"subMenuItems": [
            {"title": "熱門", "serviceEndpoint":
                {"continuationCommand": {"token": "hot-tok"}}},
            {"title": "最新", "serviceEndpoint":
                {"continuationCommand": {"token": "new-tok"}}}]}}},
    {"continuationItemRenderer": {"continuationEndpoint":
        {"continuationCommand": {"token": "next-tok"}}}}]}

BILI_FIXTURE = {"code": 0, "data": {
    "top_replies": [{"rpid": 1, "member": {"uname": "UP主"}, "like": 99,
                     "rcount": 2, "ctime": 1700000000,
                     "content": {"message": "置頂留言"}}],
    "replies": [{"rpid": 2, "member": {"uname": "觀眾"}, "like": 5,
                 "rcount": 0, "ctime": 1700000100,
                 "content": {"message": "这个视频太好了"}}],
    "cursor": {"next": 3, "all_count": 42, "is_end": False,
               "name": "热门评论"}}}

class TestComments(unittest.TestCase):
    def test_parse_youtube(self):
        page = app.parse_youtube_comments(YT_FIXTURE)
        self.assertEqual(len(page["comments"]), 1)
        c = page["comments"][0]
        self.assertEqual(c["author"], "@fan")
        self.assertEqual(c["likes"], "123")
        self.assertEqual(c["reply_count"], 4)
        self.assertEqual(c["replies_token"], "reply-tok")
        self.assertEqual(page["next_token"], "next-tok")
        self.assertEqual(page["sort_tokens"], {"hot": "hot-tok", "new": "new-tok"})
        self.assertIn("1,234", page["total_label"])
    def test_parse_bilibili(self):
        page = app.parse_bilibili_comments(BILI_FIXTURE)
        self.assertEqual(len(page["comments"]), 2)
        self.assertTrue(page["comments"][0]["pinned"])
        self.assertEqual(page["next_cursor"], 3)
        self.assertEqual(page["all_count"], 42)
    def test_translate_batch_simplified_traditional(self):
        comments = [{"text": "这个视频太好了"}, {"text": "這個影片太好了"},
                    {"text": "すごい動画！"}, {"text": "すごい動画！"}]
        calls = []
        def fake_chat(messages, cfg):
            calls.append(messages)
            return "1. 這個影片太好了"
        out, info = app.translate_comments(
            comments, {**BASE_CFG}, chat_fn=fake_chat)
        self.assertEqual(out[0]["translated"], "這個影片太好了")
        self.assertNotIn("translated", out[1])
        self.assertEqual(out[2]["translated"], "這個影片太好了")
        self.assertEqual(out[3]["translated"], out[2]["translated"])
        self.assertEqual(len(calls), 1)
    def test_translate_unset_keeps_original(self):
        out, info = app.translate_comments(
            [{"text": "hello world this is a comment"}],
            {**BASE_CFG, "translate_provider": "none", "cloud_endpoint": ""})
        self.assertNotIn("translated", out[0])
        self.assertIn("原文", info["note"])
    def test_twitch_na(self):
        page = app.video_comments("twitch", BASE_CFG, url="https://twitch.tv/x")
        self.assertEqual(page["status"], "na")
        self.assertIn("聊天室", page["note"])
    def test_ui(self):
        for k in ("commentsCard", "loadComments(true)", "載入更多留言",
                  "toggleCommentsLang()", "loadCommentReplies",
                  "/api/comments", "Twitch 沒有影片留言區"):
            self.assertIn(k, app.HTML)

class TestExtensionComments(unittest.TestCase):
    def test_plugin_shape_and_anonymous(self):
        seen = {}
        def fake_comments(aid, sort="hot", next_cursor=None, ps=20,
                          use_cookie=True):
            seen.update(aid=aid, sort=sort, use_cookie=use_cookie)
            return app.parse_bilibili_comments(BILI_FIXTURE) | {
                "status": "ok", "note": ""}
        with mock.patch.object(app, "bilibili_comments", fake_comments):
            d = app.extension_comments(
                {"platform": "bilibili", "url": "https://www.bilibili.com/video/BV1xx",
                 "bvid": "", "aid": "12345", "sort": "hot"})
        self.assertTrue(d["ok"]); self.assertFalse(d["closed"])
        self.assertEqual(seen, {"aid": "12345", "sort": "hot", "use_cookie": False})
        c = d["comments"][0]
        for k in ("id", "platform", "author", "text", "timeLabel",
                  "likeLabel", "replyLabel", "pinned"):
            self.assertIn(k, c)
        self.assertTrue(c["pinned"])
        self.assertEqual(d["next_cursor"], 3)
        self.assertEqual(d["all_count"], 42)
    def test_bvid_resolve_and_sort_new(self):
        with mock.patch.object(app, "resolve_bilibili",
                               return_value={"kind": "video", "aid": 777}), \
             mock.patch.object(app, "bilibili_comments",
                               return_value={"comments": [], "status": "empty",
                                             "note": "無留言",
                                             "next_cursor": None,
                                             "all_count": 0}) as m:
            d = app.extension_comments(
                {"platform": "bilibili", "bvid": "BV1xx", "aid": "",
                 "sort": "new", "next_cursor": 9})
        self.assertEqual(d["aid"], 777)
        self.assertEqual(m.call_args.kwargs["sort"], "new")
        self.assertEqual(m.call_args.kwargs["next_cursor"], 9)
        self.assertFalse(m.call_args.kwargs["use_cookie"])
    def test_bad_platform_and_missing_id(self):
        with self.assertRaises(ValueError):
            app.extension_comments({"platform": "youtube"})
        with self.assertRaises(ValueError):
            app.extension_comments({"platform": "bilibili"})
    def test_route_and_cors(self):
        src = Path(app.__file__).read_text(encoding="utf-8")
        self.assertIn('"/api/extension/comments"', src)
        self.assertIn("extension_comments(body)", src)
        self.assertIn("error_code", src)

class TestLoginAudit(unittest.TestCase):
    def test_no_dead_buttons(self):
        for k in ("expandSearch();document.getElementById('platform').value='twitch'",
                  "Twitch 登入狀態讀取失敗",
                  "瀏覽器擋下了自動開啟的授權頁",
                  "chatLoginSendInfo()", "③ 登入發言（各平台狀態與下一步）",
                  "還沒有載入 Bilibili 影片",
                  "copyAndOpenOfficial()", "QR 掃碼登入 Bilibili"):
            self.assertIn(k, app.HTML)

class TestBiliQr(unittest.TestCase):
    def setUp(self):
        app._bili_session_clear()
        app._bili_qr_pending.update(key="", expires_at=0)
    def tearDown(self):
        app._bili_session_clear()
        app._bili_qr_pending.update(key="", expires_at=0)
    def test_qr_svg(self):
        svg = app._bili_qr_svg("https://passport.bilibili.com/x/passport-login/web/qrcode/generate?x=" + "a" * 80)
        self.assertIn("<svg", svg); self.assertIn("viewBox", svg)
    def test_poll_states(self):
        for code, want in [(86101, "waiting_scan"), (86090, "waiting_confirm"),
                           (86038, "expired")]:
            app._bili_qr_pending.update(key="k",
                                        expires_at=app.time.time() + 100)
            body = json.dumps({"code": 0, "data": {"code": code}}).encode()
            with mock.patch.object(app, "_bili_http",
                                   return_value=(200, {}, body)):
                d = app.bilibili_qr_poll()
            self.assertEqual(d["status"], want)
            self.assertTrue(d["message"])
    def test_poll_success_storage_masking_logout(self):
        app._bili_qr_pending.update(key="k", expires_at=app.time.time() + 100)
        body = json.dumps({"code": 0, "data": {
            "code": 0, "refresh_token": "rt",
            "url": "https://www.bilibili.com/?SESSDATA=secret-sess"
                   "&bili_jct=secret-jct&DedeUserID=42"}}).encode()
        headers = {"_set_cookie": ["SESSDATA=secret-sess; Path=/; HttpOnly",
                                   "bili_jct=secret-jct; Path=/"]}
        with mock.patch.object(app, "_bili_http",
                               return_value=(200, headers, body)), \
             mock.patch.object(app, "bilibili_account",
                               return_value={"logged_in": True,
                                             "uname": "測試帳號", "mid": "42"}):
            d = app.bilibili_qr_poll()
        self.assertEqual(d["status"], "done")
        self.assertNotIn("secret-sess", json.dumps(d))
        st = app.bilibili_auth_status()
        self.assertTrue(st["logged_in"])
        self.assertNotIn("secret", json.dumps(st))
        self.assertIn("SESSDATA=secret-sess", app.bilibili_cookie_header())
        self.assertNotIn("secret-sess",
                         json.dumps(app.export_config(BASE_CFG)))
        out = app.bilibili_logout()
        self.assertTrue(out["ok"])
        self.assertFalse(app.bilibili_auth_status()["logged_in"])
        self.assertEqual(app.bilibili_cookie_header(), "")
    def test_cookie_only_bilibili_host(self):
        app._bili_session_save({"cookies": {"SESSDATA": "s", "bili_jct": "j"},
                                "saved_at": 0, "uname": "", "mid": ""})
        seen = {}
        class FakeResp:
            status = 200
            import email.message as _em
            headers = _em.Message()
            def read(self): return b"{}"
            def __enter__(self): return self
            def __exit__(self, *a): return False
        def fake_open(req, timeout=0):
            seen[req.full_url] = req.headers.get("Cookie")
            return FakeResp()
        with mock.patch.object(app.urllib.request, "build_opener") as bo:
            bo.return_value.open = fake_open
            with mock.patch.object(app, "_bili_throttle", lambda: None):
                app._bili_http("https://api.bilibili.com/x",
                               cookie=app.bilibili_cookie_header())
                app._bili_http("https://example.com/x",
                               cookie=app.bilibili_cookie_header())
        self.assertIn("SESSDATA=s", seen["https://api.bilibili.com/x"])
        self.assertIsNone(seen["https://example.com/x"])
    def test_post_requires_login_and_csrf(self):
        with self.assertRaises(app.BilibiliError):
            app.bilibili_post_comment(1, "hi")
        with self.assertRaises(app.BilibiliError):
            app.bilibili_post_danmaku(1, "hi")
    def test_expired_verify_clears(self):
        app._bili_session_save({"cookies": {"SESSDATA": "s"},
                                "saved_at": 0, "uname": "x", "mid": "1"})
        with mock.patch.object(app, "bilibili_account",
                               return_value={"logged_in": False,
                                             "uname": "", "mid": ""}):
            st = app.bilibili_auth_status(verify=True)
        self.assertTrue(st["expired"])
        self.assertFalse(app.bilibili_auth_status()["logged_in"])
    def test_ui_risk_disclosure(self):
        for k in ("biliQrStart()", "biliQrPoll", "重新產生 QR",
                  "passport 為非官方文件端點", "DPAPI",
                  "預覽確認發留言", "預覽確認發彈幕"):
            self.assertIn(k, app.HTML)

if __name__ == "__main__":
    unittest.main()
