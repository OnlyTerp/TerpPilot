package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class MapsRouteTest {
    private class Planner(vararg replies: String) : Brain {
        override val name = "Test"
        override val room = 9000
        private val turns = ArrayDeque(replies.toList())
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            val next = turns.removeFirstOrNull() ?: """{"do":"fail","say":"Check the request."}"""
            return next.also(onText)
        }
        override fun fresh() {}
    }

    private val base = "https://www.google.com/maps/dir/?api=1"
    private val valid = "$base&destination=Harbor+Park&waypoints=Central+Station&avoid=tolls"
    private val goal = "Navigate to Harbor Park via Central Station"
    private fun go(url: String) = """{"do":"go","url":"$url"}"""
    private fun stops(count: Int) = (1..count).joinToString("%7C") { "Stop+$it" }

    @Test fun `documented route fields are accepted`() {
        for (rest in listOf(
            "&destination=Harbor+Park&waypoints=Central+Station%7CCity+Hall&avoid=tolls%2Cferries",
            "&destination=Harbor+Park",
            "&origin=City+Hall&destination=Harbor+Park&travelmode=bicycling&avoid=highways&dir_action=navigate",
            "&origin=A&origin_place_id=a1&destination=B&destination_place_id=b1&waypoints=C&waypoint_place_ids=c1",
            "&destination=Harbor+Park&waypoints=${stops(9)}")) assertNull(rest, MapsRoute.problem(base + rest))
    }

    @Test fun `a field that Maps could ignore is a problem`() {
        val to = "&destination=Harbor+Park"
        for (rest in listOf("$to&avoids=tolls", "$to&avoid=bridges", "$to&avoid=tolls%2C", "$to&avoid=",
            "", "&destination=", "&destination=+", "&destination_place_id=b1", "$to$to", "$to&destination=City+Hall", "$to&api=1",
            "$to&travelmode=train", "$to&travelmode=", "$to&waypoints=", "$to&waypoints=Central+Station%7C",
            "$to&waypoints=Central+Station%7C+%7CCity+Hall", "$to&waypoints=${stops(10)}"))
            assertNotNull(rest, MapsRoute.problem(base + rest))
    }

    @Test fun `other addresses are not judged`() {
        for (url in listOf("https://example.org/maps/dir/?api=1", "https://www.google.com/maps/search/?api=1&query=museum",
            "https://www.google.com/maps/dir/?avoids=tolls", "https://www.google.com/maps/dir/City+Hall/Harbor+Park",
            "https://www.google.com.example.org/maps/dir/?api=1", "https://example.org/?next=/maps/dir/&api=1", "not a link"))
            assertNull(url, MapsRoute.problem(url))
    }

    @Test fun `a valid link asks once with the whole address and no opens nothing`() = runBlocking {
        val phone = FakePhone()
        val holds = mutableListOf<Event.Hold>()
        val brain = Planner(go(valid))
        val result = Pilot(phone, phone, { brain }, { null }, { holds += it; false }).run(goal)
        assertEquals(Status.DECLINED, result.status)
        assertTrue(valid in holds.single().question)
        assertTrue(phone.did.isEmpty() && phone.served.isEmpty())
    }

    @Test fun `an invalid link is never asked about or opened`() = runBlocking {
        for (bad in listOf("$base&destination=Harbor+Park&avoids=tolls", "$base&waypoints=Central+Station")) {
            val phone = FakePhone()
            val holds = mutableListOf<Event.Hold>()
            val brain = Planner(go(bad))
            val result = Pilot(phone, phone, { brain }, { null }, { holds += it; true }).run(goal)
            assertNotEquals(bad, Status.DONE, result.status)
            assertTrue(bad, holds.isEmpty() && phone.did.isEmpty() && phone.served.isEmpty())
        }
    }

    @Test fun `only the corrected link is opened`() = runBlocking {
        val phone = FakePhone()
        val brain = Planner(go("$base&destination=Harbor+Park&waypoints=Central+Station&avoids=tolls"), go(valid))
        Pilot(phone, phone, { brain }, { null }, { true }).run(goal)
        assertEquals(listOf("go $valid"), phone.did)
    }
}
