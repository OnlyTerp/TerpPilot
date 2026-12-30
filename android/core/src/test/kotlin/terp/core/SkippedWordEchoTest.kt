package terp.core

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test

class SkippedWordEchoTest {
    @Test fun droppingPleaseFromTheReadDraftCannotApproveIt() = runBlocking {
        val phone = FakePhone(listOf(
            Row(3, Kind.TEXT, "To: Priya", box = Box(40, 100, 880, 180)),
            Row(2, Kind.FIELD, "Message", "Yes please do it", box = Box(40, 900, 880, 1000)),
            Row(1, Kind.BUTTON, "Send", box = Box(900, 900, 1060, 1000))
        ), "Chats", "example.notes")
        val reply = CompletableDeferred<String>()
        val audio = object : ReviewEars, Voice {
            override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit) = "press send"
            override fun reviewAllowed() = true
            override suspend fun localReply(onLevel: (Float) -> Unit): String {
                onLevel(1f)
                return reply.await()
            }
            override suspend fun ask(text: String) = true
            override suspend fun speak(text: String) {}
            override fun hush() {}
            override fun finish() {}
        }
        val store = MemoryStore()
        val settings = Settings(store)
        settings.all = settings.all.copy(speaks = true, welcomed = true, language = "en")
        withTimeout(6000) {
            val session = Session(this, audio, audio, History(store), settings) { ask, emit ->
                Pilot(phone, phone, { null }, { null }, ask, emit)
            }
            try {
                session.talk()
                val card = session.view.first { it.mode == View.Mode.ASKING }.question!!
                assertTrue(card, "yes please do it" in Words.joined(card))
                assertFalse(card, "yes do it" in Words.joined(card))
                session.pages(card, Shown(1))
                session.view.first { it.level == 1f }
                reply.complete("yes do it")
                session.view.first { it.level == 0f }
                session.answer(card, false)
                val result = session.view.first { it.mode == View.Mode.DONE }.outcome!!
                assertEquals(Status.DECLINED, result.status)
                assertTrue(phone.did.isEmpty())
            } finally {
                session.stop()
            }
        }
    }
}
