package com.onlyterp.terppilot.ui

import androidx.activity.compose.BackHandler
import androidx.activity.compose.LocalOnBackPressedDispatcherOwner
import androidx.annotation.DrawableRes
import androidx.compose.ui.platform.LocalInputModeManager
import androidx.compose.ui.input.InputMode
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.scrollBy
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.*
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.composed
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.LayoutCoordinates
import androidx.compose.ui.layout.SubcomposeLayout
import androidx.compose.ui.layout.layout
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.widgets.Widgets
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull

/** Alone on the screen, or beside another one on a wide screen. */
internal enum class Pane { ALONE, LIST, DETAIL }
internal val LocalPane = staticCompositionLocalOf { Pane.ALONE }

/** Below 400 of height the way to the four places stands in the title row. A row of its own would take a third of the page. */
internal val LocalMenu = staticCompositionLocalOf { false }

/** How wide a page gets. A low screen has room at its sides only. */
@Composable internal fun broad(): Dp = if (LocalConfiguration.current.screenHeightDp < 480) 720.dp else 600.dp

private class SheetWindow(val scroll: ScrollState) {
    var bounds: LayoutCoordinates? = null
}
private val LocalSheet = staticCompositionLocalOf<SheetWindow?> { null }
/** The page was opened from another page, and did not come up with the app. */
private val LocalOpened = compositionLocalOf { false }

private class Spot(val page: Page, @DrawableRes val sign: Int, val name: Int)
private val spots = listOf(Spot(Page.Home, R.drawable.s_home, S.home), Spot(Page.Routines, R.drawable.s_repeat, S.routines),
    Spot(Page.History, R.drawable.s_history, S.history), Spot(Page.Settings, R.drawable.s_settings, S.settings))

/** One page with the bar below it. On its side the bar stands at the start, and where there is room the list stays beside the page. */
@OptIn(ExperimentalLayoutApi::class)
@Composable internal fun PagesView(ui: Pages, show: @Composable (Place) -> Unit) = BoxWithConstraints(Modifier.fillMaxSize().background(tones.canvas)) {
    val kept = key(ui.freshStart) { rememberSaveableStateHolder() }
    val place = ui.place
    KeepDrafts(ui)
    val text = LocalDensity.current.fontScale
    val typing = WindowInsets.isImeVisible
    val setup = place.page == Page.Setup
    val rail = !setup && !large && (maxWidth >= 840.dp || maxWidth >= 600.dp && maxHeight < 480.dp)
    val two = rail && maxWidth >= 840.dp && text < 1.6f && place.page.place != Page.Home
    val menu = !setup && !rail && LocalConfiguration.current.screenHeightDp < 400 && crowded(spotWidths(), minOf(maxWidth, 600.dp) - 16.dp)
    // Only the first page was not opened from another one.
    val before = remember { arrayOf<Any>(place, false) }
    if (before[0] != place) { before[0] = place; before[1] = true }
    val side = when { !two -> null; place.page.up != null -> place; place.page == Page.Settings -> Place(Page.Thinking); else -> null }
    val way = (ui.trail + listOfNotNull(side?.toString())).distinct()
    val last = remember { arrayOf(way) }
    if (last[0] != way) { opened(last[0], way).forEach(kept::removeState); last[0] = way }
    @Composable fun Body(of: Place, pane: Pane) = CompositionLocalProvider(LocalPane provides pane, LocalOpened provides (before[1] == true)) { kept.SaveableStateProvider(of.toString()) { show(of) } }

    // Take both physical edges once, before dividing the page between the rail, panes and notice.
    val bars = WindowInsets.systemBars.union(WindowInsets.displayCutout)
    CompositionLocalProvider(LocalMenu provides menu) { Row(Modifier.fillMaxSize().windowInsetsPadding(bars)) {
        if (rail) Rail(ui)
        Column(Modifier.weight(1f).fillMaxHeight().then(if (typing && ui.note != null) Modifier.imePadding() else Modifier)) {
            Box(Modifier.weight(1f).fillMaxWidth()) {
                // The page stays behind the menu, out of sight and reach, so that nothing typed there gets lost.
                Box(if (ui.menu) Modifier.clearAndSetSemantics {}.layout { page, room -> page.measure(room); layout(0, 0) {} } else Modifier) { when {
                    side != null -> Row {
                        Box(Modifier.width(360.dp).fillMaxHeight()) { Body(Place(place.page.place), Pane.LIST) }
                        Box(Modifier.width(1.dp).fillMaxHeight().background(tones.hairline))
                        Box(Modifier.weight(1f).fillMaxHeight()) { Body(side, Pane.DETAIL) }
                    }
                    else -> Body(place, Pane.ALONE)
                } }
                if (ui.menu) Menu(ui)
            }
            ui.note?.let { note ->
                Column(Modifier.align(Alignment.CenterHorizontally).then(if (menu || ui.menu || rail || setup) Modifier.windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Bottom)) else Modifier)) {
                    Undo(ui, note)
                }
            }
            // The bar goes while the menu is open. Whoever chose another page doesn't come back to the button.
            val back = key(place.page) { returnToButton(ui.menu) }
            if (!rail && !typing && !setup && !ui.menu && !menu) Bar(ui, back)
        }
    } }
}

