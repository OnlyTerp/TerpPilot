package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class ScrollContentComplaintTest {
    private class Planner(vararg val replies: String) : Brain {
        override val name = "Prepared"
        override val room = 9000
        val asked = mutableListOf<String>()
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return replies.getOrElse(asked.lastIndex) { replies.last() }.also(onText)
        }
        override fun fresh() {}
    }

    @Test fun scrollingInboxPastFailedDeliveryEmailCompletesWithZeroRepairs() = runBlocking {
        val snooze = Row(3, Kind.BUTTON, "Snooze")
        val phone = object : FakePhone(
            rows = listOf(Row(1, Kind.TEXT, "Weekly digest"), Row(2, Kind.TEXT, "Team lunch")),
            app = "Mail",
            pack = "example.mail",
        ) {
            override fun scroll(way: Way, row: Row?) {
                super.scroll(way, row)
                rows = listOf(
                    Row(1, Kind.TEXT, "Delivery failed"),
                    Row(2, Kind.TEXT, "Card expired"),
                    snooze,
                )
            }
        }.apply {
            onPress = { r ->
                if (r.id == snooze.id) {
                    rows = listOf(
                        Row(1, Kind.TEXT, "Delivery failed"),
                        Row(2, Kind.TEXT, "Card expired"),
                        Row(4, Kind.TEXT, "Snoozed"),
                    )
                }
            }
        }
        val events = mutableListOf<Event>()
        val planner = Planner(
            """{"do":"scroll","way":"down"}{"do":"look"}""",
            """{"do":"click","id":3}{"do":"done","expect":[{"shows":"Snoozed"}],"say":"Snoozed."}""",
        )
        val result = Pilot(phone, phone, { planner }, { null }, { false }, { events += it })
            .run("Scroll the inbox and snooze the email")
        assertEquals(Status.DONE, result.status)
        assertEquals("Snoozed.", result.say)
        assertEquals(listOf("scroll down", "press Snooze"), phone.did)
        assertEquals(2, planner.asked.size)
        assertTrue(events.none { it is Event.Repair })
        assertTrue(events.none { it is Event.Hold })
    }

    @Test fun repeatedScrollsPastErrorSubjectsDoNotHitRepairLimit() = runBlocking {
        val pages = listOf(
            listOf(Row(1, Kind.TEXT, "Error: sync paused")),
            listOf(Row(1, Kind.TEXT, "Required action on invoice")),
            listOf(Row(1, Kind.TEXT, "Invalid coupon notice")),
            listOf(Row(1, Kind.TEXT, "Unavailable item"), Row(2, Kind.TEXT, "Receipt 42")),
        )
        var scrollCount = 0
        val phone = object : FakePhone(
            rows = listOf(Row(1, Kind.TEXT, "Inbox top")),
            app = "Mail",
            pack = "example.mail",
        ) {
            override fun scroll(way: Way, row: Row?) {
                super.scroll(way, row)
                if (scrollCount < pages.size) rows = pages[scrollCount++]
            }
        }
        val events = mutableListOf<Event>()
        val scroll = """{"do":"scroll","way":"down"}{"do":"look"}"""
        val planner = Planner(
            scroll,
            scroll,
            scroll,
            scroll,
            """{"do":"done","expect":[{"shows":"Receipt 42"}],"say":"Found Receipt 42."}""",
        )
        val result = Pilot(phone, phone, { planner }, { null }, { false }, { events += it })
            .run("Scroll down to Receipt 42")
        assertEquals(Status.DONE, result.status)
        assertEquals("Found Receipt 42.", result.say)
        assertEquals(List(4) { "scroll down" }, phone.did)
        assertEquals(5, planner.asked.size)
        assertTrue(events.none { it is Event.Repair })
    }

    @Test fun modalDialogOpeningDuringScrollIsStillCaught() = runBlocking {
        val snooze = Row(2, Kind.BUTTON, "Snooze")
        val phone = object : FakePhone(
            rows = listOf(Row(1, Kind.TEXT, "Inbox top"), snooze),
            app = "Mail",
            pack = "example.mail",
        ) {
            override fun scroll(way: Way, row: Row?) {
                super.scroll(way, row)
                dialog = listOf("Session expired")
            }
        }
        val events = mutableListOf<Event>()
        val planner = Planner(
            """{"do":"scroll","way":"down"}{"do":"click","id":2}{"do":"done","expect":[{"shows":"Snoozed"}],"say":"Snoozed."}""",
            """{"do":"fail","say":"Session expired."}""",
        )
        val result = Pilot(phone, phone, { planner }, { null }, { false }, { events += it })
            .run("Scroll the inbox and snooze the email")
        assertEquals(Status.FAIL, result.status)
        assertEquals("Session expired.", result.say)
        assertEquals(listOf("scroll down"), phone.did)
        assertEquals(2, planner.asked.size)
        assertEquals(1, events.count { it is Event.Repair })
        assertTrue(Line(Line.Key.SCREEN_SAYS_CHECK, "Session expired").toString().json in planner.asked[1])
    }

    @Test fun pressCausingInlineErrorRowStillTriggersComplaint() = runBlocking {
        val save = Row(2, Kind.BUTTON, "Save")
        val phone = FakePhone(
            rows = listOf(Row(1, Kind.FIELD, "Title"), save),
            app = "Notes",
            pack = "example.notes",
        ).apply {
            onPress = { r ->
                if (r.id == save.id) rows = rows + Row(3, Kind.TEXT, "Required field")
            }
        }
        val events = mutableListOf<Event>()
        val planner = Planner(
            """{"do":"click","id":2}{"do":"done","expect":[{"shows":"Saved"}],"say":"Saved."}""",
            """{"do":"fail","say":"Title is required."}""",
        )
        val result = Pilot(phone, phone, { planner }, { null }, { false }, { events += it })
            .run("Save this draft")
        assertEquals(Status.FAIL, result.status)
        assertEquals("Title is required.", result.say)
        assertEquals(listOf("press Save"), phone.did)
        assertEquals(2, planner.asked.size)
        assertEquals(1, events.count { it is Event.Repair })
        assertTrue(Line(Line.Key.SCREEN_SAYS_CHECK, "Required field").toString().json in planner.asked[1])
    }
}
