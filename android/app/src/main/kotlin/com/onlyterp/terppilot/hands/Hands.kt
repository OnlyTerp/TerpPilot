package com.onlyterp.terppilot.hands

import android.accessibilityservice.AccessibilityService
import android.annotation.SuppressLint
import android.app.ActivityManager
import android.app.KeyguardManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.PackageItemInfo
import android.content.pm.PackageManager
import android.database.ContentObserver
import android.graphics.Rect
import android.net.Uri
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.os.PowerManager
import android.provider.Settings
import android.provider.Telephony
import android.telecom.TelecomManager
import android.view.WindowManager
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo as Node
import android.view.accessibility.AccessibilityWindowInfo as Window
import androidx.core.net.toUri
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.bubble.Bubble
import com.onlyterp.terppilot.bubble.WayBack
import com.onlyterp.terppilot.services.askers
import com.onlyterp.terppilot.services.PhoneText
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import terp.core.*
import java.net.URI

class Hands : AccessibilityService() {
    internal val treeLock = Any()
    private var bubble: Bubble? = null
    private val wayBack by lazy { WayBack(this) }
    /** How many want the bubble out of the way. It stays with the service, also when the bubble is a new one. */
    private var hiding = 0
    /** Which page of TerpPilot itself is in front. */
    internal var own = Own.NO
        set(value) { if (field != value) { field = value; bubble?.again() } }
    @Volatile internal var changes = 0L
        private set

    override fun onServiceConnected() {
        val app = try { Terp.here.also { it.session } } catch (_: UninitializedPropertyAccessException) { return }
        // After an update Android can keep this one and connect it a second time. The windows of the first time are dead then.
        disconnect()
        live = this
        if (!app.bubbleClosed()) attach(app)
        contentResolver.registerContentObserver(Settings.Secure.getUriFor(Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES), false, switch)
    }

    internal fun attach(app: Terp) {
        if (live !== this || bubble != null) return
        bubble = Bubble(this, app, hiding).also { it.show() }
        wayBack.show()
    }

    /** Stop TerpPilot and remove its own windows. Leave Android's accessibility switch alone. */
    internal fun closeApp() {
        if (live !== this || bubble == null) return
        val app = Terp.here
        app.setBubbleClosed(true)
        bubble?.hide()
        bubble = null
        wayBack.hide()
        app.reset()
        for (task in getSystemService(ActivityManager::class.java).appTasks) {
            try {
                if (task.taskInfo.baseIntent.component?.packageName == packageName) task.finishAndRemoveTask()
            } catch (_: IllegalArgumentException) { /* the task already finished */ }
        }
    }

    /** Switched off, Android sometimes only cuts the line and says nothing. So the switch itself is watched. */
    private val switch = object : ContentObserver(Handler(Looper.getMainLooper())) {
        override fun onChange(self: Boolean) { if (!enabled()) disconnect() }
    }

    /** A window could not be put up: the line is cut. */
    internal fun cut() { mainExecutor.execute(::disconnect) }

    internal fun conceal(hidden: Boolean) {
        hiding = (hiding + if (hidden) 1 else -1).coerceAtLeast(0)
        bubble?.conceal(hiding)
    }
    override fun onConfigurationChanged(newConfig: android.content.res.Configuration) {
        super.onConfigurationChanged(newConfig)
        bubble?.reworded()
    }

    internal fun showQuestion() { bubble?.showQuestion() }
    /** From a notification: first the app with the question has to be in front again. */
    @SuppressLint("MissingPermission") // Up to Android 11 any app may close the notifications, without a permission.
    internal fun leadToQuestion() {
        if (Build.VERSION.SDK_INT >= 31) performGlobalAction(GLOBAL_ACTION_DISMISS_NOTIFICATION_SHADE)
        else @Suppress("DEPRECATION") sendBroadcast(Intent(Intent.ACTION_CLOSE_SYSTEM_DIALOGS))
        showQuestion()
    }
    internal val hiddenUntil get() = bubble?.hiddenUntil ?: 0
    internal fun showAgain() { bubble?.showAgain() }
    internal fun forget() { mainExecutor.execute { bubble?.forget() } }

