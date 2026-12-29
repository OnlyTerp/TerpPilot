package com.onlyterp.terppilot.ui

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.net.ConnectivityManager
import android.net.Network
import android.net.Uri
import android.os.SystemClock
import android.provider.AlarmClock
import android.text.format.DateFormat
import android.text.format.DateUtils
import android.view.accessibility.AccessibilityManager
import androidx.activity.compose.BackHandler
import androidx.activity.compose.LocalActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.annotation.DrawableRes
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.layout
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.LineBreak
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.core.content.edit
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.bubble.Asked
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.kit.Kind
import com.onlyterp.terppilot.services.PhoneText
import com.onlyterp.terppilot.voice.canHear
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import kotlinx.coroutines.*
import terp.core.*
import terp.core.Line.Key
import terp.core.Settings.BrainKind
import terp.core.View.Mode
import terp.core.brains.AddressProvider

/** What Home shows of the last request. [at] is 0 if nobody wrote the time down, and [page] is empty if History does not have it. [notes]: what else there was to say, which is no part of the answer. */
internal data class Last(val status: Status, val text: String, val at: Long = 0, val page: String = "", val notes: String = "")

/** The result that just came in, or else the newest one in History. A stopped request shows what was asked: "Stopped" stands above it already. */
internal fun lastOf(view: View, entries: List<History.Entry>): Last? {
    val newest = entries.firstOrNull()
    val now = view.outcome?.takeIf { view.mode == Mode.DONE && it.say.isNotBlank() }
        ?: return newest?.run { Last(status, if (status == Status.STOPPED) said else told.ifBlank { said }, at, at.toString()) }
    val kept = newest?.takeIf { !now.localOnly && view.heard.isNotBlank() && it.status == now.status && it.said.startsWith(view.heard) && now.say.startsWith(it.told) }
    val stopped = now.status == Status.STOPPED
    return Last(now.status, if (stopped) view.heard else now.answer, kept?.at ?: 0, kept?.at?.toString().orEmpty(), if (stopped) "" else now.notes)
}

/** What a request says that did not reach the brain, or lost it on the way. Any other failure tells nothing about the brain: it did answer, only not well, or something else went wrong. */
internal val UNREACHED = listOf(Key.BRAIN_SILENT, Key.BRAIN_SERVER_MOVED, Key.BRAIN_WEB_PAGE, Key.BRAIN_CHECK_MODEL_ADDRESS, Key.BRAIN_LOAD_MODEL, Key.BRAIN_CHECK_KEY, Key.BRAIN_REDIRECTED,
    Key.BRAIN_ENTER_NEW_ADDRESS, Key.BRAIN_TOO_MANY_REDIRECTS, Key.BRAIN_SSL, Key.BRAIN_TIMEOUT, Key.BRAIN_UNKNOWN_HOST, Key.BRAIN_SOCKET, Key.BRAIN_UNREACHABLE, Key.BRAIN_CREDIT, Key.BRAIN_OUT_OF_MEMORY,
    Key.BRAIN_FAILED_LOADING, Key.BRAIN_STILL_LOADING, Key.BRAIN_CHECK_ADDRESS, Key.BRAIN_CHOOSE_AVAILABLE, Key.BRAIN_BUSY, Key.BRAIN_SERVER_PROBLEM, Key.BRAIN_SLOW_START, Key.BRAIN_INTERRUPTED,
    Key.BRAIN_STREAMING).map { terp.core.Line(it) }

/** Home asks no server. It goes by the last request that this brain got, for an hour: after that nobody knows. [checked]: its page found it there since. */
internal fun silent(settings: Settings.All, view: View, entries: List<History.Entry>, now: Long, checked: Long = 0, says: (terp.core.Line) -> String = terp.core.Line::toString): Boolean {
    if (settings.brain == BrainKind.NONE) return false
    // "Some of it is done already" may stand before the reason, and what became of the history after it.
    fun unreached(status: Status, told: String, words: (terp.core.Line) -> String) = status == Status.ERROR && UNREACHED.any { words(it) in told }
    fun recent(at: Long) = at > checked && now - at in 0L until 3_600_000L
    view.outcome?.takeIf { view.mode == Mode.DONE && it.usedModel }?.let { return recent(view.finishedAt) && unreached(it.status, it.english, terp.core.Line::toString) }
    val last = entries.firstOrNull { it.brain == settings.model } ?: return false
    return recent(last.at) && unreached(last.status, last.told, says)
}

/** Why there is no brain now, and whose key is missing. */
@Composable internal fun silence(settings: Settings.All, noKey: Boolean): String {
    if (settings.brain == BrainKind.CHATGPT && noKey) return words(S.plan_failed)
    val whose = if (settings.brain == BrainKind.CHATGPT) words(S.plan_name) else if (settings.brain == BrainKind.ANTHROPIC) words(S.claude) else AddressProvider.at(settings.address)?.title
    return if (!noKey) words(S.home_silent) else if (whose == null) words(S.brain_missing) else words(S.home_key_missing, whose)
}

/** To the field for the key if that is what is missing. */
private fun Pages.brain(noKey: Boolean) = open(settings.brainPage?.takeIf { noKey } ?: Page.Thinking)

/** A server on this phone itself needs no network. */
internal fun offline(settings: Settings.All, network: Boolean, host: String? = null) =
    !network && settings.brain != BrainKind.NONE && !(settings.brain == BrainKind.ADDRESS && (host == "localhost" || host == "[::1]" || host?.startsWith("127.") == true))

internal enum class Need { PRIVATE, SETUP, BUBBLE, EARS, MICROPHONE, BRAIN }

/** What [Pilot] says if a request needs a brain and there is none. A test holds the two together. */
internal val NEEDS_BRAIN = terp.core.Line.Key.CHOOSE_BRAIN.english
internal fun needsBrain(settings: Settings.All, last: Last, sentence: String = NEEDS_BRAIN) = settings.brain == BrainKind.NONE && last.status == Status.FAIL && (last.text.startsWith(sentence) || last.text.startsWith(NEEDS_BRAIN))

/** What is missing, the most important first. Setup leads to the rest by itself, and a microphone is of no use to a phone that can't hear. */
internal fun needs(damaged: Boolean, setup: Boolean, bubble: Boolean, ears: Boolean, microphone: Boolean, brain: Boolean) = buildList {
    if (damaged) add(Need.PRIVATE)
    if (setup) add(Need.SETUP)
    else {
        if (bubble) add(Need.BUBBLE)
        if (ears) add(Need.EARS) else if (microphone) add(Need.MICROPHONE)
        if (brain) add(Need.BRAIN)
    }
}

/** What is named below the first one, each with the way to its own repair: three at most. Being offline is nothing to repair here. */
internal fun others(need: List<Need>, offline: Boolean) = need.drop(1).filterNot { offline && it == Need.BRAIN }

/** Three of [all]. What was never asked comes first, then what was asked longest ago. */
internal fun examples(all: List<String>, view: View, entries: List<History.Entry>) =
    all.sortedBy { text -> if (view.heard.equals(text, true)) Long.MAX_VALUE else entries.firstOrNull { it.said.equals(text, true) }?.at ?: 0 }.take(3)

/** The step that stands beside "Stop". A long one stands in the list with the others at once. */
internal fun newest(view: View, most: Int = 60) = view.steps.lastOrNull()?.takeIf { view.mode == Mode.WORKING && it.what.length <= most }

