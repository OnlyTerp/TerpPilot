package com.onlyterp.terppilot.ui

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.*
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.composed
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.pluralStringResource as count
import androidx.compose.ui.res.stringArrayResource
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.R.drawable as D
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.*
import kotlinx.coroutines.delay
import terp.core.Line
import terp.core.Routines
import terp.core.Routines.Routine
import terp.core.Settings.BrainKind
import terp.core.Trouble
import terp.core.View.Mode
import terp.core.Words
import terp.core.containsSecret
import terp.core.flat

private const val MORNING = "!"
private const val BEDTIME = "!!"
private const val DAMAGED = "!!!"

@Composable private fun example(which: String) = if (which == MORNING)
    Routine(words(S.lists_morning), stringArrayResource(R.array.lists_morning_steps).toList())
else Routine(words(S.lists_bedtime), stringArrayResource(R.array.lists_bedtime_steps).toList())

@Composable private fun DamagedRoutines(ui: Pages) = Sheet(ui, words(S.lists_routines)) {
    ReadFailure(ui)
    Press(words(S.lists_damage), Kind.PLAIN) { ui.open(Page.RoutineEdit, DAMAGED) }
}

@Composable private fun Run(ui: Pages, routine: Routine, small: Boolean) {
    val view by ui.app.session.view.collectAsState()
    val ready = view.mode == Mode.IDLE || view.mode == Mode.DONE
    if (small && ready) RoundPress(D.s_play, words(S.lists_run_name, routine.name), fill = tones.neutral, edge = tones.edge) { ui.say(Routines.request(routine.name)) }
    else if (!small) Press(words(S.lists_run), Kind.MAIN, sign = D.s_play, enabled = ready) { ui.say(Routines.request(routine.name)) }
}

/** Keep New routine near the foot when there is room. It still scrolls with the list. */
private object NewAtEnd : Arrangement.Vertical {
    override fun Density.arrange(totalSize: Int, sizes: IntArray, outPositions: IntArray) {
        var y = 0
        sizes.forEachIndexed { i, height ->
            outPositions[i] = if (i == sizes.lastIndex) maxOf(y, totalSize - height) else y
            y += height
        }
    }
}

@Composable internal fun RoutinesPage(ui: Pages) {
    val title = words(S.lists_routines)
    val routines = readList(ui, title, { DamagedRoutines(ui) }) { ui.app.routines.read() } ?: return
    // Keep scrolling room above the system bar when navigation moves to the side.
    val screen = LocalConfiguration.current
    val gap = if (screen.screenWidthDp >= 840 || screen.screenHeightDp < 480 || large || ui.note != null) 88.dp else 16.dp
    val rotation = rotation()
    // Once something is saved the examples are gone, and with them the way back to one that was half changed.
    val waiting = if (routines.isEmpty()) emptyList() else listOf(MORNING, BEDTIME).mapNotNull { which ->
        val page = Place(Page.RoutineEdit, which)
        (rotation.words[page.toString()]?.get("routine")?.second as? RoutineDraft)?.takeIf { it.unsaved && ui.place != page }?.let { page to it }
    }
    ListSheet(ui, title, state = lead(ui, "routines.new", if (routines.isEmpty()) 5 else 2 + routines.size + waiting.size), arrangement = NewAtEnd, bottomGap = gap) {
        item { Body(words(S.lists_intro), Modifier.padding(bottom = 16.dp)) }
        if (routines.isEmpty()) {
            item { Body(words(S.lists_routine_empty), color = tones.ink) }
            // The weather and the calendar need a brain. What works right away comes first.
            val needy = ui.settings.brain == BrainKind.NONE
            items(if (needy) listOf(BEDTIME, MORNING) else listOf(MORNING, BEDTIME)) { which ->
                val routine = example(which)
                Card(Modifier.padding(top = 12.dp), gap = 8.dp) {
                    Text(routine.name, Modifier.semantics { heading() }, style = Type.group, color = tones.ink)
                    if (needy && which == MORNING) Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        if (!large) FirstLine(Type.body) { Sign(D.s_brain, size = 20.dp) }
                        Body(words(S.lists_needs_brain), color = tones.ink)
                    }
                    routine.goals.forEach { Body(it) }
                    Press(words(S.lists_use), modifier = Modifier.fillMaxWidth().namedFor(words(S.lists_use), routine.name), high = 48.dp) { ui.open(Page.RoutineEdit, which) }
                }
            }
        }
        itemsIndexed(routines) { index, routine ->
            val on = ui.place.page in listOf(Page.Routine, Page.RoutineEdit) && ui.place.what == routine.name
            ListRow(index, routines.size, on, signs = true) {
                Line(routine.name, count(R.plurals.lists_count, routine.goals.size, routine.goals.size), D.s_repeat,
                    opens = false, modifier = Modifier.semantics { heading(); if (on) selected = true }, end = { Run(ui, routine, small = true) }) {
                    if (ui.place.page == Page.Routine) ui.back()
                    ui.open(Page.Routine, routine.name)
                }
            }
        }
        items(waiting) { (page, draft) ->
            Box(Modifier.padding(top = 12.dp)) {
                ListRow(0, 1) { Line(draft.label.ifBlank { words(S.lists_new) }, words(S.lists_unsaved), D.s_edit) { ui.open(page.page, page.what) } }
            }
        }
        item {
            // Beside a routine that is open, its own button is the main one.
            val open = LocalPane.current == Pane.LIST && ui.place.page != Page.Routines
            Press(words(S.lists_new), if (open) Kind.OTHER else Kind.MAIN, Modifier.fillMaxWidth().padding(top = 24.dp).found(ui, "routines.new"), D.s_plus) { ui.open(Page.RoutineEdit) }
        }
    }
}

