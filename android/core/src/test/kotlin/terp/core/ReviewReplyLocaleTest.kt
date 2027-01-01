package terp.core

import kotlinx.coroutines.*
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.first
import org.junit.Assert.*
import org.junit.Test
import terp.core.Event.Hold.Action

class ReviewReplyLocaleTest {
    @Test fun `each language accepts its own whole reply and a refusal in any language`() {
        val replies = mapOf(
            "en" to "yes", "de" to "ja", "fr" to "oui", "es" to "sí", "pt" to "sim", "it" to "sì",
            "nl" to "doe maar", "pl" to "potwierdzam", "sv" to "japp", "da" to "ja tak", "nb" to "ja takk",
            "tr" to "evet", "ru" to "да", "uk" to "так", "ja" to "はい", "ko" to "승인합니다",
            "zh" to "确认", "ar" to "نعم", "hi" to "हाँ", "id" to "iya", "vi" to "đồng ý",
        )
        for ((tag, word) in replies) {
            assertEquals(tag, true, Trust.answer(word))
            assertEquals(tag, true, Trust.answer(word, tag))
            assertNull(tag, Trust.answer("$word?", tag))
            assertEquals(tag, false, Trust.answer("no", tag))
            for (other in replies.values) {
                if (other != word) assertNull("$tag accepted $other", Trust.answer(other, tag))
            }
        }
    }

    @Test fun `regional tags and aliases still restrict the reply language`() {
        assertNull(Trust.answer("oui", "nl-NL"))
        assertNull(Trust.answer("yes", "ja_JP"))
        for (tag in listOf("nb-NO", "nn_NO", "no")) {
            assertEquals(tag, true, Trust.answer("ja takk", tag))
            assertNull(tag, Trust.answer("ja tak", tag))
        }
        for (tag in listOf("id-ID", "in_ID")) {
            assertEquals(tag, true, Trust.answer("iya", tag))
            assertNull(tag, Trust.answer("yes", tag))
        }
    }

    @Test fun `choosing a language cannot authorize ambiguous or unrelated replies`() {
        assertNull(Trust.answer("tak", "pl"))
        assertNull(Trust.answer("네", "ko"))
        assertNull(Trust.answer("ya", "id"))
        assertNull(Trust.confirmation("send it", "nl", Event.Hold("Pay?", action = Action.PAY)))
    }

    @Test fun `blank and unsupported tags keep the multilingual replies`() {
        assertEquals(true, Trust.answer("oui"))
        for (tag in listOf(" ", "fi-FI")) {
            assertEquals(true, Trust.answer("kyllä", tag))
            assertEquals(true, Trust.answer("doe maar", tag))
        }
        assertNull(Trust.answer("kyllä", "nl"))
    }

    private class Speech : Ears, Voice {
        val readings = Channel<Job>(Channel.UNLIMITED)
        val listening = Channel<Pair<Job, CompletableDeferred<String>>>(Channel.UNLIMITED)

        override suspend fun ask(text: String): Boolean {
            readings.send(currentCoroutineContext().job)
            return true
        }

        override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit): String {
            val words = CompletableDeferred<String>()
            listening.send(currentCoroutineContext().job to words)
            return words.await()
        }

        override suspend fun speak(text: String) {}
        override fun hush() {}
        override fun finish() {}
    }

    @Test fun `switching to Dutch keeps foreign replies out of both approval and follow-on commands`() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Pay"), Row(2, Kind.TEXT, "Total USD 12")))
        val store = MemoryStore()
        val settings = Settings(store)
        val speech = Speech()
        withTimeout(6000) {
            val session = Session(this, speech, speech, History(store), settings) { ask, emit ->
                Pilot(phone, phone, { null }, { null }, ask, emit)
            }
            suspend fun review(tag: String): String {
                settings.all = settings.all.copy(language = tag, speaks = true)
                session.say("press Pay")
                val view = session.view.first { it.mode == View.Mode.ASKING }
                assertEquals(Action.PAY, view.action)
                speech.readings.receive().join()
                return view.question!!
            }
            suspend fun reply(card: String, word: String) {
                session.talk(card)
                val (job, words) = speech.listening.receive()
                words.complete(word)
                job.join()
            }
            try {
                session.answer(review("en"), false)
                assertEquals(Status.DECLINED, session.view.first { it.mode == View.Mode.DONE }.outcome!!.status)
                val card = review("nl-NL")
                session.say("oui")
                assertSame(card, session.view.value.question)
                assertEquals(Line.Key.NEED_YES_NO.english, session.view.value.answer)
                assertTrue(phone.did.isEmpty())
                reply(card, "yes")
                assertSame(card, session.view.value.question)
                assertTrue(phone.did.isEmpty())
                reply(card, "doe maar")
                assertEquals(Status.DONE, session.view.first { it.mode == View.Mode.DONE }.outcome!!.status)
                assertEquals(listOf("press Pay"), phone.did)
            } finally {
                session.stop()
            }
        }
    }
}
