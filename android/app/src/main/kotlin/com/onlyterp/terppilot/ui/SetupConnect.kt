package com.onlyterp.terppilot.ui

import android.os.Build
import androidx.annotation.StringRes
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.layout
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.*

/** Android 13 brought the block for apps that do not come from a store. */
private val canBlock get() = Build.VERSION.SDK_INT >= 33

/** Samsung has its own word for Accessibility in some languages. The texts with "galaxy" in their name have it. */
internal val samsungPhone get() = Build.MANUFACTURER.equals("samsung", ignoreCase = true)

/** Step 2 until the service is on. Every trip into Android is saved before it begins. */
@Composable internal fun Setup.Connect(at: At, go: (At) -> Unit) {
    fun trip(open: Pages.() -> Boolean) { go(at.copy(away = true)); if (!ui.open()) go(at.copy(away = false)) }
    when (at.help) {
        Help.NONE -> See({ samsung -> trip { accessibility(samsung) } }) { go(at.grey()) }
        Help.OFF -> StillOff({ trip { accessibility() } }) { go(at.grey()) }
        else -> Blocked(at, { trip { if (at.help == Help.INFO) appInfo() else accessibility() } }, go = go)
    }
}

/** [first] is the row that is open at the start. */
@Composable internal fun Setup.See(open: (Boolean) -> Unit, @StringRes first: Int = 0, blocked: () -> Unit) {
    var samsung by rememberSaveable { mutableStateOf(samsungPhone) }
    var opened by rememberSaveable { mutableIntStateOf(first) }
    @Composable fun Other(modifier: Modifier = Modifier) = Press(words(if (samsung) S.setup_not_samsung else S.setup_is_samsung), Kind.PLAIN, modifier, side = if (large) 8.dp else 20.dp, align = TextAlign.Start) { samsung = !samsung }
    val why = words(if (samsung) S.setup_galaxy_why else S.setup_connect_why)
    val folds = compact || LocalConfiguration.current.screenWidthDp < 360; val beside = wide
    val drawing: @Composable ColumnScope.() -> Unit = {
        Card(gap = 16.dp, pad = if (large) 8.dp else 16.dp) { Example(words(if (samsung) S.setup_galaxy else S.setup_see)); Ways(samsung, back = !folds) }
        Other(Modifier.offset(x = -minOf(edge(), if (large) 8.dp else 20.dp)))
    }
    val later: @Composable ColumnScope.() -> Unit = {
        fun change(name: Int) = { opened = if (opened == name) 0 else name }
        Rows({ Answer(words(S.setup_why), why, opened == S.setup_why, change(S.setup_why)) }, if (beside) null else ({
            Fold(words(S.setup_see_example), opened == S.setup_see_example, change(S.setup_see_example)) {
                Column(Modifier.padding(start = foldEdge, end = foldEdge, bottom = 8.dp), Arrangement.spacedBy(16.dp)) { Ways(samsung); Other() }
            }
        }), signs = false)
    }
    Step(words(S.setup_connect), main = { Press(words(if (samsung) S.setup_galaxy_open else S.setup_open_access), Kind.MAIN, side = if (large) 8.dp else 20.dp) { open(samsung) } }, bottom = {
        if (canBlock) Press(words(S.setup_blocked_ask), Kind.PLAIN, side = if (large) 8.dp else 20.dp, click = blocked)
    }, drawing = if (folds && !beside) null else drawing, later = if (folds) later else null) {
        // What it is for comes before the way there, also where there is room for one sentence only.
        if (folds) { Body(words(S.setup_connect_short)); Text(rich(if (samsung) S.setup_galaxy_path else S.setup_blocked_path), style = Type.body, color = tones.ink); Body(thenBack(), color = tones.ink) } else Body(why)
    }
}

/** How one gets here again. The button lies over Android's page as soon as the service is on, and it is called here what it is called there. */
@Composable private fun thenBack() = words(S.setup_then_back, words(S.setup_back), words(S.setup_connected))

