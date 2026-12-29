package com.onlyterp.terppilot.ui

import android.content.Intent
import android.net.Uri
import android.provider.Settings
import android.text.Spanned
import android.text.style.StyleSpan
import androidx.activity.compose.BackHandler
import androidx.activity.compose.LocalActivity
import androidx.annotation.StringRes
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInRoot
import androidx.compose.ui.platform.*
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.LineBreak
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleResumeEffect
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.spoken
import kotlinx.coroutines.delay

internal const val CONNECT = 1
internal const val READY = 5

/** What step 2 shows while TerpPilot is not connected: the page itself, "What did you see?", or one of the three steps past Android's block. */
internal enum class Help { NONE, OFF, TRY, INFO, AGAIN }

/** Where somebody is in the first start. [Look.All.step][terp.core.Look.All.step] keeps it as one number: the last digit is the step, from 0, the one before it the [help].
 * 100 more means that they are in Android's settings just now, 200 more that they went past the block once already. 0 is also what stays when nothing is left to do. */
internal data class At(val step: Int = 0, val help: Help = Help.NONE, val away: Boolean = false, val again: Boolean = false) {
    val code get() = step + 10 * help.ordinal + (if (away) 100 else 0) + if (again) 200 else 0

    /** Back from Android. What comes next there is never a claim that something was blocked: the app can't know it. */
    fun returned(on: Boolean) = if (on || step != CONNECT) At(step) else when (help) {
        Help.TRY, Help.INFO -> copy(away = false)       // Only the person knows what they saw there, and says so with [seen].
        else -> At(step, Help.OFF, again = again || help == Help.AGAIN)
    }

    /** The person confirms closing the warning or allowing restricted settings. */
    fun seen() = At(CONNECT, if (help == Help.TRY) Help.INFO else Help.AGAIN, again = again)

    /** "TerpPilot is grey". Whoever comes from Android has just seen its message, so the first step is done. After all three it starts over, and the page says why. */
    fun grey() = At(CONNECT, if (help == Help.OFF && !again) Help.INFO else Help.TRY, again = again || help == Help.AGAIN)

    fun missingMenu() = At(CONNECT, Help.TRY, again = true)

    /** One page back, or null on the first. */
    fun before() = if (help != Help.NONE) At(step) else if (step > 0) At(step - 1) else null

    companion object {
        fun of(code: Int): At {
            val step = (code % 10).coerceIn(0, READY)
            return At(step, if (step == CONNECT) Help.entries.getOrElse(code / 10 % 10) { Help.NONE } else Help.NONE, code / 100 and 1 == 1, step == CONNECT && code / 100 and 2 == 2)
        }
    }
}

/** What the six have in common. Without [number] it is one step by itself, for somebody who has done the rest. */
internal class Setup(val ui: Pages, val number: Int?, val back: (() -> Unit)?, val out: Int?, val leave: () -> Unit, val next: () -> Unit, val to: (Int) -> Unit)

