package com.ailivetranslate.app;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

// v1.6.20 斷句管線（與 iOS/macOS SentenceSegmenter 同語意）：
// 語音辨識結果不每塊強制成句；以句末標點＋停頓約 0.8 秒＋最大累積
// 約 7 秒定稿，短碎片與連接詞/助詞結尾延續合併，partial 先顯示原文、
// 定稿後整句翻譯替換。只套用語音辨識路徑（影片內部音訊/麥克風後端/
// 裝置辨識/對話語音），官方字幕/聊天/彈幕/搜尋/純文字不套用。
final class SubtitlePipeline {
    private SubtitlePipeline() {}

    static final class Segment {
        final String text;
        final String reason; // 句末標點／停頓／最大等待／停止定稿
        final double waitedSeconds;
        final List<String> context; // 前 1-2 句，只供理解不重翻
        Segment(String text, String reason, double waited, List<String> ctx) {
            this.text = text; this.reason = reason;
            this.waitedSeconds = waited; this.context = ctx;
        }
    }

    static final class Segmenter {
        static final double PAUSE_SECONDS = 0.8;
        static final double MAX_WAIT_SECONDS = 7.0;
        private String pending = "";   // 已定稿未成句累積（碎片合併）
        private String current = "";   // 目前辨識任務 partial 全文
        private double pendingSince = -1;
        private double lastChangeAt = 0;
        private final List<String> finalized = new ArrayList<>();

        String partialText() { return join(pending, current, true); }

        String diagnostic() {
            String p = partialText();
            if (p.isEmpty()) return "斷句：等待語音";
            if (endsWithContinuation(p))
                return "斷句：連接詞／助詞結尾，延續合併中（最長等 7 秒）";
            if (isShortFragment(p))
                return "斷句：短碎片，合併下一段中（最長等 7 秒）";
            return "斷句：未完句顯示中，停頓 0.8 秒或句末標點定稿";
        }

        private static String join(String a, String b, boolean stripTerminal) {
            String x = a == null ? "" : a.trim();
            String y = b == null ? "" : b.trim();
            if (x.isEmpty()) return y;
            if (y.isEmpty()) return x;
            boolean needSpace = isAsciiLetter(x.charAt(x.length() - 1))
                    || isAsciiLetter(y.charAt(0));
            String head = stripTerminal
                    ? SubtitlePunctuation.stripForcedTerminal(x) : x;
            return head + (needSpace ? " " : "") + y;
        }
        private static boolean isAsciiLetter(char c) {
            return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
        }

        private Segment emit(String text, String reason, double now) {
            List<String> ctx = new ArrayList<>(
                    finalized.subList(Math.max(0, finalized.size() - 2),
                            finalized.size()));
            Segment seg = new Segment(text, reason,
                    Math.max(0, now - (pendingSince < 0 ? now : pendingSince)),
                    ctx);
            finalized.add(text);
            return seg;
        }

        /** 餵入辨識結果（partial 為目前任務累積全文；離線切塊每塊 isFinal）。
         *  回傳新定稿句。 */
        synchronized List<Segment> ingest(String text, boolean isFinal,
                                          double now) {
            return ingest(text, isFinal, now, -1);
        }

