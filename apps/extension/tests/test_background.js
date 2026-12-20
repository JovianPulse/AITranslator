// node tests/test_background.js
"use strict";
const assert = require("assert");
let listener = null;
const store = { settings: {
    backend: "openai", targetLang: "zh-TW", sourceLang: "auto",
    translateEndpoint: "https://example.invalid/v1", translateModel: "m", translateKey: "",
    sttEndpoint: "https://example.invalid/v1", sttModel: "whisper-1", sttKey: ""
  } };
global.chrome = {
  storage: { local: {
    get: async (key) => {
      if (typeof key === "string") return { [key]: store[key] };
      return Object.assign({}, store);
    },
    set: async (obj) => { Object.assign(store, obj); },
    remove: async (keys) => { for (const k of [].concat(keys)) delete store[k]; }
  } },
  runtime: { onMessage: { addListener: (fn) => { listener = fn; } } }
};
const m = require("../background.js");

assert.strictEqual(
  m.toTraditional("我认为这是一个四个月的差异，但它是一个重要的，四个月的差异。"),
  "我認為這是一個四個月的差異，但它是一個重要的，四個月的差異。");
assert.strictEqual(m.toTraditional("软件网络视频"), "軟體網路影片");
assert.strictEqual(m.maybeTraditional("软件", "zh-CN"), "软件");
assert.strictEqual(m.TRANSLATE_TIMEOUT_MS, 10000);
assert.ok(m.STT_TIMEOUT_MS >= 15000);
for (const k of ["capture_rms","captured_seconds","chunks_sent","chunks_dropped",
                 "last_chars","total_chars","stt_status","translate_status",
                 "last_error","translate_timeouts","stt_timeouts","last_latency_s"]) {
  assert.ok(k in m.diagSnapshot(), "missing diag field " + k);
}