    // No source, text, package or title is fetched from an event.
    override fun onAccessibilityEvent(event: AccessibilityEvent) {
        changes++
        if (event.eventType == AccessibilityEvent.TYPE_WINDOWS_CHANGED || event.eventType == AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED) bubble?.windowsChanged()
    }
    override fun onInterrupt() {}
    override fun onUnbind(intent: Intent?): Boolean {
        disconnect()
        return super.onUnbind(intent)
    }

    override fun onDestroy() {
        disconnect()
        super.onDestroy()
    }

    private fun disconnect() {
        val mine = live === this
        if (mine) live = null
        // Switched off means off: no answer that goes on, no microphone, no voice.
        if (mine) Terp.here.reset()
        contentResolver.unregisterContentObserver(switch)
        wayBack.hide()
        bubble?.hide()
        bubble = null
    }

    internal val locked: Boolean get() = live !== this ||
        !getSystemService(PowerManager::class.java).isInteractive ||
        getSystemService(KeyguardManager::class.java).isKeyguardLocked

    internal val displayBox: Rect get() = Rect(getSystemService(WindowManager::class.java).currentWindowMetrics.bounds)

    internal fun front(): Front? {
        if (locked) return null
        val all = windows.sortedByDescending { it.layer }
        val top = inFront(all.map { it.pane() })?.let { front -> all.firstOrNull { it.id == front.id } } ?: return null
        if (locked) return null
        // Identify the app before requesting its descendants.
        val root = (if (Build.VERSION.SDK_INT >= 33) top.getRoot(0) else top.root) ?: return null
        val pack = root.packageName?.toString()?.takeIf { it.isNotBlank() } ?: return null
        val bounds = Rect().also(top::getBoundsInScreen)
        if (!bounds.intersect(displayBox)) return null
        return Front(top, root, pack, bounds, all)
    }

    /** An app is in front that Android keeps from services like this one, such as a bank that protects its window. */
    internal val unseen: Boolean get() = !locked && inFront(windows.map { it.pane() })?.type == Window.TYPE_APPLICATION && front() == null

    /** What stands over the window in front. It is there even where Android keeps the window itself from services like this one. */
    internal val heading: String get() = if (locked) "" else windows.let { all -> inFront(all.map { it.pane() })?.let { top -> all.firstOrNull { it.id == top.id }?.title?.toString()?.flat } }.orEmpty()

    /** The same, but it waits for the focus to come back to the app. While somebody writes in the bubble's own card, nothing goes on behind it. */
    internal fun frontAgain(): Front? {
        val start = SystemClock.elapsedRealtime()
        var free = start
        while (true) {
            front()?.let { return it }
            if (locked) return null
            val all = windows
            val gap = gap(all.map { it.pane() }) { mine -> all.firstOrNull { it.id == mine.id }?.root?.packageName == packageName }
            val now = SystemClock.elapsedRealtime()
            when (gap) {
                Gap.STAYS -> return null
                Gap.WRITING -> if (now - start < 60_000) free = now else return null
                Gap.FOCUS -> if (now - free >= 1_500) return null
            }
            Thread.sleep(40)
        }
    }

    companion object {
        private val connection = MutableStateFlow(false)
        internal val connected = connection.asStateFlow()
        /** A card of the bubble is open, and the bubble stands above it instead of in its place. */
        internal val card = MutableStateFlow(false)
        /** Setup retires its pointer on the first drag, before the resting position is saved. */
        internal val bubbleDrags = MutableStateFlow(0)

        @Volatile var live: Hands? = null
            private set(value) {
                field = value
                connection.value = value != null
            }
    }
}

/** Whether the switch in Android's settings is on. The connection can still be missing. */
internal fun Context.enabled(): Boolean {
    val service = ComponentName(this, Hands::class.java)
    val list = Settings.Secure.getString(contentResolver, Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES)
    return list.orEmpty().split(':').any { ComponentName.unflattenFromString(it) == service }
}

/** What of TerpPilot itself is in front. On its own pages the bubble would only lie on top of something. HOME also says by itself what a request does. */
internal enum class Own { NO, PAGE, HOME }

