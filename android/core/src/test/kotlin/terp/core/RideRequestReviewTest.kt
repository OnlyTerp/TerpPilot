package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Deed.BOOK
import terp.core.Asked.Part.TOTAL
import terp.core.Asked.Part.WHAT

class RideRequestReviewTest {
    private val request = Row(1, Kind.BUTTON, "Request ride", box = Box(40, 1600, 1000, 1700))
    private val pickup = Row(2, Kind.TEXT, "Pickup: North Station")
    private val destination = Row(3, Kind.TEXT, "Destination: Civic Hall")
    private val fare = Row(4, Kind.TEXT, "Fare: USD 18")
    private val click = Step("do" to "click", "id" to 1)

    private fun phone(vararg rows: Row) = FakePhone(rows.toList(), "Rides", "example.rides")
    private fun read(phone: FakePhone, step: Step = click): Asked {
        val page = Seen.read(phone, phone.width, phone.height)
        return requireNotNull(Facts.read(step, page, page.row(1)))
    }

    @Test fun `the question names the route and fixed fare for each ride button`() {
        for (label in listOf("Request ride", "Request Uber", "Request Lyft", "Request DiDi")) {
            val phone = phone(pickup, destination, fare, request.copy(label = label))
            val a = read(phone)
            assertEquals(BOOK, a.deed)
            assertEquals(listOf(pickup.label, destination.label), a.things)
            assertEquals("18 USD", a.total.toString())
            assertTrue(a.yes)
            val q = requireNotNull(Gate.risk(click, phone))
            assertTrue("Pickup: North Station" in q && "Destination: Civic Hall" in q && "USD 18" in q)
        }
    }

    @Test fun `both stops must be distinct static and unambiguous`() {
        for (rows in listOf(listOf(pickup), listOf(destination), listOf(pickup, destination, destination.copy(id = 5)),
            listOf(pickup, destination.copy(label = "Destination: North Station")),
            listOf(pickup, destination.copy(kind = Kind.FIELD)), listOf(pickup.copy(secret = true), destination),
            listOf(pickup, destination, Row(5, Kind.ROW, "Destination: West Pier")))) {
            val a = read(phone(request, fare, *rows.toTypedArray()))
            assertTrue(WHAT in a.unknown)
        }
    }

    @Test fun `a matching second price is allowed and the question always shows the currency`() {
        val phone = phone(request, pickup, destination, fare.copy(label = "Fare: CAD 18.50"), Row(5, Kind.TEXT, "Total: CAD 18.50"))
        assertTrue(read(phone).yes)
        val q = requireNotNull(Gate.risk(click, phone))
        assertTrue("CAD" in q && "18.50" in q)
    }

    @Test fun `the fare must be one positive fixed amount that agrees with every price`() {
        assertTrue(TOTAL in read(phone(request, pickup, destination)).unknown)
        for (line in listOf("", "Estimated fare: USD 18", "Fare: USD 18–22", "Fare: USD 18 per mile",
            "Fare: USD 18 estimated", "Fare: 18", "Fare: USD 0", "Fare: -USD 18")) {
            val a = read(phone(request, pickup, destination, fare.copy(label = line)))
            assertTrue(line, TOTAL in a.unknown)
        }
        for (line in listOf("Fare: USD 22", "Fare: USD 18", "Total: CAD 18", "Fee: USD 2", "Then USD 18 monthly")) {
            val a = read(phone(request, pickup, destination, fare, Row(5, Kind.TEXT, line)))
            assertTrue(line, TOTAL in a.unknown)
        }
    }

    @Test fun `choices and extra stops stay with the user`() {
        for (line in listOf("Shared ride", "UberPool", "Stop: West Pier", "Via West Pier", "Other options")) {
            val a = read(phone(request, pickup, destination, fare, Row(5, Kind.TEXT, line)))
            assertFalse(line, a.yes)
        }
        assertFalse(read(phone(request, pickup, destination, fare, request.copy(id = 5, label = "Request Lyft"))).yes)
        assertFalse(read(phone(request, pickup, destination, fare,
            Row(5, Kind.TEXT, "Standard USD 18"), Row(6, Kind.TEXT, "Comfort USD 18"))).yes)
    }

    @Test fun `only the exact request button and a click review a ride`() {
        val phone = phone(request, pickup, destination, fare)
        for (act in listOf("hold", "point", "set"))
            assertNotEquals(BOOK, read(phone, Step("do" to act, "id" to 1)).deed)
        for (label in listOf("Ride history", "Edit pickup", "Request ride history", "Request UberX")) {
            phone.replace(request.copy(label = label))
            assertNotEquals(BOOK, read(phone).deed)
        }
    }

    @Test fun `changing the destination or price drops the first yes`() = runBlocking {
        for (change in listOf(destination.copy(label = "Destination: West Pier"), fare.copy(label = "Fare: USD 22"))) {
            val phone = phone(pickup, destination, fare, request)
            val holds = mutableListOf<Event.Hold>()
            withTimeout(5000) {
                Pilot(phone, phone, { null }, { null }, {
                    holds += it
                    if (holds.size == 1) phone.replace(change)
                    holds.size == 1
                }).run("press Request ride")
            }
            assertEquals(2, holds.size)
            assertEquals(Event.Hold.Action.PRESS, holds.first().action)
            assertTrue(holds.last().again)
            if (change.id == destination.id) assertTrue("West Pier" in holds.last().question)
            else assertTrue("USD 22" in holds.last().question)
            assertTrue(phone.did.isEmpty())
        }
    }

    @Test fun `a restaurant booking still needs no price`() {
        val a = read(phone(request.copy(label = "Book now"), Row(2, Kind.TEXT, "Table for 2, Friday 19:00")))
        assertEquals(BOOK, a.deed)
        assertTrue(a.yes)
        assertNull(a.total)
    }
}
