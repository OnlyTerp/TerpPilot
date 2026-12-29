package com.onlyterp.terppilot.hands

import android.view.accessibility.AccessibilityWindowInfo.*
import org.junit.Assert.*
import org.junit.Test
import terp.core.Box

/** Windows as they lie on a phone of 1440 by 3120 with a status bar, buttons at the bottom and Samsung's panels. */
class TreeWindowsTest {
    private val whole = Box(0, 0, 1440, 3120)
    private val launcher = "com.sec.android.app.launcher"
    private val system = "com.android.systemui"
    // A pane knows only its number, as a window does.
    private val names = mutableListOf<String?>()
    private fun pane(layer: Int, pack: String?, box: Box = whole, type: Int = TYPE_APPLICATION, focused: Boolean = false,
        active: Boolean = focused, inPicture: Boolean = false) =
        Pane(names.size, type, layer, box, focused, active, inPicture).also { names += pack }
    private val status = pane(40, system, Box(0, 0, 1440, 110), TYPE_SYSTEM)
    private val buttons = pane(41, system, Box(0, 2940, 1440, 3120), TYPE_SYSTEM)
    private val handle = pane(42, "com.samsung.android.app.cocktailbarservice", Box(1400, 700, 1440, 1000), TYPE_SYSTEM)
    private fun front(vararg panes: Pane) = inFront(listOf(status, buttons, handle) + panes)?.let { names[it.id] }

    @Test fun `the handle at the edge and the bars never stand for the app`() {
        assertEquals("example.notes", front(pane(1, "example.notes", focused = true)))
        assertEquals(launcher, front(pane(1, launcher, focused = true)))
    }

    @Test fun `of two apps side by side the one in use is read`() {
        val upper = pane(1, "example.notes", Box(0, 0, 1440, 1545))
        val divider = pane(3, system, Box(0, 1545, 1440, 1575), TYPE_SPLIT_SCREEN_DIVIDER)
        val lower = pane(2, "example.chat", Box(0, 1575, 1440, 3120), focused = true)
        assertEquals("example.chat", front(upper, divider, lower))
        assertEquals("example.notes", front(pane(1, "example.notes", upper.box, focused = true), divider, pane(2, "example.chat", lower.box)))
    }

    @Test fun `a pop-up window is read while it is in use and left alone while it is not`() {
        val small = Box(120, 500, 1320, 2100)
        val behind = pane(1, "example.notes")
        val popup = pane(5, "example.chat", small, focused = true)
        assertEquals("example.chat", front(behind, popup))
        val inUse = pane(1, "example.notes", focused = true)
        assertEquals("example.notes", front(inUse, pane(5, "example.chat", small)))
    }

    @Test fun `either half of the split notification panel is the phone's own window`() {
        val app = pane(1, "example.notes")
        for (box in listOf(whole, Box(0, 0, 1008, 3120), Box(432, 0, 1440, 2200))) {
            val panel = pane(30, system, box, TYPE_SYSTEM, focused = true)
            assertEquals(system, front(app, panel))
        }
        // A notification that only looks in from the top does not take the place of the app.
        assertEquals("example.notes", front(pane(1, "example.notes", focused = true), pane(30, system, Box(40, 110, 1400, 500), TYPE_SYSTEM)))
    }

    @Test fun `an open edge panel or air command is read as itself and only with the focus`() {
        for (pack in listOf("com.samsung.android.app.cocktailbarservice", "com.samsung.android.service.aircommand")) {
            val panel = Box(900, 500, 1440, 2600)
            assertEquals(pack, front(pane(1, "example.notes"), pane(30, pack, panel, TYPE_SYSTEM, focused = true)))
            assertEquals("example.notes", front(pane(1, "example.notes", focused = true), pane(30, pack, panel, TYPE_SYSTEM)))
        }
    }

