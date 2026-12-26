"""v1.6.7 三項精修：雙軌精修字幕、搜尋結果翻譯、Bilibili 彈幕/發言草稿。

fixture 依 2026-12-21 沙盒匿名真連線結構修剪：
- Index-Translate 精修批次（編號原文＋前後文放 system）3 句對齊保留，
  實測約 3.8 秒；「編號|原文|快速譯文」格式模型會原樣回三欄，故不用。
- 搜尋標題批次、關鍵字 zh-CN/ja/en、發言語氣三種皆實測可用。
- Bilibili 彈幕：getDanmuInfo 匿名 code 0（token+host_list）、
  WebSocket 認證 uid=0 回 code 0、DANMU_MSG 實收（暱稱遮罩、
  LOG_IN_NOTICE 明示未登入無法查看暱稱）、protover=2 zlib 可解。
Windows 真機（直連彈幕主機、雙擊、手感）待實測。
"""
import json, os, sys, tempfile, threading, unittest
import urllib.error, urllib.request, zlib
from pathlib import Path
from unittest import mock

os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v167-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

CFG = {**app.DEFAULTS}
INDEX_CFG = app.apply_provider_template(dict(CFG), "bilibili-index")
INDEX_CFG["fallback_order"] = "cloud_only"


class TestVersionAndSettings(unittest.TestCase):
    def test_version(self):
        self.assertEqual(app.VERSION, "1.6.21")
        self.assertEqual(app.CHANGELOG[0]["version"], "1.6.21")
        self.assertTrue(CFG["refine_enabled"])
        self.assertTrue(CFG["search_translate_enabled"])
        self.assertEqual(CFG["chat_send_tone"], "casual")

    def test_normalize_new_settings(self):
        cfg = app.normalize_config({**CFG, "refine_enabled": False,
                                    "chat_send_tone": "bogus",
                                    "search_translate_original": 1})
        self.assertFalse(cfg["refine_enabled"])
        self.assertEqual(cfg["chat_send_tone"], "casual")
        self.assertTrue(cfg["search_translate_original"])
        exported = app.export_config(cfg)
        self.assertIn("refine_enabled", exported)
        self.assertNotIn("cloud_key", exported)


class TestRefineGate(unittest.TestCase):
    def test_only_index_template_sends(self):
        ok, reason = app.refine_available(CFG)
        self.assertFalse(ok)
        self.assertIn("Index-Translate", reason)
        ok, _ = app.refine_available(INDEX_CFG)
        self.assertTrue(ok)
        off = {**INDEX_CFG, "refine_enabled": False}
        ok, reason = app.refine_available(off)
        self.assertFalse(ok)
        self.assertIn("已關閉", reason)

    def test_submit_off_without_index(self):
        eng = app.RefineEngine("t")
        self.assertEqual(eng.submit(1, "こんにちは", "你好", CFG,
                                    lambda *a: True), "off")
        self.assertEqual(eng.pending, [])


