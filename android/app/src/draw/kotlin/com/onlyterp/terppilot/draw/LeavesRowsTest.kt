package com.onlyterp.terppilot.draw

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

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class LeavesRowsTest {
    private fun scene(name: String, look: Look = Look(dpi = 160), act: () -> Unit) {
        Stage.clock()
        var once = false
        Stage.draw(scenes.single { it.name == name }, look) { if (!once) { once = true; act() } }
        assertTrue(once)
    }

    private fun nodes() = WindowInspector.getGlobalWindowViews().flatMap { it.all() }.filterIsInstance<ViewRootForTest>()
        .flatMap { it.semanticsOwner.getAllSemanticsNodes(false) }.filter { it.layoutInfo.isPlaced }
    private fun find(text: String) = nodes().firstOrNull { it.config.getOrNull(SemanticsProperties.Text)?.any { s -> s.text == text } == true }
    private fun line(text: String) = find(text) ?: error("Missing $text")
    private fun button(text: String) = generateSequence(line(text)) { it.parent }.first { SemanticsActions.OnClick in it.config }
    private fun settle() = repeat(3) { Stage.settle(true); WindowInspector.getGlobalWindowViews().forEach { Stage.shot(it).recycle() } }

    @Test fun routesInOrder() {
        scene("LeavesWaitingAudio") {
            val order = listOf("Can leave when used", "Your voice", "After Accessibility connects", "Requests", "Pictures of the screen",
                "Stays on this phone", "Spoken answers", "Other ways data can leave", "Checking the connection can send your key to Anthropic.",
                "A search goes to Google or the app you name, directions to your maps app. An app that gets a draft can save or send it.", "Pictures you ask to save go to your gallery. Photo apps may sync them online.")
            val tops = order.map { line(it).positionInRoot.y }
            assertTrue(tops.zipWithNext().all { (a, b) -> a < b })
        }
        scene("LeavesOlder") {
            line("No brain or speech service gets anything with your current settings.")
            line("A search goes to Google or the app you name, directions to your maps app. An app that gets a draft can save or send it.")
            assertNull(find(Terp.here.getString(S.leaves_gallery)))
            assertNull(find(Terp.here.getString(S.leaves_check)))
        }
    }

    @Test fun detailsInPlace() = scene("LeavesServers") {
        val change = Terp.here.getString(S.leaves_change_requests)
        assertNull(find(change))
        assertTrue(SemanticsActions.Expand in button("Requests").config)
        assertTrue(button("Requests").config[SemanticsActions.Expand].action!!())
        settle()
        assertEquals("Expanded", button("Requests").config[SemanticsProperties.StateDescription])
        assertTrue(button(change).size.height >= 48)
        assertTrue(line(change).positionInRoot.y < line("Pictures of the screen").positionInRoot.y)
        line("Address, http://192.168.1.20:8080/v1")
        assertTrue(button("Requests").config[SemanticsActions.Collapse].action!!())
        settle()
        assertNull(find(change))
    }

    @Test fun everyKindHasItsOwnRow() = scene("LeavesOneOff") {
        val rows = listOf("Listening", "Working", "Questions").map { button(it).id }
        assertEquals(3, rows.distinct().size)
    }

    @Test fun longNotesUseAndroidHyphenation() {
        val note = "Donaudampfschifffahrtsgesellschaftskapitän"
        scene("LeavesLong", Look(280, 653, dpi = 160, text = 2f, bold = true)) { line(note) }
        scene("LeavesLong", Look(280, 653, 160, 2f, "de")) {
            val results = mutableListOf<androidx.compose.ui.text.TextLayoutResult>()
            assertTrue(line(note).config[SemanticsActions.GetTextLayoutResult].action!!(results))
            val layout = results.single()
            assertEquals(androidx.compose.ui.text.style.Hyphens.Auto, layout.layoutInput.style.hyphens)
            assertEquals(note, layout.layoutInput.text.text)
            assertTrue(layout.lineCount > 1 && !layout.hasVisualOverflow)
        }
    }

    @Test fun loadingKeepsTheVoiceRow() {
        fun gap() = line("Small sounds").positionInRoot.y - line(Terp.here.getString(S.brain_read)).positionInRoot.y
        for (look in listOf(Look(dpi = 160), Look(280, 653, dpi = 160, text = 2f, bold = true))) {
            var ready = 0f
            scene("MindVoice", look) { ready = gap() }
            scene("MindVoiceLoading", look) {
                assertEquals(ready, gap(), 1f)
                assertNull(find(Terp.here.getString(S.brain_preview)))
            }
        }
    }
}
