"""v1.6.19：自動檢查更新＋一鍵下載覆蓋（保留設定）。
fixture 不連真網：版號比較、前綴過濾、同版/較低不提示、查不到狀態、
ETag 304 快取、下載大小驗證、暫存解壓驗版號、覆蓋備份/還原全用暫存模擬。
真 GitHub API 判定由建置者沙盒實跑證明，不在單元測試連網。"""
import io, json, os, sys, tempfile, unittest, urllib.error, zipfile
from pathlib import Path
os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v1619-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402


def _rel(tag, size=1000, draft=False, body="## 本版內容\n- 新功能", prerelease=True):
    return {"tag_name": tag, "draft": draft, "prerelease": prerelease, "body": body,
            "html_url": f"https://github.com/JovianPulse/AITranslator/releases/tag/{tag}",
            "assets": [{"name": f"AILiveTranslate-windows-{tag.split('-',1)[1]}.zip"
                        if tag.startswith("windows-") else "other.zip",
                        "size": size,
                        "browser_download_url":
                        "https://github.com/JovianPulse/AITranslator/releases/"
                        f"download/{tag}/AILiveTranslate-windows.zip"}]}


class FakeResp:
    def __init__(self, payload=None, status=200, etag='W/"abc"', raw=None):
        self.status = status
        self.headers = {"ETag": etag} if etag else {}
        self._buf = io.BytesIO(raw if raw is not None
                               else json.dumps(payload).encode())
    def read(self, n=-1):
        return self._buf.read(n)
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False


class TestVersion(unittest.TestCase):
    def test_version_changelog(self):
        self.assertEqual(app.VERSION, "1.6.21")
        self.assertEqual(app.CHANGELOG[0]["version"], "1.6.21")
        # v1.6.19 更新檢查條目在 CHANGELOG[2]（[0] 為 v1.6.21）
        self.assertEqual(app.CHANGELOG[2]["version"], "1.6.19")
        j = " ".join(app.CHANGELOG[2]["items"])
        for k in ("自動檢查更新", "windows-v", "ETag", "暫時查不到",
                  "確認才下載", "備份", "保留"):
            self.assertIn(k, j)

    def test_html_update_ui(self):
        h = app.HTML
        for k in ('id="updateBox"', 'id="updateCheckBtn"', 'id="updateApplyBtn"',
                  'id="updateBanner"', "版本與更新", "目前版本",
                  "上次成功檢查", "檢查更新", "下載並更新（保留設定）",
                  "/api/update/status", "/api/update/check", "/api/update/apply"):
            self.assertIn(k, h)


class TestPickLatest(unittest.TestCase):
    def test_prefix_filter_and_numeric_compare(self):
        rels = [_rel("android-v9.9.9"), _rel("windows-v1.6.9"),
                _rel("windows-v1.6.19"), _rel("extension-v9.9.9"),
                _rel("windows-v1.6.100", draft=True), _rel("windows-vbad")]
        latest = app.pick_latest_windows_release(rels)
        self.assertEqual(latest["version"], "1.6.19")  # 數字逐段比，非字串
        self.assertEqual(latest["asset"]["size"], 1000)
        self.assertIn("新功能", latest["summary"])

    def test_no_windows_release(self):
        self.assertIsNone(app.pick_latest_windows_release([_rel("android-v1.0.0")]))
        self.assertIsNone(app.pick_latest_windows_release([]))


