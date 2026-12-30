package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class FlowchartDraftTest {
    @Test fun commandsStayInTheDraft() = runBlocking {
        val phone = FakePhone()
        val pilot = Pilot(phone, phone, { null }, { null }, { false }, {})
        val out = pilot.run("Please draw a flowchart of Start, call Sam, then open Maps.")
        assertEquals(Status.ANSWER, out.status)
        assertEquals("[ Start ]\n  ↓\n[ call Sam ]\n  ↓\n[ open Maps ]", out.words)
        assertFalse(out.usedModel)
        assertTrue(phone.did.isEmpty())
        assertTrue(phone.served.isEmpty())
        assertEquals(0, phone.reads)
    }

    @Test fun preserveLabelsAndDeclineUnclearStepsOrDestinations() {
        fun read(text: String) = Reflexes.read(text, null, emptyList())
        assertEquals(Move.Tell("[ Pay 1,000 ]\n  ↓\n[ Review ]\n  ↓\n[ End ]"),
            read("Draft a flow chart: Pay 1,000 -> Review → End"))
        assertNull(read("Don't draw a flowchart of Start then End"))
        assertNull(read("Draw a flowchart of Start"))
        assertNull(read("Draw a flowchart of Start -> -> End"))
        assertNull(read("Draw a flowchart of Start then End in Samsung Notes"))
        assertNull(read("Draw a flowchart of my password then End"))
        assertNull(read("Draw a flowchart of Start then Finish in Google Keep"))
        assertNull(read("Draft a flowchart of 'Plan, revise' then Deliver"))
        assertEquals(Move.Tell("[ Start ]\n  ↓\n[ say thank you ]"), read("Scribble down a flow chart of Start then say thank you"))
    }
}
