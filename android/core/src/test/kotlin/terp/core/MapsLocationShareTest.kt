package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*

/** One tap on a contact in Google Maps shares a live location or a trip. The question says with whom. */
class MapsLocationShareTest {
    private fun row(id: Int, label: String, kind: Kind = Kind.ROW) = Row(id, kind, label, box = Box(0, id * 150, 1080, id * 150 + 140))
    private fun maps(vararg rows: Row, title: String = "Share your real-time location") =
        FakePhone(rows.toList(), "Maps", "com.google.android.apps.maps").also { it.title = title }
    private fun click(id: Int) = Step("do" to "click", "id" to id)
    private fun risk(phone: FakePhone, id: Int = 1) = Gate.risk(click(id), phone)
    private fun facts(phone: FakePhone, id: Int = 1): Asked {
        val page = Seen.read(phone, phone.width, phone.height)
        return Facts.read(click(id), page, page.row(id))!!
    }
    private fun asksWhoGetsIt(phone: FakePhone, id: Int = 1) {
        val question = risk(phone, id)
        assertTrue("$question", question?.contains(Line(Line.Key.WHY_RECEIVER).toString()) == true)
    }

    @Test fun `a contact on the sharing page is asked about by name`() {
        val phone = maps(row(1, "Priya"), row(2, "Mia"), row(3, "For 1 hour"))
        asksWhoGetsIt(phone)
        val asked = facts(phone)
        assertEquals(Deed.SHARE, asked.deed)
        assertEquals(listOf(Who("Priya")), asked.to)
        assertTrue(asked.yes)
    }

    @Test fun `after a no the contact is not pressed`() {
        val phone = maps(row(1, "Priya"), row(2, "Mia"))
        val brain = object : Brain {
            override val name = "Prepared"
            override val room = 9000
            override val sees = false
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit) = """{"do":"click","id":1}""".also(onText)
            override fun fresh() {}
        }
        val holds = mutableListOf<Event.Hold>()
        val result = runBlocking {
            withTimeout(5000) { Pilot(phone, phone, { brain }, { null }, { holds += it; false }).run("press Priya") }
        }
        assertEquals(Status.DECLINED, result.status)
        val hold = holds.single()
        assertEquals(Deed.SHARE, hold.asked!!.deed)
        assertEquals(listOf(Who("Priya")), hold.asked!!.to)
        assertEquals(Event.Hold.Action.SHARE, hold.action)
        assertEquals(emptyList<String>(), phone.did)
    }

    @Test fun `two contacts with the same name get no yes`() {
        val phone = maps(row(1, "Tom"), row(2, "Tom"), row(3, "Mia"))
        for (id in 1..2) {
            asksWhoGetsIt(phone, id)
            val asked = facts(phone, id)
            assertEquals(Deed.SHARE, asked.deed)
            assertEquals(setOf(Part.WHICH), asked.unknown)
            assertFalse(asked.yes)
        }
        assertTrue(facts(phone, 3).yes)
    }

    @Test fun `how long it is shared is asked and stays by hand`() {
        for (kind in listOf(Kind.ROW, Kind.BUTTON, Kind.RADIO)) for (name in listOf("Until you turn this off", "For 1 hour")) {
            val phone = maps(row(1, name, kind), row(2, "Priya"))
            asksWhoGetsIt(phone)
            val asked = facts(phone)
            assertEquals("$kind $name", Deed.PRESS, asked.deed)
            assertEquals("$kind $name", emptyList<Who>(), asked.to)
            assertFalse("$kind $name", asked.yes)
        }
    }

    @Test fun `leaving the sharing page asks nothing`() {
        for (name in listOf("Back", "Close")) assertNull(name, risk(maps(row(1, name, Kind.BUTTON), row(2, "Priya"))))
    }

    @Test fun `a search result in Maps is no contact`() {
        val phone = maps(row(1, "Priya"), row(2, "Parking garage, Open"), title = "Search results")
        assertNull(risk(phone))
        val asked = facts(phone)
        assertEquals(Deed.PRESS, asked.deed)
        assertEquals(emptyList<Who>(), asked.to)
    }
}
