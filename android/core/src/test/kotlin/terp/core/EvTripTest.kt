package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class EvTripTest {
    private class Prepared : Brain {
        override val name = "Prepared"
        override val room = 9000
        override val sees = false
        val asked = mutableListOf<String>()
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return """{"do":"answer","say":"Which one?"}""".also(onText)
        }
        override fun fresh() {}
    }

    private fun read(vararg texts: String) = EvTrip.read(texts.toList())

    private fun asked(goal: String, phone: FakePhone = FakePhone(), talk: List<String> = emptyList()): List<String> = runBlocking {
        val brain = Prepared()
        Pilot(phone, phone, { brain }, { null }, { true }).run(goal, talk)
        brain.asked
    }

    @Test fun `range, charge and port in one sentence leave nothing missing`() {
        val whole = EvTrip(range = 400, charge = 80, port = EvTrip.Port.CCS2)
        for (said in listOf("My EV does 400 km, I'm at 80%, CCS2", "user: My EV does 400 km, I’m at 80 percent, CCS Type 2",
            "my ev does 400 km i'm at 80% ccs 2", "400 km, 80%, CCS2")) {
            assertEquals(said, whole, read(said))
            assertEquals(said, emptyList<String>(), read(said).missing())
        }
    }

    @Test fun `miles are kept as rounded kilometres`() {
        assertEquals(402, read("250 mi range").range)
        assertEquals(402, read("250 mi range", "user: The range is 402 km").range)
        for (said in listOf("250 mi range left", "Sydney is 900 km away", "a 900 km trip", "range of 400-450 km"))
            assertNull(said, read(said).range)
        assertNull(read("250 mi range", "The range is 450 km").range)
    }

    @Test fun `a trip without details lists range, charge now and port`() {
        val goal = "Plan a trip to Sydney in my EV"
        assertEquals(listOf("range", "charge now", "port"), read(goal).missing())
        val prompt = asked(goal).single()
        assertTrue(prompt, "\nStill needed range, charge now, port, ask before planning a charging stop" in prompt)
        assertFalse(prompt, "EV details given" in prompt)
    }

    @Test fun `charge now, reserve and target stay apart`() {
        assertEquals(EvTrip(charge = 80, reserve = 20), read("at 80%, arrive with 20%"))
        assertEquals(EvTrip(charge = 80, reserve = 20), read("I'm at 80% and want 20% in reserve"))
        assertEquals(EvTrip(target = 80), read("charge to 80%"))
        assertNull(read("I'm at 80%", "user: I'm at 60%").charge)
        for (said in listOf("My phone is at 80%", "Set the volume to 80%", "assistant: You are at 80%"))
            assertEquals(said, EvTrip(), read(said))
    }

    @Test fun `two ports leave it missing and the screen and the assistant give none`() {
        assertEquals(listOf("port"), read("My EV does 400 km, I'm at 80%, CCS2 or CHAdeMO").missing())
        assertEquals(EvTrip.Port.TYPE1, read("Type 1, also called J1772").port)
        assertEquals(EvTrip.Port.CHADEMO, read("It's not CCS2, it's CHAdeMO").port)

        val goal = "Plan a trip to Sydney in my EV"
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "My EV does 400 km, I'm at 80%, CCS2")))
        phone.details = "Now: Friday. Volume is at 30%.\nNotes: \"My EV has a range of 400 km\", \"Tea at 5\"\nRoutines: \"Type 2\""
        val prompt = asked(goal, phone, listOf("user: I'm at 70%", "assistant: Your port is NACS")).single()
        assertTrue(prompt, "CCS2" in prompt)
        assertTrue(prompt, "\nEV details given full range 400 km, charge now 70%\nStill needed port, ask before planning a charging stop" in prompt)
    }

    @Test fun `other requests get no word about an electric car`() {
        val talk = listOf("user: My EV does 400 km, I'm at 80%, CCS2")
        for (goal in listOf("Charge my phone", "Navigate to Sydney", "find a charger near me", "Navigate to the nearest EV charger",
            "Plan a trip to Sydney and remind me to charge my phone")) {
            assertEquals(goal, "", EvTrip.prompt(goal, emptyList(), talk, ""))
            for (prompt in asked(goal, talk = talk))
                assertFalse(prompt, "EV details given" in prompt || "Still needed" in prompt)
        }
        assertTrue("Still needed" in EvTrip.prompt("Navigate to Sydney with a charging stop", emptyList(), emptyList(), ""))
    }
}
