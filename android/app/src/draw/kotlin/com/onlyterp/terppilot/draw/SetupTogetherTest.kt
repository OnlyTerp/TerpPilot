package com.onlyterp.terppilot.draw

import android.text.Spanned
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.*
import com.onlyterp.terppilot.R.string as S
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class SetupTogetherTest {
    /** On Connect and in the last step of unblocking the button is in sight from the start. In the two steps before, the PIN and return instructions must come first, even if that takes another screen. */
    @Test fun instructionsComeBeforeLeavingTheApp() {
        val pages = mapOf("SetupConnectPixel" to (S.setup_blocked_path to S.setup_open_access), "SetupConnectSamsung" to (S.setup_galaxy_path to S.setup_galaxy_open),
            "SetupAlone" to (S.setup_galaxy_path to S.setup_galaxy_open), "SetupBlockedOne" to (S.setup_blocked_1_list to S.setup_open_access), "SetupBlockedAgain" to (S.setup_blocked_1_list to S.setup_open_access),
            "SetupBlockedSamsung" to (S.setup_galaxy_1 to S.setup_galaxy_open), "SetupBlockedTwo" to (S.setup_blocked_2 to S.setup_open_info), "SetupBlockedThree" to (S.setup_blocked_3 to S.setup_open_access),
            "SetupBlockedGalaxyPath" to (S.setup_blocked_3 to S.setup_galaxy_open))
        val sizes = listOf(Look(280, 653, 160, 2f, bold = true), Look(360, 780, 160, 2f, "ar"), Look(412, 915, 160, 2f), Look(412, 330, 160), Look(800, 330, 160), Look(800, 330, 160, 2f, "de"))
        val wrong = mutableListOf<String>()
        var looked = 0
        val narrow = listOf(Look(280, 653, 160), Look(320, 690, 160, 1.3f, "de"))
        for ((name, texts) in pages) for (look in if (name.startsWith("SetupBlocked")) sizes + narrow else sizes) {
            var first = true
            Stage.draw(setupScenes.single { it.name == name }, look) { windows ->
                if (!first) return@draw
                first = false
                val context = windows.first().context
                fun say(id: Int) = context.getText(id).let { if (it is Spanned) it.toString() else it }.toString()
                val nodes = windows.flatMap { it.all() }.filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(false) }.filter { it.layoutInfo.isPlaced }
                fun find(id: Int) = nodes.filter { node -> node.config.getOrNull(SemanticsProperties.Text)?.any { it.text == say(id) } == true }
                val last = texts.first == S.setup_blocked_3
                val path = if (texts.second == S.setup_galaxy_open) S.setup_galaxy_path else S.setup_blocked_path
                if (look.language == "en" && texts.first == S.setup_blocked_path) {
                    val labels = context.getText(texts.first) as Spanned
                    assertEquals(3, labels.getSpans(0, labels.length, android.text.style.StyleSpan::class.java).size)
                }
                val what = find(if (last) path else texts.first).firstOrNull()
                var button = find(texts.second).firstOrNull()
                while (button != null && SemanticsActions.OnClick !in button.config) button = button.parent
                if (what == null || button == null) { wrong += "$name $look: not there"; return@draw }
                looked++
                val top = what.positionInRoot.y; val low = button.positionInRoot.y + button.size.height
                val more = when (texts.first) {
                    S.setup_blocked_1_list, S.setup_galaxy_1 -> S.setup_blocked_1_more
                    S.setup_blocked_2 -> S.setup_blocked_2_more
                    else -> null
                }
                assertTrue("$name $look", button.size.height >= 48)
                val stays = more == null && look.height >= 600
                if (stays) assertTrue("$name $look ${button.boundsInWindow}", button.boundsInWindow.height >= button.size.height && button.boundsInWindow.bottom <= look.height - 24)
                if (last) {
                    assertTrue(find(S.setup_blocked_3).isEmpty() && find(S.setup_blocked_restricted).isEmpty())
                    val trust = find(S.setup_blocked_trust).single().positionInRoot.y
                    assertTrue("$name $look", trust >= top + what.size.height && (stays || button.positionInRoot.y >= top + what.size.height && trust >= low))
                } else if (more == null) {
                    var blocked = find(S.setup_blocked_ask).single()
                    while (SemanticsActions.OnClick !in blocked.config) blocked = blocked.parent!!
                    assertTrue("$name $look", blocked.size.height >= 48 && blocked.positionInRoot.y >= top + what.size.height && (stays || blocked.positionInRoot.y >= low))
                } else {
                    val detail = find(more).single()
                    assertTrue("$name $look", detail.positionInRoot.y >= top + what.size.height && button.positionInRoot.y >= detail.positionInRoot.y + detail.size.height)
                }
            }.run { this.first.recycle(); whole?.recycle() }
        }
        assertEquals(wrong.joinToString("\n"), 0, wrong.size)
        assertEquals(pages.size * sizes.size + pages.keys.count { it.startsWith("SetupBlocked") } * narrow.size, looked)
        var once = false
        Stage.draw(setupScenes.single { it.name == "SetupBlockedOne" }, Look(dpi = 160)) { windows ->
            if (once) return@draw
            once = true
            val root = windows.single()
            fun nodes() = root.all().filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(true) }
            fun named(text: String) = nodes().single { it.config.getOrNull(SemanticsProperties.Text)?.any { word -> word.text == text } == true }
            for (step in 1..3) {
                val title = root.context.getString(S.setup_blocked, step, 3)
                assertTrue(title, named(title).config.getOrNull(SemanticsProperties.Focused) == true)
                assertTrue(title, nodes().any { it.config.getOrNull(SemanticsProperties.PaneTitle) == title })
                if (step == 3) break
                val answer = root.context.getString(if (step == 1) S.setup_blocked_saw else S.setup_blocked_allowed)
                assertTrue(named(answer).config[SemanticsActions.OnClick].action!!())
                repeat(3) { Stage.settle(true); Stage.shot(root).recycle() }
            }
        }.run { first.recycle(); whole?.recycle() }
        for ((name, label) in mapOf("SetupWelcome" to S.setup_start, "SetupThinkOff" to S.setup_think_without, "SetupReady" to S.setup_ready_go)) {
            val look = sizes.first()
            var first = true
            Stage.draw(setupScenes.single { it.name == name }, look) { windows ->
                if (!first) return@draw
                first = false
                val text = windows.first().context.getString(label)
                val action = windows.flatMap { it.all() }.filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(true) }
                    .single { it.config.getOrNull(SemanticsProperties.Text)?.any { it.text == text } == true && SemanticsActions.OnClick in it.config }
                assertTrue("$name ${action.boundsInWindow}", action.boundsInWindow.height >= action.size.height && action.boundsInWindow.bottom <= look.height - 24)
            }.run { this.first.recycle(); whole?.recycle() }
        }
    }
}
