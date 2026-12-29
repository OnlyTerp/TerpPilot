package com.onlyterp.terppilot.kit

import androidx.annotation.DrawableRes
import androidx.compose.animation.core.*
import androidx.compose.foundation.*
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsFocusedAsState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.layout.IntrinsicMeasurable
import androidx.compose.ui.layout.IntrinsicMeasureScope
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.layout.LayoutModifier
import androidx.compose.ui.layout.Measurable
import androidx.compose.ui.layout.MeasureResult
import androidx.compose.ui.layout.MeasureScope
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.R.string as S

internal val cardShape = RoundedCornerShape(22.dp)
private val pill = RoundedCornerShape(percent = 50)
/** Round at the ends while it is one line high. Any higher, and the corners stay out of the words. */
private val chipShape = RoundedCornerShape(24.dp)
/** Every field to search in. */
internal val searchShape = RoundedCornerShape(28.dp)

/** The rows of one card whose switch has no room beside the words. One of them is enough: then all switches of the card stand below. */
internal val LocalBelow = staticCompositionLocalOf<MutableMap<Any, Boolean>?> { null }

/** From here on things that stood side by side stand under each other, and decoration goes. */
internal val large: Boolean @Composable @ReadOnlyComposable get() = LocalDensity.current.fontScale >= 1.8f
internal val roomy: Boolean @Composable @ReadOnlyComposable get() = LocalDensity.current.fontScale < 1.3f

/** It grows with the text beside it. */
@Composable internal fun Sign(@DrawableRes id: Int, tint: Color = tones.second, size: Dp = 24.dp, modifier: Modifier = Modifier, name: String? = null) =
    Icon(painterResource(id), name, modifier.size(size * if (large) 1.5f else if (roomy) 1f else 1.25f), tint)

private val compound = Regex("""(?<=[\p{L}\p{N}]{4}[-/])(?=[\p{L}\p{N}]{3})""")
/** Android never ends a line behind a hyphen by itself: it would break "TerpPilot-Kurz|befehl" instead. */
internal fun String.soft() = if ('-' in this || '/' in this) replace(compound, "\u200B") else this

/** The room that [text] needs so that no word breaks. Decoration beside it gives way before that. */
@Composable internal fun longest(text: String, style: TextStyle): Dp {
    val ruler = rememberTextMeasurer()
    return with(LocalDensity.current) { text.soft().split(' ', '\u200B').maxOf { ruler.measure(it, style, softWrap = false).size.width }.toDp() }
}

/** Two facts with a dot between them stand on one line, or each on its own. A fact that wraps beside another one reads as if both were one. */
@Composable internal fun BoxWithConstraintsScope.facts(text: String, style: TextStyle = Type.body): String = facts(text, style, constraints.maxWidth)
@Composable internal fun facts(text: String, style: TextStyle, wide: Int): String = parted(text, style, wide).replace(WITHIN, '\n')
@Composable private fun parted(text: String, style: TextStyle, wide: Int): String {
    if (!dotted.containsMatchIn(text)) return text
    val ruler = rememberTextMeasurer()
    val room = Constraints(maxWidth = wide.coerceAtLeast(1))
    return text.split('\n').joinToString("\n") { line ->
        if (dotted.containsMatchIn(line) && ruler.measure(line, style, constraints = room).lineCount > 1) dotted.replace(line, "\n") else line
    }
}
/** The same, each fact with a little air below it. */
@Composable internal fun FactLines(text: String, style: TextStyle = Type.body, color: Color = tones.second, marked: (String) -> AnnotatedString = { AnnotatedString(it) }) = BoxWithConstraints {
    val wide = constraints.maxWidth
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) { for (fact in parted(text, style, wide).lines()) Text(marked(fact.replace(WITHIN, '\n')), style = style, color = color) }
}
/** Text that may hold facts. Only those need the width beforehand: a card that asks for the height of its parts can't have a box that waits for its width. */
@Composable private fun Facts(text: String, style: TextStyle, color: Color) =
    if (dotted.containsMatchIn(text)) FactLines(text, style, color) else Text(text.replace(WITHIN, '\n'), style = style, color = color)
/** A new line in the middle of a fact. Only between two facts there is a gap. */
internal const val WITHIN = '\u2028'
private val dotted = Regex("[ \u00A0]· ")

/** A sign in front of text of several lines stands beside the first one. */
@Composable internal fun FirstLine(style: TextStyle, modifier: Modifier = Modifier, sign: @Composable () -> Unit) =
    Box(modifier.heightIn(min = with(LocalDensity.current) { style.lineHeight.toDp() }), Alignment.Center) { sign() }

