package com.onlyterp.terppilot.bubble

import android.os.Build
import android.view.inputmethod.EditorInfo
import androidx.annotation.DrawableRes
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.ScrollState
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.BringIntoViewSpec
import androidx.compose.foundation.gestures.LocalBringIntoViewSpec
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.layout.layout
import androidx.compose.ui.layout.layoutId
import androidx.compose.ui.platform.InterceptPlatformTextInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.platform.PlatformTextInputMethodRequest
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.ui.Page
import com.onlyterp.terppilot.ui.wholly
import kotlinx.coroutines.delay
import terp.core.Status
import terp.core.View.Mode

/** The bubble, drawn inside of a card. [press] is what a finger and a screen reader can do with it. */
@Composable internal fun Disc(ring: Color, modifier: Modifier = Modifier, size: Dp = 56.dp, press: Modifier = Modifier.clearAndSetSemantics { }) =
    Box(modifier.size(size).clip(CircleShape).background(Tones.deep).border(2.dp, ring, CircleShape).then(press), Alignment.Center) { Bars(if (ring == tones.ask) ring else Tones.lime, Modifier.size(size * .58f)) }

private val inside = PaddingValues(16.dp)

/** What somebody said, or what core says: it runs the way it is written, whatever the language of the phone. */
internal fun TextStyle.written(text: String = "") = undivided.copy(textDirection = direction(text))

/** On its side a phone has no height to spare, but room for two columns. */
internal val Room.across: Boolean @Composable get() = low && wide >= with(LocalDensity.current) { 480.dp.roundToPx() }

/** Text that may be long, and buttons below or beside it. Neither pushes the other out: what has no room scrolls by itself. [last] is the way out and always there.
 * [style] is that of a text that is alone in it, or only has the question that it answers, [asked], above it. [even]: on its side the buttons get as much as the text. [head] scrolls with it, and so does [below], which has a style of its own. */
@Composable internal fun Above(room: Room, gap: Dp = 16.dp, style: TextStyle? = null, asked: String? = null, buttons: @Composable () -> Unit, last: (@Composable () -> Unit)? = null, even: Boolean = false, head: (@Composable () -> Unit)? = null, below: (@Composable () -> Unit)? = null, text: @Composable ColumnScope.() -> Unit) {
    val high = with(LocalDensity.current) { room.high.toDp() }
    val said: @Composable () -> Unit = {
        head?.invoke()
        if (asked != null) Text(asked, Modifier.lines(Type.body).padding(bottom = 8.dp), style = Type.body.written(asked), color = tones.second)
        Column(if (style == null) Modifier else Modifier.lines(style), content = text)
        below?.invoke()
    }
    if (room.across) Row(Modifier.heightIn(max = high).padding(inside), Arrangement.spacedBy(16.dp), Alignment.CenterVertically) {
        Column(Modifier.weight(if (even) 2f else 3f)) { Rolls(content = said) }
        Column(Modifier.weight(2f), Arrangement.spacedBy(12.dp)) {
            Rolls(12.dp, content = buttons)
            last?.invoke()
        }
    } else Column(Modifier.heightIn(max = high).padding(inside), Arrangement.spacedBy(gap)) {
        Rolls(content = said)
        if (large) Column(Modifier.heightIn(max = high / 2)) { Rolls(gap, content = buttons) } else buttons()
        last?.invoke()
    }
}

/** A text in [Rolls] that may be cut between two of its lines. */
@Composable private fun Modifier.lines(style: TextStyle) = layoutId(rememberTextMeasurer().measure("A\nA", style).getLineBottom(0).toInt())

/** It scrolls if it has to, and a line with an arrow says that there is more. That stands below a whole row or a whole line of a text, so no button is cut in half.
 * What is taller than nearly all of the room still scrolls by itself with the rest. [rest] is below it if all of it is in sight.
 * With [all] it takes all the room there is, wherever that cuts: for a field that somebody writes in. */
@Composable internal fun ColumnScope.Rolls(gap: Dp = 0.dp, scroll: ScrollState = rememberScrollState(), rest: @Composable () -> Unit = {}, all: Boolean = false, content: @Composable () -> Unit) = BoxWithConstraints(Modifier.weight(1f, false)) {
    val available = constraints.maxHeight
    var long by remember(available) { mutableStateOf(false) }
    var limit by remember(available) { mutableIntStateOf(available) }
    Column {
        Layout(content, Modifier.heightIn(max = with(LocalDensity.current) { limit.toDp() }).verticalScroll(scroll)) { children, room ->
            val rows = children.map { it.measure(room) }
            val between = gap.roundToPx()
            val height = rows.sumOf { it.height } + between * (rows.size - 1).coerceAtLeast(0)
            val space = available - MORE.roundToPx()
            long = height > available
            var y = 0
            var whole = 0
            for ((child, row) in children.zip(rows)) {
                val line = child.layoutId as? Int
                if (y + row.height <= space) whole = y + row.height
                else { if (line != null && space - y >= line) whole = y + (space - y) / line * line; break }
                y += row.height + between
            }
            limit = if (!long) available else if (!all && whole >= space / 3) whole else space.coerceAtLeast(1)
            layout(room.maxWidth, height) {
                var at = 0
                for (row in rows) { row.placeRelative(0, at); at += row.height + between }
            }
        }
        if (long) More(scroll.canScrollForward) else rest()
    }
}

