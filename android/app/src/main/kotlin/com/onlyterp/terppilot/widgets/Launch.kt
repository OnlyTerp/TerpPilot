package com.onlyterp.terppilot.widgets

import android.annotation.SuppressLint
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.ShortcutInfo
import android.content.pm.ShortcutManager
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.drawable.Icon
import androidx.compose.ui.graphics.toArgb
import android.os.Build
import android.os.Bundle
import android.service.quicksettings.Tile
import android.service.quicksettings.TileService
import android.view.KeyEvent
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.R.drawable as D
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Microphone
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.bubble.Room
import com.onlyterp.terppilot.bubble.Typing
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.hands.reopenBubble
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.spoken
import com.onlyterp.terppilot.ui.MainActivity
import com.onlyterp.terppilot.ui.OwnWindow
import com.onlyterp.terppilot.ui.Page
import com.onlyterp.terppilot.ui.brainPage
import com.onlyterp.terppilot.voice.canHear
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.combine
import terp.core.View
import terp.core.View.Mode

internal enum class Destination { Home, Talk, Stop, Connect, Speech, Type, Review, Create, All, Answer, Bubble, Show, Key, Settings }

private fun Context.open(action: Destination, key: String = "") = Intent(this, OpenWidget::class.java)
    .setAction(action.name).setIdentifier(key).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_MULTIPLE_TASK)

internal fun Context.launch(action: Destination, key: String = "") =
    PendingIntent.getActivity(this, 0, open(action, key), PendingIntent.FLAG_IMMUTABLE)

internal data class Shortcut(val name: Int, val sign: Int, val action: Destination)
/** Each one does what it says. Before setup all of them would lead there, and [talk] is where "Talk" leads now. */
internal fun menu(setup: Boolean, talk: Destination = Destination.Talk) =
    if (setup) listOf(Shortcut(S.widgets_finish, D.s_settings, Destination.Home)) else listOfNotNull(
        named(talk).let { Shortcut(it.name, it.sign, talk) }.takeIf { talk != Destination.Type },
        Shortcut(S.widgets_type, D.s_keyboard, Destination.Type),
        Shortcut(S.widgets_routines, D.s_repeat, Destination.All),
        Shortcut(S.settings, D.s_settings, Destination.Settings),
    )

private fun Context.shortcutIcon(sign: Int): Icon {
    val image = Bitmap.createBitmap(108, 108, Bitmap.Config.ARGB_8888)
    image.eraseColor(Tones.deep.toArgb())
    getDrawable(sign)?.mutate()?.apply {
        setTint(Tones.lime.toArgb())
        setBounds(30, 30, 78, 78)
        draw(Canvas(image))
    }
    return Icon.createWithAdaptiveBitmap(image)
}

internal fun Context.shortcuts(setup: Boolean, talk: Destination) {
    val manager = getSystemService(ShortcutManager::class.java)
    val items = menu(setup, talk).take(manager.maxShortcutCountPerActivity)
    val existing = manager.dynamicShortcuts.sortedBy { it.rank }
    if (existing.map { it.id to it.shortLabel } == items.map { it.action.name to getString(it.name) }) return
    manager.setDynamicShortcuts(items.mapIndexed { rank, item ->
        ShortcutInfo.Builder(this, item.action.name).setRank(rank).setShortLabel(getString(item.name))
            .setIcon(shortcutIcon(item.sign))
            .setIntent(open(item.action)).build()
    })
}

/** Where "Talk" leads now: to what is missing for it. The widgets, the tile and the menu of the launcher all go by this. Whoever keeps the microphone off types, and misses no speech recognition. */
internal fun talkLeads(connected: Boolean, microphone: Boolean, ears: Boolean) = when {
    !connected -> Destination.Connect
    !microphone -> Destination.Type
    !ears -> Destination.Speech
    else -> Destination.Talk
}
internal val Context.microphone get() = Microphone.open(this)
internal fun Terp.talkLeads() = talkLeads(Hands.connected.value, microphone, canHear(this, settings.all))

/** What "Talk" is called then, and what is said of it. */
internal class Named(val name: Int, val sign: Int, val spoken: Int, val short: Int = name)
internal fun named(talk: Destination?) = when (talk) {
    Destination.Connect -> Named(S.widgets_connect, D.s_bubble, S.widgets_connect, S.widgets_connect_short)
    Destination.Speech -> Named(S.home_talk_setup, D.s_mic_off, S.home_talk_setup, S.widgets_setup)
    Destination.Type -> Named(S.widgets_type, D.s_keyboard, S.widgets_type_request)
    else -> Named(S.widgets_talk, D.s_mic, S.widgets_talk_to)
}

