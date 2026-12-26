"""v1.6.21：B站登入假成功修復＋播放器登入邊界＋留言顯示修復。
fixture 不連網（真連線證據見 Release 說明）。"""
import json, os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v1621-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

BASE_CFG = dict(app.DEFAULTS)
QR_BODY = json.dumps({"code": 0, "data": {
    "code": 0, "refresh_token": "rt",
    "url": "https://www.bilibili.com/?SESSDATA=secret-sess"
           "&bili_jct=secret-jct&DedeUserID=42"}}).encode()
QR_HEADERS = {"_set_cookie": ["SESSDATA=secret-sess; Path=/; HttpOnly",
                              "bili_jct=secret-jct; Path=/"]}


class TestVersion(unittest.TestCase):
    def test_version_changelog(self):
        self.assertEqual(app.VERSION, "1.6.21")
        self.assertEqual(app.CHANGELOG[0]["version"], "1.6.21")
        j = " ".join(app.CHANGELOG[0]["items"])
        for k in ("假成功", "30 秒試看", "原文先顯示", "無死按鈕"):
            self.assertIn(k, j)


class TestBiliAuthVerify(unittest.TestCase):
    def setUp(self):
        app._bili_session_clear()
        app._bili_qr_pending.update(key="k",
                                    expires_at=app.time.time() + 100)
    def tearDown(self):
        app._bili_session_clear()
        app._bili_qr_pending.update(key="", expires_at=0)

    def _poll(self, account):
        with mock.patch.object(app, "_bili_http",
                               return_value=(200, QR_HEADERS, QR_BODY)), \
             mock.patch.object(app, "bilibili_account",
                               return_value=account):
            return app.bilibili_qr_poll()

    def test_poll_verify_fail_no_fake_success(self):
        d = self._poll({"logged_in": False, "uname": "", "mid": ""})
        self.assertEqual(d["status"], "error")
        self.assertIn("不認", d["message"])
        self.assertEqual(app.bilibili_cookie_header(), "")  # 已清除
        self.assertEqual(d["auth"]["state"], "logged_out")
        self.assertNotIn("secret", json.dumps(d))

    def test_poll_unverified_not_done(self):
        d = self._poll({"logged_in": None, "uname": "", "mid": "",
                        "error": "查不到帳號狀態（網路/風控）"})
        self.assertEqual(d["status"], "unverified")
        self.assertIn("不宣稱登入成功", d["message"])
        self.assertEqual(d["auth"]["state"], "unverified")
        self.assertFalse(d["auth"]["verified"])

    def test_poll_verified_done_with_account(self):
        d = self._poll({"logged_in": True, "uname": "測試帳號",
                        "mid": "42"})
        self.assertEqual(d["status"], "done")
        self.assertIn("測試帳號", d["message"])
        self.assertEqual(d["auth"]["state"], "logged_in")
        self.assertTrue(d["auth"]["verified"])

    def test_status_states(self):
        self.assertEqual(app.bilibili_auth_status()["state"], "logged_out")
        app._bili_session_save({"cookies": {"SESSDATA": "s"},
                                "saved_at": 0, "uname": "x", "mid": "1"})
        st = app.bilibili_auth_status()
        self.assertEqual(st["state"], "unverified")
        self.assertFalse(st["verified"])
        with mock.patch.object(app, "bilibili_account",
                               return_value={"logged_in": None, "uname": "",
                                             "mid": "", "error": "風控"}):
            st = app.bilibili_auth_status(verify=True)
        self.assertEqual(st["state"], "unverified")
        self.assertIn("未確認", st["note"])
        self.assertNotEqual(app.bilibili_cookie_header(), "")  # 未清除
        with mock.patch.object(app, "bilibili_account",
                               return_value={"logged_in": False,
                                             "uname": "", "mid": ""}):
            st = app.bilibili_auth_status(verify=True)
        self.assertEqual(st["state"], "expired")
        self.assertTrue(st["expired"])
        self.assertEqual(app.bilibili_cookie_header(), "")

    def test_post_minus101_clears(self):
        app._bili_session_save({"cookies": {"SESSDATA": "s",
                                            "bili_jct": "j"},
                                "saved_at": 0, "uname": "x", "mid": "1"})
        body = json.dumps({"code": -101, "message": "账号未登录"}).encode()
        with mock.patch.object(app, "_bili_http",
                               return_value=(200, {}, body)):
            with self.assertRaises(app.BilibiliError) as cm:
                app.bilibili_post_comment(1, "hi")
        self.assertIn("已失效", str(cm.exception))
        self.assertEqual(app.bilibili_cookie_header(), "")

    def test_player_boundary_copy(self):
        for k in ("不會套用到嵌入播放器", "30 秒試看", "480P/360P",
                  "不假裝已登入播放器"):
            self.assertIn(k, app.BILI_LOGIN_NOTE)
        for k in ("開啟 bilibili.com 登入", "重載播放器",
                  "重新確認登入狀態", "reloadBiliPlayer()",
                  "登入狀態未確認", "loadBiliAuth(true)"):
            self.assertIn(k, app.HTML)


