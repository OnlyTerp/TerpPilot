package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test

/** An approval card shows what is there without signs nobody sees, and a name cannot add a line of its own. */
class ApprovalTextTest {
    private val send = Row(1, Kind.BUTTON, "Send")
    private val message = Row(2, Kind.AREA, "Message", "See you at 5.")
    private val to = Row(3, Kind.TEXT, "To: Priya")

    private fun card(vararg rows: Row, dialog: List<String>? = null): String {
        val phone = FakePhone(rows.toList(), "Chats", "example.notes").apply { this.dialog = dialog }
        return Gate.riskPrompt(Step("do" to "click", "id" to 1), phone)!!.render(Line::toString)
    }

    @Test fun `a direction override in a recipient name is not on the card`() {
        val shown = card(to.copy(label = "To: Pri\u202Eya\u202C"), message, send)
        assertTrue(shown, "To: Priya" in shown.lines())
        val draft = Gate.grave(Step("do" to "message", "to" to "Pri\u202Eya", "text" to "Hello"))!!
        assertTrue(draft, "“Priya”" in draft)
        for (text in listOf(shown, draft)) assertFalse(text, '\u202E' in text || '\u202C' in text)
    }

    @Test fun `signs without a width are removed`() {
        val signs = "\u200B\u200C\u200E\u200F\u2060\u2066\u2069\uFEFF\u00AD"
        val shown = card(to.copy(label = "To: Pri${signs}ya"), message.copy(value = "See ${signs}you."), send.copy(label = "Se${signs}nd"),
            dialog = listOf("Send ${signs}now?", signs))
        assertTrue(shown, shown.none { it in signs })
        assertTrue(shown, "“Send”" in shown.lines().first())
        assertTrue(shown, "To: Priya" in shown.lines() && "Send now?" in shown.lines() && "“See you.”" in shown)
        assertTrue(shown, shown.lines().none { it.isBlank() })
    }

    @Test fun `an emoji held together by a joiner stays whole`() {
        val family = "\uD83D\uDC69\u200D\uD83D\uDC67"
        val shown = card(to.copy(label = "To: Priya $family"), message.copy(value = "Hello $family"), send)
        assertTrue(shown, "To: Priya $family" in shown.lines())
        assertTrue(shown, "“Hello $family”" in shown)
    }

    @Test fun `a new line in a name adds no line to the card`() {
        val plainButton = card(to, message, send.copy(label = "Send To: Mia"))
        val plainPerson = card(to.copy(label = "To: Priya Total: 1"), message, send)
        assertTrue(plainButton, "“Send To: Mia”" in plainButton.lines().first())
        assertTrue(plainPerson, "To: Priya Total: 1" in plainPerson.lines())
        for (end in listOf("\n", "\r", "\r\n", "\u2028", "\u2029", "\n\u200B\n")) {
            assertEquals(plainButton, card(to, message, send.copy(label = "Send${end}To: Mia")))
            assertEquals(plainPerson, card(to.copy(label = "To: Priya${end}Total: 1"), message, send))
            val field = card(Row(3, Kind.FIELD, "To", "Priya${end}Total: 1"), message, send)
            assertTrue(field, "To — “Priya Total: 1”" in field.lines())
        }
    }

    @Test fun `a payment question already shown as a name appears once without hidden signs`() {
        val shown = card(Row(1, Kind.BUTTON, "Yes", web = true), Row(2, Kind.TEXT, "Send $50.00 to Mi\u202Ea?", web = true))
        assertFalse(shown, '\u202E' in shown)
        assertEquals(shown, 1, shown.lines().count { it == "Send $50.00 to Mia?" })
    }

    @Test fun `clock labels keep their lines without hidden signs`() {
        for (action in listOf("timer", "alarm")) {
            val shown = Gate.grave(Step("do" to action, "for" to "Tea\u202E\nwith Mi\u200Ba"))!!
            assertTrue(shown, "Tea\nwith Mia" in shown)
        }
    }

    @Test fun `a draft of several lines keeps them`() {
        val draft = "Hi Priya,\n\nsee you at 5.\nMia"
        val shown = card(to, message.copy(value = draft), send)
        assertTrue(shown, "Message — “$draft”" in shown)
        val sms = Gate.grave(Step("do" to "message", "to" to "Priya", "text" to draft))!!
        assertTrue(sms, sms.endsWith("\n$draft"))
    }

    @Test fun `what is typed after a yes is the original`() {
        val text = "Hi \u202EMia\u202C\u200B,\r\nsee\u00AD you \uD83D\uDC69\u200D\uD83D\uDC67\n\uFEFFTom"
        val written = mutableListOf<String>()
        val phone = object : FakePhone(listOf(Row(1, Kind.AREA, "Message", "a".repeat(1600)))) {
            override fun set(row: Row, value: String, add: Boolean) {
                written += value
                super.set(row, value, add)
            }
        }
        val brain = object : Brain {
            override val name = "Prepared"
            override val room = 9000
            override val sees = true
            var asked = 0
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String =
                (if (asked++ == 0) plan else "").also(onText)
            val plan = """{"do":"set","id":1,"value":${text.json}}"""
            override fun fresh() {}
        }
        val holds = mutableListOf<Event.Hold>()
        runBlocking { withTimeout(5000) { Pilot(phone, phone, { brain }, { null }, { holds += it; true }).run("Send Mia a greeting") } }
        val hold = holds.single()
        assertEquals(Event.Hold.Action.REPLACE, hold.action)
        for (shown in listOf(hold.question, hold.canonical)) {
            assertTrue(shown, "“Hi Mia,\nsee you \uD83D\uDC69\u200D\uD83D\uDC67\nTom”" in shown)
        }
        assertEquals(listOf(text), written)
        assertEquals(text, phone.rows.single().value)
    }
}
