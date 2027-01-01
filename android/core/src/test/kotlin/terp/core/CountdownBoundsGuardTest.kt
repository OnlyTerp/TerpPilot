package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class CountdownBoundsGuardTest {
    private class ScriptedBrain(vararg val replies: String) : Brain {
        override val name = "Scripted"
        override val room = 9000
        val asked = mutableListOf<String>()
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return replies.getOrElse(asked.lastIndex) { """{"do":"fail","say":"No reply left."}""" }.also(onText)
        }
    }

    @Test fun untickedButtonMovingVerticallyOrHorizontallyFailsCountdownSame() {
        val delete = Row(2, Kind.BUTTON, "Delete", box = Box(40, 200, 320, 300))
        val row = Row(3, Kind.ROW, "Send payment", box = Box(40, 320, 1000, 420))
        assertTrue(Countdown.same(delete, delete, 1000))
        assertFalse(Countdown.same(delete, delete.copy(box = Box(40, 600, 320, 700)), 1000))
        assertFalse(Countdown.same(delete, delete.copy(box = Box(50, 200, 330, 300)), 1000))
        assertFalse(Countdown.same(delete, delete.copy(box = Box.NONE), 1000))
        assertFalse(Countdown.same(row, row.copy(box = Box(40, 520, 1000, 620)), 1000))
        assertFalse(Countdown.same(row, row.copy(box = Box(80, 320, 1040, 420)), 1000))
    }

    @Test fun approvedDeleteButtonShiftingDuringApprovalDropsYes() = runBlocking {
        val delete = Row(2, Kind.BUTTON, "Delete", box = Box(40, 200, 320, 300))
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Delete this note?"), delete), "Notes", "example.notes").apply {
            dialog = listOf("Delete this note?")
        }
        val brain = ScriptedBrain(
            """{"do":"click","id":2}{"do":"done","expect":[{"gone":"Delete"}]}""",
            """{"do":"fail","say":"Should not retry."}"""
        )
        val events = mutableListOf<Event>()
        val result = Pilot(phone, phone, { brain }, { null }, {
            phone.replace(delete.copy(box = Box(40, 700, 320, 800)))
            true
        }, { events += it }).run("Delete this note")

        assertEquals(Status.FAIL, result.status)
        assertEquals(Line.Key.SCREEN_CHANGED_DROPPED_YES.english, result.say)
        assertTrue(phone.did.isEmpty())
        assertEquals(1, brain.asked.size)
        assertTrue(events.none { it is Event.Repair })
    }

    @Test fun unapprovedButtonMovingSameIdDuringHighlightTriggersRepair() = runBlocking {
        val tab = Row(1, Kind.TAB, "Pull Requests", box = Box(280, 2100, 520, 2260))
        val phone = FakePhone(listOf(tab), "Tracker", "example.tracker").apply {
            height = 2400
            onPress = { rows = listOf(Row(9, Kind.TEXT, "Linked pull requests")) }
        }
        var shifted = false
        val events = mutableListOf<Event>()
        val brain = ScriptedBrain(
            """{"do":"click","id":1}{"do":"look"}""",
            """{"do":"click","id":1}{"do":"look"}""",
            """{"do":"done","expect":[{"shows":"Linked pull requests"}],"say":"Opened pull requests."}"""
        )
        val result = Pilot(phone, phone, { brain }, { null }, { true }, { event ->
            events += event
            if (event is Event.Touch && !shifted) {
                shifted = true
                // Same id, shifted 200 px up during highlight.
                phone.replace(tab.copy(box = Box(280, 1900, 520, 2060)))
            }
        }).run("Open Pull Requests")

        assertEquals(Status.DONE, result.status)
        assertEquals(listOf("press Pull Requests"), phone.did)
        assertEquals(1, events.count { it is Event.Repair })
        assertTrue(events.contains(Event.Released))
    }

    @Test fun tickingTimerRowOrProgressBarWithChangedBoxStillMatches() {
        val timer = Row(4, Kind.ROW, "Timer, 4:57")
        assertTrue(Countdown.same(timer, timer.copy(label = "Timer, 4:55", box = Box(0, 0, 9, 9)), 1000))

        val ten = Row(1, Kind.TEXT, "10:00", box = Box(100, 200, 420, 260))
        assertTrue(Countdown.same(ten, ten.copy(label = "9:59", box = Box(100, 200, 412, 260)), 1500))
        assertTrue(Countdown.same(ten, ten.copy(label = "9:59", box = Box(106, 200, 414, 260)), 1500))

        val bar = Row(1, Kind.PROGRESS, "", "98.0", box = Box(40, 400, 1040, 420))
        assertTrue(Countdown.same(bar, bar.copy(value = "97.0", box = Box(40, 400, 1020, 420)), 1000))
        assertTrue(Countdown.same(bar, bar.copy(value = "97.0", box = Box(40, 440, 1020, 460)), 1000))
        // Unticked progress bar whose bounds change still fails.
        assertFalse(Countdown.same(bar, bar.copy(box = Box(40, 800, 1040, 820)), 1000))
    }

    @Test fun tickingProgressBarStillMatchesGoesOnWhileMovedButtonDrops() {
        val bar = Row(1, Kind.PROGRESS, "", "98.0", box = Box(40, 400, 1040, 420))
        val pageA = Seen(
            key = 1, pack = "example.clock", app = "Clock", title = "Timer", url = "",
            rows = listOf(bar, Row(2, Kind.BUTTON, "Pause", box = Box(40, 600, 300, 700))),
            focus = null, selection = null, dialog = null, partial = false, width = 1080, height = 2400
        )
        val pageTicked = pageA.copy(rows = listOf(bar.copy(value = "97.0"), pageA.rows[1]))
        val pageResizedBar = pageA.copy(rows = listOf(bar.copy(value = "97.0", box = Box(40, 420, 1020, 440)), pageA.rows[1]))
        val pageMovedButton = pageA.copy(rows = listOf(bar.copy(value = "97.0"), pageA.rows[1].copy(box = Box(40, 900, 300, 1000))))

        assertTrue(Countdown.goesOn(pageA, pageTicked, 1000))
        assertTrue(Countdown.goesOn(pageA, pageResizedBar, 1000))
        assertFalse(Countdown.goesOn(pageA, pageMovedButton, 1000))
    }

    @Test fun nonTimerChangeOrInvalidTimerJumpStillFails() {
        for ((old, new) in listOf(
            "Basket, 2" to "Basket, 3",
            "\$4.57" to "\$4.56",
            "Bus 4:57" to "Tram 4:56",
            "Timer, 4:57" to "Timer, 3:10",
            "Timer, 4:57" to "Timer",
        )) {
            val row = Row(4, Kind.TEXT, old, box = Box(40, 200, 400, 260))
            assertFalse("$old -> $new", Countdown.same(row, row.copy(label = new), 1000))
        }
    }
}
