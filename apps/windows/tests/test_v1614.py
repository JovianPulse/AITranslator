"""v1.6.14：官方開啟＋麥克風字幕（禁止轉載/不可嵌入替代路）。

邊界：官方開啟只開官方頁，不代理/抽串流/繞限制；本地版無 WASAPI
系統音訊，實際來源瀏覽器麥克風聽喇叭聲（不要戴耳機）。無聲不送辨識。
fixture 不連網：STT/翻譯以替身注入。
"""
import io, math, os, struct, sys, tempfile, unittest, wave
from pathlib import Path
os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v1614-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

def make_wav(seconds=2.0, freq=440, amp=0.3, rate=16000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        frames = b"".join(
            struct.pack("<h", int(32767 * amp * math.sin(
                2 * math.pi * freq * i / rate)))
            for i in range(int(rate * seconds)))
        w.writeframes(frames)
    return buf.getvalue()

CFG = {"stt_provider": "faster-whisper", "stt_model": "small",
       "translate_provider": "ollama", "translate_model": "qwen",
       "translate_endpoint": "http://127.0.0.1:11434/v1",
       "source_lang": "auto", "target_lang": "zh-TW"}

class TestV1614(unittest.TestCase):
    def test_version_changelog(self):
        self.assertEqual(app.VERSION, "1.6.21")
        self.assertEqual(next(c for c in app.CHANGELOG if c["version"] == "1.6.14")["version"], "1.6.14")
        joined = " ".join(next(c for c in app.CHANGELOG if c["version"] == "1.6.14")["items"])
        for k in ("官方開啟＋麥克風字幕", "不要戴耳機", "WASAPI",
                  "無聲音不送辨識", "不繞過"):
            self.assertIn(k, joined)

    def test_offer_conditions(self):
        for cat in ("no_reprint", "region_or_pay", "no_episode",
                    "embed_params_incomplete"):
            o = app.mic_subtitle_offer({"level": "blocked", "category": cat})
            self.assertTrue(o["available"], cat)
            self.assertEqual(len(o["steps"]), 3)
            self.assertIn("官方頁播放", o["steps"][0])
            self.assertIn("開始聆聽", o["steps"][1])
        for pb in ({"level": "ok", "category": "ok"},
                   {"level": "warn", "category": "risk"},
                   {"level": "blocked", "category": "not_found"},
                   None, {}):
            self.assertFalse(app.mic_subtitle_offer(pb)["available"], pb)

    def test_system_audio_honest(self):
        st = app.system_audio_status()
        self.assertFalse(st["available"])
        self.assertIn("麥克風", st["source"])
        self.assertIn("不要戴耳機", st["note"])
        self.assertIn("不假裝有", st["label"])

    def test_mic_error_messages(self):
        self.assertIn("權限被拒絕", app.mic_error_message("NotAllowedError"))
        self.assertIn("找不到麥克風", app.mic_error_message("NotFoundError"))
        self.assertIn("占用", app.mic_error_message("NotReadableError"))
        self.assertIn("127.0.0.1", app.mic_error_message("SecurityError"))
        self.assertIn("拿不到麥克風", app.mic_error_message("WhateverError"))
        # 前端同文案
        for k in ("micErrorText", "NotAllowedError", "NotFoundError",
                  "不要戴耳機", "開始聆聽", "micSubPanel", "micLevel",
                  "/api/mic-subtitle/chunk", "/api/mic-subtitle/start",
                  "官方開啟＋麥克風字幕", "有收到聲音", "還沒收到聲音",
                  "辨識沒有回字"):
            self.assertIn(k, app.HTML)

    def test_session_state_machine(self):
        s = app.MicSubtitleSession()
        self.assertEqual(s.state, "idle")
        s.start(); self.assertEqual(s.state, "listening")
        s.stop(); self.assertEqual(s.state, "stopped")
        s.start(); s.fail("權限被拒絕")
        self.assertEqual(s.state, "error")
        self.assertEqual(s.snapshot()["error"], "權限被拒絕")

    def test_silence_not_sent_to_stt(self):
        calls = []
        orig = app.stt_transcribe
        app.stt_transcribe = lambda p, c: calls.append(p) or ("幻覺", "ja")
        try:
            sess = app.MicSubtitleSession(); sess.start()
            out = app.mic_subtitle_chunk(
                make_wav(2.0, amp=0.0), "audio/wav", dict(CFG),
                session=sess)
        finally:
            app.stt_transcribe = orig
        self.assertEqual(calls, [])  # 無聲不送辨識
        self.assertTrue(out["skipped_silence"])
        self.assertEqual(out["cues"], [])
        self.assertIn("不產生幻覺字幕", out["note"])
        self.assertEqual(sess.skipped_silence, 1)

    def test_chunk_recognize_translate_segment(self):
        orig_stt, orig_tr = app.stt_transcribe, app.translate_with_fallback
        app.stt_transcribe = lambda p, c: ("こんにちは、今日はいい天気ですね。", "ja")
        seen = {}
        def fake_tr(text, src, dst, cfg, context=None, prompt_kind="subtitle"):
            seen.update(text=text, prompt_kind=prompt_kind, context=context)
            return "你好，今天天氣真好。", "existing", ""
        app.translate_with_fallback = fake_tr
        try:
            sess = app.MicSubtitleSession(); sess.start()
            out = app.mic_subtitle_chunk(
                make_wav(2.0), "audio/wav", dict(CFG),
                pause_after=0.9, elapsed=0, session=sess)
        finally:
            app.stt_transcribe, app.translate_with_fallback = orig_stt, orig_tr
        self.assertFalse(out["skipped_silence"])
        self.assertEqual(len(out["cues"]), 1)
        cue = out["cues"][0]
        self.assertEqual(cue["translated_display"], "你好，今天天氣真好")  # 句尾不強制句點
        self.assertEqual(seen["prompt_kind"], "subtitle")
        self.assertIn("faster-whisper", out["stt_engine"])  # 實際引擎不假標籤
        self.assertTrue(out["measured"])

    def test_empty_recognition_distinguished(self):
        orig = app.stt_transcribe
        app.stt_transcribe = lambda p, c: ("", "ja")
        try:
            sess = app.MicSubtitleSession(); sess.start()
            out = app.mic_subtitle_chunk(
                make_wav(2.0), "audio/wav", dict(CFG), session=sess)
        finally:
            app.stt_transcribe = orig
        self.assertEqual(out["cues"], [])
        self.assertIn("有收到聲音，但這一塊辨識沒有回字", out["note"])
        self.assertEqual(sess.empty_results, 1)

    def test_unconfigured_engines_explicit(self):
        with self.assertRaises(RuntimeError) as cm:
            app.mic_subtitle_chunk(make_wav(1.0), "audio/wav",
                                   {"stt_provider": "none",
                                    "translate_provider": "none"})
        self.assertIn("尚未設定①", str(cm.exception))
        labels = app.mic_engine_labels({"stt_provider": "none",
                                        "translate_provider": "none"})
        self.assertFalse(labels["stt_configured"])
        self.assertFalse(labels["translate_configured"])

    def test_resolve_attaches_offer_no_reprint(self):
        orig = app._bili_json
        def fake(url, timeout=20):
            return {"code": 0, "data": {
                "bvid": "BV19AngzXEaF", "aid": 1, "cid": 2, "title": "t",
                "rights": {"no_reprint": 1},
                "pages": [{"page": 1, "cid": 2, "part": "p"}]}}
        app._bili_json = fake
        try:
            info = app.resolve_bilibili(
                "https://www.bilibili.com/video/BV19AngzXEaF/")
        finally:
            app._bili_json = orig
        self.assertEqual(info["playback"]["category"], "no_reprint")
        self.assertTrue(info["mic_subtitle"]["available"])
        self.assertEqual(info["embed"], "")  # 仍不載嵌入、不繞限制
        self.assertIn("bilibili.com", info["open_url"])

    def test_blocked_entry_html_keeps_v1613(self):
        h = app.HTML
        seg = h[h.index("async function loadPlayer"):
                h.index("async function loadPlan")]
        self.assertIn("micSubEntryHtml(d.bilibili)", seg)
        self.assertIn('id="biliPlayerFrame"', seg)  # v1.6.13 修正保留
        self.assertIn("renderBiliBar(null);renderMicSubPanel(null);", seg)

if __name__ == "__main__":
    unittest.main()
