package com.onlyterp.terppilot.ui

import com.onlyterp.terppilot.R.string as S
import org.junit.Assert.*
import org.junit.Test
import terp.core.*
import terp.core.View.Mode
import java.io.File

class HomePageTest {
    private val server = Settings.All(brain = Settings.BrainKind.ADDRESS, address = "http://192.168.1.20:8080/v1", model = "qwen4-27b")
    private fun entry(at: Long, said: String, status: Status = Status.DONE, told: String = "Sent to Priya.", brain: String = "qwen4-27b") = History.Entry(at, said, status, told, emptyList(), brain)
    private fun done(said: String, status: Status, say: String, local: Boolean = false, model: Boolean = false) = View(Mode.DONE, said, outcome = Outcome(status, say, localOnly = local, usedModel = model), finishedAt = 10_000_000L)

    @Test fun `without a result there is no card`() {
        assertNull(lastOf(View(), emptyList()))
        assertNull(lastOf(done("", Status.DONE, ""), emptyList()))
    }

    @Test fun `the newest entry of History is the last result, with its page`() =
        assertEquals(Last(Status.DONE, "Sent to Priya.", 20, "20"), lastOf(View(), listOf(entry(20, "Text Priya"), entry(10, "Text Tom"))))

    @Test fun `what just ended is shown at once, and gets its page when History has it`() {
        val view = done("What is 17 times 23?", Status.ANSWER, "17 × 23 = 391")
        assertEquals(Last(Status.ANSWER, "17 × 23 = 391"), lastOf(view, listOf(entry(10, "Text Tom"))))
        assertEquals(Last(Status.ANSWER, "17 × 23 = 391", 20, "20"), lastOf(view, listOf(entry(20, "What is 17 times 23?", Status.ANSWER, "17 × 23 = 391"), entry(10, "Text Tom"))))
    }

    @Test fun `a voice that is missing is no part of the answer`() {
        val answer = "The battery is at 100% and charging."
        val told = View(Mode.DONE, "Battery", outcome = Outcome(Status.ANSWER, "$answer\nInstall a voice first.\nTerpPilot could not save this.", words = answer))
        assertEquals(Last(Status.ANSWER, answer, 20, "20", "Install a voice first.\nTerpPilot could not save this."), lastOf(told, listOf(entry(20, "Battery", Status.ANSWER, answer))))
        assertEquals("an answer of two lines is one answer", "", lastOf(done("Battery", Status.ANSWER, "$answer\nIt lasts two days."), emptyList())!!.notes)
    }

    @Test fun `what History must not keep never leads to a page of another request`() {
        val same = listOf(entry(20, "What is my code?", Status.ANSWER, "It is on the screen."))
        assertEquals("", lastOf(done("What is my code?", Status.ANSWER, "It is on the screen.", local = true), same)!!.page)
        assertEquals("", lastOf(done("", Status.ANSWER, "It is on the screen."), same)!!.page)
        assertEquals("", lastOf(done("What is my code?", Status.FAIL, "It is on the screen."), same)!!.page)
    }

    @Test fun `a stopped request shows what was asked`() {
        assertEquals("Text Priya", lastOf(done("Text Priya", Status.STOPPED, "Stopped."), emptyList())!!.text)
        assertEquals("Text Priya", lastOf(View(), listOf(entry(20, "Text Priya", Status.STOPPED, "Stopped.")))!!.text)
    }

