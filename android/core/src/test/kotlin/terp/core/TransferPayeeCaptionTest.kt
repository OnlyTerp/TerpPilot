package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Deed.PAY
import terp.core.Asked.Deed.SEND
import terp.core.Asked.Part.WHICH
import terp.core.Asked.Part.WHO
import terp.core.Asked.Who

class TransferPayeeCaptionTest {
    private val click = Step("do" to "click", "id" to 1)
    private val transfer = Row(1, Kind.BUTTON, "Transfer")
    private val payee = Row(2, Kind.TEXT, "Payee: North Clinic")
    private val total = Row(3, Kind.TEXT, "Total USD 20")

    private fun read(vararg rows: Row, known: String = ""): Pair<Asked, String> {
        val phone = FakePhone(rows.toList() + total + transfer, "Bank", "example.bank")
        val page = Seen.read(phone, phone.width, phone.height)
        val a = Facts.read(click, page, page.row(1), known)!!
        val q = Gate.riskPrompt(click, phone, known = known)!!.checked(a).render(Line::toString)
        return a to q
    }

    @Test fun `a read-only payee appears on the transfer question`() {
        val (a, q) = read(payee)
        assertEquals(listOf(Who("North Clinic")), a.to)
        assertEquals(PAY, a.deed)
        assertTrue(a.yes)
        assertTrue("Payee: North Clinic" in q)
        assertEquals(q, Gate.risk(click, FakePhone(listOf(payee, total, transfer), "Bank", "example.bank")))
    }

    @Test fun `a beneficiary can follow a full-width colon`() {
        val (a, q) = read(payee.copy(label = "Beneficiary：Harbor Library"))
        assertEquals("Harbor Library", a.to.single().name)
        assertTrue("Beneficiary：Harbor Library" in q)
    }

    @Test fun `a caption cannot fill an empty field even with an email address`() {
        val field = Row(4, Kind.FIELD, "Payee")
        for (caption in listOf(payee, payee.copy(label = "Payee: north@example.org"))) {
            val (a, _) = read(field, caption)
            assertTrue(WHO in a.unknown)
        }
    }

    @Test fun `only one caption and no conflicting destination`() {
        for (other in listOf(Row(4, Kind.TEXT, "Payee: Lake Clinic"), Row(4, Kind.TEXT, "To: Lake Clinic"),
            Row(4, Kind.FIELD, "Beneficiary", "Lake Clinic"), payee.copy(id = 4))) {
            val (a, _) = read(payee, other)
            assertFalse(a.yes)
        }
        val (a, _) = read(payee.copy(code = "payee"), Row(4, Kind.FIELD, "Payee", "North Clinic"))
        assertEquals(listOf(Who("North Clinic")), a.to)
    }

    @Test fun `a common name still needs a number`() {
        val (a, _) = read(payee.copy(label = "Payee: Sam"), known = "Sam, 202 555 0111\nSam, 202 555 0112")
        assertTrue(WHICH in a.unknown)
    }

    @Test fun `only a visible current payee counts`() {
        for (row in listOf(payee.copy(secret = true), payee.copy(label = "Previous payee: North Clinic"),
            payee.copy(kind = Kind.FIELD), payee.copy(label = "Payee: Select a payee"), payee.copy(label = "Payee: —"))) {
            val (a, q) = read(row)
            assertEquals(setOf(WHO), a.unknown)
            if (row.secret) assertFalse("North Clinic" in q)
        }
    }

    @Test fun `a message cannot name its recipient with a payee caption`() {
        val phone = FakePhone(listOf(payee, Row(4, Kind.FIELD, "Message", "Hello"), transfer.copy(label = "Send")))
        val page = Seen.read(phone, phone.width, phone.height)
        val a = Facts.read(click, page, page.row(1))!!
        assertEquals(SEND, a.deed)
        assertTrue(WHO in a.unknown)
    }
}
