package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class RouteConditionsTest {
    private fun read(words: String) = Reflexes.read(words, null, emptyList())
    private fun route(place: String, how: String = "drive") =
        Move.Do(listOf(Step("do" to "navigate", "to" to place, "how" to how)))

    @Test fun tripConditionsReachThePlanner() {
        for (request in listOf("Navigate to Byron Bay stopping for fuel", "Drive to Sydney stopping once to charge",
            "Drive to Canberra keeping 20 percent battery", "Navigate to Sydney plus a charging stop",
            "Navigate to Sydney passing Goulburn", "Navigate to Sydney towing a caravan",
            "Navigate to Sydney skipping tolls", "Navigate to Sydney toll free",
            "Navigate to Sydney bypassing the motorway", "Navigate to Sydney for 5 pm",
            "Navigate to Sydney Friday morning", "Navigate to Sydney starting Friday", "Drive to Sydney 5 pm"))
            assertNull(request, read(request))
    }

    @Test fun otherSpellingsAndMapRequestsKeepTheConditionToo() {
        for (request in listOf("Drive to Sydney charging twice", "Drive to Canberra keeping 20% battery",
            "Navigate to Sydney toll-free", "Navigate to Sydney excluding ferries", "Drive to Sydney 5:30pm",
            "Drive to Sydney 5 p.m.", "Use Maps to drive to Sydney stopping for fuel",
            "Show me directions to Sydney toll free on Google Maps", "Walk to Harbor Park Sunday"))
            assertNull(request, read(request))
    }

    @Test fun namesThatLookLikeConditionsStayLocal() {
        for (name in listOf("Friday Harbour", "Charging Bull", "Toll Gate Hotel", "Stopping Place Cafe", "Plus Fitness"))
            assertEquals(name, route(name), read("Navigate to $name"))
    }

    @Test fun quotedNamesStayLiteral() {
        for (name in listOf("Sydney Toll Free", "Cafe Friday", "Ruby Tuesday"))
            assertEquals(name, route(name), read("Navigate to \"$name\""))
        // Without quotes, a last word that is a weekday may be the day of the trip.
        assertNull(read("Navigate to Ruby Tuesday"))
    }

    @Test fun ordinaryDestinationsAreUnchanged() {
        assertEquals(route("Harbor Park", "walk"), read("Walk to Harbor Park"))
        assertEquals(route("5 Ocean Way"), read("Navigate to 5 Ocean Way"))
    }

    @Test fun noRouteOpensBeforeThePlannerSeesTheWholeRequest() = runBlocking {
        val phone = FakePhone().apply { onServe = { "Maps is open." } }
        val request = "Drive to Sydney stopping once to charge"
        val asked = mutableListOf<String>()
        val servedFirst = mutableListOf<Int>()
        val brain = object : Brain {
            override val name = "Test"
            override val room = 9000
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
                asked += text
                servedFirst += phone.served.size
                return """{"do":"fail","say":"Check the request."}""".also(onText)
            }
            override fun fresh() {}
        }
        Pilot(phone, phone, { brain }, { null }, { true }).run(request)
        assertEquals(0, servedFirst.first())
        assertTrue(asked.first(), request in asked.first())
        assertTrue(phone.served.isEmpty())
    }
}
