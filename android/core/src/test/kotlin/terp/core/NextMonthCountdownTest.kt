package terp.core

import java.time.LocalDate
import org.junit.Assert.assertEquals
import org.junit.Test

class NextMonthCountdownTest {
    @Test fun leapDayToTheEndOfMarchIncludesTheEntireLongerMonth() {
        assertEquals("31 days until Sunday, 31 March 2024.",
            ReflexDates.read("how many days till the last day of next month", LocalDate.of(2024, 2, 29)))
    }
}
