package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*
import terp.core.Asked.Deed.BUY

class SubscribeSaveIntervalTest {
    private fun button(label: String = "Subscribe & Save", id: Int = 1) =
        Row(id, Kind.BUTTON, label, box = Box(900, 1700, 1060, 1800))

    private fun text(id: Int, label: String, top: Int = 400) =
        Row(id, Kind.TEXT, label, box = Box(40, top, 1000, top + 80))

    private fun page(vararg rows: Row) =
        FakePhone(rows.toList(), "Shop", "example.shop")

    private fun read(phone: FakePhone, id: Int = 1, act: String = "click"): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to act, "id" to id), seen, seen.row(id))!!
    }

    @Test fun `single Subscribe and Save offer preserves every N months cadence and product`() {
        val phone = page(text(2, "Tea × 1", 300), text(3, "Total USD 12 every 2 months", 420), button())
        val step = Step("do" to "click", "id" to 1)
        val a = read(phone)
        assertEquals(BUY, a.deed)
        assertTrue(a.yes)
        assertEquals("2 months", a.total?.per)
        assertEquals(listOf("Tea × 1"), a.things)
        val prompt = Gate.riskPrompt(step, phone)!!.checked(a)
        assertEquals(Event.Hold.Action.BUY, prompt.action)
        val q = prompt.render(Line::toString)
        assertTrue(q, "Tea × 1" in q && "every 2 months" in q)
        // Ordinary Money.all stays unchanged for non-subscription parsing.
        assertEquals("", Money.all("Total USD 12 every 2 months").single().per)
    }

    @Test fun `single Subscribe and Save offer supports slash monthly cadence`() {
        val phone = page(text(2, "Tea × 1", 300), text(3, "Total USD 12/month", 420), button())
        val a = read(phone)
        assertEquals(BUY, a.deed)
        assertTrue(a.yes)
        assertEquals("month", a.total?.per)
        assertEquals(listOf("Tea × 1"), a.things)
    }

    @Test fun `missing or invalid cadence marks total unknown`() {
        for (totalLine in listOf("Total USD 12", "Total USD 12 every 0 months", "Total USD 12 every 2 boxes")) {
            val a = read(page(text(2, "Tea × 1", 300), text(3, totalLine, 420), button()))
            assertEquals(totalLine, BUY, a.deed)
            assertTrue(totalLine, Part.TOTAL in a.unknown)
            assertFalse(totalLine, a.yes)
        }
    }

    @Test fun `missing item or competing selected products marks what unknown`() {
        val missing = read(page(text(3, "Total USD 12 every 2 months", 420), button()))
        assertEquals(BUY, missing.deed)
        assertTrue(Part.WHAT in missing.unknown)
        assertFalse(missing.yes)

        val competing = read(page(
            Row(2, Kind.CHECKBOX, "Tea × 1", selected = true, box = Box(40, 300, 1000, 380)),
            Row(4, Kind.CHECKBOX, "Coffee × 1", selected = true, box = Box(40, 400, 1000, 480)),
            text(3, "Total USD 12 every 2 months", 520),
            button(),
        ))
        assertEquals(BUY, competing.deed)
        assertTrue(Part.WHAT in competing.unknown)
        assertFalse(competing.yes)
    }

    @Test fun `renewal or free trial keeps the card manual`() {
        for (extra in listOf("Renews at USD 9/month", "Free trial")) {
            val phone = page(text(2, "Tea × 1", 300), text(3, "Total USD 12 every 2 months", 420), text(4, extra, 540), button())
            val a = read(phone)
            assertFalse(extra, a.yes)
            val checked = Gate.riskPrompt(Step("do" to "click", "id" to 1), phone)!!.checked(a)
            assertEquals(extra, Event.Hold.Action.NONE, checked.action)
        }
    }

    @Test fun `changing delivery interval from 2 months to 3 months asks again and does not press on refusal`() = runBlocking {
        val total = text(3, "Total USD 12 every 2 months", 420)
        val phone = page(text(2, "Tea × 1", 300), total, button())
        val holds = mutableListOf<Event.Hold>()
        val result = withTimeout(5000) {
            Pilot(phone, phone, { null }, { null }, { hold ->
                holds += hold
                if (holds.size == 1) {
                    phone.replace(total.copy(label = "Total USD 12 every 3 months"))
                    true
                } else {
                    false
                }
            }).run("press subscribe & save")
        }
        assertEquals(Status.DECLINED, result.status)
        assertEquals(2, holds.size)
        assertNotEquals(holds.first().asked, holds.last().asked)
        assertEquals("2 months", holds.first().asked?.total?.per)
        assertEquals("3 months", holds.last().asked?.total?.per)
        assertFalse(holds.first().again)
        assertTrue(holds.last().again)
        assertTrue(phone.did.isEmpty())
    }
}
