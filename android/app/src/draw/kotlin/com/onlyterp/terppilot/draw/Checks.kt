package com.onlyterp.terppilot.draw

import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.Point
import android.graphics.Rect
import android.graphics.RectF
import android.view.View
import android.widget.EditText
import android.widget.HorizontalScrollView
import android.widget.ScrollView
import android.widget.TextView
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.LayoutCoordinates
import androidx.compose.ui.layout.boundsInWindow
import androidx.compose.ui.layout.positionInWindow
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.Paragraph
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.text.TextStyle
import com.onlyterp.terppilot.bubble.CardWindow
import kotlin.math.max
import kotlin.math.min

/** The height of Android's bar at the top, and of the one at the bottom, in dp. */
internal const val BAR = 24

/** [kind]: cut, split, outside, hidden, edge, bars, overlap, small or contrast. */
internal data class Fault(val kind: String, val what: String, val more: String)

/** Finds what is wrong in a picture from the parts that made it. */
internal object Checks {
    private class Words(
        val text: String, val box: RectF, val seen: RectF, val scrolls: Boolean, val parents: Set<Any>,
        val cut: Boolean, val split: String?, val size: Float, val bold: Boolean, val off: Boolean, val field: Boolean = false, val on: Paper? = null,
        /** From the top of the first letters to the lowest of the last line. A line is higher than that. */
        val ink: RectF = box,
    )
    private class Control(
        val id: Any, val name: String, val box: RectF, val seen: RectF, val touch: RectF, val scrolls: Boolean, val parents: Set<Any>, val inCard: Boolean = false,
    )
    /** A painted card, or the whole window of one. [scrolls]: it moves with what is in it. */
    private class Paper(val box: RectF, val scrolls: Boolean)
    /** A part of a card at the bubble that scrolls. [before], [after]: there is more above it, or below. */
    private class Roll(val id: Any, val seen: RectF, val before: Boolean, val after: Boolean)

    private class Found(val look: Look) {
        val words = mutableListOf<Words>()
        val controls = mutableListOf<Control>()
        val rolls = mutableListOf<Roll>()
        /** The small signs in cards at the bubble. One of them says that there is more. */
        val signs = mutableListOf<RectF>()
        /** The painted buttons, and what they lie on. */
        val on = HashMap<Any, Paper>()
        val unit = look.dpi / 160f
    }

    /** How much more there is below what can be seen, in pixels. */
    fun scrolls(root: View): Float = root.all().filterIsInstance<ViewRootForTest>()
        .flatMap { it.semanticsOwner.getAllSemanticsNodes(false) }
        .mapNotNull { it.config.getOrNull(SemanticsProperties.VerticalScrollAxisRange)?.maxValue?.invoke() }
        .filter { it.isFinite() && it < 100_000 }.maxOrNull() ?: 0f

    fun of(windows: List<Pair<View, Point>>, picture: Bitmap, look: Look): List<Fault> {
        val found = Found(look)
        for ((root, at) in windows) {
            views(root, at, found, false, emptySet(), RectF(0f, 0f, picture.width.toFloat(), picture.height.toFloat()))
            val words = found.words.size
            val controls = found.controls.size
            val rolls = found.rolls.size
            val signs = found.signs.size
            for (view in root.all().filterIsInstance<ViewRootForTest>()) compose(view, found, generateSequence((view as View).parent) { it.parent }.filterIsInstance<CardWindow>().firstOrNull())
            // Compose counts from the corner of its window, and one box can stand for two things.
            val all = found.words.drop(words).flatMap { listOfNotNull(it.box, it.seen, it.on?.box, it.ink) } + found.controls.drop(controls).flatMap { listOfNotNull(it.box, it.seen, it.touch, found.on[it.id]?.box) } +
                found.rolls.drop(rolls).map { it.seen } + found.signs.drop(signs)
            for (box in java.util.Collections.newSetFromMap(java.util.IdentityHashMap<RectF, Boolean>()).apply { addAll(all) }) box.offset(at.x.toFloat(), at.y.toFloat())
            for (seen in found.words.drop(words).map { it.seen } + found.controls.drop(controls).map { it.seen }) if (!seen.intersect(0f, 0f, picture.width.toFloat(), picture.height.toFloat())) seen.setEmpty()
        }
        return faults(found, picture)
    }