internal suspend fun Hands.awaitApp(
    pack: String,
    previous: Int? = null,
    matches: (Front) -> Boolean = { true },
) {
    // The first start of a big app can take more than five seconds on a slow phone.
    val settled = staysInFront(80) {
        if (locked) throw Unsure(Line(PhoneText.LOCKED_WAIT))
        val app = front()
        app?.pack == pack && app.key != previous && matches(app)
    }
    if (!settled) throw Unsure(Line(PhoneText.OPEN_UNSURE))
}

// A splash screen may immediately hand off to a different app, such as account setup.
internal suspend fun staysInFront(tenths: Int = 35, visible: () -> Boolean): Boolean {
    var consecutive = 0
    repeat(tenths) {
        delay(100)
        consecutive = if (visible()) consecutive + 1 else 0
        if (consecutive == 6) return true
    }
    return false
}

internal class Front(
    val window: Window,
    val root: Node,
    val pack: String,
    val bounds: Rect,
    val all: List<Window>,
) {
    val key get() = window.id
    val above get() = all.takeWhile { it.id != key }
    val keyboard get() = above.any { it.type == Window.TYPE_INPUT_METHOD }
    val dialog get() = window.parent != null || all.any {
        it.type == Window.TYPE_APPLICATION && it.layer < window.layer &&
            Rect.intersects(bounds, Rect().also(it::getBoundsInScreen))
    }
}

private fun browserIntent(uri: Uri) = Intent(Intent.ACTION_VIEW, uri).addCategory(Intent.CATEGORY_BROWSABLE)

private val bars = listOf("url_bar", "mozac_browser_toolbar_url_view", "mozac_browser_toolbar_edit_url_view",
    "url_bar_text", "address_bar", "location_bar_edit_text", "omnibox_text_field", "browser_toolbar_url_view")

internal val Node.addressBar get() = viewIdResourceName?.substringAfterLast('/') in bars

private fun privateAddress(address: String): Boolean {
    if (containsSecret(address) || containsSecret(Uri.decode(address))) return true
    // Some browsers omit the scheme. Never accept a search, credentials or an internal page as a host.
    val full = if ("://" in address) address else "https://" + address.removePrefix("//")
    val uri = try { URI(full) } catch (_: Exception) { return true }
    return uri.host == null || uri.rawUserInfo != null || uri.scheme?.lowercase() !in listOf("http", "https")
}

internal fun Node.address(): String {
    // While editing, the address being typed may have nothing to do with the page.
    if (!isVisibleToUser || hidden || isShowingHintText || isFocused && isEditable) return ""
    return text?.toString()?.trim().orEmpty()
}

private fun Front.address(): String {
    for (id in bars) {
        val matches = root.findAccessibilityNodeInfosByViewId(pack + ":id/" + id).filter { it.isVisibleToUser }
        if (matches.isNotEmpty()) return matches.singleOrNull()?.address().orEmpty()
    }
    return ""
}

internal data class Page(val name: String, val title: String, val address: String, val browser: Boolean, val closed: String?)

class Device(private val closed: Closed, private val pictures: () -> Boolean) : Phone {
    private val service get() = Hands.live ?: throw Trouble(Line(PhoneText.NEED_ACCESS))
    override val locked get() = service.locked
    override val width get() = service.displayBox.width()
    override val height get() = service.displayBox.height()

    private val browsers by lazy {
        service.packageManager.queryIntentActivities(browserIntent("https://".toUri()), PackageManager.MATCH_ALL)
            .map { it.activityInfo.packageName }.toSet() + setOf(
            "com.android.chrome", "com.chrome.beta", "com.chrome.dev", "com.chrome.canary", "org.chromium.chrome",
            "org.mozilla.firefox", "org.mozilla.fenix", "org.mozilla.firefox_beta", "org.mozilla.focus",
            "com.microsoft.emmx", "com.sec.android.app.sbrowser", "com.brave.browser", "com.android.browser",
            "com.opera.browser", "com.duckduckgo.mobile.android", "com.vivaldi.browser")
    }

