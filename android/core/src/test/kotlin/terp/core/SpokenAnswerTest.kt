package terp.core

import kotlin.random.Random
import org.junit.Assert.*
import org.junit.Test

class SpokenAnswerTest {
    // Match the original streaming boundaries, including when punctuation arrives in a separate chunk.
    private val sentence = Regex("""[.!?…]["”’)]*\s+(?=\S)""")
    private fun compare(chunks: List<String>) {
        val old = StringBuilder()
        val answer = SpokenAnswer()
        val expected = mutableListOf<String>()
        val actual = mutableListOf<String>()
        var start = 0
        for (chunk in chunks) {
            old.append(chunk)
            while (true) {
                val stop = sentence.find(old, start)?.range?.last ?: break
                val part = old.substring(start, stop + 1).trim()
                if (part.isNotEmpty()) expected.add(part)
                start = stop + 1
            }
            answer.add(chunk) { actual.add(it) }
            assertEquals(expected, actual)
            assertEquals(old.substring(start).trim(), answer.remaining())
        }
        assertEquals(old.toString().trim(), answer.answer())
    }

    @Test fun allSplitsMatch() {
        for (text in listOf("", " \n", "It costs 2.50. Really?! \nYes.", "“Wait…”)\r\n\tThen go!  ",
                "Hello!\u00a0No. 😃 A? B", "End.\n” Next.", "a\u000bb…\u000bc", "One.\tTwo! Three?")) {
            for (i in 0..text.length) compare(listOf(text.take(i), "", text.drop(i)))
            compare(text.map(Char::toString))
        }
    }

    @Test fun variedStreamingChunks() {
        val random = Random(13)
        val chars = "aAbB.!?…\"’”)\n\r\t   \u00a0\u2002。"
        repeat(48) {
            val sample = CharArray(180) { chars.random(random) }.concatToString()
            compare(sample.chunked(random.nextInt(1, 13)))
        }
    }

    @Test fun aLongWordIsNotReadOutEarly() {
        val reply = SpokenAnswer()
        val said = mutableListOf<String>()
        repeat(100_000) { reply.add("a") { said.add(it) } }
        reply.add(".") { said.add(it) }
        reply.add("   ") { said.add(it) }
        assertTrue(said.isEmpty())
        reply.add("B") { said.add(it) }
        assertEquals("a".repeat(100_000) + ".", said.single())
        assertEquals("B", reply.remaining())
    }
}
