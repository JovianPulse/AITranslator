"use strict";
const api=(typeof browser!=="undefined")?browser:chrome;const $=(id)=>document.getElementById(id);
const LANGS=[["zh-TW","繁體中文"],["zh-CN","簡體中文"],["en","English"],["ja","日本語"],["ko","한국어"],["es","español"],["fr","français"],["de","Deutsch"],["vi","tiếng Việt"],["th","ภาษาไทย"],["id","Bahasa Indonesia"]];
for(const id of["targetLang","langA","langB"])for(const[v,t]of LANGS){const o=document.createElement("option");o.value=v;o.textContent=t;$(id).appendChild(o);}
$("targetLang").value="zh-TW";$("langA").value="zh-TW";$("langB").value="ja";
function show(tab){document.querySelectorAll(".tabs button").forEach((b)=>b.classList.toggle("on",b.dataset.tab===tab));$("tab-text").classList.toggle("hidden",tab!=="text");$("tab-voice").classList.toggle("hidden",tab!=="voice");}
document.querySelectorAll(".tabs button").forEach((b)=>b.addEventListener("click",()=>show(b.dataset.tab)));
show(location.hash==="#voice"?"voice":"text");
function send(msg){return new Promise((res)=>{let done=false;const fin=(r)=>{if(!done){done=true;res(r||{ok:false,error:"插件背景無回應"});}};const timer=setTimeout(()=>fin({ok:false,error:"插件背景逾時無回應（65 秒）。下一步：重新整理此頁；仍不行請重新載入插件。"}),65000);const wrap=(r)=>{clearTimeout(timer);fin(r);};try{const p=api.runtime.sendMessage(msg,wrap);if(p&&p.then)p.then(wrap,(e)=>wrap({ok:false,error:String(e)}));}catch(e){wrap({ok:false,error:String(e)});}});}
$("translateBtn").addEventListener("click",async()=>{const text=$("textInput").value.trim();if(!text){$("textOut").textContent="請先貼上文字。";return;}$("textOut").textContent="翻譯中…";
const r=await send({type:"translate",text,targetLang:$("targetLang").value});
$("textOut").textContent=r&&r.ok?r.translated:"翻譯失敗："+((r&&r.error)||"無回應")+"\n下一步：到插件設定檢查後端與連線測試。";});
$("copyBtn").addEventListener("click",()=>navigator.clipboard&&navigator.clipboard.writeText($("textOut").textContent));
$("imageFile").addEventListener("change",()=>{const f=$("imageFile").files[0];if(!f)return;
if(f.size>8*1024*1024){$("textOut").textContent="圖片太大（上限 8MB），請先裁切或壓縮。";return;}
const reader=new FileReader();reader.onload=async()=>{$("textOut").textContent="圖片辨識與翻譯中…";
const r=await send({type:"ocr",dataUrl:reader.result,targetLang:$("targetLang").value});
$("textOut").textContent=r&&r.ok?"原文：\n"+r.text+"\n\n譯文：\n"+r.translated:"圖片翻譯失敗："+((r&&r.error)||"無回應");};
reader.readAsDataURL(f);});
let recorder=null,chunks=[],activeSide=null;
async function toggleRecord(side){const btn=$(side==="A"?"recA":"recB");
if(recorder&&activeSide===side){recorder.stop();return;}
if(recorder){$("voiceStatus").textContent="另一邊正在錄音，請先結束。";return;}
try{const stream=await navigator.mediaDevices.getUserMedia({audio:true});
chunks=[];activeSide=side;recorder=new MediaRecorder(stream);
recorder.ondataavailable=(e)=>{if(e.data.size)chunks.push(e.data);};
recorder.onstop=async()=>{stream.getTracks().forEach((t)=>t.stop());btn.classList.remove("rec");btn.textContent=side==="A"?"🎙 我來說":"🎙 對方說";
const blob=new Blob(chunks,{type:recorder.mimeType||"audio/webm"});recorder=null;activeSide=null;
$("voiceStatus").textContent="辨識與翻譯中…";
const b64=await new Promise((res)=>{const r=new FileReader();r.onload=()=>res(String(r.result).split(",")[1]);r.readAsDataURL(blob);});
const src=side==="A"?$("langA").value:$("langB").value;const dst=side==="A"?$("langB").value:$("langA").value;
const r=await send({type:"transcribe",audioBase64:b64,mime:blob.type,sourceLang:src,targetLang:dst,segment:{session:"voice-"+Date.now(),final:true}});
const out=$(side==="A"?"outA":"outB");
if(r&&r.ok){out.textContent=(r.text||"（沒聽清楚）")+"\n→ "+(r.translated||"");$("voiceStatus").textContent="完成（後端 "+r.backend+"，約 "+(r.ms/1000).toFixed(1)+" 秒）。";
if($("tts").checked&&r.translated&&window.speechSynthesis){const u=new SpeechSynthesisUtterance(r.translated);u.lang=dst;speechSynthesis.speak(u);}}
else{$("voiceStatus").textContent="失敗："+((r&&r.error)||"無回應")+"\n下一步：檢查麥克風權限與後端設定。";}};
recorder.start();btn.classList.add("rec");btn.textContent="■ 結束說話";$("voiceStatus").textContent="錄音中…說完再點按結束。";
}catch(e){$("voiceStatus").textContent="無法使用麥克風："+e.message+"\n下一步：允許此頁面麥克風權限後重試。";}}
$("recA").addEventListener("click",()=>toggleRecord("A"));
$("recB").addEventListener("click",()=>toggleRecord("B"));
