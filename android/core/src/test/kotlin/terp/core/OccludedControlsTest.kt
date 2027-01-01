package terp.core

import org.junit.Assert.*
import org.junit.Test

class OccludedControlsTest {
    private fun listed(vararg rows: Row, app: String = "Demo", title: String = "Orders"): Describe.Listing {
        val phone = FakePhone(rows.toList(), app, "example.demo").apply { this.title = title }
        return Describe.list(Seen.read(phone, phone.width, phone.height), "", 10_000)
    }

    @Test fun `button behind later popup is marked occluded and popup is not`() {
        val rows = listOf(
            Row(1, Kind.BUTTON, "Save", box = Box(0, 100, 1000, 200)),
            Row(2, Kind.POPUP, "Confirm", box = Box(0, 0, 1000, 1000)),
        )
        assertEquals(setOf(1), Describe.occludedIds(rows))
        val text = listed(*rows.toTypedArray()).text
        val lines = text.lines()
        assertTrue(text, lines.any { it == "[1] button \"Save\" (occluded)" })
        assertTrue(text, lines.any { it == "[2] popup \"Confirm\"" })
    }

    @Test fun `later menu covering button center marks button occluded`() {
        val rows = listOf(
            Row(1, Kind.BUTTON, "Archive", box = Box(0, 100, 1000, 200)),
            Row(2, Kind.MENU, "More options", box = Box(300, 50, 700, 300)),
        )
        assertEquals(setOf(1), Describe.occludedIds(rows))
        val text = listed(*rows.toTypedArray()).text
        assertTrue(text, "[1] button \"Archive\" (occluded)" in text)
        assertFalse(text, "[2] menu \"More options\" (occluded)" in text)
    }

    @Test fun `parent row containing smaller child button is not falsely occluded`() {
        val rows = listOf(
            Row(1, Kind.ROW, "Order 104", box = Box(0, 0, 1000, 300)),
            Row(2, Kind.BUTTON, "Details", box = Box(800, 50, 950, 150)),
            Row(3, Kind.BUTTON, "Track", box = Box(400, 100, 600, 200)),
        )
        assertEquals(emptySet<Int>(), Describe.occludedIds(rows))
        val text = listed(*rows.toTypedArray()).text
        assertFalse(text, "(occluded)" in text)
    }

    @Test fun `disjoint sibling buttons have no occluded markers`() {
        val rows = listOf(
            Row(1, Kind.BUTTON, "Cancel", box = Box(0, 100, 450, 200)),
            Row(2, Kind.BUTTON, "Confirm", box = Box(550, 100, 1000, 200)),
        )
        assertEquals(emptySet<Int>(), Describe.occludedIds(rows))
        val text = listed(*rows.toTypedArray()).text
        assertFalse(text, "(occluded)" in text)
    }

    @Test fun `rows with Box NONE never occlude`() {
        val rows = listOf(
            Row(1, Kind.BUTTON, "Save", box = Box(0, 100, 1000, 200)),
            Row(2, Kind.POPUP, "Overlay", box = Box.NONE),
            Row(3, Kind.BUTTON, "Next", box = Box.NONE),
            Row(4, Kind.MENU, "Menu", box = Box.NONE),
        )
        assertEquals(emptySet<Int>(), Describe.occludedIds(rows))
        val text = listed(*rows.toTypedArray()).text
        assertFalse(text, "(occluded)" in text)
    }

    @Test fun `occluded Delete button stays listed and Describe changes diffs cleanly when occluded toggles`() {
        val filler = (10..25).map { i -> Row(i, Kind.TEXT, "Summary line number $i", box = Box(0, 400 + i * 30, 1000, 425 + i * 30)) }
        val deleteBtn = Row(1, Kind.BUTTON, "Delete", box = Box(0, 100, 1000, 200))
        val coveringPopup = Row(2, Kind.POPUP, "Banner", box = Box(0, 0, 1000, 300))
        val movedPopup = coveringPopup.copy(box = Box(0, 0, 1000, 80))

        val occluded = listed(deleteBtn, *filler.toTypedArray(), coveringPopup)
        assertTrue(occluded.text, "[1] button \"Delete\" (occluded)" in occluded.text)
        assertTrue(1 in occluded.ids)

        val clear = listed(deleteBtn, *filler.toTypedArray(), movedPopup)
        assertTrue(clear.text, "[1] button \"Delete\"" in clear.text)
        assertFalse(clear.text, "(occluded)" in clear.text)

        val diffToClear = Describe.changes(occluded.text, clear.text)
        assertEquals("Same screen, except for these controls\n[1] button \"Delete\"", diffToClear)

        val diffToOccluded = Describe.changes(clear.text, occluded.text)
        assertEquals("Same screen, except for these controls\n[1] button \"Delete\" (occluded)", diffToOccluded)

        val extended = listed(deleteBtn, *filler.toTypedArray(), coveringPopup, Row(30, Kind.BUTTON, "Help", box = Box(0, 1400, 200, 1500)))
        assertEquals("Same screen, with these controls added at the end\n[30] button \"Help\"", Describe.changes(occluded.text, extended.text))
    }
}
