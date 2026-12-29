package com.onlyterp.terppilot.bubble

import android.os.SystemClock
import android.view.accessibility.AccessibilityManager
import android.view.accessibility.AccessibilityNodeInfo
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.AbsoluteAlignment
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.layout.SubcomposeLayout
import androidx.compose.ui.layout.boundsInWindow
import androidx.compose.ui.layout.layout
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.core.graphics.drawable.toBitmap
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.bubble.Board.Speech
import com.onlyterp.terppilot.kit.*
import terp.core.Box as Place

/** The exact words. */
private fun exact(text: String) = Type.said.written(text)

/** How much a card takes for itself. [tight] is for large letters on a small phone: before a question can't be shown at all, it gives up everything that is not needed to answer it. */
private class Way(val spoken: Boolean, val tight: Boolean, val low: Boolean, val minute: Boolean) {
    val edge: Dp = if (tight && low) 4.dp else if (tight) 8.dp else 16.dp
    /** Buttons beside the paper reach up and down as far as it does, but keep 8 dp from the edge of the card. */
    val aside: Dp = if (tight && low) 4.dp else 0.dp
    /** On its side the phone has width enough, only no height. */
    val flank: Dp = if (tight) 8.dp else 16.dp
    /** The row of the title has a button in it, so it brings room of its own. */
    val top: Dp = if (low && tight) 4.dp else 8.dp
    val ends: Dp get() = top + edge
    val gap: Dp = if (tight && low) 4.dp else if (tight) 8.dp else 12.dp
    val share = if (low && tight) 65 else 60
    val inset: Dp = if (tight) 8.dp else 16.dp
    val paper: Dp = if (tight && low) 4.dp else if (tight) 6.dp else 12.dp
    val side: Dp = if (tight) 8.dp else 20.dp
    val button = if (tight) Type.button else Type.group
    override fun toString() = "$spoken$tight"
}

private enum class Head { ONE, FIRST, SHORT, LATER, LAST }
private enum class Foot { ONE, TURN, LAST }