/** What a failed step was meant for. Its words are those of one that worked, [worked] with the name in the place of %1$s. */
internal fun failed(step: Event.Did, worked: String): String? {
    val before = worked.substringBefore("%1\$s"); val after = worked.substringAfter("%1\$s")
    return step.what.removePrefix(before).removeSuffix(after).takeIf { !step.ok && it.isNotBlank() && step.what == before + it + after }
}

/** Home, the bubble and the assistant all name the failure instead of repeating a successful step. */
@Composable internal fun wholly(step: Event.Did): String = when {
    step.ok -> step.what
    step.act == "scroll" -> words(S.home_scroll_failed)
    else -> tried.firstNotNullOfOrNull { (worked, not) -> failed(step, words(worked, "%1\$s"))?.let { words(not, it) } } ?: words(S.core_step_failed)
}

/** Steps with a name in them, each with what is said when it failed. */
private val tried = listOf(S.core_step_pressed to S.bubble_press_failed, S.core_step_opened to S.bubble_open_failed,
    S.core_step_wrote_text_in to S.bubble_write_failed, S.core_step_added_text_in to S.bubble_write_failed)

/** What the page reads away from the screen. [clock] and [sums]: is there an app for the examples that need one? */
private class Saved(val history: List<History.Entry> = emptyList(), val routines: List<String> = emptyList(), val damaged: Boolean = false, val clock: Boolean = true, val sums: Boolean = true)