    @Test fun `what cannot be read is nothing instead of the app behind it`() {
        val app = pane(1, "example.notes")
        for (type in listOf(TYPE_ACCESSIBILITY_OVERLAY, TYPE_SPLIT_SCREEN_DIVIDER, -1))
            assertNull(front(app, pane(30, "example.other", type = type, focused = true)))
        assertNull(front(app, pane(30, "example.video", Box(900, 2000, 1400, 2300), focused = true, inPicture = true)))
        assertNull(front(app))
    }

    @Test fun `only a card of ours or a moment without a focus is worth waiting for`() {
        val app = pane(1, "example.notes")
        fun why(vararg panes: Pane) = gap(listOf(status, buttons, handle) + panes) { names[it.id] == "ours" }
        assertEquals(Gap.WRITING, why(app, pane(30, "ours", type = TYPE_ACCESSIBILITY_OVERLAY, focused = true)))
        // While it closes, Android still names the card but no longer whose it is.
        assertEquals(Gap.FOCUS, why(app, pane(30, null, type = TYPE_ACCESSIBILITY_OVERLAY, focused = true)))
        assertEquals(Gap.FOCUS, why(app))
        assertEquals(Gap.STAYS, why(app, pane(30, "example.video", focused = true, inPicture = true)))
        assertEquals(Gap.STAYS, why(app, pane(30, "example.other", type = -1, focused = true)))
    }

    @Test fun `without a focus the last touched window counts and the keyboard never does`() {
        val keys = pane(20, "com.samsung.android.honeyboard", Box(0, 1950, 1440, 3120), TYPE_INPUT_METHOD, focused = true)
        assertEquals("example.chat", front(pane(1, "example.notes"), pane(2, "example.chat", active = true), keys))
    }

    private fun visible(app: Box, keys: Box, vararg more: Pane, bars: Boolean = true): Box {
        val front = pane(1, "example.chat", app, focused = true)
        return clear(front, listOf(front, pane(20, "com.samsung.android.honeyboard", keys, TYPE_INPUT_METHOD), status) + more, bars)
    }

    @Test fun `a keyboard and its toolbar cover what is behind them`() {
        assertEquals(Box(0, 0, 1440, 1950), visible(whole, Box(0, 1950, 1440, 3120)))
        assertEquals(Box(0, 0, 1440, 1950), visible(whole, Box(0, 1950, 1440, 2940), buttons))
        // In landscape the bar with the buttons stands beside it.
        val wide = Box(0, 0, 3120, 1440)
        val beside = pane(41, system, Box(2940, 0, 3120, 1440), TYPE_SYSTEM)
        assertEquals(Box(0, 0, 3120, 700), visible(wide, Box(0, 700, 2940, 1440), beside))
        assertEquals(wide, visible(wide, Box(0, 700, 2940, 1440)))
        assertEquals(wide, visible(wide, Box(0, 700, 2940, 1440), beside, bars = false))
        assertEquals(Box(0, 0, 1440, 1950), visible(whole, Box(0, 1950, 1440, 3120), bars = false))
    }

    @Test fun `a floating or one-handed keyboard hides nothing for certain`() {
        for (keys in listOf(Box(200, 1500, 1240, 2300), Box(0, 1950, 1150, 3120), Box(290, 1950, 1440, 3120), Box(0, 1500, 1440, 2300), Box.NONE))
            assertEquals(whole, visible(whole, keys, buttons))
    }

    @Test fun `half a screen or a pop-up window loses only what the keyboard reaches`() {
        val keys = Box(0, 1950, 1440, 3120)
        assertEquals(Box(0, 0, 1440, 1545), visible(Box(0, 0, 1440, 1545), keys))
        assertEquals(Box(0, 1575, 1440, 1950), visible(Box(0, 1575, 1440, 3120), keys))
        assertEquals(Box(120, 500, 1320, 1950), visible(Box(120, 500, 1320, 2100), keys))
        assertEquals(0L, visible(Box(0, 2000, 1440, 3120), keys).area)
        // The keyboard of another window behind this one covers nothing.
        val app = pane(25, "example.chat", focused = true)
        assertEquals(whole, clear(app, listOf(app, pane(20, null, keys, TYPE_INPUT_METHOD)), true))
    }
}