internal fun idle(view: View) = view.question == null && view.mode in listOf(Mode.IDLE, Mode.DONE)

/** Only the app and its immutable launch intents enter here. A restored window cannot reopen the microphone. */
class OpenWidget : ComponentActivity() {
    private val app get() = Terp.here
    private var first = false
    /** The field is open, and there may be words in it. */
    private var writing = false

    override fun attachBaseContext(newBase: Context) = super.attachBaseContext(newBase.spoken())

    @SuppressLint("RestrictedApi")
    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        if (event.keyCode != KeyEvent.KEYCODE_ESCAPE) return super.dispatchKeyEvent(event)
        if (event.action == KeyEvent.ACTION_UP && !event.isCanceled) finish()
        return true
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        writing = savedInstanceState?.getBoolean(WRITING) == true
        first = savedInstanceState == null && intent.flags and Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY == 0
        window.decorView.filterTouchesWhenObscured = true
        enableEdgeToEdge()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putBoolean(WRITING, writing)
    }

    override fun onResume() {
        super.onResume()
        if (!unlocked()) { finish(); return }
        app.reopenBubble()
        val action = Destination.entries.find { it.name == intent.action }.let { if (it == Destination.Talk) app.talkLeads() else it }
        val session = app.session
        val ready = app.settings.all.welcomed
        // Setup comes first. Once the field is open it stays, whatever runs meanwhile and whatever was allowed since.
        if (ready && (writing || action == Destination.Type && idle(session.view.value))) {
            writing = true
            dress(app.look.all)
            setContent {
                val look by app.look.view.collectAsState()
                Dressed(look) {
                    val t = tones
                    DisposableEffect(t) { dress(t); onDispose {} }
                    OwnWindow()
                    Write()
                }
            }
            return
        }
        if (first && ready && action == Destination.Stop) synchronized(session) {
            if (unlocked() && Widgets.mayStop(intent.identifier, session.view.value)) session.stop()
        }
        if (first && ready && action == Destination.Show) {
            Hands.live?.showAgain() ?: try { app.look.change { it.copy(away = 0) } } catch (_: terp.core.Trouble) { finish(); return }
            Toast.makeText(spoken(), S.settings_shown, Toast.LENGTH_SHORT).show()
            finish()
            return
        }
        if (!first || !ready) { show(); return }
        first = false
        // Looking is allowed while something runs. Only talking has to wait, and Home shows for what.
        when (action) {
            Destination.Talk -> {
                show()
                synchronized(session) {
                    if (unlocked() && Hands.connected.value && idle(session.view.value) && microphone)
                        session.talk(null)
                }
            }
            Destination.Connect -> show(Page.Setup, "2")
            Destination.Speech -> show(Page.Voice)
            Destination.Key -> show(app.settings.all.brainPage ?: Page.Thinking)
            Destination.All -> show(Page.Routines)
            Destination.Review -> {
                val name = findRoutine(intent.identifier, app.routines.all, routineSalt())
                if (name == null) {
                    Toast.makeText(spoken(), S.widgets_routine_missing, Toast.LENGTH_LONG).show()
                    show(Page.Routines)
                } else show(Page.Routine, name)
            }
            Destination.Create -> show(Page.RoutineEdit)
            Destination.Answer -> if (intent.identifier.isNullOrEmpty()) show(Page.History) else show(Page.Request, intent.identifier.orEmpty())
            Destination.Bubble -> show(Page.Bubble)
            Destination.Settings -> show(Page.Settings)
            else -> show()
        }
    }

    private fun show(page: Page = Page.Home, what: String = "") {
        startActivity(Intent(this, MainActivity::class.java).putExtra(MainActivity.PAGE, page.name)
            .putExtra(MainActivity.WHAT, what).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        finish()
    }

    private companion object { const val WRITING = "writing" }

    @Composable private fun Write() {
        var text by rememberSaveable { mutableStateOf("") }
        val view by app.session.view.collectAsState()
        val asked = remember { view.asks(System.currentTimeMillis()) }
        WriteCard(text, idle(view), { text = it }, { finish() }, asked) {
            val sent = unlocked() && synchronized(app.session) {
                (app.settings.all.welcomed && idle(app.session.view.value)).also { if (it) app.session.say(text) }
            }
            if (sent) show()
        }
    }
}

