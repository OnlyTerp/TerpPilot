package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Deed.SEND
import terp.core.Asked.Part.WHAT
import terp.core.Asked.Part.WHICH
import terp.core.Asked.Part.WHO
import terp.core.Asked.Who
import terp.core.Event.Hold.Action

class CalendarInvitationReviewTest {
    private fun sendButton(id: Int = 1) = Row(id, Kind.BUTTON, "Send invitations", box = Box(760, 1700, 1040, 1800))
    private fun field(id: Int, label: String, value: String, top: Int) =
        Row(id, Kind.FIELD, label, value, box = Box(40, top, 1000, top + 90))

    private fun page(vararg rows: Row) = FakePhone(rows.toList(), "Calendar", "com.google.android.calendar")

    private fun invitationRows(
        title: String = "Planning",
        starts: String = "2027-03-01 10:00 UTC",
        ends: String = "2027-03-01 11:00 UTC",
        guests: List<String> = listOf("Lee", "Jo"),
    ): List<Row> = buildList {
        add(field(2, "Title", title, 200))
        add(field(3, "Starts", starts, 320))
        add(field(4, "Ends", ends, 440))
        guests.forEachIndexed { index, guest -> add(field(5 + index, "Guests", guest, 560 + index * 110)) }
        add(sendButton())
    }

    private fun read(phone: FakePhone, known: String = "", id: Int = 1): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to id), seen, seen.row(id), known)!!
    }

    @Test fun `reviews a complete calendar invitation as SEND with all guests and SEND action`() = runBlocking {
        val phone = page(*invitationRows().toTypedArray())
        val a = read(phone)
        assertEquals(SEND, a.deed)
        assertEquals(listOf(Who("Lee"), Who("Jo")), a.to)
        assertEquals(
            listOf(
                Gate.Typed("Title", "Planning"),
                Gate.Typed("Starts", "2027-03-01 10:00 UTC"),
                Gate.Typed("Ends", "2027-03-01 11:00 UTC"),
            ),
            a.boxes,
        )
        assertTrue(a.yes)

        val holds = mutableListOf<Event.Hold>()
        val result = withTimeout(5000) {
            Pilot(phone, phone, { null }, { null }, { hold -> holds += hold; false }).run("press Send invitations")
        }
        assertEquals(Status.DECLINED, result.status)
        val h = holds.single()
        assertEquals(Action.SEND, h.action)
        assertEquals(a, h.asked)
    }

    @Test fun `shows title start end and every guest in the rendered approval question`() {
        val phone = page(*invitationRows().toTypedArray())
        val step = Step("do" to "click", "id" to 1)
        val a = read(phone)
        val q = Gate.riskPrompt(step, phone)!!.checked(a).render(Line::toString)
        assertTrue(q, listOf("Planning", "10:00 UTC", "11:00 UTC", "Lee", "Jo").all { it in q })
    }

    @Test fun `missing guests or an empty second guest field marks WHO unknown`() {
        val noGuests = read(page(*invitationRows(guests = emptyList()).toTypedArray()))
        assertTrue(WHO in noGuests.unknown)
        assertEquals(emptyList<Who>(), noGuests.to)
        assertFalse(noGuests.yes)

        val emptySecond = read(page(*invitationRows(guests = listOf("Lee", "")).toTypedArray()))
        assertTrue(WHO in emptySecond.unknown)
        assertFalse(emptySecond.yes)
    }

    @Test fun `missing time reversed time range or recurrence choice marks WHAT unknown`() {
        val missingTime = read(page(
            field(2, "Title", "Planning", 200),
            field(3, "Starts", "2027-03-01 10:00 UTC", 320),
            field(5, "Guests", "Lee", 560),
            field(6, "Guests", "Jo", 670),
            sendButton(),
        ))
        assertTrue(WHAT in missingTime.unknown)
        assertFalse(missingTime.yes)

        val reversed = read(page(*invitationRows(starts = "2027-03-01 11:00 UTC", ends = "2027-03-01 10:00 UTC").toTypedArray()))
        assertTrue(WHAT in reversed.unknown)
        assertFalse(reversed.yes)

        val recurrence = read(page(*(invitationRows() + Row(9, Kind.RADIO, "This event", selected = true, box = Box(40, 820, 600, 900))).toTypedArray()))
        assertTrue(WHAT in recurrence.unknown)
        assertFalse(recurrence.yes)
    }

    @Test fun `two known numbers for a guest mark WHICH unknown`() {
        val phone = page(*invitationRows().toTypedArray())
        val a = read(phone, known = "Lee, 0412 555 010\nLee, 0412 555 099")
        assertTrue(WHICH in a.unknown)
        assertFalse(a.yes)
    }

    @Test fun `changing only the end time requires a fresh review and does not press on refusal`() = runBlocking {
        val ends = field(4, "Ends", "2027-03-01 11:00 UTC", 440)
        val phone = page(
            field(2, "Title", "Planning", 200),
            field(3, "Starts", "2027-03-01 10:00 UTC", 320),
            ends,
            field(5, "Guests", "Lee", 560),
            field(6, "Guests", "Jo", 670),
            sendButton(),
        )
        val holds = mutableListOf<Event.Hold>()
        val result = withTimeout(5000) {
            Pilot(phone, phone, { null }, { null }, { hold ->
                holds += hold
                if (holds.size == 1) {
                    phone.replace(ends.copy(value = "2027-03-01 11:30 UTC"))
                    true
                } else {
                    false
                }
            }).run("press Send invitations")
        }
        assertEquals(Status.DECLINED, result.status)
        assertEquals(2, holds.size)
        assertTrue(holds.last().again)
        assertTrue(holds.last().question, "11:30 UTC" in holds.last().question)
        assertTrue(phone.did.isEmpty())
    }
}
