import json, os, re, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
from pathlib import Path
from unittest import mock

os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v160-test-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

CFG = {**app.DEFAULTS, "target_lang": "zh-TW"}


def msg(text, author="user", mid="", kind="normal", priority=False, emotes=None, ts=None):
    return {"id": mid, "platform": "youtube", "author": author, "text": text,
            "emotes": emotes or [], "ts": ts or time.time(),
            "kind": kind, "priority": priority}


class TestVersionAndSettings(unittest.TestCase):
    def test_version_and_defaults(self):
        self.assertEqual(app.VERSION, "1.6.18")
        self.assertIn("v1.6.1", app.HTML)
        self.assertEqual(app.CHANGELOG[0]["version"], "1.6.18")
        cfg = app.normalize_config({})
        self.assertEqual(cfg["chat_translate_mode"], "auto")
        self.assertFalse(cfg["chat_only_translated"])
        bad = app.normalize_config({"chat_translate_mode": "bogus"})
        self.assertEqual(bad["chat_translate_mode"], "auto")
        exported = app.export_config({**cfg, "cloud_key": "secret-key"})
        self.assertEqual(exported["chat_translate_mode"], "auto")
        self.assertNotIn("cloud_key", exported)


class TestLangDetection(unittest.TestCase):
    def test_detect(self):
        self.assertEqual(app.detect_chat_lang("こんにちは、今日はいい天気ですね"), "ja")
        self.assertEqual(app.detect_chat_lang("안녕하세요 반갑습니다"), "ko")
        self.assertEqual(app.detect_chat_lang("大家好，今天天氣很好"), "zh-TW")
        self.assertEqual(app.detect_chat_lang("这个软件很好用"), "zh-CN")
        self.assertEqual(app.detect_chat_lang("hello everyone, thanks for watching"), "en")
        self.assertEqual(app.detect_chat_lang("hola, gracias por esto"), "es")
        self.assertEqual(app.detect_chat_lang("สวัสดีครับ"), "th")

    def test_decision_auto(self):
        d = app.chat_translate_decision("大家好，今天天氣很好", CFG)
        self.assertFalse(d["translate"]); self.assertIn("只顯示原文", d["reason"])
        d = app.chat_translate_decision("こんにちは", CFG)
        self.assertTrue(d["translate"]); self.assertEqual(d["lang_label"], "日文")
        d = app.chat_translate_decision("这个软件很好用", CFG)
        self.assertFalse(d["translate"]); self.assertEqual(d["converted"], "這個軟體很好用")

    def test_decision_selected_and_all(self):
        cfg = {**CFG, "chat_translate_mode": "selected", "chat_translate_langs": "ja"}
        self.assertTrue(app.chat_translate_decision("こんにちは", cfg)["translate"])
        d = app.chat_translate_decision("hello everyone thanks", cfg)
        self.assertFalse(d["translate"]); self.assertIn("未選定語系", d["reason"])
        cfg = {**CFG, "chat_translate_mode": "all"}
        self.assertTrue(app.chat_translate_decision("大家好", cfg)["translate"])

    def test_pure_emoji_link_number_skip(self):
        for text in ("😀😀😀", "https://example.com/abc", "12345", "Kappa", ":wave:"):
            d = app.chat_translate_decision(text, CFG, emotes=["Kappa"])
            self.assertFalse(d["translate"], text)
        self.assertEqual(app.chat_text_kind("看這個 https://example.com 好棒"), "text")

    def test_protect_restore(self):
        protected, tokens = app.protect_chat_text(
            "見て https://example.com/x 😀 Kappa すごい", emotes=["Kappa"])
        self.assertNotIn("https://", protected)
        self.assertNotIn("Kappa", protected)
        restored = app.restore_chat_text("譯文 " + protected, tokens)
        self.assertIn("https://example.com/x", restored)
        self.assertIn("Kappa", restored)
        self.assertIn("😀", restored)


YT_HTML = """<html><script>var ytInitialData = {"contents":{"x":{"liveChatRenderer":
{"continuations":[{"reloadContinuationData":{"continuation":"CONT123","timeoutMs":5000}}]}}}};</script>
<script>var cfg={"INNERTUBE_API_KEY":"KEY123","INNERTUBE_CLIENT_VERSION":"2.20261217.11.00"};</script></html>"""


