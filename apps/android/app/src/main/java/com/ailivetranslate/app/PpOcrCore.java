package com.ailivetranslate.app;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;

/**
 * PP-OCRv6 small 的純邏輯核心（無 Android 相依，可 JVM 單元測試）：
 * CTC 解碼、字典對應、DBNet 框後處理（凸包＋最小面積矩形＋unclip）、
 * 閱讀順序（橫書分列／直書分欄）、來源語系支援判定。
 * 演算法依官方 inference.yml 參數自寫，不複製第三方程式碼。
 */
final class PpOcrCore {
    private PpOcrCore() {}

    /** 一個文字行偵測框：pts 為 tl,tr,br,bl 四點（原圖座標）。 */
    static final class Box {
        float[][] pts;
        float score;
        String text = "";
        float confidence = 0f;
        Box(float[][] pts, float score) { this.pts = pts; this.score = score; }
        float minX() { float m = Float.MAX_VALUE; for (float[] p : pts) m = Math.min(m, p[0]); return m; }
        float maxX() { float m = -Float.MAX_VALUE; for (float[] p : pts) m = Math.max(m, p[0]); return m; }
        float minY() { float m = Float.MAX_VALUE; for (float[] p : pts) m = Math.min(m, p[1]); return m; }
        float maxY() { float m = -Float.MAX_VALUE; for (float[] p : pts) m = Math.max(m, p[1]); return m; }
        float width() { return maxX() - minX(); }
        float height() { return maxY() - minY(); }
        float centerX() { return (minX() + maxX()) / 2f; }
        float centerY() { return (minY() + maxY()) / 2f; }
        boolean isTall() { return height() > width() * 1.5f; }
    }

    static final class CtcResult {
        final String text;
        final float confidence;
        CtcResult(String text, float confidence) {
            this.text = text; this.confidence = confidence;
        }
    }

    /**
     * PP-OCRv6 small 支援繁簡中文、英文、日文與拉丁字母語言；
     * 韓文、泰文、阿拉伯文、俄文、粵語口語字等不在主模型字典內，
     * 回傳 false 讓上層明確退回 ML Kit，不假裝支援。
     * auto 允許（模型可讀中英日拉丁混合），但 UI 會建議明確選來源。
     */
    static boolean supportsSource(String base) {
        if (base == null) return false;
        if (base.startsWith("zh")) return true;
        switch (base) {
            case "auto": case "en": case "ja":
            case "es": case "fr": case "de": case "id": case "vi":
                return true;
            default:
                return false;
        }
    }

    /**
     * CTC 貪婪解碼。官方契約：class 0 = blank，
     * class 1..dict.size() = 字典[0..]，最後一 class = ASCII 空格。
     * probs 為 [T][C] 機率（或 logits，argmax 相同；信心以該值平均，
     * 官方 ONNX 輸出為機率）。
     */
    static CtcResult ctcDecode(float[][] probs, List<String> dict) {
        if (probs == null || probs.length == 0 || dict == null)
            return new CtcResult("", 0f);
        StringBuilder sb = new StringBuilder();
        double confSum = 0;
        int confCount = 0;
        int prev = -1;
        for (float[] row : probs) {
            if (row == null || row.length == 0) { prev = -1; continue; }
            int best = 0;
            for (int i = 1; i < row.length; i++)
                if (row[i] > row[best]) best = i;
            if (best != 0 && best != prev) {
                if (best >= 1 && best <= dict.size()) sb.append(dict.get(best - 1));
                else sb.append(' ');
                confSum += row[best];
                confCount++;
            }
            prev = best;
        }
        float conf = confCount == 0 ? 0f : (float) (confSum / confCount);
        return new CtcResult(sb.toString().trim(), conf);
    }

