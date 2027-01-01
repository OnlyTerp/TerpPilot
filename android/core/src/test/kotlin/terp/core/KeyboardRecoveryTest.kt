package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class KeyboardRecoveryTest {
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

    @Test fun secondSetOnLowerFieldClosesKeyboardAndSucceeds() = runBlocking {
        val title = Row(1, Kind.FIELD, "Title", box = Box(40, 200, 1000, 320))
        val notes = Row(2, Kind.FIELD, "Notes", box = Box(40, 1200, 1000, 1320))
        val phone = object : FakePhone(listOf(title, notes)) {
            override fun set(row: Row, value: String, add: Boolean) {
                super.set(row, value, add)
                if (row.id == title.id) {
                    keyboardOpen = true
                    rows = rows.filterNot { it.id == notes.id }
                }
            }
        }.apply {
            onKey = {
                if (it == PhoneKey.CLOSE_KEYBOARD) {
                    keyboardOpen = false
                    if (row(notes.id) == null) rows = rows + notes.copy(box = Box(40, 1280, 1000, 1400))
                }
            }
        }
        val events = mutableListOf<Event>()
        val planner = Planner(
            """{"do":"set","id":1,"value":"Trip"}{"do":"set","id":2,"value":"Pack passport"}""" +
                """{"do":"done","expect":[{"id":1,"value":"Trip"},{"id":2,"value":"Pack passport"}],"say":"Filled both."}""",
        )
        val result = Pilot(phone, phone, { planner }, { null }, { false }, { events += it })
            .run("Fill in the title and notes")
        assertEquals(Status.DONE, result.status)
        assertEquals("Filled both.", result.say)
        assertEquals(listOf("set Title", "key close keyboard", "set Notes"), phone.did)
        assertEquals("Trip", phone.row(1)?.value)
        assertEquals("Pack passport", phone.row(2)?.value)
        assertTrue(events.none { it is Event.Repair })
    }

    @Test fun keyboardOpenWithoutFocusTriggersCloseKeyboardBeforeClick() = runBlocking {
        val next = Row(2, Kind.BUTTON, "Next", box = Box(40, 1400, 1000, 1520))
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Review details"), next)).apply {
            keyboardOpen = true
            focus = null
            onKey = {
                if (it == PhoneKey.CLOSE_KEYBOARD) {
                    keyboardOpen = false
                    replace(next.copy(box = Box(40, 1600, 1000, 1720)))
                }
            }
            onPress = {
                if (it.id == next.id) rows = rows + Row(3, Kind.TEXT, "Done review")
            }
        }
        val events = mutableListOf<Event>()
        val planner = Planner(
            """{"do":"click","id":2}{"do":"done","expect":[{"shows":"Done review"}],"say":"Continued."}""",
        )
        val result = Pilot(phone, phone, { planner }, { null }, { false }, { events += it })
            .run("Go to the next step")
        assertEquals(Status.DONE, result.status)
        assertEquals(listOf("key close keyboard", "press Next"), phone.did)
        assertFalse(phone.keyboardOpen)
        assertTrue(events.none { it is Event.Repair })
    }

    @Test fun delayedImeDismissalSettlesBeforeLookup() = runBlocking {
        val next = Row(2, Kind.BUTTON, "Next", box = Box(40, 1400, 1000, 1520))
        var closing = false
        var closeReads = 0
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Step one"), next)).apply {
            keyboardOpen = true
            focus = null
            onKey = {
                if (it == PhoneKey.CLOSE_KEYBOARD) {
                    closing = true
                    rows = rows.filterNot { r -> r.id == next.id }
                }
            }
            onRead = {
                if (closing && ++closeReads >= 3) {
                    keyboardOpen = false
                    if (row(next.id) == null) rows = rows + next.copy(box = Box(40, 1620, 1000, 1740))
                }
            }
            onPress = {
                if (it.id == next.id) rows = rows + Row(3, Kind.TEXT, "Step two")
            }
        }
        val events = mutableListOf<Event>()
        val planner = Planner(
            """{"do":"click","id":2}{"do":"done","expect":[{"shows":"Step two"}],"say":"Moved on."}""",
        )
        val result = Pilot(phone, phone, { planner }, { null }, { false }, { events += it })
            .run("Go to the next step")
        assertEquals(Status.DONE, result.status)
        assertEquals(listOf("key close keyboard", "press Next"), phone.did)
        assertFalse(phone.keyboardOpen)
        assertTrue(closeReads >= 3)
        assertTrue(events.none { it is Event.Repair })
    }

    @Test fun idShiftAfterClosingKeyboardRemapsUniqueControl() = runBlocking {
        val next = Row(2, Kind.BUTTON, "Next", box = Box(40, 1400, 1000, 1520))
        var pressedId: Int? = null
        val phone = FakePhone(listOf(Row(1, Kind.FIELD, "Query", box = Box(40, 200, 1000, 320)), next)).apply {
            focus = 1
            keyboardOpen = true
            onKey = {
                if (it == PhoneKey.CLOSE_KEYBOARD) {
                    keyboardOpen = false
                    rows = listOf(
                        Row(1, Kind.FIELD, "Query", box = Box(40, 200, 1000, 320)),
                        Row(2, Kind.TEXT, "Recent searches", box = Box(40, 400, 1000, 480)),
                        next.copy(id = 5, box = Box(40, 1620, 1000, 1740)),
                    )
                }
            }
            onPress = {
                pressedId = it.id
                if (it.id == 5) rows = rows + Row(6, Kind.TEXT, "Results ready")
            }
        }
        val events = mutableListOf<Event>()
        val planner = Planner(
            """{"do":"click","id":2}{"do":"done","expect":[{"shows":"Results ready"}],"say":"Opened results."}""",
        )
        val result = Pilot(phone, phone, { planner }, { null }, { false }, { events += it })
            .run("Continue to results")
        assertEquals(Status.DONE, result.status)
        assertEquals(5, pressedId)
        assertEquals(listOf("key close keyboard", "press Next"), phone.did)
        assertTrue(events.none { it is Event.Repair })

        // Re-binding the step id ensures approval checks still see the remapped risky control.
        val send = Row(2, Kind.BUTTON, "Send", box = Box(40, 1400, 1000, 1520))
        val riskyPhone = FakePhone(
            listOf(
                Row(1, Kind.FIELD, "Message", "Hello", box = Box(40, 200, 1000, 320)),
                Row(3, Kind.TEXT, "To: Mia", box = Box(40, 100, 1000, 180)),
                send,
            ),
        ).apply {
            focus = 1
            keyboardOpen = true
            onKey = {
                if (it == PhoneKey.CLOSE_KEYBOARD) {
                    keyboardOpen = false
                    rows = listOf(
                        Row(1, Kind.FIELD, "Message", "Hello", box = Box(40, 200, 1000, 320)),
                        Row(2, Kind.TEXT, "Recent searches", box = Box(40, 400, 1000, 480)),
                        Row(3, Kind.TEXT, "To: Mia", box = Box(40, 100, 1000, 180)),
                        send.copy(id = 5, box = Box(40, 1620, 1000, 1740)),
                    )
                }
            }
        }
        val riskyEvents = mutableListOf<Event>()
        val riskyPlanner = Planner(
            """{"do":"click","id":2}{"do":"done","expect":[{"shows":"Sent"}],"say":"Sent."}""",
        )
        val riskyResult = Pilot(riskyPhone, riskyPhone, { riskyPlanner }, { null }, { false }, { riskyEvents += it })
            .run("Send the greeting to Mia")
        assertEquals(Status.DECLINED, riskyResult.status)
        assertEquals(listOf("key close keyboard"), riskyPhone.did)
        assertEquals(Event.Hold.Action.SEND, riskyEvents.filterIsInstance<Event.Hold>().single().action)
    }

    @Test fun ambiguousControlAfterKeyboardCloseStillFailsSafe() = runBlocking {
        val first = Row(2, Kind.BUTTON, "Next", box = Box(40, 1200, 500, 1320))
        val second = Row(3, Kind.BUTTON, "Next", box = Box(40, 1400, 500, 1520))

        val duplicateBefore = FakePhone(listOf(Row(1, Kind.FIELD, "Query", box = Box(40, 200, 1000, 320)), first, second)).apply {
            focus = 1
            keyboardOpen = true
            onKey = {
                if (it == PhoneKey.CLOSE_KEYBOARD) {
                    keyboardOpen = false
                    rows = listOf(
                        Row(1, Kind.FIELD, "Query", box = Box(40, 200, 1000, 320)),
                        first.copy(id = 5, box = Box(40, 1300, 500, 1420)),
                        second.copy(id = 6, box = Box(40, 1500, 500, 1620)),
                    )
                }
            }
        }
        val eventsA = mutableListOf<Event>()
        val plannerA = Planner(
            """{"do":"click","id":2}{"do":"done","expect":[{"shows":"Done"}],"say":"Done."}""",
            """{"do":"fail","say":"Screen changed."}""",
        )
        val resultA = Pilot(duplicateBefore, duplicateBefore, { plannerA }, { null }, { false }, { eventsA += it })
            .run("Go to the next step")
        assertEquals(Status.FAIL, resultA.status)
        assertEquals(listOf("key close keyboard"), duplicateBefore.did)
        assertEquals(1, eventsA.count { it is Event.Repair })
        assertEquals(2, plannerA.asked.size)

        val duplicateRevealed = FakePhone(listOf(Row(1, Kind.FIELD, "Query", box = Box(40, 200, 1000, 320)), first)).apply {
            focus = 1
            keyboardOpen = true
            onKey = {
                if (it == PhoneKey.CLOSE_KEYBOARD) {
                    keyboardOpen = false
                    rows = listOf(
                        Row(1, Kind.FIELD, "Query", box = Box(40, 200, 1000, 320)),
                        first.copy(id = 5, box = Box(40, 1300, 500, 1420)),
                        first.copy(id = 6, box = Box(40, 1500, 500, 1620)),
                    )
                }
            }
        }
        val eventsB = mutableListOf<Event>()
        val plannerB = Planner(
            """{"do":"click","id":2}{"do":"done","expect":[{"shows":"Done"}],"say":"Done."}""",
            """{"do":"fail","say":"Screen changed."}""",
        )
        val resultB = Pilot(duplicateRevealed, duplicateRevealed, { plannerB }, { null }, { false }, { eventsB += it })
            .run("Go to the next step")
        assertEquals(Status.FAIL, resultB.status)
        assertEquals(listOf("key close keyboard"), duplicateRevealed.did)
        assertEquals(1, eventsB.count { it is Event.Repair })
        assertEquals(2, plannerB.asked.size)
    }
}
