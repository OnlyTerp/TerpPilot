package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class MeasureQuestionsTest {
    @Test fun targetUnitComesFirst() {
        for ((phrase, answer) in listOf(
            "How many feet are in a mile?" to "5280 ft",
            "How many inches in two feet?" to "24 in",
            "How many grams are there in 1.5kg?" to "1500 g",
            "How many millilitres in half a litre?" to "500 ml"
        )) assertEquals(phrase, Move.Tell(answer), Reflexes.read(phrase, null, emptyList()))
    }

    @Test fun requiresOneCompleteCompatibleQuantity() {
        for (phrase in listOf(
            "how many metres in miles", "how many grams in a litre", "how many feet in -2 miles",
            "how many ml in 2 ML", "how many feet in a mile and open maps",
            "how many fahrenheit in one celsius", "how many inches in five feet six"
        )) assertNull(phrase, ReflexMeasures.read(phrase))
    }
}
