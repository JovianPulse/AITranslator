// node tests/test_bili_qr.js — v0.7.6 Bilibili QR 掃碼登入 fixture
"use strict";
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const read = (f) => fs.readFileSync(path.join(__dirname, "..", f), "utf8");

const manifest = JSON.parse(read("manifest.json"));
assert.strictEqual(manifest.version, "0.7.10");
assert.ok(manifest.host_permissions.includes("https://passport.bilibili.com/*"));
assert.ok(!manifest.permissions.includes("cookies"), "不申請 cookies 權限");
assert.ok(manifest.description.includes("passport.bilibili.com"));
assert.ok(manifest.description.includes("非官方文件端點"));

// QR 產生器：版本/尺寸/finder/格式位元（M mask2 已知值）
const qr = require("../qrcode.js");
const hello = qr.encodeText("HELLO WORLD");
assert.strictEqual(hello.version, 1);
assert.strictEqual(hello.size, 21);
assert.strictEqual(hello.modules[0][0], true);
assert.strictEqual(hello.modules[3][3], true);
assert.strictEqual(hello.modules[0][hello.size - 1], true);
assert.strictEqual(qr._formatBits().toString(2).padStart(15, "0"), "101111001111100");
const long = qr.encodeText(
  "https://passport.bilibili.com/h5-app/passport/login/scan?navhide=1&qrcode_key=0123456789abcdef0123456789abcdef&from=main-fe-header");
assert.ok(long.version >= 7 && long.version <= 10);
assert.throws(() => qr.encodeText("x".repeat(500)), /太長/);

// 背景狀態機/儲存清除（mock storage + fetch）
const store = { settings: {}, biliSession: { sessdata: "abcd1234wxyz", account: "小明" },
                biliPageLogin: { loggedIn: true, name: "小明", at: Date.now() } };
const removed = [];
global.chrome = {
  storage: { local: {
    get: async (key) => {
      if (typeof key === "string") return { [key]: store[key] };
      const out = {}; (Array.isArray(key) ? key : Object.keys(store))
        .forEach((k) => { out[k] = store[k]; });
      return out;
    },
    set: async (obj) => { Object.assign(store, obj); },
    remove: async (keys) => { removed.push(...[].concat(keys));
      [].concat(keys).forEach((k) => delete store[k]); }
  } },
  runtime: { onMessage: { addListener: () => {} } }
};
let fetchMode = "nav-login";
global.fetch = async (url) => {
  const u = String(url);
  const json = (obj, status) => ({ ok: !status || status < 400, status: status || 200,
    text: async () => JSON.stringify(obj) });
  if (u.includes("/x/web-interface/nav"))
    return json({ code: 0, data: fetchMode === "nav-login"
      ? { isLogin: true, uname: "小明", mid: 12345 } : { isLogin: false } });
  if (u.includes("/qrcode/generate"))
    return json({ code: 0, data: { url: "https://passport.bilibili.com/scan?qrcode_key=K1", qrcode_key: "K1" } });
  if (u.includes("/qrcode/poll"))
    return json({ code: 0, data: { code: 0, refresh_token: "RT",
      url: "https://passport.bilibili.com/x/passport-login/web/crossDomain?SESSDATA=abcd1234wxyz&bili_jct=JCT&DedeUserID=12345&sid=SID" } });
  if (u.includes("/login/exit")) return json({ code: 0 });
  return json({ code: -404 }, 404);
};
const bg = require("../background.js");

(async () => {
  // poll 狀態機四碼
  assert.strictEqual(bg.classifyBiliQrPoll({ data: { code: 86101 } }).state, "waiting");
  assert.strictEqual(bg.classifyBiliQrPoll({ data: { code: 86090 } }).state, "scanned");
  assert.strictEqual(bg.classifyBiliQrPoll({ data: { code: 0 } }).state, "done");
  assert.strictEqual(bg.classifyBiliQrPoll({ data: { code: 86038 } }).state, "expired");
  assert.strictEqual(bg.classifyBiliQrPoll({ data: { code: 999 } }).state, "error");
  // session 解析只收 bilibili.com、遮罩
  const sess = bg.parseBiliSessionUrl(
    "https://passport.bilibili.com/x?SESSDATA=abcd1234wxyz&bili_jct=J&DedeUserID=9");
  assert.strictEqual(sess.dedeUserId, "9");
  assert.strictEqual(bg.parseBiliSessionUrl("https://evil.example/x?SESSDATA=abcd"), null);
  assert.ok(bg.maskBiliSession(sess).includes("abcd…wxyz"));
  // 已登入偵測：nav isLogin 直接顯示帳號
  const st = await bg.biliLoginStatus();
  assert.strictEqual(st.loggedIn, true);
  assert.strictEqual(st.account, "小明");
  // generate + poll 成功經 nav 複驗才算登入；不存 session（v0.7.10 清死儲存）
  const gen = await bg.biliQrGenerate();
  assert.strictEqual(gen.ok, true);
  assert.strictEqual(gen.expiresIn, 180);
  const poll = await bg.biliQrPoll(gen.qrcodeKey);
  assert.strictEqual(poll.state, "done");
  assert.strictEqual(poll.account, "小明");
  assert.ok(!JSON.stringify(poll).includes("abcd1234wxyz"), "回報不可含 session 明文");
  assert.strictEqual(store.biliSession, undefined, "死儲存應已清除");
  // 匯出不含 session
  const exported = JSON.stringify(bg.sanitizeExport(store.settings));
  assert.ok(!exported.includes("abcd1234wxyz"));
  assert.ok(!exported.includes("biliSession"));
  // 登出複驗：nav 仍登入不宣稱成功；nav 未登入才算登出
  const outFail = await bg.biliLogout();
  assert.strictEqual(outFail.ok, false);
  fetchMode = "nav-logout";
  const out = await bg.biliLogout();
  assert.strictEqual(out.ok, true);
  assert.ok(removed.includes("biliSession"));
  assert.strictEqual(store.biliSession, undefined);
  // UI 接線
  const html = read("options.html"), js = read("options.js");
  assert.ok(html.includes('id="biliQrCanvas"'));
  assert.ok(html.includes("非官方文件端點"));
  assert.ok(js.includes("不需重複掃碼"));
  assert.ok(js.includes("QR 已過期（180 秒）"));
  assert.ok(read("comments.js").includes("biliPageLogin"));
  console.log("test_bili_qr: all passed");
})().catch((e) => { console.error(e); process.exit(1); });
