package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*

class CourierTipReviewTest {
    private val click = Step("do" to "click", "id" to 1)

    private fun receipt(vararg lines: String, button: String = "Tip driver"): FakePhone {
        val captions = lines.mapIndexed { i, text -> Row(i + 2, Kind.TEXT, text) }
        val target = Row(1, Kind.BUTTON, button, box = Box(40, 1400, 1040, 1520))
        return FakePhone(captions + target, "Delivery", "example.delivery")
    }

    private fun read(phone: FakePhone): Asked {
        val page = Seen.read(phone, phone.width, phone.height)
        return requireNotNull(Facts.read(click, page, page.row(1)))
    }

    @Test fun `only the tip goes to the driver and the prior order stays visible`() {
        val phone = receipt("Driver: Lee", "Tip: USD 4", "Order total USD 28")
        val a = read(phone)
        assertTrue(a.yes)
        assertEquals(Deed.PAY, a.deed)
        assertEquals(listOf(Who("Lee")), a.to)
        assertEquals("4 USD", a.total.toString())
        assertTrue("Order total USD 28" in a.things)
        val q = requireNotNull(Gate.risk(click, phone))
        assertTrue(q, "Driver: Lee" in q && "Tip: USD 4" in q && "Order total USD 28" in q)
        assertNotNull(Gate.ruledOut(click, phone, "don't pay"))
        assertNotNull(Gate.ruledOut(click, phone, "don't tip"))
    }

    @Test fun `the question keeps the courier role beside the name`() {
        val phone = receipt("Courier: Jo", "Tip: 3 €", button = "Tip courier")
        val a = read(phone)
        assertTrue(a.yes)
        assertEquals(listOf(Who("Jo")), a.to)
        assertEquals("3 EUR", a.total.toString())
        val q = requireNotNull(Gate.risk(click, phone))
        assertTrue(q, "Courier: Jo" in q)
    }

    @Test fun `neither a prior order nor a percentage says how much to tip`() {
        for (line in listOf("Order total USD 28", "Tip: 15%", "Tip: 4")) {
            val a = read(receipt("Driver: Lee", line))
            assertTrue(line, Part.TOTAL in a.unknown)
            assertNull(a.total)
        }
    }

    @Test fun `one person must match the role on the button`() {
        assertTrue(Part.WHO in read(receipt("Tip: USD 4")).unknown)
        assertTrue(Part.WHO in read(receipt("Courier: Jo", "Tip: USD 4")).unknown)
        val two = read(receipt("Driver: Lee", "Driver: Jo", "Tip: USD 4"))
        assertFalse(two.yes)
        assertTrue(Part.WHICH in two.unknown)
    }

    @Test fun `a tip must be positive and separate from checkout and other charges`() {
        assertFalse(read(receipt("Driver: Lee", "Tip: USD 0")).yes)
        for (extra in listOf("Tip: USD 6", "Tip: USD 4", "Fee: USD 1", "Order total EUR 28", "Checkout")) {
            assertFalse(extra, read(receipt("Driver: Lee", "Tip: USD 4", extra)).yes)
        }
        val phone = receipt("Driver: Lee", "Tip: USD 4")
        val page = Seen.read(phone, phone.width, phone.height)
        val hold = Step("do" to "hold", "id" to 1)
        assertFalse(requireNotNull(Facts.read(hold, page, page.row(1))).yes)
        phone.rows += Row(4, Kind.BUTTON, "Place order")
        assertFalse(read(phone).yes)
    }

    @Test fun `declining a changed tip leaves the button untouched`() = runBlocking {
        val phone = receipt("Driver: Lee", "Tip: USD 4", "Order total USD 28")
        val amounts = mutableListOf<String>()
        val pilot = Pilot(phone, phone, { null }, { null }, { card ->
            assertEquals(Event.Hold.Action.PAY, card.action)
            amounts += requireNotNull(card.asked).total.toString()
            if (amounts.size == 1) phone.replace(Row(3, Kind.TEXT, "Tip: USD 6"))
            amounts.size == 1
        })
        val result = withTimeout(5000) { pilot.run("press Tip driver") }
        assertEquals(Status.DECLINED, result.status)
        assertEquals(listOf("4 USD", "6 USD"), amounts)
        assertTrue(phone.did.isEmpty())
    }
}
