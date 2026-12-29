package com.onlyterp.terppilot.widgets

import android.content.Context
import android.content.res.Configuration
import android.graphics.Typeface
import android.graphics.text.LineBreaker
import android.os.Build
import android.text.Layout
import android.text.SpannableString
import android.text.SpannableStringBuilder
import android.text.Spanned
import android.text.StaticLayout
import android.text.TextPaint
import android.text.TextUtils
import android.text.style.StyleSpan
import android.util.TypedValue
import android.view.View
import android.widget.RemoteViews
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.R.drawable as D
import com.onlyterp.terppilot.R.id as I
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.Tones
import com.onlyterp.terppilot.kit.level
import com.onlyterp.terppilot.kit.wantsContrast
import kotlin.math.ceil
import kotlin.math.floor
import terp.core.Look

internal enum class Widget(val provider: Class<*>, val title: Int, val about: Int, val add: Int, val width: Int, val height: Int) {
    Ask(AskWidget::class.java, S.widgets_ask, S.widgets_ask_about, S.widgets_add_ask, 368, 76),
    Status(StatusWidget::class.java, S.widgets_status, S.widgets_status_about, S.widgets_add_status, 368, 176),
    Talk(TalkWidget::class.java, S.widgets_talk, S.widgets_talk_about, S.widgets_add_talk, 80, 76),
    Routines(RoutinesWidget::class.java, S.widgets_routines, S.widgets_routines_about, S.widgets_add_routines, 176, 176);

    val privacy get() = this == Status || this == Routines
}

internal data class Row(val label: String, val key: String = "")

internal data class Contents(
    val setup: Boolean = false, val connected: Boolean = true, val off: Boolean = false, val until: String? = null, val microphone: Boolean = true,
    /** Something on this phone, or a server, turns speech into text. */
    val ears: Boolean = true,
    /** The brain can't answer without a key, and there is none. */
    val keyless: Boolean = false,
    /** Without a brain it does short requests, and does not promise more. */
    val limited: Boolean = false,
    val time: String? = null, val at: Long? = null, val answer: String? = null,
    val rows: List<Row> = emptyList(), val damaged: Boolean = false,
    val task: String? = null, val waiting: Boolean = false, val listening: Boolean = false,
)

internal data class RoutinePlan<T>(val rows: List<List<T>>, val usedHeight: Int)

/** Only complete names are eligible. Never skip one and relabel a later routine with its index. [bare]: one below the other, without sign and arrow. */
internal fun <T> routineRows(
    items: List<T>, room: Int, wide: Int, bare: Boolean,
    label: (T) -> String, lastHeight: Int = 48,
    measure: (String, Int, Boolean) -> Int?,
): RoutinePlan<T> {
    val col2Space = (wide - 16) / 2 - 56
    if (!bare && items.size > 1 && col2Space > 0 && items.all { measure(label(it), col2Space, false) == 48 }) {
        val capacity = ((room - lastHeight) / 49).coerceAtLeast(0)
        val picked = items.take(capacity * 2).chunked(2)
        return RoutinePlan(picked, lastHeight + picked.size * 49)
    }
    val col1Space = wide - if (bare) 4 else 56
    if (col1Space <= 0) return RoutinePlan(emptyList(), lastHeight)
    var used = lastHeight
    val picked = mutableListOf<List<T>>()
    for (item in items) {
        val h = measure(label(item), col1Space, true) ?: break
        if (used + 1 + h > room) break
        used += 1 + h
        picked += listOf(item)
    }
    return RoutinePlan(picked, used)
}

private fun withoutSpaces(char: Char) = Character.isIdeographic(char.code) ||
    Character.UnicodeScript.of(char.code) in listOf(Character.UnicodeScript.HIRAGANA, Character.UnicodeScript.KATAKANA, Character.UnicodeScript.HANGUL) ||
    Character.UnicodeBlock.of(char) in listOf(Character.UnicodeBlock.CJK_SYMBOLS_AND_PUNCTUATION, Character.UnicodeBlock.HALFWIDTH_AND_FULLWIDTH_FORMS)

internal fun hasSplitWord(text: CharSequence, layout: StaticLayout): Boolean {
    for (i in 0 until layout.lineCount - 1) {
        val e = layout.getLineEnd(i)
        if (e !in 1 until text.length) continue
        val before = text[e - 1]
        val after = text[e]
        if (before.isWhitespace() || after.isWhitespace() || before == '-' || before == '/') continue
        if (withoutSpaces(before) || withoutSpaces(after)) continue
        return true
    }
    return false
}

internal fun Context.sample(show: Boolean = false) = Contents(
    time = getString(S.widgets_time), answer = if (show) getString(S.widgets_example) else null,
    rows = if (show) listOf(Row(getString(S.widgets_morning)), Row(getString(S.lists_bedtime)))
        else listOf(Row(getString(S.widgets_number, 1)), Row(getString(S.widgets_number, 2))),
)

