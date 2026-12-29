package com.onlyterp.terppilot.bubble

import android.animation.ValueAnimator
import android.annotation.SuppressLint
import android.app.KeyguardManager
import android.content.BroadcastReceiver
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.graphics.PixelFormat
import android.graphics.Point
import android.graphics.Rect
import android.media.AudioManager
import android.media.ToneGenerator
import android.net.ConnectivityManager
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import android.view.Gravity
import android.view.HapticFeedbackConstants
import android.view.MotionEvent
import android.view.View
import android.view.ViewConfiguration
import android.view.WindowInsets
import android.view.WindowManager
import android.view.WindowManager.LayoutParams
import android.view.accessibility.AccessibilityManager
import android.view.accessibility.AccessibilityNodeInfo
import android.view.accessibility.AccessibilityWindowInfo
import android.view.animation.PathInterpolator
import android.widget.Toast
import androidx.compose.material3.LocalContentColor
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.graphics.toArgb
import androidx.core.content.ContextCompat
import androidx.core.content.edit
import androidx.core.view.ViewCompat
import com.onlyterp.terppilot.Microphone
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.hands.Own
import com.onlyterp.terppilot.hands.Pane
import com.onlyterp.terppilot.hands.box
import com.onlyterp.terppilot.hands.inside
import com.onlyterp.terppilot.hands.pane
import com.onlyterp.terppilot.kit.Dressed
import com.onlyterp.terppilot.kit.Tones
import com.onlyterp.terppilot.kit.tones
import com.onlyterp.terppilot.kit.wantsContrast
import com.onlyterp.terppilot.spoken
import com.onlyterp.terppilot.ui.MainActivity
import com.onlyterp.terppilot.ui.Page
import com.onlyterp.terppilot.ui.PREFERS
import com.onlyterp.terppilot.voice.canHear
import com.onlyterp.terppilot.voice.useServer
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.dropWhile
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import terp.core.Box
import terp.core.Down
import terp.core.Look
import terp.core.Outcome
import terp.core.Settings
import terp.core.Status
import terp.core.View as State
import terp.core.View.Mode
import kotlin.math.abs

/** The windows over the other apps: the bubble, one card at a time, the rings and numbers. Owned by [Hands]. Everything here runs on the main thread. */
class Bubble(private val service: Hands, private val app: Terp, private var concealed: Int = 0) {
    private val windows = service.getSystemService(WindowManager::class.java)
    private val keyguard = service.getSystemService(KeyguardManager::class.java)
    private val power = service.getSystemService(PowerManager::class.java)
    private val access = service.getSystemService(AccessibilityManager::class.java)
    private val main = Handler(Looper.getMainLooper())
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private val locked get() = keyguard.isKeyguardLocked || !power.isInteractive

    private val phone = object : Outside {
        override fun now() = SystemClock.uptimeMillis()
        override val locked get() = this@Bubble.locked
        override val microphone get() = Microphone.open(service)
        override val types get() = !Microphone.allowed(service) && service.getSharedPreferences("permission_requests", Context.MODE_PRIVATE).getBoolean(PREFERS, false)
        override val ears get() = canHear(service, app.settings.all)
        override val answers get() = app.settings.all.let { it.speaks && !useServer(it) }
        override val reader get() = access.isTouchExplorationEnabled
        override fun obstruction() = runCatching { checkWindows() }.getOrDefault(Obstruction.UNKNOWN)
        override val online get() = service.getSystemService(ConnectivityManager::class.java).activeNetwork != null
        override val brain get() = app.settings.all.brain != Settings.BrainKind.NONE
        override val setup get() = !app.settings.all.welcomed && front != service.packageName
        override fun read(text: String, failed: (String) -> Unit) { scope.launch {
            try { app.voice.read(text) } catch (e: CancellationException) { throw e }
            catch (e: Exception) { failed((e as? Down)?.let(app.says::of) ?: app.spoken().getString(R.string.brain_silent)) }
        } }
        override fun hush() = app.voice.hush()
        override fun copy(text: String) = service.getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("TerpPilot", text))
        override fun open(page: Page) = service.startActivity(Intent(service, MainActivity::class.java).putExtra(MainActivity.PAGE, page.name).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        override fun later(at: Long, block: () -> Unit) { main.postAtTime(block, at) }
        override fun stays(time: Int) = access.getRecommendedTimeoutMillis(time, AccessibilityManager.FLAG_CONTENT_TEXT).toLong()
    }
    private val board = Board(app.session, phone)
    private val button = BubbleButton(service)
    private val marks = BubbleMarks(service)
    private var card: CardWindow? = null
        set(value) { field = value; Hands.card.value = value != null }
    private var asked: Asking? = null
    private var priorFocus: AccessibilityNodeInfo? = null

    private var look = app.look.all
    private var strong = false
    private var active = false
    /** The app in front, and whether Android itself asks for something there. */
    private var front = ""
    private var asks: Box? = null
    /** Android's own pages have their switches where the bubble rests. */
    private var switches = false
    /** Side and height that the person chose on these pages. They count until the person leaves them, and nowhere else. */
    private var placed: Pair<Boolean, Float>? = null
    /** The side of the card that is open. While it is there it doesn't change. */
    private var side: Boolean? = null
    /** What is marked, how large the screen was when it was found, and whether it was turned since. Then the mark would stand beside what it means. */
    private var marked: Any? = null
    private var sized = Rect()
    private var turned = false
    /** Tucked in, but the person tapped on the tab. */
    private var out = false
    /** Where the last finger was. Nothing: somewhere else, or there was none. */
    private var finger: Point? = null
    /** Where yes is in its window. */
    private var yes: Box? = null
    private var slot: Slot? = null
    private var stands = Box.NONE
    private var glide: ValueAnimator? = null
    private var fading: Outcome? = null
    private var other = 0
    private var blind = 0
    /** The app a question is about is behind another window. */
    private var lowered = false
    /** The window in front when the question of [asked] came. */
    private var under: Pane? = null

