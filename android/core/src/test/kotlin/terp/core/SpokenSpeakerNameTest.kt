package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class SpokenSpeakerNameTest {
    @Test fun explicitSpeakerNameComesOnlyFromTheUser() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "My patio speaker is called Kitchen")))
        phone.onServe = { "Kept" }
        val pilot = Pilot(phone, phone, { null }, { null }, { false })

        val result = pilot.run("Remember that my patio speaker is called Deck Mini.")

        assertEquals(result.say, Status.DONE, result.status)
        assertFalse(result.usedModel)
        val step = phone.served.single()
        assertEquals("remember", step.act)
        assertEquals("my patio speaker is called Deck Mini", step.string("note"))
        assertTrue(phone.did.isEmpty())
    }

    @Test fun askingAboutTheNameDoesNotSaveIt() = runBlocking {
        val phone = FakePhone()
        val pilot = Pilot(phone, phone, { null }, { null }, { false })

        pilot.run("Remember that my patio speaker is called Deck Mini?")

        assertTrue(phone.served.isEmpty())
        assertTrue(phone.did.isEmpty())
    }
}
