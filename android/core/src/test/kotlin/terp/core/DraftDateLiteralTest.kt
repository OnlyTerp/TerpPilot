package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class DraftDateLiteralTest {
    private val number = "2025550111"
    private val body = "2025-02-29 is a typo"
    private val draft = "Draft a text to $number saying \"$body\". Leave it unsent."

    @Test fun `a date inside a quoted text stays literal`() {
        val goal = "Draft a text to 2025550111 saying “April 31 is a typo”"
        val step = Step("do" to "message", "to" to number, "text" to "April 31 is a typo")
        assertNull(Reflexes.clarificationLine(goal))
        assertEquals(Move.Do(listOf(step)), Reflexes.read(goal, null, emptyList()))
    }

    @Test fun `declining the draft with an impossible ISO date stops the handoff`() = runBlocking {
        val phone = FakePhone()
        val holds = mutableListOf<Event.Hold>()
        val result = Pilot(phone, phone, { null }, { null }, { holds += it; false }).run(draft)
        assertEquals(Status.DECLINED, result.status)
        assertEquals(Event.Hold.Action.DRAFT, holds.single().action)
        assertTrue(phone.served.isEmpty() && phone.did.isEmpty())
    }

    @Test fun `approving opens only the original draft without pressing send`() = runBlocking {
        val phone = FakePhone()
        val holds = mutableListOf<Event.Hold>()
        val result = Pilot(phone, phone, { null }, { null }, { holds += it; true }).run(draft)
        assertEquals(Status.DONE, result.status)
        assertEquals(Event.Hold.Action.DRAFT, holds.single().action)
        assertEquals(Step("do" to "message", "to" to number, "text" to body), phone.served.single())
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `booking dates still need clarification even in quotes`() {
        for (goal in listOf("Book a table for April 31", "Book a table for “April 31”"))
            assertEquals(goal, Line.Key.CLARIFY_BAD_DATE, Reflexes.clarificationLine(goal)?.key)
    }

    @Test fun `a booking after the closing quote prevents a draft and still checks the date`() {
        val goal = "Draft a text to $number saying “Hello” then book April 31"
        assertNull(Reflexes.read(goal, null, emptyList()))
        assertEquals(Line.Key.CLARIFY_BAD_DATE, Reflexes.clarificationLine(goal)?.key)
    }
}
