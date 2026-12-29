package com.onlyterp.terppilot.bubble

import org.junit.Assert.*
import org.junit.Test
import terp.core.Box

class PlacesTest {
    private val area = Box(12, 36, 400, 880)
    private val none = 10_000
    private fun place(high: Int, keep: Box? = null, keys: Int = none, question: Boolean = false, now: Slot? = null) =
        Places.choose(Places.slots(area, keys, keep, 8, question), high, now)

    @Test fun `a card stands at the lower end, and at the upper one if it would cover what it talks about`() {
        assertEquals(Slot(area, true), place(300))
        assertTrue(place(300, Box(20, 100, 380, 160)).low)
        val send = Box(340, 820, 390, 870)
        val above = place(300, send)
        assertFalse(above.low || above.over)
        assertTrue(above.free.bottom < send.top)
        assertEquals(168, place(300, Box(20, 100, 380, 160)).free.top)
    }

    @Test fun `only if there is no other room it covers it`() {
        val middle = place(600, Box(20, 400, 380, 460))
        assertTrue(middle.over && middle.low)
    }

    @Test fun `it stays above the keyboard, but a question may lie over it`() {
        assertEquals(492, place(300, keys = 500).free.bottom)
        assertEquals(492, place(300, keys = 500, question = true).free.bottom)
        assertEquals(880, place(700, keys = 500, question = true).free.bottom)
        assertEquals(492, place(700, keys = 500).free.bottom)
    }

    @Test fun `it does not jump to the other end while its place still is good`() {
        val first = place(300, Box(20, 700, 380, 760))
        assertFalse(first.low)
        assertFalse(place(200, Box(20, 420, 380, 480), now = first).low)
        assertTrue(place(200, Box(20, 60, 380, 90), now = first).low)
    }

    @Test fun `it comes back to where it was let go`() {
        for (height in listOf(0f, .3f, .65f, 1f)) {
            val spot = Places.rest(area, 56, true, height)
            assertTrue(spot.top >= area.top && spot.bottom <= area.bottom && spot.right == area.right)
            assertEquals(height, Places.height(area, 56, spot.top), .002f)
        }
        assertEquals(area.left, Places.rest(area, 72, false, .5f).left)
        assertEquals(0f, Places.height(area, 56, -200))
        assertEquals(10, Places.rest(Box(0, 10, 50, 40), 72, false, 1f).top)
    }

    @Test fun near() {
        val yes = Box(100, 500, 200, 556)
        assertTrue(Places.near(yes, 100, 460, 48))
        assertFalse(Places.near(yes, 100, 440, 48))
        assertTrue(Places.near(yes, 240, 604, 48))
        assertFalse(Places.near(yes, 249, 520, 48))
    }
}
