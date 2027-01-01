package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

/** When nothing readable proves a result, a planner that sees may judge one new picture. It never gets to act on it. */
class VisualUnprovenVerifyTest {
    private val field = Row(1, Kind.FIELD, "Note", code = "note")
    private val next = Row(2, Kind.BUTTON, "Next")
    private val goal = "Fill this in"
    private val type = """{"do":"type","text":"hy4.1 flash vs glimmer 30b"}"""
    private val done = """{"do":"done","say":"Typed hy4.1 flash vs glimmer 30b."}"""
    private val unchecked = "I could not check what was written. Please check the screen.\nTried, not confirmed: Typed text"
    private val events = mutableListOf<Event>()
    private lateinit var pilot: Pilot

    private class Planner(vararg val replies: String, override val sees: Boolean = true) : Brain {
        override val name = "Prepared"
        override val room = 9000
        val asked = mutableListOf<String>()
        val pictures = mutableListOf<ByteArray?>()
        /** Runs while the picture is being judged. */
        var judging: () -> Unit = {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            pictures += picture
            if (picture != null) judging()
            return replies.getOrElse(asked.lastIndex) { "" }.also(onText)
        }
        override fun fresh() {}
    }

    /** The app takes the words, but what can be read of its field never says so. */
    private fun phone(after: FakePhone.() -> Unit = {}) = object : FakePhone(listOf(field, next)) {
        override fun type(text: String) {
            did += "type"
            after()
            throw Unsure(Line(Line.Key.CHECK_WHAT_WRITTEN))
        }
    }.apply {
        focus = 1
        photo = byteArrayOf(4, 1)
    }

    private fun run(phone: FakePhone, planner: Planner): Outcome = runBlocking {
        events.clear()
        pilot = Pilot(phone, phone, { planner }, { null }, { true }, { events += it })
        pilot.run(goal)
    }

    private fun case(name: String, change: FakePhone.() -> Unit) = name to change

    private fun unproven(name: String, phone: FakePhone, planner: Planner, pictures: Int, asked: Int) {
        val result = run(phone, planner)
        assertEquals(name, Status.UNPROVEN to unchecked, result.status to result.say)
        assertEquals(name, listOf("Tried, not confirmed: Typed text"), result.steps)
        assertEquals(name, listOf("type"), phone.did)
        assertTrue(name, phone.served.isEmpty())
        assertEquals(name, pictures, phone.pictures)
        assertEquals(name, asked, planner.asked.size)
    }

    @Test fun unsureAfterTypeVerifiedDoneByVisionScreenshot() {
        // Here the field is read back until the pilot gives up, and it stays empty.
        val phone = object : FakePhone(listOf(field, next)) {
            override fun type(text: String) { did += "type" }
        }.apply { focus = 1; photo = byteArrayOf(4, 1) }
        val planner = Planner(type, done)
        val result = run(phone, planner)
        assertEquals(Status.DONE to "Typed hy4.1 flash vs glimmer 30b.", result.status to result.say)
        assertEquals(listOf("Typed text"), result.steps)
        assertFalse(result.undo)
        assertEquals(listOf("type"), phone.did)
        assertEquals(1, phone.pictures)
        assertEquals(2, planner.asked.size)
        assertNull(planner.pictures[0])
        assertArrayEquals(byteArrayOf(4, 1), planner.pictures[1])
        assertTrue(goal.json in planner.asked[1])
        assertTrue("do not repeat \"Typed text\"" in planner.asked[1])
        assertFalse(events.any { it is Event.Repair })
    }

    @Test fun aDoneWithoutWordsTellsTheStepItself() {
        val result = run(phone(), Planner(type, """{"do":"done"}"""))
        assertEquals(Status.DONE to "Typed text", result.status to result.say)
    }

    @Test fun failedDoneProofVerifiedDoneByVisionScreenshot() {
        val phone = FakePhone(listOf(field, next)).apply { photo = byteArrayOf(4, 1) }
        val end = """{"do":"done","expect":[{"shows":"Second page"}],"say":"Next page."}"""
        // The planner still gets its two repairs first.
        val planner = Planner("""{"do":"click","id":2}$end""", end, end, """{"do":"done","say":"The second page is open."}""")
        val result = run(phone, planner)
        assertEquals(Status.DONE to "The second page is open.", result.status to result.say)
        assertEquals(listOf("press Next"), phone.did)
        assertEquals(1, phone.pictures)
        assertEquals(4, planner.asked.size)
        assertTrue(planner.pictures.take(3).all { it == null })
        assertArrayEquals(byteArrayOf(4, 1), planner.pictures[3])
        assertTrue("""[{"shows":"Second page"}]""" in planner.asked[3])
    }

