package com.ailivetranslate.app;

import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.os.StatFs;

import ai.onnxruntime.OnnxTensor;
import ai.onnxruntime.OrtEnvironment;
import ai.onnxruntime.OrtSession;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.FloatBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import java.util.function.BooleanSupplier;

/**
 * PP-OCRv6 small 進階離線 OCR（Android，CPU ONNX Runtime）。
 *
 * 模型：官方 PaddlePaddle Hugging Face 發布的 ONNX 匯出
 * （PP-OCRv6_small_det_onnx / PP-OCRv6_small_rec_onnx，Apache-2.0），
 * 字典取自官方 PaddleOCR repo ppocrv6_dict.txt（與 rec inference.yml
 * character_dict 逐字一致，建置時已驗證）。模型不進 APK，
 * 使用者確認後下載到 App 私有目錄，逐檔驗 exact bytes＋SHA-256。
 *
 * 管線自寫（不引入 OpenCV）：偵測前處理（BGR、ImageNet mean/std、
 * 長邊上限 1280、32 倍數）→ DBNet 後處理（thresh 0.2、box_thresh 0.45、
 * unclip 1.4，參數依官方 det inference.yml）→ 透視裁切（直書轉正）
 * → 辨識前處理（高 48、BGR、(x/255-0.5)/0.5）→ CTC 解碼 → 閱讀順序。
 *
 * ONNX Runtime 原生庫與 sherpa-onnx 共用同一份 libonnxruntime.so
 * （build.gradle packaging pickFirsts），只新增 ORT Java/JNI 層，
 * 不重複打包第二份 runtime；推論只用 CPU，不依賴 GPU/Vulkan/NPU。
 */
final class PpOcrEngine {
    private PpOcrEngine() {}

    static final class FileSpec {
        final String url, local, sha256;
        final long bytes;
        FileSpec(String url, String local, long bytes, String sha256) {
            this.url = url; this.local = local; this.bytes = bytes; this.sha256 = sha256;
        }
    }

    // 官方來源（釘 revision，避免上游更新 silently 換檔）：
    // det: huggingface.co/PaddlePaddle/PP-OCRv6_small_det_onnx @28fe5895
    // rec: huggingface.co/PaddlePaddle/PP-OCRv6_small_rec_onnx @b8f84f0b
    // dict: github.com/PaddlePaddle/PaddleOCR @5cf92330 ppocr/utils/dict/ppocrv6_dict.txt
    static final FileSpec[] FILES = {
        new FileSpec(
            "https://huggingface.co/PaddlePaddle/PP-OCRv6_small_det_onnx"
                + "/resolve/28fe5895c24fd108c19eb3e8479f4ab385fbfc62/inference.onnx",
            "ppocrv6-small-det.onnx", 9880512L,
            "d73e0058b7a8086bbd57f3d10b8bcd4ff95363f67e06e2762b5e814fe9c9410e"),
        new FileSpec(
            "https://huggingface.co/PaddlePaddle/PP-OCRv6_small_det_onnx"
                + "/resolve/28fe5895c24fd108c19eb3e8479f4ab385fbfc62/inference.yml",
            "ppocrv6-small-det.yml", 885L,
            "193f435274bf9f0b5f71a929bbfbcf148282df7e633b34e7c373e8f44741b516"),
        new FileSpec(
            "https://huggingface.co/PaddlePaddle/PP-OCRv6_small_rec_onnx"
                + "/resolve/b8f84f0b80c529de40b4fbb3544b84fa7233a513/inference.onnx",
            "ppocrv6-small-rec.onnx", 21159378L,
            "5435fd747c9e0efe15a96d0b378d5bd157e9492ed8fd80edf08f30d02fa24634"),
        new FileSpec(
            "https://huggingface.co/PaddlePaddle/PP-OCRv6_small_rec_onnx"
                + "/resolve/b8f84f0b80c529de40b4fbb3544b84fa7233a513/inference.yml",
            "ppocrv6-small-rec.yml", 150579L,
            "ab078671bb49f06228eadccd34f1bb501e157f7a047095ffb943ba81512c77d1"),
        new FileSpec(
            "https://raw.githubusercontent.com/PaddlePaddle/PaddleOCR"
                + "/5cf92330404ea5860077b488557bdce2268e980e/ppocr/utils/dict/ppocrv6_dict.txt",
            "ppocrv6-small-dict.txt", 74947L,
            "b5f2bfe2bdd9448429e3e82b51c789775d9b42f2403d082b00662eb77e401c5d"),
    };

