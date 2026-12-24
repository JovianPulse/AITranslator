"use strict";
const api = (typeof browser !== "undefined") ? browser : chrome;
const $ = (id) => document.getElementById(id);
const FIELDS = ["mode","backend","fallbackOrder","providerPreset",
  "sttEndpoint","sttModel","sttKey","translateEndpoint","translateModel","translateKey",
  "visionEndpoint","visionModel","visionKey","localUrl","localToken","targetLang","sourceLang","chatLangMode","twitchClientId"];
const NUM_FIELDS = ["translateTimeoutSec","sttTimeoutSec","retryCount","temperature","fontSize","bgOpacity"];
const DEFAULTS = {mode:"auto",backend:"none",fallbackOrder:"primary-first",providerPreset:"openai",
  sttEndpoint:"https://api.openai.com/v1",sttModel:"whisper-1",sttKey:"",
  translateEndpoint:"https://api.openai.com/v1",translateModel:"gpt-4o-mini",translateKey:"",
  visionEndpoint:"",visionModel:"",visionKey:"",
  localUrl:"http://192.168.1.10:8772",localToken:"",targetLang:"zh-TW",sourceLang:"auto",
  bilingual:true,fontSize:20,bgOpacity:0.65,enabled:true,chatLangMode:"skip-target",chatLangs:["ja","en","ko"],
  indexTranslateEnabled:false,indexVisionEnabled:false,refineEnabled:true,refineGlossary:"",searchTranslateEnabled:true,composeTone:"casual",
  translateTimeoutSec:10,sttTimeoutSec:30,retryCount:0,temperature:0.2,streamEnabled:false,twitchClientId:""};