    private fun faults(found: Found, picture: Bitmap): List<Fault> = buildList {
        val unit = found.unit
        fun Float.dp() = "%.0f".format(this / unit)
        fun less(seen: RectF, box: RectF) = seen.width() < box.width() - unit || seen.height() < box.height() - unit
        val top = BAR * unit
        val bottom = picture.height - BAR * unit

        for (it in found.words) {
            val name = it.text.short()
            if (it.cut) add(Fault("cut", name, "the text does not fit in its place"))
            else if (!it.scrolls && less(it.seen, it.box))
                add(if (it.seen.isEmpty) Fault("outside", name, "nobody can see or reach it") else Fault("cut", name, "only ${it.seen.width().dp()} x ${it.seen.height().dp()} of ${it.box.width().dp()} x ${it.box.height().dp()} dp can be seen"))
            it.split?.let { word -> add(Fault("split", name, "a line ends inside “$word”")) }
            if (!it.off && !it.seen.isEmpty && !less(it.seen, it.box)) {
                val ratio = contrast(picture, it.seen)
                val large = it.size >= 24 * unit || it.bold && it.size >= 18.66f * unit
                val need = if (large) 3f else 4.5f
                if (ratio < need) add(Fault("contrast", name, "%.1f, it needs %.1f".format(ratio, need)))
            }
        }
        for (it in found.controls) {
            val name = it.name.short()
            if (!it.scrolls && less(it.seen, it.box)) add(Fault("outside", name, "only ${it.seen.width().dp()} x ${it.seen.height().dp()} of ${it.box.width().dp()} x ${it.box.height().dp()} dp can be reached"))
            else if (!it.scrolls && (it.box.top < top - unit || it.box.bottom > bottom + unit)) add(Fault("bars", name, "it lies under Android's own bars"))
            if (!less(it.seen, it.box)) {
                val area = RectF(it.touch)
                for (other in found.controls) if (!related(it, other) && it.scrolls == other.scrolls && RectF.intersects(area, other.box)) area.without(it.box, other.box)
                if (area.width() < 47.5f * unit || area.height() < 47.5f * unit) add(Fault("small", name, "a finger has ${area.width().dp()} x ${area.height().dp()} dp"))
            }
        }
        // The line with an arrow stands right below what goes on.
        for (it in found.rolls) {
            if (it.before) add(Fault("hidden", found.words.firstOrNull { w -> it.id in w.parents && w.box.top < it.seen.top - unit }?.text.orEmpty().short(), "it is above what can be seen, and nothing says so"))
            if (it.after && found.signs.none { s -> kotlin.math.abs(s.centerX() - it.seen.centerX()) < 2 * unit && s.top - it.seen.bottom in -unit..12 * unit })
                add(Fault("hidden", found.words.lastOrNull { w -> it.id in w.parents && w.box.bottom > it.seen.bottom + unit }?.text.orEmpty().short(), "the card goes on below, without the line and arrow"))
        }
        for (it in found.controls) if (it.inCard && it.scrolls && !it.seen.isEmpty && less(it.seen, it.box)) add(Fault("hidden", it.name.short(), "only ${it.seen.width().dp()} x ${it.seen.height().dp()} of ${it.box.width().dp()} x ${it.box.height().dp()} dp of the button are in sight"))
        fun edge(name: String, box: RectF, seen: RectF, scrolls: Boolean, on: Paper) {
            val at = if (scrolls && !on.scrolls) seen else box
            // A row from edge to edge has its own room, and what stands in it is looked at by itself.
            if (at.isEmpty || at.left <= on.box.left + unit && at.right >= on.box.right - unit) return
            val near = minOf(at.left - on.box.left, on.box.right - at.right, at.top - on.box.top, on.box.bottom - at.bottom)
            if (near < 7.5f * unit) add(Fault("edge", name.short(), "${near.dp()} dp from the edge of its card"))
        }
        for (it in found.words) if (it.on != null) edge(it.text, it.ink, it.seen, it.scrolls, it.on)
        for (it in found.controls) found.on[it.id]?.let { on -> edge(it.name, it.box, it.seen, it.scrolls, on) }
        fun over(a: RectF, b: RectF, room: Float) = min(a.right, b.right) - max(a.left, b.left) > room * unit && min(a.bottom, b.bottom) - max(a.top, b.top) > room * unit
        // In two parts of a card that scroll by themselves only what is in sight can meet.
        fun roll(parents: Set<Any>) = found.rolls.firstOrNull { it.id in parents }?.id
        found.controls.pairs { a, b -> if (a.scrolls == b.scrolls && !related(a, b) && (if (roll(a.parents) == roll(b.parents)) over(a.box, b.box, 1f) else over(a.seen, b.seen, 1f))) add(Fault("overlap", a.name.short(), "with “${b.name.short()}”")) }
        found.words.pairs { a, b -> if (!a.field && !b.field && a.scrolls == b.scrolls && (if (roll(a.parents) == roll(b.parents)) over(a.box, b.box, 2f) else over(a.seen, b.seen, 2f))) add(Fault("overlap", a.text.short(), "with “${b.text.short()}”")) }
        for (a in found.words) for (b in found.controls) {
            if (!a.field && a.scrolls == b.scrolls && b.id !in a.parents && (if (roll(a.parents) == roll(b.parents)) over(a.box, b.box, 2f) else over(a.seen, b.seen, 2f)) && !a.box.contains(b.box) && !b.box.contains(a.box))
                add(Fault("overlap", a.text.short(), "with the control “${b.name.short()}”"))
        }
    }.distinct()

