package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ReflexTimesSpokenVariantsTest {
    @Test fun spokenTailAfterHoursCountsMinutes() {
        assertEquals(5400, ReflexTimes.read("set a timer for one hour and thirty")?.int("seconds"))
    }

    @Test fun spokenTailAfterMinutesCountsSeconds() {
        assertEquals(135, ReflexTimes.read("timer for two minutes and fifteen")?.int("seconds"))
    }

    @Test fun quarterAfterUsesTheNamedHour() {
        assertEquals("19:15", ReflexTimes.read("set an alarm for quarter after seven pm")?.string("time"))
    }

    @Test fun tenAfterAcceptsANumericHour() {
        assertEquals("08:10", ReflexTimes.read("alarm at ten after 8 am")?.string("time"))
    }

    @Test fun spokenOIntroducesASingleMinuteDigit() {
        assertEquals("07:05", ReflexTimes.read("wake me at seven o five am")?.string("time"))
    }

    @Test fun invalidSpokenTailsAreRejected() {
        assertNull(ReflexTimes.read("timer for one hour and seventy"))
        assertNull(ReflexTimes.read("wake me at seven o twelve am"))
    }
}
