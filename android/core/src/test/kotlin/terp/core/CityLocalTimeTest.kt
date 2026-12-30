package terp.core

import java.time.ZonedDateTime
import org.junit.Assert.*
import org.junit.Test

class CityLocalTimeTest {
    @Test fun cityBeforeTime() {
        val now = ZonedDateTime.parse("2026-01-20T12:00:00Z")
        assertEquals("It is 21:00 in Tokyo.", ReflexWorldTime.read("what's tokyo's local time", now)?.words)
        assertEquals("It is 07:00 in New York.", ReflexWorldTime.read("what is new york time right now", now)?.words)

        val answer = Reflexes.read("What’s Tokyo’s current time?", null, emptyList()) as? Move.Tell
        assertTrue(answer?.words.orEmpty().contains("in Tokyo"))
        assertEquals(Move.Tell(Line(Line.Key.WHICH_CITY)), Reflexes.read("What's Australia's local time?", null, emptyList()))
    }

    @Test fun requireOneKnownPlaceAndNoOtherRequest() {
        for (phrase in listOf(
            "What's London or Paris time?", "What's Tokyo's local time tomorrow?",
            "What's Tokyo's time difference from London?", "Don't tell me Tokyo's time"
        )) assertNull(phrase, Reflexes.read(phrase, null, emptyList()))
    }
}
