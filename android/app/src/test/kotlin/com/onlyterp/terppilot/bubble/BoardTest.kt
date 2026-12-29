package com.onlyterp.terppilot.bubble

import com.onlyterp.terppilot.bubble.Board.Speech
import android.view.accessibility.AccessibilityWindowInfo as Window
import com.onlyterp.terppilot.hands.Pane
import com.onlyterp.terppilot.services.PhoneText
import com.onlyterp.terppilot.ui.OneOnly
import com.onlyterp.terppilot.ui.Page
import com.onlyterp.terppilot.voice.PhoneVoice.Said
import com.onlyterp.terppilot.voice.missing
import kotlinx.coroutines.*
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.first
import org.junit.After
import org.junit.Assert.*
import org.junit.Test
import terp.core.*
import terp.core.Asked.*
import terp.core.View.Mode
import java.io.File
import java.lang.reflect.Proxy

/** The board in front of the real session of core: who may say yes, when, and what stands there afterwards. */
class BoardTest {
    private class Sound : Ears, Voice {
        override var automaticQuestions = true
        val questions = Channel<String>(Channel.UNLIMITED)
        override suspend fun ask(text: String): Boolean {
            questions.send(text)
            return true
        }
        val asked = Channel<CompletableDeferred<String>>(Channel.UNLIMITED)
        override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit) = CompletableDeferred<String>().also { asked.send(it) }.await()
        override fun finish() = Unit
        override suspend fun speak(text: String) = Unit
        override fun hush() = Unit
    }

    private class Here : Outside {
        var time = 100_000L
        override var locked = false
        override var microphone = true
        override var types = false
        override var ears = true
        override var answers = true
        override var reader = false
        var above = Obstruction.UNKNOWN
        override fun obstruction() = above
        override var online = true
        override var brain = true
        val read = mutableListOf<String>()
        private val due = mutableListOf<Pair<Long, () -> Unit>>()
        override fun now() = time
        var failed: ((String) -> Unit)? = null
        override fun read(text: String, failed: (String) -> Unit) { read += text; this.failed = failed }
        override fun hush() = Unit
        override fun copy(text: String) = Unit
        override fun open(page: Page) = Unit
        override fun later(at: Long, block: () -> Unit) { if (at != Long.MAX_VALUE) due += at to block }
        fun pass(ms: Long) { time += ms; due.filter { it.first <= time }.also { due -= it.toSet() }.forEach { it.second() } }
    }

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private val sound = Sound()
    private val here = Here()
    private val settings = Settings(MemoryStore()).apply { all = all.copy(speaks = true, language = "en") }
    private lateinit var ask: suspend (Event.Hold) -> Boolean
    private val session = Session(scope, sound, sound, History(MemoryStore()) { here.time }, settings, { here.time }, passed = here::now) { ask, emit ->
        this.ask = ask
        Pilot(nothing(), nothing(), { null }, { null }, ask, emit)
    }
    private val board = Board(session, here)

    /** A phone on which nothing stands. */
    private inline fun <reified T> nothing() = Proxy.newProxyInstance(T::class.java.classLoader, arrayOf(T::class.java)) { _, method, _ ->
        when (method.returnType) { Boolean::class.java -> false; Int::class.java -> 1000; List::class.java -> emptyList<Any>(); String::class.java -> ""; else -> null }
    } as T

    @Test fun menuExitIsDistinctFromDismissingTheControls() {
        var exits = 0
        board.menu()
        board.closeOpen()
        board.leave { exits++ }
        assertEquals(0, exits)
        board.menu()
        board.leave { exits++ }
        assertNull(board.open)
        board.leave { exits++ }
        assertEquals(1, exits)
    }

    @Test fun aLateCloseCannotAnswerOrHideAQuestion() = test {
        val reply = asks()
        board.menu()
        board.leave { fail("the menu cannot close over a question") }
        board.asking!!.no()
        assertFalse(reply.now())
    }

    @Test fun talkBackWaitsForExplicitReadout() = test {
        sound.automaticQuestions = false
        here.reader = true
        val reply = asks()
        val q = board.asking!!
        q.cut(1)
        assertEquals(Speech.WAIT, board.speech)
        q.still(false); here.pass(500); reply.waits()
        assertTrue(sound.questions.tryReceive().isFailure)
        assertEquals(Speech.READ, board.speech)
        here.locked = true
        board.speak()
        assertNull("a locked phone reads nothing out", withTimeoutOrNull(300) { sound.questions.receive() })
        here.locked = false
        board.tap()
        assertSame(q.question, withTimeout(3000) { sound.questions.receive() })
        assertTrue(sound.asked.tryReceive().isFailure)
        board.said = Said(q.question)
        assertEquals(Speech.READY, board.speech)
        q.no(); assertFalse(reply.now())
    }

    @Test fun missingOrAmbiguousWindowDataCannotClearAQuestion() {
        val bounds = Box(30, 40, 180, 280)
        val card = Pane(2, Window.TYPE_ACCESSIBILITY_OVERLAY, 4, bounds)
        val app = Pane(1, Window.TYPE_APPLICATION, 1, Box(0, 0, 300, 600))
        val keyboard = Pane(3, Window.TYPE_INPUT_METHOD, 6, Box(0, 240, 300, 600))
        val other = Pane(4, Window.TYPE_SYSTEM, 7, Box(12, 40, 100, 100))
        val above = Pane(5, Window.TYPE_SYSTEM, 5, Box(0, 0, 300, 30))
        assertEquals(Obstruction.UNKNOWN, obstruction(2, bounds, listOf(app)))
        assertEquals(Obstruction.UNKNOWN, obstruction(2, bounds.copy(top = 44), listOf(card, app)))
        assertEquals(Obstruction.UNKNOWN, obstruction(2, bounds, listOf(card, app, card)))
        assertEquals(Obstruction.KEYBOARD, obstruction(2, bounds, listOf(keyboard, card, app)))
        assertEquals(Obstruction.WINDOW, obstruction(2, bounds, listOf(other, card, app)))
        assertEquals(Obstruction.CLEAR, obstruction(2, bounds, listOf(above, card, app)))
    }

    @Test fun onlyClearWindowsRestartReview() = test {
        val reply = asks()
        val q = board.asking!!
        q.cut(2); q.next(); q.still(false); here.pass(1000)
        q.cover(true)
        for (problem in listOf(Obstruction.KEYBOARD, Obstruction.UNKNOWN, Obstruction.WINDOW)) {
            here.above = problem
            q.checkAgain(); here.pass(2000)
            assertEquals(problem, q.obstruction)
            assertFalse(q.yes())
        }
        here.above = Obstruction.CLEAR
        q.checkAgain()
        assertFalse(q.gate.covered)
        assertEquals(0, q.gate.page)
        assertFalse(q.yes())
        q.next(); q.still(false)
        assertFalse(q.yes())
        here.pass(500)
        assertTrue(q.yes()); assertTrue(reply.now())
    }

    @Test fun onlyTurningPagesRenewsTheDeadline() = test {
        val reply = asks()
        val q = board.asking!!
        q.cut(2)
        here.pass(120_000)
        assertTrue(q.timeToWarning() <= 0)
        q.cut(2); q.back()
        assertTrue(q.timeToWarning() <= 0)
        q.next()
        assertEquals(120_000L, q.timeToWarning())
        q.still(false); here.pass(100_000)
        assertTrue(q.yes()); assertTrue(reply.now())
    }

    @After fun end() { session.stop(); scope.cancel() }

    private fun Session.put(field: String, value: Any?) = Session::class.java.getDeclaredField(field).apply { isAccessible = true }.set(this, value)
    private suspend fun until(what: (View) -> Boolean) { withTimeout(5000) { session.view.first(what) }; board.update(session.view.value) }

    private val messages = App("Messages", "com.example.messages")
    private val send = Asked(Deed.SEND, "Send", messages, to = listOf(Who("Priya")), body = "I am ten minutes late.")

    /** A request runs and holds this up. What comes back is what the pilot gets. */
    private suspend fun asks(asked: Asked? = send): Deferred<Boolean> {
        val me = Job()
        session.put("work", me); session.put("running", me); session.put("preferences", settings.all)
        val old = session.view.value.question
        val reply = scope.async { ask(Event.Hold("Press “Send” in Messages?", asked = asked)) }
        until { it.question != null && it.question !== old }
        return reply
    }
    private suspend fun Deferred<Boolean>.waits() { delay(50); assertTrue("somebody answered", isActive) }
    private suspend fun Deferred<Boolean>.now() = withTimeout(5000) { await() }.also { until { it.mode != Mode.ASKING } }
    private suspend fun says(words: String) = withTimeout(5000) { sound.asked.receive() }.complete(words)

    private fun test(block: suspend CoroutineScope.() -> Unit) = runBlocking { block() }

    @Test fun `finger, screen reader and voice all wait for the same gate`() = test {
        val ways = mapOf<String, suspend (Asking) -> Unit>(
            "a finger" to { it.yes(here.time) },
            "TalkBack, a switch or a key" to { it.yes() },
            "the bubble and a spoken yes" to { board.tap(); if (board.speech == Speech.READY) says("yes") },
            "a spoken yes that the card knows nothing of" to { session.talk(it.question); says("yes"); until { view -> view.mode != Mode.ASKING || view.answer.isNotBlank() } },
        )
        for ((way, yes) in ways) {
            val reply = asks()
            val q = board.asking!!
            here.pass(5000)
            board.said = Said(q.question)
            delay(100)
            suspend fun refused(why: Consent.Shut) {
                assertEquals(way, why, q.gate.shut)
                yes(q)
                reply.waits()
                assertSame(way, q, board.asking)
            }
            refused(Consent.Shut.HAND)
            q.cut(2); q.still(false); here.pass(2000)
            refused(Consent.Shut.PAGES)
            q.next()
            refused(Consent.Shut.MOMENT)
            q.still(true); here.pass(1499)
            refused(Consent.Shut.MOMENT)
            here.pass(1)
            q.cover(true)
            refused(Consent.Shut.COVERED)
            q.cover(false); q.next(); q.still(false); here.pass(500)
            assertNull(way, q.gate.shut)
            yes(q)
            assertTrue(way, reply.now())
        }
    }

    @Test fun `a question on several pages is shut from its first moment, and after each new cut`() = test {
        val reply = asks()
        val q = board.asking!!
        // Without a word from the card core would take a yes at once.
        session.answer(q.question, true)
        reply.waits()
        q.cut(1); q.still(false); here.pass(500)
        q.cut(3); q.still(false); here.pass(5000)
        session.answer(q.question, true)
        reply.waits()
        q.no()
        assertFalse(reply.now())
    }

    @Test fun `voice listens only after all of it was read out and seen`() = test {
        val reply = asks()
        val q = board.asking!!
        q.cut(1); q.still(false); here.pass(500)
        assertEquals(Speech.WAIT, board.speech)
        board.tap()
        assertTrue(sound.asked.tryReceive().isFailure)
        board.said = Said(q.question)
        assertEquals(Speech.READY, board.speech)
        q.cut(2); q.still(false); here.pass(500)
        assertEquals(Speech.WAIT, board.speech)
        // An answer that would leave the phone, or one to a question without a yes.
        here.answers = false
        assertEquals(Speech.NONE, board.speech)
        q.no(); reply.now()
        here.answers = true
        val other = asks(send.copy(unknown = setOf(Part.WHO)))
        assertEquals(Speech.NONE, board.speech)
        board.asking!!.no(); other.now()
    }

    @Test fun `a button of which only the name is known cannot be approved even after a cut`() = test {
        val browser = App("Browser", "com.example.browser", "example.com")
        for (facts in listOf(Asked(Deed.PRESS, "Submit", browser, page = "Library card"), Asked(Deed.PRESS, "", browser),
            Asked(Deed.PRESS, "Submit", browser, says = listOf("Send the form?")), Asked(Deed.PRESS, "Submit", browser, things = listOf("Newsletter")),
            Asked(Deed.PRESS, "Weiter", browser, boxes = listOf(terp.core.Gate.Typed("Name", "Mia"))))) {
            val reply = asks(facts)
            val q = board.asking!!
            q.cut(1); q.still(false); here.pass(5000)
            assertFalse(q.yes())
            assertEquals(Board.Speech.NONE, board.speech)
            reply.waits()
            q.leave()
            assertFalse(reply.now())
        }
    }

    @Test fun `a button with its form, a switch and what TerpPilot does itself keep their yes`() = test {
        val browser = App("Browser", "com.example.browser", "example.com")
        val submit = Asked(Deed.PRESS, "Submit", browser)
        // Without facts: a note, a routine, an address to open. Their question says everything.
        for (facts in listOf(null, submit.copy(deed = Deed.SEND, form = true, boxes = listOf(terp.core.Gate.Typed("Name", "Mia"))), Asked(Deed.PRESS, "Wi-Fi", browser, How.OFF))) {
            val reply = asks(facts)
            val q = board.asking!!
            assertFalse(q.yes())
            q.cut(1); q.still(false); here.pass(5000)
            assertTrue("$facts", q.yes())
            assertTrue(reply.now())
        }
    }

    @Test fun `an old card approves nothing`() = test {
        val first = asks()
        val old = board.asking!!.apply { cut(1); still(false) }
        here.pass(500)
        session.answer(old.question, false)
        first.now()
        val second = asks()
        assertNotSame(old, board.asking)
        old.yes(); old.leave(); old.no()
        second.waits()
        board.asking!!.no()
        assertFalse(second.now())
    }

    @Test fun `after three minutes a yes is a no, and the card says so`() = test {
        val reply = asks()
        board.asking!!.apply { cut(1); still(false) }
        here.pass(180_000)
        board.asking!!.yes()
        assertFalse(reply.now())
        val late = asks()
        here.pass(179_000)
        // Core's own clock ends it.
        session.answer(session.view.value.question!!, false)
        late.now()
        assertEquals(send, (board.note as Note.Expired).asked)
        assertEquals(Card.FLOW, board.card)
    }

    @Test fun `a request that had begun comes back to read and never starts by itself`() = test {
        for (begun in listOf(true, false)) {
            val note = Note.Expired(send, "Text Priya", begun)
            board.draft.value = "older words"
            board.update(View(Mode.ASKING, "Text Priya", steps = if (begun) listOf(Event.Did("Wrote text")) else emptyList(), question = "Send?", asked = send, run = if (begun) 1 else 2))
            here.pass(179_000)
            board.update(View(Mode.DONE, outcome = Outcome(Status.DECLINED, "Okay, I left it alone.")))
            assertEquals(note, board.note)
        }
        board.resume("Text Priya")
        assertEquals(Card.TYPE, board.card)
        assertEquals("Text Priya", board.draft.value)
        assertTrue(board.resumed)
        assertEquals("nothing runs yet", Mode.IDLE, session.view.value.mode)
        board.submit()
        assertFalse(board.resumed)
        assertEquals("what was typed before is not lost", "older words", board.draft.value)
    }

    @Test fun `reading aloud that fails says why, and the answer stays`() = test {
        val answer = Outcome(Status.ANSWER, "It opens at ten.")
        board.update(View(Mode.DONE, outcome = answer))
        board.read()
        here.failed!!("Install a voice.")
        assertEquals("Install a voice.", board.mute)
        assertEquals("It opens at ten.", board.result)
        assertEquals(Card.FLOW, board.card)
        val late = here.failed!!
        board.update(View(Mode.DONE, outcome = Outcome(Status.ANSWER, "It closes at five.")))
        assertNull("not for another answer", board.mute)
        late("Install a voice.")
        assertNull(board.mute)
    }

    @Test fun `a yes in the last two seconds is not told as run out`() = test {
        val reply = asks()
        board.asking!!.apply { cut(1); still(false) }
        here.pass(179_000)
        // Said aloud: core hears it before the board does.
        session.answer(session.view.value.question!!, true)
        assertTrue(reply.now())
        board.update(View(Mode.WORKING))
        board.update(View(Mode.DONE, outcome = Outcome(Status.DONE, "Sent it to Priya.")))
        assertNull(board.note)
        assertEquals("Sent it to Priya.", board.result)
        assertEquals(Card.FLOW, board.card)
    }

    @Test fun `a new bubble still has the words of the one before it, and the warning beside them`() = test {
        board.draft.value = "my own words"
        board.resume("Text Priya")
        board.resume("Text Tom")
        // Android connected the service again.
        val next = Board(session, here)
        assertTrue("it may be done a second time", next.resumed)
        for ((words, warned) in listOf("Text Tom" to true, "Text Priya" to true, "my own words" to false)) {
            assertEquals(words, next.draft.value)
            assertEquals(words, warned, next.resumed)
            next.write(); next.submit()
            assertEquals("only this request runs", words, session.view.value.heard)
            session.stop(); next.update(session.view.value)
        }
        assertEquals("", next.draft.value)
        next.resume("Text Mia"); next.resume("Text Mia")
        next.submit()
        assertEquals("the same request is there once", "", next.draft.value)
        assertFalse(next.resumed)
    }

    @Test fun cancelAfterReconnectionRestoresEachEarlierDraft() {
        board.draft.value = "my own words"
        board.resume("Text Priya"); board.resume("Text Tom")
        val next = Board(session, here)
        next.write(); next.putAway()
        assertEquals("Text Priya", next.draft.value)
        next.write(); next.putAway()
        assertEquals("my own words", next.draft.value)
        assertFalse(next.resumed)
        next.resume("Text Tom"); next.draft.value = "Text Tom later"
        val last = Board(session, here)
        last.write(); last.putAway()
        assertEquals("Text Tom later", last.draft.value)
    }

    @Test fun `whoever decides against the request that came back has their own words again`() = test {
        board.draft.value = "my own words"
        board.write(); board.putAway()
        assertEquals("Cancel alone loses nothing", "my own words", board.draft.value)
        board.resume("Text Priya"); board.resume("Text Tom")
        board.putAway()
        assertNull(board.open)
        assertEquals("Text Priya", board.draft.value)
        // What was changed in it is the person's own work.
        board.resume("Text Mia"); board.draft.value = "Text Mia tomorrow"
        board.putAway()
        assertEquals("Text Mia tomorrow", board.draft.value)
        assertTrue("it may be done a second time", board.resumed)
        board.resume("Text Ann")
        board.closeOpen()
        assertEquals("a tap on the bubble only closes the card", "Text Ann", board.draft.value)
    }

    @Test fun `the bubble tells what the locked phone ended, and a later one leaves that to Home`() = test {
        for (yes in listOf(false, true)) {
            val reply = asks()
            board.asking!!.apply { cut(1); still(false) }
            here.pass(500)
            if (yes) { board.asking!!.yes(); assertTrue(reply.now()) }
            here.locked = true
            session.reset(); board.update(session.view.value)
            board.lock()
            assertEquals(if (yes) Note.Unsure("Messages") else Note.Locked(send, ""), board.note)
            here.locked = false
            board.close()
            assertEquals(Status.STOPPED, session.view.value.outcome?.status)
            assertNull(Board(session, here).apply { update(session.view.value) }.card)
        }
    }

    @Test fun `showing the app ends the question with a brief acknowledgement`() = test {
        val reply = asks()
        val q = board.asking!!.apply { cut(1); still(false) }
        here.pass(500)
        q.leave()
        q.yes()
        assertFalse(reply.now())
        board.update(View(Mode.DONE, outcome = Outcome(Status.DECLINED, "Okay, I left it alone.")))
        assertTrue(board.note is Note.Stopped)
        here.pass(3999)
        assertEquals(Card.FLOW, board.card)
        here.pass(1)
        assertNull(board.card)
        // There is none to give: core hears that the person does it, and presses nothing.
        val unknown = asks(send.copy(unknown = setOf(Part.WHO)))
        board.asking!!.apply { cut(1); still(false); here.pass(5000); yes() }
        unknown.waits()
        board.asking!!.leave()
        assertTrue(unknown.now())
    }

    @Test fun `a locked phone says no`() = test {
        for (first in listOf(true, false)) {
            val reply = asks()
            board.asking!!.apply { cut(1); still(false) }
            here.pass(500)
            here.locked = true
            board.asking!!.yes()
            reply.waits()
            // The app ends the request at the same time, before or after the bubble hears of it.
            if (first) board.lock()
            session.stop(); session.dismiss(); board.update(session.view.value)
            if (!first) board.lock()
            assertNotEquals(true, withTimeoutOrNull(100) { reply.await() })
            assertEquals("$first", Note.Locked(send, ""), board.note)
            assertFalse((board.note as Note.Locked).begun)
            here.locked = false
            board.close()
        }
    }

    @Test fun `if the phone locks after a yes, nobody claims to know what happened`() = test {
        for (first in listOf(true, false)) {
            val reply = asks()
            board.asking!!.apply { cut(1); still(false) }
            here.pass(500)
            board.asking!!.yes()
            assertTrue(reply.now())
            here.locked = true
            if (first) board.lock()
            session.stop(); session.dismiss(); board.update(session.view.value)
            if (!first) board.lock()
            assertEquals("$first", Note.Unsure("Messages"), board.note)
            here.locked = false
            board.close()
        }
        board.update(View(Mode.WORKING)); board.lock()
        assertNull(board.note)
    }

    @Test fun typingEndsOnlyFreshListening() = test {
        board.tap()
        until { it.mode == Mode.LISTENING }
        val words = withTimeout(5000) { sound.asked.receive() }
        board.menu(); board.write(); board.putAway()
        words.complete("Open Calculator")
        assertEquals(Mode.IDLE, session.view.value.mode)
        board.update(session.view.value)
        assertNull(board.card)

        val reply = asks()
        session.talk(null)
        session.cancelListening()
        says("stop")
        until { it.outcome?.status == Status.STOPPED }
        reply.cancel()
    }

    @Test fun anAnswerReplacesTheMicrophoneWarning() {
        here.microphone = false
        board.update(View(Mode.WORKING))
        board.tap()
        assertEquals(Note.MicOff, board.note)
        board.update(View(Mode.DONE, outcome = Outcome(Status.ANSWER, "It opens at ten.")))
        assertNull(board.note)
        assertEquals(Card.FLOW, board.card)
        assertEquals("It opens at ten.", board.result)
    }

    @Test fun aPhoneThatCannotHearIsNotToldToTurnOnTheMicrophone() {
        here.ears = false
        for (allowed in listOf(true, false)) {
            here.microphone = allowed
            board.tap()
            assertEquals(Note.NoEars, board.note)
            assertEquals(Card.FLOW, board.card)
            board.close()
        }
        board.update(View(Mode.WORKING))
        board.tap()
        board.update(View(Mode.DONE, outcome = Outcome(Status.ANSWER, "It opens at ten.")))
        assertNull(board.note)
    }

    @Test fun offlineDescribesTheLastRequest() {
        val text = File("src/main/res/values/strings_bubble.xml").readText()
        assertTrue("""name="bubble_offline">There was no internet connection.</string>""" in text)
    }

    @Test fun `nothing heard is said once, and not to somebody who cancelled`() {
        board.update(View(Mode.LISTENING)); board.update(View())
        assertEquals(Note.Silent, board.note)
        board.update(View(Mode.LISTENING))
        assertNull(board.note)
        board.cancel(); board.update(View())
        assertNull(board.note)
        here.microphone = false
        board.tap()
        assertEquals(Note.MicOff, board.note)
        board.close()
        assertNull(board.card)
    }

    @Test fun `trouble has a card of its own where there is a way on`() = test {
        fun error(say: String, model: Boolean = true) = Outcome(Status.ERROR, say, usedModel = model)
        assertEquals(Trouble.SPEECH, trouble(error(missing, false), true, true))
        assertEquals(Trouble.OFFLINE, trouble(error("The server did not answer."), true, false))
        assertEquals(Trouble.REPLY, trouble(error("The server did not answer."), true, true))
        assertNull(trouble(error("The model could not answer that."), true, true))
        assertNull(trouble(error("I could not hear you. Try typing instead.", false), true, true))
        assertNull(trouble(Outcome(Status.DONE, "Sent."), true, false))
        // Also without a network: this has nothing to do with it.
        for (online in listOf(true, false)) assertEquals(Trouble.READER, trouble(Outcome(Status.ERROR, "Dein Screenreader spricht noch.", english = PhoneText.READER_SPEAKS.english), online, true))
        // The sentences of core, from core.
        val closed = Closed(MemoryStore()).apply { add(Closed.Shut("Diary", "com.example.diary")) }
        assertEquals(Trouble.PRIVATE, trouble(Outcome(Status.FAIL, closed.cover("Diary", "com.example.diary", "")!!), true, true))
        session.say("compare both hotels and tell me which one is quieter")
        until { it.mode == Mode.DONE }
        assertEquals(session.view.value.outcome.toString(), Trouble.BRAIN, trouble(session.view.value.outcome!!, false, true))
    }

    @Test fun `while the first start practises one request, nothing else that is typed begins`() = test {
        val seen = mutableListOf<String>()
        val watch = scope.launch(Dispatchers.Unconfined) { session.view.collect { seen += it.heard } }
        OneOnly.allowed = "What is 17 times 23?"
        try {
            val others = OneOnly.others.value
            board.write()
            board.say("Text Mia I am late")
            assertNull(board.card)
            assertEquals(Mode.IDLE, session.view.value.mode)
            assertEquals("the page hears of it", others + 1, OneOnly.others.value)
            board.say("what is 17 times 23")
            until { it.mode == Mode.DONE }
            assertEquals(others + 1, OneOnly.others.value)
            assertEquals(listOf("", "what is 17 times 23"), seen.distinct())
        } finally { OneOnly.allowed = null; watch.cancel() }
    }

    @Test fun `only a short result without trouble goes away by itself`() {
        fun brief(status: Status, say: String): Boolean { board.update(View(Mode.WORKING)); board.update(View(Mode.DONE, outcome = Outcome(status, say))); return board.brief }
        assertTrue(brief(Status.DONE, "Sent to Priya."))
        assertTrue(brief(Status.STOPPED, "Stopped."))
        assertFalse(brief(Status.UNPROVEN, "Please look in Clock."))
        assertFalse(brief(Status.FAIL, "I could not find Spotify."))
        assertFalse(brief(Status.ANSWER, "word ".repeat(40)))
        assertTrue(brief(Status.ANSWER, "It is nine."))
        board.hold()
        assertFalse(board.brief)
        board.fade()
        assertNull(board.card)
    }

    @Test fun `after everything was deleted no words are left in the bubble`() = test {
        board.draft.value = "Call Mia"
        board.resume("Text Priya")
        board.forget()
        assertEquals("", board.draft.value)
        assertFalse(board.resumed)
        assertNull(board.open)
        board.resume("Open Maps")
        board.submit()
        assertEquals("what was typed before it doesn’t come back either", "", board.draft.value)
    }

    @Test fun `a field that closes late does not put the sent words back`() = test {
        board.write()
        board.typed("What time is it")
        assertEquals("What time is it", board.draft.value)
        board.submit()
        assertEquals("", board.draft.value)
        board.typed("What time is it")
        assertEquals("the next request starts empty", "", board.draft.value)
        board.putAway()
        board.write()
        board.typed("Open Maps")
        assertEquals("Open Maps", board.draft.value)
    }

    @Test fun `there is one place in the app that answers a question`() {
        val lines = File("src/main/kotlin").walk().filter { it.extension == "kt" }.flatMap { file -> file.readLines().map { file.name to it } }.toList()
        assertTrue(lines.size > 1000)
        assertEquals(listOf("Board.kt"), lines.filter { "session.answer" in it.second }.map { it.first })
        assertEquals(listOf("Board.kt"), lines.filter { "session.pages" in it.second }.map { it.first })
        assertEquals(1, lines.count { "Asking(question" in it.second })
    }

    @Test fun `a look at the notifications does not answer a question, another app does`() {
        val chat = "com.example.messages"; val own = "com.onlyterp.terppilot"; val phone = "com.android.systemui"
        assertEquals(Over.ELSEWHERE, over(chat, "com.example.launcher", own, false))
        assertEquals(Over.ASIDE, over(chat, phone, own, true))
        assertEquals(Over.APP, over(chat, chat, own, false))
        // Home shows that a question waits, and leads back to it. The card and its frame would only cover that.
        assertEquals(Over.ASIDE, over(chat, own, own, false))
        assertEquals(Over.APP, over(own, own, own, false))
        // "Clear all" asks about the notifications themselves, and has to be seen over them.
        assertEquals(Over.APP, over(phone, phone, own, true))
        // Without a known app nobody can say that it was left.
        assertEquals(Over.APP, over("", "com.example.launcher", own, false))
    }

    @Test fun `questions of Android are left alone, its pages are not`() {
        assertTrue(systemAsks("com.google.android.permissioncontroller", true, false))
        fun pane(id: Int, box: Box) = Pane(id, 1, 0, box)
        val page = pane(7, Box(0, 0, 1080, 2400)); val dialog = pane(8, Box(28, 1017, 1052, 1383))
        assertTrue("closed by hand", dialogGone(dialog, page, listOf(page)))
        assertFalse("still there", dialogGone(dialog, dialog, listOf(dialog)))
        assertFalse("something smaller over it", dialogGone(dialog, pane(9, Box(100, 1100, 500, 1200)), listOf(dialog)))
        assertFalse("still there behind it", dialogGone(dialog, page, listOf(page, dialog)))
        assertFalse("the page was built anew", dialogGone(page, pane(9, page.box), listOf(pane(9, page.box))))
        assertFalse("the phone was turned", dialogGone(page, pane(9, Box(0, 0, 2400, 1080)), listOf(pane(9, Box(0, 0, 2400, 1080)))))
        assertFalse("a dialog came over the page", dialogGone(page, dialog, listOf(dialog)))
        assertTrue(systemAsks("com.android.packageinstaller", false, true))
        assertTrue(systemAsks("com.android.systemui", false, false))
        assertTrue(systemAsks("com.android.settings", true, false))
        assertFalse(systemAsks("com.android.settings", false, true))
        assertFalse(systemAsks("com.android.systemui", false, true))
        assertFalse(systemAsks("com.example.messages", true, false))
    }

    @Test fun spokenClarificationCanOverrideTypingButNotLocks() = test {
        here.types = true
        session.say("press that")
        until { it.mode == Mode.DONE }
        assertEquals(Status.ASK, board.view.outcome?.status)
        here.locked = true
        board.speakReply()
        assertTrue(sound.asked.tryReceive().isFailure)
        here.locked = false
        board.speakReply()
        until { it.mode == Mode.LISTENING }
        says("five minutes")
        until { it.mode == Mode.DONE }
        assertEquals("five minutes", board.view.heard)
    }
}
