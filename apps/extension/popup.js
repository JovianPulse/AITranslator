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
