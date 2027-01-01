package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class MailUndoTest {
    private val archived = Row(1, Kind.TEXT, "1 archived")
    private val undo = Row(2, Kind.BUTTON, "Undo")

    private fun mail(vararg rows: Row) = FakePhone(rows.toList(), "Gmail", "com.google.android.gm")
    private fun pilot(
        phone: FakePhone,
        approve: suspend (Event.Hold) -> Boolean = { false },
        emit: (Event) -> Unit = {},
    ) = Pilot(phone, phone, { null }, { null }, approve, emit)

    private suspend fun nothing(phone: FakePhone) {
        val result = pilot(phone).run("undo")
        assertEquals(Status.FAIL, result.status)
        assertEquals("I have nothing here to undo.", result.say)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun pressesUndoOnceAfterArchiving() = runBlocking {
        val phone = mail(archived, undo).apply { onPress = { rows = emptyList() } }
        assertEquals(Status.DONE, pilot(phone).run("undo").status)
        assertEquals(listOf("press Undo"), phone.did)
    }

    @Test fun noMatchingButtonKeepsTheUsualAnswer() = runBlocking {
        nothing(mail(archived))
        nothing(mail(archived, undo.copy(enabled = false)))
        nothing(mail(archived, undo.copy(web = true)))
        nothing(mail(archived, undo.copy(kind = Kind.LINK)))
        nothing(mail(archived, Row(3, Kind.TEXT, "Inbox"), undo))
        nothing(mail(archived.copy(label = "Archived " + "x".repeat(32)), undo))
    }

    @Test fun twoUndoButtonsAreAmbiguous() = runBlocking {
        nothing(mail(archived, undo, undo.copy(id = 3)))
    }

    @Test fun neverCancelsASendEvenIfTheNoticeChangesDuringThePress() = runBlocking {
        val sent = archived.copy(label = "Message sent")
        nothing(mail(sent, undo))
        nothing(mail(sent.copy(label = "Sent"), undo))
        val phone = mail(archived, undo)
        val p = pilot(phone) { if (it is Event.Touch) phone.replace(sent) }
        assertEquals(Status.FAIL, p.run("undo").status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun earlierTextEditTakesPrecedence() = runBlocking {
        val phone = mail(Row(3, Kind.FIELD, "Subject"))
        val p = pilot(phone, approve = { it.action == Event.Hold.Action.REPLACE })
        assertTrue(p.run("Type \"Train\" in the subject box").undo)
        assertEquals("Train", phone.row(3)?.value)
        phone.rows += listOf(archived, undo)
        assertEquals(Status.DONE, p.run("undo").status)
        assertEquals("", phone.row(3)?.value)
        assertEquals(listOf("set Subject", "set Subject"), phone.did)
    }

    @Test fun ignoresUndoOutsideMail() = runBlocking {
        nothing(FakePhone(listOf(archived, undo), "Mail", "example.notes"))
    }
}
