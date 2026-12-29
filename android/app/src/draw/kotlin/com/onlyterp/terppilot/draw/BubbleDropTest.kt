package com.onlyterp.terppilot.draw

import android.graphics.Point
import android.graphics.Rect
import android.os.SystemClock
import android.view.MotionEvent
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityWindowInfo
import android.view.accessibility.AccessibilityWindowInfo.*
import android.view.inspector.WindowInspector
import com.onlyterp.terppilot.bubble.BubbleButton
import com.onlyterp.terppilot.bubble.CardWindow
import com.onlyterp.terppilot.hands.Hands
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.View

/** Where somebody lets go of the bubble, it stays. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class BubbleDropTest {
    private val button get() = WindowInspector.getGlobalWindowViews().filterIsInstance<BubbleButton>().single()

    /** The middle of the bubble is brought to [to]. */
    private fun drag(to: Point) {
        val from = SystemClock.uptimeMillis()
        for ((action, y) in listOf(MotionEvent.ACTION_DOWN to 0, MotionEvent.ACTION_MOVE to to.y / 2, MotionEvent.ACTION_MOVE to to.y, MotionEvent.ACTION_UP to to.y)) {
            val event = MotionEvent.obtain(from, SystemClock.uptimeMillis(), action, to.x.toFloat(), y.toFloat(), 0)
            button.dispatchTouchEvent(event)
            event.recycle()
        }
        Stage.settle()
    }

    @Test fun itStaysWhereItWasLetGoAlsoAboveTheKeyboard() {
        for (look in listOf(Look(dpi = 160), Look(width = 360, height = 640, dpi = 320))) Stage.use(Scene("Drop"), look) {
            show(View())
            val unit = look.dpi / 160
            val high = look.height * unit
            fun top() = place(button).y
            fun half() = this.app.look.all.size.dp * unit / 2
            fun near(what: String, wanted: Int) = assertEquals("$what, $look", wanted.toFloat(), (top() + half()).toFloat(), 2f)

            for (share in listOf(.2f, .5f, .8f)) {
                val y = (high * share).toInt()
                drag(Point(look.width * unit, y))
                near("no keyboard", y)
            }
            val before = top()
            val kept = this.app.look.all.height
            keyboard()
            val keys = high - Stage.keys
            assertTrue("above the keyboard", top() + 2 * half() <= keys)
            Stage.keys = 0; again(); assertEquals("the keyboard came and went", before, top())
            assertEquals(kept, this.app.look.all.height)

            keyboard()
            for (y in listOf(keys / 4, keys / 2, keys - 12 * unit - half())) {
                drag(Point(look.width * unit, y))
                near("with the keyboard", y)
            }
        }
    }

    /** On its side a phone may give the whole screen to the keyboard, and tells nobody how high the keys are. */
    @Test fun aKeyboardOverTheWholeScreenHasTheBubbleOffItsKeys() = Stage.use(Scene("Drop"), Look(915, 412, dpi = 160)) {
        val hands = Hands.live!!
        fun buttons() = WindowInspector.getGlobalWindowViews().filterIsInstance<BubbleButton>()
        fun window(kind: Int, box: Rect) = AccessibilityWindowInfo().also { shadowOf(it).run { setType(kind); setFocused(kind == TYPE_APPLICATION); setBoundsInScreen(box) } }
        fun keys(box: Rect?) {
            shadowOf(hands).setWindows(listOfNotNull(window(TYPE_APPLICATION, Rect(0, 0, 915, 412)), box?.let { window(TYPE_INPUT_METHOD, it) }))
            hands.onAccessibilityEvent(AccessibilityEvent(AccessibilityEvent.TYPE_WINDOWS_CHANGED)); pass(1000)
        }
        show(View()); keys(null)
        val before = place(buttons().single())
        val whole = Rect(0, 0, 915, 412)
        for (round in 1..2) {
            keys(whole); assertEquals("over the keys, round $round", 0, buttons().size)
            keys(null); assertEquals("back again, round $round", before, place(buttons().single()))
        }
        // One that floats somewhere else is in nobody's way. One at the bottom says how high it is.
        keys(Rect(100, 200, 400, 380)); assertEquals(before, place(buttons().single()))
        Stage.keys = 200; keys(Rect(0, 212, 915, 412)); again()
        assertTrue(place(buttons().single()).y + buttons().single().height <= 212)
        Stage.keys = 0; again(); assertEquals("it closes", before, place(buttons().single()))
        // "Stop" stays in reach, at the end where no keys are.
        keys(whole); show(View(View.Mode.WORKING, "Text Priya", run = 7))
        val card = WindowInspector.getGlobalWindowViews().filterIsInstance<CardWindow>().single()
        for (it in listOf(card, buttons().single())) assertTrue("${place(it)} ${it.height}", place(it).y + it.height <= 412 * .4f)
        show(View()); assertEquals(0, buttons().size)
        keys(null); assertEquals(before, place(buttons().single()))
    }

    /** As when the insets change. */
    private fun Stage.Hand.again() { bubble.javaClass.getDeclaredMethod("place").apply { isAccessible = true }.invoke(bubble); Stage.settle() }
}
