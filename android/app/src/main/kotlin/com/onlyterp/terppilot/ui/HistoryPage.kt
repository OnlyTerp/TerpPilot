package com.onlyterp.terppilot.ui

import androidx.compose.foundation.*
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.*
import androidx.compose.foundation.shape.CornerSize
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.key.*
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.drawOutline
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.onlyterp.terppilot.R.drawable as D
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.*
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.time.temporal.ChronoUnit
import java.util.Date
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import terp.core.History
import terp.core.History.Entry as Request
import terp.core.Line
import terp.core.MemoryStore
import terp.core.Settings.BrainKind
import terp.core.Status
import terp.core.Store
import terp.core.Trouble

/** A null list means unreadable. Delay the loading message so short reads don’t flash. */
@Composable internal fun <T> readList(ui: Pages, title: String, damaged: (@Composable () -> Unit)? = null, read: () -> List<T>?): List<T>? {
    val view by ui.app.session.view.collectAsState()
    var waiting by remember { mutableStateOf(false) }
    val result by produceState<Result<List<T>?>?>(null, ui.refresh, view.mode) {
        value = withContext(Dispatchers.IO) { runCatching(read) }
    }
    if (result == null) {
        LaunchedEffect(Unit) { delay(300); waiting = true }
        Sheet(ui, title) { if (waiting) Body(words(S.lists_reading), Modifier.semantics { liveRegion = LiveRegionMode.Polite }) }
    } else if (result!!.getOrNull() == null) {
        if (damaged != null) damaged() else Sheet(ui, title) { ReadFailure(ui) }
    }
    return result?.getOrNull()
}

@Composable internal fun ReadFailure(ui: Pages) =
    Notice(words(S.lists_broken), button = words(S.lists_retry), failed = true) { ui.refresh++ }

/** Only the file of the history itself: broken settings or a full disk are no reason to delete anything. */
internal fun historyLost(store: Store): Boolean = synchronized(store) {
    val copy = MemoryStore()
    try {
        store.read("history")?.let { copy.write("history", it) }
        History(copy).read()
        false
    } catch (_: Trouble) { true }
}

/** Only after the person confirmed it, and only if it still can’t be read. */
internal fun deleteLost(store: Store): Boolean = synchronized(store) { historyLost(store).also { if (it) store.delete("history") } }

/** Trying again comes first. Only if that did not help there is a way to start anew. */
@Composable internal fun HistoryFailure(ui: Pages, gone: () -> Unit = { ui.done() }, again: () -> Unit = { ui.refresh++ }) {
    var tried by rotating("historyTried") { mutableStateOf(false) }
    HistoryTrouble(ui, tried, gone) { tried = true; again() }
}

@Composable internal fun HistoryTrouble(ui: Pages, tried: Boolean, gone: () -> Unit, again: () -> Unit) {
    var deleting by rotating("historyDelete") { mutableStateOf(false) }
    val lost by produceState(false, tried, ui.refresh) { value = tried && withContext(Dispatchers.IO) { historyLost(ui.app.store) } }
    val changed = words(S.lists_changed)
    Column(Modifier.semantics { liveRegion = LiveRegionMode.Polite }) {
        Notice(words(S.lists_history_broken), words(if (tried) S.lists_history_still else S.lists_history_safe), words(S.lists_retry), failed = true, click = again)
    }
    if (lost) Press(words(S.lists_history_delete), Kind.PLAIN, Modifier.fillMaxWidth().then(returnToButton(deleting))) { deleting = true }
    if (deleting) ListQuestion(words(S.lists_history_confirm), words(S.lists_cancel), words(S.lists_delete), { deleting = false }) {
        deleting = false
        ui.edit(after = gone) { if (!deleteLost(ui.app.store)) throw Trouble(changed) }
    }
}

@Composable internal fun ListQuestion(question: String, keep: String, accept: String, dismiss: () -> Unit, yes: () -> Unit) {
    Dialog(dismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Box(Modifier.onPreviewKeyEvent {
            if (it.key != Key.Escape) false else {
                if (it.type == KeyEventType.KeyUp) dismiss()
                true
            }
        }.safeDrawingPadding().padding(edge()).widthIn(max = 520.dp).verticalScroll(rememberScrollState())) {
            Card(gap = 24.dp) {
                Text(question, questionFocus(), style = Type.group, color = tones.ink)
                Press(keep, click = dismiss)
                Press(accept, Kind.ASK, click = yes)
            }
        }
    }
}

