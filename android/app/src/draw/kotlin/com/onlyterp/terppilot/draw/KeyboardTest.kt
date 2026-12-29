package com.onlyterp.terppilot.draw

import android.os.Looper
import android.view.KeyEvent
import java.time.Duration
import org.robolectric.Shadows.shadowOf
import android.view.InputDevice
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.input.InputMode
import androidx.compose.ui.input.InputModeManager
import androidx.compose.ui.platform.LocalInputModeManager
import androidx.compose.ui.focus.onFocusChanged
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.focusable
import androidx.compose.foundation.layout.*
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.layout.boundsInWindow
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getAllSemanticsNodes
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.unit.dp
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.ui.*
import com.onlyterp.terppilot.widgets.OpenWidget
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class KeyboardTest {
    @Test fun escapeClosesWidgetWithoutSending() {
        val control = Robolectric.buildActivity(OpenWidget::class.java).create()
        try {
            val widget = control.get()
            widget.dispatchKeyEvent(KeyEvent(KeyEvent.ACTION_DOWN, KeyEvent.KEYCODE_ESCAPE))
            assertEquals(false, widget.isFinishing)
            widget.dispatchKeyEvent(KeyEvent(KeyEvent.ACTION_UP, KeyEvent.KEYCODE_ESCAPE))
            assertEquals(true, widget.isFinishing)
        } finally {
            control.destroy()
        }
    }

    @Test fun configurationChangeKeepsDraftAndQuestionOnlyForTheSameItem() {
        Stage.set(Look(dpi = 160))
        val control = Robolectric.buildActivity(ComponentActivity::class.java).setup()
        try {
            lateinit var draft: MutableState<String>
            lateinit var question: MutableState<Boolean>
            fun form(item: String) {
                control.get().setContent {
                    draft = rotating("text") { mutableStateOf("") }
                    question = rotating("question", item) { mutableStateOf(false) }
                }
                Stage.settle()
            }
            form("Morning")
            draft.value = "Set a timer"
            question.value = true
            control.recreate()
            form("Morning")
            assertEquals("Set a timer", draft.value)
            assertEquals(true, question.value)
            control.recreate()
            form("Evening")
            assertEquals(false, question.value)
        } finally {
            control.pause().stop().destroy()
        }
    }

    /** The last line is the only one with much ink. The cursor stands behind it. */
    @Test fun aFieldThatShrinksStillShowsItsCursor() {
        Stage.set(Look(dpi = 160, dark = false))
        Stage.clock()
        val control = Robolectric.buildActivity(ComponentActivity::class.java).setup()
        try {
            var most by mutableIntStateOf(6)
            var room by mutableStateOf(400.dp)
            val focus = FocusRequester()
            control.get().setContent { Dressed { Column(Modifier.heightIn(max = room)) { Entry("Request", "i\n".repeat(7) + "MMMMMMMMMMMMMMMMMMMM", {}, Modifier.focusRequester(focus), multiline = true, most = most) } } }
            fun ink(): Int {
                repeat(3) { Stage.settle(); Stage.shot(control.get().window.decorView) }
                val shot = Stage.shot(control.get().window.decorView)
                // A line that is dark all the way is the border.
                return (0 until 300).map { y -> (60 until 200).count { x -> android.graphics.Color.red(shot.getPixel(x, y)) < 90 } }.filter { it < 140 }.sum()
            }
            Stage.settle()
            focus.requestFocus()
            val before = ink()
            most = 2
            val after = ink()
            most = 6
            ink()
            // The keyboard opens: the page gets smaller, not the field's own limit.
            room = 130.dp
            val pressed = ink()
            room = 400.dp
            ink()
            for (step in 1..100) { room = (200 - step).dp; Stage.settle(); Stage.shot(control.get().window.decorView) }
            val low = ink()
            for (now in listOf(after, pressed, low)) org.junit.Assert.assertTrue("$before: $after $pressed $low", now > before / 2)
        } finally {
            control.pause().stop().destroy()
        }
    }

    /** A headless window has no hardware keyboard and cannot leave Android's touch mode. */
    private class Mode(override val inputMode: InputMode) : InputModeManager { override fun requestInputMode(inputMode: InputMode) = inputMode == this.inputMode }

    /** What was pressed is gone with its page. Android would go on with "Home" in the bar. */
    @Test fun whoeverUsesTheKeysStartsAtTheTopOfThePageTheyOpened() {
        for (mode in listOf(InputMode.Keyboard, InputMode.Touch)) {
            Stage.set(Look(dpi = 160)); Stage.clock()
            val control = Robolectric.buildActivity(ComponentActivity::class.java).setup()
            try {
                lateinit var ui: Pages
                control.get().setContent {
                    val scope = rememberCoroutineScope()
                    ui = remember { Pages(Terp.here, mutableStateOf(listOf(Place(Page.Settings).toString())), scope) }
                    Dressed { CompositionLocalProvider(LocalInputModeManager provides Mode(mode)) {
                        PagesView(ui) { place -> Sheet(ui, place.page.name) { Press("${place.page} one") {}; Press("${place.page} two") {} } }
                    } }
                }
                val root = control.get().window.decorView
                // On a phone every frame is drawn, and only then the page is laid out.
                fun settle() = repeat(20) { shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(16)); Stage.shot(root).recycle() }
                fun chosen() = root.all().filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(true) }.filter { it.config.getOrNull(SemanticsProperties.Focused) == true }
                    .map { (it.config.getOrNull(SemanticsProperties.ContentDescription).orEmpty() + it.config.getOrNull(SemanticsProperties.Text).orEmpty().map { it.text }).first() }.toList()
                settle()
                assertEquals("nothing is chosen when the app starts", emptyList<String>(), chosen())
                ui.open(Page.Bubble); settle()
                assertEquals("$mode: a page below", if (mode == InputMode.Keyboard) listOf(Terp.here.getString(R.string.back)) else emptyList(), chosen())
                // A page of the bar has no "Back". Nothing is chosen for the person there.
                ui.open(Page.History); settle()
                assertTrue("$mode: ${chosen()}", chosen().none { it.startsWith("History") })
            } finally { control.pause().stop().destroy(); Stage.settle() }
        }
    }

    /** The card is round. An outline with square corners would be cut there. */
    @Test fun theOutlineOfTheFirstAndTheLastRowIsAsRoundAsTheirCard() {
        Stage.set(Look(dpi = 160, dark = false)); Stage.clock()
        val control = Robolectric.buildActivity(ComponentActivity::class.java).setup()
        try {
            val at = List(3) { FocusRequester() }
            val places = arrayOfNulls<Rect>(3)
            var ink = 0
            control.get().setContent { Dressed {
                ink = tones.ink.toArgb()
                CompositionLocalProvider(LocalInputModeManager provides Mode(InputMode.Keyboard)) { Box(Modifier.padding(20.dp)) {
                    fun row(i: Int): @Composable () -> Unit = { Box(Modifier.fillMaxWidth().height(64.dp).onGloballyPositioned { places[i] = it.boundsInWindow() }.focusRequester(at[i]).keyFrame().focusable()) }
                    Rows(row(0), row(1), row(2))
                } }
            } }
            Stage.settle()
            for (i in 0..2) {
                assertTrue(at[i].requestFocus())
                repeat(3) { Stage.settle(); Stage.shot(control.get().window.decorView).recycle() }
                val shot = Stage.shot(control.get().window.decorView)
                val box = places[i]!!
                /** From a corner inwards: 1 is where a square one has its line, 7 where the line of a round one is. */
                fun ink(left: Boolean, top: Boolean, inwards: Int) = shot.getPixel((if (left) box.left + inwards else box.right - 1 - inwards).toInt(), (if (top) box.top + inwards else box.bottom - 1 - inwards).toInt()) == ink
                for (left in listOf(true, false)) for (top in listOf(true, false)) {
                    val round = i == 0 && top || i == 2 && !top
                    assertEquals("row $i, left $left, top $top: the corner", !round, ink(left, top, 1))
                    assertEquals("row $i, left $left, top $top: the bow", round, ink(left, top, 7))
                }
                shot.recycle()
            }
        } finally { control.pause().stop().destroy() }
    }

    @Test fun tabLeavesMultilineFieldAndBothKeysActivateOnce() {
        Stage.set(Look(dpi = 160))
        val control = Robolectric.buildActivity(ComponentActivity::class.java)
        try {
            val activity = control.setup().get()
            val focus = FocusRequester()
            var text by mutableStateOf("")
            var clicks = 0
            var button = false
            activity.setContent {
                Dressed {
                    // A headless window has no hardware keyboard and cannot leave Android's touch mode.
                    val keyboard = remember { object : InputModeManager {
                        override val inputMode = InputMode.Keyboard
                        override fun requestInputMode(inputMode: InputMode) = inputMode == InputMode.Keyboard
                    } }
                    CompositionLocalProvider(LocalInputModeManager provides keyboard) {
                        Column {
                            Entry("Request", text, { text = it }, Modifier.focusRequester(focus), lines = 2)
                            Press("Next", modifier = Modifier.onFocusChanged { button = it.isFocused }) { clicks++ }
                        }
                    }
                }
            }
            Stage.settle()
            val root = activity.window.decorView.all().filterIsInstance<ViewRootForTest>().single()
            assertEquals(true, focus.requestFocus())
            Stage.settle()
            fun press(code: Int, modifiers: Int = 0) {
                for (action in listOf(KeyEvent.ACTION_DOWN, KeyEvent.ACTION_UP))
                    root.sendKeyEvent(androidx.compose.ui.input.key.KeyEvent(KeyEvent(0, 0, action, code, 0, modifiers, -1, 0, 0, InputDevice.SOURCE_KEYBOARD)))
                Stage.settle()
            }
            press(KeyEvent.KEYCODE_TAB)
            assertEquals("", text)
            assertEquals("Tab to Next", true, button)
            press(KeyEvent.KEYCODE_ENTER)
            assertEquals(1, clicks)
            press(KeyEvent.KEYCODE_SPACE)
            assertEquals(2, clicks)
            press(KeyEvent.KEYCODE_TAB, KeyEvent.META_SHIFT_ON)
            assertEquals("Shift+Tab back to field", false, button)
            assertEquals("", text)
        } finally {
            control.pause().stop().destroy()
        }
    }
}
