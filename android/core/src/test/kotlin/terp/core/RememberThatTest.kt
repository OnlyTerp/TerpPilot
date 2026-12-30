package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class RememberThatTest {
    private val phone = FakePhone()
    private val pilot = Pilot(phone, phone, { null }, { null }, { false })

    @Test fun explicitFactsStayLocalAndLiteral() = runBlocking {
        val notes = Notes(MemoryStore())
        phone.onServe = { notes.add(it.string("note")!!); "Kept" }
        for (request in listOf("Please remember that my patio speaker is called Den.",
                "Remember that I read and open letters")) {
            val result = pilot.run(request)
            assertEquals(result.say, Status.DONE, result.status)
            assertFalse(result.usedModel)
        }
        assertEquals(listOf("my patio speaker is called Den", "I read and open letters"), notes.all)
        assertEquals(listOf("remember", "remember"), phone.served.map { it.act })
        assertTrue(phone.did.isEmpty())
    }

    @Test fun noSaveWithoutTheScreenForReview() = runBlocking {
        phone.front = null
        assertEquals(Status.FAIL, pilot.run("Remember that I like tea").status)
        assertTrue(phone.served.isEmpty())
    }

    @Test fun noPersistenceWhenTheUserRulesItOut() = runBlocking {
        for (tail in listOf("don't ever save this", "do not permanently store it", "never record it")) {
            val result = pilot.run("Remember that I park on level 3 but $tail")
            assertEquals(Status.FAIL, result.status)
            assertFalse(result.usedModel)
            assertTrue(phone.served.isEmpty())
        }
        assertNull(MemoryRequests.read("Remember that I like tea, then open Maps"))
    }

    @Test fun onlyAnExplicitFactQualifies() {
        for (request in listOf("Remember that", "Remember that it", "Remember that I like tea?",
                "Remember that when I say hello, open Maps", "Remember that as a routine called Home",
                "Remember that my password is hello", "Remember that I like tea but don't save it",
                "Don't remember that I like tea", "I mean Den, remember this")) {
            assertNull(request, MemoryRequests.read(request))
        }
    }
}