/** The same state with made-up answers and names. Without History there is no answer, and no time of one. */
internal fun Contents.example(context: Context, show: Boolean, history: Boolean) = context.sample(show).let { made ->
    copy(time = made.time.takeIf { history }, answer = made.answer.takeIf { history }, rows = made.rows)
}

internal fun Context.widgetTones(look: Look.All): Tones {
    val dark = resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK == Configuration.UI_MODE_NIGHT_YES
    val base = if (dark) Tones.night else Tones.day
    if (look.strong || wantsContrast(this)) return Tones.strong(base)
    if (!look.wallpaper || Build.VERSION.SDK_INT < 31) return base
    val panel = Color(getColor(R.color.widgets_paper))
    val neutral = Color(getColor(R.color.widgets_tint))
    fun edge(fill: Color) = Tones.contrast(base.edge, fill) >= 3
    return Tones.tinted(base, base.canvas,
        if (edge(panel) && Tones.contrast(base.ask, panel) >= 4.5 && (dark || Tones.contrast(base.green, panel) >= 3)) panel else base.panel,
        if (edge(neutral)) neutral else base.neutral, base.chosen)
}

/** How a button of 48 shows its words: beside the sign, then alone, then smaller. After that only the sign is left. */
private enum class Way(val sides: Int, val size: Int, val lines: Int) { Both(60, 16, 1), Word(28, 16, 2), Small(28, 14, 2), Least(28, 12, 2) }
private const val BAR = 76
/** As low as a bar gets. Large Arabic words need nearly all of that. */
private const val LOW = 48
private data class Shown(val text: String, val size: Int, val sign: Boolean)

/** Width and height are the launcher's inner bounds in dp. Private strings have already been removed.
 * A launcher carries out the instructions of a new state on the view of the old one while the layout is the same. So every state sets all that another one with its layout sets. */
