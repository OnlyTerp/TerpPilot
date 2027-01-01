package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class OpenedDialogSheetTest {
    private class ScriptedBrain(vararg val replies: String) : Brain {
        override val name = "Scripted"
        override val room = 9000
        val asked = mutableListOf<String>()
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return replies.getOrElse(asked.lastIndex) { """{"do":"fail","say":"No reply left."}""" }.also(onText)
        }
    }

    @Test fun chainedOverflowMenuToSubPickerThrowsSheetOpenedWithZeroRepairs() = runBlocking {
        val phone = FakePhone(
            listOf(Row(1, Kind.ROW, "Change labels"), Row(2, Kind.ROW, "Snooze")),
            "Mail",
            "example.mail"
        ).apply {
            dialog = listOf("More actions", "Change labels", "Snooze")
            onPress = { r ->
                when (r.id) {
                    1 -> {
                        key++
                        dialog = listOf("Change labels", "Work", "Receipts", "Apply")
                        rows = listOf(
                            Row(10, Kind.CHECKBOX, "Work", selected = false),
                            Row(11, Kind.CHECKBOX, "Receipts", selected = false),
                            Row(12, Kind.BUTTON, "Apply")
                        )
                    }
                    11 -> replace(r.copy(selected = true))
                    12 -> {
                        key++
                        dialog = null
                        rows = listOf(Row(20, Kind.TEXT, "Labeled Receipts"))
                    }
                }
            }
        }
        val brain = ScriptedBrain(
            """{"do":"click","id":1}{"do":"click","id":2}{"do":"look"}""",
            """{"do":"click","id":11}{"do":"look"}""",
            """{"do":"click","id":12}{"do":"look"}""",
            """{"do":"done","expect":[{"shows":"Labeled Receipts"}],"say":"Added the Receipts label."}"""
        )
        val events = mutableListOf<Event>()
        val result = Pilot(phone, phone, { brain }, { null }, { true }, { events += it }).run("Label this email Receipts")

        assertEquals(Status.DONE, result.status)
        assertTrue("Expected zero repairs, got ${events.filterIsInstance<Event.Repair>()}", events.none { it is Event.Repair })
        assertEquals(listOf("press Change labels", "press Receipts", "press Apply"), phone.did)
    }

    @Test fun chainedSubDialogWithErrorTextStillTriggersRepair() = runBlocking {
        val phone = FakePhone(
            listOf(Row(1, Kind.ROW, "Change labels")),
            "Mail",
            "example.mail"
        ).apply {
            dialog = listOf("More actions", "Change labels")
            onPress = {
                key++
                dialog = listOf("Failed to load labels", "OK")
                rows = listOf(Row(10, Kind.BUTTON, "OK"))
            }
        }
        val brain = ScriptedBrain(
            """{"do":"click","id":1}{"do":"look"}""",
            """{"do":"fail","say":"Labels could not load."}"""
        )
        val events = mutableListOf<Event>()
        val result = Pilot(phone, phone, { brain }, { null }, { true }, { events += it }).run("Open Change labels")

        assertEquals(Status.FAIL, result.status)
        assertEquals(1, events.count { it is Event.Repair })
        assertTrue("Failed to load labels" in brain.asked.last())
    }

    @Test fun cleanFilterSheetOverInboxContainingFailedEmailSubjectSucceeds() = runBlocking {
        val subject = Row(1, Kind.TEXT, "Delivery failed - Package 42")
        val filters = Row(2, Kind.BUTTON, "Filters")
        val phone = FakePhone(listOf(subject, filters), "Mail", "example.mail").apply {
            onPress = { r ->
                when (r.id) {
                    2 -> {
                        dialog = listOf("Filters", "Unread", "Apply")
                        rows = listOf(
                            subject,
                            Row(10, Kind.CHECKBOX, "Unread", selected = false),
                            Row(11, Kind.BUTTON, "Apply")
                        )
                    }
                    10 -> replace(r.copy(selected = true))
                    11 -> {
                        dialog = null
                        rows = listOf(Row(20, Kind.TEXT, "Showing unread"))
                    }
                }
            }
        }
        val brain = ScriptedBrain(
            """{"do":"click","id":2}{"do":"look"}""",
            """{"do":"click","id":10}{"do":"look"}""",
            """{"do":"click","id":11}{"do":"look"}""",
            """{"do":"done","expect":[{"shows":"Showing unread"}],"say":"Filtered to unread."}"""
        )
        val events = mutableListOf<Event>()
        val result = Pilot(phone, phone, { brain }, { null }, { true }, { events += it }).run("Filter to unread mail")

        assertEquals(Status.DONE, result.status)
        assertTrue("Expected zero repairs, got ${events.filterIsInstance<Event.Repair>()}", events.none { it is Event.Repair })
        assertEquals(listOf("press Filters", "press Unread", "press Apply"), phone.did)
    }

    @Test fun newErrorRowAppearingWithSheetStillRejectsSheet() = runBlocking {
        val filters = Row(1, Kind.BUTTON, "Filters")
        val phone = FakePhone(listOf(filters), "Mail", "example.mail").apply {
            onPress = {
                dialog = listOf("Filters", "Apply")
                rows = listOf(
                    Row(2, Kind.TEXT, "Error loading filters"),
                    Row(3, Kind.BUTTON, "Apply")
                )
            }
        }
        val brain = ScriptedBrain(
            """{"do":"click","id":1}{"do":"look"}""",
            """{"do":"fail","say":"Filters failed to load."}"""
        )
        val events = mutableListOf<Event>()
        val result = Pilot(phone, phone, { brain }, { null }, { true }, { events += it }).run("Open Filters")

        assertEquals(Status.FAIL, result.status)
        assertEquals(1, events.count { it is Event.Repair })
    }

    @Test fun directPressOpeningChainedPickerReportsDialogOpened() = runBlocking {
        val phone = FakePhone(
            listOf(Row(1, Kind.ROW, "Change labels"), Row(2, Kind.ROW, "Snooze")),
            "Mail",
            "example.mail"
        ).apply {
            dialog = listOf("More actions", "Change labels", "Snooze")
            onPress = {
                key++
                dialog = listOf("Change labels", "Work", "Apply")
                rows = listOf(Row(10, Kind.CHECKBOX, "Work", selected = false), Row(11, Kind.BUTTON, "Apply"))
            }
        }
        val result = Pilot(phone, phone, { null }, { null }, { false }).run("Tap Change labels")

        assertEquals(Status.DONE, result.status)
        assertEquals(Line.Key.DIALOG_OPENED.english, result.say)
        assertFalse(result.usedModel)
        assertEquals(listOf("press Change labels"), phone.did)
    }
}