/** What was asked, above the field for the answer to it. Where it is higher than [high] it scrolls in its place: what one can choose from is often the end of it. */
@Composable internal fun Asked(text: String, style: TextStyle, high: Dp, modifier: Modifier = Modifier, title: Boolean = false) = Column(modifier.heightIn(max = high)) {
    Rolls { Text(text, Modifier.lines(style).then(if (title) Modifier.semantics { heading() } else Modifier), style = style, color = tones.ink) }
}

internal val MORE = 20.dp
/** A line alone could be the end of it. There the arrow goes and the line stays, so that nothing jumps. */
@Composable private fun More(arrow: Boolean) = Row(Modifier.fillMaxWidth().height(MORE).padding(top = 4.dp), Arrangement.spacedBy(8.dp), Alignment.CenterVertically) {
    Box(Modifier.weight(1f).height(1.dp).background(tones.edge))
    if (arrow) {
        Icon(painterResource(R.drawable.s_down), null, Modifier.size(16.dp), tones.second)
        Box(Modifier.weight(1f).height(1.dp).background(tones.edge))
    }
}

/** Listening, working, how it ended, and what there is to say besides. */
@Composable internal fun Flow(board: Board) {
    val note = board.note
    when {
        note != null -> Noted(board, note)
        board.view.mode == Mode.LISTENING -> Listening(board)
        board.view.mode == Mode.WORKING -> Working(board)
        else -> Result(board)
    }
}

/** The same as on Home: sign and word at the start, the bars, the words as they come. */
@Composable private fun Listening(board: Board) {
    val t = tones
    val high = with(LocalDensity.current) { board.room.high.toDp() }
    val compact = board.room.across && large
    val side = if (compact) 8.dp else 20.dp
    val early = notYet()
    Above(board.room, buttons = {
        if (board.view.wake == terp.core.View.Wake.ARMED)
            Press(words(S.stop), sign = R.drawable.s_stop, style = Type.group, side = side) { board.stop() }
        else if (early) Press(words(S.cancel), sign = R.drawable.s_close.takeUnless { compact }, style = Type.group, side = side) { board.cancel() }
        else Pair(turned = true, first = { Press(words(S.bubble_done), Kind.MAIN, it, R.drawable.s_check.takeUnless { compact }, style = Type.group, side = side) { board.tap() } },
            second = { Press(words(S.cancel), modifier = it, sign = R.drawable.s_close.takeUnless { compact }, style = Type.group, side = side) { board.cancel() } })
    }) {
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
            if (!large) Sign(R.drawable.s_mic, t.green)
            Text(words(if (board.view.wake == terp.core.View.Wake.ARMED) S.wake_wait else S.bubble_listening), Modifier.semantics { heading(); liveRegion = LiveRegionMode.Polite }, style = Type.group, color = t.ink)
        }
        if (high >= 320.dp && roomy && !still()) LivingBars(Modifier.padding(top = 8.dp)) { board.level }
        Spacer(Modifier.height(8.dp))
        val heard = board.view.heard
        if (board.view.wake == terp.core.View.Wake.ARMED) Text(words(S.wake_limit), style = Type.body, color = t.ink)
        if (board.view.following && heard.isBlank()) board.view.outcome?.let {
            Text(it.answer, style = Type.said.written(it.answer), color = t.ink)
            Press(words(S.bubble_write), sign = R.drawable.s_keyboard) { board.write() }
        }
        if (heard.isNotBlank()) Text(heard, style = Type.said.written(heard), color = t.ink)
    }
}

