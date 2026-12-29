package com.onlyterp.terppilot.draw

import android.graphics.Point
import android.widget.Button
import android.widget.FrameLayout
import android.widget.TextView
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.Hyphens
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.bubble.Card
import com.onlyterp.terppilot.bubble.CardWindow
import com.onlyterp.terppilot.kit.Tones
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** Every check has to find its fault, and to leave the same thing alone when it is right. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class ChecksTest : CardTests() {
    private val look = Look()

    private fun faults(fill: ComponentActivity.() -> Unit): Set<String> {
        Stage.set(look)
        val control = Robolectric.buildActivity(ComponentActivity::class.java)
        try {
            control.get().setTheme(android.R.style.Theme_Material_NoActionBar)
            control.get().enableEdgeToEdge()
            control.setup()
            control.get().fill()
            Stage.settle()
            val root = control.get().window.decorView
            return Checks.of(listOf(root to Point()), Stage.shot(root), look).map { it.kind }.toSet()
        } finally { control.pause().stop().destroy() }
    }

    private fun page(content: @Composable BoxScope.() -> Unit) = faults {
        setContent { Box(Modifier.fillMaxSize().background(Color.Black).safeDrawingPadding(), content = content) }
    }
    private fun none() = emptySet<String>()

    @Composable private fun Press(name: String, modifier: Modifier = Modifier, wide: Dp = 100.dp, high: Dp = 48.dp) =
        Box(modifier.size(wide, high).background(Color.DarkGray).clickable { }.semantics { contentDescription = name })
    @Composable private fun Say(text: String, modifier: Modifier = Modifier, color: Color = Color.White) = Text(text, modifier, color)

    private val long = "Check the question in the bubble before you answer it"

    @Test fun `text that ends in dots is found`() {
        assertEquals(setOf("cut"), page { Text(long, Modifier.width(120.dp), Color.White, maxLines = 1, overflow = TextOverflow.Ellipsis) })
        assertEquals(none(), page { Say(long, Modifier.width(120.dp)) })
    }
    @Test fun `text that just stops is found, also when a button hides it from the semantics`() {
        assertEquals(setOf("cut"), page { Text(long, Modifier.width(120.dp).clearAndSetSemantics { }, Color.White, maxLines = 1) })
        assertEquals(none(), page { Say(long, Modifier.width(120.dp).clearAndSetSemantics { }) })
    }
    @Test fun `text that its surroundings cut off is found, unless one can scroll to it`() {
        assertEquals(setOf("cut"), page { Box(Modifier.size(120.dp, 30.dp).clipToBounds()) { Say(long, Modifier.wrapContentHeight(Alignment.Top, unbounded = true)) } })
        assertEquals(none(), page { Column(Modifier.size(120.dp, 30.dp).verticalScroll(rememberScrollState())) { Say(long) } })
    }
    @Test fun `a word broken in two lines is found`() {
        assertEquals(setOf("split"), page { Say("Accessibility", Modifier.width(50.dp)) })
        assertEquals(none(), page { Say("Turn it on", Modifier.width(50.dp)) })
        // With a hyphen it is right.
        assertEquals(none(), page { Text("Accessibility", Modifier.width(60.dp), Color.White, style = TextStyle(hyphens = Hyphens.Auto)) })
        assertEquals(setOf("split"), page { Text("Access\u00adibility", Modifier.width(60.dp), Color.White) })
    }
    @Test fun `a control outside the window is found, unless one can scroll to it`() {
        assertEquals(setOf("outside"), page { Press("Send", Modifier.offset(x = 380.dp)) })
        assertEquals(setOf("outside"), page { Column { repeat(30) { Press("Row $it") } } } - "small")
        assertEquals(none(), page { Column(Modifier.verticalScroll(rememberScrollState())) { repeat(30) { Press("Row $it") } } })
    }
    @Test fun `a control under Android's bars is found`() {
        assertEquals(setOf("bars"), faults { setContent { Box(Modifier.fillMaxSize()) { Press("Send", Modifier.align(Alignment.BottomCenter)) } } })
        assertEquals(none(), page { Press("Send", Modifier.align(Alignment.BottomCenter)) })
    }
    @Test fun `controls and texts on top of each other are found`() {
        assertEquals(setOf("overlap"), page { Press("Yes", high = 70.dp); Press("No", Modifier.offset(y = 60.dp), high = 70.dp) } - "small")
        assertEquals(setOf("overlap"), page { Say("Yes, send it"); Say("No, do not", Modifier.offset(y = 6.dp)) })
        assertEquals(none(), page { Press("Yes"); Press("No", Modifier.offset(y = 56.dp)); Say("Sent", Modifier.offset(y = 120.dp)) })
    }
    @Test fun `a target that is too small is found, unless a finger has room beside it`() {
        assertEquals(setOf("small"), page { Row(Modifier.padding(40.dp)) { Press("Yes", wide = 30.dp); Press("No", wide = 30.dp) } })
        assertEquals(none(), page { Row(Modifier.padding(40.dp)) { Press("Yes", wide = 48.dp); Press("No", wide = 48.dp) } })
        assertEquals(none(), page { Press("Alone", Modifier.padding(40.dp), wide = 30.dp) })
    }
    @Test fun `weak contrast is found, and large text may have less`() {
        val grey = Color(0xFF6A6A6A)        // 3.9 on black
        assertEquals(setOf("contrast"), page { Say("Shortening the time", color = grey) })
        assertEquals(none(), page { Text("Settings", color = grey, fontSize = 31.sp) })
        assertEquals(setOf("contrast"), page { Text("Settings", color = Color(0xFF444444), fontSize = 31.sp) })
        assertEquals(none(), page { Say("Shortening the time") })
    }
    /** A card as at the bubble, 200 x 300, over a page. */
    private fun card(content: @Composable ColumnScope.() -> Unit) = faults {
        val unit = resources.displayMetrics.density
        setContentView(FrameLayout(this).apply {
            setBackgroundColor(android.graphics.Color.BLACK)
            addView(CardWindow(context, Card.FLOW, false, Tones.night) { Column(Modifier.height(300.dp).padding(16.dp), content = content) },
                FrameLayout.LayoutParams((200 * unit).toInt(), (300 * unit).toInt()).apply { topMargin = (60 * unit).toInt(); leftMargin = (40 * unit).toInt() })
        })
    }
    @Composable private fun More() = Box(Modifier.fillMaxWidth().height(20.dp), Alignment.Center) { androidx.compose.material3.Icon(androidx.compose.ui.res.painterResource(R.drawable.s_down), null, Modifier.size(16.dp), Color.White) }

    @Test fun `a card that goes on without an arrow is found, and one that starts in its middle`() {
        assertEquals(setOf("hidden"), card { Column(Modifier.height(192.dp).verticalScroll(rememberScrollState())) { repeat(9) { Say(long) } } })
        assertEquals(none(), card { Column(Modifier.height(192.dp).verticalScroll(rememberScrollState())) { repeat(9) { Say(long) } }; More() })
        assertEquals(setOf("hidden"), card { Column(Modifier.height(192.dp).verticalScroll(rememberScrollState(48))) { repeat(9) { Say(long) } }; More() })
        // A page of the app scrolls as pages do.
        assertEquals(none(), page { Column(Modifier.height(192.dp).verticalScroll(rememberScrollState())) { repeat(9) { Say(long) } } })
    }
    @Test fun `a button of a card that is half in sight is found, also above the arrow`() {
        assertEquals(setOf("hidden"), card { Column(Modifier.fillMaxWidth().height(120.dp).verticalScroll(rememberScrollState())) { repeat(4) { Press("Row $it") } }; More() })
        assertEquals(none(), card { Column(Modifier.fillMaxWidth().height(96.dp).verticalScroll(rememberScrollState())) { repeat(4) { Press("Row $it") } }; More() })
    }
    @Test fun `text and buttons at the edge of their card are found, but no row that fills it`() {
        @Composable fun Panel(room: Dp, content: @Composable () -> Unit) = Box(Modifier.padding(20.dp).size(240.dp, 120.dp).background(Color.DarkGray).padding(room)) { content() }
        for ((room, what) in listOf(4.dp to setOf("edge"), 8.dp to none())) {
            assertEquals(what, page { Panel(room) { Say(long) } })
            assertEquals(what, page { Panel(room) { Box(Modifier.size(120.dp, 48.dp).background(Color.Black).clickable { }.semantics { contentDescription = "Send" }) } })
        }
        assertEquals(none(), page { Panel(0.dp) { Box(Modifier.fillMaxWidth().height(56.dp).clickable { }.padding(16.dp)) { Say("Settings") } } })
        // A column in the colour of its page is no card, but one with a border is.
        fun column(more: Modifier) = page { Box(Modifier.fillMaxSize().background(Color.Black)) { Box(Modifier.padding(20.dp).size(240.dp, 120.dp).background(Color.Black).then(more).padding(4.dp)) { Say(long) } } }
        assertEquals(none(), column(Modifier))
        assertEquals(setOf("edge"), column(Modifier.border(1.dp, Color.White)))
        assertEquals(setOf("edge"), card { Say("Sent", Modifier.offset(x = (-12).dp)) })
        assertEquals(none(), card { Say("Sent") })
    }
    @Test fun `the same holds for Android's own views`() {
        fun views(wide: Int, high: Int, lines: Int) = faults {
            val unit = resources.displayMetrics.density
            setContentView(FrameLayout(this).apply {
                setBackgroundColor(android.graphics.Color.BLACK)
                addView(TextView(context).apply { text = long; textSize = 16f; setTextColor(-1); maxLines = lines; ellipsize = android.text.TextUtils.TruncateAt.END },
                    FrameLayout.LayoutParams((120 * unit).toInt(), -2).apply { topMargin = (60 * unit).toInt() })
                addView(Button(context).apply { text = "No"; minimumHeight = 0; minHeight = 0; setOnClickListener { } },
                    FrameLayout.LayoutParams((wide * unit).toInt(), (high * unit).toInt()).apply { topMargin = (300 * unit).toInt() })
            })
        }
        assertEquals(setOf("cut", "small"), views(100, 36, 1))
        assertEquals(none(), views(100, 60, 9))
    }
    @Test fun `a hint that does not fit in its field is found`() {
        fun field(words: String) = faults {
            val unit = resources.displayMetrics.density
            setContentView(FrameLayout(this).apply {
                setBackgroundColor(android.graphics.Color.BLACK)
                addView(android.widget.EditText(context).apply { hint = words; setSingleLine(); setHintTextColor(-1) },
                    FrameLayout.LayoutParams((160 * unit).toInt(), (56 * unit).toInt()).apply { topMargin = (60 * unit).toInt() })
            })
        }
        assertEquals(setOf("cut"), field(long))
        assertEquals(none(), field("Ask"))
    }
}
