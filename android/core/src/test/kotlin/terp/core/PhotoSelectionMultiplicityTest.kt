package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Deed.DELETE
import terp.core.Asked.Part.WHAT

class PhotoSelectionMultiplicityTest {
    private fun deleteButton(id: Int = 1) = Row(id, Kind.BUTTON, "Delete", box = Box(900, 1700, 1060, 1800))
    private fun item(id: Int, kind: Kind, label: String, value: String = "", selected: Boolean? = true, top: Int = 300) =
        Row(id, kind, label, value = value, selected = selected, box = Box(40, top, 1000, top + 80))

    private fun page(vararg rows: Row, app: String = "Photos", pack: String = "com.google.android.apps.photos", title: String = app) =
        FakePhone(rows.toList(), app, pack).also { it.title = title }

    private fun read(phone: FakePhone, id: Int = 1): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to id), seen, seen.row(id))!!
    }

    @Test fun `two selected IMG jpg rows with no other detail keep multiplicity and mark WHAT`() {
        val phone = page(
            item(2, Kind.ROW, "IMG.jpg", top = 300),
            item(3, Kind.ROW, "IMG.jpg", top = 400),
            deleteButton(),
        )
        val a = read(phone)
        assertEquals(DELETE, a.deed)
        assertEquals(listOf("IMG.jpg", "IMG.jpg"), a.things)
        assertTrue(WHAT in a.unknown)
        assertFalse(a.yes)

        val q = Gate.riskPrompt(Step("do" to "click", "id" to 1), phone)!!.checked(a).render(Line::toString)
        assertEquals(2, q.lines().count { it == "IMG.jpg" })
    }

    @Test fun `namesakes with different folder values resolve uniquely and appear in the question`() {
        val phone = page(
            item(2, Kind.ROW, "IMG.jpg", value = "Camera", top = 300),
            item(3, Kind.ROW, "IMG.jpg", value = "Downloads", top = 400),
            deleteButton(),
        )
        val a = read(phone)
        assertEquals(listOf("IMG.jpg — Camera", "IMG.jpg — Downloads"), a.things)
        assertTrue(a.yes)

        val q = Gate.riskPrompt(Step("do" to "click", "id" to 1), phone)!!.checked(a).render(Line::toString)
        assertTrue(q, "IMG.jpg — Camera" in q)
        assertTrue(q, "IMG.jpg — Downloads" in q)
    }

    @Test fun `two named selections beside 3 selected cannot be approved with yes`() {
        val phone = page(
            Row(4, Kind.TEXT, "3 selected", box = Box(40, 100, 600, 180)),
            item(2, Kind.ROW, "IMG.jpg", value = "Camera", top = 300),
            item(3, Kind.ROW, "IMG.jpg", value = "Downloads", top = 400),
            deleteButton(),
        )
        val a = read(phone)
        assertEquals(listOf("IMG.jpg — Camera", "IMG.jpg — Downloads"), a.things)
        assertTrue(WHAT in a.unknown)
        assertFalse(a.yes)

        val q = Gate.riskPrompt(Step("do" to "click", "id" to 1), phone)!!.checked(a).render(Line::toString)
        assertEquals(1, q.lines().count { it == "3 selected" })
    }

    @Test fun `one checked Report pdf plus unchecked Photo jpg is approved`() {
        val phone = page(
            item(2, Kind.CHECKBOX, "Report.pdf", selected = true, top = 300),
            item(3, Kind.CHECKBOX, "Photo.jpg", selected = false, top = 400),
            deleteButton(),
            app = "Files",
            pack = "com.google.android.documentsui",
        )
        val a = read(phone)
        assertEquals(listOf("Report.pdf"), a.things)
        assertTrue(a.yes)
    }

    @Test fun `ambiguous selections in Contacts and Calendar mark WHAT and exclude unselected rows tabs and radios`() {
        val contacts = page(
            item(2, Kind.ROW, "Lee", selected = true, top = 300),
            item(3, Kind.ROW, "Lee", selected = true, top = 400),
            item(4, Kind.ROW, "Alex", selected = false, top = 500),
            Row(5, Kind.TAB, "Contacts", selected = true, box = Box(40, 1800, 300, 1900)),
            Row(6, Kind.RADIO, "All accounts", selected = true, box = Box(40, 600, 600, 680)),
            deleteButton(),
            app = "Contacts",
            pack = "com.google.android.contacts",
        )
        val aContacts = read(contacts)
        assertEquals(2, aContacts.things.size)
        assertEquals(listOf("Lee", "Lee"), aContacts.things)
        assertTrue(WHAT in aContacts.unknown)

        val calendar = page(
            item(2, Kind.CHECKBOX, "Planning", selected = true, top = 300),
            item(3, Kind.CHECKBOX, "Planning", selected = true, top = 400),
            item(4, Kind.ROW, "Lunch", selected = false, top = 500),
            Row(5, Kind.TAB, "Month", selected = true, box = Box(40, 1800, 300, 1900)),
            Row(6, Kind.RADIO, "Work", selected = true, box = Box(40, 600, 600, 680)),
            deleteButton(),
            app = "Calendar",
            pack = "com.google.android.calendar",
        )
        val aCalendar = read(calendar)
        assertEquals(2, aCalendar.things.size)
        assertEquals(listOf("Planning", "Planning"), aCalendar.things)
        assertTrue(WHAT in aCalendar.unknown)
    }

    @Test fun `changing just the second folder to Pictures prompts a fresh review and does not press on refusal`() = runBlocking {
        val first = item(2, Kind.ROW, "IMG.jpg", value = "Camera", top = 300)
        val second = item(3, Kind.ROW, "IMG.jpg", value = "Downloads", top = 400)
        val phone = page(first, second, deleteButton())
        val holds = mutableListOf<Event.Hold>()
        val result = withTimeout(5000) {
            Pilot(phone, phone, { null }, { null }, { hold ->
                holds += hold
                if (holds.size == 1) {
                    phone.replace(second.copy(value = "Pictures"))
                    true
                } else {
                    false
                }
            }).run("press Delete")
        }
        assertEquals(Status.DECLINED, result.status)
        assertEquals(2, holds.size)
        assertNotEquals(holds.first().asked, holds.last().asked)
        assertTrue(holds.last().again)
        assertTrue(holds.last().question, "IMG.jpg — Pictures" in holds.last().question)
        assertTrue(phone.did.isEmpty())
    }
}
