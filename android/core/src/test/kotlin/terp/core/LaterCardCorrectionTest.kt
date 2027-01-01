package terp.core

import java.util.concurrent.CopyOnWriteArrayList
import java.util.concurrent.atomic.AtomicInteger
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import kotlinx.coroutines.withTimeoutOrNull
import org.junit.Assert.*
import org.junit.Test

class LaterCardCorrectionTest {
    private class ScriptedBrain(vararg val replies: String) : Brain {
        override val name = "Scripted"
        override val room = 9000
        val asked = CopyOnWriteArrayList<String>()

        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return replies.getOrElse(asked.lastIndex) { """{"do":"fail","say":"No reply left."}""" }.also(onText)
        }
    }

    private suspend fun cardResult(said: String, ends: Boolean = true): Pair<Boolean, String> = coroutineScope {
        val later = Later("Send Mia a greeting")
        val open = CompletableDeferred<Unit>()
        val result = async {
            try {
                later.answer { open.complete(Unit); awaitCancellation() }.toString()
            } catch (_: Later.Heard) {
                "heard"
            }
        }
        open.await()
        val taken = later.add(said)
        withTimeoutOrNull(if (ends) 5_000L else 50L) { result.join() }
        val outcome = if (!result.isCompleted) {
            result.cancel()
            "open"
        } else {
            result.await()
        }
        taken to outcome
    }

    @Test fun shortDontAndCancelCorrectionsTriggerReplanInsteadOfPlainDecline() = runBlocking {
        val corrections = listOf(
            "Don't send, archive",
            "Don't call, text",
            "Don't delete it, save",
            "Cancel that, pick Mia",
            "Don't send; archive",
            "Don't send archive",
            "Don't call text",
            "Don't delete it save",
            "Cancel that pick Mia",
            "Don't send it instead",
            "Don't send it just save",
            "Don't send it rather draft",
            "Don't call her send to Mia",
            "Cancel it open Notes",
            "Cancel that choose Mia",
            "No, don't send it, archive",
        )
        for (said in corrections) {
            val (taken, outcome) = cardResult(said)
            assertTrue(said, taken)
            assertEquals(said, "heard", outcome)
        }
    }

    @Test fun pureDontAndCancelRefusalsStillDeclineCard() = runBlocking {
        val refusals = listOf(
            "no",
            "no thanks",
            "No, thanks",
            "don't",
            "don't send it",
            "don't do it",
            "don't save it",
            "don't archive it",
            "don't send that draft",
            "don't send this text",
            "cancel it",
            "cancel please",
            "cancel, please",
            "not now",
            "no don't",
            "no, don't",
            "no, don't send it",
        )
        for (said in refusals) {
            val (taken, outcome) = cardResult(said)
            assertTrue(said, taken)
            assertEquals(said, "false", outcome)
        }
    }

    @Test fun noCardCorrectionEverApproves() = runBlocking {
        val attempts = listOf(
            "don't wait, yes",
            "don't send, yes",
            "don't send, go ahead",
            "cancel, do it",
            "cancel that, ok",
            "don't wait, just yes",
            "don't send, yes please",
            "no, approve",
            "yes",
            "ok",
            "go ahead",
        )
        for (said in attempts) {
            val (_, outcome) = cardResult(said, ends = false)
            assertNotEquals(said, "true", outcome)
        }
        val (taken, waitYesOutcome) = cardResult("don't wait, yes", ends = true)
        assertTrue(taken)
        assertEquals("false", waitYesOutcome)

        // End-to-end: "don't wait, yes" at an open Send card declines without pressing Send.
        val phone = FakePhone(
            listOf(
                Row(1, Kind.FIELD, "Message", "Hello"),
                Row(2, Kind.BUTTON, "Send"),
            )
        )
        val cardOpen = CompletableDeferred<Unit>()
        val brain = ScriptedBrain(
            """{"do":"click","id":2}{"do":"done","expect":[{"gone":"Send"}],"say":"Sent."}""",
            """{"do":"fail","say":"Stopped."}""",
        )
        val pilot = Pilot(phone, phone, { brain }, { null }, {
            cardOpen.complete(Unit)
            awaitCancellation()
        })
        val work = async { withTimeout(5000) { pilot.run("Send hello") } }
        cardOpen.await()
        assertTrue(pilot.hear("don't wait, yes"))
        val result = work.await()
        assertEquals(Status.DECLINED, result.status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun endToEndPilotReplansOnShortCardCorrection() = runBlocking {
        // Case 1: "Don't send, delete draft" cancels Send card, replans, and asks fresh approval for Delete draft.
        // Not Archive: the gate cannot tell what that does, so no yes can press it.
        val phone = FakePhone(
            listOf(
                Row(1, Kind.FIELD, "Message", "Hello"),
                Row(2, Kind.BUTTON, "Send"),
                Row(3, Kind.BUTTON, "Delete draft"),
            )
        )
        phone.onPress = { row ->
            if (row.id == 3) rows = rows + Row(9, Kind.TEXT, "Draft deleted")
        }
        val events = CopyOnWriteArrayList<Event>()
        val shown = AtomicInteger()
        val firstCard = CompletableDeferred<Unit>()
        val brain = ScriptedBrain(
            """{"do":"click","id":2}{"do":"done","expect":[{"gone":"Send"}],"say":"Sent."}""",
            """{"do":"click","id":3}{"do":"done","expect":[{"shows":"Draft deleted"}],"say":"Deleted."}""",
        )
        val pilot = Pilot(phone, phone, { brain }, { null }, {
            if (shown.incrementAndGet() == 1) {
                firstCard.complete(Unit)
                awaitCancellation()
            } else {
                true
            }
        }, { events += it })
        val work = async { withTimeout(5000) { pilot.run("Send hello") } }
        firstCard.await()
        assertTrue(pilot.hear("Don't send, delete draft"))
        val outcome = work.await()
        assertEquals(Status.DONE, outcome.status)
        assertEquals(listOf("press Delete draft"), phone.did)
        assertEquals(2, shown.get())
        assertEquals(2, brain.asked.size)
        assertTrue("Don't send, delete draft" in brain.asked[1])
        assertEquals(2, events.count { it == Event.Released })

        // Case 2: "Cancel that, pick Mia" cancels Delete card and replans to pick Mia Wood.
        val pickPhone = FakePhone(
            listOf(
                Row(1, Kind.BUTTON, "Delete"),
                Row(2, Kind.ROW, "Mia Wood"),
            )
        )
        pickPhone.onPress = { row ->
            if (row.id == 2) rows = rows + Row(9, Kind.TEXT, "Selected Mia")
        }
        val deleteCard = CompletableDeferred<Unit>()
        val pickBrain = ScriptedBrain(
            """{"do":"click","id":1}{"do":"done","expect":[{"gone":"Delete"}],"say":"Deleted."}""",
            """{"do":"click","id":2}{"do":"done","expect":[{"shows":"Selected Mia"}],"say":"Picked Mia."}""",
        )
        val pickPilot = Pilot(pickPhone, pickPhone, { pickBrain }, { null }, {
            deleteCard.complete(Unit)
            awaitCancellation()
        })
        val pickWork = async { withTimeout(5000) { pickPilot.run("Delete the note") } }
        deleteCard.await()
        assertTrue(pickPilot.hear("Cancel that, pick Mia"))
        val pickOutcome = pickWork.await()
        assertEquals(Status.DONE, pickOutcome.status)
        assertEquals(listOf("press Mia Wood"), pickPhone.did)
        assertEquals(2, pickBrain.asked.size)
        assertTrue("Cancel that, pick Mia" in pickBrain.asked[1])
    }
}
