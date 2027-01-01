package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Deed.SHARE
import terp.core.Asked.Who

class SharePreviewFileValueTest {
    private class StubBrain(vararg val replies: String) : Brain {
        override val name = "Stub"
        override val room = 9000
        private var turn = 0
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String =
            replies.getOrElse(turn++) { "" }.also(onText)
    }

    private val click = Step("do" to "click", "id" to 1)

    private fun chooser(vararg rows: Row) = FakePhone(
        listOf(Row(1, Kind.ROW, "Lee", code = "item")) + rows,
        "Android",
        "com.android.intentresolver",
    )

    private fun read(phone: FakePhone, step: Step = click): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return requireNotNull(Facts.read(step, seen, seen.row(1)))
    }

    @Test fun `share preview filename value is carried into facts and prompt`() {
        val phone = chooser(Row(2, Kind.TEXT, "File", "Agenda.pdf", code = "content_preview_filename"))
        val a = read(phone)
        val q = requireNotNull(Gate.risk(click, phone))
        assertEquals(SHARE, a.deed)
        assertEquals(listOf(Who("Lee")), a.to)
        assertEquals(listOf("Agenda.pdf"), a.things)
        assertTrue(a.yes)
        assertTrue(q, "Agenda.pdf" in q)
    }

    @Test fun `label only preview filename stays exact`() {
        val phone = chooser(Row(2, Kind.TEXT, "Résumé.pdf", "", code = "content_preview_filename"))
        val a = read(phone)
        val q = requireNotNull(Gate.risk(click, phone))
        assertEquals("Résumé.pdf", a.things.single())
        assertTrue(a.yes)
        assertTrue(q, "Résumé.pdf" in q)
    }

    @Test fun `conflicting or truncated filename preview stays manual`() {
        val conflicting = read(chooser(Row(2, Kind.TEXT, "Draft.pdf", "Agenda.pdf", code = "content_preview_filename")))
        assertFalse(conflicting.yes)
        val truncated = read(chooser(Row(2, Kind.TEXT, "File", "Agenda…", code = "content_preview_filename")))
        assertFalse(truncated.yes)
        val blank = read(chooser(Row(2, Kind.TEXT, "File", "", code = "content_preview_filename")))
        assertFalse(blank.yes)
    }

    @Test fun `secret preview value stays hidden and manual even with resource code removed`() {
        val phone = chooser(Row(2, Kind.TEXT, "File", "Agenda.pdf", code = "content_preview_filename", secret = true))
        val seen = Seen.read(phone, phone.width, phone.height)
        assertEquals("", seen.row(2)!!.code)
        val a = requireNotNull(Facts.read(click, seen, seen.row(1)))
        val q = requireNotNull(Gate.risk(click, phone))
        assertFalse(q, "Agenda.pdf" in q || a.texts.any { "Agenda.pdf" in it })
        assertFalse(a.yes)
    }

    @Test fun `unrelated text value is absent from facts and prompt`() {
        val phone = chooser(Row(2, Kind.TEXT, "Info", "Other.pdf"))
        val a = read(phone)
        val q = requireNotNull(Gate.risk(click, phone))
        assertFalse(q, "Other.pdf" in q)
        assertTrue(a.things.isEmpty())
        assertTrue(a.yes)
    }

    @Test fun `changing only preview filename triggers look again and declining leaves did empty`() {
        val preview = Row(2, Kind.TEXT, "File", "Agenda.pdf", code = "content_preview_filename")
        val phone = chooser(preview)
        val brain = StubBrain(click.toString())
        val holds = mutableListOf<Event.Hold>()
        val outcome = runBlocking {
            withTimeout(4000) {
                Pilot(phone, phone, { brain }, { null }, {
                    holds += it
                    if (holds.size == 1) {
                        phone.replace(preview.copy(value = "Minutes.pdf"))
                        true
                    } else false
                }).run("do it")
            }
        }
        assertEquals(Status.DECLINED, outcome.status)
        assertEquals(2, holds.size)
        assertTrue(holds.first().question, "Agenda.pdf" in holds.first().question)
        assertTrue(holds.last().question, holds.last().again && "Minutes.pdf" in holds.last().question)
        assertTrue(phone.did.isEmpty())
    }
}