    /** 把四點排成 tl,tr,br,bl。 */
    static float[][] orderPoints(float[][] pts) {
        float[][] out = new float[4][2];
        int tl = 0, tr = 0, br = 0, bl = 0;
        for (int i = 1; i < 4; i++) {
            if (pts[i][0] + pts[i][1] < pts[tl][0] + pts[tl][1]) tl = i;
            if (pts[i][0] + pts[i][1] > pts[br][0] + pts[br][1]) br = i;
            if (pts[i][1] - pts[i][0] < pts[tr][1] - pts[tr][0]) tr = i;
            if (pts[i][1] - pts[i][0] > pts[bl][1] - pts[bl][0]) bl = i;
        }
        out[0] = pts[tl]; out[1] = pts[tr]; out[2] = pts[br]; out[3] = pts[bl];
        return out;
    }

    static double polygonArea(float[][] pts) {
        double a = 0;
        for (int i = 0; i < pts.length; i++) {
            float[] p = pts[i], q = pts[(i + 1) % pts.length];
            a += (double) p[0] * q[1] - (double) q[0] * p[1];
        }
        return a / 2.0;
    }

    /**
     * DBNet unclip：把收縮的偵測框沿各邊外擴
     * distance = area * ratio / perimeter（官方 unclip_ratio=1.4）。
     * 以凸多邊形邊線平移求交點實作，不需 OpenCV/pyclipper。
     */
    static float[][] unclip(float[][] box, double ratio) {
        int n = box.length;
        double area = Math.abs(polygonArea(box));
        double per = 0;
        for (int i = 0; i < n; i++) {
            float[] p = box[i], q = box[(i + 1) % n];
            per += Math.hypot(q[0] - p[0], q[1] - p[1]);
        }
        if (per <= 0 || area <= 0) return box;
        double dist = area * ratio / per;
        float cx = 0, cy = 0;
        for (float[] p : box) { cx += p[0]; cy += p[1]; }
        cx /= n; cy /= n;
        // 每邊外移後的直線：normal · x = c
        double[][] lines = new double[n][3];
        for (int i = 0; i < n; i++) {
            float[] a = box[i], b = box[(i + 1) % n];
            double ex = b[0] - a[0], ey = b[1] - a[1];
            double nx = ey, ny = -ex;
            double len = Math.hypot(nx, ny);
            if (len == 0) { lines[i] = new double[]{0, 0, 0}; continue; }
            nx /= len; ny /= len;
            double mx = (a[0] + b[0]) / 2.0, my = (a[1] + b[1]) / 2.0;
            if (nx * (mx - cx) + ny * (my - cy) < 0) { nx = -nx; ny = -ny; }
            lines[i] = new double[]{nx, ny, nx * a[0] + ny * a[1] + dist};
        }
        float[][] out = new float[n][2];
        for (int i = 0; i < n; i++) {
            double[] l1 = lines[(i + n - 1) % n], l2 = lines[i];
            double det = l1[0] * l2[1] - l2[0] * l1[1];
            if (Math.abs(det) < 1e-9) {
                out[i] = box[i];
            } else {
                out[i][0] = (float) ((l1[2] * l2[1] - l2[2] * l1[1]) / det);
                out[i][1] = (float) ((l1[0] * l2[2] - l2[0] * l1[2]) / det);
            }
        }
        return out;
    }