/** 72 high at rest: the app below can still be used. The step opens the list, "Stop" stands apart from it. */
@Composable private fun Working(board: Board) {
    val t = tones
    val view = board.view
    val open = board.steps
    val working = words(S.bubble_working)
    val now = when {
        board.hears -> words(S.bubble_listening)
        view.answer.isNotBlank() -> view.answer
        view.planning -> words(if (view.steps.isEmpty()) S.wake_plan else S.wake_next)
        else -> view.steps.lastOrNull()?.let { wholly(it) } ?: view.heard.ifBlank { working }
    }
    val more = words(if (open) S.bubble_fewer else S.bubble_steps)
    val high = with(LocalDensity.current) { board.room.high.toDp() }
    // A screen reader adds by itself whether they are open.
    fun Modifier.unfolds() = semantics { contentDescription = more; if (open) collapse { board.unfold(); true } else expand { board.unfold(); true } }
    val controls: @Composable () -> Unit = {
        Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
            Press(if (large && !open) words(S.home_steps) else more, Kind.PLAIN, Modifier.weight(1f).unfolds(), side = 4.dp,
                sign = (if (open) R.drawable.s_down else null).takeIf { !large && roomy }) { board.unfold() }
            Press(words(S.stop), modifier = Modifier.weight(1f).widthIn(min = 56.dp), sign = R.drawable.s_stop.takeIf { !large }, style = Type.group, side = 4.dp) { board.stop() }
        }
    }
    BoxWithConstraints {
        val wide = maxWidth
        val ruler = rememberTextMeasurer()
        val short = !large && wide >= 340.dp && with(LocalDensity.current) {
            ruler.measure(now, Type.button, constraints = Constraints(maxWidth = (wide - 236.dp).roundToPx())).lineCount <= 2
        }
        if (!open && short && roomy) Row(Modifier.fillMaxWidth().heightIn(min = 72.dp).padding(start = 16.dp, end = 8.dp), Arrangement.spacedBy(8.dp), Alignment.CenterVertically) {
            if (board.hears) Sign(R.drawable.s_mic, t.green) else Turning(t.green, Modifier.size(28.dp))
            Text(now, Modifier.weight(1f).semantics { liveRegion = LiveRegionMode.Polite }, style = Type.button.written(now), color = t.ink)
            Press(words(S.home_steps), Kind.PLAIN, Modifier.unfolds(), side = 8.dp) { board.unfold() }
            Stop { board.stop() }
        } else Column(Modifier.heightIn(max = if (large || board.room.low) high else high * .55f).padding(start = 16.dp, end = 16.dp, top = 8.dp, bottom = if (board.room.low) 8.dp else 16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Rolls {
                if (!open) Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
                    if (board.hears) Sign(R.drawable.s_mic, t.green) else Turning(t.green, Modifier.size(28.dp))
                    Text(now, Modifier.semantics { liveRegion = LiveRegionMode.Polite }, style = Type.button.written(now), color = t.ink)
                } else {
                    Text(view.heard.ifBlank { working }, Modifier.semantics { heading() }.padding(vertical = 8.dp), style = Type.group.written(view.heard), color = t.ink)
                    for (step in view.steps) Done(wholly(step), if (step.ok) R.drawable.s_check else R.drawable.s_close, if (step.ok) t.green else t.failed, words(if (step.ok) S.bubble_step_done else S.bubble_step_failed))
                    if (view.answer.isNotBlank() && !board.hears) Text(view.answer, Modifier.padding(vertical = 6.dp), style = Type.body.written(view.answer), color = t.ink)
                    // It is always there, so it speaks for the list what the closed card would say: a row that has just come stays silent.
                    val news = now.takeIf { board.hears || view.answer.isNotBlank() || view.steps.isNotEmpty() }
                    Row(Modifier.fillMaxWidth().padding(vertical = 6.dp).semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite; if (news != null) contentDescription = news }, Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
                        // As large as the signs above it.
                        val sign = 24.dp * if (large) 1.5f else if (roomy) 1f else 1.25f
                        Box(Modifier.size(sign), Alignment.Center) { Turning(t.green, Modifier.size(sign * 5 / 6)) }
                        Text(if (board.hears) now else working, style = Type.body, color = t.ink)
                    }
                }
            }
            controls()
        }
    }
}

@Composable private fun Done(text: String, @DrawableRes sign: Int, tint: Color, said: String) =
    Row(Modifier.fillMaxWidth().padding(vertical = 6.dp).semantics(mergeDescendants = true) { if (said !in text) stateDescription = said }, Arrangement.spacedBy(12.dp)) {
        Sign(sign, tint)
        Text(text, style = Type.body.written(text), color = tones.ink)
    }

/** A square one: sign and word under each other. */
@Composable private fun Stop(click: () -> Unit) {
    val t = tones
    val shape = RoundedCornerShape(16.dp)
    Column(Modifier.clip(shape).background(t.neutral).border(1.dp, t.edge, shape).clickable(role = Role.Button, onClick = click).sizeIn(minWidth = 56.dp, minHeight = 56.dp).padding(horizontal = 6.dp, vertical = 4.dp),
        Arrangement.Center, Alignment.CenterHorizontally) {
        Sign(R.drawable.s_stop, t.ink, 20.dp)
        Text(words(S.stop), style = Type.small, color = t.ink)
    }
}

