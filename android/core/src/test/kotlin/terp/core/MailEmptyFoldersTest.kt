package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Deed
import terp.core.Asked.Part

class MailEmptyFoldersTest {
    private fun read(label: String, vararg rows: Row, title: String = "Mail", dialog: List<String>? = null): Asked {
        val button = Row(1, Kind.BUTTON, label)
        val phone = FakePhone(listOf(button, *rows), "Mail", "example.mail")
        phone.title = title
        phone.dialog = dialog
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to 1), seen, seen.row(1))!!
    }

    @Test fun `emptying a mail folder or moving mail to the recycle bin is a deletion`() {
        for (label in listOf("Empty trash now", "Empty bin now", "Empty spam", "Empty spam now",
            "Empty junk", "Empty recycle bin", "Move to Recycle bin", "Empty the junk folder now"))
            assertEquals(label, Deed.DELETE, read(label).deed)
    }

    @Test fun `the folder name tells what will be emptied`() {
        val asked = read("Empty spam now")
        assertTrue(asked.yes)
        assertEquals(listOf("spam"), asked.things)
        assertFalse(asked.forever)
    }

    @Test fun `the destination alone does not say which mail will move`() {
        for (label in listOf("Move to Recycle bin", "Move to trash")) {
            val bare = read(label)
            assertFalse(bare.yes)
            assertEquals(setOf(Part.WHAT), bare.unknown)
            val selected = read(label, Row(2, Kind.CHECKBOX, "Train tickets", selected = true))
            assertTrue(selected.yes)
            assertEquals(listOf("Train tickets"), selected.things)
            val headed = read(label, title = "Train tickets")
            assertTrue(headed.yes)
            assertEquals("Train tickets", headed.page)
        }
    }

    @Test fun `empty without a known folder has no deed`() {
        for (label in listOf("Empty", "Empty cart", "Empty state"))
            assertNull(label, Deeds.of(Gate.plain(label), writing = false))
    }

    @Test fun `the app can say that emptying spam is permanent`() {
        val asked = read("Empty spam now", dialog = listOf("All messages will be permanently deleted."))
        assertTrue(asked.forever)
    }
}
