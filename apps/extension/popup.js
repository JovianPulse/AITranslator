"use strict";
const api=(typeof browser!=="undefined")?browser:chrome;const $=(id)=>document.getElementById(id);
const LANGS=[["zh-TW","繁體中文"],["zh-CN","簡體中文"],["en","English"],["ja","日本語"],["ko","한국어"],["es","español"],["fr","français"],["de","Deutsch"],["vi","tiếng Việt"],["th","ภาษาไทย"],["id","Bahasa Indonesia"]];
for(const[v,t]of LANGS){const o=document.createElement("option");o.value=v;o.textContent=t;$("targetLang").appendChild(o);}
let settings={};
async function load(){const got=await api.storage.local.get("settings");settings=Object.assign({enabled:true,bilingual:true,targetLang:"zh-TW",backend:"none"},got.settings||{});render();
const r=await new Promise((res)=>{const p=api.runtime.sendMessage({type:"recommend"},res);if(p&&p.catch)p.catch(()=>res(null));});
const rec=r&&r.recommend;const st=r&&r.status;const confList=st?[st.local.configured?"本地版":null,st.openai.configured?"雲端/本機相容":null].filter(Boolean):[];const conf=st?("\n已設定："+(confList.length?confList.join("＋"):"無")):"";$("status").textContent=rec?"推薦路徑："+rec.label+"\n"+rec.reason+conf+"\n下一步：開啟 YouTube／Twitch 影片，有字幕軌請開 CC。":"尚未設定後端：點下方設定，選本地版或雲端。插件不能連 Muse。";}
function render(){$("enabledBtn").textContent=settings.enabled?"字幕翻譯：開啟中（點按關閉）":"字幕翻譯：已關閉（點按開啟）";$("enabledBtn").classList.toggle("off",!settings.enabled);$("bilingual").checked=!!settings.bilingual;$("targetLang").value=settings.targetLang;}
async function save(patch){const got=await api.storage.local.get("settings");settings=Object.assign({},got.settings||{},patch);await api.storage.local.set({settings});render();}
document.querySelectorAll(".tabs button").forEach((b)=>b.addEventListener("click",()=>{document.querySelectorAll(".tabs button").forEach((x)=>x.classList.toggle("on",x===b));for(const t of["video","text","voice","search"])$("tab-"+t).classList.toggle("hidden",t!==b.dataset.tab);}));
$("enabledBtn").addEventListener("click",()=>save({enabled:!settings.enabled}));
$("bilingual").addEventListener("change",(e)=>save({bilingual:e.target.checked}));
$("targetLang").addEventListener("change",(e)=>save({targetLang:e.target.value}));
$("textTranslate").addEventListener("click",async()=>{const text=$("textInput").value.trim();if(!text){$("textResult").textContent="請先貼上文字。";return;}$("textResult").textContent="翻譯中…";
const r=await new Promise((res)=>{const p=api.runtime.sendMessage({type:"translate",text},res);if(p&&p.catch)p.catch((e)=>res({ok:false,error:String(e)}));});
$("textResult").textContent=r&&r.ok?r.translated+(r.fallbackUsed?"\n（主後端失敗，已用備援後端）":""):"翻譯失敗："+((r&&r.error)||"無回應")+"\n下一步：檢查後端設定與連線測試。";});
$("copyText").addEventListener("click",()=>navigator.clipboard&&navigator.clipboard.writeText($("textResult").textContent));
function openApp(hash){window.open(api.runtime.getURL("app.html"+hash));}
$("openImage").addEventListener("click",()=>openApp("#image"));
$("openVoice").addEventListener("click",()=>openApp("#voice"));
$("openOptions").addEventListener("click",()=>{if(api.runtime.openOptionsPage)api.runtime.openOptionsPage();else window.open(api.runtime.getURL("options.html"));});
load();

// v0.5.0 搜尋入口（免金鑰：開平台搜尋頁；與 chat.js buildSearchUrl 同規則）
try{$("ver").textContent="v"+api.runtime.getManifest().version;}catch(e){}
function buildSearchUrl(platform,query,liveOnly){const q=encodeURIComponent(String(query||"").trim());if(!q)return "";
if(platform==="twitch")return "https://www.twitch.tv/search?term="+q;
return "https://www.youtube.com/results?search_query="+q+(liveOnly?"&sp=EgJAAQ%3D%3D":"");}
api.storage.local.get("settings").then((got)=>{const s=(got&&got.settings)||{};$("searchLive").checked=s.searchLiveOnly!==false;}).catch(()=>{});
$("searchOpen").addEventListener("click",async()=>{const q=$("searchQ").value.trim();const liveOnly=$("searchLive").checked;
const got=await api.storage.local.get("settings");await api.storage.local.set({settings:Object.assign({},got.settings||{},{searchLiveOnly:liveOnly})});
if(!q){$("searchNote").textContent="請先輸入關鍵字。";return;}
window.open(buildSearchUrl($("searchPlatform").value,q,liveOnly),"_blank");});