class TestRefineBatchAlignment(unittest.TestCase):
    def test_numbered_alignment_and_context_glossary(self):
        captured = {}

        def fake_chat(messages, cfg):
            captured["system"] = messages[0]["content"]
            captured["user"] = messages[1]["content"]
            return "1. 欸，真的假的？我推的演唱會絕對不能遲到！\n" \
                   "2. 笑死，那也太扯了吧ｗｗｗ\n3. 感謝你的Super Chat！"

        cfg = {**INDEX_CFG, "glossary_text": "推し=我推\nスパチャ=Super Chat"}
        items = [{"id": 10, "source": "えっ、マジで？推しのライブ！",
                  "fast": "咦，真的嗎？我推的演唱會"},
                 {"id": 11, "source": "草、それはやばいｗｗｗ",
                  "fast": "草，那太糟糕了www"},
                 {"id": 12, "source": "スパチャありがとう！",
                  "fast": "感謝超級留言！"}]
        out = app.refine_batch_translate(
            items, cfg,
            context_before=[("昨日は配信ありがとう", "昨天的直播謝謝")],
            context_after=[("明日も来てね", "明天也要來喔")],
            chat_fn=fake_chat)
        self.assertEqual(out[11], "笑死，那也太扯了吧ｗｗｗ")
        self.assertIn("推し→我推", captured["system"])
        self.assertIn("前文", captured["system"])
        self.assertIn("後文", captured["system"])
        self.assertIn("1. えっ", captured["user"])

    def test_misaligned_batch_retries_per_sentence(self):
        calls = []

        def fake_chat(messages, cfg):
            calls.append(messages[1]["content"])
            if "\n" in messages[1]["content"]:
                return "1. 第一句精修"  # 漏行：對齊不一致
            return "逐句精修：" + messages[1]["content"]

        items = [{"id": 1, "source": "一", "fast": "一快"},
                 {"id": 2, "source": "二", "fast": "二快"}]
        out = app.refine_batch_translate(items, INDEX_CFG, chat_fn=fake_chat)
        self.assertEqual(out[1], "第一句精修")
        self.assertEqual(out[2], "逐句精修：二")
        self.assertEqual(len(calls), 2)  # 批次 1 + 漏行逐句 1

    def test_same_as_fast_kept_fast(self):
        out = app.refine_batch_translate(
            [{"id": 1, "source": "a", "fast": "同文"}],
            INDEX_CFG, chat_fn=lambda m, c: "同文")
        self.assertEqual(out, {})

    def test_all_fail_raises_for_degrade(self):
        def boom(messages, cfg):
            raise RuntimeError("HTTP 429 rate limited")
        with self.assertRaises(RuntimeError):
            app.refine_batch_translate(
                [{"id": 1, "source": "a", "fast": "快"}],
                INDEX_CFG, chat_fn=boom)


class TestRefineEngine(unittest.TestCase):
    def make_engine(self, chat_fn):
        eng = app.RefineEngine("t")
        eng.chat_fn = chat_fn
        eng._ensure_worker = lambda: None  # 測試手動 process_once
        return eng

    def test_fast_first_then_replace_only_matching(self):
        applied = {}
        eng = self.make_engine(lambda m, c: "1. 精修一\n2. 精修二")
        for i in (1, 2):
            st = eng.submit(i, f"原文{i}", f"快速{i}", INDEX_CFG,
                            lambda idx, text, meta: applied.update(
                                {idx: text}) or True)
            self.assertEqual(st, "pending")
        self.assertEqual(applied, {})  # 快速軌不等待精修
        self.assertEqual(eng.process_once(INDEX_CFG), 2)
        self.assertEqual(applied, {1: "精修一", 2: "精修二"})
        self.assertEqual(eng.stats["refined"], 2)
        self.assertEqual(eng.stats["batches"], 1)

    def test_cache_hit_applies_immediately(self):
        eng = self.make_engine(lambda m, c: "精修文")
        eng.submit(1, "原文", "快速", INDEX_CFG, lambda *a: True)
        eng.process_once(INDEX_CFG)
        applied = {}
        st = eng.submit(2, "原文", "快速", INDEX_CFG,
                        lambda idx, text, meta: applied.update({idx: text})
                        or True)
        self.assertEqual(st, "cached")
        self.assertEqual(applied, {2: "精修文"})
        self.assertEqual(eng.stats["cache_hits"], 1)

    def test_rate_limit_degrades_and_drops_queue(self):
        def boom(messages, cfg):
            raise RuntimeError("HTTP 412")
        eng = self.make_engine(boom)
        for i in range(3):
            eng.submit(i, f"原文{i}", f"快速{i}", INDEX_CFG,
                       lambda *a: True)
        import time as _t; eng.process_once(INDEX_CFG, now=_t.time())
        st = eng.status(INDEX_CFG)
        self.assertFalse(st["available"])
        self.assertIn("降載", st["reason"])
        self.assertEqual(eng.pending, [])
        self.assertEqual(eng.submit(9, "新", "快", INDEX_CFG,
                                    lambda *a: True), "degraded")

    def test_queue_cap_drops_oldest_keeps_priority(self):
        eng = self.make_engine(lambda m, c: "x")
        for i in range(app.REFINE_MAX_PENDING):
            eng.submit(i, f"原文{i}", "快", INDEX_CFG, lambda *a: True)
        eng.submit(999, "重要", "快", INDEX_CFG, lambda *a: True,
                   priority=True)
        self.assertEqual(len(eng.pending), app.REFINE_MAX_PENDING)
        self.assertTrue(any(p["id"] == 999 for p in eng.pending))
        self.assertGreaterEqual(eng.stats["dropped"], 1)

    def test_target_lang_source_not_sent(self):
        eng = self.make_engine(lambda m, c: "x")
        self.assertEqual(eng.submit(1, "你好世界", "你好世界", INDEX_CFG,
                                    lambda *a: True), "off")


