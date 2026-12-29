package com.onlyterp.terppilot.bubble

import org.junit.Assert.*
import org.junit.Test

/** A phone on which every sign is one wide and a line is 10 high. */
class PlanTest {
    private fun lines(text: String, wide: Int = 20): Int = text.trimEnd().split('\n').sumOf { line ->
        var used = 0; var n = 1
        for (word in line.split(' ')) { if (used > 0 && used + 1 + word.length > wide) { n++; used = word.length } else used += word.length + if (used > 0) 1 else 0 }
        n
    }
    private fun plan(text: String, room: Int): Plan =
        Plan.of(text, Plan.Sizes(room - 60, room, 80, 90, 90, 60, 40, lines(text) * 10, 100, 90, 170, 20, 10)) { part, high -> lines(part) * 10 <= high }
    private val long = (1..90).joinToString(" ") { "word$it" }

    @Test fun `a short question is on one page, with the bubble above it if there is room`() {
        assertEquals(Plan(listOf("At six.")), plan("At six.", 250))
        assertEquals(Plan(listOf("At six."), true, true), plan("At six.", 249))
        assertEquals(Plan(listOf("At six."), false, true), plan("At six.", 199))
    }

    @Test fun `a long one has pages that together are exactly the text, and yes has room on the last one`() {
        for (room in 230..700 step 7) {
            val pages = plan(long, room).pages!!
            assertEquals(long, pages.joinToString(""))
            assertTrue(pages.all { it.isNotBlank() })
            if (pages.size == 1) continue
            assertTrue("$room", lines(pages.last()) * 10 <= room - 40 - 170)
            assertTrue(lines(pages.first()) * 10 <= room - (if (plan(long, room).full) 90 else 60) - 90)
            for (page in pages.drop(1).dropLast(1)) assertTrue(lines(page) * 10 <= room - 40 - 90)
        }
    }

    @Test fun `text that has room on the first page alone still leaves something for the page with yes`() {
        for (count in 1..14) for (room in 230..300 step 5) {
            val text = (1..count).joinToString(" ") { "words$it" }
            val pages = plan(text, room).pages ?: continue
            assertEquals(text, pages.joinToString(""))
            assertTrue(pages.all { it.isNotBlank() })
        }
    }

    @Test fun aStrayLastLineSharesThePreviousPage() {
        val text = "word\n".repeat(11)
        val pages = Plan.of(text, Plan.Sizes(50, 50, 0, 0, 0, 0, 0, 110, 0, 0, 0, 20, 10)) { part, high -> lines(part) * 10 <= high }.pages!!
        assertEquals(listOf(5, 3, 3), pages.map { lines(it) })
        assertEquals(text, pages.joinToString(""))
    }

    @Test fun twelvePagesAreTheLimit() {
        fun pages(n: Int) = Plan.of("a\n".repeat(n * 2), Plan.Sizes(20, 20, 0, 0, 0, 0, 0, n * 20, 0, 0, 0, 20, 10)) { part, high -> lines(part) * 10 <= high }.pages
        assertEquals(12, pages(12)!!.size)
        assertNull(pages(13))
    }

    @Test fun `without two lines on every page there is no yes`() {
        assertNotNull(plan(long, 230).pages)
        assertNull(plan(long, 229).pages)
    }
}
