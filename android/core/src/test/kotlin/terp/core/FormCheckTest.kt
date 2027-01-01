package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.*
import org.junit.Test

class FormCheckTest {
    private val submit = Row(6, Kind.BUTTON, "Submit", enabled = false)
    private val form = listOf(
        Row(20, Kind.FIELD, "Email *", hint = "Private example"),
        Row(11, Kind.FIELD, "Nickname (optional)"),
        Row(9, Kind.FIELD, "Full name (required)", value = "Private entry"),
        Row(14, Kind.CHECKBOX, "Accept terms (required)", selected = false),
        Row(7, Kind.AREA, "Message", value = "  ", hint = "Required"),
        Row(19, Kind.FIELD, "Town *", enabled = false),
        Row(15, Kind.CHECKBOX, "Privacy policy *", selected = true),
        Row(16, Kind.CHECKBOX, "I agree to updates", selected = false),
        Row(17, Kind.CHECKBOX, "Newsletter *", selected = false),
        Row(18, Kind.CHECKBOX, "Consent *", selected = null),
        Row(10, Kind.FIELD, "Private password *", secret = true),
        submit,
    )
    private val phone = FakePhone(form)

    private class Scripted(vararg val replies: String, val onTurn: (Int) -> Unit = {}) : Brain {
        override val name = "Scripted"
        override val room = 9000
        val asked = mutableListOf<String>()
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            onTurn(asked.size)
            return replies.getOrElse(asked.lastIndex) { replies.last() }.also(onText)
        }
        override fun fresh() {}
    }

    private fun runGoal(
        goal: String,
        brain: Brain,
        holds: MutableList<Event.Hold> = mutableListOf(),
    ): Outcome = runBlocking {
        Pilot(phone, phone, { brain }, { null }, { holds += it; false }, {
            if (it is Event.Hold) holds += it
        }).run(goal)
    }

    private fun formReport(prompt: String): String {
        val raw = prompt.lineSequence().first { it.startsWith("Form check ") }.removePrefix("Form check ")
        return Json.parseToJsonElement(raw).jsonPrimitive.content
    }

    @Test fun `any wording in English or German reaches check form without touching the screen`() {
        val cases = listOf(
            "What's still missing here?" to listOf("Email (empty)", "Accept terms (unchecked)", "Message (empty)"),
            "Why is Submit disabled?" to listOf("Email (empty)", "Accept terms (unchecked)", "Message (empty)"),
            "Which required fields are empty?" to listOf("Email (empty)", "Accept terms (unchecked)", "Message (empty)"),
            "Was fehlt hier noch?" to listOf("Email (empty)", "Accept terms (unchecked)", "Message (empty)"),
        )
        assertTrue("""{"do":"check form"}""" in Prompts.planner)
        for ((goal, expected) in cases) {
            phone.rows = form
            phone.did.clear()
            phone.served.clear()
            phone.pictures = 0
            val holds = mutableListOf<Event.Hold>()
            val brain = Scripted(
                """{"do":"check form"}""",
                """{"do":"answer","say":"Missing fields reported."}""",
            )
            val result = runGoal(goal, brain, holds)
            assertEquals(goal, Status.ANSWER, result.status)
            assertEquals(goal, 2, brain.asked.size)
            val report = formReport(brain.asked[1])
            assertTrue(goal, "Submit is disabled." in report)
            assertEquals(goal, expected, report.lines().drop(1))
            assertFalse(goal, "Private" in report)
            assertTrue(goal, phone.did.isEmpty() && phone.served.isEmpty() && holds.isEmpty())
            assertEquals(goal, 0, phone.pictures)
            assertEquals(goal, form, phone.rows)
        }

        // German form button label is reported without matching English "submit".
        phone.rows = form.dropLast(1) + Row(6, Kind.BUTTON, "Absenden", enabled = false)
        val holds = mutableListOf<Event.Hold>()
        val german = Scripted(
            """{"do":"check form"}""",
            """{"do":"answer","say":"E-Mail, Bedingungen und Nachricht fehlen."}""",
        )
        val result = runGoal("Warum ist Absenden deaktiviert?", german, holds)
        assertEquals(Status.ANSWER, result.status)
        val report = formReport(german.asked[1])
        assertTrue(report, report.startsWith("Absenden is disabled. These required items may be keeping it disabled."))
        assertEquals(listOf("Email (empty)", "Accept terms (unchecked)", "Message (empty)"), report.lines().drop(1))
        assertTrue(phone.did.isEmpty() && holds.isEmpty())
    }

    @Test fun `pure questions allow check form in Asks rule`() {
        val brain = Scripted(
            """{"do":"check form"}""",
            """{"do":"answer","say":"Three items are missing."}""",
        )
        val result = runGoal("What's still missing here?", brain)
        assertEquals(Status.ANSWER, result.status)
        assertTrue("This goal only asks." in brain.asked[0])
        assertTrue("check form" in brain.asked[0])
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `labels and button text cannot repeat values codes hints or secrets`() {
        phone.rows = listOf(
            Row(1, Kind.FIELD, "Confirm Private entry *"),
            Row(2, Kind.FIELD, "Verification code 482913 (required)"),
            Row(3, Kind.FIELD, "Copy 482913 *"),
            Row(4, Kind.FIELD, "", hint = "Private hint (required)"),
            Row(5, Kind.FIELD, "Long ".repeat(20) + "*"),
        ) + form.dropLast(1) + Row(6, Kind.BUTTON, "Confirm Private entry", enabled = false)
        val brain = Scripted("""{"do":"check form"}""", """{"do":"answer","say":"Some items are hidden."}""")
        assertEquals(Status.ANSWER, runGoal("What is missing?", brain).status)
        val report = formReport(brain.asked[1])
        assertTrue(report, report.startsWith("The form button is disabled."))
        assertTrue(report, "Email (empty)" in report)
        assertTrue(report, "I couldn't safely show every label." in report)
        assertFalse(report, "Private" in report || "482913" in report || "Long" in report)
    }

    @Test fun `partial page dialog hidden rows or ambiguous forms stay honest`() {
        fun reportFor(setup: () -> Unit): String {
            phone.partial = false
            phone.dialog = null
            phone.rows = form
            setup()
            val brain = Scripted("""{"do":"check form"}""", """{"do":"answer","say":"Done."}""")
            assertEquals(Status.ANSWER, runGoal("What's missing here?", brain).status)
            return formReport(brain.asked[1])
        }
        assertEquals(Line.Key.GATE_PARTIAL_WINDOW.english, reportFor { phone.partial = true })
        assertEquals("I can't tell which form to check.", reportFor { phone.dialog = listOf("Choose") })
        assertEquals("I can't tell which form to check.", reportFor {
            phone.rows = form + Row(30, Kind.FIELD, "Address *") + submit.copy(id = 31)
        })
        assertEquals("I can't tell which form to check.", reportFor {
            phone.rows = form + Row(30, Kind.FIELD, "Address *")
        })
    }

    @Test fun `enabled button and unmarked disabled button never invent a cause`() {
        phone.rows = form.dropLast(1) + submit.copy(enabled = true)
        val enabled = Scripted("""{"do":"check form"}""", """{"do":"answer","say":"Enabled."}""")
        assertEquals(Status.ANSWER, runGoal("What's missing?", enabled).status)
        assertTrue(formReport(enabled.asked[1]).startsWith("Submit is enabled. These required items are incomplete."))

        phone.rows = listOf(Row(1, Kind.FIELD, "Email"), Row(2, Kind.FIELD, "Town *", hint = "Optional"), submit)
        val unmarked = Scripted("""{"do":"check form"}""", """{"do":"answer","say":"Unknown."}""")
        assertEquals(Status.ANSWER, runGoal("Why is Submit disabled?", unmarked).status)
        assertEquals(
            "Submit is disabled. I can't tell why it is disabled; no empty fields or unchecked boxes are marked as required.",
            formReport(unmarked.asked[1]),
        )
    }

    @Test fun `lock or privacy block during check form aborts before a second planner turn`() {
        phone.locked = true
        val lockedBefore = Scripted("""{"do":"check form"}""")
        val resBefore = runGoal("What's missing?", lockedBefore)
        assertEquals(Status.FAIL, resBefore.status)
        assertEquals(Line.Key.UNLOCK_FIRST.english, resBefore.say)
        assertTrue(lockedBefore.asked.isEmpty())

        phone.locked = false
        var armLock = false
        phone.onRead = { if (armLock) locked = true }
        val lockedDuring = Scripted("""{"do":"check form"}""") { if (it == 1) armLock = true }
        val resDuring = runGoal("What's missing?", lockedDuring)
        assertEquals(Status.FAIL, resDuring.status)
        assertEquals(Line.Key.UNLOCK_FIRST.english, resDuring.say)
        assertEquals(1, lockedDuring.asked.size)

        phone.locked = false
        phone.closed = null
        var armClosed = false
        phone.onRead = { if (armClosed) closed = "Private screen" }
        val closedDuring = Scripted("""{"do":"check form"}""") { if (it == 1) armClosed = true }
        val resClosed = runGoal("What's missing?", closedDuring)
        assertEquals(Status.FAIL, resClosed.status)
        assertEquals("Private screen", resClosed.say)
        assertEquals(1, closedDuring.asked.size)
        phone.closed = null
        phone.onRead = {}
    }

    @Test fun `sensitive read error during check form is sanitized`() {
        var armTrouble = false
        phone.onRead = {
            if (armTrouble) {
                armTrouble = false
                throw Trouble(Line(Line.Key.HEARD_WORDS, rows[2].value))
            }
        }
        val troubleBrain = Scripted("""{"do":"check form"}""", """{"do":"answer","say":"Could not read."}""") {
            if (it == 1) armTrouble = true
        }
        assertEquals(Status.ANSWER, runGoal("What's missing?", troubleBrain).status)
        val troubleReport = formReport(troubleBrain.asked[1])
        assertEquals(Line.Key.CANNOT_READ_SCREEN.english, troubleReport)
        assertFalse("Private entry" in troubleReport)

        var armError = false
        phone.onRead = {
            if (armError) {
                armError = false
                error("Private failure")
            }
        }
        val errBrain = Scripted("""{"do":"check form"}""", """{"do":"answer","say":"Could not read."}""") {
            if (it == 1) armError = true
        }
        assertEquals(Status.ANSWER, runGoal("What's missing?", errBrain).status)
        val errReport = formReport(errBrain.asked[1])
        assertEquals(Line.Key.CANNOT_READ_SCREEN.english, errReport)
        assertFalse("Private failure" in errReport)
        phone.onRead = {}
    }

    @Test fun `trailing step after check form is ignored and repeated check form stops`() {
        val trailing = Scripted(
            """{"do":"check form"}{"do":"click","id":6}""",
            """{"do":"answer","say":"Missing fields."}""",
        )
        assertEquals(Status.ANSWER, runGoal("What's missing?", trailing).status)
        assertTrue(phone.did.isEmpty())

        val loop = Scripted("""{"do":"check form"}""")
        val result = runGoal("What's missing here?", loop)
        assertEquals(Status.FAIL, result.status)
        assertEquals(Asks.NO_ANSWER, result.say)
        assertTrue("Expected repair bound <= 6 turns, got ${loop.asked.size}", loop.asked.size <= 6)
    }

    @Test fun `multi-step request can check form then fill a missing field`() {
        phone.rows = form
        val brain = Scripted(
            """{"do":"check form"}""",
            """{"do":"set","id":20,"value":"a@b.com"}{"do":"look"}""",
            """{"do":"done","expect":[{"id":20,"value":"a@b.com"}],"say":"Entered Email."}""",
        )
        val result = runGoal("Check what's missing and enter a@b.com in Email", brain)
        assertEquals(Status.DONE, result.status)
        assertEquals("Entered Email.", result.say)
        assertEquals("a@b.com", phone.rows.first { it.id == 20 }.value)
        assertTrue("Email (empty)" in formReport(brain.asked[1]))
    }
}