class TestPipelineRefineApply(unittest.TestCase):
    def test_apply_replaces_matching_cue_keeps_fast(self):
        pipe = app.Pipeline()
        cue = app.subtitle_event(0, 0, 5, "こんにちは", "你好", "local")
        pipe.cues = [cue]
        self.assertTrue(pipe._apply_refined(0, "大家好呀",
                                            {"source": "こんにちは"}))
        self.assertEqual(cue["translated"], "大家好呀")
        self.assertEqual(cue["fast_translated"], "你好")
        self.assertEqual(cue["refine_status"], "refined")
        self.assertEqual(cue["refine_engine"], "Index-Translate 精修")
        # 原文不符（換場次）不錯位套用
        self.assertFalse(pipe._apply_refined(0, "錯位", {"source": "別句"}))
        self.assertEqual(cue["translated"], "大家好呀")

    def test_submit_window_caps_and_skips_refined(self):
        pipe = app.Pipeline()
        pipe.cues = [app.subtitle_event(i, i * 5, i * 5 + 5, f"原文{i}",
                                        f"快速{i}", "official")
                     for i in range(40)]
        pipe.cues[0]["refine_status"] = "refined"
        with mock.patch.object(app.REFINE_SUBTITLE, "submit",
                               return_value="pending") as sub:
            out = pipe.submit_refine_window(list(range(40)), INDEX_CFG)
        self.assertLessEqual(sub.call_count, 30)
        self.assertEqual(out["submitted"], sub.call_count)


