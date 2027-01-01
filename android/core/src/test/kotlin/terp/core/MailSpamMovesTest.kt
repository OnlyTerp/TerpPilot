package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

/** Moving a mail into or out of spam takes it away from where somebody looks for it, and teaches the mail app about its sender. */
class MailSpamMovesTest {
    private val names = listOf("Move to spam", "Move to junk", "Mark as not spam", "Not spam", "Not junk", "Ignore conversation")
    private val packs = listOf("example.mail", "com.google.android.gm", "com.microsoft.office.outlook", "com.samsung.android.email.provider", "com.fsck.k9")
    private val mail = Row(2, Kind.ROW, "Priya, Lunch on Friday", selected = true)
    private val other = Row(3, Kind.ROW, "Tom, Holiday photos", selected = false)
    private val subject = Row(4, Kind.TEXT, "Lunch on Friday", code = "example.mail:id/subject_view")
    private val click = Step("do" to "click", "id" to 1)

    private fun phone(name: String, vararg rows: Row, pack: String = "example.mail", kind: Kind = Kind.BUTTON) =
        FakePhone(listOf(Row(1, kind, name)) + rows, "Mail", pack)
    private fun asks(phone: FakePhone) = Gate.risk(click, phone) != null
    private fun asked(phone: FakePhone, step: Step = click) = Seen.read(phone, phone.width, phone.height).let { Facts.read(step, it, it.row(1))!! }
    private fun card(phone: FakePhone) = Gate.riskPrompt(click, phone)!!.checked(asked(phone)).render(Line::toString)

    @Test fun `the six names ask in a mail app`() {
        for (name in names) {
            for (pack in packs) assertTrue("$name $pack", asks(phone(name, pack = pack)))
            for (kind in listOf(Kind.ROW, Kind.MENU)) assertTrue("$name $kind", asks(phone(name, mail, kind = kind)))
            assertTrue(name, asks(phone(name.uppercase(), mail)))
        }
    }

    @Test fun `with one selected mail there is a yes and the card names it`() {
        for (name in names) for (pack in packs) {
            val phone = phone(name, mail, other, pack = pack)
            val asked = asked(phone)
            assertTrue("$name $pack", asked.yes)
            assertEquals(name, asked.word)
            assertEquals(listOf("Priya, Lunch on Friday"), asked.things)
            val card = card(phone)
            assertTrue(card, name in card && "Priya, Lunch on Friday" in card)
            assertFalse(card, "Holiday photos" in card)
        }
    }

    @Test fun `the subject of the open mail does as well`() {
        for (name in names) {
            val phone = phone(name, subject, Row(5, Kind.TEXT, "Invoice for $20", web = true), Row(6, Kind.TEXT, "To: Mia"))
            val asked = asked(phone)
            assertTrue(name, asked.yes)
            assertEquals(listOf("Lunch on Friday"), asked.things)
            assertNull(asked.total)
            assertTrue(asked.to.isEmpty())
            assertTrue(card(phone), "Lunch on Friday" in card(phone))
        }
    }

    @Test fun `every selected mail is named`() {
        val phone = phone("Move to spam", mail, other.copy(selected = true), Row(5, Kind.TEXT, "2 selected"))
        assertTrue(asked(phone).yes)
        assertEquals(listOf("Priya, Lunch on Friday", "Tom, Holiday photos"), asked(phone).things)
        assertTrue("Holiday photos" in card(phone))
    }

    @Test fun `without a mail that can be read there is no yes`() {
        for (name in names) {
            assertFalse(name, asked(phone(name)).yes)
            assertFalse(name, asked(phone(name, mail.copy(selected = false), other)).yes)
            assertFalse(name, asked(phone(name, Row(2, Kind.ROW, "Inbox, 3 unread", selected = true))).yes)
            assertFalse(name, asked(phone(name, mail.copy(label = ""))).yes)
            assertFalse(name, asked(phone(name, subject.copy(label = "(no subject)"))).yes)
            // What a mail says about itself is no proof of which one is open.
            assertFalse(name, asked(phone(name, Row(4, Kind.TEXT, "Subject: Lunch on Friday"))).yes)
            assertFalse(name, asked(phone(name, subject.copy(web = true))).yes)
        }
    }

    @Test fun `no yes where it could be another mail or more of them`() {
        val name = "Move to spam"
        for (rows in listOf(
            listOf(mail, Row(5, Kind.TEXT, "12 selected")),
            listOf(mail, Row(5, Kind.TEXT, "12", code = "action_bar_title")),
            listOf(mail, Row(5, Kind.CHECKBOX, "Select all", selected = true)),
            listOf(mail, Row(5, Kind.BUTTON, name)),
            listOf(mail, subject.copy(label = "Holiday photos")),
            listOf(subject, subject.copy(id = 5, label = "Holiday photos"))))
            assertFalse(rows.toString(), asked(phone(name, *rows.toTypedArray())).yes)
        assertFalse(asked(phone(name, mail).apply { partial = true }).yes)
        assertFalse(asked(phone(name, mail).apply { dialog = listOf("Move all 40 mails?") }).yes)
        assertFalse(asked(phone(name, mail).apply { title = "12" }).yes)
        for (act in listOf("hold", "point", "swipe")) assertFalse(act, asked(phone(name, mail), Step("do" to act, "id" to 1)).yes)
        for (row in listOf(Row(1, Kind.BUTTON, name, hint = "Delete"), Row(1, Kind.BUTTON, name, code = "unsubscribe_block_contact"),
            Row(1, Kind.BUTTON, name, enabled = false)))
            assertFalse(row.toString(), asked(FakePhone(listOf(row, mail), "Mail", "example.mail")).yes)
        // The star on the mail itself is no second mail, and a code that says the same is no other action.
        assertTrue(asked(phone(name, mail, subject, Row(5, Kind.CHECKBOX, "Starred", selected = true))).yes)
        assertTrue(asked(FakePhone(listOf(Row(1, Kind.BUTTON, name, code = "report_spam"), mail), "Mail", "example.mail")).yes)
    }

    @Test fun `folders and refusals stay free`() {
        for (name in listOf("Spam", "Junk", "Ignore", "Move to inbox")) for (pack in packs) for (rows in listOf(emptyList(), listOf(mail), listOf(subject)))
            assertFalse("$name $pack", asks(phone(name, *rows.toTypedArray(), pack = pack)))
    }

    @Test fun `other apps behave as before`() {
        for (pack in listOf("example.notes", "example.voicemail")) for (name in names) {
            val phone = phone(name, mail, pack = pack)
            assertFalse("$name $pack", asks(phone))
            assertFalse("$name $pack", asked(phone).yes)
        }
    }

    @Test fun `one yes presses it once and a no leaves it alone`() = runBlocking {
        val phone = phone("Move to spam", mail)
        val cards = mutableListOf<Event.Hold>()
        var yes = false
        val pilot = Pilot(phone, phone, { null }, { null }, { cards += it; yes }, {})
        pilot.run("press Move to spam")
        assertTrue(phone.did.isEmpty())
        yes = true
        pilot.run("press Move to spam")
        assertEquals(listOf("press Move to spam"), phone.did)
        assertEquals(2, cards.size)
        assertTrue(cards.all { "Priya, Lunch on Friday" in it.question && it.asked?.yes == true })
    }
}