internal class Form(
    private val context: Context, private val width: Int, private val height: Int,
    private val data: Contents, private val t: Tones, private val preview: Boolean = false,
) {
    private val busy = !data.setup && (data.listening || data.waiting || data.task != null)
    private val busyLabel get() = word(when { data.waiting -> S.widgets_needs; data.listening -> S.widgets_listening; else -> S.widgets_working })
    private val shortLabels get() = when {
        data.waiting -> listOf(S.widgets_waiting, S.widgets_question_short)
        data.listening -> listOf(S.widgets_open, S.notice_open)
        else -> listOf(S.widgets_stop)
    }.map(::word)
    private val busySpoken get() = when {
        data.waiting -> word(S.widgets_question_spoken)
        data.listening -> context.getString(S.widgets_read, busyLabel, word(S.widgets_open))
        else -> busyLabel
    }
    /** Whoever steers the phone by voice says what stands on the button. */
    private fun spoken(shown: CharSequence?) = if (data.waiting && shown == word(S.widgets_waiting)) word(S.widgets_waiting) else busySpoken
    private val busyAction get() = if (data.waiting || data.listening) Destination.Home else Destination.Stop
    private val busySign get() = when { data.waiting -> D.s_shield; data.listening -> D.s_home; else -> D.s_stop }
    private val talkAction get() = if (data.setup) Destination.Home else talkLeads(data.connected, data.microphone, data.ears)
    private val root = android.R.id.background
    // Two rows of 48 and what is left for the edge, at most 12.
    private val pad = ((height - 96) / 2).coerceIn(0, 12)
    private val stacks = pad >= 4
    private val sizes = listOf(18, 16, 14, 12)
    private val plain = if (t.dark) Tones.night else Tones.day
    private val metrics = context.resources.displayMetrics
    private fun dpFloor(n: Int) = floor(n * metrics.density).toInt()
    private fun word(id: Int) = context.getString(id)
    private fun panel() = when { t.strong -> D.widgets_strong; t.panel != plain.panel -> D.widgets_paper; else -> D.widgets_panel }
    private fun neutral() = if (t.neutral != plain.neutral) D.widgets_tint else D.widgets_neutral

    private fun paint(sp: Int) = TextPaint(TextPaint.ANTI_ALIAS_FLAG).apply {
        density = metrics.density
        textSize = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, sp.toFloat(), metrics)
        val extra = if (Build.VERSION.SDK_INT >= 31) context.resources.configuration.fontWeightAdjustment else 0
        typeface = Typeface.create(Typeface.create("sans-serif-medium", Typeface.NORMAL), (500 + extra.coerceIn(0, 300)).coerceIn(1, 1000), false)
        textLocales = context.resources.configuration.locales
    }

    private fun layoutText(text: CharSequence, sp: Int, wide: Int): StaticLayout? {
        if (wide <= 0 || text.length > 512 || text.isBlank()) return null
        val px = dpFloor(wide)
        if (px <= 0) return null
        return StaticLayout.Builder.obtain(text, 0, text.length, paint(sp), px)
            .setIncludePad(false)
            .setUseLineSpacingFromFallbacks(true)
            .setBreakStrategy(LineBreaker.BREAK_STRATEGY_SIMPLE)
            .setHyphenationFrequency(Layout.HYPHENATION_FREQUENCY_NONE)
            .build()
    }

    private fun fits(text: CharSequence, sp: Int, wide: Int, high: Int, lines: Int = 1): Boolean {
        if (high <= 0) return false
        val layout = layoutText(text, sp, wide) ?: return false
        val px = dpFloor(wide)
        return layout.lineCount <= lines && layout.height <= dpFloor(high) && !hasSplitWord(text, layout) &&
            (0 until layout.lineCount).all { maxOf(layout.getLineWidth(it), layout.getLineMax(it)) <= px }
    }

    private fun widthDp(text: CharSequence, sp: Int): Int = ceil(StaticLayout.getDesiredWidth(text, paint(sp)) / metrics.density).toInt()

    /** Not less than the sign beside it. */
    private fun highDp(text: CharSequence, sp: Int, wide: Int) = maxOf(24, ceil((layoutText(text, sp, wide)?.height ?: 0) / metrics.density).toInt())

    private fun rowHeight(text: CharSequence, wide: Int, maxHigh: Int, allowTwo: Boolean, sp: Int = 16): Int? {
        if (fits(text, sp, wide, 40, 1)) return 48
        if (!allowTwo) return null
        val layout = layoutText(text, 16, wide) ?: return null
        val px = dpFloor(wide)
        if (layout.lineCount > 2 || hasSplitWord(text, layout) ||
            (0 until layout.lineCount).any { maxOf(layout.getLineWidth(it), layout.getLineMax(it)) > px }) return null
        val h = maxOf(48, ceil(layout.height / metrics.density).toInt() + 10)
        return if (h <= maxHigh) h else null
    }

    private fun RemoteViews.visible(id: Int, on: Boolean) = setViewVisibility(id, if (on) View.VISIBLE else View.GONE)
    // The launcher chooses the background from its own day/night resources, even if the app forces Dark.
    private fun RemoteViews.foreground(id: Int, method: String, color: Color, fixed: Boolean = false) {
        if (fixed || Build.VERSION.SDK_INT < 31) return setInt(id, method, color.toArgb())
        fun forTheme(base: Tones): Int {
            val theme = if (t.strong) Tones.strong(base) else base
            return when (color) {
                t.ink -> theme.ink
                t.second -> theme.second
                t.green -> theme.green
                t.ask -> theme.ask
                else -> color
            }.toArgb()
        }
        setColorInt(id, method, forTheme(Tones.day), forTheme(Tones.night))
    }
    private fun RemoteViews.sign(id: Int, color: Color, fixed: Boolean = false) = foreground(id, "setColorFilter", color, fixed)
    private fun RemoteViews.fill(id: Int, image: Int) = setInt(id, "setBackgroundResource", image)
    private fun RemoteViews.text(id: Int, value: CharSequence, color: Color, sp: Int, fixed: Boolean = false) {
        setTextViewText(id, if (value is String) level(value) else value)
        foreground(id, "setTextColor", color, fixed)
        setTextViewTextSize(id, TypedValue.COMPLEX_UNIT_SP, sp.toFloat())
    }
    private fun RemoteViews.target(id: Int, label: CharSequence, action: Destination, key: String = "") {
        setContentDescription(id, label)
        if (!preview) setOnClickPendingIntent(id, context.launch(action, key))
    }
    private fun RemoteViews.edges(id: Int, start: Int, top: Int, end: Int, bottom: Int) {
        val left = context.resources.configuration.layoutDirection == View.LAYOUT_DIRECTION_LTR
        setViewPadding(id, dpFloor(if (left) start else end), dpFloor(top), dpFloor(if (left) end else start), dpFloor(bottom))
    }
    private fun way(room: Int, vararg names: String, from: Way = Way.Both) =
        Way.entries.firstOrNull { it >= from && names.all { name -> fits(name, it.size, room - it.sides, 42, it.lines) } }
    private fun RemoteViews.button(sign: Int, gap: Int, words: Int, name: String, way: Way?, color: Color) {
        visible(sign, way == null || way == Way.Both)
        visible(gap, way == Way.Both)
        visible(words, way != null)
        text(words, name, color, way?.size ?: 16)
    }
    /** Two facts on one line, or each on its own. Broken inside of one they would read as one. */
    private fun split(text: CharSequence, sp: Int, wide: Int, high: Int): CharSequence? {
        val at = TextUtils.indexOf(text, " · ")
        if (at < 0) return text.takeIf { fits(it, sp, wide, high, 2) }
        if (fits(text, sp, wide, high)) return text
        val two = if (text is String) text.replace(" · ", "\n") else SpannableStringBuilder(text).replace(at, at + 3, "\n")
        return two.takeIf { fits(it, sp, wide, high, 2) }
    }
    /** The words of a widget that is one button. The first name is the best one. */
    private fun whole(wide: Boolean, names: List<String>, high: Int = height, sizes: List<Int> = if (wide) listOf(18, 16) else listOf(14, 12)): Shown? {
        // On two lines the dot between "Needs your answer · Open" would end the first one. Two lines in a low bar would touch its edges.
        val low = wide && high <= LOW
        for (sign in listOf(true, false)) for (size in sizes) for (name in names) for (text in if (low) listOf(name) else listOf(name, name.replace(" · ", "\n")).distinct())
            if (if (wide) fits(text, size, width - if (sign) 68 else 36, high - if (low) 4 else 12, if (!low && (' ' in text && " · " !in text || '\n' in text)) 2 else 1)
                else fits(text, size, width - 18, height - if (sign) 44 else 12, if (" · " in text) 1 else 2)) return Shown(text, size, sign)
        return null
    }
    private fun layout(id: Int) = RemoteViews(context.packageName, id)
    private fun open(routines: Boolean = false, status: Boolean = false) = layout(R.layout.widgets_open).apply {
        fill(root, panel())
        sign(I.w_single, t.green)
        setImageViewResource(I.w_single, if (routines) D.s_repeat else D.widgets_bars)
        val label = word(when { routines -> S.widgets_all; status -> S.widgets_open_status; else -> S.widgets_open })
        text(I.w_open, label, t.ink, 16)
        val both = fits(label, 16, width - 20, height - 52, 2)
        val alone = !both && fits(label, 16, width - 28, height - 20, 2)
        visible(I.w_single, !alone)
        visible(I.w_open, both || alone)
        target(root, label, if (routines) Destination.All else Destination.Home)
    }

    fun make(widget: Widget): RemoteViews = when {
        widget == Widget.Ask && (width < 124 || height < 48) && (!data.listening || data.setup) -> open()
        busy && widget == Widget.Status -> asked() ?: occupied(widget)
        widget == Widget.Status && (!stacks || width < 132 && (data.setup || talkAction != Destination.Type) || width < 72) -> open(status = true)
        busy && widget != Widget.Routines -> occupied(widget)
        widget == Widget.Talk -> talk()
        widget == Widget.Ask -> ask()
        height < 72 || width < 132 -> open(widget == Widget.Routines && !data.setup)
        widget == Widget.Status || data.setup -> status()
        height < 152 -> open(true)
        else -> routines()
    }

    /** What goes on, and below it the one button for it. */
    private fun asked(): RemoteViews? {
        val wide = width - 24
        val title = word(when { data.waiting -> S.widgets_asks; data.listening -> S.widgets_listening; else -> S.home_working })
        val size = sizes.firstOrNull { stacks && fits(title, it, wide - 36, height - 2 * pad - 52, 3) } ?: return null
        val color = if (data.waiting) t.ask else t.ink
        val from = if (data.waiting) Way.Word else Way.Both
        val (label, way) = shortLabels.firstNotNullOfOrNull { name -> way(wide, name, from = from)?.let { name to it } } ?: (shortLabels.last() to null)
        return layout(R.layout.widgets_status).apply {
            fill(root, panel())
            edges(root, 12, pad, 12, pad)
            visible(I.w_headline, true)
            edges(I.w_headline, 0, 0, 0, 0)
            visible(I.w_state, true)
            setImageViewResource(I.w_state, if (data.waiting) D.s_shield else D.widgets_bars)
            sign(I.w_state, if (data.waiting) t.ask else t.green)
            text(I.w_title, title, color, size)
            visible(I.w_result, false)
            visible(I.w_type, false)
            visible(I.w_type_sign, false)
            setImageViewResource(I.w_mic, busySign)
            button(I.w_mic, I.w_talk_gap, I.w_talk_text, label, way, if (data.waiting) t.ask else t.onAction)
            sign(I.w_mic, if (data.waiting) t.ask else t.onAction)
            fill(I.w_talk, if (data.waiting) D.widgets_asking else D.widgets_action)
            target(I.w_headline, if (data.waiting) busyLabel else context.getString(S.widgets_read, title, word(S.widgets_open)), Destination.Home)
            target(I.w_talk, if (data.waiting) spoken(label.takeIf { way != null }) else label, busyAction, data.task.orEmpty())
        }
    }

    private fun occupied(widget: Widget): RemoteViews {
        val wide = width >= 124
        fun words(high: Int) = when {
            data.waiting && wide && high <= LOW -> null
            data.listening -> whole(wide, listOf(busyLabel), high, sizes)
            widget == Widget.Talk -> null
            else -> whole(wide, listOf(busyLabel), high)
        } ?: whole(wide, shortLabels, high) ?: (if (data.waiting) whole(wide, listOf(word(S.notice_open)), high) else null)
            // Small words still say more than a sign alone.
            ?: if (wide) whole(wide, shortLabels + if (data.waiting) listOf(word(S.notice_open)) else emptyList(), high, listOf(14, 12)) else null
        val shown = words(height)
        // Lime acts, amber asks: a question is as dark here as its card.
        val asks = widget == Widget.Talk && data.waiting
        val color = when { asks -> Tones.night.ask; widget == Widget.Talk -> t.onAction; data.waiting -> t.ask; else -> t.ink }
        return layout(if (wide) R.layout.widgets_wide else R.layout.widgets_talk).apply {
            fill(root, when { asks -> if (wide) D.widgets_question_bar else D.widgets_question; widget == Widget.Talk -> lime(wide); widget == Widget.Ask -> bar(); else -> panel() })
            if (wide && widget == Widget.Ask) slim(words(BAR) == shown)
            sign(I.w_mic, when { widget == Widget.Talk -> color; data.waiting -> t.ask; else -> t.green }, fixed = asks)
            setImageViewResource(I.w_mic, if (data.listening) D.widgets_bars else busySign)
            show(shown, color, fixed = asks)
            target(root, spoken(shown?.text), busyAction, data.task.orEmpty())
        }
    }

    private fun RemoteViews.show(shown: Shown?, color: Color, fixed: Boolean = false) {
        if (width >= 124) (if (height <= LOW) 2 else 4).let { edges(root, 16, it, 16, it) }
        visible(I.w_mic, shown?.sign != false)
        visible(I.w_talk_gap, shown?.sign == true)
        visible(I.w_talk, shown != null)
        if (shown != null) text(I.w_talk, shown.text, color, shown.size, fixed)
    }
    /** The ground of Talk. */
    private fun lime(wide: Boolean) = if (wide) D.widgets_action else D.widgets_square

    private fun talk(): RemoteViews {
        val wide = width >= 124
        val action = talkAction
        val named = if (data.setup) Named(S.widgets_setup, D.s_settings, S.widgets_setup_talk) else named(action)
        // "Connect" is too wide for one cell in large letters.
        val shown = whole(wide, (listOf(named.name, named.short) + if (!wide && action == Destination.Connect) listOf(S.widgets_setup) else emptyList()).distinct().map(::word))
        return layout(if (wide) R.layout.widgets_wide else R.layout.widgets_talk).apply {
            fill(root, lime(wide))
            setImageViewResource(I.w_mic, named.sign)
            sign(I.w_mic, t.onAction)
            show(shown, t.onAction)
            target(root, word(named.spoken), action)
        }
    }

    /** A cell is often higher than the bar. It stays slim in the middle, unless its words need the height. */
    private fun RemoteViews.slim(fits: Boolean) {
        (if (fits && height > BAR) (height - BAR) / 2 else 0).let { edges(I.w_slot, 0, it, 0, it) }
    }

    private fun bar() = when (panel()) {
        D.widgets_strong -> D.widgets_bar_strong
        D.widgets_paper -> D.widgets_bar_paper
        else -> D.widgets_bar
    }

    private fun ask(): RemoteViews {
        val action = talkAction
        val prompt = word(if (data.setup) S.widgets_finish else S.widgets_ask_prompt)
        val showSpeak = !data.setup && action != Destination.Type
        val showType = !data.setup
        val showEnd = width >= if (showSpeak) 188 else 140
        val usual = if (width < 296) 16 else 18
        // The sign and the words, the short word, the word alone. The buttons come before all of them.
        fun whole(name: String, mark: Boolean, size: Int, high: Int) = (height >= 64 || data.setup) && fits(name, size,
            width - 26 - (if (showEnd) 8 else 0) - (if (showSpeak) 60 else 0) - (if (showType) 48 else 8) - if (mark) 52 else 16, maxOf(high - 16, LOW - 4), if (' ' in name && height >= 64) 2 else 1)
        val short = word(if (data.setup) S.widgets_setup else S.widgets_ask_short)
        // Before setup the words are all there is, so they stand in a low bar, too, and smaller if need be.
        fun words(high: Int) = (if (data.setup) listOf(usual, 14, 12) else listOf(usual)).firstNotNullOfOrNull { size ->
            listOf(prompt to true, short to true, short to false).firstOrNull { (name, mark) -> whole(name, mark, size, high) }?.let { (name, mark) -> Shown(name, size, mark) } }
        val shown = words(height)
        val showMark = shown?.sign ?: (width >= if (showSpeak) 180 else 124)
        return layout(if (data.setup) R.layout.widgets_ask_setup else R.layout.widgets_ask).apply {
            fill(root, bar())
            slim(words(BAR) == shown)
            ((height - 48) / 2).coerceIn(0, 8).let { edges(root, 8, it, 8, it) }
            val limeType = !data.setup && action == Destination.Type
            // In a low bar the circles are smaller than what a finger can touch, so that they stay off its edge.
            val low = height < 56
            val lime = if (low) D.widgets_action_low else D.widgets_action
            fill(I.w_keyboard, when { limeType -> lime; !low -> neutral(); neutral() == D.widgets_tint -> D.widgets_tint_low; else -> D.widgets_neutral_low })
            fill(I.w_speak, lime)
            for (id in listOf(I.w_keyboard, I.w_speak)) (if (low) 14 else 12).let { edges(id, it, it, it, it) }
            sign(I.w_keyboard, if (limeType) t.onAction else t.second)
            sign(I.w_mark, t.green)
            text(I.w_prompt, shown?.text.orEmpty(), t.ink, shown?.size ?: usual)
            edges(I.w_prompt, if (showMark) 0 else 16, 0, 8, 0)
            // Keep the weighted space even without a prompt so the keyboard stays beside the microphone.
            setViewVisibility(I.w_prompt, if (shown != null) View.VISIBLE else if (showMark) View.INVISIBLE else View.GONE)
            visible(I.w_mark, showMark)
            visible(I.w_speak, showSpeak)
            visible(I.w_keyboard, showType)
            visible(I.w_ask_end, showEnd)
            if (showSpeak) {
                setImageViewResource(I.w_speak, named(action).sign)
                target(I.w_speak, word(named(action).spoken), action)
            }
            if (data.setup) target(I.w_type, prompt, Destination.Home)
            else {
                val type = word(S.widgets_type_request)
                target(I.w_type, if (shown != null) context.getString(S.lists_app_detail, shown.text, type) else type, Destination.Type)
            }
        }
    }

    private fun status(): RemoteViews {
        val wide = width - 24
        val action = talkAction
        val twoButtons = !data.setup && action != Destination.Type
        if (wide < (if (twoButtons) 108 else 48) || !stacks) return open(status = !data.setup)
        // Without its key the brain answers nothing, and that matters more than the bubble. Without the connection nothing works at all.
        val keyless = !data.setup && data.connected && data.keyless
        val off = !data.setup && (!data.connected || data.off)
        val amber = off || keyless
        val hidden = !data.setup && !amber && data.until != null
        val fullTitle = word(when {
            data.setup -> S.widgets_almost
            !data.connected -> S.widgets_unconnected
            keyless -> S.widgets_key
            data.off -> S.widgets_off
            data.limited && data.until == null -> S.home_ready_limited
            else -> S.widgets_ready
        }).let { if (hidden) context.getString(S.widgets_hidden, data.until) else it }
        val start = if (data.setup) 8 else 36
        val ready = !data.setup && !amber && !hidden
        val titles = listOf(fullTitle) + when {
            data.setup -> listOf(S.app_name)
            !data.connected -> listOf(S.widgets_unconnected_short, S.widgets_connect_short)
            keyless -> listOf(S.brain_missing)
            data.off -> listOf(S.widgets_bubble_off)
            hidden -> listOf(S.settings_bubble_show, S.widgets_show_bubble)
            data.limited -> listOf(S.widgets_short)
            else -> emptyList()
        }.map(::word)
        val headWithResult = height - 2 * pad - 96
        val headOnly = height - 2 * pad - 48
        val time = data.time
        val answer = data.answer

        /** The whole sentence, then a short one, and only then small letters. [whole]: it is worth small letters. */
        fun title(high: Int, whole: Boolean) = (if (whole) listOf(sizes) else listOf(sizes.take(2), sizes.drop(2))).firstNotNullOfOrNull { some ->
            titles.firstNotNullOfOrNull { name -> some.firstNotNullOfOrNull { size -> split(name, size, wide - start, high)?.let { it to size } } } }

        fun bolded(text: String, part: String = text): CharSequence = SpannableString(text).apply {
            if (part.isNotEmpty() && text.endsWith(part)) setSpan(StyleSpan(Typeface.BOLD), text.length - part.length, text.length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
        }

        /** The largest size that shows all of the answer. The time stands beside it where there is room. */
        fun largest(high: Int): Pair<Int, Boolean>? = if (time == null || answer == null) null else sizes.firstNotNullOfOrNull { size ->
            listOf(true, false).firstOrNull { beside ->
                if (beside) fits(time, 14, wide / 2, 40) && fits(answer, size, wide - widthDp(time, 14) - 12, high, 99) else fits(answer, size, wide, high, 99)
            }?.let { size to it }
        }

        var showHead = true
        var showResult = false
        var shownAnswer = false
        var showTime = false
        var resultText: CharSequence = ""
        var resultSpoken: CharSequence = ""
        var displayTitle: CharSequence = fullTitle
        var titleSize = 18
        var resultSize = 16

        /** What stands below the title is never larger. */
        fun below() = sizes.drop(1).filter { it <= titleSize }

        fun answered(high: Int): Boolean {
            val (size, beside) = largest(high) ?: return false
            showResult = true; shownAnswer = true; showTime = beside; resultText = answer.orEmpty(); resultSize = size
            resultSpoken = context.getString(S.widgets_read, answer, time)
            return true
        }
        fun link(high: Int) {
            val closed = context.getString(S.widgets_answered, time)
            val show = word(S.widgets_show)
            val shown = listOf(bolded(closed, show), bolded(word(S.widgets_show_result)), bolded(show))
            below().firstNotNullOfOrNull { size -> shown.firstNotNullOfOrNull { split(it, size, wide, high) }?.let { it to size } }
                ?.let { (text, size) -> showResult = true; resultText = text; resultSpoken = closed; resultSize = size }
        }

        // An answer says more than "Ready" and takes its place. A repair stays above it.
        val room = headOnly - if (headOnly < 96) 4 else 8
        if (ready && answered(room)) showHead = false
        val besideResult = if (!showHead || data.setup || headWithResult < 48) null else title(headWithResult - 4, whole = ready)
        if (besideResult != null) {
            displayTitle = besideResult.first
            titleSize = besideResult.second
            if (time == null) {
                val none = word(S.widgets_none)
                below().firstOrNull { fits(none, it, wide, 42, 2) }?.let { showResult = true; resultText = none; resultSpoken = word(S.widgets_none_open); resultSize = it }
            } else if (!answered(44)) link(42)
        }
        // Too low for both, and too long to show: the way to the answer comes first.
        if (!showResult && ready && answer != null && time != null) { link(room); showHead = !showResult }
        if (!showResult) {
            val (name, size) = title(headOnly - 4, whole = data.setup) ?: return open(status = !data.setup)
            displayTitle = name
            titleSize = size
        }

        return layout(R.layout.widgets_status).apply {
            fill(root, panel())
            edges(root, 12, pad, 12, pad)
            visible(I.w_headline, showHead)
            edges(I.w_headline, 0, 0, 0, 0)
            visible(I.w_state, !data.setup)
            setImageViewResource(I.w_state, when { amber -> D.s_warn; hidden -> D.s_bubble; else -> D.s_check })
            sign(I.w_state, when { amber -> t.ask; hidden -> t.second; else -> t.green })
            text(I.w_title, displayTitle, if (amber) t.ask else t.ink, titleSize)
            // The other titles say what a tap does.
            target(I.w_headline, if (!data.setup && !data.connected) context.getString(S.widgets_read, fullTitle, word(S.widgets_connect)) else if (data.setup || ready) context.getString(S.widgets_read, fullTitle, word(if (ready) S.widgets_open else S.widgets_finish)) else fullTitle, when {
                keyless -> Destination.Key
                hidden -> Destination.Show
                data.setup || !off -> Destination.Home
                !data.connected -> Destination.Connect
                else -> Destination.Bubble
            })
            visible(I.w_result, showResult)
            if (showResult) {
                text(I.w_answer, resultText, if (shownAnswer) t.ink else t.second, resultSize)
                visible(I.w_time, showTime)
                text(I.w_time, if (showTime) time.orEmpty() else "", t.second, 14)
                target(I.w_result, resultSpoken, Destination.Answer, data.at?.toString().orEmpty())
                // What they say stands together, in the middle between the edge and the buttons. Each row stays at least 48 high for a finger.
                val head = if (showHead) highDp(displayTitle, titleSize, wide - start) else 0
                val said = highDp(resultText, resultSize, wide - if (showTime) widthDp(time.orEmpty(), 14) + 12 else 0)
                val spare = (headOnly - head - said - if (showHead) 8 else 0).coerceAtLeast(0)
                val below = minOf(spare, (spare + pad) / 2)
                if (showHead) {
                    val row = maxOf(48, said + below).coerceAtMost(headOnly - 48)
                    val gap = minOf(8, headOnly - row - head)
                    edges(I.w_headline, 0, headOnly - row - head - gap, 0, gap)
                    edges(I.w_result, 0, 0, 0, row - said)
                } else edges(I.w_result, 0, spare - below, 0, below)
            }
            val named = if (data.setup) Named(S.widgets_finish, D.s_settings, S.widgets_finish, S.widgets_setup) else named(action)
            val names = listOf(named.name, named.short).distinct().map(::word)
            val typeText = word(S.widgets_type)
            val button = if (twoButtons) (wide - 12) / 2 else wide
            // Talk and Type stand side by side, so they look alike.
            val from = if (twoButtons && action != Destination.Talk) Way.Word else Way.Both
            val pair = names.mapNotNull { name ->
                (if (twoButtons) way(button, name, typeText, from = from) else way(button, name, from = from))?.let { name to it }
            }.minWithOrNull(compareBy({ it.second }, { (name, way) -> !fits(name, way.size, button - way.sides, 42) }))
            // What has to be done first keeps its word, and Type makes room for it.
            val alone = if (pair != null || !twoButtons || action == Destination.Talk) null
                else names.firstNotNullOfOrNull { name -> way(wide - 12 - 56, name, from = from)?.let { name to it } }
            val (talkText, talkWay) = pair ?: alone ?: (names.first() to null)
            visible(I.w_type, twoButtons && alone == null)
            visible(I.w_type_sign, alone != null)
            sign(I.w_type_sign, t.second)
            fill(I.w_type_sign, neutral())
            button(I.w_mic, I.w_talk_gap, I.w_talk_text, talkText, talkWay, t.onAction)
            button(I.w_keyboard, I.w_type_gap, I.w_type_text, typeText, talkWay, t.ink)
            setImageViewResource(I.w_mic, named.sign)
            sign(I.w_mic, t.onAction)
            fill(I.w_talk, D.widgets_action)
            sign(I.w_keyboard, t.second)
            fill(I.w_type, neutral())
            target(I.w_talk, word(named.spoken), action)
            if (twoButtons) target(if (alone == null) I.w_type else I.w_type_sign, word(S.widgets_type_request), Destination.Type)
        }
    }

    private fun routines(): RemoteViews {
        val wide = width - 24
        val room = height - 24
        val last = if (data.rows.isEmpty() && !data.damaged) S.widgets_create else S.widgets_all
        val label = word(last)
        val title = word(S.widgets_routines)
        val rows = data.rows
        fun lastWide(bare: Boolean) = wide - if (bare) 4 else 32
        // A second line of "All routines" would cost a routine its place.
        fun lastSize(bare: Boolean) = if (rows.isNotEmpty() && !fits(label, 16, lastWide(bare), 40) && fits(label, 14, lastWide(bare), 40)) 14 else 16
        // Large words need the room of the sign and the arrow. A list without a single routine would say nothing.
        fun plan(bare: Boolean): RoutinePlan<Row>? {
            val lastHeight = rowHeight(label, lastWide(bare), room, allowTwo = true, lastSize(bare)) ?: return null
            return routineRows(rows, room, wide, bare, Row::label, lastHeight) { name, space, two -> rowHeight(name, space, room - lastHeight - 1, two) }
                .takeIf { rows.isEmpty() || it.rows.isNotEmpty() }
        }
        val bare = plan(true)
        fun RoutinePlan<Row>?.many() = this?.rows?.sumOf { it.size } ?: 0
        val signs = if (context.resources.configuration.fontScale < 1.6f) plan(false)?.takeIf { it.many() >= bare.many() } else null
        val plan = signs ?: bare ?: return open(true)
        val headRoom = room - plan.usedHeight - 8
        return layout(R.layout.widgets_routines).apply {
            fill(I.w_stack, panel())
            visible(I.w_heading, fits(title, 18, wide, headRoom))
            text(I.w_heading, title, t.ink, 18)
            removeAllViews(I.w_list)
            (plan.rows + listOf(listOf(Row(label)))).forEachIndexed { index, row ->
                if (index > 0) addView(I.w_list, layout(R.layout.widgets_divider))
                val end = index == plan.rows.size
                addView(I.w_list, layout(R.layout.widgets_row).apply {
                    visible(I.w_item1, row.size > 1)
                    row.forEachIndexed { side, entry ->
                        val item = if (side == 0) I.w_item0 else I.w_item1
                        val symbol = if (side == 0) I.w_sign0 else I.w_sign1
                        val arrow = if (side == 0) I.w_arrow0 else I.w_arrow1
                        visible(symbol, !end && signs != null)
                        sign(symbol, t.second)
                        visible(arrow, signs != null)
                        sign(arrow, t.second)
                        text(if (side == 0) I.w_name0 else I.w_name1, entry.label, if (end) t.green else t.ink, if (end) lastSize(signs == null) else 16)
                        if (end) target(item, label, if (last == S.widgets_create) Destination.Create else Destination.All)
                        else target(item, context.getString(S.widgets_review, entry.label), Destination.Review, entry.key)
                    }
                })
            }
        }
    }
}
