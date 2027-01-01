package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class SamePageChainedStepsTest {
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

    @Test fun clickFieldThenTypeInOneTurnSucceeds() = runBlocking {
        val field = Row(1, Kind.FIELD, "Message", "Hello", box = Box(40, 1200, 1000, 1320))
        val phone = FakePhone(listOf(field)).apply {
            onPress = { r ->
                if (r.id == field.id) {
                    focus = r.id
                    selection = ""
                    replace(r.copy(box = Box(40, 700, 1000, 820)))
                }
            }
        }
        val events = mutableListOf<Event>()
        val planner = Planner(
            """{"do":"click","id":1}{"do":"type","text":" world"}""" +
                """{"do":"done","expect":[{"id":1,"value":"Hello world"}],"say":"Typed."}""",
        )
        val result = Pilot(phone, phone, { planner }, { null }, { false }, { events += it })
            .run("Finish writing the message")
        assertEquals(Status.DONE, result.status)
        assertEquals("Typed.", result.say)
        assertEquals(listOf("press Message", "type"), phone.did)
        assertEquals("Hello world", phone.row(1)?.value)
        assertEquals(1, planner.asked.size)
        assertTrue(events.none { it is Event.Repair })
    }

    @Test fun explicitCloseKeyboardThenClickShiftedButtonInOneTurnSucceeds() = runBlocking {
        val next = Row(2, Kind.BUTTON, "Next", box = Box(40, 1200, 1000, 1320))
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Review"), next)).apply {
            keyboardOpen = true
            focus = null
            onKey = {
                if (it == PhoneKey.CLOSE_KEYBOARD) {
                    keyboardOpen = false
                    replace(next.copy(box = Box(40, 1600, 1000, 1720)))
                }
            }
            onPress = {
                if (it.id == next.id) rows = rows + Row(3, Kind.TEXT, "Continued")
            }
        }
        val events = mutableListOf<Event>()
        val planner = Planner(
            """{"do":"key","keys":"close keyboard"}{"do":"click","id":2}""" +
                """{"do":"done","expect":[{"shows":"Continued"}],"say":"Continued."}""",
        )
        val result = Pilot(phone, phone, { planner }, { null }, { false }, { events += it })
            .run("Move to the next screen")
        assertEquals(Status.DONE, result.status)
        assertEquals("Continued.", result.say)
        assertEquals(listOf("key close keyboard", "press Next"), phone.did)
        assertEquals(1, planner.asked.size)
        assertTrue(events.none { it is Event.Repair })
    }

    @Test fun labelChangeAfterCloseKeyboardStillRejectsTrailingClick() = runBlocking {
        val next = Row(2, Kind.BUTTON, "Next", box = Box(40, 1200, 1000, 1320))
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Review"), next)).apply {
            keyboardOpen = true
            focus = null
            onKey = {
                if (it == PhoneKey.CLOSE_KEYBOARD) {
                    keyboardOpen = false
                    replace(next.copy(label = "Delete", box = Box(40, 1600, 1000, 1720)))
                }
            }
        }
        val events = mutableListOf<Event>()
        val planner = Planner(
            """{"do":"key","keys":"close keyboard"}{"do":"click","id":2}""" +
                """{"do":"done","expect":[{"shows":"Continued"}],"say":"Continued."}""",
            """{"do":"fail","say":"The button changed."}""",
        )
        val result = Pilot(phone, phone, { planner }, { null }, { false }, { events += it })
            .run("Move to the next screen")
        assertEquals(Status.FAIL, result.status)
        assertEquals(listOf("key close keyboard"), phone.did)
        assertEquals(2, planner.asked.size)
        assertEquals(1, events.count { it is Event.Repair })
        assertTrue(Line.Key.SCREEN_CHANGED_LOOK.english in planner.asked[1])
    }

    @Test fun newlyUncoveredControlAfterCloseKeyboardStillRequiresLook() = runBlocking {
        val next = Row(2, Kind.BUTTON, "Next", box = Box(40, 1200, 1000, 1320))
        val details = Row(3, Kind.BUTTON, "Details", box = Box(40, 1600, 1000, 1720))
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Review"), next)).apply {
            keyboardOpen = true
            focus = null
            onKey = {
                if (it == PhoneKey.CLOSE_KEYBOARD) {
                    keyboardOpen = false
                    rows = listOf(
                        Row(1, Kind.TEXT, "Review"),
                        next.copy(box = Box(40, 1400, 1000, 1520)),
                        details,
                    )
                }
            }
            onPress = {
                if (it.id == details.id) rows = rows + Row(4, Kind.TEXT, "Details open")
            }
        }
        val events = mutableListOf<Event>()
        val planner = Planner(
            """{"do":"key","keys":"close keyboard"}{"do":"click","id":3}""" +
                """{"do":"done","expect":[{"shows":"Details open"}],"say":"Opened details."}""",
            """{"do":"click","id":3}{"do":"done","expect":[{"shows":"Details open"}],"say":"Opened details."}""",
        )
        val result = Pilot(phone, phone, { planner }, { null }, { false }, { events += it })
            .run("Inspect the item details")
        assertEquals(Status.DONE, result.status)
        assertEquals("Opened details.", result.say)
        assertEquals(listOf("key close keyboard", "press Details"), phone.did)
        assertEquals(2, planner.asked.size)
        assertEquals(1, events.count { it is Event.Repair })
        assertTrue(Line.Key.CONTROL_NOT_LISTED.english in planner.asked[1])
    }
}