/** One card for everything that is said once: a sign, one sentence what is, one what to do, and the way on. [core]: that one is a sentence of core, and what [Board.notes] says stands below it. [heard]: the request it is about. */
@Composable private fun Say(board: Board, title: String, text: String? = null, @DrawableRes sign: Int?, tint: Color = tones.ask, core: Boolean = false, even: Boolean = false, heard: String = "", buttons: (@Composable () -> Unit)? = null) {
    val t = tones
    val quoted = heard.takeIf { it.isNotBlank() }?.let { words(S.bubble_quote, it) }
    val close: @Composable () -> Unit = { if (buttons != null) Press(words(S.close), Kind.PLAIN) { board.close() } else Press(words(S.close), sign = R.drawable.s_close.takeIf { !large }, style = Type.group) { board.close() } }
    // Large text has no sign beside it, and what scrolls ends between two lines.
    if (quoted != null && large) return Above(board.room, style = Type.body, asked = quoted, buttons = buttons ?: close, last = close.takeIf { buttons != null }, even = even,
        head = { Text(title, Modifier.padding(bottom = 4.dp).semantics { heading(); liveRegion = LiveRegionMode.Polite }, style = Type.group, color = t.ink) }) { Text(text.orEmpty(), style = Type.body, color = t.second) }
    Above(board.room, buttons = buttons ?: close, last = close.takeIf { buttons != null }, even = even) {
        Row(Modifier.semantics { liveRegion = LiveRegionMode.Polite }, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            if (sign != null && !large) Sign(sign, tint, 28.dp)
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(title, Modifier.semantics { heading() }, style = if (core && text == null) Type.group.written(title) else Type.group, color = t.ink)
                if (quoted != null) Text(quoted, style = Type.body.written(quoted), color = t.second)
                if (!text.isNullOrBlank()) Text(text, style = if (core) Type.body.written(text) else Type.body, color = t.second)
                if (core && board.notes.isNotBlank()) Hint(board.notes, Modifier.padding(top = 8.dp))
            }
        }
    }
}

@Composable private fun Two(first: String, @DrawableRes sign1: Int? = null, one: () -> Unit, second: String, @DrawableRes sign2: Int? = null, two: () -> Unit) =
    Pair(first = { Press(first, Kind.MAIN, it, sign1, style = Type.group, click = one) }, second = { Press(second, modifier = it, sign = sign2, style = Type.group, click = two) })

@Composable private fun Noted(board: Board, note: Note) {
    val type = words(S.bubble_write)
    @Composable fun gone(heard: String, begun: Boolean, title: String, text: String?) = Say(board, title, text, R.drawable.s_timer) {
        // Only what has not begun can begin again without doing something twice.
        if (heard.isNotBlank() && begun) Press(words(S.lists_again), sign = R.drawable.s_keyboard.takeIf { !large }, style = Type.group) { board.resume(heard) }
        else if (heard.isNotBlank()) Press(words(S.bubble_retry), sign = R.drawable.s_repeat.takeIf { !large }, style = Type.group) { board.say(heard) }
    }
    when (note) {
        is Note.Stopped -> Text(words(S.bubble_stopped_here), Modifier.padding(16.dp).semantics { liveRegion = LiveRegionMode.Polite }, style = Type.body, color = tones.ink)
        Note.Silent -> Say(board, words(S.bubble_silent), sign = R.drawable.s_mic, tint = tones.second) {
            Two(words(S.bubble_retry), R.drawable.s_mic, board::talk, type, R.drawable.s_keyboard, board::write)
        }
        Note.MicOff -> Say(board, words(S.bubble_mic), words(S.bubble_mic_what), R.drawable.s_mic_off) {
            Two(words(S.bubble_turn_on), null, { board.go(Page.Permissions) }, type, R.drawable.s_keyboard, board::write)
        }
        Note.NoEars -> Say(board, words(S.bubble_no_speech), words(S.bubble_no_speech_what), R.drawable.s_mic_off) {
            Two(type, R.drawable.s_keyboard, board::write, words(S.settings), null, { board.go(Page.Voice) })
        }
        is Note.Expired -> gone(note.heard, note.begun, words(S.bubble_expired), words(wording(note.asked).nothing))
        is Note.Locked -> gone(note.heard, note.begun, words(wording(note.asked).locked), null)
        is Note.Unsure -> Say(board, words(S.bubble_unproven), if (note.app.isBlank()) words(S.bubble_unsure_here) else words(S.bubble_unsure, note.app), R.drawable.s_unsure)
    }
}

