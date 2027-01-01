package terp.core

import org.junit.Assert.*
import org.junit.Test

class DanishSecondTimerTest {
    @Test fun aSingleSecondUsesTheSingularUnit() {
        for ((words, seconds) in listOf("et sekund" to 1, "1 sekund" to 1, "to sekunder" to 2)) {
            val step = Step("do" to "timer", "seconds" to seconds, "for" to "")
            assertEquals(words, Move.Do(listOf(step)), Reflexes.read("Sæt en timer på $words", null, emptyList()))
        }
        assertNull(Reflexes.read("Sæt en timer på 0 sekunder", null, emptyList()))
    }
}