class TestYouTubeParsing(unittest.TestCase):
    def test_bootstrap(self):
        boot = app.youtube_chat_bootstrap(YT_HTML, "vid123")
        self.assertEqual(boot["api_key"], "KEY123")
        self.assertEqual(boot["continuation"], "CONT123")

    def test_bootstrap_not_live(self):
        html = YT_HTML.replace(
            '{"contents":{"x":{"liveChatRenderer":\n{"continuations":[{"reloadContinuationData":{"continuation":"CONT123","timeoutMs":5000}}]}}}}',
            '{"contents":{}}')
        html += ('<script>var ytInitialPlayerResponse = {"playabilityStatus":{"status":"OK"},'
                 '"videoDetails":{"isLiveContent":true,"title":"ended"}};var x=1;</script>')
        boot = app.youtube_chat_bootstrap(html, "vid123")
        self.assertEqual(boot["kind"], "none")
        self.assertIn("沒有公開聊天重播", boot["none_reason"])

    def test_bootstrap_members_only(self):
        html = ('<script>var ytInitialData = {"contents":{}};</script>'
                '<script>var cfg={"INNERTUBE_API_KEY":"K","INNERTUBE_CLIENT_VERSION":"2.0"};</script>'
                '<script>var ytInitialPlayerResponse = {"playabilityStatus":'
                '{"status":"UNPLAYABLE","reason":"This live stream is members-only"},'
                '"videoDetails":{"isLive":true}};var x=1;</script>')
        with self.assertRaises(app.ChatSourceError) as cm:
            app.youtube_chat_bootstrap(html, "vid123")
        self.assertIn("會員限定", str(cm.exception))
        self.assertIn("不繞", str(cm.exception))

    def test_bootstrap_bot_check_not_private(self):
        html = ('<script>var ytInitialData = {"contents":{}};</script>'
                '<script>var cfg={"INNERTUBE_API_KEY":"K","INNERTUBE_CLIENT_VERSION":"2.0"};</script>'
                '<script>var ytInitialPlayerResponse = {"playabilityStatus":'
                '{"status":"LOGIN_REQUIRED","reason":"Sign in to confirm you’re not a bot"},'
                '"videoDetails":{"isLive":true}};var x=1;</script>')
        with self.assertRaises(app.ChatSourceError) as cm:
            app.youtube_chat_bootstrap(html, "vid123")
        self.assertIn("機器人", str(cm.exception))
        self.assertNotIn("私人", str(cm.exception))

    def test_parse_live_chat(self):
        data = {"continuationContents": {"liveChatContinuation": {
            "continuations": [{"timedContinuationData":
                               {"continuation": "NEXT1", "timeoutMs": 3000}}],
            "actions": [
                {"addChatItemAction": {"item": {"liveChatTextMessageRenderer": {
                    "id": "m1", "authorName": {"simpleText": "@alice"},
                    "message": {"runs": [{"text": "こんにちは "},
                                         {"emoji": {"emojiId": "😀", "shortcuts": ["😀"]}}]},
                    "timestampUsec": "1797696368167681"}}}},
                {"addChatItemAction": {"item": {"liveChatPaidMessageRenderer": {
                    "id": "m2", "authorName": {"simpleText": "@bob"},
                    "purchaseAmountText": {"simpleText": "NT$150"},
                    "message": {"runs": [{"text": "ありがとう"}]}}}}},
                {"addChatItemAction": {"item": {"liveChatTextMessageRenderer": {
                    "id": "m3", "authorName": {"simpleText": "@mod"},
                    "authorBadges": [{"liveChatAuthorBadgeRenderer":
                                      {"icon": {"iconType": "MODERATOR"}}}],
                    "message": {"runs": [{"text": "ルールを守って"}]}}}}},
                {"addChatItemAction": {"item": {"liveChatMembershipItemRenderer": {
                    "id": "m4", "authorName": {"simpleText": "@carol"},
                    "headerSubtext": {"runs": [{"text": "メンバーになりました"}]}}}}},
                {"addBannerToLiveChatCommand": {"bannerRenderer": {
                    "liveChatBannerRenderer": {"contents": {
                        "liveChatTextMessageRenderer": {
                            "id": "m5", "authorName": {"simpleText": "@owner"},
                            "message": {"runs": [{"text": "固定メッセージ"}]}}}}}}},
            ]}}}
        messages, cont, timeout = app.parse_youtube_live_chat(data)
        self.assertEqual(cont, "NEXT1"); self.assertEqual(timeout, 3000)
        self.assertEqual(len(messages), 5)
        by_id = {m["id"]: m for m in messages}
        self.assertEqual(by_id["m1"]["text"], "こんにちは 😀")
        self.assertEqual(by_id["m1"]["emotes"], ["😀"])
        self.assertEqual(by_id["m2"]["kind"], "superchat"); self.assertTrue(by_id["m2"]["priority"])
        self.assertIn("NT$150", by_id["m2"]["text"])
        self.assertEqual(by_id["m3"]["kind"], "mod"); self.assertTrue(by_id["m3"]["priority"])
        self.assertEqual(by_id["m4"]["kind"], "member"); self.assertTrue(by_id["m4"]["priority"])
        self.assertEqual(by_id["m5"]["kind"], "pinned"); self.assertTrue(by_id["m5"]["priority"])


