package com.onlyterp.terppilot.voice

import android.media.AudioManager
import org.junit.Assert.*
import org.junit.Test

class ListeningTest {
    @Test fun `turning the screen starts once and closes the newest window`() {
        val press = Press<String, Any>(1)
        val started = mutableListOf<String>()
        assertTrue(press.shown("upright") { started.add(it) })
        assertTrue(press.shown("sideways") { started.add(it) })
        assertEquals(listOf("upright"), started)
        assertEquals("sideways", press.window?.get())
        press.ready.complete(this)
        assertFalse(press.shown("upright again") { started.add(it) })
        assertEquals(1, started.size)
    }

    @Test fun `only a phone call that begins now ends listening`() {
        val none = AudioManager.MODE_NORMAL
        assertTrue(rang(none, AudioManager.MODE_RINGTONE))
        assertTrue(rang(none, AudioManager.MODE_IN_CALL))
        assertFalse(rang(none, none))
        assertFalse(rang(none, AudioManager.MODE_IN_COMMUNICATION))
        assertFalse(rang(AudioManager.MODE_IN_CALL, AudioManager.MODE_IN_CALL))
        assertFalse(rang(AudioManager.MODE_RINGTONE, AudioManager.MODE_IN_CALL))
    }
}
