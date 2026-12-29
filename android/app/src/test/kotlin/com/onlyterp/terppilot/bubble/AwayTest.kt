package com.onlyterp.terppilot.bubble

import org.junit.Assert.*
import org.junit.Test
import terp.core.Look
import terp.core.MemoryStore

/** "Hide for an hour" is an hour, whatever happens to the clock. */
class AwayTest {
    private var clock = 1_800_000_000_000
    private var passed = 5_000L
    private val look = Look(MemoryStore())
    private fun away() = Away(look, { clock }, { passed })
    private fun left() = look.all.away - clock
    private fun hide() = look.change { it.copy(away = clock + HOUR) }

    @Test fun `the hour ends in time when the clock is set`() {
        val away = away()
        hide()
        for (jump in listOf(-9 * HOUR, 40 * 24 * HOUR, -600_000L)) {
            clock += jump
            away.clockSet()
            assertEquals(HOUR, left())
        }
        clock += 1_200_000; passed += 1_200_000
        clock -= 24 * HOUR
        away.clockSet()
        assertEquals(HOUR - 1_200_000, left())
        // A small correction by the network counts from the last one.
        clock += 1000
        away.clockSet()
        assertEquals(HOUR - 1_200_000, left())
    }

    @Test fun `after a restart it is never more than an hour`() {
        hide()
        clock -= 30 * 24 * HOUR; passed = 0
        away()
        assertEquals(HOUR, left())
        clock += 600_000; passed += 600_000
        away()
        assertEquals("it doesn't start again", HOUR - 600_000, left())
    }

    @Test fun `a bubble that is there stays there`() {
        val away = away()
        clock -= HOUR
        away.clockSet()
        assertEquals(0L, look.all.away)
        look.change { it.copy(away = clock - 5000) }
        clock += 2000
        away.clockSet()
        assertTrue(left() < 0)
    }
}