@Composable internal fun RoutinePage(ui: Pages, name: String) {
    val all = readList(ui, name, { DamagedRoutines(ui) }) { ui.app.routines.read() } ?: return
    val routine = all.firstOrNull { it.name == name }
    if (routine == null) {
        LaunchedEffect(ui.writing) { if (!ui.writing) ui.open(Page.Routines) }
        return
    }
    var deleting by rotating("delete", routine) { mutableStateOf(false) }
    val changed = words(S.lists_changed)
    val deleted = words(S.lists_routine_deleted, name)
    Sheet(ui, name) {
        Card {
            Text(words(S.lists_steps), Modifier.semantics { heading() }, style = Type.group, color = tones.ink)
            routine.goals.forEachIndexed { i, goal -> Body(words(S.lists_numbered, i + 1, goal), color = tones.ink) }
        }
        Run(ui, routine, small = false)
        Press(words(S.lists_change), sign = D.s_edit) { ui.open(Page.RoutineEdit, name) }
        Press(words(S.lists_delete), Kind.PLAIN, Modifier.fillMaxWidth().namedFor(words(S.lists_delete), name).then(returnToButton(deleting))) { deleting = true }
    }
    if (deleting) ListQuestion(words(S.lists_delete_routine, name), words(S.lists_keep_routine), words(S.lists_delete), { deleting = false }) {
        deleting = false
        val at = all.indexOf(routine)
        ui.edit(after = {
            ui.routine(name, null)
            ui.show(deleted, current = { routines.read()?.none { Words.joined(it.name) == Words.joined(name) } == true }, gone = true) {
                edit(after = { done() }, stops = false) { if (!app.routines.restore(routine, at)) throw Trouble(changed) }
            }
        }, stops = false) {
            synchronized(ui.app.store) {
                if (routine !in ui.app.routines.all || !ui.app.routines.remove(name)) throw Trouble(changed)
            }
        }
    }
}

internal class RoutineStep(text: String) {
    var value by mutableStateOf(text)
}

/** The first field that has to change before it can be saved. [step] is null for the name. The core checks all of it again. */
internal data class Mistake(val step: Int?, val line: Line.Key?)

internal fun mistake(name: String, steps: List<String>, old: String? = null, others: List<String> = emptyList()): Mistake? {
    val words = Words.joined(name)
    return when {
        words.isEmpty() -> Mistake(null, null)
        name.flat != old && (Routines.taken(name) || Routines.clashes(name, others - old)) -> Mistake(null, Line.Key.ROUTINE_NAME_TAKEN)
        containsSecret(name.flat) -> Mistake(null, Line.Key.NO_KEEP_SECRETS)
        else -> steps.withIndex().firstNotNullOfOrNull { (index, step) -> stepMistake(step, index) }
    }
}