/** The question. [settled]: this is how it stands now, so yes may start to wake up. [yesAt] is where yes is in the window. */
@Composable internal fun QuestionCard(board: Board, q: Asking, settled: () -> Unit, yesAt: (Place) -> Unit) {
    val context = LocalContext.current
    val config = LocalConfiguration.current
    val told = remember(q, config) { told(context, q.question, q.asked, q.again) }
    val ruler = rememberTextMeasurer(64)
    val room = board.room
    val name = words(S.bubble_question)
    val across = room.across
    var minute by remember(q, q.expires) { mutableStateOf(q.timeToWarning() <= 0) }
    val view = LocalView.current
    DisposableEffect(q, q.expires, view) {
        val warn = Runnable { minute = true }
        view.postDelayed(warn, q.timeToWarning().coerceAtLeast(0))
        onDispose { view.removeCallbacks(warn) }
    }
    // Room is what the bubble measured. The rest of the screen may be there already or not.
    SubcomposeLayout(Modifier.fillMaxWidth().semantics { paneTitle = name; isTraversalGroup = true }) { outer ->
        val low = across
        val voice = board.speech != Speech.NONE
        fun way(spoken: Boolean, tight: Boolean) = Way(spoken, tight, low, minute).takeIf { voice || !spoken }
        val ways = if (low) listOfNotNull(way(true, false), way(true, true), way(false, false), way(false, true)) else listOfNotNull(way(true, false), way(false, false), way(true, true), way(false, true))
        var way = ways.last()
        var plan = Plan(null, inside = true)
        // There is a voice, but neither the bubble nor a row for it. Only if nothing else is possible: then the ring at the corner has to do.
        var silent = false
        var nav = 0.dp
        // All of it at once is better than pages, even if that takes the last bit of room.
        if (q.reviewable && room.high > 0) for (next in ways) {
            val wide = (if (next.tight) room.most else room.wide) - 2 * next.flank.roundToPx()
            val high = room.high + (if (next.tight) 2 * TIGHT.roundToPx() else 0) - next.ends.roundToPx()
            val gap = next.gap.roundToPx()
            val end = if (low) (wide - 16.dp.roundToPx()) * (100 - next.share) / 100 else wide
            val start = if (low) (wide - 16.dp.roundToPx()) * next.share / 100 else wide
            // Only to see how high it is. Nobody finds these parts, neither with a finger nor with a screen reader.
            fun high(id: String, of: Int, part: @Composable () -> Unit) = subcompose("$next $id") { Box(Modifier.clearAndSetSemantics { }) { part() } }.maxOf { it.measure(Constraints(maxWidth = of)).height }
            // The longest possible counter has two digits on each side.
            fun head(head: Head, disc: Boolean, only: Boolean = head == Head.ONE) = high("$head$disc$only", start) {
                Heading(board, q, told, next, head, disc, if (only) 1 to 1 else 88 to 88, measuring = true)
            } + gap
            val turn = if (next.tight) 56.dp else maxOf(high("next", end) { Turn(S.bubble_next, next) { } }, high("previous", end) { Turn(S.bubble_previous, next) { } }).toDp()
            fun foot(foot: Foot) = high("$foot", end) { Buttons(board, q, next, foot, 1, turn, low, true, yesAt = null) }
            val pad = 2 * next.paper.roundToPx()
            fun paper(text: String) = ruler.lines(text, start - 2 * next.inset.roundToPx(), this) + pad
            val feet = Foot.entries.associateWith { foot(it) }
            val beside = room.high - next.ends.roundToPx()
            val under = { foot: Foot -> if (low) 0 else feet.getValue(foot) + gap }
            val alone = head(Head.ONE, room.narrow)
            val found = Plan.of(told.text, Plan.Sizes(if (low || room.narrow) beside else beside - BESIDE.roundToPx(), high, alone, if (low || room.narrow) alone else head(Head.ONE, true), head(Head.FIRST, !low), head(Head.SHORT, !low), head(Head.LATER, !low),
                high("paper", start) { Paper(told, next) }, under(Foot.ONE), under(Foot.TURN), under(Foot.LAST), paper("A\nA"), paper("A\nA") - paper("A"), head(Head.SHORT, !low, true), head(Head.LAST, !low))) { text, most -> paper(text) <= most }
            val fits = !low || (if (found.pages?.size == 1) feet.getValue(Foot.ONE) else maxOf(feet.getValue(Foot.TURN), feet.getValue(Foot.LAST))) + 2 * next.aside.roundToPx() <= high
            if (found.pages == null || !fits) continue
            val none = voice && !next.spoken && if (low) next.tight else room.narrow || found.inside
            if (plan.pages != null && if (none != silent) none else found.pages.size >= plan.pages.size || way.spoken && found.pages.size > 1) continue
            silent = none; way = next; nav = turn; plan = if (low) found.copy(inside = next.tight) else if (room.narrow) found.copy(inside = true) else found
            if (found.pages.size == 1 && !none) break
        }
        val whole = outer.maxWidth
        val high = room.high + if (way.tight && plan.pages != null) 2 * TIGHT.roundToPx() else 0
        val ready = whole == if (way.tight && plan.pages != null) room.most else room.wide
        val card = subcompose("card") { Arranged(board, q, told, way, plan, nav, low, ready, settled, yesAt) }
            .map { it.measure(Constraints(whole, whole, if ((plan.pages?.size ?: 0) > 1 || low && way.tight && plan.pages != null) high else 0, high.coerceAtLeast(1))) }
        layout(whole, card.maxOfOrNull { it.height } ?: 0) { card.forEach { it.place(0, 0) } }
    }
}

/** What the bubble takes above a card, and what the card gains at the edge of the screen if it is [Way.tight]. */
internal val BESIDE = 64.dp
internal val TIGHT = 8.dp

private fun TextMeasurer.lines(text: String, wide: Int, density: androidx.compose.ui.unit.Density) =
    measure(text.trimEnd(), exact(text), constraints = Constraints(maxWidth = wide.coerceAtLeast(1)), density = density).size.height

