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
let presets = {};
function send(msg){return new Promise((res)=>{const p=api.runtime.sendMessage(msg,res);if(p&&p.catch)p.catch((e)=>res({ok:false,error:String(e)}));});}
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
  if(r&&r.presets){presets=r.presets;showPresetNote();}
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
      +"\n下一步：①開啟 Windows 本地版（區網模式）②在本地版設定套用同一範本 ③確認上方區網位址/token ④按「連線測試」經代理實翻一句驗證。未連本地版時此範本不可用。";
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
  if(!confirm("恢復預設設定？金鑰與區網 token 會保留，其餘設定回到預設（主要後端：尚未設定、字幕模式：自動、翻譯成繁體中文）。"))return;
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
  $("twitchLogout").disabled=!st.loggedIn;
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
  await saveNow("儲存");
  const box=$("twitchLoginBox");box.style.display="block";box.textContent="取得登入代碼中…";
  const r=await send({type:"twitchDeviceStart",clientId:$("twitchClientId").value.trim()});
  if(!r||!r.ok){box.textContent="登入啟動失敗："+((r&&r.error)||"無回應");refreshTwitchStatus();return;}
  box.dataset.head="請開 "+r.verificationUri+" 輸入代碼："+r.userCode+"\n"+r.note;
  box.textContent=box.dataset.head+"\n等待授權中…不要關閉設定頁。";
  window.open(r.verificationUri,"_blank");
  twitchPollTimer=setTimeout(pollTwitchLogin,Math.max(1,r.interval||5)*1000);
});
$("twitchLogout").addEventListener("click",async()=>{
  stopTwitchPoll();
  const r=await send({type:"twitchLogout"});
  const box=$("twitchLoginBox");box.style.display="block";
  box.textContent=(r&&r.note)||"登出失敗："+((r&&r.error)||"無回應");
  refreshTwitchStatus();
});
load();
refreshTwitchStatus();
