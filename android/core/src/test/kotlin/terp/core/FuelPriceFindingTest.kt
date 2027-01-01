package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class FuelPriceFindingTest {
    private class ScriptedBrain(private val replies: List<String>) : Brain {
        override val name = "scripted"
        override val room = 24_000
        private var index = 0
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            val reply = replies.getOrElse(index++) { """{"do":"fail","say":"no more replies"}""" }
            onText(reply)
            return reply
        }
        override fun fresh() {}
    }

    private fun told(vararg texts: String) = texts.forEach { assertTrue(it, Shade.canNarrate(it)) }
    private fun blocked(vararg texts: String) = texts.forEach { assertFalse(it, Shade.canNarrate(it)) }

    @Test fun `prices of fuel can be narrated`() {
        told(
            "Diesel is 189.9 cents a litre at Ampol",
            "Diesel is $1.899 a litre",
            "91 is 179.9 and diesel 189.9",
            "Ampol has it for 1.899/L",
            "Unleaded 91 179.9, 95 189.9",
        )
    }

    @Test fun `bare numbers and decimals of other things stay blocked`() {
        blocked(
            "482913", "482-913", "4829.13",
            // The end of a longer number is no price, whatever stands beside it.
            "4829.13 cents", "Diesel 4829.13", "$4829.13", "$482.913.5", "482 913.5 cents", "482-913.5 cents",
            // The unit and the fuel have to be whole words.
            "Room 189.9 closed", "Dieselgate 189.9", "191 is 179.9",
            // The fuel is too far away.
            "Diesel is sold at the station on the corner, 189.9",
        )
    }

    @Test fun `a word about a code keeps every number blocked`() {
        blocked("Your code is 189.9 cents", "Your one-time login is $1.899", "Verification for diesel 189.9")
    }

    @Test fun `a price does not let another number through`() {
        blocked("Diesel is 189.9 cents, reference 482913", "482913, diesel $1.899 a litre", "Diesel 189.9 482913")
    }

    @Test fun `a price does not let a card number through`() {
        blocked("Card 4111 1111 1111 1111, diesel $1.899 a litre")
    }

    @Test fun `a price is told once and the run goes on`() = runBlocking {
        val finding = "Diesel is 189.9 cents a litre at Ampol"
        val phone = FakePhone(
            listOf(
                Row(1, Kind.BUTTON, "Search", box = Box(10, 10, 200, 100)),
                Row(2, Kind.TEXT, "Result ready", box = Box(10, 120, 400, 200)),
            ),
            app = "Maps",
            pack = "com.example.maps",
        )
        phone.onPress = { r ->
            if (r.label == "Search") replace(Row(2, Kind.TEXT, "Baking a tart", box = Box(10, 120, 400, 200)))
        }
        val tell = """{"do":"tell","say":"$finding"}"""
        val brain = ScriptedBrain(
            listOf(
                tell + "\n" + tell + "\n" + """{"do":"click","id":1}""" + "\n" + """{"do":"look"}""",
                """{"do":"done","expect":[{"shows":"Baking a tart"}],"say":"Playing the first video."}""",
            )
        )
        val events = mutableListOf<Event>()
        val pilot = Pilot(phone, phone, { brain }, { brain }, { true }, emit = { events += it })
        val out = pilot.run("Find out what diesel costs at Ampol, then go to YouTube and play the first video on baking a tart.")
        assertEquals(Status.DONE, out.status)
        assertEquals(listOf(finding), events.filterIsInstance<Event.Told>().map { it.text })
        assertEquals(listOf("press Search"), phone.did)
    }
}
