package com.onlyterp.terppilot.ui

import android.os.SystemClock
import android.view.accessibility.AccessibilityManager
import androidx.annotation.StringRes
import androidx.compose.runtime.*
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.kit.reads
import com.onlyterp.terppilot.spoken
import com.onlyterp.terppilot.widgets.ids
import kotlinx.coroutines.*
import terp.core.Look
import terp.core.Settings
import terp.core.Trouble

/** Every page of the app. [title] is what stands above it, so that the search finds it by that. [up] is where "back" leads when nothing was opened before it. The four without one are the places in the bar below. */
internal enum class Page(@StringRes val title: Int, val up: Page? = null) {
    Home(S.app_name), Routines(S.lists_routines), History(S.lists_history), Settings(S.settings),
    Setup(S.welcome, Home),
    Routine(S.lists_routines, Routines), RoutineEdit(S.lists_edit, Routines), Request(S.lists_details, History),
    Thinking(S.brain_thinking, Settings), Server(S.brain_server, Thinking), Provider(S.brain_provider, Thinking), Claude(S.brain_claude, Thinking),
    Voice(S.brain_voice_page, Settings), EarsServer(S.brain_ears_server, Voice), VoiceServer(S.brain_voice_server, Voice),
    Bubble(S.settings_bubble_preview, Settings), HideIn(S.settings_bubble_hide, Bubble),
    Asking(S.settings_asking_rules, Settings), Private(S.lists_private, Asking), AddPrivate(S.lists_add_app, Private), NewPrivate(S.lists_start, Private),
    Appearance(S.look_title, Settings), Language(S.look_language, Settings), Widgets(S.widgets_title, Settings), WidgetPrivacy(S.widgets_title, Widgets),
    Memory(S.leaves_memory, Settings), Storage(S.leaves_storage, Settings), Leaves(S.leaves_title, Settings), Permissions(S.leaves_permissions, Settings),
    Help(S.look_help, Settings), Sayings(S.look_sayings, Help), Installing(S.look_install, Help), Report(S.look_report, Help);

    val place: Page get() = generateSequence(this) { it.up }.last()
}

/** A page and what it is about, such as the name of a routine. */
internal data class Place(val page: Page, val what: String = "") {
    override fun toString() = "$page $what"
    companion object {
        fun read(text: String) = Page.entries.find { it.name == text.substringBefore(' ') }?.let { Place(it, text.substringAfter(' ', "")) }
    }
}

/** A line above the bar that goes away by itself. [gone]: what was tapped went away with it. */
internal class Note(val place: Place, val text: String, val failed: Boolean, val until: Long, val undoLabel: String?,
    val current: (Terp.() -> Boolean)?, val gone: Boolean, val undo: (Pages.() -> Unit)?) {
    val left get() = until - SystemClock.elapsedRealtime()
}