@OptIn(ExperimentalLayoutApi::class)
@Composable internal fun HomePage(ui: Pages) {
    val context = LocalContext.current
    val activity = LocalActivity.current
    val session = ui.app.session
    val live = session.view.collectAsState()
    // How loud it is changes many times a second. Only the bars follow that.
    val current by remember { derivedStateOf { live.value.copy(level = 0f) } }
    var view by remember { mutableStateOf(current) }
    val began = remember(current.mode) { SystemClock.uptimeMillis() }
    LaunchedEffect(current) {
        // A short request is done at once. The page does not jump for it.
        if (current.mode == Mode.WORKING && view.mode in listOf(Mode.IDLE, Mode.DONE)) delay(began + 200 - SystemClock.uptimeMillis())
        view = current
    }
    val saved by produceState(Saved(), ui.refresh, current.mode, ui.settings) {
        fun there(intent: Intent) = context.packageManager.queryIntentActivities(intent, 0).isNotEmpty()
        value = withContext(Dispatchers.IO) { with(ui.app) { Saved(history.all, routines.all.map { it.name }, closed.damaged, there(Intent(AlarmClock.ACTION_SET_TIMER)),
            there(Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_APP_CALCULATOR))) } }
    }
    val look by ui.app.look.view.collectAsState()
    val reader = remember(ui.refresh) { context.getSystemService(AccessibilityManager::class.java).isTouchExplorationEnabled }
    val scroll = rememberScrollState()
    fun free() = session.view.value.mode in listOf(Mode.IDLE, Mode.DONE)

    // Typing. What stands in the field stays there until it is sent or emptied.
    var typing by rememberSaveable { mutableStateOf(false) }
    var request by rememberSaveable { mutableStateOf("") }
    var picked by rememberSaveable { mutableStateOf("") }
    var whole by rememberSaveable { mutableStateOf(false) }
    // Whoever types the answer still sees what was asked.
    var question by rememberSaveable { mutableStateOf<String?>(null) }
    fun write() { question = view.asks(System.currentTimeMillis()); typing = true }
    val focus = LocalFocusManager.current
    val replaced = words(S.home_replaced); val cleared = words(S.home_cleared)
    SideEffect { ui.restoreRequest = { request = it; picked = ""; typing = true } }
    fun put(text: String) {
        val before = request
        request = text; question = null; typing = true
        if (before.isNotBlank() && before != text) ui.show(replaced) { restoreRequest(before) }
    }
    fun close() { typing = false; whole = false; focus.clearFocus() }
    fun empty() {
        val before = request
        request = ""; picked = ""
        if (before.trim().length > 1) ui.show(cleared) { restoreRequest(before) }
    }
    fun send() {
        val said = request.trim()
        if (said.isEmpty() || !free()) return
        close()
        request = ""; picked = ""; ui.note = null
        session.say(said)
    }
    // What ended while somebody was waiting for it. On the next visit Home is as always.
    var old by remember { mutableStateOf(view.outcome) }
    LifecycleEventEffect(Lifecycle.Event.ON_STOP) { old = view.outcome }
    val fresh = view.mode == Mode.DONE && view.outcome !== old
    // A request from somewhere else, such as a widget: the field makes room for what comes out. Its words wait under "Type".
    var run by rememberSaveable { mutableIntStateOf(view.run) }
    LaunchedEffect(view.run, view.outcome) {
        if (if (view.run > 0) view.run != run else fresh) close()
        run = view.run
    }
    LaunchedEffect(ui.draft) { ui.draft?.let { if (it.isBlank()) write() else put(it); ui.draft = null } }

    // Talking. The session and voice/Listening check everything, as they do for a tap on the bubble.
    val ears = remember(ui.refresh, ui.settings) { canHear(context, ui.settings) }
    var mine by remember { mutableStateOf(false) }
    var asked by remember { mutableLongStateOf(0) }
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { yes ->
        ui.microphone = yes
        ui.requests.edit { putBoolean(Manifest.permission.RECORD_AUDIO, !yes); if (yes) putBoolean(PREFERS, false) }
        // After two times "no" Android says no at once and shows nothing. Then our page tells where to switch it on.
        if (!yes && SystemClock.uptimeMillis() - asked < 500 && activity?.shouldShowRequestPermissionRationale(Manifest.permission.RECORD_AUDIO) != true) ui.open(Page.Permissions)
    }
    val refused = remember(ui.refresh, ui.microphone, asked) { !ui.microphone && ui.requests.getBoolean(Manifest.permission.RECORD_AUDIO, false) && activity?.shouldShowRequestPermissionRationale(Manifest.permission.RECORD_AUDIO) != true }
    val muted = ui.muted()
    fun allow() {
        if (refused || muted) { ui.open(Page.Permissions); ui.ring = Grant.Mic.id }
        else { asked = SystemClock.uptimeMillis(); permission.launch(Manifest.permission.RECORD_AUDIO) }
    }
    // "Talk" is called what it opens while something is missing for it.
    val typist = ui.prefersTyping()
    val talkName = words(when { typist -> S.home_enable_speech; !ears -> S.home_talk_setup; muted || refused -> S.home_mic_settings; ui.microphone -> S.home_talk; else -> S.setup_talk_allow })
    fun talk() {
        if (!ears) { ui.open(Page.Voice); return }
        if (!ui.microphone || muted) { allow(); return }
        if (!free()) return
        ui.note = null
        mine = true
        session.talk(null)
    }
    fun cancel() {
        mine = false
        if (session.view.value.mode == Mode.LISTENING) { session.stop(); session.dismiss() }
    }
    fun finish() { if (session.view.value.mode == Mode.LISTENING) session.talk(null) }
    val nothing = words(S.home_nothing)
    var before by remember { mutableStateOf(view.mode) }
    LaunchedEffect(view.mode) {
        if (mine && before == Mode.LISTENING && view.mode == Mode.IDLE) ui.show(nothing)
        if (before == Mode.LISTENING && view.mode != Mode.LISTENING) mine = false
        if (before != view.mode && view.mode != Mode.IDLE) scroll.scrollTo(0)
        before = view.mode
    }
    LaunchedEffect(view.outcome) { if (fresh) scroll.scrollTo(0) }

    val listening = view.mode == Mode.LISTENING
    val early = listening && notYet()
    val asking = view.mode == Mode.ASKING
    val running = listening || asking || view.mode == Mode.WORKING
    val writing = typing && !running
    BackHandler(writing) { if (whole) whole = false else close() }
    BackHandler(listening) { cancel() }

    // What there is to show
    val hears = ears && ui.microphone && !muted
    val offline = offline(ui.settings, online(), remember(ui.settings) { Uri.parse(ui.settings.address).host })
    val noKey = ui.lacksKey()
    val need = needs(saved.damaged, !ui.settings.welcomed || look.step > 0, !ui.access, !ears && !typist, (!ui.microphone || muted) && !typist, offline || noKey || silent(ui.settings, view, saved.history, System.currentTimeMillis(), ui.brainThere, ui.app.says))
    val last = lastOf(view, saved.history)
    // Only what works at this moment.
    val pool = when {
        !ui.access || saved.damaged -> listOf(S.home_try_off1, S.home_try_off2, S.home_try_off3, S.home_try_off4, S.home_try_off5)
        ui.settings.brain == BrainKind.NONE || Need.BRAIN in need ->
            listOfNotNull(S.home_try_short1.takeIf { saved.clock }, S.home_try_short2, S.home_try_short3.takeIf { saved.sums }, S.home_try_short4, S.home_try_short5, S.home_try_off2)
        else -> listOf(S.home_try_brain1, S.home_try_brain2, S.home_try_brain3, S.home_try_brain4, S.home_try_brain5)
    }.map { words(it) }
    val tries = examples(pool, view, saved.history)

    // Where it stands
    val wide = LocalConfiguration.current.screenWidthDp
    val high = LocalConfiguration.current.screenHeightDp
    val low = high < 480
    val rail = !large && (wide >= 840 || wide >= 600 && low)
    val two = rail && LocalDensity.current.fontScale < 1.6f && (low || !running && !writing && (last != null || saved.routines.isNotEmpty()))
    // TalkBack reads Talk and Type after the title, so there they stand after it, too.
    val tall = !large && high >= if (wide < 360) 580 else 500
    val more = others(need, offline)
    val repairs = !running && !writing && more.isNotEmpty()
    val compactRepair = repairs && (large || low) || !running && !writing && need.isNotEmpty() && large && (low || wide < 360)
    val fixed = tall && !two && !reader && !repairs
    // "Stop" is always in view. Where there is little room it stands alone, and the newest step is a part of the page.
    val pinned = running && !fixed && !two && !(reader && tall) && (!listening || !low || wide >= 600)
    // On a phone on its side the step has room beside "Stop". In the page nobody would see it without scrolling.
    val aside = pinned && low && wide >= 600 && view.mode == Mode.WORKING
    val step = newest(view, if (aside) 45 else 60)
    // On an open fold the buttons are at the same place whatever the page shows.
    val below = pinned || two && !low && !writing && !reader && !repairs
    val questionButtons = asking && ui.access && (pinned || low && two)
    val menu = LocalMenu.current
    // Where the result would stand below the buttons, it comes first while it is new.
    val first = fresh && last != null && !running && !writing && !fixed && !two
    val inset = if (rail || menu) Modifier.windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Bottom)) else Modifier

    val foot: @Composable () -> Unit = {
        when {
            // Nobody listens yet, so nothing can be done with.
            early -> Press(words(S.cancel), sign = R.drawable.s_close, high = 64.dp) { cancel() }
            listening -> Both(low, first = { Press(words(S.done), Kind.MAIN, it, R.drawable.s_check, high = 64.dp) { finish() } },
                second = { Press(words(S.cancel), modifier = it, sign = R.drawable.s_close, high = 64.dp) { cancel() } })
            questionButtons -> QuestionButtons({ showQuestion(view, activity) }, { session.stop() })
            asking -> Press(words(S.home_stop_question), sign = R.drawable.s_stop, high = if (pinned) 56.dp else 64.dp) { session.stop() }
            aside -> Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                Now(view, step, Modifier.weight(1f))
                Press(words(S.stop), modifier = Modifier, sign = R.drawable.s_stop) { session.stop() }
            }
            running && pinned -> Press(words(S.stop), sign = R.drawable.s_stop) { session.stop() }
            running -> Busy(view, step) { session.stop() }
            else -> {
                val talk = Choice(talkName, if (hears) R.drawable.s_mic else R.drawable.s_mic_off) { talk() }
                val type = Choice(words(S.home_type), R.drawable.s_keyboard) { write() }
                val across = two && !low && (below || repairs)
                when {
                    hears -> Choices(talk, type, low, across)
                    Need.MICROPHONE in need || Need.EARS in need -> Press(type.text, Kind.MAIN, sign = type.sign, high = 64.dp, click = type.click)
                    else -> Choices(type, talk, low, across)
                }
            }
        }
    }
    val cut by ui.app.unfinished.cut.collectAsState()
    val state: @Composable () -> Unit = {
        @Composable fun Now() = Status(ui, need, hears, offline, noKey, compactRepair, refused, muted, typist) { allow() }
        if (asking) Question(ui, view, button = !questionButtons)
        else if (!running && cut) Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Notice(words(S.home_cut), words(S.home_cut_look), words(S.home_cut_ok)) { ui.app.unfinished.seen() }
            Now()
        } else if (!running) Now()
    }
    // On a low screen what can be tapped comes before the name of the app, unless the menu stands beside it. Nobody needs that while the phone listens.
    val top: @Composable () -> Unit = { if (if (menu) !listening else !compactRepair && (!low || !asking && !large)) Top(ui, low, menu) }
    val title: @Composable () -> Unit = { Big(words(S.home_title)) }
    val result: @Composable () -> Unit = { last?.let {
        Box(Modifier.semantics { if (view.mode == Mode.DONE && view.outcome?.localOnly != true) liveRegion = LiveRegionMode.Polite }) {
            if (needsBrain(ui.settings, it, ui.app.says(terp.core.Line(terp.core.Line.Key.CHOOSE_BRAIN)))) Notice(words(S.home_no_brain), words(S.home_no_brain_short), words(S.home_add_brain), more = {
                Press(words(S.home_sayings), Kind.PLAIN) { ui.open(Page.Sayings) }
            }) { ui.open(Page.Thinking) }
            else Result(ui, it)
        }
        val saying by ui.app.voice.current.collectAsState()
        if (saying != null) Press(words(S.bubble_quiet), modifier = Modifier.fillMaxWidth(), sign = R.drawable.s_stop) { ui.app.session.endFollowUp(); ui.app.voice.hush() }
    } }
    val routines: @Composable () -> Unit = { if (saved.routines.isNotEmpty()) RoutineChips(ui, saved.routines.take(3)) { if (free()) session.say(terp.core.Routines.request(it)) } }
    val samples: @Composable () -> Unit = {
        val shown = if (writing) tries - picked else tries
        Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Group(words(S.home_try))
            Rows(*shown.map<String, @Composable () -> Unit> { text -> {
                Line(text, does = words(S.home_put), nameStyle = Type.row.own(text).copy(lineBreak = LineBreak.Heading), end = { Sign(R.drawable.s_put) }) { put(text); picked = text }
            } }.toTypedArray(), signs = false)
        }
    }
    val task: @Composable () -> Unit = { Task(view, listening, bars = roomy && !still() && high >= 600) { live.value.level } }
    val steps: @Composable () -> Unit = { Steps(view, step) }

    val home = words(S.home)
    BoxWithConstraints(Modifier.fillMaxSize().semantics { paneTitle = home }.background(tones.canvas).windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Top)).imePadding()) {
        val room = maxHeight
        // What the keyboard leaves. The field keeps to the least of it: a text field that gets lower does not go back to its cursor.
        // It is low until the keyboard stands still, and with a keyboard on the table nothing comes at all.
        var least by remember(typing, wide, high) { mutableStateOf(Dp.Infinity) }
        val keys = WindowInsets.isImeVisible
        if (writing) LaunchedEffect(room, keys, typing, wide, high) { pass(if (keys) 150 else 800); if (!whole) least = minOf(least, room) }
        Column(Modifier.fillMaxSize()) {
            // Where the field needs the whole room, no strip of the page looks out above it. A long question leaves a strip in a high room too.
            Box(Modifier.weight(1f).layout { page, size -> page.measure(size).let { layout(it.width, it.height) { if (!writing || it.height >= 64.dp.roundToPx()) it.place(0, 0) } } }) {
                if (writing && (whole || room < if (large) 480.dp else if (question != null) 400.dp else 240.dp)) Unit
                else if (two && !low && repairs) Sheet(ui, scroll = scroll, gap = 24.dp, most = Dp.Infinity) {
                    top()
                    Row(horizontalArrangement = Arrangement.spacedBy(24.dp)) {
                        Box(Modifier.weight(1f)) { state() }
                        Column(Modifier.weight(1f), Arrangement.spacedBy(12.dp)) { if (last != null) { Group(words(S.home_last)); result() } }
                    }
                    foot()
                    Row(horizontalArrangement = Arrangement.spacedBy(24.dp)) {
                        Column(Modifier.weight(1f), Arrangement.spacedBy(24.dp)) { OtherSettings(ui, more, noKey); if (saved.routines.isNotEmpty()) samples() }
                        Box(Modifier.weight(1f)) { if (saved.routines.isNotEmpty()) routines() else samples() }
                    }
                }
                else if (two) Columns(start = {
                    top(); state()
                    if (!low) title()
                    if (!writing && !running && !below) foot()
                    if (repairs) OtherSettings(ui, more, noKey)
                    if (!low && !running) samples()
                }, foot = foot.takeIf { running }, end = {
                    when {
                        running -> { task(); steps() }
                        writing -> samples()
                        low -> { title(); result(); routines(); samples() }
                        else -> {
                            Spacer(Modifier.height(48.dp))
                            if (last != null) Column(verticalArrangement = Arrangement.spacedBy(12.dp)) { Group(words(S.home_last)); result() }
                            routines()
                        }
                    }
                }, low = low)
                else Sheet(ui, scroll = scroll, gap = if (low && large && !running) 8.dp else if (compactRepair) 12.dp else 24.dp, bottom = if (fixed && !writing) ({ Box(under(scroll).then(inset).then(raised(ui, 24.dp))) { foot() } }) else null) {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) { top(); if (first) { Group(words(S.home_last)); result() } else state() }
                    if (first) state()
                    if (running) {
                        task()
                        if (!fixed && !pinned) foot()
                        else if (pinned && !aside && view.mode == Mode.WORKING) Card { Now(view, step, card = true) }
                        steps()
                    }
                    else {
                        if (!writing) {
                            if (!repairs && (!large || wide >= 360 && !low)) title()
                            if (!fixed) foot()
                            if (repairs) OtherSettings(ui, more, noKey)
                            if (!first) result()
                            routines()
                        }
                        samples()
                    }
                }
            }
            if (below) Box((if (two) Modifier else under(scroll, 0.dp, 0.dp)).then(inset).then(raised(ui, 0.dp)).fillMaxWidth(), Alignment.Center) {
                val width = if (two) Modifier.windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal)) else Modifier.widthIn(max = broad())
                Box(width.padding(horizontal = edge(), vertical = if (low && questionButtons) 4.dp else 12.dp)) { foot() }
            }
            // Under the whole request it stays as it is, only out of sight, and with it the cursor.
            if (writing) Writing(question, request, room, least, away = whole, beside = wide >= 600 && minOf(room, least) < 320.dp, modifier = raised(ui, 0.dp).then(inset), change = { if (typing) { ui.note = null; if (it.isEmpty()) empty() else request = it } },
                cancel = { empty(); close() }, all = { whole = true }) { send() }
        }
        if (writing && whole) Whole(question ?: words(S.home_title), question != null, request, low, inset, { whole = false }) { send() }
    }
}