        /** v1.6.21：speechEndedAt 為音訊中語音實際結束時刻（epoch 秒，
         *  -1 表示未知）。切塊本身已等停頓約 0.8 秒才送辨識，若斷句
         *  停頓又從辨識結果到達時刻起算，同一停頓被重複計時、字幕
         *  多等約 0.8 秒；改以語音結束時刻起算停頓，斷句規則不變
         *  （停頓約 0.8 秒／最大約 7 秒／碎片合併皆保留）。 */
        synchronized List<Segment> ingest(String text, boolean isFinal,
                                          double now, double speechEndedAt) {
            String t = text == null ? "" : text.trim();
            if (!t.equals(current))
                lastChangeAt = speechEndedAt > 0
                        ? Math.min(now, speechEndedAt) : now;
            current = t;
            if (pendingSince < 0 && !partialText().isEmpty())
                pendingSince = now;
            List<Segment> out = new ArrayList<>();
            // 句末標點後已有後續文字＝該句已穩定，立即定稿不等停頓
            String[] split;
            while ((split = splitFirstSentence(partialText())) != null
                    && !split[1].isEmpty()) {
                out.add(emit(split[0], "句末標點", now));
                pending = split[1];
                current = "";
                pendingSince = now;
            }
            if (isFinal) {
                pending = partialText();
                current = "";
                // 定稿段尾完整句（標點結尾且非連接詞）直接定稿；
                // 否則留待停頓/合併，不強制成句。
                String stripped = SubtitlePunctuation
                        .stripForcedTerminal(pending);
                if (endsWithSentencePunctuation(pending)
                        && !endsWithContinuation(stripped)
                        && !isShortFragment(stripped)) {
                    while ((split = splitFirstSentence(pending)) != null) {
                        out.add(emit(split[0], "句末標點", now));
                        pending = split[1];
                    }
                    if (pending.isEmpty()) pendingSince = -1;
                }
            }
            return out;
        }

        /** 週期呼叫：停頓或最大等待到期定稿未完句。 */
        synchronized List<Segment> tick(double now) {
            List<Segment> out = new ArrayList<>();
            String text = partialText();
            if (text.isEmpty() || pendingSince < 0) return out;
            boolean maxed = now - pendingSince >= MAX_WAIT_SECONDS;
            boolean paused = now - lastChangeAt >= PAUSE_SECONDS;
            boolean hold = endsWithContinuation(text) || isShortFragment(text);
            if (!maxed && !(paused && !hold)) return out;
            pending = ""; current = ""; pendingSince = -1;
            out.add(emit(text, maxed ? "最大等待" : "停頓", now));
            return out;
        }

        /** 距下一次 tick 可能定稿的毫秒數（-1 無待定稿文字）。
         *  呼叫端以此排程，不再固定等 850ms：音訊停頓已滿足時
         *  幾乎立即定稿，短碎片/連接詞延續則等最大等待或下一段
         *  辨識結果合併（新結果到達時呼叫端重新排程）。 */
        synchronized long tickDelayMillis(double now) {
            String text = partialText();
            if (text.isEmpty() || pendingSince < 0) return -1;
            double maxDeadline = pendingSince + MAX_WAIT_SECONDS;
            boolean hold = endsWithContinuation(text)
                    || isShortFragment(text);
            double deadline = hold ? maxDeadline
                    : Math.min(lastChangeAt + PAUSE_SECONDS, maxDeadline);
            return Math.max(0, Math.round((deadline - now) * 1000));
        }

        /** 使用者停止時定稿剩餘文字。 */
        synchronized List<Segment> flush(double now) {
            List<Segment> out = new ArrayList<>();
            String text = partialText();
            if (text.isEmpty()) return out;
            pending = ""; current = ""; pendingSince = -1;
            out.add(emit(text, "停止定稿", now));
            return out;
        }

        synchronized void reset() {
            pending = ""; current = ""; pendingSince = -1;
            finalized.clear();
        }

        static String[] splitFirstSentence(String text) {
            String enders = "。！？!?…";
            for (int i = 0; i < text.length(); i++) {
                char ch = text.charAt(i);
                if (enders.indexOf(ch) >= 0 || (ch == '.' && i > 2)) {
                    int end = i + 1;
                    while (end < text.length()
                            && "」』）)\"'".indexOf(text.charAt(end)) >= 0)
                        end++;
                    String sentence = text.substring(0, end).trim();
                    String rest = text.substring(end).trim();
                    if (sentence.length() >= 2)
                        return new String[]{sentence, rest};
                }
            }
            return null;
        }

        static boolean endsWithSentencePunctuation(String text) {
            String t = text == null ? "" : text.trim();
            if (t.isEmpty()) return false;
            return "。！？!?…".indexOf(t.charAt(t.length() - 1)) >= 0;
        }

