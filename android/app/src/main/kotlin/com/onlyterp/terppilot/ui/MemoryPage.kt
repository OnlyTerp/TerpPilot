package com.onlyterp.terppilot.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.text.style.LineBreak
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.R.drawable as D
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.R.plurals as P
import com.onlyterp.terppilot.kit.*
import kotlinx.coroutines.*
import terp.core.History
import terp.core.MemoryStore
import terp.core.Notes
import terp.core.Store
import terp.core.Trouble

internal data class Shorter(val from: Int, val days: Int, val count: Int)

// Run the same expiry rules as a real change, without even cleaning up the original file.
internal fun shortens(store: Store, days: Int, now: Long): Shorter? = synchronized(store) {
    val copy = MemoryStore()
    for (file in listOf("history", "settings")) store.read(file)?.let { copy.write(file, it) }
    val history = History(copy) { now }
    val from = history.days
    val current = history.all
    // History returns an empty list on damage. Never mistake an unreadable file for zero entries.
    if (current.isEmpty() && copy.read("history")?.trim()?.let { it != "[]" } == true) return null
    history.days = days
    Shorter(from, days, current.size - history.all.size)
}

internal fun shorten(store: Store, plan: Shorter, now: Long): Boolean = synchronized(store) {
    if (plan != shortens(store, plan.days, now)) return false
    History(store) { now }.days = plan.days
    true
}

@Composable internal fun StoragePage(ui: Pages) {
    val current = ui.settings.historyDays
    val scope = rememberCoroutineScope()
    val changed = words(S.leaves_changed)
    val stale = words(S.leaves_changed_again)
    var reading by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf<Int?>(null) }
    var pending by rotating("shorten") { mutableStateOf<Shorter?>(null) }
    fun choose(days: Int) {
        if (ui.writing || reading) return
        if (failed != days) failed = null
        ui.note = null
        if (days >= ui.settings.historyDays) {
            val previous = ui.settings.historyDays
            if (days != previous) ui.edit(after = { ui.show(changed, current = { history.days == days }) { shortenHistory(previous) } }) { ui.app.history.days = days }
            return
        }
        reading = true
        scope.launch {
            pending = withContext(Dispatchers.IO) {
                try { shortens(ui.app.store, days, System.currentTimeMillis()) } catch (_: Trouble) { null }
            }
            reading = false
            failed = days.takeIf { pending == null }
        }
    }
    SideEffect { ui.shortenHistory = ::choose }
    val some by produceState(false, ui.refresh) { value = withContext(Dispatchers.IO) { ui.app.history.all.isNotEmpty() } }
    var clear by rotating("clear") { mutableStateOf(false) }
    val plan = pending?.takeIf { it.from == current }
    val back = listOf(0, 1, 7, 30).associateWith { returnToButton(plan?.days == it) }
    BackHandler(plan != null) { if (!ui.writing) pending = null }
    Sheet(ui, words(S.leaves_storage), scroll = key(plan) { rememberScrollState() }) {
        if (plan != null) {
            HistoryQuestion(plan, { pending = null }) {
                ui.edit(after = { pending = null; ui.show(changed) }) {
                    if (!shorten(ui.app.store, plan, System.currentTimeMillis())) {
                        scope.launch { pending = null }
                        throw Trouble(stale)
                    }
                }
            }
        } else {
            Group(words(S.leaves_keep))
            Column(Modifier.found(ui, "storage.keep").selectableGroup()) {
                Rows({ ChoiceLine(words(S.leaves_off), current == 0, modifier = back.getValue(0)) { choose(0) } },
                    { ChoiceLine(words(S.leaves_day), current == 1, modifier = back.getValue(1)) { choose(1) } },
                    { ChoiceLine(words(S.leaves_week), current == 7, modifier = back.getValue(7)) { choose(7) } },
                    { ChoiceLine(pluralStringResource(P.leaves_days, 30, 30), current == 30, modifier = back.getValue(30)) { choose(30) } }, signs = false)
            }
            if (reading) ReadingNotes()
            failed?.let { days -> HistoryFailure(ui, gone = { failed = null; ui.done() }) { choose(days) } }
            // "Off" would delete it too, but keep nothing from then on.
            if (some) Press(words(S.lists_clear), modifier = Modifier.fillMaxWidth().then(returnToButton(clear)), sign = D.s_bin) { clear = true }
            Body(words(S.leaves_limit))
            Body(words(S.leaves_shorter))
            if (current > 0) Body(words(S.leaves_cleanup))
            Body(words(S.leaves_recent))
            Body(words(S.leaves_backup))
        }
    }
    if (clear) ListQuestion(words(S.lists_clear_confirm), words(S.lists_keep), words(S.lists_delete), { clear = false }) {
        clear = false
        ui.edit(after = { ui.done() }) { ui.app.history.clear() }
    }
}