@Composable private fun Arranged(board: Board, q: Asking, told: Told, way: Way, plan: Plan, nav: Dp, low: Boolean, ready: Boolean, settled: () -> Unit, yesAt: (Place) -> Unit) {
    val pages = plan.pages
    LaunchedEffect(q, plan, way.tight, ready) {
        board.measured(board.room.narrow || plan.inside && pages != null, way.tight && pages != null)
        q.cut(pages?.size.takeIf { ready })
    }
    val gate = q.gate
    val asleep = gate.wakes == Long.MAX_VALUE
    LaunchedEffect(q, asleep, gate.pages, gate.page) { if (asleep) { withFrameNanos { }; settled() } }
    if (pages == null) return Without(board, q, way.minute)
    // For one frame the gate may still have the pages of the old cut.
    val page = if (gate.pages == pages.size) gate.page else 0
    val many = pages.size > 1
    val middle = page > 0 && page < pages.lastIndex
    val count = if (many) words(S.bubble_page, page + 1, pages.size) else ""
    val changed = if (q.again && page == 0) words(S.bubble_changed) else ""
    val description = listOf(count, if (middle) "" else told.short, changed, pages[page]).filter { it.isNotBlank() }.joinToString("\n")
    if (!gate.covered) Reading(description, page, if (many) told.short else "")
    val head = when {
        !many -> if (plan.full) Head.ONE else Head.SHORT
        middle -> Head.LATER
        page > 0 -> Head.LAST
        plan.full -> Head.FIRST
        else -> Head.SHORT
    }
    val foot = if (!many) Foot.ONE else if (page < pages.lastIndex) Foot.TURN else Foot.LAST
    val top: @Composable () -> Unit = { Heading(board, q, told, way, head, plan.inside, page + 1 to pages.size) }
    val paper: @Composable (Modifier) -> Unit = { if (many) Page(pages[page], way, it) else Paper(told, way) }
    val round = PaddingValues(way.flank, way.top, way.flank, way.edge)
    if (low) Row(Modifier.padding(round).then(if (many || way.tight) Modifier else Modifier.height(IntrinsicSize.Min)), horizontalArrangement = Arrangement.spacedBy(16.dp)) {
        Column(Modifier.weight(way.share.toFloat()), verticalArrangement = Arrangement.spacedBy(way.gap)) { top(); paper(Modifier.weight(1f, many)) }
        Buttons(board, q, way, foot, page, nav, true, plan.inside, Modifier.weight(100f - way.share).fillMaxHeight().padding(vertical = way.aside), told.short, yesAt)
    } else Column(Modifier.padding(round), verticalArrangement = Arrangement.spacedBy(way.gap)) {
        top()
        paper(Modifier.weight(1f, many))
        Buttons(board, q, way, foot, page, nav, false, plan.inside, short = told.short, yesAt = yesAt)
    }
}

/** Keep the input focus in the app. The page is one stop, with the destination available separately. */
@Composable private fun Reading(description: String, page: Int, who: String = "") {
    val window = LocalView.current.rootView as? CardWindow ?: return
    val label = words(S.bubble_who_where)
    DisposableEffect(window, description, who) {
        window.contentDescription = description
        val action = if (who.isEmpty()) null else androidx.core.view.ViewCompat.addAccessibilityAction(window, label) { _, _ ->
            @Suppress("DEPRECATION")
            if (window.isShown && window.contentDescription == description) { window.announceForAccessibility(who); true } else false
        }
        onDispose {
            window.contentDescription = null
            if (action != null) androidx.core.view.ViewCompat.removeAccessibilityAction(window, action)
        }
    }
    var entering by remember(window) { mutableStateOf(true) }
    LaunchedEffect(window, description, page) {
        val first = entering && page == 0
        entering = false
        if (window.context.getSystemService(AccessibilityManager::class.java).isTouchExplorationEnabled) {
            if (first) kotlinx.coroutines.delay(800) else withFrameNanos { }
            if (window.isShown && (!first || !window.readerInside())) window.performAccessibilityAction(AccessibilityNodeInfo.ACTION_ACCESSIBILITY_FOCUS, null)
        }
    }
}

@Composable private fun Minute(modifier: Modifier = Modifier) = Text(words(S.bubble_minute), modifier.semantics { liveRegion = LiveRegionMode.Assertive }, style = Type.small, color = tones.ask)

/** In one line or not at all: the pages are cut without it. */
@Composable private fun YesAt(page: Int, modifier: Modifier = Modifier) = Text(words(S.bubble_yes_page, page), modifier.layout { text, room ->
    val fits = text.maxIntrinsicWidth(Constraints.Infinity) <= room.maxWidth
    val shown = text.measure(room.copy(minWidth = 0, minHeight = 0))
    layout(if (fits) shown.width else 0, if (fits) shown.height else 0) { if (fits) shown.place(0, 0) }
}, style = Type.small, color = tones.second)

/** As on the bubble itself: lime while it hears. */
@Composable private fun ring(board: Board) = if (board.hears) Tones.lime else tones.ask

/** The bubble at the corner of a card that leaves it no place outside. It does what a press on the bubble does, and is only a picture while that does nothing.
 * [named]: there is no row for the same with words, so a screen reader finds it here. */
@Composable private fun Corner(board: Board, named: Boolean, modifier: Modifier = Modifier) {
    val state = board.speech
    val name = words(if (state == Speech.HEARS) S.bubble_finish else if (state == Speech.READ) S.bubble_read else S.bubble_answer)
    val hears = words(S.bubble_listening)
    if (!state.on) Disc(ring(board), modifier)
    else Box(if (named) modifier else modifier.clearAndSetSemantics { }) {
        Disc(ring(board), press = Modifier.clickable(role = Role.Button) { board.speak() }.semantics { contentDescription = name; traversalIndex = 3.5f; if (state == Speech.HEARS) stateDescription = hears })
    }
}

