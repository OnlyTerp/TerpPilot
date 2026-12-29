package com.onlyterp.terppilot.voice

import org.junit.Assert.*
import org.junit.Test

class PauseTest {
    /** Seconds until it is done, or null. */
    private fun Pause.hear(seconds: Double, level: (Int) -> Float): Double? {
        repeat((seconds * frames).toInt()) {
            add(level(it))
            if (done) return (it + 1.0) / frames
        }
        return null
    }

    // Syllables four times a second. The noise varies by a tenth, always in the same way.
    private fun voice(loud: Float) = { at: Int -> loud * floatArrayOf(0.3f, 0.8f, 1f, 0.9f, 0.6f, 0.15f)[at % 6] }
    private fun noise(loud: Float) = { at: Int -> loud * (1 + 0.1f * ((at * 7 % 11) / 5f - 1)) }

    @Test fun `a breath is shorter than the end of speech`() {
        val pause = Pause()
        assertNull(pause.hear(7.0, noise(0.001f)))
        assertFalse(pause.heard)
        assertNull(pause.hear(1.0, voice(0.2f)))
        assertTrue(pause.heard)
        assertNull(pause.hear(1.2, noise(0.001f)))
        assertNull(pause.hear(1.0, voice(0.2f)))
        assertEquals(1.5, pause.hear(3.0, noise(0.001f))!!, 0.1)
        assertTrue(pause.heard)
    }

    @Test fun `nobody spoke`() {
        for (room in listOf(0f, 0.002f, 0.03f)) {
            val pause = Pause()
            assertEquals(8.0, pause.hear(9.0, noise(room))!!, 0.05)
            assertFalse(pause.heard)
        }
    }

    @Test fun `the end is found beside a fan too`() {
        val pause = Pause()
        pause.hear(0.5, noise(0.02f))
        assertNull(pause.hear(2.0) { voice(0.12f)(it) + 0.02f })
        assertTrue(pause.heard)
        assertEquals(1.5, pause.hear(5.0, noise(0.02f))!!, 0.1)
    }

    @Test fun `a quiet microphone hears and a bump on the table is nobody`() {
        val soft = Pause()
        soft.hear(0.4, noise(0.001f))
        soft.hear(1.0, voice(0.011f))
        assertTrue(soft.heard)
        val bump = Pause()
        bump.hear(1.0, noise(0.001f))
        bump.add(0.4f)
        bump.add(0.2f)
        bump.hear(1.0, noise(0.001f))
        assertFalse(bump.heard)
    }

    @Test fun `one word right after the press counts`() {
        val tapped = Pause()
        repeat(8) { tapped.add(0.1f) }
        assertTrue(tapped.loud)
        assertEquals(1.5, tapped.hear(3.0, noise(0.001f))!!, 0.05)
        assertTrue(tapped.heard)
    }

    @Test fun `somebody who gets softer without a gap is not cut off`() {
        val pause = Pause()
        pause.hear(0.3, noise(0.002f))
        assertNull(pause.hear(12.0) { 0.1f - 0.045f * it / (12 * frames) })
        assertTrue(pause.heard)
    }

    @Test fun `a constant offset of the microphone is no loudness`() {
        assertEquals(0f, loudness(ShortArray(640) { 3000 }), 0f)
        assertEquals(0.1f, loudness(ShortArray(640) { (3000 + if (it % 2 == 0) 3277 else -3277).toShort() }), 0.001f)
    }
}
