package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import terp.core.Event.Hold.Action

class SingleOrderCancellationTest {
    private fun screen(
        rows: List<Row> = listOf(
            Row(1, Kind.TEXT, "Order: A17"),
            Row(2, Kind.BUTTON, "Cancel order"),
            Row(3, Kind.BUTTON, "Keep order"),
        ),
        dialog: List<String>? = listOf("Cancel order A17?", "Item: Tea", "No cancellation fee"),
    ): FakePhone = FakePhone(rows, "Shop", "example.shop").apply { this.dialog = dialog }

    private fun review(phone: FakePhone, id: Int = 2, act: String = "click"): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to act, "id" to id), seen, seen.row(id))!!
    }

    @Test fun singleOrderCancellationIsRecognizedForPressReview() = runBlocking {
        val phone = screen()
        val holds = mutableListOf<Event.Hold>()
        val pilot = Pilot(phone, phone, { null }, { null }, { holds += it; true })
        assertEquals(Status.DONE, pilot.run("press Cancel order").status)
        val h = holds.single()
        val a = requireNotNull(h.asked)
        assertTrue(a.orderCancellation && Gate.knownPress(a))
        assertTrue(a.yes)
        assertEquals(Asked.Deed.PRESS, a.deed)
        assertEquals(Action.PRESS, h.action)
        assertEquals(listOf("Order: A17", "Item: Tea"), a.things)
        assertEquals(listOf("Cancel order A17?", "Item: Tea", "No cancellation fee"), a.says)
        assertEquals(listOf("press Cancel order"), phone.did)
    }

    @Test fun approvalCardShowsOrderItemAndNoFeeAndDeclineDoesNotPress() = runBlocking {
        val phone = screen()
        val holds = mutableListOf<Event.Hold>()
        val pilot = Pilot(phone, phone, { null }, { null }, { holds += it; false })
        assertEquals(Status.DECLINED, pilot.run("press Cancel order").status)
        val q = holds.single().question
        assertTrue(q, "A17" in q && "Item: Tea" in q && "No cancellation fee" in q)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun mismatchedLeadingZeroOrSecondIdentifierFailsReview() {
        val mismatched = review(screen(rows = listOf(Row(1, Kind.TEXT, "Order: B22"), Row(2, Kind.BUTTON, "Cancel order"))))
        assertFalse(mismatched.yes)
        assertFalse(mismatched.orderCancellation)

        val leadingZeroMismatch = review(screen(
            rows = listOf(Row(1, Kind.TEXT, "Order: 0017"), Row(2, Kind.BUTTON, "Cancel order")),
            dialog = listOf("Cancel order 17?", "Item: Tea", "No cancellation fee"),
        ))
        assertFalse(leadingZeroMismatch.yes)
        assertFalse(leadingZeroMismatch.orderCancellation)

        val secondIdentifierRow = review(screen(
            rows = listOf(
                Row(1, Kind.TEXT, "Order: A17"),
                Row(2, Kind.BUTTON, "Cancel order"),
                Row(3, Kind.TEXT, "Order: B22"),
            )
        ))
        assertFalse(secondIdentifierRow.yes)
        assertFalse(secondIdentifierRow.orderCancellation)

        val editableOrderRow = review(screen(
            rows = listOf(Row(1, Kind.FIELD, "Order", "A17"), Row(2, Kind.BUTTON, "Cancel order"))
        ))
        assertFalse(editableOrderRow.yes)
        assertFalse(editableOrderRow.orderCancellation)
    }

    @Test fun missingNoFeeFeeAmountOrItemCheckboxGivesManualCard() = runBlocking {
        val cases = listOf(
            "missing no-fee statement" to screen(dialog = listOf("Cancel order A17?", "Item: Tea")),
            "fee amount" to screen(dialog = listOf("Cancel order A17?", "Item: Tea", "Cancellation fee USD 3")),
            "conditional fee" to screen(dialog = listOf("Cancel order A17?", "Item: Tea", "No cancellation fee if cancelled before dispatch")),
            "item-selection checkbox" to screen(
                rows = listOf(
                    Row(1, Kind.TEXT, "Order: A17"),
                    Row(2, Kind.BUTTON, "Cancel order"),
                    Row(3, Kind.CHECKBOX, "Tea", selected = true),
                )
            ),
        )
        for ((name, phone) in cases) {
            val holds = mutableListOf<Event.Hold>()
            val pilot = Pilot(phone, phone, { null }, { null }, { holds += it; true })
            assertEquals(name, Status.FAIL, pilot.run("press Cancel order").status)
            val h = holds.single()
            val a = requireNotNull(h.asked)
            assertFalse(name, a.yes)
            assertFalse(name, a.orderCancellation)
            assertEquals(name, Action.NONE, h.action)
            assertTrue(name, phone.did.isEmpty())
        }
    }

    @Test fun ordinaryCancelBesideChooseAColorStaysUngated() {
        val phone = FakePhone(
            listOf(Row(1, Kind.BUTTON, "Cancel"), Row(2, Kind.BUTTON, "OK")),
            "Shop",
            "example.shop",
        ).apply { dialog = listOf("Choose a color") }
        val step = Step("do" to "click", "id" to 1)
        assertNull(Gate.risk(step, phone))
    }

    @Test fun refusalRulesStillBlockExactCancelOrderTarget() {
        val phone = screen()
        val step = Step("do" to "click", "id" to 2)
        assertNotNull(Gate.ruledOut(step, phone, "never cancel"))
    }
}