/** So many milliseconds of what is drawn, so that it is over after the keyboard has moved and not in the middle of it. */
private suspend fun pass(time: Int) { val from = withFrameMillis { it }; while (withFrameMillis { it } < from + time) Unit }

/** A line above the buttons while a part of the page is hidden behind them. */
@Composable private fun under(scroll: ScrollState, edge: Dp = edge(), above: Dp = 12.dp): Modifier {
    val line = tones.hairline
    return Modifier.drawBehind { if (scroll.canScrollForward) drawRect(line, Offset(-edge.toPx(), -above.toPx()), Size(size.width + 2 * edge.toPx(), 1.dp.toPx())) }
}

/** The line with "Undo" stands above this. */
@Composable private fun raised(ui: Pages, more: Dp): Modifier {
    val unit = LocalDensity.current
    DisposableEffect(Unit) { onDispose { ui.foot = 0.dp } }
    return Modifier.onSizeChanged { ui.foot = with(unit) { it.height.toDp() } + more }
}

/** Android knows it without asking anybody. */
@Composable private fun online(): Boolean {
    val context = LocalContext.current
    val networks = remember { context.getSystemService(ConnectivityManager::class.java) }
    var there by remember { mutableStateOf(networks.activeNetwork != null) }
    DisposableEffect(Unit) {
        val watch = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) { there = true }
            override fun onLost(network: Network) { there = false }
        }
        networks.registerDefaultNetworkCallback(watch)
        onDispose { networks.unregisterNetworkCallback(watch) }
    }
    return there
}

/** Two columns that scroll on their own. Both are equally wide. */
@Composable private fun Columns(start: @Composable ColumnScope.() -> Unit, end: @Composable ColumnScope.() -> Unit, low: Boolean, foot: (@Composable () -> Unit)? = null) {
    val bars = Modifier.windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Bottom))
    val gap = if (low) 12.dp else 24.dp
    @Composable fun One(modifier: Modifier, left: Dp, right: Dp, content: @Composable ColumnScope.() -> Unit) =
        Column(modifier.verticalScroll(rememberScrollState()).padding(start = left, end = right), Arrangement.spacedBy(gap), content = content)
    Row(Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal + WindowInsetsSides.Top))) {
        // What has to stay in view stands below the words that scroll.
        Column(Modifier.weight(1f).fillMaxHeight()) {
            One(Modifier.weight(1f, false), edge(), 12.dp) { start(); if (foot == null) Spacer(Modifier.then(bars)) }
            foot?.let { Box(Modifier.padding(start = edge(), end = 12.dp, top = gap).then(bars).padding(bottom = 12.dp)) { it() } }
        }
        One(Modifier.weight(1f).fillMaxHeight(), 12.dp, edge()) { end(); Spacer(Modifier.then(bars)) }
    }
}

@Composable private fun Top(ui: Pages, low: Boolean, menu: Boolean) = Row(Modifier.fillMaxWidth().heightIn(min = if (low) 48.dp else 56.dp).padding(top = if (low && !menu) 0.dp else 8.dp), verticalAlignment = Alignment.CenterVertically) {
    val name = words(S.app_name)
    Row(Modifier.weight(1f).clearAndSetSemantics { }, Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
        Box(Modifier.size(32.dp), Alignment.Center) { if (tones.dark) Bars(Tones.lime, Modifier.requiredSize(38.dp)) else Mark(32.dp, RoundedCornerShape(10.dp)) }
        Text(name, style = Type.group, color = tones.ink)
    }
    if (menu) MenuPress(ui, longest(name, Type.group) + 56.dp + menuWide() <= LocalConfiguration.current.screenWidthDp.dp - edge() * 2, Modifier.padding(start = 12.dp))
}

