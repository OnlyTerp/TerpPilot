package com.onlyterp.terppilot.voice

import android.media.AudioManager
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.Down
import terp.core.Line
import com.onlyterp.terppilot.services.PhoneText

class AloudTest {
    private fun why(block: suspend () -> Unit): String? = runBlocking {
        withTimeout(3000) { try { block(); null } catch (error: Down) { error.message } }
    }

    @Test fun `nothing is said during a call and a call cuts the sentence`() {
        var said = false
        assertEquals("You are on a call, so I did not read this aloud.", why { until(CompletableDeferred(), { true }) { said = true } })
        assertFalse(said)
        var call = false
        var closed = false
        // A cut off question has to end in an error, or it would count as read.
        assertEquals("You are on a call, so I did not read this aloud.", why {
            until(CompletableDeferred(), { call }) { try { call = true; awaitCancellation() } finally { closed = true } }
        })
        assertTrue(closed)
        assertNull(why { until(CompletableDeferred(), { false }) { delay(500); said = true } })
        assertTrue(said)
    }

    @Test fun `headphones that go stop the voice`() {
        val gone = CompletableDeferred<Line>()
        assertEquals("Your headphones were disconnected, so I stopped reading aloud.", why {
            until(gone, { false }) { gone.complete(Line(PhoneText.UNPLUGGED)); awaitCancellation() }
        })
    }

    @Test fun `the same mistake of the caller is passed on`() {
        assertEquals("no voice", why { until(CompletableDeferred(), { false }) { throw Down("no voice") } })
    }

    @Test fun `an alarm or a ring takes the sound but music and a ping do not`() {
        assertNotNull(quietFor(AudioManager.AUDIOFOCUS_LOSS_TRANSIENT))
        for (change in listOf(AudioManager.AUDIOFOCUS_LOSS, AudioManager.AUDIOFOCUS_LOSS_TRANSIENT_CAN_DUCK,
                AudioManager.AUDIOFOCUS_GAIN)) assertNull(quietFor(change))
        for (mode in listOf(AudioManager.MODE_RINGTONE, AudioManager.MODE_IN_CALL, AudioManager.MODE_IN_COMMUNICATION))
            assertTrue(calling(mode))
        assertFalse(calling(AudioManager.MODE_NORMAL))
    }

    @Test fun `a player or an engine that dies does not hold the next request`() {
        assertNotNull(why { drain(100, patience = 100) { 40 } })
        var at = 0
        assertNull(why { drain(100, patience = 100) { at += 2; at } })
        assertNotNull(why { finished(CompletableDeferred(), look = 10) { false } })
        assertNull(why {
            val done = CompletableDeferred<Unit>()
            runBlocking {
                launch { delay(300); done.complete(Unit) }
                finished(done, look = 10) { true }
            }
        })
    }
}
