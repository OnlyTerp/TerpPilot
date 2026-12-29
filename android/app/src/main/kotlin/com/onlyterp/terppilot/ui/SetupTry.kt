package com.onlyterp.terppilot.ui

import android.content.Intent
import android.provider.AlarmClock
import android.view.accessibility.AccessibilityManager
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.LineBreak
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleStartEffect
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.kit.Kind
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch
import terp.core.*
import terp.core.View.Mode

/** The same request: the same words, or other words with the same meaning ("for 10 minutes"). */
internal fun fits(words: String, request: String): Boolean {
    fun plain(text: String) = text.trim().trimEnd('.', '!', '?').trim()
    if (plain(words).equals(plain(request), ignoreCase = true)) return true
    val move = Reflexes.read(request, null, emptyList())
    return (move is Move.Do || move is Move.Tell) && Reflexes.read(words, null, emptyList()) == move
}

/** While step 5 is on the screen, one request gets through and no other. To stop, and to answer a question, works as always. */
class OneOnly(private val ears: Ears, private val fresh: () -> Boolean, private val no: (String) -> String) : Ears by ears {
    override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit): String {
        val first = fresh()
        val example = allowed
        val words = ears.listen(onPartial, onLevel)
        val only = example ?: allowed ?: return words
        if (!first || words.isBlank() || may(words, only)) return words
        throw Down(no(only))
    }

    companion object {
        @Volatile var allowed: String? = null
        /** How often something else was typed at the bubble. */
        val others = MutableStateFlow(0)

        private fun may(words: String, only: String? = allowed) = only == null || fits(words, only) || Reflexes.read(words, null, emptyList()) == Move.Stop
        /** End only listening begun during this visit, even if the ears were still waiting for silence. */
        fun practise(session: Session, request: String): () -> Unit = synchronized(session) {
            val before = session.listening
            allowed = request
            val book = session.routines
            session.routines = null
            return@synchronized {
                synchronized(session) {
                    if (session.listening != before) session.cancelListening()
                    allowed = null
                    session.routines = book
                }
            }
        }
        /** Asked before anything of a typed request starts. */
        fun lets(words: String) = may(words).also { if (!it) others.value++ }
    }
}

/** What came of it. [DONE]: it is certain. [ASKED]: Clock got it, and nobody can look inside Clock. [FAILED]: it was understood and did not work. [TROUBLE]: it did not come that far.
 * [CUT]: it was stopped, or Android closed the app in the middle of it. The timer may be running already. */
internal enum class Tried { NOT, SILENT, TROUBLE, FAILED, CUT, ASKED, DONE;
    val practice get() = this == NOT || this == SILENT || this == TROUBLE
}

/** What the page shows after [now], or null if that changes nothing. [text] is what TerpPilot said about it, and [notes] what else there is to know. */
internal class Try(val tried: Tried, val text: String = "", val notes: String = "") {
    companion object {
        fun after(before: View, now: View, request: String): Try? {
            val outcome = now.outcome
            return when {
                now.mode == Mode.LISTENING || now.mode == Mode.WORKING -> Try(Tried.NOT)
                now.mode == Mode.IDLE && before.mode == Mode.LISTENING -> Try(Tried.SILENT)
                // A sum can simply be asked again. A timer would run twice.
                outcome?.status == Status.STOPPED && before.mode == Mode.WORKING && fits(before.heard, request) && Reflexes.read(request, null, emptyList()) is Move.Do -> Try(Tried.CUT)
                now.mode != Mode.DONE || outcome == null || outcome.status == Status.STOPPED || now.heard.isNotBlank() && !fits(now.heard, request) -> null
                outcome.status == Status.DONE || outcome.status == Status.ANSWER -> Try(Tried.DONE, outcome.answer, outcome.notes)
                outcome.status == Status.UNPROVEN -> Try(Tried.ASKED, outcome.answer, outcome.notes)
                else -> Try(if (now.heard.isBlank()) Tried.TROUBLE else Tried.FAILED, outcome.answer, outcome.notes)
            }
        }
    }
}