/** What else there is to know, below an answer: smaller, paler and with a sign of its own, so that nobody reads it as a part of that. */
@Composable internal fun Hint(text: String, modifier: Modifier = Modifier) = Row(modifier, Arrangement.spacedBy(8.dp)) {
    if (!large) FirstLine(Type.body) { Sign(R.drawable.s_look_info, size = 20.dp) }
    Text(text, style = Type.body.own(text), color = tones.second)
}

/** The five bars, in a field of 108 as in the icon. [level] moves them while it listens. */
@Composable internal fun Bars(tint: Color, modifier: Modifier = Modifier, level: () -> Float = { 1f }) = Canvas(modifier) {
    val unit = size.minDimension / 60f
    listOf(8f, 26f, 46f, 26f, 8f).forEachIndexed { i, high ->
        val x = center.x + (i - 2) * 11 * unit
        val h = high * unit * level() / 2
        drawLine(tint, Offset(x, center.y - h), Offset(x, center.y + h), 6.5f * unit, StrokeCap.Round)
    }
}

@Composable internal fun Mark(size: Dp = 32.dp, shape: Shape = CircleShape) =
    Box(Modifier.size(size).background(Tones.deep, shape).border(1.dp, if (tones.dark) tones.hairline else Color.Transparent, shape), Alignment.Center) {
        Bars(Tones.lime, Modifier.size(size * .58f))
    }

/** The strip of living bars. It stands in three places only, and not where it would cost room or somebody wants stillness. */
@Composable internal fun LivingBars(modifier: Modifier = Modifier, apart: Dp = 11.dp, loud: () -> Float = { .5f }) {
    if (!roomy) return
    val quiet = still()
    val time = if (quiet) null else rememberInfiniteTransition(label = "bars").animateFloat(0f, 1f, infiniteRepeatable(tween(2400, easing = LinearEasing)), label = "bars")
    val tint = tones.green
    Canvas(modifier.fillMaxWidth().height(56.dp).clearAndSetSemantics { }) {
        val step = apart.toPx(); val n = (size.width / step / 2).toInt()
        for (i in -n..n) {
            val far = 1f - kotlin.math.abs(i) / (n + 1f)
            val wave = kotlin.math.sin(i * .9f + (time?.value ?: .2f) * 2 * Math.PI.toFloat()) * .5f + .5f
            val h = (4.dp.toPx() + (size.height * .5f - 4.dp.toPx()) * far * far * (.25f + .75f * wave * (.4f + .6f * loud().coerceIn(0f, 1f))))
            val x = center.x + i * step
            drawLine(tint.copy(alpha = .25f + .75f * far), Offset(x, center.y - h), Offset(x, center.y + h), step * 4 / 11, StrokeCap.Round)
        }
    }
}

@Composable internal fun Big(text: String, modifier: Modifier = Modifier) = Text(text, modifier.semantics { heading() }, style = Type.big, color = tones.ink)
@Composable internal fun Group(text: String, modifier: Modifier = Modifier) = Text(text, modifier.padding(top = 8.dp).semantics { heading() }, style = Type.group, color = tones.ink)
@Composable internal fun Body(text: String, modifier: Modifier = Modifier, color: Color = tones.second) = Text(text.soft(), modifier, style = Type.body, color = color)

/** [quiet]: a chosen one whose own sign says that already, so that it does not compete with the main button. */
@Composable internal fun Card(modifier: Modifier = Modifier, pad: Dp = 16.dp, chosen: Boolean = false, gap: Dp = 12.dp, quiet: Boolean = false, content: @Composable ColumnScope.() -> Unit) {
    val t = tones
    val fill = if (!chosen) t.panel else if (quiet && t.dark && !t.strong) lerp(t.panel, t.chosen, .55f) else t.chosen
    Column(modifier.fillMaxWidth().clip(cardShape).background(fill)
        .border(if (chosen && (!quiet || t.strong)) (if (t.strong) 3.dp else 2.dp) else 1.dp, if (chosen) t.green else t.hairline, cardShape).padding(pad),
        verticalArrangement = Arrangement.spacedBy(gap)) {
        // What fills the card to its edge has its corners when keys are used.
        if (pad == 0.dp) CompositionLocalProvider(LocalFrame provides cardShape) { content() } else content()
    }
}

/** Where the words of a row begin behind its sign. */
internal val signInset: Dp @Composable @ReadOnlyComposable get() = if (roomy) 56.dp else 62.dp

