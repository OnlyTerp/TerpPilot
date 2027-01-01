package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

/** Open directions are the whole of a request only if it asked for nothing else. */
class NavigateArrivalTest {
    private class Planner(private vararg val replies: String) : Brain {
        override val name = "Test"
        override val room = 9000
        var asked = 0
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String =
            replies[minOf(asked++, replies.size - 1)].also(onText)
        override fun fresh() {}
    }

    private val route = """{"do":"navigate","to":"Harbor Park","how":"drive","say":"Opened the route."}"""
    private val fail = """{"do":"fail","say":"I could not do the rest."}"""
    private val arrival = """{"do":"done","expect":[{"shows":"10:45"}],"say":"You arrive at 10:45."}"""

    private fun maps() = FakePhone().apply {
        onServe = {
            rows = listOf(Row(5, Kind.TEXT, "Arrive 10:45"))
            "Maps is open."
        }
    }

    private fun run(phone: FakePhone, planner: Brain, goal: String) =
        runBlocking { Pilot(phone, phone, { planner }, { null }, { true }).run(goal) }

    @Test fun `directions do not finish a request that wants more`() {
        for (goal in listOf(
            "Navigate to Harbor Park and add a fuel stop",
            "Get directions to Harbor Park and tell me the arrival time",
            "Navigate to Harbor Park, add a fuel stop and tell me the arrival time",
            "Plan a drive to Harbor Park and avoid tolls",
            "Plan a trip to Harbor Park and charge on the way"
        )) {
            val phone = maps()
            val planner = Planner(route, fail)
            val result = run(phone, planner, goal)
            assertEquals(goal, 2, planner.asked)
            assertEquals(goal, Status.FAIL, result.status)
            assertEquals(goal, listOf("navigate"), phone.served.map { it.act })
        }
    }

    @Test fun `directions alone finish a request for directions`() {
        for ((goal, to) in listOf(
            "Please plan a bike trip to City Hall" to "City Hall",
            "I would like you to use Google Maps to navigate to Harbor Park" to "Harbor Park",
            "Use Google Maps to plan a route to Harbor Park" to "Harbor Park",
            // What the place is called is not a further wish.
            "Plan a trip to Toll Gate Hotel" to "Toll Gate Hotel"
        )) {
            val phone = maps()
            val planner = Planner("""{"do":"navigate","to":"$to","how":"bike","say":"Opened the route."}""", fail)
            val result = run(phone, planner, goal)
            assertEquals(goal, 1, planner.asked)
            assertEquals(goal, Status.DONE, result.status)
            assertEquals(goal, to, phone.served.single().string("to"))
        }
    }

    @Test fun `the plain request stays complete without a model`() {
        val phone = maps()
        val planner = Planner(fail)
        val result = run(phone, planner, "Use Google Maps to navigate to Harbor Park")
        assertEquals(Status.DONE, result.status)
        assertEquals(0, planner.asked)
        assertEquals("Harbor Park", phone.served.single().string("to"))
    }

    @Test fun `after the extra look the rest is proved and the route is opened once`() {
        // The second plan asks for the same route again. It must not be opened twice.
        for (replies in listOf(listOf(route, arrival), listOf(route, route, arrival))) {
            val phone = maps()
            val planner = Planner(*replies.toTypedArray())
            val result = run(phone, planner, "Get directions to Harbor Park and tell me the arrival time")
            assertEquals(Status.DONE to "You arrive at 10:45.", result.status to result.say)
            assertEquals(replies.size, planner.asked)
            assertEquals(1, phone.served.size)
        }
    }

    @Test fun `a request in another language costs one more look and is not lost`() {
        val phone = maps()
        val planner = Planner(route, arrival)
        val result = run(phone, planner, "Ich möchte zum Harbor Park fahren")
        assertEquals(Status.DONE, result.status)
        assertEquals(2, planner.asked)
        assertEquals(1, phone.served.size)
    }

    @Test fun `a number in the dialler and a draft still finish their request`() {
        for ((goal, step) in listOf(
            "Prepare the clinic number" to """{"do":"dial","number":"2025550112","say":"Ready."}""",
            "Let Mia know that I am late" to """{"do":"message","to":"2025550111","text":"I am late","say":"Drafted."}"""
        )) {
            val phone = FakePhone()
            val planner = Planner(step, fail)
            val result = run(phone, planner, goal)
            assertEquals(goal, 1, planner.asked)
            assertEquals(goal, Status.DONE, result.status)
            assertEquals(goal, 1, phone.served.size)
        }
    }
}
