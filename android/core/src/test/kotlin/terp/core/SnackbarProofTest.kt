package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class SnackbarProofTest {
    private class ScriptedBrain(vararg val replies: String) : Brain {
        override val name = "Scripted"
        override val room = 9000
        val asked = mutableListOf<String>()
        var onAsk: (Int) -> Unit = {}
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            onAsk(asked.size)
            return replies.getOrElse(asked.lastIndex) { """{"do":"fail","say":"No reply left."}""" }.also(onText)
        }
    }

    @Test fun snackbarDisappearingDuringModelReplyStillProvesDone() = runBlocking {
        val copy = Row(1, Kind.BUTTON, "Copy link")
        val title = Row(2, Kind.TEXT, "Demo video")
        val toast = Row(3, Kind.TEXT, "Copied")
        val phone = FakePhone(listOf(title, copy), "Video", "example.video").apply {
            onPress = { if (it.id == 1) rows = listOf(title, copy, toast) }
        }
        val brain = ScriptedBrain(
            """{"do":"click","id":1}{"do":"look"}""",
            """{"do":"done","expect":[{"shows":"Copied"}],"say":"Copied the link."}"""
        )
        // Simulate Material toast auto-dismissing while the model generates its reply.
        brain.onAsk = { turn -> if (turn == 2) phone.rows = listOf(title, copy) }

        val events = mutableListOf<Event>()
        val result = Pilot(phone, phone, { brain }, { null }, { true }, { events += it }).run("Copy the video link")
        assertEquals(Status.DONE, result.status)
        assertEquals("Copied the link.", result.say)
        assertTrue(events.none { it is Event.Repair })
        assertEquals(listOf("press Copy link"), phone.did)
    }

    @Test fun snackbarWithUndoButtonDismissingStillProvesSnooze() = runBlocking {
        val mailA = Row(1, Kind.ROW, "Newsletter")
        val mailB = Row(2, Kind.ROW, "Receipt")
        val snooze = Row(3, Kind.BUTTON, "Snooze")
        val phone = FakePhone(listOf(mailA, mailB, snooze), "Mail", "example.mail").apply {
            onPress = {
                if (it.id == 3) {
                    rows = listOf(
                        mailB,
                        snooze,
                        Row(4, Kind.TEXT, "1 snoozed"),
                        Row(5, Kind.BUTTON, "Undo"),
                    )
                }
            }
        }
        val brain = ScriptedBrain(
            """{"do":"click","id":3}{"do":"look"}""",
            """{"do":"done","expect":[{"shows":"1 snoozed"},{"gone":"Newsletter"}],"say":"Snoozed the email."}"""
        )
        brain.onAsk = { turn -> if (turn == 2) phone.rows = listOf(mailB, snooze) }

        val events = mutableListOf<Event>()
        val result = Pilot(phone, phone, { brain }, { null }, { true }, { events += it }).run("Snooze Newsletter")
        assertEquals(Status.DONE, result.status)
        assertEquals("Snoozed the email.", result.say)
        assertTrue(events.none { it is Event.Repair })
        assertEquals(listOf("press Snooze"), phone.did)
    }

    @Test fun lateErrorReplacingSnackbarStillTriggersComplaintAndNeverClaimsDone() = runBlocking {
        val save = Row(1, Kind.BUTTON, "Save")
        val phone = FakePhone(listOf(save), "Notes", "example.notes").apply {
            onPress = { rows = listOf(save, Row(2, Kind.TEXT, "Saved")) }
        }
        val brain = ScriptedBrain(
            """{"do":"click","id":1}{"do":"look"}""",
            """{"do":"done","expect":[{"shows":"Saved"}],"say":"Saved."}""",
            """{"do":"fail","say":"Could not save."}"""
        )
        brain.onAsk = { turn -> if (turn == 2) phone.rows = listOf(save, Row(3, Kind.TEXT, "Could not save")) }

        val events = mutableListOf<Event>()
        val result = Pilot(phone, phone, { brain }, { null }, { true }, { events += it }).run("Save the note")
        assertEquals(Status.FAIL, result.status)
        assertTrue(events.any { it is Event.Repair })
        assertTrue("Could not save" in brain.asked.last())
    }

    @Test fun revertedRowOrReappearedItemCannotUseDismissedToast() = runBlocking {
        val mailA = Row(1, Kind.ROW, "Newsletter")
        val mailB = Row(2, Kind.ROW, "Receipt")
        val snooze = Row(3, Kind.BUTTON, "Snooze")
        val phone = FakePhone(listOf(mailA, mailB, snooze), "Mail", "example.mail").apply {
            onPress = {
                if (it.id == 3) {
                    rows = listOf(mailB, snooze, Row(4, Kind.TEXT, "1 snoozed"), Row(5, Kind.BUTTON, "Undo"))
                }
            }
        }
        val brain = ScriptedBrain(
            """{"do":"click","id":3}{"do":"look"}""",
            """{"do":"done","expect":[{"shows":"1 snoozed"}],"say":"Snoozed."}""",
            """{"do":"fail","say":"It reappeared."}"""
        )
        // Snackbar disappears AND the snoozed row reappears (action reverted).
        brain.onAsk = { turn -> if (turn == 2) phone.rows = listOf(mailA, mailB, snooze) }

        val events = mutableListOf<Event>()
        val result = Pilot(phone, phone, { brain }, { null }, { true }, { events += it }).run("Snooze Newsletter")
        assertEquals(Status.FAIL, result.status)
        assertTrue(events.any { it is Event.Repair })
        assertEquals(listOf("press Snooze"), phone.did)
    }

    @Test fun preActionSnapshotCannotSelfProve() = runBlocking {
        val copy = Row(1, Kind.BUTTON, "Copy link")
        val oldToast = Row(2, Kind.TEXT, "Copied")
        val phone = FakePhone(listOf(copy, oldToast), "Video", "example.video").apply {
            // Press does nothing; the pre-existing toast simply disappears afterwards.
            onPress = { rows = listOf(copy) }
        }
        val brain = ScriptedBrain(
            """{"do":"click","id":1}{"do":"done","expect":[{"shows":"Copied"}],"say":"Copied."}""",
            """{"do":"fail","say":"Could not confirm."}"""
        )
        val events = mutableListOf<Event>()
        val result = Pilot(phone, phone, { brain }, { null }, { true }, { events += it }).run("Copy the link")
        assertEquals(Status.FAIL, result.status)
        assertTrue(events.any { it is Event.Repair })
    }

    @Test fun dismissedToastRejectsErrorToastsNonSnackbarControlsAndPreActionSnapshots() {
        val base = Seen(
            key = 1, pack = "example.mail", app = "Mail", title = "Inbox", url = "",
            rows = listOf(Row(1, Kind.ROW, "Receipt"), Row(2, Kind.BUTTON, "Archive")),
            focus = null, selection = null, dialog = null, partial = false, width = 1080, height = 2400
        )
        val withToast = base.copy(rows = base.rows + listOf(Row(3, Kind.TEXT, "1 archived"), Row(4, Kind.BUTTON, "Undo")))
        assertTrue(Describe.dismissedToast(withToast, base))

        // Ticking clock on the surviving screen is still allowed.
        val withClockAndToast = base.copy(rows = base.rows + listOf(Row(3, Kind.TEXT, "10:01"), Row(4, Kind.TEXT, "Saved")))
        val tickedAfter = base.copy(rows = base.rows + Row(3, Kind.TEXT, "10:02"))
        assertTrue(Describe.dismissedToast(withClockAndToast, tickedAfter))

        // Error toast, lone button, non-snackbar button, secret row, partial screen, or identical screen must be rejected.
        val withError = base.copy(rows = base.rows + Row(3, Kind.TEXT, "Failed to save"))
        val withOnlyButton = base.copy(rows = base.rows + Row(3, Kind.BUTTON, "Undo"))
        val withOrdinaryButton = base.copy(rows = base.rows + listOf(Row(3, Kind.TEXT, "Saved"), Row(4, Kind.BUTTON, "Send")))
        val withSecret = base.copy(rows = base.rows + Row(3, Kind.TEXT, "482913", secret = true))
        val withRowGone = base.copy(rows = base.rows + listOf(Row(3, Kind.TEXT, "Saved"), Row(4, Kind.ROW, "Draft")))
        val switchedPage = base.copy(title = "Trash")

        assertFalse(Describe.dismissedToast(base, base))
        assertFalse(Describe.dismissedToast(withError, base))
        assertFalse(Describe.dismissedToast(withOnlyButton, base))
        assertFalse(Describe.dismissedToast(withOrdinaryButton, base))
        assertFalse(Describe.dismissedToast(withSecret, base))
        assertFalse(Describe.dismissedToast(withRowGone, base))
        assertFalse(Describe.dismissedToast(withToast, switchedPage))
        assertFalse(Describe.dismissedToast(withToast, base.copy(partial = true)))
        assertFalse(Describe.dismissedToast(withToast, base.copy(hidden = 1)))
    }
}