/** Row [i] of a card with [count] rows: round where the card is. */
@Composable internal fun rowShape(i: Int, count: Int): Shape = remember(i, count) {
    RoundedCornerShape(topStart = if (i == 0) 22.dp else 0.dp, topEnd = if (i == 0) 22.dp else 0.dp, bottomStart = if (i == count - 1) 22.dp else 0.dp, bottomEnd = if (i == count - 1) 22.dp else 0.dp)
}

/** Rows that belong together, with a line between them. What is null is not there. */
@Composable internal fun Rows(vararg rows: (@Composable () -> Unit)?, signs: Boolean = true) = Card(pad = 0.dp, gap = 0.dp) {
    val line = tones.hairline
    val below = remember { mutableStateMapOf<Any, Boolean>() }
    // Where the switches stand below the words, there are no signs.
    val inset = if (signs && !large && !below.containsValue(true)) signInset else 16.dp
    CompositionLocalProvider(LocalBelow provides below) {
        val count = rows.count { it != null }
        rows.filterNotNull().forEachIndexed { i, row ->
            if (i > 0) Box(Modifier.fillMaxWidth().padding(start = inset).height(1.dp).background(line))
            CompositionLocalProvider(LocalFrame provides rowShape(i, count)) { row() }
        }
    }
}

/** Signs and arrows of a short row stand in its middle. When its title or value wraps, they stand beside the first line of the title. */
@Composable internal fun besideFirst(title: TextStyle): Alignment.Vertical = with(LocalDensity.current) {
    val first = title.lineHeight.roundToPx()
    // In small text two lines are lower than the row itself.
    val both = maxOf(first + Type.body.lineHeight.roundToPx() + 2, 48.dp.roundToPx())
    Alignment.Vertical { size, space -> if (space > both) ((first - size) / 2).coerceAtLeast(0) else (space - size) / 2 }
}

/** The words of a row that opens something, and its arrow. In larger text the arrow stands beside the [title] alone, so that what is [below] gets the whole width.
 * There it goes if that saves a word of the title from being broken. [marked] is the title with its marks. */
@Composable internal fun RowScope.Opening(title: String, arrow: Boolean = true, style: TextStyle = Type.row, gap: Dp = 8.dp, marked: AnnotatedString? = null, below: @Composable ColumnScope.() -> Unit) {
    @Composable fun Title(modifier: Modifier = Modifier) = if (marked != null) Text(marked, modifier, style = style, color = tones.ink)
        else if (" · " in title || "\u00A0· " in title) BoxWithConstraints(modifier) { Text(facts(title.soft(), style), style = style, color = tones.ink) }
        else Text(title.soft(), modifier, style = style, color = tones.ink)
    @Composable fun Arrow(gap: Dp) = Sign(R.drawable.s_chevron, size = 20.dp, modifier = Modifier.padding(start = gap))
    if (roomy) {
        Column(Modifier.weight(1f)) { Title(); below() }
        if (arrow) Arrow(gap)
    } else Column(Modifier.weight(1f)) {
        if (arrow) BoxWithConstraints {
            val need = longest(title, style)
            val fits = need + 38.dp <= maxWidth || need > maxWidth
            Row(verticalAlignment = besideFirst(style)) {
                Title(Modifier.weight(1f))
                if (fits) Arrow(8.dp)
            }
        } else Title()
        below()
    }
}

/** One line of a list: sign, name, present value. The whole of it is one target. A sign with a [tint] tells a state, so it stays in large text.
 * [does] is what TalkBack says a tap does, such as "run it". [care]: something is missing. [broken]: it can't be read. */
@Composable internal fun Line(name: String, value: String? = null, @DrawableRes sign: Int? = null, care: Boolean = false, opens: Boolean = true,
    modifier: Modifier = Modifier, end: (@Composable () -> Unit)? = null, tint: Color? = null, does: String? = null, broken: Boolean = false, nameStyle: TextStyle = Type.row, valueGap: Dp = 0.dp, open: (() -> Unit)? = null) {
    val t = tones
    val alignment = besideFirst(nameStyle)
    @Composable fun Whole(arrow: Boolean) = Row(modifier.fillMaxWidth().then(if (open != null) Modifier.keyFrame().clickable(onClickLabel = does, role = Role.Button, onClick = open) else Modifier.semantics(mergeDescendants = true) {})
        .heightIn(min = if (value == null) 56.dp else 72.dp).padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = alignment) {
        if (sign != null && (!large || tint != null)) Sign(sign, tint ?: t.second, modifier = Modifier.padding(end = 16.dp))
        Opening(name, arrow, nameStyle) {
            @Composable fun Value(text: String, ink: Color) {
                if (valueGap == 0.dp) FactLines(text.soft(), color = ink)
                else Column(verticalArrangement = Arrangement.spacedBy(valueGap)) { for (line in text.lines()) BoxWithConstraints { Body(facts(line), color = ink) } }
            }
            if (value != null && (care || broken)) BoxWithConstraints {
                val ink = if (broken) t.failed else t.ask
                // The colour and the words say the same as the sign.
                val fits = (!large || value.length <= 12) && longest(value, Type.body) + 25.dp <= maxWidth
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    if (fits) FirstLine(Type.body) { Sign(if (broken) R.drawable.s_error else R.drawable.s_warn, ink, 18.dp) }
                    Value(value, ink)
                }
            } else value?.let { Value(it, t.second) }
        }
        if (end != null) { Spacer(Modifier.width(12.dp)); end() }
    }
    val arrow = end == null && open != null && opens
    Whole(arrow)
}

