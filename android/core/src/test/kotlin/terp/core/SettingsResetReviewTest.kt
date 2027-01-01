package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class SettingsResetReviewTest {
    private val click = Step("do" to "click", "id" to 1)

    private fun settings(text: String, button: String = "Factory reset") = FakePhone(
        listOf(Row(1, Kind.BUTTON, button), Row(2, Kind.TEXT, text)), "Settings", "com.android.settings")

    private fun facts(phone: FakePhone): Asked {
        val page = Seen.read(phone, phone.width, phone.height)
        return requireNotNull(Facts.read(click, page, page.row(1)))
    }

    private fun question(phone: FakePhone, a: Asked) =
        requireNotNull(Gate.riskPrompt(click, phone)).checked(a).render(Line::toString)

    @Test fun `factory reset keeps the warning under the manual header`() {
        val phone = settings("This cannot be undone.")
        val a = facts(phone)
        val q = question(phone, a)
        assertFalse(a.yes)
        assertTrue(a.forever)
        assertTrue("This cannot be undone." in a.says)
        assertTrue(q.startsWith(a.byHand))
        assertTrue("This cannot be undone." in q)
    }

    @Test fun `factory reset preserves the German warning as written`() {
        val warning = "Dies kann nicht rückgängig gemacht werden."
        val phone = settings(warning)
        val a = facts(phone)
        assertTrue(a.forever)
        assertTrue(warning in a.says)
        assertTrue(warning in question(phone, a))
    }

    @Test fun `a warning in both the dialog and the page appears once`() {
        val phone = settings("This cannot be undone.")
        phone.dialog = listOf("This cannot be undone.")
        val a = facts(phone)
        val q = question(phone, a)
        assertEquals(listOf("This cannot be undone."), a.says)
        assertEquals(1, q.lines().count { it == "This cannot be undone." })
    }

    @Test fun `marketing text titles and editable fields are not reset warnings`() {
        val phone = settings("Free forever")
        phone.title = "This cannot be undone."
        phone.rows += Row(3, Kind.FIELD, "Note", "This cannot be recovered.")
        val a = facts(phone)
        assertFalse(a.forever)
        assertTrue(a.says.isEmpty())
    }

    @Test fun `erase all data stays manual even if the callback answers yes`() = runBlocking {
        val phone = settings("This cannot be undone.", "Erase all data")
        val holds = mutableListOf<Event.Hold>()
        Pilot(phone, phone, { null }, { null }, { holds += it; true }).run("press Erase all data")
        val card = holds.single()
        val a = requireNotNull(card.asked)
        assertFalse(a.yes)
        assertTrue(Asked.Part.WHAT in a.unknown)
        assertEquals(Event.Hold.Action.NONE, card.action)
        assertTrue(a.forever)
        assertTrue("This cannot be undone." in card.question)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `a named deletion in Files still offers approval`() {
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Delete")), "Files", "example.files")
        phone.dialog = listOf("Delete shopping list?")
        val a = facts(phone)
        assertTrue(a.yes)
        assertFalse(a.forever)
    }
}
