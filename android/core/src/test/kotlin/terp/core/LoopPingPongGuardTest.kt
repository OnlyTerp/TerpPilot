package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class LoopPingPongGuardTest {
    private val look = """{"do":"look"}"""
    private val see = """{"do":"see"}"""
    private val wait = """{"do":"wait","seconds":0.01}"""
    private val next = Row(1, Kind.BUTTON, "Next")

    private class Planner(vararg val replies: String, override val sees: Boolean = true) : Brain {
        override val name = "Scripted"
        override val room = 9000
        val asked = mutableListOf<String>()
        var beforeReply: (Int) -> Unit = {}

        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            beforeReply(asked.size)
            return replies.getOrElse(asked.lastIndex) { replies.last() }.also(onText)
        }
    }

    private fun runPilot(phone: FakePhone, planner: Planner, goal: String = "Organise my books"): Outcome = runBlocking {
        Pilot(phone, phone, { planner }, { null }, { false }).also { it.idleMs = 300 }.run(goal)
    }

    @Test fun `look see look on static screen stops at turn 3 with UNPROVEN`() {
        val phone = FakePhone(listOf(next))
        val planner = Planner(look, see, look, see, look)
        val result = runPilot(phone, planner)
        assertEquals(Status.UNPROVEN, result.status)
        assertEquals(3, planner.asked.size)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `wait look wait on static screen stops at turn 3 with UNPROVEN`() {
        val phone = FakePhone(listOf(next))
        val planner = Planner(wait, look, wait, look)
        val result = runPilot(phone, planner)
        assertEquals(Status.UNPROVEN, result.status)
        assertEquals(3, planner.asked.size)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `three wait only turns on static screen stop with UNPROVEN`() {
        val phone = FakePhone(listOf(next))
        val planner = Planner(wait, wait, wait, wait)
        val result = runPilot(phone, planner)
        assertEquals(Status.UNPROVEN, result.status)
        assertEquals(3, planner.asked.size)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `see or wait still counts when a revised request ends with two plain looks`() = runBlocking {
        for (first in listOf(see, wait)) {
            val phone = FakePhone(listOf(next))
            val planner = Planner(look, first, look, look, see)
            val pilot = Pilot(phone, phone, { planner }, { null }, { false }).also { it.idleMs = 300 }
            planner.beforeReply = { turn ->
                if (turn == 1) assertTrue(pilot.hear("also sort by title"))
            }
            assertEquals(Status.UNPROVEN, pilot.run("Organise my books").status)
            assertEquals(4, planner.asked.size)
            assertTrue(phone.did.isEmpty())
        }
    }

    @Test fun `look see page updates look resets and continues normally`() {
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Loading")))
        val answer = """{"do":"answer","say":"Ready now."}"""
        val planner = Planner(look, see, look, answer)
        planner.beforeReply = { turn ->
            if (turn == 2) phone.replace(Row(1, Kind.TEXT, "Ready"))
        }
        val result = runPilot(phone, planner, "Check whether it is ready")
        assertEquals(Status.ANSWER, result.status)
        assertEquals("Ready now.", result.say)
        assertEquals(4, planner.asked.size)
    }

    @Test fun `look click see look resets passive count and completes normally`() {
        val phone = FakePhone(listOf(next)).apply {
            onPress = { rows = listOf(next, Row(2, Kind.TEXT, "Finished")) }
        }
        val click = """{"do":"click","id":1}{"do":"look"}"""
        val done = """{"do":"done","expect":[{"shows":"Finished"}],"say":"Opened next page."}"""
        val planner = Planner(look, click, see, look, done)
        val result = runPilot(phone, planner, "Organise my books")
        assertEquals(Status.DONE, result.status)
        assertEquals(5, planner.asked.size)
        assertEquals(listOf("press Next"), phone.did)
    }
}