/** The pages that start at their top now: what is on the way back and was not before, and a page that was opened once more from another one. Whoever comes back out of a page is where they were.
 * The four places in the bar stay as they were left. */
internal fun opened(before: List<String>, now: List<String>) = if (now == before.take(now.size)) emptyList()
    else now.filter { (it !in before || it == now.last()) && Place.read(it)?.page?.up != null }

/** Whoever uses the keys starts at "Back" on a page that was opened from another page. What they pressed is gone then, and Android would go on with the first thing that is left: "Home" in the bar. */
@Composable private fun beginsHere(): Modifier {
    val opened = LocalOpened.current
    val input = LocalInputModeManager.current
    val focus = remember { FocusRequester() }
    var button by remember { mutableStateOf<LayoutCoordinates?>(null) }
    LaunchedEffect(Unit) {
        if (opened && input.inputMode == InputMode.Keyboard && withTimeoutOrNull(1000) { snapshotFlow { button }.first { it?.isAttached == true } } != null) focus.requestFocus()
    }
    return Modifier.onGloballyPositioned { button = it }.focusRequester(focus)
}

/** Title, content, and what stays at the bottom if at least 320 of the page is left above it. Otherwise it stands at the end of the page.
 * The whole page scrolls as one, except [above], which always stays in sight over it. [top] stands in place of the row with "back" and the title. [most] is how wide it gets. */
@Composable internal fun Sheet(ui: Pages, title: String? = null, end: (@Composable RowScope.() -> Unit)? = null, head: (@Composable ColumnScope.() -> Unit)? = null,
    scroll: ScrollState = rememberScrollState(), gap: Dp = 16.dp, most: Dp = broad(), top: (@Composable ColumnScope.() -> Unit)? = null, above: (@Composable () -> Unit)? = null, bottom: (@Composable ColumnScope.() -> Unit)? = null, content: @Composable ColumnScope.() -> Unit) {
    val pane = LocalPane.current
    val window = remember(scroll) { SheetWindow(scroll) }
    // Beside the list there is nothing to go back to from a page that the list opens. A page inside such a page, like the list of languages, keeps its way back.
    val back = ui.place.page.up != null && pane != Pane.LIST && !(pane == Pane.DETAIL && ui.place.page.up == ui.place.page.place && ui.place.what.isEmpty())
    SubcomposeLayout(Modifier.fillMaxSize().background(tones.canvas).windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal + WindowInsetsSides.Top)).imePadding()) { room ->
        val loose = room.copy(minWidth = 0, minHeight = 0)
        @Composable fun Foot() = Box(Modifier.fillMaxWidth(), Alignment.Center) { Column(Modifier.widthIn(max = 600.dp).padding(horizontal = edge(), vertical = 12.dp), Arrangement.spacedBy(12.dp)) { bottom!!() } }
        val over = above?.let { subcompose("above") { Box(Modifier.fillMaxWidth(), Alignment.TopCenter) { Box(Modifier.widthIn(max = most).fillMaxWidth().padding(horizontal = edge())) { it() } } }.map { it.measure(loose) } }.orEmpty()
        val overHigh = over.maxOfOrNull { it.height } ?: 0
        val foot = bottom?.let { subcompose("foot") { Foot() }.map { it.measure(loose) } }.orEmpty()
        val footHigh = foot.maxOfOrNull { it.height } ?: 0
        val fixed = foot.isNotEmpty() && room.maxHeight - overHigh - footHigh >= 320.dp.roundToPx()
        val page = subcompose("page") {
            Box(Modifier.fillMaxSize().onGloballyPositioned { window.bounds = it }.verticalScroll(scroll), Alignment.TopCenter) {
                Column(Modifier.widthIn(max = most).fillMaxWidth().padding(horizontal = edge()).padding(bottom = if (bottom == null || !fixed) 88.dp else 16.dp), Arrangement.spacedBy(gap)) {
                    if (top != null) top() else SheetTitle(ui, title, back, end)
                    Lost(ui)
                    head?.invoke(this)
                    CompositionLocalProvider(LocalSheet provides window) { content() }
                    if (foot.isNotEmpty() && !fixed) bottom!!()
                }
            }
        }.map { it.measure(Constraints.fixed(room.maxWidth, (room.maxHeight - overHigh - if (fixed) footHigh else 0).coerceAtLeast(0))) }
        layout(room.maxWidth, room.maxHeight) {
            over.forEach { it.place(0, 0) }
            page.forEach { it.place(0, overHigh) }
            if (fixed) foot.forEach { it.place(0, room.maxHeight - footHigh) }
        }
    }
}

