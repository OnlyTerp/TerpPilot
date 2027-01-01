package terp.core

import org.junit.Assert.*
import org.junit.Test

class MailRowsTest {
    private val update = "GitHub, Approve the update, 9:12"
    private val mails = listOf(update, "Example Bank, Your payment failed, Update your card, 9:12", "Mia, Can you send the report, 2 Jan")

    private fun inbox(label: String, vararg more: Row, pack: String = "example.mail") =
        FakePhone(listOf(Row(1, Kind.ROW, label)) + more, "Mail", pack)
    private fun step(act: String) = Step("do" to act, "id" to 1)
    private fun asks(phone: FakePhone, act: String = "click") = Gate.risk(step(act), phone) != null
    private fun yes(phone: FakePhone, act: String = "click"): Boolean {
        val page = Seen.read(phone, phone.width, phone.height)
        return Facts.read(step(act), page, page.row(1))!!.yes
    }

    @Test fun aMailWithASeriousWordAsksAndCanBeOpened() {
        for (label in mails) {
            assertTrue(label, asks(inbox(label)))
            assertTrue(label, yes(inbox(label)))
            assertTrue(label, yes(inbox(label, Row(2, Kind.FIELD, "Search in mail"))))
        }
    }

    @Test fun aLongPressCanSelectIt() {
        assertTrue(asks(inbox(update), "hold"))
        assertTrue(yes(inbox(update), "hold"))
    }

    @Test fun aRowWithoutATimeIsNoMail() {
        val phone = inbox("Tap here to send to everyone")
        assertTrue(asks(phone))
        assertFalse(yes(phone))
    }

    @Test fun noYesWhereTheRowCouldDoSomethingElse() {
        val others = mapOf(
            "message box" to inbox(update, Row(2, Kind.AREA, "Message")),
            "dialog" to inbox(update).also { it.dialog = listOf("Choose one", update) },
            "another app" to inbox(update, pack = "example.notes"),
            "forward" to inbox(update).also { it.title = "Forward to" },
            "share" to inbox(update).also { it.title = "Share with" },
            "heading" to inbox(update, Row(2, Kind.TEXT, "Forward to…")),
        )
        for ((name, phone) in others) for (act in listOf("click", "hold")) {
            assertTrue("$name $act", asks(phone, act))
            assertFalse("$name $act", yes(phone, act))
        }
    }

    @Test fun anOrdinaryMailStillNeedsNoQuestion() {
        assertFalse(asks(inbox("Tom, Lunch on Friday?, See you there, 10:42")))
    }
}
