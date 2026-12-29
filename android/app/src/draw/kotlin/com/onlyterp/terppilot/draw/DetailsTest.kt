package com.onlyterp.terppilot.draw

import android.view.View
import android.view.inspector.WindowInspector
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.*
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** What a drawing alone does not tell: what is seen first, and what happens after a tap. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class DetailsTest {
    private val app get() = Terp.here
    private fun nodes(windows: List<View> = WindowInspector.getGlobalWindowViews()) = windows.flatMap { it.all() }.filterIsInstance<ViewRootForTest>()
        .flatMap { it.semanticsOwner.getAllSemanticsNodes(false) }.filter { it.layoutInfo.isPlaced }
    /** An arrow without room behind the words begins the next line, together with the one it leads to. */
    private fun SemanticsNode.says(text: String) = config.getOrNull(SemanticsProperties.Text)?.any { it.text == text || it.text.replace("\n→", " →") == text } == true
    private fun words(text: String) = nodes().firstOrNull { it.says(text) }
    private fun words(id: Int) = words(app.getString(id))
    /** Nothing is placed anew until somebody draws it. */
    private fun settle() = repeat(2) { Stage.settle(true); WindowInspector.getGlobalWindowViews().forEach { if (it.width > 0) Stage.shot(it) } }
    /** Files are read on other threads. */
    private fun waitFor(id: Int): SemanticsNode {
        repeat(10) { words(id)?.let { return it }; settle() }
        error("no " + app.getString(id))
    }
    private fun tap(id: Int) {
        val at = generateSequence(waitFor(id)) { it.parent }.first { SemanticsActions.OnClick in it.config }
        at.config[SemanticsActions.OnClick].action!!()
        settle()
    }
    private fun field(name: String) = nodes().single { SemanticsActions.SetText in it.config && it.config.getOrNull(SemanticsProperties.ContentDescription)?.contains(name) == true }
    private val SemanticsNode.seen get() = boundsInWindow.let { it.height >= size.height - 1 && it.width >= size.width - 1 }

    private fun use(scene: String, look: Look = Look(dpi = 160), act: (View) -> Unit) {
        var once = false
        Stage.draw(scenes.single { it.name == scene }, look) { if (!once) { once = true; act(it.single()) } }
        assertTrue(once)
    }

    /** One test: Compose has one dispatcher for the whole process, and Robolectric empties its queue between two tests. */
    @Test fun whatHappensAfterATap() {
        settingsAndForms()
        theFourLinesAndWhatOtherAppsDoAreOnTheFirstScreen()
        privacyAndRecovery()
        choosingSpeechIsExplicit()
        optionalSettingsAndSelectedProvider()
        filtersWarningAndNewRoutine()
        saveLeadsToTheFirstMistakeEveryTime()
        aBrokenHistoryIsOnlyDeletedAfterTryingAgainAndAYes()
    }

    private fun theFourLinesAndWhatOtherAppsDoAreOnTheFirstScreen() {
        for (scene in listOf("LeavesLocal", "LeavesPictures", "LeavesServers", "LeavesLongServer", "LeavesDisconnected")) use(scene) { root ->
            val bar = words(S.settings)!!.boundsInWindow.top
            val list = listOf(S.leaves_requests, S.leaves_screen, S.leaves_voice, S.leaves_answers, S.leaves_other, S.leaves_other_apps, S.leaves_gallery).map { id -> words(id) ?: error("$scene: no ${app.getString(id)}") }
            for (it in list) assertTrue("$scene: ${it.config.getOrNull(SemanticsProperties.Text)}", it.seen && it.boundsInWindow.bottom < bar && it.boundsInWindow.bottom < root.height)
            assertEquals(list.map { it.boundsInWindow.top }.sorted(), list.map { it.boundsInWindow.top })
        }
    }

    private fun settingsAndForms() {
        use("SettingsReady", Look(320, 690, 160, 1.3f, "de")) {
            // The dot would end the first line, so each fact has a line of its own.
            assertNotNull(words("Fragt immer")); assertNotNull(words("2\u00A0Apps privat gemacht"))
        }
        use("SettingsReady") {
            assertNotNull(words("Always asks · 2\u00A0apps made private"))
        }
        for (scene in listOf("SettingsRoutes", "SettingsFindRoutes")) use(scene) {
            val speech = words(app.getString(S.settings_speech_to, "\u2066speech.example.com\u2069"))!!
            val voice = words(app.getString(S.settings_manual, "\u2066voice.example.com\u2069"))!!
            assertEquals(4f, voice.positionInRoot.y - speech.positionInRoot.y - speech.size.height, 1f)
        }
        use("SettingsNoKey") {
            val brain = waitFor(S.settings_thinking_now)
            assertTrue("missing key on Brain", nodes().any { it.says("Claude · Key missing") && it.positionInRoot.y > brain.positionInRoot.y })
        }
        use("LeavesWaitingAudio") {
            assertNotNull(words(S.leaves_now))
            assertNotNull(words(S.leaves_after))
            assertNotNull(words(app.getString(S.leaves_yes, app.getString(S.leaves_anthropic))))
            assertNotNull(words(app.getString(S.leaves_listening_to, "\u2066speech.example.com\u2069")))
        }
        use("LeavesAsked") { assertNotNull(words("Only when you tap “Read it aloud” →\u00A0\u2066example.com\u2069")) }
        use("LeavesProvider") { assertTrue(words(S.leaves_via_router)!!.seen) }
        use("LeavesPictures") { assertNotNull(words(app.getString(S.leaves_with_request, app.getString(S.leaves_anthropic)))) }
        use("LeavesSpeaking") { assertNotNull(words(app.getString(S.leaves_reading_to, "\u2066example.com\u2069"))) }
        use("AssistNeither") { assertNull(words(S.assist_button_where)); assertNotNull(words(S.assist_first)) }
        use("AssistChosen") { assertNotNull(words(S.assist_if_button)); assertNotNull(words(S.assist_corner)) }
        use("AssistNoButton") { assertNotNull(words(S.assist_button_where)); assertNull(words(S.assist_if_button)) }
        use("AssistBubble") { assertNotNull(words(S.settings_none)) }
        for (scene in listOf("ListsHistory", "ListsAdd")) use(scene) {
            assertTrue(scene, nodes().any { it.config.getOrNull(SemanticsProperties.ImeAction) == androidx.compose.ui.text.input.ImeAction.Search })
        }
        use("LeavesLocal") { assertNotNull(words(S.leaves_local)) }
        for (scene in listOf("MindProvider", "MindSaved")) use(scene) {
            val key = scene == "MindProvider"
            val reason = if (key) "Enter your key first." else "Choose a model first. “Show the models” lists them."
            fun button(label: String) = generateSequence(words(label)) { it.parent }.first { SemanticsActions.OnClick in it.config }
            fun explains(label: String) {
                val action = button(label)
                assertTrue(SemanticsProperties.Disabled in action.config)
                assertEquals(reason, action.config.getOrNull(SemanticsProperties.StateDescription))
                assertTrue(nodes().any { it.says(reason) && it.positionInRoot.y < action.positionInRoot.y })
            }
            if (key) explains(app.getString(S.brain_models))
            explains("Use OpenAI")
            if (!key) {
                field(app.getString(S.brain_model)).config[SemanticsActions.SetText].action!!(androidx.compose.ui.text.AnnotatedString("example"))
                settle()
                assertNull(words(reason))
                assertFalse(SemanticsProperties.Disabled in button("Use OpenAI").config)
                assertNull(button("Use OpenAI").config.getOrNull(SemanticsProperties.StateDescription))
            }
        }
        use("MindWebPage") {
            assertNotNull(words("The server sent a web page. Check the address above."))
            assertNull(words(S.core_brain_web_page))
        }
        for (id in listOf(S.brain_speech_missing, S.setup_talk_missing)) assertEquals(app.getString(S.look_missing), app.getString(id))
        use("MindVoice") {
            fun voice() = generateSequence(waitFor(S.brain_voice)) { it.parent }.first { SemanticsActions.OnClick in it.config }
            assertEquals(app.getString(S.look_collapsed), voice().config.getOrNull(SemanticsProperties.StateDescription))
            tap(S.brain_voice)
            assertEquals(app.getString(S.look_expanded), voice().config.getOrNull(SemanticsProperties.StateDescription))
            assertNotNull(words(S.brain_auto))
        }
    }

    private fun privacyAndRecovery() {
        for (scene in listOf("LeavesLocal", "LeavesAndroid")) use(scene) {
            assertNull(words(S.leaves_check))
            assertFalse(nodes().any { it.config.getOrNull(SemanticsProperties.Text)?.any { text -> "key" in text.text } == true })
        }
        use("LeavesDisconnected") {
            assertNull(words(S.leaves_local))
            val warning = words(app.getString(S.leaves_check_key, app.getString(S.leaves_anthropic)))!!
            assertTrue(warning.seen && warning.boundsInWindow.top >= words(S.leaves_after)!!.boundsInWindow.bottom)
        }
        for (scene in listOf("LeavesKeyOnly", "LeavesMuted", "LeavesSavedAddress")) use(scene) {
            assertTrue(words(S.leaves_local)!!.seen)
        }
        use("LeavesThree", Look(280, 653, dpi = 160, text = 2f, bold = true)) {
            assertTrue(words(S.leaves_requests)!!.seen)
            assertTrue(waitFor(S.leaves_answers).positionInRoot.y < waitFor(S.leaves_other_apps).positionInRoot.y)
        }
        use("MindKeysLost") {
            assertTrue(words(S.brain_missing)!!.seen)
            tap(S.brain_enter)
            waitFor(S.brain_use_claude)
        }
        use("LeavesTyping") {
            assertTrue(words(S.leaves_typing)!!.seen)
            assertTrue(words(S.leaves_turn_on)!!.seen)
            assertNull(words(S.leaves_can_type))
        }
        use("LeavesOneOff") { assertTrue(words(S.bubble_channel_questions)!!.seen) }
        use("LeavesMemoryOff") { assertNull(words(S.leaves_stays)) }
        use("LeavesForget") { assertNotNull(words(S.leaves_stays)) }
        use("LeavesEmptyOffline") { assertTrue(words(S.settings_permissions_button)!!.seen) }
        use("MindManual") { assertNotNull(words(S.brain_manual)); assertNull(words(S.brain_voice_warn)) }
    }

    private fun choosingSpeechIsExplicit() {
        use("MindVoiceUnknown") { assertTrue(words(S.brain_voice_settings)!!.seen) }
        use("MindVoiceNoOnline") {
            tap(S.brain_own_ears)
            waitFor(S.brain_ears_server)
        }
        use("MindVoiceNoService") {
            assertNull(words(S.brain_service))
            assertNull(words(S.brain_check_again))
            assertTrue(words(S.brain_own_ears)!!.seen)
            assertTrue(words(S.brain_type)!!.seen)
        }
        use("MindVoiceSavedServer") {
            val button = generateSequence(words(S.brain_service)) { it.parent }.first { SemanticsActions.OnClick in it.config }
            assertTrue(button.config[SemanticsProperties.ContentDescription].any { app.getString(S.brain_can_leave) in it })
            val warning = words(S.brain_can_leave)!!
            assertTrue(warning.seen && warning.boundsInWindow.bottom <= button.boundsInWindow.top)
            assertTrue(app.settings.all.nearEars)
            assertTrue(app.settings.all.earsAddress.isNotBlank())
            tap(S.brain_service)
            assertFalse(app.settings.all.nearEars)
            assertEquals("", app.settings.all.earsAddress)
        }
        use("MindVoiceSavedServer") {
            val before = app.settings.all
            tap(S.brain_own_ears)
            waitFor(S.brain_ears_server)
            assertEquals(before, app.settings.all)
            assertNotNull(words(S.brain_off_on_use))
            tap(S.brain_use_server)
            assertEquals(before.copy(nearEars = false), app.settings.all)
        }
        use("MindVoiceFailed") { assertTrue(words(S.brain_check_again)!!.seen) }
    }

    private fun optionalSettingsAndSelectedProvider() {
        use("LeavesOptional") {
            val buttons = nodes().filter { it.says(app.getString(S.leaves_open_android)) }
            assertEquals(2, buttons.size)
            for (button in buttons) assertTrue(generateSequence(button) { it.parent }.first { SemanticsActions.OnClick in it.config }.size.height >= 48)
        }
        use("MindGemini", Look(280, 653, dpi = 160, text = 2f, bold = true)) {
            val host = com.onlyterp.terppilot.ui.hostOf(terp.core.brains.AddressProvider.GOOGLE.address)
            assertNotNull(words(host))
            assertEquals(1, nodes().count { it.says(app.getString(S.brain_copy_full)) })
        }
        use("MindProvider") {
            val gemini = terp.core.brains.AddressProvider.GOOGLE
            val host = com.onlyterp.terppilot.ui.hostOf(gemini.address)
            fun shown() = nodes().any { it.config.getOrNull(SemanticsProperties.Text)?.any { s -> host in s.text } == true }
            assertFalse(shown())
            val option = generateSequence(words(gemini.title)) { it.parent }.first { SemanticsActions.OnClick in it.config }
            assertTrue(option.config[SemanticsActions.OnClick].action!!())
            settle()
            assertTrue(shown())
            assertEquals(1, nodes().count { it.says(app.getString(S.brain_copy_full)) })
        }
    }

    private fun filtersWarningAndNewRoutine() {
        use("ListsHistory", Look(320, 690, dpi = 160, text = 1.3f, language = "de")) {
            val filters = nodes().filter { it.config.getOrNull(SemanticsProperties.Role) == Role.RadioButton }
            assertEquals(4, filters.size)
            assertEquals(2, filters.map { it.boundsInWindow.top }.distinct().size)
            assertTrue(filters.all { it.size.height >= 48 && it.size.width >= 48 })
        }
        use("ListsHistory", Look(280, 653, dpi = 160, text = 2f, bold = true)) {
            // The second request may not be composed until the list scrolls past the filters.
            val list = nodes().first { SemanticsActions.ScrollToIndex in it.config }
            assertTrue(list.config[SemanticsActions.ScrollToIndex].action!!(4))
            settle()
            val label = waitFor(S.lists_declined)
            val entry = app.history.all.single { it.status == terp.core.Status.DECLINED }
            val time = words(android.text.format.DateFormat.getTimeFormat(app).format(java.util.Date(entry.at))) ?: error("No time for the declined request")
            assertEquals(label.positionInRoot.x, time.positionInRoot.x, 1f)
            assertTrue(time.positionInRoot.y >= label.positionInRoot.y + label.size.height)
        }
        for (scene in listOf("MindEarsServer", "MindModels", "MindLocalError")) use(scene) {
            val warning = words(S.brain_http)!!.boundsInWindow
            assertTrue(warning.top > field(app.getString(S.brain_address)).boundsInWindow.bottom)
            assertTrue(warning.bottom < words(S.brain_scan)!!.boundsInWindow.top)
        }
        use("MindLocalError", Look(800, 330, dpi = 160, text = 2f, language = "de")) {
            assertTrue("The connection error starts in view", waitFor(S.brain_not_checked).seen)
        }
        for (scene in listOf("ListsRoutines", "ListsEmpty")) use(scene) {
            val button = generateSequence(waitFor(S.lists_new)) { it.parent }.first { SemanticsActions.OnClick in it.config }
            val nav = nodes().first { it.config.getOrNull(SemanticsProperties.Role) == Role.Tab }
            assertEquals(56, button.size.height)
            // The navigation row starts with 6 dp of padding above the tabs.
            assertEquals(22f, nav.boundsInWindow.top - button.boundsInWindow.bottom, 1f)
            tap(S.lists_new)
            assertNotNull(field(app.getString(S.lists_name)))
        }
    }

    private fun saveLeadsToTheFirstMistakeEveryTime() {
        for (look in listOf(Look(360, 640, dpi = 160, text = 2f), Look(800, 330, dpi = 160))) use("ListsLong", look) { root ->
            val name = app.getString(S.lists_name)
            fun atEnd() {
                nodes().maxBy { it.config.getOrNull(SemanticsProperties.VerticalScrollAxisRange)?.maxValue?.invoke() ?: -1f }.config[SemanticsActions.ScrollBy].action!!(0f, 9000f)
                settle()
            }
            fun save(field: String, message: Int) {
                atEnd()
                assertFalse("$field was in view before, ${look.width} ${field(field).boundsInWindow} of ${field(field).size}", field(field).seen)
                tap(S.lists_save)
                settle()
                val at = field(field)
                assertEquals("$field has the focus", true, at.config[SemanticsProperties.Focused])
                assertEquals(app.getString(message), at.config[SemanticsProperties.Error])
                val told = words(message) ?: error("no message")
                assertTrue("$field in view", at.boundsInWindow.height > 40 && told.seen && told.boundsInWindow.bottom <= root.height)
                // The field has the focus and says its error itself, so the line below it is not read out as well.
                assertFalse("read out twice", generateSequence(told) { it.parent }.any { SemanticsProperties.LiveRegion in it.config })
            }
            fun type(field: String, text: String) { field(field).config[SemanticsActions.SetText].action!!(androidx.compose.ui.text.AnnotatedString(text)); settle() }
            type(name, "")
            type(app.getString(S.lists_step, 2), "")
            save(name, S.lists_bad_name)
            save(name, S.lists_bad_name)
            type(name, "My PIN")
            save(name, S.core_no_keep_secrets)
            type(name, "Morning")
            save(app.getString(S.lists_step, 2), S.lists_bad_step)
            assertEquals(1, app.routines.all.size)
            assertEquals("Morning check", app.routines.all.single().name)
        }
    }

    private fun aBrokenHistoryIsOnlyDeletedAfterTryingAgainAndAYes() {
        use("ListsHistoryBroken") {
            assertNotNull(words(S.lists_history_broken))
            assertNull(words(S.lists_history_delete))
            tap(S.lists_retry)
            assertNotNull(words(S.lists_history_still))
            tap(S.lists_history_delete)
            assertNotNull(words(S.lists_history_confirm))
            assertEquals("broken", app.store.read("history"))
            tap(S.lists_cancel)
            assertNull(words(S.lists_history_confirm))
            assertEquals("broken", app.store.read("history"))
            tap(S.lists_history_delete)
            tap(S.lists_delete)
            settle()
            assertNull(app.store.read("history"))
            waitFor(S.lists_history_empty)
        }
    }

    /** Beside its buttons the card asks for the height of its parts, and the reason why "Yes" is off is one of them. */
    @Test fun `a covered question stands in a low room at every size of text`() {
        for (scene in listOf("BubbleQuestionCovered", "BubbleQuestionKeyboard", "BubbleQuestionWindow", "BubbleQuestionUnclear"))
            for (text in listOf(1f, 1.3f, 1.6f, 2f)) for (language in listOf("en", "de"))
                Stage.draw(scenes.single { it.name == scene }, Look(width = 800, height = 330, dpi = 160, text = text, language = language)) { assertNotNull("$scene $text $language", words(S.brain_check_again)) }
    }
}