@Composable private fun Heading(board: Board, q: Asking, told: Told, way: Way, head: Head, disc: Boolean, page: Pair<Int, Int>, measuring: Boolean = false) = Column {
    val t = tones
    val ring = ring(board)
    val only = page.second == 1
    val compact = large || way.tight
    // If there is a row for the voice, the ring stands in that.
    val corner = disc && !way.low && if (board.speech != Speech.NONE) !way.spoken else !compact || board.room.narrow
    val right = board.room.right
    val name = words(S.bubble_show_app)
    val countBesideButtons = way.low && compact
    val counter = words(if (compact) S.bubble_count else S.bubble_page, page.first, page.second)
    val style = if (way.tight) Type.button else Type.group
    val number = if (compact) Type.small else Type.body
    val ruler = rememberTextMeasurer()
    val showCount = !only && !countBesideButtons
    val middle = head == Head.LATER && countBesideButtons
    val all = with(LocalDensity.current) {
        val width = (if (way.tight) board.room.most else board.room.wide) - (way.flank * 2).roundToPx()
        if (way.low) (width - 16.dp.roundToPx()) * way.share / 100 else width
    }
    val about = facts(told.line, style, all)
    val label = if (showCount) counter else if (middle) facts(told.line, number, all) else told.title
    val labelStyle = if (showCount || middle) number else style
    val maxWidth = with(LocalDensity.current) {
        val width = (if (way.tight) board.room.most else board.room.wide).toDp() - way.flank * 2
        if (way.low) (width - 16.dp) * way.share / 100 else if (corner) width - BESIDE else width
    }
    val (line, full) = with(LocalDensity.current) {
        ruler.measure(label, labelStyle, softWrap = false).size.width.toDp() to
            (ruler.measure(name, Type.button, softWrap = false).size.width.toDp() + 8.dp)
    }
    // Keep the same page breaks when the warning comes. It shares the counter's column.
    val timer = showCount && (measuring || way.minute)
    val span = if (timer) with(LocalDensity.current) { maxOf(line, ruler.measure(words(S.bubble_minute), Type.small, softWrap = false).size.width.toDp()) } else line
    val beside = span + 8.dp + full <= maxWidth
    // Where the sentence about the last page has no room, the counter says where yes is.
    val turns = showCount && way.tight && page.first < page.second
    val exit = if (full <= maxWidth - (if (showCount) span + 8.dp else 0.dp)) name else words(S.bubble_stop_show)
    val title: @Composable (Modifier) -> Unit = {
        Text(label, it.clearAndSetSemantics {}, style = labelStyle, color = if (showCount) t.second else t.ink)
    }
    // Its letters keep the same distance from the edge as everything else.
    if (way.minute && only && !countBesideButtons) Minute(Modifier.padding(top = if (way.tight) 0.dp else 5.dp))
    val first = right == (androidx.compose.ui.platform.LocalLayoutDirection.current == androidx.compose.ui.unit.LayoutDirection.Rtl)
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        if (corner && first) Corner(board, !way.spoken, Modifier.padding(end = 8.dp))
        Row(Modifier.weight(1f), Arrangement.spacedBy(8.dp, Alignment.End), Alignment.CenterVertically) {
            if (timer) Column(if (beside) Modifier.weight(1f) else Modifier.widthIn(max = maxWidth / 2)) { title(Modifier); Minute() }
            else if (beside && turns) Column(Modifier.weight(1f)) { title(Modifier); YesAt(page.second) }
            else if (beside || showCount) title(if (beside) Modifier.weight(1f) else Modifier)
            Text(exit, Modifier.then(if (showCount && !beside) Modifier.weight(1f) else Modifier)
                .keyFrame(paper).clip(paper).clickable(role = Role.Button) { q.leave() }
                .clearAndSetSemantics { contentDescription = name; traversalIndex = 1.5f }
                .sizeIn(minWidth = 48.dp, minHeight = 48.dp).padding(horizontal = 4.dp).wrapContentHeight(),
                style = Type.button.undivided.copy(lineBreak = androidx.compose.ui.text.style.LineBreak.Heading), textAlign = androidx.compose.ui.text.style.TextAlign.End, color = t.green)
        }
        if (corner && !first) Corner(board, !way.spoken, Modifier.padding(start = 8.dp))
    }
    Column(Modifier.clearAndSetSemantics {}) {
        if (showCount) Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            // One ring is enough: on the last page it stands in the row for the voice.
            if (!corner && !large && (measuring || !(disc && way.spoken && head == Head.LAST))) Bars(ring, Modifier.size(24.dp))
            Text(told.title, style = style, color = t.ink)
        } else if (!beside) title(Modifier)
        if (head == Head.ONE || head == Head.FIRST && !countBesideButtons) Who(told)
        else if (!middle && told.line.isNotBlank()) Text(about, style = style, color = t.ink)
    }
    // The page itself says it aloud, see [Reading].
    if (q.again && head != Head.LATER && head != Head.LAST) Box(Modifier.padding(top = way.gap).clearAndSetSemantics {}) {
        if (way.tight) Text(words(S.bubble_changed), style = Type.button, color = t.ask) else Notice(words(S.bubble_changed))
    }
    if (board.room.across && q.gate.covered) Covered(q, way, Modifier.padding(top = way.gap))
}