/** The first start. Home opens a single step with `ui.open(Page.Setup, "2")`. */
@Composable internal fun SetupPage(ui: Pages) {
    val app = ui.app
    val asked = ui.place.what.toIntOrNull()?.minus(1)?.takeIf { it in 0..READY }
    // 0 is a new visit, 1 all six steps, 2 only the one that was asked for. It outlives a turn of the phone, and the pages of the brain in between.
    var visit by rememberSaveable { mutableIntStateOf(0) }
    var kept by rememberSaveable { mutableIntStateOf(0) }
    var at by remember { mutableStateOf(if (visit != 0) At.of(kept) else At.of(app.look.all.step).let { if (asked != null && it.step != asked) At(asked) else it }) }
    val alone = if (visit == 0) asked != null && ui.settings.welcomed && app.look.all.step == 0 else visit == 2
    fun go(next: At) {
        at = next; kept = next.code
        val keep = if (alone && !next.away) 0 else next.code
        if (app.look.all.step != keep) ui.look { it.copy(step = keep) }
    }
    LaunchedEffect(Unit) { if (visit == 0) { val whole = !alone; go(at); visit = if (whole) 1 else 2 } }

    var seen by remember { mutableIntStateOf(0) }
    LifecycleResumeEffect(Unit) { seen++; onPauseOrDispose { } }
    LaunchedEffect(seen) {
        if (!at.away) return@LaunchedEffect
        if (!ui.access) delay(700)      // after a restart Android needs a moment to connect TerpPilot again
        go(at.returned(ui.access))
    }

    /** The step to go on with once the history can be read. Without it and the settings nobody knows how long it may stay, so nothing is saved over it before the person has seen that. */
    var stuck by rotating("setupHistory") { mutableStateOf<Int?>(null) }
    // Out of the first start. Home shows what is missing, and "Go on where you stopped" as long as the saved step is not 0.
    fun close(step: Int) = ui.edit(after = { visit = 0; ui.look { it.copy(step = step) }; ui.open(Page.Home) }) {
        stuck = step.takeIf { app.settings.damaged && runCatching { app.store.read("history") }.isFailure }
        app.settings.all = app.settings.all.copy(welcomed = true)
    }
    val activity = LocalActivity.current
    val back = {
        val before = at.before()
        when {
            alone && at.help == Help.NONE -> { visit = 0; ui.back() }
            before != null -> go(before)
            ui.settings.welcomed -> { visit = 0; ui.back() }
            else -> { activity?.moveTaskToBack(true) }
        }
        Unit
    }
    BackHandler { back() }
    stuck?.let { step ->
        BackHandler { stuck = null }
        return Sheet(ui, words(S.lists_history)) { HistoryFailure(ui, gone = { stuck = null }) { close(step) } }
    }

    val shown = if (ui.access) At(at.step) else at
    val next = { if (alone) { visit = 0; ui.back() } else if (at.step < READY) go(At(at.step + 1)) else close(0) }
    val setup = Setup(ui, if (alone) null else at.step + 1, if (at.step == 0) null else back,
        if (alone) null else when (at.step) { 0 -> S.setup_later; READY -> null; else -> S.setup_skip }, { if (at.step == 0) close(1) else next() }, next, { go(At(it)) })
    // Only Connect and Try invite someone to use the bubble.
    if (shown.step != CONNECT && shown.step != 4) WithoutBubble(ui.access)
    key(shown.step, shown.help) {
        when (shown.step) {
            0 -> setup.Welcome()
            CONNECT -> if (ui.access) setup.Connected() else setup.Connect(shown, ::go)
            2 -> setup.Talk()
            3 -> setup.Think()
            4 -> setup.Try()
            else -> setup.Ready()
        }
    }
}

private val spoken = listOf(S.setup_at_1, S.setup_at_2, S.setup_at_3, S.setup_at_4, S.setup_at_5, S.setup_at_6)

/** Two columns: the words at the start, the [Step]'s drawing at the end. */
internal val wide: Boolean @Composable @ReadOnlyComposable get() = LocalDensity.current.fontScale < 1.6f && LocalConfiguration.current.let {
    it.screenWidthDp >= 840 || it.screenWidthDp >= 640 && it.screenHeightDp < 480
}

/** Large text or a low window: what to do and its button stand together, and what explains it is folded. */
internal val compact: Boolean @Composable @ReadOnlyComposable get() = large || LocalConfiguration.current.screenHeightDp < 400

/** One page of it. With [ended] there is nothing left to skip. The [drawing] stands between [content] and [after], or beside both. Without one, [aside] puts the buttons there. [later] comes after the buttons, where they are not at the bottom.
 * [main] stands before [bottom]. Where the buttons are not at the bottom, it alone stays in sight there. */
