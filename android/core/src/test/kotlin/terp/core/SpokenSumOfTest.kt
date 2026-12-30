package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SpokenSumOfTest {
    @Test fun answersAnExplicitSumWithTwoOperands() {
        for ((phrase, answer) in listOf(
            "What is the sum of twelve and thirty?" to "42",
            "What's the sum of a hundred and nine and fourteen?" to "123",
            "Calculate the sum of 0.1 and 0.2" to "0.3"
        )) assertEquals(phrase, Move.Tell(answer), Reflexes.read(phrase, null, emptyList()))
    }

    @Test fun declinesSingleNumbersRangesAndExtraTerms() {
        for (phrase in listOf(
            "What is the sum of one hundred and nine?",
            "What is the sum of one to ten?",
            "What is the sum of two and three and four?",
            "What is the sum of two and three apples?"
        )) assertNull(phrase, Reflexes.read(phrase, null, emptyList()))
    }
}