class TestCheckForUpdate(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="ailt-upd-"))
        self.state = self.dir / "update_check.json"

    def test_update_available(self):
        rels = [_rel("windows-v1.6.18"), _rel("windows-v1.6.19", size=703765)]
        r = app.check_for_update(current="1.6.18", state_path=self.state,
                                 opener=lambda req, timeout=0: FakeResp(rels))
        self.assertTrue(r["ok"])
        self.assertEqual(r["status"], "update_available")
        self.assertTrue(r["update_available"])
        self.assertEqual(r["latest_version"], "1.6.19")
        self.assertEqual(r["asset"]["size"], 703765)
        self.assertTrue(r["last_success_at"])
        cache = json.loads(self.state.read_text(encoding="utf-8"))
        self.assertEqual(cache["etag"], 'W/"abc"')

    def test_same_or_lower_not_prompted(self):
        for cur, latest in (("1.6.19", "windows-v1.6.19"),
                            ("1.6.19", "windows-v1.6.18")):
            r = app.check_for_update(
                current=cur, state_path=self.state,
                opener=lambda req, timeout=0, t=latest: FakeResp([_rel(t)]))
            self.assertTrue(r["ok"])
            self.assertEqual(r["status"], "up_to_date")
            self.assertFalse(r["update_available"])

    def test_unknown_on_network_error_keeps_last_success(self):
        ok = app.check_for_update(
            current="1.6.19", state_path=self.state,
            opener=lambda req, timeout=0: FakeResp([_rel("windows-v1.6.19")]))
        def boom(req, timeout=0):
            raise urllib.error.URLError("offline")
        r = app.check_for_update(current="1.6.19", state_path=self.state,
                                 opener=boom)
        self.assertFalse(r["ok"])
        self.assertEqual(r["status"], "unknown")
        self.assertFalse(r["update_available"])
        self.assertIn("暫時查不到，稍後再試", r["message"])
        self.assertEqual(r["last_success_at"], ok["last_success_at"])
        self.assertIn(ok["last_success_at"], r["message"])

    def test_unknown_on_rate_limit_403(self):
        def limited(req, timeout=0):
            raise urllib.error.HTTPError(req.full_url, 403, "rate", {}, None)
        r = app.check_for_update(current="1.6.19", state_path=self.state,
                                 opener=limited)
        self.assertEqual(r["status"], "unknown")
        self.assertIn("暫時查不到", r["message"])
        self.assertNotIn("已是最新", r["message"])

    def test_etag_304_uses_cache_and_sends_if_none_match(self):
        app.check_for_update(
            current="1.6.18", state_path=self.state,
            opener=lambda req, timeout=0: FakeResp([_rel("windows-v1.6.19")]))
        seen = {}
        def not_modified(req, timeout=0):
            seen["inm"] = req.get_header("If-none-match")
            raise urllib.error.HTTPError(req.full_url, 304, "nm", {}, None)
        r = app.check_for_update(current="1.6.18", state_path=self.state,
                                 opener=not_modified)
        self.assertEqual(seen["inm"], 'W/"abc"')
        self.assertTrue(r["ok"])
        self.assertEqual(r["latest_version"], "1.6.19")
        self.assertTrue(r["update_available"])


class TestDownloadAndStage(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="ailt-dl-"))
        self.asset = {"name": "AILiveTranslate-windows-v1.6.19.zip", "size": 5,
                      "url": "https://github.com/JovianPulse/AITranslator/"
                             "releases/download/windows-v1.6.19/"
                             "AILiveTranslate-windows-v1.6.19.zip"}

    def test_size_mismatch_stops_and_deletes(self):
        with self.assertRaises(app.UpdateError) as cm:
            app.download_update_zip(
                self.asset, self.dir,
                opener=lambda req, timeout=0: FakeResp(raw=b"123"))
        self.assertIn("大小不對", str(cm.exception))
        self.assertIn("未覆蓋", str(cm.exception))
        self.assertFalse((self.dir / self.asset["name"]).exists())

    def test_size_match_ok(self):
        dest = app.download_update_zip(
            self.asset, self.dir,
            opener=lambda req, timeout=0: FakeResp(raw=b"12345"))
        self.assertEqual(dest.read_bytes(), b"12345")

    def test_bad_url_rejected(self):
        bad = dict(self.asset, url="https://example.com/x.zip")
        with self.assertRaises(app.UpdateError):
            app.download_update_zip(bad, self.dir,
                                    opener=lambda req, timeout=0: FakeResp(raw=b"12345"))

    def _make_zip(self, version):
        zp = self.dir / "pkg.zip"
        with zipfile.ZipFile(zp, "w") as zf:
            zf.writestr("AILiveTranslate/app.py", f'VERSION = "{version}"\n')
            zf.writestr("AILiveTranslate/start.bat", "@echo off\n")
        return zp

    def test_stage_verifies_version(self):
        root = app.stage_update_zip(self._make_zip("1.6.19"),
                                    self.dir / "staged", "1.6.19")
        self.assertTrue((root / "app.py").exists())
        with self.assertRaises(app.UpdateError):
            app.stage_update_zip(self._make_zip("1.6.18"),
                                 self.dir / "staged2", "1.6.19")