/** What comes on Android's own pages, one after the other. Nobody here has seen Samsung's, so that way ends with a line that says so. With [back] it says how one gets here again. */
@Composable private fun Ways(samsung: Boolean, back: Boolean = false) = if (samsung) {
    Numbered(1) { Drawn { PhoneRow(words(S.setup_see_installed), opens = true) } }
    Numbered(2) { Drawn { PhoneRow(words(S.setup_see_name), words(S.setup_see_off), square = true) } }
    Numbered(3) {
        Drawn(two = true) { PhoneRow(words(S.setup_see_name), first = true) { Ringed { Slide(true) } } }
        Body(words(S.setup_galaxy_switch))
    }
    Numbered(4) { Text(rich(S.setup_galaxy_warning), Modifier.padding(top = 2.dp), style = Type.body, color = tones.second) }
    Back(back)
    Text(words(S.setup_galaxy_differs), style = Type.small, color = tones.second)
} else {
    Numbered(1) { Drawn {
        Text(words(S.setup_see_downloaded), Modifier.padding(horizontal = if (large) 8.dp else 16.dp).padding(top = 8.dp), style = Type.small, fontWeight = FontWeight.Bold, color = tones.ink)
        PhoneRow(words(S.setup_see_name), words(S.setup_see_off), square = false)
    } }
    Numbered(2) {
        Drawn(two = true) {
            PhoneRow(words(S.setup_see_use), first = true) { Ringed { Slide(true) } }
            PhoneRow(words(S.setup_see_shortcut), words(S.setup_see_off)) { Slide(false) }
        }
        Body(words(S.setup_see_upper))
    }
    Numbered(3) {
        Drawn(two = true) {
            val answers = listOfNotNull(S.setup_see_allow, S.setup_see_deny, S.setup_see_uninstall.takeIf { Build.VERSION.SDK_INT > 30 })
            answers.forEachIndexed { i, it ->
                if (i > 0) Box(Modifier.fillMaxWidth().height(1.dp).background(tones.hairline))
                Text(words(it), Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp), style = if (i == 0) Type.button else Type.body,
                    color = if (i == 0) tones.ink else tones.second, textAlign = TextAlign.Center)
            }
        }
        Asks()
    }
    Back(back)
}

@Composable private fun Back(there: Boolean) { if (there) Body(thenBack(), color = tones.ink) }

@Composable private fun Asks() = Text(rich(S.setup_see_asks), style = Type.body, color = tones.second)

/** The title of a drawing. "Example" stands at its end, or under it where there is no room. */
@OptIn(ExperimentalLayoutApi::class)
@Composable private fun Example(title: String) = FlowRow(Modifier.fillMaxWidth(), Arrangement.SpaceBetween, itemVerticalAlignment = Alignment.CenterVertically) {
    Text(title, Modifier.padding(end = 12.dp).semantics { heading() }, style = Type.group, color = tones.ink)
    Text(words(S.setup_example), style = Type.small, color = tones.second)
}

@Composable internal fun Numbered(number: Int, content: @Composable ColumnScope.() -> Unit) {
    val beside = besideNumber
    @Composable fun Rest(modifier: Modifier) = Column(modifier, Arrangement.spacedBy(8.dp), content = content)
    if (beside) Row(Modifier.semantics(mergeDescendants = true) { }, Arrangement.spacedBy(12.dp)) { Number(digits(number)); Rest(Modifier.weight(1f)) }
    else Column(Modifier.semantics(mergeDescendants = true) { }, Arrangement.spacedBy(8.dp)) { Number(digits(number)); Rest(Modifier.fillMaxWidth()) }
}

/** In large text the words stand under the number, unless the page is wide. */
private val besideNumber: Boolean @Composable @ReadOnlyComposable get() = !large || LocalConfiguration.current.screenWidthDp >= 480

/** The least size of a badge. */
private val badge: Dp @Composable @ReadOnlyComposable get() = with(LocalDensity.current) { maxOf(28.dp, 16.sp.toDp() * 1.5f) }

/** Always a circle: some scripts have higher digits, and then it grows in both directions. */
@Composable private fun Number(text: String, fill: Color = tones.neutral) {
    val least = badge
    Box(Modifier.background(fill, CircleShape).layout { part, room ->
        val digit = part.measure(room.copy(minWidth = 0, minHeight = 0)); val side = maxOf(least.roundToPx(), digit.width, digit.height)
        layout(side, side) { digit.place((side - digit.width) / 2, (side - digit.height) / 2) }
    }) { Text(text, style = Type.button, color = tones.ink) }
}

/** A piece of Android's own page: plain, without a colour of ours. It is only to look at. */
@Composable private fun Drawn(two: Boolean = false, content: @Composable ColumnScope.() -> Unit) = Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(tones.canvas)
    .border(1.dp, tones.hairline, RoundedCornerShape(16.dp)).heightIn(min = 72.dp), if (two) Arrangement.Top else Arrangement.Center, content = content)