    private fun related(a: Control, b: Control) = a.id == b.id || a.id in b.parents || b.id in a.parents

    // Compose lets a finger miss a little. Where a neighbour is, that room is the neighbour's.
    private fun RectF.without(own: RectF, other: RectF) {
        if (other.left >= own.right - 1) right = min(right, max(own.right, other.left))
        else if (other.right <= own.left + 1) left = max(left, min(own.left, other.right))
        else if (other.top >= own.bottom - 1) bottom = min(bottom, max(own.bottom, other.top))
        else if (other.bottom <= own.top + 1) top = max(top, min(own.top, other.bottom))
    }

    private inline fun <T> List<T>.pairs(each: (T, T) -> Unit) { for (i in indices) for (j in i + 1 until size) each(this[i], this[j]) }
    private fun String.short() = replace('\n', ' ').let { if (it.length > 60) it.take(57) + "..." else it }

    /** Between the commonest colour and the one that stands out most from it, as WCAG counts it. */
    private fun contrast(picture: Bitmap, at: RectF): Float {
        val box = Rect(at.left.toInt(), at.top.toInt(), at.right.toInt(), at.bottom.toInt())
        if (!box.intersect(0, 0, picture.width, picture.height)) return 21f
        val pixels = IntArray(box.width() * box.height())
        picture.getPixels(pixels, 0, box.width(), box.left, box.top, box.width(), box.height())
        val counts = HashMap<Int, Int>()
        for (p in pixels) counts.merge(p, 1, Int::plus)
        val ground = counts.maxBy { it.value }.key
        fun ratio(a: Int): Float {
            val x = Color.luminance(a); val y = Color.luminance(ground)
            return (max(x, y) + .05f) / (min(x, y) + .05f)
        }
        // Edges of letters are blends. The inside of a stroke is the true colour, many times over.
        return counts.filter { it.value >= 4 }.maxOf { ratio(it.key) }
    }

    /** A word that goes on in the next line without a hyphen. Chinese and Japanese may do that. [hyphen]: Android has drawn one at the end of this line. */
    private fun split(text: CharSequence, lines: Int, end: (Int) -> Int, hyphen: (Int) -> Boolean = { false }): String? {
        for (i in 0 until lines - 1) {
            val e = end(i)
            if (e !in 1 until text.length || !text[e - 1].isLetterOrDigit() || !text[e].isLetterOrDigit() || hyphen(i)) continue
            if (Character.isIdeographic(text[e].code) || Character.UnicodeScript.of(text[e].code) in listOf(Character.UnicodeScript.HIRAGANA, Character.UnicodeScript.KATAKANA, Character.UnicodeScript.HANGUL)) continue
            val from = (0 until e).lastOrNull { !text[it].isLetterOrDigit() }?.plus(1) ?: 0
            val to = (e until text.length).firstOrNull { !text[it].isLetterOrDigit() } ?: text.length
            return text.substring(from, to)
        }
        return null
    }

