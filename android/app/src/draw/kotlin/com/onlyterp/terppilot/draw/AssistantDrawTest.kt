package com.onlyterp.terppilot.draw

import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.*
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.ui.*
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.View

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class AssistantDrawTest {
    /** What was asked stands above the answer, all of it, and nobody is offered a microphone that hears nothing. */
    @Test fun theQuestionStaysAndTalkGoes() {
        val question = "Which Tom do you mean, Tom Reed or Tom from the football club?"
        for (name in listOf("AssistAnswer", "WidgetsWriteAnswer")) for (look in listOf(Look(), Look(280, 653, text = 2f, bold = true))) Stage.draw(scenes.single { it.name == name }, look) { windows ->
            val nodes = windows.flatMap { it.all() }.filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(false) }.filter { it.layoutInfo.isPlaced }
            val field = nodes.single { SemanticsActions.SetText in it.config }
            assertEquals("Tom Reed", field.config[SemanticsProperties.EditableText].text)
            val name0 = field.config.getOrNull(SemanticsProperties.ContentDescription).orEmpty() + field.config.getOrNull(SemanticsProperties.Text).orEmpty().map { it.text }
            assertTrue("$name $look: $name0", name0.any { question in it })
        }
        fun talks(shut: Boolean): Pair<Boolean, Boolean> {
            var talks = false; var says = false
            Stage.draw(Scene("Assistant", Page.Home, alone = { com.onlyterp.terppilot.kit.Dressed { AssistantCard(View(), true, true, true, emptyList(), null, {}, false, {}, {}, null, shut) { _, _ -> } } }), Look()) { windows ->
                val nodes = windows.flatMap { it.all() }.filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(true) }.filter { it.layoutInfo.isPlaced }
                talks = nodes.any { it.named(Terp.here.getString(S.home_talk)) }
                says = nodes.any { node -> node.config.getOrNull(SemanticsProperties.Text).orEmpty().any { it.text == Terp.here.getString(S.settings_blocked) } }
                assertTrue(nodes.any { it.named(Terp.here.getString(S.home_type)) })
            }
            return talks to says
        }
        assertEquals(true to false, talks(false))
        assertEquals(false to true, talks(true))
    }

    @Test fun listeningFinishesOrDiscardsAndOnlyLongDraftsOfferReview() {
        fun check(mode: View.Mode, draft: String? = null) {
            val actions = mutableListOf<Assist>()
            var closed = false
            var reviewed = false
            val scene = Scene("Assistant", Page.Home, alone = {
                com.onlyterp.terppilot.kit.Dressed {
                    AssistantCard(View(mode), true, true, true, emptyList(), draft, {}, false, { reviewed = it }, { closed = true }) { action, _ -> actions += action }
                }
            })
            Stage.draw(scene, Look()) { windows ->
                val nodes = windows.flatMap { it.all() }.filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(true) }.filter { it.layoutInfo.isPlaced }
                fun button(id: Int) = nodes.singleOrNull { it.named(Terp.here.getString(id)) }
                fun tap(id: Int) { button(id)!!.config[SemanticsActions.OnClick].action!!() }
                if (draft == null) {
                    assertNull(button(S.stop))
                    tap(S.bubble_done)
                    tap(S.cancel)
                    assertEquals(listOf(Assist.Done, Assist.Stop), actions)
                } else {
                    if (draft.length > 400) { tap(S.home_show_all); assertTrue(reviewed) }
                    else assertNull(button(S.home_show_all))
                    tap(S.cancel)
                    assertTrue(closed)
                    assertTrue(actions.isEmpty())
                    tap(S.home_do)
                    assertEquals(listOf(Assist.Run), actions)
                }
                actions.clear()
            }
        }
        check(View.Mode.LISTENING)
        check(View.Mode.IDLE, "a".repeat(40))
        check(View.Mode.IDLE, "Text Priya that I am running late. ".repeat(30))
        check(View.Mode.IDLE, "Text Priya\nHello")
    }
}
