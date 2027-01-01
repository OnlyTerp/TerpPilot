package terp.core

import org.junit.Assert.*
import org.junit.Test

class StepsThoughtTagsTest {
    private val first = Step("do" to "click", "id" to 1)
    private val decoy = Step("do" to "click", "id" to 99)
    private val bad = Step("do" to "unreadable")

    private fun read(text: String, size: Int = 1): List<Step> {
        val received = mutableListOf<Step>()
        val stream = Steps(received::add)
        text.chunked(size).forEach(stream::add)
        stream.end()
        return received
    }

    @Test fun thoughtAndThinkingBlocksNeverEmitInnerJsonAcrossAllCutPoints() {
        for (tag in listOf("thought", "thinking", "THOUGHT", "Thinking")) {
            val close = tag.lowercase()
            val plan = "1 < 2. <$tag>Do not run $decoy or {'do':'click','id':99}</$close>\n$first"
            for (cut in 0..plan.length) {
                val received = mutableListOf<Step>()
                val stream = Steps(received::add)
                stream.add(plan.take(cut))
                stream.add(plan.drop(cut))
                stream.end()
                assertEquals("$tag cut at $cut", listOf(first), received)
            }
            assertEquals(tag, listOf(first), read(plan, 1))
        }
    }

    @Test fun nestedSameAndMixedReasoningTagsIsolateInnerSteps() {
        val plans = listOf(
            "<thought>outer $decoy <think>inner $decoy</think> still $decoy</thought>$first",
            "<thinking><thought>$decoy</thought><thinking>$decoy</thinking></thinking>\n$first",
            "<think>1 < 2 and <thought>$decoy</thought></think>$first",
        )
        for (plan in plans) {
            for (size in listOf(1, 3, 1000)) {
                assertEquals("$plan (size=$size)", listOf(first), read(plan, size))
            }
        }
    }

    @Test fun mismatchedOrUnopenedClosingReasoningTagEmitsUnreadable() {
        val cases = listOf(
            "<thought>oops</think>$decoy",
            "<thinking>oops</thought>$decoy",
            "<think>oops</thinking>$decoy",
            "$first</thought>$decoy",
            "$first</thinking>$decoy",
            "</thought>$decoy",
            "</thinking>$decoy",
        )
        for (plan in cases) {
            val expected = if (plan.startsWith(first.toString())) listOf(first, bad) else listOf(bad)
            for (size in listOf(1, 5, 1000)) {
                assertEquals("$plan (size=$size)", expected, read(plan, size))
            }
        }
    }

    @Test fun lessThanImmediatelyBeforeBraceStillParsesStepOutsideList() {
        for (plan in listOf("1 <$first", "<$first", "a <th$first")) {
            for (size in listOf(1, 2, 1000)) {
                assertEquals("$plan (size=$size)", listOf(first), read(plan, size))
            }
        }
        // Inside a step list, partial tags before a brace still fail closed.
        for (badList in listOf("[$first, <$decoy]", "[$first, <t$decoy]", "[<t$decoy]")) {
            val got = read(badList, 1)
            assertFalse("$badList leaked decoy: $got", decoy in got)
        }
    }

    @Test fun unclosedThoughtOrThinkingTagDropsTrailingJsonAndDeepNestingFailsClosed() {
        assertEquals(emptyList<Step>(), read("<thinking>$decoy", 1))
        assertEquals(emptyList<Step>(), read("<thought>$decoy", 1))
        assertEquals(listOf(first), read("$first<thought>$decoy", 1))
        assertEquals(listOf(bad), read("<thought>".repeat(65) + decoy, 1))
    }

    @Test fun thoughtTagsInsideJsonStringStayLiteralText() {
        val value = "Check <thought>$decoy</thought> and <thinking>ok</thinking>"
        val step = Step("do" to "set", "id" to 8, "value" to value)
        assertEquals(listOf(step, first), read("$step\n$first", 1))
    }
}
