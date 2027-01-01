package terp.core

import org.junit.Assert.assertEquals
import org.junit.Test

class SpokenAnswerAbbreviationTest {
    private fun assertUnsplit(vararg chunks: String) {
        val answer = SpokenAnswer()
        for (chunk in chunks) answer.add(chunk) { error("Unexpected utterance: $it") }
        val text = chunks.joinToString("")
        assertEquals(text, answer.remaining())
        assertEquals(text, answer.answer())
    }

    private fun assertSplit(first: String, last: String) {
        val answer = SpokenAnswer()
        val said = mutableListOf<String>()
        answer.add("$first $last") { said += it }
        assertEquals(listOf(first), said)
        assertEquals(last, answer.remaining())
        assertEquals("$first $last", answer.answer())
    }

    @Test fun `street abbreviations stay with the directions even before a capital letter`() {
        assertUnsplit("Turn onto St. Louis Ave.", " Then park.")
    }

    @Test fun `titles and initials stay together but ordinary sentences split`() {
        assertUnsplit("Dr. Patel")
        assertUnsplit("N. Main")
        assertSplit("Drive south.", "Turn left.")
        assertSplit("Go west.", "Turn left.")
    }

    @Test fun `clock periods stay with the rest of the sentence`() {
        assertUnsplit("Arrive at 8 p.m. near Gate 4.")
    }

    @Test fun `dotted country abbreviation stays with the highway number`() {
        assertUnsplit("Take U.S. 101 north.")
    }

    @Test fun `an abbreviation can span chunks`() {
        assertUnsplit("Turn onto ", "St", ".", " ", "Louis")
    }

    @Test fun `exclamations questions and ellipses still split`() {
        assertSplit("Done!", "Go now.")
        assertSplit("Ready?", "Yes.")
        assertSplit("Wait…", "Go now.")
    }
}
