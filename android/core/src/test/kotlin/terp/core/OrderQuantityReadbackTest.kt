package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Deed.BUY
import terp.core.Asked.Part.TOTAL

class OrderQuantityReadbackTest {
    private fun button(label: String, id: Int = 1) = Row(id, Kind.BUTTON, label, box = Box(900, 1700, 1060, 1800))
    private fun text(id: Int, label: String, top: Int = 300) = Row(id, Kind.TEXT, label, box = Box(40, top, 1000, top + 80))
    private fun page(vararg rows: Row, dialog: List<String>? = null) =
        FakePhone(rows.toList(), "Shop", "example.shop").also { it.dialog = dialog }

    private fun read(phone: FakePhone, id: Int = 1): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to id), seen, seen.row(id))!!
    }

    @Test fun `reads multiplication and Qty item captions alongside the order total`() {
        val a = read(page(text(2, "Tea × 1", 300), text(3, "Qty: 2 · Soup", 400), text(4, "Total USD 18", 500), button("Place order")))
        assertEquals(BUY, a.deed)
        assertEquals(listOf("Tea × 1", "Qty: 2 · Soup"), a.things)
        assertEquals("18 USD", a.total.toString())
        assertTrue(a.yes)
    }

    @Test fun `renders cart quantities in the checked prompt without duplicating dialog lines`() {
        val step = Step("do" to "click", "id" to 1)
        val plain = page(text(2, "Tea × 1", 300), text(3, "Qty: 2 · Soup", 400), text(4, "Total USD 18", 500), button("Place order"))
        val plainAsked = read(plain)
        val plainQuestion = Gate.riskPrompt(step, plain)!!.checked(plainAsked).render(Line::toString)
        assertTrue(plainQuestion, plainQuestion.lines().containsAll(plainAsked.things))
        assertEquals(1, plainQuestion.lines().count { it == "Tea × 1" })
        assertEquals(1, plainQuestion.lines().count { it == "Qty: 2 · Soup" })

        val withDialog = page(
            text(2, "Tea × 1", 300),
            text(3, "Qty: 2 · Soup", 400),
            text(4, "Total USD 18", 500),
            button("Place order"),
            dialog = listOf("Confirm order?", "Tea × 1", "Place order", "Cancel"),
        )
        val a = read(withDialog)
        val q = Gate.riskPrompt(step, withDialog)!!.checked(a).render(Line::toString)
        assertTrue(q, q.lines().containsAll(a.things))
        assertEquals(1, q.lines().count { it == "Tea × 1" })
        assertEquals(1, q.lines().count { it == "Qty: 2 · Soup" })
    }

    @Test fun `ignores zero bare summary and discount lines`() {
        for (line in listOf("Qty: 0 · Tea", "Qty: 2", "Total items 3", "Save USD 5")) {
            val a = read(page(text(2, "Tea × 1", 300), text(3, line, 400), text(4, "Total USD 18", 500), button("Place order")))
            assertFalse(line, line in a.things)
            assertEquals("18 USD", a.total.toString())
        }
        val control = read(page(
            text(2, "Tea × 1", 300),
            Row(3, Kind.BUTTON, "Qty: 2 · Soup", box = Box(40, 400, 1000, 480)),
            Row(4, Kind.CHECKBOX, "Qty: 3 · Bread", selected = false, box = Box(40, 490, 1000, 560)),
            text(5, "Total USD 18", 600),
            button("Place order"),
        ))
        assertEquals(listOf("Tea × 1"), control.things)
    }

    @Test fun `ignores quantity text in editable notes fields and secret rows`() {
        val cases = listOf(
            Row(3, Kind.FIELD, "Notes", "Qty: 4 · Juice", box = Box(40, 400, 1000, 480)),
            Row(3, Kind.AREA, "Delivery notes", "Qty: 4 · Juice", box = Box(40, 400, 1000, 480)),
            Row(3, Kind.FIELD, "Qty: 4 · Juice", "", box = Box(40, 400, 1000, 480)),
            Row(3, Kind.TEXT, "Qty: 4 · Juice", secret = true, box = Box(40, 400, 1000, 480)),
        )
        for (row in cases) {
            val a = read(page(text(2, "Tea × 1", 300), row, text(4, "Total USD 18", 500), button("Place order")))
            assertFalse(row.toString(), "Qty: 4 · Juice" in a.things)
        }
    }

    @Test fun `keeps price selection separate when a quantity caption has no price`() {
        val a = read(page(text(2, "Qty: 2 · Soup", 300), button("Place order")))
        assertEquals(listOf("Qty: 2 · Soup"), a.things)
        assertNull(a.total)
        assertEquals(setOf(TOTAL), a.unknown)
        assertFalse(a.yes)
    }

    @Test fun `requires a fresh review when a cart quantity changes at the same total`() = runBlocking {
        val soup = text(3, "Qty: 2 · Soup", 400)
        val phone = page(text(2, "Tea × 1", 300), soup, text(4, "Total USD 18", 500), button("Place order"))
        val holds = mutableListOf<Event.Hold>()
        val result = withTimeout(5000) {
            Pilot(phone, phone, { null }, { null }, { hold ->
                holds += hold
                if (holds.size == 1) {
                    phone.replace(soup.copy(label = "Qty: 3 · Soup"))
                    true
                } else {
                    false
                }
            }).run("press Place order")
        }
        assertEquals(Status.DECLINED, result.status)
        assertEquals(2, holds.size)
        assertFalse(holds.first().again)
        assertTrue(holds.first().question, "Qty: 2 · Soup" in holds.first().question)
        assertTrue(holds.last().question, holds.last().again && "Qty: 3 · Soup" in holds.last().question)
        assertEquals("18 USD", holds.last().asked!!.total.toString())
        assertTrue(phone.did.isEmpty())
    }
}
