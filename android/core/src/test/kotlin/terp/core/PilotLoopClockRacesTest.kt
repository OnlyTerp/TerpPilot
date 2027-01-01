package terp.core

import java.util.concurrent.CopyOnWriteArrayList
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test

class PilotLoopClockRacesTest {
    private class ScriptedBrain(
        vararg val turns: suspend ((String) -> Unit) -> Unit,
        val fallback: suspend ((String) -> Unit) -> Unit = { out -> out("""{"do":"fail","say":"No reply left."}""") },
    ) : Brain {
        override val name = "Scripted"
        override val room = 9000
        val asked = CopyOnWriteArrayList<String>()

        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            turns.getOrElse(asked.lastIndex) { fallback }(onText)
            return ""
        }
    }

    private fun says(text: String): suspend ((String) -> Unit) -> Unit = { it(text) }

    @Test fun settledAndUndoVerifySucceedImmediatelyOnTickingClock() = runBlocking {
        // Part 1: selectItem settled() succeeds immediately on a page with a ticking clock.
        var listSec = 10
        fun listClock() = "%02d:%02d".format(listSec / 60, listSec % 60)
        val item1 = Row(1, Kind.ROW, "Item 1", selected = false, box = Box(0, 100, 1000, 200))
        val item2 = Row(2, Kind.ROW, "Item 2", selected = false, box = Box(0, 210, 1000, 310))
        val listTimer = Row(9, Kind.TEXT, listClock(), box = Box(0, 400, 400, 480))
        val listPhone = FakePhone(listOf(item1, item2, listTimer), "ClockList", "example.clocklist").apply {
            onRead = {
                listSec++
                replace(listTimer.copy(label = listClock()))
            }
            onPress = { row ->
                replace(row.copy(selected = true))
            }
        }
        val listPilot = Pilot(listPhone, listPhone, { null }, { null }, { false })
        val selectOutcome = withTimeout(5000) { listPilot.run("Select item 2") }
        assertEquals(Status.DONE, selectOutcome.status)
        assertEquals(listOf("press Item 2"), listPhone.did)
        assertEquals(true, listPhone.row(2)?.selected)
        assertTrue("Expected immediate settle without 12-poll stall, got ${listPhone.reads} reads", listPhone.reads < 10)

        // Part 2: undo verifyRestore() succeeds immediately on a page with a ticking clock.
        var undoSec = 20
        fun undoClock() = "%02d:%02d".format(undoSec / 60, undoSec % 60)
        val field = Row(1, Kind.FIELD, "Subject", value = "Old subject", box = Box(0, 100, 1000, 200))
        val undoTimer = Row(9, Kind.TEXT, undoClock(), box = Box(0, 400, 400, 480))
        val undoPhone = FakePhone(listOf(field, undoTimer), "Notes", "example.notes").apply {
            onRead = {
                undoSec++
                replace(undoTimer.copy(label = undoClock()))
            }
        }
        val brain = ScriptedBrain(
            says("""{"do":"set","id":1,"value":"New subject"}{"do":"done","expect":[{"id":1,"value":"New subject"}],"say":"Updated."}""")
        )
        val undoPilot = Pilot(undoPhone, undoPhone, { brain }, { null }, { false })
        val editOutcome = withTimeout(5000) { undoPilot.run("Update the subject") }
        assertEquals(Status.DONE, editOutcome.status)
        assertTrue(editOutcome.undo)
        assertEquals("New subject", undoPhone.row(1)?.value)

        val readsBeforeUndo = undoPhone.reads
        val undoOutcome = withTimeout(5000) { undoPilot.run("undo") }
        assertEquals(Status.DONE, undoOutcome.status)
        assertEquals("Old subject", undoPhone.row(1)?.value)
        val undoReads = undoPhone.reads - readsBeforeUndo
        assertTrue("Expected immediate undo verify without 12-poll stall, got $undoReads reads", undoReads < 10)
    }

    @Test fun showNumbersAcceptsTickingClockButRejectsMovedBox() = runBlocking {
        val alpha = Row(1, Kind.ROW, "Folder Alpha", box = Box(10, 100, 800, 200))
        val beta = Row(2, Kind.ROW, "Folder Beta", box = Box(10, 210, 800, 310))
        val gamma = Row(3, Kind.ROW, "Folder Gamma", box = Box(10, 320, 800, 420))
        val clock = Row(4, Kind.TEXT, "05:10", box = Box(10, 440, 300, 500))
        val phone = FakePhone(listOf(alpha, beta, gamma, clock), "Files", "example.files")
        val pilot = Pilot(phone, phone, { null }, { null }, { false })

        // Ticking clock with identical control boxes is accepted.
        assertEquals(Status.ASK, withTimeout(5000) { pilot.run("Show numbers") }.status)
        phone.replace(clock.copy(label = "05:11"))
        val picked = withTimeout(5000) { pilot.run("three") }
        assertEquals(Status.DONE, picked.status)
        assertEquals(listOf("press Folder Gamma"), phone.did)

        // Ticking clock plus moved control box is still rejected with NUMBERS_CHANGED.
        phone.did.clear()
        assertEquals(Status.ASK, withTimeout(5000) { pilot.run("Show numbers") }.status)
        phone.replace(clock.copy(label = "05:12"))
        phone.replace(gamma.copy(box = Box(10, 360, 800, 460)))
        val moved = withTimeout(5000) { pilot.run("three") }
        assertEquals(Status.FAIL, moved.status)
        assertEquals(Line.Key.NUMBERS_CHANGED.english, moved.english)
        assertTrue(phone.did.isEmpty())

        // Added row alongside ticking clock is also rejected with NUMBERS_CHANGED.
        phone.rows = listOf(alpha, beta, gamma, clock.copy(label = "05:12"))
        assertEquals(Status.ASK, withTimeout(5000) { pilot.run("Show numbers") }.status)
        phone.rows = listOf(alpha, beta, gamma, clock.copy(label = "05:13"), Row(5, Kind.TEXT, "Extra", box = Box(10, 520, 300, 580)))
        val addedRow = withTimeout(5000) { pilot.run("three") }
        assertEquals(Status.FAIL, addedRow.status)
        assertEquals(Line.Key.NUMBERS_CHANGED.english, addedRow.english)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun idleLookStopsAfterTwoLooksEvenAfterMidTaskAddition() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Books")))
        val look = """{"do":"look"}"""
        lateinit var pilot: Pilot
        val brain = ScriptedBrain(
            {
                assertTrue(pilot.hear("also check notes"))
                awaitCancellation()
            },
            fallback = says(look),
        )
        pilot = Pilot(phone, phone, { brain }, { null }, { false }).apply { idleMs = 200 }
        val outcome = withTimeout(5000) { pilot.run("Organise my books") }
        assertEquals(Status.UNPROVEN, outcome.status)
        assertEquals(3, brain.asked.size)
        assertTrue("also check notes" in brain.asked[1])
        assertTrue(phone.did.isEmpty())
    }

    @Test fun waitDuringStaysActuallyPausesInsteadOfCallingBrain() = runBlocking {
        val look = """{"do":"look"}"""
        val answer = """{"do":"answer","say":"It costs 12 euros."}"""

        // Part 1: "wait" during stays() pauses until pauseMs expires without calling the brain again.
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Ticket price pending")))
        val events = CopyOnWriteArrayList<Event>()
        val brain = ScriptedBrain(says(look), says(look), says(answer))
        lateinit var pilot: Pilot
        var readsAfterSecondLook = 0
        var waited = false
        phone.onRead = {
            if (brain.asked.size == 2 && ++readsAfterSecondLook == 2 && !waited) {
                waited = pilot.hear("wait")
            }
        }
        pilot = Pilot(phone, phone, { brain }, { null }, { false }, { events += it }).apply {
            idleMs = 1500
            pauseMs = 120
        }
        val paused = withTimeout(5000) { pilot.run("How much is it?") }
        assertTrue("Expected wait to be heard inside stays()", waited)
        assertEquals(Status.DECLINED, paused.status)
        assertEquals(Line.Key.WAITED_STOPPED.english, paused.english)
        assertEquals(2, brain.asked.size)
        assertTrue(events.any { it is Event.Said && it.sentence == Line.Key.WAITING_GO_ON.english })

        // Part 2: saying "go on" resumes after pausing during stays() and calls the brain only after resume.
        val resumePhone = FakePhone(listOf(Row(1, Kind.TEXT, "Ticket price pending")))
        val resumeEvents = CopyOnWriteArrayList<Event>()
        val resumeBrain = ScriptedBrain(says(look), says(look), says(answer))
        lateinit var resumePilot: Pilot
        var resumeReads = 0
        var resumeWaited = false
        resumePhone.onRead = {
            if (resumeBrain.asked.size == 2 && ++resumeReads == 2 && !resumeWaited) {
                resumeWaited = resumePilot.hear("wait")
            }
        }
        resumePilot = Pilot(resumePhone, resumePhone, { resumeBrain }, { null }, { false }, { resumeEvents += it }).apply {
            idleMs = 1500
            pauseMs = 3000
        }
        val work = async { withTimeout(5000) { resumePilot.run("How much is it?") } }
        withTimeout(3000) { while (resumeEvents.none { it is Event.Said }) delay(10) }
        delay(80)
        assertTrue(work.isActive)
        assertEquals(2, resumeBrain.asked.size)
        resumePhone.replace(Row(1, Kind.TEXT, "Ticket 12 euros"))
        assertTrue(resumePilot.hear("go on"))
        val resumed = work.await()
        assertEquals(Status.ANSWER, resumed.status)
        assertEquals("It costs 12 euros.", resumed.say)
        assertEquals(3, resumeBrain.asked.size)
        assertTrue("Ticket 12 euros" in resumeBrain.asked[2])
    }

    @Test fun correctionDuringFinalProofPollReplansInsteadOfUnproven() = runBlocking {
        val refresh = Row(1, Kind.BUTTON, "Refresh", box = Box(20, 100, 300, 200))
        val profile = Row(2, Kind.BUTTON, "Profile", box = Box(20, 220, 300, 320))
        val phone = FakePhone(listOf(refresh, profile), "Account", "example.account")
        phone.onPress = { row ->
            if (row.id == 2) rows = listOf(refresh, profile, Row(9, Kind.TEXT, "Profile opened"))
        }
        val events = CopyOnWriteArrayList<Event>()
        val brain = ScriptedBrain(
            // Turn 1: executes Refresh (sets before != null), then triggers repair #1.
            says("""{"do":"click","id":1}{"do":"click","id":99}"""),
            // Turn 2: triggers repair #2 so turn 3 is the final repair attempt.
            says("""{"do":"click","id":99}"""),
            // Turn 3: final repair attempt enters proof() retry poll with an unmet expectation.
            says("""{"do":"done","expect":[{"shows":"Saved confirmation"}],"say":"Done."}"""),
            // Turn 4: replanned with user correction, presses Profile and proves result.
            says("""{"do":"click","id":2}{"do":"done","expect":[{"shows":"Profile opened"}],"say":"Opened profile."}"""),
        )
        lateinit var pilot: Pilot
        var proofReads = 0
        var corrected = false
        phone.onRead = {
            if (brain.asked.size == 3 && ++proofReads == 2 && !corrected) {
                corrected = pilot.hear("No, press Profile instead")
            }
        }
        pilot = Pilot(phone, phone, { brain }, { null }, { false }, { events += it })
        val outcome = withTimeout(5000) { pilot.run("Refresh the status") }
        assertTrue("Expected correction to be heard during final proof poll", corrected)
        assertEquals(Status.DONE, outcome.status)
        assertEquals(4, brain.asked.size)
        assertEquals(2, events.count { it is Event.Repair })
        assertEquals(listOf("press Refresh", "press Profile"), phone.did)
        assertTrue("No, press Profile instead" in brain.asked[3])
        assertTrue("Expected proof poll to replan promptly instead of polling 12 times, got $proofReads", proofReads < 6)
    }
}