@Composable internal fun Setup.Try() {
    val session = ui.app.session
    // The timer needs the clock app, and so the service. A sum works without anything.
    val timer = ui.access
    val request = words(if (timer) S.setup_try_timer else S.setup_try_sum)
    val only = words(S.setup_try_only, level(request))
    var tried by rememberSaveable(request) { mutableStateOf(Tried.NOT) }
    var said by rememberSaveable(request) { mutableStateOf("") }
    var notes by rememberSaveable(request) { mutableStateOf("") }
    var typing by rememberSaveable { mutableStateOf(false) }
    val deaf = speechOfPhone(ui)?.state?.cannot == true
    val here = typing || deaf || !ui.access || !bubbleThere(ui)
    val hold = !ui.microphone || remember(ui.refresh) { ui.requests.getBoolean(PREFERS, false) }
    val life = LocalLifecycleOwner.current.lifecycle
    // Nor may a routine of theirs that has the same name run in its place.
    LifecycleStartEffect(request) {
        val leave = OneOnly.practise(session, request)
        onStopOrDispose { leave() }
    }
    LaunchedEffect(request) {
        session.dismiss()       // the result of something else, from before
        val count = OneOnly.others.value
        launch { OneOnly.others.collect { if (it != count) { tried = Tried.TROUBLE; said = only; notes = "" } } }
        var before = session.view.value
        session.view.collect { now ->
            // Begun just now in a way that nobody thought of. What was spoken or typed at the bubble is held back sooner.
            if (now.mode == Mode.WORKING && before.mode != Mode.WORKING && now.heard.isNotBlank() && !fits(now.heard, request)) {
                if (life.currentState.isAtLeast(Lifecycle.State.STARTED)) { session.stop(); tried = Tried.TROUBLE; said = only; notes = "" }
            } else Try.after(before, now, request)?.let { tried = it.tried; said = it.text; notes = it.notes }
            before = now
        }
    }
    val now by session.view.collectAsState()
    val reader = remember(ui.refresh) { ui.app.getSystemService(AccessibilityManager::class.java).isTouchExplorationEnabled }
    val unfinished = ui.app.unfinished
    val cut by unfinished.cut.collectAsState()
    TryView(timer, if (timer && cut && tried == Tried.NOT) Tried.CUT else tried, said, here, hold, reader, now.mode == Mode.WORKING,
        type = { unfinished.seen(); typing = true; tried = Tried.NOT }, again = { unfinished.seen(); session.talk() }, say = session::say, seen = unfinished::seen, notes = notes) {
        ui.toAndroid(S.setup_try_no_clock, Intent(AlarmClock.ACTION_SHOW_TIMERS))
    }
}