    // ---- Android views: the bubble and its card ----

    private fun views(view: View, at: Point, found: Found, scrolls: Boolean, parents: Set<Any>, screen: RectF) {
        if (view.visibility != View.VISIBLE || view is ViewRootForTest) return
        val place = IntArray(2).also(view::getLocationInWindow)
        fun shift(r: RectF) = r.apply { offset(at.x.toFloat(), at.y.toFloat()) }
        val box = shift(RectF(place[0].toFloat(), place[1].toFloat(), place[0] + view.width.toFloat(), place[1] + view.height.toFloat()))
        val clip = Rect()
        val seen = if (view.getGlobalVisibleRect(clip)) shift(RectF(clip)) else RectF()
        if (!seen.intersect(screen)) seen.setEmpty()
        val control = view.isClickable && view.width > 0
        if (control) found.controls += Control(view, (view.contentDescription ?: (view as? TextView)?.text?.ifEmpty { view.hint })?.toString() ?: view.javaClass.simpleName,
            box, seen, box, scrolls, parents)
        // An empty field shows its hint, which has a layout of its own that nobody can ask for.
        if (view is EditText && view.text.isEmpty() && !view.hint.isNullOrBlank()) {
            val room = RectF(box.left + view.totalPaddingLeft, box.top, box.right - view.totalPaddingRight, box.bottom)
            val visible = RectF(room)
            if (!visible.intersect(seen)) visible.setEmpty()
            found.words += Words(view.hint.toString(), visible, visible, scrolls, parents + view,
                view.isSingleLine && view.paint.measureText(view.hint.toString()) > room.width() + 1, null, view.textSize, view.typeface?.isBold == true, !view.isEnabled, true)
        }
        val layout = (view as? TextView)?.layout
        if (layout != null && layout.text.isNotBlank()) {
            val left = box.left + view.totalPaddingLeft
            val y = box.top + view.totalPaddingTop
            val lines = 0 until layout.lineCount
            val ink = RectF(left + lines.minOf { layout.getLineLeft(it) }, y, left + lines.maxOf { layout.getLineRight(it) }, y + layout.height)
            val room = view.height - view.totalPaddingTop - view.totalPaddingBottom
            val field = view is EditText
            val visible = RectF(ink)
            if (!visible.intersect(seen)) visible.setEmpty()
            found.words += Words(layout.text.toString(), if (field) visible else ink, visible, scrolls, parents + view,
                lines.any { layout.getEllipsisCount(it) > 0 } || layout.height > room + found.unit,
                if (field) null else split(layout.text, layout.lineCount, layout::getLineEnd),
                view.textSize, view.typeface?.isBold == true, !view.isEnabled)
        }
        if (view is android.view.ViewGroup) {
            val moves = scrolls || (view is ScrollView && (view.canScrollVertically(1) || view.canScrollVertically(-1))) ||
                (view is HorizontalScrollView && (view.canScrollHorizontally(1) || view.canScrollHorizontally(-1)))
            for (i in 0 until view.childCount) views(view.getChildAt(i), at, found, moves, if (control) parents + view else parents, screen)
        }
    }

    // ---- Compose ----

    private val moving = listOf(SemanticsProperties.VerticalScrollAxisRange, SemanticsProperties.HorizontalScrollAxisRange)
    private fun SemanticsConfiguration.moves() = moving.any { key -> (getOrNull(key)?.maxValue?.invoke() ?: 0f) > 0f }
    private fun SemanticsNode.above() = generateSequence(parent) { it.parent }
    private fun LayoutCoordinates.box() = positionInWindow().let { RectF(it.x, it.y, it.x + size.width, it.y + size.height) }
    private fun LayoutCoordinates.seen() = boundsInWindow().let { RectF(it.left, it.top, it.right, it.bottom) }

