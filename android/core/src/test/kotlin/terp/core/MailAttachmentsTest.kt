package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*
import terp.core.Asked.Deed.*

class MailAttachmentsTest {
    private val send = Row(1, Kind.BUTTON, "Send", box = Box(900, 80, 1060, 200))
    private val to = Row(2, Kind.FIELD, "To", "priya@example.com", box = Box(40, 300, 880, 400))
    private val subject = Row(3, Kind.FIELD, "Subject", "Tea", box = Box(40, 420, 880, 520))
    private val body = Row(4, Kind.AREA, "Compose email", "Hello", box = Box(40, 560, 1040, 1100))
    private fun row(label: String, id: Int = 5, kind: Kind = Kind.TEXT) = Row(id, kind, label, box = Box(40, 1000 + id * 40, 1000, 1038 + id * 40))

    private fun read(rows: List<Row>, pack: String = "com.google.android.gm", title: String = "Compose"): Asked {
        val phone = FakePhone(rows, "Mail", pack).also { it.title = title }
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to 1), seen, seen.row(1))!!
    }
    private fun mail(vararg more: Row) = read(listOf(send, to, subject, body) + more)

    @Test fun `a file with its size is on the card beside the text`() {
        val asked = mail(row("Report.pdf, 1.2 MB"))
        assertEquals(listOf(SEND, "Hello", listOf("Report.pdf, 1.2 MB"), true), listOf(asked.deed, asked.body, asked.things, asked.yes))
        for (kind in listOf(Kind.BUTTON, Kind.ROW, Kind.IMAGE, Kind.OTHER)) assertEquals(kind.word, listOf("Report.pdf, 1.2 MB"), mail(row("Report.pdf, 1.2 MB", kind = kind)).things)
        for (label in listOf("Report.pdf", "My trip 2.1.PDF", "Report.pdf (245 KB)", "Report.pdf 1,2 Mo", "Report.pdf\n1.2 MB", "Removed walls.jpg"))
            assertEquals(label, listOf(label), mail(row(label)).things)
    }

    @Test fun `several files are listed in the order of the screen`() {
        assertEquals(listOf("Report.pdf, 1.2 MB", "Attached: Plan.docx", "Map.png"),
            mail(row("Report.pdf, 1.2 MB"), row("Attached: Plan.docx", 6), row("Map.png", 7)).things)
        assertEquals(listOf("Zebra.pdf", "Apple.pdf"), mail(row("Zebra.pdf"), row("Apple.pdf", 6)).things)
    }

    @Test fun `invitations, contacts and other files of a mail count too`() {
        for (name in listOf("invite.ics", "contacts.vcf", "letter.odt", "photos.7z", "Older mail.eml")) assertEquals(name, listOf(name), mail(row(name)).things)
    }

    @Test fun `a file that a text only mentions is not attached`() {
        for (text in listOf("Please read Report.pdf before Friday", "https://example.com/Report.pdf", "From: Mia, Report.pdf", "Report.pdf, 2 pages", "Report.pdfx", ".pdf"))
            assertEquals(text, emptyList<String>(), mail(row(text)).things)
    }

    @Test fun `what is only offered and the button that removes a file are not attached`() {
        val offer = row("Attach map.pdf", kind = Kind.CHECKBOX)
        assertEquals(emptyList<String>(), mail(offer.copy(selected = false)).things)
        assertEquals(emptyList<String>(), mail(offer).things)
        assertEquals(listOf("Attach map.pdf"), mail(offer.copy(selected = true)).things)
        assertEquals(listOf("Report.pdf"), mail(row("Report.pdf"), row("Remove Report.pdf", 6, Kind.BUTTON)).things)
    }

    @Test fun `an old file in an open chat is not sent again`() {
        val name = Row(2, Kind.TEXT, "Priya", box = Box(200, 80, 700, 200))
        val back = Row(3, Kind.BUTTON, "Navigate up", box = Box(0, 80, 150, 200))
        val message = Row(4, Kind.FIELD, "Message", "Hello", box = Box(40, 1700, 880, 1800))
        val asked = read(listOf(back, name, row("Report.pdf, 1.2 MB"), message, send.copy(box = Box(900, 1700, 1060, 1800))), "com.whatsapp", "Chats")
        assertEquals(listOf(SEND, "Hello", emptyList<String>()), listOf(asked.deed, asked.body, asked.things))
    }

    @Test fun `it takes a box for the receiver and one for the subject, both in the app itself`() {
        val file = row("Report.pdf, 1.2 MB")
        for (rows in listOf(listOf(send, to, body, file), listOf(send, subject, body, file), listOf(send, to.copy(web = true), subject.copy(web = true), body, file), listOf(send, to, subject, body, file.copy(web = true))))
            assertEquals(rows.toString(), emptyList<String>(), read(rows).things)
        for (box in listOf(subject.copy(label = "", hint = "Betreff"), subject.copy(label = "Ämne"), subject.copy(label = "", code = "app:id/subject")))
            assertEquals(box.toString(), listOf("Report.pdf, 1.2 MB"), read(listOf(send, to, box, body, file)).things)
    }
}