@Composable private fun SheetTitle(ui: Pages, title: String?, back: Boolean, end: (@Composable RowScope.() -> Unit)?) {
    if (title == null && !back) return
    val menu = LocalMenu.current && title != null
    @Composable fun Title(modifier: Modifier) = Text(title.orEmpty(), modifier.semantics { heading(); traversalIndex = -1f; if (title != null) paneTitle = title }, style = Type.page, color = tones.ink)
    @Composable fun Whole(word: Boolean, under: Boolean) = Row(Modifier.fillMaxWidth().heightIn(min = 56.dp).padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        if (back) {
            val dispatcher = LocalOnBackPressedDispatcherOwner.current?.onBackPressedDispatcher
            RoundPress(R.drawable.s_back, words(S.back), beginsHere().offset(x = (-12).dp)) {
                if (dispatcher?.hasEnabledCallbacks() == true) dispatcher.onBackPressed() else ui.back()
            }
        }
        if (under) Spacer(Modifier.weight(1f)) else Title(Modifier.weight(1f))
        end?.invoke(this)
        if (menu) MenuPress(ui, word, Modifier.padding(start = 12.dp))
    }
    if (!menu) return Whole(word = false, under = false)
    BoxWithConstraints {
        val ruler = rememberTextMeasurer()
        val line = with(LocalDensity.current) { ruler.measure(title.orEmpty(), Type.page, softWrap = false).size.width.toDp() }
        val room = maxWidth - 12.dp - if (back) 48.dp else 0.dp
        // The word goes before the title wraps. The title goes under the buttons before one of its words breaks.
        val under = end == null && longest(title.orEmpty(), Type.page) > room - 48.dp
        Column { Whole(end == null && (under || line + menuWide() <= room), under); if (under) Title(Modifier) }
    }
}

@Composable internal fun menuWide() = longest(words(S.menu), Type.button) + 68.dp
@Composable internal fun MenuPress(ui: Pages, word: Boolean, modifier: Modifier = Modifier) {
    val name = words(S.menu)
    val here = modifier.then(returnToButton(ui.menu))
    if (word) CompositionLocalProvider(LocalTones provides tones.copy(neutral = tones.panel)) { Press(name, modifier = here, sign = R.drawable.s_menu, high = 48.dp, side = 16.dp) { ui.menu = true } }
    else RoundPress(R.drawable.s_menu, name, here, fill = tones.panel, edge = tones.edge) { ui.menu = true }
}

/** Sheet for a long list. The title, controls and rows scroll together. */
@Composable internal fun ListSheet(ui: Pages, title: String, end: (@Composable RowScope.() -> Unit)? = null,
    state: LazyListState = rememberLazyListState(), arrangement: Arrangement.Vertical = Arrangement.Top, bottomGap: Dp = 88.dp, content: LazyListScope.() -> Unit) {
    val back = ui.place.page.up != null && LocalPane.current != Pane.LIST
    Box(Modifier.fillMaxSize().background(tones.canvas).windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal + WindowInsetsSides.Top))
        .imePadding(), Alignment.TopCenter) {
        LazyColumn(Modifier.widthIn(max = broad()).fillMaxSize(), state, verticalArrangement = arrangement, contentPadding = PaddingValues(start = edge(), end = edge(), bottom = bottomGap)) {
            item("title") {
                SheetTitle(ui, title, back, end)
                Spacer(Modifier.height(16.dp))
            }
            if (ui.lost.isNotEmpty()) item("lost") { Column { Lost(ui); Spacer(Modifier.height(16.dp)) } }
            content()
        }
    }
}

/** The free edge at both sides of a page. */
@Composable internal fun edge(): Dp = LocalConfiguration.current.screenWidthDp.let { if (it < 320) 12.dp else if (it < 600) 20.dp else 24.dp }

