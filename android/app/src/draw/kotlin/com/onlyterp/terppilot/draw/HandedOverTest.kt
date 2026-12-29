package com.onlyterp.terppilot.draw

import android.content.Intent
import androidx.compose.ui.semantics.getOrNull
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
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread

/** What one page, a widget or a notification hands to another page has to arrive there. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class HandedOverTest {
    private val app get() = Terp.here
    private val at = System.currentTimeMillis()
    private val said = "Text Tom that I’m running late"

    private fun at(page: Page, what: String = "", act: Acting<*>.() -> Unit) {
        val it = Acting.page(page, what)
        try { it.act() } finally { it.close() }
    }

    /** One test: Compose has one dispatcher for the whole process. */
    @Test fun everyValueArrives() {
        Stage.set(Look(dpi = 160))
        app.settings.all = Settings.All(welcomed = true)
        app.history.add(History.Entry(at, said, Status.DONE, "Sent.", emptyList()))
        app.routines.save(Routines.Routine("Morning check", listOf("Check my battery")))

        at(Page.Request, "$at") {
            wait(said)
            tap(S.lists_again)
            assertEquals("from History", listOf(said), typed())
            turn()
            assertEquals("and it stays", listOf(said), typed())
        }
        at(Page.Sayings) {
            val first = nodes().first { androidx.compose.ui.semantics.SemanticsActions.OnClick in it.config && it.texts().any { text -> text.length > 12 } }
            val words = first.texts().first { it.length > 12 }
            first.config[androidx.compose.ui.semantics.SemanticsActions.OnClick].action!!(); settle()
            assertEquals("from the things to say", 1, typed().size)
            assertTrue("$words, ${typed()}", typed().single().isNotBlank())
        }
        at(Page.Routine, "Morning check") {
            wait("Morning check")
            tap(S.lists_change)
            assertEquals("Morning check", typed().first())
        }
        at(Page.RoutineEdit, "Morning check") { assertEquals(listOf("Morning check", "Check my battery"), typed()) }
        at(Page.WidgetPrivacy, "Routines") { wait(S.widgets_routines_title) }
        at(Page.Language, "speak") { wait(S.look_search) }
        at(Page.Setup, "2") { assertNotNull(says(S.setup_talk) ?: texts().firstOrNull { it.isNotBlank() }) }
        at(Page.Home, "words of another app") { assertTrue("nobody else writes into the field", typed().none { it.isNotBlank() }) }

        // Without an address the server page has no switch for pictures yet. The search leads to what comes first there.
        at(Page.Settings) {
            tap(S.settings_search)
            type(app.getString(S.settings_server_pictures))
            tap(S.settings_server_pictures)
            assertEquals("the address", true, fields().first().config.getOrNull(androidx.compose.ui.semantics.SemanticsProperties.Focused))
        }

        // A widget asks for a page while something is being written down.
        at(Page.Request, "$at") {
            wait(said)
            val free = CountDownLatch(1)
            val held = CountDownLatch(1)
            val slow = thread { synchronized(app) { held.countDown(); free.await(20, TimeUnit.SECONDS) } }
            held.await()
            button(app.getString(S.lists_delete_one)).config[androidx.compose.ui.semantics.SemanticsActions.OnClick].action!!()
            Stage.settle()
            control.newIntent(Intent().putExtra(MainActivity.PAGE, "Routine").putExtra(MainActivity.WHAT, "Morning check"))
            Stage.settle()
            assertNotNull("still being written down", says(said))
            free.countDown(); slow.join()
            settle()
            wait(S.lists_change)
        }
    }

    private fun androidx.compose.ui.semantics.SemanticsNode.texts(): List<String> =
        config.getOrNull(androidx.compose.ui.semantics.SemanticsProperties.Text).orEmpty().map { it.text } + children.flatMap { it.texts() }
}