@Composable private fun coveredReason(q: Asking) = words(when (q.obstruction) {
    Obstruction.WINDOW -> S.bubble_window
    Obstruction.KEYBOARD -> S.bubble_keyboard
    Obstruction.UNKNOWN -> S.bubble_unclear
    else -> S.bubble_covered
})

@Composable private fun Covered(q: Asking, way: Way, modifier: Modifier) = Column(modifier.semantics { liveRegion = LiveRegionMode.Assertive }) {
    if (way.tight) {
        Text(coveredReason(q), Modifier.padding(bottom = 8.dp), style = Type.button, color = tones.ask)
        Press(words(S.brain_check_again), high = 48.dp, click = q::checkAgain)
    } else Notice(coveredReason(q), button = words(S.brain_check_again), click = q::checkAgain)
}

@Composable private fun Who(told: Told) {
    val t = tones
    if (told.big.isNotBlank()) Row(verticalAlignment = Alignment.CenterVertically) {
        if (told.shop && !large) AppIcon(told.pack, 28.dp, Modifier.padding(end = 10.dp))
        Text(told.big, style = Type.page.undivided, color = t.ink)
    }
    if (told.numbers.isNotBlank()) Text(told.numbers, style = Type.body.undivided, color = t.second)
    if (!told.shop && told.app.isNotBlank() || told.where.isNotBlank()) Row(Modifier.padding(top = 4.dp).semantics(mergeDescendants = true) {}, horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalAlignment = if (told.where.isBlank()) Alignment.CenterVertically else Alignment.Top) {
        if (!told.shop && !large) AppIcon(told.pack, 24.dp)
        Column {
            if (!told.shop) Text(told.app, style = Type.body.undivided, color = t.ink)
            if (told.where.isNotBlank()) Text(told.where, style = Type.body.undivided, color = t.second)
        }
    }
}

private val paper = RoundedCornerShape(16.dp)
private val paperFill = Color(0xFF252B22)

@Composable private fun Page(text: String, way: Way, modifier: Modifier) =
    Text(text.trimEnd(), modifier.fillMaxWidth().clearAndSetSemantics {}.clip(paper).background(paperFill).padding(horizontal = way.inset, vertical = way.paper), style = exact(text), color = tones.ink)