    @Test fun aFailedDoneThatThePictureDoesNotSettleStaysUnproven() {
        val phone = FakePhone(listOf(field, next)).apply { photo = byteArrayOf(4, 1) }
        val end = """{"do":"done","expect":[{"shows":"Second page"}],"say":"Next page."}"""
        val planner = Planner("""{"do":"click","id":2}$end""", end, end, """{"do":"ask","say":"Is it open?"}""")
        val result = run(phone, planner)
        assertEquals(Status.UNPROVEN to Line.Key.UNCERTAIN.english, result.status to result.say)
        assertEquals(listOf("press Next"), phone.did)
        assertEquals(4, planner.asked.size)
    }

    @Test fun visionSeesExpectedResultMissingReturnsFail() {
        val phone = phone()
        val planner = Planner(type, """{"do":"fail","say":"The search box is still empty."}""")
        val result = run(phone, planner)
        assertEquals(Status.FAIL to "The search box is still empty.", result.status to result.say)
        assertEquals(listOf("Tried, not confirmed: Typed text"), result.steps)
        assertEquals(listOf("type"), phone.did)
        assertEquals(2, planner.asked.size)
    }

    @Test fun visionAttemptingActionStepIsRejectedAndFallsBackToUnproven() {
        for (reply in listOf(
            """{"do":"type","text":"retry"}""", """{"do":"click","id":2}""", """{"do":"open","app":"Notes","say":"Opened."}""",
            """{"do":"timer","minutes":5}""", """{"do":"click","id":2}$done""", """$done{"do":"click","id":2}""", "[$done,{\"do\":\"click\",\"id\":2}]",
            """{"steps":[$done,{"do":"click","id":2}]}""", done + done, """{"do":"see"}""", """{"do":"ask","say":"Is it there?"}""",
            """{"do":"answer","say":"It is there."}""", "It is there.", "", """{"do":"done","say":"Typed""",
        )) unproven(reply, phone(), Planner(type, reply), pictures = 1, asked = 2)
    }

    @Test fun aPlannerThatCannotReplyLeavesTheResultUnproven() {
        for (error in listOf(Down("No connection"), Trouble("Not now"), IllegalStateException("Broken")))
            unproven("$error", phone(), Planner(type, done).apply { judging = { throw error } }, pictures = 1, asked = 2)
    }

    @Test fun stopWhileThePictureIsJudgedStillStops() {
        for (stop in listOf<() -> Unit>({ pilot.halt() }, { throw Halt() })) {
            val phone = phone()
            val result = run(phone, Planner(type, done).apply { judging = stop })
            assertEquals(Status.STOPPED, result.status)
            assertEquals(listOf("type"), phone.did)
        }
    }

    @Test fun textOnlyPlannerOrNullPictureSkipsVisionAndReturnsUnproven() {
        unproven("text only", phone(), Planner(type, done, sees = false), pictures = 0, asked = 1)
        unproven("no picture", phone().apply { photo = null }, Planner(type, done), pictures = 1, asked = 1)
    }

    @Test fun secretMaskedPartialOrComplaintScreenSkipsVisionScreenshot() {
        for ((name, change) in listOf(
            case("password") { rows += Row(3, Kind.FIELD, "Password", secret = true) },
            case("code") { rows += Row(3, Kind.TEXT, "Verification code 123456") },
            case("partial") { partial = true },
            case("sign-in address") { url = "https://mia:example@example.org/" },
            case("private") { closed = "Private." },
            case("locked") { locked = true },
            case("dialog") { dialog = listOf("Something went wrong") },
            case("complaint") { rows += Row(3, Kind.TEXT, "Error: could not save") },
        )) unproven(name, phone(change), Planner(type, done), pictures = 0, asked = 1)
    }

    @Test fun whatAppearsWhileThePictureIsJudgedStillCounts() {
        for ((name, change) in listOf(
            case("dialog") { dialog = listOf("Something went wrong") },
            case("password") { rows += Row(3, Kind.FIELD, "Password", secret = true) },
            case("locked") { locked = true },
        )) {
            val phone = phone()
            unproven(name, phone, Planner(type, done).apply { judging = { phone.change() } }, pictures = 1, asked = 2)
        }
    }

    @Test fun noPictureIsTakenForAServiceThatCannotBeSeen() {
        val phone = phone().apply { onServe = { throw Unsure("I could not check the timer.") } }
        val planner = Planner("""{"do":"timer","minutes":10}""", done)
        assertEquals(Status.UNPROVEN, run(phone, planner).status)
        assertEquals(1, phone.served.size)
        assertEquals(0, phone.pictures)
        assertEquals(1, planner.asked.size)
    }
}
