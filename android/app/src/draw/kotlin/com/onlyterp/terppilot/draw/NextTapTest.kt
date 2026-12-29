package com.onlyterp.terppilot.draw

import android.app.Application
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.ui.CONNECT
import com.onlyterp.terppilot.ui.Page
import com.onlyterp.terppilot.ui.READY
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.Closed
import terp.core.History
import terp.core.Settings
import terp.core.Status

/** Somebody who does what the page says and taps what is green. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class NextTapTest {
    private val app get() = Terp.here
    @Before fun ready() { Stage.clock(); Stage.set(Look(412, 1600, dpi = 160)); Stage.connected(false); app.settings.all = Settings.All() }

    private fun Acting<*>.high(id: Int) = button(app.getString(id)).positionInRoot.y

    /** Nothing moves before they are here again, or a double tap would answer for them. */
    @Test fun afterAndroidTheAnswerComesFirst() {
        for ((help, open, answer) in listOf(Triple(2, S.setup_open_access, S.setup_blocked_saw), Triple(3, S.setup_open_info, S.setup_blocked_allowed))) for (ends in listOf(false, true)) {
            app.look.change { it.copy(step = CONNECT + 10 * help) }
            val page = Acting.page(Page.Setup)
            with(page) {
                assertTrue(high(open) < high(answer))
                tap(open)
                assertNotNull(shadowOf(app as Application).nextStartedActivity)
                assertTrue("still leaving", high(open) < high(answer))
                if (ends) ended() else { control.pause().stop(); control.start().resume() }
                settle(12)
                assertTrue("$help $ends", high(answer) < high(open))
                turn()
                assertTrue("turned", high(answer) < high(open))
                tap(answer); settle()
                assertNull("the next step", says(answer))
                close()
            }
        }
    }

    @Test fun onlyWhatCameFromAFileAsksForTheProtection() {
        val packages = shadowOf(app.packageManager)
        for ((installer, there) in listOf("com.google.android.packageinstaller" to true, "com.android.vending" to false)) {
            packages.setInstallSourceInfo(app.packageName, installer, installer)
            app.look.change { it.copy(step = READY) }
            val page = Acting.page(Page.Setup)
            with(page) {
                assertEquals(installer, there, says(S.setup_ready_protect) != null)
                if (there) { tap(S.setup_ready_protect); wait(S.setup_install_galaxy); back(); wait(S.setup_ready_go) }
                assertNotNull(says(S.setup_ready_private))
                tap(S.settings_asking_private); wait(S.lists_private_empty)
                app.closed.add(Closed.Shut("Bank", "example.bank"))
                back(); wait(S.setup_ready_go)
                assertNull("one is private now", says(S.setup_ready_private))
                close()
            }
            app.closed.remove("Bank")
        }
        packages.setInstallSourceInfo(app.packageName, null, null)
    }

    @Test fun historyIsClearedWithoutTurningItOff() {
        app.settings.all = Settings.All(welcomed = true)
        app.history.clear()
        fun open() = Acting.page(Page.Storage)
        open().run { settle(); assertNull("nothing to clear", says(S.lists_clear)); close() }
        app.history.add(History.Entry(System.currentTimeMillis(), "What time is it?", Status.DONE, "It is nine.", emptyList()))
        open().run {
            tap(S.lists_clear); tap(S.lists_keep)
            assertEquals(1, app.history.all.size)
            tap(S.lists_clear); tap(S.lists_delete); settle(6)
            assertTrue(app.history.all.isEmpty())
            assertEquals(30, app.settings.all.historyDays)
            assertNull(says(S.lists_clear))
            close()
        }
    }

    @Test fun hearingLeadsToTheMicrophone() {
        app.settings.all = Settings.All(welcomed = true)
        Acting.page(Page.Voice).run {
            tap(S.settings_permissions_microphone)
            wait(S.leaves_allows)
            close()
        }
    }
}