    /** Beside another app TerpPilot can be open, too. There the bubble stays. */
    private val own get() = if (front == service.packageName) service.own else Own.NO
    /** The card that is due. Home shows a request itself, and only asks here. */
    private val due get() = board.card.takeUnless { it == Card.FLOW && own == Own.HOME && board.note == null }
    private val there get() = active && concealed == 0 && !aside && !locked
    /** While another window is in front the card stays out of sight. Its ring would mark the wrong thing. */
    private val aside get() = lowered && board.asking != null
    private val right get() = side ?: if (!switches) look.right else placed?.first ?: (service.resources.configuration.layoutDirection == View.LAYOUT_DIRECTION_RTL)
    private val height get() = if (!switches) look.height else placed?.second ?: 1f
    private val rests get() = asks == null && own == Own.NO && mayRest(look, front, System.currentTimeMillis())

    private val screen = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            // While the phone slept, the wait for the end of the hour stood still.
            wake()
            // After a PIN Android says that somebody is there a moment before it lets go of the lock.
            if (intent.action == Intent.ACTION_USER_PRESENT) main.postDelayed(::render, 500)
            if (intent.action == Intent.ACTION_SCREEN_OFF || locked) { drop(); board.lock(); return }
            if (intent.action == Intent.ACTION_CONFIGURATION_CHANGED) {
                name()
                drop()
                // The keyboard can finish turning after the windows heard of it.
                main.postDelayed(::place, 500)
            }
            render()
        }
    }

    fun show() {
        if (active) return
        active = true
        takeOver()
        name()
        ContextCompat.registerReceiver(service, screen, IntentFilter().apply {
            addAction(Intent.ACTION_SCREEN_OFF)
            addAction(Intent.ACTION_SCREEN_ON)
            addAction(Intent.ACTION_USER_PRESENT)
            addAction(Intent.ACTION_CONFIGURATION_CHANGED)
        }, ContextCompat.RECEIVER_NOT_EXPORTED)
        button.setOnClickListener { if (button.dress.tab) bringOut() else if (there) board.tap() }
        button.setOnLongClickListener { hold(); true }
        button.setOnApplyWindowInsetsListener { _, insets -> main.post(::place); insets }
        drag()
        board.changed = ::render
        board.finger = { card?.finger }
        with(app) {
            scope.launch { look.view.collect { all ->
                val menus = this@Bubble.look.menus != all.menus
                this@Bubble.look = all
                strong = all.strong || wantsContrast(service)
                if (menus) { name(); drop() }
                wake()
                render()
            } }
            scope.launch { ears.listening.collect { board.hears = it } }
            scope.launch { ears.opened.dropWhile { !it }.collect(::signal) }
            scope.launch { voice.current.collect { board.saying = it; watch() } }
            scope.launch { voice.finished.collect { board.said = it } }
            scope.launch { session.view.collect(board::update) }
            scope.launch { Microphone.changed.collect { if (board.card == null) place() } }
            scope.launch {
                androidx.compose.runtime.snapshotFlow { board.speech to board.hears }.collect {
                    if (board.asking != null) button.dress = dress(false)
                }
            }
        }
        windowsChanged()
    }

    /** Side and height were kept somewhere else once. */
    private fun takeOver() {
        val old = service.getSharedPreferences("bubble", Context.MODE_PRIVATE)
        if (old.all.isEmpty()) return
        val until = minOf(old.getLong("until", 0), System.currentTimeMillis() + HOUR)
        if (save { it.copy(right = old.getBoolean("right", it.right), height = old.getFloat("height", it.height), away = maxOf(it.away, until)) }) old.edit { clear() }
    }

    /** What the person sees counts, also if it can't be saved. Then it is only like that until the app ends, and they hear so. */
    private fun save(edit: (Look.All) -> Look.All): Boolean {
        look = edit(look)
        return try { app.look.change(anyway = true, edit); true } catch (_: Exception) {
            Toast.makeText(words, S.failed, Toast.LENGTH_LONG).show()
            false
        }
    }

    /** Pictures and gestures can overlap. Never undo a hide that the user chose. */
    fun conceal(times: Int) {
        concealed = times
        if (active) render()
        // Nobody saw it in between.
        if (concealed == 0) asked?.rest()
    }

    /** Home leads here. The card with the question comes to the front again; nothing is answered by it. */
    fun showQuestion() { if (active && board.asking != null) { drop(); render() } }

    /** Until when the person hid it, or 0. */
    val hiddenUntil get() = look.away.takeIf { it > System.currentTimeMillis() } ?: 0

    fun showAgain() { save { it.copy(away = 0) }; if (active) render() }

    fun forget() = board.forget()

    fun hide() {
        if (!active) return
        active = false
        scope.cancel()
        service.unregisterReceiver(screen)
        main.removeCallbacksAndMessages(null)
        drop()
    }

    private val wakes = Runnable { render() }
    /** After the hour it comes back by itself. */
    private fun wake() {
        main.removeCallbacks(wakes)
        val left = look.away - System.currentTimeMillis()
        if (left in 1..HOUR) main.postDelayed(wakes, left)
    }

    private val anew = Runnable { if (service.own != Own.NO && front != service.packageName) lookUp() else render() }
    /** From one page to the next it is asked twice. Only the last counts. */
    fun again() { main.removeCallbacks(anew); if (active) main.post(anew) }

    private fun bringOut() {
        out = true
        main.removeCallbacks(tuckIn)
        main.postDelayed(tuckIn, access.getRecommendedTimeoutMillis(5000, AccessibilityManager.FLAG_CONTENT_CONTROLS).toLong())
        render()
    }
    private val tuckIn = Runnable { out = false; render() }

    private fun hold() { if (there && board.asking == null) { if (board.open != null) board.closeOpen() else board.menu() } }

    private fun signal(on: Boolean) {
        if (button.isAttachedToWindow) button.performHapticFeedback(HapticFeedbackConstants.CONFIRM)
        if (look.sounds) try {
            ToneGenerator(AudioManager.STREAM_SYSTEM, 45).run { startTone(if (on) ToneGenerator.TONE_PROP_BEEP else ToneGenerator.TONE_PROP_ACK, 90); main.postDelayed(::release, 400) }
        } catch (_: RuntimeException) { }
    }

    // What stands in front

    /** The keyboards that take no room from the app behind them, so Android gives no height for them: one over the whole screen of a phone on its side, or one that floats. */
    private var loose = emptyList<Box>()
    private fun keyboards() = service.windows.filter { it.type == AccessibilityWindowInfo.TYPE_INPUT_METHOD }.map { it.pane().box }.filter { it.area > 0 }
    private val sees = Runnable { val now = if (keys() < windows.currentWindowMetrics.bounds.height()) emptyList() else keyboards(); if (now != loose) { loose = now; place() } }
    /** Any keyboard has no height for a moment while it comes or goes. So the bubble makes room a little later, and is back at once. */
    private fun typing() {
        main.removeCallbacks(sees)
        if (keyboards().isNotEmpty()) main.postDelayed(sees, 300) else if (loose.isNotEmpty()) { loose = emptyList(); place() }
    }

    private val looks = Runnable(::lookUp)
    /** Android says that a window came or went. Nothing of it is read except which app it belongs to. */
    fun windowsChanged() {
        if (!active) return
        main.removeCallbacks(looks)
        main.postDelayed(looks, 100)
    }

    private fun lookUp() {
        typing()
        val now = service.front()
        // Android keeps windows that are protected against covering apps from every service like this, ours too. They say by themselves that they are in front.
        // What another app protects stays unknown. A window that is only just opening gets two more looks first.
        if (now == null && service.own == Own.NO) {
            if (!service.unseen) return
            if (++blind < 3) { main.postDelayed(looks, 300); return }
        } else blind = 0
        val before = front
        front = now?.pack ?: if (service.own == Own.NO) "" else service.packageName
        if (before != front && card?.card == Card.MENU) shut()
        val whole = windows.currentWindowMetrics.bounds
        asks = now?.bounds?.box()?.takeIf { systemAsks(now.pack, now.dialog, it.height * 10 >= whole.height() * 9) }
        switches = asks == null && front in settingsApps
        // The notifications over it are no other app.
        if (asks == null && front.isNotBlank() && front !in settingsApps && front != "com.android.systemui") placed = null
        val question = board.asking
        val panel = now?.window?.type == AccessibilityWindowInfo.TYPE_SYSTEM
        // Newer Samsung phones pull down half a panel, which looks like a question of Android's own. For this it is the same.
        // The dialog it was about was closed by hand. Then nothing is left to say yes to.
        val closed = question != null && question === asked && now != null && front == question.asked?.app?.pack &&
            under?.let { dialogGone(it, now.window.pane(), now.all.map { it.pane() }) } == true
        if (question != null && question === asked && under == null) under = now?.window?.pane()
        val stands = if (closed) Over.ELSEWHERE else if (question == null || asks != null && !panel) Over.APP else over(question.asked?.app?.pack.orEmpty(), front, service.packageName, panel)
        // Hide the question even during the grace period for a splash screen. A yes over another app must not reach the session.
        if (stands != Over.APP) question?.cover(true) else if (lowered) question?.cover(false)
        lowered = stands != Over.APP
        // Somebody went to another app while a question waited there. A splash screen in between is none.
        val left = stands == Over.ELSEWHERE
        other = if (left) other + 1 else 0
        if (other >= 2) question?.no() else if (left) main.postDelayed(looks, 600)
        render()
    }

    private fun checkWindows(): Obstruction {
        val window = card ?: return Obstruction.UNKNOWN
        val q = board.asking ?: return Obstruction.UNKNOWN
        if (!there || !window.isShown || asked !== q || app.session.view.value.question !== q.question) return Obstruction.UNKNOWN
        val current = service.front() ?: return Obstruction.UNKNOWN
        if (current.window.type != AccessibilityWindowInfo.TYPE_APPLICATION || current.pack != q.asked?.app?.pack.orEmpty().ifBlank { front })
            return Obstruction.UNKNOWN
        return obstruction(window.createAccessibilityNodeInfo().windowId, window.place, current.all.map { it.pane() })
    }

    private var told: Outcome? = null
    /** Whoever typed a request here with a screen reader on comes to the answer, and after "Close" back to where they were in the app. The card of the field is gone by then, and the reader with it. */
    private fun lead() {
        val now = state.outcome?.takeIf { state.mode == Mode.DONE } ?: return
        if (now === told) return
        told = now
        if (!board.typedHere || !access.isTouchExplorationEnabled) return
        main.postDelayed({
            val window = card?.takeIf { there && it.card == Card.FLOW && state.outcome === now && !it.readerInside() } ?: return@postDelayed
            runCatching {
                val id = window.createAccessibilityNodeInfo().windowId
                val answer = service.windows.find { it.id == id }?.root?.let { find(it, board.answer) } ?: return@runCatching
                priorFocus = service.findFocus(AccessibilityNodeInfo.FOCUS_ACCESSIBILITY)
                answer.performAction(AccessibilityNodeInfo.ACTION_ACCESSIBILITY_FOCUS)
            }
        }, 500)
    }

    private fun find(node: AccessibilityNodeInfo, text: String): AccessibilityNodeInfo? {
        if (node.text?.toString() == text) return node
        for (i in 0 until node.childCount) node.getChild(i)?.let { find(it, text) }?.let { return it }
        return null
    }

    // Which windows there are

    private fun drop() {
        away(marks); away(button)
        shut()
    }

    private fun shut() {
        val old = card ?: return
        card = null; side = null; asked = null; slot = null; stands = Box.NONE; yes = null
        if (old.card == Card.TYPE) old.hideKeys()
        away(old)
        old.close()
        val prior = priorFocus ?: return
        priorFocus = null
        if (there && board.asking == null && access.isTouchExplorationEnabled) runCatching {
            if (service.front()?.window?.id == prior.windowId && prior.refresh() && prior.isVisibleToUser)
                prior.performAction(AccessibilityNodeInfo.ACTION_ACCESSIBILITY_FOCUS)
        }
        @Suppress("DEPRECATION")
        prior.recycle()
    }

    private fun away(view: View) { if (view.parent != null) windows.removeViewImmediate(view) }

    private fun render() {
        if ((board.asking != null) != actions.isEmpty()) name()
        if (!there) {
            // For a picture or a gesture they come back in a moment, as they were.
            if (active && (concealed > 0 || aside) && !locked) { away(marks); away(button); card?.let(::away) } else drop()
            return
        }
        val what = state.run { listOf(mark, touch, numbers) }
        // A copy: Android 11 hands out its own rectangle and changes that when the phone is turned.
        val bounds = Rect(windows.currentWindowMetrics.bounds)
        if (what != marked) { marked = what; sized = bounds }
        turned = sized != bounds
        val shows = !turned && state.run { mark != null || touch != null || numbers.isNotEmpty() }
        if (shows) {
            marks.state = state
            if (marks.parent == null) add(marks, params(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT, LayoutParams.FLAG_NOT_TOUCHABLE or LayoutParams.FLAG_NOT_FOCUSABLE))
            marks.invalidate()
        } else { away(marks); marks.state = State() }
        if (own == Own.HOME) board.seen()
        val due = due
        if (due != card?.card || due == Card.QUESTION && asked !== board.asking) shut()
        // The bubble has to know its place before the card can say how high it is.
        place()
        if (due != null && card == null) {
            asked = board.asking; under = asked?.let { service.front()?.window?.pane() }
            side = right; card = make(due); place()
        }
        watch()
        lead()
    }

    private val state get() = board.view

    /** The app may already have changed before Android tells us about its window. */
    private fun hideHere(pack: String, retry: Boolean = true) {
        if (!there || board.open != null || board.asking != null) return
        val current = service.front()
        if (front != pack || current != null && current.pack != pack) {
            lookUp()
            board.menu()
        } else if (current == null) {
            // A focusable menu can still have the cursor just after it closes.
            if (retry) main.postDelayed({ hideHere(pack, false) }, 100)
        } else if (current.window.type == AccessibilityWindowInfo.TYPE_APPLICATION && asks == null)
            if (save { it.copy(hidden = it.hidden + pack) }) tell(S.settings_bubble_hidden)
    }

    private fun make(kind: Card): CardWindow {
        val question = board.asking
        if (kind == Card.QUESTION && access.isTouchExplorationEnabled && !locked)
            priorFocus = runCatching { service.findFocus(AccessibilityNodeInfo.FOCUS_ACCESSIBILITY) }.getOrNull()
        val night = look.copy(theme = Look.Theme.DARK, wallpaper = false, strong = strong)
        val colours = if (strong) Tones.strong(Tones.night) else Tones.night
        val home = if (kind == Card.MENU) service.packageManager.resolveActivity(Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME), PackageManager.MATCH_DEFAULT_ONLY)?.activityInfo?.packageName else null
        val made = CardWindow(words, kind, kind == Card.QUESTION, colours) {
            Dressed(night) {
                CompositionLocalProvider(LocalContentColor provides tones.ink) {
                    when (kind) {
                        Card.FLOW -> Flow(board)
                        Card.MENU -> Menu(board, service::closeApp, ::otherSide, { if (save { it.copy(away = System.currentTimeMillis() + HOUR) }) tell(S.settings_hidden) },
                            front.takeIf { it.isNotBlank() && it != service.packageName && it != home && asks == null }?.let { pack -> { hideHere(pack) } })
                        Card.TYPE -> Typing(board)
                        Card.QUESTION -> question?.let { QuestionCard(board, it, { it.still(near()) }) { at -> yes = at } }
                    }
                }
            }
        }
        made.readerInside = {
            runCatching { service.findFocus(AccessibilityNodeInfo.FOCUS_ACCESSIBILITY)?.windowId == made.createAccessibilityNodeInfo().windowId }.getOrDefault(true)
        }
        made.touched = { event ->
            when {
                event.actionMasked == MotionEvent.ACTION_OUTSIDE -> { finger = null; false }
                question != null -> {
                    if (event.actionMasked == MotionEvent.ACTION_DOWN) finger = Point(event.rawX.toInt(), event.rawY.toInt())
                    if (event.obscured) question.cover(true) else if (event.actionMasked == MotionEvent.ACTION_DOWN) question.cover(false)
                    true
                }
                event.obscured -> false
                else -> {
                    if (event.actionMasked == MotionEvent.ACTION_DOWN) { finger = Point(event.rawX.toInt(), event.rawY.toInt()); if (kind == Card.FLOW) board.hold() }
                    true
                }
            }
        }
        if (kind == Card.TYPE || kind == Card.MENU) made.back = board::closeOpen
        if (kind == Card.FLOW && !app.settings.all.welcomed) made.back = board::close
        if (kind == Card.TYPE) {
            made.focused = { made.windowInsetsController?.show(WindowInsets.Type.ime()) }
            scope.launch { board.routines = withContext(Dispatchers.IO) { app.routines.all.take(2).map { it.name } } }
        }
        made.addOnLayoutChangeListener { _, _, top, _, bottom, _, oldTop, _, oldBottom -> if (bottom - top != oldBottom - oldTop) place() }
        return made
    }

    /** A finger that was there a moment ago would press yes before the eyes have read. If nobody knows where it was, it was there. */
    private fun near(): Boolean {
        val at = finger ?: return true
        val yes = yes ?: return true
        val window = card?.place ?: return true
        return Places.near(Box(window.left + yes.left, window.top + yes.top, window.left + yes.right, window.top + yes.bottom), at.x, at.y, button.dp(48))
    }

    /** Yes goes to sleep again, if it was not waiting for that anyway. */
    private fun Asking.rest() { if (gate.wakes != Long.MAX_VALUE) still(near()) }

    // How the bubble looks

    private var words: Context = service
    private var tongue = ""
    private val actions = mutableListOf<Int>()

    /** The language of the menus, and what a screen reader can do with the bubble instead of holding and dragging it. */
    private fun name() {
        words = service.spoken()
        tongue = tag()
        actions.forEach { ViewCompat.removeAccessibilityAction(button, it) }
        actions.clear()
        if (board.asking != null) return
        fun add(name: Int, act: () -> Unit) { actions += ViewCompat.addAccessibilityAction(button, words.getString(name)) { _, _ -> (there && board.asking == null).also { if (it) act() } } }
        add(S.bubble_write, board::write)
        add(S.bubble_up) { move(-.2f); tell(S.bubble_moved_up) }
        add(S.bubble_down) { move(.2f); tell(S.bubble_moved_down) }
        add(S.bubble_side, ::otherSide)
    }

    private fun tag() = service.spoken().resources.configuration.locales[0].toLanguageTag()

    /** From Android 13 on nobody but the service hears that the menus of the app have another language now. */
    fun reworded() { if (active && tongue != tag()) { name(); drop(); render() } }

    private fun otherSide() { choose(!right, height); render(); tell(if (right) S.settings_moved_right else S.settings_moved_left) }
    /** Whoever does not see the bubble hears where it went. */
    @Suppress("DEPRECATION")
    private fun tell(what: Int) { if (access.isTouchExplorationEnabled) button.announceForAccessibility(words.getString(what)) }
    private fun move(by: Float) { choose(right, (height + by).coerceIn(0f, 1f)); render() }
    private fun choose(right: Boolean, height: Float) {
        if (side != null) side = right
        if (switches) placed = right to height else save { it.copy(right = right, height = height) }
    }

    private fun dress(rests: Boolean): Dress {
        val tab = rests && look.tuck && !out
        val note = board.note
        val result = state.outcome?.status
        val ask = Tones.night.ask.toArgb()
        val ring = when {
            rests -> null
            note == Note.Silent || note is Note.Stopped -> Tones.night.second.toArgb()
            // The colour of listening, also where the card has no room for the words. The name stays that of the question.
            state.mode == Mode.ASKING && board.hears -> Tones.lime.toArgb()
            state.mode == Mode.ASKING || note != null -> ask
            board.open != null || state.mode != Mode.DONE -> Tones.lime.toArgb()
            result == Status.UNPROVEN || board.trouble in setOf(Trouble.BRAIN, Trouble.SPEECH) -> ask
            // Nothing went wrong. The card has the same colour.
            board.trouble in setOf(Trouble.READER, Trouble.PRIVATE) || result == Status.STOPPED -> Tones.night.second.toArgb()
            result == Status.FAIL && board.trouble == null || result == Status.ERROR -> Tones.night.failed.toArgb()
            else -> Tones.lime.toArgb()
        }
        val name = when {
            board.open != null -> S.bubble_close_controls
            state.mode == Mode.LISTENING -> S.bubble_finish
            state.mode == Mode.ASKING -> S.bubble_question
            tab -> S.bubble_out
            else -> S.bubble_talk
        }
        val typist = name == S.bubble_talk && phone.types
        val said = when {
            state.mark != null -> words.getString(S.bubble_marked, state.mark?.name)
            state.numbers.isNotEmpty() -> words.resources.getQuantityString(R.plurals.bubble_numbered, state.numbers.size, state.numbers.size)
            state.mode == Mode.WORKING -> words.getString(S.bubble_working)
            // Until now only the colour said so.
            state.mode == Mode.ASKING && board.hears -> words.getString(S.bubble_listening)
            // Before somebody taps on it in vain.
            typist -> null
            name == S.bubble_talk && !phone.microphone -> words.getString(S.bubble_mic)
            name == S.bubble_talk && phone.reader && !phone.ears -> words.getString(S.bubble_no_speech)
            else -> null
        }
        return Dress(words.getString(name), said, ring, ring ?: Tones.lime.toArgb(), tab, right,
            if (state.mode == Mode.ASKING) "" else words.getString(if (board.open != null) S.bubble_close_controls else S.bubble_show_controls),
            edge = (if (strong) Tones.strong(Tones.night) else Tones.night).edge.toArgb(),
            tap = when (board.speech) {
                Board.Speech.READY -> words.getString(S.bubble_answer)
                Board.Speech.HEARS -> words.getString(S.bubble_finish)
                Board.Speech.READ -> words.getString(S.bubble_read)
                else -> if (typist) words.getString(S.bubble_write) else ""
            })
    }

    // Where everything stands

    private fun params(wide: Int, high: Int, flags: Int) = LayoutParams(wide, high, LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
        flags or LayoutParams.FLAG_NOT_TOUCH_MODAL or LayoutParams.FLAG_LAYOUT_IN_SCREEN, PixelFormat.TRANSLUCENT).apply {
        @SuppressLint("RtlHardcoded")
        gravity = Gravity.TOP or Gravity.LEFT
        setFitInsetsTypes(0)
        layoutInDisplayCutoutMode = LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS
        softInputMode = LayoutParams.SOFT_INPUT_ADJUST_NOTHING
        title = service.getString(S.app_name)
    }

    /** [low]: [y] counts from the bottom, so the window grows upwards. */
    @SuppressLint("RtlHardcoded")
    private fun put(view: View, x: Int, y: Int, wide: Int, high: Int, low: Boolean = false, flags: Int = LayoutParams.FLAG_NOT_FOCUSABLE, alpha: Float = 1f) {
        val side = (if (low) Gravity.BOTTOM else Gravity.TOP) or Gravity.LEFT
        val old = view.layoutParams as? LayoutParams
        val same = view.parent != null && old != null && (old.flags xor flags) and LayoutParams.FLAG_NOT_FOCUSABLE == 0
        if (same && old.x == x && old.y == y && old.width == wide && old.height == high && old.gravity == side && old.alpha == alpha) return
        val next = if (same) old else params(wide, high, flags)
        next.x = x; next.y = y; next.width = wide; next.height = high; next.gravity = side; next.alpha = alpha
        if (view.parent == null) add(view, next) else windows.updateViewLayout(view, next)
    }

    private fun add(view: View, at: LayoutParams) {
        try { windows.addView(view, at) } catch (_: WindowManager.BadTokenException) { service.cut() }
    }

    /** What is free between Android's bars, with the gap that everything of ours keeps from the edge. */
    private fun area(gap: Int): Box {
        val metrics = windows.currentWindowMetrics
        val bars = metrics.windowInsets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout())
        return Box(bars.left + gap, bars.top + gap, metrics.bounds.width() - bars.right - gap, metrics.bounds.height() - bars.bottom - gap)
    }

    private fun keys(): Int = windows.currentWindowMetrics.run { bounds.height() - windowInsets.getInsets(WindowInsets.Type.ime()).bottom }

    private fun free() = Places.above(area(button.dp(EDGE)), keys(), button.dp(EDGE))

    private fun rest() = Places.rest(free(), button.dp(look.size.dp), right, height)

    /** On its side the phone has little height. */
    private fun low() = area(button.dp(EDGE)).height < button.dp(400 - 2 * EDGE)
    /** Its size beside a card. Where the card needs the room it is never larger than usual. */
    private fun small() = button.dp(if (due == Card.QUESTION || low() || service.resources.configuration.fontScale >= 1.8f) minOf(56, look.size.dp) else look.size.dp)

    private fun place() {
        if (!there) return
        val kind = due
        val small = small()
        val beside = small + button.dp(8)
        val area = area(button.dp(EDGE))
        val low = low()
        val keys = keys()
        val rest = rest()
        if (kind == null) {
            val dress = dress(true)
            // On the keys it would be in the way, and above them stand the words and "Done".
            if (!rests || loose.any { it.inside(rest) != null }) { settle(); away(button) }
            else if (dress.tab) {
                val edge = area(0)
                val high = button.dp(56)
                button.dress = dress
                bubble(if (right) edge.right - button.dp(48) else edge.left, (rest.y - high / 2).coerceIn(edge.top, maxOf(edge.top, edge.bottom - high)), button.dp(48), high, 1f)
            } else {
                button.dress = dress
                bubble(rest.left, rest.top, rest.width, rest.height, if (strong || button.isPressed || button.isFocused) 1f else 1 - look.fade / 100f)
            }
            return
        }

        val question = kind == Card.QUESTION
        val tight = question && board.tight
        val keep = asks ?: if (!turned && (question || kind == Card.FLOW)) state.touch?.at ?: state.mark?.at else null
        // Nobody knows where the keys begin on a keyboard over the whole screen. Only the upper end is certainly off them.
        val slots = if (kind == Card.FLOW && loose.any { it.inside(area) == area }) listOf(Slot(area, false)) else Places.slots(if (tight) area(button.dp(EDGE) - button.dp(TIGHT.value.toInt())) else area, keys, keep, button.dp(EDGE), question)
        // Above the card, or beside it if the phone lies on its side.
        val over = if (low || question && board.inside) 0 else beside
        // On its side it has two columns, and only what is long takes the room for them.
        val long = kind == Card.TYPE || board.note != null || state.mode == Mode.DONE || board.steps || service.resources.configuration.fontScale >= 1.8f
        val most = button.dp(when {
            // Room for two columns, see [across].
            kind == Card.MENU -> if (low && area.width - beside >= button.dp(480)) 640 else 280
            question && low -> 720
            low && long && kind == Card.FLOW && state.mode == Mode.LISTENING && board.note == null -> 520
            low && long -> 640
            else -> 400
        })
        val aside = if (low && !(question && tight)) beside else 0
        val wide = minOf(most, area.width - if (low) beside else 0)
        val room = slots.maxOf { it.free.height } - if (question) 0 else if (low) 0 else beside
        board.room = Room(wide, if (tight) slots.maxOf { it.free.height } - 2 * button.dp(TIGHT.value.toInt()) else room, minOf(if (question && low) button.dp(840) else most, area.width - (if (low && !question) beside else 0) + 2 * button.dp(TIGHT.value.toInt())), low, right,
            question && !low && wide < button.dp(300) && service.resources.configuration.fontScale >= 1.8f)
        val view = card ?: return
        val whole = if (tight) board.room.most else wide
        val high = view.height
        val at = Places.choose(slots, high + over, slot)
        // Nothing of ours covers what Android asks, except a question about just that.
        if (asks != null && !question && (at.over || state.mode != Mode.WORKING && state.mode != Mode.LISTENING)) { away(view); settle(); away(button); return }
        val free = at.free
        val start = service.resources.configuration.layoutDirection != View.LAYOUT_DIRECTION_RTL
        // The question has the bubble at its start, so far away from yes. Everything else leaves it on its side.
        val first = if (question && low) start else !right
        val left = when {
            kind == Card.MENU && low -> if (right) free.right - aside - whole else free.left + aside
            right -> free.right - whole - if (first) 0 else aside
            else -> free.left + if (first) aside else 0
        }
        val trial = kind == Card.FLOW && board.setup && state.mode == Mode.DONE
        val menu = kind == Card.MENU && state.mode != Mode.WORKING
        val flags = if (kind == Card.TYPE || menu || trial) 0 else LayoutParams.FLAG_NOT_FOCUSABLE
        val more = LayoutParams.FLAG_WATCH_OUTSIDE_TOUCH or if (question) LayoutParams.FLAG_SECURE else 0
        val screen = windows.currentWindowMetrics.bounds.height()
        // Until it was measured nobody sees it.
        val alpha = if (high == 0) 0f else 1f
        val top = when {
            kind == Card.MENU && low -> (rest.y - high / 2).coerceIn(free.top, maxOf(free.top, free.bottom - high))
            kind == Card.MENU -> rest.top.coerceIn(free.top, maxOf(free.top, free.bottom - high - over)) + over
            at.low -> free.bottom - high
            else -> free.top + over
        }
        if (at.low && kind != Card.MENU) put(view, left, screen - free.bottom, whole, LayoutParams.WRAP_CONTENT, true, flags or more, alpha)
        else put(view, left, top, whole, LayoutParams.WRAP_CONTENT, false, flags or more, alpha)
        if (high == 0) return
        slot = at
        val box = Box(left, top, left + whole, top + high)
        // It stands somewhere else now, so yes goes to sleep again.
        if (question && box != stands && stands != Box.NONE) asked?.rest()
        stands = box
        button.dress = dress(false)
        // It has no place beside a card that needs all of the screen.
        if (question && board.inside || !low && high + beside > free.height) { settle(); away(button) }
        else if (low) bubble(if (first) box.left - beside else box.right + beside - small, box.top + (high - small) / 2, small, small, 1f)
        else bubble(if (right) box.right - small else box.left, box.top - beside, small, small, 1f)
    }

    private fun bubble(x: Int, y: Int, wide: Int, high: Int, alpha: Float) {
        val now = glide
        if (now != null && now.isRunning) {
            // It is on its way there already.
            if ((now.animatedValue as? Float) != null && target == Point(x, y)) return
            settle()
        }
        target = Point(x, y)
        put(button, x, y, wide, high, alpha = alpha)
    }
    private var target = Point()
    private fun settle() { glide?.cancel(); glide = null }

    /** Let go, it glides to its place. With animations off it is there at once. */
    private fun glideHome() {
        val from = button.layoutParams as? LayoutParams ?: return place()
        val x = from.x; val y = from.y
        place()
        val to = button.layoutParams as? LayoutParams
        if (to == null || button.parent == null || !ValueAnimator.areAnimatorsEnabled() || to.width != from.width) return
        val endX = to.x; val endY = to.y
        glide = ValueAnimator.ofFloat(0f, 1f).apply {
            duration = 180
            interpolator = PathInterpolator(.2f, 0f, 0f, 1f)
            addUpdateListener { val f = it.animatedValue as Float; put(button, (x + (endX - x) * f).toInt(), (y + (endY - y) * f).toInt(), to.width, to.height, alpha = to.alpha) }
            start()
        }
    }

    // A short answer goes away by itself

    private val fade = Runnable { board.fade() }
    private fun watch() {
        val now = state.outcome.takeIf { board.brief && there && !access.isTouchExplorationEnabled }
        if (now === fading) return
        fading = now
        main.removeCallbacks(fade)
        if (now != null) main.postDelayed(fade, access.getRecommendedTimeoutMillis(Board.STAY, AccessibilityManager.FLAG_CONTENT_TEXT or AccessibilityManager.FLAG_CONTENT_CONTROLS).toLong())
    }

    @SuppressLint("ClickableViewAccessibility")
    private fun drag() {
        val slop = ViewConfiguration.get(service).scaledTouchSlop
        var x = 0f
        var y = 0f
        var moving = false
        button.setOnTouchListener { _, event ->
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    x = event.rawX
                    y = event.rawY
                    finger = Point(x.toInt(), y.toInt())
                    moving = false
                }
                // While a question waits nothing moves by a finger.
                MotionEvent.ACTION_MOVE -> if (board.asking == null) {
                    if (!moving && (abs(event.rawX - x) > slop || abs(event.rawY - y) > slop)) {
                        button.cancelLongPress()
                        button.isPressed = false
                        moving = true
                        Hands.bubbleDrags.value++
                        settle()
                        if (button.dress.tab) { out = true; button.dress = dress(true) }
                    }
                    if (moving) {
                        val area = area(0)
                        val size = if (due == null) button.dp(look.size.dp) else small()
                        put(button, (event.rawX.toInt() - size / 2).coerceIn(area.left, maxOf(area.left, area.right - size)), (event.rawY.toInt() - size / 2).coerceIn(area.top, maxOf(area.top, area.bottom - size)), size, size)
                    }
                }
                MotionEvent.ACTION_CANCEL, MotionEvent.ACTION_UP -> if (moving) {
                    out = false
                    if (event.actionMasked == MotionEvent.ACTION_UP) {
                        val area = free()
                        val size = button.dp(look.size.dp)
                        // Beside a card only the side can change.
                        choose(event.rawX > area.x, if (due == null) Places.height(area, size, event.rawY.toInt() - size / 2) else height)
                    }
                    glideHome()
                }
            }
            moving
        }
    }

    private companion object { const val EDGE = 12 }
}

