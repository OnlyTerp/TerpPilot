package com.onlyterp.terppilot.ui

import androidx.activity.ComponentActivity
import androidx.activity.compose.LocalActivity
import androidx.compose.foundation.layout.Box
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.Notice
import kotlinx.coroutines.Deferred

/** In memory only. Process death discards all of it.
 * Android's saved state gets nothing but the names of the pages where something was typed. */
internal class Rotation(private val state: SavedStateHandle) : ViewModel() {
    var deletion by mutableStateOf<Deferred<Deletion>?>(null)
    /** For a configuration change. Navigation discards these, a key above all. */
    val drafts = mutableMapOf<String, Pair<Any?, Any?>>()
    /** What was typed on a page, as long as the way back leads through it. What is [Unsaved] stays longer. */
    val words = mutableMapOf<String, MutableMap<String, Pair<Any?, Any?>>>()
    /** The pages where something was typed that isn't saved. */
    var typed: Set<String> = state.get<String>("typed")?.split('\n')?.toSet().orEmpty()
        set(value) { if (field != value) { field = value; state["typed"] = value.takeIf { it.isNotEmpty() }?.joinToString("\n") } }
    /** The pages whose words went when Android ended the app. */
    val lost = typed.toMutableSet()
    private val interrupted = mutableSetOf<String>()

    /** A widget or shortcut can replace the whole way back. Keep these words until the page is visited again. */
    fun interrupt() { interrupted.addAll(typed) }

    fun keep(trail: List<String>) {
        interrupted.removeAll(trail.toSet())
        // Opening a detail beside the list covers the editor but can leave it on the way back.
        for ((page, all) in words.toMap()) {
            if (page == trail.lastOrNull()) continue
            val waiting = all.values.mapNotNull { it.second as? Unsaved }.filter { it.unsaved }
            waiting.forEach { it.left = true }
            if (page in trail) continue
            if (waiting.isNotEmpty()) all.values.removeAll { it.second !is Unsaved }
            else if (page !in interrupted) words.remove(page)
        }
        lost.removeAll { it !in trail && Place.read(it)?.page != Page.RoutineEdit }
        typed = typed.filterTo(mutableSetOf()) { it in trail || it in words }
    }

    /** That page's words are saved, or what they were about is gone. */
    fun drop(page: String) {
        interrupted -= page
        words.remove(page)
        lost -= page
        typed = typed - page
    }

    fun clear() {
        drafts.clear()
        (words.keys + lost + typed).forEach(::drop)
    }
}

/** Work that nobody loses by looking at another page. It waits in memory until it is saved or thrown away. [left]: its page was closed meanwhile. */
internal interface Unsaved {
    val unsaved: Boolean
    var left: Boolean
}

@Composable internal fun rotation(): Rotation {
    val activity = LocalActivity.current as ComponentActivity
    return remember(activity) { ViewModelProvider(activity)[Rotation::class.java] }
}

/** For a page with something in it that isn't saved. After Android ended the app the page starts again from what is saved, and says so. */
@Composable internal fun Typed(ui: Pages, typed: Boolean) {
    val rotation = rotation()
    val page = remember { ui.place.toString() }
    LaunchedEffect(rotation) { if (rotation.lost.remove(page)) ui.lost = page }
    DisposableEffect(ui, page) { onDispose { if (ui.lost == page && ui.place.toString() != page) ui.lost = "" } }
    SideEffect { rotation.typed = if (typed) rotation.typed + page else rotation.typed - page }
}

/** It stands above what is there now, and never over the field where it has to be typed again. */
@Composable internal fun Lost(ui: Pages) {
    if (ui.lost != ui.place.toString() || LocalPane.current == Pane.LIST) return
    Box(Modifier.semantics { liveRegion = LiveRegionMode.Polite }) { Notice(words(S.typed_lost), button = words(S.close)) { ui.lost = "" } }
}

/** Whoever leaves a page on purpose leaves what was typed there too, unless it is [Unsaved] work. */
@Composable internal fun KeepDrafts(ui: Pages) {
    val rotation = rotation()
    val trail = ui.trail
    SideEffect { ui.drop = { page -> if (page == null) rotation.clear() else rotation.drop(page) }; rotation.keep(trail) }
}

/** For words that somebody types: they are still there after another page was opened over theirs. With another [source] they start anew. Never for a key. */
@Composable internal fun <T> drafted(ui: Pages, id: String, source: Any? = null, initial: () -> T): T {
    val rotation = rotation()
    val page = remember { ui.place.toString() }
    return remember(rotation, id, source) {
        val all = rotation.words.getOrPut(page) { mutableMapOf() }
        val old = all[id]
        @Suppress("UNCHECKED_CAST")
        if (old != null && old.first == source) old.second as T else initial().also { all[id] = source to it }
    }
}

/** One field that waits even after leaving for another tab. */
private class FieldDraft<T>(private val initial: T) : Unsaved, MutableState<T> by mutableStateOf(initial) {
    override val unsaved get() = value != initial
    override var left = false
}

@Composable internal fun <T> waiting(ui: Pages, id: String, initial: T): MutableState<T> = drafted(ui, id, initial) { FieldDraft(initial) }

/** Survives turning the phone and nothing else. */
@Composable internal fun <T> rotating(id: String, source: Any? = null, initial: () -> T): T {
    val activity = LocalActivity.current as ComponentActivity
    val rotation = rotation()
    val value = remember(activity, id, source) {
        val old = rotation.drafts.remove(id)
        @Suppress("UNCHECKED_CAST")
        if (old != null && old.first == source) old.second as T else initial()
    }
    DisposableEffect(activity, id, source) {
        onDispose { if (activity.isChangingConfigurations) rotation.drafts[id] = source to value }
    }
    return value
}
