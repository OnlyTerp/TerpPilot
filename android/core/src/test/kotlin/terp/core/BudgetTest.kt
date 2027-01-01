package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class BudgetTest {
    private class Scripted(private val reply: String) : Brain {
        override val name = "Scripted"
        override val room = 9000
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String =
            reply.also(onText)
    }

    private fun approvalCard(goal: String, vararg rows: Row, app: String = "Shop", pack: String = "example.shop"): Event.Hold = runBlocking {
        val phone = FakePhone(rows.toList(), app, pack)
        val holds = mutableListOf<Event.Hold>()
        val brain = Scripted("""{"do":"click","id":1}{"do":"done","expect":[{"shows":"Done"}]}""")
        withTimeout(5000) {
            Pilot(phone, phone, { brain }, { null }, { holds += it; false }).run(goal)
        }
        holds.single()
    }

    @Test fun totalExceedingUnderTwentyLimitWarnsAndPreservesApprovalYes() {
        val hold = approvalCard(
            "Order dinner under $20",
            Row(1, Kind.BUTTON, "Place order"),
            Row(2, Kind.TEXT, "Total $31.43"),
        )
        assertTrue(hold.question, hold.question.startsWith("Over your limit of $20\n"))
        assertTrue(hold.asked!!.yes)
        assertEquals(Event.Hold.Action.ORDER, hold.action)
        assertEquals("$31.43", hold.asked!!.total.toString())
    }

    @Test fun totalWithinUnderTwentyLimitDoesNotWarn() {
        val under = approvalCard(
            "Order dinner under $20",
            Row(1, Kind.BUTTON, "Place order"),
            Row(2, Kind.TEXT, "Total $19.99"),
        )
        assertFalse(under.question, "Over your limit" in under.question)
        assertTrue(under.asked!!.yes)

        val exact = approvalCard(
            "Order dinner under $20",
            Row(1, Kind.BUTTON, "Place order"),
            Row(2, Kind.TEXT, "Total $20.00"),
        )
        assertFalse(exact.question, "Over your limit" in exact.question)
        assertTrue(exact.asked!!.yes)
    }

    @Test fun spokenDollarsLimitWarnsOnThousandsTotal() {
        val hold = approvalCard(
            "Book a flight for no more than 800 dollars",
            Row(1, Kind.BUTTON, "Book now"),
            Row(2, Kind.TEXT, "Flight to Sydney"),
            Row(3, Kind.TEXT, "Total $1,400"),
        )
        assertTrue(hold.question, hold.question.startsWith("Over your limit of $800\n"))
        assertTrue(hold.asked!!.yes)
        assertEquals("$1400", hold.asked!!.total.toString())
    }

    @Test fun differentCurrencyDoesNotWarnOrCrash() {
        val symbolLimit = approvalCard(
            "Order dinner under $20",
            Row(1, Kind.BUTTON, "Place order"),
            Row(2, Kind.TEXT, "Total €31.43"),
        )
        assertFalse(symbolLimit.question, "Over your limit" in symbolLimit.question)
        assertTrue(symbolLimit.asked!!.yes)

        val codeLimit = approvalCard(
            "Order dinner under 20 USD",
            Row(1, Kind.BUTTON, "Place order"),
            Row(2, Kind.TEXT, "Total €31.43"),
        )
        assertFalse(codeLimit.question, "Over your limit" in codeLimit.question)
        assertTrue(codeLimit.asked!!.yes)
    }

    @Test fun limitWrittenOnPageNotSpokenByUserIsIgnored() {
        val hold = approvalCard(
            "Place the order",
            Row(1, Kind.BUTTON, "Place order"),
            Row(2, Kind.TEXT, "Total $31.43"),
            Row(3, Kind.TEXT, "Keep order under $20"),
        )
        assertFalse(hold.question, "Over your limit" in hold.question)
        assertTrue(hold.asked!!.yes)
        assertEquals("$31.43", hold.asked!!.total.toString())
    }

    @Test fun recurringPriceAboveLimitWarnsAndIncludesPeriod() {
        val direct = approvalCard(
            "Get the music plan under $20",
            Row(1, Kind.BUTTON, "Buy now"),
            Row(2, Kind.TEXT, "$25 a month"),
            app = "Music",
            pack = "example.music",
        )
        assertTrue(direct.question, direct.question.startsWith("Over your limit of $20 ($25 a month)\n"))
        assertTrue(direct.asked!!.yes)
        assertEquals("$25 / month", direct.asked!!.total.toString())

        val afterTrial = approvalCard(
            "Get the music plan under $20",
            Row(1, Kind.BUTTON, "Subscribe"),
            Row(2, Kind.TEXT, "Total today $0.00"),
            Row(3, Kind.TEXT, "Then $25 a month"),
            app = "Music",
            pack = "example.music",
        )
        assertTrue(afterTrial.question, afterTrial.question.startsWith("Over your limit of $20 ($25 a month)\n"))
    }
}