@Composable internal fun Setup.Step(title: String?, ended: Boolean = false, gap: Dp = 16.dp, focusTitle: Boolean = false, drawing: (@Composable ColumnScope.() -> Unit)? = null, after: (@Composable ColumnScope.() -> Unit)? = null,
    later: (@Composable ColumnScope.() -> Unit)? = null, aside: Boolean = false, scroll: ScrollState = rememberScrollState(), main: (@Composable ColumnScope.() -> Unit)? = null, bottom: @Composable ColumnScope.() -> Unit, content: @Composable ColumnScope.() -> Unit) {
    val two = wide && (drawing != null || aside)
    val flows = two || later != null
    val pins = main != null && !two && tall
    // Every step has its head at the same place. What is only one column stays as narrow as it is to be read, under it.
    val narrow = wide && !two
    val column = Modifier.widthIn(max = 600.dp - edge() * 2)
    val skip = out.takeUnless { ended }
    @Composable fun End() {
        if (flows) Column(Modifier.padding(top = if (two && drawing == null) 0.dp else 8.dp), Arrangement.spacedBy(12.dp)) { if (!pins) main?.invoke(this); bottom() }
    }
    @Composable fun Title(above: Dp) {
        if (title == null) return
        val target = if (!focusTitle) Modifier else {
            val focus = remember { FocusRequester() }
            LaunchedEffect(title) { focus.requestFocus() }
            Modifier.focusRequester(focus).focusable()
        }
        Text(title, Modifier.padding(top = above).then(target).semantics { heading(); traversalIndex = -1f }, style = Type.page, color = tones.ink)
    }
    // The bubble is a separate window. Moving it must not remeasure the sheet or its controls.
    Box(Modifier.background(tones.canvas).scrollCue(scroll)) {
        Sheet(ui, scroll = scroll, gap = gap, most = if (wide) 1040.dp else 600.dp, top = {
            val name = if (focusTitle) title else number?.let { words(spoken[it - 1]) }
            Column(Modifier.fillMaxWidth().semantics { (name ?: title)?.let { paneTitle = it } }, Arrangement.spacedBy(8.dp)) {
                Top(this@Step, skip)
                if (number != null) Row(Modifier.clearAndSetSemantics { }, Arrangement.spacedBy(4.dp)) {
                    for (i in 1..6) Box(Modifier.weight(1f).height(6.dp).background(if (i <= number) tones.green else tones.neutral, CircleShape))
                }
                if (!narrow) Title(if (number == null) 0.dp else 16.dp)
            }
        }, bottom = if (flows && !pins) null else ({ Column(Modifier.align(Alignment.CenterHorizontally).then(column).windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Bottom)), Arrangement.spacedBy(12.dp)) { main?.invoke(this); if (!flows) bottom() } })) {
            if (two) Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(40.dp)) {
                Column(Modifier.weight(1f), Arrangement.spacedBy(gap)) { content(); after?.invoke(this); if (drawing != null) End(); later?.invoke(this) }
                Column(Modifier.weight(1f), Arrangement.spacedBy(gap)) { if (drawing != null) drawing() else End() }
            } else Column(Modifier.align(Alignment.CenterHorizontally).then(column).fillMaxWidth(), Arrangement.spacedBy(gap)) {
                if (narrow) Title(if (number == null) 0.dp else (24.dp - gap).coerceAtLeast(0.dp))
                content(); drawing?.invoke(this); after?.invoke(this); End(); later?.invoke(this)
            }
        }
    }
}

/** A visible scroll thumb at the outer edge while something is farther down. */
@Composable private fun Modifier.scrollCue(scroll: ScrollState): Modifier {
    val ink = tones.edge
    val bars = WindowInsets.safeDrawing
    return drawWithContent {
        drawContent()
        if (!scroll.canScrollForward || scroll.viewportSize <= 0) return@drawWithContent
        val top = bars.getTop(this) + 4.dp.toPx()
        val track = scroll.viewportSize - 8.dp.toPx()
        val length = (track * scroll.viewportSize / (scroll.viewportSize + scroll.maxValue)).coerceAtLeast(24.dp.toPx())
        val y = top + (track - length) * scroll.value / scroll.maxValue
        val x = if (layoutDirection == androidx.compose.ui.unit.LayoutDirection.Rtl) 4.dp.toPx() else size.width - 4.dp.toPx()
        drawLine(ink, Offset(x, y), Offset(x, y + length), 3.dp.toPx(), StrokeCap.Round)
    }
}

