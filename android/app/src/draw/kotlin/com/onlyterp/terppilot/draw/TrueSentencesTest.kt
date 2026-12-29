package com.onlyterp.terppilot.draw

import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.*
import androidx.compose.ui.state.ToggleableState
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.ui.Page
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.*
import terp.core.brains.AddressProvider

/** Where requests go, what a private app hides, and how a question is answered: said as it is. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class TrueSentencesTest {
    private val app get() = Terp.here
    private fun at(page: Page, act: Acting<*>.() -> Unit) {
        val it = Acting.page(page)
        try { it.act() } finally { it.close() }
    }

    /** Without the marks that keep an address in its own direction. */
    private fun Acting<*>.plain() = texts().map { it.replace(Regex("[\u2066\u2069]"), "") }
    private fun draw(name: String, look: (List<SemanticsNode>) -> Unit) {
        Stage.clock()
        var once = false
        Stage.draw(scenes.single { it.name == name }, Look(dpi = 160)) { if (!once) { once = true; look(it.flatMap { root -> root.all() }.filterIsInstance<ViewRootForTest>().flatMap { root -> root.semanticsOwner.getAllSemanticsNodes(true) }) } }
        assertTrue(once)
    }

    @Test fun withoutAKeyNothingGoesOut() {
        Stage.set(Look(dpi = 160))
        Stage.clock()
        var key: String? = "made-up"
        app.javaClass.getDeclaredField("keys").apply { isAccessible = true }.set(app, object : Keys {
            override fun get(name: String) = key
            override fun set(name: String, key: String?) = Unit
        })
        val openai = AddressProvider.OPENAI
        app.settings.all = Settings.All(welcomed = true, brain = Settings.BrainKind.ADDRESS, address = openai.address, model = "example")
        val missing = app.getString(S.leaves_permission_action, openai.title, app.getString(S.brain_missing))
        for (page in listOf(Page.Settings, Page.Leaves, Page.Thinking)) at(page) {
            settle(6)
            assertFalse("$page: ${texts()}", texts().any { app.getString(S.brain_missing) in it })
        }
        key = null
        at(Page.Settings) {
            settle(6)
            assertTrue(plain().toString(), missing in plain() && app.getString(S.settings_sent, openai.title) !in plain())
        }
        at(Page.Leaves) {
            settle(6)
            assertTrue(plain().toString(), missing in plain() && app.getString(S.leaves_yes, openai.title) !in plain() && app.getString(S.leaves_key) !in plain())
            tap(S.leaves_requests)
            tap(S.brain_enter)
            wait(S.brain_provider)
            assertTrue("the field for the key", nodes().any { app.getString(S.brain_enter_key) in it.config.getOrNull(SemanticsProperties.ContentDescription)?.joinToString().orEmpty() })
        }
        at(Page.Thinking) {
            wait(S.brain_missing)
            tap(S.brain_enter)
            wait(S.brain_provider)
        }
    }

    @Test fun aPrivateAppStillHasItsSwitch() = draw("SettingsHide") { nodes ->
        val diary = nodes.single { app.getString(S.settings_hide_app, "Diary") in it.config.getOrNull(SemanticsProperties.ContentDescription).orEmpty() }
        assertEquals(ToggleableState.Off, diary.config[SemanticsProperties.ToggleableState])
        assertTrue(diary.config[SemanticsProperties.Text].any { it.text == app.getString(S.settings_private_hidden) })
        diary.config[SemanticsActions.OnClick].action!!()
        assertTrue("example.diary" in app.look.all.hidden)
    }

    /** Nothing listens before that button was tapped, not for a no either. */
    @Test fun anAnswerByVoiceBeginsWithItsButton() = assertTrue(app.getString(S.bubble_answer) in app.getString(S.settings_explain))

    /** A button can hide what it does. Asking first says so in full. */
    @Test fun theFirstPromiseIsNoGuarantee() = assertTrue("it knows" in app.getString(S.setup_promise_asks))

    @Test fun nobodyKnowsHowFarADownloadIs() = draw("MindPending") { nodes ->
        val texts = nodes.flatMap { it.config.getOrNull(SemanticsProperties.Text).orEmpty() }.map { it.text }
        assertTrue(texts.toString(), app.getString(S.brain_pending, "English") in texts && texts.none { "is downloading" in it })
    }
}
