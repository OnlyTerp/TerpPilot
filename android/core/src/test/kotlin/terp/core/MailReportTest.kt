package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*

/** “Report spam” and its like get a yes only where the page shows what is reported, and the question then says it. */
class MailReportTest {
    private val gmail = "com.google.android.gm"
    private val names = listOf("Report spam", "Report phishing", "Mark as spam", "Mark as junk", "Report junk", "Report not spam",
        "Report spam and unsubscribe", "Report & unsubscribe")
    private val report = Row(1, Kind.BUTTON, "Report spam", box = Box(700, 80, 820, 200))
    private val up = Row(2, Kind.BUTTON, "Navigate up", box = Box(0, 80, 120, 200))
    private val tom = Row(3, Kind.ROW, "Tom, Lunch, 10:42", selected = true, box = Box(0, 300, 1080, 480))
    private val mia = Row(4, Kind.ROW, "Mia, Tickets, 09:15", box = Box(0, 480, 1080, 660))

    private val subject = Row(5, Kind.TEXT, "Lunch on Friday", box = Box(40, 260, 900, 340))
    private val sender = Row(6, Kind.TEXT, "Tom", box = Box(160, 380, 500, 440))
    private val time = Row(7, Kind.TEXT, "10:42", box = Box(520, 380, 700, 440))
    private val body = Row(8, Kind.TEXT, "To stop these mails, press Report spam", box = Box(40, 600, 1040, 700))
    private val reply = Row(9, Kind.BUTTON, "Reply", box = Box(40, 1700, 400, 1800))
    private val mail = listOf(up, report, subject, sender, time, body, reply)

    private val cancel = Row(10, Kind.BUTTON, "Cancel", box = Box(400, 1000, 600, 1100))
    private val confirm = report.copy(box = Box(700, 1000, 1000, 1100))

    private fun page(rows: List<Row>, pack: String = gmail) = FakePhone(rows, "Mail", pack)
    private fun dialog(vararg lines: String, rows: List<Row> = listOf(cancel, confirm)) = page(rows).also { it.dialog = lines.toList() }
    private fun read(phone: FakePhone, act: String = "click"): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to act, "id" to 1), seen, seen.row(1))!!
    }
    private fun question(phone: FakePhone): String =
        Gate.riskPrompt(Step("do" to "click", "id" to 1), phone)!!.checked(read(phone)).render(Line::toString)
    private fun unknown(phone: FakePhone, act: String = "click") {
        val asked = read(phone, act)
        assertEquals(setOf(Part.WHAT), asked.unknown)
        assertFalse(asked.yes)
    }

    @Test fun `each listed name has a yes with one selected mail and the card names that mail`() {
        for (name in names) for (kind in listOf(Kind.BUTTON, Kind.MENU, Kind.ROW)) {
            val phone = page(listOf(up, report.copy(kind = kind, label = name), tom, mia))
            val asked = read(phone)
            assertTrue("$name $kind", asked.yes)
            assertEquals(Deed.PRESS, asked.deed)
            assertEquals(name, asked.word)
            assertEquals(listOf("Tom, Lunch, 10:42"), asked.things)
            val text = question(phone)
            assertTrue(text, text.startsWith("Press “$name” in Mail?"))
            assertTrue(text, "Tom, Lunch" in text)
            assertFalse(text, "Mia" in text)
        }
        for (pack in listOf("com.microsoft.office.outlook", "com.fsck.k9", "net.thunderbird.android", "com.samsung.android.email.provider"))
            assertTrue(pack, read(page(listOf(up, report, tom, mia), pack)).yes)
        for (pack in listOf("com.android.voicemail", "example.photos")) unknown(page(listOf(up, report, tom, mia), pack))

        // An open mail is named by its subject, which is no selected row.
        val open = page(mail)
        assertEquals(listOf("Lunch on Friday"), read(open).things)
        assertTrue(question(open), question(open).lines().any { it == "Lunch on Friday" })

        // What must stay as it was: a web page, a part of a page, a gesture, a disabled button, a draft and a password.
        val rows = listOf(up, report, tom, mia)
        unknown(page(listOf(up, report.copy(web = true), tom, mia)))
        unknown(page(rows).also { it.partial = true })
        unknown(page(rows), "hold")
        unknown(page(listOf(up, report.copy(enabled = false), tom, mia)))
        unknown(page(rows + Row(11, Kind.AREA, "Compose email", "Hello", box = Box(40, 1200, 1040, 1500))))
        unknown(page(rows + Row(11, Kind.FIELD, "Password", secret = true, box = Box(40, 1200, 1040, 1300))))
        // The app counts three, and only one of them is on the page.
        unknown(page(rows + Row(11, Kind.TEXT, "3 selected", box = Box(140, 80, 400, 200))))
    }

    @Test fun `a name with two effects keeps both of them`() {
        for (name in listOf("Report & unsubscribe", "Report spam and unsubscribe")) {
            val phone = page(listOf(up, report.copy(label = name), tom, mia))
            val asked = read(phone)
            assertTrue(name, asked.yes)
            assertEquals(name, asked.word)
            assertTrue(question(phone), "“$name”" in question(phone))
        }
        // A dialog about one of the two says nothing about the other.
        unknown(dialog("Report spam?", rows = listOf(cancel, confirm.copy(label = "Report spam and unsubscribe"))))
    }

    @Test fun `a dialog that asks about the same action has a yes`() {
        val phone = dialog("Report spam?", "The sender is not told.", "Cancel", "Report spam")
        assertTrue(read(phone).yes)
        assertTrue(question(phone), "Report spam?" in question(phone))
        // The title can be the same words as the button. Then it has to be there as a text of its own.
        val title = Row(12, Kind.TEXT, "Report spam", box = Box(100, 800, 900, 880))
        assertTrue(read(dialog("Report spam", "Cancel", rows = listOf(title, cancel, confirm))).yes)
        unknown(dialog("Cancel", "Report spam"))
        unknown(dialog("Block Tom?", "Cancel", "Report spam"))
    }

    @Test fun `plain Report and Report a problem stay unknown`() {
        for (name in listOf("Report", "Report a problem")) {
            unknown(page(listOf(up, report.copy(label = name), tom, mia)))
            unknown(page(mail.map { if (it.id == report.id) it.copy(label = name) else it }))
            unknown(dialog("$name?", rows = listOf(cancel, confirm.copy(label = name))))
        }
    }

    @Test fun `without a selected or an open mail nobody knows what is reported`() {
        unknown(page(listOf(up, report)))
        unknown(page(listOf(up, report, tom.copy(selected = null), mia)))
        unknown(page(listOf(up, report, tom.copy(label = "Inbox"), mia)))
        unknown(page(mail - reply))
    }

    @Test fun `the text of a mail is no evidence`() {
        unknown(page(listOf(up, report, body)))
        unknown(page(listOf(up, report, body, reply)))
        unknown(page(listOf(up, report, body.copy(web = true), reply)))
        unknown(dialog(body.label, "Cancel", "Report spam"))
        // An open mail in a window that counts as a dialog, with the very words in its text.
        val words = body.copy(label = "Report spam?")
        unknown(dialog(words.label, rows = listOf(up, report, words, reply)))
        unknown(dialog(words.label, rows = listOf(up, report, words.copy(web = true))))
    }
}
