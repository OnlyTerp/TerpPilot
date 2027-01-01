package terp.core

import org.junit.Assert.*
import org.junit.Test

class MailFoldersTest {
    private val click = Step("do" to "click", "id" to 1)
    private val inbox = Row(2, Kind.ROW, "Inbox")
    private val sent = Row(3, Kind.ROW, "Sent")

    private fun mail(name: String, vararg others: Row) =
        FakePhone(listOf(Row(1, Kind.ROW, name), *others), "Gmail", "com.google.android.gm")

    private fun review(phone: FakePhone): Asked {
        val page = Seen.read(phone, phone.width, phone.height)
        return requireNotNull(Facts.read(click, page, page.row(1)))
    }

    @Test fun openingTrashAmongFoldersStillAsks() {
        for (name in listOf("Trash", "Bin", "Archive")) {
            val phone = mail(name, inbox, sent)
            assertNotNull(name, Gate.risk(click, phone))
            assertTrue(name, review(phone).yes)
        }
        assertFalse(review(mail("Trash", inbox)).yes)
        assertFalse(review(mail("Trash", inbox, sent.copy(web = true))).yes)
        assertFalse(review(mail("Trash", inbox, sent).apply { pack = "example.notes" }).yes)
    }

    @Test fun trashButtonInAnOpenMessageIsNotAFolder() {
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Trash"), Row(2, Kind.TEXT, "Meeting at noon")),
            "Gmail", "com.google.android.gm")
        assertNotNull(Gate.risk(click, phone))
        assertFalse(review(phone).yes)
    }

    @Test fun filingInSpamAsksAndShowsTheMoveHeading() {
        for (name in listOf("Spam", "Junk", "Trash", "Bin", "Archive")) {
            val phone = mail(name, inbox, sent).apply { title = "Move to" }
            assertNotNull(name, Gate.risk(click, phone))
            val asked = review(phone)
            assertTrue(name, asked.yes)
            assertEquals(listOf("Move to"), asked.says)
        }
        val dialog = mail("Spam").apply { dialog = listOf("Move to folder", "Spam") }
        assertNotNull(Gate.risk(click, dialog))
        val asked = review(dialog)
        assertTrue(asked.yes)
        assertEquals(listOf("Move to folder"), asked.says)
    }

    @Test fun spamAmongFoldersDoesNotAsk() {
        val phone = mail("Spam", inbox, sent)
        assertNull(Gate.risk(click, phone))
        phone.title = "Move to another account"
        assertNull(Gate.risk(click, phone))
    }

    @Test fun ordinaryDestinationIsUnchanged() {
        val phone = mail("Work").apply { title = "Move to" }
        assertNull(Gate.risk(click, phone))
        assertFalse(review(phone).yes)
    }

    @Test fun refusingDeletionStillLetsMeLookInTrash() {
        val goal = "look in the trash but don't delete anything"
        val phone = mail("Trash", inbox, sent)
        assertNull(Gate.ruledOut(click, phone, goal))
        phone.title = "Move to"
        assertNotNull(Gate.ruledOut(click, phone, goal))
        assertNotNull(Gate.ruledOut(click, mail("Bin").apply { title = "Move to folder" }, goal))
    }
}
