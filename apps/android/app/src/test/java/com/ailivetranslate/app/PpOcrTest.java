package com.ailivetranslate.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

import java.io.File;
import java.io.RandomAccessFile;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/** PP-OCRv6 small 純邏輯與模型檔狀態測試（不跑 ONNX 推論）。 */
public class PpOcrTest {

    private static float[] row(int classes, int best, float conf) {
        float[] r = new float[classes];
        r[best] = conf;
        return r;
    }

    @Test
    public void ctcDecodeBlankRepeatAndSpace() {
        List<String> dict = Arrays.asList("繁", "體", "A");
        // class: 0 blank, 1 繁, 2 體, 3 A, 4 空格
        float[][] probs = {
            row(5, 1, 0.9f), row(5, 1, 0.8f), // 重複只取一
            row(5, 0, 0.99f),                  // blank 分隔
            row(5, 2, 0.7f),
            row(5, 4, 0.6f),                   // 空格
            row(5, 3, 0.95f),
        };
        PpOcrCore.CtcResult r = PpOcrCore.ctcDecode(probs, dict);
        assertEquals("繁體 A", r.text);
        assertTrue(r.confidence > 0.7f && r.confidence < 0.85f);
    }

    @Test
    public void ctcDecodeEmptyAndBlankOnly() {
        List<String> dict = Arrays.asList("x");
        assertEquals("", PpOcrCore.ctcDecode(new float[0][], dict).text);
        assertEquals("", PpOcrCore.ctcDecode(
                new float[][]{row(3, 0, 1f), row(3, 0, 1f)}, dict).text);
        assertEquals(0f, PpOcrCore.ctcDecode(null, dict).confidence, 0.001f);
    }

    @Test
    public void supportsSourceLanguages() {
        assertTrue(PpOcrCore.supportsSource("zh-TW"));
        assertTrue(PpOcrCore.supportsSource("zh-CN"));
        assertTrue(PpOcrCore.supportsSource("ja"));
        assertTrue(PpOcrCore.supportsSource("en"));
        assertTrue(PpOcrCore.supportsSource("es"));
        assertTrue(PpOcrCore.supportsSource("auto"));
        // 韓文等不在 PP-OCRv6 主模型字典，必須退回 ML Kit
        assertFalse(PpOcrCore.supportsSource("ko"));
        assertFalse(PpOcrCore.supportsSource("th"));
        assertFalse(PpOcrCore.supportsSource("ar"));
        assertFalse(PpOcrCore.supportsSource("ru"));
        assertFalse(PpOcrCore.supportsSource("yue"));
        assertFalse(PpOcrCore.supportsSource(null));
    }

    private static PpOcrCore.Box box(float x, float y, float w, float h, String text) {
        PpOcrCore.Box b = new PpOcrCore.Box(new float[][]{
                {x, y}, {x + w, y}, {x + w, y + h}, {x, y + h}}, 0.9f);
        b.text = text;
        b.confidence = 0.9f;
        return b;
    }

    @Test
    public void readingOrderHorizontalRows() {
        List<PpOcrCore.Box> boxes = Arrays.asList(
                box(200, 100, 100, 30, "第二列右"),
                box(10, 102, 100, 30, "第二列左"),
                box(10, 10, 150, 30, "第一列"));
        List<PpOcrCore.Box> ordered = PpOcrCore.readingOrder(boxes);
        assertEquals("第一列\n第二列左\n第二列右", PpOcrCore.joinLines(ordered));
    }

    @Test
    public void readingOrderVerticalColumnsRightToLeft() {
        List<PpOcrCore.Box> boxes = Arrays.asList(
                box(100, 10, 40, 300, "二列目"),
                box(300, 10, 40, 300, "一列目"));
        List<PpOcrCore.Box> ordered = PpOcrCore.readingOrder(boxes);
        assertEquals("一列目\n二列目", PpOcrCore.joinLines(ordered));
    }

