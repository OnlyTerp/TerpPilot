package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Part.TOTAL

class TransferBalanceContextTest {
    private val step = Step("do" to "click", "id" to 1)
    private val balance = "Available balance: USD 500"

    private fun transfer(vararg extra: Row, amount: String = "USD 20", readout: String = balance) = FakePhone(
        listOf(Row(2, Kind.TEXT, "To: Harbor Library"), Row(3, Kind.FIELD, "Amount", amount),
            Row(4, Kind.TEXT, readout), *extra, Row(1, Kind.BUTTON, "Transfer")), "Bank", "example.bank")

    private fun read(phone: FakePhone): Asked {
        val page = Seen.read(phone, phone.width, phone.height)
        return Facts.read(step, page, page.row(1))!!
    }

    @Test fun `the question shows the entered transfer and the available balance`() {
        val phone = transfer()
        val asked = read(phone)
        assertEquals("20 USD", asked.total.toString())
        assertTrue(asked.yes)
        val question = Gate.riskPrompt(step, phone)!!.checked(asked).render(Line::toString)
        assertTrue(question, balance in question && "USD 20" in question)
        assertTrue(read(transfer(Row(5, Kind.TEXT, "Total USD 20"))).yes)
    }

    @Test fun `the balance cannot fill an empty amount`() {
        val asked = read(transfer(amount = ""))
        assertNull(asked.total)
        assertTrue(TOTAL in asked.unknown)
        assertFalse(asked.yes)
        assertFalse(read(transfer(Row(5, Kind.TEXT, "Total USD 20"), amount = "")).yes)
    }

    @Test fun `the amount must be one complete positive price with its own currency`() {
        for (amount in listOf("20", "500", "USD 0", "-USD 20", "USD 20 plus 2", "USD 20 or USD 25", "USD 20/month")) {
            assertFalse(amount, read(transfer(amount = amount)).yes)
        }
    }

    @Test fun `a fee or a different total still leaves the transfer unknown`() {
        for (label in listOf("Fee USD 2", "Total USD 22", "Converted amount EUR 20", "Converted amount USD 20")) {
            assertTrue(label, TOTAL in read(transfer(Row(5, Kind.TEXT, label))).unknown)
        }
        assertFalse(read(transfer(Row(5, Kind.TEXT, "Total USD 20"), Row(6, Kind.TEXT, "Fee USD 2"))).yes)
        assertFalse(read(transfer(Row(5, Kind.FIELD, "Amount", "USD 20"))).yes)
        assertFalse(read(transfer(Row(5, Kind.FIELD, "Memo", "Books"))).yes)
        assertFalse(read(transfer(Row(5, Kind.TEXT, "To: Harbor Cafe"))).yes)
    }

    @Test fun `only one standalone balance in the entered currency is context`() {
        for (price in listOf("EUR 500", "USD 500 plus USD 2", "USD 20 plus 2", "USD 500/month")) {
            assertFalse(price, read(transfer(readout = "Available balance: $price")).yes)
        }
        assertFalse(read(transfer(Row(5, Kind.TEXT, balance))).yes)
    }

    @Test fun `transfer history beside a balance is still navigation`() {
        val phone = FakePhone(listOf(Row(4, Kind.TEXT, balance), Row(1, Kind.BUTTON, "Transfer history")), "Bank", "example.bank")
        assertNull(Gate.risk(step, phone))
    }
}
