package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class NavigateDropsNothingTest {
    private class Planner(vararg replies: String) : Brain {
        override val name = "Test"
        override val room = 9000
        val asked = mutableListOf<String>()
        private val turns = ArrayDeque(replies.toList())
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            val next = turns.removeFirstOrNull() ?: """{"do":"fail","say":"Check the request."}"""
            return next.also(onText)
        }
        override fun fresh() {}
    }

    private val refusal = "Directions take one destination only."
    private val question = """{"do":"ask","say":"Should I open Maps to add that?"}"""
    private val events = mutableListOf<Event>()

    private fun maps() = FakePhone().apply { onServe = { "Maps is open." } }
    private fun bare(to: String) = """{"do":"navigate","to":"$to","say":"Opened the route."}"""
    private fun run(phone: FakePhone, brain: Brain, goal: String) = runBlocking {
        events.clear()
        Pilot(phone, phone, { brain }, { null }, { true }, { events += it }).run(goal)
    }

    private fun refusedOnce(goal: String, reply: String = bare("Harbor Park")) {
        val phone = maps()
        val brain = Planner(reply, question)
        val result = run(phone, brain, goal)
        assertTrue(goal, phone.served.isEmpty() && phone.did.isEmpty())
        assertEquals(goal, 1, events.count { it is Event.Repair })
        assertEquals(goal, 2, brain.asked.size)
        assertTrue(goal, refusal in brain.asked[1])
        assertEquals(goal, Status.ASK, result.status)
    }

    private fun opened(goal: String, to: String) {
        val phone = maps()
        val result = run(phone, Planner(bare(to)), goal)
        assertTrue(goal, result.usedModel)
        assertEquals(goal, to, phone.served.single().string("to"))
        assertTrue(goal, events.none { it is Event.Repair })
        assertEquals(goal, Status.DONE, result.status)
    }

    @Test fun aStopOnTheWayIsNotLeftOut() {
        refusedOnce("Navigate to Harbor Park via Central Station", """{"do":"navigate","to":"Harbor Park"}""")
        refusedOnce("Navigate to Harbor Park via Central Station")
        refusedOnce("Navigate to Harbor Park via Central Station", bare("Central Station"))
    }

    @Test fun restrictionsAndTimesAreNotLeftOut() {
        for (tail in listOf("avoiding tolls", "arriving by 5 pm", "without highways", "leaving at noon"))
            refusedOnce("Navigate to Harbor Park $tail")
    }

    @Test fun anOriginIsNotLeftOut() {
        refusedOnce("Directions from City Hall to Harbor Park")
        refusedOnce("Directions from \"City Hall\" to \"Harbor Park\"")
    }

    @Test fun namesOfPlacesAreNoConditions() {
        for (place in listOf("Via Roma", "Stop 7 Cafe")) {
            // The short form may need no model. It opens the same place either way.
            val phone = maps()
            run(phone, Planner(bare(place)), "Navigate to $place")
            assertEquals(place, phone.served.single().string("to"))
            opened("Please plan a trip to $place", place)
        }
        opened("Please plan a trip to \u2018Via Roma\u2019", "Via Roma")
    }

    @Test fun aPlainTripStillOpensOneBikeRoute() {
        val phone = maps()
        val brain = Planner("""{"do":"navigate","to":"City Hall","how":"bike","say":"Opened the bike route."}""")
        assertEquals(Status.DONE, run(phone, brain, "Please plan a bike trip to City Hall").status)
        assertEquals("bike", phone.served.single().string("how"))
    }

    @Test fun theSameBadReplyThreeTimesIsNotDone() {
        val phone = maps()
        val bad = bare("Harbor Park")
        val brain = Planner(bad, bad, bad)
        val result = run(phone, brain, "Navigate to Harbor Park via Central Station")
        assertEquals(Status.UNPROVEN, result.status)
        assertEquals(3, brain.asked.size)
        assertTrue(phone.served.isEmpty() && phone.did.isEmpty())
    }

    @Test fun aDirectionsLinkTakesCareOfTheRoute() {
        fun served(url: String): Int {
            val phone = maps()
            run(phone, Planner("""{"do":"go","url":"$url"}""", bare("Harbor Park")), "Navigate to Harbor Park via Central Station")
            assertEquals(listOf("go $url"), phone.did)
            return phone.served.size
        }
        val route = "/maps/dir/?api=1&destination=Harbor+Park&waypoints=Central+Station"
        assertEquals(1, served("https://www.google.com$route"))
        assertEquals(0, served("https://example.org$route"))
        assertEquals(0, served("https://www.google.com/maps/search/?api=1&query=Harbor+Park"))
    }

    @Test fun onlyAPressInMapsTakesCareOfTheRoute() {
        for ((pack, count) in listOf("com.google.android.apps.maps" to 1, "example.notes" to 0)) {
            val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Route options")), pack = pack).apply { onServe = { "Maps is open." } }
            run(phone, Planner("""{"do":"click","id":1}""" + "\n" + bare("Harbor Park")), "Navigate to Harbor Park avoiding tolls")
            assertEquals(pack, listOf("press Route options"), phone.did)
            assertEquals(pack, count, phone.served.size)
        }
    }
}
