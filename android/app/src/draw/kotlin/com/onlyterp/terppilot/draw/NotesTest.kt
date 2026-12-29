package com.onlyterp.terppilot.draw

import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.TextLayoutResult
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** What else there is to know, such as a voice that is missing, stands below the answer and is not taken for a part of it. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class NotesTest {
    private fun SemanticsNode.layout() = mutableListOf<TextLayoutResult>().also { config[SemanticsActions.GetTextLayoutResult].action!!(it) }.single()

    @Test fun aMissingVoiceStandsApartFromTheAnswer() {
        val answers = mapOf("HomeVoice" to "The battery is at 100% and charging.", "BubbleAnswerVoice" to "The battery is at 100% and charging.",
            "BubbleTroubleVoice" to "I couldn’t find Spotify on this phone.", "SetupTrySumVoice" to "391")
        for ((name, answer) in answers) for (look in listOf(Look(dpi = 160), Look(dpi = 160, text = 2f), Look(280, 653, 160, 2f, dark = false))) {
            var seen = 0
            Stage.draw(scenes.single { it.name == name }, look) { roots ->
                val nodes = roots.flatMap { it.all() }.filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(false) }
                fun found(text: String) = nodes.filter { node -> node.config.getOrNull(SemanticsProperties.Text)?.any { it.text == text } == true }
                val said = found(answer); val note = found(VOICE)
                assertTrue("$name $look: ${said.size} and ${note.size}", said.size == 1 && note.size == 1)
                val gap = note.single().positionInRoot.y - said.single().positionInRoot.y - said.single().size.height
                assertTrue("$name $look: $gap apart", gap >= 8)
                val (first, second) = listOf(said, note).map { it.single().layout().layoutInput.style }
                assertTrue("$name $look: smaller", second.fontSize.value < first.fontSize.value)
                assertNotEquals("$name $look: paler", first.color, second.color)
                seen++
            }.run { first.recycle(); whole?.recycle() }
            assertTrue(seen > 0)
        }
    }
}
