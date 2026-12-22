package com.ailivetranslate.app;

import static org.junit.Assert.assertTrue;

import org.junit.Test;

// v1.6.26 說明精簡：播放設定文案一句白話，必要邊界關鍵字保留。
public class V1626Test {

    @Test public void qualityHintShortButKeepsBoundary() {
        for (int src : new int[]{PlayerUiCore.SRC_YOUTUBE,
                PlayerUiCore.SRC_HLS, PlayerUiCore.SRC_NONE}) {
            String q = PlayerUiCore.qualityHintText(src);
            assertTrue(q.length() <= 40);
            assertTrue(q.contains("降檔"));
            assertTrue(q.contains("無法"));
        }
        String q = PlayerUiCore.qualityHintText(PlayerUiCore.SRC_YOUTUBE);
        assertTrue(q.contains("自動"));
        assertTrue(q.contains("棄用"));
        assertTrue(q.contains("無法強制鎖定"));
    }

    @Test public void capabilityTextShort() {
        for (int src = 0; src <= 6; src++) {
            String cap = PlayerUiCore.sourceCapabilityText(src);
            assertTrue(cap.length() <= 40);
        }
        String cap = PlayerUiCore.sourceCapabilityText(
                PlayerUiCore.SRC_BILI_EMBED);
        assertTrue(cap.contains("無法"));
        assertTrue(cap.contains("官方 App"));
    }
}
