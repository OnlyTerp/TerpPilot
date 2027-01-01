package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*
import terp.core.Asked.Deed.*

class MailSelectionCountTest {
    private val gmail = "com.google.android.gm"
    private val packs = listOf(gmail, "com.microsoft.office.outlook", "com.samsung.android.email.provider", "com.fsck.k9", "net.thunderbird.android")
    private val names = listOf("Tom, Lunch, 10:42", "Ann, Tea, 10:30", "Mia, Trip, 9:15", "Priya, Photos, 9:02", "Lee, Keys, 8:40", "Sam, Music, 8:11")

    private fun bar(id: Int, kind: Kind, label: String, left: Int, selected: Boolean? = null) = Row(id, kind, label, selected = selected, box = Box(left, 80, left + 150, 200))
    private fun mail(id: Int, label: String, line: Int, selected: Boolean = true) = Row(id, Kind.ROW, label, selected = selected, box = Box(0, 300 + 200 * line, 1080, 500 + 200 * line))
    private fun mails(count: Int) = names.take(count).mapIndexed { i, name -> mail(10 + i, name, i) }.toTypedArray()

    private fun page(count: String, vararg rows: Row, pack: String = gmail, press: String = "Delete", title: String = "Mail", dialog: List<String>? = null) =
        FakePhone(listOf(bar(90, Kind.BUTTON, "Close", 0)) + listOfNotNull(count.takeIf { it.isNotEmpty() }?.let { bar(91, Kind.TEXT, it, 200) }) +
            bar(1, Kind.BUTTON, press, 700) + bar(92, Kind.BUTTON, "More options", 900) + rows, "Mail", pack).also { it.title = title; it.dialog = dialog }

