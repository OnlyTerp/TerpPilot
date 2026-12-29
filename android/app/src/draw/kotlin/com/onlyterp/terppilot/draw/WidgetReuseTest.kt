package com.onlyterp.terppilot.draw

import android.app.PendingIntent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.ColorFilter
import android.graphics.drawable.Drawable
import android.view.View
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.RemoteViews
import android.widget.TextView
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.kit.Tones
import com.onlyterp.terppilot.widgets.*
import com.onlyterp.terppilot.widgets.Row as RoutineRow
import com.onlyterp.terppilot.widgets.Widget.*
import kotlin.random.Random
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.Look as Appearance

/** A launcher keeps the view of a widget while its layout is the same, and only carries out the new instructions on it. What a state leaves out stays as the state before it left it. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class WidgetReuseTest {
    private val app get() = Terp.here
    private val long = "The museum opens at ten tomorrow and the last tour starts at four."
    private val told = Contents(time = "9:38", at = 1, answer = "Battery is at 82%.")
    private val names = listOf("Morning", "Evening", "Focus", "Walk").map { RoutineRow(it, "key of $it") }
    private val states = mapOf(
        "setup" to Contents(setup = true), "ready" to Contents(), "answered" to told.copy(answer = null), "answer" to told, "long answer" to told.copy(answer = long, at = 2),
        "too long" to told.copy(answer = List(6) { long }.joinToString(" ")), "off" to told.copy(off = true), "not connected" to told.copy(connected = false),
        "hidden" to told.copy(until = "10:11"), "no microphone" to told.copy(microphone = false), "no speech" to told.copy(ears = false), "no key" to told.copy(keyless = true), "no key and off" to Contents(keyless = true, off = true, until = "10:11"), "working" to Contents(task = "one"), "working again" to Contents(task = "two"), "question" to Contents(waiting = true))
    private val lists = mapOf("setup" to Contents(setup = true), "none" to Contents(), "damaged" to Contents(damaged = true), "one" to Contents(rows = names.take(1)), "four" to Contents(rows = names),
        "changed" to Contents(rows = names.map { it.copy(key = it.key + " now") }), "private" to Contents(rows = names.indices.map { RoutineRow("Routine ${it + 1}", "key $it") }), "long" to Contents(rows = listOf(RoutineRow("Aufgabenverwaltungseinstellungen", "a"))))
    private fun states(widget: Widget) = if (widget == Routines) lists else states
    private fun sizes(widget: Widget) = when (widget) {
        Ask -> listOf(368 to 76, 368 to 108, 258 to 48, 180 to 64, 124 to 76, 120 to 60)
        Status -> listOf(368 to 176, 368 to 118, 232 to 176, 176 to 104, 128 to 112, 90 to 90)
        Talk -> listOf(80 to 76, 176 to 76, 176 to 48, 124 to 60, 60 to 100, 48 to 48)
        Routines -> listOf(176 to 176, 369 to 372, 232 to 220, 176 to 144, 100 to 100)
    }

    private class Step(val name: String, val views: RemoteViews, val wide: Int, val high: Int) { var alone = emptyList<String>(); var picture: Bitmap? = null }

    private fun steps(widget: Widget, tones: Map<String, Tones>, sizes: List<Pair<Int, Int>> = sizes(widget)) = tones.flatMap { (look, tones) -> sizes.flatMap { (wide, high) -> states(widget).map { (state, data) ->
        Step("$widget, $state, $wide x $high, $look", Form(app, wide, high, data, tones).make(widget), wide, high) } } }

    /** What Android's AppWidgetHostView does. */
    private inner class Host {
        val home = FrameLayout(app)
        private var layout = 0
        fun show(step: Step): View {
            if (step.views.layoutId == layout) step.views.reapply(app, home.getChildAt(0))
            else { home.removeAllViews(); home.addView(step.views.apply(app, home)); layout = step.views.layoutId }
            return home.getChildAt(0)
        }
    }

    private val tag = app.resources.getIdentifier("pending_intent_tag", "id", "android")
    private fun name(view: View) = if (view.id == View.NO_ID) "?" else app.resources.getResourceEntryName(view.id)
    private fun number(filter: ColorFilter) = filter.javaClass.getMethod("getColor").invoke(filter) as Int
    private fun Drawable?.source() = this?.let { val id = shadowOf(it).createdFromResId; if (id > 0) app.resources.getResourceEntryName(id) else "?" }

    /** Everything that somebody sees, hears or taps. Nobody finds what is in a part that is not there. */
    private fun told(view: View, into: MutableList<String> = mutableListOf(), at: String = ""): List<String> {
        val here = "$at/${name(view)}"
        if (view.visibility != View.VISIBLE) return into.also { it += "$here ${if (view.visibility == View.GONE) "gone" else "invisible"}" }
        val tap = (view.getTag(tag) as? PendingIntent)?.let { shadowOf(it).savedIntent.run { "$action $identifier" } }
        into += "$here says ${view.contentDescription}, ${if (view.isClickable) "opens $tap" else "is no button"}, room ${view.paddingLeft} ${view.paddingTop} ${view.paddingRight} ${view.paddingBottom}, on ${view.background.source()}" +
            when (view) {
                is TextView -> ", “${view.text}” ${view.textSize} ${Integer.toHexString(view.currentTextColor)}"
                is ImageView -> ", sign ${view.drawable.source()} ${Integer.toHexString(view.colorFilter?.let(::number) ?: view.imageTintList?.defaultColor ?: 0)}"
                else -> ""
            }
        if (view is ViewGroup) for (i in 0 until view.childCount) told(view.getChildAt(i), into, "$here$i")
        return into
    }

    private fun picture(view: View, step: Step): Bitmap {
        fun exactly(dp: Int) = View.MeasureSpec.makeMeasureSpec((dp * app.resources.displayMetrics.density).toInt(), View.MeasureSpec.EXACTLY)
        view.measure(exactly(step.wide), exactly(step.high)); view.layout(0, 0, view.measuredWidth, view.measuredHeight)
        return Bitmap.createBitmap(view.width, view.height, Bitmap.Config.ARGB_8888).also { view.draw(Canvas(it)) }
    }

    /** [draws]: compare each pixel, too. */
    private fun check(steps: List<Step>, order: Sequence<Step>, draws: Boolean = false): Collection<String> {
        for (step in steps) Host().show(step).let { step.alone = told(it); if (draws) step.picture = picture(it, step) }
        val host = Host()
        var before = "nothing"
        val wrong = linkedMapOf<String, String>()
        for (step in order) {
            val view = host.show(step)
            val now = told(view)
            for (line in now - step.alone.toSet()) wrong.putIfAbsent(line.substringBefore(' ') + step.name.substringBefore(" x"), "after $before\n    ${step.name}: $line\n    alone: ${step.alone.filter { it.substringBefore(' ') == line.substringBefore(' ') }}")
            if (now == step.alone && draws && !picture(view, step).sameAs(step.picture)) wrong.putIfAbsent(step.name, "after $before\n    ${step.name} is drawn differently")
            before = step.name
        }
        return wrong.values
    }

    /** A few of each widget are enough to see what is wrong. */
    private fun none(faults: List<Pair<Widget, String>>) =
        assertTrue("${faults.size} faults\n" + faults.groupBy { it.first }.values.flatMap { it.take(8) }.joinToString("\n") { it.second }, faults.isEmpty())

    private fun looks(base: Tones) = mapOf("plain" to base, "strong" to Tones.strong(base), "wallpaper" to base.copy(panel = base.chosen, neutral = base.askFill))

    /** Each one follows each one exactly once. */
    private fun <T> everyPair(all: List<T>) = (all.indices.flatMap { i -> listOf(all[i]) + all.drop(i + 1).flatMap { listOf(all[i], it) } } + all[0]).asSequence()

    /** Every state after every other one, at every size, in every theme. */
    @Test fun aStateSaysAndShowsTheSameWhateverStoodThereBefore() {
        val faults = mutableListOf<Pair<Widget, String>>()
        for (look in listOf(Look(dpi = 160, dark = false), Look(dpi = 160), Look(280, 653, 160, 2f, "ar", bold = true))) {
            Stage.set(look)
            val base = if (look.dark) Tones.night else Tones.day
            for (widget in Widget.entries) for (tones in looks(base)) for (size in sizes(widget)) {
                val steps = steps(widget, mapOf(tones.key to tones.value), listOf(size))
                faults += check(steps, everyPair(steps), draws = tones.key != "wallpaper" && size in sizes(widget).take(2)).map { widget to it }
            }
        }
        none(faults)
    }

    /** The words, signs, colours and taps only: Android keeps some measurements and pictures of the size before, whoever sets the text. The person drags its edge, changes the look, or turns the phone while it stays the same view. */
    @Test fun aNewSizeOrLookLeavesNothingBehind() {
        val faults = mutableListOf<Pair<Widget, String>>()
        for (look in listOf(Look(dpi = 160, dark = false), Look(dpi = 160))) {
            Stage.set(look)
            for (widget in Widget.entries) {
                val steps = steps(widget, looks(if (look.dark) Tones.night else Tones.day))
                val dice = Random(7)
                faults += check(steps, generateSequence { steps[dice.nextInt(steps.size)] }.take(1500)).map { widget to it }
            }
        }
        none(faults)
    }
}
