package terp.core

import org.junit.Assert.*
import org.junit.Test

class SpokenMinusAddendsTest {
    @Test fun theSameMinusWorksInBothPositionsOfAnExplicitSum() {
        for ((question, answer) in listOf(
            "What is the sum of minus five and three?" to "-2",
            "Calculate the sum of two and minus one hundred and nine" to "-107",
            "What is the sum of minus one hundred and nine and minus two?" to "-111"
        )) assertEquals(question, Move.Tell(answer), Reflexes.read(question, null, emptyList()))
    }

    @Test fun aSingleNumberOrAnUnpromptedMinusStillDoesNotQualify() {
        for (phrase in listOf("What is the sum of minus one hundred and nine?",
                "add minus two to five", "What is the sum of minus minus five and two?")) {
            assertNull(phrase, Reflexes.read(phrase, null, emptyList()))
        }
    }
}