let presets = {}; let localCatalog = []; let localTemplates = [];
function send(msg){return new Promise((res)=>{let done=false;const fin=(r)=>{if(!done){done=true;res(r||{ok:false,error:"插件背景無回應"});}};const timer=setTimeout(()=>fin({ok:false,error:"插件背景逾時無回應（65 秒）。下一步：重新整理此頁；仍不行請到擴充功能頁重新載入插件。"}),65000);const wrap=(r)=>{clearTimeout(timer);fin(r);};try{const p=api.runtime.sendMessage(msg,wrap);if(p&&p.then)p.then(wrap,(e)=>wrap({ok:false,error:String(e)}));}catch(e){wrap({ok:false,error:String(e)});}});}
function readForm(){
  const s={};
  for(const f of FIELDS)s[f]=$(f).value.trim();
  for(const f of NUM_FIELDS){const n=Number($(f).value);s[f]=isNaN(n)?DEFAULTS[f]:n;}
  s.bilingual=$("bilingual").checked;
  s.indexTranslateEnabled=$("indexTranslateEnabled").checked;
  s.indexVisionEnabled=$("indexVisionEnabled").checked;
  s.refineEnabled=$("refineEnabled").checked;
  s.refineGlossary=$("refineGlossary").value;
  s.searchTranslateEnabled=$("searchTranslateEnabled").checked;
  s.chatLangs=Array.from(document.querySelectorAll(".chatLang")).filter((c)=>c.checked).map((c)=>c.value);
  s.streamEnabled=$("streamEnabled").checked;
  s.fallback=s.fallbackOrder==="none"?"none":"auto";
  return s;
}
function fillForm(s){
  for(const f of FIELDS)$(f).value=s[f]!=null?s[f]:"";
  for(const f of NUM_FIELDS)$(f).value=s[f]!=null?s[f]:DEFAULTS[f];
  $("bilingual").checked=!!s.bilingual;
  $("indexTranslateEnabled").checked=!!s.indexTranslateEnabled;
  $("indexVisionEnabled").checked=!!s.indexVisionEnabled;
  $("refineEnabled").checked=s.refineEnabled!==false;
  $("refineGlossary").value=s.refineGlossary||"";
  $("searchTranslateEnabled").checked=s.searchTranslateEnabled!==false;
  document.querySelectorAll(".chatLang").forEach((c)=>{c.checked=(s.chatLangs||["ja","en","ko"]).includes(c.value);});
  $("streamEnabled").checked=!!s.streamEnabled;
  showPresetNote();
}
function showPresetNote(){
  const p=presets[$("providerPreset").value];
  $("presetNote").textContent=p?("範本："+p.label+"｜位址 "+(p.endpoint||"（自填）")+"｜"+p.note):"";
  $("indexBox").style.display=$("providerPreset").value==="bilibili-index"?"block":"none";
  const tpl=!!(p&&p.translateOnly);
  $("tplBox").style.display=tpl?"block":"none";
  if(tpl){
    $("tplTitle").textContent=p.label;
    $("tplNote").textContent=p.note;
    const vs=$("tplVariant");vs.innerHTML="";
    for(const v of (p.variants||[{value:p.translateModel,label:p.translateModel}])){
      const o=document.createElement("option");o.value=v.value;o.textContent=v.label;vs.appendChild(o);
    }
    if($("translateModel").value&&[...vs.options].some((o)=>o.value===$("translateModel").value))
      vs.value=$("translateModel").value;
    const hasNodes=!!(p.nodes&&p.nodes.length);
    $("tplNode").style.display=hasNodes?"block":"none";
    $("tplNodeLabel").style.display=hasNodes?"block":"none";
    if(hasNodes){
      const ns=$("tplNode");ns.innerHTML="";
      for(const n of p.nodes){const o=document.createElement("option");o.value=n.value;o.textContent=n.label;ns.appendChild(o);}
      if([...ns.options].some((o)=>o.value===$("translateEndpoint").value))ns.value=$("translateEndpoint").value;
    }
  }
}
function renderLocalCatalog(){
  $("localCatalog").textContent=localCatalog.join("\n");
  const box=$("localTplBtns");box.innerHTML="";
  for(const tpl of localTemplates){
    const b=document.createElement("button");b.type="button";
    b.textContent="套用 "+tpl.label;
    b.addEventListener("click",async()=>{
      const host=($("localHost").value.trim()||"192.168.1.10").replace(/^https?:\/\//,"").split(/[:/]/)[0];
      await applyTranslateTemplate(tpl.preset,"http://"+host+":"+tpl.port+"/v1",tpl.model);
    });
    box.appendChild(b);
  }
}
// 只改②翻譯：不改①辨識/視覺；換主機不沿用別家金鑰；套用後讀回驗證。
async function applyTranslateTemplate(presetId,endpoint,model){
  const p=presets[presetId];
  if(!p){$("result").textContent="範本讀取失敗，請重新整理設定頁。";return;}
  const oldHost=(()=>{try{return new URL($("translateEndpoint").value).host;}catch(e){return "";}})();
  const newHost=(()=>{try{return new URL(endpoint).host;}catch(e){return "";}})();
  const keyKept=!!$("translateKey").value&&oldHost&&oldHost===newHost;
  if(!keyKept)$("translateKey").value="";
  $("providerPreset").value=presetId;
  $("translateEndpoint").value=endpoint;
  $("translateModel").value=model;
  $("indexTranslateEnabled").checked=false; // 實際引擎切到此範本，不再走 Index 代理
  $("backend").value="openai";
  await requestHostPermissions(readForm()); // 先申請端點存取（使用者手勢內），背景直連才不受 CORS 擋
  await saveNow("套用翻譯範本並儲存");
  const got=await api.storage.local.get("settings");
  const s=got.settings||{};
  const readback=s.translateEndpoint===endpoint&&s.translateModel===model&&s.providerPreset===presetId;
  showPresetNote();refreshStatus();
  $("result").textContent=(readback?"✓ 已套用並讀回確認":"⚠ 套用後讀回不一致，請重新整理設定頁")+
    "「"+p.label+"」：②翻譯 "+endpoint+"｜"+model+
    "｜①辨識未更動、視覺未更動｜金鑰"+(keyKept?"沿用同主機金鑰（遮罩）":p.needsKey?"未填，請填自己的金鑰（遮罩保存、不匯出）":"免金鑰（本地端點）")+
    "。\n"+p.note+"\n下一步："+(p.needsKey?"填金鑰後":"確認電腦後端已啟動後")+"按連線測試（分項含實翻一句）。";
}
async function refreshStatus(){
  const r=await send({type:"recommend"});
  if(r&&r.recommend){
    $("recommend").textContent="只推薦一條路徑："+r.recommend.label+"\n"+r.recommend.reason+"\n優先序：字幕軌 → 本地後端 → 雲端。";
    const st=r.status;
    if(st){
      const name={local:"Windows 本地版",openai:"雲端/本機 OpenAI 相容",none:"尚未設定"};
      $("statusPanel").textContent="已設定後端狀態\n"
        +"主要後端："+(name[st.primary]||st.primary)+"\n"
        +"實際順序："+(st.order.length?st.order.map((b)=>name[b]||b).join(" → "):"（無可用後端）")+"（備援："+st.fallbackOrder+"）\n"
        +"本地版："+(st.local.configured?("已設定 "+st.local.url+(st.local.hasToken?"（含 token）":"（未填 token）")):"未設定")+"\n"
        +"雲端/本機相容："+(st.openai.configured?("已設定 "+st.openai.endpoint+"｜翻譯 "+st.openai.translateModel+"｜辨識 "+(st.openai.sttModel||"未填")+"｜視覺 "+st.openai.visionModel+(st.openai.hasKey?"（含金鑰）":"（未填金鑰）")):"未設定")
        +(st.translateEngine?("\n實際②翻譯引擎："+st.translateEngine):"")
        +(st.refine?("\n雙軌精修："+st.refine.reason):"")
        +(st.index?("\nBilibili Index-Translate："+(st.index.enabled?("已啟用（經 Windows 本地版代理，免金鑰，文字/圖片送 Bilibili）"+(st.index.visionEnabled?"｜圖文視覺已同步":"｜圖文未同步")):"未啟用（非預設，按範本並啟用才用）")):"");
    }
  } else {
    $("recommend").textContent="推薦路徑讀取失敗，請重新整理設定頁。";
  }
}
async function load(){
  const got=await api.storage.local.get("settings");
  const s=Object.assign({},DEFAULTS,got.settings||{});
  if(!got.settings||!got.settings.fallbackOrder)
    s.fallbackOrder=(got.settings&&got.settings.fallback==="none")?"none":"primary-first";
  fillForm(s);
  const r=await send({type:"providerPresets"});
  if(r&&r.presets){presets=r.presets;localCatalog=r.localCatalog||[];localTemplates=r.localTemplates||[];showPresetNote();renderLocalCatalog();}
  refreshStatus();
}
async function requestHostPermissions(s){
  const origins=[];
  for(const u of [s.sttEndpoint,s.translateEndpoint,s.visionEndpoint,s.localUrl,"http://localhost:11434","http://localhost:1234"]){
    // Index-Translate 不直連（WAF 412），不申請其 host 權限；經本地版代理只需本地版位址權限
    try{if(u&&new URL(u).hostname!=="index-translate.bilibili.com")origins.push(new URL(u).origin+"/*");}catch(e){}
  }
  if(origins.length&&api.permissions&&api.permissions.request){
    try{await api.permissions.request({origins:[...new Set(origins)]});}catch(e){}
  }
}
let saveTimer=null;
async function saveNow(reason){
  const s=readForm();
  const got=await api.storage.local.get("settings");
  await api.storage.local.set({settings:Object.assign({},got.settings||{},s)});
  const t=new Date().toLocaleTimeString("zh-TW",{hour12:false});
  $("saveState").textContent="✓ 已"+(reason||"自動儲存")+" "+t+"，立即生效（影片頁下一句字幕起套用，不需重新整理）。";
  refreshStatus();
  return s;
}
function scheduleSave(){
  $("saveState").textContent="變更中…即將自動儲存";
  clearTimeout(saveTimer);
  saveTimer=setTimeout(()=>saveNow("自動儲存"),600);
}
document.addEventListener("input",(e)=>{if(e.target.id!=="importFile")scheduleSave();});
document.addEventListener("change",(e)=>{if(e.target.id!=="importFile")scheduleSave();});
$("providerPreset").addEventListener("change",showPresetNote);
$("applyPreset").addEventListener("click",async()=>{
  const p=presets[$("providerPreset").value];
  if(!p){$("result").textContent="範本讀取失敗，請重新整理設定頁。";return;}
  if($("providerPreset").value==="bilibili-index"){
    // 一鍵套用翻譯端點+模型；視覺依勾選同步；不改 STT、不覆寫/不要求金鑰
    $("translateEndpoint").value=p.endpoint;
    $("translateModel").value=p.translateModel;
    if($("indexVisionEnabled").checked){$("visionEndpoint").value=p.endpoint;$("visionModel").value=p.visionModel;}
    $("indexTranslateEnabled").checked=true;
    $("backend").value="local"; // 經 Windows 本地版代理；失敗退回既有後端（備援順序）
    await saveNow("套用 Index-Translate 範本並啟用");
    $("result").textContent="已套用並啟用「"+p.label+"」：翻譯 "+p.endpoint+"｜"+p.translateModel
      +($("indexVisionEnabled").checked?"｜OCR/圖文視覺同步套用（圖片經代理送 Bilibili）":"｜圖文視覺未同步")
      +"｜STT 未更動、金鑰未更動（免金鑰）。\n"+p.note
      +"\n下一步：本地版開區網模式並套用同一範本，再按連線測試。";
    return;
  }
  if(p.translateOnly){
    const endpoint=($("tplNode").style.display!=="none"&&$("tplNode").value)||p.endpoint;
    const model=$("tplVariant").value||p.translateModel;
    await applyTranslateTemplate($("providerPreset").value,endpoint,model);
    return;
  }
  if(p.endpoint){$("sttEndpoint").value=p.endpoint;$("translateEndpoint").value=p.endpoint;$("visionEndpoint").value="";}
  if(p.sttModel!==null)$("sttModel").value=p.sttModel||"";
  $("translateModel").value=p.translateModel||"";
  $("visionModel").value=p.visionModel||"";
  if($("backend").value==="none")$("backend").value="openai";
  await saveNow("套用範本並儲存");
  $("result").textContent="已套用「"+p.label+"」範本位址與模型（金鑰未更動）。\n"+p.note
    +(p.needsKey?"\n下一步：填金鑰後按連線測試。":"\n下一步：確認本機服務已啟動後按連線測試。");
});
document.querySelectorAll(".listModels").forEach((btn)=>btn.addEventListener("click",async()=>{
  const kind=btn.dataset.kind;
  const s=readForm();await requestHostPermissions(s);
  const endpoint=kind==="stt"?s.sttEndpoint:kind==="vision"?(s.visionEndpoint||s.translateEndpoint):s.translateEndpoint;
  const key=kind==="stt"?s.sttKey:kind==="vision"?(s.visionKey||s.translateKey):s.translateKey;
  $("result").textContent="取得模型清單中（"+endpoint+"）…";
  const r=await send({type:"listModels",endpoint,key});
  if(r&&r.ok){
    const dl=$(kind+"Models");dl.innerHTML="";
    for(const id of r.models){const o=document.createElement("option");o.value=id;dl.appendChild(o);}
    $("result").textContent="已取得 "+r.models.length+" 個模型，點模型欄位即可選，也可手填。\n"+r.models.slice(0,30).join("、")+(r.models.length>30?"…":"");
  }else{
    $("result").textContent="取得模型清單失敗："+((r&&r.error)||"無回應")+"\n下一步：檢查位址與金鑰；清單失敗仍可手填模型名稱。";
  }
}));
$("save").addEventListener("click",async()=>{
  const s=await saveNow("儲存");
  await requestHostPermissions(s);
  $("result").textContent="已儲存並立即生效。若瀏覽器跳出端點存取授權，請允許。";
});
$("test").addEventListener("click",async()=>{
  const s=await saveNow("儲存");
  await requestHostPermissions(s);
  $("result").textContent="連線測試中（分項檢查位址／金鑰／模型）…";
  const r=await send({type:"testConnection",settings:s});
  $("result").textContent=r&&(r.ok||r.detail)
    ?((r.ok?"至少一個後端位址可連通":"位址連通失敗")+"（"+r.ms+"ms）\n"+(r.detail||""))
    :"連線失敗："+((r&&r.error)||"背景無回應")+"\n下一步：檢查端點、模型、金鑰／token 與區網。";
  refreshStatus();
});
$("testLocal").addEventListener("click",async()=>{
  const s=await saveNow("儲存");await requestHostPermissions(s);
  $("result").textContent="測試 Windows 本地版位址中…";
  const r=await send({type:"testConnection",only:"local",settings:s});
  $("result").textContent=r&&r.detail?r.detail:"測試失敗："+((r&&r.error)||"無回應");
});
$("testOllama").addEventListener("click",async()=>{
  const s=readForm();await requestHostPermissions(s);
  $("result").textContent="測試 Ollama 位址中…";
  const url=/11434/.test(s.translateEndpoint)?s.translateEndpoint:"http://localhost:11434";
  const r=await send({type:"testOllama",url});
  $("result").textContent=r&&r.ok?r.detail:"Ollama 連不上："+((r&&r.error)||"無回應")+"\n下一步：確認 Ollama 已啟動（ollama serve）且模型已 pull。";
});
$("exportBtn").addEventListener("click",async()=>{
  await saveNow("儲存");
  const r=await send({type:"exportSettings"});
  if(!r||!r.ok){$("result").textContent="匯出失敗："+((r&&r.error)||"無回應");return;}
  const blob=new Blob([JSON.stringify(r.payload,null,2)],{type:"application/json"});
  const a=document.createElement("a");
  a.href=URL.createObjectURL(blob);
  a.download="aitranslator-extension-settings.json";
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),5000);
  $("result").textContent="已匯出設定（不含金鑰與區網 token）。";
});
$("importBtn").addEventListener("click",()=>$("importFile").click());
$("importFile").addEventListener("change",async()=>{
  const f=$("importFile").files[0];if(!f)return;
  try{
    const payload=JSON.parse(await f.text());
    const r=await send({type:"importSettings",payload});
    if(!r||!r.ok)throw new Error((r&&r.error)||"無回應");
    await load();
    $("saveState").textContent="✓ 已匯入並立即生效（金鑰未更動）。";
    $("result").textContent="已匯入設定欄位："+r.applied.join("、")+"\n金鑰與 token 未被匯入檔覆寫。";
  }catch(e){
    $("result").textContent="匯入失敗："+e.message+"\n下一步：確認檔案是本插件匯出的 JSON。";
  }
  $("importFile").value="";
});
$("resetBtn").addEventListener("click",async()=>{
  if(!confirm("恢復預設？金鑰與 token 保留。"))return;
  const got=await api.storage.local.get("settings");
  const cur=got.settings||{};
  const next=Object.assign({},DEFAULTS,{
    sttKey:cur.sttKey||"",translateKey:cur.translateKey||"",
    visionKey:cur.visionKey||"",localToken:cur.localToken||"",twitchClientId:cur.twitchClientId||""});
  await api.storage.local.set({settings:next});
  fillForm(next);
  $("saveState").textContent="✓ 已恢復預設並立即生效（金鑰保留）。";
  refreshStatus();
});
// v0.6.0 Twitch 官方登入（device code）：設定頁輪詢，授權完成自動完成；登出撤銷並清除 token。
let twitchPollTimer=null;
async function refreshTwitchStatus(){
  const r=await send({type:"twitchAuthStatus"});
  const el=$("twitchStatus");
  if(!r||!r.ok){el.textContent="Twitch 登入狀態讀取失敗，請重新整理設定頁。";return;}
  const st=r.status;
  el.textContent=(st.loggedIn
    ?"已官方登入"+(st.login?"："+st.login+(st.displayName&&st.displayName!==st.login?"（"+st.displayName+"）":""):"")
      +"｜token "+st.tokenMasked+(st.expired?"（已過期，搜尋時自動更新，失敗請重新登入）":"")
      +"｜搜尋走 Helix 完整搜尋。"
    :(st.hasClientId?"已填 Client ID（"+st.clientIdMasked+"）但尚未登入；搜尋走免金鑰公開目錄備援（非全站）。"
                    :"尚未設定 Client ID；搜尋走免金鑰公開目錄備援（非全站），照上方 5 步登入可走 Helix 完整搜尋。"))
    +"\n"+r.guidance;
  $("twitchLogin").textContent=st.loggedIn?"重新官方登入（device code）":"官方登入（device code）";
  $("twitchLogout").disabled=false; // 未登入也可按，按下會明示目前未登入（disabled 看似死按鈕）
}
function stopTwitchPoll(){if(twitchPollTimer){clearTimeout(twitchPollTimer);twitchPollTimer=null;}}
async function pollTwitchLogin(){
  const r=await send({type:"twitchDevicePoll"});
  const box=$("twitchLoginBox");
  if(r&&r.state==="pending"){
    box.textContent=(box.dataset.head||"")+"\n等待授權中…（"+(r.note||"")+"）";
    twitchPollTimer=setTimeout(pollTwitchLogin,Math.max(1,r.interval||5)*1000);
    return;
  }
  stopTwitchPoll();
  if(r&&r.state==="done"){box.textContent=r.note;}
  else{box.textContent="登入未完成："+((r&&r.error)||"無回應")+"\n下一步：確認 Client ID 正確後重新按「官方登入」。";}
  refreshTwitchStatus();
}
$("twitchLogin").addEventListener("click",async()=>{
  stopTwitchPoll();
  const box=$("twitchLoginBox");box.style.display="block";
  const clientId=$("twitchClientId").value.trim();
  if(!/^[A-Za-z0-9]{20,40}$/.test(clientId)){
    box.textContent="還不能登入：Client ID 未填或格式不對。照上方 5 步貼上後再登入。";
    $("twitchClientId").focus();
    return;
  }
  box.textContent="取得登入代碼中…";
  try{
    await saveNow("儲存");
    const r=await send({type:"twitchDeviceStart",clientId});
    if(!r||!r.ok){box.textContent="登入啟動失敗："+((r&&r.error)||"無回應")+"\n下一步：確認 Client ID 正確、網路正常後重新按「官方登入」；未登入仍可用免金鑰公開目錄備援搜尋。";refreshTwitchStatus();return;}
    box.dataset.head="請開 "+r.verificationUri+" 輸入代碼："+r.userCode+"\n"+r.note;
    box.innerHTML="";
    const head=document.createElement("div");head.textContent=box.dataset.head;box.appendChild(head);
    const link=document.createElement("a");link.href=r.verificationUri;link.target="_blank";link.rel="noopener";
    link.textContent="點此開啟 Twitch 授權頁（輸入代碼 "+r.userCode+"）";box.appendChild(link);
    const wait=document.createElement("div");wait.textContent="等待授權中…不要關閉設定頁。";box.appendChild(wait);
    const win=window.open(r.verificationUri,"_blank");
    if(!win)wait.textContent="瀏覽器擋下自動開頁，請點上方連結手動開啟授權頁。等待授權中…不要關閉設定頁。";
    twitchPollTimer=setTimeout(pollTwitchLogin,Math.max(1,r.interval||5)*1000);
  }catch(e){
    box.textContent="登入啟動失敗："+String(e&&e.message||e)+"\n下一步：重新整理設定頁後再按「官方登入」；仍不行請重新載入插件。";
  }
});
$("twitchLogout").addEventListener("click",async()=>{
  stopTwitchPoll();
  const box=$("twitchLoginBox");box.style.display="block";box.textContent="登出中…";
  try{
    const st=await send({type:"twitchAuthStatus"});
    if(st&&st.ok&&st.status&&!st.status.loggedIn){
      box.textContent="目前尚未官方登入 Twitch，沒有可登出的 token。";
      refreshTwitchStatus();return;
    }
    const r=await send({type:"twitchLogout"});
    box.textContent=(r&&r.note)||"登出失敗："+((r&&r.error)||"無回應")+"\n下一步：重新整理設定頁確認狀態。";
  }catch(e){
    box.textContent="登出失敗："+String(e&&e.message||e)+"\n下一步：重新整理設定頁確認狀態。";
  }
  refreshTwitchStatus();
});
// YouTube／Bilibili 登入：插件未實作 OAuth/代登入，按鈕開官方頁並明示備援，不做死按鈕。
function loginGuide(text,url){
  const box=$("loginGuideBox");box.style.display="block";box.textContent=text;
  const win=window.open(url,"_blank");
  if(!win)box.textContent=text+"\n瀏覽器擋下自動開頁，請手動開："+url;
}
$("ytLoginBtn").addEventListener("click",()=>loginGuide(
  "插件未實作 Google OAuth 登入，已開 YouTube 官方頁請自行登入。",
  "https://www.youtube.com/"));