/** A single panel across lazy items, with just the outside corners rounded. */
@Composable internal fun ListRow(index: Int, count: Int, chosen: Boolean = false, signs: Boolean = false, inset: Dp = signInset, content: @Composable () -> Unit) {
    val square = CornerSize(0.dp)
    val top = if (index == 0 || chosen) cardShape.topStart else square
    val bottom = if (index == count - 1 || chosen) cardShape.bottomStart else square
    val shape = cardShape.copy(topStart = top, topEnd = top, bottomStart = bottom, bottomEnd = bottom)
    val t = tones
    Column(Modifier.fillMaxWidth().clip(shape).background(if (chosen) t.chosen else t.panel)
        .then(if (chosen) Modifier.border(if (t.strong) 3.dp else 2.dp, t.green, shape) else Modifier.drawBehind {
            val edge = 1.dp.toPx()
            // Where rows meet, the outline goes on beyond them. The clip above cuts it off there.
            val up = if (index == 0) 0f else 2 * edge
            val down = if (index == count - 1) 0f else 2 * edge
            val outline = shape.createOutline(Size(size.width, size.height + up + down), layoutDirection, this)
            translate(top = -up) { drawOutline(outline, t.hairline, style = Stroke(2 * edge)) }
        })
        .semantics { if (chosen) selected = true }) {
        if (index > 0 && !chosen) Spacer(Modifier.fillMaxWidth().padding(start = if (signs && !large) inset else 16.dp).height(1.dp).background(t.hairline))
        CompositionLocalProvider(LocalFrame provides shape) { content() }
    }
}

internal enum class Filter(val label: Int) { ALL(S.lists_all), DONE(S.lists_done), ASKED(S.lists_asked), NOT_DONE(S.lists_not_done) }

internal fun Request.matches(filter: Filter, text: String): Boolean {
    val done = status == Status.DONE || status == Status.ANSWER
    val fits = when (filter) {
        Filter.ALL -> true
        Filter.DONE -> done
        Filter.ASKED -> status == Status.ASK || status == Status.DECLINED
        Filter.NOT_DONE -> !done && status != Status.ASK
    }
    return fits && (text.isBlank() || said.contains(text, true) || told.contains(text, true) || steps.any { it.contains(text, true) })
}

private fun Request.day(zone: ZoneId) = Instant.ofEpochMilli(at).atZone(zone).toLocalDate()
/** Somebody can have travelled, or slept, since the page was drawn. */
@Composable private fun zone(ui: Pages) = remember(ui.refresh) { ZoneId.systemDefault() }
internal fun untilMidnight(now: Instant, zone: ZoneId) = now.until(now.atZone(zone).toLocalDate().plusDays(1).atStartOfDay(zone), ChronoUnit.MILLIS)

/** It changes at midnight too, for the list and for what is open beside it. */
@Composable private fun today(ui: Pages): LocalDate {
    val zone = zone(ui)
    var today by remember(ui.refresh) { mutableStateOf(LocalDate.now(zone)) }
    LaunchedEffect(today, zone) {
        while (LocalDate.now(zone) == today) delay(untilMidnight(Instant.now(), zone).coerceAtLeast(100))
        today = LocalDate.now(zone)
    }
    return today
}
private val Request.clock: String @Composable get() = android.text.format.DateFormat.getTimeFormat(LocalContext.current).format(Date(at))
@Composable private fun day(date: LocalDate, today: LocalDate) = when (date) {
    today -> words(S.lists_today)
    today.minusDays(1) -> words(S.lists_yesterday)
    else -> date.format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM).withLocale(LocalConfiguration.current.locales[0]))
}