function send(msg) {
  return new Promise((resolve) => listener(msg, {}, resolve));
}
(async () => {
  // 翻譯供應商回簡體 → 目標繁體必須轉繁體，且回應帶 diagnostics
  global.fetch = async () => ({ ok: true, text: async () => JSON.stringify({
    choices: [{ message: { content: "我认为这是软件的差异" } }] }) });
  let r = await send({ type: "translate", text: "hello" });
  assert.strictEqual(r.ok, true);
  assert.strictEqual(r.translated, "我認為這是軟體的差異");
  assert.ok(r.diagnostics && "translate_timeouts" in r.diagnostics);

  // 翻譯逾時看門狗：短逾時直接驗證 fetchJson abort → timeout 旗標與跳句文案
  global.fetch = (url, opts) => new Promise((_, reject) => {
    opts.signal.addEventListener("abort", () => {
      const e = new Error("aborted"); e.name = "AbortError"; reject(e);
    });
  });
  await assert.rejects(
    m.fetchJson("https://example.invalid/x", {}, 50, "翻譯"),
    (e) => e.timeout === true && /翻譯逾時.*跳過該句/.test(e.message));
  // v0.3.0 推薦路徑：只推薦一條，字幕軌>本地>雲端>未設定
  assert.strictEqual(m.recommendPath({backend:"openai",translateEndpoint:"x",translateModel:"m",localUrl:"http://a"},true).path,"captions");
  assert.strictEqual(m.recommendPath({backend:"openai",translateEndpoint:"x",translateModel:"m",localUrl:"http://a"},false).path,"local");
  assert.strictEqual(m.recommendPath({backend:"openai",translateEndpoint:"x",translateModel:"m",localUrl:""},false).path,"openai");
  assert.strictEqual(m.recommendPath({backend:"none"},false).path,"none");
  // 備援順序：主後端在前，另一個已設定後端在後；fallback none 只留主後端
  assert.deepStrictEqual(m.backendOrder({backend:"openai",fallback:"auto",translateEndpoint:"x",translateModel:"m",localUrl:"http://a"}),["openai","local"]);
  assert.deepStrictEqual(m.backendOrder({backend:"openai",fallback:"none",translateEndpoint:"x",translateModel:"m",localUrl:"http://a"}),["openai"]);

  // v0.3.1 供應商範本：四種範本位址正確、本機範本不需金鑰
  assert.strictEqual(m.PROVIDER_PRESETS.openai.endpoint,"https://api.openai.com/v1");
  assert.strictEqual(m.PROVIDER_PRESETS.openrouter.endpoint,"https://openrouter.ai/api/v1");
  assert.strictEqual(m.PROVIDER_PRESETS.ollama.endpoint,"http://localhost:11434/v1");
  assert.strictEqual(m.PROVIDER_PRESETS.lmstudio.endpoint,"http://localhost:1234/v1");
  assert.strictEqual(m.PROVIDER_PRESETS.ollama.needsKey,false);
  // 預設不變：本地/字幕軌優先路徑、後端未設定、模式自動、繁中
  assert.strictEqual(m.DEFAULTS.backend,"none");
  assert.strictEqual(m.DEFAULTS.mode,"auto");
  assert.strictEqual(m.DEFAULTS.targetLang,"zh-TW");
  assert.strictEqual(m.DEFAULTS.retryCount,0);
  assert.strictEqual(m.DEFAULTS.streamEnabled,false);
  // 備援順序
  const both={backend:"openai",translateEndpoint:"x",translateModel:"m",localUrl:"http://a"};
  assert.deepStrictEqual(m.backendOrder({...both,fallbackOrder:"local-first"}),["local","openai"]);
  assert.deepStrictEqual(m.backendOrder({...both,fallbackOrder:"cloud-first"}),["openai","local"]);
  assert.deepStrictEqual(m.backendOrder({...both,fallbackOrder:"none"}),["openai"]);
  assert.deepStrictEqual(m.backendOrder({...both,fallback:"none"}),["openai"]); // 舊欄位相容
  // normalize 夾值
  const nz=m.normalizeSettings({temperature:5,retryCount:99,translateTimeoutSec:1,sttTimeoutSec:999});
  assert.strictEqual(nz.temperature,1);assert.strictEqual(nz.retryCount,3);
  assert.strictEqual(nz.translateTimeoutSec,3);assert.strictEqual(nz.sttTimeoutSec,120);
  // 匯出不含金鑰、匯入不覆寫金鑰
  const exp=m.sanitizeExport({sttKey:"SECRET1",translateKey:"SECRET2",visionKey:"SECRET3",localToken:"SECRET4",targetLang:"ja"});
  const expStr=JSON.stringify(exp);
  for(const sec of ["SECRET1","SECRET2","SECRET3","SECRET4"])assert.ok(!expStr.includes(sec),"export leaked "+sec);
  const imp=m.mergeImport({translateKey:"KEEP",localToken:"KEEP2"},{settings:{targetLang:"en",translateKey:"EVIL",localToken:"EVIL2",unknownField:1}});
  assert.strictEqual(imp.settings.targetLang,"en");
  assert.strictEqual(imp.settings.translateKey,"KEEP");
  assert.strictEqual(imp.settings.localToken,"KEEP2");
  assert.ok(!("unknownField" in imp.settings)||imp.settings.unknownField===undefined);
  assert.throws(()=>m.mergeImport({},{settings:{}}));
  // 串流 SSE 解析
  assert.strictEqual(m.parseStreamText('data: {"choices":[{"delta":{"content":"你"}}]}\n\ndata: {"choices":[{"delta":{"content":"好"}}]}\n\ndata: [DONE]\n'),"你好");
  // /models 清單解析（OpenAI 格式與 Ollama models 格式）
  global.fetch=async()=>({ok:true,text:async()=>JSON.stringify({data:[{id:"b-model"},{id:"a-model"}]})});
  assert.deepStrictEqual(await m.listModels("https://example.invalid/v1","k"),["a-model","b-model"]);
  global.fetch=async()=>({ok:true,text:async()=>JSON.stringify({models:[{name:"qwen2.5:7b"}]})});
  assert.deepStrictEqual(await m.listModels("http://localhost:11434/v1",""),["qwen2.5:7b"]);
  // 連線測試分項：位址/金鑰/模型，模型不在清單要標示
  global.fetch=async()=>({ok:true,text:async()=>JSON.stringify({data:[{id:"gpt-4o-mini"},{id:"whisper-1"}]})});
  const tc=await m.testConnection({backend:"openai",translateEndpoint:"https://example.invalid/v1",translateModel:"gpt-4o-mini",translateKey:"k",sttEndpoint:"https://example.invalid/v1",sttModel:"no-such",sttKey:"k",visionModel:"gpt-4o-mini"});
  assert.strictEqual(tc.ok,true);
  assert.ok(tc.checks.some((c)=>c.name==="翻譯模型"&&c.ok));
  assert.ok(tc.checks.some((c)=>c.name==="辨識模型"&&!c.ok));
  assert.ok(tc.checks.some((c)=>c.name==="視覺OCR模型"&&c.ok));
  // 金鑰被拒分項
  global.fetch=async()=>({ok:false,status:401,text:async()=>JSON.stringify({error:{message:"bad key"}})});
  const tc2=await m.testConnection({backend:"openai",translateEndpoint:"https://example.invalid/v1",translateModel:"m",translateKey:"bad",sttEndpoint:"",sttModel:""});
  assert.ok(tc2.checks.some((c)=>c.name==="翻譯金鑰"&&!c.ok&&/401/.test(c.detail)));
  // backendStatus 不含金鑰值
  const bs=m.backendStatus({backend:"local",localUrl:"http://a",localToken:"SECRET",translateEndpoint:"x",translateModel:"m",translateKey:"SECRET"});
  assert.ok(!JSON.stringify(bs).includes("SECRET"));
  assert.strictEqual(bs.local.hasToken,true);
  // v0.4.0 聊天批次翻譯：雲端合併一次請求、JSON 陣列解析、簡轉繁
  assert.deepStrictEqual(m.parseBatchJson('["甲","乙"]',2),["甲","乙"]);
  assert.deepStrictEqual(m.parseBatchJson('```json\n["甲"]\n```',1),["甲"]);
  assert.strictEqual(m.parseBatchJson('["甲"]',2),null);
  assert.strictEqual(m.parseBatchJson('不是JSON',1),null);
  let batchCalls=0;
  global.fetch=async(url,opts)=>{batchCalls+=1;
    const body=JSON.parse(opts.body);
    assert.ok(/JSON/.test(body.messages[0].content));
    return {ok:true,text:async()=>JSON.stringify({choices:[{message:{content:'["我认为这是软件","谢谢大家"]'}}]})};};
  let br=await send({type:"translateBatch",texts:["すごい","ありがとう"]});
  assert.strictEqual(br.ok,true);
  assert.strictEqual(batchCalls,1); // 合併成一次請求
  assert.strictEqual(br.results[0].translated,"我認為這是軟體"); // 簡轉繁沿用
  assert.strictEqual(br.results[1].translated,"謝謝大家");
  // 批次格式不符 → 退回逐則；單則失敗不卡整體
  let call=0;
  global.fetch=async()=>{call+=1;
    if(call===1)return {ok:true,text:async()=>JSON.stringify({choices:[{message:{content:'格式錯誤'}}]})};
    if(call===2)return {ok:true,text:async()=>JSON.stringify({choices:[{message:{content:'第一則譯文'}}]})};
    return {ok:false,status:500,text:async()=>JSON.stringify({error:{message:"boom"}})};};
  br=await send({type:"translateBatch",texts:["one","two"]});
  assert.strictEqual(br.ok,true);
  assert.strictEqual(br.results[0].ok,true);
  assert.strictEqual(br.results[1].ok,false);
  assert.ok(/500|boom/.test(br.results[1].error));
  // 聊天預設：關閉、已是目標語言不翻、選定語系預設日英韓
  assert.strictEqual(m.DEFAULTS.chatEnabled,false);
  assert.strictEqual(m.DEFAULTS.chatLangMode,"skip-target");
  assert.deepStrictEqual(m.DEFAULTS.chatLangs,["ja","en","ko"]);
  assert.strictEqual(m.normalizeSettings({chatLangMode:"bogus"}).chatLangMode,"skip-target");

  // v0.6.0 Twitch 公開目錄解析（fixture 對齊 Android SearchCore 形狀）
  const dirResp = { data: { streams: { edges: [
    { node: { title: "晚安歌回", viewersCount: 100, broadcaster: { login: "alice", displayName: "Alice" }, game: { displayName: "Music" } } },
    { node: { title: "FPS 排位", viewersCount: 500, broadcaster: { login: "bob", displayName: "Bob" }, game: { displayName: "Valorant" } } },
    { node: { title: "重複", viewersCount: 1, broadcaster: { login: "alice", displayName: "Alice" }, game: { displayName: "Music" } } }
  ] } } };
  assert.strictEqual(m.parseTwitchDirectory(dirResp, "").length, 2); // 去重
  assert.strictEqual(m.parseTwitchDirectory(dirResp, "歌回")[0].login, "alice"); // 目錄過濾
  assert.strictEqual(m.parseTwitchDirectory(dirResp, "不存在的關鍵字").length, 0);
  const gameResp = { data: { game: { displayName: "Music", streams: { edges: [
    { node: { title: "鋼琴", viewersCount: 50, broadcaster: { login: "carol", displayName: "Carol" }, game: { displayName: "Music" } } } ] } } } };
  assert.strictEqual(m.parseTwitchDirectory(gameResp, "", "精確分類")[0].login, "carol");
  const userLive = { data: { user: { login: "kspksp", displayName: "KSPKSP",
    stream: { title: "瓦爾海姆", viewersCount: 3186, game: { displayName: "Just Chatting" } } } } };
  assert.strictEqual(m.parseTwitchUser(userLive, true)[0].live, true);
  const userOff = { data: { user: { login: "twitch", displayName: "Twitch", stream: null } } };
  assert.strictEqual(m.parseTwitchUser(userOff, true).length, 0); // 只看直播濾掉未開播
  assert.strictEqual(m.parseTwitchUser(userOff, false)[0].meta.includes("未開播"), true);
  assert.strictEqual(m.twitchGqlBlocked({ errors: [{ message: "failed integrity check",
    extensions: { code: "IntegrityCheckFailed" } }] }), true);
  assert.strictEqual(m.twitchGqlBlocked(dirResp), false);
  // Helix 解析＋分頁
  const helix = m.parseTwitchHelix({ data: [
    { broadcaster_login: "alice", display_name: "Alice", title: "歌回", is_live: true, game_name: "Music" },
    { broadcaster_login: "dave", display_name: "Dave", title: "", is_live: false, game_name: "" } ],
    pagination: { cursor: "CURSOR1" } }, true);
  assert.strictEqual(helix.results.length, 1);
  assert.strictEqual(helix.nextCursor, "CURSOR1");
  assert.strictEqual(helix.results[0].url, "https://www.twitch.tv/alice");
  // 合併優先序去重
  const merged = m.mergeTwitchResults([[{ login: "a" }], [{ login: "b" }, { login: "a" }]], 30);
  assert.deepStrictEqual(merged.map((x) => x.login), ["a", "b"]);
  // device code body／遮罩／錯誤分類／引導
  assert.ok(m.twitchDeviceBody("cid123").includes("scopes=user%3Awrite%3Achat"));
  assert.ok(m.twitchDeviceTokenBody("cid", "dc").includes("grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code"));
  assert.strictEqual(m.maskSecret(""), "（未設定）");
  assert.ok(!m.maskSecret("abcdefghijklmnop").includes("defghijklm"));
  assert.ok(/Client ID 無效/.test(m.classifyTwitchError(400, '{"message":"invalid client"}')));
  assert.ok(/尚未授權/.test(m.classifyTwitchError(400, "authorization_pending")));
  assert.ok(/重新官方登入/.test(m.classifyTwitchError(401, "invalid token")));
  assert.ok(/非全站/.test(m.twitchSearchGuidance({ hasClientId: false, loggedIn: false })));
  assert.ok(/尚未登入/.test(m.twitchSearchGuidance({ hasClientId: true, loggedIn: false })));
  assert.ok(/Helix/.test(m.twitchSearchGuidance({ hasClientId: true, loggedIn: true, login: "me" })));
  assert.strictEqual(m.TWITCH_LOGIN_STEPS.length, 5);
  // 匯出不含 Twitch token／Client ID 可匯出（公開識別碼）
  const expT = m.sanitizeExport({ twitchClientId: "cidpublic", twitchAccessToken: "SECRETTOK",
    twitchAuth: { accessToken: "SECRETTOK" } });
  assert.ok(!JSON.stringify(expT).includes("SECRETTOK"));
  assert.strictEqual(expT.settings.twitchClientId, "cidpublic");
  // 目錄搜尋整合（mock fetch：精確頻道＋分類＋熱門＋四語言目錄）
  delete store.twitchAuth; store.settings = Object.assign({}, store.settings, { twitchClientId: "" });
  let gqlCalls = 0;
  global.fetch = async (url, opts) => {
    assert.ok(String(url).includes("gql.twitch.tv"));
    assert.strictEqual(opts.headers["Client-ID"], m.TWITCH_PUBLIC_CLIENT_ID);
    gqlCalls += 1;
    const body = JSON.parse(opts.body);
    let data;
    if (body.query.includes("user(login")) data = userLive.data;
    else if (body.query.includes("game(name")) data = { game: null };
    else data = dirResp.data;
    return { ok: true, status: 200, text: async () => JSON.stringify({ data }) };
  };
  let sr = await send({ type: "twitchSearch", query: "kspksp", liveOnly: true });
  assert.strictEqual(sr.ok, true);
  assert.strictEqual(sr.source, "directory");
  assert.ok(/非全站/.test(sr.sourceLabel));
  assert.strictEqual(sr.results[0].login, "kspksp"); // 精確頻道優先
  assert.ok(gqlCalls >= 6); // 精確頻道+分類+熱門+中日英韓
  assert.ok(/5 步|官方登入/.test(sr.guidance)); // 未設定給引導
  // device 登入全流程（mock）：start→pending→done→Helix 搜尋→登出清除
  const cid = "a".repeat(30);
  let pollCount = 0;
  global.fetch = async (url, opts) => {
    const u = String(url);
    if (u.includes("/oauth2/device")) {
      assert.ok(opts.body.includes("client_id=" + cid));
      return { ok: true, status: 200, text: async () => JSON.stringify({
        device_code: "DEVCODE", user_code: "ABCD-EFGH", interval: 1, expires_in: 1800,
        verification_uri: "https://www.twitch.tv/activate" }) };
    }
    if (u.includes("/oauth2/token")) {
      pollCount += 1;
      if (pollCount === 1) return { ok: false, status: 400,
        text: async () => JSON.stringify({ status: 400, message: "authorization_pending" }) };
      return { ok: true, status: 200, text: async () => JSON.stringify({
        access_token: "ACCESSTOK123456", refresh_token: "REFRESHTOK123456",
        expires_in: 3600, scope: ["user:write:chat"] }) };
    }
    if (u.includes("/helix/users")) {
      assert.strictEqual(opts.headers.Authorization, "Bearer ACCESSTOK123456");
      assert.strictEqual(opts.headers["Client-Id"], cid);
      return { ok: true, status: 200, text: async () => JSON.stringify({
        data: [{ id: "42", login: "me", display_name: "Me" }] }) };
    }
    if (u.includes("/helix/search/channels")) {
      assert.ok(u.includes("live_only=true"));
      return { ok: true, status: 200, text: async () => JSON.stringify({
        data: [{ broadcaster_login: "alice", display_name: "Alice", title: "歌回",
                 is_live: true, game_name: "Music" }], pagination: {} }) };
    }
    if (u.includes("/oauth2/revoke")) return { ok: true, status: 200, text: async () => "" };
    throw new Error("unexpected fetch " + u);
  };
  let dr = await send({ type: "twitchDeviceStart", clientId: cid });
  assert.strictEqual(dr.ok, true); assert.strictEqual(dr.userCode, "ABCD-EFGH");
  assert.strictEqual(store.settings.twitchClientId, cid);
  dr = await send({ type: "twitchDevicePoll" });
  assert.strictEqual(dr.state, "pending");
  dr = await send({ type: "twitchDevicePoll" });
  assert.strictEqual(dr.state, "done");
  assert.strictEqual(dr.status.loggedIn, true);
  assert.strictEqual(dr.status.login, "me");
  assert.ok(!JSON.stringify(dr.status).includes("ACCESSTOK123456")); // 狀態只給遮罩
  assert.strictEqual(store.twitchAuth.accessToken, "ACCESSTOK123456"); // token 只存本機獨立鍵
  assert.ok(!("twitchDevicePending" in store));
  sr = await send({ type: "twitchSearch", query: "alice", liveOnly: true });
  assert.strictEqual(sr.source, "helix");
  assert.strictEqual(sr.results[0].login, "alice");
  // 匯出不含已登入 token
  const exp2 = await send({ type: "exportSettings" });
  assert.ok(!JSON.stringify(exp2.payload).includes("ACCESSTOK123456"));
  assert.ok(!JSON.stringify(exp2.payload).includes("REFRESHTOK123456"));
  // getSettings 不外洩 token
  const gs = await send({ type: "getSettings" });
  assert.ok(!JSON.stringify(gs).includes("ACCESSTOK123456"));
  // 登出：撤銷＋清除，搜尋回到目錄備援
  dr = await send({ type: "twitchLogout" });
  assert.strictEqual(dr.ok, true); assert.strictEqual(dr.revoked, true);
  assert.ok(!("twitchAuth" in store));
  const st2 = await send({ type: "twitchAuthStatus" });
  assert.strictEqual(st2.status.loggedIn, false);
  assert.strictEqual(st2.status.hasClientId, true); // Client ID 保留
  // 無效 Client ID 明講引導
  dr = await send({ type: "twitchDeviceStart", clientId: "bad" });
  assert.strictEqual(dr.ok, false);
  assert.ok(/Client ID/.test(dr.error));

  console.log("extension background tests OK");
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