@Composable internal fun HistoryQuestion(plan: Shorter, keep: () -> Unit, delete: () -> Unit) {
    val question = when {
        plan.count == 0 -> words(when (plan.days) { 0 -> S.leaves_zero_off; 1 -> S.leaves_zero_day; 7 -> S.leaves_zero_week; else -> S.leaves_zero_month })
        else -> pluralStringResource(when (plan.days) {
            0 -> P.leaves_remove_all
            1 -> P.leaves_remove_day
            7 -> P.leaves_remove_week
            else -> P.leaves_remove_month
        }, plan.count, plan.count)
    }
    ConfirmRemoval(question, if (plan.count == 0) S.leaves_cancel else S.leaves_keep_them, if (plan.count == 0) S.leaves_apply else S.leaves_delete, keep, delete)
}

@Composable private fun ReadingNotes() {
    var show by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { delay(300); show = true }
    if (show) Body(words(S.leaves_reading), Modifier.semantics { liveRegion = LiveRegionMode.Polite })
}

@Composable private fun Unreadable(retry: () -> Unit) {
    Column(Modifier.semantics { liveRegion = LiveRegionMode.Polite }) {
        Notice(words(S.leaves_unreadable), button = words(S.leaves_again), failed = true, click = retry)
    }
}

@Composable private fun ConfirmRemoval(question: String, no: Int, yes: Int, keep: () -> Unit, remove: () -> Unit, more: String? = null) {
    Column {
        Notice(question, more, titleModifier = questionFocus(), more = {
            Column(Modifier.padding(bottom = 10.dp), Arrangement.spacedBy(24.dp)) {
                Press(words(no), high = 48.dp, click = keep)
                Press(words(yes), Kind.ASK, high = 48.dp, click = remove)
            }
        })
    }
}

internal sealed interface SavedNotes {
    data object Loading : SavedNotes
    data object Failed : SavedNotes
    data object Damaged : SavedNotes
    data class Ready(val notes: List<String>) : SavedNotes
}

internal fun readNotes(store: Store): SavedNotes = synchronized(store) {
    try {
        store.read("notes") ?: return SavedNotes.Ready(emptyList())
        val notes = Notes(store)
        if (notes.damaged) SavedNotes.Damaged else SavedNotes.Ready(notes.all)
    } catch (_: Trouble) { SavedNotes.Failed }
}

// Re-adding a note at the end could change which notes go to the brain. Restore its exact place.
internal class Forgotten(private val store: Store, private val before: String, private val after: String?, private val changed: String) : () -> Unit {
    fun current() = synchronized(store) { store.read("notes") == after }
    override fun invoke() = synchronized(store) {
        if (!current()) throw Trouble(changed)
        store.write("notes", before)
    }
}

internal fun forget(store: Store, note: String, changed: String): Forgotten = synchronized(store) {
    val before = store.read("notes") ?: throw Trouble(changed)
    if (!Notes(store).remove(note)) throw Trouble(changed)
    Forgotten(store, before, store.read("notes"), changed)
}

internal fun forgetAll(store: Store, shown: SavedNotes, changed: String) = synchronized(store) {
    if (shown != readNotes(store)) throw Trouble(changed)
    when (shown) {
        SavedNotes.Damaged -> Notes(store).startAgain()
        is SavedNotes.Ready -> store.delete("notes")
        else -> throw Trouble(changed)
    }
}

@Composable internal fun MemoryPage(ui: Pages) {
    val view by ui.app.session.view.collectAsState()
    val saved = produceState<SavedNotes>(SavedNotes.Loading, ui.refresh, view.mode) {
        value = withContext(Dispatchers.IO) { readNotes(ui.app.store) }
    }.value
    val changed = words(S.leaves_notes_changed)
    val removed = words(S.leaves_forgot)
    val cleared = words(S.leaves_cleared)
    var confirm by if (saved == SavedNotes.Loading) remember { mutableStateOf(false) } else rotating("forget", saved) { mutableStateOf(false) }
    BackHandler(confirm) { if (!ui.writing) confirm = false }
    MemorySheet(ui, saved, confirm, ask = { ui.note = null; confirm = it }, clear = {
        ui.edit(after = { confirm = false; ui.show(cleared) }) { forgetAll(ui.app.store, saved, changed) }
    }) { note ->
        lateinit var undo: Forgotten
        ui.edit(after = { ui.show(removed, current = { undo.current() }, gone = true) { edit(stops = false, work = undo) } }) {
            undo = forget(ui.app.store, note, changed)
        }
    }
}