    private fun compose(root: ViewRootForTest, found: Found, card: CardWindow?) {
        for (node in root.semanticsOwner.getAllSemanticsNodes(false)) {
            // Something may only have been measured, to see how high it would be.
            if (!node.layoutInfo.isPlaced) continue
            val config = node.config
            if (card != null) config.getOrNull(SemanticsProperties.VerticalScrollAxisRange)?.let {
                val at = it.value(); val most = it.maxValue()
                if (most > found.unit) found.rolls += Roll(node.id, node.boundsInWindow.let { b -> RectF(b.left, b.top, b.right, b.bottom) }, at > found.unit, most - at > found.unit)
            }
            val field = SemanticsActions.SetText in config
            if (SemanticsActions.OnClick !in config && !field) continue
            val place = node.positionInWindow
            val box = RectF(place.x, place.y, place.x + node.size.width, place.y + node.size.height)
            val seen = node.boundsInWindow.let { RectF(it.left, it.top, it.right, it.bottom) }
            val scrolls = node.above().any { it.config.moves() }
            val name = config.getOrNull(SemanticsProperties.ContentDescription)?.joinToString() ?: words(node) ?: "without a name"
            val off = SemanticsProperties.Disabled in config
            // This one counts from the corner of Compose's part, which need not be the corner of the window.
            val near = node.touchBoundsInRoot.let { RectF(it.left, it.top, it.right, it.bottom) }.apply { node.positionInRoot.let { offset(place.x - it.x, place.y - it.y) } }
            val parents = node.above().map { it.id as Any }.toSet()
            found.controls += Control(node.id, name, box, seen, near, scrolls, parents, card != null)
            val typed = config.getOrNull(SemanticsProperties.EditableText)?.text.orEmpty()
            if (field && typed.isNotBlank()) found.words += Words(typed, seen, seen, scrolls, parents + node.id, false, null, 16 * found.unit, false, off, true)
        }
        val whole = card?.let { val at = IntArray(2).also(it::getLocationInWindow); Paper(RectF(at[0].toFloat(), at[1].toFloat(), at[0] + it.width.toFloat(), at[1] + it.height.toFloat()), false) }
        layout(root.javaClass.getMethod("getRoot").invoke(root)!!, found, false, emptySet(), false, Ground(whole, card != null, (root as View).width.toFloat()))
    }

    private fun words(node: SemanticsNode): String? = node.config.getOrNull(SemanticsProperties.Text)?.joinToString(" ") { it.text }?.ifBlank { null }
        ?: node.children.firstNotNullOfOrNull(::words)

    /** What something is drawn on. [button]: it is in one, [own]: and that has a colour itself. [page]: how wide all of it is. [colour]: what was painted last. */
    private data class Ground(val on: Paper?, val inCard: Boolean, val page: Float, val button: Boolean = false, val own: Boolean = false, val colour: Any? = null)

    private fun Modifier.Node.paints(): Boolean = when (javaClass.simpleName) {
        "BackgroundNode" -> field("brush") != null || field("color") as Long ushr 56 != 0L
        else -> false
    }

    // Buttons hide their text from the semantics, so this looks at what is laid out. These names are Compose's own and may change.
    private fun layout(node: Any, found: Found, scrolls: Boolean, parents: Set<Any>, off: Boolean, above: Ground) {
        if (node.call("isPlaced") != true) return
        val config = node.call("getSemanticsConfiguration") as SemanticsConfiguration?
        val moves = scrolls || config?.moves() == true
        val disabled = off || config?.contains(SemanticsProperties.Disabled) == true
        val id = node.call("getSemanticsId") as Any
        val inside = parents + id
        val button = config != null && (SemanticsActions.OnClick in config || SemanticsActions.SetText in config)
        var ground = above.copy(button = above.button || button)
        val nodes = generateSequence(node.call("getNodes\$ui")!!.call("getHead\$ui") as Modifier.Node?) { it.call("getChild\$ui") as Modifier.Node? }.toList()
        for (part in nodes) {
            val kind = part.javaClass.simpleName
            if (part.paints()) {
                val box = (part.call("getCoordinator\$ui") as LayoutCoordinates).box()
                if (ground.button) {
                    // One of several choices fills its place in the row of them.
                    if (button && !ground.own && ground.on != null && SemanticsProperties.Selected !in config) found.on[id] = ground.on
                    ground = ground.copy(own = true)
                } else {
                    // Without a border, and in the colour of what it lies on, nobody sees a card there: it is a column of the page.
                    val colour = part.field("brush") ?: part.field("color")
                    val shows = colour != ground.colour || nodes.any { it.javaClass.simpleName == "BorderModifierNode" }
                    if (shows && box.width() >= 100 * found.unit && box.height() >= 56 * found.unit && box.width() < ground.page - found.unit) ground = ground.copy(on = Paper(box, scrolls))
                    ground = ground.copy(colour = colour)
                }
            }
            if (kind == "PainterNode" && ground.inCard) (part.call("getCoordinator\$ui") as LayoutCoordinates).box().let { if (kotlin.math.abs(it.width() - 16 * found.unit) <= found.unit) found.signs += it }
            if (kind == "TextStringSimpleNode" || kind == "TextAnnotatedStringNode") text(part, found, moves, inside, disabled, ground.on.takeIf { !ground.own })
        }
        for (child in node.call("getChildren\$ui") as List<*>) layout(child!!, found, moves, inside, disabled, ground)
    }