private fun stepMistake(step: String, index: Int = 0) = if (step.flat.isEmpty()) Mistake(index, null) else if (containsSecret(step.flat)) Mistake(index, Line.Key.NO_KEEP_SECRETS) else null

/** What stands in the editor, see [drafted]. [original]: what was saved last, or null for a new one. */
internal class RoutineDraft(var original: Routine?, private val initial: Routine) : Unsaved {
    var label by mutableStateOf(initial.name)
    val steps = initial.goals.map(::RoutineStep).toMutableStateList()
    override val unsaved get() = Routine(label, steps.map { it.value }) != (original ?: initial)
    override var left by mutableStateOf(false)
    /** Back to what is [saved] now. It may have changed elsewhere meanwhile. */
    fun startOver(saved: Routine?) {
        original = saved
        val from = saved ?: initial
        label = from.name
        steps.clear(); steps.addAll(from.goals.map(::RoutineStep))
        left = false
    }
}

/** Every new [turn] brings the field and the message under it into view, also once the keyboard is there. It gets the focus anew, so that the message is read out again. */
private fun Modifier.wanted(turn: Int) = composed {
    val here = remember { BringIntoViewRequester() }
    val focus = remember { FocusRequester() }
    val manager = LocalFocusManager.current
    LaunchedEffect(turn) {
        if (turn == 0) return@LaunchedEffect
        manager.clearFocus()
        withFrameNanos { }
        focus.requestFocus()
        for (wait in listOf(120L, 400L)) { delay(wait); here.bringIntoView() }
    }
    bringIntoViewRequester(here).focusRequester(focus)
}

@Composable private fun StepEditor(step: RoutineStep, index: Int, last: Int, wrong: String?, turn: Int, move: (Int?) -> Unit) {
    var options by remember { mutableStateOf(false) }
    Card(pad = 12.dp) {
        val label = words(S.lists_step, index + 1)
        @Composable fun More(modifier: Modifier = Modifier) =
            RoundPress(D.s_more, words(S.lists_step_options, index + 1), modifier.semantics { if (options) collapse { options = false; true } else expand { options = true; true } }) { options = !options }
        BoxWithConstraints {
            if (!roomy || maxWidth < 280.dp) Column {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(label, Modifier.weight(1f).clearAndSetSemantics {}, style = Type.body, color = tones.ink)
                    More()
                }
                Entry(label, step.value, { step.value = it }, Modifier.wanted(turn), wrong = wrong, named = false, hint = "", multiline = true)
            } else Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(label, Modifier.clearAndSetSemantics {}, style = Type.body, color = tones.ink)
                // Beside the field, however many lines it has. With a message under it, beside its first line.
                Row(verticalAlignment = if (wrong == null) Alignment.CenterVertically else Alignment.Top) {
                    Entry(label, step.value, { step.value = it }, Modifier.weight(1f).wanted(turn), wrong = wrong, named = false, hint = "", multiline = true)
                    More(Modifier.padding(vertical = 4.dp))
                }
            }
        }
        if (options) {
            if (index > 0) Press(words(S.lists_up), modifier = Modifier.fillMaxWidth().namedFor(words(S.lists_up), label), high = 48.dp) { options = false; move(index - 1) }
            if (index < last) Press(words(S.lists_down), modifier = Modifier.fillMaxWidth().namedFor(words(S.lists_down), label), high = 48.dp) { options = false; move(index + 1) }
            Press(words(S.lists_remove), Kind.PLAIN, Modifier.fillMaxWidth().namedFor(words(S.lists_remove), label)) { move(null) }
        }
    }
}

