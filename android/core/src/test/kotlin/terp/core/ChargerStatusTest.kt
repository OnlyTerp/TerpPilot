package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class ChargerStatusTest {
    private val maps = "com.google.android.apps.maps"
    private val station = Seen.read(FakePhone(app = "Maps", pack = maps), 1080, 1920)

    private fun Seen.complaint(vararg lines: String) = Describe.complaint(
        this, copy(rows = lines.mapIndexed { i, label -> Row(i + 1, Kind.TEXT, label) })
    )

    @Test fun `station availability and access requirements are content`() {
        assertNull(station.complaint("CCS2 · 2 unavailable", "Membership required", "Parking fee required"))
        assertNull(station.complaint("  Type 2 • 1 of 4 UNAVAILABLE  ", "App required", "RFID card required"))
        assertNull(station.complaint("Temporarily unavailable", "CHAdeMO"))
        assertNull(station.complaint("NACS", "Unavailable"))
        assertEquals("Unavailable", station.complaint("NACS", "Hours", "Unavailable"))

        val other = station.copy(pack = "example.charging", app = "Chargers")
        assertNull(other.complaint("150kW", "J1772", "2 unavailable", "Membership required"))
        val count = "CCS2 · 2 unavailable"
        assertEquals(count, other.complaint("J1772 150 kW", count))
    }

    @Test fun `a toll is route information`() {
        val route = station.copy(title = "Route")
        assertNull(route.complaint("Toll required"))
        assertNull(route.copy(pack = "com.waze", app = "Waze").complaint("Toll required"))
    }

    @Test fun `directions and field errors still count on a route`() {
        val route = station.copy(title = "Route")
        for (error in listOf("Directions unavailable", "Required field", "Membership required to continue")) {
            assertEquals(error, route.complaint(error))
        }
    }

    @Test fun `a status does not hide a later failure`() {
        val error = "Couldn't save the stop"
        assertEquals(error, station.complaint("CCS2 · 2 unavailable", "Membership required", error))
    }

    @Test fun `shop requirements and dialog complaints still count`() {
        val shop = station.copy(pack = "example.shop", app = "Shop")
        assertEquals("Membership required", shop.complaint("Membership required"))
        val open = station.copy(dialog = listOf("Station"))
        for (line in listOf("Membership required", "CCS2 · 2 unavailable", "Toll required")) {
            assertEquals(line, Describe.complaint(station, station.copy(dialog = listOf(line))))
            assertEquals(line, Describe.complaint(open, open.copy(dialog = listOf("Station", line))))
        }
    }

    @Test fun `three scrolls through charger statuses use no repairs`() = runBlocking {
        val statuses = listOf("CCS2 · 2 unavailable", "Membership required", "Parking fee required")
        val phone = object : FakePhone(listOf(Row(1, Kind.TEXT, "Chargers")), "Maps", maps) {
            override fun scroll(way: Way, row: Row?) {
                super.scroll(way, row)
                rows = listOf(Row(1, Kind.TEXT, "Station ${did.size}"), Row(2, Kind.TEXT, statuses[did.lastIndex]))
            }
        }
        val brain = object : Brain {
            override val name = "Planner"
            override val room = 9000
            override fun fresh() {}
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
                val reply = if (phone.did.size < 3) """{"do":"scroll","way":"down"}{"do":"look"}"""
                    else """{"do":"done","expect":[{"shows":"Station 3"}],"say":"Reached Station 3."}"""
                return reply.also(onText)
            }
        }
        val events = mutableListOf<Event>()
        val result = Pilot(phone, phone, { brain }, { null }, { false }, { events += it })
            .run("Scroll down to Station 3")

        assertEquals(List(3) { "scroll down" }, phone.did)
        assertEquals(0, events.count { it is Event.Repair })
        assertEquals(Status.DONE, result.status)
    }
}
