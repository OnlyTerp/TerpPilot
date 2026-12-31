package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class DraftUndoTest {
    private val send = Row(3, Kind.BUTTON, "Send", box = Box(0, 1150, 1080, 1400))

    private fun subject(value: String = "") = Row(1, Kind.FIELD, "Subject", value = value)
    private fun message(value: String = "") = Row(2, Kind.AREA, "Message", value = value)

    private fun setSubject(value: String) =
        """{"do":"set","id":1,"value":"$value"}{"do":"done","expect":[{"id":1,"value":"$value"}],"say":"Updated subject."}"""

    private fun setMessage(value: String) =
        """{"do":"set","id":2,"value":"$value"}{"do":"done","expect":[{"id":2,"value":"$value"}],"say":"Updated message."}"""

    private class Prepared(vararg val replies: String) : Brain {
        override val name = "Prepared"
        override val room = 9000
        val asked = mutableListOf<String>()

        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return replies.getOrElse(asked.lastIndex) { "" }.also(onText)
        }

        override fun fresh() {}
    }

    private fun pilot(
        phone: FakePhone,
        plan: Brain? = null,
        approve: suspend (Event.Hold) -> Boolean = { false },
        emit: (Event) -> Unit = {},
    ) = Pilot(phone, phone, { plan }, { null }, approve, emit)

    private fun truncatingPhone(rows: List<Row>, limit: Int = 12) = object : FakePhone(rows) {
        override fun set(row: Row, value: String, add: Boolean) {
            val actual = if (row.id == 2 && value.length > limit) value.take(limit) else value
            super.set(row, actual, add)
        }
    }

    @Test fun unprovenSecondDraftSealsPriorEditSoUndoIsNoOpInsteadOfRevertingWrongField() = runBlocking {
        // Cross-turn: Turn 1 edits Subject, Turn 2 writes a truncated Message draft (UNPROVEN).
        val crossPhone = truncatingPhone(listOf(subject("Old subject"), message("Old message"), send))
        val crossModel = Prepared(setSubject("First subject"), setMessage("Second draft message"))
        val crossPilot = pilot(crossPhone, crossModel)

        val first = crossPilot.run("Update the subject")
        assertEquals(Status.DONE, first.status)
        assertTrue(first.undo)
        assertEquals("First subject", crossPhone.row(1)?.value)

        val second = crossPilot.run("Draft the message")
        assertEquals(Status.UNPROVEN, second.status)
        assertFalse(second.undo)
        assertEquals("Second draft", crossPhone.row(2)?.value)

        val crossActionsBefore = crossPhone.did.size
        val crossUndo = crossPilot.run("undo")
        assertEquals(Status.FAIL, crossUndo.status)
        assertFalse(crossUndo.usedModel)
        assertEquals(2, crossModel.asked.size)
        assertEquals(crossActionsBefore, crossPhone.did.size)
        assertEquals("First subject", crossPhone.row(1)?.value)
        assertEquals("Second draft", crossPhone.row(2)?.value)

    }

    @Test fun noOpWriteOnSecondFieldSealsPriorFieldEdit() = runBlocking {
        val phone = FakePhone(listOf(subject("Old subject"), message("Already drafted"), send))
        val model = Prepared(
            setSubject("First subject"),
            """{"do":"set","id":2,"value":"Already drafted"}{"do":"look"}""",
            """{"do":"fail","say":"The message already says that."}""",
        )
        val p = pilot(phone, model)

        val first = p.run("Update the subject")
        assertEquals(Status.DONE, first.status)
        assertTrue(first.undo)
        assertEquals("First subject", phone.row(1)?.value)

        val second = p.run("Set message to the existing text")
        assertEquals(Status.FAIL, second.status)
        assertFalse(second.undo)
        assertEquals(3, model.asked.size)
        assertEquals("First subject", phone.row(1)?.value)
        assertEquals("Already drafted", phone.row(2)?.value)

        val actionsBefore = phone.did.size
        val undone = p.run("undo")
        assertEquals(Status.FAIL, undone.status)
        assertFalse(undone.usedModel)
        assertEquals(3, model.asked.size)
        assertEquals(actionsBefore, phone.did.size)
        assertEquals("First subject", phone.row(1)?.value)
        assertEquals("Already drafted", phone.row(2)?.value)
    }

    private val bothFields =
        """{"do":"set","id":1,"value":"Draft subject"}{"do":"set","id":2,"value":"Draft message"}{"do":"done","expect":[{"id":1,"value":"Draft subject"},{"id":2,"value":"Draft message"}],"say":"Draft ready."}"""

    @Test fun ignoredReverseWriteStopsUndoBeforeTheNextField() = runBlocking {
        val phone = object : FakePhone(listOf(subject("Old subject"), message("Old message"), send)) {
            override fun set(row: Row, value: String, add: Boolean) {
                if (row.id == 2 && value == "Old message") did += "ignored Message"
                else super.set(row, value, add)
            }
        }
        val events = mutableListOf<Event>()
        val p = pilot(phone, Prepared(bothFields), emit = { events += it })
        assertEquals(Status.DONE, p.run("Fill subject and message").status)
        phone.did.clear()
        events.clear()

        val undo = p.run("undo")
        assertEquals(Status.UNPROVEN, undo.status)
        assertFalse(undo.undo)
        assertEquals(listOf("ignored Message"), phone.did)
        assertFalse(events.any { it is Event.Did && it.ok })
        assertEquals("Draft subject", phone.row(1)?.value)
        assertEquals("Draft message", phone.row(2)?.value)
    }

    @Test fun stuckSwitchIsPressedOnceAndStopsUndoBeforeTheNextField() = runBlocking {
        val phone = FakePhone(listOf(subject("Old subject"), Row(2, Kind.CHECKBOX, "Weekly reminders", selected = false)))
        val plan = Prepared(
            """{"do":"set","id":1,"value":"Draft subject"}{"do":"click","id":2}{"do":"done","expect":[{"id":2,"selected":true}],"say":"Updated."}"""
        )
        val events = mutableListOf<Event>()
        val p = pilot(phone, plan, approve = { true }, emit = { events += it })
        assertEquals(Status.DONE, p.run("Update the subject and enable weekly reminders").status)
        phone.onPress = {}
        phone.did.clear()
        events.clear()

        val undo = p.run("undo")
        assertEquals(Status.UNPROVEN, undo.status)
        assertFalse(undo.undo)
        assertEquals(listOf("press Weekly reminders"), phone.did)
        assertFalse(events.any { it is Event.Did && it.ok })
        assertEquals("Draft subject", phone.row(1)?.value)
        assertEquals(true, phone.row(2)?.selected)
    }

    @Test fun delayedRestoreIsReportedOnlyOnceTheOriginalTextIsVisible() = runBlocking {
        val phone = object : FakePhone(listOf(subject("Old subject"))) {
            override fun set(row: Row, value: String, add: Boolean) {
                if (value != "Old subject") return super.set(row, value, add)
                did += "set Subject"
                var polls = 0
                onRead = { if (++polls == 3) replace(row.copy(value = value)) }
            }
        }
        val visible = mutableListOf<String?>()
        val p = pilot(phone, Prepared(setSubject("Draft subject")), emit = {
            if (it is Event.Did && it.ok) visible += phone.row(1)?.value
        })
        assertEquals(Status.DONE, p.run("Update the subject").status)
        phone.did.clear()
        visible.clear()

        assertEquals(Status.DONE, p.run("undo").status)
        assertEquals(listOf("set Subject"), phone.did)
        assertEquals(listOf("Old subject"), visible)
    }

    @Test fun aRedactedEmptyValueCannotProveThatUndoClearedTheField() = runBlocking {
        // The redacted row has the same empty label and value as the original field.
        val phone = object : FakePhone(listOf(Row(1, Kind.FIELD, ""))) {
            override fun set(row: Row, value: String, add: Boolean) {
                super.set(row, value, add)
                if (value.isEmpty()) replace(row.copy(value = "", secret = true))
            }
        }
        val p = pilot(phone, Prepared(setSubject("Draft subject")), approve = { true })
        assertEquals(Status.DONE, p.run("Update the subject").status)
        assertEquals(Status.UNPROVEN, p.run("undo").status)
    }

    @Test fun aUniqueRebuiltSwitchCanConfirmUndo() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.CHECKBOX, "Weekly reminders", selected = false)))
        val p = pilot(phone, approve = { true })
        assertEquals(Status.DONE, p.run("Turn on weekly reminders").status)
        phone.did.clear()
        phone.onPress = { row ->
            key++
            rows = listOf(row.copy(id = 2, selected = false))
        }
        assertEquals(Status.DONE, p.run("undo").status)
        assertEquals(listOf("press Weekly reminders"), phone.did)
        assertEquals(false, phone.row(2)?.selected)
    }

    @Test fun multiFieldUndoChecksAllFieldsBeforeReverting() = runBlocking {
        // Earlier field revised externally: undo must fail without mutating the untouched second field.
        val changedPhone = FakePhone(listOf(subject("Old subject"), message("Old message"), send))
        val changedModel = Prepared(bothFields)
        val changedPilot = pilot(changedPhone, changedModel)

        val filled = changedPilot.run("Fill subject and message")
        assertEquals(Status.DONE, filled.status)
        assertTrue(filled.undo)
        assertEquals("Draft subject", changedPhone.row(1)?.value)
        assertEquals("Draft message", changedPhone.row(2)?.value)

        changedPhone.replace(subject("Manual subject"))
        val actionsBefore = changedPhone.did.size
        val blockedUndo = changedPilot.run("undo")
        assertEquals(Status.FAIL, blockedUndo.status)
        assertFalse(blockedUndo.usedModel)
        assertEquals(1, changedModel.asked.size)
        assertEquals(actionsBefore, changedPhone.did.size)
        assertEquals("Manual subject", changedPhone.row(1)?.value)
        assertEquals("Draft message", changedPhone.row(2)?.value)

        // Nearby normal case: neither field changed externally, so undo restores both fields.
        val cleanPhone = FakePhone(listOf(subject("Old subject"), message("Old message"), send))
        val cleanModel = Prepared(bothFields)
        val cleanPilot = pilot(cleanPhone, cleanModel)

        assertEquals(Status.DONE, cleanPilot.run("Fill subject and message").status)
        val cleanUndo = cleanPilot.run("undo")
        assertEquals(Status.DONE, cleanUndo.status)
        assertFalse(cleanUndo.undo)
        assertFalse(cleanUndo.usedModel)
        assertEquals(1, cleanModel.asked.size)
        assertEquals("Old subject", cleanPhone.row(1)?.value)
        assertEquals("Old message", cleanPhone.row(2)?.value)

    }
}
