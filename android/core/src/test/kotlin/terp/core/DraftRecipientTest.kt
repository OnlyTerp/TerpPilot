package terp.core

import org.junit.Assert.*
import org.junit.Test

class DraftRecipientTest {
    private fun read(words: String) =
        Reflexes.read("Draft an email to first@example.org subject $words", null, emptyList())

    @Test fun anotherRecipientIsNotPartOfTheDraftText() {
        for (words in listOf("Plan cc second@example.org body Hello", "Plan body Hello BCC: second@example.org",
            "Plan body Hello to second@example.org", "Plan body Cc second+work@example.org"))
            assertNull(words, read(words))
    }

    @Test fun aFormattedCopyAddressCannotBecomeVisibleMessageText() {
        for (text in listOf("Bcc: <second@example.org>", "CC : second@example.org",
            "Bcc Sam Lee <second@example.org>")) {
            assertNull(text, read("Plan body Hello $text"))
            assertNull(text, read("Plan $text body Hello"))
        }
    }

    @Test fun explicitLiteralContentStaysInItsField() {
        val email = Step("do" to "app", "kind" to "email", "to" to "first@example.org",
            "subject" to "Plan", "text" to "Hello cc second@example.org")
        assertEquals(Move.Do(listOf(email)), read("Plan body \"Hello cc second@example.org\""))
        assertTrue(read("Plan body Reply to the team") is Move.Do)
        assertTrue(read("Plan body Use 100 cc of water") is Move.Do)
    }
}
