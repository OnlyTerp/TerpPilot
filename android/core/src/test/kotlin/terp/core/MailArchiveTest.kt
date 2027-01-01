package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*

/** “Archive” gets a yes only where the page shows which mail it is about, and the question then names that mail. */
class MailArchiveTest {
    private val gmail = "com.google.android.gm"
    private val archive = Row(1, Kind.BUTTON, "Archive", box = Box(700, 80, 820, 200))
    private val up = Row(2, Kind.BUTTON, "Navigate up", box = Box(0, 80, 120, 200))
    private val tom = Row(3, Kind.ROW, "Tom, Lunch, 10:42", selected = true, box = Box(0, 300, 1080, 480))
    private val mia = Row(4, Kind.ROW, "Mia, Tickets, 09:15", box = Box(0, 480, 1080, 660))

    private val subject = Row(5, Kind.TEXT, "Lunch on Friday", box = Box(40, 260, 900, 340))
    private val chip = Row(6, Kind.TEXT, "Inbox", box = Box(910, 260, 1040, 340))
    private val sender = Row(7, Kind.TEXT, "Tom", box = Box(160, 380, 500, 440))
    private val time = Row(8, Kind.TEXT, "10:42", box = Box(520, 380, 700, 440))
    private val me = Row(9, Kind.TEXT, "to me", box = Box(160, 440, 500, 500))
    private val reply = Row(10, Kind.BUTTON, "Reply", box = Box(40, 1700, 400, 1800))
    private val forward = Row(11, Kind.BUTTON, "Forward", box = Box(440, 1700, 800, 1800))
    private val mail = listOf(up, archive, subject, chip, sender, time, me, reply, forward)

    private val holds = mutableListOf<Event.Hold>()

    private fun page(rows: List<Row>, pack: String = gmail) = FakePhone(rows, "Mail", pack)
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
    private fun run(phone: FakePhone, answer: Boolean) = runBlocking {
        withTimeout(5000) { Pilot(phone, phone, { null }, { null }, { holds += it; answer }).run("press archive") }
    }

    @Test fun `a selected mail can be archived and the question names it`() {
        for (pack in listOf(gmail, "com.microsoft.office.outlook", "com.fsck.k9", "net.thunderbird.android", "com.samsung.android.email.provider")) {
            val phone = page(listOf(up, archive, tom, mia), pack)
            val asked = read(phone)
            assertTrue(pack, asked.yes)
            assertEquals(Deed.PRESS, asked.deed)
            assertEquals(listOf("Tom, Lunch, 10:42"), asked.things)
            val text = question(phone)
            assertTrue(text, "Tom, Lunch" in text)
            assertFalse(text, "Mia" in text)
        }
        assertTrue(read(page(listOf(archive.copy(kind = Kind.MENU, label = "Archive all"), tom, mia))).yes)
        // The app counts three, and only one of them is on the page.
        unknown(page(listOf(up, archive, Row(12, Kind.TEXT, "3", box = Box(140, 80, 300, 200)), tom, mia)))
        // Every mail of the list has a button of its own.
        unknown(page(listOf(archive.copy(box = Box(900, 520, 1040, 620)), tom, mia)))
        for (pack in listOf("com.android.voicemail", "example.photos")) unknown(page(listOf(up, archive, tom, mia), pack))
    }

    @Test fun `an open mail is named by its subject`() {
        for (name in listOf("Lunch on Friday", "Please send the invoice", "See you on Friday")) {
            val phone = page(mail.map { if (it.id == subject.id) it.copy(label = name) else it })
            val asked = read(phone)
            assertTrue(name, asked.yes)
            assertEquals(listOf(name), asked.things)
            val text = question(phone)
            assertTrue(text, text.lines().any { it == name })
        }
        // The app's own mark says which one it is, wherever the sender stands.
        val marked = listOf(up, archive, sender.copy(box = Box(40, 220, 500, 260)), subject.copy(label = "Update", code = "subject_view"), time, reply)
        assertEquals(listOf("Update"), read(page(marked)).things)
        // A sender above the subject, a line with a date, a control, and a part of the text.
        unknown(page(listOf(up, archive, sender.copy(box = subject.box), subject.copy(box = sender.box), time.copy(box = me.box), reply)))
        unknown(page(mail - subject - chip))
        unknown(page(mail.map { if (it.id == subject.id) it.copy(label = "Unsubscribe") else it }))
        unknown(page(listOf(up, archive, subject, reply)))
        unknown(page(mail.map { if (it.id == subject.id) it.copy(web = true) else it }))
        // A reply that is being written would be left behind.
        unknown(page(mail + Row(12, Kind.AREA, "Compose email", "Hello", box = Box(40, 1200, 1040, 1500))))
    }

    @Test fun `in another app the same button has no yes`() {
        unknown(page(listOf(archive), "example.notes"))
        unknown(page(listOf(up, archive, tom, mia), "example.notes"))
        unknown(page(mail, "example.notes"))
    }

    @Test fun `without a selected or an open mail nobody knows what goes`() {
        unknown(page(listOf(up, archive)))
        unknown(page(listOf(up, archive, tom.copy(selected = null), mia)))
        unknown(page(listOf(up, archive, tom.copy(label = "Inbox"), mia)))
        unknown(page(mail - reply - forward))
    }

    @Test fun `a partial page, a web row, a hold and a swipe stay unknown`() {
        val rows = listOf(up, archive, tom, mia)
        unknown(page(rows).also { it.partial = true })
        unknown(page(listOf(up, archive.copy(web = true), tom, mia)))
        unknown(page(listOf(up, archive, tom.copy(web = true), mia)))
        unknown(page(rows), "hold")
        unknown(page(rows), "swipe")
        unknown(page(rows).also { it.dialog = listOf("Archive this?") })
        unknown(page(listOf(up, archive.copy(enabled = false), tom, mia)))
    }

    @Test fun `a yes presses once and a no presses nothing`() {
        for ((rows, name) in listOf(listOf(up, archive, tom, mia) to "Tom, Lunch", mail to "Lunch on Friday")) {
            holds.clear()
            val phone = page(rows)
            assertEquals(Status.DECLINED, run(phone, false).status)
            assertEquals(emptyList<String>(), phone.did)
            assertEquals(Status.DONE, run(phone, true).status)
            assertEquals(listOf("press Archive"), phone.did)
            assertEquals(2, holds.size)
            for (hold in holds) {
                assertTrue(hold.question, hold.question.startsWith("Press “Archive” in Mail?"))
                assertTrue(hold.question, name in hold.question)
                assertEquals(Event.Hold.Action.PRESS, hold.action)
            }
        }
    }
}