    /** Andrew monotone chain 凸包。 */
    static List<float[]> convexHull(List<float[]> points) {
        if (points.size() <= 1) return new ArrayList<>(points);
        List<float[]> pts = new ArrayList<>(points);
        pts.sort((a, b) -> a[0] != b[0] ? Float.compare(a[0], b[0])
                : Float.compare(a[1], b[1]));
        List<float[]> uniq = new ArrayList<>();
        for (float[] p : pts) {
            if (!uniq.isEmpty()) {
                float[] last = uniq.get(uniq.size() - 1);
                if (last[0] == p[0] && last[1] == p[1]) continue;
            }
            uniq.add(p);
        }
        if (uniq.size() <= 1) return uniq;
        List<float[]> lower = new ArrayList<>(), upper = new ArrayList<>();
        for (float[] p : uniq) {
            while (lower.size() >= 2 && cross(lower.get(lower.size() - 2),
                    lower.get(lower.size() - 1), p) <= 0)
                lower.remove(lower.size() - 1);
            lower.add(p);
        }
        for (int i = uniq.size() - 1; i >= 0; i--) {
            float[] p = uniq.get(i);
            while (upper.size() >= 2 && cross(upper.get(upper.size() - 2),
                    upper.get(upper.size() - 1), p) <= 0)
                upper.remove(upper.size() - 1);
            upper.add(p);
        }
        lower.remove(lower.size() - 1);
        upper.remove(upper.size() - 1);
        lower.addAll(upper);
        return lower;
    }

    private static double cross(float[] o, float[] a, float[] b) {
        return (double) (a[0] - o[0]) * (b[1] - o[1])
                - (double) (a[1] - o[1]) * (b[0] - o[0]);
    }

    /** 凸包的最小面積外接矩形（旋轉卡尺逐邊試），回傳 tl,tr,br,bl。 */
    static float[][] minAreaRect(List<float[]> hull) {
        if (hull.isEmpty()) return new float[][]{{0, 0}, {0, 0}, {0, 0}, {0, 0}};
        if (hull.size() == 1) {
            float[] p = hull.get(0);
            return new float[][]{{p[0], p[1]}, {p[0] + 1, p[1]},
                    {p[0] + 1, p[1] + 1}, {p[0], p[1] + 1}};
        }
        double bestArea = Double.MAX_VALUE;
        float[][] best = null;
        int n = hull.size();
        for (int i = 0; i < n; i++) {
            float[] a = hull.get(i), b = hull.get((i + 1) % n);
            double ang = Math.atan2(b[1] - a[1], b[0] - a[0]);
            double cos = Math.cos(-ang), sin = Math.sin(-ang);
            double minX = Double.MAX_VALUE, maxX = -Double.MAX_VALUE;
            double minY = Double.MAX_VALUE, maxY = -Double.MAX_VALUE;
            for (float[] p : hull) {
                double x = p[0] * cos - p[1] * sin;
                double y = p[0] * sin + p[1] * cos;
                minX = Math.min(minX, x); maxX = Math.max(maxX, x);
                minY = Math.min(minY, y); maxY = Math.max(maxY, y);
            }
            double area = (maxX - minX) * (maxY - minY);
            if (area < bestArea) {
                bestArea = area;
                double cosB = Math.cos(ang), sinB = Math.sin(ang);
                double[][] corners = {{minX, minY}, {maxX, minY},
                        {maxX, maxY}, {minX, maxY}};
                best = new float[4][2];
                for (int k = 0; k < 4; k++) {
                    best[k][0] = (float) (corners[k][0] * cosB - corners[k][1] * sinB);
                    best[k][1] = (float) (corners[k][0] * sinB + corners[k][1] * cosB);
                }
            }
        }
        // corners 已依旋轉座標系排成 tl,tr,br,bl；不可再用 sum/diff 重排，
        // 菱形（45 度長條）時 sum/diff 會把同一點選兩次。
        return best;
    }