@Composable private fun Result(board: Board) {
    val t = tones
    val result = board.view.outcome
    val type = words(S.bubble_write)
    // Whoever tries it for the first time stands in the clock now, and has to find the way on.
    if (board.setup) (result?.status == Status.DONE).let { done ->
        val failed = result?.status == Status.FAIL || result?.status == Status.ERROR
        return Say(board, board.answer, sign = if (done) R.drawable.s_check else if (failed) R.drawable.s_error else R.drawable.s_unsure, tint = if (done) t.green else if (failed) t.failed else t.ask, core = true) {
            Press(words(S.setup_back), Kind.MAIN, style = Type.group) { board.go(Page.Setup) }
        }
    }
    when (board.trouble) {
        Trouble.PRIVATE -> return Say(board, words(S.bubble_private), words(S.bubble_private_what), R.drawable.s_lock, t.second) {
            Press(words(S.access_name), Kind.MAIN, style = Type.group) { board.go(Page.Private) }
        }
        Trouble.BRAIN -> return Say(board, words(S.bubble_brain), words(S.bubble_brain_what), R.drawable.s_brain, even = true, heard = board.view.heard) {
            // Beside the text both have to stay in one line, or the second is out of sight.
            val beside = board.room.across && large
            val side = if (beside) 8.dp else 20.dp
            val style = if (beside) Type.button else Type.group
            // What works at once comes first.
            Press(words(S.bubble_sayings), Kind.MAIN, style = style, side = side) { board.go(Page.Sayings) }
            Press(words(S.bubble_add_brain), style = style, side = side) { board.go(Page.Thinking) }
        }
        Trouble.OFFLINE -> return Say(board, words(S.bubble_offline), words(S.bubble_offline_what), R.drawable.s_error, t.failed) {
            // Only what has not begun can begin again without doing something twice.
            if (board.view.steps.isEmpty() && board.view.heard.isNotBlank()) Press(words(S.bubble_retry), Kind.MAIN, sign = R.drawable.s_repeat.takeIf { !large }, style = Type.group) { board.say(board.view.heard) }
        }
        Trouble.REPLY -> return Say(board, words(S.bubble_no_reply), board.answer, R.drawable.s_error, t.failed, true) {
            Press(words(S.bubble_check), Kind.MAIN, style = Type.group) { board.go(Page.Thinking) }
        }
        Trouble.READER -> return Say(board, words(S.phone_reader_speaks), sign = R.drawable.s_mic, tint = t.second) {
            Two(words(S.bubble_retry), R.drawable.s_mic, board::talk, type, R.drawable.s_keyboard, board::write)
        }
        Trouble.SPEECH -> return Say(board, words(S.bubble_no_speech), words(S.bubble_no_speech_what), R.drawable.s_mic_off) {
            Two(type, R.drawable.s_keyboard, board::write, words(S.settings), null, { board.go(Page.Voice) })
        }
        null -> {}
    }
    when (result?.status) {
        Status.ASK -> if (!result.localOnly) return Say(board, board.answer, sign = R.drawable.s_help, core = true) {
            Press(words(S.bubble_answer), Kind.MAIN, sign = R.drawable.s_mic.takeIf { !large }, style = Type.group) { board.speakReply() }
            Press(type, sign = R.drawable.s_keyboard.takeIf { !large }, style = Type.group) { board.write() }
        }
        Status.UNPROVEN -> return Say(board, words(S.bubble_unproven), board.answer, R.drawable.s_unsure, core = true)
        Status.FAIL, Status.ERROR -> return Say(board, board.answer, sign = R.drawable.s_error, tint = t.failed, core = true) {
            Press(type, sign = R.drawable.s_keyboard.takeIf { !large }, style = Type.group) { board.write() }
        }
        else -> {}
    }
    val done = result?.status == Status.DONE
    // Nobody copies "Sent to Priya", and it goes away by itself.
    val calm = result?.status == Status.STOPPED || result?.status == Status.DECLINED || done && board.result.length <= Board.SHORT
    var copied by remember(result) { mutableStateOf(false) }
    LaunchedEffect(copied) { if (copied) { delay(2000); copied = false } }
    // What must not be said aloud or kept is not to be copied either.
    val alone = result?.localOnly == true
    val close: @Composable (Modifier) -> Unit = { Press(words(S.close), modifier = it, sign = R.drawable.s_close.takeIf { !large }, style = Type.group) { board.close() } }
    val short = calm || alone
    // Without much room "Close" stands by itself, and why it can't be read takes the place of the button that was pressed.
    val apart = board.room.across || large
    val last: @Composable () -> Unit = { close(Modifier.fillMaxWidth()) }
    Above(board.room, style = Type.said.written(), last = last.takeIf { apart && !short }, buttons = {
        if (short) close(Modifier.fillMaxWidth())
        else {
            val reads = board.saying != null
            val mute = board.mute
            if (mute == null || !apart) Press(words(if (reads) S.bubble_quiet else S.bubble_read), sign = (if (reads) R.drawable.s_stop else R.drawable.s_speaker).takeIf { !large }, style = Type.group) { board.read() }
            if (mute != null) {
                Text(mute, Modifier.lines(Type.body).semantics { liveRegion = LiveRegionMode.Polite }, style = Type.body, color = t.ink)
                Press(words(S.brain_voice_page), Kind.PLAIN) { board.go(Page.Voice) }
            }
            if (result?.flowchart == true) {
                val context = LocalContext.current
                var unavailable by remember(result) { mutableStateOf(false) }
                if (unavailable) Text(words(S.phone_open_failed, "Samsung Notes"), style = Type.body, color = t.second)
                else Press("Samsung Notes", Kind.PLAIN, Modifier.fillMaxWidth(), sign = R.drawable.s_share) {
                    val app = com.onlyterp.terppilot.Terp.here
                    if (board.view.outcome === result && app.session.view.value.outcome === result &&
                        com.onlyterp.terppilot.services.openChart(context, result, app.closed)) board.close()
                    else unavailable = true
                }
            }
            val copy: @Composable (Modifier) -> Unit = { Press(words(if (copied) S.bubble_copied else S.bubble_copy), modifier = it, sign = (if (copied) R.drawable.s_check else R.drawable.s_copy).takeIf { !large }, style = Type.group) { copied = true; board.copy() } }
            if (apart) copy(Modifier.fillMaxWidth()) else Pair(turned = true, first = close, second = copy)
        }
    }, below = {
        if (board.notes.isNotBlank()) {
            Spacer(Modifier.height(12.dp))
            Hint(board.notes, Modifier.lines(Type.body).semantics { if (!alone) liveRegion = LiveRegionMode.Polite })
        }
    }) {
        Row(Modifier.semantics { if (!alone) liveRegion = LiveRegionMode.Polite }, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            if (done && !large) Sign(R.drawable.s_check, t.green, 28.dp)
            Text(board.answer, style = Type.said.written(board.answer), color = t.ink)
        }
    }
}

