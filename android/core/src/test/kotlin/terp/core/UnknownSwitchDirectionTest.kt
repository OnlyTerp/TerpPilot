package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.How
import terp.core.Asked.Part.WHAT
import terp.core.Event.Hold.Action

class UnknownSwitchDirectionTest {
    private class StubBrain(vararg val replies: String) : Brain {
        override val name = "Stub"
        override val room = 9000
        private var turn = 0
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String =
            replies.getOrElse(turn++) { "" }.also(onText)
    }

    private fun settings(label: String = "Accessibility access", selected: Boolean? = null) =
        FakePhone(listOf(Row(1, Kind.CHECKBOX, label, selected = selected)), "Settings", "com.android.settings").apply {
            title = "Accessibility"
        }

    private fun read(phone: FakePhone, step: Step = Step("do" to "click", "id" to 1)): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return requireNotNull(Facts.read(step, seen, seen.row(1)))
    }

    private fun hold(phone: FakePhone, step: Step = Step("do" to "click", "id" to 1), answer: Boolean = false): Pair<Event.Hold, Outcome> {
        val brain = StubBrain(step.toString())
        val holds = mutableListOf<Event.Hold>()
        val outcome = runBlocking {
            withTimeout(4000) {
                Pilot(phone, phone, { brain }, { null }, { holds += it; answer }).run("do it")
            }
        }
        return holds.single() to outcome
    }

    @Test fun `unknown accessibility switch stays neutral in facts and question`() {
        val phone = settings("Accessibility access", selected = null)
        val step = Step("do" to "click", "id" to 1)
        val a = read(phone, step)
        val q = requireNotNull(Gate.risk(step, phone))
        assertEquals(How.TAP, a.how)
        assertEquals(setOf(WHAT), a.unknown)
        assertFalse(q, "Turn on" in q || "Turn off" in q)
        val (h, _) = hold(phone, step)
        assertEquals(Action.NONE, h.action)
        assertFalse(h.question, "Turn on" in h.question || "Turn off" in h.question)
    }

    @Test fun `unknown checkbox matching direct wording yields manual card and does not act`() {
        val phone = settings("Enable accessibility", selected = null)
        val step = Step("do" to "click", "id" to 1)
        val (h, outcome) = hold(phone, step, answer = true)
        val a = requireNotNull(h.asked)
        val did = phone.did
        assertEquals(How.TAP, a.how)
        assertEquals(setOf(WHAT), a.unknown)
        assertFalse(a.yes)
        assertEquals(Action.NONE, h.action)
        assertEquals(Status.FAIL, outcome.status)
        assertTrue(did.isEmpty())
    }

    @Test fun `known off checkbox preserves turn on direction`() {
        val phone = settings("Accessibility access", selected = false)
        val step = Step("do" to "click", "id" to 1)
        val a = read(phone, step)
        val (h, _) = hold(phone, step)
        assertEquals(How.ON, a.how)
        assertTrue(a.yes)
        assertEquals(Action.TURN_ON, h.action)
    }

    @Test fun `known on checkbox preserves turn off direction`() {
        val phone = settings("Accessibility access", selected = true)
        val step = Step("do" to "click", "id" to 1)
        val a = read(phone, step)
        val (h, _) = hold(phone, step)
        assertEquals(How.OFF, a.how)
        assertTrue(a.yes)
        assertEquals(Action.TURN_OFF, h.action)
    }

    @Test fun `explicit set off on unknown state keeps off direction and still prompts`() {
        val phone = settings("Accessibility access", selected = null)
        val step = Step("do" to "set", "id" to 1, "value" to "off")
        val a = read(phone, step)
        assertEquals(How.OFF, a.how)
        assertTrue(a.yes)
        assertNotNull(Gate.riskPrompt(step, phone))
    }

    @Test fun `long press on checkbox stays hold without yes`() {
        val step = Step("do" to "hold", "id" to 1)
        val a = read(settings("Accessibility access", selected = null), step)
        assertEquals(How.HOLD, a.how)
        assertFalse(a.yes)
        val known = read(settings("Accessibility access", selected = false), step)
        assertEquals(How.HOLD, known.how)
        assertFalse(known.yes)
    }
}
