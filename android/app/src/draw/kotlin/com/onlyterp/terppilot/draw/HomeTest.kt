package com.onlyterp.terppilot.draw

import android.content.Context
import android.view.View
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.*
import com.onlyterp.terppilot.R
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class HomeTest {
    private fun nodes(windows: List<View>) = windows.flatMap { it.all() }.filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(true) }.filter { it.layoutInfo.isPlaced }

    @Test fun compactHomeKeepsActionsAboveTheKeyboardAndMenu() {
        Stage.clock()
        for (look in listOf(Look(412, 330, 160, 2f), Look(280, 480, 160, 2f), Look(280, 480, 160, 2f, "de", bold = true), Look(412, 330, 160, 2f, "ar"))) {
            for (name in listOf("HomeAsks", "HomeTypingLonger", "HomeTypingEmpty")) {
                var first = true
                Stage.draw(homeScenes.single { it.name == name }, look) { windows ->
                    if (!first) return@draw
                    first = false
                    val all = nodes(windows)
                    fun visible(id: Int, bottom: Int) {
                        val label = windows.first().context.getString(id)
                        val button = all.single { it.named(label) }
                        val seen = button.boundsInWindow
                        assertTrue("$name $look $label $seen", seen.height >= 48 && seen.width >= 48 && seen.height >= button.size.height && seen.top >= BAR && seen.bottom <= bottom)
                    }
                    if (name == "HomeAsks") {
                        visible(R.string.home_show, look.height - BAR)
                        visible(R.string.home_stop_question, look.height - BAR)
                    } else {
                        val keyboard = look.height - if (look.height < 480) 170 else 300
                        visible(R.string.home_do, keyboard)
                        visible(R.string.cancel, keyboard)
                        if (name == "HomeTypingLonger") visible(R.string.home_show_all, keyboard)
                    }
                }.run { this.first.recycle(); whole?.recycle() }
            }
        }
    }

    @Test fun shortMenuLeavesRoomForBothInputs() {
        Stage.clock()
        for (look in listOf(Look(800, 330, 160, 2f, "de"), Look(800, 330, 160, 2f, "ar"), Look(280, 480, 160, 2f, "de"))) {
            val scene = if (look.width == 280) "HomeAllMissing" else "HomeReady"
            var first = true
            Stage.draw(homeScenes.single { it.name == scene }, look) { windows ->
                if (!first) return@draw
                first = false
                val all = nodes(windows)
                fun button(id: Int) = all.single { it.named(windows.first().context.getString(id)) }.boundsInWindow
                val menu = button(R.string.menu)
                val type = button(R.string.home_type)
                assertTrue("$look $type $menu", type.height >= 48 && minOf(type.bottom, look.height - BAR.toFloat()) - type.top >= 48)
                if (look.width == 280) {
                    assertTrue("$type $menu", type.bottom <= menu.top)
                    assertTrue(all.none { it.named(windows.first().context.getString(R.string.setup_talk_allow)) })
                } else {
                    val talk = button(R.string.home_talk)
                    assertTrue("$look $talk", talk.height >= 48 && minOf(talk.bottom, look.height - BAR.toFloat()) - talk.top >= 48)
                    assertTrue("$look $talk $type $menu", menu.height >= 48 && menu.bottom <= minOf(type.top, talk.top))
                    if (look.language == "ar") assertEquals(type.left, menu.left, 1f) else assertEquals(type.right, menu.right, 1f)
                }
            }.run { this.first.recycle(); whole?.recycle() }
        }
    }

    @Test fun justOneWayToEnableSpeech() {
        Stage.clock()
        for ((scene, repair) in mapOf("HomePrefersTyping" to R.string.home_enable_speech, "HomeMute" to R.string.home_mic_on,
            "HomeRefused" to R.string.home_mic_settings, "HomeMuted" to R.string.home_mic_settings, "HomeDeaf" to R.string.home_voice_settings)) {
            at(homeScenes.single { it.name == scene }, Look(dpi = 160)) { context, all ->
                val repairs = listOf(R.string.setup_talk_allow, R.string.home_mic_on, R.string.home_mic_settings, R.string.home_enable_speech, R.string.home_voice_settings, R.string.home_talk_setup, R.string.home_talk)
                assertEquals(scene, listOf(repair), all.mapNotNull { node -> repairs.singleOrNull { node.named(context.getString(it)) } })
                val type = all.single { it.named(context.getString(R.string.home_type)) }
                assertEquals(scene, scene == "HomePrefersTyping", all.any { it.says(context.getString(R.string.home_type_ready)) })
                if (scene != "HomePrefersTyping") assertEquals(scene, 372, type.size.width)
                else assertTrue(all.none { it.says(context.getString(R.string.home_mic)) })
            }
        }
    }

    @Test fun answerKeepsTheQuestionAndTheFieldName() {
        Stage.clock()
        for (look in listOf(Look(280, 653, 160, 2f, bold = true), Look(360, 780, 160, 2f))) {
            var first = true
            Stage.draw(homeScenes.single { it.name == "HomeTypingAnswer" }, look) { windows ->
                if (!first) return@draw
                first = false
                val root = windows.first()
                fun field() = nodes(windows).single { SemanticsActions.SetText in it.config }
                field().config[SemanticsActions.SetText].action!!(androidx.compose.ui.text.AnnotatedString("Ten"))
                repeat(3) { Stage.settle(true); Stage.shot(root).recycle() }
                val question = "How long should the timer be?"
                assertEquals(question, field().config[SemanticsProperties.ContentDescription].single())
                val above = nodes(windows).single { it.says(question) && SemanticsProperties.Heading in it.config }
                assertTrue("$look", above.boundsInWindow.height >= above.size.height && above.boundsInWindow.bottom <= field().boundsInWindow.top)
                val cancel = nodes(windows).single { it.named(root.context.getString(R.string.cancel)) }.boundsInWindow
                val send = nodes(windows).single { it.named(root.context.getString(R.string.home_do)) }.boundsInWindow
                assertTrue("$look $cancel $send", cancel.height >= 48 && send.height >= 48 && send.bottom <= look.height - 300)
                assertTrue("$look $cancel $send", if (look.width == 280) cancel.right <= send.left else cancel.bottom <= send.top)
            }.run { this.first.recycle(); whole?.recycle() }
        }
    }

    /** Its last choice may stand below the room it has, and can be brought up without the field going away. */
    @Test fun aLongQuestionCanBeReadToItsEndAboveTheField() {
        Stage.clock()
        var scrolled = 0
        for (look in listOf(Look(280, 653, 160, 2f, bold = true), Look(320, 690, 160, 1.3f), Look(360, 780, 160, 2f), Look(412, 915, 160, 2f), Look(dpi = 160))) {
            var first = true
            Stage.draw(homeScenes.single { it.name == "HomeTypingFour" }, look) { windows ->
                if (!first) return@draw
                first = false
                val root = windows.first()
                fun seen() { repeat(3) { Stage.settle(true); Stage.shot(root).recycle() } }
                fun asked() = nodes(windows).single { it.says(FOUR_TOMS) && SemanticsProperties.Heading in it.config }
                fun low() = asked().let { it.boundsInWindow.bottom - it.positionInWindow.y - it.size.height }
                seen()
                assertEquals("$look: it begins at its first line", asked().positionInWindow.y, asked().boundsInWindow.top, 1f)
                val way = nodes(windows).firstOrNull { node -> SemanticsActions.ScrollBy in node.config && generateSequence(asked()) { it.parent }.any { it.id == node.id } && node.config[SemanticsProperties.VerticalScrollAxisRange].maxValue() > 0 }
                if (way == null) assertEquals("$look: all of it is there", 0f, low(), 1f)
                else {
                    scrolled++
                    way.config[SemanticsActions.ScrollBy].action!!(0f, 5000f)
                    seen()
                    assertEquals("$look: its last line is there", 0f, low(), 1f)
                    val field = nodes(windows).single { SemanticsActions.SetText in it.config }
                    assertTrue("$look", field.boundsInWindow.height >= 40 && asked().boundsInWindow.bottom <= field.boundsInWindow.top)
                }
            }.run { this.first.recycle(); whole?.recycle() }
        }
        assertTrue("$scrolled of them had to scroll", scrolled >= 1)
    }

    @Test fun stackedTypingButtonsHaveTheSameOrderAtHomeAndInTheBubble() {
        Stage.clock()
        for ((scene, send) in listOf("HomeTyping" to R.string.home_do, "BubbleTyping" to R.string.bubble_do)) {
            at(scenes.single { it.name == scene }, Look(412, 1100, 160, 2f)) { context, all ->
                val cancel = all.single { it.named(context.getString(R.string.cancel)) }.boundsInWindow
                val action = all.single { it.named(context.getString(send)) }.boundsInWindow
                assertTrue("$scene $cancel $action", cancel.height >= 48 && cancel.bottom <= action.top)
            }
        }
    }

    @Test fun wideButtonsLineUpAndExtraRepairsFollowTheInput() {
        Stage.clock()
        for (name in listOf("HomeReady", "HomeAllMissing")) {
            val look = if (name == "HomeReady") Look(840, 1000, 160) else Look(dpi = 160)
            Stage.draw(homeScenes.single { it.name == name }, look) { windows ->
                val all = nodes(windows)
                fun button(id: Int) = all.single { it.named(windows.first().context.getString(id)) }.boundsInWindow
                val type = button(R.string.home_type)
                if (name == "HomeReady") {
                    val talk = button(R.string.home_talk)
                    assertEquals(talk.width, type.width, 1f)
                    assertEquals(24f, type.left - talk.right, 1f)
                    assertEquals(button(R.string.home_ready).width, talk.width, 1f)
                } else {
                    assertTrue(button(R.string.home_repair_private).bottom <= type.top)
                    assertTrue(button(R.string.home_off).top >= type.bottom)
                    assertTrue(all.none { it.named(windows.first().context.getString(R.string.setup_talk_allow)) })
                    assertTrue(button(R.string.home_off).height >= 48)
                }
            }.run { first.recycle(); whole?.recycle() }
        }
    }

    private fun SemanticsNode.says(text: String) = config.getOrNull(SemanticsProperties.Text)?.any { it.text == text } == true
    private fun at(scene: Scene, look: Look, check: (Context, List<SemanticsNode>) -> Unit) {
        var first = true
        Stage.draw(scene, look) { windows -> if (first) check(windows.first().context, nodes(windows)); first = false }.run { this.first.recycle(); whole?.recycle() }
    }

    @Test fun `a low screen shows what was heard, and its buttons are as wide as the card`() {
        Stage.clock()
        for (look in listOf(Look(800, 330, 160, 2f, "de"), Look(800, 330, 160, 2f, "ar"))) at(homeScenes.single { it.name == "HomeHears" }, look) { context, all ->
            val done = all.single { it.named(context.getString(R.string.done)) }.boundsInWindow
            val cancel = all.single { it.named(context.getString(R.string.cancel)) }.boundsInWindow
            val heard = all.single { it.says("Text Priya that I’m ten minutes late") }
            assertTrue("$look ${heard.boundsInWindow}", heard.boundsInWindow.height >= heard.size.height && heard.boundsInWindow.bottom <= minOf(done.top, cancel.top))
            assertTrue("nobody needs the menu now", all.none { it.named(context.getString(R.string.menu)) })
            assertEquals(672f, maxOf(done.right, cancel.right) - minOf(done.left, cancel.left), 1f)
        }
    }

    @Test fun `on a low screen Settings and the pages below begin at one edge, with the menu beside the title`() {
        Stage.clock()
        val edges = listOf("SettingsReady" to R.string.settings, "ListsRoutines" to R.string.lists_routines, "LeavesClaude" to R.string.leaves_title).map { (name, title) ->
            var left = 0f
            at(scenes.single { it.name == name }, Look(800, 330, 160, 2f, "de")) { context, all ->
                val head = all.single { it.says(context.getString(title)) && SemanticsProperties.Heading in it.config }.boundsInWindow
                val menu = all.single { it.named(context.getString(R.string.menu)) }.boundsInWindow
                assertTrue("$name $head $menu", menu.top < head.bottom && menu.left >= head.right && menu.height >= 48)
                assertEquals(name, 736f, menu.right, 1f)
                left = head.left
            }
            left
        }
        assertEquals(edges[0], edges[1], 1f)
    }

    @Test fun `what just ended comes before the buttons, and on the next visit after them`() {
        Stage.clock()
        val look = Look(280, 653, 160, 2f, bold = true)
        for ((name, fresh) in listOf("HomeFailedNow" to true, "HomeFailed" to false)) at(homeScenes.single { it.name == name }, look) { context, all ->
            val result = all.first { it.says("I couldn’t find Spotify on this phone.") }.positionInRoot.y
            val talk = all.single { it.named(context.getString(R.string.home_talk)) }.positionInRoot.y
            assertEquals("$name $result $talk", fresh, result < talk)
            assertEquals(name, fresh, all.any { it.says(context.getString(R.string.home_last)) })
        }
    }

    @Test fun `a step that failed is never told like one that worked`() {
        Stage.clock()
        at(homeScenes.single { it.name == "HomeWorksMissed" }, Look(dpi = 160)) { context, all ->
            assertTrue(all.none { it.says("Pressed “Priya”") })
            assertTrue(all.none { it.says("Opened the menu") })
            assertTrue(all.any { it.says(context.getString(R.string.bubble_press_failed, "“Priya”")) })
            assertTrue(all.any { it.says(context.getString(R.string.bubble_open_failed, "the menu")) })
        }
        Stage.draw(homeScenes.single { it.name == "HomeWorksMissed" }, Look(dpi = 160)) { windows ->
            val rows = windows.flatMap { it.all() }.filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(false).toList() + it.semanticsOwner.getAllSemanticsNodes(true) }.mapNotNull { it.config.getOrNull(SemanticsProperties.Text)?.map { one -> one.text } }
            assertTrue("$rows", listOf("Done", "Opened Messages") in rows && listOf("Couldn’t scroll") in rows && listOf("That step didn’t work") in rows && rows.none { "Scrolled down" in it || "Went back" in it })
        }.run { first.recycle(); whole?.recycle() }
    }

    /** The list of faults knows no button that waits below the edge of a page that scrolls. */
    @Test fun `stop is in view at every size, and 56 high`() {
        Stage.clock()
        val sizes = listOf(Look(280, 653, 160, 2f, bold = true), Look(360, 780, 160, 2f, "ar"), Look(412, 915, 160, 2f), Look(412, 330, 160, 1f), Look(412, 330, 160, 2f),
            Look(600, 330, 160, 1.7f), Look(800, 330, 160, 1f), Look(800, 330, 160, 1.5f, "de"), Look(800, 330, 160, 2f, "de"), Look(320, 520, 160, 1.3f, "de"), Look(840, 1000, 160, 1.3f))
        val wrong = mutableListOf<String>()
        for (scene in homeScenes.filter { it.name in setOf("HomeWorks", "HomeWorksTrouble", "HomeAnswers", "HomeAsks", "HomeAsksOff") }) for (look in sizes) {
            var first = true
            Stage.draw(scene, look) { windows ->
                if (first) {
                    val name = windows.first().context.let { it: Context -> it.getString(if ("Asks" in scene.name) R.string.home_stop_question else R.string.stop) }
                    val stop = nodes(windows).singleOrNull { it.named(name) }
                    val seen = stop?.boundsInWindow
                    if (stop == null || seen!!.height < 56 || seen.height < stop.size.height || seen.bottom > look.height - 24 || seen.top < 24) wrong += "${scene.name} $look: ${stop?.size} seen $seen"
                }
                first = false
            }.run { this.first.recycle(); whole?.recycle() }
        }
        assertEquals(wrong.joinToString("\n"), 0, wrong.size)
    }
}