internal enum class Kind { MAIN, OTHER, ASK, PLAIN }

/** Centred text of several lines is as wide as all the room it got. Only as wide as its longest line, a sign stands beside the words. */
private class Snug : LayoutModifier {
    var lines: TextLayoutResult? = null
    override fun MeasureScope.measure(measurable: Measurable, constraints: Constraints): MeasureResult {
        val text = measurable.measure(constraints)
        val all = lines?.takeIf { it.lineCount > 1 && it.size.width == text.width } ?: return layout(text.width, text.height) { text.place(0, 0) }
        val left = (0 until all.lineCount).minOf { all.getLineLeft(it) }.toInt().coerceAtLeast(0)
        val right = (0 until all.lineCount).maxOf { kotlin.math.ceil(all.getLineRight(it)).toInt() }.coerceAtMost(text.width)
        return layout((right - left).coerceAtLeast(0), text.height) { text.place(-left, 0) }
    }
    override fun IntrinsicMeasureScope.minIntrinsicWidth(measurable: IntrinsicMeasurable, height: Int) = measurable.minIntrinsicWidth(height)
    override fun IntrinsicMeasureScope.maxIntrinsicWidth(measurable: IntrinsicMeasurable, height: Int) = measurable.maxIntrinsicWidth(height)
    override fun IntrinsicMeasureScope.minIntrinsicHeight(measurable: IntrinsicMeasurable, width: Int) = measurable.minIntrinsicHeight(width)
    override fun IntrinsicMeasureScope.maxIntrinsicHeight(measurable: IntrinsicMeasurable, width: Int) = measurable.maxIntrinsicHeight(width)
}

/** [high] is 56 for the button of a page, 48 inside a card. It grows with its words, it never cuts them.
 * [asleep]: it is there, but can't be pressed yet. A ring fills in the place of its sign until it wakes up; the number says how far that is.
 * [picture] stands where the sign would be, such as the icon of an app. */
@Composable internal fun Press(text: String, kind: Kind = Kind.OTHER, modifier: Modifier = Modifier.fillMaxWidth(), @DrawableRes sign: Int? = null,
    enabled: Boolean = true, busy: Boolean = false, high: Dp = if (kind == Kind.PLAIN) 48.dp else 56.dp, style: TextStyle = Type.button, side: Dp = 20.dp,
    asleep: (() -> Float)? = null, picture: (@Composable () -> Unit)? = null, align: TextAlign = TextAlign.Center, click: () -> Unit) {
    val t = tones
    val fill = when (kind) { Kind.MAIN -> t.action; Kind.OTHER -> t.neutral; Kind.ASK, Kind.PLAIN -> Color.Transparent }
    val ink = when (kind) { Kind.MAIN -> t.onAction; Kind.OTHER -> t.ink; Kind.ASK -> t.ask; Kind.PLAIN -> t.green }
    val edge = when (kind) { Kind.MAIN -> t.actionEdge; Kind.OTHER -> t.edge; Kind.ASK -> t.ask; Kind.PLAIN -> Color.Transparent }
    // Round at the ends while it is one line high. Any higher, and it stays a button and does not become an egg.
    val shape: Shape = RoundedCornerShape(if (large) 18.dp else 28.dp)
    val sleeps = asleep != null
    val working = words(S.bubble_working)
    Row(modifier.then(if (busy) Modifier.semantics { stateDescription = working } else Modifier).keyFrame(shape, if (kind == Kind.MAIN && enabled) t.onAction else t.ink).clip(shape)
        .background(if (enabled) fill else t.neutral).border(if (sleeps || kind == Kind.OTHER || kind == Kind.PLAIN) 1.dp else 2.dp, if (!enabled) t.hairline else if (sleeps) t.edge else edge, shape)
        .clickable(enabled = enabled && !busy && !sleeps, role = Role.Button, onClick = click)
        // The picture of a sign has air of its own. In large text the words fill the button, and then both ends have to look the same.
        .heightIn(min = high).padding(start = if (sign != null && large) (side - 4.dp).coerceAtLeast(4.dp) else side, end = side).padding(vertical = 10.dp),
        horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
        val shown = if (enabled && !sleeps) ink else t.second
        val grown = if (large) 28.dp else if (roomy) 20.dp else 24.dp
        if (sleeps) Filling(shown, Modifier.padding(end = 8.dp).size(grown), asleep)
        else if (sign != null) Icon(painterResource(sign), null, Modifier.padding(end = 8.dp).size(grown), shown)
        else if (picture != null) Box(Modifier.padding(end = 8.dp)) { picture() }
        val snug = remember { Snug() }
        Text(text, snug, style = style, color = shown, textAlign = align, onTextLayout = { snug.lines = it })
        if (busy) Turning(shown, Modifier.padding(start = 10.dp))
    }
}

