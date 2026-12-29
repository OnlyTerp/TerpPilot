package terp.core

import org.junit.Assert.*
import org.junit.Test

class AnotherTimerTest {
    private fun read(text: String) = Reflexes.read(text, null, emptyList())
    private fun timer(label: String) = Move.Do(listOf(Step("do" to "timer", "seconds" to 300, "for" to label)))

    @Test fun additionalIsNotTheName() {
        for (words in listOf("Set another timer for 5 minutes", "Start an extra timer for five minutes",
            "Set one more timer for 5 minutes", "Set another 5 minute timer", "Create one more five minute timer"))
            assertEquals(words, timer(""), read(words))
    }

    @Test fun preserveActualNamesAndDoNotExtendAnExistingTimer() {
        for (words in listOf("Set another pasta timer for 5 minutes", "Set an extra pasta timer for 5 minutes",
            "Start another timer for 5 minutes for pasta", "Set a timer for five minutes called pasta"))
            assertEquals(words, timer("pasta"), read(words))
        assertEquals(timer("extra"), read("Set a timer for five minutes called extra"))
        for (words in listOf("Add another 5 minutes to my timer", "Extend my timer by five minutes",
            "Set another timer for 5 minutes tomorrow", "Set another timer for 5 minutes and stop the old one"))
            assertNull(words, read(words))
    }
}
