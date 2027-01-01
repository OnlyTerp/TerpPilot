package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*

/** A call from the page of a place in Google Maps: it gets a yes only if the page shows one name, one number and one button to call. */
class MapsPlaceCallTest {
    private val maps = "com.google.android.apps.maps"
    private val call = Row(1, Kind.BUTTON, "Call", box = Box(300, 700, 500, 800))
    private val number = text(2, "07 5555 0123", 1000)
    private val bakery = Who("Riverside Bakery", "07 5555 0123")

    private fun text(id: Int, label: String, top: Int, code: String = "") = Row(id, Kind.TEXT, label, box = Box(40, top, 1000, top + 80), code = code)
    private fun page(vararg rows: Row, title: String = "Riverside Bakery", pack: String = maps) =
        FakePhone(rows.toList(), "Maps", pack).also { it.title = title }
    private fun read(phone: FakePhone): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to 1), seen, seen.row(1))!!
    }
    private fun nobody(phone: FakePhone) {
        val asked = read(phone)
        assertEquals(Deed.CALL, asked.deed)
        assertEquals(emptyList<Who>(), asked.to)
        assertEquals(setOf(Part.WHO), asked.unknown)
        assertFalse(asked.yes)
    }

    @Test fun `a place page gives its name and its number`() {
        val asked = read(page(call, number))
        assertEquals(Deed.CALL, asked.deed)
        assertEquals(listOf(bakery), asked.to)
        assertTrue(asked.yes)
        // The name can also stand in the page's own heading, and the number can be there twice.
        val heading = read(page(text(3, "Riverside Bakery", 300, "toolbar_title"), call, number, text(4, "Phone: (07) 5555 0123", 1200), title = "Maps"))
        assertEquals(listOf(bakery), heading.to)
        assertTrue(heading.yes)
        // What is missing, covered or kept secret could say something else.
        nobody(page(call, number).also { it.partial = true })
        nobody(page(call, number).also { it.dialog = listOf("Something else") })
        nobody(page(call, number, Row(5, Kind.FIELD, "Password", secret = true)))
    }

    @Test fun `the call still asks, and is not pressed after a no`() = runBlocking {
        val phone = page(call, number)
        val holds = mutableListOf<Event.Hold>()
        val result = withTimeout(5000) { Pilot(phone, phone, { null }, { null }, { holds += it; false }).run("press call") }
        assertEquals(Status.DECLINED, result.status)
        val hold = holds.single()
        assertEquals(Event.Hold.Action.CALL, hold.action)
        assertEquals(listOf(bakery), hold.asked!!.to)
        assertTrue(hold.asked!!.yes)
        assertEquals(emptyList<String>(), phone.did)
    }

    @Test fun `two numbers or two buttons to call say nobody`() {
        nobody(page(call, number, text(3, "07 5555 0199", 1200)))
        nobody(page(text(4, "Riverside Bakery", 300, "toolbar_title"), call, number, text(3, "07 5555 0199", 1200)))
        nobody(page(call, number, call.copy(id = 3, box = Box(300, 1400, 500, 1500))))
        // Also if something stands beside the button.
        nobody(page(call, number.copy(box = Box(520, 700, 1000, 800)), call.copy(id = 3, box = Box(300, 1400, 500, 1500))))
    }

    @Test fun `a number without the name of a place says nobody`() {
        nobody(page(call, number, title = "Maps"))
        nobody(page(call, number, title = ""))
        nobody(page(call, number, title = "07 5555 0123"))
    }

    @Test fun `a page without a number keeps its text to do it by hand`() {
        for (pack in listOf(maps, "example.notes")) {
            val asked = read(page(call, text(2, "We are open", 400), title = "Maps", pack = pack))
            assertEquals("I cannot see who this calls. Please check in Maps and press “Call” there yourself.", asked.byHand)
        }
    }

    @Test fun `the same page in another app says nobody`() {
        for (pack in listOf("example.notes", "com.google.android.apps.mapslite", "$maps.beta")) nobody(page(call, number, pack = pack))
    }
}