// v0.6.0 Twitch 搜尋：未登入走免金鑰公開目錄備援（非全站），官方登入後走 Helix 完整搜尋。
// 未設定時搜尋入口直接給引導（guidance），不假裝有完整搜尋。
let twitchCursor="";
function sendMsg(msg){return new Promise((res)=>{const p=api.runtime.sendMessage(msg,res);if(p&&p.catch)p.catch((e)=>res({ok:false,error:String(e)}));});}
async function refreshTwitchGuidance(){
  const r=await sendMsg({type:"twitchAuthStatus"});
  const g=$("searchGuidance");
  if(r&&r.ok){g.textContent=r.guidance+(r.status.loggedIn?"":" 點下方「後端與雲端設定」→「Twitch 官方登入搜尋」照 5 步登入。");}
  else g.textContent="Twitch 登入狀態讀取失敗；仍可開平台搜尋頁讀 DOM 結果。";
}
function renderTwitchResults(r){
  const box=$("searchResults");box.innerHTML="";
  $("searchNext").style.display=(r&&r.nextCursor)?"block":"none";
  $("searchDirectory").style.display=(r&&r.canDirectory)?"block":"none";
  if(!r){box.textContent="搜尋無回應。下一步：確認網路後再試，或開平台搜尋頁讀 DOM 結果。";return;}
  if(r.guidance)$("searchGuidance").textContent=r.guidance;
  if(!r.ok){box.textContent="搜尋失敗："+(r.error||"未知錯誤");return;}
  const head=document.createElement("div");
  head.style.cssText="font-size:13px;background:#eef4ff;border-radius:8px;padding:10px;white-space:pre-wrap";
  head.textContent="來源："+r.sourceLabel+"\n"+r.note;
  box.appendChild(head);
  if(!r.results||!r.results.length){
    const d=document.createElement("div");d.style.cssText="font-size:13px;padding:10px";
    d.textContent=r.source==="directory"
      ?"目錄備援沒找到符合的直播（非全站搜尋，找不到不代表沒開播）。下一步：換關鍵字、取消「只看直播」、開平台搜尋頁讀 DOM，或官方登入走 Helix 完整搜尋。"
      :"Helix 沒找到符合的頻道。下一步：換關鍵字或取消「只看直播」再搜。";
    box.appendChild(d);return;
  }
  for(const it of r.results){
    const b=document.createElement("button");
    b.style.cssText="display:block;width:100%;text-align:left;padding:10px;margin-top:6px;border:1px solid #ccc;border-radius:8px;background:#fff;cursor:pointer;font-size:14px";
    b.textContent=it.channel+"（"+it.login+"）\n"+it.title+"\n"+it.meta;
    b.addEventListener("click",async()=>{
      const got=await api.storage.local.get("settings");
      await api.storage.local.set({settings:Object.assign({},got.settings||{},{chatEnabled:true})});
      window.open(it.url,"_blank");
    });
    box.appendChild(b);
  }
}
async function runTwitchSearch(forceDirectory,useCursor){
  const q=$("searchQ").value.trim();const liveOnly=$("searchLive").checked;
  if($("searchPlatform").value!=="twitch"){
    $("searchResults").textContent="目錄備援／Helix 只適用 Twitch；YouTube 請用「開啟平台搜尋頁」讀 DOM 結果。";return;
  }
  if(!q){$("searchResults").textContent="請先輸入關鍵字。";return;}
  const got=await api.storage.local.get("settings");
  await api.storage.local.set({settings:Object.assign({},got.settings||{},{searchLiveOnly:liveOnly})});
  $("searchResults").textContent="搜尋中…（未登入走公開目錄備援，已登入走 Helix）";
  const r=await sendMsg({type:"twitchSearch",query:q,liveOnly,forceDirectory:!!forceDirectory,cursor:useCursor?twitchCursor:""});
  twitchCursor=(r&&r.nextCursor)||"";
  renderTwitchResults(r);
}
$("searchTwitch").addEventListener("click",()=>runTwitchSearch(false,false));
$("searchNext").addEventListener("click",()=>runTwitchSearch(false,true));
$("searchDirectory").addEventListener("click",()=>runTwitchSearch(true,false));
$("searchPlatform").addEventListener("change",refreshTwitchGuidance);
refreshTwitchGuidance();
