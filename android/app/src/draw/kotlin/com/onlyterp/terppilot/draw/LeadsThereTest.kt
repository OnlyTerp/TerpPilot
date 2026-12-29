package com.onlyterp.terppilot.draw

import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.runtime.*
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.*
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.ui.*
import com.onlyterp.terppilot.ui.Pages
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.*

/** Every result of the search opens at something that is there. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class LeadsThereTest {
    private val app get() = Terp.here

    @Composable private fun Show(ui: Pages, page: Page) = when (page) {
        Page.History -> HistoryPage(ui); Page.Routines -> RoutinesPage(ui); Page.Thinking -> ThinkingPage(ui); Page.Server -> ServerPage(ui); Page.Provider -> ProviderPage(ui)
        Page.Claude -> ClaudePage(ui); Page.Voice -> VoicePage(ui); Page.EarsServer -> EarsServerPage(ui); Page.VoiceServer -> VoiceServerPage(ui); Page.Bubble -> BubblePage(ui)
        Page.Asking -> AskingPage(ui); Page.Private -> PrivatePage(ui); Page.Appearance -> AppearancePage(ui); Page.Language -> LanguagePage(ui); Page.Widgets -> WidgetsPage(ui)
        Page.Memory -> MemoryPage(ui); Page.Storage -> StoragePage(ui); Page.Leaves -> LeavesPage(ui); Page.Permissions -> PermissionsPage(ui); Page.Help -> HelpPage(ui); Page.Sayings -> SayingsPage(ui)
        else -> error("$page is not in the search")
    }

    /** A row that is found takes the focus. The field of a key hides that, but like all of them it lets go of the ring after two seconds. */
    private fun lost(): List<String> {
        Stage.clock(); Stage.set(Look(dpi = 160))
        val control = Robolectric.buildActivity(ComponentActivity::class.java).setup()
        var ui: Pages? = null
        var round by mutableIntStateOf(-1)
        control.get().setContent { key(round) { if (round >= 0) {
            val scope = rememberCoroutineScope()
            val pages = remember { Pages(app, mutableStateOf(listOf(Place(Page.Home).toString())), scope).also { it.openResult(settingsIndex[round], "", 0); ui = it } }
            Dressed { PagesView(pages) { Show(pages, it.page) } }
        } } }
        fun focused() = control.get().window.decorView.all().filterIsInstance<ViewRootForTest>().any { root -> root.semanticsOwner.getAllSemanticsNodes(false).any { it.config.getOrNull(SemanticsProperties.Focused) == true } }
        // These open a page from its top.
        return settingsIndex.indices.filter { settingsIndex[it].id !in setOf("widgets.overview", "routines.list", "language.speech") }.filter { i ->
            val before = ui; round = i
            val end = System.nanoTime() + 5_000_000_000
            var there = false
            while (!there && System.nanoTime() < end) {
                Stage.settle(true); Stage.shot(control.get().window.decorView).recycle()
                there = ui !== before && (focused() || ui!!.ring.isEmpty())
            }
            !there
        }.map { settingsIndex[it].id }.also { control.pause().stop().destroy(); Stage.settle() }
    }

    @Test fun onAPhoneWithNothingSetUp() {
        app.settings.all = Settings.All(welcomed = true, nearEars = true)
        assertEquals(emptyList<String>(), lost())
    }

    @Test fun onAPhoneWithEverything() {
        app.settings.all = Settings.All(welcomed = true, nearEars = false, earsAddress = "https://speech.example.com/v1", brain = Settings.BrainKind.ADDRESS, address = "https://models.example.com/v1", model = "small-model", speaks = true)
        app.javaClass.getDeclaredField("keys").apply { isAccessible = true }.set(app, object : Keys { override fun get(name: String): String? = null; override fun set(name: String, key: String?) = Unit })
        repeat(30) { app.history.add(History.Entry(System.currentTimeMillis() - it, "What time is it?", Status.DONE, "It is nine.", emptyList())) }
        repeat(12) { app.routines.save(Routines.Routine("Morning check $it", listOf("Check my battery"))) }
        Notes(app.store).add("The bike is green.")
        assertEquals(emptyList<String>(), lost())
    }

    /** The list of the past stays where it was, but not for whoever looks for something at its top. */
    @Test fun clearHistoryIsInSightAfterScrolling() {
        Stage.clock(); Stage.set(Look(dpi = 160))
        app.settings.all = Settings.All(welcomed = true)
        repeat(60) { app.history.add(History.Entry(System.currentTimeMillis() - it, "What time is it?", Status.DONE, "It is nine.", emptyList())) }
        val it = Acting.page(Page.History)
        with(it) {
            nodes().first { SemanticsActions.ScrollToIndex in it.config }.config[SemanticsActions.ScrollToIndex].action!!(40); settle()
            assertNull(says(S.lists_search))
            tap(S.settings); tap(S.settings_search)
            type(app.getString(S.settings_history_clear)); tap(S.settings_history_clear); settle()
            wait(S.lists_search)
            assertTrue(button(app.getString(S.lists_clear)).boundsInWindow.height >= 48)
            close()
        }
    }
}
