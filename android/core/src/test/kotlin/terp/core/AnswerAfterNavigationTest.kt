package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class AnswerAfterNavigationTest {
    private class Prepared(vararg val replies: String) : Brain {
        override val name = "Prepared"
        override val room = 9000
        val asked = mutableListOf<String>()
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return replies.getOrElse(asked.lastIndex) { "" }.also(onText)
        }
    }

    private fun pilot(
        phone: FakePhone,
        plan: Brain,
        thought: Brain? = null,
        approve: suspend (Event.Hold) -> Boolean = { true },
        emit: (Event) -> Unit = {},
    ) = Pilot(phone, phone, { plan }, { thought }, approve, emit)

    @Test fun openEmailRowThenAnswerQuestionSucceeds() = runBlocking {
        val phone = FakePhone(
            listOf(Row(1, Kind.ROW, "Alex - Dinner plans")),
            app = "Mail",
            pack = "example.mail",
        ).apply {
            onPress = {
                title = "Dinner plans"
                rows = listOf(Row(2, Kind.TEXT, "Dinner is at 7 pm at the bistro."))
            }
        }
        val brain = Prepared(
            """{"do":"click","id":1}{"do":"look"}""",
            """{"do":"answer","say":"Dinner is at 7 pm."}""",
        )
        val events = mutableListOf<Event>()

        val result = pilot(phone, brain, emit = { events += it })
            .run("Open Alex's email and tell me what time dinner is")

        assertEquals(Status.ANSWER, result.status)
        assertEquals("Dinner is at 7 pm.", result.say)
        assertEquals(listOf("press Alex - Dinner plans"), phone.did)
        assertTrue(events.none { it is Event.Repair })
    }

    @Test fun openArticleThenThinkStreamsExplanation() = runBlocking {
        val phone = FakePhone(
            listOf(Row(1, Kind.LINK, "How batteries age")),
            app = "Browser",
            pack = "example.browser",
        ).apply {
            onPress = {
                title = "How batteries age"
                rows = listOf(Row(2, Kind.TEXT, "Heat accelerates battery wear over time."))
            }
        }
        val planner = Prepared(
            """{"do":"click","id":1}{"do":"look"}""",
            """{"do":"think","needs":"screen"}""",
        )
        val thinker = Prepared("Heat wears down batteries faster over time.")
        val events = mutableListOf<Event>()

        val result = pilot(phone, planner, thought = thinker, emit = { events += it })
            .run("Open the article and explain it")

        assertEquals(Status.ANSWER, result.status)
        assertEquals("Heat wears down batteries faster over time.", result.say)
        assertEquals(1, thinker.asked.size)
        assertTrue("Heat accelerates battery wear over time." in thinker.asked.single())
        assertEquals(listOf("press How batteries age"), phone.did)
        assertTrue(events.none { it is Event.Repair })
    }

    @Test fun approvedConsequentialPressStillRequiresDoneProof() = runBlocking {
        val phone = FakePhone(
            listOf(
                Row(1, Kind.TEXT, "To: Mia"),
                Row(2, Kind.FIELD, "Message", "See you at 7"),
                Row(3, Kind.BUTTON, "Send", box = Box(0, 1150, 1080, 1400)),
            ),
            app = "Messages",
            pack = "example.messages",
            title = "Mia",
        ).apply {
            onPress = { r -> if (r.id == 3) rows = rows + Row(4, Kind.TEXT, "Sent") }
        }
        val brain = Prepared(
            """{"do":"click","id":3}{"do":"look"}""",
            """{"do":"answer","say":"It was sent."}""",
            """{"do":"fail","say":"Could not confirm."}""",
        )
        val holds = mutableListOf<Event.Hold>()
        val events = mutableListOf<Event>()

        val result = pilot(phone, brain, approve = { holds += it; true }, emit = { events += it })
            .run("Send it and tell me if it worked")

        assertEquals(1, holds.size)
        assertEquals(listOf("press Send"), phone.did)
        assertEquals(Status.FAIL, result.status)
        assertEquals(1, events.count { it is Event.Repair })
        assertTrue(Line.Key.CHECK_WITH_DONE.english in brain.asked.last())
    }

    @Test fun noOpPressOnQuestionGoalStillRequiresDoneProof() = runBlocking {
        val phone = FakePhone(
            listOf(Row(1, Kind.ROW, "Alex - Dinner plans")),
            app = "Mail",
            pack = "example.mail",
        ).apply {
            onPress = {}
        }
        val brain = Prepared(
            """{"do":"click","id":1}{"do":"look"}""",
            """{"do":"answer","say":"Dinner is at 7 pm."}""",
            """{"do":"fail","say":"Could not open the email."}""",
        )
        val events = mutableListOf<Event>()

        val result = pilot(phone, brain, emit = { events += it })
            .run("Open Alex's email and tell me what time dinner is")

        assertEquals(Status.FAIL, result.status)
        assertEquals(1, events.count { it is Event.Repair })
        assertTrue(Line.Key.CHECK_WITH_DONE.english in brain.asked.last())
        assertEquals(listOf("press Alex - Dinner plans"), phone.did)
    }

    @Test fun commandGoalAfterClickStillRequiresDoneProof() = runBlocking {
        val phone = FakePhone(
            listOf(Row(1, Kind.BUTTON, "Settings")),
            app = "Notes",
            pack = "example.notes",
        ).apply {
            onPress = {
                title = "Settings"
                rows = listOf(Row(2, Kind.TEXT, "Preferences"))
            }
        }
        val brain = Prepared(
            """{"do":"click","id":1}{"do":"look"}""",
            """{"do":"answer","say":"Opened Settings."}""",
            """{"do":"fail","say":"Stopped."}""",
        )
        val events = mutableListOf<Event>()

        val result = pilot(phone, brain, emit = { events += it })
            .run("Open the preferences panel")

        assertEquals(Status.FAIL, result.status)
        assertEquals(1, events.count { it is Event.Repair })
        assertTrue(Line.Key.CHECK_WITH_DONE.english in brain.asked.last())
        assertEquals(listOf("press Settings"), phone.did)
    }
}