@OptIn(ExperimentalLayoutApi::class)
@Composable private fun Paper(told: Told, way: Way) {
    if (told.paper.isEmpty()) return
    val t = tones
    Column(Modifier.fillMaxWidth().clearAndSetSemantics {}.clip(paper).background(paperFill).padding(horizontal = way.inset, vertical = way.paper), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        told.paper.forEachIndexed { i, bit ->
            when (bit.kind) {
                Bit.Kind.TEXT -> Text(bit.text, style = exact(bit.text), color = t.ink)
                Bit.Kind.LINE -> Text(bit.text, style = Type.body.written(bit.text), color = t.ink)
                Bit.Kind.TOTAL -> {
                    if (i > 0) Box(Modifier.padding(vertical = 4.dp).fillMaxWidth().height(1.dp).background(t.edge))
                    Text(bit.text, style = Type.group.undivided, color = t.ink)
                }
                Bit.Kind.FOREVER -> Row(Modifier.padding(top = 4.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Sign(R.drawable.s_warn, t.ask)
                    Text(bit.text, style = Type.body, color = t.ask)
                }
            }
        }
    }
}

@Composable private fun Turn(name: Int, way: Way, modifier: Modifier = Modifier.fillMaxWidth(), click: () -> Unit) =
    Press(words(name), modifier = modifier, style = way.button, side = way.side, click = click)

/** Everything below the paper. "No" is always the lowest, and the button for the pages always at the same place above it. [inside]: the bubble has no place outside. */
@Composable private fun Buttons(board: Board, q: Asking, way: Way, foot: Foot, page: Int, nav: Dp, low: Boolean, inside: Boolean, modifier: Modifier = Modifier, short: String = "", yesAt: ((Place) -> Unit)?) {
    val said = wording(q.asked)
    // Nothing is left to turn to on the last page, so the voice takes the place of "Next page". The room for the text stays the same.
    val slot = way.spoken && way.tight && foot == Foot.LAST
    // Two callbacks from the same Next button can only turn one page.
    fun next() { if (page == q.gate.page) q.next() }
    Column(modifier.fillMaxWidth()) {
        if (!low && q.gate.covered) Covered(q, way, Modifier.padding(bottom = way.gap))
        if (low && (way.tight || large)) Row(Modifier.fillMaxWidth(), Arrangement.SpaceBetween, Alignment.CenterVertically) {
            if (foot != Foot.ONE) Text(words(S.bubble_count, if (yesAt == null) 88 else page + 1, if (yesAt == null) 88 else q.gate.pages), Modifier.clearAndSetSemantics {}, style = Type.small, color = tones.second)
            if (way.minute || yesAt == null && foot != Foot.ONE) Minute()
            else if (way.tight && foot == Foot.TURN) YesAt(q.gate.pages, Modifier.padding(start = 16.dp))
        }
        if (foot == Foot.TURN) {
            if (!way.tight) Box(Modifier.fillMaxWidth().heightIn(min = 56.dp).padding(end = 8.dp), Alignment.CenterStart) { Body(words(S.bubble_last)) }
        } else {
            if (way.spoken && !slot) { Spoken(board, q, inside, way.tight || foot == Foot.LAST); Spacer(Modifier.height(if (way.tight) 8.dp else 24.dp)) }
            Yes(board, q, way, said, low, short, yesAt)
        }
        if (foot != Foot.TURN || !way.tight) Spacer(Modifier.height(24.dp))
        if (low) Spacer(Modifier.weight(1f))
        if (foot != Foot.ONE) {
            Row(Modifier.semantics { traversalIndex = 2f }.height(IntrinsicSize.Min).heightIn(min = nav), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
                if (way.tight) {
                    // As [Press] has it.
                    val round = RoundedCornerShape(if (large) 18.dp else 28.dp)
                    if ((foot != Foot.LAST || slot) && page > 0) RoundPress(R.drawable.s_back, words(S.bubble_previous), Modifier.size(56.dp), fill = tones.neutral, edge = tones.edge) { q.back() }
                    val last = foot == Foot.LAST
                    val label = words(if (last) S.bubble_previous else S.bubble_next)
                    if (slot) Spoken(board, q, inside, true, Modifier.weight(1f), 56.dp)
                    else Box(Modifier.weight(1f).height(56.dp).clip(round).background(tones.neutral).border(1.dp, tones.edge, round).clickable(role = Role.Button) { if (last) q.back() else next() }
                        .semantics { text = androidx.compose.ui.text.AnnotatedString(label) }, Alignment.Center) {
                        Layout({
                            Text(label, Modifier.clearAndSetSemantics {}, style = way.button, color = tones.ink)
                            Sign(R.drawable.s_back, tones.ink, modifier = if (last) Modifier else Modifier.rotate(180f))
                        }) { (text, arrow), bounds ->
                            val item = if (text.maxIntrinsicWidth(Constraints.Infinity) + 16.dp.roundToPx() <= bounds.maxWidth && text.minIntrinsicHeight(bounds.maxWidth) <= bounds.maxHeight) text else arrow
                            val placed = item.measure(bounds)
                            layout(placed.width, placed.height) { placed.place(0, 0) }
                        }
                    }
                } else if (foot == Foot.LAST) Turn(S.bubble_previous, way, Modifier.fillMaxWidth().fillMaxHeight()) { q.back() }
                else {
                    if (page > 0) RoundPress(R.drawable.s_back, words(S.bubble_previous), Modifier.size(56.dp), fill = tones.neutral, edge = tones.edge) { q.back() }
                    Turn(S.bubble_next, way, Modifier.weight(1f).fillMaxHeight()) { next() }
                }
            }
            Spacer(Modifier.height(12.dp))
        }
        No(q, way, said)
    }
}

@Composable private fun No(q: Asking, way: Way, said: Wording) =
    Press(words(said.no), modifier = Modifier.fillMaxWidth().semantics { traversalIndex = 3f }, sign = R.drawable.s_close.takeIf { !large }, style = way.button, side = way.side) { q.no() }

/** [short]: other speech can drown the question. So a screen reader hears here once more what the yes is for. */
@Composable private fun Yes(board: Board, q: Asking, way: Way, said: Wording, low: Boolean, short: String, at: ((Place) -> Unit)?) {
    val gate = q.gate
    val still = still()
    val moment = gate.shut == Consent.Shut.MOMENT
    var far by remember(gate.wakes, moment) { mutableFloatStateOf(0f) }
    // It fills until yes wakes up. With reduced motion it only stands there.
    LaunchedEffect(gate.wakes, moment, still) { if (still) far = 0f; if (moment && !still && gate.wakes != Long.MAX_VALUE) while (far < 1f) withFrameMillis { far = 1f - (gate.wakes - SystemClock.uptimeMillis()).toFloat() / gate.sleep } }
    val wait = words(S.bubble_moment)
    val button: @Composable (Modifier) -> Unit = {
        Press(words(said.yes), Kind.ASK, it.semantics { traversalIndex = 4f; stateDescription = if (moment) wait else short }
            .onGloballyPositioned { c -> at?.invoke(c.boundsInWindow().run { Place(left.toInt(), top.toInt(), right.toInt(), bottom.toInt()) }) },
            said.sign, style = way.button, side = way.side, asleep = if (gate.shut == null) null else ({ far })) { q.yes(board.finger()) }
    }
    if (low) return button(Modifier.fillMaxWidth())
    // Away from the bubble, whatever the direction of the language: the thumb that held the bubble is not there.
    val left = board.room.right
    val more: @Composable RowScope.() -> Unit = {
        if (moment && gate.sleep > Consent.MOMENT) Text(wait, Modifier.weight(1f).clearAndSetSemantics { }.beside(56.dp), style = Type.small, color = tones.second)
    }
    Row(Modifier.fillMaxWidth(), Arrangement.Absolute.spacedBy(12.dp, if (left) AbsoluteAlignment.Left else AbsoluteAlignment.Right), Alignment.CenterVertically) {
        if (left) { button(Modifier); more() } else { more(); button(Modifier) }
    }
}

/** It never makes the row higher: the card would grow and shrink with it, and yes would go to sleep each time. Without room for it there is only the ring. */
private fun Modifier.beside(high: Dp) = layout { text, room ->
    val shown = text.measure(room.copy(minHeight = 0, maxHeight = Constraints.Infinity))
    layout(shown.width, 0) { if (shown.height <= high.roundToPx()) shown.place(0, -shown.height / 2) }
}

/** An answer by voice. It listens only after all of it was read out and seen. [ring]: the bubble has no place outside, so it stands here.
 * [steady]: the row never grows with its words. The pages would be cut anew by that. What has no room is said in fewer words, and a screen reader still hears all of them.
 * [high]: it has just this height. */
@Composable private fun Spoken(board: Board, q: Asking, ring: Boolean, steady: Boolean, modifier: Modifier = Modifier.fillMaxWidth(), high: Dp? = null) {
    val t = tones
    val state = board.speech
    val on = state.on
    val wait = words(S.bubble_moment)
    val finish = words(S.bubble_finish)
    val hears = words(S.bubble_listening)
    // Green says that a press starts something. While it listens it only says what it does.
    val ink = if (!on) t.second else if (state == Speech.HEARS) t.ink else t.green
    val usual = listOf(words(S.bubble_answer), words(S.bubble_say), words(S.bubble_read))
    val reply = board.view.answer.takeIf { it.isNotBlank() && it != q.before }
    // "Try again" without its reason would sound like sending again, right beside "Yes, send".
    val brief = if (high == null) usual[0] else words(S.bubble_speak)
    val (label, less) = when (state) {
        Speech.HEARS -> usual[1] to hears
        Speech.READ -> usual[2] to words(S.bubble_read_short)
        else -> (if (reply == words(S.phone_reader_speaks)) words(S.bubble_reader) else reply ?: usual[0]) to brief
    }
    Row(modifier.then(if (high == null) Modifier else Modifier.height(high)).clip(paper).clickable(on, role = Role.Button) { board.speak() }.semantics {
        traversalIndex = 3.5f; liveRegion = LiveRegionMode.Polite; text = androidx.compose.ui.text.AnnotatedString(label)
        if (!on) stateDescription = wait
        if (state == Speech.HEARS) { contentDescription = finish; stateDescription = hears }
    }.heightIn(min = 48.dp).padding(horizontal = if (ring) 0.dp else 4.dp), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
        if (ring) Disc(ring(board), size = 48.dp) else Sign(if (state == Speech.READ) R.drawable.s_speaker else R.drawable.s_mic, if (on) t.green else t.second)
        Layout({ for (text in listOf(label, less) + usual + words(S.bubble_speak)) Text(text, Modifier.clearAndSetSemantics { }, style = Type.button, color = ink) }) { texts, room ->
            fun tall(i: Int) = texts[i].minIntrinsicHeight(room.maxWidth)
            val most = high?.roundToPx() ?: maxOf(tall(2), tall(3), tall(4))
            val shown = texts[if (!steady || tall(0) <= most) 0 else if (tall(1) <= most) 1 else 5].measure(room.copy(minWidth = 0, minHeight = 0, maxHeight = Constraints.Infinity))
            val height = if (high == null) maxOf(shown.height, most) else shown.height
            layout(shown.width, height) { shown.place(0, (height - shown.height) / 2) }
        }
    }
}

/** There is no yes for it: core can't see what it would do, or this phone can't show all of it. */
@Composable private fun Without(board: Board, q: Asking, minute: Boolean) {
    val t = tones
    val context = LocalContext.current
    val asked = q.asked
    val said = wording(asked)
    // The next touch that nothing lies over brings the question back.
    val (why, how) = when {
        q.gate.covered -> listOf(coveredReason(q)) to ""
        asked != null && !q.reviewable -> reasons(context, asked)
        else -> listOf(words(S.bubble_cant_fit)) to ""
    }
    Reading((why + how).filter { it.isNotBlank() }.joinToString("\n"), 0)
    val across = board.room.across
    val top: @Composable () -> Unit = { Column(Modifier.fillMaxWidth()) {
        if (minute) Minute()
        if (board.room.narrow) Corner(board, true, Modifier.align(if (board.room.right) AbsoluteAlignment.Right else AbsoluteAlignment.Left))
    } }
    val again: @Composable () -> Unit = { Press(words(S.brain_check_again), high = 48.dp, side = if (large) 8.dp else 20.dp, click = q::checkAgain) }
    // In large text a long reason would push the way on out of sight. Then it stands with the other buttons.
    val apart = q.gate.covered && large && !across
    val text: @Composable ColumnScope.() -> Unit = {
        Row(Modifier.clearAndSetSemantics {}, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            if (!large) Sign(R.drawable.s_shield, t.ask, 28.dp)
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                why.forEachIndexed { i, line -> Text(line, if (i == 0) Modifier.semantics { heading() } else Modifier, style = Type.group, color = t.ink) }
                if (how.isNotBlank()) Body(how)
            }
        }
        if (q.gate.covered && !apart) Box(Modifier.padding(top = 12.dp)) { again() }
    }
    val icon = appIcon(asked?.app?.pack.orEmpty(), 24.dp)
    // Beside the text there is no room for a long name of an app. The text has it.
    val whole = finishing(context, asked)
    val wide = with(LocalDensity.current) { ((board.room.wide - 48.dp.roundToPx()) * 2 / 5 - 40.dp.roundToPx()).coerceAtLeast(1) }
    val finish = if (across && rememberTextMeasurer().measure(whole, Type.group, constraints = Constraints(maxWidth = wide)).lineCount > 2) words(S.bubble_finish_here) else whole
    val leave: @Composable () -> Unit = { Press(finish, Kind.MAIN, style = Type.group, picture = icon?.takeIf { !large }?.let { i -> { Image(i, null, Modifier.size(24.dp)) } }) { q.leave() } }
    val no: @Composable () -> Unit = { Press(words(said.no), sign = R.drawable.s_close.takeIf { !large }, style = Type.group) { q.no() } }
    if (across) Above(board.room, buttons = { leave() }, last = { no() }, head = top) { text() }
    else if (apart) Above(board.room, gap = 12.dp, style = Type.group, buttons = { again(); leave() }, last = { no() }, head = top) { text() }
    else Above(board.room, gap = 20.dp, head = top, buttons = { Column(verticalArrangement = Arrangement.spacedBy(12.dp)) { leave(); no() } }) { text() }
}

/** The real icon of the app, never a drawing of ours. Nothing if Android has none. */
@Composable internal fun appIcon(pack: String, size: Dp): ImageBitmap? {
    val context = LocalContext.current
    val wide = with(LocalDensity.current) { size.roundToPx() }
    return remember(pack, wide) { if (pack.isBlank()) null else runCatching { context.packageManager.getApplicationIcon(pack).toBitmap(wide, wide).asImageBitmap() }.getOrNull() }
}

@Composable private fun AppIcon(pack: String, size: Dp, modifier: Modifier = Modifier) { appIcon(pack, size)?.let { Image(it, null, modifier.size(size)) } }
