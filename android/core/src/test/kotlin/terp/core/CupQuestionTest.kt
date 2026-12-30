package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class CupQuestionTest {
    @Test fun fractionalCupQuestionKeepsBothStandards() {
        val answer = Reflexes.read("How many millilitres are there in half a cup?", null, emptyList())
        assertEquals("125 ml for a metric cup. About 118.29 ml for a US cup.", (answer as? Move.Tell)?.words)
    }

    @Test fun cupQuestionNeedsAValidQuantityAndVolumeTarget() {
        for (text in listOf("how many ml in 1/0 cup", "how many grams in half a cup")) {
            assertNull(text, ReflexMeasures.read(text))
        }
    }
}
