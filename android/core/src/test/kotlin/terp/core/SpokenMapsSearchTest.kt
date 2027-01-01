package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class SpokenMapsSearchTest {
    private val maps = "https://www.google.com/maps/search/?api=1&query="
    private val said = "search Maps for coffee"

    @Test fun `a spoken Maps search opens without a question`() {
        assertNull(Gate.address(maps + "coffee", said))
        assertNull(Gate.address(maps + "Central+Station", "find Central Station in Maps"))
        // A word that was said may also be on the screen.
        assertNull(Gate.address(maps + "coffee", said, "Coffee with Priya"))
    }

    @Test fun `a word that was not in the latest request still asks`() {
        assertNotNull(Gate.address(maps + "coffee+Priya", said, "Lunch with Priya"))
        val screen = FakePhone(listOf(Row(1, Kind.TEXT, "Lunch with Priya")))
        assertNotNull(Gate.risk(Step("do" to "go", "url" to maps + "coffee+Priya"), screen, spoken = said))
        assertNotNull(Gate.address(maps + "coffee+Priya", said))
        assertNotNull(Gate.address(maps + "coffee", "$said\nsearch Maps for tea"))
        for (empty in listOf("", "+", "%20", "%2520", "%FF")) assertNotNull(empty, Gate.address(maps + empty, said))
    }

    @Test fun `anything behind the query still asks`() {
        for (extra in listOf("&query_place_id=abc", "&query_place_id=coffee", "&", "#coffee", "#"))
            assertNotNull(extra, Gate.address(maps + "coffee" + extra, said))
    }

    @Test fun `another host or an open connection still asks`() {
        val path = "/maps/search/?api=1&query=coffee"
        for (start in listOf("https://www.example.org", "https://maps.example.org", "https://www.google.com.example.org",
            "https://www.google.com@example.org", "https://google.com", "http://www.google.com"))
            assertNotNull(start, Gate.address(start + path, said))
    }

    @Test fun `directions still ask`() {
        assertNotNull(Gate.address("https://www.google.com/maps/dir/?api=1&destination=coffee", said))
        assertNotNull(Gate.address("https://www.google.com/maps/dir/?api=1&query=coffee", said))
    }

    @Test fun `the spoken search is served without an approval`() = runBlocking {
        val phone = FakePhone()
        val holds = mutableListOf<Event.Hold>()
        val events = mutableListOf<Event>()
        val outcome = Pilot(phone, phone, { null }, { null }, { holds += it; false }, { events += it }).run(said)
        assertEquals(Status.DONE, outcome.status)
        assertFalse(outcome.usedModel)
        assertEquals(listOf(Step("do" to "go", "url" to maps + "coffee")), phone.served)
        assertTrue(holds.isEmpty() && events.none { it is Event.Hold })
    }
}