class TestTwitchParsing(unittest.TestCase):
    def test_privmsg_mod_and_emotes(self):
        line = ("@badges=moderator/1,subscriber/12;display-name=Alice;emotes=25:6-10;"
                "id=abc-123;mod=1;subscriber=1;tmi-sent-ts=1797696368000 "
                ":alice!alice@alice.tmi.twitch.tv PRIVMSG #somechannel :hello Kappa world")
        ev = app.parse_twitch_irc_line(line)
        self.assertEqual(ev["type"], "privmsg")
        self.assertEqual(ev["author"], "Alice")
        self.assertEqual(ev["kind"], "mod"); self.assertTrue(ev["priority"])
        self.assertEqual(ev["emotes"], ["Kappa"])
        self.assertEqual(ev["id"], "abc-123")

    def test_privmsg_subscriber_member(self):
        line = ("@badges=subscriber/3;display-name=Bob;id=x1;subscriber=1 "
                ":bob!bob@bob.tmi.twitch.tv PRIVMSG #chan :こんにちは")
        ev = app.parse_twitch_irc_line(line)
        self.assertEqual(ev["kind"], "member"); self.assertTrue(ev["priority"])

    def test_ping_notice_roomstate_clearmsg(self):
        self.assertEqual(app.parse_twitch_irc_line("PING :tmi.twitch.tv")["type"], "ping")
        ev = app.parse_twitch_irc_line(
            "@msg-id=subs_on :tmi.twitch.tv NOTICE #chan :This room is now in subscribers-only mode.")
        self.assertEqual(ev["type"], "notice"); self.assertEqual(ev["msg_id"], "subs_on")
        ev = app.parse_twitch_irc_line("@subs-only=1;slow=5 :tmi.twitch.tv ROOMSTATE #chan")
        self.assertEqual(ev["tags"]["subs-only"], "1")
        ev = app.parse_twitch_irc_line(
            "@target-msg-id=abc :tmi.twitch.tv CLEARMSG #chan :deleted text")
        self.assertEqual(ev["target_id"], "abc")

    def test_channel_from_url(self):
        self.assertEqual(app.twitch_channel_from_url("https://www.twitch.tv/Some_Channel"), "some_channel")
        self.assertEqual(app.twitch_channel_from_url("https://www.twitch.tv/directory"), "")
        self.assertEqual(app.twitch_channel_from_url("https://www.youtube.com/watch?v=x"), "")