@Composable private fun OutcomeLine(entry: Request, detail: Boolean = false) {
    val (label, sign, color) = when (entry.status) {
        Status.DONE -> Triple(S.lists_done, D.s_check, tones.green)
        Status.ANSWER -> Triple(S.lists_answer, D.s_check, tones.green)
        Status.ASK -> Triple(S.lists_asked, D.s_help, tones.ask)
        Status.DECLINED -> Triple(S.lists_declined, D.s_close, tones.second)
        Status.STOPPED -> Triple(S.lists_stopped, D.s_stop, tones.second)
        Status.UNPROVEN -> Triple(S.lists_unproven, D.s_warn, tones.ask)
        Status.FAIL, Status.ERROR -> Triple(S.lists_fail, D.s_error, tones.failed)
    }
    val time = Type.small.copy(fontFeatureSettings = "tnum")
    val ruler = rememberTextMeasurer()
    BoxWithConstraints {
        val signs = if (large) 66.dp else if (roomy) 44.dp else 55.dp
        val beside = with(LocalDensity.current) { (ruler.measure(words(label), Type.button).size.width + ruler.measure(entry.clock, time).size.width).toDp() } + signs + 26.dp <= maxWidth
        Column {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Sign(sign, color)
                Column(Modifier.weight(1f)) {
                    Text(words(label), style = Type.button, color = color)
                    if (!detail && !beside) Text(entry.clock, style = time, color = tones.second)
                }
                if (!detail) {
                    if (beside) Text(entry.clock, style = time, color = tones.second)
                    Sign(D.s_chevron, size = 20.dp)
                }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
// This only offers navigation. A past answer must never change the private list.
internal fun Request.accessHelp(local: String): Boolean = status == Status.FAIL && (
    told.startsWith(local) || told.startsWith(Line.Key.PRIVATE_STAY_OUT.english) ||
        told.contains(" is marked private", ignoreCase = true)
)

@Composable private fun AccessHelp(ui: Pages, entry: Request) {
    if (entry.accessHelp(ui.app.says(Line(Line.Key.PRIVATE_STAY_OUT)))) {
        Press(words(S.access_name), Kind.PLAIN, sign = D.s_lock) { ui.open(Page.Private) }
    }
}

@Composable internal fun HistoryPage(ui: Pages) {
    val title = words(S.lists_history)
    val entries = readList(ui, title, { Sheet(ui, title) { HistoryFailure(ui) } }) { ui.app.history.read() } ?: return
    val open = ui.place.takeIf { it.page == Page.Request }?.what?.toLongOrNull()
    var search by rememberSaveable { mutableStateOf("") }
    var filter by rememberSaveable { mutableStateOf(Filter.ALL) }
    var menu by rotating("historyMenu") { mutableStateOf(ui.ring == "history.clear") }
    var clear by rotating("clear", entries) { mutableStateOf(false) }
    val zone = zone(ui)
    val today = today(ui)
    val hits = remember(entries, search, filter, zone) { entries.filter { it.matches(filter, search.trim()) }.groupBy { it.day(zone) } }
    val repeats = remember(hits) {
        val visible = hits.values.flatten()
        val counts = visible.groupingBy { it.said }.eachCount()
        visible.mapIndexedNotNull { i, entry -> if (counts.getValue(entry.said) > 1) entry.at to (i + 1) else null }.toMap()
    }
    val state = lead(ui, "history.clear", 1)
    // The entry that is open counts, not what the search leaves of the list beside it.
    val there = entries.any { it.at == open }
    LaunchedEffect(open, hits, ui.writing) {
        if (open == null || ui.writing) return@LaunchedEffect
        var index = 2
        for (rows in hits.values) {
            val match = rows.indexOfFirst { it.at == open }
            if (match >= 0) {
                val target = index + 1 + match
                if (state.layoutInfo.visibleItemsInfo.none { it.index == target }) state.scrollToItem(target)
                return@LaunchedEffect
            }
            index += 1 + rows.size
        }
        if (!there) ui.open(Page.History)
    }
    if (entries.isEmpty()) {
        Sheet(ui, title) {
            if (ui.settings.historyDays == 0) Card(Modifier.found(ui, "history.clear")) {
                Sign(D.s_history)
                Text(words(S.lists_off), style = Type.group, color = tones.ink)
                Body(words(S.lists_off_detail))
                Press(words(S.lists_turn_on), Kind.MAIN) { ui.open(Page.Storage) }
            } else {
                Body(words(S.lists_history_empty), Modifier.found(ui, "history.clear"))
                Press(words(S.leaves_ask)) { ui.open(Page.Home) }
            }
        }
        return
    }
    ListSheet(ui, title, end = { RoundPress(D.s_more, words(S.lists_options), Modifier.semantics { if (menu) collapse { menu = false; true } else expand { menu = true; true } }) { menu = !menu } }, state = state) {
        item("search") {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                if (menu) Press(words(S.lists_clear), modifier = Modifier.fillMaxWidth().found(ui, "history.clear").then(returnToButton(clear)), sign = D.s_bin) { clear = true }
                val keyboard = LocalSoftwareKeyboardController.current
                Entry(words(S.lists_search), search, { search = it }, named = search.isNotEmpty(), sign = if (large) null else D.s_search, shape = searchShape,
                    keys = KeyboardOptions(imeAction = ImeAction.Search), actions = KeyboardActions(onSearch = { keyboard?.hide() }))
                val side = if (LocalConfiguration.current.screenWidthDp < 360) 12.dp else 16.dp
                Chips(Modifier.selectableGroup()) {
                    Filter.entries.forEach { choice ->
                        val on = filter == choice
                        Chip(words(choice.label), on = on, choice = true, side = side) { filter = choice }
                    }
                }
                Results(hits.values.sumOf { it.size }, search.isNotBlank() || filter != Filter.ALL)
            }
        }
        if (hits.isEmpty()) item {
            Column(Modifier.padding(top = 24.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Body(words(S.lists_nothing), Modifier.semantics { liveRegion = LiveRegionMode.Polite })
                Press(words(S.lists_clear_search)) { search = ""; filter = Filter.ALL }
            }
        }
        hits.forEach { (date, rows) ->
            item("day$date") { Group(day(date, today), Modifier.padding(top = 12.dp, bottom = 8.dp)) }
            itemsIndexed(rows) { index, entry ->
                ListRow(index, rows.size, open == entry.at) {
                    Column(Modifier.fillMaxWidth().semantics { heading(); if (open == entry.at) selected = true }.keyFrame().clickable(role = Role.Button) {
                        if (open != null) ui.back()
                        ui.open(Page.Request, entry.at.toString())
                    }.padding(16.dp), Arrangement.spacedBy(4.dp)) {
                        key(zone) { OutcomeLine(entry) }
                        val number = repeats[entry.at]
                        val spoken = if (number == null) entry.said else words(S.lists_numbered, number, entry.said)
                        Text(entry.said, Modifier.clearAndSetSemantics { text = androidx.compose.ui.text.AnnotatedString(spoken) }, style = Type.row.own(entry.said), color = tones.ink)
                        if (entry.told.isNotBlank()) Text(entry.told, style = Type.body.own(entry.told), color = tones.second)
                    }
                    AccessHelp(ui, entry)
                }
            }
        }
    }
    if (clear) ListQuestion(words(S.lists_clear_confirm), words(S.lists_keep), words(S.lists_delete), { clear = false }) {
        clear = false; menu = false
        ui.edit(after = { ui.open(Page.History); ui.done() }) { ui.app.history.clear() }
    }
}

@Composable internal fun RequestPage(ui: Pages, at: String) {
    val title = words(S.lists_details)
    val entries = readList(ui, title, { Sheet(ui, title) { HistoryFailure(ui) } }) { ui.app.history.read() } ?: return
    val entry = entries.singleOrNull { it.at == at.toLongOrNull() }
    if (entry == null) {
        LaunchedEffect(ui.writing) { if (!ui.writing) ui.open(Page.History) }
        return
    }
    val deleted = words(S.lists_deleted)
    val changed = words(S.lists_changed)
    Sheet(ui, title) {
        FactLines(words(S.lists_when, day(entry.day(zone(ui)), today(ui)), entry.clock))
        Text(entry.said, Modifier.semantics { heading() }, style = Type.group.own(entry.said), color = tones.ink)
        if (entry.steps.isNotEmpty()) Card {
            Text(words(S.lists_steps), Modifier.semantics { heading() }, style = Type.group, color = tones.ink)
            entry.steps.forEachIndexed { index, step ->
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    if (entry.status == Status.DONE) Sign(D.s_check, tones.green)
                    Body(if (entry.status == Status.DONE) level(step) else words(S.lists_numbered, index + 1, level(step)), color = tones.ink)
                }
            }
        }
        Column {
            OutcomeLine(entry, detail = true)
            if (entry.told.isNotBlank() && (entry.status != Status.DONE || entry.told != entry.steps.lastOrNull())) Text(entry.told, style = Type.body.own(entry.told), color = tones.second)
            if (entry.brain.isNotBlank()) Body(entry.brain)
        }
        AccessHelp(ui, entry)
        if (ui.settings.brain == BrainKind.NONE && entry.told == ui.app.says(Line(Line.Key.CHOOSE_BRAIN))) Press(words(S.leaves_choose)) { ui.open(Page.Thinking) }
        Press(words(S.lists_again)) { ui.open(Page.Home, entry.said) }
        Press(words(S.lists_delete_one), Kind.PLAIN) {
            ui.edit(after = {
                ui.open(Page.History)
                ui.show(deleted, current = {
                    val now = System.currentTimeMillis()
                    entry.at in (now - history.days * 86_400_000L + 1)..now &&
                        history.read()?.let { list -> list.size < 500 && list.none { it.at == entry.at } } == true
                }, gone = true) {
                    edit(stops = false) { if (!app.history.restore(entry)) throw Trouble(changed) }
                }
            }) { if (!ui.app.history.remove(entry)) throw Trouble(changed) }
        }
    }
}
