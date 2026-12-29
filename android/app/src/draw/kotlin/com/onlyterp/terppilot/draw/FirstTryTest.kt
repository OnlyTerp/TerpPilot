package com.onlyterp.terppilot.draw

import android.Manifest.permission.RECORD_AUDIO
import android.app.Application
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.*
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.ui.*
import kotlinx.coroutines.flow.MutableStateFlow
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowSpeechRecognizer
import terp.core.*

/** The first start: it practises its own example, and points at nothing that isn't there. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class FirstTryTest {
    private val app get() = Terp.here

    @Test fun practiceNeverRunsARoutineOfTheirs() {
        Stage.clock(); Stage.set(Look(dpi = 160))
        // Without the service it is a sum.
        @Suppress("UNCHECKED_CAST") (Hands::class.java.getDeclaredField("connection").apply { isAccessible = true }.get(null) as MutableStateFlow<Boolean>).value = false
        app.settings.all = Settings.All(welcomed = true)
        app.routines.save(Routines.Routine(app.getString(S.setup_try_sum), listOf("What is 2 plus 2?")))
        app.look.change { it.copy(step = At(4).code) }
        val it = Acting.page(Page.Setup)
        with(it) {
            assertNull(app.session.routines)
            tap(S.setup_try_do)
            for (n in 1..12) if (texts().none { "391" in it }) settle(1)
            assertTrue(texts().toString(), texts().any { "391" in it })
            assertEquals(listOf(app.getString(S.setup_try_sum)), app.history.all.map { it.said })
            tap(S.setup_continue)
            assertNotNull("after it they are back", app.session.routines)
            close()
        }
    }

    @Test fun theLastPageOnlyPromisesTalkingWhereItWorks() {
        Stage.clock()
        app.settings.all = Settings.All(welcomed = false)
        val phone = shadowOf(app as Application)
        try {
            for (language in listOf("en", "de", "ar")) for (what in listOf("talks", "said no", "cannot hear", "switched off by Android")) {
                Stage.set(Look(dpi = 160, language = language))
                if (what == "said no") phone.denyPermissions(RECORD_AUDIO) else phone.grantPermissions(RECORD_AUDIO)
                ShadowSpeechRecognizer.setIsOnDeviceRecognitionAvailable(what != "cannot hear")
                Stage.switchedOff(what == "switched off by Android")
                app.look.change { it.copy(step = At(READY).code) }
                val page = Acting.page(Page.Setup)
                try {
                    val (both, asks) = listOf(S.setup_ready_bar_more, S.widgets_ask_about).map { page.control.get().getString(it) }
                    val texts = page.texts()
                    assertEquals("$language, $what: $texts", what == "talks", both in texts)
                    assertEquals("$language, $what: $texts", what != "talks", asks in texts)
                } finally { page.close() }
            }
        } finally { Stage.switchedOff(false); phone.denyPermissions(RECORD_AUDIO) }
    }

    private fun texts(name: String, look: terp.core.Look.All = terp.core.Look.All(), speech: Boolean = true): Set<String> {
        val scene = scenes.single { it.name == name }
        val all = mutableSetOf<String>()
        Stage.draw(Scene(name, scene.page, settings = scene.settings, look = look.copy(step = scene.look.step), alone = scene.alone, fill = { ShadowSpeechRecognizer.setIsOnDeviceRecognitionAvailable(speech) }), Look(dpi = 160)) { roots ->
            all += roots.flatMap { it.all() }.filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(false) }.flatMap { it.config.getOrNull(SemanticsProperties.Text).orEmpty() }.map { it.text }
        }.run { first.recycle(); whole?.recycle() }
        return all
    }
    private fun Set<String>.has(id: Int) = app.getString(id) in this

    @Test fun nothingInvitesToABubbleThatIsNotThere() {
        // The page about talking puts it away.
        for (page in listOf("SetupTalkYes", "SetupTalkNo")) assertEquals(page, emptyList<String>(), texts(page).filter { "bubble" in it })
        val hidden = listOf(terp.core.Look.All(showBubble = false), terp.core.Look.All(away = System.currentTimeMillis() + 3_000_000))
        assertTrue(texts("SetupConnected").has(S.setup_connected_bubble))
        assertTrue(texts("SetupTry").has(S.setup_try_say))
        for (look in hidden) {
            val connected = texts("SetupConnected", look)
            assertTrue(connected.has(S.setup_connected) && !connected.has(S.setup_connected_bubble))
            val tried = texts("SetupTry", look)
            assertTrue("$tried", tried.has(S.setup_try_do) && tried.none { "bubble" in it })
        }
    }

    @Test fun whoCannotTalkTypes() {
        val tried = texts("SetupTry", speech = false)
        assertTrue("$tried", tried.has(S.setup_try_do) && !tried.has(S.setup_try_say))
    }
}