@Composable internal fun MemorySheet(ui: Pages, saved: SavedNotes, confirm: Boolean, ask: (Boolean) -> Unit, clear: () -> Unit, forget: (String) -> Unit) {
    val back = returnToButton(confirm)
    Sheet(ui, words(S.leaves_memory), scroll = key(confirm) { rememberScrollState() }) {
        val lines = ui.privacy()
        Body(words(lines.memory, lines.brain?.label().orEmpty()), Modifier.found(ui, "memory.notes"))
        when (saved) {
            SavedNotes.Loading -> ReadingNotes()
            SavedNotes.Failed -> Unreadable { ui.refresh++ }
            SavedNotes.Damaged -> if (confirm) ConfirmRemoval(words(S.leaves_damaged_question), S.leaves_cancel, S.leaves_remove_file, { ask(false) }, clear, words(S.leaves_damaged_lost))
                else {
                    Unreadable { ui.refresh++ }
                    Press(words(S.leaves_remove_file), Kind.PLAIN, Modifier.fillMaxWidth().found(ui, "memory.forget").then(back)) { ask(true) }
                }
            is SavedNotes.Ready -> {
                val count = saved.notes.size
                if (count > 0 && lines.days > 0) Body(words(S.leaves_stays))
                when {
                    count == 0 -> {
                        val (text, button, page) = when (lines.memory) {
                            S.leaves_later -> Triple(S.leaves_empty_later, S.leaves_choose, Page.Thinking)
                            S.leaves_notes_off -> Triple(S.leaves_empty_off, S.settings_permissions_button, Page.Permissions)
                            else -> Triple(S.leaves_empty, S.leaves_ask, Page.Home)
                        }
                        Body(words(text), Modifier.found(ui, "memory.forget"), tones.ink)
                        Press(words(button)) { ui.open(page) }
                    }
                    confirm -> ConfirmRemoval(pluralStringResource(P.leaves_forget_all, count, count), S.leaves_keep_them, S.leaves_forget, { ask(false) }, clear)
                    else -> {
                        Rows(*saved.notes.asReversed().map<String, @Composable () -> Unit> { note -> {
                            MemoryRow(note) { forget(note) }
                        } }.toTypedArray(), signs = false)
                        Press(words(S.leaves_everything), Kind.PLAIN, Modifier.found(ui, "memory.forget").then(back)) { ask(true) }
                    }
                }
            }
        }
    }
}

@Composable private fun MemoryRow(note: String, forget: () -> Unit) = BoxWithConstraints(Modifier.fillMaxWidth().heightIn(min = 88.dp).padding(16.dp), contentAlignment = Alignment.CenterStart) {
    val label = words(S.leaves_forget_note, note)
    val style = Type.row.own(note).copy(hyphens = Type.row.hyphens, lineBreak = LineBreak.Paragraph)
    @Composable fun Button(modifier: Modifier) = Press(words(S.leaves_forget), modifier = modifier.semantics { contentDescription = label }, high = 48.dp, click = forget)
    val ruler = rememberTextMeasurer()
    val button = words(S.leaves_forget)
    val beside = note.length <= 120 && roomy && maxWidth >= 288.dp && with(LocalDensity.current) {
        val widest = note.split(' ').distinct().maxOf { ruler.measure(it, Type.row, softWrap = false).size.width }
        (widest + ruler.measure(button, Type.button).size.width).toDp() + 52.dp <= maxWidth
    }
    val width = constraints.maxWidth
    if (!beside) Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        val cuts = remember(note, ruler, style, width) { ruler.noteBreaks(note, style, width) }
        if (cuts.isEmpty()) Text(note, style = style, color = tones.ink)
        else BasicTextField(note, {}, Modifier.clearAndSetSemantics { text = AnnotatedString(note) }, readOnly = true, textStyle = style.copy(color = tones.ink),
            visualTransformation = { divided(it, cuts, '\u00ad') })
        Button(Modifier.fillMaxWidth())
    } else Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
        Text(note, Modifier.weight(1f), style = style, color = tones.ink)
        Button(Modifier)
    }
}

// If the dictionary offers no breaks for an oversized word, reserve space for a hyphen at Android’s character breaks.
private fun TextMeasurer.noteBreaks(note: String, style: TextStyle, width: Int): List<Int> = buildList {
    val room = Constraints(maxWidth = width)
    val normal = measure(note, style, constraints = room)
    if (normal.lineCount < 2) return@buildList
    val plain = measure(note, style.undivided, constraints = room)
    val hyphen = measure("-", style).size.width
    for (word in Regex("""[\p{IsLatin}\p{IsGreek}\p{IsCyrillic}\p{M}]+""").findAll(note)) {
        val start = word.range.first
        val end = word.range.last
        val first = normal.getLineForOffset(start)
        val last = normal.getLineForOffset(end)
        if (first == last || (first until last).any { it >= plain.lineCount || normal.getLineEnd(it) != plain.getLineEnd(it) }) continue
        val lines = measure(word.value, style.undivided, constraints = Constraints(maxWidth = (width - hyphen).coerceAtLeast(1)))
        for (i in 1 until lines.lineCount) add(start + lines.getLineStart(i))
    }
}