@Composable private fun Status(ui: Pages, need: List<Need>, hears: Boolean, offline: Boolean, noKey: Boolean, compact: Boolean, refused: Boolean, muted: Boolean, typist: Boolean, allow: () -> Unit) {
    val hidden = remember(ui.refresh, ui.access) { Hands.live?.hiddenUntil ?: 0 }
    LaunchedEffect(hidden) { if (hidden > 0) { delay(hidden - System.currentTimeMillis() + 500); ui.refresh++ } }
    // The entire first repair opens its destination when the explanation would push both inputs out of sight. Then it begins with what a tap does.
    @Composable fun Repair(name: Int, hint: Int, action: String, short: String = action, failed: Boolean = false, click: () -> Unit) {
        if (!compact) return Notice(words(name), words(hint), action, failed = failed, click = click)
        val what = words(name)
        val room = LocalConfiguration.current.run { screenHeightDp >= 600 || screenWidthDp >= 600 }
        val ink = if (failed) tones.failed else tones.ask
        CompositionLocalProvider(LocalTones provides tones.copy(panel = if (failed) tones.failedFill else tones.askFill, ink = ink, second = tones.ink, hairline = ink)) {
            Rows({ Line(short, what.takeIf { room }, if (failed) R.drawable.s_error else R.drawable.s_warn, modifier = if (room) Modifier else Modifier.semantics { stateDescription = what }, open = click) })
        }
    }
    when (need.firstOrNull()) {
        null -> if (hidden > 0) State(words(S.home_hidden), words(S.home_hidden_until, time(hidden)), R.drawable.s_bubble, tones.second, opens = false) { Hands.live?.showAgain(); ui.refresh++ }
        else State(words(if (ui.settings.brain == BrainKind.NONE) S.home_ready_limited else S.home_ready), if (typist) words(S.home_type_ready) else brainOf(ui.settings), R.drawable.s_done, tones.green) { ui.open(Page.Thinking) }
        Need.PRIVATE -> Repair(S.home_damaged, S.home_damaged_out, words(S.home_repair_private), failed = true) { ui.open(Page.Private) }
        Need.SETUP -> State(words(S.home_setup), words(S.home_setup_go), R.drawable.s_warn, tones.ask) { ui.open(Page.Setup) }
        Need.BUBBLE -> Repair(S.home_off, if (hears) S.home_off_talk else S.home_off_type, words(S.home_connect), words(S.home_connect_app)) { ui.open(Page.Setup, "${CONNECT + 1}") }
        Need.EARS -> Repair(S.home_deaf, S.home_deaf_type, words(S.home_voice_settings)) { ui.open(Page.Voice) }
        Need.BRAIN -> if (offline) State(words(S.home_ready_limited), words(S.home_offline), R.drawable.s_done, tones.green) { ui.open(Page.Thinking) }
            else State(silence(ui.settings, noKey), words(if (noKey) S.home_key_enter else S.home_brain_check), R.drawable.s_warn, tones.ask) { ui.brain(noKey) }
        Need.MICROPHONE -> if (muted) Repair(S.home_mic, S.settings_blocked, words(S.home_mic_settings), click = allow)
            else Repair(S.home_mic, S.home_mic_type, words(if (refused) S.home_mic_settings else S.home_mic_on), words(if (refused) S.home_mic_settings else S.setup_talk_allow), click = allow)
    }
}

@Composable private fun OtherSettings(ui: Pages, needs: List<Need>, noKey: Boolean) = Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
    Group(words(S.home_other_settings))
    Rows(*needs.map<Need, @Composable () -> Unit> { one -> {
        when (one) {
            Need.BUBBLE -> Other(words(S.home_off), R.drawable.s_bubble) { ui.open(Page.Setup, "${CONNECT + 1}") }
            Need.EARS -> Other(words(S.home_deaf), R.drawable.s_mic_off) { ui.open(Page.Voice) }
            Need.MICROPHONE -> Other(words(S.home_mic), R.drawable.s_mic_off) { ui.open(Page.Permissions); ui.ring = Grant.Mic.id }
            Need.BRAIN -> Other(silence(ui.settings, noKey), R.drawable.s_brain) { ui.brain(noKey) }
            Need.SETUP -> Other(words(S.home_setup), R.drawable.s_warn) { ui.open(Page.Setup) }
            Need.PRIVATE -> Unit
        }
    } }.toTypedArray())
}

@Composable private fun Other(name: String, @DrawableRes sign: Int, click: () -> Unit) = Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).keyFrame(RoundedCornerShape(12.dp)).clickable(role = Role.Button, onClick = click).heightIn(min = 48.dp).padding(horizontal = 16.dp, vertical = 8.dp),
    verticalAlignment = Alignment.CenterVertically) {
    if (!large) Sign(sign, tones.ink, modifier = Modifier.padding(end = 12.dp))
    Text(name, Modifier.weight(1f), style = Type.button, color = tones.ink)
    Sign(R.drawable.s_chevron, tones.ink, 20.dp, Modifier.padding(start = 8.dp))
}

/** One line. In large text the words get the whole width, and the sign stands beside the first of them. */
@Composable private fun State(name: String, text: String, @DrawableRes sign: Int, tint: Color, opens: Boolean = true, click: () -> Unit) {
    if (!large) return Rows({ Line(name, text, sign, opens = opens, tint = tint, open = click) })
    Card(Modifier.clip(cardShape).keyFrame(cardShape).clickable(role = Role.Button, onClick = click), gap = 4.dp) {
        val ruler = rememberTextMeasurer()
        val unit = LocalDensity.current
        BoxWithConstraints {
            // A word that is too long beside the sign gets the line below it, whole. Signs are half as large again here.
            val word = with(unit) { name.split(' ').maxOf { ruler.measure(it, Type.row).size.width }.toDp() }
            val under = word > maxWidth - 48.dp - if (opens) 38.dp else 0.dp
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Row {
                    FirstLine(Type.row) { Sign(sign, tint, modifier = Modifier.padding(end = 12.dp)) }
                    if (under) Spacer(Modifier.weight(1f)) else Text(name, Modifier.weight(1f), style = Type.row, color = tones.ink)
                    if (opens) FirstLine(Type.row) { Sign(R.drawable.s_chevron, size = 20.dp, modifier = Modifier.padding(start = 8.dp)) }
                }
                if (under) Text(name, style = Type.row, color = tones.ink)
            }
        }
        Body(text)
    }
}

@Composable private fun brainOf(settings: Settings.All) = when (settings.brain) {
    BrainKind.NONE -> words(S.home_ready_short)
    BrainKind.CHATGPT -> words(S.home_ready_brain, words(S.plan_name))
    BrainKind.ANTHROPIC -> words(S.home_ready_brain, words(S.claude))
    BrainKind.ADDRESS -> AddressProvider.at(settings.address)?.let { words(S.home_ready_brain, it.title) } ?: words(S.home_ready_server)
}

private fun showQuestion(view: View, activity: Activity?) {
    // A yes only counts over the app that was asked about, so this page steps back from it.
    val about = view.asked?.app?.pack.orEmpty()
    if (about.isNotBlank() && about != activity?.packageName) activity?.moveTaskToBack(true)
    Hands.live?.showQuestion()
}

