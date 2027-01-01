package terp.core

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.View.Mode

class SessionVoiceDeclineTest {
    private val phone = FakePhone(listOf(
        Row(1, Kind.BUTTON, "Send"), Row(2, Kind.TEXT, "To: Mia"), Row(3, Kind.FIELD, "Message", "Hello")
    ))
    private val opened = CompletableDeferred<Unit>()
    private val words = CompletableDeferred<String>()
    private val reply = CompletableDeferred<Boolean>()
    private lateinit var request: Pilot
    private val ears = object : Ears {
        override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit): String {
            opened.complete(Unit)
            return words.await()
        }
        override fun finish() {}
    }

    private fun session(test: suspend Session.() -> Unit) = runBlocking {
        val store = MemoryStore()
        val settings = Settings(store).apply { all = all.copy(language = "en", speaks = false) }
        withTimeout(6000) {
            val session = Session(this, ears, null, History(store) { 500_000L }, settings) { ask, emit ->
                Pilot(phone, phone, { null }, { null }, { hold ->
                    ask(hold).also { reply.complete(it) }
                }, emit).also { request = it }
            }
            try { session.test() } finally { session.stop() }
        }
    }

    private suspend fun Session.respond(text: String): String {
        say("press send")
        val card = view.first { it.mode == Mode.ASKING }
        assertNotNull(card.asked)
        talk(card.question)
        opened.await()
        words.complete(text)
        return card.question!!
    }

    @Test fun `a spoken no answers the card without echoing a correction`() = session {
        respond("no")
        val done = view.first { it.mode == Mode.DONE }
        assertEquals(Status.DECLINED, done.outcome!!.status)
        assertTrue(reply.isCompleted)
        assertFalse(reply.await())
        assertNull(done.question)
        assertNull(done.asked)
        assertEquals("", done.answer)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `a spoken no with a correction reaches the pilot`() = session {
        val correction = "no, send it to Tom"
        respond(correction)
        val changed = view.first { it.question == null }
        assertEquals(Line(Line.Key.HEARD_WORDS, correction).toString(), changed.answer)
        assertEquals(listOf(correction), request.added)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `a spoken yes cannot approve an unread card`() = session {
        val card = respond("yes")
        val shown = view.first { it.answer.isNotEmpty() || it.question == null }
        assertSame(card, shown.question)
        assertEquals(Line.Key.YES_BY_BUTTON.english, shown.answer)
        assertFalse(reply.isCompleted)
        assertTrue(phone.did.isEmpty())
    }

    // Hold the same lock as playback so neither tap races the microphone opening.
    private fun Session.field(name: String) =
        Session::class.java.getDeclaredField(name).apply { isAccessible = true }.get(this)

    private fun Session.doubleTap(): Job {
        talk()
        talk()
        return field("ended") as Job
    }

    @Test fun `two taps before listening finish as silence and release the job`() = session {
        val listen = (field("audio") as Mutex).withLock { doubleTap() }
        listen.join()
        assertFalse(opened.isCompleted)
        assertEquals(View(), view.value)
        assertNull(field("ended"))
    }

    @Test fun `cancelling a double tap clears the job and allows the next listen`() = session {
        (field("audio") as Mutex).withLock {
            doubleTap()
            cancelListening()
            assertNull(field("ended"))
            assertFalse(opened.isCompleted)
            talk()
        }
        opened.await()
        assertEquals(Mode.LISTENING, view.value.mode)
        words.complete("")
        view.first { it.mode == Mode.IDLE }
    }
}
