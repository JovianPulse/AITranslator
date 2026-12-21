import os, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest import mock

os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-test142-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def make_ffmpeg_zip(path, with_license=True):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("ffmpeg-n9.1-latest-win64-lgpl-shared-9.1/bin/ffmpeg.exe", b"exe")
        z.writestr("ffmpeg-n9.1-latest-win64-lgpl-shared-9.1/bin/ffprobe.exe", b"exe")
        z.writestr("ffmpeg-n9.1-latest-win64-lgpl-shared-9.1/bin/ffplay.exe", b"exe")
        z.writestr("ffmpeg-n9.1-latest-win64-lgpl-shared-9.1/bin/avcodec-63.dll", b"dll")
        z.writestr("ffmpeg-n9.1-latest-win64-lgpl-shared-9.1/doc/ffmpeg.html", b"doc")
        if with_license:
            z.writestr("ffmpeg-n9.1-latest-win64-lgpl-shared-9.1/LICENSE.txt",
                       "GNU LESSER GENERAL PUBLIC LICENSE\nVersion 3")
    return path


class TestV142FfmpegLicense(unittest.TestCase):
    def test_version_and_download_source_is_lgpl(self):
        self.assertEqual(app.VERSION, "1.6.10")
        url = app.DOWNLOADS["ffmpeg"]["url"]
        self.assertIn("FFmpeg-Builds", url)
        self.assertIn("win64-lgpl-shared", url)
        self.assertNotIn("gyan", url)
        self.assertNotIn("essentials", url)
        self.assertEqual(app.FFMPEG_BUILD["license"], "LGPL-3.0-or-later")

    def test_classify_builds(self):
        self.assertEqual(app.classify_ffmpeg_version_output(
            "ffmpeg version 8.1-essentials_build-www.gyan.dev\n"
            "configuration: --enable-gpl --enable-version3 --enable-libx264"), "gpl")
        self.assertEqual(app.classify_ffmpeg_version_output(
            "ffmpeg version n9.1\nconfiguration: --enable-version3 --enable-shared "
            "--disable-libx264 --disable-libx265"), "lgpl")
        self.assertEqual(app.classify_ffmpeg_version_output(
            "configuration: --enable-nonfree --enable-libfdk-aac"), "nonfree")
        self.assertEqual(app.classify_ffmpeg_version_output(""), "unknown")

    def test_extract_keeps_license_dll_and_build_info(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            r = app.extract_ffmpeg_archive(make_ffmpeg_zip(td / "ff.zip"), td / "tools")
            names = sorted(p.name for p in (td / "tools").iterdir())
            self.assertIn("ffmpeg.exe", names)
            self.assertIn("ffprobe.exe", names)
            self.assertIn("avcodec-63.dll", names)          # shared 版 DLL 必須同目錄
            self.assertNotIn("ffplay.exe", names)           # 不需要的播放器不解
            self.assertIn("ffmpeg-LICENSE.txt", names)      # 授權檔保留、不丟棄
            self.assertIn("ffmpeg-BUILD-INFO.txt", names)
            lic = (td / "tools" / "ffmpeg-LICENSE.txt").read_text()
            self.assertIn("LESSER GENERAL PUBLIC LICENSE", lic)
            info = (td / "tools" / "ffmpeg-BUILD-INFO.txt").read_text()
            self.assertIn("LGPL-3.0-or-later", info)
            self.assertIn("ffmpeg.org", info)
            self.assertEqual(r["license_file"], str(td / "tools" / "ffmpeg-LICENSE.txt"))

    def test_extract_missing_license_refuses_without_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            tools = td / "tools"; tools.mkdir()
            (tools / "ffmpeg.exe").write_bytes(b"old-gpl")
            with self.assertRaises(RuntimeError):
                app.extract_ffmpeg_archive(
                    make_ffmpeg_zip(td / "ff.zip", with_license=False), tools)
            self.assertEqual((tools / "ffmpeg.exe").read_bytes(), b"old-gpl")

    def test_old_gpl_build_prompts_redownload_without_deleting(self):
        fake = mock.Mock(stdout="ffmpeg version 8.1-essentials_build-www.gyan.dev\n"
                                "configuration: --enable-gpl --enable-libx264\n",
                         stderr="")
        with mock.patch.object(app.subprocess, "run", return_value=fake):
            st = app.ffmpeg_status("/tools/ffmpeg.exe")
        self.assertEqual(st["license_kind"], "gpl")
        self.assertTrue(st["needs_redownload"])
        self.assertIn("重新下載 LGPL", st["notice"])
        self.assertIn("不會自動刪除", st["notice"])

    def test_lgpl_status_with_license_file(self):
        fake = mock.Mock(stdout="ffmpeg version n9.1-55\nconfiguration: "
                                "--enable-version3 --enable-shared --disable-libx264\n",
                         stderr="")
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.object(app, "TOOLS", Path(td)), \
                mock.patch.object(app.subprocess, "run", return_value=fake):
            (Path(td) / "ffmpeg-LICENSE.txt").write_text("LGPL")
            st = app.ffmpeg_status("/tools/ffmpeg.exe")
        self.assertEqual(st["license_kind"], "lgpl")
        self.assertFalse(st["needs_redownload"])
        self.assertTrue(st["license_file_exists"])
        self.assertIn("ffmpeg-LICENSE.txt", st["notice"])

    def test_third_party_notices_exist(self):
        text = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        for needle in ("FFmpeg", "LGPL-3.0-or-later", "ffmpeg-LICENSE.txt",
                       "yt-dlp", "Unlicense", "不包含"):
            self.assertIn(needle, text)

    def test_ui_and_readme_state_license(self):
        html = app.INDEX_HTML if hasattr(app, "INDEX_HTML") else Path(
            ROOT / "app.py").read_text(encoding="utf-8")
        for needle in ("下載 ffmpeg（LGPL）", "tools/ffmpeg-LICENSE.txt",
                       "THIRD_PARTY_NOTICES.md", "LGPL-3.0-or-later"):
            self.assertIn(needle, html)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("v1.6.1", readme)
        self.assertIn("win64-lgpl-shared", readme)
        self.assertIn("THIRD_PARTY_NOTICES.md", readme)
        self.assertNotIn("ffmpeg-release-essentials.zip（gyan.dev 官方", readme)


if __name__ == "__main__":
    unittest.main()