/** In a short viewport only the prompt and steps scroll. Keep the full explanation on Stop for TalkBack. */
@Composable private fun QuestionButtons(show: () -> Unit, stop: () -> Unit) = BoxWithConstraints {
    val label = words(S.home_show)
    val short = words(S.stop)
    val full = words(S.home_stop_question)
    val stack = longest(label, Type.button) + longest(short, Type.button) + 60.dp > maxWidth
    if (stack) Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Press(label, side = 8.dp, click = show)
        Press(full, side = 8.dp, click = stop)
    } else Row(Modifier.height(IntrinsicSize.Min), Arrangement.spacedBy(12.dp)) {
        Press(label, modifier = Modifier.weight(1f).fillMaxHeight(), side = 12.dp, click = show)
        Press(short, modifier = Modifier.widthIn(min = 72.dp).fillMaxHeight().semantics { contentDescription = full }, side = 12.dp, click = stop)
    }
}

/** It leads to the question in the bubble. It can never be answered from here. */
@Composable private fun Question(ui: Pages, view: View, button: Boolean) = Box(Modifier.semantics { if (!ui.access) liveRegion = LiveRegionMode.Polite }) {
    val activity = LocalActivity.current
    if (ui.access) Notice(words(S.home_question), view.question?.lineSequence()?.first(), words(S.home_show).takeIf { button }, sign = R.drawable.s_shield) { showQuestion(view, activity) }
    else Notice(words(S.home_question), words(S.home_question_off), words(S.home_connect), sign = R.drawable.s_shield) { ui.open(Page.Setup, "${CONNECT + 1}") }
}

@Composable private fun Result(ui: Pages, last: Last) {
    val t = tones
    // The same signs, words and colours as in History.
    val (sign, word, tint) = when (last.status) {
        Status.DONE -> Triple(R.drawable.s_check, S.home_done, t.green)
        Status.ANSWER -> Triple(R.drawable.s_check, S.home_answered, t.green)
        Status.ASK -> Triple(R.drawable.s_help, S.home_asked, t.ask)
        Status.DECLINED -> Triple(R.drawable.s_close, S.home_declined, t.second)
        Status.STOPPED -> Triple(R.drawable.s_stop, S.home_stopped, t.second)
        Status.UNPROVEN -> Triple(R.drawable.s_warn, S.home_unproven, t.ask)
        Status.FAIL, Status.ERROR -> Triple(R.drawable.s_error, S.home_failed, t.failed)
    }
    val open = last.page.isNotEmpty()
    Card(if (open) Modifier.clip(cardShape).keyFrame(cardShape).clickable(role = Role.Button) { ui.open(Page.Request, last.page) } else Modifier.semantics(mergeDescendants = true) {}) {
        @Composable fun Head(modifier: Modifier = Modifier) = FlowRow(modifier, horizontalArrangement = Arrangement.spacedBy(8.dp), itemVerticalAlignment = Alignment.CenterVertically) {
            Row { FirstLine(Type.button) { Sign(sign, tint, 20.dp, Modifier.padding(end = 8.dp)) }; Text(words(word), style = Type.button, color = tint) }
            if (last.at > 0) FactLines(time(last.at), Type.small)
        }
        @Composable fun Arrow(gap: Dp) { if (open) Sign(R.drawable.s_chevron, size = 20.dp, modifier = Modifier.padding(start = gap)) }
        // In large text the arrow stands beside the first line only, so that the words have the whole width.
        val apart = large && last.text.isNotBlank()
        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
            if (apart) Row { Head(Modifier.weight(1f)); FirstLine(Type.button) { Arrow(8.dp) } }
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f), Arrangement.spacedBy(4.dp)) {
                    if (!apart) Head()
                    if (last.text.isNotBlank()) Text(last.text, style = Type.said.own(last.text), color = t.ink)
                    if (last.notes.isNotBlank()) Hint(last.notes, Modifier.padding(top = 8.dp))
                }
                if (!apart) Arrow(12.dp)
            }
        }
    }
}

@Composable private fun time(at: Long): String = LocalContext.current.let { context ->
    val clock = DateFormat.getTimeFormat(context).format(at).replace(' ', '\u00A0')
    when (Instant.ofEpochMilli(at).atZone(ZoneId.systemDefault()).toLocalDate()) {
        LocalDate.now() -> clock
        LocalDate.now().minusDays(1) -> words(S.home_yesterday, clock)
        else -> DateUtils.formatDateTime(context, at, DateUtils.FORMAT_SHOW_DATE or DateUtils.FORMAT_ABBREV_MONTH or DateUtils.FORMAT_NO_YEAR)
    }
}

@Composable private fun RoutineChips(ui: Pages, names: List<String>, run: (String) -> Unit) = Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Group(words(S.routines), Modifier.weight(1f))
        val all = words(S.home_all_routines)
        Press(words(S.home_all), Kind.PLAIN, Modifier.offset(x = minOf(16.dp, edge()), y = 4.dp).semantics { contentDescription = all }) { ui.open(Page.Routines) }
    }
    BoxWithConstraints {
        val ruler = rememberTextMeasurer()
        val room = with(LocalDensity.current) { (maxWidth - 72.dp).roundToPx() }
        val does = words(S.home_run)
        // A name of three lines makes no chip any more. Then all are rows.
        if (names.any { ruler.measure(it, Type.button, constraints = Constraints(maxWidth = room)).lineCount > 2 })
            Rows(*names.map<String, @Composable () -> Unit> { name -> { Line(name, sign = R.drawable.s_repeat, opens = false, does = does) { run(name) } } }.toTypedArray())
        else Chips { for (name in names) Chip(name, R.drawable.s_repeat, does = does) { run(name) } }
    }
}

private class Choice(val text: String, @DrawableRes val sign: Int, val click: () -> Unit)

/** The first is the main one and takes 60 % of the width. If a word would not fit, they stand under each other. */
@Composable private fun Choices(first: Choice, second: Choice, low: Boolean, across: Boolean) = BoxWithConstraints(Modifier.fillMaxWidth()) {
    val ruler = rememberTextMeasurer()
    // The word with its sign and the room at both sides.
    fun wide(choice: Choice) = ruler.measure(choice.text, Type.button, softWrap = false).size.width
    val unit = LocalDensity.current
    val (a, b) = with(unit) { wide(first).toDp() + 70.dp to wide(second).toDp() + 70.dp }
    val room = maxWidth - 12.dp
    @Composable fun One(choice: Choice, kind: Kind, modifier: Modifier) = Press(choice.text, kind, modifier, choice.sign, high = 64.dp, side = if (unit.fontScale > 1f) 12.dp else 20.dp, click = choice.click)
    if (across) Row(horizontalArrangement = Arrangement.spacedBy(24.dp)) {
        One(first, Kind.MAIN, Modifier.weight(1f)); One(second, Kind.OTHER, Modifier.weight(1f))
    } else if (large && !low || a + b > room) Column(verticalArrangement = Arrangement.spacedBy(12.dp)) { One(first, Kind.MAIN, Modifier.fillMaxWidth()); One(second, Kind.OTHER, Modifier.fillMaxWidth()) }
    else Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        One(first, Kind.MAIN, Modifier.width((room * .6f).coerceIn(a, room - b))); One(second, Kind.OTHER, Modifier.weight(1f))
    }
}

