package terp.core

import java.time.ZonedDateTime
import org.junit.Assert.*
import org.junit.Test

class PossessiveCapitalTimeTest {
    @Test fun districtInitialsDistinguishTheCapitalFromWashington() {
        val midnight = ZonedDateTime.parse("2026-07-02T00:00Z")
        assertEquals(
            "It is 20:00 in Washington DC, Wednesday.",
            ReflexWorldTime.read("what's washington, d.c.'s time right now", midnight)?.words
        )
        assertEquals(
            Move.Tell(Line(Line.Key.WHICH_CITY)),
            Reflexes.read("What’s Washington’s time right now?", null, emptyList())
        )
    }
}