private val settingsApps = setOf("com.android.settings", "com.samsung.accessibility", "com.samsung.android.settings", "com.google.android.settings")

/** May the bubble rest over this app? Neither way of hiding it hides a question or answers it: that card comes in any case. */
internal fun mayRest(look: Look.All, front: String, now: Long) = look.showBubble && look.away <= now && front !in look.hidden

/** What a question stands over: its own app, something that leads back to it (the notifications, TerpPilot itself), or something else altogether. */
internal enum class Over { APP, ASIDE, ELSEWHERE }

/** [asked]: the app the question is about, if it is known. It can be the notifications themselves. */
internal fun over(asked: String, front: String, own: String, panel: Boolean) = when {
    asked.isBlank() || asked == front -> Over.APP
    panel || front == own -> Over.ASIDE
    else -> Over.ELSEWHERE
}

/** The dialog [was] has been closed: another window of the same app is in front, and it is larger. Android doesn't tell what is a dialog, and doesn't name the page behind it. A page that is built anew, as after turning the phone, is no larger. */
internal fun dialogGone(was: Pane, now: Pane, all: List<Pane>) = now.id != was.id && all.none { it.id == was.id } && now.box != was.box && was.box.inside(now.box) == was.box

/** Android itself wants an answer: a permission, an installation, a sheet of the Home screen. Nothing of ours may lie over that. [whole]: it fills the screen. */
internal fun systemAsks(pack: String, dialog: Boolean, whole: Boolean): Boolean = when {
    "permissioncontroller" in pack || "packageinstaller" in pack -> true
    pack == "android" || "intentresolver" in pack -> true
    pack == "com.android.systemui" -> !whole
    else -> dialog && (pack in settingsApps || "launcher" in pack || pack.endsWith(".home"))
}

internal enum class Obstruction { CLEAR, UNKNOWN, KEYBOARD, WINDOW }

/** Match our own window first. A missing card or uncertain stacking order never clears an obscured touch. */
internal fun obstruction(id: Int, place: Box, all: List<Pane>): Obstruction {
    val card = all.singleOrNull { it.id == id } ?: return Obstruction.UNKNOWN
    if (id < 0 || card.type != AccessibilityWindowInfo.TYPE_ACCESSIBILITY_OVERLAY || card.box != place || place.area <= 0) return Obstruction.UNKNOWN
    for (other in all) {
        if (other === card || other.layer < card.layer) continue
        if (other.box.area <= 0 || other.layer == card.layer) return Obstruction.UNKNOWN
        if (other.box.inside(place) != null) return if (other.type == AccessibilityWindowInfo.TYPE_INPUT_METHOD) Obstruction.KEYBOARD else Obstruction.WINDOW
    }
    return Obstruction.CLEAR
}
