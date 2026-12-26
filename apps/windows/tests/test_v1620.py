"""v1.6.20：PLaMo 3 Translate＋Hy-MT3 範本/本地目錄＋說明精簡。

官方規格 2026-12-24 查證（端點/prompt/價格/授權見規格檔）。
全部 mock，不打真 API；真金鑰、真 GGUF、Windows 真機待實測，
不宣稱真 API 已通。
"""
import json, os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("AILT_DATA_DIR", tempfile.mkdtemp(prefix="ailt-v1620-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402

CFG = {**app.DEFAULTS}


def plamo_cfg(key="plamo-key-1234", **kw):
    cfg = app.set_translate_template(dict(CFG), "plamo-cloud", True)
    cfg["cloud_key"] = key
    cfg.update(kw)
    return app.normalize_config(cfg)


def hymt_cfg(key="hymt-key-1234", **kw):
    cfg = app.set_translate_template(dict(CFG), "hymt-cloud", True)
    cfg["cloud_key"] = key
    cfg.update(kw)
    return app.normalize_config(cfg)


def chat_reply(text):
    return {"choices": [{"message": {"content": text}}]}


class TestVersionAndTemplates(unittest.TestCase):
    def test_version_changelog(self):
        self.assertEqual(app.VERSION, "1.6.21")
        self.assertEqual(app.CHANGELOG[0]["version"], "1.6.21")
        j = " ".join(app.CHANGELOG[1]["items"])  # v1.6.20 條目
        for k in ("PLaMo", "Hy-MT3", "本地翻譯模型目錄", "說明精簡",
                  "純文字", "待實測"):
            self.assertIn(k, j)

    def test_template_defaults_and_notes(self):
        plamo = app.PROVIDER_TEMPLATES["plamo-cloud"]
        self.assertEqual(plamo["endpoint"],
                         "https://api.platform.preferredai.jp/v1")
        self.assertEqual(plamo["suggest"]["cloud_translate_model"],
                         "plamo-3.0-translate")
        self.assertIn("plamo-3.0-translate-trial", plamo["models"])
        for k in ("66", "275", "2027-01-31", "Community License",
                  "登記", "Preferred Networks", "純文字"):
            self.assertIn(k, plamo["note"])
        hymt = app.PROVIDER_TEMPLATES["hymt-cloud"]
        self.assertEqual(hymt["endpoint"],
                         "https://tokenhub-intl.tencentmaas.com/v1")
        self.assertIn("https://tokenhub.tencentmaas.com/v1",
                      hymt["endpoints"])
        self.assertEqual(hymt["suggest"]["cloud_translate_model"],
                         "hy-mt3-pro")
        self.assertEqual(hymt["models"],
                         ["hy-mt3-pro", "hy-mt3-plus", "hy-mt3-lite"])
        for k in ("0.5", "人民幣", "Apache-2.0", "台灣註冊",
                  "金鑰不互通", "402", "純文字"):
            self.assertIn(k, hymt["note"])
        for tid in ("plamo-local", "plamo-local-ollama",
                    "hymt-local", "hymt-local-ollama"):
            self.assertTrue(app.PROVIDER_TEMPLATES[tid]["local"])
            self.assertTrue(app.PROVIDER_TEMPLATES[tid]["text_only"])
        self.assertIn("未實機驗證",
                      app.PROVIDER_TEMPLATES["hymt-local-ollama"]["note"])

    def test_not_default(self):
        self.assertEqual(app.translate_template_kind(CFG), "")
        self.assertEqual(CFG["cloud_provider"], "custom")


class TestApplyReadback(unittest.TestCase):
    def test_apply_preserves_stt_clears_vision_stt_model(self):
        base = {**CFG, "stt_provider": "faster-whisper",
                "stt_model": "small", "cloud_vision_model": "vision-1",
                "cloud_stt_model": "whisper-1",
                "translate_provider": "openai",
                "translate_endpoint": "http://127.0.0.1:11434/v1",
                "translate_model": "qwen2.5:7b"}
        cfg = app.set_translate_template(base, "plamo-cloud", True)
        self.assertEqual(cfg["stt_provider"], "faster-whisper")
        self.assertEqual(cfg["stt_model"], "small")
        self.assertEqual(cfg["cloud_vision_model"], "")
        self.assertEqual(cfg["cloud_stt_model"], "")
        self.assertEqual(cfg["fallback_order"], "cloud_first")
        self.assertFalse(cfg["index_translate_enabled"])

    def test_variant_and_node_kept_key_cleared_on_switch(self):
        cfg = app.set_translate_template(
            dict(CFG), "plamo-cloud", True,
            model="plamo-3.0-translate-trial")
        cfg["cloud_key"] = "old-key"
        again = app.apply_provider_template(cfg, "plamo-cloud")
        self.assertEqual(again["cloud_translate_model"],
                         "plamo-3.0-translate-trial")
        self.assertEqual(again["cloud_key"], "old-key")
        switched = app.set_translate_template(again, "hymt-cloud", True)
        self.assertEqual(switched["cloud_key"], "")  # 不送別家金鑰
        gz = app.set_translate_template(
            {**switched, "cloud_key": "sg-key"}, "hymt-cloud", True,
            endpoint=app.HYMT_ENDPOINT_GZ)
        self.assertEqual(gz["cloud_endpoint"], app.HYMT_ENDPOINT_GZ)
        self.assertEqual(gz["cloud_key"], "")  # 兩站金鑰不互通
        with self.assertRaises(ValueError):
            app.set_translate_template(dict(CFG), "hymt-cloud", True,
                                       model="hy-mt3-ultra")

    def test_disable_falls_back(self):
        cfg = plamo_cfg(translate_provider="openai")
        off = app.set_translate_template(cfg, "plamo-cloud", False)
        self.assertEqual(off["cloud_endpoint"], "")
        self.assertEqual(off["fallback_order"], "local_first")
        self.assertEqual(app.translate_template_kind(off), "")

    def test_save_readback_and_export_no_key(self):
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(app, "DATA", Path(td)):
                cfg = plamo_cfg()
                app.save_config(cfg)
                ok, disk, bad = app.verify_saved_config(cfg)
                self.assertTrue(ok, bad)
                self.assertEqual(disk["cloud_provider"], "plamo-cloud")
                masked = app.mask_config(disk)
                self.assertNotIn("plamo-key-1234", json.dumps(masked))
                self.assertTrue(masked["cloud_key_set"])
                exported = app.export_config(disk)
                self.assertNotIn("cloud_key", exported)
                self.assertNotIn("plamo-key-1234", json.dumps(exported))

    def test_no_key_not_sent_falls_back_existing(self):
        cfg = plamo_cfg(key="", translate_provider="openai",
                        translate_endpoint="http://127.0.0.1:11434/v1",
                        translate_model="qwen2.5:7b")
        self.assertEqual(app.fallback_sequence(cfg), ["existing"])
        self.assertIn("未填金鑰", app.translate_engine_label(cfg))
        self.assertIn("未填金鑰",
                      app.engine_overview(cfg)["translate"]["engine"])
        solo = plamo_cfg(key="")
        self.assertEqual(app.fallback_sequence(solo), [])
        with self.assertRaises(RuntimeError) as cm:
            app.translate_with_fallback("こんにちは", "ja", "zh-TW", solo)
        self.assertIn("未填金鑰", str(cm.exception))


class TestPromptBodies(unittest.TestCase):
    def test_plamo_cloud_body(self):
        body = app.build_translate_body(
            "plamo-cloud", "plamo-3.0-translate", "こんにちは", "zh-TW",
            glossary={"推し": "我推"}, context=[("昨日", "昨天")])
        self.assertEqual(body["temperature"], 0)
        self.assertEqual(body["messages"],
                         [{"role": "user", "content": "こんにちは"}])
        kw = body["chat_template_kwargs"]
        self.assertEqual(kw["target_lang"], "zh-hant")  # 不可 zh-TW
        self.assertNotIn("source_lang", kw)  # 省略=自動偵測
        self.assertEqual(kw["glossary"],
                         [{"source": "推し", "target": "我推"}])
        self.assertIn("昨日", kw["context"])

    def test_plamo_local_body(self):
        body = app.build_translate_body(
            "plamo-local", "plamo-3-translate-8b", "こんにちは", "zh-TW",
            glossary={"推し": "我推"}, context="前文")
        sys_text = body["messages"][0]["content"]
        self.assertEqual(body["messages"][0]["role"], "system")
        self.assertIn("[plamo-translate]", sys_text)
        self.assertIn("target_lang=zh-hant", sys_text)
        self.assertIn("glossary=推し => 我推", sys_text)
        self.assertIn("---\n前文", sys_text)

    def test_hymt_prompt(self):
        plain = app.hymt_prompt("こんにちは", "zh-TW")
        self.assertIn("将以下文本翻译为 繁体中文", plain)
        self.assertTrue(plain.endswith("こんにちは"))
        full = app.hymt_prompt("推しが好き", "zh-TW",
                               glossary={"推し": "我推"}, context="直播中")
        self.assertIn("参考下面的翻译：\n推し 翻译成 我推", full)
        self.assertIn("【背景信息】\n直播中", full)
        self.assertIn("【待翻译文本】\n推しが好き", full)
        self.assertEqual(app.hymt_target_name("ja"), "日语")
        self.assertEqual(app.plamo_target_lang("zh-CN"), "zh-hans")


class TestTranslatePaths(unittest.TestCase):
    def test_template_chat_payload_and_headers(self):
        seen = {}
        def fake_http(url, data=None, headers=None, timeout=30):
            seen["url"] = url; seen["data"] = data; seen["headers"] = headers
            return chat_reply("昨天的直播超有趣")
        with mock.patch.object(app, "_http_json", fake_http):
            out, via, warning = app.translate_with_fallback(
                "昨日の配信、超面白かった", "auto", "zh-TW", plamo_cfg(),
                context=[("昨日", "昨天")], glossary={"配信": "直播"})
        self.assertEqual(out, "昨天的直播超有趣")
        self.assertEqual(via, "cloud")
        self.assertEqual(warning, "")
        self.assertTrue(seen["url"].endswith("/chat/completions"))
        self.assertEqual(seen["headers"]["Authorization"],
                         "Bearer plamo-key-1234")
        self.assertNotIn("system",
                         [m["role"] for m in seen["data"]["messages"]])
        self.assertEqual(
            seen["data"]["chat_template_kwargs"]["target_lang"], "zh-hant")

    def test_failure_falls_back_with_warning(self):
        cfg = app.set_translate_template(
            {**CFG, "translate_provider": "openai",
             "translate_endpoint": "http://127.0.0.1:11434/v1",
             "translate_model": "qwen2.5:7b"}, "hymt-cloud", True)
        cfg["cloud_key"] = "hymt-key-1234"
        cfg = app.normalize_config(cfg)
        def boom(url, data=None, headers=None, timeout=30):
            raise app.HttpStatusError(402)
        with mock.patch.object(app, "_http_json", boom), \
             mock.patch.object(app, "translate_text",
                               return_value="你好"):
            out, via, warning = app.translate_with_fallback(
                "こんにちは", "auto", "zh-TW", cfg)
        self.assertEqual((out, via), ("你好", "existing"))
        self.assertIn("Hy-MT3", warning)
        self.assertIn("402", warning)
        self.assertIn("已退回", warning)

    def test_simplified_retry_and_no_forced_period(self):
        replies = iter([chat_reply("这个视频太好了。"),
                        chat_reply("這個影片太好了")])
        with mock.patch.object(app, "_http_json",
                               lambda *a, **k: next(replies)):
            out, _via, _w = app.translate_with_fallback(
                "すごい動画", "auto", "zh-TW", hymt_cfg())
        self.assertIn("影片", out)
        self.assertEqual(app.strip_terminal_period("你好。"), "你好")

    def test_search_comments_draft_refine_paths(self):
        def fake_http(url, data=None, headers=None, timeout=30):
            text = data["messages"][-1]["content"]
            return chat_reply("譯文：" + text.splitlines()[-1])
        cfg = plamo_cfg()
        with mock.patch.object(app, "_http_json", fake_http):
            out, info = app.translate_search_results(
                [{"title": "今日の配信", "channel": "", "description": ""}],
                cfg)
            self.assertIn("PLaMo", info["engine"])
            self.assertTrue(out[0]["title_translated"].startswith("譯文："))
            comments, cinfo = app.translate_comments(
                [{"text": "すごい動画！"}], cfg)
            self.assertIn("PLaMo", cinfo["engine"])
            self.assertIn("translated", comments[0])
            draft = app.draft_translate("大家好！", "zh-TW", "ja",
                                        "polite", cfg)
            self.assertEqual(draft["via"], "plamo-cloud")
            self.assertIn("不會自動送出", draft["note"])
            ok, _reason = app.refine_available(cfg)
            self.assertTrue(ok)
            refined = app.refine_batch_translate(
                [{"id": 1, "source": "草", "fast": "草"}], cfg,
                context_before=[("昨日", "昨天")])
            self.assertIn(1, refined)
        ok, reason = app.refine_available(plamo_cfg(key=""))
        self.assertFalse(ok)
        self.assertIn("未填金鑰", reason)

    def test_keyword_engine_label(self):
        with mock.patch.object(app, "_http_json",
                               lambda *a, **k: chat_reply("カラオケ")):
            out = app.translate_search_keyword("卡拉OK", "ja", hymt_cfg())
        self.assertIn("Hy-MT3", out["engine"])


class TestCloudTestAndGuards(unittest.TestCase):
    def test_cloud_test_items(self):
        def fake_http(url, data=None, headers=None, timeout=30):
            if url.endswith("/models"):
                return {"data": [{"id": "hy-mt3-pro"}]}
            return chat_reply("昨天的直播超有趣")
        with mock.patch.object(app, "_http_json", fake_http):
            result = app.cloud_test(hymt_cfg())
        self.assertTrue(result["checks"]["endpoint"]["ok"])
        self.assertTrue(result["checks"]["key"]["ok"])
        self.assertTrue(result["model_found"])
        self.assertTrue(result["text_test"]["ok"])
        self.assertIn("日文→繁體中文", result["text_test"]["detail"])

    def test_cloud_test_no_key(self):
        with self.assertRaises(app.ServiceTestError) as cm:
            app.cloud_test(plamo_cfg(key=""))
        self.assertFalse(cm.exception.checks["key"]["ok"])
        self.assertIn("未填金鑰", str(cm.exception))

    def test_friendly_errors(self):
        err = app.friendly_template_error(
            "hymt-cloud", app.HttpStatusError(402))
        self.assertIn("控制台開通", str(err))
        err = app.friendly_template_error(
            "plamo-cloud", app.HttpStatusError(401))
        self.assertIn("金鑰無效", str(err))
        self.assertNotIn("plamo-key", str(err))

    def test_text_only_guards(self):
        cfg = plamo_cfg(cloud_vision_model="plamo-3.0-translate",
                        cloud_stt_model="whisper-1")
        self.assertFalse(app.cloud_configured(cfg, "vision"))
        self.assertFalse(app.cloud_configured(cfg, "stt"))
        self.assertEqual(app.effective_stt_cfg(cfg)["stt_provider"],
                         "none")
        with self.assertRaises(RuntimeError) as cm:
            app.ocr_cloud(b"img", "image/png", cfg)
        self.assertIn("純文字", str(cm.exception))
        self.assertIn("先經本機 OCR", app.ocr_status(cfg)["note"])


class TestCatalogAndUi(unittest.TestCase):
    def test_catalog_tiers(self):
        cat = app.LOCAL_TRANSLATE_CATALOG
        self.assertEqual(len(cat), 7)
        tiers = [c["tier"] for c in cat]
        self.assertEqual(tiers, ["快速", "快速", "平衡", "品質", "品質",
                                 "旗艦", "旗艦"])
        rec = [c["name"] for c in cat if c["recommended"]]
        self.assertEqual(rec, ["PLaMo 3 Translate 8B", "Hy-MT3 7B"])
        for c in cat:
            self.assertTrue(c["url"].startswith(
                "https://huggingface.co/"))
            self.assertIn("GB", c["ram"])
        self.assertIn("品質級", app.local_translate_memory_advice(16))
        self.assertIn("降平衡", app.local_translate_memory_advice(8))
        self.assertIn("快速級", app.local_translate_memory_advice(4))
        status = app.feature_status(plamo_cfg())
        self.assertEqual(len(status["local_translate_catalog"]), 7)
        self.assertEqual(status["cloud"]["translate_kind"], "plamo-cloud")
        self.assertIn("PLaMo", status["cloud"]["translate_label"])

    def test_ui_markers_and_concise(self):
        h = app.HTML
        for k in ("plamoCard", "hymtCard", "localTranslateCard",
                  "tpl_plamo_model", "tpl_hymt_endpoint",
                  "plamo-3.0-translate-trial", "hy-mt3-pro",
                  "新加坡", "兩站金鑰不互通", "純文字模型：只翻文字",
                  "setTranslateTemplate", "testTranslateTemplate",
                  "/api/cloud/translate-template",
                  "本地翻譯模型目錄", "確認才下載"):
            self.assertIn(k, h, k)
        # 說明精簡關鍵文案（長段落已縮，邊界各一句保留）
        for k in ("費用與隱私", "金鑰只存本機、遮罩顯示、匯出不含",
                  "沒有內建 OCR", "留言關閉不假造、不讀 Cookie"):
            self.assertIn(k, h, k)


class TestUpdatePreservesData(unittest.TestCase):
    def test_overwrite_keeps_data(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            staged = root / "staged"; install = root / "install"
            data = install / "data"
            staged.mkdir(); data.mkdir(parents=True)
            (staged / "app.py").write_text(
                'VERSION = "1.6.20"\n', encoding="utf-8")
            (install / "app.py").write_text(
                'VERSION = "1.6.19"\n', encoding="utf-8")
            (data / "config.json").write_text(
                '{"cloud_key":"SECRET"}', encoding="utf-8")
            result = app.apply_staged_update(
                staged, install, data, root / "backup")
            self.assertIn("1.6.20",
                          (install / "app.py").read_text(encoding="utf-8"))
            self.assertEqual(
                (data / "config.json").read_text(encoding="utf-8"),
                '{"cloud_key":"SECRET"}')
            self.assertIn("config.json", result["backed_up"])


if __name__ == "__main__":
    unittest.main()
