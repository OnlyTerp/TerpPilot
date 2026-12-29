package terp.core

import org.junit.Assert.*
import org.junit.Test

class AmountBeforeDateTest {
    @Test fun aPriceBeforeAMonthIsNotTheDay() {
        for (words in listOf("Remind me to pay $50 May 1", "Remind me to pay £45 April 30",
            "Remind me to pay € 90 February 29 2028", "Remind me to pay $50 on May 1"))
            assertNull(words, Reflexes.clarificationLine(words))
    }

    @Test fun checkTheDateAfterThePriceEvenWhenThePriceLooksLikeADay() {
        for (words in listOf("Remind me to pay $12 April 31", "Remind me to pay € 20 February 29 2027",
            "Remind me on 31 April", "Remind me to pay $50 on May 32"))
            assertEquals(words, Line(Line.Key.CLARIFY_BAD_DATE), Reflexes.clarificationLine(words))
    }
}
