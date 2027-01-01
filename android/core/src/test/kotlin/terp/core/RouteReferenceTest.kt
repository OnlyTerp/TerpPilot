package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class RouteReferenceTest {
    private fun read(words: String) = Reflexes.read(words, null, emptyList())
    private fun route(place: String, how: String = "drive") =
        Move.Do(listOf(Step("do" to "navigate", "to" to place, "how" to how)))

    private class Planner(private val reply: String) : Brain {
        override val name = "Test"
        override val room = 9000
        val asked = mutableListOf<String>()
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return reply.also(onText)
        }
        override fun fresh() {}
    }

    @Test fun aResultOnTheScreenIsNotAPlaceName() {
        for (place in listOf("the second result", "the first one", "the cheapest one", "the 3rd option",
            "second result", "The Last Stop", "the next charger", "the nearest one")) {
            assertNull(place, read("Navigate to $place"))
            assertNull(place, read("Navigate to $place on Google Maps"))
            assertNull(place, read("Walking directions to $place"))
        }
    }

    @Test fun aStopAlongTheRouteIsNotAPlaceName() {
        for (place in listOf("a petrol station along the way", "a cafe along the route", "a servo en route",
            "a servo en route to Sydney"))
            assertNull(place, read("Navigate to $place"))
    }

    @Test fun longerNamesStayLocal() {
        for (place in listOf("The Second Cup", "First Place Gym", "One Central Park"))
            assertEquals(place, route(place), read("Navigate to $place"))
    }

    @Test fun aKindOfPlaceIsUnchanged() {
        for (place in listOf("the nearest CCS2 charger", "the cheapest petrol station"))
            assertEquals(place, route(place), read("Navigate to $place"))
    }

    @Test fun quotedNamesStayLiteral() {
        assertEquals(route("The Second One"), read("Navigate to \"The Second One\""))
        assertEquals(route("The Second One"), read("Navigate to 'The Second One'"))
        assertEquals(route("Cafe Along the Way", "walk"), read("Walk to “Cafe Along the Way”"))
    }

    @Test fun thePlannerSeesTheListAndCanAskWithoutOpeningARoute() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.ROW, "Harbor Cafe"), Row(2, Kind.ROW, "Central Cafe")), "Maps", "example.maps")
        val brain = Planner("""{"do":"ask","say":"Do you mean Central Cafe?"}""")
        val result = Pilot(phone, phone, { brain }, { null }, { error("Unexpected review") }).run("Navigate to the second result")
        assertEquals(Status.ASK, result.status)
        assertEquals("Do you mean Central Cafe?", result.say)
        val prompt = brain.asked.single()
        assertTrue("Harbor Cafe" in prompt && "Central Cafe" in prompt)
        assertTrue(phone.served.isEmpty() && phone.did.isEmpty())
    }
}