    static long totalBytes() {
        long t = 0;
        for (FileSpec f : FILES) t += f.bytes;
        return t;
    }

    static String sizeText() {
        return String.format("%.1fMiB", totalBytes() / 1048576.0);
    }

    static boolean isReady(File dir) {
        for (FileSpec f : FILES) {
            File local = new File(dir, f.local);
            if (!local.exists() || local.length() != f.bytes) return false;
        }
        return true;
    }

    static String sha256Hex(File file) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        try (InputStream in = new FileInputStream(file)) {
            byte[] buf = new byte[65536];
            int n;
            while ((n = in.read(buf)) > 0) md.update(buf, 0, n);
        }
        StringBuilder hex = new StringBuilder();
        for (byte b : md.digest()) hex.append(String.format("%02x", b));
        return hex.toString();
    }

    static boolean verifyAll(File dir) {
        try {
            for (FileSpec f : FILES) {
                File local = new File(dir, f.local);
                if (!local.exists() || local.length() != f.bytes
                        || !f.sha256.equals(sha256Hex(local))) return false;
            }
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    static boolean deleteAll(File dir) {
        closeSessions();
        boolean ok = true;
        for (FileSpec f : FILES) {
            File local = new File(dir, f.local);
            File part = new File(dir, f.local + ".part");
            if (local.exists() && !local.delete()) ok = false;
            if (part.exists() && !part.delete()) ok = false;
        }
        verifiedDir = null;
        return ok;
    }

    interface Progress {
        void onProgress(long done, long total, String fileName);
    }

    /**
     * 下載全部模型檔：逐檔 .part → 驗 bytes＋SHA-256 → rename 啟用。
     * 已完整且 hash 正確的檔跳過（可續下）；取消/失敗刪 .part，
     * 未齊全前 isReady=false，不會半套啟用。
     */
    static void download(File dir, Progress progress, BooleanSupplier cancelled)
            throws Exception {
        long remaining = 0;
        for (FileSpec f : FILES) {
            File local = new File(dir, f.local);
            if (!local.exists() || local.length() != f.bytes) remaining += f.bytes;
        }
        long free = 0;
        try { free = new StatFs(dir.getAbsolutePath()).getAvailableBytes(); }
        catch (Exception ignored) {}
        if (free > 0 && free < remaining + 32L * 1048576)
            throw new Exception("儲存空間不足：需約 " + (remaining / 1048576)
                    + "MiB，可用約 " + (free / 1048576) + "MiB");
        long doneBefore = 0;
        for (FileSpec f : FILES) {
            File target = new File(dir, f.local);
            if (target.exists() && target.length() == f.bytes
                    && f.sha256.equals(sha256Hex(target))) {
                doneBefore += f.bytes;
                if (progress != null)
                    progress.onProgress(doneBefore, totalBytes(), f.local);
                continue;
            }
            File tmp = new File(dir, f.local + ".part");
            try {
                HttpURLConnection c = (HttpURLConnection) new URL(f.url).openConnection();
                c.setConnectTimeout(30000);
                c.setReadTimeout(300000);
                c.setRequestProperty("User-Agent", "AILiveTranslate-Android");
                int code = c.getResponseCode();
                if (code < 200 || code >= 300)
                    throw new Exception("HTTP " + code + "（" + f.local + "）");
                long done = 0;
                long lastUi = 0;
                MessageDigest md = MessageDigest.getInstance("SHA-256");
                try (InputStream in = c.getInputStream();
                     FileOutputStream out = new FileOutputStream(tmp)) {
                    byte[] buf = new byte[65536];
                    int n;
                    while ((n = in.read(buf)) > 0) {
                        if (cancelled != null && cancelled.getAsBoolean())
                            throw new Exception("已取消下載");
                        out.write(buf, 0, n);
                        md.update(buf, 0, n);
                        done += n;
                        long now = System.currentTimeMillis();
                        if (progress != null && now - lastUi > 400) {
                            lastUi = now;
                            progress.onProgress(doneBefore + done, totalBytes(), f.local);
                        }
                    }
                }
                if (done != f.bytes)
                    throw new Exception("下載大小不符（" + f.local + " " + done
                            + " bytes，應為 " + f.bytes + "）");
                StringBuilder hex = new StringBuilder();
                for (byte b : md.digest()) hex.append(String.format("%02x", b));
                if (!f.sha256.equals(hex.toString()))
                    throw new Exception("SHA-256 不符（" + f.local + "），檔案可能損壞，請重試");
                if (target.exists()) target.delete();
                if (!tmp.renameTo(target))
                    throw new Exception("模型檔案移動失敗（" + f.local + "）");
            } catch (Exception e) {
                tmp.delete();
                throw e;
            }
            doneBefore += f.bytes;
            if (progress != null)
                progress.onProgress(doneBefore, totalBytes(), f.local);
        }
        verifiedDir = dir.getAbsolutePath();
    }

    static final class Result {
        final String text;
        final int lines;
        final float confidence;
        final long elapsedMs;
        Result(String text, int lines, float confidence, long elapsedMs) {
            this.text = text; this.lines = lines;
            this.confidence = confidence; this.elapsedMs = elapsedMs;
        }
    }

    private static OrtSession detSession, recSession;
    private static String sessionDir;
    private static int sessionThreads;
    private static List<String> dictionary;
    private static String verifiedDir;

    static synchronized void closeSessions() {
        try { if (detSession != null) detSession.close(); } catch (Exception ignored) {}
        try { if (recSession != null) recSession.close(); } catch (Exception ignored) {}
        detSession = null; recSession = null; sessionDir = null; dictionary = null;
    }

    private static synchronized void ensureSessions(File dir, int threads)
            throws Exception {
        String key = dir.getAbsolutePath();
        if (detSession != null && recSession != null
                && key.equals(sessionDir) && threads == sessionThreads) return;
        closeSessions();
        if (!key.equals(verifiedDir)) {
            if (!verifyAll(dir))
                throw new Exception("PP-OCRv6 模型不完整或 SHA-256 不符，請刪除後重新下載");
            verifiedDir = key;
        }
        OrtEnvironment env = OrtEnvironment.getEnvironment();
        OrtSession.SessionOptions opts = new OrtSession.SessionOptions();
        opts.setIntraOpNumThreads(Math.max(1, Math.min(4, threads)));
        opts.setInterOpNumThreads(1);
        opts.setOptimizationLevel(OrtSession.SessionOptions.OptLevel.ALL_OPT);
        detSession = env.createSession(
                new File(dir, "ppocrv6-small-det.onnx").getAbsolutePath(), opts);
        recSession = env.createSession(
                new File(dir, "ppocrv6-small-rec.onnx").getAbsolutePath(), opts);
        String dictText;
        try (InputStream in = new FileInputStream(
                new File(dir, "ppocrv6-small-dict.txt"))) {
            dictText = new String(readAll(in), StandardCharsets.UTF_8);
        }
        dictionary = PpOcrCore.parseDictionary(dictText);
        if (dictionary.size() != 18708)
            throw new Exception("PP-OCRv6 字典條目數不符（" + dictionary.size()
                    + "，應為 18708），請刪除模型後重新下載");
        sessionDir = key;
        sessionThreads = threads;
    }

    private static byte[] readAll(InputStream in) throws Exception {
        java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
        byte[] buf = new byte[65536];
        int n;
        while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
        return out.toByteArray();
    }

    /** 同步辨識（呼叫端放背景執行緒）。threads 為 CPU 執行緒數（夾 1-4）。 */
    static synchronized Result recognize(File dir, Bitmap src, int threads)
            throws Exception {
        long t0 = System.currentTimeMillis();
        ensureSessions(dir, threads);
        Bitmap bmp = src;
        int maxSide = Math.max(src.getWidth(), src.getHeight());
        if (maxSide > 3000) {
            float r = 3000f / maxSide;
            bmp = Bitmap.createScaledBitmap(src,
                    Math.max(1, Math.round(src.getWidth() * r)),
                    Math.max(1, Math.round(src.getHeight() * r)), true);
        }
        List<PpOcrCore.Box> boxes = detect(bmp);
        boxes = PpOcrCore.readingOrder(boxes);
        if (boxes.size() > 100) boxes = boxes.subList(0, 100);
        for (PpOcrCore.Box box : boxes) {
            Bitmap crop = cropBox(bmp, box.pts);
            PpOcrCore.CtcResult r = recognizeLine(crop);
            box.text = r.text;
            box.confidence = r.confidence;
            if (crop != bmp) crop.recycle();
        }
        String text = PpOcrCore.joinLines(boxes);
        int lines = 0;
        for (PpOcrCore.Box b : boxes)
            if (b.text != null && !b.text.trim().isEmpty()) lines++;
        return new Result(text, lines, PpOcrCore.averageConfidence(boxes),
                System.currentTimeMillis() - t0);
    }

    private static List<PpOcrCore.Box> detect(Bitmap bmp) throws Exception {
        int w = bmp.getWidth(), h = bmp.getHeight();
        float[] size = PpOcrCore.detInputSize(w, h, 1280);
        int nw = (int) size[0], nh = (int) size[1];
        float sx = size[2], sy = size[3];
        Bitmap scaled = (nw == w && nh == h) ? bmp
                : Bitmap.createScaledBitmap(bmp, nw, nh, true);
        int[] pixels = new int[nw * nh];
        scaled.getPixels(pixels, 0, nw, 0, 0, nw, nh);
        if (scaled != bmp) scaled.recycle();
        float[] mean = {0.485f, 0.456f, 0.406f};
        float[] std = {0.229f, 0.224f, 0.225f};
        FloatBuffer buf = FloatBuffer.allocate(3 * nw * nh);
        // BGR 通道順序（官方 DecodeImage img_mode=BGR）
        for (int c = 0; c < 3; c++) {
            int shift = c == 0 ? 0 : (c == 1 ? 8 : 16); // B,G,R
            for (int p : pixels) {
                float v = ((p >> shift) & 0xff) / 255f;
                buf.put((v - mean[c]) / std[c]);
            }
        }
        buf.rewind();
        OrtEnvironment env = OrtEnvironment.getEnvironment();
        float[][] prob;
        try (OnnxTensor tensor = OnnxTensor.createTensor(env, buf,
                new long[]{1, 3, nh, nw});
             OrtSession.Result res = detSession.run(
                     java.util.Collections.singletonMap(
                             detSession.getInputNames().iterator().next(), tensor))) {
            float[][][][] out = (float[][][][]) res.get(0).getValue();
            prob = out[0][0];
        }
        return dbPostProcess(prob, sx, sy, w, h);
    }

    /** DBNet 後處理：thresh 0.2 連通域 → 最小面積矩形 → box_thresh 0.45 → unclip 1.4。 */
    private static List<PpOcrCore.Box> dbPostProcess(
            float[][] prob, float sx, float sy, int origW, int origH) {
        int ph = prob.length, pw = ph == 0 ? 0 : prob[0].length;
        List<PpOcrCore.Box> out = new ArrayList<>();
        if (pw == 0 || ph == 0) return out;
        boolean[] visited = new boolean[pw * ph];
        ArrayDeque<Integer> stack = new ArrayDeque<>();
        for (int y = 0; y < ph; y++) {
            for (int x = 0; x < pw; x++) {
                int idx = y * pw + x;
                if (visited[idx] || prob[y][x] <= 0.2f) continue;
                // BFS 連通域（4 連通）
                List<float[]> boundary = new ArrayList<>();
                int count = 0;
                stack.clear();
                stack.push(idx);
                visited[idx] = true;
                while (!stack.isEmpty()) {
                    int cur = stack.pop();
                    int cx = cur % pw, cy = cur / pw;
                    count++;
                    boolean edge = false;
                    int[][] dirs = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};
                    for (int[] d : dirs) {
                        int nx = cx + d[0], ny = cy + d[1];
                        if (nx < 0 || ny < 0 || nx >= pw || ny >= ph
                                || prob[ny][nx] <= 0.2f) {
                            edge = true;
                        } else if (!visited[ny * pw + nx]) {
                            visited[ny * pw + nx] = true;
                            stack.push(ny * pw + nx);
                        }
                    }
                    if (edge) boundary.add(new float[]{cx, cy});
                }
                if (count < 6 || boundary.size() < 4) continue;
                // 邊界點太多時抽樣，凸包不需每點
                List<float[]> pts = boundary;
                if (pts.size() > 2000) {
                    List<float[]> sampled = new ArrayList<>();
                    int step = pts.size() / 2000 + 1;
                    for (int i = 0; i < pts.size(); i += step) sampled.add(pts.get(i));
                    pts = sampled;
                }
                List<float[]> hull = PpOcrCore.convexHull(pts);
                if (hull.size() < 3) continue;
                float[][] rect = PpOcrCore.minAreaRect(hull);
                float rw = Math.max(rect[1][0] - rect[0][0], rect[2][0] - rect[3][0]);
                float rh = Math.max(rect[3][1] - rect[0][1], rect[2][1] - rect[1][1]);
                if (Math.min(Math.abs(rw), Math.abs(rh)) < 3) continue;
                float score = boxScore(prob, rect);
                if (score < 0.45f) continue;
                float[][] expanded = PpOcrCore.unclip(rect, 1.4);
                float[][] ordered = expanded; // unclip 保留 tl,tr,br,bl 順序
                for (float[] p : ordered) {
                    p[0] = Math.max(0, Math.min(origW - 1, p[0] / sx));
                    p[1] = Math.max(0, Math.min(origH - 1, p[1] / sy));
                }
                out.add(new PpOcrCore.Box(ordered, score));
                if (out.size() >= 300) return out;
            }
        }
        return out;
    }

    private static float boxScore(float[][] prob, float[][] rect) {
        int ph = prob.length, pw = prob[0].length;
        float minX = Float.MAX_VALUE, maxX = -Float.MAX_VALUE;
        float minY = Float.MAX_VALUE, maxY = -Float.MAX_VALUE;
        for (float[] p : rect) {
            minX = Math.min(minX, p[0]); maxX = Math.max(maxX, p[0]);
            minY = Math.min(minY, p[1]); maxY = Math.max(maxY, p[1]);
        }
        int x0 = Math.max(0, (int) Math.floor(minX));
        int x1 = Math.min(pw - 1, (int) Math.ceil(maxX));
        int y0 = Math.max(0, (int) Math.floor(minY));
        int y1 = Math.min(ph - 1, (int) Math.ceil(maxY));
        double sum = 0;
        int n = 0;
        for (int y = y0; y <= y1; y++) {
            for (int x = x0; x <= x1; x++) {
                if (pointInQuad(x, y, rect)) { sum += prob[y][x]; n++; }
            }
        }
        return n == 0 ? 0f : (float) (sum / n);
    }

    private static boolean pointInQuad(float x, float y, float[][] quad) {
        int sign = 0;
        for (int i = 0; i < 4; i++) {
            float[] a = quad[i], b = quad[(i + 1) % 4];
            double cross = (double) (b[0] - a[0]) * (y - a[1])
                    - (double) (b[1] - a[1]) * (x - a[0]);
            int s = cross > 0 ? 1 : (cross < 0 ? -1 : 0);
            if (s != 0) {
                if (sign == 0) sign = s;
                else if (sign != s) return false;
            }
        }
        return true;
    }

    private static Bitmap cropBox(Bitmap bmp, float[][] pts) {
        int w = (int) Math.max(4, Math.max(
                Math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]),
                Math.hypot(pts[2][0] - pts[3][0], pts[2][1] - pts[3][1])));
        int h = (int) Math.max(4, Math.max(
                Math.hypot(pts[3][0] - pts[0][0], pts[3][1] - pts[0][1]),
                Math.hypot(pts[2][0] - pts[1][0], pts[2][1] - pts[1][1])));
        float[] src = {pts[0][0], pts[0][1], pts[1][0], pts[1][1],
                pts[2][0], pts[2][1], pts[3][0], pts[3][1]};
        float[] dst = {0, 0, w - 1, 0, w - 1, h - 1, 0, h - 1};
        Matrix m = new Matrix();
        Bitmap crop;
        if (m.setPolyToPoly(src, 0, dst, 0, 4)) {
            crop = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
            Canvas canvas = new Canvas(crop);
            Paint paint = new Paint(Paint.FILTER_BITMAP_FLAG);
            canvas.drawBitmap(bmp, m, paint);
        } else {
            int x0 = Math.max(0, (int) Math.min(Math.min(pts[0][0], pts[1][0]),
                    Math.min(pts[2][0], pts[3][0])));
            int y0 = Math.max(0, (int) Math.min(Math.min(pts[0][1], pts[1][1]),
                    Math.min(pts[2][1], pts[3][1])));
            int cw = Math.min(bmp.getWidth() - x0, w);
            int ch = Math.min(bmp.getHeight() - y0, h);
            crop = Bitmap.createBitmap(bmp, x0, y0, Math.max(1, cw), Math.max(1, ch));
        }
        // 直書欄：逆時針轉 90 度讓文字由左到右（建置環境範例驗證方向）
        if (crop.getHeight() >= crop.getWidth() * 1.5f) {
            Matrix rot = new Matrix();
            rot.postRotate(-90);
            Bitmap rotated = Bitmap.createBitmap(crop, 0, 0,
                    crop.getWidth(), crop.getHeight(), rot, true);
            if (rotated != crop) crop.recycle();
            return rotated;
        }
        return crop;
    }

    private static PpOcrCore.CtcResult recognizeLine(Bitmap crop) throws Exception {
        int nw = PpOcrCore.recInputWidth(crop.getWidth(), crop.getHeight(), 1600);
        Bitmap scaled = Bitmap.createScaledBitmap(crop, nw, 48, true);
        int[] pixels = new int[nw * 48];
        scaled.getPixels(pixels, 0, nw, 0, 0, nw, 48);
        if (scaled != crop) scaled.recycle();
        FloatBuffer buf = FloatBuffer.allocate(3 * nw * 48);
        for (int c = 0; c < 3; c++) {
            int shift = c == 0 ? 0 : (c == 1 ? 8 : 16); // B,G,R
            for (int p : pixels) {
                float v = ((p >> shift) & 0xff) / 255f;
                buf.put((v - 0.5f) / 0.5f);
            }
        }
        buf.rewind();
        OrtEnvironment env = OrtEnvironment.getEnvironment();
        try (OnnxTensor tensor = OnnxTensor.createTensor(env, buf,
                new long[]{1, 3, 48, nw});
             OrtSession.Result res = recSession.run(
                     java.util.Collections.singletonMap(
                             recSession.getInputNames().iterator().next(), tensor))) {
            float[][][] out = (float[][][]) res.get(0).getValue();
            return PpOcrCore.ctcDecode(out[0], dictionary);
        }
    }
}