/** Stands where Talk and Type were, with the newest step. "Stop" goes below it before a word would break. */
@Composable private fun Busy(view: View, step: Event.Did?, stop: () -> Unit) = BoxWithConstraints {
    val t = tones
    val button = words(S.stop)
    val below = large || maxWidth / LocalDensity.current.fontScale < 240.dp
    val shape = RoundedCornerShape(if (below) 22.dp else 36.dp)
    val face = Modifier.fillMaxWidth().clip(shape).background(t.panel).border(1.dp, t.edge, shape)
    if (below) Column(face.padding(16.dp), Arrangement.spacedBy(12.dp)) {
        Now(view, step, card = true)
        Press(button, sign = R.drawable.s_stop, click = stop)
    } else Row(face.heightIn(min = 72.dp).padding(start = 20.dp, end = 8.dp, top = 8.dp, bottom = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        Now(view, step, Modifier.weight(1f).padding(end = 12.dp))
        Press(button, modifier = Modifier, sign = R.drawable.s_stop, click = stop)
    }
}

/** It speaks also of a step that is too long to stand here: that one is in the list, and a row that has just come stays silent. In a [card] the ring and the words stand in line with those of the list. */
@Composable private fun Now(view: View, step: Event.Did?, modifier: Modifier = Modifier, card: Boolean = false) = Row(modifier, verticalAlignment = if (card) besideFirst(Type.body) else Alignment.CenterVertically) {
    val sign = 24.dp * if (large) 1.5f else if (roomy) 1f else 1.25f
    val news = view.steps.lastOrNull()?.let { wholly(it) }
    Box(Modifier.size(sign), Alignment.Center) { Turning(tones.green, Modifier.size(if (card) sign * 5 / 6 else sign)) }
    Box(Modifier.padding(start = if (card) 16.dp else 12.dp).semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite; if (news != null) contentDescription = news }) { if (step == null) Text(words(S.home_moment), style = Type.body, color = tones.ink) else Told(step) }
}

@Composable private fun Told(step: Event.Did) = wholly(step).let { Text(it, style = Type.body.own(it), color = tones.ink) }

/** On a low, wide screen two buttons stand beside each other in large text, too: under each other they would leave no room for the page. */
@Composable private fun Both(low: Boolean, first: @Composable (Modifier) -> Unit, second: @Composable (Modifier) -> Unit) {
    if (low && large && LocalConfiguration.current.screenWidthDp >= 600) Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) { second(Modifier.weight(1f)); first(Modifier.weight(1f)) }
    else Pair(turned = true, first = first, second = second)
}

/** What is being done, or heard. */
@Composable private fun Task(view: View, listening: Boolean, bars: Boolean, loud: () -> Float) {
    val t = tones
    if (!listening) return Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        // A question says for itself that it waits.
        if (view.mode != Mode.ASKING) Text(words(when {
            !view.planning -> S.home_working
            view.steps.isEmpty() -> S.wake_plan
            else -> S.wake_next
        }), Modifier.semantics { heading() }, style = Type.button, color = t.green)
        if (view.heard.isNotBlank()) Text(view.heard, Modifier.semantics { heading() }, style = (if (view.heard.length <= 90 && LocalConfiguration.current.screenHeightDp >= 480) Type.page else Type.said).own(view.heard).copy(lineBreak = LineBreak.Heading), color = t.ink)
    }
    // Near-black by day, too. The lime bars need it.
    val night = (if (t.strong) Tones.strong(Tones.night) else Tones.night).let { if (t.dark) t else it.copy(panel = it.canvas, hairline = it.edge) }
    CompositionLocalProvider(LocalTones provides night) {
        Card(gap = 16.dp) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                if (bars) Sign(R.drawable.s_mic, night.green)
                // Without the living ones the five bars still follow the voice, so that one can see that it hears.
                else Box(Modifier.size(56.dp).background(night.action, CircleShape), Alignment.Center) { Bars(night.onAction, Modifier.size(36.dp)) { .35f + .65f * loud().coerceIn(0f, 1f) } }
                Text(words(if (view.wake == View.Wake.ARMED) S.wake_wait else S.home_listening), Modifier.padding(start = 12.dp).semantics { heading(); liveRegion = LiveRegionMode.Polite }, style = Type.group, color = night.ink)
            }
            if (bars) LivingBars(loud = loud)
            Text(view.heard.ifBlank { view.outcome?.answer?.takeIf { view.following } ?: words(if (view.wake == View.Wake.ARMED) S.wake_limit else S.home_title) }, style = Type.page, color = if (view.heard.isBlank()) night.second else night.ink)
        }
    }
}

/** What is finished, and an answer while it is being written. The newest step stands below, beside "Stop". */
@Composable private fun Steps(view: View, step: Event.Did?) {
    val t = tones
    val finished = if (step == null) view.steps else view.steps.dropLast(1)
    if (view.answer.isNotBlank()) Card { Text(view.answer, style = Type.said.own(view.answer), color = t.ink) }
    if (finished.isEmpty()) return
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Group(words(S.home_steps))
        Rows(*finished.map<Event.Did, @Composable () -> Unit> { did -> {
            val done = AnnotatedString(words(S.home_done))
            Row(Modifier.fillMaxWidth().semantics(mergeDescendants = true) {}.heightIn(min = 56.dp).padding(horizontal = 16.dp, vertical = 12.dp), Arrangement.spacedBy(16.dp), besideFirst(Type.body)) {
                // As text, so that TalkBack reads it together with the step and not in its place.
                Box(Modifier.semantics { if (did.ok) text = done }) { Sign(if (did.ok) R.drawable.s_done else R.drawable.s_error, if (did.ok) t.green else t.failed) }
                Told(did)
            }
        } }.toTypedArray())
    }
}

/** How many lines the field has, [alone] and with the way to the whole request. [short]: that way stands beside it, not below. */
private data class Fit(val alone: Int, val linked: Int, val short: Boolean)

/** The panel above the keyboard. Enter makes a new line, only the button sends. [room] is what is left now, and [least] what the keyboard leaves, once it stands still: the field grows into that, and both buttons always fit.
 * What does not fit into the field can be read with one tap. Meanwhile the panel is [away]. */
