package com.ailivetranslate.app;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.IBinder;

// 內部音訊擷取的前景服務（mediaProjection 類型）。
// Android 14 要求：取得 MediaProjection 前必須先啟動 mediaProjection 類型
// 前景服務並顯示通知，否則 getMediaProjection / 擷取會被系統拒絕。
public class CaptureService extends Service {
    private static final String CHANNEL_ID = "capture";
    public static final int NOTIF_ID = 1001;

    @Override public void onCreate() {
        super.onCreate();
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        if (nm != null && Build.VERSION.SDK_INT >= 26) {
            NotificationChannel ch = new NotificationChannel(CHANNEL_ID,
                    "內部音訊擷取", NotificationManager.IMPORTANCE_LOW);
            ch.setDescription("即時翻譯擷取本 App 播放音訊時顯示");
            nm.createNotificationChannel(ch);
        }
    }

    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        Notification.Builder b = Build.VERSION.SDK_INT >= 26
                ? new Notification.Builder(this, CHANNEL_ID)
                : new Notification.Builder(this);
        Notification n = b.setContentTitle("愛翻譯（AI 翻譯）：內部音訊擷取中")
                .setContentText("擷取本 App 播放聲音做即時辨識翻譯（不用麥克風）")
                .setSmallIcon(android.R.drawable.ic_btn_speak_now)
                .setOngoing(true)
                .build();
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(NOTIF_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION);
        } else {
            startForeground(NOTIF_ID, n);
        }
        return START_NOT_STICKY;
    }

    @Override public IBinder onBind(Intent intent) { return null; }
}
