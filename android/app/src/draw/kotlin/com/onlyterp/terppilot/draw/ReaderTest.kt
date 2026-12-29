package com.onlyterp.terppilot.draw

import android.accessibilityservice.AccessibilityServiceInfo
import android.app.Application
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.graphics.Rect
import android.media.AudioAttributes
import android.media.AudioManager
import android.os.Looper
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityManager
import android.view.accessibility.AccessibilityRecord
import android.view.accessibility.AccessibilityWindowInfo
import android.view.inspector.WindowInspector
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.runtime.*
import androidx.compose.ui.input.InputMode
import androidx.compose.ui.input.InputModeManager
import androidx.compose.ui.platform.LocalInputModeManager
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.*
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.bubble.Board
import com.onlyterp.terppilot.bubble.Bubble
import com.onlyterp.terppilot.bubble.BubbleButton
import com.onlyterp.terppilot.bubble.CardWindow
import com.onlyterp.terppilot.bubble.Note
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.hands.Own
import com.onlyterp.terppilot.kit.Dressed
import com.onlyterp.terppilot.kit.Entry
import com.onlyterp.terppilot.kit.Press
import com.onlyterp.terppilot.services.PhoneText
import com.onlyterp.terppilot.ui.*
import com.onlyterp.terppilot.voice.Listening
import com.onlyterp.terppilot.voice.PhoneVoice
import com.onlyterp.terppilot.voice.readerQuiet
import com.onlyterp.terppilot.widgets.OpenWidget
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.MainScope
import kotlinx.coroutines.async
import kotlinx.coroutines.launch
import java.security.Security
import java.time.Duration
import org.junit.After
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.Event
import terp.core.Keys
import terp.core.View
import terp.core.View.Mode

