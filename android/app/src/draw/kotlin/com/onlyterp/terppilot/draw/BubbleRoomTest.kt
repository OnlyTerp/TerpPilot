package com.onlyterp.terppilot.draw

import android.view.MotionEvent
import android.view.inspector.WindowInspector
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.*
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.bubble.Board
import com.onlyterp.terppilot.bubble.BubbleButton
import com.onlyterp.terppilot.bubble.CardWindow
import com.onlyterp.terppilot.draw.Stage.Hand
import com.onlyterp.terppilot.kit.Tones
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowSystemClock

/** What has to be in sight in the cards at the bubble where there is hardly room for them. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class BubbleRoomTest {
    private val looks = listOf(Look(), Look(280, 653, text = 2f, bold = true), Look(320, 690, text = 1.3f, language = "de"), Look(360, 780, text = 2f, language = "ar"),
        Look(412, 915, text = 2f), Look(800, 330, 320, 2f, "de"), Look(800, 330, 320))

    private fun use(name: String, look: Look, then: Boolean = true, act: Hand.() -> Unit) = bubbleScenes.single { it.name == name }.let { scene ->
        Stage.use(scene, look) { show(scene.view); if (scene.view.question != null) pass(2000); if (then) scene.then(this); Stage.settle(); act() }
    }
    private val card get() = WindowInspector.getGlobalWindowViews().filterIsInstance<CardWindow>().single()
    private fun nodes(merged: Boolean = true) = card.all().filterIsInstance<ViewRootForTest>().single().semanticsOwner.getAllSemanticsNodes(merged).filter { it.layoutInfo.isPlaced }
    private fun SemanticsNode.says(text: String) = config.getOrNull(SemanticsProperties.Text)?.any { it.text == text } == true || config.getOrNull(SemanticsProperties.ContentDescription)?.contains(text) == true
    private fun button(text: String) = nodes().find { SemanticsActions.OnClick in it.config && it.says(text) }
    private fun Hand.words(id: Int, vararg with: Any) = (bubble.javaClass.getDeclaredField("words").apply { isAccessible = true }.get(bubble) as android.content.Context).getString(id, *with)
    private val Hand.unit get() = app.resources.displayMetrics.density
    private fun whole(what: String, node: SemanticsNode?) {
        assertNotNull(what, node)
        assertEquals(what, node!!.size.height.toFloat(), node.boundsInWindow.height, 1f)
        assertEquals(what, node.size.width.toFloat(), node.boundsInWindow.width, 1f)
    }
    /** From its first line on. */
    private fun Hand.starts(what: String, text: String) {
        val node = nodes(false).single { it.says(text) }
        assertEquals("$what: the first line of “$text”", node.positionInWindow.y, node.boundsInWindow.top, 1f)
        assertTrue("$what: ${node.boundsInWindow}", node.boundsInWindow.height >= 20 * unit)
    }

    @Test fun `what came back opens at its warning, the buttons stand whole above the keyboard, and what is typed is in sight`() {
        for (look in looks) use("BubbleDraftLeft", look) {
            // Where the warning leaves no room for the request, the way to read it stands in the place of "Do it".
            fun buttons(what: String, main: Int = S.bubble_do) {
                for (id in listOf(main, S.cancel)) whole("$look $what ${words(id)}", button(words(id)))
                assertTrue("$look $what: above the keyboard", place(card).y + card.height <= app.resources.displayMetrics.heightPixels - Stage.keys)
            }
            val sees = nodes().single { SemanticsActions.SetText in it.config }.boundsInWindow.height >= 24 * unit
            val starts = button(words(S.bubble_do)) != null
            assertTrue("$look: started without having seen it", sees || !starts)
            buttons("opened", if (starts) S.bubble_do else S.bubble_review)
            starts("$look", words(S.bubble_draft_left))
            type("Text Priya that I’m ten minutes late, and Tom that he can start")
            repeat(3) { Stage.settle(); Stage.shot(card).recycle() }
            buttons("typed")
            whole("$look: the field", nodes().single { SemanticsActions.SetText in it.config })
            assertEquals(emptyList<String>(), nodes(false).filter { it.says(words(S.bubble_edit)) }.map { "$look: this is the field, not the page to read" })
        }
    }

    @Test fun `an answer that can not be read aloud starts at its top, says why, and Close stands whole`() {
        for (look in looks) use("BubbleMute", look) {
            starts("$look", "The museum opens at ten tomorrow. The last tour starts at four, and it is free on Sundays.")
            starts("$look", words(S.phone_no_voice))
            whole("$look", button(words(S.close)))
            // Without much room the sentence stands where the button was.
            assertEquals("$look", look.text < 1.8f && look.height > 400, button(words(S.bubble_read)) != null)
        }
    }

    private fun Hand.hears(on: Boolean) { (bubble.javaClass.getDeclaredField("board").apply { isAccessible = true }.get(bubble) as Board).hears = on; Stage.settle() }

    @Test fun `while it listens to an answer the bubble is lime at every size, and it says that it listens`() {
        val lime = Tones.lime.toArgb()
        val amber = Tones.night.ask.toArgb()
        for (look in looks.filter { it.width != 280 && !(it.height < 400 && it.text > 1) }) use("BubbleQuestionSpoken", look) {
            fun dress() = WindowInspector.getGlobalWindowViews().filterIsInstance<BubbleButton>().single().dress
            val before = dress()
            assertEquals("$look", amber to amber, before.ring to before.bars)
            hears(true)
            assertEquals("$look", lime to lime, dress().ring to dress().bars)
            assertEquals("$look", before.name to words(S.bubble_listening), dress().name to dress().state)
            hears(false)
            assertEquals("$look", before, dress())
        }
        // The bubble has no place beside this card, so the card shows it in the row for the voice.
        use("BubbleQuestionSpoken", Look(280, 653, text = 2f, bold = true)) {
            fun ring(colour: Int) = nodes().single { it.config.getOrNull(SemanticsProperties.TraversalIndex) == 3.5f }.boundsInWindow.let { at -> Stage.shot(card).let { shot ->
                (at.top.toInt() until at.bottom.toInt()).sumOf { y -> (at.left.toInt() until (at.left + 48 * unit).toInt()).count { x -> shot.getPixel(x, y) == colour } }.also { shot.recycle() }
            } }
            assertTrue(ring(amber) > 100 && ring(lime) == 0)
            hears(true)
            assertTrue(ring(lime) > 100 && ring(amber) == 0)
            hears(false)
            assertTrue(ring(amber) > 100 && ring(lime) == 0)
        }
    }

    @Test fun `whoever chose to type and never allowed the microphone gets the field with one tap, everybody else the note`() {
        use("BubbleMicOffTypist", Look()) {
            assertTrue(nodes().any { SemanticsActions.SetText in it.config })
            assertFalse(there(S.bubble_turn_on))
        }
        use("BubbleMicOff", Look()) {
            assertTrue(there(S.bubble_turn_on))
            assertTrue(nodes().none { SemanticsActions.SetText in it.config })
        }
    }

    @Test fun `the button of the steps says what it does now, in sight and aloud`() {
        for (look in looks) use("BubbleWorkingSteps", look, then = false) {
            fun shown(id: Int) = nodes(false).filter { SemanticsActions.OnClick in it.config }.flatMap(::texts).contains(words(id))
            assertTrue("$look", SemanticsActions.Expand in button(words(S.bubble_steps))!!.config)
            assertFalse("$look", shown(S.bubble_fewer))
            tap(S.bubble_steps)
            val hide = button(words(S.bubble_fewer))!!
            assertTrue("$look", SemanticsActions.Collapse in hide.config && SemanticsActions.Expand !in hide.config)
            assertTrue("$look: ${texts(hide)}", shown(S.bubble_fewer))
            hide.config[SemanticsActions.Collapse].action!!()
            Stage.settle()
            assertNotNull("$look", button(words(S.bubble_steps)))
        }
    }
    private fun texts(node: SemanticsNode): List<String> = node.config.getOrNull(SemanticsProperties.Text).orEmpty().map { it.text } + node.children.flatMap(::texts)

    @Test fun `a changed question keeps its yes on a phone on its side, and no button touches the edge of the card`() {
        for (name in listOf("BubbleQuestionAgain", "BubbleQuestionSpoken", "BubbleQuestionNumber")) use(name, Look(800, 330, 320, 2f, "de")) {
            for (id in listOf(S.bubble_yes_send, S.bubble_no_send)) {
                val at = button(words(id)).also { whole("$name ${words(id)}", it) }!!.boundsInWindow
                assertTrue("$name $at", at.top >= 8 * unit - 1 && card.height - at.bottom >= 8 * unit - 1 && card.width - at.right >= 8 * unit - 1)
            }
        }
    }

    @Test fun `what was asked stands above the answer to it, and the field keeps a line in sight`() {
        for (look in looks + Look(280, 653) + Look(360, 780, text = 2f)) use("BubbleTypingAnswer", look) {
            val field = nodes().single { SemanticsActions.SetText in it.config }
            whole("$look: the field", field)
            val shot = Stage.shot(card)
            // Only letters are this light, and the bubble is not in this window.
            fun light(y: Int) = ((20 * unit).toInt() until shot.width - (20 * unit).toInt()).any { x -> shot.getPixel(x, y).let { android.graphics.Color.red(it) > 200 && android.graphics.Color.blue(it) > 200 } }
            val letters = ((4 * unit).toInt() until field.boundsInWindow.top.toInt()).filter(::light)
            shot.recycle()
            // One row for everything has no room for it.
            if (look.height < 400) assertEquals("$look", emptyList<Int>(), letters)
            else assertTrue("$look: nobody sees the question from its top on, $letters", letters.isNotEmpty() && letters.first() >= 14 * unit && letters.last() - letters.first() >= 10 * unit)
        }
    }

    /** Its last choice may stand below the room it has. Then an arrow says so, and a finger brings it. */
    @Test fun `a question longer than its room can be read to its end above the field`() {
        var scrolled = 0
        for (look in looks.filter { it.height >= 400 }) use("BubbleTypingChoice", look) {
            val field = nodes().single { SemanticsActions.SetText in it.config }
            whole("$look: the field", field)
            val end = field.boundsInWindow.top.toInt()
            val second = Tones.night.second.toArgb()
            fun letters() = Stage.shot(card).let { shot -> IntArray(shot.width * end).also { shot.getPixels(it, 0, shot.width, 0, 0, shot.width, end); shot.recycle() } }
            // The arrow stands in the middle, in the last 20 above the field. No letter is there.
            fun arrow(from: IntArray) = ((end - (30 * unit).toInt()).coerceAtLeast(0) until end).sumOf { y -> (card.width / 2 - (8 * unit).toInt() until card.width / 2 + (8 * unit).toInt()).count { x -> from[y * card.width + x] == second } }
            fun drag() {
                val down = android.os.SystemClock.uptimeMillis()
                val x = 60 * unit
                val top = end - 40 * unit
                for ((action, y) in listOf(MotionEvent.ACTION_DOWN to top, MotionEvent.ACTION_MOVE to top - 20 * unit, MotionEvent.ACTION_MOVE to top - 400 * unit, MotionEvent.ACTION_UP to top - 400 * unit)) {
                    ShadowSystemClock.advanceBy(java.time.Duration.ofMillis(16))
                    val event = MotionEvent.obtain(down, android.os.SystemClock.uptimeMillis(), action, x, y, 0)
                    card.dispatchTouchEvent(event)
                    event.recycle()
                }
                repeat(3) { Stage.settle(); Stage.shot(card).recycle() }
            }
            val before = letters()
            if (arrow(before) < 4) return@use
            scrolled++
            drag()
            val after = letters()
            assertFalse("$look: a finger moves it", before.contentEquals(after))
            assertEquals("$look: nothing is below any more", 0, arrow(after))
            drag()
            assertArrayEquals("$look: this is its end", after, letters())
            whole("$look: the field stays", nodes().single { SemanticsActions.SetText in it.config })
        }
        assertTrue("$scrolled of them had to scroll", scrolled >= 2)
    }

    @Test fun `the shadows are gone where their windows end`() = use("BubbleQuestionSpoken", Look()) {
        for (window in listOf<android.view.View>(card, WindowInspector.getGlobalWindowViews().filterIsInstance<BubbleButton>().single()))
            for (view in window.all().filter { it.elevation > 0 }.toList().also { assertTrue(it.isNotEmpty()) }) assertTrue("$view", android.graphics.Color.alpha(view.outlineSpotShadowColor) <= 0x55)
    }

    @Test fun `the turning ring has the room of the other signs, so all steps begin at the same place`() {
        for (look in listOf(Look(360, 780), Look(360, 780, text = 2f), Look(412, 915, text = 2f), Look(412, 915))) use("BubbleWorkingSteps", look) {
            val starts = nodes(false).filter { it.says("Opened Messages") || it.says(words(S.bubble_working)) }.map { it.boundsInWindow.left }
            assertTrue("$look: $starts", starts.size == 2 && kotlin.math.abs(starts[0] - starts[1]) < 1)
        }
    }

    @Test fun `the last minute stands as far from the top as from the side`() {
        for (look in listOf(Look(), Look(280, 653))) use("BubbleQuestionMinute", look) {
            val at = nodes(false).single { it.says(words(S.bubble_minute)) }.boundsInWindow
            val shot = Stage.shot(card)
            val amber = Tones.night.ask.toArgb()
            val first = ((8 * unit).toInt() until at.bottom.toInt()).first { y -> (at.left.toInt() until at.right.toInt()).any { x -> shot.getPixel(x, y) == amber } }
            shot.recycle()
            assertEquals("$look", 16f, first / unit, 2f)
            assertEquals("$look", 16f, at.left / unit, 1f)
        }
    }

    @Test fun `next page has the shape of the other buttons`() {
        for (look in listOf(Look(360, 780), Look(412, 915, text = 2f))) use("BubbleQuestionPages", look) {
            val shot = Stage.shot(card)
            // How far down from its top the left edge of a button begins.
            val round = listOf(S.bubble_next, S.bubble_no_send).map { id ->
                val at = button(words(id))!!.boundsInWindow
                val ground = shot.getPixel((at.left + unit).toInt(), (at.top + unit).toInt())
                (at.top.toInt() until at.center.y.toInt()).first { y -> shot.getPixel((at.left + 2 * unit).toInt(), y) != ground } - at.top.toInt()
            }
            shot.recycle()
            assertTrue("$look: $round", kotlin.math.abs(round[0] - round[1]) <= unit)
        }
    }

    @Test fun `in German a person is no thing`() = use("BubbleQuestionTwo", Look(language = "de")) {
        assertTrue(nodes(false).any { it.says("Es gibt mehrere „Tom“, und ich kann nicht sehen, wer davon gemeint ist.") } || card.contentDescription.contains("wer davon gemeint ist."))
    }
}
