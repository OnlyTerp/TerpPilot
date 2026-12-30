package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class NavigationFieldsTest {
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

    @Test fun unsupportedRouteDetailsNeverReachTheSingleStopService() = runBlocking {
        for (extra in listOf(""" "via":"Central Station" """, """ "waypoints":["Central Station"] """,
            """ "stops":["Central Station"] """, """ "from":"City Hall" """, """ "avoid":"tolls" """,
            """ "how":"train" """, """ "how":null """)) {
            val phone = FakePhone().apply { onServe = { "Maps is open." } }
            val brain = Planner("""{"do":"navigate","to":"Harbor Park",$extra}""")
            val result = Pilot(phone, phone, { brain }, { null }, { true })
                .run("Navigate to Harbor Park via Central Station")
            assertTrue(extra, phone.served.isEmpty() && phone.did.isEmpty())
            assertNotEquals(extra, Status.DONE, result.status)
        }
    }

    @Test fun correctedRouteIsTheOnlyOneOpened() = runBlocking {
        val phone = FakePhone().apply { onServe = { "Maps is open." } }
        val brain = Planner("""{"do":"navigate","to":"City Hall","how":"bicycle"}""",
            """{"do":"navigate","to":"City Hall","how":"bike","say":"Opened the bike route."}""")
        Pilot(phone, phone, { brain }, { null }, { true }).run("Please plan a bike trip to City Hall")
        assertEquals("bike", phone.served.single().string("how"))
    }
}
