package com.ailivetranslate.app;

// v1.6.21 播放器頁面注入腳本（純字串邏輯，JVM 單元測試可驗）。
// 邊界：只處理官方頁面「登入提示」彈窗的關閉（等同使用者按其關閉鈕）
// 與播放器網頁全屏排版；不讀/傳 Cookie、不要求 SESSDATA、不代登入、
// 不攔截 API、不偽造登入狀態、不繞登入牆/會員/地區/付費內容。
// 內容本身需要登入時，官方播放器仍會顯示其限制，本腳本不會解鎖。
final class PlayerScripts {
    private PlayerScripts() {}

    /** Bilibili 官方頁 mini-login 登入提示自動關閉。
     *  使用者實測（v1.6.20，禁止轉載影片官方頁路徑）：播放中會跳
     *  登入視窗。官方桌面頁未登入時由 miniLogin 模組定時彈出
     *  .bili-mini-mask 登入提示並暫停播放；其關閉鈕為
     *  .bili-mini-close-icon。本腳本以 MutationObserver＋定時檢查
     *  點擊該關閉鈕（合法關閉提示，不是繞過登入牆），關閉後若
     *  影片是被彈窗暫停（非使用者暫停）則恢復播放；小型登入
     *  tip/popover 以 CSS 隱藏，不碰播放器控制列。autoClose=false
     *  時不關閉、不隱藏，使用者可自行在官方頁手動登入。 */
    static String biliLoginPromptScript(boolean autoClose) {
        return "(function(){var AUTO=" + (autoClose ? "true" : "false") + ";"
            + "window.__ailiveBiliLoginAuto=AUTO;"
            + "var st=document.getElementById('ailive-bili-login-style');"
            + "if(!st){st=document.createElement('style');"
            + "st.id='ailive-bili-login-style';"
            + "(document.head||document.documentElement).appendChild(st);}"
            + "st.textContent=AUTO?'.login-tip,.login-panel-popover,"
            + ".unlogin-popover{display:none!important}':'';"
            + "if(window.__ailiveBiliLoginInstalled){"
            + "if(window.__ailiveBiliLoginClose)"
            + "window.__ailiveBiliLoginClose();return 'reinstalled';}"
            + "window.__ailiveBiliLoginInstalled=1;"
            + "window.__ailiveBiliLoginClosed=0;"
            + "function visible(el){if(!el)return false;"
            + "var s=getComputedStyle(el);var r=el.getBoundingClientRect();"
            + "return s.display!=='none'&&s.visibility!=='hidden'"
            + "&&r.width>0&&r.height>0;}"
            + "function closePrompt(){"
            + "if(!window.__ailiveBiliLoginAuto)return 'off';"
            + "var masks=document.querySelectorAll("
            + "'.bili-mini-mask,.bili-mini-login');"
            + "var acted=0;"
            + "masks.forEach(function(m){if(!visible(m))return;"
            + "var btn=m.querySelector('.bili-mini-close-icon,"
            + ".bili-login-close,.close-icon,.close');"
            + "if(btn){btn.click();acted++;}"
            + "setTimeout(function(){"
            + "if(visible(m))m.style.setProperty('display','none',"
            + "'important');"
            + "if(document.body)document.body.style.overflow='';"
            + "if(document.documentElement)"
            + "document.documentElement.style.overflow='';},150);});"
            + "if(acted>0){window.__ailiveBiliLoginClosed++;"
            + "setTimeout(function(){"
            + "var v=document.querySelector('video');"
            + "if(v&&v.paused&&!v.ended&&!window.__ailiveUserPaused){"
            + "var p=v.play();if(p&&p.catch)p.catch(function(){});}"
            + "},300);return 'closed';}"
            + "return 'none';}"
            + "window.__ailiveBiliLoginClose=closePrompt;"
            + "closePrompt();"
            + "try{var obs=new MutationObserver(function(){closePrompt();});"
            + "if(document.documentElement)obs.observe("
            + "document.documentElement,{childList:true,subtree:true});"
            + "}catch(e){}"
            + "setInterval(closePrompt,1500);"
            + "return 'installed';})()";
    }

    /** 播放器網頁全屏排版：把官方播放器容器固定鋪滿 WebView 視口。
     *  自製全螢幕按鈕搬移整個舞台時，Bilibili 官方頁/Twitch 行動頁
     *  的影片只占頁面一部分、看起來沒有全螢幕（使用者實測需改按
     *  官方播放器選項）。進入時給播放器容器加 .ailive-webfs 固定
     *  定位鋪滿並觸發 resize 讓播放器重排，退出時移除還原；
     *  嵌入 iframe 本來就鋪滿舞台，套用同樣無害。不改播放器
     *  控制列本身，字幕疊加由原生層在上方顯示。 */
    static String webFullscreenScript(boolean on) {
        if (!on) {
            return "(function(){"
                + "document.querySelectorAll('.ailive-webfs')"
                + ".forEach(function(el){el.classList.remove('ailive-webfs');});"
                + "window.__ailiveWebFsEl=null;"
                + "if(document.body)document.body.style.overflow='';"
                + "setTimeout(function(){window.dispatchEvent("
                + "new Event('resize'));},80);"
                + "return 'off';})()";
        }
        return "(function(){"
            + "var el=document.querySelector('.bpx-player-container,"
            + "#bilibili-player,.bilibili-player-video-wrap,"
            + ".video-player,[data-a-target=\"video-player\"]');"
            + "if(!el){var v=document.querySelector('video');"
            + "if(v){el=v;for(var i=0;i<3&&el.parentElement;i++){"
            + "var p=el.parentElement;var r=p.getBoundingClientRect();"
            + "if(r.width>=window.innerWidth*0.5)el=p;else break;}}}"
            + "if(!el)el=document.querySelector('iframe');"
            + "if(!el)return 'none';"
            + "if(!document.getElementById('ailive-webfs-style')){"
            + "var s=document.createElement('style');"
            + "s.id='ailive-webfs-style';"
            + "s.textContent='.ailive-webfs{position:fixed!important;"
            + "inset:0!important;width:100vw!important;"
            + "height:100vh!important;max-width:none!important;"
            + "max-height:none!important;z-index:2147483000!important;"
            + "background:#000!important;margin:0!important}"
            + ".ailive-webfs video{width:100%!important;"
            + "height:100%!important}';"
            + "(document.head||document.documentElement).appendChild(s);}"
            + "window.__ailiveWebFsEl=el;"
            + "el.classList.add('ailive-webfs');"
            + "if(document.body)document.body.style.overflow='hidden';"
            + "setTimeout(function(){window.dispatchEvent("
            + "new Event('resize'));},80);"
            + "setTimeout(function(){window.dispatchEvent("
            + "new Event('resize'));},400);"
            + "return el.tagName;})()";
    }
}
