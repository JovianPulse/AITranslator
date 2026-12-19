"use strict";
const api=(typeof browser!=="undefined")?browser:chrome;const $=(id)=>document.getElementById(id);
const FIELDS=["mode","backend","fallback","sttEndpoint","sttModel","sttKey","translateEndpoint","translateModel","translateKey","localUrl","localToken","targetLang","sourceLang"];
const DEFAULTS={mode:"auto",backend:"none",fallback:"auto",sttEndpoint:"https://api.openai.com/v1",sttModel:"whisper-1",sttKey:"",translateEndpoint:"https://api.openai.com/v1",translateModel:"gpt-4o-mini",translateKey:"",localUrl:"http://192.168.1.10:8772",localToken:"",targetLang:"zh-TW",sourceLang:"auto",bilingual:true,fontSize:20,bgOpacity:0.65,enabled:true};
function readForm(){const s={};for(const f of FIELDS)s[f]=$(f).value.trim();s.bilingual=$("bilingual").checked;s.fontSize=Number($("fontSize").value)||20;s.bgOpacity=Number($("bgOpacity").value);if(isNaN(s.bgOpacity))s.bgOpacity=0.65;return s;}
async function refreshRecommend(){const r=await new Promise((res)=>{const p=api.runtime.sendMessage({type:"recommend"},res);if(p&&p.catch)p.catch(()=>res(null));});
$("recommend").textContent=r&&r.recommend?"只推薦一條路徑："+r.recommend.label+"\n"+r.recommend.reason+"\n優先序：字幕軌 → 本地後端 → 雲端。":"推薦路徑讀取失敗，請重新整理設定頁。";}
async function load(){const got=await api.storage.local.get("settings");const s=Object.assign({},DEFAULTS,got.settings||{});
for(const f of FIELDS)$(f).value=s[f]!=null?s[f]:"";$("bilingual").checked=!!s.bilingual;$("fontSize").value=s.fontSize;$("bgOpacity").value=s.bgOpacity;refreshRecommend();}
async function requestHostPermissions(s){const origins=[];for(const u of[s.sttEndpoint,s.translateEndpoint,s.localUrl]){try{if(u)origins.push(new URL(u).origin+"/*");}catch(e){}}
if(origins.length&&api.permissions&&api.permissions.request){try{await api.permissions.request({origins});}catch(e){}}}
$("save").addEventListener("click",async()=>{const s=readForm();const got=await api.storage.local.get("settings");
await api.storage.local.set({settings:Object.assign({},got.settings||{},s)});await requestHostPermissions(s);
$("result").textContent="已儲存。回到影片頁重新整理即可生效。";refreshRecommend();});
$("test").addEventListener("click",async()=>{const s=readForm();await requestHostPermissions(s);$("result").textContent="測試中…";
const r=await new Promise((resolve)=>{const p=api.runtime.sendMessage({type:"testConnection",settings:s},resolve);if(p&&p.catch)p.catch((e)=>resolve({ok:false,error:String(e)}));});
$("result").textContent=r&&r.ok?"連線成功（"+r.ms+"ms）\n"+(r.detail||""):"連線失敗："+((r&&r.error)||"背景無回應")+"\n下一步：檢查端點、模型、金鑰／token 與區網。";});
load();
