package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class WriteReadbackVerificationTest {
    private class Prepared(vararg val replies: String) : Brain {
        override val name = "Prepared"
        override val room = 9000
        private var turn = 0
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String =
            replies.getOrElse(turn++) { "" }.also(onText)
    }

    private fun pilot(
        phone: FakePhone,
        vararg replies: String,
        emit: (Event) -> Unit = {},
    ) = Pilot(phone, phone, { Prepared(*replies) }, { null }, { true }, emit)

    @Test fun delayedPastePropagatesWithinPollWindowAndRecordsUndo() = runBlocking {
        val phone = object : FakePhone(
            listOf(Row(1, Kind.FIELD, "Message", value = "Link: ")),
            app = "Messenger",
            pack = "com.facebook.orca",
        ) {
            override fun paste(row: Row?) {
                val r = row ?: focused() ?: throw Trouble("No cursor.")
                did += if (row != null) "paste ${r.label}" else "paste"
                var polls = 0
                onRead = {
                    if (++polls == 3) {
                        replace(r.copy(value = r.value + clipboard))
                        focus = r.id
                    }
                }
            }
        }
        phone.clipboard = "https://youtu.be/abc"

        val p = pilot(
            phone,
            """{"do":"paste","id":1}{"do":"done","expect":[{"id":1,"value":"Link: https://youtu.be/abc"}],"say":"Pasted."}""",
        )
        val result = p.run("Paste the link into Message")
        assertEquals(Status.DONE, result.status)
        assertTrue(result.undo)
        assertEquals("Link: https://youtu.be/abc", phone.row(1)?.value)
        assertEquals(listOf("paste Message"), phone.did)

        val undone = p.run("undo")
        assertEquals(Status.DONE, undone.status)
        assertEquals("Link: ", phone.row(1)?.value)
    }

    @Test fun ignoredPasteThrowsUnprovenAndSealsEdits() = runBlocking {
        val subject = Row(1, Kind.FIELD, "Subject", value = "Old subject")
        val message = Row(2, Kind.AREA, "Message", value = "Draft: ")
        val send = Row(3, Kind.BUTTON, "Send", box = Box(0, 1150, 1080, 1400))
        val phone = object : FakePhone(listOf(subject, message, send), app = "Mail", pack = "example.mail") {
            override fun paste(row: Row?) {
                val r = row ?: focused() ?: throw Trouble("No cursor.")
                did += if (row != null) "paste ${r.label}" else "paste"
            }
        }.apply {
            clipboard = "https://youtu.be/abc"
            onPress = { r -> if (r.id == 3) rows += Row(4, Kind.TEXT, "Sent") }
        }

        val events = mutableListOf<Event>()
        val p = pilot(
            phone,
            """{"do":"set","id":1,"value":"New subject"}{"do":"paste","id":2}{"do":"click","id":3}{"do":"done","expect":[{"shows":"Sent"}],"say":"Sent."}""",
            emit = { events += it },
        )
        val result = p.run("Update the subject, paste the link, and send the message")
        assertEquals(Status.UNPROVEN, result.status)
        assertTrue(Line.Key.CHECK_WHAT_WRITTEN.english in result.say)
        assertFalse(result.undo)
        assertEquals(listOf("set Subject", "paste Message"), phone.did)
        assertFalse(events.any { it is Event.Repair })
        assertEquals("New subject", phone.row(1)?.value)
        assertEquals("Draft: ", phone.row(2)?.value)

        val undone = p.run("undo")
        assertEquals(Status.FAIL, undone.status)
        assertEquals("New subject", phone.row(1)?.value)
        assertEquals(listOf("set Subject", "paste Message"), phone.did)
    }

    @Test fun failedCheckboxSetThrowsCheckSwitch() = runBlocking {
        val checkbox = Row(6, Kind.CHECKBOX, "Weekly reminders", selected = false)
        val save = Row(7, Kind.BUTTON, "Save", box = Box(0, 1150, 1080, 1400))
        val phone = object : FakePhone(listOf(checkbox, save)) {
            override fun set(row: Row, value: String, add: Boolean) {
                did += "set ${row.label}"
            }
        }.apply {
            onPress = { r -> if (r.id == 7) rows += Row(8, Kind.TEXT, "Saved") }
        }

        val events = mutableListOf<Event>()
        val p = pilot(
            phone,
            """{"do":"set","id":6,"value":"on"}{"do":"click","id":7}{"do":"done","expect":[{"shows":"Saved"}],"say":"Saved."}""",
            emit = { events += it },
        )
        val result = p.run("Enable the reminder for each week and save")
        assertEquals(Status.UNPROVEN, result.status)
        assertTrue(Line.Key.CHECK_SWITCH.english in result.say)
        assertFalse(result.undo)
        assertEquals(listOf("set Weekly reminders"), phone.did)
        assertFalse(events.any { it is Event.Repair })
        assertEquals(false, phone.row(6)?.selected)
    }

    @Test fun alreadyMatchingCheckboxSetStillSucceedsIdempotently() = runBlocking {
        fun switchPhone(rows: List<Row>) = object : FakePhone(rows) {
            override fun set(row: Row, value: String, add: Boolean) {
                did += "set ${row.label}"
                if (row.kind == Kind.CHECKBOX) switchedOn(value)?.let { replace(row.copy(selected = it)) }
                else {
                    replace(row.copy(value = if (add) row.value + value else value))
                    focus = row.id
                }
            }
        }

        // Standalone already-matching set succeeds without creating a fake undo entry.
        val soloPhone = switchPhone(listOf(Row(6, Kind.CHECKBOX, "Weekly reminders", selected = true)))
        val soloPilot = pilot(
            soloPhone,
            """{"do":"set","id":6,"value":"on"}{"do":"look"}""",
            """{"do":"answer","say":"Weekly reminders is already on."}""",
        )
        val soloResult = soloPilot.run("Enable the reminder for each week and tell me")
        assertEquals(Status.ANSWER, soloResult.status)
        assertFalse(soloResult.undo)
        assertEquals(true, soloPhone.row(6)?.selected)
        assertEquals(listOf("set Weekly reminders"), soloPhone.did)
        assertEquals(Status.FAIL, soloPilot.run("undo").status)
        assertEquals(true, soloPhone.row(6)?.selected)

        // Paired with a real field edit, undo reverts only the field and never toggles the already-matching switch.
        val pairedPhone = switchPhone(
            listOf(
                Row(1, Kind.FIELD, "Note", value = "Old note"),
                Row(6, Kind.CHECKBOX, "Weekly reminders", selected = true),
            )
        )
        val pairedPilot = pilot(
            pairedPhone,
            """{"do":"set","id":6,"value":"on"}{"do":"set","id":1,"value":"New note"}{"do":"done","expect":[{"id":1,"value":"New note"},{"id":6,"selected":true}],"say":"Updated."}""",
        )
        val pairedResult = pairedPilot.run("Enable the reminder for each week and update the note")
        assertEquals(Status.DONE, pairedResult.status)
        assertTrue(pairedResult.undo)
        assertEquals("New note", pairedPhone.row(1)?.value)
        assertEquals(true, pairedPhone.row(6)?.selected)

        pairedPhone.did.clear()
        val undone = pairedPilot.run("undo")
        assertEquals(Status.DONE, undone.status)
        assertEquals("Old note", pairedPhone.row(1)?.value)
        assertEquals(true, pairedPhone.row(6)?.selected)
        assertEquals(listOf("set Note"), pairedPhone.did)
    }
}