$("biliLoginBtn").addEventListener("click",()=>loginGuide(
  "已開 Bilibili 官方登入頁請自行登入；插件不讀取/外傳 SESSDATA Cookie。",
  "https://passport.bilibili.com/login"));

// Bilibili QR 掃碼登入：先偵測已登入不重複登入；QR 180 秒倒數/重新產生；
// poll 狀態白話顯示；成功 session 存插件本機（背景處理，遮罩顯示）。
let biliQrTimer=null,biliQrKey="",biliQrLeft=0;
function stopBiliQr(){if(biliQrTimer){clearInterval(biliQrTimer);biliQrTimer=null;}}
async function refreshBiliLoginStatus(){
  const el=$("biliLoginStatus");
  const r=await send({type:"biliLoginStatus"});
  if(!r||!r.ok){el.textContent="Bilibili 登入狀態偵測失敗："+((r&&r.error)||"無回應")+"。下一步：重新整理設定頁，或開 Bilibili 頁確認登入狀態。";return null;}
  el.textContent=r.note+(r.sessionMasked?"｜session "+r.sessionMasked:"");
  $("biliQrBtn").textContent=r.loggedIn?"已登入（重新掃碼同步）":"掃碼登入";
  return r;
}
async function pollBiliQr(){
  if(!biliQrKey)return;
  const r=await send({type:"biliQrPoll",qrcodeKey:biliQrKey});
  const stateEl=$("biliQrState");
  if(r&&r.state==="done"){
    stopBiliQr();biliQrKey="";
    stateEl.textContent=r.note;
    $("biliQrRegen").style.display="none";
    refreshBiliLoginStatus();
    return;
  }
  if(r&&(r.state==="waiting"||r.state==="scanned")){
    stateEl.textContent=r.note+"（QR 剩餘約 "+biliQrLeft+" 秒）";
    return;
  }
  stopBiliQr();
  stateEl.textContent=(r&&(r.note||r.error))||"掃碼登入失敗：無回應。下一步：重新產生 QR 再試。";
  $("biliQrRegen").style.display="";
}
async function startBiliQr(){
  stopBiliQr();
  const area=$("biliQrArea"),stateEl=$("biliQrState");
  area.style.display="block";stateEl.textContent="偵測登入狀態中…";
  const st=await refreshBiliLoginStatus();
  if(st&&st.loggedIn){
    stateEl.textContent="瀏覽器已登入 Bilibili"+(st.account?"（"+st.account+"）":"")+"，不需重複掃碼。若要換帳號，先按「登出 Bilibili」或在官方頁登出後再掃碼。";
    return;
  }
  stateEl.textContent="產生 QR 中…";
  const r=await send({type:"biliQrGenerate"});
  if(!r||!r.ok){stateEl.textContent="QR 產生失敗："+((r&&r.error)||"無回應");$("biliQrRegen").style.display="";return;}
  biliQrKey=r.qrcodeKey;biliQrLeft=r.expiresIn||180;
  try{
    if(typeof AiltQr==="undefined")throw new Error("QR 產生器未載入");
    AiltQr.drawToCanvas($("biliQrCanvas"),r.url,5);
  }catch(e){
    stateEl.textContent="QR 繪製失敗："+String(e&&e.message||e)+"。下一步：重新整理設定頁，或開官方登入頁自行登入。";
    $("biliQrRegen").style.display="";return;
  }
  $("biliQrRegen").style.display="none";
  stateEl.textContent=r.note+"（QR 剩餘約 "+biliQrLeft+" 秒）";
  let tick=0;
  biliQrTimer=setInterval(()=>{
    biliQrLeft-=1;tick+=1;
    if(biliQrLeft<=0){
      stopBiliQr();biliQrKey="";
      stateEl.textContent="QR 已過期（180 秒），請按「重新產生 QR」。";
      $("biliQrRegen").style.display="";
      return;
    }
    if(tick%2===0)pollBiliQr();
    else if(/剩餘約/.test(stateEl.textContent))
      stateEl.textContent=stateEl.textContent.replace(/剩餘約 \d+ 秒/,"剩餘約 "+biliQrLeft+" 秒");
  },1000);
}
$("biliQrBtn").addEventListener("click",startBiliQr);
$("biliQrRegen").addEventListener("click",startBiliQr);
$("biliLogoutBtn").addEventListener("click",async()=>{
  stopBiliQr();biliQrKey="";
  const el=$("biliLoginStatus");el.textContent="登出 Bilibili 中…";
  const r=await send({type:"biliLogout"});
  el.textContent=(r&&r.note)||"登出失敗："+((r&&r.error)||"無回應");
  $("biliQrArea").style.display="none";
  refreshBiliLoginStatus();
});
refreshBiliLoginStatus();
load();
refreshTwitchStatus();
