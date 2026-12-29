package com.onlyterp.terppilot.draw

import android.appwidget.AppWidgetManager
import android.graphics.Insets
import android.os.UserManager
import android.view.KeyEvent
import android.view.WindowInsets
import android.view.accessibility.AccessibilityManager
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.state.ToggleableState
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.ui.*
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.*

/** What somebody finds when they come back to a page, and what "Undo" brings back. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class ComesBackTest {
    private val app get() = Terp.here
    private val wide = Look(1100, 1600, dpi = 160)
    @Before fun ready() { Stage.clock(); Stage.set(Look(412, 1600, dpi = 160)); app.settings.all = Settings.All(welcomed = true) }
    private fun Terp.set(name: String, value: Any) = javaClass.getDeclaredField(name).apply { isAccessible = true }.set(this, value)
    private fun at(page: Page, what: String = "", act: Acting<*>.() -> Unit) {
        // Each settle advances Android's clock by nine seconds.
        val access = shadowOf(app.getSystemService(AccessibilityManager::class.java))
        access.setNonInteractiveUiTimeout(60_000)
        val it = Acting.page(page, what)
        try { it.act() } finally { it.close(); access.setNonInteractiveUiTimeout(0) }
    }

    @Test fun theSameRoutineOpenedFromTheListHasAWaitingDraft() {
        app.routines.save(Routines.Routine("Bedtime", listOf("Check my battery")))
        at(Page.Routine, "Bedtime") {
            tap(S.lists_change); type("Late check")
            Stage.set(wide); turn()
            tap("Bedtime")
            Stage.set(Look(412, 915, 160)); turn()
            tap(S.lists_change)
            assertEquals("Late check", typed().first())
            wait(S.lists_unsaved); tap(S.lists_start_over)
            assertEquals("Bedtime", typed().first())
        }
    }

    @Test fun anExampleThatWasHalfChangedIsStillFoundOnceARoutineIsSaved() {
        app.settings.all = Settings.All(welcomed = true, brain = Settings.BrainKind.ANTHROPIC)
        at(Page.Routines) {
            tap(S.lists_new); type("Morning check", 0); type("Check my battery", 1); back()
            tap(app.getString(S.lists_app_detail, app.getString(S.lists_use), app.getString(S.lists_bedtime))); type("Late check"); back()
            tap(S.lists_new); wait(S.lists_unsaved); tap(S.lists_save); back()
            wait("Morning check"); wait(S.lists_unsaved)
            tap("Late check")
            assertEquals("Late check", typed().first())
            tap(S.lists_start_over); back()
            assertNull(says(S.lists_unsaved)); assertNull(says(app.getString(S.lists_bedtime)))
        }
    }

    @Test fun aPageOpenedFromSettingsStartsAtItsTop() {
        // Two of the pages below it name the same thing as a row in the list beside them, so it goes by what only stands there.
        fun Acting<*>.page(id: Int) = generateSequence(wait(id)) { it.parent }.first { SemanticsProperties.VerticalScrollAxisRange in it.config }
        fun Acting<*>.far(id: Int) = page(id).config[SemanticsProperties.VerticalScrollAxisRange].value()
        fun Acting<*>.down(id: Int): Float { page(id).config[SemanticsActions.ScrollBy].action!!(0f, 150f); settle(); return far(id).also { assertTrue("it scrolls", it > 0) } }
        for (look in listOf(Look(412, 500, 160), Look(1100, 500, 160))) {
            Stage.set(look)
            at(Page.Settings) {
                val list = down(S.settings_does)
                tap(S.settings_leaves_requests)
                assertEquals("$look", 0f, far(S.leaves_private_apps))
                val read = down(S.leaves_private_apps)
                turn()
                assertEquals("$look: turned", read, far(S.leaves_private_apps))
                tap(S.leaves_private_apps); back()
                assertEquals("$look: back out of a page below it", read, far(S.leaves_private_apps))
                if (look.width > 1000) {
                    tap(S.settings_asking_rules); tap(S.settings_leaves_requests)
                    assertEquals("$look: opened once more from the list", 0f, far(S.leaves_private_apps))
                    down(S.leaves_private_apps)
                }
                back(); if (look.width > 1000) back()
                assertEquals("$look: Settings is where it was", list, far(S.settings_does))
                tap(S.settings_leaves_requests)
                assertEquals("$look: opened again", 0f, far(S.leaves_private_apps))
            }
        }
    }

    @Test fun aDraftThatWasTakenBackByHandWaitsNoMore() {
        app.routines.save(Routines.Routine("Bedtime", listOf("Check my battery")))
        at(Page.Routine, "Bedtime") {
            tap(S.lists_change); type("Late check"); back()
            tap(S.lists_change); wait(S.lists_unsaved)
            type("Bedtime"); assertNull(says(S.lists_unsaved))
            type("Bedtimes"); assertNull(says(S.lists_unsaved))
        }
    }

    @Test fun theAddressOfASpeechServerWaitsOverAnotherTab() {
        // Where speech goes to only stands there when it may leave the phone.
        app.settings.all = Settings.All(welcomed = true, nearEars = false, earsAddress = "https://ears.example.com/v1")
        for (page in listOf(Page.VoiceServer, Page.EarsServer)) at(page) {
            type("https://speech.example.com/v1")
            tap(S.history); assertTrue(typed().none { "speech" in it })
            tap(S.settings); tap(S.settings_voice_hearing); tap(if (page == Page.VoiceServer) S.brain_voice_server else S.brain_goes)
            assertEquals("https://speech.example.com/v1", typed().first())
        }
    }

    @Test fun theEditorAndUndoKeepClearOfTheButtonsAtEitherSide() {
        for (language in listOf("de", "ar")) {
            Stage.set(Look(800, 330, 160, 2f, language))
            at(Page.Home) {
                tap(S.home_type); type("Check my battery")
                val root = control.get().window.decorView
                for (left in listOf(0, 60)) {
                    val right = 60 - left
                    root.dispatchApplyWindowInsets(WindowInsets.Builder(root.rootWindowInsets)
                        .setInsets(WindowInsets.Type.navigationBars(), Insets.of(left, 0, right, 0)).build())
                    settle()
                    for (text in listOf("Check my battery", "")) {
                        type(text)
                        val buttons = listOf(fields().single(), button(app.getString(S.home_do))) +
                            if (text.isEmpty()) listOf(button(app.getString(S.undo))) else emptyList()
                        for (node in buttons) {
                            val box = node.boundsInWindow
                            assertTrue("$language $left $right $box", box.left >= left && box.right <= root.width - right)
                        }
                    }
                }
            }
        }
    }

    @Test fun setupAndBothPanesKeepClearOfTheCameraAndButtons() {
        for (language in listOf("en", "ar")) {
            Stage.set(Look(1100, 550, 160, language = language))
            for (page in listOf(Page.Setup, Page.Routine)) {
                app.settings.all = Settings.All(welcomed = page != Page.Setup)
                app.routines.save(Routines.Routine("Bedtime", listOf("Check my battery")))
                at(page, "Bedtime") {
                    val root = control.get().window.decorView
                    root.dispatchApplyWindowInsets(WindowInsets.Builder(root.rootWindowInsets)
                        .setInsets(WindowInsets.Type.displayCutout(), Insets.of(48, 0, 0, 0))
                        .setInsets(WindowInsets.Type.navigationBars(), Insets.of(0, 0, 60, 0)).build())
                    settle()
                    if (page == Page.Routine) { wait("Bedtime"); wait(S.lists_change); wait(S.lists_new) }
                    val buttons = nodes().filter { SemanticsActions.OnClick in it.config && !it.boundsInWindow.isEmpty }
                    assertTrue(buttons.isNotEmpty())
                    for (node in buttons) {
                        val box = node.boundsInWindow
                        assertTrue("$language $page $box", box.left >= 48 && box.right <= root.width - 60)
                    }
                }
            }
        }
    }

    @Test fun undoIsForThisFieldAndOnlyOnce() {
        at(Page.Home) {
            tap(S.home_type); type("Check my battery"); type("")
            turn()
            val undo = button(app.getString(S.undo)).config[SemanticsActions.OnClick].action!!
            undo(); settle()
            assertEquals(listOf("Check my battery"), typed())
            type("What time is it?"); undo(); settle()
            assertEquals(listOf("What time is it?"), typed())
            turn(); assertNull(says(S.undo))
            type(""); tap(S.home_cleared); turn()
            assertNull(says(S.undo))
            type("Another request"); type(""); ended()
            assertNull(says(S.undo))
        }
    }

    @Test fun turningThePhoneDoesNotStartTheMinuteAgain() {
        at(Page.Home) {
            tap(S.home_type); type("Check my battery"); type("")
            settle(9); turn()
            wait(S.undo)
            settle(6); turn()
            assertNull(says(S.undo))
        }
    }

    @Test fun undoIsGoneWhenTheWebsiteIsPrivateAgain() {
        val site = Closed.Shut("example.com")
        app.closed.add(site)
        at(Page.Private) {
            tap(app.getString(S.lists_remove_item, site.name)); tap(S.lists_allow)
            wait(S.undo); turn(); tap(S.undo); settle()
            assertEquals(listOf(site), app.closed.all)
            tap(app.getString(S.lists_remove_item, site.name)); tap(S.lists_allow)
            wait(S.undo)
            app.closed.add(site)
            turn()
            assertNull(says(S.undo))
            assertEquals(listOf(site), app.closed.all)
        }
    }

    @Test fun theOldNoticeCannotReplaceAnotherRequest() {
        val request = History.Entry(System.currentTimeMillis(), "What time is it?", Status.DONE, "9:41", emptyList())
        app.history.add(request)
        at(Page.Request, request.at.toString()) {
            tap(S.lists_delete_one); wait(S.undo); turn(); tap(S.undo); settle()
            assertEquals(listOf(request), app.history.all)
        }
        at(Page.Request, request.at.toString()) {
            tap(S.lists_delete_one); wait(S.undo)
            val newer = request.copy(said = "Check my battery")
            app.history.add(newer)
            turn()
            assertNull(says(S.undo))
            assertEquals(listOf(newer), app.history.all)
        }
    }

    @Test fun theChoiceWasReplacedWhileThePhoneTurned() {
        at(Page.Appearance) {
            tap(S.look_dark); wait(S.undo); turn(); tap(S.undo)
            assertEquals(terp.core.Look.Theme.PHONE, app.look.all.theme)
            tap(S.look_dark); wait(S.undo)
            app.look.change { it.copy(theme = terp.core.Look.Theme.LIGHT) }
            turn()
            assertNull(says(S.undo))
            assertEquals(terp.core.Look.Theme.LIGHT, app.look.all.theme)
        }
    }

    @Test fun aRoutineIsStillBeingEditedAfterAnotherOne() {
        Stage.set(wide)
        for (name in listOf("Morning check", "Bedtime")) app.routines.save(Routines.Routine(name, listOf("Check my battery")))
        val lost = app.getString(S.typed_lost)
        at(Page.RoutineEdit, "Morning check") {
            wait("Bedtime")
            type("Early check"); type("What time is it?", 1)
            tap("Bedtime"); tap(S.lists_change)
            type("Late check")
            turn()
            assertEquals(listOf("Late check", "Check my battery"), typed())
            back(); back()
            assertEquals(listOf("Early check", "What time is it?"), typed())
            tap("Bedtime"); tap(S.lists_change)
            assertEquals("not saved, so it waited", "Late check", typed().first())
            wait(S.lists_unsaved); tap(S.lists_start_over)
            assertEquals("Bedtime", typed().first())
            assertNull(says(S.lists_unsaved))
            back(); back()
            tap("Bedtime")
            ended()
            assertNull(says(lost))
            back()
            assertEquals(listOf("Morning check", "Check my battery"), typed())
            wait(lost)
        }
    }

    /** A person looks something up in Settings, or at Home, in the middle of a new routine. */
    @Test fun aNewRoutineSurvivesAWalkThroughTheApp() {
        app.routines.save(Routines.Routine("Bedtime", listOf("Check my battery")))
        at(Page.RoutineEdit) {
            type("Leaving home"); type("Turn the lights off", 1)
            tap(S.settings); tap(S.lists_routines)
            wait("Bedtime"); tap(S.lists_new)
            assertEquals(listOf("Leaving home", "Turn the lights off"), typed())
            wait(S.lists_unsaved)
            tap(S.lists_save); settle()
            assertEquals(listOf("Bedtime", "Leaving home"), app.routines.all.map { it.name })
            tap(S.lists_routines); tap(S.lists_new)
            assertEquals("the next one starts empty", listOf("", ""), typed())
            assertNull(says(S.lists_unsaved))
        }
    }

    /** It was changed elsewhere meanwhile. The way out is to start over from that. */
    @Test fun startingOverTakesWhatIsSavedNow() {
        app.routines.save(Routines.Routine("Bedtime", listOf("Check my battery")))
        at(Page.Routine, "Bedtime") {
            tap(S.lists_change)
            type("Set an alarm", 1)
            back()
            app.routines.save(Routines.Routine("Bedtime", listOf("What time is it?")))
            settle(); tap(S.lists_change)
            assertEquals(listOf("Bedtime", "Set an alarm"), typed())
            tap(S.lists_start_over)
            assertEquals(listOf("Bedtime", "What time is it?"), typed())
            type("Read my first appointment", 1); tap(S.lists_save); settle()
            assertEquals(listOf("Read my first appointment"), app.routines.all.single().goals)
        }
    }

    @Test fun aDeletedRoutineComesBackWhereItStood() {
        val all = listOf("Morning check", "Lunch", "Bedtime").map { Routines.Routine(it, listOf("Check my battery")) }
        all.forEach(app.routines::save)
        at(Page.Routine, "Lunch") {
            wait(S.lists_delete); tap(S.lists_delete)
            generateSequence(nodes().last { node -> node.config.getOrNull(SemanticsProperties.Text)?.any { it.text == app.getString(S.lists_delete) } == true }) { it.parent }
                .first { SemanticsActions.OnClick in it.config }.config[SemanticsActions.OnClick].action!!()
            settle()
            assertEquals(listOf("Morning check", "Bedtime"), app.routines.all.map { it.name })
            wait(app.getString(S.lists_routine_deleted, "Lunch"))
            turn()
            tap(S.undo); settle()
            assertEquals(all, app.routines.all)
        }
    }

    /** Allowing an app was the wrong one: one tap makes it private again. */
    @Test fun anAppThatWasAllowedByMistakeIsPrivateAgain() {
        scenes.single { it.name == "ListsPrivate" }.fill(app)
        val before = app.closed.all.toSet()
        at(Page.Private) {
            tap(app.getString(S.lists_remove_item, "My bank"))
            wait(S.lists_allow); tap(S.lists_allow); settle()
            assertEquals(setOf("Health"), app.closed.all.map { it.name }.toSet())
            wait(app.getString(S.lists_allowed, "My bank"))
            turn()
            tap(S.undo); settle()
            assertEquals(before, app.closed.all.toSet())
        }
    }

    @Test fun savingOneRoutineLeavesTheOtherOnesWordsAlone() {
        Stage.set(wide)
        for (name in listOf("Morning check", "Bedtime", "Lunch")) app.routines.save(Routines.Routine(name, listOf("Check my battery")))
        at(Page.RoutineEdit, "Morning check") {
            wait("Bedtime")
            type("Early check"); type("What time is it?", 1)
            tap("Bedtime"); tap(S.lists_change)
            type("Late check"); tap(S.lists_save); settle()
            assertTrue(app.routines.all.map { it.name }.containsAll(listOf("Late check", "Morning check")))
            assertTrue("the saved one is shown", typed().isEmpty())
            wait(S.lists_change)
            back()
            assertEquals(listOf("Early check", "What time is it?"), typed())
            tap("Lunch"); tap(S.lists_delete)
            // The button in the question, not the one behind it.
            generateSequence(nodes().last { node -> node.config.getOrNull(SemanticsProperties.Text)?.any { it.text == app.getString(S.lists_delete) } == true }) { it.parent }
                .first { SemanticsActions.OnClick in it.config }.config[SemanticsActions.OnClick].action!!()
            settle()
            assertNull(app.routines.all.find { it.name == "Lunch" })
            assertEquals(listOf("Early check", "What time is it?"), typed())
        }
    }

    /** The disk takes its time, and the phone is turned meanwhile. */
    @Test fun whatWasSavedWhileThePhoneTurnedCanBeEditedAgain() {
        val started = CountDownLatch(1); val go = CountDownLatch(1)
        val files = app.store
        app.routines.save(Routines.Routine("Morning check", listOf("Check my battery")))
        val slow = object : Store by files { override fun write(name: String, text: String) { started.countDown(); go.await(20, TimeUnit.SECONDS); files.write(name, text) } }
        app.set("store", slow); app.set("routines", Routines(slow))
        at(Page.RoutineEdit, "Morning check") {
            type("What time is it?", 1); tap(S.lists_save)
            assertTrue(started.await(5, TimeUnit.SECONDS))
            turn(); go.countDown()
            wait(S.lists_save); settle()
            assertEquals(listOf("Morning check", "What time is it?"), typed())
            assertNull(says(app.getString(S.lists_taken, "Morning check")))
            type("Read my first appointment", 1); tap(S.lists_save); settle()
            assertEquals(listOf(Routines.Routine("Morning check", listOf("Read my first appointment"))), app.routines.read())
        }
    }

    /** "Mai" was a name like any other before it meant "never". */
    @Test fun aRoutineWithANameThatIsTakenNowCanBeRenamed() {
        app.store.write("routines", """[{"name":"Mai","goals":["Check my battery"]},{"name":"Bedtime","goals":["Set an alarm"]}]""")
        at(Page.Routines) {
            wait("Bedtime"); tap("Mai"); tap(S.lists_change)
            type("What time is it?", 1); tap(S.lists_save); settle()
            assertEquals(listOf("What time is it?"), app.routines.read()!!.first().goals)
            wait(S.lists_change); tap(S.lists_change); type("May"); tap(S.lists_save); settle()
            assertEquals(listOf("May", "Bedtime"), app.routines.read()!!.map { it.name })
        }
    }

    /** The other profile is there, but what it has cannot be read. */
    @Test fun theQuestionBeforeAnAppIsAllowedNamesEveryProfileThatMayHaveIt() {
        scenes.single { it.name == "ListsPrivate" }.fill(app)
        val bank = app.getString(S.lists_app_detail, "My bank", "com.example.app7")
        fun ask(text: Int) = at(Page.Private) { tap(app.getString(S.lists_remove_item, "My bank")); wait(app.getString(text, bank)) }
        ask(S.lists_allow_question)
        shadowOf(app.getSystemService(UserManager::class.java)).addProfile(0, 10, "Work", 0)
        ask(S.lists_allow_both)
    }

    @Test fun onlyTheServerAddressWaitsAfterLeavingForSettings() {
        app.set("keys", object : Keys { override fun get(name: String): String? = null; override fun set(name: String, key: String?) = Unit })
        at(Page.Server) {
            val address = "http://192.168.1.20:8080/v1"
            type(address); settle()
            type("small-model", 1)
            tap(app.getString(S.lists_app_detail, app.getString(S.brain_optional), app.getString(S.brain_enter_key)))
            for (action in listOf(KeyEvent.ACTION_DOWN, KeyEvent.ACTION_UP)) control.get().dispatchKeyEvent(KeyEvent(action, KeyEvent.KEYCODE_A))
            wait(S.brain_https)
            tap(S.settings); tap(S.settings_thinking_now); tap(S.brain_server)
            assertEquals(listOf(address, ""), typed())
            assertNull("nothing in the key field", says(S.brain_https))
        }
    }

    @Test fun aWebsiteWaitsUntilItWasAdded() {
        at(Page.Private) {
            fun comeBack() { tap(S.settings); tap(S.settings_asking_rules); tap(S.settings_asking_private) }
            type("example.org"); comeBack()
            assertEquals(listOf("example.org"), typed())
            tap(S.lists_add); wait(S.undo)
            comeBack()
            assertEquals(listOf(""), typed())
        }
    }

    @Test fun otherWordsAreStillThereToo() {
        scenes.single { it.name == "ListsAdd" }.fill(app)
        at(Page.Private) {
            type("mybank.com")
            tap(S.lists_add_app); type("calc")
            back()
            assertEquals(listOf("mybank.com"), typed())
            tap(S.lists_add_app)
            assertEquals("left on purpose", listOf(""), typed())
        }
        Stage.set(wide)
        at(Page.EarsServer) {
            type("http://192.168.1.20:9000/v1")
            tap(S.settings_appearance_theme); back()
            assertEquals("http://192.168.1.20:9000/v1", typed().first())
        }
        app.set("keys", object : Keys { override fun get(name: String): String? = null; override fun set(name: String, key: String?) = Unit })
        at(Page.Server) {
            type("https://192.168.1.20:8080/v1"); settle()
            type("small-model", 1)
            tap(S.settings_appearance_theme); back(); settle()
            assertEquals(listOf("https://192.168.1.20:8080/v1", "small-model"), typed())
        }
    }

    @Test fun undoWorksOnWhatWasJustAdded() {
        scenes.single { it.name == "ListsAdd" }.fill(app)
        at(Page.AddPrivate) {
            tap("Calculator")
            wait(app.getString(S.lists_added, "Calculator")); turn()
            tap(S.undo)
            wait(app.getString(S.lists_allow_question, app.getString(S.lists_app_detail, "Calculator", "com.example.app0")))
            tap(S.lists_allow); settle()
            assertTrue(app.closed.all.isEmpty())
        }
        at(Page.Private) {
            type("example.com"); tap(S.lists_add); wait(S.undo); turn()
            tap(S.undo)
            wait(app.getString(S.lists_allow_question, "example.com"))
            tap(S.lists_allow); settle()
            assertTrue(app.closed.all.isEmpty())
        }
        app.settings.all = Settings.All(welcomed = true, historyDays = 1)
        at(Page.Storage) {
            tap(S.leaves_week); wait(S.leaves_changed); settle()
            assertEquals(7, app.settings.all.historyDays)
            turn(); tap(S.undo); settle()
            tap(S.leaves_apply); settle()
            assertEquals(1, app.settings.all.historyDays)
        }
    }

    @Test fun everyNewWidgetStartsWithNothingPrivate() {
        shadowOf(app.getSystemService(AppWidgetManager::class.java)).setRequestPinAppWidgetSupported(true)
        fun Acting<*>.on() = nodes().single { it.config.getOrNull(SemanticsProperties.ToggleableState) != null }.config[SemanticsProperties.ToggleableState] == ToggleableState.On
        at(Page.Widgets) {
            tap(S.widgets_add_status)
            assertFalse(on())
            tap(S.widgets_answer)
            assertTrue(on())
            turn()
            assertTrue("the phone was only turned", on())
            tap(S.settings); tap(S.settings_widgets_overview); tap(S.widgets_add_status)
            assertTrue("the same one after Settings", on())
            tap(S.widgets_pin)
            wait(S.widgets_confirm)
            tap(S.widgets_another)
            assertFalse("this is another one", on())
        }
    }
}
