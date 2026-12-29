package com.onlyterp.terppilot.voice

import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Test

class WakePhraseTest {
    @Test fun aWholePhraseOnly() {
        for (words in listOf("Hey Terp", "hey, Terp!", "HEY TURP.", "  Hey   Terp  ")) assertTrue(words, wakePhrase(words))
        for (words in listOf("", "Terp", "Hey", "Hey Terry", "Say hey Terp", "hey Terp turn on the lights",
                "Hey Terp yes", "They terp", "Hey Terp hey Terp", "Hey Terp. Send it!")) assertFalse(words, wakePhrase(words))
    }
    @Test fun onlyFinalLocalWordsCanWakeAndOnlyOneCommandFollows() = runBlocking {
        val results = listOf("other words", "Hey Terp", "another").iterator()
        assertTrue(awaitWake({ true }) { results.next() })
        assertEquals("another", results.next())
    }
    @Test fun noListeningAfterStopAndNoLateResult() = runBlocking {
        assertFalse(awaitWake({ false }) { error("not armed") })
        var active = true
        assertFalse(awaitWake({ active }) { active = false; "Hey Terp" })
        assertFalse(awaitWake({ true }, timeout = 25) { awaitCancellation() })
    }
}