/** What a hold on the bubble opens. The rows scroll in the room that there is, and the last button stays in sight. */
@Composable internal fun Menu(board: Board, closeApp: () -> Unit, move: () -> Unit, hide: () -> Unit, hideHere: (() -> Unit)?) {
    val title = words(S.bubble_controls)
    val works = board.view.mode == Mode.WORKING
    val low = board.room.low
    // On its side a phone has the room for two beside each other, and then all of them are in sight.
    val two = board.room.across
    val line: @Composable () -> Unit = { Box(Modifier.padding(start = if (large || two) 16.dp else 56.dp, end = 16.dp).fillMaxWidth().height(1.dp).background(tones.hairline)) }
    val stop: @Composable (Modifier) -> Unit = { Press(words(S.stop), Kind.OTHER, it.padding(horizontal = 16.dp, vertical = 8.dp), R.drawable.s_stop.takeIf { !large }, style = Type.group) { board.stop() } }
    val ways = listOfNotNull(
        Option(S.bubble_write, R.drawable.s_keyboard) { board.write() },
        Option(S.bubble_side, R.drawable.s_sides) { board.closeOpen(); move() },
        Option(S.bubble_hide, R.drawable.s_timer) { board.closeOpen(); hide() },
        hideHere?.let { Option(S.bubble_hide_here, R.drawable.s_hide) { board.closeOpen(); it() } },
        Option(S.bubble_open, R.drawable.s_bars) { board.closeOpen(); board.go(Page.Home) })
    Column(Modifier.semantics { paneTitle = title }.heightIn(max = with(LocalDensity.current) { board.room.high.toDp() }).padding(vertical = if (low) 0.dp else 8.dp)) {
        // The one that is left over stands beside "Close".
        val last = ways.last().takeIf { two && !works && ways.size % 2 == 1 }
        // Only whole rows are in sight, and an arrow says that there are more.
        Rolls(rest = line) {
            (if (last == null) ways else ways.dropLast(1)).chunked(if (two) 2 else 1).forEachIndexed { i, row ->
                Column {
                    if (i > 0) line()
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        for (way in row) Box(Modifier.weight(1f)) { way() }
                        if (two && row.size == 1) Spacer(Modifier.weight(1f))
                    }
                }
            }
        }
        val close: @Composable () -> Unit = { Line(words(S.bubble_close_app), sign = R.drawable.s_close, opens = false) { board.leave(closeApp) } }
        if (two && (works || last != null)) Row(verticalAlignment = Alignment.CenterVertically) {
            last?.let { Box(Modifier.weight(1f)) { it() } }
            Box(Modifier.weight(1f)) { close() }
            if (works) stop(Modifier.weight(1f))
        }
        else { close(); if (works) stop(Modifier.fillMaxWidth()) }
    }
}
private class Option(val name: Int, @DrawableRes val sign: Int, val go: () -> Unit) {
    @Composable operator fun invoke() = Line(words(name), sign = sign, opens = false, open = go)
}

/** What was asked stands this much closer to its field than other things to each other. */
private val CLOSER = 6.dp

/** A request in writing, above the keyboard. */
@Composable internal fun Typing(board: Board) {
    val draft by board.draft.collectAsState()
    var reviewing by remember { mutableStateOf(false) }
    val asked = remember { board.view.asks(System.currentTimeMillis()) }
    Typing(board.room, draft, board::typed, board.resumed && draft.isNotBlank(), reviewing, { reviewing = it }, board.routines, { board.putAway() }, asked) { board.submit() }
}

