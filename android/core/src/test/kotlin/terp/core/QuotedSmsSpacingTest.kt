package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class QuotedSmsSpacingTest {
    @Test fun `spaces and punctuation outside a draft leave its contents intact`() = runBlocking {
        val body = "Meet  at  SIX!"
        val step = Step("do" to "message", "to" to "+12025550111", "text" to body)
        for (goal in listOf(
            "Draft  a text  message to  +1 202-555-0111  saying  “$body”",
            "Compose an SMS to +12025550111 saying: \"$body\"",
            "Draft a message to +12025550111 saying, “$body”,  leave it unsent."
        )) {
            val phone = ReflexFormsTest.form()
            assertEquals(goal, Move.Do(listOf(step)), Reflexes.read(goal, phone, phone.apps()))
            val holds = mutableListOf<Event.Hold>()
            val result = Pilot(phone, phone, { null }, { null }, { holds.add(it); false }).run(goal)
            assertFalse(result.usedModel)
            assertEquals(Status.DECLINED, result.status)
            assertEquals(Gate.risk(step, phone, spoken = goal), holds.single().question)
            assertTrue(phone.did.isEmpty() && phone.served.isEmpty())
        }
    }

    @Test fun `a draft still requires exactly one recipient and one quoted body`() {
        for (tail in listOf(
            "or 2025550112 saying: “Hi”", "saying: Hi", "saying, “Hi\"",
            "saying: “Hi” and “Bye”", "saying: “Hi” then send", "saying: “A\nB”"
        )) assertNull(tail, Reflexes.read("Draft  a text to 2025550111 $tail", null, emptyList()))
    }
}
