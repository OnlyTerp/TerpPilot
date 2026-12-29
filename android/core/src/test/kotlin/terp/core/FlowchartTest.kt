package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class FlowchartTest {
    private val start = "Scribble down a flow chart"

    @Test fun askForStepsAndKeepTheExistingNoteIntact() = runBlocking {
        val phone = FakePhone(listOf(Row(2, Kind.FIELD, "Title", "Existing text")), "Samsung Notes", "com.samsung.android.app.notes")
        val pilot = Pilot(phone, phone, { error("No model needed") }, { null }, { false })
        assertEquals(Status.ASK, pilot.run(start).status)
        val draft = pilot.run("Start then Review then Finish", replyTo = start)
        assertTrue(draft.flowchart)
        assertEquals("[ Start ]\n  ↓\n[ Review ]\n  ↓\n[ Finish ]", draft.say)
        assertEquals(Status.ANSWER, draft.status)
        assertTrue(phone.did.isEmpty() && phone.served.isEmpty())
        assertEquals(0, phone.reads)
        assertEquals(Status.STOPPED, pilot.run("never mind", replyTo = start).status)
    }

    @Test fun draftTextIsDataNotCommands() = runBlocking {
        val phone = FakePhone()
        val app = Pilot(phone, phone, { null }, { null }, { false })
        val out = app.run("Open Samsung Notes and draw a flowchart of Start, call Sam, then stop")
        assertEquals("[ Start ]\n  ↓\n[ call Sam ]\n  ↓\n[ stop ]", out.say)
        assertTrue(out.flowchart)
        assertTrue(phone.did.isEmpty() && phone.served.isEmpty())
        assertNull(Flowchart.draft("Do not draw a flowchart", null))
        assertNull(Flowchart.draft("Play Morning Radio", start))
        assertFalse(app.run("draw a flow chart of my password is 12345 then finish").flowchart)
    }
}
