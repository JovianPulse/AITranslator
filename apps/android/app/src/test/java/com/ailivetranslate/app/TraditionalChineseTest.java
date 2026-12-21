package com.ailivetranslate.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

// v1.6.20 簡轉繁後處理：選繁體不出現簡體、選簡體不誤轉、原文不轉。
public class TraditionalChineseTest {

    @Test public void simplifiedToTraditionalTaiwan() {
        String out = TraditionalChinese.normalize(
                "这个软件的视频在网络上很受欢迎", "zh-TW");
        assertFalse(TraditionalChinese.containsSimplifiedOnly(out));
        assertTrue(out.contains("軟體"));
        assertTrue(out.contains("影片"));
        assertTrue(out.contains("網路"));
    }

    @Test public void simplifiedTargetNotConverted() {
        assertEquals("这个软件", TraditionalChinese.normalize(
                "这个软件", "zh-CN"));
        assertEquals("hello", TraditionalChinese.normalize("hello", "en"));
    }

    @Test public void traditionalNotDamagedAndResidual() {
        String tw = "這是繁體中文測試，軟體與影片都沒問題";
        assertEquals(tw, TraditionalChinese.normalize(tw, "zh-TW"));
        assertFalse(TraditionalChinese.containsSimplifiedOnly(tw));
        assertTrue(TraditionalChinese.containsSimplifiedOnly("这个"));
        assertFalse(TraditionalChinese.containsSimplifiedOnly(""));
    }

    // v1.6.22：粵語書面語殘留偵測；台灣不誤轉成臺灣
    @Test public void cantoneseResidueAndTaiwanNotDamaged() {
        assertTrue(TraditionalChinese.containsCantoneseWritten("佢哋唔知咗"));
        assertFalse(TraditionalChinese.containsCantoneseWritten(
                "他們不知道，台灣的軟體很好用"));
        String out = TraditionalChinese.normalize(
                "台湾的软件在网络上很受欢迎", "zh-TW");
        assertTrue(out.contains("台灣"));
        assertFalse(out.contains("臺灣"));
    }
}