@Composable internal fun RoutineEditPage(ui: Pages, name: String) {
    if (name == DAMAGED) {
        Sheet(ui, words(S.lists_damage)) {
            Notice(words(S.lists_broken), words(S.lists_lost), failed = true)
            Press(words(S.lists_cancel)) { ui.back() }
            Press(words(S.lists_damage), Kind.ASK, Modifier.fillMaxWidth().padding(top = 8.dp)) {
                ui.edit(after = { ui.open(Page.Routines); ui.done() }, stops = false) { ui.app.routines.startAgain() }
            }
        }
        return
    }
    val sample = name == MORNING || name == BEDTIME
    val new = sample || name.isEmpty()
    val title = words(if (new) S.lists_new else S.lists_edit)
    val all = readList(ui, title, { DamagedRoutines(ui) }) { ui.app.routines.read() } ?: return
    val saved = all.firstOrNull { it.name == name }
    if (!new && saved == null) {
        LaunchedEffect(ui.writing) { if (!ui.writing) ui.open(Page.Routines) }
        return
    }
    val initial = if (sample) example(name) else saved ?: Routine("", listOf(""))
    val draft = drafted(ui, "routine") { RoutineDraft(saved, initial) }
    val original = draft.original
    val label = draft.label
    val steps = draft.steps
    Typed(ui, draft.unsaved)
    // Taken back by hand: nothing waits any more.
    LaunchedEffect(draft.unsaved) { if (!draft.unsaved) draft.left = false }
    // The step that the person has to look at, or this draft for its name. Each time counts.
    var target by remember { mutableStateOf<Any?>(null) }
    var turn by remember { mutableIntStateOf(0) }
    var empty by remember { mutableStateOf(false) }
    fun want(what: Any?) { target = what; turn++; empty = what == null }
    fun turnOf(what: Any) = if (target === what) turn else 0
    var validate by remember { mutableStateOf(false) }
    var replace by rotating("replace", all) { mutableStateOf<Routine?>(null) }
    val changed = words(S.lists_changed)
    val names = all.map(Routine::name)
    val taken = all.firstOrNull { it != original && Words.joined(it.name) == Words.joined(label) }
    fun save(previous: Routine?) {
        val next = Routine(label.flat, steps.map { it.value.flat })
        ui.edit(after = { ui.routine(previous?.name, next.name); ui.done() }, stops = false) {
            // Whoever turned the phone meanwhile goes on with the draft. It has to know what is saved before the list is read again.
            synchronized(ui.app.store) {
                if (!ui.app.routines.change(previous, next)) throw Trouble(changed)
                draft.original = next
            }
        }
    }
    Sheet(ui, title, gap = 12.dp) {
        if (draft.left) Notice(words(S.lists_unsaved), button = words(S.lists_start_over)) { validate = false; draft.startOver(all.firstOrNull { it.name == original?.name }) }
        val nameMistake = if (validate) mistake(label, emptyList(), original?.name, names) else null
        Entry(words(S.lists_name), label, { draft.label = it }, Modifier.wanted(turnOf(draft)), wrong = when {
            nameMistake != null -> nameMistake.line?.let { ui.app.says(Line(it)) } ?: words(S.lists_bad_name)
            taken != null -> words(S.lists_taken, taken.name)
            else -> null
        })
        Group(words(S.lists_steps))
        steps.forEachIndexed { index, step ->
            key(step) {
                val wrong = if (validate) stepMistake(step.value) else null
                StepEditor(step, index, steps.lastIndex, wrong?.let { it.line?.let { line -> ui.app.says(Line(line)) } ?: words(S.lists_bad_step) }, turnOf(step)) { to ->
                    steps.removeAt(index)
                    if (to != null) steps.add(to, step)
                    want(steps.getOrNull(to ?: index.coerceAtMost(steps.lastIndex)))
                }
            }
        }
        Press(words(S.lists_add_step), modifier = Modifier.fillMaxWidth().then(landsHere(empty) { empty = false }), sign = D.s_plus) { want(RoutineStep("").also { steps.add(it) }) }
        Press(words(S.lists_save), Kind.MAIN, enabled = steps.isNotEmpty() && !ui.writing) {
            validate = true
            val first = mistake(label, steps.map { it.value }, original?.name, names)
            when {
                first != null && first.step == null || taken != null && original != null -> want(draft)
                first != null -> want(steps[first.step!!])
                taken != null -> replace = taken
                else -> save(original)
            }
        }
        replace?.let { old ->
            ListQuestion(words(S.lists_taken, old.name), words(S.lists_another), count(R.plurals.lists_replace_steps, old.goals.size, old.goals.size),
                { replace = null; want(draft) }) { replace = null; save(old) }
        }
    }
}
