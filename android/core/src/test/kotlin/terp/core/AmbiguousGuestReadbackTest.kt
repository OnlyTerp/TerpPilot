package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Part.WHICH

class AmbiguousGuestReadbackTest {
    private val sams = "Sam, 202 555 0111\nSam, 202 555 0112"

    private fun calendar(first: String = "Lee", second: String = "Sam") = FakePhone(listOf(
        Row(1, Kind.FIELD, "Guests", first),
        Row(2, Kind.FIELD, "Guests", second),
        Row(3, Kind.FIELD, "Message", "Lunch at noon"),
        Row(4, Kind.BUTTON, "Send"),
    ), "Calendar", "example.calendar")

    private fun read(phone: FakePhone = calendar(), known: String = sams): Asked {
        val page = Seen.read(phone, phone.width, phone.height)
        return requireNotNull(Facts.read(Step("do" to "click", "id" to 4), page, page.row(4), known))
    }

    @Test fun `only the identity of a guest is missing`() {
        val a = read()
        assertEquals(setOf(WHICH), a.unknown)
        assertFalse(a.yes)
    }

    @Test fun `the second guest needs a choice and the guest order stays intact`() {
        val a = read()
        assertEquals(listOf("Lee", "Sam"), a.to.map { it.name })
        assertEquals(listOf("Sam"), a.byHandLines().first().args)
        val legacy = a.copy(ambiguousNames = emptyList())
        assertEquals(Line.Key.ASKED_WHO_TO, legacy.byHandLines().first().key)
        assertEquals(a.byHandLines(), legacy.copy(to = listOf(Asked.Who("Sam"))).byHandLines())
    }

    @Test fun `Sam still needs a choice when listed first`() {
        val a = read(calendar("Sam", "Lee"))
        assertEquals(listOf("Sam"), a.byHandLines().first().args)
    }

    @Test fun `each ambiguous guest is named once in guest order`() {
        val a = read(known = "$sams\nLee, 202 555 0113\nLee, 202 555 0114")
        assertEquals(listOf("Lee", "Sam"), a.byHandLines().filter { it.key == Line.Key.ASKED_WHICH }.map { it.args.single() })
    }

    @Test fun `a number beside Sam resolves the choice`() {
        val a = read(calendar(second = "Sam (202 555 0112)"))
        assertEquals(Asked.Who("Sam", "202 555 0112"), a.to.last())
        assertFalse(WHICH in a.unknown)
    }

    @Test fun `the manual card asks only about Sam`() {
        val phone = calendar()
        phone.rows += sams.lines().mapIndexed { index, line -> Row(5 + index, Kind.TEXT, line) }
        val holds = mutableListOf<Event.Hold>()
        runBlocking {
            withTimeout(5000) {
                Pilot(phone, phone, { null }, { null }, { holds += it; false }).run("press send")
            }
        }
        val h = holds.single()
        assertEquals(Event.Hold.Action.NONE, h.action)
        assertTrue("more than one Sam" in h.question)
        assertFalse("more than one Lee" in h.question)
        assertTrue(phone.did.isEmpty())
    }
}