class TestChatPipeline(unittest.TestCase):
    def make_pipe(self, fn=None):
        pipe = app.ChatPipeline()
        pipe.cfg = dict(CFG)
        pipe.platform = "youtube"
        pipe.translate_fn = fn
        return pipe

    def test_dedupe_and_merge_repeat(self):
        pipe = self.make_pipe()
        now = time.time()
        pipe.ingest(msg("草", mid="a1"), now=now)
        self.assertIsNone(pipe.ingest(msg("草", mid="a1"), now=now + 1))
        pipe.ingest(msg("草", author="other", mid="a2"), now=now + 2)
        pipe.ingest(msg("草", author="third", mid="a3"), now=now + 3)
        self.assertEqual(len(pipe.lines), 1)
        self.assertEqual(pipe.lines[0]["repeat_count"], 3)
        self.assertEqual(pipe.stats["deduped"], 1)
        self.assertEqual(pipe.stats["merged"], 2)
        result = pipe.messages_since(0)
        self.assertEqual(result["lines"][0]["repeat_count"], 3)

    def test_target_lang_original_only_and_converted(self):
        pipe = self.make_pipe()
        pipe.ingest(msg("大家好今天天氣很好", mid="z1"))
        pipe.ingest(msg("这个软件很好用", mid="z2"))
        self.assertEqual(pipe.lines[0]["status"], "original_only")
        self.assertEqual(pipe.lines[1]["status"], "converted")
        self.assertEqual(pipe.lines[1]["translated"], "這個軟體很好用")
        self.assertEqual(pipe.pending, [])

    def test_batch_translate_and_cache(self):
        calls = []
        def fake(text, cfg):
            calls.append(text)
            out = []
            for ln in text.splitlines():
                m = re.match(r"(\d+)\.\s*(.*)", ln)
                out.append(f"{m.group(1)}. 譯：{m.group(2)}" if m else "譯：" + ln)
            return "\n".join(out)
        pipe = self.make_pipe(fake)
        now = time.time()
        pipe.ingest(msg("こんにちは", mid="j1"), now=now)
        pipe.ingest(msg("ありがとう", mid="j2"), now=now)
        self.assertEqual(pipe.process_pending_once(), 2)
        self.assertEqual(len(calls), 1)  # 批次合併一次送
        self.assertEqual(pipe.lines[0]["status"], "translated")
        self.assertIn("譯：", pipe.lines[0]["translated"])
        # 同句在合併窗口外再出現：用快取，不再呼叫供應商
        pipe.ingest(msg("こんにちは", author="late", mid="j3"), now=now + 200)
        self.assertEqual(pipe.lines[-1]["status"], "translated")
        self.assertEqual(pipe.stats["cache_hits"], 1)
        self.assertEqual(len(calls), 1)

    def test_single_failure_does_not_block(self):
        def fake(text, cfg):
            if "BAD" in text:
                raise RuntimeError("provider exploded")
            return "\n".join(
                f"{m.group(1)}. OK" if (m := re.match(r"(\d+)\.", ln)) else "OK"
                for ln in text.splitlines())
        pipe = self.make_pipe(fake)
        pipe.ingest(msg("hello everyone thanks BAD", mid="f1"))
        pipe.ingest(msg("hello everyone thanks a lot", mid="f2"))
        pipe.process_pending_once()
        statuses = {l["id"]: l["status"] for l in pipe.lines}
        self.assertEqual(statuses["f1"], "failed")
        self.assertEqual(statuses["f2"], "translated")
        self.assertIn("翻譯失敗", pipe.lines[0]["note"])

    def test_no_provider_keeps_original(self):
        pipe = self.make_pipe(fn=None)
        pipe.ingest(msg("こんにちは", mid="n1"))
        pipe.process_pending_once(dict(CFG))  # DEFAULTS 無翻譯供應商
        self.assertEqual(pipe.lines[0]["status"], "no_provider")
        self.assertEqual(pipe.lines[0]["text"], "こんにちは")
        self.assertIn("還沒設定翻譯供應商", pipe.next_step)

    def test_sampling_drops_oldest_keeps_priority(self):
        pipe = self.make_pipe(fn=lambda t, c: "譯文")
        pipe.QUEUE_CAP = 3
        for i in range(5):
            pipe.ingest(msg(f"hello everyone thanks {i}", mid=f"s{i}"))
        pipe.ingest(msg("重要なお知らせ", mid="p1", kind="superchat", priority=True))
        self.assertGreaterEqual(pipe.stats["dropped"], 2)
        pending_ids = [l["id"] for l in pipe.pending]
        self.assertIn("p1", pending_ids)
        dropped = [l for l in pipe.lines if l["status"] == "skipped_sampling"]
        self.assertTrue(dropped)
        self.assertIn("抽樣略過", dropped[0]["note"])

    def test_pause_drops_incoming(self):
        pipe = self.make_pipe()
        pipe.set_paused(True)
        self.assertIsNone(pipe.ingest(msg("こんにちは", mid="pa1")))
        self.assertEqual(pipe.stats["paused_dropped"], 1)
        self.assertEqual(pipe.lines, [])


