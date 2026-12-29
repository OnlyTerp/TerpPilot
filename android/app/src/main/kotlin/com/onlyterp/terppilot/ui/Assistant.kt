package com.onlyterp.terppilot.ui

import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.os.PowerManager
import android.os.SystemClock
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.Window
import android.view.WindowManager.LayoutParams
import android.view.accessibility.AccessibilityWindowInfo
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleStartEffect
import com.onlyterp.terppilot.R.drawable as D
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Microphone
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.bubble.Rolls
import com.onlyterp.terppilot.bubble.Room
import com.onlyterp.terppilot.bubble.Typing
import com.onlyterp.terppilot.bubble.across
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.hands.reopenBubble
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.services.PhoneText
import com.onlyterp.terppilot.spoken
import com.onlyterp.terppilot.voice.canHear
import com.onlyterp.terppilot.widgets.idle
import com.onlyterp.terppilot.widgets.unlocked
import kotlinx.coroutines.*
import terp.core.View
import terp.core.View.Mode

// Another app can summon the assistant just as a finger comes down. Count from the first down, never the lift.
internal fun touchCounts(began: Long, front: Long?) = front != null && began - front >= 500
internal fun keyCounts(began: Long, front: Long?) = front != null && (began == 0L || began >= front)

internal enum class Assist { Open, Show, Stop, Done, Talk, Type, Run }
internal fun allowed(action: Assist, before: View, now: View, unlocked: Boolean, ready: Boolean, bubble: Boolean): Boolean = when {
    !unlocked -> false
    now.mode == Mode.ASKING || now.question != null -> action == Assist.Show
    !idle(now) -> before.mode == now.mode && before.run == now.run && (action == Assist.Stop || action == Assist.Done && now.mode == Mode.LISTENING)
    action == Assist.Open -> true
    !ready || before !== now -> false
    else -> action == Assist.Type || action == Assist.Run || action == Assist.Talk && bubble
}

private fun Context.awake() = unlocked() && getSystemService(PowerManager::class.java).isInteractive
private fun Terp.bubbleAvailable() = Hands.live?.hiddenUntil == 0L && look.all.showBubble && look.all.away <= System.currentTimeMillis()

class Assistant : ComponentActivity() {
    private var front: Long? = null
    private var next: (() -> Unit)? = null

    override fun attachBaseContext(newBase: Context) = super.attachBaseContext(newBase.spoken())