@Composable private fun Filling(tint: Color, modifier: Modifier, far: () -> Float) = Canvas(modifier) {
    val line = androidx.compose.ui.graphics.drawscope.Stroke(2.5.dp.toPx(), cap = StrokeCap.Round)
    drawCircle(tint.copy(tint.alpha * .4f), size.minDimension / 2 - 2.dp.toPx(), style = line)
    drawArc(tint, -90f, 360 * far().coerceIn(0f, 1f), false, Offset(2.dp.toPx(), 2.dp.toPx()), androidx.compose.ui.geometry.Size(size.width - 4.dp.toPx(), size.height - 4.dp.toPx()), style = line)
}

@Composable internal fun Turning(tint: Color, modifier: Modifier = Modifier) {
    val turn = if (still()) 0f else rememberInfiniteTransition(label = "turn").animateFloat(0f, 360f, infiniteRepeatable(tween(900, easing = LinearEasing)), label = "turn").value
    Canvas(modifier.size(20.dp)) {
        drawCircle(tint.copy(.25f), size.minDimension / 2 - 2.dp.toPx(), style = androidx.compose.ui.graphics.drawscope.Stroke(2.5.dp.toPx()))
        drawArc(tint, turn, 90f, false, Offset(2.dp.toPx(), 2.dp.toPx()), androidx.compose.ui.geometry.Size(size.width - 4.dp.toPx(), size.height - 4.dp.toPx()),
            style = androidx.compose.ui.graphics.drawscope.Stroke(2.5.dp.toPx(), cap = StrokeCap.Round))
    }
}

@Composable internal fun RoundPress(@DrawableRes sign: Int, name: String, modifier: Modifier = Modifier, tint: Color = tones.ink, fill: Color = Color.Transparent, edge: Color = Color.Transparent, enabled: Boolean = true, click: () -> Unit) =
    Box(modifier.size(48.dp).clip(CircleShape).background(if (enabled) fill else tones.neutral).border(1.dp, edge, CircleShape).keyFrame(CircleShape).clickable(enabled = enabled, onClickLabel = null, role = Role.Button, onClick = click)
        .semantics { contentDescription = name }, Alignment.Center) { Sign(sign, if (enabled) tint else tones.second) }

/** Two buttons beside each other, under each other when there is no room or a word would break in two. The first is the more important one. [turned]: it is the lower one then. */
@Composable internal fun Pair(gap: Dp = 12.dp, turned: Boolean = false, first: @Composable (Modifier) -> Unit, second: @Composable (Modifier) -> Unit) {
    val large = large
    Layout({ for (one in listOf(first, second)) Box(propagateMinConstraints = true) { one(Modifier) } }, Modifier.fillMaxWidth()) { (one, two), room ->
        val wide = room.maxWidth
        val space = gap.roundToPx()
        val half = (wide - space) / 2
        if (large || wide < 280.dp.roundToPx() || maxOf(one.minIntrinsicWidth(Constraints.Infinity), two.minIntrinsicWidth(Constraints.Infinity)) > half) {
            val upper = (if (turned) two else one).measure(Constraints(wide, wide))
            val lower = (if (turned) one else two).measure(Constraints(wide, wide))
            layout(wide, upper.height + space + lower.height) { upper.placeRelative(0, 0); lower.placeRelative(0, upper.height + space) }
        } else {
            val same = Constraints(half, half, maxOf(one.minIntrinsicHeight(half), two.minIntrinsicHeight(half)))
            // Keys go from one to the next in the order in which they are placed.
            val start = two.measure(same)
            val end = one.measure(same)
            layout(wide, maxOf(start.height, end.height)) { start.placeRelative(0, 0); end.placeRelative(wide - half, 0) }
        }
    }
}