        static boolean isShortFragment(String text) {
            String t = text == null ? "" : text.trim();
            if (t.contains(" ")) return t.split("\\s+").length < 3;
            return t.length() < 6;
        }

        static boolean endsWithContinuation(String text) {
            String t = text == null ? "" : text.trim();
            while (!t.isEmpty()
                    && "、，,".indexOf(t.charAt(t.length() - 1)) >= 0)
                t = t.substring(0, t.length() - 1);
            String[] ja = {"は", "が", "を", "に", "へ", "と", "で", "や",
                    "も", "て", "し", "けど", "から", "ので", "のに",
                    "ながら", "たり", "つつ", "ば", "たら", "ても",
                    "について", "として", "にとって"};
            String[] zh = {"因為", "但是", "所以", "而且", "然後", "如果",
                    "雖然", "不過", "就是", "那個", "這個", "的", "和",
                    "與", "跟", "把", "被", "在", "是", "會", "要", "想",
                    "可以", "因為這樣", "然後呢"};
            String[] en = {" and", " but", " so", " because", " the", " a",
                    " to", " of", " if", " when", " that"};
            for (String s : ja) if (t.endsWith(s)) return true;
            for (String s : zh) if (t.endsWith(s)) return true;
            String lower = t.toLowerCase(Locale.ROOT);
            for (String s : en) if (lower.endsWith(s)) return true;
            return false;
        }

        /** 上下文 prompt：只翻新句，前文僅供理解與術語一致。 */
        static String contextInstruction(List<String> context) {
            StringBuilder sb = new StringBuilder();
            sb.append("\n未完句不要補成完整句、不要加句尾句點（。或 .），"
                    + "保留原語氣與問號／驚嘆。");
            if (context != null && !context.isEmpty()) {
                sb.append("\n前文（僅供理解代詞、省略與術語一致，"
                        + "不要翻譯、不要重複輸出前文）：\n");
                for (int i = 0; i < context.size(); i++) {
                    if (i > 0) sb.append('\n');
                    sb.append(context.get(i));
                }
                sb.append("\n只輸出新句的譯文。");
            }
            return sb.toString();
        }
    }

    /** 字幕顯示：語意斷行、最多兩行（逐字稿保留完整句）。 */
    static final class SubtitleWrap {
        static final double MIN_DWELL_SECONDS = 1.2;
        static String wrap(String text, int maxCharsPerLine) {
            String t = text == null ? "" : text.trim();
            if (t.length() <= maxCharsPerLine) return t;
            int mid = t.length() / 2;
            int best = -1;
            for (int i = 5; i < t.length() - 4; i++) {
                if ("、，,。！？!?；;：: ".indexOf(t.charAt(i)) >= 0
                        && (best < 0 || Math.abs(i - mid) < Math.abs(best - mid)))
                    best = i;
            }
            int cut = best >= 0 ? best + 1
                    : Math.min(maxCharsPerLine, t.length() - 1);
            return t.substring(0, cut).trim() + "\n"
                    + t.substring(cut).trim();
        }
    }

    /** 字幕標點顯示層：移除強制句尾「。」/「.」，問號/驚嘆/省略號保留；
     *  逐字稿與匯出保留完整標點。小數點與縮寫不誤刪。 */
    static final class SubtitlePunctuation {
        static String display(String text) {
            String t = text == null ? "" : text.trim();
            while (t.endsWith("。")) t = t.substring(0, t.length() - 1);
            if (t.endsWith(".") && !t.endsWith("..") && t.length() >= 2) {
                char before = t.charAt(t.length() - 2);
                boolean decimal = before >= '0' && before <= '9';
                boolean abbreviation = before >= 'A' && before <= 'Z';
                if (!decimal && !abbreviation)
                    t = t.substring(0, t.length() - 1);
            }
            return t.trim();
        }
        /** 碎片合併前去除前段強制句尾句點，避免假句點夾在句中。 */
        static String stripForcedTerminal(String text) { return display(text); }
    }
}
