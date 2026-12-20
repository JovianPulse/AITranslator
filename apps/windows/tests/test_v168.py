"""v1.6.8：下載分清①辨識/②翻譯、停頓斷句合併、簡轉繁台灣詞彙、句尾句點。"""
import os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v168-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

CFG = {**app.DEFAULTS}
INDEX_CFG = app.apply_provider_template(dict(CFG), "bilibili-index")
INDEX_CFG["fallback_order"] = "cloud_only"
INDEX_CFG["stt_provider"] = "none"


class TestDownloadSeparation(unittest.TestCase):
    def test_cloud_translation_no_download_local_stt_not_downloaded(self):
        ov = app.engine_overview(INDEX_CFG)
        self.assertEqual(ov["translate"]["stage"], "② 文字翻譯")
        self.assertFalse(ov["translate"]["needs_download"])
        self.assertIn("不需下載模型", ov["translate"]["download_label"])
        self.assertEqual(ov["stt"]["stage"], "① 語音轉文字（辨識）")
        self.assertFalse(ov["stt"]["configured"])
        self.assertIn("不需要辨識模型", ov["stt"]["download_label"])
        purposes = {c["name"]: c["purpose"] for c in ov["components"]}
        self.assertIn("串流擷取元件", purposes["yt-dlp"])
        self.assertIn("串流擷取元件", purposes["ffmpeg"])
        self.assertIn("OCR 語言包", purposes["Tesseract"])
        self.assertEqual(len(ov["no_official_options"]), 3)

    def test_local_stt_labelled_recognition_not_translation(self):
        cfg = dict(INDEX_CFG, stt_provider="sherpa-onnx", stt_model="sensevoice")
        ov = app.engine_overview(cfg)
        self.assertTrue(ov["stt"]["needs_download"])
        self.assertIn("語音辨識模型（不是翻譯模型）", ov["stt"]["download_label"])
        self.assertIn("239 MB", ov["stt"]["download_label"])

    def test_official_captions_not_blocked_and_choose_three(self):
        official = app.recommend_subtitle_source(
            "https://youtu.be/x", INDEX_CFG,
            official_probe={"available": True, "tracks": ["ja"], "reason": "有官方字幕。"})
        self.assertEqual(official["recommended"]["kind"], "official")
        self.assertEqual(official["options"], [])
        choose = app.recommend_subtitle_source(
            "https://youtu.be/x", INDEX_CFG,
            official_probe={"available": False, "tracks": [], "reason": "無官方字幕。"})
        self.assertEqual(choose["recommended"]["kind"], "choose")
        self.assertEqual([o["kind"] for o in choose["options"]],
                         ["download_local_stt", "cloud_stt", "official_chat_only"])
        missing = app.provider_readiness(INDEX_CFG)
        self.assertTrue(any("三選一" in m and "不需下載翻譯模型" in m
                            for m in missing))


class TestSegmenter(unittest.TestCase):
    def test_japanese_particle_continuation_partial_to_final(self):
        seg = app.SentenceSegmenter()
        self.assertEqual(seg.feed("今日は", start=0, end=2, pause_after=0.9), [])
        self.assertEqual(seg.partial, "今日は")
        out = seg.feed("いい天気ですね。", start=2, end=4, pause_after=0.9)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["text"], "今日はいい天気ですね。")
        self.assertEqual(out[0]["reason"], "句末標點")

    def test_chinese_conjunction_and_short_fragment_merge(self):
        seg = app.SentenceSegmenter()
        self.assertEqual(seg.feed("因為", start=0, end=1, pause_after=0.9), [])
        out = seg.feed("今天下雨，所以", start=1, end=3, pause_after=0.9)
        self.assertEqual(out, [])
        out = seg.feed("我們在家看影片", start=3, end=5, pause_after=0.9)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["text"], "因為今天下雨，所以我們在家看影片")
        self.assertEqual(out[0]["reason"], "停頓")

    def test_pause_max_wait_and_question(self):
        seg = app.SentenceSegmenter()
        out = seg.feed("hello world", start=0, end=2, pause_after=0.9)
        self.assertEqual(out[0]["reason"], "停頓")
        seg2 = app.SentenceSegmenter()
        self.assertEqual(seg2.feed("I think that", start=0, end=3, pause_after=0.9), [])
        out = seg2.feed("this is a very long sentence without ending",
                        start=3, end=7.2, pause_after=0)
        self.assertEqual(out[0]["reason"], "最大等待上限")
        seg3 = app.SentenceSegmenter()
        out = seg3.feed("真的嗎？", start=0, end=1, pause_after=0)
        self.assertEqual(out[0]["text"], "真的嗎？")
        diag = seg3.diagnostics()
        self.assertEqual(diag["segment_pause_s"], 0.8)
        self.assertEqual(diag["segment_max_s"], 7.0)

    def test_fake_terminal_period_removed_when_merging(self):
        seg = app.SentenceSegmenter()
        seg.feed("今日は。", start=0, end=1, pause_after=0)
        out = seg.feed("いい天気ですね", start=1, end=3, pause_after=0.9)
        self.assertEqual(out[0]["text"], "今日はいい天気ですね")