/** "Back", "2 of 6" in the middle and the way out. When that is too long for one line, "2 of 6" goes: the bar below says the same. Then the way out gets its own line. */
@Composable private fun Top(setup: Setup, @StringRes out: Int?) = Layout({
    Box { setup.back?.let { RoundPress(R.drawable.s_back, words(S.back), click = it) } }
    Box { setup.number?.let { val name = words(spoken[it - 1]); Text(words(S.setup_of, it, READY + 1), Modifier.semantics { contentDescription = name }, style = Type.body, color = tones.second) } }
    Box { out?.let { Press(words(if (it == S.setup_skip && large) S.setup_skip_short else it), Kind.PLAIN, Modifier, side = 12.dp, click = setup.leave) } }
}, Modifier.fillMaxWidth()) { parts, room ->
    val over = 12.dp.roundToPx(); val apart = 8.dp.roundToPx(); val high = if (room.maxWidth < 300.dp.roundToPx()) 48.dp.roundToPx() else 56.dp.roundToPx()
    val (start, middle, end) = parts.map { it.measure(Constraints(maxWidth = room.maxWidth)) }
    val ends = start.width - over + apart + end.width - over
    val all = ends + apart + middle.width <= room.maxWidth
    val one = ends <= room.maxWidth
    val first = maxOf(high, start.height, middle.height, if (one) end.height else 0)
    layout(room.maxWidth, if (one) first else first + end.height) {
        start.placeRelative(-over, (first - start.height) / 2)
        val free = if (one) room.maxWidth + over - end.width - apart else room.maxWidth
        if (all || !one) middle.placeRelative(((room.maxWidth - middle.width) / 2).coerceAtMost(free - middle.width).coerceAtLeast(start.width - over + apart), (first - middle.height) / 2)
        if (one) end.placeRelative(room.maxWidth - end.width + over, (first - end.height) / 2) else end.placeRelative(room.maxWidth - end.width, first)
    }
}

/** A number in the digits of the language, as in "2 of 6". */
@Composable internal fun digits(number: Int): String = String.format(LocalConfiguration.current.locales[0], "%d", number)

/** A text with parts in bold, as the file of texts has them. */
@Composable internal fun rich(@StringRes id: Int): AnnotatedString {
    val text = LocalResources.current.getText(id)
    return remember(text) { buildAnnotatedString {
        append(text.toString())
        if (text is Spanned) text.getSpans(0, text.length, StyleSpan::class.java).forEach { addStyle(SpanStyle(fontWeight = FontWeight.Bold), text.getSpanStart(it), text.getSpanEnd(it)) }
    } }
}

@Composable internal fun Tick(size: Dp = 40.dp) = Box(Modifier.size(size).background(tones.action, CircleShape).border(2.dp, tones.actionEdge, CircleShape),
    Alignment.Center) { Sign(R.drawable.s_check, tones.onAction, size * .6f) }

/** A sign and a line, without a box. */
@Composable internal fun Promise(sign: Int, text: String, strong: Boolean = false) = Row(Modifier.semantics(mergeDescendants = true) { }, Arrangement.spacedBy(16.dp)) {
    if (!large) Sign(sign, modifier = Modifier.padding(top = if (strong) 2.dp else 0.dp).size(24.dp))
    Text(text, style = if (strong) Type.said else Type.body, color = tones.ink)
}

/** Is there room for what is only nice to look at? */
internal val tall: Boolean @Composable @ReadOnlyComposable get() = LocalConfiguration.current.screenHeightDp >= 600