    internal fun page(front: Front, knownApp: String? = null): Page {
        val pack = front.pack
        // Keep setup, keys and history out of every request, including the page title.
        if (pack == service.packageName) return Page("TerpPilot", "TerpPilot", "", false, null)
        val app = service.appInfo(pack)
        val name = knownApp ?: app.name
        val browser = pack in browsers
        fun shut(why: String) = Page(name, Closed.TITLE, "", browser, why)
        for (known in setOf(name, app.name, app.other)) if (known.isNotEmpty()) closed.cover(known, pack, "")?.let { return shut(it) }
        val title = front.window.title?.toString().orEmpty().flat
        if (containsSecret(title)) return shut(Line.Key.STAY_OUT_PASSWORDS.english)
        closed.cover(name, pack, title)?.let { return shut(it) }
        if (!browser) return Page(name, title, "", false, null)
        val address = front.address()
        if (address.isBlank()) return shut(PhoneText.SHOW_ADDRESS.english)
        closed.cover(name, pack, title, address, browser)?.let { return shut(it) }
        if (privateAddress(address)) return shut(PhoneText.CHECK_ADDRESS.english)
        return Page(name, title, address, browser, null)
    }

    // Retain numbers between requests for this window, never the nodes or their text.
    private var window: Pair<Int, String>? = null
    private var numbers = Numbers()

    @Synchronized override fun current(): Screen? {
        val hands = service
        val front = hands.frontAgain() ?: return null
        val page = page(front)
        if (hands.locked) return null
        val identity = front.key to front.pack
        if (window != identity) {
            numbers = Numbers()
            window = identity
        }
        return Glass(hands, this, pictures, front.key, front.pack, page, numbers)
    }

    private fun defaultPackages(hands: Hands): Set<String> = buildSet {
        runCatching { hands.getSystemService(TelecomManager::class.java)?.defaultDialerPackage }
            .getOrNull()?.takeIf { it.isNotBlank() }?.let(::add)
        runCatching { Telephony.Sms.getDefaultSmsPackage(hands) }
            .getOrNull()?.takeIf { it.isNotBlank() }?.let(::add)
        runCatching {
            hands.packageManager.resolveActivity(browserIntent("https://example.com".toUri()), PackageManager.MATCH_DEFAULT_ONLY)
                ?.activityInfo?.packageName
        }.getOrNull()?.takeIf { it != "android" && it in browsers }?.let(::add)
    }

    // Asked before every press, and the names of two hundred apps take a moment. Nobody installs one and wants it in the same ten seconds.
    @Volatile private var known = 0L to emptyList<AppInfo>()

    override fun apps(): List<AppInfo> {
        val hands = service
        if (hands.locked) return emptyList()
        known.let { (at, list) -> if (list.isNotEmpty() && SystemClock.elapsedRealtime() - at < 10_000) return list }
        return list(hands).also { known = SystemClock.elapsedRealtime() to it }
    }

    private fun list(hands: Hands): List<AppInfo> {
        val pm = hands.packageManager
        val defaults = defaultPackages(hands)
        val launch = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
        return pm.queryIntentActivities(launch, 0).filter { it.activityInfo.exported }
            .map {
                val pack = it.activityInfo.packageName
                hands.appInfo(pack, pack in defaults, it.activityInfo)
            }
            .distinctBy { it.pack }.sortedBy { it.name }
    }

    override suspend fun open(app: String): Screen {
        val apps = apps()
        val target = apps.singleOrNull { it.pack == app } ?: Words.app(app, apps)
            ?: throw Trouble(Line(PhoneText.APP_NOT_FOUND))
        openBlocked(target, closed)?.let { throw Trouble(it) }
        val intent = service.packageManager.getLaunchIntentForPackage(target.pack)
            ?: throw Trouble(Line(PhoneText.APP_OPEN_FAILED))
        return launch(intent, target.pack)
    }

    override suspend fun go(url: String): Screen {
        if (privateAddress(url)) throw Trouble(Line(PhoneText.WEB_BLOCKED))
        val uri = try { URI(url) } catch (_: Exception) { null }
        if (uri?.host == null || uri.userInfo != null || uri.scheme?.lowercase() !in listOf("https", "http"))
            throw Trouble(Line(PhoneText.WEB_SCHEME))
        // Resolve a generic web address first. The requested host may belong to an app link.
        val pm = service.packageManager
        val any = browserIntent("https://example.invalid/".toUri())
        fun ComponentName.browses() = packageName in browsers && packageName != "android"
        // Without a chosen browser Android names its own question here. Any installed one will do then.
        val browser = any.resolveActivity(pm)?.takeIf { it.browses() }
            ?: pm.queryIntentActivities(any, PackageManager.MATCH_DEFAULT_ONLY).map { ComponentName(it.activityInfo.packageName, it.activityInfo.name) }.firstOrNull { it.browses() }
            ?: throw Trouble(Line(PhoneText.NEED_BROWSER))
        val intent = browserIntent(url.toUri()).setPackage(browser.packageName)
        if (intent.resolveActivity(pm)?.packageName != browser.packageName) throw Trouble(Line(PhoneText.NEED_BROWSER))
        goBlocked(url, service.appName(browser.packageName), browser.packageName, closed)?.let { throw Trouble(it) }
        return launch(intent, browser.packageName)
    }

