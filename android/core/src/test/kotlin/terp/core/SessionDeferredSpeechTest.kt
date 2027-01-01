package terp.core

import kotlinx.coroutines.*
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.first
import org.junit.Assert.*
import org.junit.Test
import terp.core.View.Mode

class SessionDeferredSpeechTest {
    private class Call(scope: CoroutineScope) : Ears, Voice {
        val phone = FakePhone(listOf(
            Row(1, Kind.BUTTON, "Search"), Row(2, Kind.TEXT, "Waiting"),
            Row(3, Kind.BUTTON, "Send"), Row(4, Kind.TEXT, "To: Mia"), Row(5, Kind.TEXT, "Attached: List.pdf"),
        )).apply {
            onPress = { replace(Row(2, Kind.TEXT, "Result ready")) }
            onServe = { "Private apps" }
        }
        val prompts = Channel<String>(Channel.UNLIMITED)
        val replies = Channel<String>(Channel.UNLIMITED)
        private val brain = object : Brain {
            override val name = "Scripted"
            override val room = 9000
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
                prompts.send(text)
                return replies.receive().also(onText)
            }
            override fun fresh() {}
        }
        private val store = MemoryStore()
        private val settings = Settings(store).apply {
            all = all.copy(speaks = true, talkback = Settings.Talkback.FULL, language = "en")
        }
        val session = Session(scope, this, this, History(store), settings) { ask, emit ->
            Pilot(phone, phone, { brain }, { brain }, ask, emit)
        }
        val listening = CompletableDeferred<Job>()
        private val words = CompletableDeferred<String>()
        val spoken = Channel<String>(Channel.UNLIMITED)
        override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit): String {
            listening.complete(currentCoroutineContext().job)
            return words.await()
        }
        override fun finish() { words.complete("") }
        override suspend fun speak(text: String) = spoken.send(text)
        override suspend fun speakHere(text: String) = spoken.send("offline: $text")
        override suspend fun ask(text: String): Boolean {
            spoken.send("question: $text")
            return true
        }
        override fun hush() {}

        suspend fun heard(text: String) {
            words.complete(text)
            listening.await().join()
        }

        suspend fun done() = session.view.first { it.mode == Mode.DONE }.outcome!!

        suspend fun search() {
            replies.send("""{"do":"click","id":1}{"do":"look"}""")
            prompts.receive()
            assertEquals("Pressed Search", session.view.value.steps.single().what)
        }
    }

    private fun duringListening(goal: String, test: suspend Call.() -> Unit) = runBlocking {
        val spoken = withTimeout(6000) {
            val call = Call(this)
            call.session.say(goal)
            call.prompts.receive()
            call.session.talk()
            call.listening.await()
            call.test()
            call.spoken
        }
        // All session jobs, including any unexpected playback, have finished.
        assertTrue(spoken.tryReceive().isFailure)
    }

    @Test fun `a final result waits for silence and is spoken once`() = duringListening("Find the result") {
        search()
        replies.send("""{"do":"done","expect":[{"shows":"Result ready"}],"say":"Found it."}""")
        val result = done()
        assertEquals(Status.DONE, result.status)
        assertEquals("Found it.", result.say)
        assertTrue(listening.await().isActive)
        assertTrue(spoken.tryReceive().isFailure)
        heard("")
        assertEquals(result.aloud, spoken.receive())
    }

    @Test fun `a new command or stop discards the waiting answer`() {
        for (stop in listOf(false, true)) duringListening("Book five seats") {
            replies.send("""{"do":"answer","say":"Five."}""")
            assertEquals(Status.ANSWER, done().status)
            assertTrue(listening.await().isActive)
            if (stop) {
                session.stop()
                heard("")
                assertEquals(Status.STOPPED, done().status)
            } else {
                heard("Book seven seats")
                assertTrue("Book seven seats" in prompts.receive())
                replies.send("""{"do":"answer","say":"Seven."}""")
                assertEquals("Seven.", done().say)
                assertEquals("Seven.", spoken.receive())
            }
        }
    }

    @Test fun `step narration is dropped even when listening ends before the result`() = duringListening("Find the result") {
        search()
        heard("")
        replies.send("""{"do":"fail","say":"Could not finish."}""")
        assertEquals(Status.FAIL, done().status)
        assertEquals("Could not finish.", spoken.receive())
    }

    @Test fun `a private answer without offline permission stays silent`() = duringListening("Which apps are private?") {
        replies.send("""{"do":"private","list":true}{"do":"look"}""")
        val result = done()
        assertEquals(Status.ANSWER, result.status)
        assertTrue(result.localOnly)
        assertFalse(result.speakHere)
        heard("")
    }

    @Test fun `a new approval is read as soon as the microphone releases the audio lock`() = duringListening("Send a greeting") {
        replies.send("""{"do":"click","id":3}{"do":"fail","say":"Stopped."}""")
        val question = session.view.first { it.mode == Mode.ASKING }.question!!
        assertTrue(spoken.tryReceive().isFailure)
        heard("yes")
        assertEquals("question: $question", spoken.receive())
        assertSame(question, session.view.value.question)
        assertTrue(phone.did.isEmpty())
        session.stop()
    }
}
