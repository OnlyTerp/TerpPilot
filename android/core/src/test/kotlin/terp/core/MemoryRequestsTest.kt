package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class MemoryRequestsTest {
    private val phone = FakePhone()
    private val notes = Notes(MemoryStore())
    private val pilot = Pilot(phone, phone, { null }, { null }, { false })

    @Test fun factsAreLocalAndLiteral() = runBlocking {
        phone.onServe = { notes.add(it.string("note")!!); "Kept" }
        for (input in listOf("Remember that I park on level 3.", "Please keep in mind that I park on level 3",
                "Remember this: I park on level 3", "Remember that my patio speaker is called Den",
                "Remember that I read and open letters")) {
            val result = pilot.run(input)
            assertEquals(result.say, Status.DONE, result.status)
            assertFalse(result.usedModel)
        }
        assertEquals(listOf("I park on level 3", "my patio speaker is called Den", "I read and open letters"), notes.all)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun noSecretAndNoImplicitSaveOrReferenceToAnAssistantAnswer() = runBlocking {
        for (input in listOf("remember that my password is hello", "Don't remember that I like apples",
                "Remember that", "I mean Den, remember this", "Keep in mind that", "remember that when I say hello")) {
            pilot.run(input, listOf("assistant: My speaker is Den"))
        }
        assertTrue(phone.served.isEmpty())
    }

    @Test fun declinedRoutineAndMissingScreenKeepNothing() = runBlocking {
        val request = "Save a routine called leaving home: press next then press send"
        assertEquals(Status.DECLINED, pilot.run(request).status)
        phone.front = null
        assertEquals(Status.FAIL, pilot.run(request).status)
        assertTrue(phone.served.isEmpty())
        assertTrue(phone.did.isEmpty())
    }

    @Test fun noModelOrScreenWordsCanBecomeAnAliasAutomatically() {
        val reply = "Go back, it's actually called the Den speaker, remember this."
        fun read(prior: String?) = MemoryRequests.read(reply, prior) { emptyList() }
        assertNull(read(null))
        assertNull(read("What time is it?"))
        assertNull(read("Read my password over the patio speaker"))
        assertEquals("My patio speaker is called Den", read("Play this over the patio speaker")?.step?.string("note"))
    }

    @Test fun inferredNotesAlwaysRequireExplicitReviewEvenWhenBothTurnsContainAllWords() = runBlocking {
        val goal = "Play this over my patio speaker"
        val result = pilot.run("It is actually called the Den speaker, remember this",
            listOf("user: $goal", "assistant: Which device?"), goal)
        assertEquals(Status.DECLINED, result.status)
        assertTrue(phone.served.isEmpty())
    }

    @Test fun normalSaveAsAndUnclearRequestsAreNotRoutines() {
        for (text in listOf("Save it as PDF", "Save this as a draft", "Save that as report.csv")) {
            assertNull(text, MemoryRequests.read(text, null, "open Messages") { emptyList() })
        }
        assertEquals("looking ahead", MemoryRequests.read("Save this as a routine called looking ahead",
            null, "open Calendar") { emptyList() }?.step?.string("name"))
    }
}