/** [old]: this was typed earlier and put away. [asked]: the question that it answers. [wait]: why it can't start yet. */
@OptIn(ExperimentalComposeUiApi::class, ExperimentalFoundationApi::class)
@Composable internal fun Typing(room: Room, draft: String, change: (String) -> Unit, old: Boolean, reviewing: Boolean, review: (Boolean) -> Unit, routines: List<String>, leave: () -> Unit, asked: String? = null, wait: String? = null, submit: () -> Unit) {
    val title = asked ?: words(S.request)
    val focus = remember { FocusRequester() }
    val keyboard = LocalSoftwareKeyboardController.current
    LaunchedEffect(reviewing) { if (reviewing) keyboard?.hide() else focus.requestFocus() }
    val high = with(LocalDensity.current) { room.high.toDp() }
    // Beside the keyboard of a phone on its side there is one row for everything.
    val row = room.across
    // The buttons stay in sight, so the field has the lines that are left.
    val small = high < 360.dp || large && high < 500.dp
    val ruler = rememberTextMeasurer()
    val (line, button) = with(LocalDensity.current) { maxOf(ruler.measure("A\nA", Type.body).getLineBottom(0), ruler.measure("A\nA", Type.body.own(draft)).getLineBottom(0)).toDp() to maxOf(56.dp, ruler.measure(words(S.bubble_do), Type.button).size.height.toDp() + 20.dp) }
    val gap = if (small) 8.dp else 12.dp
    val edge = if (row && large) 8.dp else if (small && !row) 12.dp else 16.dp
    val below = if (row) 0.dp else if (small) gap + button else if (large) 244.dp else 140.dp
    // What was asked stays above the answer to it, if that is not all one row. The field gives up lines for it first.
    val named = asked == null && !small && !large
    val asks = if (row) null else asked
    val free = high - edge * 2 - 28.dp - below - (if (old || wait != null) MORE else 0.dp) - if (asks == null) 0.dp else gap - CLOSER
    val whole = if (asks == null) 0.dp else with(LocalDensity.current) {
        ruler.measure(asks, Type.body.own(asks), constraints = Constraints(maxWidth = (room.wide - 32.dp.roundToPx()).coerceAtLeast(1))).size.height.toDp()
    }
    // All of it if one line of the field has room below it. Otherwise the lines that have, and the arrow.
    val above = if (asks == null) 0.dp else minOf(whole, maxOf(free - line, line + MORE))
    val most = ((free - above) / line).toInt().coerceIn(1, if (above > line * 1.5f) 3 else 4)
    val may = wait == null && draft.isNotBlank()
    val go: @Composable (Modifier) -> Unit = { Press(words(S.bubble_do), Kind.MAIN, it, enabled = may, style = Type.group) { submit() } }
    val cancel: @Composable (Modifier) -> Unit = { Press(words(S.cancel), modifier = it, style = Type.group) { leave() } }
    if (reviewing) {
        val edit: @Composable () -> Unit = { Press(words(S.bubble_edit), sign = R.drawable.s_edit.takeIf { !large }, side = if (row && large) 8.dp else 20.dp) { review(false) } }
        // On its side the buttons may have to scroll. What one came for is then the first of them.
        Above(room, style = Type.said.written(), asked = asked, last = { if (row) cancel(Modifier.fillMaxWidth()) else go(Modifier.fillMaxWidth()) }, buttons = {
            if (row) go(Modifier.fillMaxWidth())
            edit()
            if (!row) cancel(Modifier.fillMaxWidth())
        }) {
            Text(draft, Modifier.semantics { heading(); liveRegion = LiveRegionMode.Polite }, style = Type.said.written(draft), color = tones.ink)
        }
        return
    }
    val clearable = !small && !row
    val field: @Composable (Modifier) -> Unit = {
        // What is typed here is nobody's business, not even that of the keyboard.
        InterceptPlatformTextInput({ request, next ->
            next.startInputMethod(object : PlatformTextInputMethodRequest {
                override fun createInputConnection(outAttributes: EditorInfo) = request.createInputConnection(outAttributes).also {
                    outAttributes.imeOptions = outAttributes.imeOptions or EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING or EditorInfo.IME_FLAG_NO_FULLSCREEN
                }
            })
        }) {
            Entry(title, draft, change, it.focusRequester(focus), named = named, title = !old, multiline = true, most = most, hint = if (asks == null) null else "", clearable = clearable,
                keys = KeyboardOptions(KeyboardCapitalization.Sentences, imeAction = ImeAction.Go), actions = KeyboardActions(onGo = { if (may) submit() }))
        }
    }
    // In one row the question is only in the empty field, so the same button brings it back.
    val long = row && asked != null || draft.isNotBlank() && with(LocalDensity.current) {
        // In one row the buttons, this one too, stand beside the field.
        val beside = if (row) 136.dp.roundToPx() + maxOf(ruler.measure(words(S.bubble_do), Type.group, softWrap = false).size.width + 40.dp.roundToPx(), 56.dp.roundToPx()) else 0
        ruler.measure(draft, Type.body.own(draft), constraints = Constraints(maxWidth = (room.wide - beside - (32.dp + 20.dp + (if (clearable) 48.dp else 12.dp)).roundToPx()).coerceAtLeast(1))).lineCount > most
    }
    // What came back is read from the top, with the warning. The cursor would pull that out of sight, so it may not until somebody writes or touches the field.
    val first = remember { draft }
    var writes by remember { mutableStateOf(!old) }
    val sight = remember { BringIntoViewRequester() }
    LaunchedEffect(draft) { if (draft != first) { writes = true; withFrameNanos { }; sight.bringIntoView() } }
    val pull = LocalBringIntoViewSpec.current
    val calm = remember(pull) { object : BringIntoViewSpec { override fun calculateScrollDistance(offset: Float, size: Float, containerSize: Float) = if (writes) pull.calculateScrollDistance(offset, size, containerSize) else 0f } }
    // Where the warning leaves no room for the request, nobody starts it again without having seen it.
    val unseen = old && !writes && (row || small)
    val look: @Composable (Modifier) -> Unit = { Press(words(S.bubble_review), Kind.MAIN, it, style = Type.group) { review(true) } }
    // Only this scrolls. The way out and "Do it" always stand whole below or beside it.
    val request: @Composable ColumnScope.() -> Unit = {
        CompositionLocalProvider(LocalBringIntoViewSpec provides calm) {
            Rolls(if (row) 8.dp else 12.dp, all = writes) {
                if (wait != null) Text(wait, Modifier.lines(Type.body).semantics { liveRegion = LiveRegionMode.Polite }, style = Type.body, color = tones.ink)
                if (old) Text(words(S.bubble_draft_left), Modifier.lines(Type.body).semantics { liveRegion = LiveRegionMode.Polite }, style = Type.body, color = tones.ink)
                field(Modifier.bringIntoViewRequester(sight).pointerInput(Unit) { awaitEachGesture { awaitFirstDown(false, PointerEventPass.Initial); writes = true } })
            }
        }
    }
    val outer = Modifier.semantics { paneTitle = title }.heightIn(max = high).padding(horizontal = 16.dp, vertical = edge)
    if (row) Row(outer, Arrangement.spacedBy(8.dp), Alignment.CenterVertically) {
        Column(Modifier.weight(1f), content = request)
        if (long && !unseen) RoundPress(R.drawable.s_eye, words(S.bubble_review), tint = tones.green) { review(true) }
        RoundPress(R.drawable.s_close, words(S.cancel)) { leave() }
        if (unseen) look(Modifier) else go(Modifier)
    }
    else Column(outer, verticalArrangement = Arrangement.spacedBy(gap)) {
        if (asks != null) Asked(asks, Type.body.own(asks), above, Modifier.clearAndSetSemantics { }.layout { text, limits ->
            // As close to its field as a name.
            val it = text.measure(limits)
            layout(it.width, (it.height - CLOSER.roundToPx()).coerceAtLeast(0)) { it.place(0, 0) }
        })
        request()
        if (small) Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(8.dp), Alignment.CenterVertically) {
            RoundPress(R.drawable.s_close, words(S.cancel)) { leave() }
            if (long && !unseen) RoundPress(R.drawable.s_eye, words(S.bubble_review), tint = tones.green) { review(true) }
            val label = words(S.bubble_do)
            val width = ruler.measure(label, Type.button, softWrap = false).size.width
            if (unseen) look(Modifier.weight(1f))
            else if (long && width + with(LocalDensity.current) { 152.dp.roundToPx() } > room.wide)
                RoundPress(R.drawable.s_check, label, Modifier.weight(1f), tint = tones.onAction, fill = tones.action, enabled = may) { submit() }
            else Press(label, Kind.MAIN, Modifier.weight(1f), enabled = may, side = 4.dp) { submit() }
        } else {
            if (long) Press(words(S.bubble_review), Kind.PLAIN) { review(true) }
            Pair(turned = true, first = go, second = cancel)
        }
        if (!large && !small && routines.isNotEmpty()) {
            val names = routines.take(2)
            val fits = with(LocalDensity.current) {
                names.sumOf { ruler.measure(it, Type.button, softWrap = false).size.width + 60.dp.roundToPx() } + 40.dp.roundToPx() <= room.wide
            }
            if (fits && high >= 380.dp && draft.length <= 40 && '\n' !in draft)
                Chips { names.forEach { name -> Chip(name, R.drawable.s_repeat) { change(terp.core.Routines.request(name)) } } }
        }
    }
}