/** The place in a long list. A search that leads to [id] starts at row [index], because a list only draws the rows that are on the screen. */
@Composable internal fun lead(ui: Pages, id: String, index: Int): LazyListState {
    val state = rememberLazyListState()
    val on = ui.ring == id
    LaunchedEffect(on) { if (on) state.scrollToItem(index) }
    return state
}

/** The setting [id] of a page, so that a search can lead to it: it scrolls into view and gets a ring for two seconds. [others] lead here too. */
internal fun Modifier.found(ui: Pages, id: String, vararg others: String) = composed {
    val here = remember { BringIntoViewRequester() }
    val focus = remember { FocusRequester() }
    val on = ui.ring == id || ui.ring.isNotEmpty() && ui.ring in others
    val window = LocalSheet.current
    var row by remember(id) { mutableStateOf<LayoutCoordinates?>(null) }
    var reading by remember(id) { mutableStateOf(false) }
    LaunchedEffect(on, row != null) {
        if (on && row != null) {
            delay(60)
            // Prefer the actual switch or button. A read-only explanation needs its own focus target.
            if (!focus.requestFocus()) {
                reading = true
                withFrameNanos { }
                focus.requestFocus()
            }
            // Focus scrolls the control. Fit the whole row as well, including its heading.
            delay(160)
            val box = window?.bounds
            val line = row
            if (box != null && box.isAttached && line != null && line.isAttached) {
                val top = box.localPositionOf(line, Offset.Zero).y
                window.scroll.scrollBy(top - (box.size.height - line.size.height).coerceAtLeast(0) / 2f)
            } else here.bringIntoView()
            delay(2000)
            if (ui.ring == id || ui.ring in others) ui.ring = ""
        }
    }
    bringIntoViewRequester(here).focusRequester(focus)
        .then(if (reading) Modifier.semantics(mergeDescendants = true) {}.keyFrame().focusable() else Modifier)
        .then(if (on) Modifier.onGloballyPositioned { row = it }.border(3.dp, tones.green, RoundedCornerShape(22.dp)) else Modifier)
}

@Composable private fun spotWidths(): List<Dp> {
    val ruler = rememberTextMeasurer()
    return with(LocalDensity.current) { spots.map { ruler.measure(words(it.name), Type.small, softWrap = false).size.width.toDp() + 16.dp } }
}

/** Then one button "Menu" leads to the four places. */
@Composable private fun crowded(wide: List<Dp>, room: Dp) = large || wide.max() > room / spots.size && wide.fold(0.dp) { all, one -> all + maxOf(one, 56.dp) } > room

@Composable private fun Bar(ui: Pages, back: Modifier) {
    BoxWithConstraints(Modifier.fillMaxWidth().background(tones.canvas).windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal + WindowInsetsSides.Bottom)), Alignment.Center) {
        val wide = spotWidths()
        val room = minOf(maxWidth, 600.dp) - 16.dp
        // Four equal places if every word fits. Otherwise a long word gets more of the row than a short one.
        val equal = wide.max() <= room / spots.size
        if (crowded(wide, room)) {
            val small = LocalConfiguration.current.screenHeightDp < 480 && maxWidth > LocalConfiguration.current.screenHeightDp.dp
            if (small) Box(Modifier.widthIn(max = broad()).fillMaxWidth().padding(horizontal = edge(), vertical = 8.dp), Alignment.CenterEnd) {
                CompositionLocalProvider(LocalTones provides tones.copy(neutral = tones.panel)) {
                    Press(words(S.menu), modifier = back.widthIn(min = 176.dp), sign = R.drawable.s_menu) { ui.menu = true }
                }
            } else Press(words(S.menu), modifier = back.fillMaxWidth().padding(horizontal = edge(), vertical = 8.dp), sign = R.drawable.s_menu) { ui.menu = true }
        } else Row(Modifier.widthIn(max = 600.dp).fillMaxWidth().padding(horizontal = 8.dp, vertical = 6.dp).selectableGroup()) {
            spots.forEachIndexed { i, spot -> SpotShape(ui, spot, Modifier.weight(if (equal) 1f else maxOf(wide[i], 56.dp).value)) }
        }
    }
}

