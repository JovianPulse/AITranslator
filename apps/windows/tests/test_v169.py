"""v1.6.9：Bilibili 播放狀態查證/嵌入參數校正/無聲幻覺把關。

複現案例 BV19AngzXEaF：官方頁可播、view code 0/state 0/rights 無
付費地區標示；錯誤頁來自嵌入參數不完整（缺 aid/cid/isOutside/p），
不是影片失效。本檔 fixture 不連網。"""
import io, math, os, struct, sys, tempfile, unittest, wave
from pathlib import Path
from unittest import mock

os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v169-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

BV = "BV19AngzXEaF"
AID, CID = 115270228117861, 32650169373


def view_resp(code=0, message="OK", **data):
    d = {"bvid": BV, "aid": AID, "cid": CID, "title": "t", "state": 0,
         "duration": 696, "owner": {"name": "up"},
         "pages": [{"page": 1, "cid": CID, "part": "t", "duration": 696}],
         "rights": {"pay": 0, "ugc_pay": 0, "arc_pay": 0, "no_reprint": 0}}
    d.update(data)
    return {"code": code, "message": message, "data": d if code == 0 else None}


class TestEmbedUrl(unittest.TestCase):
    def test_official_share_format_with_aid_cid_p(self):
        url = app.bilibili_embed_url(
            {"kind": "video", "bvid": BV, "aid": AID, "cid": CID, "p": 1},
            danmaku=False)
        self.assertEqual(
            url,
            "https://player.bilibili.com/player.html?isOutside=true"
            f"&aid={AID}&bvid={BV}&cid={CID}&p=1&danmaku=0&autoplay=1")

    def test_bangumi_episode_required(self):
        url = app.bilibili_embed_url(
            {"kind": "bangumi", "episode_id": 47079, "season_id": 2161})
        self.assertIn("episodeId=47079", url)
        self.assertIn("seasonId=2161", url)
        self.assertIn("isOutside=true", url)

    def test_resolve_case_bv_corrects_wrong_cid(self):
        with mock.patch.object(app, "_bili_json",
                               return_value=view_resp()):
            info = app.resolve_bilibili(
                f"https://player.bilibili.com/player.html?bvid={BV}"
                "&cid=12345&p=99")
        self.assertEqual(info["cid"], CID)       # 錯誤 cid 被校正
        self.assertEqual(info["p"], 1)           # p 超界夾回
        self.assertEqual(info["playback"]["level"], "ok")
        self.assertIn(f"aid={AID}", info["embed"])
        self.assertIn(f"cid={CID}", info["embed"])

    def test_multi_p_cid_from_pages(self):
        resp = view_resp(pages=[
            {"page": 1, "cid": 111, "part": "a", "duration": 10},
            {"page": 2, "cid": 222, "part": "b", "duration": 10}])
        with mock.patch.object(app, "_bili_json", return_value=resp):
            info = app.resolve_bilibili(
                f"https://www.bilibili.com/video/{BV}?p=2")
        self.assertEqual(info["cid"], 222)
        self.assertIn("cid=222", info["embed"])
        self.assertIn("p=2", info["embed"])

    def test_ss_resolves_first_episode(self):
        season = {"code": 0, "message": "OK", "result": {
            "season_id": 2161, "title": "s", "rights": {},
            "episodes": [{"id": 47079, "aid": 1, "bvid": BV, "cid": 2,
                          "title": "1", "long_title": "", "badge": "",
                          "duration": 60000}]}}
        with mock.patch.object(app, "_bili_json", return_value=season):
            info = app.resolve_bilibili(
                "https://www.bilibili.com/bangumi/play/ss2161")
        self.assertEqual(info["episode_id"], 47079)
        self.assertIn("episodeId=47079", info["embed"])