/** Something is missing ([failed] false) or broken (true). One sentence, one button that repairs it. */
@Composable internal fun Notice(title: String, text: String? = null, button: String? = null, failed: Boolean = false, more: (@Composable ColumnScope.() -> Unit)? = null,
    @DrawableRes sign: Int = if (failed) R.drawable.s_error else R.drawable.s_warn, titleModifier: Modifier = Modifier, click: () -> Unit = {}) {
    val t = tones
    val ink = if (failed) t.failed else t.ask
    val shape = RoundedCornerShape(18.dp)
    Column(Modifier.fillMaxWidth().clip(shape).background(if (failed) t.failedFill else t.askFill).border(if (t.strong) 2.dp else 1.dp, ink, shape).padding(start = 16.dp, end = 16.dp, top = 16.dp, bottom = if (more == null) 16.dp else 6.dp),
        verticalArrangement = Arrangement.spacedBy(if (more == null) 12.dp else 8.dp)) {
        Row(titleModifier.semantics(mergeDescendants = true) {}, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            if (!large) Sign(sign, ink)
            Column {
                Facts(title, Type.group, ink)
                text?.let { Facts(it, Type.body, t.ink) }
            }
        }
        button?.let { Press(it, high = 48.dp, click = click) }
        more?.invoke(this)
    }
}

@Composable private fun linesOf(text: String, wide: Dp): Int {
    val ruler = rememberTextMeasurer()
    return ruler.measure(text.soft(), Type.body, constraints = Constraints(maxWidth = with(LocalDensity.current) { wide.roundToPx() }.coerceAtLeast(1))).lineCount
}

/** The whole row is the switch. In large text, or where a word would break beside it or beside another one of the same card, it stands below the words. */
@Composable internal fun Toggle(name: String, on: Boolean, text: String? = null, @DrawableRes sign: Int? = null, enabled: Boolean = true, modifier: Modifier = Modifier, change: (Boolean) -> Unit) =
    BoxWithConstraints(modifier.fillMaxWidth().keyFrame().toggleable(on, enabled, Role.Switch, onValueChange = change)) {
        val t = tones
        val beside = maxWidth - 96.dp - if (sign == null) 0.dp else signInset - 16.dp
        val tight = large || longest(name, Type.row) > beside || !roomy && text != null && linesOf(text, beside) > 5
        val card = LocalBelow.current
        val me = remember { Any() }
        SideEffect { card?.put(me, tight) }
        DisposableEffect(card) { onDispose { card?.remove(me) } }
        val below = tight || card?.containsValue(true) == true
        @Composable fun Words(modifier: Modifier) = Column(modifier) {
            Text(name.soft(), style = Type.row, color = if (enabled) t.ink else t.second)
            text?.let { Body(it) }
        }
        if (below) Column(Modifier.fillMaxWidth().padding(16.dp), Arrangement.spacedBy(12.dp)) { Words(Modifier); SwitchShape(on, enabled) }
        else Row(Modifier.fillMaxWidth().heightIn(min = if (text == null) 56.dp else 72.dp).padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            if (sign != null) Sign(sign, modifier = Modifier.align(besideFirst(Type.row)).padding(end = 16.dp))
            Words(Modifier.weight(1f))
            Spacer(Modifier.width(12.dp))
            SwitchShape(on, enabled)
        }
    }

@Composable internal fun SwitchShape(on: Boolean, enabled: Boolean = true) {
    val t = tones
    val place by animateDpAsState(if (on) 22.dp else 2.dp, if (still()) snap() else tween(140), label = "switch")
    // Off is a choice, this one has none. Why, stands beside it.
    Box(Modifier.size(52.dp, 32.dp).alpha(if (enabled) 1f else .5f).clip(pill).background(if (on && enabled) t.green else t.panel).border(2.dp, if (on && enabled) t.green else t.edge, pill)) {
        Box(Modifier.padding(start = place, top = 2.dp).size(28.dp).padding(if (on) 0.dp else 3.dp).background(if (on && enabled) t.panel else t.edge, CircleShape), Alignment.Center) {
            if (on) Icon(painterResource(R.drawable.s_check), null, Modifier.size(16.dp), if (enabled) t.green else t.panel)
        }
    }
}