class TestSearchTranslate(unittest.TestCase):
    RESULTS = [
        {"platform": "bilibili", "id": "BV1", "title": "【原神】游戏版本前瞻直播",
         "channel": "小明的游戏日常", "description": "本期视频看新角色技能演示",
         "url": "https://www.bilibili.com/video/BV1"},
        {"platform": "bilibili", "id": "BV2", "title": "【原神】游戏版本前瞻直播",
         "channel": "另一位UP主", "description": "",
         "url": "https://www.bilibili.com/video/BV2"},
        {"platform": "youtube", "id": "x", "title": "今日の配信まとめ",
         "channel": "配信者", "description": "アーカイブです",
         "url": "https://www.youtube.com/watch?v=x"},
    ]

    def setUp(self):
        app._search_translate_cache.clear()

    def test_batch_dedupe_convert_and_cache(self):
        calls = []

        def fake_chat(messages, cfg):
            calls.append(messages[1]["content"])
            lines = messages[1]["content"].splitlines()
            return "\n".join(f"{i + 1}. 譯文{i + 1}"
                             for i in range(len(lines)))

        out, info = app.translate_search_results(
            self.RESULTS, INDEX_CFG, chat_fn=fake_chat)
        # 簡中標題/簡介/頻道本地轉繁，不送供應商；日文送批次
        self.assertEqual(out[0]["title_translated"], "【原神】遊戲版本前瞻直播")
        self.assertIn("影片", out[0]["description_translated"])
        self.assertEqual(out[2]["title_translated"], "譯文1")
        self.assertEqual(info["batches"], 1)
        self.assertGreaterEqual(info["converted_fields"], 3)
        self.assertGreaterEqual(info["deduped"], 1)  # 重複標題去重
        self.assertEqual(out[0]["title"], "【原神】游戏版本前瞻直播")  # 原文保留
        # 第二次全快取/轉換，不再送批次
        out2, info2 = app.translate_search_results(
            self.RESULTS, INDEX_CFG, chat_fn=fake_chat)
        self.assertEqual(info2["batches"], 0)
        self.assertGreaterEqual(info2["cache_hits"], 1)
        self.assertEqual(len(calls), 1)

    def test_failure_keeps_original(self):
        def boom(messages, cfg):
            raise RuntimeError("offline")
        out, info = app.translate_search_results(
            [{"platform": "youtube", "id": "y", "title": "今日の配信",
              "channel": "", "description": "", "url": "u"}],
            INDEX_CFG, chat_fn=boom)
        self.assertNotIn("title_translated", out[0])
        self.assertIn("保留原文", info["note"])

    def test_disabled_and_no_provider(self):
        out, info = app.translate_search_results(
            self.RESULTS, {**INDEX_CFG, "search_translate_enabled": False})
        self.assertIn("已關閉", info["note"])
        out, info = app.translate_search_results(self.RESULTS, CFG)
        self.assertIn("尚未設定翻譯供應商", info["error"])
        self.assertEqual(out[0]["title"], self.RESULTS[0]["title"])

    def test_bilibili_search_description_field(self):
        resp = {"data": {"result": [{
            "bvid": "BV1xx411c7mD", "title": "標<em class=\"keyword\">題</em>",
            "author": "UP主", "description": "簡介<em>文字</em>",
            "duration": "1:00", "play": 100, "typename": "遊戲"}]}}
        out = app.parse_bilibili_search(resp, "video")
        self.assertEqual(out[0]["description"], "簡介文字")
        live = {"data": {"result": {"live_room": [{
            "roomid": 6, "title": "直播標題", "uname": "主播",
            "live_status": 1, "online": 10, "cate_name": "遊戲"}],
            "live_user": []}}}
        out = app.parse_bilibili_search(live, "live")
        self.assertEqual(out[0]["description"], "遊戲")


class TestKeywordAndDraft(unittest.TestCase):
    def test_keyword_preview_not_replacing(self):
        with mock.patch.object(
                app, "translate_with_fallback",
                return_value=("虚拟主播 歌回", "cloud", "")):
            out = app.translate_search_keyword("虛擬主播 歌回", "zh-CN",
                                               INDEX_CFG)
        self.assertEqual(out["original"], "虛擬主播 歌回")
        self.assertEqual(out["translated"], "虚拟主播 歌回")
        self.assertIn("不", out["note"])
        with self.assertRaises(ValueError):
            app.translate_search_keyword("x", "ko", INDEX_CFG)
        # 同語言捷徑不打網路：須用可偵測為 ja 的字串（「歌枠」偵測為
        # zh-TW，曾未 mock 打真 Index API，服務 504 即爆 CI）
        self.assertEqual(app.detect_chat_lang("カラオケ"), "ja")
        with mock.patch.object(app, "translate_with_fallback",
                               side_effect=AssertionError("不應打網路")):
            same = app.translate_search_keyword("カラオケ", "ja", INDEX_CFG)
        self.assertEqual(same["translated"], "カラオケ")
        self.assertEqual(same["engine"], "")

    def test_draft_tones(self):
        captured = {}

        def fake_cloud(messages, cfg, timeout=None, purpose="translate"):
            captured["system"] = messages[0]["content"]
            return "皆さん、こんにちは！"

        with mock.patch.object(app, "_cloud_chat", fake_cloud):
            for tone, label in (("polite", "禮貌"), ("casual", "口語"),
                                ("fan", "粉絲聊天")):
                out = app.draft_translate("大家好！", "zh-TW", "ja", tone,
                                          INDEX_CFG)
                self.assertEqual(out["tone_label"], label)
                self.assertIn(label, captured["system"])
                self.assertIn("不會自動送出", out["note"])
                self.assertEqual(out["via"], "index-translate")