class TestApplyBackupRestore(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="ailt-apply-"))
        self.install = self.dir / "AILiveTranslate"
        self.data = self.install / "data"
        self.data.mkdir(parents=True)
        (self.install / "app.py").write_text('VERSION = "1.6.18"\n', encoding="utf-8")
        (self.install / "start.bat").write_text("old\n", encoding="utf-8")
        (self.data / "config.json").write_text('{"cloud_key":"SECRET"}', encoding="utf-8")
        (self.data / "twitch_auth.json").write_text('{"t":1}', encoding="utf-8")
        (self.data / "bilibili_auth.json").write_text('{"b":2}', encoding="utf-8")
        (self.data / "app.db").write_bytes(b"db")
        self.staged = self.dir / "staged"
        self.staged.mkdir()
        (self.staged / "app.py").write_text('VERSION = "1.6.19"\n', encoding="utf-8")
        (self.staged / "start.bat").write_text("new\n", encoding="utf-8")
        (self.staged / "newfile.txt").write_text("hi\n", encoding="utf-8")

    def test_apply_preserves_user_data_and_backs_up(self):
        r = app.apply_staged_update(self.staged, self.install, self.data,
                                    self.dir / "backup")
        self.assertIn('1.6.19', (self.install / "app.py").read_text(encoding="utf-8"))
        self.assertEqual((self.data / "config.json").read_text(encoding="utf-8"),
                         '{"cloud_key":"SECRET"}')
        self.assertTrue((self.install / "newfile.txt").exists())
        for name in ("config.json", "twitch_auth.json", "bilibili_auth.json", "app.db"):
            self.assertIn(name, r["backed_up"])
            self.assertTrue((self.dir / "backup" / "user_data" / name).exists())

    def test_apply_failure_restores_backup(self):
        # 讓覆蓋中途失敗：安裝目錄下 start.bat 是目錄，copy2 會失敗
        (self.install / "start.bat").unlink()
        (self.install / "start.bat").mkdir()
        (self.data / "config.json").write_text('{"cloud_key":"KEEP"}', encoding="utf-8")
        with self.assertRaises(app.UpdateError) as cm:
            app.apply_staged_update(self.staged, self.install, self.data,
                                    self.dir / "backup2")
        self.assertIn("已還原備份", str(cm.exception))
        self.assertIn('1.6.18', (self.install / "app.py").read_text(encoding="utf-8"))
        self.assertFalse((self.install / "newfile.txt").exists())
        self.assertEqual((self.data / "config.json").read_text(encoding="utf-8"),
                         '{"cloud_key":"KEEP"}')

    def test_updater_script_compiles_and_waits_pid(self):
        script = app.build_updater_script(
            self.staged, self.install, self.data, self.dir / "backup",
            4242, ["python", str(self.install / "app.py")])
        compile(script, "apply_update.py", "exec")
        self.assertIn("wait_pid", script)
        self.assertIn("4242", script)
        self.assertIn("update_result.json", script)
        self.assertIn("還原", script)


class TestEndpoints(unittest.TestCase):
    def test_apply_requires_confirm(self):
        import threading
        server = app.make_server("127.0.0.1", 0)
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            import urllib.request
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/update/apply",
                data=b"{}", headers={"Content-Type": "application/json"})
            try:
                urllib.request.urlopen(req, timeout=5)
                self.fail("should 400")
            except urllib.error.HTTPError as e:
                self.assertEqual(e.code, 400)
                self.assertIn("確認", e.read().decode())
            with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/api/update/status", timeout=5) as r:
                d = json.loads(r.read())
            self.assertIn("update", d)
            self.assertEqual(d["update"]["current_version"], "1.6.21")
        finally:
            server.shutdown()


