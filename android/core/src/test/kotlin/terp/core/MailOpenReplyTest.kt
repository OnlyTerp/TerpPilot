package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*

/** "Reply" in an open mail can get a yes, for it only opens a draft. The question stays, and sending has one of its own. */
class MailOpenReplyTest {
    private val names = listOf("Reply", "Reply all", "Reply to all", "Forward")
    private val click = Step("do" to "click", "id" to 1)
    private val mail = listOf(Row(2, Kind.TEXT, "Tea on Friday"), Row(3, Kind.TEXT, "Shall we meet at five?"))

    private fun open(button: Row, vararg more: Row, pack: String = "com.google.android.gm") =
        FakePhone(mail + more + button, "Mail", pack)
    private fun button(name: String) = Row(1, Kind.BUTTON, name)
    private fun read(phone: FakePhone, step: Step = click): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(step, seen, seen.row(1))!!
    }

    @Test fun `in an open mail each of them can get a yes`() {
        for (name in names) {
            val asked = read(open(button(name)))
            assertTrue(name, asked.yes)
            assertEquals(name, Deed.PRESS, asked.deed)
            assertEquals(name, asked.word)
            // A box to search in is none to write in.
            assertTrue(name, read(open(button(name), Row(4, Kind.FIELD, "Search in mail"))).yes)
        }
        for (pack in listOf("com.microsoft.office.outlook", "com.fsck.k9", "net.thunderbird.android", "com.samsung.android.email.provider"))
            assertTrue(pack, read(open(button("Reply"), pack = pack)).yes)
    }

    @Test fun `each of them is still asked about`() {
        for (name in names) {
            val question = Gate.risk(click, open(button(name)), spoken = "reply to this mail")
            assertNotNull(name, question)
            assertTrue(question, name in question!!)
        }
    }

    @Test fun `beside a message that is written Reply sends and needs somebody it goes to`() {
        val text = Row(4, Kind.AREA, "Compose email", "See you at five.")
        val asked = read(open(button("Reply"), text))
        assertEquals(Deed.SEND, asked.deed)
        assertEquals("See you at five.", asked.body)
        assertEquals(setOf(Part.WHO), asked.unknown)
        assertFalse(asked.yes)
        for (name in names) for (box in listOf(text, text.copy(value = ""))) assertFalse("$name ${box.value}", read(open(button(name), box)).yes)
    }

    @Test fun `anywhere else there is no yes`() {
        for (name in names) {
            val reply = button(name)
            for (pack in listOf("com.android.systemui", "example.voicemail", "example.notes")) assertFalse("$name $pack", read(open(reply, pack = pack)).yes)
            assertFalse(name, read(open(reply).apply { dialog = listOf("Answer this mail?") }).yes)
            assertFalse(name, read(open(reply).apply { partial = true }).yes)
            assertFalse(name, read(open(reply).apply { url = "https://mail.example.org/" }).yes)
            assertFalse(name, read(open(reply, Row(4, Kind.FIELD, "Password", secret = true))).yes)
            assertFalse(name, read(open(reply), Step("do" to "hold", "id" to 1)).yes)
            for (other in listOf(reply.copy(web = true), reply.copy(enabled = false), reply.copy(kind = Kind.ROW), reply.copy(hint = "Send now"), reply.copy(label = "$name now please")))
                assertFalse(other.toString(), read(open(other)).yes)
        }
    }

    @Test fun `a draft that must not be sent is not sent later`() {
        val draft = open(button("Send"), Row(4, Kind.FIELD, "To", "priya@example.org"), Row(5, Kind.AREA, "Compose email", "See you at five."))
        assertNotNull(Gate.ruledOut(click, draft, "draft a reply but don't send it"))
    }

    private class Prepared(private val reply: String) : Brain {
        override val name = "Prepared"
        override val room = 9000
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit) = reply.also(onText)
        override fun fresh() {}
    }

    @Test fun `one yes opens the draft and sends nothing`() = runBlocking {
        val phone = open(button("Reply"))
        phone.onPress = {
            if (it.label == "Reply") {
                key++
                title = "Compose"
                rows = listOf(Row(11, Kind.FIELD, "To", "priya@example.org"), Row(12, Kind.FIELD, "Subject", "Re: Tea on Friday"),
                    Row(13, Kind.AREA, "Compose email", "See you at five."), Row(14, Kind.BUTTON, "Send"))
            }
        }
        val holds = mutableListOf<Event.Hold>()
        suspend fun run(goal: String, brain: Brain?) = withTimeout(5000) { Pilot(phone, phone, { brain }, { null }, { holds += it; holds.size == 1 }).run(goal) }

        val brain = Prepared("""{"do":"click","id":1}{"do":"done","expect":[{"shows":"Re: Tea on Friday"}],"say":"The draft is open."}""")
        assertEquals(Status.DONE, run("reply to this mail", brain).status)
        assertTrue(holds.single().asked!!.yes)
        assertEquals(Deed.PRESS, holds.single().asked!!.deed)
        assertEquals(listOf("press Reply"), phone.did)

        // Sending is another question, and a no to it leaves the draft where it is.
        assertEquals(Status.DECLINED, run("press send", null).status)
        assertEquals(2, holds.size)
        assertEquals(Deed.SEND, holds.last().asked!!.deed)
        assertEquals(listOf("press Reply"), phone.did)
    }
}