    private suspend fun launch(intent: Intent, pack: String): Screen {
        val hands = service
        if (hands.locked) throw Trouble(Line(Line.Key.UNLOCK_FIRST))
        currentCoroutineContext().ensureActive()
        try { hands.startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
        catch (_: RuntimeException) { throw Trouble(Line(PhoneText.OPEN_UNAVAILABLE)) }
        // Several short-lived setup windows in the same package do not add up to one stable window.
        var window: Int? = null
        try {
            hands.awaitApp(pack) { front ->
                val same = window == front.key
                window = front.key
                same && front.window.isFocused && front.window.isActive
            }
            // While an account page loads, Android can keep reporting the old focused window.
            // Check the active root independently, without fetching any descendants.
            if (Build.VERSION.SDK_INT >= 33) hands.clearCache()
            val front = hands.front()
            if (front == null || front.pack != pack || front.key != window ||
                !front.window.isFocused || !front.window.isActive || !front.root.refresh() ||
                !front.root.isVisibleToUser || front.root.childCount == 0)
                throw Unsure(Line(PhoneText.APP_LEFT))
            if (Build.VERSION.SDK_INT >= 33 && hands.getRootInActiveWindow(0)?.windowId != window)
                throw Unsure(Line(PhoneText.APP_LEFT))
        } catch (e: Unsure) {
            if (!hands.locked) when (hands.front()?.pack) {
                "com.google.android.gms" -> throw Unsure(Line(PhoneText.PLAY_SERVICES))
                in askers -> throw Unsure(Line(PhoneText.NEED_PERMISSIONS))
                null -> if (hands.unseen && asks(hands.heading)) throw Unsure(Line(PhoneText.NEED_PERMISSIONS))
            }
            throw e
        }
        val visible = current()?.takeIf { it.pack == pack && it.key == window }
            ?: throw Unsure(Line(PhoneText.APP_LEFT))
        if (intent.action == Intent.ACTION_VIEW && visible.isBrowser && visible.closed != null) throw Unsure(Line(PhoneText.BROWSER_UNSURE))
        return visible
    }
}

internal fun Context.appInfo(pack: String, preferred: Boolean = false, info: PackageItemInfo? = null): AppInfo {
    val shown = try { info ?: packageManager.getApplicationInfo(pack, 0) } catch (_: PackageManager.NameNotFoundException) { return AppInfo(pack, pack, preferred) }
    val name = phoneLabel(shown)
    return AppInfo(name, pack, preferred, shown.loadLabel(packageManager).toString().takeIf { it != name }.orEmpty())
}
internal fun Context.appName(pack: String): String = appInfo(pack).name

/** The first time an app is opened, Android may ask for a permission over it. Newer versions hide that window from services like this one, and only its title is left: the question itself. */
internal fun asks(title: String) = title.lastOrNull { !it.isWhitespace() && it.category != CharCategory.FORMAT } in setOf('?', '\uFF1F', '\u061F')

/** The address itself can say something, so a private site is refused before the browser gets it.
 * A page to sign in on may be opened: nothing on it is read. */
internal fun goBlocked(url: String, browser: String, pack: String, closed: Closed): Line? =
    closed.coverLine(browser, pack, "", url, true)?.takeIf { it.key != Line.Key.STAY_OUT_PASSWORDS }

internal fun openBlocked(target: AppInfo, closed: Closed): Line? {
    Words.vaultLine(target.pack, listOf(target))?.let { return it }
    return closed.coverLine(target.name, target.pack, "") ?: target.other.takeIf { it.isNotEmpty() }?.let { closed.coverLine(it, target.pack, "") }
}