class TestCommentsFix(unittest.TestCase):
    def tearDown(self):
        app._bili_session_clear()

    def test_bili_parse_blank_and_dedupe(self):
        data = {"data": {"top_replies": [
                    {"rpid": 1, "member": {"uname": "a"},
                     "content": {"message": "置頂"}, "ctime": 1}],
                "replies": [
                    {"rpid": 1, "member": {"uname": "a"},
                     "content": {"message": "置頂"}, "ctime": 1},
                    {"rpid": 2, "member": {"uname": "b"},
                     "content": {"message": "  "}, "ctime": 1},
                    {"rpid": 3, "member": {"uname": "c"},
                     "content": {"message": "hello"}, "ctime": 1}],
                "cursor": {"is_end": True, "all_count": 3}}}
        page = app.parse_bilibili_comments(data)
        self.assertEqual([c["id"] for c in page["comments"]], ["1", "3"])

    def test_long_comment_not_truncated(self):
        long_text = "これは長いコメントです。" * 60  # >500 字
        seen = {}
        def fake_numbered(chunk, cfg, target, system, **kw):
            seen["chunk"] = chunk
            return ["譯文"] * len(chunk)
        cfg = {**BASE_CFG, "translate_provider": "cloud",
               "cloud_endpoint": "https://example.com/v1"}
        with mock.patch.object(app, "translate_available",
                               return_value=True), \
             mock.patch.object(app, "_numbered_translate",
                               side_effect=fake_numbered):
            out, _info = app.translate_comments(
                [{"id": "1", "text": long_text}], cfg)
        self.assertEqual(seen["chunk"][0], long_text)
        self.assertEqual(out[0]["translated"], "譯文")

    def test_video_comments_original_first(self):
        page0 = {"comments": [{"id": "1", "text": "hello"}],
                 "status": "ok", "note": ""}
        with mock.patch.object(app, "youtube_comments",
                               return_value=dict(page0)):
            page = app.video_comments(
                "youtube", BASE_CFG,
                url="https://www.youtube.com/watch?v=abc12345678",
                translate=False)
        self.assertEqual(page["comments"][0]["text"], "hello")
        self.assertTrue(page["translate"]["pending"])

    def test_bili_comments_expired_fallback_anonymous(self):
        app._bili_session_save({"cookies": {"SESSDATA": "s"},
                                "saved_at": 0, "uname": "x", "mid": "1"})
        calls = []
        def fake_signed(base, params, cookie=""):
            calls.append(cookie)
            if cookie:
                return {"code": -101, "message": "账号未登录"}
            return {"code": 0, "data": {"replies": [
                {"rpid": 9, "member": {"uname": "a"},
                 "content": {"message": "匿名留言"}, "ctime": 1}],
                "cursor": {"is_end": True, "all_count": 1}}}
        with mock.patch.object(app, "_bili_signed_json",
                               side_effect=fake_signed):
            page = app.bilibili_comments(123)
        self.assertTrue(page["auth_expired"])
        self.assertIn("已失效", page["note"])
        self.assertEqual(len(page["comments"]), 1)
        self.assertEqual(app.bilibili_cookie_header(), "")
        self.assertTrue(calls[0]); self.assertEqual(calls[1], "")

    def test_bili_comments_412_guidance_when_logged_out(self):
        app._bili_session_clear()
        with mock.patch.object(
                app, "_bili_signed_json",
                side_effect=app.BilibiliError("Bilibili 回 412", "risk")):
            with self.assertRaises(app.BilibiliError) as cm:
                app.bilibili_comments(123)
        self.assertIn("掃碼登入", str(cm.exception))

    def test_extension_shape_unchanged(self):
        page = {"comments": [{"id": "1", "author": "a", "text": "hi",
                              "time_label": "t", "likes": "3",
                              "reply_count": 2, "pinned": True,
                              "root_id": "1"}],
                "status": "ok", "note": "", "next_cursor": None,
                "all_count": 1, "mode_name": ""}
        with mock.patch.object(app, "bilibili_comments",
                               return_value=page) as bc:
            d = app.extension_comments({"platform": "bilibili",
                                        "aid": 123, "sort": "hot"})
        self.assertTrue(d["ok"])
        c = d["comments"][0]
        for k in ("id", "platform", "author", "text", "timeLabel",
                  "likeLabel", "replyLabel", "pinned"):
            self.assertIn(k, c)
        self.assertFalse(bc.call_args.kwargs["use_cookie"])  # 匿名代理

    def test_frontend_comments_fix(self):
        for k in ("translateCommentsLater", "translate:false",
                  "commentsLoading", "emptyNote", "#commentsList{",
                  "overscroll-behavior:contain", "ctext"):
            self.assertIn(k, app.HTML)

    def test_no_dead_buttons(self):
        import re
        handlers = set(re.findall(r'onclick="([A-Za-z_$][\w$]*)\(', app.HTML))
        funcs = set(re.findall(r'(?:async )?function ([A-Za-z_$][\w$]*)\(',
                               app.HTML))
        self.assertEqual(handlers - funcs, set())


if __name__ == "__main__":
    unittest.main()
