package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class DisabledSendComposerTest {
    private val goal = """Draft "Lunch?" in this chat"""
    private val message = Row(2, Kind.AREA, "Message")
    private val send = Row(3, Kind.BUTTON, "Send", enabled = false)
    private val phone = FakePhone(listOf(message, send))

    private fun read(request: String = goal) = Reflexes.read(request, phone, phone.apps())

    @Test fun disabledSendIdentifiesAnEmptyChat() {
        val set = Step("do" to "set", "id" to 2, "value" to "Lunch?")
        assertEquals(Move.Do(listOf(set)), read())
        assertNull(read("Draft Lunch? in this chat"))
    }

    @Test fun pilotOnlyFillsTheMessage() = runBlocking {
        val result = Pilot(phone, phone, { null }, { null }, { false }).run(goal)
        assertEquals(Status.DONE, result.status)
        assertEquals(listOf("set Message"), phone.did)
        assertEquals("Lunch?", phone.row(2)?.value)
        assertTrue(phone.served.isEmpty())
    }

    @Test fun composerMustBeEnabledEmptyNativeAndPublic() {
        for (field in listOf(message.copy(enabled = false), message.copy(value = "Earlier draft"),
            message.copy(web = true), message.copy(secret = true))) {
            phone.replace(field)
            assertNull(read())
        }
    }

    @Test fun sendMustBeUniqueNativeAndPublic() {
        phone.replace(send.copy(web = true))
        assertNull(read())
        phone.replace(send.copy(secret = true))
        assertNull(read())
        phone.rows = listOf(message, send, send.copy(id = 4, enabled = true))
        assertNull(read())
    }

    @Test fun chatNeedsOneTextHolderAndACompleteScreenWithoutADialog() {
        phone.rows = listOf(message, send, Row(4, Kind.FIELD, "Subject"))
        assertNull(read())
        phone.rows = listOf(message, send)
        phone.partial = true
        assertNull(read())
        phone.partial = false
        phone.dialog = listOf("Continue?")
        assertNull(read())
    }

    @Test fun sendingRequiresASeparateApproval() {
        assertNull(read("$goal then send"))
        phone.replace(message.copy(value = "Lunch?"))
        phone.replace(send.copy(enabled = true))
        val request = "Press Send"
        val click = Step("do" to "click", "id" to 3)
        assertEquals(Move.Do(listOf(click)), read(request))
        assertNotNull(Gate.riskPrompt(click, phone, spoken = request))
    }
}
