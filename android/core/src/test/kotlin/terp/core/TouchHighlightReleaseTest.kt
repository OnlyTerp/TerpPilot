package terp.core

import java.util.concurrent.CopyOnWriteArrayList
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class TouchHighlightReleaseTest {
    private class Planner(vararg val replies: String, override val room: Int = 9000) : Brain {
        override val name = "Prepared"
        override val sees = true
        val asked = mutableListOf<String>()
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return replies[minOf(asked.size, replies.size) - 1].also(onText)
        }
        override fun fresh() {}
    }

    private class Silent : Ears, Voice {
        override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit): String = awaitCancellation()
        override fun finish() {}
        override suspend fun speak(text: String) {}
        override suspend fun ask(text: String) = true
        override fun hush() {}
    }

    @Test fun pauseDuringHighlightReadReleasesTouchBeforeWaiting() = runBlocking {
        val tom = Row(1, Kind.ROW, "Tom Becker", box = Box(0, 200, 1080, 320))
        val phone = FakePhone(listOf(tom))
        val events = CopyOnWriteArrayList<Event>()
        val waiting = CompletableDeferred<Unit>()
        var highlighted = false
        var paused = false
        var touchWhenWaiting: Event.Touch? = Event.Touch(Box(0, 0, 1, 1))
        val sound = Silent()
        val store = MemoryStore()
        val history = History(store) { 500_000L }
        val settings = Settings(store).apply { all = all.copy(speaks = false, language = "en") }
        val brain = Planner("""{"do":"click","id":1}{"do":"fail","say":"Stopped."}""")
        lateinit var driver: Pilot
        lateinit var session: Session
        session = Session(this, sound, sound, history, settings, { 500_000L }) { ask, emit ->
            Pilot(phone, phone, { brain }, { brain }, ask, { event ->
                events += event
                emit(event)
                if (event is Event.Touch && !event.amber) highlighted = true
                if (event is Event.Said && Line.Key.WAITING_GO_ON.english in event.sentence) {
                    touchWhenWaiting = session.view.value.touch
                    waiting.complete(Unit)
                }
            }).also {
                it.pauseMs = 5000
                driver = it
            }
        }
        phone.onRead = {
            if (highlighted && !paused) {
                paused = true
                assertTrue(driver.hear("wait"))
            }
        }
        try {
            withTimeout(5000) {
                session.say("Choose Tom")
                waiting.await()
            }
            assertNull(touchWhenWaiting)
            assertNull(session.view.value.touch)
            val releasedAt = events.indexOf(Event.Released)
            val saidAt = events.indexOfFirst { it is Event.Said && Line.Key.WAITING_GO_ON.english in it.sentence }
            assertTrue(releasedAt in 0 until saidAt)
            assertTrue(phone.did.isEmpty())
        } finally {
            session.stop()
        }
    }

    @Test fun correctionDuringHighlightReadReleasesTouchBeforeReplan() = runBlocking {
        val tom = Row(1, Kind.ROW, "Tom Becker", box = Box(0, 200, 1080, 320))
        val mia = Row(2, Kind.ROW, "Mia Wood", box = Box(0, 340, 1080, 460))
        val phone = FakePhone(listOf(tom, mia))
        val events = CopyOnWriteArrayList<Event>()
        var highlighted = false
        var corrected = false
        lateinit var driver: Pilot
        phone.onRead = {
            if (highlighted && !corrected) {
                corrected = true
                assertTrue(driver.hear("no, Mia"))
            }
        }
        val planner = Planner(
            """{"do":"click","id":1}{"do":"fail","say":"Stopped."}""",
            """{"do":"click","id":2}{"do":"fail","say":"Stopped."}"""
        )
        driver = Pilot(phone, phone, { planner }, { null }, { true }, { event ->
            events += event
            if (event is Event.Touch && !event.amber) highlighted = true
        })

        driver.run("Choose Tom")
        assertTrue(corrected)
        assertEquals(listOf("press Mia Wood"), phone.did)
        val touchAt = events.indexOfFirst { it is Event.Touch && !it.amber }
        val releasedAt = events.indexOf(Event.Released)
        val nextThinkingAt = events.withIndex().first { it.index > touchAt && it.value == Event.Thinking }.index
        assertTrue(touchAt in 0 until releasedAt)
        assertTrue(releasedAt < nextThinkingAt)
        assertEquals(1, events.count { it == Event.Released })
    }

    @Test fun blockedChangeAfterApprovalReleasesTouch() = runBlocking {
        val send = Row(1, Kind.BUTTON, "Send", box = Box(0, 1150, 1080, 1400))
        val to = Row(2, Kind.TEXT, "To: Mia", box = Box(0, 100, 1080, 200))
        val body = Row(3, Kind.FIELD, "Message", "Hello", box = Box(0, 300, 1080, 500))
        val phone = FakePhone(listOf(send, to, body))
        val events = CopyOnWriteArrayList<Event>()
        var mutated = false
        val planner = Planner("""{"do":"click","id":1}{"do":"done","expect":[{"shows":"Sent"}],"say":"Sent."}""")
        val result = Pilot(phone, phone, { planner }, { null }, { true }, { event ->
            events += event
            if (event is Event.Touch && !event.amber && !mutated) {
                mutated = true
                phone.replace(to.copy(label = "To: Priya"))
            }
        }).run("Send the message")

        assertTrue(mutated)
        assertEquals(Status.FAIL, result.status)
        assertTrue(phone.did.isEmpty())
        val touchAt = events.indexOfLast { it is Event.Touch && !it.amber }
        assertTrue(touchAt >= 0)
        assertTrue(events.drop(touchAt + 1).contains(Event.Released))
        assertEquals(2, events.count { it == Event.Released })
    }

    @Test fun normalPressStillEmitsDidWithoutExtraReleased() = runBlocking {
        val send = Row(1, Kind.BUTTON, "Send", box = Box(0, 1150, 1080, 1400))
        val to = Row(2, Kind.TEXT, "To: Mia", box = Box(0, 100, 1080, 200))
        val body = Row(3, Kind.FIELD, "Message", "Hello", box = Box(0, 300, 1080, 500))
        val phone = FakePhone(listOf(send, to, body)).apply {
            onPress = { rows += Row(4, Kind.TEXT, "Sent") }
        }
        val events = CopyOnWriteArrayList<Event>()
        val planner = Planner("""{"do":"click","id":1}{"do":"done","expect":[{"shows":"Sent"}],"say":"Sent."}""")
        val result = Pilot(phone, phone, { planner }, { null }, { true }, { events += it }).run("Send the message")

        assertEquals(Status.DONE, result.status)
        assertEquals(listOf("press Send"), phone.did)
        assertEquals(1, events.count { it == Event.Released })
        assertEquals(1, events.count { it is Event.Did && it.ok })
        val touchAt = events.indexOfLast { it is Event.Touch && !it.amber }
        assertTrue(touchAt >= 0)
        assertTrue(events.drop(touchAt + 1).none { it == Event.Released })
        assertTrue(events.drop(touchAt + 1).any { it is Event.Did && it.ok })
    }
}
