package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*

class MailSubjectTest {
    private fun bar(id: Int, label: String, left: Int) = Row(id, Kind.BUTTON, label, box = Box(left, 80, left + 150, 200))
    private fun text(id: Int, label: String, top: Int, code: String = "") = Row(id, Kind.TEXT, label, box = Box(40, top, 800, top + 80), code = code)
    private val buttons = listOf(bar(90, "Navigate up", 0), bar(1, "Delete", 700), bar(92, "More options", 900))
    private val message = Row(80, Kind.TEXT, "Your seats have changed.", box = Box(40, 600, 1040, 1500), web = true)
    private val reply = Row(81, Kind.BUTTON, "Reply", box = Box(40, 1700, 500, 1800))

    private fun read(vararg rows: Row, pack: String = "com.google.android.gm", top: List<Row> = buttons, rest: List<Row> = listOf(message, reply)): Asked {
        val phone = FakePhone(top + rows + rest, if (pack == "example.notes") "Notes" else "Mail", pack)
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to 1), seen, seen.row(1))!!.also { assertEquals(Deed.DELETE, it.deed) }
    }

    private fun named(subject: String, asked: Asked) {
        assertEquals(subject, asked.page)
        assertTrue(asked.yes)
    }

    private fun unknown(asked: Asked) {
        assertEquals("", asked.page)
        assertEquals(setOf(Part.WHAT), asked.unknown)
    }

    @Test fun `a subject that reads like a button is what goes, and not the sender under it`() {
        val rows = arrayOf(text(2, "Update on your booking", 300), text(3, "Example Travel", 420))
        for (pack in listOf("com.google.android.gm", "com.microsoft.office.outlook", "com.fsck.k9", "net.thunderbird.android", "com.samsung.android.email.provider"))
            named("Update on your booking", read(*rows, pack = pack))
        // An icon has only the app's own name for it, and the order of the rows does not matter.
        named("Update on your booking", read(rows[1], rows[0], rest = listOf(message, reply.copy(label = "", code = "app:id/reply_button"))))
        named("Update on your booking", read(*rows, rest = listOf(message, reply.copy(label = "Répondre"))))
    }

    @Test fun `a subject that begins with Delete is named in full`() {
        named("Delete your old files", read(text(2, "Delete your old files", 300), text(3, "Example Travel", 420)))
    }

    @Test fun `an ordinary subject is named as before`() {
        val rows = arrayOf(text(2, "Shopping list", 300), text(3, "Example Travel", 420))
        named("Shopping list", read(*rows))
        assertEquals(read(*rows, pack = "example.notes").page, read(*rows).page)
    }

    @Test fun `without a text between the bar and the message nobody knows what goes`() {
        unknown(read())
        unknown(read(text(3, "Example Travel", 1550)))
        // The subject has scrolled away: the sender stands beside "Reply", or the app says whose line it is.
        for (icon in listOf(reply, reply.copy(label = "", code = "app:id/reply_button")))
            unknown(read(text(3, "Example Travel", 300), rest = listOf(icon.copy(box = Box(850, 280, 1000, 400)), message)))
        unknown(read(text(3, "Example Travel", 300, "app:id/sender_name")))
        // The subject is something to press, or the line at the top is no bar.
        unknown(read(Row(2, Kind.ROW, "Update on your booking", box = Box(40, 300, 800, 380)), text(3, "Example Travel", 420)))
        unknown(read(text(3, "Example Travel", 420), top = listOf(text(2, "Update on your booking", 80), bar(91, "Add star", 900), Row(1, Kind.BUTTON, "Delete", box = Box(600, 1700, 900, 1800)))))
    }

    @Test fun `a selected row of a list still says what goes`() {
        val asked = read(Row(2, Kind.ROW, "Example Travel, Update on your booking", selected = true, box = Box(0, 300, 1080, 480)),
            Row(3, Kind.ROW, "Mia, Shopping list", selected = false, box = Box(0, 500, 1080, 680)), rest = listOf(reply))
        assertEquals(listOf("Example Travel, Update on your booking"), asked.things)
        assertTrue(asked.yes)
    }

    @Test fun `in an app for notes nothing changes`() {
        named("Example Travel", read(text(2, "Update on your booking", 300), text(3, "Example Travel", 420), pack = "example.notes"))
    }
}
