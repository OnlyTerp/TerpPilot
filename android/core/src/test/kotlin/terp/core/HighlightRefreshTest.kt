package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class HighlightRefreshTest {
    private class ScriptedBrain(vararg turns: String) : Brain {
        private val queue = ArrayDeque(turns.toList())
        val asked = mutableListOf<String>()
        override val name = "Scripted"
        override val room = 9000
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return (queue.removeFirstOrNull() ?: """{"do":"fail","say":"No reply left."}""").also(onText)
        }
    }

    @Test fun unmovedWebTabWhoseIdShiftsDuringHighlightStillClicksOnceWithZeroRepairs() = runBlocking {
        val threadA = Row(1, Kind.ROW, "Thread A", box = Box(20, 100, 1060, 260), web = true)
        val threadB = Row(2, Kind.ROW, "Thread B", box = Box(20, 280, 1060, 440), web = true)
        val prTab = Row(3, Kind.TAB, "Pull Requests", box = Box(280, 2100, 520, 2260), web = true)
        val phone = FakePhone(listOf(threadA, threadB, prTab), "T3 Code", "com.t3code.nightly").apply {
            isBrowser = true
            url = "https://t3.example/threads"
            height = 2400
        }
        val pressedIds = mutableListOf<Int>()
        phone.onPress = { r ->
            pressedIds += r.id
            rows = listOf(Row(20, Kind.TEXT, "Linked pull requests"))
        }
        var shifted = false
        val events = mutableListOf<Event>()
        val brain = ScriptedBrain(
            """{"do":"click","id":3}{"do":"look"}""",
            """{"do":"done","expect":[{"shows":"Linked pull requests"}],"say":"Opened pull requests."}"""
        )
        val result = Pilot(phone, phone, { brain }, { null }, { true }, { event ->
            events += event
            if (event is Event.Touch && !shifted) {
                shifted = true
                // Two live threads appear above the bottom bar, shifting sequential accessibility IDs.
                phone.rows = listOf(
                    Row(1, Kind.ROW, "New Thread 1", box = Box(20, 100, 1060, 260), web = true),
                    Row(2, Kind.ROW, "New Thread 2", box = Box(20, 280, 1060, 440), web = true),
                    threadA.copy(id = 3, box = Box(20, 460, 1060, 620)),
                    threadB.copy(id = 4, box = Box(20, 640, 1060, 800)),
                    prTab.copy(id = 5)
                )
            }
        }).run("Open Pull Requests")

        assertEquals(Status.DONE, result.status)
        assertEquals(listOf(5), pressedIds)
        assertTrue("Expected zero repairs, got ${events.filterIsInstance<Event.Repair>()}", events.none { it is Event.Repair })
    }

    @Test fun movedWebControlReleasesHighlightAndReplansInsteadOfFatalAbort() = runBlocking {
        val tab = Row(2, Kind.TAB, "Pull Requests", box = Box(280, 2100, 520, 2260), web = true)
        val phone = FakePhone(listOf(Row(1, Kind.ROW, "Thread A", box = Box(20, 100, 1060, 260), web = true), tab), "T3 Code", "com.t3code.nightly").apply {
            isBrowser = true
            url = "https://t3.example/threads"
            height = 2400
        }
        val pressedIds = mutableListOf<Int>()
        phone.onPress = { r ->
            pressedIds += r.id
            rows = listOf(Row(9, Kind.TEXT, "Linked pull requests"))
        }
        var shifted = false
        val events = mutableListOf<Event>()
        val brain = ScriptedBrain(
            """{"do":"click","id":2}{"do":"look"}""",
            """{"do":"click","id":7}{"do":"look"}""",
            """{"do":"done","expect":[{"shows":"Linked pull requests"}],"say":"Opened pull requests."}"""
        )
        val result = Pilot(phone, phone, { brain }, { null }, { true }, { event ->
            events += event
            if (event is Event.Touch && !shifted) {
                shifted = true
                phone.rows = listOf(tab.copy(id = 7, box = Box(280, 2000, 520, 2160)))
            }
        }).run("Open Pull Requests")

        assertEquals(Status.DONE, result.status)
        assertEquals(listOf(7), pressedIds)
        assertTrue(events.contains(Event.Released))
        assertEquals(1, events.count { it is Event.Repair })
    }

    @Test fun approvedChangeAndSecretRowDuringHighlightStillAbortWithoutRetry() = runBlocking {
        // Approved action (agreed != null): screen change stays terminal Blocked.
        val sendPhone = FakePhone(
            listOf(
                Row(1, Kind.TEXT, "To: Priya", box = Box(40, 100, 880, 180)),
                Row(2, Kind.FIELD, "Message", "Hello", box = Box(40, 900, 880, 1000)),
                Row(3, Kind.BUTTON, "Send", box = Box(900, 900, 1060, 1000))
            ),
            "Chats",
            "example.chats"
        )
        var touched = false
        val sendBrain = ScriptedBrain("""{"do":"click","id":3}""", """{"do":"click","id":3}""")
        val sendEvents = mutableListOf<Event>()
        val sendRes = Pilot(sendPhone, sendPhone, { sendBrain }, { null }, { true }, { event ->
            sendEvents += event
            if (event is Event.Touch && !event.amber && !touched) {
                touched = true
                sendPhone.replace(Row(1, Kind.TEXT, "To: Mia", box = Box(40, 100, 880, 180)))
            }
        }).run("Send the message")
        assertNotEquals(Status.DONE, sendRes.status)
        assertTrue(sendPhone.did.isEmpty())
        assertEquals(1, sendBrain.asked.size)
        assertTrue(sendEvents.none { it is Event.Repair })

        // Password/secret row appearing during highlight stays terminal Blocked.
        val secretPhone = FakePhone(listOf(Row(1, Kind.TAB, "Profile", box = Box(100, 2000, 300, 2150))), "Shop", "example.shop")
        var secretTouched = false
        val secretBrain = ScriptedBrain("""{"do":"click","id":1}""", """{"do":"click","id":1}""")
        val secretRes = Pilot(secretPhone, secretPhone, { secretBrain }, { null }, { true }, { event ->
            if (event is Event.Touch && !secretTouched) {
                secretTouched = true
                secretPhone.rows = secretPhone.rows + Row(9, Kind.FIELD, "Password", secret = true)
            }
        }).run("Open Profile")
        assertNotEquals(Status.DONE, secretRes.status)
        assertTrue(secretPhone.did.isEmpty())
        assertEquals(1, secretBrain.asked.size)
    }

    @Test fun continuouslyChangingScreenStopsAfterTwoRepairs() = runBlocking {
        var tick = 10
        val tab = Row(1, Kind.TAB, "Pull Requests", box = Box(280, 2100, 520, 2260), web = true)
        val phone = FakePhone(listOf(tab), "T3 Code", "com.t3code.nightly").apply {
            isBrowser = true
            url = "https://t3.example/threads"
        }
        val events = mutableListOf<Event>()
        val brain = ScriptedBrain(
            """{"do":"click","id":1}{"do":"look"}""",
            """{"do":"click","id":11}{"do":"look"}""",
            """{"do":"click","id":12}{"do":"look"}""",
            """{"do":"click","id":13}{"do":"look"}"""
        )
        val result = Pilot(phone, phone, { brain }, { null }, { true }, { event ->
            events += event
            if (event is Event.Touch) {
                tick++
                phone.rows = listOf(tab.copy(id = tick, box = Box(280, 2100 - (tick - 10) * 50, 520, 2260 - (tick - 10) * 50)))
            }
        }).run("Open Pull Requests")
        assertEquals(Status.UNPROVEN, result.status)
        assertTrue(phone.did.isEmpty())
        assertEquals(2, events.count { it is Event.Repair })
    }
}
