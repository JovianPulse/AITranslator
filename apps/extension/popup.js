"use strict";
const api=(typeof browser!=="undefined")?browser:chrome;const $=(id)=>document.getElementById(id);
const LANGS=[["zh-TW","繁體中文"],["zh-CN","簡體中文"],["en","English"],["ja","日本語"],["ko","한국어"],["es","español"],["fr","français"],["de","Deutsch"],["vi","tiếng Việt"],["th","ภาษาไทย"],["id","Bahasa Indonesia"]];
for(const[v,t]of LANGS){const o=document.createElement("option");o.value=v;o.textContent=t;$("targetLang").appendChild(o);}
let settings={};
async function load(){const got=await api.storage.local.get("settings");settings=Object.assign({enabled:true,bilingual:true,targetLang:"zh-TW",backend:"none",refineEnabled:true,searchTranslateEnabled:true},got.settings||{});render();
const r=await sendMsg({type:"recommend"});
const rec=r&&r.recommend;const st=r&&r.status;const confList=st?[st.local.configured?"本地版":null,st.openai.configured?"雲端/本機相容":null].filter(Boolean):[];const conf=st?("\n已設定："+(confList.length?confList.join("＋"):"無")):"";$("status").textContent=rec?"推薦路徑："+rec.label+"\n"+rec.reason+conf+"\n下一步：開啟 YouTube／Twitch／Bilibili 影片，有字幕軌請開 CC（Bilibili 官方 CC/AI 字幕優先，無字幕擷取播放音訊）。":"尚未設定後端：點下方設定，選本地版或雲端。插件不能連 Muse。";}
function render(){$("enabledBtn").textContent=settings.enabled?"字幕翻譯：開啟中（點按關閉）":"字幕翻譯：已關閉（點按開啟）";$("enabledBtn").classList.toggle("off",!settings.enabled);$("bilingual").checked=!!settings.bilingual;$("refineEnabled").checked=settings.refineEnabled!==false;$("biliTranslateResults").checked=settings.searchTranslateEnabled!==false;$("targetLang").value=settings.targetLang;}
async function save(patch){const got=await api.storage.local.get("settings");settings=Object.assign({},got.settings||{},patch);await api.storage.local.set({settings});render();}
document.querySelectorAll(".tabs button").forEach((b)=>b.addEventListener("click",()=>{document.querySelectorAll(".tabs button").forEach((x)=>x.classList.toggle("on",x===b));for(const t of["video","text","voice","search"])$("tab-"+t).classList.toggle("hidden",t!==b.dataset.tab);}));
$("enabledBtn").addEventListener("click",()=>save({enabled:!settings.enabled}));
$("bilingual").addEventListener("change",(e)=>save({bilingual:e.target.checked}));
$("refineEnabled").addEventListener("change",(e)=>save({refineEnabled:e.target.checked}));
$("targetLang").addEventListener("change",(e)=>save({targetLang:e.target.value}));
$("textTranslate").addEventListener("click",async()=>{const text=$("textInput").value.trim();if(!text){$("textResult").textContent="請先貼上文字。";return;}$("textResult").textContent="翻譯中…";
const r=await sendMsg({type:"translate",text});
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
if(platform==="bilibili"&&typeof AiltBilibili!=="undefined")return AiltBilibili.searchPageUrl($("biliType").value,String(query||"").trim());
return "https://www.youtube.com/results?search_query="+q+(liveOnly?"&sp=EgJAAQ%3D%3D":"");}
api.storage.local.get("settings").then((got)=>{const s=(got&&got.settings)||{};$("searchLive").checked=s.searchLiveOnly!==false;}).catch(()=>{});
$("searchOpen").addEventListener("click",async()=>{const q=$("searchQ").value.trim();const liveOnly=$("searchLive").checked;
const got=await api.storage.local.get("settings");await api.storage.local.set({settings:Object.assign({},got.settings||{},{searchLiveOnly:liveOnly})});
if(!q){$("searchNote").textContent="請先輸入關鍵字。";return;}
window.open(buildSearchUrl($("searchPlatform").value,q,liveOnly),"_blank");});

// v0.6.0 Twitch 搜尋：未登入走免金鑰公開目錄備援（非全站），官方登入後走 Helix 完整搜尋。
// 未設定時搜尋入口直接給引導（guidance），不假裝有完整搜尋。
let twitchCursor="";
function sendMsg(msg){return new Promise((res)=>{let done=false;const fin=(r)=>{if(!done){done=true;res(r||{ok:false,error:"插件背景無回應"});}};const timer=setTimeout(()=>fin({ok:false,error:"插件背景逾時無回應（65 秒）。下一步：重新開啟 popup；仍不行請重新載入插件。"}),65000);const wrap=(r)=>{clearTimeout(timer);fin(r);};try{const p=api.runtime.sendMessage(msg,wrap);if(p&&p.then)p.then(wrap,(e)=>wrap({ok:false,error:String(e)}));}catch(e){wrap({ok:false,error:String(e)});}});}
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
$("twitchLoginSettings").addEventListener("click",()=>{window.open(api.runtime.getURL("options.html")+"#twitch","_blank");});
$("searchTwitch").addEventListener("click",()=>runTwitchSearch(false,false));
$("searchNext").addEventListener("click",()=>runTwitchSearch(false,true));
$("searchDirectory").addEventListener("click",()=>runTwitchSearch(true,false));
$("searchPlatform").addEventListener("change",refreshTwitchGuidance);
refreshTwitchGuidance();


// v0.7.0 Bilibili 搜尋：影片/直播/番劇、排序、下一頁、歷史；
// 關鍵字送 Bilibili（WBI 簽名、未登入、不讀 SESSDATA），412 明示＋搜尋頁備援。
let biliPage=1,biliFallbackUrl="";
function biliOrders(){const t=$("biliType").value;const sel=$("biliOrder");sel.innerHTML="";
  const orders=(typeof AiltBilibili!=="undefined"&&AiltBilibili.SEARCH_TYPES[t])?AiltBilibili.SEARCH_TYPES[t].orders:[["totalrank","綜合排序"]];
  for(const[v,label]of orders){const o=document.createElement("option");o.value=v;o.textContent=label;sel.appendChild(o);}}
async function biliHistoryRender(){
  const got=await api.storage.local.get("bilibiliSearchHistory");
  const hist=(got&&got.bilibiliSearchHistory)||[];
  const box=$("biliHistory");box.innerHTML="";
  if(!hist.length)return;
  const head=document.createElement("div");head.style.cssText="font-size:13px;color:#555";
  head.textContent="搜尋歷史（點按重搜）：";box.appendChild(head);
  for(const h of hist.slice(0,8)){
    const b=document.createElement("button");
    b.style.cssText="display:inline-block;margin:4px 4px 0 0;padding:6px 10px;border:1px solid #ccc;border-radius:999px;background:#fff;cursor:pointer;font-size:13px";
    b.textContent=h.keyword+"（"+({video:"影片",live_room:"直播",media_bangumi:"番劇"}[h.type]||h.type)+"）";
    b.addEventListener("click",()=>{$("searchQ").value=h.keyword;$("biliType").value=h.type;biliOrders();runBilibiliSearch(1);});
    box.appendChild(b);
  }
  const clr=document.createElement("button");
  clr.style.cssText="display:inline-block;margin:4px 0 0 4px;padding:6px 10px;border:1px solid #ccc;border-radius:999px;background:#fff;cursor:pointer;font-size:13px";
  clr.textContent="清除歷史";
  clr.addEventListener("click",async()=>{await api.storage.local.set({bilibiliSearchHistory:[]});biliHistoryRender();});
  box.appendChild(clr);
}
async function biliHistoryAdd(keyword,type){
  const got=await api.storage.local.get("bilibiliSearchHistory");
  let hist=((got&&got.bilibiliSearchHistory)||[]).filter((h)=>!(h.keyword===keyword&&h.type===type));
  hist.unshift({keyword,type,at:Date.now()});hist=hist.slice(0,20);
  await api.storage.local.set({bilibiliSearchHistory:hist});biliHistoryRender();
}
let biliLastResults=null,biliShowOriginal=false,biliTranslateNote="";
function renderBilibiliResults(r){
  const box=$("searchResults");box.innerHTML="";
  $("biliNext").style.display=(r&&r.ok&&r.hasNext)?"block":"none";
  biliFallbackUrl=(r&&r.fallbackUrl)||"";
  $("biliFallback").style.display=(r&&r.canFallback&&biliFallbackUrl)?"block":"none";
  $("biliToggleOriginal").style.display=(r&&r.ok&&r.results&&r.results.length)?"block":"none";
  if(!r){box.textContent="搜尋無回應。下一步：確認網路後再試，或開 Bilibili 搜尋頁。";return;}
  if(!r.ok){box.textContent="搜尋失敗："+(r.error||"未知錯誤");return;}
  const head=document.createElement("div");
  head.style.cssText="font-size:13px;background:#eef4ff;border-radius:8px;padding:10px;white-space:pre-wrap";
  head.textContent="來源："+r.sourceLabel+"\n"+r.note+(biliTranslateNote?"\n"+biliTranslateNote:"");box.appendChild(head);
  if(!r.results||!r.results.length){
    const d=document.createElement("div");d.style.cssText="font-size:13px;padding:10px";
    d.textContent="沒有結果（番劇可能受地區限制）。下一步：換關鍵字、換類型，或開 Bilibili 搜尋頁確認。";
    box.appendChild(d);return;
  }
  for(const it of r.results){
    const title=biliShowOriginal?it.title:(it.titleT||it.title);
    const author=biliShowOriginal?it.author:(it.authorT||it.author);
    const desc=biliShowOriginal?it.desc:(it.descT||it.desc);
    const b=document.createElement("button");
    b.style.cssText="display:block;width:100%;text-align:left;padding:10px;margin-top:6px;border:1px solid #ccc;border-radius:8px;background:#fff;cursor:pointer;font-size:14px;white-space:pre-wrap";
    b.textContent=title+(author?"\n"+author:"")+(desc?"\n"+desc:"")+(it.meta?"\n"+it.meta:"")+"\n"+it.url;
    b.addEventListener("click",async()=>{
      // 播放前查證：下架/地區付費先明示，不直接開官方錯誤頁
      const st=await sendMsg({type:"bilibiliStatus",url:it.url});
      const pb=st&&st.playback;
      if(pb&&pb.level==="blocked"){
        const warn=document.createElement("div");
        warn.style.cssText="font-size:13px;background:#fff1f1;border:1px solid #e5a3a3;border-radius:8px;padding:10px;white-space:pre-wrap;margin-top:6px";
        warn.textContent=pb.message+"\n下一步："+pb.next_step;
        const open=document.createElement("button");
        open.textContent="在 Bilibili 開啟（官方頁確認）";
        open.style.cssText="display:block;width:100%;padding:10px;margin-top:6px;border-radius:8px;cursor:pointer";
        open.addEventListener("click",()=>window.open(it.url,"_blank"));
        warn.appendChild(open);box.appendChild(warn);return;
      }
      if(pb&&pb.level==="warn")$("searchResults").dataset.biliWarn=pb.message;
      window.open(it.url,"_blank");
    });
    box.appendChild(b);
  }
}
async function translateBilibiliResults(r){
  // 標題/簡介/UP主批次翻譯＋去重快取（background 統計）；失敗保留原文。
  biliTranslateNote="";
  if(!r||!r.ok||!r.results||!r.results.length||!$("biliTranslateResults").checked)return r;
  const texts=[];
  for(const it of r.results){texts.push(it.title||"",it.desc||"",it.author||"");}
  const tr=await sendMsg({type:"translateSearch",texts});
  if(!tr||!tr.ok||!Array.isArray(tr.results)){
    biliTranslateNote="搜尋結果翻譯失敗，已保留原文："+((tr&&tr.error)||"後端無回應")+"（檢查後端設定後重搜）";
    return r;
  }
  r.results.forEach((it,i)=>{
    const t=tr.results[i*3],d=tr.results[i*3+1],a=tr.results[i*3+2];
    if(t&&t.ok&&t.translated)it.titleT=t.translated;
    if(d&&d.ok&&d.translated)it.descT=d.translated;
    if(a&&a.ok&&a.translated)it.authorT=a.translated;
  });
  const st=tr.stats||{};
  biliTranslateNote="搜尋結果已批次翻譯（"+(tr.backend||"既有後端")+"）：共 "+st.total+" 則、去重後 "+st.unique+" 則（省 "+st.dedupSaved+"）、快取命中 "+st.cacheHits+"、實際送出 "+st.sent+"。點「切換原文／譯文」可看原文。";
  return r;
}
async function runBilibiliSearch(page){
  const useT=$("biliUseTranslatedKeyword").checked&&$("biliKeywordTranslated").value.trim();
  const q=useT?$("biliKeywordTranslated").value.trim():$("searchQ").value.trim();
  const type=$("biliType").value;const order=$("biliOrder").value;
  if(!q){$("searchResults").textContent="請先輸入關鍵字，或貼 BV/av/ep/ss/直播/b23 連結。";return;}
  biliPage=page||1;biliShowOriginal=false;
  if(typeof AiltBilibili!=="undefined"){
    const parsed=AiltBilibili.parseBilibiliUrl(q);
    if(parsed&&parsed.kind==="short"){
      $("searchResults").textContent="解析 b23 短連結中…";
      const rr=await sendMsg({type:"bilibiliResolve",url:q});
      if(rr&&rr.ok){renderBilibiliResults({ok:true,sourceLabel:"b23 短連結解析",
        note:"已解析："+rr.parsed.label+"。點結果開啟頁面。",
        results:[{title:rr.parsed.label,author:"",desc:"",meta:"",url:rr.parsed.url}],
        hasNext:false,fallbackUrl:""});}
      else{$("searchResults").textContent="解析失敗："+((rr&&rr.error)||"無回應");}
      return;
    }
  }
  $("searchResults").textContent="搜尋 Bilibili 中…（關鍵字送到 Bilibili，未登入查詢）"+(useT?"（使用譯後關鍵字："+q+"）":"");
  const r=await sendMsg({type:"bilibiliSearch",keyword:q,searchType:type,order,page:biliPage});
  if(r&&r.ok&&r.source!=="link")biliHistoryAdd(q,type);
  biliLastResults=await translateBilibiliResults(r);
  renderBilibiliResults(biliLastResults);
}
$("biliToggleOriginal").addEventListener("click",()=>{
  biliShowOriginal=!biliShowOriginal;
  if(biliLastResults)renderBilibiliResults(biliLastResults);
});
$("biliTranslateResults").addEventListener("change",async(e)=>{
  await save({searchTranslateEnabled:e.target.checked});
  if(e.target.checked&&biliLastResults){biliLastResults=await translateBilibiliResults(biliLastResults);renderBilibiliResults(biliLastResults);}
  else if(biliLastResults)renderBilibiliResults(biliLastResults);
});
$("biliKeywordTranslate").addEventListener("click",async()=>{
  const q=$("searchQ").value.trim();const lang=$("biliKeywordLang").value;
  if(!q){$("biliKeywordNote").textContent="請先輸入關鍵字。";return;}
  if(!lang){$("biliKeywordNote").textContent="先選要翻成的語言（簡中／日文／英文），或不翻譯直接搜尋。";return;}
  $("biliKeywordNote").textContent="翻譯關鍵字中…";
  const r=await sendMsg({type:"translate",text:q,targetLang:lang,sourceLang:"auto",purpose:"keyword"});
  if(r&&r.ok&&r.translated){
    $("biliKeywordTranslated").value=r.translated.trim();
    $("biliUseTranslatedKeyword").checked=true;
    $("biliKeywordNote").textContent="譯後關鍵字已填入下方欄位，可自行修改；勾選「使用譯後關鍵字搜尋」時才會用它搜尋，取消勾選用原文。";
  }else{
    $("biliKeywordNote").textContent="關鍵字翻譯失敗，保留原文搜尋："+((r&&r.error)||"後端無回應");
  }
});
function refreshSearchPlatform(){
  const platform=$("searchPlatform").value;const isBili=platform==="bilibili";
  $("biliControls").classList.toggle("hidden",!isBili);
  $("searchTwitch").style.display=isBili?"none":"";
  $("searchLive").closest("label").style.display=isBili?"none":"";
  $("searchGuidance").style.display=isBili?"none":"";
  if(isBili){biliOrders();biliHistoryRender();
    $("searchNote").textContent="Bilibili：上方搜尋（影片/直播/番劇、排序、下一頁、歷史），或「開啟平台搜尋頁」開 Bilibili 搜尋頁。貼 BV/av/多P/ep/ss/直播/b23 連結可直接辨識開啟。";}
  else{$("biliNext").style.display="none";$("biliFallback").style.display="none";
    $("searchNote").textContent="搜尋三路、來源明講：①頁面 DOM（主路徑）：開啟平台自己的搜尋頁（YouTube 帶直播篩選參數；Twitch 請在搜尋頁點「直播」分頁），再點「聊」→「搜尋直播」→「讀本頁搜尋結果」。②Twitch 免金鑰公開目錄備援：精確頻道／分類＋熱門與中・日・英・韓目錄過濾，非全站搜尋。③Twitch 官方登入後走 Helix 完整搜尋（設定頁照 5 步自建 Client ID 登入）。";
    refreshTwitchGuidance();}
}
$("searchBilibili").addEventListener("click",()=>runBilibiliSearch(1));
$("biliNext").addEventListener("click",()=>runBilibiliSearch(biliPage+1));
$("biliFallback").addEventListener("click",()=>{if(biliFallbackUrl)window.open(biliFallbackUrl,"_blank");});
$("biliType").addEventListener("change",biliOrders);
$("searchPlatform").addEventListener("change",refreshSearchPlatform);
refreshSearchPlatform();
