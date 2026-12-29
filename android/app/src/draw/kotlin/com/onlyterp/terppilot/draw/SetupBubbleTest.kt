package com.onlyterp.terppilot.draw

import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getAllSemanticsNodes
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.unit.toSize
import com.onlyterp.terppilot.ui.Tried
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.Look.Size

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class SetupBubbleTest {
    @Test fun resultButtonsHaveNoOverlay() {
        assertEquals(setOf(Tried.DONE, Tried.ASKED, Tried.FAILED, Tried.CUT), Tried.entries.filterNot { it.practice }.toSet())
    }

    // The overlay is a different window. Either its whole side is free, or the page does not scroll and nothing comes near it.
    @Test fun everyActionClearsTheRestingBubble() {
        val usual = Look(dpi = 160)
        val narrow = Look(width = 280, height = 653, dpi = 160, text = 2f, bold = true)
        for (look in listOf(narrow, narrow.copy(width = 320, text = 1.3f, language = "de"), narrow.copy(width = 800, height = 330, language = "ar"), Look(width = 360, height = 780, dpi = 160, text = 1.3f, language = "de"), usual)) {
            for (name in listOf("SetupTry", "SetupTryOther", "SetupTrySilent", "SetupConnected")) for (right in listOf(true, false)) for (height in if (look.width < 360 || look.height < 600) listOf(.65f) else listOf(0f, .65f, 1f)) {
                val page = setupScenes.single { it.name == name }
                val style = page.look.copy(right = right, height = height, size = Size.LARGE)
                val scene = Scene(name, page.page, settings = page.settings, look = style, alone = page.alone)
                val case = "$name $look right=$right height=$height"
                var buttons = 0
                val drawing = Stage.draw(scene, look) { roots ->
                    for (view in roots.flatMap { it.all() }.filterIsInstance<ViewRootForTest>()) {
                        val nodes = view.semanticsOwner.getAllSemanticsNodes(true)
                        val bubble = nodes.singleOrNull { it.config.getOrNull(SemanticsProperties.TestTag) == BUBBLE }?.boundsInRoot ?: continue
                        val scrolls = nodes.any { (it.config.getOrNull(SemanticsProperties.VerticalScrollAxisRange)?.maxValue?.invoke() ?: 0f) > 0 }
                        for (node in nodes) {
                            if (SemanticsActions.OnClick in node.config || SemanticsActions.SetText in node.config) buttons++
                            else if (SemanticsProperties.Text !in node.config) continue
                            val left = node.positionInRoot.x
                            val free = if (right) look.width - left - node.size.width else left
                            val apart = !scrolls && Rect(node.positionInRoot, node.size.toSize()).inflate(12f).overlaps(bubble).not()
                            assertTrue("$case: ${node.config.getOrNull(SemanticsProperties.Text)} ${node.boundsInRoot} beside $bubble has just $free dp free", free >= 12 + style.size.dp || apart)
                            if (look == usual && height == .65f && SemanticsProperties.Text in node.config && node.size.width > 300) wide = true
                        }
                    }
                }
                assertTrue(case, buttons >= 1)
                drawing.first.recycle()
                drawing.whole?.recycle()
            }
        }
        assertTrue("with room for it the page has its usual width", wide)
        // A clipped arrow does not intersect a semantics node. Check the rendered space below the heading too.
        for (look in listOf(usual, usual.copy(text = .85f), usual.copy(width = 600, height = 960))) {
            val image = Stage.draw(setupScenes.single { it.name == "SetupConnectedLeft" }, look)
            val frame = image.first
            val background = frame.getPixel(4, look.height / 2)
            for (y in look.height / 2 until look.height - 116) for (x in 0 until look.width) {
                if (frame.getPixel(x, y) != background) error("Unexpected arrow at $x, $y on $look")
            }
            frame.recycle()
            image.whole?.recycle()
        }
    }

    private var wide = false
}