/** [free]: nothing else runs. Until then the words wait here. [asked]: the question that they answer. */
@Composable internal fun WriteCard(text: String, free: Boolean, change: (String) -> Unit, cancel: () -> Unit, asked: String? = null, send: () -> Unit) {
    var reviewing by rememberSaveable { mutableStateOf(false) }
    val low = with(LocalDensity.current) { LocalWindowInfo.current.containerSize.height.toDp() } < 400.dp
    Box(Modifier.fillMaxSize().background(tones.canvas).safeDrawingPadding().imePadding(), Alignment.BottomCenter) {
        // The same as at the bubble: the words scroll, and "Do it" and the way out stay above the keyboard.
        BoxWithConstraints(Modifier.widthIn(max = if (low) 720.dp else 560.dp), Alignment.BottomCenter) {
            Typing(Room(constraints.maxWidth, constraints.maxHeight, constraints.maxWidth, low), text, change, false, reviewing, { reviewing = it }, emptyList(), cancel, asked,
                if (free) null else words(S.widgets_wait), send)
        }
    }
}

internal enum class TileTap { Ignore, Finished, Open, Stop, Talk }
internal fun tileTap(before: View, current: View, unlocked: Boolean, ready: Boolean): TileTap = when {
    !unlocked -> TileTap.Ignore
    before.mode in listOf(Mode.LISTENING, Mode.WORKING) && idle(current) -> TileTap.Finished
    current !== before -> TileTap.Ignore
    !ready || current.question != null || current.mode == Mode.ASKING -> TileTap.Open
    idle(current) -> TileTap.Talk
    else -> TileTap.Stop
}

internal fun subtitle(ready: Boolean, mode: Mode, action: Destination? = Destination.Talk) = when {
    !ready -> S.widgets_setup
    mode == Mode.LISTENING -> S.widgets_listening
    mode == Mode.WORKING -> S.widgets_working
    mode == Mode.ASKING -> S.widgets_waiting
    else -> named(action).name
}

class TalkTile : TileService() {
    private var watch: Job? = null
    private var displayed: View? = null
    /** What the tile says that a tap opens. */
    private var goes: Destination? = null
    override fun onStartListening() {
        watch?.cancel()
        displayed = null
        watch = CoroutineScope(Dispatchers.Main.immediate).launch {
            combine(Terp.here.session.view, Hands.connected, Microphone.changed) { view, _, _ -> view }.collect { view ->
                val mode = view.mode
                val previous = displayed
                // While something runs this comes many times a second, and the tile offers "Stop".
                val action = if (idle(view) || previous == null) Terp.here.talkLeads() else goes
                val same = previous?.mode == mode && goes == action
                displayed = view
                goes = action
                if (same) return@collect
                val tile = qsTile ?: return@collect
                val ready = Terp.here.settings.all.welcomed
                val words = spoken()
                tile.label = words.getString(S.app_name)
                tile.subtitle = words.getString(subtitle(ready, mode, action))
                val active = ready && mode in listOf(Mode.LISTENING, Mode.WORKING)
                tile.state = if (active) Tile.STATE_ACTIVE else Tile.STATE_INACTIVE
                tile.contentDescription = words.getString(S.lists_app_detail, tile.label, if (active) words.getString(S.widgets_stop) else tile.subtitle)
                tile.updateTile()
            }
        }
    }

    override fun onStopListening() { watch?.cancel(); watch = null }
    override fun onDestroy() { watch?.cancel(); super.onDestroy() }
    override fun onTileAdded() { choices.edit().putBoolean("tile", true).apply(); Widgets.changed() }
    override fun onTileRemoved() { choices.edit().remove("tile").apply(); Widgets.changed() }

    override fun onClick() {
        val session = Terp.here.session
        val before = displayed ?: return
        val ready = Terp.here.settings.all.welcomed
        fun press() = synchronized(session) {
            if (ready != Terp.here.settings.all.welcomed) return@synchronized
            when (tileTap(before, session.view.value, unlocked(), ready)) {
                TileTap.Ignore -> Unit
                TileTap.Finished -> Toast.makeText(this, S.widgets_idle, Toast.LENGTH_SHORT).show()
                TileTap.Stop -> session.stop()
                TileTap.Open -> enter(Destination.Home)
                // Never more than the tile says: whoever taps "Connect the bubble" did not ask for the microphone.
                TileTap.Talk -> enter(goes ?: Destination.Home)
            }
        }
        if (isLocked) unlockAndRun { press() } else press()
    }

    @Suppress("DEPRECATION", "StartActivityAndCollapseDeprecated")
    private fun enter(action: Destination) {
        if (Build.VERSION.SDK_INT >= 34) startActivityAndCollapse(launch(action))
        else startActivityAndCollapse(open(action))
    }
}
