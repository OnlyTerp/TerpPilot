package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class FlowchartRepeatTest {
    @Test fun repeatedStepsStayInOrderInOneAnswer() {
        val request = "Sketch a flowchart showing Inspect then Repair and then Inspect"
        assertEquals(listOf(request), Reflexes.split(request))
        assertEquals(
            Move.Tell("[ Inspect ]\n  ↓\n[ Repair ]\n  ↓\n[ Inspect ]"),
            Reflexes.read(request, null, emptyList())
        )
    }

    @Test fun tooManyStepsNeverProduceAPartialDraft() {
        val labels = (1..13).map { "Stage $it" }
        val request = "Make a flowchart of " + labels.joinToString(" then ")
        assertNull(Reflexes.read(request, null, emptyList()))
    }
}