/** As wide as its longest word, so that none is broken. */
@Composable private fun Rail(ui: Pages) {
    val ruler = rememberTextMeasurer()
    val widest = with(LocalDensity.current) { spots.maxOf { ruler.measure(words(it.name), Type.small, softWrap = false).size.width }.toDp() }
    Column(Modifier.fillMaxHeight().windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Start + WindowInsetsSides.Vertical)).width(maxOf(88.dp, widest + 28.dp))
        .verticalScroll(rememberScrollState()).padding(horizontal = 4.dp, vertical = 8.dp).selectableGroup(), Arrangement.spacedBy(4.dp)) { for (spot in spots) SpotShape(ui, spot, Modifier.fillMaxWidth()) }
}

@Composable private fun SpotShape(ui: Pages, spot: Spot, modifier: Modifier) {
    val t = tones
    val on = ui.place.page.place == spot.page
    Column(modifier.clip(RoundedCornerShape(18.dp)).background(if (on) t.chosen else Color.Transparent)
        .then(if (on && t.strong) Modifier.border(3.dp, t.green, RoundedCornerShape(18.dp)) else Modifier).keyFrame(RoundedCornerShape(18.dp)).selectable(on, role = Role.Tab) { ui.open(spot.page) }
        .heightIn(min = 56.dp).padding(vertical = 6.dp, horizontal = 4.dp), Arrangement.Center, Alignment.CenterHorizontally) {
        Sign(spot.sign, if (on) t.green else t.second)
        Text(words(spot.name), style = Type.small, color = if (on) t.ink else t.second, textAlign = TextAlign.Center)
    }
}

/** For large text: the same four places under each other. */
@Composable private fun Menu(ui: Pages) = Column(Modifier.fillMaxSize().background(tones.canvas).safeDrawingPadding().verticalScroll(rememberScrollState()).padding(edge()), Arrangement.spacedBy(16.dp)) {
    val here = ui.place.page.place
    val title = words(S.menu)
    val focus = LocalFocusManager.current
    LaunchedEffect(Unit) { focus.clearFocus() }
    // Above the one of the page behind it.
    BackHandler { ui.menu = false }
    Text(title, Modifier.semantics { heading(); paneTitle = title }, style = Type.page, color = tones.ink)
    Rows(*spots.map<Spot, @Composable () -> Unit> { spot -> {
        Line(words(spot.name), modifier = Modifier.semantics { selected = spot.page == here }, end = { if (spot.page == here) Sign(R.drawable.s_check, tones.green) }) { ui.open(spot.page) }
    } }.toTypedArray(), signs = false)
    Press(words(S.close), sign = R.drawable.s_close) { ui.menu = false }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable private fun Undo(ui: Pages, note: Note) {
    LaunchedEffect(note, ui.refresh) {
        delay(note.left)
        if (ui.note === note) ui.note = null
    }
    var ready by remember(note) { mutableStateOf(note.current == null) }
    note.current?.let { current ->
        // A request, a change of settings or a widget removed from Home can overtake the notice.
        val revision by Widgets.revision.collectAsState()
        LaunchedEffect(note, ui.refresh, ui.decided, revision) {
            val valid = withContext(Dispatchers.IO) { runCatching { current(ui.app) }.getOrDefault(false) }
            if (valid) ready = true else if (ui.note === note) ui.note = null
        }
    }
    if (!ready) return
    // The same by day and by night, so that it is never taken for a part of the page.
    val t = Tones.night
    val shape = RoundedCornerShape(16.dp)
    val height = LocalConfiguration.current.screenHeightDp.dp
    val width = if (height < 400.dp) Modifier else Modifier.widthIn(max = 600.dp)
    FlowRow(width.fillMaxWidth().heightIn(max = height / 2).verticalScroll(rememberScrollState()).padding(horizontal = edge(), vertical = 8.dp)
        .clip(shape).background(t.canvas).border(1.dp, if (note.failed) t.failed else t.edge, shape)
        .heightIn(min = 56.dp).padding(4.dp), Arrangement.SpaceBetween, Arrangement.Center, itemVerticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.keyFrame().clickable(role = Role.Button, onClickLabel = words(S.close)) { if (ui.note === note) ui.note = null }
            .sizeIn(minWidth = 48.dp, minHeight = 48.dp).semantics { liveRegion = LiveRegionMode.Polite }.padding(horizontal = 12.dp), contentAlignment = Alignment.CenterStart) {
            Text(note.text, style = Type.body, color = if (note.failed) t.failed else t.ink)
        }
        if (note.undo != null) {
            var gone by remember(note) { mutableStateOf(note.gone) }
            val here = landsHere(gone) { gone = false }
            CompositionLocalProvider(LocalTones provides t) { Press(note.undoLabel ?: words(S.undo), Kind.PLAIN, here, side = 12.dp) { ui.takeBack(note) } }
        }
    }
}