/** An arrow in the empty space below the instructions. Its anchor never grows with the bubble.
 * Once the user starts dragging, they have found it and the pointer would point at the old position. */
@Composable internal fun Landing(ui: Pages, scroll: ScrollState) {
    if (!tall || large) return
    val card by Hands.card.collectAsState()
    val drags by Hands.bubbleDrags.collectAsState()
    val initial = remember { drags }
    val curved = roomy
    val look by ui.app.look.view.collectAsState()
    val window = LocalWindowInfo.current.containerSize
    val area = WindowInsets.safeDrawing
    val tint = tones.green
    var anchor by remember { mutableStateOf<Offset?>(null) }
    Canvas(Modifier.fillMaxWidth().height(1.dp).onGloballyPositioned { anchor = it.positionInRoot() }) {
        val here = anchor ?: return@Canvas
        if (card || drags != initial || scroll.maxValue != 0) return@Canvas
        val topInset = area.getTop(this)
        val height = (window.height - topInset - area.getBottom(this)).toDp().value
        val offset = landingOffset(height, look.size.dp, look.height, (here.y - topInset).toDp().value) ?: return@Canvas
        val y = offset.dp.toPx()
        val edge = (12 + look.size.dp + 12).dp.toPx()
        val aim = if (look.right) window.width - edge - here.x else edge - here.x
        val way = if (look.right) 1 else -1
        if ((if (look.right) aim - size.width else -aim) >= 24.dp.toPx()) {
            val pointer = Path().apply {
                moveTo(aim - way * 72.dp.toPx(), y); lineTo(aim, y)
                moveTo(aim - way * 9.dp.toPx(), y - 9.dp.toPx()); lineTo(aim, y); lineTo(aim - way * 9.dp.toPx(), y + 9.dp.toPx())
            }
            return@Canvas drawPath(pointer, tint, style = Stroke(2.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
        }
        if (!curved) return@Canvas
        // It begins under the words and comes in level at the bubble.
        val tip = if (look.right) minOf(size.width, aim) else maxOf(0f, aim)
        val top = minOf(8.dp.toPx(), y - 30.dp.toPx())
        val from = tip - way * ((y - top) * .75f).coerceIn(112.dp.toPx(), maxOf(112.dp.toPx(), size.width * .65f))
        val line = Path().apply { moveTo(from, top); quadraticTo(from + way * 16.dp.toPx(), y, tip, y) }
        val head = Path().apply { moveTo(tip - way * 13.dp.toPx(), y - 11.dp.toPx()); lineTo(tip, y); lineTo(tip - way * 12.dp.toPx(), y + 12.dp.toPx()) }
        for (part in listOf(line, head)) drawPath(part, tint, style = Stroke(3.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
    }
}

/** Only paint a hint if there is space between the instructions and the footer. All distances in dp. */
internal fun landingOffset(height: Float, size: Int, fraction: Float, anchor: Float): Float? {
    if (nearButtons(height, size, fraction)) return null
    val centre = 12 + size / 2f + (height - 24 - size).coerceAtLeast(0f) * fraction
    return (centre - anchor).takeIf { it >= 48f }
}

internal fun nearButtons(height: Float, size: Int, fraction: Float): Boolean {
    val below = 12 + size / 2f + (height - 24 - size).coerceAtLeast(0f) * (1 - fraction)
    return below < 48 + 16 + 80
}

/** Opens a page of Android. If there is none, [missing] says where it is. */
internal fun Pages.toAndroid(@StringRes missing: Int, intent: Intent) = try {
    app.startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); true
} catch (_: RuntimeException) { show(app.spoken().getString(missing), failed = true); false }

internal fun Pages.accessibility(samsung: Boolean = samsungPhone) = toAndroid(if (samsung) S.setup_galaxy_no_access else S.setup_no_access, Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
internal fun Pages.appInfo() = toAndroid(S.setup_no_info, Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", app.packageName, null)))