class TestDanmakuProtocol(unittest.TestCase):
    def test_packet_roundtrip_and_zlib_batch(self):
        inner = app.danmaku_packet(5, json.dumps(
            {"cmd": "DANMU_MSG",
             "info": [[0, 1, 25, 16772431, 1797787950216, 0, 0, "abc123"],
                      "你說我聽聽", [0, "紅***"]]}))
        batch = app.danmaku_packet(5, zlib.compress(inner), proto=2)
        events, rest = app.parse_danmaku_packets(batch + inner[:10])
        self.assertEqual(len(events), 1)
        self.assertEqual(rest, inner[:10])
        msg = app.parse_danmaku_event(json.loads(events[0]["body"]))
        self.assertEqual(msg["text"], "你說我聽聽")
        self.assertEqual(msg["author"], "紅***")  # 未登入暱稱官方遮罩
        self.assertEqual(msg["platform"], "bilibili")
        self.assertFalse(msg["priority"])

    def test_superchat_priority_and_ignored_events(self):
        msg = app.parse_danmaku_event(
            {"cmd": "SUPER_CHAT_MESSAGE",
             "data": {"id": 1, "message": "加油！",
                      "user_info": {"uname": "粉絲"}}})
        self.assertTrue(msg["priority"])
        self.assertEqual(msg["kind"], "superchat_bili")
        self.assertIsNone(app.parse_danmaku_event(
            {"cmd": "INTERACT_WORD_V2", "data": {}}))
        self.assertIsNone(app.parse_danmaku_event(
            {"cmd": "LOG_IN_NOTICE", "data": {"notice_msg": "x"}}))

    def test_ws_frame_encode_parse_fragmentation(self):
        parser = app._WSFrameParser()

        def server_frame(payload, opcode, fin):
            return bytes([(0x80 if fin else 0) | opcode, len(payload)]) \
                + payload
        frames = parser.feed(server_frame(b"hel", 2, False)
                             + server_frame(b"lo", 0, True)
                             + server_frame(b"", 9, True))
        self.assertEqual(frames, [(2, b"hello"), (9, b"")])
        frame = app.ws_encode_frame(b"hello", mask_key=b"\x01\x02\x03\x04")
        self.assertEqual(app._WSFrameParser().feed(frame), [(2, b"hello")])

    def test_danmaku_info_anonymous(self):
        resp = {"code": 0, "data": {"token": "tok",
                "host_list": [{"host": "h.chat.bilibili.com",
                               "wss_port": 443, "ws_port": 2244}]}}
        with mock.patch.object(app, "_bili_signed_json",
                               return_value=resp) as signed:
            info = app.bilibili_danmaku_info(6)
        self.assertEqual(info["hosts"][0]["host"], "h.chat.bilibili.com")
        self.assertIn("getDanmuInfo", signed.call_args[0][0])

    def test_chat_start_bilibili_live_and_video_rejected(self):
        chat = app.ChatPipeline()
        with mock.patch.object(app.ChatPipeline, "_run_bilibili_danmaku",
                               lambda self: None), \
             mock.patch.object(app.ChatPipeline, "_worker_loop",
                               lambda self: None):
            session = chat.start("https://live.bilibili.com/6", CFG)
            self.assertTrue(session)
            self.assertEqual(chat.platform, "bilibili")
            self.assertEqual(chat.chat_kind, "danmaku")
            self.assertEqual(chat.channel, "6")
            snap = chat.snapshot()
            self.assertEqual(snap["source"], "Bilibili 彈幕")
            self.assertIn("refine", snap)
            chat.stop()
        with self.assertRaises(app.ChatSourceError):
            chat.start("https://www.bilibili.com/video/BV1xx411c7mD", CFG)

    def test_danmaku_ingest_decision_and_refine_submit(self):
        chat = app.ChatPipeline()
        chat.cfg = {**INDEX_CFG}
        chat.platform = "bilibili"
        line = chat.ingest({"id": "bili-1", "platform": "bilibili",
                            "author": "紅***", "text": "草www",
                            "kind": "normal", "priority": False})
        self.assertIsNotNone(line)
        self.assertIn(line["status"],
                      ("original_only", "converted", "pending"))
        ja = chat.ingest({"id": "bili-2", "platform": "bilibili",
                          "author": "あ***", "text": "今日の配信すごい",
                          "kind": "normal", "priority": False})
        chat.translate_fn = lambda text, cfg: "今天的直播好厲害"
        with mock.patch.object(app.REFINE_CHAT, "submit",
                               return_value="pending") as sub:
            chat.process_pending_once(INDEX_CFG)
        self.assertEqual(ja["status"], "translated")
        self.assertEqual(ja["fast_translated"], "今天的直播好厲害")
        self.assertEqual(ja["refine_status"], "pending")
        sub.assert_called()


class TestEndpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = app.make_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever,
                                      daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def call(self, path, body):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def test_keyword_draft_refine_endpoints(self):
        with mock.patch.object(app, "load_config", return_value=INDEX_CFG), \
             mock.patch.object(app, "translate_with_fallback",
                               return_value=("歌枠", "cloud", "")):
            code, d = self.call("/api/search/keyword-translate",
                                {"query": "歌回", "target_lang": "ja"})
        self.assertEqual(code, 200)
        self.assertEqual(d["translated"], "歌枠")
        with mock.patch.object(app, "load_config", return_value=INDEX_CFG), \
             mock.patch.object(app, "_cloud_chat",
                               return_value="ありがとう！"):
            code, d = self.call("/api/chat/draft",
                                {"text": "謝謝！", "source_lang": "zh-TW",
                                 "target_lang": "ja", "tone": "fan"})
        self.assertEqual(code, 200)
        self.assertEqual(d["tone_label"], "粉絲聊天")
        app.PIPE.cues = [app.subtitle_event(0, 0, 5, "原文", "快速",
                                            "official")]
        with mock.patch.object(app, "load_config", return_value=INDEX_CFG), \
             mock.patch.object(app.REFINE_SUBTITLE, "submit",
                               return_value="pending"):
            code, d = self.call("/api/refine/cues", {"indexes": [0]})
        self.assertEqual(code, 200)
        self.assertEqual(d["submitted"], 1)
        self.assertIn("refine", d)

    def test_search_endpoint_translates_results(self):
        app._search_translate_cache.clear()
        search_resp = {"code": 0, "data": {"numPages": 1, "result": [{
            "bvid": "BV1xx411c7mD", "title": "游戏视频", "author": "UP主",
            "description": "技能演示", "duration": "1:00", "play": 1,
            "typename": "游戏"}]}}
        with mock.patch.object(app, "load_config", return_value=INDEX_CFG), \
             mock.patch.object(app, "_bili_signed_json",
                               return_value=search_resp):
            app._bili_cache.clear()
            code, d = self.call("/api/search",
                                {"query": "原神", "platform": "bilibili",
                                 "bili_kind": "video"})
        self.assertEqual(code, 200)
        self.assertEqual(d["results"][0]["title"], "游戏视频")  # 原文保留
        self.assertEqual(d["results"][0]["title_translated"], "遊戲影片")
        self.assertIn("search_translate", d)

    def test_ui_markers(self):
        for marker in ("雙軌精修", "搜尋結果翻譯", "翻譯關鍵字預覽",
                       "用譯文搜尋", "顯示原文", "Bilibili 直播彈幕",
                       "粉絲聊天", "不會自動送出", "精修中",
                       "快速譯文", "/api/chat/draft",
                       "/api/search/keyword-translate", "/api/refine/cues"):
            self.assertIn(marker, app.HTML)


if __name__ == "__main__":
    unittest.main()
