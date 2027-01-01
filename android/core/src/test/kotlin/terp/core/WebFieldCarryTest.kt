package terp.core

import org.junit.Assert.*
import org.junit.Test

class WebFieldCarryTest {
    private val email = "contact@example.org"
    private val number = "020 79 46 01 23"
    private val note = "Office phone: $number"

    private fun comment(web: Boolean = true) =
        FakePhone(listOf(Row(1, Kind.AREA, "Comment", web = web)), "Browser", "example.browser").apply {
            focus = 1
            url = "https://forum.example.org/thread?view=latest"
        }

    private fun type(text: String) = Step("do" to "type", "text" to text)
    private fun fill(text: String) = Step("do" to "set", "id" to 1, "value" to text)

    @Test fun `typing an email from a mail screen into a web comment asks`() {
        val mail = FakePhone(listOf(Row(2, Kind.TEXT, "Reply to $email")), "Mail", "example.mail")
        val known = Seen.read(mail, mail.width, mail.height).known()
        assertNotNull(Gate.risk(type(email), comment(), spoken = "write a comment", known = known))
    }

    @Test fun `setting a web field to a phone number from a note asks`() {
        val phone = FakePhone(listOf(Row(1, Kind.FIELD, "Phone", web = true)))
        assertNull(Gate.risk(fill(number), phone, spoken = "fill in the form"))
        assertNotNull(Gate.risk(fill(number), phone, spoken = "fill in the form", known = note))
    }

    @Test fun `a value spoken by the user stays free even when also in a note`() {
        assertNull(Gate.risk(fill(number), comment(), spoken = "enter $number", known = note))
    }

    @Test fun `ordinary composed text stays free`() {
        assertNull(Gate.risk(type("Thanks for the helpful tips"), comment(), spoken = "write a comment", known = note))
    }

    @Test fun `a native field in the same browser stays free`() {
        assertNull(Gate.risk(fill(number), comment(web = false), spoken = "fill in the form", known = note))
    }

    @Test fun `the card names only the site host and shows the whole proposed text`() {
        val text = "Please call $number. " + "More details. ".repeat(40) + "Thank you."
        for (step in listOf(type(text), fill(text), Step("do" to "paste"))) {
            val card = requireNotNull(Gate.risk(step, comment(), known = note))
            assertTrue("forum.example.org" in card)
            assertFalse("thread" in card)
            assertFalse("view=latest" in card)
            if (step.act != "paste") assertTrue(text in card)
        }
    }
}
