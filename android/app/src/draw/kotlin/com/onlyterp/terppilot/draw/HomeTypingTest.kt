package com.onlyterp.terppilot.draw

import android.view.View
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.TextRange
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.runtime.*
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.kit.Dressed
import com.onlyterp.terppilot.ui.HomePage
import com.onlyterp.terppilot.ui.Pages
import com.onlyterp.terppilot.ui.PagesView
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** A class of its own: Compose has one clock in a process, and Robolectric stops it between two tests. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class HomeTypingTest {
    private fun nodes(windows: List<View>) = windows.flatMap { it.all() }.filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(true) }.filter { it.layoutInfo.isPlaced }

    @Test fun `the whole request can be read, and the cursor is where it was afterwards`() {
        Stage.set(Look(280, 400, 160, 2f))
        val control = Robolectric.buildActivity(ComponentActivity::class.java).setup()
        try {
            val words = "Text Tom that I’m running ten minutes late. Ask Mia for the tickets, the blue umbrella and the book that she left in the car."
            control.get().setContent {
                val way = remember { mutableStateOf(listOf("Home ")) }
                val scope = rememberCoroutineScope()
                val ui = remember { Pages(Terp.here, way, scope).apply { draft = words } }
                Dressed { PagesView(ui) { HomePage(ui) } }
            }
            // Only what is drawn gets its place.
            fun settle() = repeat(3) { Stage.settle(true); Stage.shot(control.get().window.decorView).recycle() }
            settle()
            fun all() = nodes(listOf(control.get().window.decorView))
            fun field() = all().single { SemanticsActions.SetText in it.config }
            fun tap(name: Int) { all().single { it.named(control.get().getString(name)) }.config[SemanticsActions.OnClick].action!!(); settle() }
            // A cursor stays. Marked words become a cursor at their end: every field does that when it loses the keyboard.
            for ((from, after) in listOf(TextRange(5) to TextRange(5), TextRange(5, 8) to TextRange(8))) {
                field().config[SemanticsActions.SetSelection].action!!(from.start, from.end, false)
                settle()
                assertEquals(from, field().config[SemanticsProperties.TextSelectionRange])
                tap(R.string.home_show_all)
                assertTrue("no field while one reads", all().none { SemanticsActions.SetText in it.config })
                assertTrue(all().any { node -> node.config.getOrNull(SemanticsProperties.Text)?.any { it.text == words } == true })
                tap(R.string.home_go_on)
                assertEquals(words, field().config[SemanticsProperties.EditableText].text)
                assertEquals(after, field().config[SemanticsProperties.TextSelectionRange])
            }
        } finally { control.pause().stop().destroy() }
    }
}
