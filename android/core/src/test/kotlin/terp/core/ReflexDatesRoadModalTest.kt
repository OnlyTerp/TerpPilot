package terp.core

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ReflexDatesRoadModalTest {
    @Test fun `a route may close`() {
        assertFalse(ReflexDates.impossible("route 40 may close tonight"))
    }

    @Test fun `an exit may reopen`() {
        assertFalse(ReflexDates.impossible("exit 35 may reopen soon"))
    }

    @Test fun `a gate may change`() {
        assertFalse(ReflexDates.impossible("gate 32 may change"))
    }

    @Test fun `a charger may be offline`() {
        assertFalse(ReflexDates.impossible("charger 34 may be offline"))
    }

    @Test fun `an impossible May date still counts after a route number`() {
        assertTrue(ReflexDates.impossible("meeting on 32 may"))
        assertTrue(ReflexDates.impossible("route 40 on 32 may"))
    }

    @Test fun `modal may leaves a later impossible date visible`() {
        assertTrue(ReflexDates.impossible("flight 45 may arrive on 32 may"))
    }
}