/** What somebody gets who does not see the screen, or has no finger on it. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class ReaderTest {
    private val app get() = Terp.here
    private val audio get() = app.getSystemService(AudioManager::class.java)
    private val access get() = shadowOf(app.getSystemService(AccessibilityManager::class.java))
    private val Stage.Hand.board get() = bubble.javaClass.getDeclaredField("board").apply { isAccessible = true }.get(bubble) as Board

    private fun reader(on: Boolean) {
        access.setEnabled(on)
        access.setTouchExplorationEnabled(on)
        access.setEnabledAccessibilityServiceList(if (on) listOf(AccessibilityServiceInfo()) else emptyList())
    }
    private fun speaks(on: Boolean) = shadowOf(audio).setActivePlaybackConfigurationsFor(
        if (on) listOf(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANCE_ACCESSIBILITY).build()) else emptyList())
    private fun started() = generateSequence { shadowOf(app as Application).nextStartedService }.any { it.component?.className == Listening::class.java.name }
    private fun until(ms: Long, what: () -> Boolean): Boolean {
        val end = System.nanoTime() + ms * 1_000_000
        while (System.nanoTime() < end) { Stage.settle(); if (what()) return true; Thread.sleep(20) }
        return false
    }

    @After fun quiet() { reader(false); speaks(false); audio.mode = AudioManager.MODE_NORMAL }

    // The microphone

    private fun wait(act: Stage.Hand.() -> Unit) = Stage.use(Scene("Reader"), Look(dpi = 160)) {
        started()
        reader(true); speaks(true)
        app.session.talk(null)
        try {
            assertFalse("the microphone opened while the reader spoke", until(1500) { started() })
            // So that the reader says it, and says it now. The sound for "talk" comes later.
            assertEquals(Mode.LISTENING, app.session.view.value.mode)
            assertTrue(app.ears.listening.value)
            assertFalse(app.ears.opened.value)
            act()
        } finally { app.session.stop(); app.session.dismiss(); until(500) { !app.ears.listening.value } }
    }

    @Test fun theMicrophoneOpensWhenTheReaderIsQuiet() = wait {
        speaks(false)
        assertTrue("it never opened", until(5000) { started() })
        assertFalse(app.ears.waiting.value)
    }

    @Test fun doneOrCancelWhileItWaitsLeavesItShut() {
        for (end in listOf({ app.session.talk(null) }, { app.session.stop(); app.session.dismiss() })) wait {
            end()
            assertTrue(until(1000) { app.session.view.value.mode == Mode.IDLE && !app.ears.listening.value })
            speaks(false)
            assertFalse(until(1500) { started() || app.ears.opened.value })
        }
    }

    /** Nobody listens yet, so nobody can be done. Cancel is there from the start. */
    @Test fun doneComesWithTheMicrophone() {
        fun check(there: (Int) -> Boolean) {
            reader(true); speaks(true)
            app.session.talk(null)
            try {
                assertTrue(until(1500) { app.ears.waiting.value && there(S.cancel) })
                assertFalse("too early", there(S.done))
                speaks(false)
                assertTrue("it never came", until(5000) { there(S.done) })
                assertTrue(there(S.cancel))
            } finally { app.session.stop(); app.session.dismiss(); until(500) { !app.ears.listening.value } }
        }
        Stage.use(Scene("Reader"), Look(dpi = 160)) { check(::there) }
        Stage.use(Scene("Reader"), Look(dpi = 160)) {
            front(app.packageName)
            val acting = Acting.page(Page.Home)
            try { check { id -> acting.settle(1); acting.says(id) != null } } finally { acting.close() }
        }
    }

    @Test fun aCallWhileItWaitsLeavesItShut() = wait {
        audio.mode = AudioManager.MODE_RINGTONE
        assertTrue(until(1000) { app.session.view.value.mode == Mode.DONE })
        assertFalse(started())
    }

    /** It takes these 8.5 seconds. */
    @Test fun aReaderThatGoesOnSpeakingLeavesItShut() = wait {
        assertTrue("it waits for ever", until(15_000) { assertFalse(started() || app.ears.opened.value); app.session.view.value.mode == Mode.DONE })
        assertEquals(PhoneText.READER_SPEAKS.english, app.session.view.value.outcome!!.english)
        assertFalse(until(500) { started() || app.ears.listening.value })
        val said = WindowInspector.getGlobalWindowViews().flatMap { it.all() }.filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(false) }
            .single { node -> node.config.getOrNull(SemanticsProperties.Text)?.any { it.text == app.getString(S.phone_reader_speaks) } == true }
        assertTrue("nobody hears of it", generateSequence(said) { it.parent }.any { SemanticsProperties.LiveRegion in it.config })
        assertTrue(there(S.bubble_write) && there(S.close))
        // Once more, and now it is quiet.
        speaks(false)
        tap(S.bubble_retry)
        assertTrue("it never opened", until(5000) { started() })
    }

    @Test fun homeAndTheAssistantSayThatTheReaderStillSpeaksAndGoOnWithoutVoice() {
        val said = app.getString(S.phone_reader_speaks)
        val ended = View(Mode.DONE, outcome = terp.core.Outcome(terp.core.Status.ERROR, said, english = PhoneText.READER_SPEAKS.english))
        for (look in listOf(Look(dpi = 160), Look(280, 653, dpi = 160, text = 2f, bold = true))) {
            Stage.use(Scene("Reader"), look) {
                front(app.packageName)
                val acting = Acting.page(Page.Home)
                try {
                    Stage.now(ended); acting.settle()
                    acting.wait(said)
                    acting.button(app.getString(S.home_talk)); acting.button(app.getString(S.home_type))
                } finally { Stage.now(View()); acting.close() }
            }
            for (old in listOf(false, true)) {
                val actions = mutableListOf<Assist>()
                val scene = Scene("Reader", Page.Home, alone = {
                    var view by remember { mutableStateOf(if (old) ended else View(Mode.LISTENING)) }
                    LaunchedEffect(Unit) { view = ended }
                    Dressed { AssistantCard(view, true, true, true, emptyList(), null, {}, false, {}, {}) { action, _ -> actions += action } } })
                Stage.draw(scene, look) { windows ->
                    val nodes = windows.nodes()
                    val sentence = nodes.filter { node -> node.config.getOrNull(SemanticsProperties.Text)?.any { it.text == said } == true }
                    // What ended before this window opened has nothing to do with it.
                    assertEquals("$look $old", if (old) 0 else 1, sentence.size)
                    if (!old) assertTrue(SemanticsProperties.LiveRegion in sentence.single().config)
                    for (id in listOf(if (old) S.home_talk else S.bubble_retry, S.home_type)) nodes.single { it.named(app.getString(id)) }.config[SemanticsActions.OnClick].action!!()
                    assertEquals(listOf(Assist.Talk, Assist.Type), actions.takeLast(2))
                }
            }
        }
    }

    @Test fun nobodyWaitsWithoutAReader() {
        speaks(true)
        val now = MainScope().async(start = CoroutineStart.UNDISPATCHED) { readerQuiet(app, CompletableDeferred()) }
        assertTrue("it waited", now.isCompleted)
    }

    @Test fun theAssistantDoesNotReadOutWhatItHears() {
        for (mode in listOf(Mode.LISTENING, Mode.WORKING)) {
            val scene = Scene("Reader", Page.Home, alone = { Dressed { AssistantCard(View(mode, "Set a timer"), true, true, true, emptyList(), null, {}, false, {}, {}) { _, _ -> } } })
            Stage.draw(scene, Look(dpi = 160)) { windows ->
                val heard = windows.flatMap { it.all() }.filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(true) }.single { node -> node.config.getOrNull(SemanticsProperties.Text)?.any { it.text == "Set a timer" } == true }
                assertEquals(mode == Mode.WORKING, SemanticsProperties.LiveRegion in heard.config)
            }
        }
    }

    // What is announced

    private var before = 0
    /** What a screen reader is told of since the last time, and says by itself because it stands in a live region. */
    private fun announced(): List<String> {
        val all = access.sentAccessibilityEvents
        val new = all.drop(before).filter { it.eventType == AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED }
        before = all.size
        val source = AccessibilityRecord::class.java.getMethod("getSourceNodeId")
        val ids = new.map { (source.invoke(it) as Long shr 32).toInt() }.toSet()
        // The one that changed has to be the live one itself.
        return WindowInspector.getGlobalWindowViews().flatMap { it.all() }.filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(false) }
            .filter { it.id in ids && SemanticsProperties.LiveRegion in it.config }
            .map { it.config.getOrNull(SemanticsProperties.ContentDescription)?.joinToString() ?: it.config.getOrNull(SemanticsProperties.Text).orEmpty().joinToString { it.text } }
    }

    private val short = listOf("Opened Messages", "Opened the chat with Priya", "Typed the message").map { Event.Did(it, true) }
    private val long = Event.Did("Read the page about the museum and looked for the time when it opens on Saturday", true)
    private val longer = Event.Did("Looked through the whole list of trains from the lake to the town for the one after six", true)

    @Test fun theOpenListOnTheBubbleTellsOfEachStep() = Stage.use(Scene("Reader"), Look(dpi = 160)) {
        reader(true)
        show(View(Mode.WORKING, "Text Priya", run = 7))
        board.unfold(); Stage.settle()
        announced()
        val steps = short + long
        for (i in steps.indices) {
            next { it.copy(steps = steps.take(i + 1)) }
            assertEquals(listOf(steps[i].what), announced())
        }
        board.hears = true; Stage.settle()
        assertEquals(listOf(app.getString(S.bubble_listening)), announced())
        board.hears = false; Stage.settle()
        assertEquals(listOf(steps.last().what), announced())
        next { it.copy(answer = "I didn’t catch that.") }
        assertEquals(listOf("I didn’t catch that."), announced())
    }

    @Test fun homeTellsOfALongStepToo() {
        for (look in listOf(Look(dpi = 160), Look(dpi = 160, text = 2f), Look(640, 360, dpi = 160))) Stage.use(Scene("Reader"), look) {
            reader(true)
            front(app.packageName)
            val acting = Acting.page(Page.Home)
            try {
                val steps = listOf(long, short[0], longer, long, short[1])
                Stage.now(View(Mode.WORKING, "Look up when the museum opens", run = 7)); acting.settle()
                announced()
                for (i in steps.indices) {
                    Stage.now(View(Mode.WORKING, "Look up when the museum opens", run = 7, steps = steps.take(i + 1))); acting.settle()
                    assertEquals("$look, step $i", listOf(steps[i].what), announced())
                }
            } finally { Stage.now(View()); acting.close() }
        }
    }

    // The bubble

    /** Otherwise "Hide in this app" would hide the bubble in the app that was there before. */
    @Test fun anAppThatProtectsItsWindowIsNotTakenForTheOneBefore() = Stage.use(Scene("Reader"), Look(dpi = 160)) {
        val hands = Hands.live!!
        fun now() = Bubble::class.java.getDeclaredField("front").apply { isAccessible = true }.get(bubble)
        fun window(kind: Int) = AccessibilityWindowInfo().also { shadowOf(it).run { setType(kind); setFocused(true); setActive(true); setBoundsInScreen(Rect(0, 0, 400, 800)) } }
        fun changed() { bubble.windowsChanged(); shadowOf(Looper.getMainLooper()).idleFor(Duration.ofSeconds(2)) }
        front("com.example.chat")
        shadowOf(hands).setWindows(listOf(window(AccessibilityWindowInfo.TYPE_ACCESSIBILITY_OVERLAY)))
        changed()
        assertEquals("our own card has the cursor", "com.example.chat", now())
        shadowOf(hands).setWindows(listOf(window(AccessibilityWindowInfo.TYPE_APPLICATION)))
        changed()
        assertEquals("", now())
    }

    @Test fun whatRunsStandsOnTheBubbleWhileTheMenuCoversHome() = Stage.use(Scene("Reader"), Look(dpi = 160, text = 2f)) {
        val acting = Acting.page(Page.Home)
        try {
            val hands = Hands.live!!
            fun card() = WindowInspector.getGlobalWindowViews().any { it is CardWindow && it.isShown }
            front(app.packageName)
            show(View(Mode.WORKING, "Text Priya", run = 7)); acting.settle()
            assertEquals(Own.HOME, hands.own)
            assertFalse("Home shows it itself", card())
            acting.tap(S.menu)
            assertEquals(Own.PAGE, hands.own)
            assertTrue("nobody shows it", card())
            acting.back()
            assertEquals(Own.HOME, hands.own)
            assertFalse(card())
            acting.tap(S.menu); acting.tap(S.settings)
            assertEquals(Own.PAGE, hands.own)
            acting.tap(S.settings_bubble_preview)
            assertEquals("its own settings have a picture of it", Own.PAGE, hands.own)
        } finally { Stage.now(View()); acting.close() }
        // Android keeps protected windows from the service, so it can't read there what is in front. The bubble keeps off them all the same.
        fun button() = WindowInspector.getGlobalWindowViews().any { it is BubbleButton && it.isShown }
        for (kind in listOf(OpenWidget::class.java, Assistant::class.java)) {
            front("com.example.chat")
            Acting(kind, Intent().setAction("Type")).run {
                assertEquals(kind.simpleName, Own.PAGE, Hands.live!!.own)
                assertFalse(kind.simpleName, button())
                control.pause(); settle()
                assertEquals(kind.simpleName, Own.NO, Hands.live!!.own)
                if (kind == Assistant::class.java) {
                    assertFalse("the assistant is still visible", button())
                    control.stop(); settle()
                }
                assertTrue(kind.simpleName, button())
                if (kind == Assistant::class.java) control.restart().start()
                control.resume()
                close()
            }
        }
    }

    @Test fun theStepThatIsLeftToThePersonStaysAsLongAsTheyNeed() {
        for ((set, stays, gone) in listOf(Triple(0, 3500L, 1000L), Triple(30_000, 29_000L, 2000L))) {
            val scene = scenes.single { it.name == "BubbleQuestionStop" }
            Stage.use(scene, Look(dpi = 160)) {
                access.setNonInteractiveUiTimeout(set)
                try {
                    show(scene.view); pass(2000)
                    tap(S.bubble_show_app)
                    // Without the time that settling takes.
                    board.update(View(Mode.DONE, outcome = terp.core.Outcome(terp.core.Status.DECLINED, "Okay, I left it alone.")))
                    pass(stays)
                    assertTrue("$set: gone too soon", board.note is Note.Stopped)
                    pass(gone)
                    assertNull("$set", board.note)
                } finally { access.setNonInteractiveUiTimeout(0) }
            }
        }
    }

    // Rows and folds

    private fun List<android.view.View>.nodes() = flatMap { it.all() }.filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(true) }

    @Test fun aRowThatOnlyOpensIsNotCalledNotSelected() {
        val lists = scenes.filter { it.page in listOf(Page.History, Page.Routines) }
        assertTrue(lists.size > 3)
        for (scene in lists) for (look in listOf(Look(dpi = 160), Look(1000, 700, dpi = 160))) Stage.draw(scene, look) { windows ->
            val rows = windows.nodes().filter { SemanticsProperties.Heading in it.config && it.config.getOrNull(SemanticsProperties.Selected) == false }
            assertEquals("${scene.name} $look", emptyList<String>(), rows.map { it.config.getOrNull(SemanticsProperties.Text).toString() })
        }
    }

    @Test fun whatFoldsSaysSo() {
        fun check(page: Page, name: Int) = Stage.use(Scene("Reader"), Look(dpi = 160)) {
            val acting = Acting.page(page)
            fun fold() = WindowInspector.getGlobalWindowViews().nodes().first { node -> SemanticsActions.OnClick in node.config && node.config.getOrNull(SemanticsProperties.Text)?.any { it.text == app.getString(name) } == true }.config
            try {
                acting.wait(name)
                repeat(2) {
                    assertFalse(SemanticsProperties.Selected in fold() || SemanticsActions.Collapse in fold())
                    fold()[SemanticsActions.Expand].action!!(); acting.settle()
                    assertFalse(SemanticsProperties.Selected in fold() || SemanticsActions.Expand in fold())
                    fold()[SemanticsActions.Collapse].action!!(); acting.settle()
                }
            } finally { acting.close() }
        }
        check(Page.Claude, S.brain_where)
        // The voices of a phone come from Android, so here they are made up.
        Stage.draw(scenes.single { it.name == "MindVoice" }, Look(dpi = 160)) { windows ->
            fun row() = windows.nodes().first { node -> SemanticsActions.OnClick in node.config && node.config.getOrNull(SemanticsProperties.Text)?.any { it.text == app.getString(S.brain_voice) } == true }.config
            assertFalse(SemanticsProperties.Selected in row())
            row()[SemanticsActions.Expand].action!!(); Stage.settle()
            assertFalse(SemanticsProperties.Selected in row())
            row()[SemanticsActions.Collapse].action!!(); Stage.settle()
            assertTrue(SemanticsActions.Expand in row())
        }
    }

    // Where it goes on when what was tapped is gone

    private fun made(name: String) = scenes.single { it.name == name }
    /** The real app. Each settle takes nine seconds of Android's clock. */
    private fun open(page: Page, what: String = "", scene: Scene = Scene("Reader"), on: Boolean = true, text: Float = 1f, act: Acting<*>.() -> Unit) = Stage.use(scene, Look(412, 1600, dpi = 160, text = text)) {
        reader(on)
        front(app.packageName)
        val acting = Acting.page(page, what)
        try { acting.act() } finally { acting.close() }
    }
    private fun spoken(node: SemanticsNode) = node.config.getOrNull(SemanticsProperties.ContentDescription)?.joinToString() ?: node.config.getOrNull(SemanticsProperties.Text).orEmpty().joinToString { it.text }
    private fun all() = WindowInspector.getGlobalWindowViews().nodes().filter { it.layoutInfo.isPlaced }
    private fun focused() = all().filter { it.config.getOrNull(SemanticsProperties.Focused) == true }.map(::spoken)
    /** Focus moves after 400 ms of real time. */
    private fun Acting<*>.goesTo(name: String) { repeat(30) { if (focused() == listOf(name)) return; settle(1) }; assertEquals(listOf(name), focused()) }
    private fun name(id: Int, vararg what: Any) = app.getString(id, *what)

    @Test fun undoWaitsForTheReaderAndIsWhereItGoesOn() {
        fun check(page: Page, scene: Scene, what: Acting<*>.() -> Unit, back: () -> Boolean) {
            open(page, scene = scene) {
                what(); goesTo(name(S.undo))
                turn(); goesTo(name(S.undo))
                tap(S.undo); settle()
                assertTrue("$page", back())
                assertNull("$page", says(S.undo))
            }
            open(page, scene = scene, on = false) {
                what(); wait(S.undo); settle(4)
                assertEquals("$page", emptyList<String>(), focused())
                turn()
                assertNull("$page: without a reader it goes by itself", says(S.undo))
            }
        }
        check(Page.History, made("ListsHistory"), { tap("Open my calendar"); tap(S.lists_delete_one) }) { app.history.all.size == 3 }
        check(Page.Private, made("ListsPrivate"), { tap(name(S.lists_remove_item, "My bank")); tap(S.lists_allow) }) { app.closed.all.any { it.name == "My bank" } }
        val note = app.getString(S.leaves_forget_note, "Priya likes tea")
        check(Page.Memory, Scene("Reader", fill = { notes.add("Priya likes tea") }), { tap(note) }) { app.notes.all == listOf("Priya likes tea") }
        // Here "Undo" asks first.
        open(Page.AddPrivate, scene = made("ListsAdd")) { tap("Calculator"); goesTo(name(S.undo)) }
        open(Page.History, scene = made("ListsHistory")) {
            tap("Open my calendar"); tap(S.lists_delete_one); tap(S.settings)
            assertNull("another page", says(S.undo))
        }
    }

    @Test fun theNextOneIsWhereItGoesOn() {
        open(Page.NewPrivate, scene = made("ListsReplace")) {
            for (site in listOf("example.com", "example.org")) { type(site); tap(S.lists_add) }
            tap(name(S.lists_remove_item, "example.com"))
            goesTo(name(S.lists_remove_item, "example.org"))
            tap(name(S.lists_remove_item, "example.org"))
            goesTo(name(S.lists_sites))
        }
        open(Page.RoutineEdit) {
            tap(name(S.lists_step_options, 1)); tap(name(S.lists_app_detail, name(S.lists_remove), name(S.lists_step, 1)))
            goesTo(name(S.lists_add_step))
        }
        open(Page.Language, "speak") {
            tap("German, Deutsch")
            assertEquals("de", app.settings.all.language)
            goesTo("German, Deutsch")
        }
        Stage.draw(made("MindVoice"), Look(dpi = 160)) {
            reader(true)
            fun tap(id: Int) { all().last { it.named(name(id)) }.config[SemanticsActions.OnClick].action!!(); Stage.settle(true) }
            tap(S.brain_voice); tap(S.brain_auto)
            assertTrue("${focused()}", until(5000) { focused().singleOrNull()?.startsWith(name(S.brain_voice)) == true })
        }
    }

    @Test fun aKeyIsPastedAndNeverSaid() {
        val kept = Terp::class.java.getDeclaredField("keys").apply { isAccessible = true }
        open(Page.Claude, scene = Scene("Reader", fill = { kept.set(this, object : Keys { override fun get(name: String) = "old-key"; override fun set(name: String, key: String?) = Unit }) })) {
            tap(S.brain_replace); goesTo(name(S.lists_app_detail, name(S.brain_key), name(S.brain_replace_key)))
            fun field() = all().single { it.config.getOrNull(SemanticsProperties.Focused) == true }.config
            assertEquals(name(S.brain_key_empty), field()[SemanticsProperties.StateDescription])
            app.getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("", " sk-12345\n"))
            assertTrue(field()[SemanticsActions.CustomActions].single().action()); settle()
            assertEquals(app.resources.getQuantityString(R.plurals.brain_key_letters, 8, 8), field()[SemanticsProperties.StateDescription])
            assertTrue(all().none { "12345" in it.config.toString() })
        }
    }

    /** After a touch a button takes no focus by itself. */
    @Test fun theButtonThatOpenedSomethingIsWhereItComesBackTo() {
        for (on in listOf(true, false)) {
            fun Acting<*>.back(id: Int) = if (on) goesTo(name(id)) else { settle(4); assertEquals(emptyList<String>(), focused()) }
            open(Page.Home, on = on, text = 2f) { tap(S.menu); tap(S.close); back(S.menu) }
            open(Page.Settings, on = on) { tap(S.settings_search); tap(S.back); back(S.settings_search) }
            open(Page.Memory, on = on, scene = made("LeavesMemory")) { tap(S.leaves_everything); tap(S.leaves_keep_them); back(S.leaves_everything) }
            open(Page.Help, on = on) { tap(S.look_delete_all); tap(S.look_keep); back(S.look_delete_all) }
        }
    }

    // What it says

    @Test fun aSearchSaysHowManyAreLeft() {
        fun one() = app.resources.getQuantityString(R.plurals.settings_results, 1, 1)
        for ((page, scene, word) in listOf(Triple(Page.History, "ListsHistory", "timer"), Triple(Page.AddPrivate, "ListsAdd", "calc"))) for (on in listOf(true, false)) open(page, scene = made(scene), on = on) {
            wait(if (page == Page.History) "Open my calendar" else "Calendar")
            assertNull(says(one())); announced()
            type(word)
            assertEquals("$scene $on", on, one() in announced())
            assertEquals("$scene $on", on, says(one()) != null)
        }
        open(Page.Language, "speak") {
            wait(S.look_search); announced()
            type("Deut")
            assertTrue(one() in announced())
            // The voice of the page can't read another writing. The name in it is marked as what it is.
            val german = all().flatMap { it.config.getOrNull(SemanticsProperties.Text).orEmpty() }.single { it.text == "German, Deutsch" }
            assertEquals(listOf("de"), german.spanStyles.mapNotNull { it.item.localeList?.single()?.language })
        }
    }

    @Test fun whatIsDeletedIsSaidAtTheEnd() = open(Page.Help, "delete") {
        val vault = if (Security.getProvider("AndroidKeyStore") == null) KeptForWeeksTest.Vault() else null
        vault?.let(Security::addProvider)
        access.setNonInteractiveUiTimeout(60_000)
        try { tap(S.look_delete); wait(S.look_deleted); assertNull(says(S.look_deleting)) }
        finally { access.setNonInteractiveUiTimeout(0); vault?.let { Security.removeProvider(it.name) } }
    }

    @Test fun statesSayWhatOnlyTheEyeSaw() {
        fun live(scene: String) = Stage.draw(made(scene), Look(dpi = 160)) { windows ->
            val row = windows.nodes().first { node -> node.config.getOrNull(SemanticsProperties.Text)?.firstOrNull()?.text in listOf(name(S.brain_claude), name(S.brain_none)) }
            assertEquals("the minutes of $scene", scene != "MindThinking", SemanticsProperties.LiveRegion in row.config)
        }
        live("MindThinking"); live("MindNone")
        Stage.draw(made("MindThinking"), Look(dpi = 160)) { windows ->
            val model = windows.nodes().single { it.config.getOrNull(SemanticsActions.CustomActions)?.any { it.label == name(S.bubble_copy) } == true }.config
            assertTrue(model[SemanticsActions.CustomActions].single().action())
            assertEquals(app.settings.all.model, app.getSystemService(ClipboardManager::class.java).primaryClip!!.getItemAt(0).text)
        }
        Stage.draw(made("SettingsHide"), Look(dpi = 160)) { windows ->
            val locked = windows.nodes().filter { name(S.settings_private_hidden) in it.config.getOrNull(SemanticsProperties.StateDescription).orEmpty() }
            assertTrue(locked.isNotEmpty() && locked.all { SemanticsProperties.ToggleableState in it.config })
        }
        Stage.draw(Scene("Reader", Page.Home, alone = { Dressed { Press("Try it", busy = true) {} } }), Look(dpi = 160)) { windows ->
            assertEquals(name(S.bubble_working), windows.nodes().single { it.named("Try it") }.config[SemanticsProperties.StateDescription])
        }
    }

    @Test fun theErrorOfAFieldIsSaidOnce() {
        Stage.draw(Scene("Reader", Page.Home, alone = { Dressed { Entry("Name", "x", {}, wrong = "Too short") } }), Look(dpi = 160)) {
            fun live() = SemanticsProperties.LiveRegion in all().single { node -> node.config.getOrNull(SemanticsProperties.Text)?.any { it.text == "Too short" } == true }.config
            fun field() = all().single { SemanticsActions.SetText in it.config }.config
            assertTrue(live())
            field()[SemanticsActions.RequestFocus].action!!(); Stage.settle(true)
            assertFalse("the field says it itself", live())
            assertEquals("Too short", field()[SemanticsProperties.Error])
        }
    }

    @Test fun oneVoiceReadsTheAnswer() {
        for (on in listOf(true, false)) {
            reader(on)
            val voice = PhoneVoice(app, app.settings)
            val work = MainScope().launch(start = CoroutineStart.UNDISPATCHED) { voice.speak("It is nine.") }
            try { assertEquals(if (on) null else "It is nine.", until(1000) { voice.current.value != null }.let { voice.current.value?.text }) } finally { work.cancel(); Stage.settle() }
        }
    }

    // A keyboard

    @Test fun theKeyboardComesBackToMenu() {
        // Below the page, on a low screen at its end, and in the title with and without its word.
        for (look in listOf(Look(dpi = 160, text = 2f), Look(640, 430, dpi = 160, text = 2f), Look(640, 360, dpi = 160, text = 2f), Look(400, 360, dpi = 160, text = 2f)))
            for (page in listOf(Page.Home, Page.Settings, Page.History)) Stage.use(Scene("Reader"), look) {
                val control = Robolectric.buildActivity(ComponentActivity::class.java).setup()
                try {
                    lateinit var ui: Pages
                    control.get().setContent {
                        // As in KeyboardTest: a window without a phone doesn't leave the touch mode.
                        val keyboard = remember { object : InputModeManager {
                            override val inputMode = InputMode.Keyboard
                            override fun requestInputMode(inputMode: InputMode) = inputMode == InputMode.Keyboard
                        } }
                        val scope = rememberCoroutineScope()
                        val way = remember { mutableStateOf(listOf("Home ")) }
                        ui = remember { Pages(app, way, scope).apply { microphone = true; access = true } }
                        Dressed { CompositionLocalProvider(LocalInputModeManager provides keyboard) { PagesView(ui) { place -> when (place.page) {
                            Page.Settings -> SettingsPage(ui)
                            Page.History -> HistoryPage(ui)
                            else -> HomePage(ui)
                        } } } }
                    }
                    fun settle() { Stage.settle(true); Stage.shot(control.get().window.decorView).recycle(); Stage.settle() }
                    settle()
                    if (page != Page.Home) { ui.open(page); settle() }
                    fun nodes() = listOf(control.get().window.decorView).nodes()
                    fun button(id: Int) = nodes().last { it.named(app.getString(id)) && SemanticsActions.OnClick in it.config }
                    fun focused() = nodes().filter { it.config.getOrNull(SemanticsProperties.Focused) == true }.any { it.named(app.getString(S.menu)) }
                    // The page may still be reading its files on another thread.
                    fun returned(): Boolean { repeat(4) { if (focused()) return true; settle() }; return focused() }
                    fun open() {
                        button(S.menu).config[SemanticsActions.RequestFocus].action!!(); settle()
                        assertTrue("$look $page: the test itself", focused())
                        button(S.menu).config[SemanticsActions.OnClick].action!!(); settle()
                        assertTrue(ui.menu)
                    }
                    open()
                    button(S.close).config[SemanticsActions.OnClick].action!!(); settle()
                    assertFalse(ui.menu)
                    assertTrue("$look $page: lost after Close", returned())
                    open()
                    control.get().onBackPressedDispatcher.onBackPressed(); settle()
                    assertFalse(ui.menu)
                    assertTrue("$look $page: lost after Back", returned())
                    open()
                    ui.open(if (page == Page.History) Page.Settings else Page.History); settle()
                    assertFalse("$look $page: another page starts at its top", focused())
                } finally { control.pause().stop().destroy() }
            }
    }
}