class TestPlaybackStatus(unittest.TestCase):
    def test_not_found_blocked_no_embed(self):
        with mock.patch.object(
                app, "_bili_json",
                return_value={"code": -404, "message": "啥都木有",
                              "data": None}):
            info = app.resolve_bilibili(
                "https://www.bilibili.com/video/BV1xxxxxxxxx")
        self.assertEqual(info["playback"]["level"], "blocked")
        self.assertEqual(info["playback"]["category"], "not_found")
        self.assertEqual(info["embed"], "")
        self.assertFalse(info["playback"]["can_start_subtitles"])
        self.assertIn("在 Bilibili 開啟", info["playback"]["next_step"])

    def test_no_reprint_blocked_embed_but_video_ok(self):
        # 複現 BV19AngzXEaF：view code 0/state 0、no_reprint=1
        resp = view_resp(rights={"pay": 0, "no_reprint": 1})
        with mock.patch.object(app, "_bili_json", return_value=resp):
            info = app.resolve_bilibili(
                f"https://www.bilibili.com/video/{BV}/")
        self.assertEqual(info["playback"]["level"], "blocked")
        self.assertEqual(info["playback"]["category"], "no_reprint")
        self.assertEqual(info["embed"], "")
        self.assertIn("禁止轉載", info["playback"]["message"])
        self.assertIn("在 Bilibili 開啟", info["playback"]["next_step"])

    def test_region_pay_403_blocked(self):
        st = app.bilibili_playback_status(code=-403, message="地区限制")
        self.assertEqual((st["level"], st["category"]),
                         ("blocked", "region_or_pay"))

    def test_rights_flags_warn_not_block(self):
        st = app.bilibili_playback_status(
            kind="bangumi", code=0,
            rights={"area_limit": 1, "can_watch": 0}, badge="会员",
            has_episode=True)
        self.assertEqual(st["level"], "warn")
        self.assertTrue(st["can_embed"])

    def test_no_episode_and_live_offline(self):
        self.assertEqual(app.bilibili_playback_status(
            kind="bangumi", code=0, has_episode=False)["level"], "blocked")
        self.assertEqual(app.bilibili_playback_status(
            kind="live", code=0, live=False)["category"], "live_offline")

    def test_risk_warns_not_blocked(self):
        st = app.bilibili_playback_status(code=-412)
        self.assertEqual(st["level"], "warn")
        self.assertTrue(st["can_embed"])


def make_wav(seconds, amp, rate=16000, speech_seconds=None):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        frames = []
        for i in range(int(seconds * rate)):
            on = speech_seconds is None or i < speech_seconds * rate
            v = int(amp * 32768 * math.sin(2 * math.pi * 440 * i / rate)) \
                if on else 0
            frames.append(struct.pack("<h", v))
        w.writeframes(b"".join(frames))
    return buf.getvalue()


class TestHallucinationGate(unittest.TestCase):
    def test_silence_not_transcribed(self):
        stats = app.wav_speech_stats(make_wav(5, 0.0))
        self.assertEqual(stats["speech_s"], 0)
        self.assertFalse(app.chunk_has_speech(stats))

    def test_brief_click_in_silence_not_transcribed(self):
        # 5 秒塊只有 0.1 秒聲響（錯誤頁點擊/提示音）：整塊 RMS 可能
        # 過舊門檻，但語音秒數不足，不送辨識防幻覺。
        stats = app.wav_speech_stats(make_wav(5, 0.5, speech_seconds=0.1))
        self.assertLess(stats["speech_s"], app.MIN_SPEECH_SECONDS)
        self.assertFalse(app.chunk_has_speech(stats))

    def test_real_speech_passes(self):
        stats = app.wav_speech_stats(make_wav(3, 0.3))
        self.assertGreater(stats["speech_s"], 2.5)
        self.assertTrue(app.chunk_has_speech(stats))

    def test_low_confidence_segments_dropped(self):
        segs = [
            {"text": "ラオズーファーゼンチャ", "start": 0, "end": 2,
             "no_speech_prob": 0.92, "avg_logprob": -1.8},
            {"text": "今日はいい天気ですね", "start": 2, "end": 4,
             "no_speech_prob": 0.05, "avg_logprob": -0.3},
            {"text": "無信心欄位保留", "start": 4, "end": 5}]
        kept, dropped = app.filter_asr_segments(segs)
        self.assertEqual(dropped, 1)
        self.assertEqual([k["text"] for k in kept],
                         ["今日はいい天気ですね", "無信心欄位保留"])


if __name__ == "__main__":
    unittest.main()
