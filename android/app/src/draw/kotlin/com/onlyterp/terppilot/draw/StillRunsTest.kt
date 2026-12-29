package com.onlyterp.terppilot.draw

import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.ui.*
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.*
import terp.core.View.Mode

/** What ends a request that runs, and what Home says then. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class StillRunsTest {
    private val app get() = Terp.here
    private val mode get() = app.session.view.value.mode
    private fun at(page: Page, what: String = "", act: Acting<*>.() -> Unit) {
        Acting.run()
        val it = Acting.page(page, what)
        try { it.act() } finally { it.close(); Acting.run(false) }
    }

    @Test fun onlyWhatItReliesOnEndsIt() {
        Stage.set(Look(dpi = 160))
        app.settings.all = Settings.All(welcomed = true)
        app.history.add(History.Entry(System.currentTimeMillis(), "What time is it?", Status.DONE, "An older answer.", emptyList()))
        app.closed.add(Closed.Shut("example.com"))

        at(Page.RoutineEdit) {
            type("Early check"); type("Check my battery", 1)
            tap(S.lists_save)
            assertEquals("Early check", app.routines.all.single().name)
            assertEquals("a routine is no part of it", Mode.WORKING, mode)
        }
        at(Page.Routine, "Early check") {
            tap(S.lists_delete); settle()
            tap(S.lists_delete)
            assertEquals(Mode.WORKING, mode)
        }
        at(Page.Private) {
            tap(S.lists_remove); tap(S.lists_allow)
            assertTrue(app.closed.all.isEmpty())
            assertEquals("it relied on the private list", Status.STOPPED, app.session.view.value.outcome?.status)
            tap(S.home)
            wait(S.home_stopped)
            assertNull("not an older result", says("An older answer."))
        }
        at(Page.Voice) {
            tap(S.brain_aloud)
            assertEquals("settings", Status.STOPPED, app.session.view.value.outcome?.status)
        }
        // Without one nothing was stopped.
        Acting.run(false)
        val it = Acting.page(Page.Voice)
        it.tap(S.brain_aloud)
        assertEquals(Mode.IDLE, mode)
        it.close()
    }
}
