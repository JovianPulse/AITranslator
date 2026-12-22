package com.ailivetranslate.app;

// v1.6.24 播放器 UI 純邏輯（無 Android 相依，JVM 測試可驗）：
// 我方控制移出播放器四角後的疊加尺寸、聊天捲動跟隨判定、
// 播放設定面板依路徑能力（能控制才顯示、不能控制明示）。
final class PlayerUiCore {
    private PlayerUiCore() {}

    static final int SRC_NONE = 0;
    static final int SRC_YOUTUBE = 1;
    static final int SRC_HLS = 2;
    static final int SRC_BILI_EMBED = 3;
    static final int SRC_BILI_OFFICIAL = 4;
    static final int SRC_TWITCH = 5;
    static final int SRC_WEB = 6;

    /** 全螢幕聊天疊加寬度：右側 38%，字幕左側不重疊。 */
    static int overlayChatWidthPx(int landscapeWidthPx) {
        return (int) (landscapeWidthPx * 0.38f);
    }

    /** 全螢幕聊天疊加高度封頂 60%，底部留給播放器控制與字幕。 */
    static int overlayChatHeightPx(int landscapeHeightPx) {
        return (int) (landscapeHeightPx * 0.60f);
    }

    /** 全螢幕字幕寬度：有聊天疊加左側 56%，否則中央 72%，
     *  兩者都不壓播放器底部兩角控制區。 */
    static int fullscreenSubtitleWidthPx(int landscapeWidthPx,
                                         boolean overlayChat) {
        return (int) (landscapeWidthPx * (overlayChat ? 0.56f : 0.72f));
    }

    /** 聊天是否已回到底部（恢復自動跟隨）。 */
    static boolean chatAtBottom(int bottomGapPx, int thresholdPx) {
        return bottomGapPx < thresholdPx;
    }

    /** 上滑看歷史且已離開底部：暫停自動跟隨，新訊息不強制跳底。 */
    static boolean chatPauseFollowOnScroll(int y, int oldY,
                                           int bottomGapPx,
                                           int thresholdPx) {
        return y < oldY && !chatAtBottom(bottomGapPx, thresholdPx);
    }

    /** 巢狀捲動：拖動方向上訊息區還能捲就由訊息區消費
     *  （禁止父層攔截），到頂/到底放行給主頁。
     *  dy>0 手指下滑（看舊訊息，內容需能向上捲 canScrollUp）；
     *  dy<0 手指上滑（看新訊息，需能向下捲 canScrollDown）。 */
    static boolean chatConsumeVerticalDrag(boolean canScrollUp,
                                           boolean canScrollDown,
                                           float dy) {
        if (dy > 0) return canScrollUp;
        if (dy < 0) return canScrollDown;
        return true;
    }

    /** 播放速度可否由我方控制：YouTube IFrame API、HLS MediaPlayer、
     *  官方頁/一般網頁 <video>（套用後讀回）；Bilibili 嵌入 iframe
     *  跨來源不可控，未載入亦不可。 */
    static boolean canControlRate(int src) {
        return src == SRC_YOUTUBE || src == SRC_HLS
                || src == SRC_BILI_OFFICIAL || src == SRC_TWITCH
                || src == SRC_WEB;
    }

    /** 官方字幕 CC 可否由我方開關：僅 YouTube 嵌入 captions 模組；
     *  其他路徑請用播放器自身 CC（已不被我方按鈕壓住）。 */
    static boolean canControlCc(int src) {
        return src == SRC_YOUTUBE;
    }

    static String sourceCapabilityText(int src) {
        switch (src) {
            case SRC_YOUTUBE:
                return "YouTube：速度/CC 可在此調。";
            case SRC_HLS:
                return "HLS：速度可在此調。";
            case SRC_BILI_EMBED:
                return "B站嵌入：速度/CC/畫質無法在此調，請用播放器控制或官方 App。";
            case SRC_BILI_OFFICIAL:
                return "B站官方頁：CC/畫質用播放器控制。";
            case SRC_TWITCH:
                return "Twitch：CC/畫質用播放器齒輪。";
            case SRC_WEB:
                return "網頁播放器。";
            default:
                return "尚未載入影片。";
        }
    }

    /** 畫質白話說明：自動降檔情境、齒輪手動選、API 棄用無法鎖定。 */
    static String qualityHintText(int src) {
        String base = "畫質：自動畫質依網速降檔，齒輪可手選；API 已棄用，無法強制鎖定。";
        if (src == SRC_HLS)
            return "畫質：HLS 依網速自動降檔，無法鎖定。";
        if (src == SRC_NONE)
            return "畫質：自動畫質依網速降檔，無法強制鎖定。";
        return base;
    }
}
