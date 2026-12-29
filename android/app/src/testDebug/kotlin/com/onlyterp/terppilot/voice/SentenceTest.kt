package com.onlyterp.terppilot.voice

import android.speech.SpeechRecognizer
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.async
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.Down

class SentenceTest {
    private val finish = CompletableDeferred<Unit>()
    private fun sentence() = Sentence({}, {})

    /** What the user gets when the recogniser does this. */
    private fun outcome(local: Boolean = true, events: Sentence.() -> Unit): String = runBlocking {
        val sentence = sentence()
        val turn = async(start = CoroutineStart.UNDISPATCHED) {
            try { "heard: " + sentence.await(finish) {} } catch (error: Down) { assertNotNull(error.line); error.message!! }
        }
        sentence.events()
        withTimeout(3000) { turn.await() }
    }

    @Test fun `the sound comes once, when it hears`() {
        for (first in listOf<Sentence.() -> Unit>({ ready() }, { begun() }, { loud(3f) }, { partial("open") })) {
            var times = 0
            val sentence = Sentence({}, {}) { times++ }
            assertEquals("not before", 0, times)
            sentence.first()
            assertEquals(1, times)
            sentence.ready(); sentence.begun(); sentence.partial("open Maps"); sentence.loud(5f)
            assertEquals(1, times)
        }
    }

    @Test fun `silence is quiet but words that vanish are explained`() {
        for (code in listOf(SpeechRecognizer.ERROR_NO_MATCH, SpeechRecognizer.ERROR_SPEECH_TIMEOUT)) {
            assertEquals("heard: ", outcome { ready(); error(code, true) })
            assertEquals("I did not understand that. Please say it again.",
                outcome { ready(); partial("open"); error(code, true) })
        }
        assertEquals("I did not understand that. Please say it again.", outcome { partial("open"); heard("") })
        assertEquals("heard: open Maps", outcome { partial("open"); heard("open Maps") })
    }

    @Test fun `a recogniser that breaks does not claim that the phone has none`() {
        for (code in listOf(SpeechRecognizer.ERROR_SERVER_DISCONNECTED, SpeechRecognizer.ERROR_CLIENT,
                SpeechRecognizer.ERROR_SERVER, SpeechRecognizer.ERROR_AUDIO, SpeechRecognizer.ERROR_RECOGNIZER_BUSY,
                SpeechRecognizer.ERROR_TOO_MANY_REQUESTS))
            assertNotEquals(missing, outcome { ready(); error(code, true) })
        assertEquals(missing, outcome { error(SpeechRecognizer.ERROR_NETWORK, true) })
        assertTrue(outcome(false) { error(SpeechRecognizer.ERROR_NETWORK, false) }.contains("connection"))
        assertEquals(missing, outcome { error(99, true) })
    }

    @Test fun `a recogniser that never starts is given up`() = runBlocking {
        val error = try { sentence().await(finish, start = 50) {}; null } catch (error: Down) { error.message }
        assertEquals("Speech recognition stopped. Try again or type your request.", error)
        val slow = sentence()
        val turn = async(start = CoroutineStart.UNDISPATCHED) { slow.await(finish, start = 100) {} }
        slow.ready()
        delay(200)
        assertFalse(turn.isCompleted)
        slow.heard("open Maps")
        assertEquals("open Maps", turn.await())
    }

    @Test fun `a second tap before it listens ends it at once`() = runBlocking {
        val sentence = sentence()
        val turn = async(start = CoroutineStart.UNDISPATCHED) { sentence.await(finish) { fail() } }
        finish.complete(Unit)
        assertEquals("", withTimeout(1000) { turn.await() })
    }

    @Test fun `only one that had not listened yet is tried once more`() = runBlocking {
        suspend fun tries(events: Sentence.(Int) -> Unit): Pair<Int, String> {
            var count = 0
            val said = try {
                onceMore({ sentence() }) { it.events(++count); it.await(finish) {} }
            } catch (error: Down) { assertNotNull(error.line); error.message!! }
            return count to said
        }
        assertEquals(2 to "yes", tries { if (it == 1) error(SpeechRecognizer.ERROR_RECOGNIZER_BUSY, true) else heard("yes") })
        assertEquals(2 to "Speech recognition is busy. Try again in a moment.",
            tries { error(SpeechRecognizer.ERROR_RECOGNIZER_BUSY, true) })
        assertEquals(1, tries { ready(); error(SpeechRecognizer.ERROR_SERVER_DISCONNECTED, true) }.first)
        assertEquals(1, tries { error(SpeechRecognizer.ERROR_LANGUAGE_UNAVAILABLE, true) }.first)
    }

    @Test fun `half a request is not over and a whole one is`() {
        for (half in listOf("text Priya that", "Open", "Search for", "send it to", "open Maps and", "add milk, um",
                "remind me", "Text Priya that I …", "Set a timer for...", "call my"))
            assertTrue(half, unfinished(half, "en-AU"))
        for (whole in listOf("play that", "go home", "turn it on", "stop", "Call Priya.", "what is this for", "What is that called?",
                "text Priya that I am late", "scroll down", "yes", ""))
            assertFalse(whole, unfinished(whole, "en"))
        assertTrue(unfinished("Stell den Wecker und", "de-DE"))
        assertFalse(unfinished("Schalte das Licht ein", "de"))
        assertFalse(unfinished("para", "es"))
        assertTrue(unfinished("busca un restaurante para", "es_MX"))
        assertFalse(unfinished("open Maps and", "nl"))
    }

    private fun joined(vararg parts: String, fresh: Boolean = true): Triple<String, List<String>, Int> = runBlocking {
        val shown = mutableListOf<String>()
        var turns = 0
        val said = whole("en", { fresh }, { shown.add(it) }) { partial, more ->
            assertEquals(turns > 0, more)
            parts[turns++].also(partial)
        }
        Triple(said, shown, turns)
    }

    @Test fun `a pause for thought does not cut the request in two`() {
        assertEquals(Triple("text Priya that I am late", listOf("text Priya that", "text Priya that I am late"), 2),
            joined("text Priya that", "I am late"))
        assertEquals("text Priya that" to 2, joined("text Priya that", "").let { it.first to it.third })
        assertEquals("open Maps" to 1, joined("open Maps", "x").let { it.first to it.third })
        assertEquals("open the and the" to 3, joined("open", "the", "and the", "x").let { it.first to it.third })
    }

    @Test fun `stop counts by itself and an answer is never joined`() {
        assertEquals(listOf("text Priya that", "stop"), joined("text Priya that", "stop").second)
        assertEquals("stop", joined("text Priya that", "stop").first)
        assertEquals("yes and" to 1, joined("yes and", "send it", fresh = false).let { it.first to it.third })
    }

    @Test fun `the second part does not wait long for a first word`() = runBlocking {
        val quiet = sentence()
        quiet.ready()
        assertEquals("", withTimeout(1000) { quiet.await(finish, quiet = 50) {} })
        val talks = sentence()
        val turn = async(start = CoroutineStart.UNDISPATCHED) { talks.await(finish, quiet = 50) {} }
        talks.begun()
        delay(150)
        assertFalse(turn.isCompleted)
        talks.heard("I am late")
        assertEquals("I am late", turn.await())
    }
}
