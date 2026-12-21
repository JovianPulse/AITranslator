package com.ailivetranslate.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

import java.util.List;

// v1.6.20 斷句/字幕顯示純邏輯測試（對齊 iOS SentenceSegmenter 語意）。
public class SubtitlePipelineTest {

    @Test public void shortFragmentMerged() {
        SubtitlePipeline.Segmenter seg = new SubtitlePipeline.Segmenter();
        assertTrue(seg.ingest("今日は", true, 0).isEmpty());
        List<SubtitlePipeline.Segment> out =
                seg.ingest("いい天気ですね。", true, 1.0);
        assertEquals(1, out.size());
        assertEquals("今日はいい天気ですね。", out.get(0).text);
    }

    @Test public void continuationHeldUntilMaxWait() {
        SubtitlePipeline.Segmenter seg = new SubtitlePipeline.Segmenter();
        assertTrue(seg.ingest("彼は行くと言ったけど", true, 0).isEmpty());
        assertTrue(seg.tick(1.0).isEmpty()); // 停頓但連接詞結尾不硬切
        List<SubtitlePipeline.Segment> out = seg.tick(7.5);
        assertEquals(1, out.size());
        assertEquals("最大等待", out.get(0).reason);
    }

    @Test public void pauseAndPunctuation() {
        SubtitlePipeline.Segmenter seg = new SubtitlePipeline.Segmenter();
        assertTrue(seg.ingest("これはテストです", true, 0).isEmpty());
        List<SubtitlePipeline.Segment> out = seg.tick(1.0);
        assertEquals(1, out.size());
        assertEquals("停頓", out.get(0).reason);
        // 句中標點後接下一句立即定稿前句
        SubtitlePipeline.Segmenter seg2 = new SubtitlePipeline.Segmenter();
        List<SubtitlePipeline.Segment> out2 =
                seg2.ingest("行きます。次は", true, 0);
        assertEquals(1, out2.size());
        assertEquals("行きます。", out2.get(0).text);
        assertEquals("次は", seg2.partialText());
    }

    @Test public void partialNoForcedPeriodAndContext() {
        SubtitlePipeline.Segmenter seg = new SubtitlePipeline.Segmenter();
        seg.ingest("彼は来ました。", true, 0);
        List<SubtitlePipeline.Segment> out =
                seg.ingest("彼女も来ました。", true, 2.0);
        assertEquals(1, out.size());
        assertTrue(out.get(0).context.contains("彼は来ました。"));
        String instr = SubtitlePipeline.Segmenter
                .contextInstruction(out.get(0).context);
        assertTrue(instr.contains("彼は来ました"));
        assertTrue(instr.contains("只輸出新句"));
        assertTrue(instr.contains("不要加句尾句點"));
        // partial 顯示去假句點；碎片合併時前段假句點不夾在句中
        SubtitlePipeline.Segmenter seg2 = new SubtitlePipeline.Segmenter();
        seg2.ingest("今日は。", true, 0);
        assertEquals("今日は", SubtitlePipeline.SubtitlePunctuation
                .display(seg2.partialText()));
        List<SubtitlePipeline.Segment> merged =
                seg2.ingest("いい天気ですね。", true, 1.0);
        assertEquals(1, merged.size());
        assertEquals("今日はいい天気ですね。", merged.get(0).text);
    }

    @Test public void subtitlePunctuationDisplay() {
        assertEquals("你好", SubtitlePipeline.SubtitlePunctuation
                .display("你好。"));
        assertEquals("真的嗎？", SubtitlePipeline.SubtitlePunctuation
                .display("真的嗎？"));
        assertEquals("太好了！", SubtitlePipeline.SubtitlePunctuation
                .display("太好了！"));
        assertEquals("等等…", SubtitlePipeline.SubtitlePunctuation
                .display("等等…"));
        assertEquals("3.5倍", SubtitlePipeline.SubtitlePunctuation
                .display("3.5倍。"));
        assertEquals("U.S.A.", SubtitlePipeline.SubtitlePunctuation
                .display("U.S.A."));
        assertEquals("Hello", SubtitlePipeline.SubtitlePunctuation
                .display("Hello."));
    }

    @Test public void wrapMaxTwoLines() {
        String w = SubtitlePipeline.SubtitleWrap.wrap(
                "這是一個很長的句子，需要在適當的地方斷行顯示給觀眾看清楚", 10);
        assertTrue(w.split("\n").length <= 2);
        assertEquals("短句", SubtitlePipeline.SubtitleWrap.wrap("短句", 10));
    }

    @Test public void speechEndPauseNotDoubleCounted() {
        // v1.6.21：切塊已等停頓，語音結束在辨識結果到達前 2 秒，
        // tick 立即以停頓定稿，不再多等約 0.8 秒
        SubtitlePipeline.Segmenter seg = new SubtitlePipeline.Segmenter();
        assertTrue(seg.ingest("これはテストです", true, 10.0, 8.0).isEmpty());
        assertEquals(0, seg.tickDelayMillis(10.0));
        java.util.List<SubtitlePipeline.Segment> out = seg.tick(10.0);
        assertEquals(1, out.size());
        assertEquals("停頓", out.get(0).reason);
        // 短碎片仍延續合併：tick 延遲到最大等待，不強制碎句
        SubtitlePipeline.Segmenter seg2 = new SubtitlePipeline.Segmenter();
        seg2.ingest("今日は", true, 0, -1);
        assertTrue(seg2.tickDelayMillis(0) > 6000);
        assertTrue(seg2.tick(1.0).isEmpty());
    }
}
