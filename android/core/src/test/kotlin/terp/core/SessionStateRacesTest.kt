package terp.core

import java.util.concurrent.CopyOnWriteArrayList
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.View.Mode

class SessionStateRacesTest {
    private class PretendAudio(private val failFirstSpeak: Boolean = false) : Ears, Voice {
        override val automaticQuestions = false
        val listening = Channel<CompletableDeferred<String>>(Channel.UNLIMITED)
        val spoken = Channel<String>(Channel.UNLIMITED)
        var speakAttempts = 0

        override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit): String =
            CompletableDeferred<String>().also { listening.send(it) }.await()

        override fun finish() {}

        override suspend fun speak(text: String) {
            speakAttempts++
            if (failFirstSpeak && speakAttempts == 1) throw Down("Voice failed.")
            spoken.send(text)
        }

        override fun hush() {}
    }

    private class ScriptedBrain(vararg val handlers: suspend (String, (String) -> Unit) -> String) : Brain {
        override val name = "Scripted"
        override val room = 9000
        val prompts = CopyOnWriteArrayList<String>()

        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            val index = prompts.size
            prompts += text
            return handlers.getOrElse(index) { { _, out -> """{"do":"fail","say":"No reply left."}""".also(out) } }(text, onText)
        }
    }

    private fun reply(text: String): suspend (String, (String) -> Unit) -> String = { _, out -> text.also(out) }

    private suspend fun Session.done() = view.first { it.mode == Mode.DONE }.outcome!!

    @Test fun dismissAfterShowNumbersInvalidatesHiddenChoicesWithoutBreakingUndo() = runBlocking {
        val phone = FakePhone(
            listOf(
                Row(1, Kind.BUTTON, "Next", box = Box(10, 100, 300, 200)),
                Row(2, Kind.BUTTON, "Details", box = Box(10, 220, 300, 320)),
            )
        ).apply {
            onServe = { if (it.act == "phone") "Media volume is 60%." else "Undone." }
        }
        val store = MemoryStore()
        val settings = Settings(store).apply { all = all.copy(speaks = false, language = "en") }
        withTimeout(6_000) {
            val session = Session(this, null, null, History(store) { 500_000L }, settings, { 500_000L }) { ask, emit ->
                Pilot(phone, phone, { null }, { null }, ask, emit, { 500_000L })
            }
            try {
                session.say("volume up")
                assertTrue(session.done().undo)

                session.say("show numbers")
                assertEquals(Status.ASK, session.done().status)
                assertEquals(2, session.view.value.numbers.size)

                session.dismiss()
                assertEquals(View(), session.view.value)
                assertTrue(session.view.value.numbers.isEmpty())

                // Hidden choices must not click button #2 after dismiss().
                session.say("two")
                assertEquals(Status.FAIL, session.done().status)
                assertTrue(phone.did.isEmpty())

                // Undo history must survive dismiss() because only choice was cleared.
                session.say("undo")
                assertEquals(Status.DONE, session.done().status)
                assertEquals("undo", phone.served.last().act)
            } finally {
                session.stop()
            }
        }
    }

    @Test fun blankUtterancePreservesVisibleNumbers() = runBlocking {
        val phone = FakePhone(
            listOf(
                Row(1, Kind.BUTTON, "Next", box = Box(10, 100, 300, 200)),
                Row(2, Kind.BUTTON, "Details", box = Box(10, 220, 300, 320)),
            )
        )
        val audio = PretendAudio()
        val store = MemoryStore()
        val settings = Settings(store).apply { all = all.copy(speaks = false, language = "en") }
        withTimeout(6_000) {
            val session = Session(this, audio, audio, History(store) { 500_000L }, settings, { 500_000L }) { ask, emit ->
                Pilot(phone, phone, { null }, { null }, ask, emit, { 500_000L })
            }
            try {
                session.say("show numbers")
                assertEquals(Status.ASK, session.done().status)
                val shownBoxes = session.view.value.numbers
                assertEquals(2, shownBoxes.size)

                session.talk(null)
                session.view.first { it.mode == Mode.LISTENING }
                assertEquals(shownBoxes, session.view.value.numbers)

                // Blank utterance returns to IDLE while keeping the numbered boxes visible.
                audio.listening.receive().complete("   ")
                session.view.first { it.mode == Mode.IDLE }
                assertEquals(shownBoxes, session.view.value.numbers)

                // Selecting a number still clicks the visible control.
                session.say("two")
                assertEquals(Status.DONE, session.done().status)
                assertEquals(listOf("press Details"), phone.did)
            } finally {
                session.stop()
            }
        }
    }

    @Test fun correctionDuringRestartLockWindowReachesNewRun() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.FIELD, "Seats"), Row(2, Kind.TEXT, "Booking")))
        val oldStarted = CompletableDeferred<Unit>()
        val releaseOld = CompletableDeferred<Unit>()
        val brain = ScriptedBrain(
            { _, _ ->
                oldStarted.complete(Unit)
                try {
                    awaitCancellation()
                } finally {
                    withContext(NonCancellable) { releaseOld.await() }
                }
            },
            reply("""{"do":"answer","say":"Booked seven."}"""),
        )
        val store = MemoryStore()
        val history = History(store) { 500_000L }
        val settings = Settings(store).apply { all = all.copy(speaks = false, language = "en") }
        withTimeout(6_000) {
            val session = Session(this, null, null, history, settings, { 500_000L }) { ask, emit ->
                Pilot(phone, phone, { brain }, { brain }, ask, emit, { 500_000L })
            }
            try {
                session.say("Old request")
                oldStarted.await()

                // Stop the old run while it is still unwinding inside turns.withLock.
                session.stop()
                // Immediately start the new run (suspended waiting on turns.withLock) and add a correction.
                session.say("Book five seats")
                session.say("make it seven")
                assertEquals("I heard “make it seven”.", session.view.value.answer)

                // Release the old run so the new run acquires turns and flushes queued words.
                releaseOld.complete(Unit)
                val outcome = session.done()
                assertEquals(Status.ANSWER, outcome.status)
                assertEquals("Booked seven.", outcome.say)
                assertEquals(2, brain.prompts.size)
                assertTrue("Expected queued correction in new run prompt", "\"make it seven\"" in brain.prompts[1])
                assertEquals("Book five seats. make it seven", history.all.last().said)
            } finally {
                releaseOld.complete(Unit)
                session.stop()
            }
        }
    }

    @Test fun identicalToldFindingAndFinalAnswerSpokenOnceAndRememberedInFollowUp() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Sydney to Cairns: 27 hours")))
        val nowMs = 500_000L

        // Part A: standalone run with no subsequent hush() proves identical Event.Told + Status.ANSWER speaks once.
        val dedupAudio = PretendAudio()
        val dedupBrain = ScriptedBrain(
            reply("""{"do":"tell","say":"27 hours."}""" + "\n" + """{"do":"answer","say":"27 hours."}"""),
        )
        val dedupStore = MemoryStore()
        val dedupSettings = Settings(dedupStore).apply {
            all = all.copy(speaks = true, talkback = Settings.Talkback.MINIMAL, language = "en")
        }
        withTimeout(6_000) {
            val session = Session(this, null, dedupAudio, History(dedupStore) { nowMs }, dedupSettings, { nowMs }, passed = { nowMs }) { ask, emit ->
                Pilot(phone, phone, { dedupBrain }, { dedupBrain }, ask, emit, { nowMs })
            }
            session.say("How long is the drive from Sydney to Cairns?")
            val first = session.done()
            assertEquals(Status.ANSWER, first.status)
            assertEquals("27 hours.", first.say)
            assertEquals("27 hours.", dedupAudio.spoken.receive())
        }
        assertTrue(dedupAudio.spoken.tryReceive().isFailure)
        assertEquals(1, dedupAudio.speakAttempts)

        // Part B: follow-up turns receive non-secret findings in Recent talk without duplicating identical answers.
        val audio = PretendAudio()
        val brain = ScriptedBrain(
            reply("""{"do":"tell","say":"27 hours."}""" + "\n" + """{"do":"answer","say":"27 hours."}"""),
            reply("""{"do":"answer","say":"Still 27 hours."}"""),
            reply("""{"do":"tell","say":"Sydney to Cairns is 27 hours."}""" + "\n" + """{"do":"answer","say":"All checked."}"""),
            reply("""{"do":"answer","say":"Confirmed 27 hours."}"""),
        )
        val store = MemoryStore()
        val settings = Settings(store).apply {
            all = all.copy(speaks = true, talkback = Settings.Talkback.MINIMAL, language = "en")
        }
        withTimeout(6_000) {
            val session = Session(this, null, audio, History(store) { nowMs }, settings, { nowMs }, passed = { nowMs }) { ask, emit ->
                Pilot(phone, phone, { brain }, { brain }, ask, emit, { nowMs })
            }
            session.say("How long is the drive from Sydney to Cairns?")
            assertEquals(Status.ANSWER, session.done().status)
            assertEquals("27 hours.", audio.spoken.receive())

            session.say("How long was that?")
            assertEquals(Status.ANSWER, session.done().status)
            assertEquals("Still 27 hours.", audio.spoken.receive())
            assertTrue("assistant: 27 hours." in brain.prompts[1])
            assertFalse("27 hours. 27 hours." in brain.prompts[1])

            session.say("Check the drive time and confirm")
            assertEquals(Status.ANSWER, session.done().status)
            assertEquals("Sydney to Cairns is 27 hours.", audio.spoken.receive())
            assertEquals("All checked.", audio.spoken.receive())

            session.say("What drive time did you find?")
            assertEquals(Status.ANSWER, session.done().status)
            assertEquals("Confirmed 27 hours.", audio.spoken.receive())
            assertTrue("Sydney to Cairns is 27 hours." in brain.prompts[3])
        }
        assertTrue(audio.spoken.tryReceive().isFailure)
    }

    @Test fun failedToldSpeechStillAllowsFinalAnswerPlayback() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Sydney to Cairns: 27 hours")))
        val audio = PretendAudio(failFirstSpeak = true)
        val brain = ScriptedBrain(
            reply("""{"do":"tell","say":"27 hours."}""" + "\n" + """{"do":"answer","say":"27 hours."}"""),
        )
        val store = MemoryStore()
        val settings = Settings(store).apply {
            all = all.copy(speaks = true, talkback = Settings.Talkback.MINIMAL, language = "en")
        }
        val nowMs = 500_000L
        withTimeout(6_000) {
            val session = Session(this, null, audio, History(store) { nowMs }, settings, { nowMs }, passed = { nowMs }) { ask, emit ->
                Pilot(phone, phone, { brain }, { brain }, ask, emit, { nowMs })
            }
            session.say("How long is the drive?")
            val outcome = session.done()
            assertEquals(Status.ANSWER, outcome.status)
            assertEquals("27 hours.", audio.spoken.receive())
        }
        assertTrue(audio.spoken.tryReceive().isFailure)
        assertEquals(2, audio.speakAttempts)
    }
}