    @Test fun `the brain is silent when the last request to it broke`() {
        val now = 10_000_000L
        val broke = entry(now - 60_000, "Text Priya", Status.ERROR, terp.core.Line(terp.core.Line.Key.BRAIN_TIMEOUT).toString())
        assertTrue(silent(server, View(), listOf(broke), now))
        assertTrue("a sum without the brain says nothing about it", silent(server, View(), listOf(entry(now - 1000, "17 times 23", Status.ANSWER, brain = ""), broke), now))
        assertFalse(silent(server, View(), listOf(entry(now - 1000, "Text Tom"), broke), now))
        assertFalse("another brain is set now", silent(server.copy(model = "other"), View(), listOf(broke), now))
        assertFalse("its page found it since", silent(server, View(), listOf(broke), now, checked = now - 1000))
        assertTrue("it broke again", silent(server, View(), listOf(broke), now, checked = now - 120_000))
        assertFalse("too long ago", silent(server, View(), listOf(broke.copy(at = now - 3_700_000)), now))
        assertFalse(silent(Settings.All(), View(), listOf(broke), now))
        assertTrue(silent(server, done("Text Priya", Status.ERROR, terp.core.Line(terp.core.Line.Key.BRAIN_SOCKET).toString(), model = true), emptyList(), now))
        assertFalse("something else broke", silent(server, done("Text Priya", Status.ERROR, "I could not open that app.", model = true), emptyList(), now))
        assertFalse(silent(server, done("Text Priya", Status.DONE, "Sent.", model = true), listOf(broke), now))
    }

    @Test fun `the live failure also expires or clears when the server answers`() {
        val error = terp.core.Line(terp.core.Line.Key.BRAIN_TIMEOUT).toString()
        val view = done("Text Priya", Status.ERROR, error, model = true)
        val at = view.finishedAt
        val saved = listOf(entry(at, view.heard, Status.ERROR, error))
        for (history in listOf(saved, emptyList())) {
            assertTrue(silent(server, view, history, at + 3_599_999, checked = at - 1))
            assertFalse(silent(server, view, history, at + 3_600_000))
            assertFalse(silent(server, view, history, at + 1000, checked = at + 500))
        }
    }

    @Test fun `a brain that answered badly did answer`() {
        val now = 10_000_000L
        val refused = terp.core.Line(terp.core.Line.Key.BRAIN_REFUSED).toString()
        assertFalse(silent(server, done("Text Priya", Status.ERROR, "I stopped there. What I did before that stays. $refused", model = true), emptyList(), now))
        assertFalse(silent(server, done("Text Priya", Status.ERROR, "$refused I could not save the history.", model = true), emptyList(), now))
        assertFalse(silent(server, View(), listOf(entry(now - 60_000, "Text Priya", Status.ERROR, refused)), now))
        assertFalse("in the language of the phone", silent(server, View(), listOf(entry(now - 60_000, "Text Priya", Status.ERROR, "Ελα BRAIN_REFUSED")), now) { "Ελα ${it.key}" })
        for (key in listOf(terp.core.Line.Key.BRAIN_TIMEOUT, terp.core.Line.Key.BRAIN_STILL_LOADING, terp.core.Line.Key.BRAIN_INTERRUPTED, terp.core.Line.Key.BRAIN_CHECK_KEY))
            assertTrue(key.name, silent(server, done("Text Priya", Status.ERROR, terp.core.Line(key).toString(), model = true), emptyList(), now))
    }

    @Test fun `the most important thing that is missing comes first`() {
        assertEquals(emptyList<Need>(), needs(false, false, false, false, false, false))
        assertEquals(listOf(Need.BUBBLE, Need.MICROPHONE, Need.BRAIN), needs(false, false, true, false, true, true))
        assertEquals("the microphone alone would not help", listOf(Need.EARS, Need.BRAIN), needs(false, false, false, true, true, true))
        assertEquals(listOf(Need.SETUP), needs(false, true, true, true, true, true))
        assertEquals(listOf(Need.PRIVATE, Need.BRAIN), needs(true, false, false, false, false, true))
    }

