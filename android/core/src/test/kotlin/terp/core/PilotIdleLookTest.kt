package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class PilotIdleLookTest {
    private val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Ticket price pending")))
    private val look = """{"do":"look"}"""
    private val answer = """{"do":"answer","say":"It costs 12 euros."}"""
    private val question = "How much is it?"

    private class Planner(vararg val replies: String) : Brain {
        override val name = "Scripted"
        override val room = 9000
        val prompts = mutableListOf<String>()
        var beforeReply: (Int) -> Unit = {}

        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            prompts += text
            beforeReply(prompts.size)
            return replies.getOrElse(prompts.lastIndex) { replies.last() }.also(onText)
        }
    }

    private fun runPlan(plan: Planner, goal: String = question): Outcome = runBlocking {
        val result = Pilot(phone, phone, { plan }, { null }, { error("Unexpected review") }).also { it.idleMs = 600 }.run(goal)
        assertTrue(phone.did.isEmpty())
        assertTrue(phone.served.isEmpty())
        assertEquals(0, phone.pictures)
        result
    }

    @Test fun `two idle looks on a static list leave the action unproven`() {
        phone.rows = listOf(Row(1, Kind.TEXT, "Books"))
        val plan = Planner(look)
        val result = runPlan(plan, "Organise my books")
        assertEquals(Status.UNPROVEN, result.status)
        assertTrue(result.steps.isEmpty())
        assertEquals(2, plan.prompts.size)
    }

    @Test fun `an unanswered price question cannot reach a guessed third reply`() {
        val plan = Planner(look, look, answer)
        val result = runPlan(plan)
        assertEquals(Status.FAIL, result.status)
        assertEquals(Asks.NO_ANSWER, result.say)
        assertEquals(2, plan.prompts.size)
    }

    @Test fun `a price appearing in the same row allows another turn`() {
        val plan = Planner(look, look, answer)
        plan.beforeReply = { turn ->
            if (turn == 1) phone.replace(Row(1, Kind.TEXT, "Ticket 12 euros"))
        }
        val result = runPlan(plan)
        assertEquals(Status.ANSWER, result.status)
        assertEquals("It costs 12 euros.", result.say)
        assertEquals(3, plan.prompts.size)
        assertTrue("pending" in plan.prompts.first())
        assertTrue("Ticket 12 euros" in plan.prompts[1])
    }

    @Test fun `an identical loading label in a new window can still resolve`() {
        val plan = Planner(look, look, answer)
        plan.beforeReply = { turn ->
            if (turn == 1) phone.key++
            if (turn == 2) phone.replace(Row(1, Kind.TEXT, "Ticket 12 euros"))
        }
        assertEquals(Status.ANSWER, runPlan(plan).status)
        assertEquals(3, plan.prompts.size)
        assertEquals(plan.prompts[0], plan.prompts[1])
        assertTrue("Ticket 12 euros" in plan.prompts.last())
    }

    @Test fun `a wait followed by look breaks the idle sequence`() {
        val waitStep = """{"do":"wait","seconds":0}"""
        val plan = Planner(look, waitStep + look, look, answer)
        plan.beforeReply = { turn ->
            if (turn == 3) phone.replace(Row(1, Kind.TEXT, "Ticket 12 euros"))
        }
        val result = runPlan(plan)
        assertEquals(Status.ANSWER, result.status)
        assertEquals(1, result.steps.size)
        assertEquals(4, plan.prompts.size)
        assertTrue("Ticket 12 euros" in plan.prompts.last())
    }

    @Test fun `a page that loads for longer than two replies is waited for without the model`() {
        val plan = Planner(look, look, answer)
        var reads = 0
        phone.onRead = { if (plan.prompts.size == 2 && ++reads == 3) replace(Row(1, Kind.TEXT, "Ticket 12 euros")) }
        val result = runPlan(plan)
        assertEquals(Status.ANSWER, result.status)
        assertEquals(3, plan.prompts.size)
        assertTrue("Ticket 12 euros" in plan.prompts.last())
    }

    @Test fun `a price arrives while the second look is being written`() {
        val plan = Planner(look, look, answer)
        plan.beforeReply = { turn ->
            if (turn == 2) phone.replace(Row(1, Kind.TEXT, "Ticket 12 euros"))
        }
        val result = runPlan(plan)
        assertEquals(Status.ANSWER, result.status)
        assertEquals("It costs 12 euros.", result.say)
        assertEquals(3, plan.prompts.size)
        assertTrue(plan.prompts.take(2).all { "pending" in it })
        assertTrue("Ticket 12 euros" in plan.prompts.last())
    }
}