    private fun text(part: Modifier.Node, found: Found, scrolls: Boolean, parents: Set<Any>, off: Boolean, on: Paper?) {
        val text = part.field("text").toString()
        val cache = part.field("_layoutCache") ?: return
        if (text.isBlank()) return
        val place = part.call("getCoordinator\$ui") as LayoutCoordinates
        val style = cache.field("style") as TextStyle
        val result = if (part.javaClass.simpleName == "TextAnnotatedStringNode") cache.field("layoutCache") as TextLayoutResult? else null
        val lines: Paragraph? = if (result == null) cache.field("paragraph") as Paragraph? else null
        val count = result?.lineCount ?: lines?.lineCount ?: return
        fun end(i: Int) = result?.getLineEnd(i) ?: lines!!.getLineEnd(i)
        // Only Android itself knows whether it has drawn a hyphen there.
        fun hyphen(i: Int): Boolean {
            val info = result?.multiParagraph?.field("paragraphInfoList")?.let { all -> (all as List<*>).first { i < it!!.field("endLineIndex") as Int }!! }
            val android = ((info?.field("paragraph") ?: lines!!).field("layout")!!.field("layout")) as android.text.Layout
            return android.javaClass.getMethod("getEndHyphenEdit", Int::class.java).invoke(android, i - (info?.field("startLineIndex") as Int? ?: 0)) != 0
        }
        val whole = place.box()
        val box = RectF(whole.left + (0 until count).minOf { result?.getLineLeft(it) ?: lines!!.getLineLeft(it) }, whole.top,
            whole.left + (0 until count).maxOf { result?.getLineRight(it) ?: lines!!.getLineRight(it) }, whole.bottom)
        val seen = RectF(box)
        if (!seen.intersect(place.seen())) seen.setEmpty()
        fun line(i: Int) = whole.top + (result?.getLineBaseline(i) ?: lines!!.getLineBaseline(i))
        val cut = result?.hasVisualOverflow ?: (cache.field("didOverflow") as Boolean || lines!!.didExceedMaxLines)
        val density = cache.field("density") as androidx.compose.ui.unit.Density?
        val size = if (style.fontSize.type == androidx.compose.ui.unit.TextUnitType.Sp && density != null) with(density) { style.fontSize.toPx() } else 14 * found.unit
        found.words += Words(text, box, seen, scrolls, parents, cut, split(text, count, ::end, ::hyphen), size, (style.fontWeight?.weight ?: 400) >= 700, off, on = on, ink = RectF(box.left, line(0) - .75f * size, box.right, line(count - 1) + .25f * size))
    }

    private val methods = HashMap<Pair<Class<*>, String>, java.lang.reflect.Method>()
    private fun Any.call(name: String): Any? = methods.getOrPut(javaClass to name) {
        javaClass.methods.first { it.name == name && it.parameterCount == 0 }.apply { isAccessible = true }
    }.invoke(this)
    private fun Any.field(name: String): Any? = generateSequence<Class<*>>(javaClass) { it.superclass }
        .firstNotNullOf { type -> type.declaredFields.firstOrNull { it.name == name } }.apply { isAccessible = true }.get(this)
}
