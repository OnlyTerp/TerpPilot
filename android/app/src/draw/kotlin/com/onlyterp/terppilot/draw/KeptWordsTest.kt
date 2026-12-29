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

/** Nothing typed gets lost while nobody left the page, and after Android ended the app it says so. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class KeptWordsTest {
    private val app get() = Terp.here
    private fun at(page: Page, what: String = "", act: Acting<*>.() -> Unit) {
        val it = Acting.page(page, what)
        try { it.act() } finally { it.close() }
    }
    private fun Acting<*>.menu() {
        tap(S.menu)
        wait(S.close)
        assertTrue("the page behind the menu can’t be reached", fields().isEmpty())
    }

    @Test fun wordsStay() {
        // So large that the four places are in a menu.
        Stage.set(Look(360, 1600, dpi = 160, text = 2f))
        app.settings.all = Settings.All(welcomed = true)
        app.routines.save(Routines.Routine("Morning check", listOf("Check my battery")))
        val lost = app.getString(S.typed_lost)

        at(Page.RoutineEdit, "Morning check") {
            type("Early check")
            menu(); tap(S.close)
            assertEquals(listOf("Early check", "Check my battery"), typed())
            menu(); back()
            assertEquals("Back only closes the menu", listOf("Early check", "Check my battery"), typed())
            turn()
            assertEquals("Early check", typed().first())
            assertNull("nothing is lost by turning", says(lost))
            ended()
            assertEquals("Morning check", typed().first())
            wait(lost)
            ended()
            assertNull("only once", says(lost))
        }
        at(Page.Server) {
            type("http://192.168.1.20:8080/v1")
            settle()
            menu(); tap(S.close)
            assertEquals("http://192.168.1.20:8080/v1", typed().first())
            turn()
            assertEquals("http://192.168.1.20:8080/v1", typed().first())
            ended()
            assertEquals("", typed().first())
            wait(lost)
        }
        // What is chosen counts like what is typed.
        val usual = app.settings.all
        app.settings.all = usual.copy(brain = Settings.BrainKind.ADDRESS, address = "http://192.168.1.20:8080/v1", model = "small-model")
        at(Page.Server) {
            ended()
            assertNull("nothing was changed", says(lost))
            tap(S.brain_sees)
            ended()
            wait(lost)
        }
        app.settings.all = usual
        at(Page.Provider) {
            ended()
            assertNull("nothing was changed", says(lost))
            tap("OpenRouter")
            ended()
            wait(lost)
        }
        at(Page.EarsServer) {
            type("http://192.168.1.20:9000/v1")
            menu(); tap(S.close)
            assertEquals("http://192.168.1.20:9000/v1", typed().first())
            ended()
            wait(lost)
        }
        for (page in listOf(Page.AddPrivate, Page.HideIn)) at(page) {
            type("bank")
            menu(); tap(S.close)
            assertEquals("$page", "bank", typed().first())
        }
        at(Page.Private) {
            type("mybank.com")
            menu(); tap(S.close)
            assertEquals("mybank.com", typed().first())
            // Left on purpose.
            back()
            ended()
            assertNull(says(lost))
        }
        // The way back to a search survives turning the phone.
        at(Page.Settings) {
            tap(S.settings_search)
            type("sounds")
            tap(S.settings_voice_sounds)
            turn()
            back()
            assertEquals(listOf("sounds"), typed())
        }
    }
}
