package terp.core

import java.time.LocalDate
import org.junit.Assert.*
import org.junit.Test

class RelativeWeekdayTest {
    @Test fun theSpokenQuestionGetsALocalAnswer() {
        for (words in listOf("What day of the week is tomorrow?", "What weekday is it today?", "What day of the week was yesterday?"))
            assertTrue(words, Reflexes.read(words, null, emptyList()) is Move.Tell)
    }

    @Test fun anchorTheDayToThePhonesCalendar() {
        val today = LocalDate.of(2026, 12, 31)
        assertEquals("Friday, 1 January 2027", ReflexDates.read("what day of the week is tomorrow", today))
        assertEquals("Thursday, 31 December 2026", ReflexDates.read("what weekday is it", today))
        assertEquals("Wednesday, 30 December 2026", ReflexDates.read("what weekday was yesterday", today))
        assertEquals("Thursday, 29 February 2024", ReflexDates.read("what day of the week was it yesterday", LocalDate.of(2024, 3, 1)))
    }

    @Test fun extraInstructionsAndOtherPlacesAreNotDropped() {
        for (words in listOf("what weekday is tomorrow in tokyo", "what day of the week is tomorrow and open clock", "what day of the week is my appointment"))
            assertNull(words, ReflexDates.read(words))
    }
}
