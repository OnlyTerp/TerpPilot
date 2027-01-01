package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class RouteFailureTest {
    private fun page(vararg lines: String) = Seen.read(
        FakePhone(lines.mapIndexed { i, line -> Row(i + 1, Kind.TEXT, line) }, "Maps", "example.maps"), 1080, 1920)
    private fun said(line: String) = Describe.complaint(page("Your route"), page("Your route", line))

    @Test fun `a new line that says there is no route is a complaint`() {
        for (line in listOf("Can't find a way there", "Couldn’t find a route", "No route found"))
            assertEquals(line, said(line))
    }

    @Test fun `a line that was there before the step is no complaint`() {
        for (line in listOf("Can't find a way there", "Couldn’t find a route", "No route found"))
            assertNull(line, Describe.complaint(page("Your route", line), page("Your route", line, "City Museum")))
    }

    @Test fun `an empty search and ordinary words about a route are no complaint`() {
        for (line in listOf("No results found", "No tolls on this route", "Find a route"))
            assertNull(line, said(line))
    }

    @Test fun `a stop without a route is repaired and never reported as done`() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Add stop"), Row(2, Kind.TEXT, "Your route")), "Maps", "example.maps").apply {
            onPress = { rows = rows + listOf(Row(3, Kind.TEXT, "City Museum"), Row(4, Kind.TEXT, "No route found")) }
        }
        val asked = mutableListOf<String>()
        val planner = object : Brain {
            override val name = "Prepared"
            override val room = 9000
            override fun fresh() {}
            // The stop is on the page, so this check alone would hold.
            val replies = listOf(
                """{"do":"click","id":1}{"do":"done","expect":[{"shows":"City Museum"}],"say":"Added."}""",
                """{"do":"fail","say":"There is no route with that stop."}"""
            ).iterator()
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
                asked += text
                return replies.next().also(onText)
            }
        }
        val events = mutableListOf<Event>()
        val result = Pilot(phone, phone, { planner }, { null }, { false }, { events += it }).run("Add a stop at the City Museum")
        assertEquals(Status.FAIL, result.status)
        assertEquals(1, events.count { it is Event.Repair })
        assertEquals(listOf("press Add stop"), phone.did)
        assertEquals(2, asked.size)
        assertTrue(asked.last(), "The screen says “No route found”" in asked.last())
    }

    @Test fun `a required field is still a complaint and a clean result is not`() {
        assertEquals("Required field", said("Required field"))
        assertNull(said("No errors"))
    }
}
