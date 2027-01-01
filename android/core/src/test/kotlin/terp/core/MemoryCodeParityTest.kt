package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class MemoryCodeParityTest {
    private val store = MemoryStore()
    private val notes = Notes(store)
    private val routines = Routines(store)
    private val code = "Your code is 482913"

    @Test fun `a recognised code cannot create a notes file`() {
        val error = assertThrows(Trouble::class.java) { notes.add(code) }
        assertEquals(Line.Key.NO_KEEP_SECRETS, error.line?.key)
        assertNull(store.read("notes"))
    }

    @Test fun `check both the original words and the line that would be saved`() {
        for (text in listOf("Login code 482913\u0001x", "Login\ncode 482913")) {
            assertTrue(containsSecret(text))
            assertThrows(Trouble::class.java) { notes.add(text) }
        }
        assertNull(store.read("notes"))
    }

    @Test fun `a code in a routine name or goal leaves the saved list intact`() {
        val morning = Routines.Routine("Morning", listOf("Open Maps", "Battery"))
        routines.save(morning)
        val before = store.read("routines")
        assertNotNull(before)
        for (bad in listOf(morning.copy(goals = listOf("Open Maps", "Login code 482913")), morning.copy(name = code))) {
            val error = assertThrows(Trouble::class.java) { routines.save(bad) }
            assertEquals(Line.Key.NO_KEEP_SECRETS, error.line?.key)
            assertEquals(before, store.read("routines"))
        }
    }

    @Test fun `a code anywhere excludes the entire entry from follow up and history`() {
        val history = History(store) { 100L }
        val entry = History.Entry(100L, "Open Maps", Status.DONE, "Opened.", listOf("Open Maps"))
        assertTrue(history.canKeep(entry))
        history.add(entry)
        val before = store.read("history")
        assertNotNull(before)
        for (bad in listOf(entry.copy(said = code), entry.copy(told = code), entry.copy(brain = code),
            entry.copy(steps = entry.steps + code))) {
            assertFalse(history.canKeep(bad))
            history.add(bad)
            assertEquals(before, store.read("history"))
            assertEquals(listOf(entry), history.read())
        }
    }

    @Test fun `an old note with a code blocks reads and replacement`() {
        val saved = """["Tea","$code"]"""
        store.write("notes", saved)
        assertTrue(notes.damaged)
        assertTrue(notes.all.isEmpty())
        val error = assertThrows(Trouble::class.java) { notes.add("Coffee") }
        assertEquals(Line.Key.NOTES_UNREADABLE, error.line?.key)
        assertEquals(saved, store.read("notes"))
    }

    @Test fun `an old routine with a code blocks reads and replacement`() {
        val saved = """[{"name":"Morning","goals":["Open Maps","Login code 482913"]}]"""
        store.write("routines", saved)
        assertTrue(routines.damaged)
        assertTrue(routines.all.isEmpty())
        val error = assertThrows(Trouble::class.java) { routines.save(Routines.Routine("Morning", listOf("Battery"))) }
        assertEquals(Line.Key.ROUTINES_UNREADABLE, error.line?.key)
        assertEquals(saved, store.read("routines"))
    }

    @Test fun `ordinary numbers stay useful and password cues stay blocked`() {
        notes.add("Booking code 482913")
        notes.add("Platform 12")
        assertThrows(Trouble::class.java) { notes.add("My password") }
        assertEquals(listOf("Booking code 482913", "Platform 12"), notes.all)
    }

    @Test fun `messages distinguish a hidden code from hidden text`() = runBlocking {
        val panel = FakePhone(app = "System UI", pack = "com.android.systemui").apply {
            title = "Notification shade"
            installed = listOf(AppInfo("Messages", "example.sms"))
        }
        suspend fun preview(text: String): String {
            panel.rows = listOf(
                Row(1, Kind.TEXT, "Messages", code = "app_name_text"),
                Row(2, Kind.TEXT, "Reminder", code = "title"),
                Row(3, Kind.TEXT, text, code = "text"),
            )
            return checkNotNull(Shade.answer("Read my notifications", panel, Closed(store))).say
        }
        val reply = preview(code)
        assertEquals("One hidden code.", reply)
        assertFalse(reply.any(Char::isDigit))
        assertEquals("One notification with hidden text.", preview("Verification code 482913"))
    }
}
