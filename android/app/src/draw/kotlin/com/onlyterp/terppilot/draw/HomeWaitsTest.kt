package com.onlyterp.terppilot.draw

import android.Manifest
import android.app.Application
import android.media.AudioAttributes
import android.media.AudioManager
import android.view.accessibility.AccessibilityManager
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsProperties
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.ui.*
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.*
import terp.core.View.Mode

/** Words wait on Home while something else runs, its result is seen, and only what can be done stands there. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class HomeWaitsTest {
    private val app get() = Terp.here
    private val words = "Text Tom that I’m running late"
    private fun answer(text: String, run: Int) = View(Mode.DONE, "What time is it?", run = run, outcome = Outcome(Status.DONE, text))

    @Test fun nothingHidesAnythingElse() {
        Stage.set(Look(dpi = 160))
        app.settings.all = Settings.All(welcomed = true, nearEars = false, earsAddress = "http://192.168.1.20:9000/v1")
        shadowOf(app as Application).grantPermissions(Manifest.permission.RECORD_AUDIO)

        // A widget sends something while words stand in the field, and Home comes back with the answer.
        Acting.page(Page.Home).run {
            tap(S.home_type); type(words)
            control.pause().stop()
            Stage.now(View(Mode.WORKING, "What time is it?", run = 8)); Stage.settle()
            Stage.now(answer("It is nine.", 8)); Stage.settle()
            control.start().resume(); settle()
            wait("It is nine.")
            assertTrue("the field made room", fields().isEmpty())
            tap(S.home_type)
            assertEquals("and lost nothing", listOf(words), typed())
            turn()
            assertEquals("the same answer again hides nothing", listOf(words), typed())
            // The bubble does the same while Home is in front.
            Stage.now(View(Mode.WORKING, "What time is it?", run = 9)); settle()
            Stage.now(answer("It is ten.", 9)); settle()
            wait("It is ten.")
            assertTrue(fields().isEmpty())
            tap(S.home_type)
            assertEquals(listOf(words), typed())
            // Whoever answers still sees the question. It goes when the answer would not count as one any more.
            tap(S.cancel)
            for ((ago, there) in listOf(170_000L to true, 200_000L to false)) {
                Stage.now(View(Mode.DONE, "Set a timer", outcome = Outcome(Status.ASK, "How long?"), run = 9, finishedAt = System.currentTimeMillis() - ago)); settle()
                tap(S.home_type)
                assertEquals("$ago", there, fields().single().config[SemanticsProperties.ContentDescription].single() == "How long?")
                tap(S.cancel)
            }
            close()
        }

        // The screen went dark, or Android took the service away: both end it with a reset.
        app.history.add(History.Entry(System.currentTimeMillis(), "What time is it?", Status.DONE, "An older answer.", emptyList()))
        Acting.run()
        Acting.page(Page.Home).run {
            app.reset(); settle()
            wait(S.home_stopped)
            assertNull("not an older result", says("An older answer."))
            close()
        }
        app.session.dismiss()

        // With TalkBack it waits until nothing is read aloud any more. Until then there is nothing to be done with.
        val reader = shadowOf(app.getSystemService(AccessibilityManager::class.java))
        val sound = shadowOf(app.getSystemService(AudioManager::class.java))
        reader.setTouchExplorationEnabled(true)
        sound.setActivePlaybackConfigurationsFor(listOf(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANCE_ACCESSIBILITY).build()))
        try {
            Acting.page(Page.Home).run {
                fun press(name: Int) { button(app.getString(name)).config[SemanticsActions.OnClick].action!!(); settle(1) }
                press(S.home_talk)
                wait(S.cancel)
                assertTrue("nobody listens yet", app.ears.waiting.value && !app.ears.opened.value)
                assertNull(says(S.done))
                press(S.cancel)
                settle()
                assertNotNull(says(S.home_talk))
                assertEquals(Mode.IDLE, app.session.view.value.mode)
                Stage.now(View(Mode.LISTENING)); settle()
                assertNotNull(says(S.done)); assertNotNull(says(S.cancel))
                Stage.now(View()); settle()
                close()
            }
        } finally { reader.setTouchExplorationEnabled(false); sound.setActivePlaybackConfigurationsFor(emptyList()) }
    }
}
