package terp.core

import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.View.Mode

class MailCardTest {
    private val subject = "Example, Reset your password, 9:10"

    private fun inbox(label: String = subject, action: String = "Delete") = FakePhone(
        listOf(Row(1, Kind.BUTTON, action), Row(2, Kind.ROW, label, selected = true)),
        "Mail", "com.google.android.gm"
    )

    private fun hold(phone: FakePhone) = runBlocking {
        val holds = mutableListOf<Event.Hold>()
        Pilot(phone, phone, { null }, { null }, { holds += it; false }).run("press ${phone.row(1)!!.label}")
        holds.single()
    }

    private fun session(phone: FakePhone) = runBlocking {
        val store = MemoryStore()
        val settings = Settings(store).apply { all = all.copy(speaks = false, language = "en") }
        withTimeout(6000) {
            val session = Session(this, null, null, History(store), settings) { ask, emit ->
                Pilot(phone, phone, { null }, { null }, ask, emit)
            }
            try {
                session.say("press ${phone.row(1)!!.label}")
                session.view.first { it.mode == Mode.ASKING || it.mode == Mode.DONE }
            } finally {
                session.stop()
                assertTrue(phone.did.isEmpty())
            }
        }
    }

    @Test fun `delete and report show the sender and time without the secret subject`() {
        for (action in listOf("Delete", "Report phishing")) {
            val phone = inbox(action = action)
            if (action == "Report phishing") {
                phone.title = subject
                phone.dialog = listOf(subject)
            }
            val hold = hold(phone)
            val asked = hold.asked!!
            assertEquals(listOf("Example, 9:10"), asked.things)
            assertTrue("Example, 9:10" in hold.question)
            assertTrue("Example, 9:10" in hold.canonical)
            assertFalse((asked.texts + hold.question + hold.canonical).any(::containsSecret))
        }
    }

    @Test fun `the session asks before deleting the selected mail`() {
        val view = session(inbox())
        assertEquals(Mode.ASKING, view.mode)
        assertEquals(Event.Hold.Action.DELETE, view.action)
        assertTrue(view.asked!!.yes)
        assertTrue("Example, 9:10" in view.question!!)
    }

    @Test fun `a different sender changes the approval`() {
        val first = hold(inbox()).asked!!
        val other = hold(inbox("Other, Reset your password, 9:10")).asked!!
        assertEquals(listOf("Other, 9:10"), other.things)
        assertNotEquals(first, other)
    }

    @Test fun `a secret alone leaves what would be deleted unknown even in a named inbox`() {
        val hold = hold(inbox("Reset your password").apply { title = "Inbox" })
        val asked = hold.asked!!
        assertTrue(asked.things.isEmpty())
        assertTrue(Asked.Part.WHAT in asked.unknown)
        assertFalse(asked.yes)
        assertFalse((asked.texts + hold.question + hold.canonical).any(::containsSecret))
    }

    @Test fun `a password in the message body still halts the session`() {
        val phone = inbox("Example, Meeting notes, 9:10", "Send")
        phone.rows += Row(3, Kind.AREA, "Compose email", "My password is private")
        val view = session(phone)
        assertEquals(Mode.DONE, view.mode)
        assertEquals(Status.FAIL, view.outcome!!.status)
        assertEquals(Line.Key.REFUSE_SIGN_IN.english, view.outcome!!.english)
        assertNull(view.question)
    }

    @Test fun `an ordinary selected mail keeps its exact label`() {
        val label = "Example,  Meeting notes,9:10"
        val hold = hold(inbox(label))
        assertEquals(listOf(label), hold.asked!!.things)
        assertTrue(label in hold.question)
    }
}
