package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SpokenVolumeLimitsTest {
    @Test fun `a polite request can set either spoken volume limit`() {
        for ((phrase, level) in listOf(
            "Por favor, diminua o volume para zero por cento" to 0,
            "Aumente o volume para cem por cento, por favor" to 100
        )) {
            val expected = Move.Do(listOf(Step("do" to "phone", "act" to "volume", "to" to level)))
            assertEquals(phrase, expected, Reflexes.read(phrase, null, emptyList()))
        }
    }

    @Test fun `a change by a hundred percent is not a destination`() {
        val phrase = "Por favor, diminua o volume em cem por cento"
        assertNull(Reflexes.read(phrase, null, emptyList()))
    }
}
