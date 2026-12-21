package com.ailivetranslate.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

// v1.6.24 純邏輯測試：播放器四角淨空後的疊加尺寸、聊天捲動跟隨、
// 播放設定能力矩陣。真機觸控/齒輪可按/聊天手感需使用者實測。
public class V1624Test {

    @Test public void overlayAndSubtitleDoNotOverlapOrCoverCorners() {
        int w = 2400, h = 1080; // 橫向
        int overlayW = PlayerUiCore.overlayChatWidthPx(w);
        int subtitleW = PlayerUiCore.fullscreenSubtitleWidthPx(w, true);
        // 字幕左側 56% + 聊天右側 38% < 100%，不重疊
        assertTrue(subtitleW + overlayW < w);
        // 疊加頂部留 60dp 齒輪區（以 3x 密度估 180px）+ 高度 60%
        // 仍留底部控制區
        int topReserve = 180;
        assertTrue(topReserve + PlayerUiCore.overlayChatHeightPx(h) < h);
        // 無疊加時字幕中央 72%，兩角各留 14%
        assertEquals((int) (w * 0.72f),
                PlayerUiCore.fullscreenSubtitleWidthPx(w, false));
    }

    @Test public void chatFollowPauseAndResume() {
        int threshold = 144; // 48dp @3x
        // 在底部：跟隨
        assertTrue(PlayerUiCore.chatAtBottom(0, threshold));
        assertTrue(PlayerUiCore.chatAtBottom(threshold - 1, threshold));
        // 上滑離開底部：暫停跟隨（新訊息不強制跳底）
        assertTrue(PlayerUiCore.chatPauseFollowOnScroll(
                100, 300, 600, threshold));
        // 上滑但仍在底部附近：不暫停
        assertFalse(PlayerUiCore.chatPauseFollowOnScroll(
                900, 950, 10, threshold));
        // 向下捲回（y 變大）不觸發暫停，到底由 chatAtBottom 恢復
        assertFalse(PlayerUiCore.chatPauseFollowOnScroll(
                950, 900, 10, threshold));
    }

    @Test public void chatNestedDragConsumption() {
        // 手指下滑看舊訊息：訊息區還能向上捲才消費
        assertTrue(PlayerUiCore.chatConsumeVerticalDrag(true, true, 10f));
        assertFalse(PlayerUiCore.chatConsumeVerticalDrag(false, true, 10f));
        // 手指上滑看新訊息：還能向下捲才消費，到底放行主頁
        assertTrue(PlayerUiCore.chatConsumeVerticalDrag(true, true, -10f));
        assertFalse(PlayerUiCore.chatConsumeVerticalDrag(true, false, -10f));
    }

    @Test public void playerSettingsCapabilityMatrix() {
        // 速度：YT/HLS/官方頁/Twitch/網頁可控，B站嵌入與未載入不可
        assertTrue(PlayerUiCore.canControlRate(PlayerUiCore.SRC_YOUTUBE));
        assertTrue(PlayerUiCore.canControlRate(PlayerUiCore.SRC_HLS));
        assertTrue(PlayerUiCore.canControlRate(
                PlayerUiCore.SRC_BILI_OFFICIAL));
        assertTrue(PlayerUiCore.canControlRate(PlayerUiCore.SRC_TWITCH));
        assertFalse(PlayerUiCore.canControlRate(
                PlayerUiCore.SRC_BILI_EMBED));
        assertFalse(PlayerUiCore.canControlRate(PlayerUiCore.SRC_NONE));
        // 官方 CC：僅 YouTube 嵌入可由我方開關
        assertTrue(PlayerUiCore.canControlCc(PlayerUiCore.SRC_YOUTUBE));
        assertFalse(PlayerUiCore.canControlCc(PlayerUiCore.SRC_HLS));
        assertFalse(PlayerUiCore.canControlCc(
                PlayerUiCore.SRC_BILI_EMBED));
        assertFalse(PlayerUiCore.canControlCc(PlayerUiCore.SRC_TWITCH));
        // 畫質說明必須明示自動降檔與 API 棄用無法鎖定
        String q = PlayerUiCore.qualityHintText(PlayerUiCore.SRC_YOUTUBE);
        assertTrue(q.contains("自動"));
        assertTrue(q.contains("降檔"));
        assertTrue(q.contains("棄用"));
        assertTrue(q.contains("無法強制鎖定"));
        // B站嵌入能力說明必須明示不可控與替代路徑
        String cap = PlayerUiCore.sourceCapabilityText(
                PlayerUiCore.SRC_BILI_EMBED);
        assertTrue(cap.contains("無法"));
        assertTrue(cap.contains("官方 App"));
    }
}
