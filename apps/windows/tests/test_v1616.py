"""v1.6.16：對話對方語音同型查證——語言參數、辨識退路、白話錯誤。
fixture 不連網、不需真模型（真模型實跑證據見 Release 說明）。"""
import os, sys, tempfile, unittest
from pathlib import Path
os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v1616-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

class TestV1616(unittest.TestCase):
    def setUp(self):
        app.clear_stt_failure_cooldown()
    def tearDown(self):
        app.clear_stt_failure_cooldown()

    def test_version_changelog(self):
        self.assertEqual(app.VERSION, "1.6.19")
        self.assertEqual(app.CHANGELOG[0]["version"], "1.6.19")
        j = " ".join(next(c for c in app.CHANGELOG if c["version"] == "1.6.16")["items"])  # v1.6.16 條目
        for k in ("tensor(int64)", "粵語", "whisper.cpp", "-l",
                  "自動退", "實際使用的辨識引擎", "診斷詳情", "對方"):
            self.assertIn(k, j)

    def test_sensevoice_language_mapping(self):
        # 我方繁中與對方日/英/韓/粵都要對到 SenseVoice 支援代碼
        for src, want in [("zh-TW", "zh"), ("zh-CN", "zh"), ("zh", "zh"),
                          ("ja", "ja"), ("en", "en"), ("ko", "ko"),
                          ("yue", "yue"), ("auto", "auto"), ("es", "auto"),
                          ("", "auto"), (None, "auto")]:
            self.assertEqual(app.sensevoice_language(src), want, src)
        entry = app.catalog_entry("sensevoice-int8")
        for lang in ("zh", "yue", "ja", "ko", "en"):
            self.assertIn(lang, entry["languages"])
        self.assertIn("yue", app.LANGS)  # 對話/語音選單可選粵語
        self.assertIn("'yue':'粵語'", app.HTML)

    def test_whisper_family_language_code(self):
        for src, want in [("zh-TW", "zh"), ("ja", "ja"), ("ko", "ko"),
                          ("en", "en"), ("yue", "yue"),
                          ("auto", None), ("", None), (None, None)]:
            self.assertEqual(app.stt_language_code(src), want, src)

    def test_whisper_cpp_cmd_has_language(self):
        cfg = {"whisper_cpp_path": "whisper-cli.exe",
               "whisper_model_path": "ggml-small.bin",
               "source_lang": "ja", "stt_threads": 4}
        cmd = app.whisper_cpp_cmd(cfg, "chunk.wav")
        self.assertEqual(cmd[cmd.index("-l") + 1], "ja")  # 對方日文明示
        cfg["source_lang"] = "zh-TW"
        cmd = app.whisper_cpp_cmd(cfg, "chunk.wav")
        self.assertEqual(cmd[cmd.index("-l") + 1], "zh")
        cfg["source_lang"] = "auto"
        cmd = app.whisper_cpp_cmd(cfg, "chunk.wav")
        self.assertEqual(cmd[cmd.index("-l") + 1], "auto")

    def test_sherpa_no_manual_tensor_and_yue_not_rejected(self):
        # 本地版不手組 ONNX tensor（空間版 int64/int32 型別錯誤不成立）
        src = Path(app.__file__).read_text(encoding="utf-8")
        self.assertIn("from_sense_voice", src)
        self.assertIn("accept_waveform(rate, samples)", src)
        self.assertNotIn("tensor(int64)", src.split("CHANGELOG")[0])
        # yue/zh 不再被語言清單擋下（會走到模型未下載/未安裝的錯誤）
        for lang in ("yue", "zh", "ja"):
            with self.assertRaises(RuntimeError) as cm:
                app.sherpa_transcribe("x.wav", {
                    "stt_model": "sensevoice-int8", "source_lang": lang})
            self.assertNotIn("不支援來源語言", str(cm.exception), lang)

    def test_stt_error_info_plain_language(self):
        info = app.stt_error_info(RuntimeError(
            "Unexpected input data type. Actual: tensor(int64), "
            "expected: tensor(int32)"))
        self.assertNotIn("tensor", info["error"])  # 原始訊息不給一般使用者
        self.assertIn("不相容", info["error"])
        self.assertTrue(info["next_step"])
        self.assertIn("tensor(int64)", info["error_detail"])  # 收進診斷
        info2 = app.stt_error_info(RuntimeError(
            "Breeze-ASR-25 只優化台灣華語＋英文，來源語言 ja 不適用"))
        self.assertIn("Breeze", info2["error"])
        self.assertIn("SenseVoice", info2["next_step"])

    def test_fallback_to_cloud_and_actual_engine(self):
        calls = []
        orig = app.stt_transcribe
        def fake(path, cfg):
            calls.append(cfg["stt_provider"])
            if cfg["stt_provider"] == "breeze-asr":
                raise RuntimeError("Breeze-ASR-25 只優化台灣華語＋英文，"
                                   "來源語言 ja 不適用")
            return "こんにちは", "ja"
        app.stt_transcribe = fake
        try:
            r = app.stt_transcribe_with_fallback("x.wav", {
                "stt_provider": "breeze-asr", "stt_model": "breeze",
                "source_lang": "ja",
                "cloud_endpoint": "https://example.invalid/v1",
                "cloud_stt_model": "whisper-1", "cloud_key": "k"})
        finally:
            app.stt_transcribe = orig
        self.assertEqual(r["text"], "こんにちは")
        self.assertTrue(r["fallback_used"])
        self.assertIn("雲端", r["engine"])  # 明示實際引擎
        self.assertIn("自動改用", r["warning"])
        self.assertEqual(calls, ["breeze-asr", "openai"])  # 每引擎只試一次

    def test_fallback_cooldown_no_retry_loop(self):
        calls = []
        orig = app.stt_transcribe
        def fake(path, cfg):
            calls.append(cfg["stt_provider"])
            if cfg["stt_provider"] == "breeze-asr":
                raise RuntimeError("boom")
            return "ok", "ja"
        app.stt_transcribe = fake
        cfg = {"stt_provider": "breeze-asr", "stt_model": "breeze",
               "source_lang": "ja",
               "cloud_endpoint": "https://example.invalid/v1",
               "cloud_stt_model": "whisper-1", "cloud_key": "k"}
        try:
            app.stt_transcribe_with_fallback("x.wav", cfg)
            calls.clear()
            r = app.stt_transcribe_with_fallback("x.wav", cfg)  # 麥克風下一塊
        finally:
            app.stt_transcribe = orig
        self.assertEqual(calls, ["openai"])  # 失敗引擎冷卻中不重打
        self.assertTrue(any(a.get("skipped") for a in r["attempts"]))

    def test_all_fail_plain_error_with_attempts(self):
        orig = app.stt_transcribe
        app.stt_transcribe = lambda p, c: (_ for _ in ()).throw(
            RuntimeError("tensor(int64) expected tensor(int32)"))
        try:
            with self.assertRaises(app.SttError) as cm:
                app.stt_transcribe_with_fallback("x.wav", {
                    "stt_provider": "sherpa-onnx",
                    "stt_model": "sensevoice-int8", "source_lang": "ja"})
        finally:
            app.stt_transcribe = orig
        info = app.stt_error_info(cm.exception)
        self.assertNotIn("tensor", info["error"])
        self.assertIn("已嘗試", info["error"])
        self.assertIn("tensor(int64)", info["error_detail"])

    def test_dialog_voice_endpoint_engine_and_plain_error(self):
        # 對話對方（ja→zh-TW）端點：成功回實際引擎；失敗回白話＋診斷分開
        import base64, json, threading, urllib.request
        orig_meta, orig_tr = app.transcribe_audio_bytes_meta, app.translate_with_fallback
        app.transcribe_audio_bytes_meta = lambda a, m, c: {
            "text": "こんにちは", "language": "ja",
            "engine": "SenseVoice（sherpa-onnx 本地）（sensevoice-int8）",
            "provider": "sherpa-onnx", "fallback_used": False,
            "warning": "", "attempts": []}
        app.translate_with_fallback = lambda *a, **k: ("你好", "test", "")
        srv = app.make_server("127.0.0.1", 0)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            body = json.dumps({
                "audio_base64": base64.b64encode(b"RIFFfake").decode(),
                "mime": "audio/wav", "source_lang": "ja",
                "target_lang": "zh-TW"}).encode()
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/dialog/voice", data=body,
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                d = json.loads(resp.read())
            self.assertEqual(d["translated"], "你好")
            self.assertIn("SenseVoice", d["stt_engine"])
            # 失敗：原始 tensor 訊息只進 error_detail
            def boom(a, m, c):
                raise app.SttError("語音辨識模型輸入格式不相容。",
                                   next_step="更新後再試",
                                   detail="tensor(int64) vs tensor(int32)")
            app.transcribe_audio_bytes_meta = boom
            try:
                urllib.request.urlopen(req, timeout=10)
                self.fail("should 502")
            except urllib.error.HTTPError as e:
                d = json.loads(e.read())
            self.assertNotIn("tensor", d["error"])
            self.assertIn("tensor(int64)", d["error_detail"])
            self.assertTrue(d["next_step"])
        finally:
            srv.shutdown()
            app.transcribe_audio_bytes_meta = orig_meta
            app.translate_with_fallback = orig_tr

    def test_frontend_plain_error_ui(self):
        h = app.HTML
        for k in ("function errHtml", "診斷詳情", "error_detail",
                  "辨識引擎：", "errHtml(e)"):
            self.assertIn(k, h)

if __name__ == "__main__":
    unittest.main()
