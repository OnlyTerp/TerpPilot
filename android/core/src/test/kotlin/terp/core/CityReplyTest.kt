package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class CityReplyTest {
    @Test fun cityCompletesThePendingQuestionOffline() = runBlocking {
        val phone = FakePhone()
        val pilot = Pilot(phone, phone, { null }, { null }, { error("No approval expected") })
        for (question in listOf("What time is it in Australia?", "What date is it in Australia?")) {
            assertEquals(Status.ASK, pilot.run(question).status)
            val answer = pilot.run("Sydney")
            assertEquals(Status.ANSWER, answer.status)
            assertTrue(answer.say.contains("Sydney"))
            assertFalse(answer.usedModel)
        }
        assertEquals(0, phone.reads)
        assertTrue(phone.did.isEmpty())
    }
}