    private fun read(phone: FakePhone, act: String = "click", id: Int = 1): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to act, "id" to id), seen, seen.row(id))!!
    }

    @Test fun `a number in the bar is no name for what is deleted`() {
        for (pack in packs) for (count in listOf("3", "3 selected", "3 Selected", "٣")) {
            val asked = read(page(count, pack = pack))
            assertEquals(DELETE, asked.deed)
            assertEquals("$pack $count", setOf(Part.WHAT), asked.unknown)
            assertEquals("$pack $count", "", asked.page)
        }
        // The window can carry it as well, and another text on the page is no name for it either.
        val other = Row(20, Kind.TEXT, "Ann, Tea", box = Box(0, 700, 1080, 800))
        for (phone in listOf(page("", title = "3 selected"), page("", other, title = "3"), page("3", other))) {
            val asked = read(phone)
            assertEquals(setOf(Part.WHAT), asked.unknown)
            assertEquals("", asked.page)
        }
    }

    @Test fun `as many names as the bar says have a yes`() {
        for (pack in packs) for (count in listOf("2", "2 selected")) {
            val asked = read(page(count, *mails(2), pack = pack))
            assertTrue("$pack $count", asked.yes)
            assertEquals(names.take(2), asked.things)
            assertEquals("", asked.page)
        }
        assertTrue(read(page("2", *mails(2), mail(20, "Lee, Keys", 2, selected = false))).yes)
    }

    @Test fun `mails that are not on the screen leave no yes`() {
        for (count in listOf("12", "12 selected", "7")) {
            val asked = read(page(count, *mails(6)))
            assertEquals(count, setOf(Part.WHAT), asked.unknown)
            assertEquals(names, asked.things)
        }
        assertTrue(read(page("6", *mails(6))).yes)
        // The app's own question does not name the others.
        assertEquals(setOf(Part.WHAT), read(page("12", *mails(6), dialog = listOf("Delete these conversations?"))).unknown)
    }

    @Test fun `only mails count as mails`() {
        // The box in a mail is the same mail.
        val boxes = mails(2).map { Row(it.id + 20, Kind.CHECKBOX, "Selected mail", selected = true, box = Box(20, it.box.top + 40, 120, it.box.bottom - 40)) }
        assertTrue(read(page("2", *mails(2), *boxes.toTypedArray())).yes)
        assertEquals(setOf(Part.WHAT), read(page("4", *mails(2), *boxes.toTypedArray())).unknown)
        // "All", a filter and the open folder beside the list are selected too.
        for (extra in listOf(bar(40, Kind.CHECKBOX, "All", 350, selected = true), Row(40, Kind.CHECKBOX, "Select all", selected = true, box = Box(0, 210, 500, 290)),
            Row(40, Kind.BUTTON, "Unread", selected = true, box = Box(0, 210, 300, 290))))
            assertEquals(extra.label, setOf(Part.WHAT), read(page("3", *mails(2), extra)).unknown)
        val list = mails(2).map { it.copy(box = it.box.copy(left = 400)) }.toTypedArray()
        assertEquals(setOf(Part.WHAT), read(page("3", *list, Row(40, Kind.ROW, "Inbox", selected = true, box = Box(0, 900, 380, 1000)))).unknown)
    }

    @Test fun `a number in a mail or under the bar is no count`() {
        for (words in listOf("12", "12345", "12 new", "Order 12")) {
            val asked = read(page("", mail(10, names[0], 0), Row(20, Kind.TEXT, words, box = Box(900, 1300, 1000, 1360))))
            assertTrue(words, asked.yes)
        }
        for (words in listOf("12345", "12 new", "Inbox")) assertTrue(words, read(page(words, *mails(1))).yes)
        // A tall heading has a line of its own.
        val tall = Row(91, Kind.TEXT, "12 selected", box = Box(200, 300, 800, 420))
        val low = mails(2).map { it.copy(box = Box(0, it.box.top + 300, 1080, it.box.bottom + 300)) }.toTypedArray()
        assertEquals(setOf(Part.WHAT), read(page("", tall, *low)).unknown)
        assertTrue(read(page("", tall.copy(label = "2 selected"), *low)).yes)
    }

    @Test fun `a count is nobody a mail goes to`() {
        val asked = read(page("3", Row(3, Kind.FIELD, "Message", "Hello", box = Box(40, 1700, 880, 1800)), press = "Send"))
        assertEquals(SEND, asked.deed)
        assertEquals(emptyList<Who>(), asked.to)
        assertEquals(setOf(Part.WHO), asked.unknown)
    }

    @Test fun `what touches no mail keeps its yes`() {
        for (name in listOf("Open navigation drawer", "Log out")) assertTrue(name, read(page("3", press = name)).yes)
        val archive = read(page("3", *mails(2), press = "Archive"))
        assertEquals(PRESS, archive.deed)
        assertEquals(setOf(Part.WHAT), archive.unknown)
    }

    @Test fun `a chat with a telephone number for a name still names it`() {
        for (number in listOf("0412 555 010", "7726")) {
            val phone = FakePhone(listOf(bar(90, Kind.BUTTON, "Navigate up", 0), bar(91, Kind.TEXT, number, 200), bar(92, Kind.BUTTON, "Video call", 700), bar(93, Kind.BUTTON, "More options", 900),
                Row(3, Kind.FIELD, "Message", "Hello", box = Box(40, 1700, 880, 1800)), Row(1, Kind.BUTTON, "Send", box = Box(900, 1700, 1060, 1800))), "Chats", "com.google.android.apps.messaging")
            val asked = read(phone)
            assertEquals(listOf(Who("", number)), asked.to)
            assertTrue(number, asked.yes)
        }
    }

    @Test fun `deleting in a files app is as before`() {
        val file = Row(2, Kind.CHECKBOX, "Report.pdf", selected = true, box = Box(0, 300, 1080, 400))
        val chosen = read(page("12", file, pack = "example.files"))
        assertEquals(listOf("Report.pdf"), chosen.things)
        assertEquals("12", chosen.page)
        assertTrue(chosen.yes)
        assertTrue(read(page("3", pack = "example.files")).yes)
    }

    @Test fun `a wrong count is never pressed and a right one once`() = runBlocking<Unit> {
        for ((count, pressed) in listOf("12" to 0, "2" to 1)) {
            val phone = page(count, *mails(2))
            val holds = mutableListOf<Event.Hold>()
            Pilot(phone, phone, { null }, { null }, { holds += it; true }).run("press delete")
            assertEquals(count, pressed == 1, holds.first().asked!!.yes)
            assertEquals(count, List(pressed) { "press Delete" }, phone.did)
        }
    }
}