/** A few choices beside each other. In large text they are rows. [sides]: they are left and right, so they stand that way in every language. */
@Composable internal fun <T> Segments(choices: List<kotlin.Pair<T, String>>, now: T, enabled: Boolean = true, sides: Boolean = false, choose: (T) -> Unit) = BoxWithConstraints {
    val t = tones
    // The complete label and its tick have to fit on one line.
    val ruler = rememberTextMeasurer()
    val widest = with(LocalDensity.current) { choices.maxOf { (_, text) -> ruler.measure(text, Type.button, softWrap = false).size.width }.toDp() } + 42.dp
    if (large || maxWidth / choices.size < widest) Column(Modifier.selectableGroup()) { Rows(*choices.map { (value, text) -> @Composable { ChoiceLine(text, value == now, enabled = enabled) { choose(value) } } }.toTypedArray(), signs = false) }
    else CompositionLocalProvider(LocalLayoutDirection provides if (sides) LayoutDirection.Ltr else LocalLayoutDirection.current) { Row(Modifier.fillMaxWidth().height(IntrinsicSize.Min).selectableGroup().clip(RoundedCornerShape(24.dp)).background(t.panel).border(1.dp, t.edge, RoundedCornerShape(24.dp))) {
        choices.forEach { (value, text) ->
            val on = value == now
            Row(Modifier.weight(1f).fillMaxHeight().heightIn(min = 48.dp).then(if (on && enabled) Modifier.clip(RoundedCornerShape(24.dp)).background(t.chosen).border(2.dp, t.green, RoundedCornerShape(24.dp)) else Modifier)
                .keyFrame(pill).selectable(on, enabled, Role.RadioButton) { choose(value) }.padding(horizontal = 8.dp, vertical = 8.dp),
                horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
                if (on) Sign(R.drawable.s_check, if (enabled) t.green else t.second, 18.dp, Modifier.padding(end = 6.dp))
                Text(text, style = Type.button, color = if (enabled) t.ink else t.second, textAlign = TextAlign.Center)
            }
        }
    } }
}

@Composable internal fun Dot(on: Boolean, enabled: Boolean = true) {
    val t = tones
    val ink = if (!on) t.edge else if (enabled) t.green else t.second
    Box(Modifier.size(24.dp).border(2.dp, ink, CircleShape), Alignment.Center) { if (on) Box(Modifier.size(12.dp).background(ink, CircleShape)) }
}

/** [spoken] is what TalkBack says in place of the name. */
@Composable internal fun ChoiceLine(name: String, on: Boolean, text: String? = null, enabled: Boolean = true, modifier: Modifier = Modifier, spoken: AnnotatedString? = null, choose: () -> Unit) = Row(modifier.fillMaxWidth()
    .keyFrame().selectable(on, enabled, Role.RadioButton, onClick = choose).heightIn(min = if (text == null) 56.dp else 72.dp).padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
    Dot(on, enabled)
    Column(Modifier.padding(start = 16.dp)) {
        Text(name.soft(), if (spoken == null) Modifier else Modifier.clearAndSetSemantics { this.text = spoken }, style = Type.row, color = if (enabled) tones.ink else tones.second)
        text?.let { Body(it) }
    }
}

/** A choice that needs a few words, as a card of its own. */
@Composable internal fun ChoiceCard(name: String, text: String, on: Boolean, choose: () -> Unit) =
    Card(Modifier.keyFrame(cardShape).selectable(on, role = Role.RadioButton, onClick = choose), chosen = on, quiet = true) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Dot(on)
            Column(Modifier.padding(start = 16.dp).weight(1f)) { Text(name, style = Type.row, color = tones.ink); Body(text) }
        }
    }

/** Its name stands above it and stays there. What is wrong with it stands under it. With [multiline] it starts with [lines] and grows to [most], then it scrolls.
 * Words that the page puts into it have the cursor behind them. */
