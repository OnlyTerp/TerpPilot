package terp.core

import org.junit.Assert.*
import org.junit.Test

class ModalMayTest {
    @Test fun aFlightNumberIsNotADayInMay() {
        for (words in listOf("Remind me that flight 45 may be delayed", "Tell me if bus 82 may have left",
            "Remind me that gate 35 may not open", "Flight thirty-five may be delayed until May 20"))
            assertNull(words, Reflexes.clarificationLine(words))
    }

    @Test fun actualDatesAreStillCheckedInTheSameSentence() {
        for (words in listOf("Remind me on 32 May", "Set a reminder for May 35", "Remind me on 32 May before noon",
            "Remind me on 32 May not 31 May",
            "Flight 45 may be delayed until April 31", "Flight 45 may not leave until 2027-02-29"))
            assertEquals(words, Line.Key.CLARIFY_BAD_DATE, Reflexes.clarificationLine(words)?.key)
    }
}
