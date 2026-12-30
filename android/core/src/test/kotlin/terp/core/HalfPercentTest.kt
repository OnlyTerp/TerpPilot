package terp.core

import org.junit.Assert.*
import org.junit.Test

class HalfPercentTest {
    private fun read(words: String) = Reflexes.read(words, null, emptyList())

    @Test fun halfAPercentDoesNotSetHalfVolumeOrBrightness() {
        for (words in listOf("Set volume to half percent", "Brightness half%", "Turn the volume to half per cent",
            "Set screen brightness to half %", "Set volume to half a percent", "Set brightness to 0.5%"))
            assertNull(words, read(words))
    }

    @Test fun ordinaryHalfAndWholePercentStillWork() {
        val half = Move.Do(listOf(Step("do" to "phone", "act" to "volume", "to" to 50)))
        for (words in listOf("Volume half", "Set the volume to half way", "Set volume to 50%", "Volume fifty percent"))
            assertEquals(words, half, read(words))
        assertEquals(Move.Do(listOf(Step("do" to "phone", "act" to "brightness", "to" to 1))),
            read("Brightness one per cent"))
    }
}