    /**
     * 閱讀順序：直書框佔多數時依欄由右到左、欄內由上到下；
     * 否則橫書依列由上到下（y 重疊分列）、列內由左到右。
     */
    static List<Box> readingOrder(List<Box> boxes) {
        List<Box> out = new ArrayList<>(boxes);
        if (out.size() <= 1) return out;
        int tall = 0;
        for (Box b : out) if (b.isTall()) tall++;
        if (tall * 2 >= out.size()) {
            // 直書：先依中心 x 分欄（欄寬以中位數框寬估），欄由右到左
            List<Float> widths = new ArrayList<>();
            for (Box b : out) widths.add(Math.max(1f, b.width()));
            Collections.sort(widths);
            float colW = widths.get(widths.size() / 2);
            out.sort((a, b) -> {
                int ca = (int) Math.floor(a.centerX() / Math.max(1f, colW * 1.2f));
                int cb = (int) Math.floor(b.centerX() / Math.max(1f, colW * 1.2f));
                if (ca != cb) return Integer.compare(cb, ca);
                return Float.compare(a.minY(), b.minY());
            });
            return out;
        }
        out.sort(Comparator.comparingDouble(Box::centerY));
        List<List<Box>> rows = new ArrayList<>();
        for (Box b : out) {
            List<Box> row = null;
            for (List<Box> r : rows) {
                Box ref = r.get(0);
                float overlap = Math.min(b.maxY(), ref.maxY())
                        - Math.max(b.minY(), ref.minY());
                float minH = Math.min(b.height(), ref.height());
                if (minH > 0 && overlap > minH * 0.5f) { row = r; break; }
            }
            if (row == null) { row = new ArrayList<>(); rows.add(row); }
            row.add(b);
        }
        rows.sort(Comparator.comparingDouble(
                r -> r.stream().mapToDouble(Box::minY).min().orElse(0)));
        List<Box> result = new ArrayList<>();
        for (List<Box> r : rows) {
            r.sort(Comparator.comparingDouble(Box::minX));
            result.addAll(r);
        }
        return result;
    }

    /** 偵測輸入尺寸：長邊上限內縮放，寬高取 32 倍數。回傳 {w,h,scaleX,scaleY}。 */
    static float[] detInputSize(int w, int h, int limitSide) {
        float scale = Math.min(1f, (float) limitSide / Math.max(w, h));
        int nw = Math.max(32, Math.round(w * scale / 32f) * 32);
        int nh = Math.max(32, Math.round(h * scale / 32f) * 32);
        return new float[]{nw, nh, (float) nw / w, (float) nh / h};
    }

    /** 辨識輸入寬度：高固定 48，依長寬比，夾在 [16, maxW]。 */
    static int recInputWidth(int cropW, int cropH, int maxW) {
        if (cropH <= 0) return 16;
        int w = (int) Math.ceil(48.0 * cropW / cropH);
        return Math.max(16, Math.min(maxW, w));
    }

    static String joinLines(List<Box> boxes) {
        StringBuilder sb = new StringBuilder();
        for (Box b : boxes) {
            if (b.text == null || b.text.trim().isEmpty()) continue;
            if (sb.length() > 0) sb.append('\n');
            sb.append(b.text.trim());
        }
        return sb.toString();
    }

    static float averageConfidence(List<Box> boxes) {
        double sum = 0; int n = 0;
        for (Box b : boxes) {
            if (b.text != null && !b.text.trim().isEmpty()) {
                sum += b.confidence; n++;
            }
        }
        return n == 0 ? 0f : (float) (sum / n);
    }

    static List<String> parseDictionary(String content) {
        if (content == null || content.isEmpty()) return Collections.emptyList();
        String[] lines = content.split("\n", -1);
        List<String> out = new ArrayList<>(lines.length);
        for (String line : lines) {
            String s = line.endsWith("\r") ? line.substring(0, line.length() - 1) : line;
            out.add(s);
        }
        // 檔案結尾換行造成的空尾巴去掉；字典本身無空條目
        while (!out.isEmpty() && out.get(out.size() - 1).isEmpty())
            out.remove(out.size() - 1);
        return out;
    }

    static boolean isSha256Hex(String s) {
        if (s == null || s.length() != 64) return false;
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) return false;
        }
        return true;
    }

    static float[][] copyBox(float[][] pts) {
        float[][] out = new float[pts.length][2];
        for (int i = 0; i < pts.length; i++) out[i] = Arrays.copyOf(pts[i], 2);
        return out;
    }
}
