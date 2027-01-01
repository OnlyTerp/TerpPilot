package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*

class RecipientBoxesTest {
    private fun box(id: Int, label: String, value: String, top: Int, kind: Kind = Kind.FIELD) = Row(id, kind, label, value, box = Box(40, top, 880, top + 100))

    /** What "Send" asks in a mail with these boxes above its text. */
    private fun mail(vararg boxes: Row, pack: String = "com.google.android.gm"): Asked {
        val rows = boxes.toList() + box(8, "Compose email", "Hello both", 900, Kind.AREA) + Row(9, Kind.BUTTON, "Send", box = Box(900, 1700, 1060, 1800))
        val phone = FakePhone(rows, "Mail", pack).also { it.title = "Compose" }
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to 9), seen, seen.row(9))!!
    }

    private fun receivers(value: String) = mail(box(2, "To", value, 300)).to

    @Test fun `a hidden copy is somebody it goes to and never the message`() {
        for (label in listOf("Cci", "Cco", "CCO:", "Ccn", "DW", "UDW", "Cc recipients", " Bcc recipients: ")) {
            val asked = mail(box(2, "To", "priya@example.com", 300), box(3, label, "tom@example.com", 420))
            assertEquals(label, listOf(Who("", "priya@example.com"), Who("", "tom@example.com")), asked.to)
            assertEquals(label, "Hello both", asked.body)
            assertTrue(label, asked.yes)
        }
    }

    @Test fun `Bcc recipients are not listed with the other boxes`() {
        val asked = mail(box(2, "Bcc recipients", "tom@example.com", 300), box(3, "Subject", "Tea", 420))
        assertEquals(listOf(Who("", "tom@example.com")), asked.to)
        assertEquals(listOf(Gate.Typed("Subject", "Tea")), asked.boxes)
    }

    @Test fun `everybody in one box has an own address`() {
        val both = listOf(Who("", "a@example.com"), Who("Tom", "tom@example.com"))
        for (value in listOf("a@example.com, Tom <tom@example.com>", "a@example.com; Tom <tom@example.com>;", "a@example.com,\nTom <tom@example.com>, ",
            "a@example.com, , Tom <tom@example.com>, a@example.com")) assertEquals(value, both, receivers(value))
        assertEquals(both.reversed(), receivers("Tom <tom@example.com>, a@example.com"))
        // Now each name is looked up by itself.
        val rows = arrayOf(Row(5, Kind.TEXT, "Tom <tom@example.com>", box = Box(40, 420, 880, 500)), Row(6, Kind.TEXT, "Tom <tom@example.org>", box = Box(40, 520, 880, 600)))
        assertEquals(setOf(Part.WHICH), mail(box(2, "To", "a@example.com, Tom", 300), *rows).unknown)
    }

    @Test fun `a comma inside a name makes no second person`() {
        assertEquals(listOf(Who("Lee, Sam", "sam@example.com")), receivers("Lee, Sam <sam@example.com>"))
        assertEquals(listOf(Who("", "a@example.com"), Who("Lee, Sam", "sam@example.com")), receivers("a@example.com, Lee, Sam <sam@example.com>"))
        // The address in the quotes is only what somebody calls themselves.
        assertEquals(1, receivers("\"a@example.com, Sam\" <sam@example.org>").size)
    }

    @Test fun `a longer word with the same letters is no box for people`() {
        for (label in listOf("Account", "Description", "Ccnet", "Cco number", "DWG", "Accco")) {
            assertFalse(label, RecipientBoxes.named(Gate.plain(label)))
            // Not a mail app, where every other box counts as a message.
            val asked = mail(box(2, "To", "priya@example.com", 300), box(3, label, "tom@example.com", 420), pack = "example.notes")
            assertEquals(label, listOf(Who("", "priya@example.com")), asked.to)
            assertEquals(label, listOf(Gate.Typed(label, "tom@example.com")), asked.boxes)
        }
    }

    @Test fun `one person is read as before`() {
        assertEquals(listOf(Who("", "priya@example.com")), receivers("priya@example.com"))
        assertEquals(listOf(Who("Priya", "priya@example.com")), receivers("Priya <priya@example.com>"))
        assertEquals(listOf(Who("Priya")), receivers("Priya"))
        assertEquals(setOf(Part.WHO), mail(box(2, "To", "", 300)).unknown)
    }
}
