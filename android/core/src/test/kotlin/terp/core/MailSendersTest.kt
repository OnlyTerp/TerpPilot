package terp.core

import org.junit.Assert.*
import org.junit.Test

class MailSendersTest {
    private val step = Step("do" to "click", "id" to 1)
    private fun button(label: String) = Row(1, Kind.BUTTON, label)
    private fun text(id: Int, label: String, code: String = "") = Row(id, Kind.TEXT, label, code = code)
    private fun mail(vararg rows: Row, dialog: List<String>? = null, title: String = "Mail", pack: String = "com.google.android.gm") =
        FakePhone(rows.toList(), "Mail", pack).also { it.dialog = dialog; it.title = title }

    private fun read(phone: FakePhone, act: String = "click"): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to act, "id" to 1), seen, seen.row(1))!!
    }
    /** The question is always there, with or without a yes. */
    private fun card(phone: FakePhone): String = Gate.riskPrompt(step, phone)!!.checked(read(phone)).render(Line::toString)

    private fun named(sender: String, phone: FakePhone) {
        val asked = read(phone)
        assertTrue(asked.toString(), asked.yes)
        assertEquals(listOf(sender), asked.things)
        assertEquals(Asked.Deed.PRESS, asked.deed)
        assertTrue(card(phone), sender in card(phone).lines())
        assertEquals(Event.Hold.Action.PRESS, Gate.riskPrompt(step, phone)!!.checked(asked).action)
    }
    private fun refused(phone: FakePhone) {
        val asked = read(phone)
        assertFalse(asked.toString(), asked.yes)
        assertEquals(setOf(Asked.Part.WHAT), asked.unknown)
        assertTrue(card(phone), asked.byHand in card(phone))
    }

    @Test fun `the app's own question names the sender`() {
        val question = listOf("Unsubscribe from Example News?")
        named("Example News", mail(button("Unsubscribe"), Row(2, Kind.BUTTON, "Cancel"), dialog = question))
        named("Tom", mail(button("Block sender"), dialog = listOf("Block “Tom”?", "New messages from them go to spam.")))
        named("Tom", mail(button("Unblock sender"), dialog = listOf("Do you want to unblock Tom?")))
        // Another deed, two names, a price, and words that do something else as well.
        for (lines in listOf(listOf("Block Example News?"), listOf("Unsubscribe from Example News?", "Unsubscribe from Other News?"),
            listOf("Unsubscribe from Example News?", "You pay $5 now."), listOf("Unsubscribe from Example News and delete all messages?")))
            refused(mail(button("Unsubscribe"), dialog = lines))
        refused(mail(button("Unsubscribe"), dialog = question).also { it.partial = true })
        refused(mail(button("Unsubscribe").copy(enabled = false), dialog = question))
        refused(mail(button("Unsubscribe"), Row(2, Kind.AREA, "Message", "Hello"), dialog = question))
        refused(mail(button("Unsubscribe"), Row(2, Kind.FIELD, "Password", secret = true), dialog = question))
        assertFalse(read(mail(button("Unsubscribe"), dialog = question), "hold").yes)
        for (pack in listOf("example.notes", "com.example.voicemail")) refused(mail(button("Unsubscribe"), dialog = question, pack = pack))
    }

    @Test fun `the control itself names who is blocked`() {
        named("Tom", mail(button("Block “Tom”")))
        named("Tom", mail(button("Block Tom"), pack = "com.microsoft.office.outlook"))
        named("news@example.com", mail(button("Block news@example.com"), pack = "com.fsck.k9"))
        for (label in listOf("Block images", "Block Images", "Block this sender", "Block All", "Block Tom and report spam")) refused(mail(button(label)))
        refused(mail(button("Block “Tom”"), dialog = listOf("Block Anna?")))
    }

    @Test fun `the head of the open mail names the sender`() {
        val body = Row(5, Kind.TEXT, "From: boss@example.org", web = true)
        named("news@example.com", mail(text(2, "Weekly news"), button("Unsubscribe"), text(3, "From: news@example.com"), text(4, "To: mia@example.com"), body))
        named("news@example.com", mail(text(2, "Weekly news"), text(3, "From: news@example.com"), button("Block sender"), title = "Weekly news"))
        // The app's own name for the line counts more than where it stands.
        named("news@example.com", mail(text(2, "Weekly news"), text(3, "Example News"), text(4, "From: news@example.com", "from_line"), button("Unsubscribe"),
            text(5, "From: boss@example.org")))
    }

    @Test fun `without a readable sender there is no yes`() {
        refused(mail(button("Unsubscribe")))
        refused(mail(text(2, "Weekly news"), text(3, "From: me"), button("Block sender")))
        refused(mail(button("Unsubscribe"), dialog = listOf("Unsubscribe from this mailing list?")))
        refused(mail(button("Block sender"), dialog = listOf("Block this sender?")))
        // Two mails of a conversation.
        refused(mail(text(2, "From: news@example.com"), button("Unsubscribe"), text(3, "From: tom@example.com")))
    }

    @Test fun `a link on a web page still asks and has no yes`() {
        val link = Row(1, Kind.LINK, "Unsubscribe", url = "https://example.com/unsubscribe?id=12345", web = true)
        val head = text(2, "From: news@example.com")
        for (row in listOf(link, link.copy(url = ""), link.copy(kind = Kind.BUTTON, url = ""), link.copy(web = false))) {
            assertNotNull(Gate.riskPrompt(step, mail(head, row)))
            refused(mail(head, row))
        }
    }

    @Test fun `a From line in the text of the mail does not count`() {
        val head = arrayOf(text(2, "Weekly news"), text(3, "Example News"), text(4, "to me"), button("Unsubscribe"))
        refused(mail(*head, text(5, "From: boss@example.org")))
        refused(mail(*head, Row(5, Kind.TEXT, "From: boss@example.org", web = true)))
        refused(mail(text(2, "Weekly news"), button("Unsubscribe"), text(5, "Hello Mia\nFrom: boss@example.org\nSee you")))
        refused(mail(text(2, "Weekly news"), button("Unsubscribe"), text(5, "From: boss@example.org", "message_body")))
        refused(mail(text(2, "Example News"), button("Unsubscribe"), text(5, "From: boss@example.org"), title = "Weekly news"))
    }
}