@Composable internal fun Setup.TryView(timer: Boolean, tried: Tried, said: String, here: Boolean, hold: Boolean, reader: Boolean, busy: Boolean,
    type: () -> Unit, again: () -> Unit, say: (String) -> Unit, seen: () -> Unit = { }, notes: String = "", show: () -> Unit) {
    val request = words(if (timer) S.setup_try_timer else S.setup_try_sum)
    val only = words(S.setup_try_only, level(request))
    val done = tried == Tried.DONE || tried == Tried.ASKED
    val failed = tried == Tried.FAILED || tried == Tried.CUT
    var text by rememberSaveable(request) { mutableStateOf(request) }
    var wrong by rememberSaveable(request) { mutableStateOf(false) }
    val scroll = rememberScrollState()
    val send = { wrong = !fits(text, request); if (!wrong) say(text) }
    // Nobody needs it while typing, and it would lie beside the keyboard.
    val bubble = timer && !here && tried.practice
    if (timer && !bubble) WithoutBubble(ui.access)
    val keyboard = R.drawable.s_keyboard.takeUnless { large }
    val first = compact && !hold && !here && tried == Tried.NOT
    // On a narrow phone buttons at the bottom would push away what they are to say, so both come after it.
    val pinTalk = first && LocalConfiguration.current.screenWidthDp >= 360
    @Composable fun Speak() = Press(words(S.setup_try_bubble), Kind.MAIN, sign = R.drawable.s_mic.takeUnless { large }, click = again)
    Step(words(S.setup_try), ended = done || failed, later = if (first && !pinTalk) ({ }) else null, scroll = scroll, bottom = {
        when {
            done -> Press(words(S.setup_continue), Kind.MAIN, click = next)
            failed -> { Press(words(S.setup_continue), Kind.MAIN) { if (tried == Tried.CUT) seen(); next() }; Press(words(S.setup_try_again), click = if (here || hold) type else again) }
            here -> Press(words(S.setup_try_do), Kind.MAIN, busy = busy, click = send)
            hold -> Press(words(S.setup_try_here), Kind.MAIN, sign = keyboard, click = type)
            tried == Tried.NOT -> {
                if (pinTalk) Speak()
                Press(words(S.setup_try_type), Kind.PLAIN, sign = keyboard, click = type)
            }
            else -> { Press(words(S.setup_try_again), Kind.MAIN, sign = R.drawable.s_mic.takeUnless { large }, click = again); Press(words(S.setup_try_type), sign = keyboard, click = type) }
        }
    }) {
        if (done) {
            val asked = tried == Tried.ASKED
            Card(Modifier.padding(top = 8.dp), pad = 20.dp, gap = 16.dp) {
                Row(Modifier.fillMaxWidth().semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }, Arrangement.spacedBy(16.dp)) {
                    if (!large) { if (asked) Sign(R.drawable.s_timer, tones.green, 40.dp) else Tick(40.dp) }
                    Column(Modifier.weight(1f), Arrangement.spacedBy(4.dp)) {
                        if (timer) {
                            Text(words(if (asked) S.setup_try_asked else S.setup_try_set), style = Type.quote, color = tones.ink)
                            Body(words(if (asked) S.setup_try_asked_more else S.setup_try_set_more))
                        } else {
                            Body(level(request)); Text(said, style = Type.quote, color = tones.ink)
                            if (notes.isNotBlank()) Hint(notes, Modifier.padding(top = 8.dp))
                        }
                    }
                }
                if (timer) Press(words(S.setup_try_show), sign = R.drawable.s_timer.takeUnless { large }, high = 48.dp, side = 8.dp, click = show)
            }
            return@Step
        }
        val trouble = said.ifBlank { only }
        if (tried != Tried.NOT) Box(Modifier.semantics { liveRegion = LiveRegionMode.Polite }) {
            if (tried == Tried.CUT) Notice(words(S.home_cut), words(S.home_cut_look))
            else if (failed) Notice(if (timer) words(S.setup_try_failed) else said, (if (timer && said.isNotBlank()) "$said " else "") + words(S.setup_try_failed_go), failed = true)
            else Notice(if (tried == Tried.SILENT) words(S.setup_try_silent) else trouble)
        }
        if ((failed || tried == Tried.TROUBLE) && tried != Tried.CUT && notes.isNotBlank()) Hint(notes)
        if (tried == Tried.CUT) Press(words(S.setup_try_show), sign = R.drawable.s_timer.takeUnless { large }, click = show)
        if (failed) return@Step
        if (here) Entry(words(S.setup_try_field), text, { text = it; wrong = false }, wrong = if (wrong) only else null, lines = 2, most = 10,
            keys = KeyboardOptions(imeAction = ImeAction.Done), actions = KeyboardActions(onDone = { send() }))
        else {
            // The card may have said it just now.
            if (tried != Tried.TROUBLE || trouble != only) Column(Modifier.semantics(mergeDescendants = true) { }, Arrangement.spacedBy(8.dp)) {
                Body(if (!hold) words(S.setup_try_say) else if (reader) words(S.setup_try_actions, words(S.bubble_write)) else words(S.setup_try_write))
                Text(words(S.setup_try_quoted, level(request)), style = Type.quote.undivided.copy(lineBreak = LineBreak.Heading), color = tones.ink)
            }
            if (!pinTalk && !hold && tried == Tried.NOT) Speak()
            if (bubble && tried == Tried.NOT) Landing(ui, scroll)
        }
    }
}