class TestTraditionalAndPeriod(unittest.TestCase):
    def test_s2t_taiwan_vocab(self):
        out = app.finalize_traditional("软件视频网络维护识别下载链接", "zh-TW")
        self.assertEqual(out, "軟體影片網路維護辨識下載連結")
        self.assertEqual(app.simplified_residual(out), [])

    def test_zh_cn_not_converted_and_source_untouched(self):
        self.assertEqual(app.finalize_traditional("软件视频", "zh-CN"), "软件视频")
        cue = app.subtitle_event(0, 0, 2, "软件视频。", "軟體影片。", "asr")
        self.assertEqual(cue["source"], "软件视频。")

    def test_residual_retry_once(self):
        calls = []
        def retry():
            calls.append(1)
            return "這是軟體影片"
        # 构造仍含简体专用字且不在转换表中的输入（龘为繁简同形不用；用未收录字）
        self.assertTrue(app.simplified_residual("軟體镋"))
        out = app.finalize_traditional("软件镋", "zh-TW", retry_fn=retry)
        self.assertEqual(calls, [1])
        self.assertEqual(out, "這是軟體影片")

    def test_strip_terminal_period(self):
        self.assertEqual(app.strip_terminal_period("你好。"), "你好")
        self.assertEqual(app.strip_terminal_period("Hello."), "Hello")
        self.assertEqual(app.strip_terminal_period("真的嗎？"), "真的嗎？")
        self.assertEqual(app.strip_terminal_period("太棒了！"), "太棒了！")
        self.assertEqual(app.strip_terminal_period("等一下…"), "等一下…")
        self.assertEqual(app.strip_terminal_period("價格是 3.5"), "價格是 3.5")
        self.assertEqual(app.strip_terminal_period("U.S."), "U.S.")
        self.assertEqual(app.strip_terminal_period("3.5。"), "3.5")

    def test_subtitle_display_vs_transcript_export(self):
        cue = app.subtitle_event(0, 0, 2, "こんにちは。", "你好。", "asr")
        self.assertEqual(cue["translated"], "你好")
        self.assertEqual(cue["translated_full"], "你好。")
        self.assertEqual(cue["source_display"], "こんにちは")
        srt = app.format_srt([cue], bilingual=False)
        self.assertIn("你好。", srt)

    def test_prompts(self):
        rule = app.target_lang_rule("zh-TW")
        self.assertIn("繁體中文（台灣）", rule)
        self.assertIn("不要使用簡體字", rule)
        prompt = app.index_translate_system_prompt("zh-TW", prompt_kind="subtitle")
        self.assertIn("繁體中文（台灣）", prompt)
        self.assertIn("句尾不要加句號", prompt)
        self.assertIn("未完句不要補成完整句", prompt)


class TestContext(unittest.TestCase):
    def test_context_capped_two_and_only_new_sentence(self):
        engine = app.TranslationEngine()
        engine.context = [("a", "甲"), ("b", "乙"), ("c", "丙")]
        seen = {}
        def fake(text, src, dst, cfg, context=None, glossary=None, **kw):
            seen["context"] = context
            return "丁", "cloud", ""
        cfg = dict(CFG, context_lines=5)
        with mock.patch.object(app, "translate_with_fallback", fake):
            self.assertEqual(engine.translate("d", cfg), "丁")
        self.assertEqual(seen["context"], [("b", "乙"), ("c", "丙")])


if __name__ == "__main__":
    unittest.main()