/** A row as the phone draws it. [square] is the shape of the app's icon there, null is a row without one, and [first] the big one on top. */
@Composable private fun PhoneRow(name: String, value: String? = null, square: Boolean? = null, first: Boolean = false, grey: Boolean = false, opens: Boolean = false, end: (@Composable () -> Unit)? = null) {
    val t = tones
    val muted = if (grey && Tones.contrast(t.edge, t.panel) >= 4.5) t.edge else t.second
    Row(Modifier.fillMaxWidth().then(if (first) Modifier.padding(6.dp).background(t.neutral, RoundedCornerShape(12.dp)).padding(horizontal = 10.dp, vertical = 8.dp)
        else Modifier.padding(horizontal = if (large) 8.dp else 16.dp, vertical = 8.dp)),
        Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
        if (square != null && !large) Box((if (square) RoundedCornerShape(10.dp) else CircleShape).let { Modifier.size(32.dp).background(Tones.deep, it).border(1.dp, if (t.dark) t.edge else Tones.deep, it) },
            Alignment.Center) { Bars(if (grey) t.edge else Tones.lime, Modifier.size(19.dp)) }
        Column(Modifier.weight(1f)) {
            Text(name.soft(), style = Type.body.copy(fontWeight = FontWeight.Medium), color = if (grey) muted else t.ink)
            value?.let { Text(it, style = Type.small, color = muted) }
            if (large) end?.invoke()
        }
        if (!large) end?.invoke()
        if (opens) Sign(R.drawable.s_chevron, size = 20.dp)
    }
}

/** The phone's own switch. */
@Composable private fun Slide(on: Boolean) {
    val t = tones
    Box(Modifier.size(44.dp, 26.dp).background(if (on) t.second else Color.Transparent, CircleShape).border(2.dp, if (on) t.second else t.edge, CircleShape).padding(if (on) 4.dp else 6.dp),
        if (on) Alignment.CenterEnd else Alignment.CenterStart) { Box(Modifier.fillMaxHeight().aspectRatio(1f).background(if (on) t.panel else t.edge, CircleShape)) }
}

@Composable private fun Ringed(content: @Composable () -> Unit) = Box(Modifier.border(2.dp, tones.ink, CircleShape).padding(5.dp)) { content() }

/** Back, and nothing is on. It asks what the person saw, because the app has no way to know. */
@Composable internal fun Setup.StillOff(open: () -> Unit, grey: () -> Unit) {
    var opened by rememberSaveable { mutableIntStateOf(0) }
    Step(words(S.setup_off), gap = 12.dp, bottom = { Press(words(S.setup_try_again), Kind.MAIN, click = open) }) {
        Group(words(S.setup_off_what))
        fun row(@StringRes name: Int, @StringRes text: Int): @Composable () -> Unit = { Answer(words(name), words(text), opened == name) { opened = if (opened == name) 0 else name } }
        Rows(if (canBlock) ({ Line(words(S.setup_off_grey), words(S.setup_off_grey_said), open = grey) }) else null,
            row(S.setup_off_lost, S.setup_off_lost_do), row(S.setup_off_deny, S.setup_off_deny_do), row(S.setup_off_else, S.setup_off_else_do), signs = false)
    }
}

/** A row that opens its answer in place. */
@Composable internal fun Answer(name: String, text: String, open: Boolean, change: () -> Unit) = Fold(name, open, change) {
    Body(text, Modifier.padding(start = 16.dp, end = 16.dp, bottom = 16.dp).semantics { liveRegion = LiveRegionMode.Polite })
}

private val foldEdge: Dp @Composable @ReadOnlyComposable get() = if (LocalConfiguration.current.screenWidthDp < 360) 8.dp else 16.dp

@Composable internal fun Fold(name: String, open: Boolean, change: () -> Unit, modifier: Modifier = Modifier, sign: Int? = null,
    below: (@Composable () -> Unit)? = null, content: @Composable ColumnScope.() -> Unit) = Column(Modifier.fillMaxWidth()) {
    Row(modifier.fillMaxWidth().keyFrame().clickable(role = Role.Button, onClick = change).semantics { if (open) collapse { change(); true } else expand { change(); true } }
        .heightIn(min = if (below == null) 56.dp else 72.dp).padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = besideFirst(Type.row)) {
        if (sign != null && !large) Sign(sign, modifier = Modifier.padding(end = 16.dp))
        Column(Modifier.weight(1f)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(name, Modifier.weight(1f), style = Type.row, color = tones.ink)
                Sign(R.drawable.s_down, size = 20.dp, modifier = Modifier.padding(start = 8.dp).rotate(if (open) 180f else 0f))
            }
            below?.invoke()
        }
    }
    if (open) content()
}