    @Test
    public void unclipExpandsBox() {
        float[][] rect = {{50, 74}, {488, 74}, {488, 97}, {50, 97}};
        float[][] out = PpOcrCore.orderPoints(PpOcrCore.unclip(rect, 1.4));
        // 高度應明顯外擴（官方 unclip），寬度略擴
        assertTrue(out[3][1] - out[0][1] > 40);
        assertTrue(out[1][0] - out[0][0] > 438);
        assertTrue(out[0][1] < 74 && out[3][1] > 97);
    }

    @Test
    public void minAreaRectRotated() {
        // 45 度長條的四角
        List<float[]> hull = Arrays.asList(
                new float[]{0, 100}, new float[]{100, 0},
                new float[]{120, 20}, new float[]{20, 120});
        float[][] rect = PpOcrCore.minAreaRect(PpOcrCore.convexHull(hull));
        double area = Math.abs(PpOcrCore.polygonArea(rect));
        // 長條面積約 141*28=3948，遠小於軸對齊框 120*120=14400
        assertTrue(area > 3000 && area < 6000);
    }

    @Test
    public void detAndRecInputSizes() {
        float[] s = PpOcrCore.detInputSize(1080, 2400, 1280);
        assertEquals(1280, (int) s[1]);
        assertEquals(0, (int) s[0] % 32);
        assertEquals(0, (int) s[1] % 32);
        float[] small = PpOcrCore.detInputSize(800, 600, 1280);
        assertEquals(800, (int) small[0]);
        assertEquals(608, (int) small[1]); // 600 -> 32 倍數 608
        assertEquals(480, PpOcrCore.recInputWidth(1000, 100, 1600));
        assertEquals(1600, PpOcrCore.recInputWidth(10000, 100, 1600));
        assertEquals(16, PpOcrCore.recInputWidth(10, 100, 1600));
    }

    @Test
    public void parseDictionaryKeepsEntries() {
        List<String> dict = PpOcrCore.parseDictionary("!\n\"\n繁\n\u3000\n");
        assertEquals(4, dict.size());
        assertEquals("繁", dict.get(2));
        assertEquals("\u3000", dict.get(3));
    }

    @Test
    public void modelManifestIntegrity() {
        long total = 0;
        for (PpOcrEngine.FileSpec f : PpOcrEngine.FILES) {
            assertTrue(f.url.startsWith("https://"));
            assertTrue(f.bytes > 0);
            assertTrue(PpOcrCore.isSha256Hex(f.sha256));
            total += f.bytes;
        }
        assertEquals(total, PpOcrEngine.totalBytes());
        // 約 30MB（29-31MiB），不塞 APK、下載前明示
        assertTrue(total > 29L * 1048576 && total < 31L * 1048576);
    }

    @Test
    public void modelReadyStateAndDelete() throws Exception {
        File dir = Files.createTempDirectory("ppocr-test").toFile();
        try {
            assertFalse(PpOcrEngine.isReady(dir));
            for (PpOcrEngine.FileSpec f : PpOcrEngine.FILES) {
                try (RandomAccessFile raf = new RandomAccessFile(
                        new File(dir, f.local), "rw")) {
                    raf.setLength(f.bytes);
                }
            }
            assertTrue(PpOcrEngine.isReady(dir));
            // 內容全零，SHA 驗證必須失敗（不半套啟用）
            assertFalse(PpOcrEngine.verifyAll(dir));
            assertTrue(PpOcrEngine.deleteAll(dir));
            assertFalse(PpOcrEngine.isReady(dir));
        } finally {
            File[] left = dir.listFiles();
            if (left != null) for (File f : left) f.delete();
            dir.delete();
        }
    }

    @Test
    public void averageConfidenceSkipsEmpty() {
        List<PpOcrCore.Box> boxes = new ArrayList<>();
        PpOcrCore.Box a = box(0, 0, 10, 10, "有字");
        a.confidence = 0.8f;
        PpOcrCore.Box b = box(0, 20, 10, 10, "");
        b.confidence = 0.1f;
        boxes.add(a); boxes.add(b);
        assertEquals(0.8f, PpOcrCore.averageConfidence(boxes), 0.001f);
    }
}