/** What all pages share: where the person is, what is set, and changing it. */
internal class Pages(val app: Terp, private val way: MutableState<List<String>>, private val scope: CoroutineScope,
    found: MutableState<SearchReturn?> = mutableStateOf(null), notice: MutableState<Note?> = mutableStateOf(null)) {
    val place: Place get() = Place.read(way.value.last()) ?: Place(Page.Home)
    /** The places that "back" leads through, and the one that is open. */
    val trail: List<String> get() = way.value
    var settings by mutableStateOf(app.settings.all)
        private set
    var writing by mutableStateOf(false)
        private set
    var note by notice
    init { if (note?.let { it.place != place || it.left <= 0 || it.undo == null } == true) note = null }
    // Only this page knows how to put the words back or ask a question.
    var restoreRequest: (String) -> Unit = {}
    var shortenHistory: (Int) -> Unit = {}
    var restoreMenus: (String) -> Unit = {}
    /** The setting that a search found. Its line gets a ring for a moment, see [found]. */
    var ring by mutableStateOf("")
    // Only while a result is open. Never put the search words in the saved navigation stack.
    var searchReturn by found
    var menu by mutableStateOf(false)
    /** The page that says that Android closed the app and what was typed there is gone, see [Typed]. */
    var lost by mutableStateOf("")
    /** Words for the field of Home. They wait there until the person taps "Do it". */
    var draft by mutableStateOf<String?>(null)
    /** How high the page's own buttons at the bottom are. The line with "Undo" stands above them. */
    var foot by mutableStateOf(0.dp)
    var microphone by mutableStateOf(false)
    var notices by mutableStateOf(false)
    var access by mutableStateOf(Hands.connected.value)
    /** Goes up when something saved may be another now. */
    var refresh by mutableIntStateOf(0)
    /** Goes up when Android may have been told something else: permissions, kinds of notifications, the assistant. */
    var decided by mutableIntStateOf(0)
    /** Call it before Android asks something in a sheet of its own. */
    var aside: () -> Unit = {}
    var freshStart by mutableIntStateOf(0)
        private set

    /** Forgets what was typed on that page and not saved, or on all of them. */
    var drop: (String?) -> Unit = {}

    fun deleting(active: Boolean) {
        writing = active
        if (!active) { settings = app.settings.all; refresh++ }
    }

    /** Forget drafts and the trail back to pages that still held deleted data. */
    fun startAgain() {
        drop(null)
        menu = false; note = null; ring = ""; draft = null; searchReturn = null; lost = ""
        way.value = listOf(Place(Page.Setup).toString())
        freshStart++
    }

    fun open(page: Page, what: String = "") {
        // Home is one page whatever the words are. They go into its field, whoever sends them, also if it opens only later.
        if (page == Page.Home && what.isNotEmpty()) draft = what
        if (writing) return
        // Only explicit search results and links should take a new page to a particular row.
        if (page == Page.Thinking) ring = ""
        if (page.up == null) searchReturn = null
        menu = false; note = null
        val next = Place(page, if (page == Page.Home) "" else what).toString()
        // One of the four places starts a new way, with Home below it.
        way.value = if (page.up == null) listOfNotNull(Place(Page.Home).toString().takeIf { page != Page.Home }, next) else (way.value - next) + next
    }

    /** The routine [old] is saved as [name] now, or deleted. Its pages go from the way back. What was begun on another one beside it stays there. */
    fun routine(old: String?, name: String?) {
        if (writing) return
        menu = false; note = null; searchReturn = null
        val gone = listOfNotNull(place.toString(), old?.let { Place(Page.Routine, it).toString() }, old?.let { Place(Page.RoutineEdit, it).toString() }, name?.let { Place(Page.Routine, it).toString() })
        gone.forEach { drop(it) }
        // From a widget or a shortcut the list was not on the way. Back leads there now.
        val start = listOf(Place(Page.Home).toString(), Place(Page.Routines).toString())
        val rest = way.value - gone.toSet()
        way.value = (if (start.last() in rest) rest else start + (rest - start.toSet())) + listOfNotNull(name?.let { Place(Page.Routine, it).toString() })
    }

    fun openResult(item: Setting, query: String, position: Int) {
        if (writing) return
        menu = false; note = null
        ring = item.id
        searchReturn = SearchReturn(query, position, item.id)
        way.value = resultPath(item, item.privacyWidget?.let { runCatching { app.ids(it) }.getOrDefault(emptyList()) }.orEmpty())
    }

    val canGoBack get() = menu || way.value.size > 1 || place.page != Page.Home
    fun back() {
        if (writing) return
        if (menu) { menu = false; return }
        ring = ""
        note = null
        way.value = way.value.dropLast(1).ifEmpty { listOf(Place(place.page.up ?: Page.Home).toString()) }
    }

    fun done() = show(app.spoken().getString(S.done))

    /** Capture the values to restore, never the page. Undo runs on the new Pages after a turn. With [gone] TalkBack goes on at "Undo". */
    fun show(message: String, failed: Boolean = false, undoLabel: String? = null, current: (Terp.() -> Boolean)? = null, gone: Boolean = false, undo: (Pages.() -> Unit)? = null) {
        val time = app.getSystemService(AccessibilityManager::class.java).getRecommendedTimeoutMillis(6000,
            AccessibilityManager.FLAG_CONTENT_TEXT or if (undo != null) AccessibilityManager.FLAG_CONTENT_CONTROLS else 0)
        // By ear nobody gets to "Undo" in that time. There it stays until a tap or another page.
        note = Note(place, message, failed, if (undo != null && reads()) Long.MAX_VALUE else SystemClock.elapsedRealtime() + time, undoLabel, current, gone, undo)
    }

    fun takeBack(shown: Note) {
        if (note !== shown || writing || !scope.isActive) return
        note = null
        if (shown.left > 0 && place == shown.place) shown.undo?.invoke(this)
    }

    /** For a switch or a choice: saved at once. With [said] it can be taken back for a moment. */
    fun change(said: String? = null, edit: (Settings.All) -> Settings.All) {
        var before = settings
        var after = before
        edit(after = { said?.let { offer(it, before, after) } }) {
            before = app.settings.all
            after = edit(before)
            app.settings.all = after
        }
    }

    fun offer(message: String, before: Settings.All, after: Settings.All) {
        // Applying the change again must leave the affected fields as they are now.
        show(message, current = { settings.all.let { it.back(after, before) == it } }) {
            change { now -> if (now.back(after, before) == now) now.back(before, after) else now }
        }
    }

    /** The same for how it looks and where the bubble is. It never ends a request. */
    fun look(said: String? = null, edit: (Look.All) -> Look.All) {
        val before = app.look.all
        try { app.look.change(edit = edit) } catch (why: Trouble) { show(app.says.of(why) ?: app.spoken().getString(S.failed), failed = true); return }
        val after = app.look.all
        said?.let {
            show(it, current = { look.all.let { now -> now.back(after, before) == now } }) {
                look { now -> if (now.back(after, before) == now) now.back(before, after) else now }
            }
        }
    }

    /** Anything that is written down away from the screen. While it runs nothing else can be opened.
     * It ends a request that runs, and Home says so. Only what such a request never relies on, like a routine, is saved without: [stops] is false. */
    fun edit(after: () -> Unit = {}, stops: Boolean = true, work: () -> Unit) {
        if (writing) return
        writing = true
        scope.launch {
            try {
                withContext(Dispatchers.IO) {
                    if (stops) app.reset()
                    work()
                    if (stops) app.reset()
                }
                settings = app.settings.all
                refresh++
                writing = false
                after()
            } catch (_: Settings.Unavailable) {
                settings = app.settings.all
                show(app.spoken().getString(S.failed), failed = true)
            } catch (why: Trouble) {
                show(app.says.of(why) ?: app.spoken().getString(S.failed), failed = true)
            } finally { writing = false }
        }
    }

    fun save(next: Settings.All, to: Page = place.page, before: () -> Unit = {}) = edit(after = { open(to) }) { before(); app.settings.all = next }

    /** Opens the field of Home with these words in it. Nothing runs yet. */
    fun type(words: String = "") { draft = words; open(Page.Home) }

    /** A request that was typed or picked. Home shows how it goes. */
    fun say(request: String) { open(Page.Home); app.session.say(request) }
}
