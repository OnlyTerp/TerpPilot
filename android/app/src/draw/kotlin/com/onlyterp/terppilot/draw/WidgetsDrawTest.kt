package com.onlyterp.terppilot.draw

import android.appwidget.AppWidgetManager
import android.content.Context
import android.content.Intent
import android.content.res.Configuration
import android.graphics.Color
import android.graphics.Point
import android.os.Bundle
import android.util.SizeF
import android.view.LayoutInflater
import android.view.View
import android.widget.FrameLayout
import android.widget.TextView
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.Column
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getAllSemanticsNodes
import androidx.compose.ui.semantics.getOrNull
import androidx.core.content.ContextCompat
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.kit.Dressed
import com.onlyterp.terppilot.ui.Page
import com.onlyterp.terppilot.ui.WidgetChoice
import com.onlyterp.terppilot.widgets.*
import com.onlyterp.terppilot.widgets.Row as RoutineRow
import com.onlyterp.terppilot.widgets.Widget.*
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.Look as Appearance
import terp.core.Routines.Routine
import terp.core.Settings

/**
 * Checks real inflated widget RemoteViews and Android picker previewLayouts directly inside an
 * Android Activity ViewGroup so Checks.of inspects every TextView and click target (Compose
 * AndroidView subtrees are skipped by Checks.of).
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class WidgetsDrawTest {
    private val app: Context get() = RuntimeEnvironment.getApplication()

    @Suppress("DEPRECATION")
    private fun weigh(context: Context, look: Look) = with(context.resources) {
        updateConfiguration(Configuration(configuration).apply { fontWeightAdjustment = if (look.bold) 300 else 0 }, displayMetrics)
    }

    private fun render(look: Look, widthDp: Int, heightDp: Int, inflate: (Context, FrameLayout) -> View): Pair<List<String>, Pair<Int, List<Fault>>> {
        val screen = look.copy(width = maxOf(look.width, widthDp + 16), height = maxOf(look.height, heightDp + BAR * 2 + 40))
        Stage.set(screen)
        val control = Robolectric.buildActivity(ComponentActivity::class.java)
        try {
            val activity = control.get()
            activity.setTheme(android.R.style.Theme_Material_NoActionBar)
            activity.enableEdgeToEdge()
            weigh(activity, screen)
            control.setup()
            val density = activity.resources.displayMetrics.density
            val wPx = (widthDp * density).toInt()
            val hPx = (heightDp * density).toInt()
            val root = FrameLayout(activity).apply {
                setBackgroundColor(if (screen.dark) Color.rgb(12, 24, 34) else Color.rgb(190, 220, 240))
            }
            val box = FrameLayout(activity)
            box.addView(inflate(activity, box), FrameLayout.LayoutParams(wPx, hPx))
            val left = ((screen.width - widthDp) / 2 * density).toInt()
            val top = ((BAR + 16) * density).toInt()
            root.addView(box, FrameLayout.LayoutParams(wPx, hPx).apply { leftMargin = left; topMargin = top })
            activity.setContentView(root)
            Stage.settle()
            val decor = activity.window.decorView
            val shot = Stage.shot(decor)
            val faults = Checks.of(listOf(decor to Point()), shot, screen)
            shot.recycle()
            val texts = box.all().filterIsInstance<TextView>().filter { it.isShown && it.text.isNotBlank() }.map { it.text.toString() }.toList()
            val targets = box.all().count { it.isShown && it.isClickable }
            return texts to (targets to faults)
        } finally {
            control.pause().stop().destroy()
            Stage.settle()
        }
    }

    private fun inflateWidget(look: Look, widget: Widget, widthDp: Int, heightDp: Int, data: Contents, appear: Appearance.All = Appearance.All()) =
        render(look, widthDp, heightDp) { ctx, parent ->
            Form(ctx, widthDp, heightDp, data, ctx.widgetTones(appear), preview = false).make(widget).apply(ctx, parent)
        }

    @Test fun talkShowsWholeWordOrNothingAcrossLanguagesAndScales() {
        val cases = listOf(
            Look(320, 690, text = 1.3f, language = "de", dark = false) to (80 to 76),
            Look(320, 690, text = 1.3f, language = "de", dark = false) to (176 to 76),
            Look(320, 690, text = 1.3f, language = "de", dark = true) to (124 to 76),
            Look(280, 653, text = 2f, language = "en", dark = true, bold = true) to (80 to 76),
            Look(280, 653, text = 2f, language = "en", dark = true, bold = true) to (176 to 76),
            Look(280, 653, text = 2f, language = "de", dark = true) to (80 to 76),
            Look(360, 780, text = 2f, language = "ar", dark = true) to (80 to 76),
            Look(360, 780, text = 2f, language = "hi", dark = true) to (80 to 76),
            Look(360, 780, text = 2f, language = "ja", dark = false) to (80 to 76),
            Look(412, 915, text = 0.85f, language = "en", dark = true) to (80 to 76),
            Look(412, 915, text = 1f, language = "en", dark = false) to (48 to 48),
        )
        for ((look, size) in cases) {
            for (data in listOf(Contents(), Contents(setup = true), Contents(task = "t"), Contents(waiting = true), Contents(connected = false), Contents(microphone = false), Contents(ears = false))) {
                val (shown, rest) = inflateWidget(look, Talk, size.first, size.second, data)
                val (_, faults) = rest
                assertEquals("Talk ${size.first}x${size.second} $look $data: $faults", emptyList<Fault>(), faults)
                if (data.task != null) assertTrue("Talk busy should be short: $shown", shown.none { "·" in it })
                if (data.waiting) assertTrue("Talk waiting should be short: $shown", shown.none { "·" in it })
            }
        }
    }

    @Test fun askKeepsTwoTargetsFrom124x48() {
        val looks = listOf(
            Look(412, 915, text = 1f, language = "en", dark = false),
            Look(280, 653, text = 2f, language = "en", dark = true, bold = true),
            Look(320, 690, text = 1.3f, language = "de", dark = false),
            Look(360, 780, text = 2f, language = "ar", dark = true),
        )
        for (look in looks) {
            val (_, tiny) = inflateWidget(look, Ask, 120, 60, Contents())
            assertEquals("Ask 120x60 $look", emptyList<Fault>(), tiny.second)
            assertEquals("Narrower than 124 must be one target", 1, tiny.first)

            val (_, short) = inflateWidget(look, Ask, 140, 60, Contents())
            assertEquals("Ask 140x60 $look", emptyList<Fault>(), short.second)
            assertEquals("Two targets from 48 high", 2, short.first)

            for (w in listOf(124, 188, 258, 368)) for (h in listOf(48, 63)) for (data in listOf(Contents(), Contents(connected = false), Contents(setup = true), Contents(microphone = false))) {
                val (texts, low) = inflateWidget(look, Ask, w, h, data)
                assertEquals("Ask ${w}x$h $look $data", emptyList<Fault>(), low.second)
                assertTrue("Words in a low bar only where nothing else stands: $texts", texts.isEmpty() || data.setup)
                if (data.setup && w >= 258) assertTrue("Before setup it says so: ${w}x$h $look", texts.isNotEmpty())
                assertEquals("Ask ${w}x$h $look $data", if (data.microphone && !data.setup) 2 else 1, low.first)
            }
            val (_, lower) = inflateWidget(look, Ask, 258, 47, Contents())
            assertEquals("Lower than a finger needs: one target", 1, lower.first)

            for (w in listOf(124, 180, 188, 250, 256, 368)) {
                for (data in listOf(Contents(), Contents(setup = true), Contents(connected = false), Contents(microphone = false))) {
                    val (_, res) = inflateWidget(look, Ask, w, 76, data)
                    assertEquals("Ask ${w}x76 $look $data", emptyList<Fault>(), res.second)
                    if (!data.setup && data.microphone) assertEquals("Ask >=124x64 needs two targets", 2, res.first)
                }
            }
        }
    }

    @Test fun statusNeverOverlapsResultAndButtonsAndUsesFallbacks() {
        val extreme = Look(280, 653, text = 2f, language = "en", dark = true, bold = true)
        val german = Look(320, 690, text = 1.3f, language = "de", dark = false)
        val normal = Look(412, 915, text = 1f, language = "en", dark = false)
        val samplePrivate = Contents(time = "9:38")
        val sampleAnswer = Contents(time = "9:38", answer = "Battery is at 82%.")
        val longAnswer = Contents(time = "9:38", answer = "The museum opens at ten tomorrow and the last tour starts at four.")
        val states = listOf(samplePrivate, sampleAnswer, longAnswer, Contents(), Contents(setup = true),
            Contents(connected = false), Contents(off = true), Contents(until = "10:11"), Contents(microphone = false), Contents(ears = false), Contents(keyless = true), sampleAnswer.copy(keyless = true), Contents(task = "t"), Contents(waiting = true))

        for (look in listOf(normal, german, extreme, Look(360, 780, text = 2f, language = "ar", dark = true))) {
            for (size in listOf(128 to 112, 176 to 104, 176 to 118, 258 to 118, 232 to 176, 256 to 176, 368 to 176)) {
                for (data in states) {
                    val (_, res) = inflateWidget(look, Status, size.first, size.second, data)
                    assertEquals("Status ${size.first}x${size.second} $look $data", emptyList<Fault>(), res.second)
                }
            }
        }

        // At 280 / 200% bold (232 dp wide), "Answered at 9:38 · Show" does not fit -> "Show answer".
        val (narrowTexts, narrowRes) = inflateWidget(extreme, Status, 232, 176, samplePrivate)
        assertEquals(emptyList<Fault>(), narrowRes.second)
        assertTrue("Expected 'Show answer' in $narrowTexts", narrowTexts.any { it == "Show answer" })

        // At 280 / 200% bold when bubble is off, warning must remain visible ("Bubble off"), never vanish.
        val (offTexts, offRes) = inflateWidget(extreme, Status, 232, 176, Contents(off = true))
        assertEquals(emptyList<Fault>(), offRes.second)
        assertTrue("Expected 'Bubble off' in $offTexts", offTexts.any { it.startsWith("Bubble off") })

        // The repair stands above Talk and Type as soon as both rows have room.
        for ((data, words) in listOf(Contents(off = true) to "Bubble off · Turn it on", Contents(until = "10:11") to "Bubble hidden until 10:11 · Show now", Contents(connected = false) to "Connect", Contents(keyless = true) to "Key missing · Enter it", Contents(keyless = true, off = true, until = "10:11") to "Key missing · Enter it", Contents(keyless = true, connected = false) to "Connect")) for (high in listOf(104, 118, 176)) {
            val (texts, res) = inflateWidget(normal, Status, 368, high, data)
            assertTrue("$words in $texts at $high", words in texts && "Type" in texts)
            assertEquals("$words at $high", if (high == 176) 4 else 3, res.first)
        }
        assertTrue(inflateWidget(extreme, Status, 232, 176, Contents(keyless = true)).first.first().startsWith("Key missing"))
        // While it works or waits: what goes on, and one button below.
        for (look in listOf(normal, extreme)) for ((data, words) in listOf(Contents(task = "t") to listOf("Working", "Stop"), Contents(waiting = true) to listOf("Needs your answer", if (look == normal) "Show the question" else "Review"))) {
            val (texts, res) = inflateWidget(look, Status, if (look == normal) 368 else 232, 176, data)
            assertEquals(words, texts)
            assertEquals("$words", 2, res.first)
        }

        // When rows cannot stand together, fall back to "Open status".
        val (crampedTexts, crampedRes) = inflateWidget(normal, Status, 128, 112, samplePrivate)
        assertEquals(emptyList<Fault>(), crampedRes.second)
        assertTrue("Expected 'Open status' in $crampedTexts", crampedTexts.any { it == "Open status" })
    }

    @Test fun anAnswerOfSeveralLinesReplacesReady() {
        val normal = Look(412, 915, text = 1f, language = "en", dark = false)
        val extreme = Look(280, 653, text = 2f, language = "en", dark = true, bold = true)
        val told = Contents(time = "9:38", answer = "The museum opens at ten tomorrow and the last tour starts at four.")
        fun texts(look: Look, wide: Int, high: Int, data: Contents) = inflateWidget(look, Status, wide, high, data).let { (texts, rest) -> assertEquals("$wide x $high $data", emptyList<Fault>(), rest.second); texts }
        val time = "\u20669:38\u2069" // A time on its own reads from left to right.
        assertEquals(listOf(told.answer, time, "Talk", "Type"), texts(normal, 368, 176, told))
        assertTrue(told.answer!! in texts(normal, 232, 176, told))
        assertTrue("Battery is at 82%." in texts(extreme, 232, 176, told.copy(answer = "Battery is at 82%.")))
        assertEquals(listOf("Battery is at 82%.", time, "Talk", "Type"), texts(normal, 368, 118, told.copy(answer = "Battery is at 82%.")))
        // Too long for this size: never a part of it, and always the way to it.
        val long = told.copy(answer = List(6) { told.answer }.joinToString(" "))
        assertEquals(listOf("Ready", "Answered at 9:38 · Show", "Talk", "Type"), texts(normal, 368, 176, long))
        assertEquals(listOf("Answered at 9:38 · Show", "Talk", "Type"), texts(normal, 368, 118, long))
        for (look in listOf(extreme, Look(360, 780, text = 2f, language = "ar", dark = true)))
            inflateWidget(look, Status, 312, 118, long).first.let { assertTrue("the way to it: $it", app.getString(R.string.widgets_ready) !in it && "جاهز" !in it) }
        assertTrue("Review" in inflateWidget(extreme, Talk, 176, 76, Contents(waiting = true)).first)
        // Without the switch nothing of it is there, and a repair is never replaced.
        assertEquals(listOf("Ready", "Talk", "Type"), texts(normal, 368, 118, long.copy(answer = null)))
        assertEquals("Bubble off · Turn it on", texts(normal, 368, 176, told.copy(off = true)).first())
    }

    /** "Bubble off · Turn it" and "on" below it would read as three things. */
    @Test fun twoFactsAreNeverBrokenInsideOne() {
        var two = 0
        for (look in listOf(Look(dpi = 160), Look(360, 780, 160, 1.3f, "de"), Look(360, 780, 160, 2f), Look(280, 653, 160, 2f, bold = true), Look(360, 780, 160, 2f, "ar"))) {
            Stage.set(look)
            for (data in listOf(Contents(off = true), Contents(connected = false), Contents(keyless = true), Contents(limited = true), Contents(time = "9:38", answer = List(9) { "It opens at ten." }.joinToString(" "))))
                for (wide in 132..368 step 12) for (view in laidOut(Status, wide, 118, data).all().filterIsInstance<TextView>()) {
                    if (view.visibility != View.VISIBLE || (" · " !in view.text && "\n" !in view.text) || view.layout == null) continue
                    if ('\n' in view.text) two++
                    assertEquals("$look $wide “${view.text}”", view.text.count { it == '\n' } + 1, view.layout.lineCount)
                }
        }
        assertTrue("$two on two lines", two > 0)
    }

    private fun laidOut(widget: Widget, wide: Int, high: Int, data: Contents): View {
        val view = Form(app, wide, high, data, app.widgetTones(Appearance.All()), preview = true).make(widget).apply(app, FrameLayout(app))
        fun exactly(dp: Int) = View.MeasureSpec.makeMeasureSpec((dp * app.resources.displayMetrics.density).toInt(), View.MeasureSpec.EXACTLY)
        view.measure(exactly(wide), exactly(high))
        view.layout(0, 0, view.measuredWidth, view.measuredHeight)
        return view
    }

    @Test fun whatStatusSaysStandsInTheMiddle() {
        Stage.set(Look())
        val unit = app.resources.displayMetrics.density
        for (high in listOf(176, 196, 230)) for (data in listOf(Contents(time = "9:38"), Contents(time = "9:38", answer = "Battery is at 82%."), Contents())) {
            val root = laidOut(Status, 368, high, data)
            val headline = root.findViewById<View>(R.id.w_headline)
            val result = root.findViewById<View>(R.id.w_result)
            val first = if (headline.visibility == View.GONE) result else headline
            val above = (first.top + first.paddingTop) / unit
            val below = (root.findViewById<View>(R.id.w_buttons).top - result.bottom + result.paddingBottom) / unit
            assertEquals("$high $data", above, below, 2f)
            for (row in listOf(headline, result)) if (row.visibility != View.GONE) assertTrue("$high $data", row.height / unit >= 47.5f)
        }
    }

    @Test fun lowCirclesStayOffTheEdgeAndKeepTheirTouchArea() {
        Stage.set(Look())
        val unit = app.resources.displayMetrics.density
        for ((high, inset) in listOf(48 to 8, 55 to 8, 56 to 0, 76 to 0)) for (id in listOf(R.id.w_keyboard, R.id.w_speak)) {
            val circle = laidOut(Ask, 258, high, Contents()).findViewById<View>(id)
            assertEquals(48f, circle.height / unit, 1f)
            val around = android.graphics.Rect().also { circle.background.getPadding(it) }
            assertEquals("$high", inset.toFloat(), around.top / unit, 1f)
        }
    }

    @Test fun rowsAndButtonsSayWhatTheyOpen() {
        Stage.set(Look())
        fun spoken(data: Contents) = laidOut(Status, 368, 176, data).findViewById<View>(R.id.w_result).contentDescription
        assertEquals("No saved answers · Open history", spoken(Contents()).toString())
        // The title above says what is, and what a tap on it does. Neither is said of the whole widget, or it would still be said of the next state.
        for ((data, title, button) in listOf(Triple(Contents(), "Ready · Open TerpPilot", "Talk to TerpPilot"), Triple(Contents(setup = true), "TerpPilot is almost ready. · Finish setup", "Finish setup"),
            Triple(Contents(task = "t"), "Working · Open TerpPilot", "Stop"), Triple(Contents(waiting = true), "Needs your answer · Open", "Show the question"),
            Triple(Contents(off = true), "Bubble off · Turn it on", "Talk to TerpPilot"), Triple(Contents(keyless = true), "Key missing · Enter it", "Talk to TerpPilot"),
            Triple(Contents(ears = false), "Ready · Open TerpPilot", "Set up speech"))) laidOut(Status, 368, 176, data).run {
            assertEquals(title, findViewById<View>(R.id.w_headline).contentDescription.toString())
            assertEquals(button, findViewById<View>(R.id.w_talk).contentDescription.toString())
            assertNull(contentDescription)
        }
        assertEquals("Open question for review", laidOut(Talk, 80, 76, Contents(waiting = true)).findViewById<View>(android.R.id.background).contentDescription.toString())
    }

    @Test fun aPreviewSaysThatItIsOneAndNothingUnusableIsOffered() {
        fun choice(widget: Widget, allowed: Boolean, history: Boolean = true): Pair<List<String>, Int> {
            Stage.set(Look())
            val control = Robolectric.buildActivity(ComponentActivity::class.java).setup()
            try {
                control.get().setContent { Dressed { Column { WidgetChoice(widget, Contents(), Appearance.All(), allowed, allowed, history) {} } } }
                Stage.settle()
                val nodes = control.get().window.decorView.all().filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(true) }.toList()
                return nodes.flatMap { it.config.getOrNull(SemanticsProperties.ContentDescription).orEmpty() + it.config.getOrNull(SemanticsProperties.Text).orEmpty().map { text -> text.text } } to
                    nodes.count { SemanticsProperties.ToggleableState in it.config }
            } finally { control.pause().stop().destroy(); Stage.settle() }
        }
        val (on, switch) = choice(Status, true)
        assertTrue("$on", "Status widget preview · Battery is at 82%." in on)
        assertEquals(1, switch)
        val (kept, none) = choice(Status, false)
        assertTrue("$kept", kept.containsAll(listOf("Status widget preview", "Answers stay in TerpPilot")))
        assertEquals("no dead switch", 0, none)
        assertTrue("Routine names stay in TerpPilot" in choice(Routines, false).first)
        assertTrue("Status widget preview" in choice(Status, true, history = false).first)
    }

    @Test fun showNowBringsTheBubbleBackAndOnlyThat() {
        Stage.set(Look())
        val terp = app as Terp
        terp.settings.all = Settings.All(welcomed = true)
        terp.look.change { it.copy(away = System.currentTimeMillis() + 600_000) }
        val control = Robolectric.buildActivity(OpenWidget::class.java, Intent().setAction("Show")).setup()
        assertEquals(0L, terp.look.all.away)
        assertTrue(control.get().isFinishing)
        assertNull("no page opens", org.robolectric.Shadows.shadowOf(control.get()).nextStartedActivity)
    }

    @Test fun theBarStaysSlimInAHighCell() {
        Stage.set(Look())
        for (data in listOf(Contents(), Contents(task = "t"), Contents(waiting = true))) for ((cell, bar) in listOf(108 to 76, 76 to 76, 48 to 48)) {
            val view = Form(app, 368, cell, data, app.widgetTones(Appearance.All()), preview = true).make(Ask).apply(app, FrameLayout(app))
            val unit = app.resources.displayMetrics.density
            fun exactly(dp: Int) = View.MeasureSpec.makeMeasureSpec((dp * unit).toInt(), View.MeasureSpec.EXACTLY)
            view.measure(exactly(368), exactly(cell))
            view.layout(0, 0, view.measuredWidth, view.measuredHeight)
            val shell = view.findViewById<View>(android.R.id.background)
            assertEquals("$cell $data", bar.toFloat(), shell.height / unit, 1f)
            assertEquals("in the middle", (cell - bar) / 2f, shell.top / unit, 1f)
        }
    }

    @Test fun wordsStayLongerThanSigns() {
        val extreme = Look(280, 653, text = 2f, language = "en", dark = true, bold = true)
        val sample = Contents(time = "9:38")
        for ((look, wide, words) in listOf(Triple(extreme, 232, listOf("Talk", "Type")),
            Triple(Look(320, 690, text = 1.3f, language = "de", dark = false), 272, listOf("Sprechen", "Schreiben")),
            Triple(Look(360, 780, text = 2f, language = "ar", dark = true), 312, listOf("تحدّث", "كتابة")))) {
            val texts = inflateWidget(look, Status, wide, 176, sample).first
            assertTrue("$words in $texts", texts.containsAll(words))
        }
        assertEquals(listOf("Ask"), inflateWidget(extreme, Ask, 232, 76, sample).first)
        assertEquals(listOf("Ask TerpPilot"), inflateWidget(Look(412, 915, text = 1f, language = "en", dark = false), Ask, 368, 76, sample).first)
    }

    @Test fun routinesKeepWholeNamesAndShowTwoAt2x2() {
        val two = Contents(rows = listOf(RoutineRow("Morning", "k1"), RoutineRow("Bedtime", "k2")))
        val ten = Contents(rows = listOf("Morning", "Evening", "Focus", "Unwind", "Walk", "Read", "Travel", "Rest", "Lunch", "Sleep").map { RoutineRow(it, it) })
        val normal = Look(412, 915, text = 1f, language = "en", dark = false)
        val (texts2x2, res2x2) = inflateWidget(normal, Routines, 176, 176, two)
        assertEquals(emptyList<Fault>(), res2x2.second)
        assertEquals(listOf("Morning", "Bedtime", "All routines"), texts2x2)

        val (_, res5x4) = inflateWidget(normal, Routines, 369, 372, ten, Appearance.All(wallpaper = true))
        assertEquals(emptyList<Fault>(), res5x4.second)

        // Large words, and the size it has when it is added: both of them, and the way to the rest.
        val numbered = Contents(rows = listOf(RoutineRow("Routine 1", "k1"), RoutineRow("Routine 2", "k2")))
        for (look in listOf(Look(412, 915, text = 2f, dark = false), Look(280, 653, text = 2f, bold = true), Look(320, 690, text = 1.6f))) for (rows in listOf(two, numbered)) {
            val (texts, res) = inflateWidget(look, Routines, 176, 176, rows)
            assertEquals("$look", emptyList<Fault>(), res.second)
            assertEquals("$look", rows.rows.map { it.label } + "All routines", texts)
            assertEquals("each one can be tapped", 3, res.first)
        }
        // Between the two sizes sign and arrow go as soon as no name would stand beside them.
        for (text in listOf(1.3f, 1.5f)) inflateWidget(Look(412, 915, text = text), Routines, 176, 176, numbered).let { (texts, res) ->
            assertEquals(emptyList<Fault>(), res.second)
            assertTrue("$text: $texts", "Routine 1" in texts)
        }
        // One that is too long is neither cut nor left out, also not between others.
        for (rows in listOf(listOf("Aufgabenverwaltungseinstellungen", "Morning"), listOf("Morning", "Aufgabenverwaltungseinstellungen", "Bedtime"))) {
            val (texts, res) = inflateWidget(Look(412, 915, text = 2f), Routines, 176, 230, Contents(rows = rows.map { RoutineRow(it, it) }))
            assertEquals(emptyList<Fault>(), res.second)
            assertEquals(rows.takeWhile { it == "Morning" } + "All routines", texts - "Routines")
        }
    }

    /** The size it is added with, every state, at every setting that the pages are drawn for. */
    @Test fun allFourAreWholeInEverySetting() {
        val settings = listOf(Look(dark = false), Look(), Look(280, 653, text = 2f, bold = true), Look(320, 690, text = 1.3f, language = "de", dark = false), Look(360, 780, text = 2f, language = "ar"),
            Look(text = 2f, dark = false), Look(text = .85f), Look(600, 960, dark = false), Look(800, 330, text = 2f, language = "de"), Look(840, 1000, text = 1.3f))
        val told = Contents(time = "9:38", answer = "Battery is at 82%.", rows = listOf(RoutineRow("Morning", "1"), RoutineRow("Bedtime", "2")))
        val states = listOf(told, told.copy(answer = null), Contents(), Contents(setup = true), told.copy(connected = false), told.copy(off = true), told.copy(until = "10:11"), told.copy(microphone = false),
            told.copy(ears = false), told.copy(keyless = true), told.copy(answer = null, keyless = true, ears = false), Contents(task = "t"), Contents(waiting = true), Contents(listening = true))
        for (look in settings) for (widget in Widget.entries) for (data in if (widget == Routines) listOf(told, Contents(), Contents(damaged = true), Contents(setup = true)) else states) {
            val (texts, rest) = inflateWidget(look, widget, minOf(widget.width, look.width - 40), widget.height, data)
            assertEquals("$widget $look $data", emptyList<Fault>(), rest.second)
            assertTrue("$widget $look $data", texts.isNotEmpty() || widget == Talk)
        }
    }

    /** The words in the picture on the page, and those of the widget itself. */
    @Test fun thePreviewSaysWhatTheWidgetSays() {
        fun preview(look: Look, widget: Widget, on: Boolean, history: Boolean = true): List<String> {
            Stage.set(look)
            val control = Robolectric.buildActivity(ComponentActivity::class.java)
            try {
                weigh(control.get(), look)
                control.setup().get().setContent { Dressed { Column { WidgetChoice(widget, Contents(), Appearance.All(), true, on, history) {} } } }
                Stage.settle(); Stage.shot(control.get().window.decorView).recycle()
                return control.get().window.decorView.all().filterIsInstance<TextView>().filter { it.isShown && it.text.isNotBlank() }.map { it.text.toString() }.toList()
            } finally { control.pause().stop().destroy(); Stage.settle() }
        }
        for (look in listOf(Look(), Look(412, 915, text = 2f, dark = false), Look(280, 653, text = 2f, bold = true), Look(320, 690, text = 1.3f, language = "de"), Look(360, 780, text = 2f, language = "ar"))) for (on in listOf(false, true)) {
            val shown = preview(look, Routines, on)
            Stage.set(look)
            assertEquals("$look", inflateWidget(look, Routines, Routines.width, Routines.height, app.sample(on)).first, shown)
            if (look.language == "en") assertEquals("$look $shown", 3, shown.size)
        }
        for (on in listOf(false, true)) {
            val shown = preview(Look(), Status, on, history = false)
            assertEquals(inflateWidget(Look(), Status, Status.width, Status.height, Contents()).first, shown)
            assertTrue("$shown", "No saved answers" in shown && shown.none { "9:38" in it })
        }
        assertTrue("Answered at 9:38 · Show" in preview(Look(), Status, false))
    }

    /** Somebody who has not allowed the microphone gets another widget than the one with "Talk", and sees that before adding it. */
    @Test fun thePageShowsWhatAWidgetWouldBeOnThisPhone() {
        fun page(microphone: Boolean = true, connected: Boolean = true): Set<String> {
            var texts = emptySet<String>()
            Stage.draw(Scene("WidgetsNow", Page.Widgets, connected, microphone), Look()) { roots ->
                texts = roots.flatMap { it.all() }.filterIsInstance<TextView>().filter { it.isShown }.map { it.text.toString() }.toSet()
            }
            return texts
        }
        fun word(id: Int) = app.getString(id)
        val usual = page()
        assertTrue("$usual", word(R.string.widgets_talk) in usual)
        val typing = page(microphone = false)
        assertTrue("$typing", word(R.string.widgets_talk) !in typing && word(R.string.widgets_type) in typing)
        val off = page(connected = false)
        assertTrue("$off", word(R.string.widgets_connect) in off || word(R.string.widgets_connect_short) in off)
        // What is made up stays: two routines, and an answer at 9:38.
        for (texts in listOf(usual, typing, off)) assertTrue("$texts", app.getString(R.string.widgets_number, 1) in texts)
    }

    @Test fun pickerPreviewLayoutsHaveZeroFaultsAt200PercentAndDark() {
        val layouts = listOf(
            Triple(R.layout.widgets_preview_ask, Ask.width, Ask.height),
            Triple(R.layout.widgets_preview_status, Status.width, Status.height),
            Triple(R.layout.widgets_preview_talk, Talk.width, Talk.height),
            Triple(R.layout.widgets_preview_routines, Routines.width, Routines.height),
        )
        val looks = listOf(
            Look(412, 915, text = 1f, language = "en", dark = false),
            Look(412, 915, text = 1f, language = "en", dark = true),
            Look(412, 915, text = 2f, language = "en", dark = true, bold = true),
            Look(412, 915, text = 2f, language = "de", dark = false, bold = true),
            Look(280, 653, text = 2f, language = "de", dark = true, bold = true),
            Look(360, 780, text = 2f, language = "ar", dark = true),
        )
        for (look in looks) for ((layoutId, w, h) in layouts) {
            val width = minOf(w, look.width - if (look.width < 320) 24 else 40)
            val (_, res) = render(look, width, h) { ctx, parent -> LayoutInflater.from(ctx).inflate(layoutId, parent, false) }
            assertEquals("Picker preview $layoutId ${width}x$h $look", emptyList<Fault>(), res.second)
        }
        // Android 11 previewImage vector drawables load in light and dark mode.
        for (dark in listOf(false, true)) {
            Stage.set(Look(dark = dark))
            for (res in listOf(R.drawable.widgets_preview_ask, R.drawable.widgets_preview_status, R.drawable.widgets_preview_talk, R.drawable.widgets_preview_routines)) {
                val drawable = ContextCompat.getDrawable(app, res)
                assertNotNull("Missing previewImage $res", drawable)
                assertTrue(drawable!!.intrinsicWidth > 0 && drawable.intrinsicHeight > 0)
            }
        }
    }

    @Test fun launcherBoundsHandleApi30PortraitLandscapeAndApi31Sizes() {
        val opts30 = Bundle().apply {
            putInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH, 250)
            putInt(AppWidgetManager.OPTION_APPWIDGET_MAX_WIDTH, 380)
            putInt(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT, 110)
            putInt(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT, 176)
        }
        assertEquals(WidgetBounds.Orientations(380 to 110, 250 to 176), widgetBounds(opts30, 368, 176, sdk = 30))

        val zeros = Bundle().apply {
            putInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH, 0)
            putInt(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT, 0)
        }
        assertEquals(WidgetBounds.Single(368, 76), widgetBounds(zeros, 368, 76, sdk = 30))

        val opts31 = Bundle().apply {
            putParcelableArrayList(AppWidgetManager.OPTION_APPWIDGET_SIZES, arrayListOf(SizeF(0f, 50f), SizeF(256f, 176f), SizeF(368f, 120f), SizeF(256.4f, 176.2f)))
        }
        val b31 = widgetBounds(opts31, 368, 176, sdk = 31)
        assertTrue(b31 is WidgetBounds.Sized)
        assertEquals(2, (b31 as WidgetBounds.Sized).sizes.size)

        assertEquals(WidgetBounds.Orientations(380 to 110, 250 to 176), widgetBounds(opts30, 368, 176, sdk = 31))
    }

    @Test fun privateDataStaysOutOfWidgetTextAndPendingIntents() {
        Stage.set(Look())
        val terp = app as Terp
        val salt = terp.routineSalt()
        val secretRoutine = Routine("Doctor appointment", listOf("Call clinic"))
        val key = routineKey(secretRoutine, salt)
        val privateRoutines = Contents(rows = listOf(RoutineRow("Routine 1", key)))
        val (texts, res) = inflateWidget(Look(), Routines, 176, 176, privateRoutines)
        assertEquals(emptyList<Fault>(), res.second)
        assertFalse("Routine name leaked: $texts", texts.any { it.contains("Doctor", ignoreCase = true) })
        assertFalse("Routine key leaked name: $key", key.contains("Doctor", ignoreCase = true))

        val (statusTexts, statusRes) = inflateWidget(Look(), Status, 368, 176, Contents(time = "9:38", at = 12345L, answer = null))
        assertEquals(emptyList<Fault>(), statusRes.second)
        assertFalse(statusTexts.any { it.contains("Battery") })
        assertTrue(statusTexts.any { it.contains("9:38") })
    }
}