class TestUpdateChannel(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="ailt-chan-"))
        self.state = self.dir / "update_check.json"
        self.rels = [_rel("windows-v1.6.18", prerelease=False),
                     _rel("windows-v1.6.19", prerelease=True)]

    def test_default_channel_is_prerelease(self):
        self.assertEqual(app.DEFAULTS["update_channel"], "prerelease")
        self.assertEqual(app.normalize_config({})["update_channel"], "prerelease")
        self.assertEqual(app.normalize_config(
            {"update_channel": "bogus"})["update_channel"], "prerelease")
        self.assertEqual(app.normalize_config(
            {"update_channel": "stable"})["update_channel"], "stable")

    def test_prerelease_channel_picks_highest_of_both(self):
        latest = app.pick_latest_windows_release(self.rels, "prerelease")
        self.assertEqual(latest["version"], "1.6.19")
        self.assertTrue(latest["prerelease"])

    def test_stable_channel_only_stable(self):
        latest = app.pick_latest_windows_release(self.rels, "stable")
        self.assertEqual(latest["version"], "1.6.18")
        self.assertFalse(latest["prerelease"])

    def test_stable_channel_no_stable_release(self):
        rels = [_rel("windows-v1.6.19", prerelease=True)]
        self.assertIsNone(app.pick_latest_windows_release(rels, "stable"))
        r = app.check_for_update(
            current="1.6.18", state_path=self.state, channel="stable",
            opener=lambda req, timeout=0: FakeResp(rels))
        self.assertTrue(r["ok"])
        self.assertEqual(r["status"], "no_stable_release")
        self.assertFalse(r["update_available"])
        self.assertIn("目前沒有正式版", r["message"])
        self.assertIn("全部是測試版", r["message"])
        self.assertEqual(r["channel"], "stable")

    def test_channel_check_available(self):
        r = app.check_for_update(
            current="1.6.17", state_path=self.state, channel="stable",
            opener=lambda req, timeout=0: FakeResp(self.rels))
        self.assertEqual(r["latest_version"], "1.6.18")
        self.assertTrue(r["update_available"])
        r2 = app.check_for_update(
            current="1.6.17", state_path=self.state, channel="prerelease",
            opener=lambda req, timeout=0: FakeResp(self.rels))
        self.assertEqual(r2["latest_version"], "1.6.19")

    def test_channel_ui_markers(self):
        h = app.HTML
        for k in ('id="updateChannel"', "更新頻道", "正式版（只提示正式版）",
                  "測試版（預設", "目前發布的全部是測試版",
                  "選「正式版」會查不到新版", "/api/update/channel",
                  "setUpdateChannel"):
            self.assertIn(k, h)

    def test_channel_endpoint_saves_and_rechecks(self):
        import threading, urllib.request
        orig = app.check_for_update
        app.check_for_update = lambda channel=None, **kw: {
            "ok": True, "status": "no_stable_release", "channel": channel,
            "message": "目前沒有正式版可更新", "update_available": False,
            "current_version": app.VERSION, "latest_version": "",
            "last_success_at": "", "asset": None}
        server = app.make_server("127.0.0.1", 0)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/update/channel",
                data=json.dumps({"channel": "stable"}).encode(),
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=5) as r:
                d = json.loads(r.read())
            self.assertEqual(d["channel"], "stable")
            self.assertIn("立即重新檢查", d["note"])
            # 設定存使用者設定檔（覆蓋更新備份 config.json 即保留）
            self.assertEqual(app.load_config()["update_channel"], "stable")
            bad = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/update/channel",
                data=json.dumps({"channel": "beta"}).encode(),
                headers={"Content-Type": "application/json"})
            try:
                urllib.request.urlopen(bad, timeout=5)
                self.fail("should 400")
            except urllib.error.HTTPError as e:
                self.assertEqual(e.code, 400)
        finally:
            server.shutdown()
            app.check_for_update = orig
            cfg = app.load_config(); cfg["update_channel"] = "prerelease"
            app.save_config(cfg)


if __name__ == "__main__":
    unittest.main()
