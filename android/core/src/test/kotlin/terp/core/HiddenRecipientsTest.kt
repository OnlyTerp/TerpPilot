package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*
import terp.core.Asked.Deed.*

class HiddenRecipientsTest {
    private val send = Row(1, Kind.BUTTON, "Send", box = Box(900, 1700, 1060, 1800))
    private fun box(id: Int, label: String, value: String, top: Int, kind: Kind = Kind.FIELD) = Row(id, kind, label, value, box = Box(40, top, 880, top + 100))
    private fun text(id: Int, label: String, top: Int, code: String = "") = Row(id, Kind.TEXT, label, box = Box(40, top, 1000, top + 80), code = code)
    private fun chip(label: String, kind: Kind = Kind.BUTTON) = Row(20, kind, label, box = Box(900, 310, 1000, 390))
    private fun to(value: String) = box(2, "To", value, 300)

    private fun mail(vararg rows: Row, subject: String = "Tea", body: String = "Hello", pack: String = "com.google.android.gm") =
        FakePhone(listOf(*rows, box(8, "Subject", subject, 560), box(9, "Compose email", body, 700, Kind.AREA), send), "Mail", pack).also { it.title = "Compose" }
    private fun notes(vararg rows: Row) = FakePhone(listOf(*rows, box(9, "Message", "Hello", 700), send))

    private fun read(phone: FakePhone): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to 1), seen, seen.row(1))!!.also { assertEquals(SEND, it.deed) }
    }
    private fun refused(phone: FakePhone, why: String = "") {
        val asked = read(phone)
        assertEquals("$why $asked", setOf(Part.WHO), asked.unknown)
        assertFalse(why, asked.yes)
    }
    private fun allowed(phone: FakePhone, why: String = "") = read(phone).let { assertTrue("$why $it", it.yes) }

    @Test fun `a number of others at the end of the box has no yes`() {
        for (people in listOf("Tom, Ann +2", "Tom and 3 more", "Tom, 3 more", "Tom, Ann & 2 others", "Tom and 1 other", "Tom, Ann (+2)", "Tom, Ann, +12", "tom@example.com +2", "Tom <tom@example.com>, +2",
            "Tom and 3 more people", "Tom, Ann \u200E+2\u200E", "Tom, Ann\u00A0+2", "TOM AND 3 MORE")) {
            refused(mail(to(people)), people)
            refused(notes(to(people)), people)
        }
        assertEquals("I cannot see who this goes to. Please check in Mail and press “Send” there yourself.", read(mail(to("Tom, Ann +2"))).byHand)
    }

    @Test fun `people who are all shown keep their yes`() {
        for (people in listOf("Tom, Ann", "Tom <tom@example.com>", "tom+news@example.com", "tom+2@example.com", "Tom <tom+2@example.com>, ann@example.com", "+61 412 555 010", "Tom +61412555010", "Tom Moreno", "Studio 54"))
            allowed(mail(to(people)), people)
    }

    @Test fun `a collapsed Cc or Bcc counts as well`() {
        for (copy in listOf("Cc", "Bcc")) {
            refused(mail(to("Tom"), box(3, copy, "Mia +2", 430)), copy)
            refused(mail(to("Tom"), text(3, "$copy: Mia and 3 more", 430)), copy)
            allowed(mail(to("Tom"), box(3, copy, "Mia", 430)), copy)
            allowed(mail(to("Tom"), box(3, copy, "", 430)), copy)
        }
    }

    @Test fun `the number can be a chip of its own`() {
        for (label in listOf("+2", "2 more", "and 2 more", "2 others")) for (kind in listOf(Kind.BUTTON, Kind.TEXT)) {
            refused(mail(to("Tom"), chip(label, kind)), label)
            refused(mail(to(""), Row(5, Kind.BUTTON, "tom@example.com", box = Box(200, 310, 700, 390)), chip(label, kind)), label)
        }
        refused(mail(to("Tom"), text(3, "+2", 430, "recipient_chip")))
        for (label in listOf("Add Cc/Bcc", "More options", "Ann")) allowed(mail(to("Tom"), chip(label)), label)
        // This one is the country of the number.
        allowed(notes(box(2, "Phone number", "412 555 010", 300), chip("+61")))
    }

    @Test fun `a line that names the receivers counts like a box`() {
        for (line in listOf("To: Tom, Ann +2", "To Tom and 3 more", "Recipients: Tom, 2 others")) refused(notes(text(2, line, 300)), line)
        allowed(notes(text(2, "To: Tom, Ann", 300)))
    }

    @Test fun `a number in the mail itself changes nothing`() {
        for (words in listOf("+2", "Tom, Ann +2", "To: Tom and 3 more")) {
            allowed(mail(to("Tom"), body = words), words)
            allowed(mail(to("Tom"), subject = words), words)
            allowed(mail(to("Tom"), text(7, words, 1200)), words)
        }
    }

    @Test fun `in a chat somebody can write such a line`() {
        val bar = listOf(Row(10, Kind.BUTTON, "Navigate up", box = Box(0, 80, 150, 200)), Row(11, Kind.TEXT, "Priya", box = Box(200, 80, 350, 200)), Row(12, Kind.BUTTON, "More options", box = Box(900, 80, 1050, 200)))
        val phone = FakePhone(bar + text(2, "To: Tom and 3 more", 400) + box(9, "Message", "Hello", 1700) + send, "Chats", "com.whatsapp")
        allowed(phone)
        assertEquals(listOf(Who("Priya")), read(phone).to)
    }

    @Test fun `a yes cannot send to people who are only counted`() = runBlocking {
        val phone = mail(this@HiddenRecipientsTest.to("Tom, Ann +2"))
        val holds = mutableListOf<Event.Hold>()
        val result = Pilot(phone, phone, { null }, { null }, { holds += it; true }).run("press send")
        assertEquals(Status.FAIL, result.status)
        assertFalse(holds.single().asked!!.yes)
        assertTrue(phone.did.isEmpty())
    }
}