@Composable internal fun Entry(name: String, value: String, change: (String) -> Unit, modifier: Modifier = Modifier, wrong: String? = null, hint: String? = null, lines: Int = 1,
    secret: VisualTransformation = VisualTransformation.None, keys: KeyboardOptions = KeyboardOptions.Default, actions: KeyboardActions = KeyboardActions.Default,
    named: Boolean = true, @DrawableRes sign: Int? = null, shape: Shape = RoundedCornerShape(16.dp), multiline: Boolean = lines > 1, most: Int = if (multiline) 6 else 1,
    spoken: String = name, title: Boolean = false, clearable: Boolean = true) {
    val t = tones
    val source = remember { MutableInteractionSource() }
    val focused by source.collectIsFocusedAsState()
    var typed by remember { mutableStateOf(TextFieldValue(value, TextRange(value.length))) }
    val shown = if (typed.text == value) typed else TextFieldValue(value, TextRange(value.length))
    // A field that gets smaller, such as over the keyboard, only goes back to its cursor once the cursor has moved. So its lines move by one pixel.
    var high by remember { mutableIntStateOf(0) }
    var moved by remember { mutableStateOf(false) }
    // Left again, a long text shows its beginning.
    var left by remember { mutableStateOf(false) }
    val line = with(LocalDensity.current) { Type.body.lineHeight.let { if (moved) (it.toPx() + 1).toSp() else it } }
    val step = with(LocalDensity.current) { 4.dp.roundToPx() }
    Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        // In large text the field needs its whole width, or a short address breaks inside its last word.
        val above = named && large && clearable && value.isNotEmpty()
        @Composable fun Clear() = RoundPress(R.drawable.s_close, words(S.lists_app_detail, words(S.clear_field), name), tint = t.second) { change("") }
        if (named) Row(verticalAlignment = Alignment.CenterVertically) {
            Text(name, Modifier.weight(1f).clearAndSetSemantics { }, style = if (title) Type.body.own(name) else Type.body, color = t.ink)
            if (above) Clear()
        }
        BasicTextField(shown, { typed = it; if (it.text != value) change(it.text) }, Modifier.fillMaxWidth().tabOut().semantics { contentDescription = spoken; if (title) { heading(); traversalIndex = -1f }; wrong?.let { error(it) } }, textStyle = Type.body.own(value).copy(color = t.ink, lineHeight = line), singleLine = !multiline,
            maxLines = most, visualTransformation = secret, keyboardOptions = keys, keyboardActions = actions, interactionSource = source, cursorBrush = SolidColor(t.green)) { inner ->
            Row(Modifier.fillMaxWidth().clip(shape).background(t.panel).border(if (focused || wrong != null) 2.dp else 1.dp, if (wrong != null) t.failed else if (focused) t.green else t.edge, shape)
                .onFocusChanged { if (left && !it.hasFocus) typed = typed.copy(selection = TextRange.Zero); left = it.hasFocus }
                .heightIn(min = (32 + 24 * lines).dp).padding(start = 16.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                if (sign != null) Sign(sign, modifier = Modifier.padding(end = 12.dp))
                Box(Modifier.weight(1f).onSizeChanged {
                    // The keyboard comes in many small steps.
                    val less = it.height <= high - step
                    if (less && multiline) moved = !moved
                    if (less || it.height > high) high = it.height
                }.padding(vertical = 14.dp)) {
                    if (value.isEmpty()) Text(hint ?: if (named) "" else name, Modifier.clearAndSetSemantics { }, style = Type.body, color = t.second, maxLines = if (multiline) most else Int.MAX_VALUE, overflow = TextOverflow.Ellipsis)
                    inner()
                }
                if (clearable && value.isNotEmpty() && !above) Clear() else Spacer(Modifier.width(12.dp))
            }
        }
        wrong?.let {
            // The field says its error itself while somebody is in it.
            Row(Modifier.semantics(mergeDescendants = true) { if (!focused) liveRegion = LiveRegionMode.Polite }, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FirstLine(Type.body) { Sign(R.drawable.s_error, t.failed, 20.dp) }; Text(it, style = Type.body, color = t.failed)
            }
        }
    }
}

@Composable internal fun Chip(text: String, @DrawableRes sign: Int? = null, on: Boolean = false, does: String? = null, choice: Boolean = false, side: Dp = 16.dp, click: () -> Unit) {
    val t = tones
    Row(Modifier.clip(chipShape).background(if (on) t.chosen else t.panel).border(if (on) 2.dp else 1.dp, if (on) t.green else t.edge, chipShape)
        .keyFrame(chipShape).then(if (choice) Modifier.selectable(on, role = Role.RadioButton, onClick = click)
            else Modifier.clickable(onClickLabel = does, role = Role.Button, onClick = click).semantics { if (on) selected = true }).sizeIn(minWidth = 48.dp, minHeight = 48.dp)
        .padding(horizontal = side, vertical = 8.dp), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
        (if (on) R.drawable.s_check else sign)?.let { Sign(it, if (on) t.green else t.second, 20.dp, Modifier.padding(end = 8.dp)) }
        Text(text, style = Type.button, color = t.ink)
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable internal fun Chips(modifier: Modifier = Modifier, content: @Composable FlowRowScope.() -> Unit) = FlowRow(modifier, horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp), content = content)
