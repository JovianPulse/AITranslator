package com.ailivetranslate.app;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

// v1.6.21 Bilibili 登入提示關閉與播放器網頁全屏腳本純邏輯測試。
public class PlayerScriptsTest {

    @Test public void loginPromptAutoCloseScript() {
        String js = PlayerScripts.biliLoginPromptScript(true);
        // 官方 mini-login 提示層與其關閉鈕（等同使用者按關閉）
        assertTrue(js.contains(".bili-mini-mask"));
        assertTrue(js.contains(".bili-mini-close-icon"));
        assertTrue(js.contains("MutationObserver"));
        assertTrue(js.contains("window.__ailiveBiliLoginAuto=true"));
        // 不讀 Cookie、不要求 SESSDATA、不攔截 API 偽造登入
        assertFalse(js.contains("document.cookie"));
        assertFalse(js.contains("SESSDATA"));
        assertFalse(js.contains("XMLHttpRequest"));
        assertFalse(js.contains("fetch("));
        // 不隱藏播放器控制列
        assertFalse(js.contains("bpx-player-control"));
    }

    @Test public void loginPromptOffScript() {
        String js = PlayerScripts.biliLoginPromptScript(false);
        assertTrue(js.contains("window.__ailiveBiliLoginAuto=false"));
        // 關閉自動關閉時不注入隱藏 tip 的 CSS
        assertTrue(js.contains("st.textContent=AUTO?"));
    }

    @Test public void webFullscreenScript() {
        String on = PlayerScripts.webFullscreenScript(true);
        assertTrue(on.contains(".bpx-player-container"));
        assertTrue(on.contains("ailive-webfs"));
        assertTrue(on.contains("100vw"));
        assertTrue(on.contains("resize"));
        String off = PlayerScripts.webFullscreenScript(false);
        assertTrue(off.contains("classList.remove('ailive-webfs')"));
        assertTrue(off.contains("overflow=''"));
    }
}
