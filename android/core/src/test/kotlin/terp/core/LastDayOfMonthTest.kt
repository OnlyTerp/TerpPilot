package terp.core

import java.time.LocalDate
import org.junit.Assert.*
import org.junit.Test

class LastDayOfMonthTest {
    @Test fun weekdayAndCountdownUseTheActualMonthEnd() {
        val leap = LocalDate.of(2024, 2, 28)
        assertEquals("1 day until Thursday, 29 February 2024.",
            ReflexDates.read("how many days until the last day of this month", leap))
        assertEquals("0 days until Thursday, 29 February 2024.",
            ReflexDates.read("days until the last day of this month", leap.plusDays(1)))
        assertEquals("Friday, 28 February 2025", ReflexDates.read(
            "what day does the last day of next month fall on", LocalDate.of(2025, 1, 31)))
        assertEquals("Saturday, 31 January 2026", ReflexDates.read(
            "what day is the last day of next month", LocalDate.of(2025, 12, 31)))
    }

    @Test fun onlyCompleteQuestionsGetAnAnswer() {
        assertTrue(Reflexes.read("What day is the last day of this month?", null, emptyList()) is Move.Tell)
        assertNull(ReflexDates.read("days until the last day of next month and call sam"))
        assertNull(ReflexDates.read("what day is the last business day of this month"))
    }
}