    override fun onCreate(savedInstanceState: Bundle?) {
        // Discard even the action. No app-supplied data goes to Compose or the activity's intent listeners.
        setIntent(Intent())
        super.onCreate(savedInstanceState)
        if (!awake()) { finish(); return }
        Terp.here.reopenBubble()
        window.decorView.filterTouchesWhenObscured = true
        val original = window.callback
        window.callback = object : Window.Callback by original {
            override fun dispatchKeyEvent(event: KeyEvent) = !keyCounts(event.downTime, front) || original.dispatchKeyEvent(event)
        }
        window.addFlags(LayoutParams.FLAG_SECURE or LayoutParams.FLAG_DRAWS_SYSTEM_BAR_BACKGROUNDS)
        enableEdgeToEdge(SystemBarStyle.dark(0), SystemBarStyle.dark(0))
        val app = Terp.here
        val ready = app.settings.all.welcomed
        setContent {
            val look by app.look.view.collectAsState()
            val view by app.session.view.collectAsState()
            val connected by Hands.connected.collectAsState()
            val ears = remember { canHear(this, app.settings.all) }
            val away = bubbleAway(maxOf(look.away, Hands.live?.hiddenUntil ?: 0L))
            val names by produceState<List<String>?>(emptyList(), ready) {
                if (ready) value = withContext(Dispatchers.IO) { app.routines.read()?.take(3)?.map { it.name } }
            }
            var draft by rotating("assistantDraft") { mutableStateOf<String?>(null) }
            var reviewing by remember(idle(view)) { mutableStateOf(false) }
            // What is typed now answers it, the same as in the bubble and on Home.
            val asked = remember(draft == null) { view.asks(System.currentTimeMillis()) }
            val turns by Microphone.changed.collectAsState()
            val shut = remember(turns) { Microphone.shut(this) }
            // Even an earlier answer could cover the controls while this window is visible.
            LifecycleStartEffect(connected) {
                val hands = Hands.live
                hands?.conceal(true)
                onStopOrDispose { hands?.conceal(false) }
            }
            OwnWindow(connected = connected)
            Dressed(look) {
                AssistantCard(view, ready, connected && look.showBubble && !away, ears, names, draft, { draft = it }, reviewing, { reviewing = it }, { finish() }, asked, shut) { action, text ->
                    if (!isFinishing && hasWindowFocus() && allowed(action, view, app.session.view.value, awake(), app.settings.all.welcomed, app.bubbleAvailable())) {
                        if (action == Assist.Type) draft = "" else leave(action, view, text)
                    }
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        front = if (hasWindowFocus()) SystemClock.uptimeMillis() else null
        super.onNewIntent(Intent())
        if (!awake()) finish()
    }

    override fun onResume() {
        super.onResume()
        if (!awake()) finish()
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        front = if (hasFocus) SystemClock.uptimeMillis() else null
    }

    override fun dispatchTouchEvent(event: MotionEvent): Boolean {
        if (!touchCounts(event.downTime, front)) event.action = MotionEvent.ACTION_CANCEL
        return super.dispatchTouchEvent(event)
    }

    private fun leave(action: Assist, before: View, text: String) {
        val app = Terp.here
        val session = app.session
        fun home(page: Page = Page.Home) = startActivity(Intent(this, MainActivity::class.java).putExtra(MainActivity.PAGE, page.name).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        when (action) {
            Assist.Show -> Hands.live?.showQuestion() ?: home()
            Assist.Open -> home(if (text == Page.Routines.name) Page.Routines else Page.Home)
            Assist.Stop, Assist.Done -> synchronized(session) {
                if (allowed(action, before, session.view.value, awake(), true, false)) {
                    if (action == Assist.Done) session.talk(null) else session.stop()
                }
            }
            Assist.Type -> return
            Assist.Run, Assist.Talk -> {
                val overApp = app.bubbleAvailable()
                if (!overApp) home()
                next = { app.startRequest(action, before, text, overApp) }
            }
        }
        finish()
    }

    override fun onStop() {
        super.onStop()
        val start = next
        next = null
        start?.invoke()
    }
}

// The activity is closing. Give the other app time to return, then check the lock and the same idle session again.
private fun Terp.startRequest(action: Assist, before: View, text: String, overApp: Boolean) {
    CoroutineScope(Dispatchers.Main).launch {
        if (overApp) {
            var tries = 20
            while (tries-- > 0 && awake() && Hands.live?.front()?.let { it.window.type == AccessibilityWindowInfo.TYPE_APPLICATION && it.pack != packageName } != true)
                delay(100)
        }
        synchronized(session) {
            if (allowed(action, before, session.view.value, awake(), settings.all.welcomed, bubbleAvailable())) {
                if (action == Assist.Talk) session.talk(null) else session.say(text)
            }
        }
    }
}

@Composable internal fun AssistantCard(view: View, ready: Boolean, bubble: Boolean, ears: Boolean, names: List<String>?, draft: String?, change: (String) -> Unit,
    reviewing: Boolean, review: (Boolean) -> Unit, close: () -> Unit, asked: String? = null, shut: Boolean = false, act: (Assist, String) -> Unit) {
    val waiting = view.mode == Mode.ASKING || view.question != null
    val writing = ready && idle(view) && draft != null
    val talk = bubble && ears && !shut
    // It ended while this window was open. What is older has nothing to do with it.
    val before = remember { view.outcome }
    val reads = ready && idle(view) && view.outcome !== before && view.outcome?.english == PhoneText.READER_SPEAKS.english
    val title = when {
        waiting -> S.home_question
        view.mode == Mode.LISTENING -> S.home_listening
        view.mode == Mode.WORKING -> S.home_working
        !ready -> S.assist_setup
        else -> S.home_title
    }
    Box(Modifier.fillMaxSize().background(Tones.deep.copy(alpha = .6f)).pointerInput(Unit) { detectTapGestures { close() } }
        .safeDrawingPadding().imePadding().padding(horizontal = edge(), vertical = 12.dp), Alignment.BottomCenter) {
        val density = LocalDensity.current
        val low = with(density) { LocalWindowInfo.current.containerSize.height.toDp() } < 400.dp
        BoxWithConstraints(Modifier.widthIn(max = if (low) 720.dp else 560.dp), Alignment.BottomCenter) {
            val room = Room(constraints.maxWidth, constraints.maxHeight, constraints.maxWidth, low)
            Card(Modifier.shadow(6.dp, cardShape).pointerInput(Unit) { detectTapGestures {} }, pad = 0.dp) {
                // The same as over other apps: the text scrolls, and "Do it" and the way out stay in sight.
                if (writing) return@Card Typing(room, draft.orEmpty(), change, false, reviewing, review, emptyList(), close, asked) { if (!draft.isNullOrBlank()) act(Assist.Run, draft) }
                val head: @Composable () -> Unit = {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Mark(40.dp)
                        Text(words(title), Modifier.semantics { heading(); liveRegion = LiveRegionMode.Polite },
                            color = if (waiting) tones.ask else tones.ink, style = (if (large || waiting || !ready) Type.group else Type.page).copy(textDirection = TextDirection.Content))
                    }
                    if (!waiting && !idle(view)) {
                        val step = newest(view)?.let { wholly(it) } ?: view.heard
                        // What was heard isn't read out while the microphone is open.
                        if (step.isNotBlank()) Body(step, if (view.mode == Mode.LISTENING) Modifier else Modifier.semantics { liveRegion = LiveRegionMode.Polite })
                    } else if (reads) Body(words(S.phone_reader_speaks), Modifier.semantics { liveRegion = LiveRegionMode.Polite })
                    else if (!waiting && ready && !bubble) Body(words(S.assist_hidden))
                    else if (!waiting && ready && !ears) Body(words(S.bubble_no_speech))
                    else if (!waiting && ready && shut) Body(words(S.settings_blocked))
                }
                val ways: @Composable () -> Unit = {
                    when {
                        waiting -> Press(words(S.widgets_show), sign = D.s_shield) { act(Assist.Show, "") }
                        !idle(view) ->
                            if (view.mode == Mode.LISTENING && notYet()) Press(words(S.cancel), sign = D.s_close) { act(Assist.Stop, "") }
                            else if (view.mode == Mode.LISTENING) Pair(turned = true,
                                first = { Press(words(S.bubble_done), Kind.MAIN, it, D.s_check) { act(Assist.Done, "") } },
                                second = { Press(words(S.cancel), modifier = it, sign = D.s_close.takeIf { !room.across || !large }) { act(Assist.Stop, "") } })
                            else Press(words(S.stop), sign = D.s_stop) { act(Assist.Stop, "") }
                        !ready -> Press(words(S.bubble_open), Kind.MAIN) { act(Assist.Open, "") }
                        else -> {
                            val speak = words(if (reads) S.bubble_retry else S.home_talk)
                            val width = with(density) { LocalWindowInfo.current.containerSize.width.toDp() }
                            if (talk && !room.across && (width >= 600.dp || roomy && width >= 360.dp)) {
                                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                                    Press(speak, Kind.MAIN, Modifier.weight(1f), D.s_mic, high = 64.dp, side = 8.dp) { act(Assist.Talk, "") }
                                    Press(words(S.home_type), modifier = Modifier.weight(1f), sign = D.s_keyboard, high = 64.dp) { act(Assist.Type, "") }
                                }
                            } else {
                                if (talk) Press(speak, Kind.MAIN, sign = D.s_mic, high = 64.dp) { act(Assist.Talk, "") }
                                Press(words(S.home_type), if (talk) Kind.OTHER else Kind.MAIN, sign = D.s_keyboard) { act(Assist.Type, "") }
                                if (!talk) Press(words(S.bubble_open)) { act(Assist.Open, "") }
                            }
                        }
                    }
                }
                val more: @Composable () -> Unit = {
                    if (ready && !waiting && idle(view)) {
                        if (names == null) Notice(words(S.assist_damaged), button = words(S.bubble_open_routines), failed = true) { act(Assist.Open, Page.Routines.name) }
                        else if (names.isNotEmpty()) RoutineChips(names.take(3)) { act(Assist.Run, terp.core.Routines.request(it)) }
                    }
                }
                key(title) {
                    if (room.across) Row(Modifier.padding(16.dp), Arrangement.spacedBy(16.dp), Alignment.CenterVertically) {
                        Column(Modifier.weight(3f)) { Rolls(12.dp) { head(); more() } }
                        Column(Modifier.weight(2f)) { Rolls(12.dp) { ways() } }
                    }
                    else Column(Modifier.padding(16.dp)) { Rolls(16.dp) { head(); ways(); more() } }
                }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable private fun RoutineChips(names: List<String>, run: (String) -> Unit) = BoxWithConstraints(Modifier.fillMaxWidth()) {
    val ruler = rememberTextMeasurer()
    val density = LocalDensity.current
    val room = constraints.maxWidth
    val sign = if (large) null else D.s_repeat
    val inset = with(density) { (if (large) 32.dp else if (roomy) 60.dp else 65.dp).roundToPx() }
    val label = words(S.assist_run)
    Chips {
        for (name in names) {
            if (ruler.measure(name, Type.button, softWrap = false).size.width + inset <= room) {
                Chip(name, sign, does = label) { run(name) }
            } else {
                // A tall pill clips the corners of a long name. Break only the displayed label, never the request.
                val width = room - with(density) { 40.dp.roundToPx() } - ruler.measure("‐", Type.button).size.width
                val lines = ruler.measure(name, Type.button, constraints = Constraints(maxWidth = width.coerceAtLeast(1)))
                val shown = buildString {
                    append(name)
                    for (line in lines.lineCount - 2 downTo 0) {
                        val at = lines.getLineEnd(line)
                        if (at in 1 until name.length && name[at - 1].isLetterOrDigit() && name[at].isLetterOrDigit()) insert(at, "‐\n")
                    }
                }
                Press(shown, modifier = Modifier.fillMaxWidth().semantics { contentDescription = name }, high = 48.dp, style = Type.button.own(shown)) { run(name) }
            }
        }
    }
}