    @Test fun `what else is missing is named, each with its own repair`() {
        assertEquals(emptyList<Need>(), others(emptyList(), false))
        assertEquals(emptyList<Need>(), others(listOf(Need.BUBBLE), false))
        assertEquals(listOf(Need.MICROPHONE), others(listOf(Need.BUBBLE, Need.MICROPHONE), false))
        assertEquals(listOf(Need.BUBBLE, Need.MICROPHONE, Need.BRAIN), others(needs(true, false, true, false, true, true), false))
        assertEquals("nothing here brings the internet back", listOf(Need.BUBBLE, Need.MICROPHONE), others(needs(true, false, true, false, true, true), true))
    }

    @Test fun `without a network only a brain on this phone still thinks`() {
        val claude = Settings.All(brain = Settings.BrainKind.ANTHROPIC, model = "claude-sonnet-5-6")
        assertFalse(offline(claude, true))
        assertTrue(offline(claude, false))
        assertTrue(offline(server, false, "192.168.1.20"))
        for (host in listOf("localhost", "127.0.0.1", "[::1]")) assertFalse(offline(server, false, host))
        assertFalse("without a brain nothing is missing", offline(Settings.All(), false))
    }

    @Test fun `a request that needs a brain says so until there is one`() {
        assertTrue("Pilot says it in other words now", File("../core/src/main/kotlin/terp/core/Pilot.kt").readText().contains("Line.Key.CHOOSE_BRAIN"))
        val last = Last(Status.FAIL, NEEDS_BRAIN)
        assertTrue(needsBrain(Settings.All(), last))
        assertFalse(needsBrain(server, last))
        assertTrue(needsBrain(Settings.All(), Last(Status.FAIL, "Dafür ist eine KI nötig."), "Dafür ist eine KI nötig."))
        assertFalse(needsBrain(Settings.All(), Last(Status.FAIL, "I could not find Spotify on this phone.")))
    }

    @Test fun `every step stands in one place`() {
        val short = Event.Did("Opened Messages"); val long = Event.Did("Searched for “Weekend at the lake” in the list of all chats of the last two years")
        assertEquals(short, newest(View(Mode.WORKING, steps = listOf(long, short))))
        assertNull("too long for the row, so it is in the list", newest(View(Mode.WORKING, steps = listOf(short, long))))
        assertNull("while a question waits there is only Stop", newest(View(Mode.ASKING, steps = listOf(short))))
        assertNull(newest(View(Mode.WORKING)))
    }

    @Test fun `a step that failed is told by its own words, in any language`() {
        assertEquals("“Send”", failed(Event.Did("Pressed “Send”", false), "Pressed %1\$s"))
        assertEquals("„Senden“", failed(Event.Did("„Senden“ gedrückt", false), "%1\$s gedrückt"))
        assertNull("it worked", failed(Event.Did("Pressed “Send”"), "Pressed %1\$s"))
        assertNull(failed(Event.Did("Opened Messages", false), "Pressed %1\$s"))
        assertEquals("Messages", failed(Event.Did("Opened Messages", false), "Opened %1\$s"))
        assertFalse("the live step keeps the flag", newest(View(Mode.WORKING, steps = listOf(Event.Did("Pressed “Send”", false))))!!.ok)
    }

    @Test fun `an example that was used makes room for another`() {
        val all = listOf("a", "b", "c", "d", "e")
        assertEquals(listOf("a", "b", "c"), examples(all, View(), emptyList()))
        assertEquals(listOf("b", "c", "d"), examples(all, View(heard = "A"), emptyList()))
        assertEquals(listOf("c", "e", "d"), examples(all, View(), listOf(entry(5, "a"), entry(4, "B"), entry(1, "d"))))
    }

    @Test fun `every example without a brain is understood without a brain`() {
        val text = File("src/main/res/values/strings_home.xml").readText()
        val apps = listOf(AppInfo("Calculator", "com.example.calculator"))
        val examples = Regex("""name="home_try_(?:short|off)\d"[^>]*>([^<]+)<""").findAll(text).map { it.groupValues[1] }.toList()
        assertEquals(10, examples.size)
        examples.forEach { assertNotNull(it, Reflexes.read(it, null, apps)) }
    }
}