/** The first two steps past the block, once more. */
private val repeats = listOf(S.setup_again_grey, S.setup_again_info)

/** Past Android's block, one thing at a time. Where there is little room only the step of now is there, with its button right below.
 * [returned]: they have been in Android for this step already. */
@Composable internal fun Setup.Blocked(at: At, open: () -> Unit, @StringRes first: Int = 0, returned: Boolean = false, go: (At) -> Unit) {
    // Then their answer is the green button, or they go there again and again. It only changes once they are here again: a double tap must not hit it.
    var been by rememberSaveable { mutableStateOf(returned) }
    DisposableEffect(at.away) { onDispose { if (at.away) been = true } }
    val now = at.help.ordinal - Help.TRY.ordinal
    // Where the grey row is only matters while it is to be tapped.
    val steps = listOf((if (now > 0) S.setup_blocked_1 else if (samsungPhone) S.setup_galaxy_1 else S.setup_blocked_1_list) to S.setup_blocked_1_more, S.setup_blocked_2 to S.setup_blocked_2_more,
        S.setup_blocked_3 to if (samsungPhone) S.setup_galaxy_path else S.setup_blocked_path)
    fun once(more: Int) { go(at.copy(help = Help.entries[Help.TRY.ordinal + more])) }
    // It shows the grey switch of the first step.
    val example = at.help == Help.TRY
    val lost = at.again && at.help == Help.TRY
    val why = words(if (samsungPhone) S.setup_galaxy_blocked_why else S.setup_blocked_why)
    val beside = wide
    // On a narrow phone the completed cards can push even the current instruction below the button.
    val folds = compact || !tall || LocalConfiguration.current.screenWidthDp < 360 || !roomy && !beside
    val last = folds && at.help == Help.AGAIN
    var opened by rememberSaveable { mutableIntStateOf(first) }
    val drawing: @Composable ColumnScope.() -> Unit = {
        Card(Modifier.semantics(mergeDescendants = true) { }) { Example(words(S.setup_blocked_like)); Grey() }
    }
    val later: @Composable ColumnScope.() -> Unit = {
        fun change(name: Int) = { opened = if (opened == name) 0 else name }
        if (last) Body(words(S.setup_blocked_trust))
        val again = (0 until now).map<Int, @Composable () -> Unit> { i -> { Line(words(repeats[i]), opens = false, end = { Sign(R.drawable.s_repeat, size = 20.dp) }) { once(i) } } }
        Rows(*again.toTypedArray(), { Answer(words(S.setup_why), why, opened == S.setup_why, change(S.setup_why)) }, if (beside || !example) null else ({
            Fold(words(S.setup_see_example), opened == S.setup_see_example, change(S.setup_see_example)) {
                Column(Modifier.padding(start = foldEdge, end = foldEdge, bottom = 16.dp).semantics(mergeDescendants = true) { }, Arrangement.spacedBy(12.dp)) {
                    Body(words(S.setup_blocked_like)); Grey()
                }
            }
        }), signs = false)
    }
    val main: @Composable ColumnScope.() -> Unit = {
        Press(words(if (at.help == Help.INFO) S.setup_open_info else if (samsungPhone) S.setup_galaxy_open else S.setup_open_access), if (been && !last) Kind.OTHER else Kind.MAIN, side = if (large) 8.dp else 20.dp, click = open)
    }
    // In the first two steps there is something to be read before one leaves, so nothing overtakes it.
    Step(words(S.setup_blocked, now + 1, steps.size), focusTitle = true, main = main.takeIf { last }, bottom = {
        if (!last && !been) main()
        if (at.help == Help.AGAIN) Press(words(S.setup_blocked_still)) { go(at.grey()) }
        else Press(words(if (at.help == Help.TRY) S.setup_blocked_saw else S.setup_blocked_allowed), if (been) Kind.MAIN else Kind.OTHER) { go(at.seen()) }
        if (!last && been) main()
        if (at.help == Help.INFO) Press(words(S.setup_blocked_menu), Kind.PLAIN) { go(at.missingMenu()) }
        if (lost) Press(words(S.setup_blocked_typing), Kind.PLAIN, click = leave)
    }, drawing = if (!example || folds && !beside) null else drawing, later = if (folds) later else null) {
        if (last) Stage(now, now, steps[now].second, null) { }
        else if (folds) Stage(now, now, steps[now].first, steps[now].second) { }
        else Column(verticalArrangement = Arrangement.spacedBy(8.dp)) { steps.forEachIndexed { i, (what, more) -> Stage(i, now, what, more) { once(i) } } }
        if (!last) Body(when { lost -> words(S.setup_blocked_again); folds -> words(S.setup_blocked_trust); else -> why })
    }
}

