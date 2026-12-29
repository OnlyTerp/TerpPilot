package com.onlyterp.terppilot.ui

import kotlinx.coroutines.*
import org.junit.After
import org.junit.Assert.*
import org.junit.Test
import terp.core.*
import terp.core.View.Mode
import java.io.File
import javax.xml.parsers.DocumentBuilderFactory

private const val TIMER = "Set a timer for ten minutes"
private const val SUM = "What is 17 times 23?"

class SetupTryTest {
    @After fun open() { OneOnly.allowed = null }

    @Test fun `the same request in other words fits`() {
        for (words in listOf(TIMER, "set a timer for ten minutes.", "Set a timer for 10 minutes", " Set a timer for ten minutes! ")) assertTrue(words, fits(words, TIMER))
        assertTrue(fits("what is 17 times 23", SUM))
    }

    @Test fun `another request does not fit`() {
        for (words in listOf("", "Set a timer for one minute", "Set a timer for ten minutes and text Priya", "Open the camera", "stop", SUM)) assertFalse(words, fits(words, TIMER))
        assertFalse(fits("What is 17 times 24?", SUM))
        assertFalse("not understood twice is not the same", fits("write to Tom", "write to Mia"))
    }

    @Test fun `Clock may have stopped the timer since it was seen`() {
        val all = DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(File("src/main/res/values/strings_setup.xml")).getElementsByTagName("string")
        assertEquals("The timer started", (0 until all.length).map(all::item).single { it.attributes.getNamedItem("name").nodeValue == "setup_try_set" }.textContent)
    }

    /** Whoever translates the page writes a request that the app understands in this language. */
    @Test fun `both requests are understood in every language they are written in`() {
        val files = File("src/main/res").listFiles()!!.map { File(it, "strings_setup.xml") }.filter { it.exists() }
        assertTrue(files.isNotEmpty())
        for (file in files) {
            val all = DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(file).getElementsByTagName("string")
            fun text(name: String) = (0 until all.length).map(all::item).single { it.attributes.getNamedItem("name").nodeValue == name }.textContent
            val timer = Reflexes.read(text("setup_try_timer"), null, emptyList())
            assertEquals("${file.parentFile.name}: the timer", Reflexes.read(TIMER, null, emptyList()), timer)
            assertTrue("${file.parentFile.name}: the sum", (Reflexes.read(text("setup_try_sum"), null, emptyList()) as? Move.Tell)?.words.orEmpty().contains("391"))
        }
    }

    private fun hear(words: String, fresh: Boolean = true) = runBlocking {
        val ears = object : Ears { override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit) = words; override fun finish() = Unit }
        try { OneOnly(ears, { fresh }) { "only: $it" }.listen() } catch (why: Down) { "held back, ${why.message}" }
    }

    @Test fun `on the page only the one request gets through`() {
        assertEquals("Open the camera", hear("Open the camera"))
        OneOnly.allowed = TIMER
        assertEquals("held back, only: $TIMER", hear("Open the camera"))
        assertEquals("Set a timer for 10 minutes", hear("Set a timer for 10 minutes"))
    }

    @Test fun aLatePhraseStillBelongsToTheOriginalExample() = runBlocking {
        val ears = object : Ears {
            override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit): String {
                OneOnly.allowed = null
                return "Set a timer for five minutes"
            }
            override fun finish() {}
        }
        OneOnly.allowed = TIMER
        try {
            OneOnly(ears, { true }) { it }.listen()
            fail("The words got through")
        } catch (e: Down) { assertEquals(TIMER, e.message) }
    }

    @Test fun leavingPracticeDiscardsEvenTheExampleBeforeItCanStart() = runBlocking {
        val started = CompletableDeferred<Unit>()
        val words = CompletableDeferred<String>()
        val ears = object : Ears, Voice {
            override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit): String {
                started.complete(Unit)
                return withContext(NonCancellable) { words.await() }
            }
            override fun finish() {}
            override suspend fun speak(text: String) {}
            override fun hush() {}
        }
        val store = MemoryStore()
        val history = History(store) { 0L }
        val session = Session(this, OneOnly(ears, { true }) { it }, ears, history, Settings(store)) { ask, emit ->
            Pilot(nothing(), nothing(), { null }, { null }, ask, emit)
        }
        val leave = OneOnly.practise(session, TIMER)
        session.talk()
        try {
            withTimeout(5000) { started.await() }
            leave()
        } finally { words.complete(TIMER) }
        coroutineContext.job.children.toList().joinAll()
        assertEquals(Mode.IDLE, session.view.value.mode)
        assertTrue(history.all.isEmpty())
    }

    private inline fun <reified T> nothing() = java.lang.reflect.Proxy.newProxyInstance(T::class.java.classLoader, arrayOf(T::class.java)) { _, _, _ -> error("No work expected") } as T

    @Test fun `stop, silence and answers always get through`() {
        OneOnly.allowed = TIMER
        for (words in listOf("stop", "")) assertEquals(words, hear(words))
        assertEquals("no", hear("no", fresh = false))
    }

    private fun after(now: View, before: View = View()) = Try.after(before, now, TIMER)?.tried
    private fun done(status: Status, heard: String = TIMER) = View(Mode.DONE, heard, outcome = Outcome(status, "words"))

    @Test fun `a tick only stands for what is certain`() {
        assertEquals(Tried.DONE, after(done(Status.DONE)))
        assertEquals(Tried.ASKED, after(done(Status.UNPROVEN)))
        for (status in listOf(Status.FAIL, Status.ERROR, Status.DECLINED, Status.ASK)) assertEquals(status.name, Tried.FAILED, after(done(status)))
    }

    @Test fun `what belongs to something else changes nothing`() {
        assertNull(after(done(Status.STOPPED)))
        assertNull(after(done(Status.DONE, "Open the camera")))
        assertNull(after(View()))
    }

    @Test fun `a timer that was cut off may be running, so nobody is asked to simply do it again`() {
        val stopped = View(Mode.DONE, outcome = Outcome(Status.STOPPED, "Stopped."))
        assertEquals(Tried.CUT, after(stopped, View(Mode.WORKING, TIMER)))
        assertEquals(Tried.CUT, after(stopped, View(Mode.WORKING, "set a timer for 10 minutes")))
        assertNull("it had not begun", after(stopped, View(Mode.LISTENING)))
        assertNull("something else was held back", after(stopped, View(Mode.WORKING, "Open the camera")))
        assertNull("a sum does nothing", Try.after(View(Mode.WORKING, "What is 17 times 23?"), stopped, "What is 17 times 23?"))
    }

    @Test fun `silence is only what follows listening`() {
        assertEquals(Tried.SILENT, after(View(), View(Mode.LISTENING)))
        assertEquals(Tried.NOT, after(View(Mode.LISTENING)))
        assertEquals("the microphone had trouble", Tried.TROUBLE, after(View(Mode.DONE, outcome = Outcome(Status.ERROR, "words", "")), View(Mode.LISTENING)))
    }
}