class TestChatEndpoints(unittest.TestCase):
    TOKEN = "chat-test-token"
    ORIGIN = "https://muse.example"

    @classmethod
    def setUpClass(cls):
        cls.server = app.make_server("127.0.0.1", 0, lan=True, token=cls.TOKEN)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        app.CHAT.stop()
        cls.server.shutdown()

    def setUp(self):
        app.CHAT.stop()
        app.CHAT.lines = []; app.CHAT.rev = 0; app.CHAT.index_seq = 0
        app.CHAT.session = ""; app.CHAT.cfg = dict(CFG)
        app.CHAT.translate_fn = lambda t, c: "譯文"
        cfg = app.load_config(); cfg["space_stream_enabled"] = True
        app.save_config(cfg)

    def req(self, path, headers=None, method=None, body=None):
        h = {"Origin": self.ORIGIN, "Content-Type": "application/json"}
        h.update(headers or {})
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}",
                                   data=data, headers=h, method=method)
        try:
            with urllib.request.urlopen(r, timeout=10) as resp:
                return resp.status, resp.read().decode(), resp.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode(), e.headers

    def test_local_start_invalid_platform(self):
        code, body, _ = self.req("/api/chat/start", method="POST",
                                 body={"url": "https://example.com/live.m3u8"})
        self.assertEqual(code, 400)
        self.assertIn("YouTube", json.loads(body)["error"])

    def test_extension_chat_flow(self):
        with mock.patch.object(app.ChatPipeline, "_run_youtube", lambda self: None):
            code, body, hdrs = self.req(
                "/api/extension/chat/start", {"X-Lan-Token": self.TOKEN},
                method="POST", body={"url": "https://www.youtube.com/watch?v=abc123XYZ_-"})
            self.assertEqual(code, 200, body)
            session = json.loads(body)["session_id"]
            self.assertEqual(hdrs.get("Access-Control-Allow-Origin"), self.ORIGIN)
            self.assertEqual(hdrs.get("Access-Control-Allow-Private-Network"), "true")
            app.CHAT.ingest(msg("こんにちは", mid="e1"))
            app.CHAT.process_pending_once()
            code, body, _ = self.req("/api/extension/chat/messages?since=0",
                                     {"X-Lan-Token": self.TOKEN})
            d = json.loads(body)
            self.assertEqual(code, 200)
            self.assertEqual(d["lines"][0]["translated"], "譯文")
            self.assertEqual(d["lines"][0]["lang_label"], "日文")
            self.assertIn("stats", d)
            code, body, _ = self.req("/api/extension/chat/stop",
                                     {"X-Lan-Token": self.TOKEN}, method="POST",
                                     body={"session_id": session})
            self.assertEqual(code, 200)

    def test_extension_chat_no_token_and_toggle(self):
        code, _, hdrs = self.req("/api/extension/chat/messages?since=0")
        self.assertEqual(code, 401)
        self.assertEqual(hdrs.get("Access-Control-Allow-Origin"), self.ORIGIN)
        cfg = app.load_config(); cfg["space_stream_enabled"] = False
        app.save_config(cfg)
        code, body, _ = self.req("/api/extension/chat/messages?since=0",
                                 {"X-Lan-Token": self.TOKEN})
        self.assertEqual(code, 403)
        self.assertIn("關閉", json.loads(body)["error"])
        code, _, hdrs = self.req("/api/extension/chat/messages", method="OPTIONS")
        self.assertEqual(code, 204)

    def test_ui_markers(self):
        for marker in ("聊天室／彈幕翻譯（YouTube／Twitch 公開直播、存檔重播、Bilibili 直播彈幕）", "開啟聊天室翻譯",
                       "只看譯文", "只翻選定語系", "原文＋譯文雙行",
                       "暫停接收", "抽樣丟棄", "v1.6.1"):
            self.assertIn(marker, app.HTML)
        # 其他三入口不要求直播連結（既有文案不變）
        self.assertIn("對話翻譯", app.HTML)
        self.assertIn("畫面 / 截圖 / 文字翻譯", app.HTML)


if __name__ == "__main__":
    unittest.main()
