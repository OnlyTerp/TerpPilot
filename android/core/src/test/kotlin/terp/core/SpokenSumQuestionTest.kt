package terp.core

import org.junit.Assert.*
import org.junit.Test

class SpokenSumQuestionTest {
    private fun read(text: String) = Reflexes.read(text, null, emptyList())

    @Test fun includeTheVerbAtTheEndOfTheQuestion() {
        assertEquals(Move.Tell("391"), read("What does 17 times 23 equal?"))
        assertEquals(Move.Tell("5"), read("What does two plus three make?"))
        assertEquals(Move.Tell("25"), read("Tell me what does 100 divided by 4 come to?"))
        assertEquals(Move.Tell("12"), read("What does 15 percent of 80 equal?"))
    }

    @Test fun excludeMeaningsAndExtraInstructions() {
        for (words in listOf("What does 10-4 mean?", "What does 10-4?", "What does two plus three make in euros?",
            "What does 17 times 23 equal and text Alex?", "What does add 2 and 3 equal?", "What does 2 + 3 times 4 equal?",
            "What does 6 divided by 0 equal?"))
            assertNull(words, read(words))
        assertEquals(Move.Tell("5"), read("Add two and three"))
        assertEquals(Move.Tell("6"), read("What is 10-4?"))
    }
}