/** The grey row, as the two kinds of Android show it. */
@Composable private fun Grey() = Column(Modifier.fillMaxWidth().border(1.dp, tones.hairline, RoundedCornerShape(16.dp))) {
    PhoneRow(words(S.setup_see_name), words(S.setup_blocked_restricted), square = samsungPhone, grey = true)
    Row(Modifier.padding(horizontal = 16.dp), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
        val line = Modifier.weight(1f).height(1.dp).background(tones.hairline)
        Box(line); Text(words(S.setup_blocked_or), style = Type.small, color = tones.second); Box(line)
    }
    PhoneRow(words(S.setup_see_name), words(S.setup_see_off), square = samsungPhone, grey = true)
}

/** Step [i] of the three while [now] is the one to do. What is done can be done once more: the text of the second step sends some people back. */
@Composable private fun Stage(i: Int, now: Int, @StringRes what: Int, @StringRes more: Int?, once: () -> Unit) {
    val state = words(if (i < now) S.setup_step_done else if (i == now) S.setup_step_now else S.setup_step_next)
    val press = if (i < now) Modifier.clip(cardShape).keyFrame(cardShape).clickable(onClickLabel = words(repeats[i]), role = Role.Button, onClick = once) else Modifier
    Card(press.semantics(mergeDescendants = true) { stateDescription = state; selected = i == now }, chosen = i == now) {
        @Composable fun Instruction(modifier: Modifier) = Column(modifier, Arrangement.spacedBy(4.dp)) {
            Text(rich(what), Modifier.padding(top = 2.dp), style = Type.body.copy(fontWeight = if (i == now) FontWeight.Medium else null),
                color = if (i == now) tones.ink else tones.second)
            if (i == now && more != null) Text(rich(more), style = Type.body, color = tones.second)
            if (i == now && i == repeats.size) Body(thenBack())
        }
        val beside = besideNumber
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            if (i < now) Box(Modifier.size(badge), Alignment.Center) { Sign(R.drawable.s_check, tones.green) } else Number(digits(i + 1), if (i == now) tones.panel else tones.neutral)
            if (beside) Instruction(Modifier.weight(1f)) else Spacer(Modifier.weight(1f))
            if (i < now) Sign(R.drawable.s_repeat, size = 20.dp, modifier = Modifier.padding(top = 4.dp).size(20.dp))
        }
        if (!beside) Instruction(Modifier.fillMaxWidth())
    }
}

/** The moment it is on. The bubble in the picture is the real one: it stands over this page. */
@Composable internal fun Setup.Connected(scroll: ScrollState = rememberScrollState()) = Step(null, ended = true, scroll = scroll, bottom = { Press(words(S.setup_continue), Kind.MAIN, click = next) }) {
    val there = bubbleThere(ui)
    Column(Modifier.fillMaxWidth().padding(top = 32.dp), Arrangement.spacedBy(8.dp), Alignment.CenterHorizontally) {
        Box(Modifier.fillMaxWidth().padding(bottom = 16.dp), Alignment.Center) { if (tall) LivingBars(); Tick(88.dp) }
        Text(words(S.setup_connected), Modifier.semantics { heading(); liveRegion = LiveRegionMode.Polite }, style = if (large && LocalConfiguration.current.screenWidthDp < 320) Type.group else Type.page, color = tones.ink, textAlign = TextAlign.Center)
        if (there) Text(words(S.setup_connected_bubble), Modifier.widthIn(max = if (large) 600.dp else 300.dp), style = Type.said, color = tones.second, textAlign = TextAlign.Center)
    }
    if (there) Landing(ui, scroll)
}
