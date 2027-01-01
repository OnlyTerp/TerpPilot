package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class EditedControlLiveTitleTest {
    private class Planner(vararg val replies: String, override val room: Int = 9000) : Brain {
        override val name = "Prepared"
        override val sees = true
        val asked = mutableListOf<String>()
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return replies[minOf(asked.size, replies.size) - 1].also(onText)
        }
        override fun fresh() {}
    }

    private fun pilot(phone: FakePhone, plan: Brain? = null, yes: Boolean = true) =
        Pilot(phone, phone, { plan }, { null }, { yes })

    @Test fun typingNoteTitleUpdatingWindowTitleSucceedsAndUndoes() = runBlocking {
        val phone = object : FakePhone(listOf(Row(1, Kind.FIELD, "Title")), "Notes", "example.notes") {
            init { title = "Untitled" }
            override fun set(row: Row, value: String, add: Boolean) {
                super.set(row, value, add)
                title = row(row.id)?.value.orEmpty().ifBlank { "Untitled" }
            }
        }
        val planner = Planner(
            """{"do":"set","id":1,"value":"Groceries"}{"do":"done","expect":[{"id":1,"value":"Groceries"}],"say":"Titled."}"""
        )
        val driver = pilot(phone, planner)

        val written = driver.run("Title this note Groceries")
        assertEquals(Status.DONE, written.status)
        assertTrue(written.undo)
        assertEquals("Groceries", phone.row(1)?.value)
        assertEquals("Groceries", phone.title)

        val undone = driver.run("undo")
        assertEquals(Status.DONE, undone.status)
        assertEquals("", phone.row(1)?.value)
        assertEquals("Untitled", phone.title)
    }

    @Test fun typingSearchUpdatingBrowserUrlInSameWindowSucceeds() = runBlocking {
        val phone = object : FakePhone(listOf(Row(1, Kind.FIELD, "Search")), "Chrome", "com.android.chrome") {
            init {
                isBrowser = true
                url = "https://example.org"
            }
            override fun set(row: Row, value: String, add: Boolean) {
                super.set(row, value, add)
                url = "https://example.org/search?q=$value"
            }
        }
        val planner = Planner(
            """{"do":"set","id":1,"value":"weather"}{"do":"done","expect":[{"id":1,"value":"weather"}],"say":"Searched."}"""
        )
        val result = pilot(phone, planner).run("Type weather in the search box")
        assertEquals(Status.DONE, result.status)
        assertFalse(Line.Key.CHECK_WHAT_CHANGED.english in result.say)
        assertEquals("weather", phone.row(1)?.value)
        assertEquals("https://example.org/search?q=weather", phone.url)
    }

    @Test fun differentWindowKeyOrOpenedDialogStillFailsSafe() = runBlocking {
        val plan = """{"do":"set","id":1,"value":"Groceries"}{"do":"done","expect":[{"id":1,"value":"Groceries"}],"say":"Titled."}"""

        val switchedWindow = object : FakePhone(listOf(Row(1, Kind.FIELD, "Title")), "Notes", "example.notes") {
            init { title = "Untitled" }
            override fun set(row: Row, value: String, add: Boolean) {
                super.set(row, value, add)
                key++
            }
        }
        val switchedResult = pilot(switchedWindow, Planner(plan)).run("Title this note Groceries")
        assertEquals(Status.UNPROVEN, switchedResult.status)
        assertTrue(Line.Key.CHECK_WHAT_CHANGED.english in switchedResult.say)
        assertFalse(switchedResult.undo)

        val openedDialog = object : FakePhone(listOf(Row(1, Kind.FIELD, "Title")), "Notes", "example.notes") {
            init { title = "Untitled" }
            override fun set(row: Row, value: String, add: Boolean) {
                super.set(row, value, add)
                dialog = listOf("Error saving note")
            }
        }
        val dialogResult = pilot(openedDialog, Planner(plan)).run("Title this note Groceries")
        assertEquals(Status.UNPROVEN, dialogResult.status)
        assertTrue(Line.Key.CHECK_WHAT_CHANGED.english in dialogResult.say)
        assertFalse(dialogResult.undo)
    }

    @Test fun checkboxToggleChangingTitleStillRequiresSamePage() = runBlocking {
        val toggle = Row(1, Kind.CHECKBOX, "Dark theme", selected = false)
        val phone = FakePhone(listOf(toggle), "Settings", "com.android.settings").apply {
            title = "Display"
            onPress = {
                replace(toggle.copy(selected = true))
                title = "Battery"
            }
        }
        val result = pilot(phone).run("Turn on dark theme")
        assertEquals(Status.UNPROVEN, result.status)
        assertTrue(Line.Key.CHECK_WHAT_CHANGED.english in result.say)
        assertFalse(result.undo)
        assertEquals(listOf("press Dark theme"), phone.did)
    }
}
