package com.onlyterp.terppilot.services

import android.media.AudioManager
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import terp.core.Trouble
import terp.core.Unsure

class ControlsTest {
    private class FakeRinger(var mode: Int, var granted: Boolean) {
        var writes = 0
        var askedPolicy = 0
        var undo: (suspend () -> Unit)? = null

        suspend fun run(act: String): String = changeRinger(
            act = act,
            policyGranted = { granted },
            requestPolicy = {
                askedPolicy++
                throw Unsure("In Settings, allow Do Not Disturb access for TerpPilot, then ask again.")
            },
            readMode = { mode },
            writeMode = { next ->
                writes++
                mode = next
            },
            apply = { before, target, _, read, write ->
                if (before != target) {
                    if (read() != before) throw Trouble("The setting changed, so I left it alone.")
                    write(target)
                    undo = {
                        if (read() != target) throw Trouble("The setting changed, so I left it alone.")
                        write(before)
                    }
                }
            }
        ).toString()
    }

    @Test fun `vibrate and ring work without Do Not Disturb access and restore on undo`() {
        runBlocking {
            val ringer = FakeRinger(AudioManager.RINGER_MODE_NORMAL, granted = false)
            assertEquals("The phone is on vibrate.", ringer.run("vibrate"))
            assertEquals(AudioManager.RINGER_MODE_VIBRATE, ringer.mode)
            assertEquals(0, ringer.askedPolicy)
            assertEquals(1, ringer.writes)
            ringer.undo!!.invoke()
            assertEquals(AudioManager.RINGER_MODE_NORMAL, ringer.mode)

            // Switching from vibrate back to normal ring needs no DND policy access.
            ringer.mode = AudioManager.RINGER_MODE_VIBRATE
            assertEquals("The ringer is on.", ringer.run("ring"))
            assertEquals(AudioManager.RINGER_MODE_NORMAL, ringer.mode)
            assertEquals(0, ringer.askedPolicy)
        }
    }

    @Test fun `silent mode requires Do Not Disturb access both entering and leaving`() {
        runBlocking {
            val denied = FakeRinger(AudioManager.RINGER_MODE_NORMAL, granted = false)
            assertThrows(Unsure::class.java) { runBlocking { denied.run("silent") } }
            assertEquals(1, denied.askedPolicy)
            assertEquals(0, denied.writes)
            assertEquals(AudioManager.RINGER_MODE_NORMAL, denied.mode)

            val leavingDenied = FakeRinger(AudioManager.RINGER_MODE_SILENT, granted = false)
            for (act in listOf("ring", "vibrate")) {
                assertThrows(Unsure::class.java) { runBlocking { leavingDenied.run(act) } }
            }
            assertEquals(2, leavingDenied.askedPolicy)
            assertEquals(0, leavingDenied.writes)
            assertEquals(AudioManager.RINGER_MODE_SILENT, leavingDenied.mode)

            val allowed = FakeRinger(AudioManager.RINGER_MODE_NORMAL, granted = true)
            assertEquals("The phone is on silent.", allowed.run("silent"))
            assertEquals(AudioManager.RINGER_MODE_SILENT, allowed.mode)
            assertEquals(0, allowed.askedPolicy)
            allowed.undo!!.invoke()
            assertEquals(AudioManager.RINGER_MODE_NORMAL, allowed.mode)
        }
    }

    @Test fun `already set mode is a no op and unreadable mode or external edit fails cleanly`() {
        runBlocking {
            val same = FakeRinger(AudioManager.RINGER_MODE_VIBRATE, granted = false)
            assertEquals("The phone is on vibrate.", same.run("vibrate"))
            assertEquals(0, same.writes)
            assertNull(same.undo)

            val unreadable = FakeRinger(-1, granted = true)
            assertThrows(Trouble::class.java) { runBlocking { unreadable.run("vibrate") } }
            assertThrows(Trouble::class.java) { runBlocking { same.run("unknown") } }

            val changed = FakeRinger(AudioManager.RINGER_MODE_NORMAL, granted = true)
            changed.run("vibrate")
            changed.mode = AudioManager.RINGER_MODE_SILENT
            assertThrows(Trouble::class.java) { runBlocking { changed.undo!!.invoke() } }
        }
    }
}