@Composable private fun Writing(question: String?, request: String, room: Dp, least: Dp, away: Boolean, beside: Boolean, modifier: Modifier, change: (String) -> Unit, cancel: () -> Unit, all: () -> Unit, send: () -> Unit) {
    val title = question ?: words(S.home_title)
    val t = tones
    val unit = LocalDensity.current
    val shape = RoundedCornerShape(topStart = 22.dp, topEnd = 22.dp)
    val here = remember { FocusRequester() }
    val focus = LocalFocusManager.current
    val ruler = rememberTextMeasurer()
    val calm = least != Dp.Infinity
    var kept by remember { mutableStateOf<Fit?>(null) }
    val wide = LocalConfiguration.current.screenWidthDp
    val tight = room < if (large) 480.dp else if (wide < 360) 360.dp else 240.dp
    val gap = if (tight) 8.dp else 12.dp
    // From Android 14 on large text grows less than small text. The space between lines follows the letters.
    val line = with(unit) { Type.body.fontSize.toDp() } * (Type.body.lineHeight.value / Type.body.fontSize.value)
    // How high a button is with one line, and the field with one.
    val button = with(unit) { Type.button.fontSize.toDp() } * (Type.button.lineHeight.value / Type.button.fontSize.value) + 20.dp
    val one = 28.dp + line
    // Give the question up to two lines before spending space on a second row of buttons.
    val action = maxOf(56.dp, button)
    // So a round button stands beside the middle of the others.
    val lift = Modifier.padding(bottom = (action - 48.dp) / 2)
    val asks = if (question == null) null else ruler.measure(title, Type.group.own(title), constraints = Constraints(maxWidth = with(unit) { (minOf(wide.dp, 600.dp) - edge() * 2).roundToPx() }))
    val heading = if (asks == null) 0.dp else with(unit) { asks.getLineBottom(minOf(asks.lineCount, 2) - 1).toDp() + gap }
    val buttons = if (large || wide < 320 || unit.fontScale >= 1.3f) action * 2 + gap else action
    val tiny = !beside && tight && (room < 16.dp + one + gap + heading + buttons || question != null && large && wide < 320)
    val showTitle = !beside && (!tight || question != null && room >= one + heading + action + 16.dp)
    /** How many lines there are in a field as wide as this, with its cross. */
    fun lines(wide: Dp) = ruler.measure(request, Type.body, constraints = Constraints(maxWidth = with(unit) { (wide - 70.dp).roundToPx() }.coerceAtLeast(1))).lineCount
    /** [free] is the height for the field. Without the keyboard it stays as high as it was with it. */
    @Composable fun fit(free: Dp, link: Dp): Fit {
        fun lines(high: Dp) = if (tiny || !calm) 1 else (1 + (high - one) / line).toInt().coerceAtLeast(1)
        val short = link == 0.dp || tiny || free < one + link
        val now = kept?.takeIf { room > least } ?: Fit(lines(free), lines(if (short) free else free - link), short)
        SideEffect { if (calm && room <= least) kept = now }
        return now
    }
    @Composable fun Field(most: Int, named: Boolean, modifier: Modifier = Modifier) {
        LaunchedEffect(away) { if (away) focus.clearFocus() else here.requestFocus() }
        Entry(title, request, change, modifier.focusRequester(here), hint = if (tight && !showTitle) null else "", named = named, title = beside || tight && !showTitle,
            multiline = true, most = most, keys = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences))
    }
    @Composable fun Do(modifier: Modifier) = Press(words(S.home_do), Kind.MAIN, modifier, enabled = request.isNotBlank(), click = send)
    @Composable fun Cancel(modifier: Modifier) = Press(words(S.cancel), modifier = modifier, side = if (unit.fontScale > 1f) 12.dp else 20.dp, click = cancel)
    /** The field, and beside it the way to the whole request where a line of its own would take the field's place. */
    @Composable fun Short(most: Int, named: Boolean, more: Boolean) = Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.Bottom) {
        Field(most, named, Modifier.weight(1f))
        if (more) RoundPress(R.drawable.s_expand, words(S.home_show_all), lift, tint = t.green, click = all)
    }
    val high = if (large || room < 480.dp) room else room - 96.dp
    val sides = if (tiny && !showTitle) 0.dp else if (tight) 8.dp else 16.dp
    val between = if (tiny) 4.dp else gap
    // The way to the whole question, where it has no room above the field. All of the answer is there too, so it needs no way of its own.
    @Composable fun Again(modifier: Modifier = Modifier) = RoundPress(R.drawable.s_eye, words(S.home_show), modifier, tint = t.green, click = all)
    val gone = if (away) Modifier.layout { it, size -> it.measure(size); layout(0, 0) { } } else Modifier
    Box(gone.then(modifier).fillMaxWidth().heightIn(max = high).clip(shape).background(t.panel).border(1.dp, t.hairline, shape), Alignment.TopCenter) {
        if (beside) Row(Modifier.padding(horizontal = edge(), vertical = 8.dp), Arrangement.spacedBy(12.dp), Alignment.Bottom) {
            BoxWithConstraints(Modifier.weight(1f)) {
                val name = if (question == null) if (large) 0.dp else line + 6.dp
                    else with(unit) { ruler.measure(title, Type.body.own(title), constraints = Constraints(maxWidth = maxWidth.roundToPx())).size.height.toDp() + 6.dp }.takeIf { it <= maxHeight - one } ?: 0.dp
                val most = fit(maxHeight - name, 0.dp).alone
                val eye = question != null && name == 0.dp
                val long = !eye && calm && lines(maxWidth) > most
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.Bottom) {
                    Box(Modifier.weight(1f)) { Short(most, name > 0.dp, long) }
                    if (eye) Again(lift)
                }
            }
            if (question != null) RoundPress(R.drawable.s_close, words(S.cancel), lift, click = cancel) else Cancel(Modifier)
            Do(Modifier)
        }
        else Column(Modifier.widthIn(max = 600.dp).padding(horizontal = edge(), vertical = sides), Arrangement.spacedBy(between)) {
            if (showTitle) if (question != null) Asked(title, Type.group.own(title), high - sides * 2 - between * 2 - one - if (tiny) action else buttons, title = true)
                else Text(title, Modifier.semantics { heading() }, style = Type.group.own(title), color = t.ink, maxLines = if (room < 480.dp) 2 else 4, overflow = TextOverflow.Ellipsis)
            val eye = tiny && question != null && !showTitle
            BoxWithConstraints(Modifier.weight(1f, false)) {
                val fit = fit(maxHeight, gap + maxOf(48.dp, button))
                val more = calm && lines(maxWidth) > fit.alone
                Column(verticalArrangement = Arrangement.spacedBy(gap)) {
                    Short(if (more) fit.linked else fit.alone, false, more && fit.short && !eye)
                    if (more && !fit.short) Press(words(S.home_show_all), Kind.PLAIN, sign = R.drawable.s_expand, click = all)
                }
            }
            if (tiny) BoxWithConstraints {
                val space = maxWidth - 8.dp
                val cancelName = words(S.cancel)
                val doName = words(S.home_do)
                val cancelWidth = with(unit) { ruler.measure(cancelName, Type.button, softWrap = false).size.width.toDp() } + 24.dp
                val doWidth = with(unit) { ruler.measure(doName, Type.button, softWrap = false).size.width.toDp() } + 24.dp
                Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(8.dp), Alignment.CenterVertically) {
                    if (question != null || cancelWidth + doWidth > space) RoundPress(R.drawable.s_close, cancelName, click = cancel)
                    else Press(cancelName, modifier = Modifier.width((space / 2).coerceIn(cancelWidth, space - doWidth)), side = 12.dp, click = cancel)
                    if (eye) Again()
                    Press(doName, Kind.MAIN, Modifier.weight(1f), enabled = request.isNotBlank(), side = 12.dp, click = send)
                }
            } else Pair(gap, turned = true, first = { Do(it) }, second = { Cancel(it) })
        }
    }
}

/** The whole request in place of the page, to read it before it is done. The keyboard is away meanwhile, the cursor stays where it was. */
@Composable private fun Whole(title: String, asked: Boolean, request: String, low: Boolean, modifier: Modifier, back: () -> Unit, send: () -> Unit) {
    val scroll = rememberScrollState()
    Column(Modifier.fillMaxSize().background(tones.canvas).pointerInput(Unit) { detectTapGestures { } }.semantics { paneTitle = title }.then(modifier), horizontalAlignment = Alignment.CenterHorizontally) {
        Column(Modifier.weight(1f).widthIn(max = 600.dp).fillMaxWidth().verticalScroll(scroll).padding(horizontal = edge(), vertical = if (low) 8.dp else 16.dp), Arrangement.spacedBy(12.dp)) {
            if (!low || !large || asked) Text(title, Modifier.semantics { heading() }, style = Type.group.own(title), color = tones.ink)
            Text(request, style = Type.said.own(request), color = tones.ink)
        }
        Box(Modifier.widthIn(max = 600.dp).padding(horizontal = edge(), vertical = 12.dp).then(under(scroll))) {
            Both(low, first = { Press(words(S.home_do), Kind.MAIN, it, enabled = request.isNotBlank(), click = send) }, second = { Press(words(S.home_go_on), modifier = it, side = 12.dp, click = back) })
        }
    }
}
