package terp.core

import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test

class FormCheckTest {
    private val which = "Which required fields are empty?"
    private val why = "Why is Submit disabled?"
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

    // Exercise Session's real history path with retention turned on, including failed reads.
    private fun local(goal: String, status: Status = Status.ANSWER): String = runBlocking {
        val store = MemoryStore()
        val history = History(store).apply { days = 7 }
        val calls = mutableListOf<String>()
        val pilot = Pilot(phone, phone, { calls += "planner"; null }, { calls += "thinker"; null },
            { calls += "approval"; false }, { if (it != Event.Unmark) calls += it.toString() })
        val result = withTimeout(5000) {
            val session = Session(this, null, null, history, Settings(store)) { _, _ -> pilot }
            try {
                session.say(goal)
                session.view.first { it.mode == View.Mode.DONE }.outcome!!
            } finally { session.stop() }
        }
        assertEquals(status, result.status)
        assertTrue(result.localOnly && !result.usedModel && !result.speakHere)
        assertEquals("", result.aloud)
        assertEquals("", pilot.englishSay)
        assertTrue(result.steps.isEmpty() && !result.undo)
        assertFalse("Private" in result.toString())
        assertTrue(calls.toString(), calls.isEmpty())
        assertTrue(phone.did.isEmpty() && phone.served.isEmpty())
        assertEquals(0, phone.pictures)
        assertEquals(7, history.days)
        assertEquals(emptyList<History.Entry>(), history.read())
        result.say
    }

    @Test fun `both questions name only marked missing items in page order`() {
        val items = listOf("Email (empty)", "Accept terms (unchecked)", "Message (empty)")
        assertEquals(items, local(which).lines().drop(1))
        val explanation = local(why)
        assertTrue("may be keeping Submit disabled" in explanation)
        assertEquals(items, explanation.lines().drop(1))
        assertEquals(form, phone.rows)
        assertEquals(2, phone.reads)
    }

    @Test fun `labels cannot repeat values codes or hints`() {
        phone.rows = listOf(
            Row(1, Kind.FIELD, "Confirm Private entry *"),
            Row(2, Kind.FIELD, "Verification code 482913 (required)"),
            Row(3, Kind.FIELD, "Copy 482913 *"),
            Row(4, Kind.FIELD, "", hint = "Private hint (required)"),
            Row(5, Kind.FIELD, "Long ".repeat(20) + "*"),
        ) + form
        val answer = local(which)
        assertTrue("Email (empty)" in answer)
        assertFalse("482913" in answer || "Long" in answer)
    }

    @Test fun `a partial page or several forms cannot identify the missing items`() {
        phone.partial = true
        assertEquals(Line.Key.GATE_PARTIAL_WINDOW.english, local(why))
        phone.partial = false
        phone.rows = form + Row(30, Kind.FIELD, "Address *") + submit.copy(id = 31)
        assertEquals("I can't tell which form to check.", local(which))
        phone.rows = phone.rows.dropLast(1)
        assertEquals("I can't tell which form to check.", local(why))
    }

    @Test fun `no explanation is invented for enabled Submit or an unmarked form`() {
        phone.replace(submit.copy(enabled = true))
        assertEquals("I can't see a disabled Submit button.", local(why))
        phone.rows = listOf(Row(1, Kind.FIELD, "Email"), Row(2, Kind.FIELD, "Town *", hint = "Optional"), submit)
        assertEquals("I can't tell why Submit is disabled.", local(why))
    }

    @Test fun `a lock or privacy change discards the answer even during the read`() {
        phone.locked = true
        assertEquals(Line.Key.UNLOCK_FIRST.english, local(why, Status.FAIL))
        assertEquals(0, phone.reads)
        phone.locked = false
        phone.onRead = { locked = true }
        assertEquals(Line.Key.UNLOCK_FIRST.english, local(which, Status.FAIL))
        phone.locked = false
        phone.onRead = { closed = "Private screen" }
        assertEquals(Line.Key.CANNOT_READ_SCREEN.english, local(why, Status.FAIL))
        phone.closed = null
        phone.onRead = { throw Trouble(Line(Line.Key.HEARD_WORDS, rows[2].value)) }
        assertEquals(Line.Key.CANNOT_READ_SCREEN.english, local(why, Status.FAIL))
        phone.onRead = { error("Private failure") }
        assertEquals(Line.Key.CANNOT_READ_SCREEN.english, local(which, Status.FAIL))
    }

    @Test fun `a longer request stays with the ordinary planner`() = runBlocking {
        var plans = 0
        val pilot = Pilot(phone, phone, { plans++; null }, { null }, { false })
        val result = pilot.run("Which required fields are empty and then press Submit")
        assertEquals(1, plans)
        assertEquals(Line.Key.CHOOSE_BRAIN.english, result.say)
        assertFalse(result.localOnly)
        assertTrue(phone.did.isEmpty() && phone.served.isEmpty())
    }
}
