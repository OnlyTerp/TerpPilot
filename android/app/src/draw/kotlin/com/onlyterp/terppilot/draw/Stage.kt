package com.onlyterp.terppilot.draw

import android.Manifest
import android.app.AppOpsManager
import android.app.Application
import android.app.KeyguardManager
import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkInfo
import android.content.Intent
import android.content.res.Configuration
import android.graphics.*
import android.os.Looper
import android.os.SystemClock
import android.view.Choreographer
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.view.WindowManager
import android.view.WindowMetrics
import android.view.inspector.WindowInspector
import androidx.activity.compose.setContent
import androidx.annotation.StringRes
import androidx.compose.runtime.SideEffect
import androidx.compose.ui.platform.AndroidUiDispatcher
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getAllSemanticsNodes
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.text.AnnotatedString
import androidx.core.graphics.drawable.toDrawable
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.bubble.Bubble
import com.onlyterp.terppilot.bubble.BubbleButton
import com.onlyterp.terppilot.bubble.CardWindow
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.ui.MainActivity
import com.onlyterp.terppilot.ui.Page
import com.onlyterp.terppilot.voice.PhoneVoice
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.flow.MutableStateFlow
import org.robolectric.Robolectric
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.shadows.ShadowNetworkInfo
import org.robolectric.shadows.ShadowDisplayManager
import org.robolectric.shadows.ShadowLooper
import terp.core.Keys
import terp.core.Session
import java.lang.reflect.Proxy
import java.time.Duration
import java.time.ZoneOffset
import java.util.TimeZone
import kotlin.coroutines.ContinuationInterceptor
import kotlin.coroutines.EmptyCoroutineContext
import kotlin.math.ceil

/** The phone that a picture is drawn for. */
internal data class Look(
    val width: Int = 412, val height: Int = 915, val dpi: Int = 420, val text: Float = 1f,
    val language: String = "en", val dark: Boolean = true, val bold: Boolean = false,
)

/** [first] is what stands on the screen at once, [whole] the page at its full length, if it scrolls. */
internal class Drawing(val first: Bitmap, val whole: Bitmap?, val faults: List<Fault>)

/** Two made-up apps. */
internal const val MESSAGES = "com.example.messages"
internal const val SHOP = "com.example.market"

private val files = listOf("settings", "history", "routines", "notes", "closed", "keys", "look")

internal object Stage {
    private val app get() = Terp.here

    fun set(look: Look) = with(look) {
        val right = if (language in listOf("ar", "he", "fa", "ur")) "ldrtl" else "ldltr"
        RuntimeEnvironment.setQualifiers("$language-$right-w${width}dp-h${height}dp-${if (dark) "night" else "notnight"}-${dpi}dpi")
        RuntimeEnvironment.setFontScale(text)
        weigh(RuntimeEnvironment.getApplication(), this)
        // As with "Remove animations": a movement without an end would keep the clock here busy for ever.
        android.provider.Settings.Global.putFloat(RuntimeEnvironment.getApplication().contentResolver, android.provider.Settings.Global.ANIMATOR_DURATION_SCALE, 0f)
        // A status bar and the thin bar for gestures, 24 dp each. Robolectric has neither at first, and no public way to ask.
        val ui = Class.forName("org.robolectric.shadows.SystemUi")
        fun kind(name: String) = ui.getDeclaredField(name).apply { isAccessible = true }.get(null)
        val both = ui.getDeclaredMethod("systemUiForDefaultDisplay").apply { isAccessible = true }.invoke(null)
        ui.declaredMethods.single { it.name == "setBehavior" }.apply { isAccessible = true }
            .invoke(both, kind("STANDARD_STATUS_BAR"), kind("GESTURAL_NAVIGATION"))
        Unit
    }

    // "Bold text" in Android's settings.
    @Suppress("DEPRECATION")
    private fun weigh(context: Context, look: Look) = with(context.resources) {
        updateConfiguration(Configuration(configuration).apply { fontWeightAdjustment = if (look.bold) 300 else 0 }, displayMetrics)
    }

    fun draw(scene: Scene, look: Look, inspect: ((List<View>) -> Unit)? = null): Drawing {
        fresh(scene, look)
        return if (scene.page == null) bubble(scene, look, inspect) else page(scene, scene.page, look, inspect)
    }

    /** It is always 9:41 in the pictures, also for what happened at 9:38: at night that would still lie ahead. */
    private fun nine() {
        val minutes = (9 * 60 + 41 - (System.currentTimeMillis() / 60_000 % 1440).toInt()).let { if (it < -720) it + 1440 else it }
        TimeZone.setDefault(TimeZone.getTimeZone(ZoneOffset.ofTotalSeconds(minutes * 60)))
    }

    private fun fresh(scene: Scene, look: Look) {
        set(look)
        nine()
        shadowOf(app.getSystemService(ConnectivityManager::class.java)).setActiveNetworkInfo(ShadowNetworkInfo.newInstance(
            NetworkInfo.DetailedState.CONNECTED, ConnectivityManager.TYPE_WIFI, 0, true, NetworkInfo.State.CONNECTED))
        files.forEach(app.store::delete)
        app.unfinished.seen()
        val permissions = shadowOf(app as Application)
        if (scene.microphone) permissions.grantPermissions(Manifest.permission.RECORD_AUDIO)
        else permissions.denyPermissions(Manifest.permission.RECORD_AUDIO)
        app.replace("keys", object : Keys {
            override fun get(name: String) = "made-up"
            override fun set(name: String, key: String?) = Unit
        })
        app.settings.all = scene.settings
        scene.fill(app)
    }

    private fun page(scene: Scene, page: Page, look: Look, inspect: ((List<View>) -> Unit)?): Drawing {
        display.value = scene.view
        connection.value = scene.connected
        app.look.change { scene.look.copy(theme = if (look.dark) terp.core.Look.Theme.DARK else terp.core.Look.Theme.LIGHT) }
        val control = Robolectric.buildActivity(MainActivity::class.java, Intent().putExtra(MainActivity.PAGE, page.name).putExtra(MainActivity.WHAT, scene.what))
        try {
            weigh(control.get(), look)
            control.setup()
            var there = scene.alone == null
            scene.alone?.let { alone -> control.get().setContent { alone(); SideEffect { there = true } } }
            // Until the page has what it reads from other threads.
            val late = page.place != Page.Home || scene.alone == null
            settle(late)
            if (late) for (i in 0 until 8) {
                val before = shot(control.get().window.decorView)
                settle(true)
                if (before.sameAs(shot(control.get().window.decorView))) break
            }
            check(there) { "${scene.name}: the page before it is still there" }
            val root = control.get().window.decorView
            // What one picture sets off is laid out only by the next one, and that may set off something again.
            inspect?.let { repeat(4) { shot(root); settle(true) }; it(listOf(root)) }
            val first = shot(root)
            val found = Checks.of(listOf(root to Point()), first, look)
            var whole: Bitmap? = null
            var rest = emptyList<Fault>()
            // A phone as long as the page. The configuration, and so the layout for this size, stays. Some pages grow a little late.
            var high = look.height
            repeat(4) {
                val more = Checks.scrolls(root)
                if (more <= 0) return@repeat
                high += ceil(more * 160 / look.dpi).toInt() + 1
                ShadowDisplayManager.changeDisplay(0, "+h${high}dp")
                control.get().window.setLayout(root.width, high * look.dpi / 160)
                settle()
            }
            if (high > look.height) {
                whole = shot(root)
                inspect?.invoke(listOf(root))
                rest = Checks.of(listOf(root to Point()), whole, look)
            }
            for (picture in listOfNotNull(first, whole)) bars(picture, look, dark = !lightBars(root))
            return Drawing(first, whole, (found + rest).distinctBy { it.kind + it.what })
        } finally {
            control.pause().stop().destroy()
            settle()
        }
    }

    /** The bubble over another app, and somebody who uses it. */
    fun <T> use(scene: Scene, look: Look, act: Hand.() -> T): T { fresh(scene, look); clock(); return hand(scene, look, act) }

    private var clocked: Any? = null
    /** Compose has one dispatcher for the whole process. Between two tests Robolectric empties the queue under it, and then it waits for ever for something that is gone. */
    fun clock() {
        if (clocked === app) return
        clocked = app
        val main = AndroidUiDispatcher.Main[ContinuationInterceptor]!!
        fun Any.field(name: String) = javaClass.getDeclaredField(name).apply { isAccessible = true }
        for (it in listOf(main, main.field("frameClock").get(main)!!)) it.field("choreographer").set(it, Choreographer.getInstance())
        for (name in listOf("scheduledTrampolineDispatch", "scheduledFrameDispatch")) main.field(name).setBoolean(main, false)
        // What still waits there has to run: Compose hears of changes that way.
        (main as CoroutineDispatcher).dispatch(EmptyCoroutineContext) { }
    }

    private fun <T> hand(scene: Scene, look: Look, act: Hand.() -> T): T {
        app.look.change { scene.look }
        apps(look)
        keys = 0
        val control = Robolectric.buildService(Hands::class.java)
        try {
            weigh(control.get(), look)
            control.create()
            Hands::class.java.getDeclaredMethod("onServiceConnected").apply { isAccessible = true }.invoke(control.get())
            val hand = Hand(control.get(), look)
            withBars(hand.bubble)
            settle()
            return hand.act()
        } finally {
            keys = 0
            control.destroy()
            settle()
        }
    }

    private fun bubble(scene: Scene, look: Look, inspect: ((List<View>) -> Unit)?): Drawing = hand(scene, look) {
        show(scene.view)
        // Until yes is awake.
        if (scene.view.question != null) pass(2000)
        scene.then(this)
        val windows = WindowInspector.getGlobalWindowViews().map { root -> root to place(root) }
        val metrics = app.resources.displayMetrics
        val picture = Bitmap.createBitmap(metrics.widthPixels, metrics.heightPixels, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(picture)
        when (scene.behind) { Scene.Behind.CHAT -> chat(canvas, look); Scene.Behind.SHOP -> shop(canvas, look); Scene.Behind.LIST -> list(canvas, look) }
        if (keys > 0) keyboard(canvas, look)
        for ((root, at) in windows) {
            shadow(canvas, root, at, look)
            val alpha = (root.layoutParams as WindowManager.LayoutParams).alpha
            canvas.withOffset(at) {
                if (alpha < 1) canvas.saveLayerAlpha(null, (alpha * 255).toInt())
                root.draw(canvas)
                if (alpha < 1) canvas.restore()
            }
        }
        inspect?.invoke(windows.map { it.first })
        val faults = Checks.of(windows, picture, look)
        bars(picture, look, look.dark)
        Drawing(picture, null, faults)
    }

    // Two apps that do not exist, so that a question can show a real icon.
    private fun apps(look: Look) {
        val shadow = shadowOf(app.packageManager)
        for ((pack, sign, tone) in listOf(Triple(MESSAGES, R.drawable.s_bubble, 0xff1f6feb), Triple(SHOP, R.drawable.s_cart, 0xff2e8b57))) {
            val size = 48 * look.dpi / 160
            val icon = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
            val canvas = Canvas(icon)
            canvas.drawRoundRect(0f, 0f, size.toFloat(), size.toFloat(), size / 4f, size / 4f, Paint(Paint.ANTI_ALIAS_FLAG).apply { color = tone.toInt() })
            app.getDrawable(sign)!!.apply { setTint(Color.WHITE); setBounds(size / 5, size / 5, size * 4 / 5, size * 4 / 5) }.draw(canvas)
            shadow.setApplicationIcon(pack, icon.toDrawable(app.resources))
        }
    }

    /** How high the keyboard is, in pixels. Android tells windows about it, so this has to. */
    var keys = 0

    // On a phone the bubble learns from the window manager where Android's bars and the keyboard are. Robolectric's says there are none.
    private fun withBars(bubble: Bubble) {
        val field = Bubble::class.java.getDeclaredField("windows").apply { isAccessible = true }
        val real = field.get(bubble) as WindowManager
        val unit = app.resources.displayMetrics.density
        val bar = (BAR * unit).toInt()
        field.set(bubble, Proxy.newProxyInstance(javaClass.classLoader, arrayOf(WindowManager::class.java)) { _, method, args ->
            if (method.name == "getCurrentWindowMetrics") WindowMetrics(real.currentWindowMetrics.bounds, WindowInsets.Builder().setInsets(WindowInsets.Type.systemBars(), Insets.of(0, bar, 0, bar))
                .setInsets(WindowInsets.Type.ime(), Insets.of(0, 0, 0, keys)).build(), unit)
            else method.invoke(real, *args.orEmpty())
        })
        bubble.settleAgain()
    }

    private fun Bubble.settleAgain() = Bubble::class.java.getDeclaredMethod("place").apply { isAccessible = true }.invoke(this)

    /** What somebody does with the bubble and its cards. */
    class Hand(private val hands: Hands, private val look: Look) {
        val bubble = Hands::class.java.getDeclaredField("bubble").apply { isAccessible = true }.get(hands) as Bubble
        val app get() = Stage.app
        private val roots get() = WindowInspector.getGlobalWindowViews()

        fun show(view: terp.core.View) { display.value = view; settle(); settle() }
        /** [change]: the present view, a little later. */
        fun next(change: (terp.core.View) -> terp.core.View) = show(change(display.value))
        fun pass(ms: Long) { repeat((ms / 250).toInt().coerceIn(1, 40)) { shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(maxOf(250, ms / 40))) } }

        fun bubble() { roots.filterIsInstance<BubbleButton>().single().performClick(); settle() }
        fun hold() { roots.filterIsInstance<BubbleButton>().single().performLongClick(); settle() }

        /** A button in a card, by its words. */
        fun tap(@StringRes name: Int) = tap(bubble.words().getString(name))
        fun tap(name: String) { button(name)!!.config[SemanticsActions.OnClick].action!!(); settle() }
        fun there(@StringRes name: Int) = button(bubble.words().getString(name)) != null
        private fun nodes() = roots.flatMap { it.all() }.filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(true) }.filter { it.layoutInfo.isPlaced }
        private fun button(name: String) = nodes().find { node -> SemanticsActions.OnClick in node.config &&
            (node.config.getOrNull(SemanticsProperties.Text)?.any { it.text == name } == true || node.config.getOrNull(SemanticsProperties.ContentDescription)?.contains(name) == true) }
        fun type(text: String) { nodes().single { SemanticsActions.SetText in it.config }.config[SemanticsActions.SetText].action!!(AnnotatedString(text)); settle() }

        /** The keyboard comes: 270 high, or what a phone on its side has room for. */
        fun keyboard() { keys = (minOf(270f, look.height * .5f) * look.dpi / 160).toInt(); bubble.settleAgain(); settle() }

        /** Another app draws over the card while it is touched. */
        fun covered() {
            val card = roots.filterIsInstance<CardWindow>().single()
            val now = SystemClock.uptimeMillis()
            for (action in listOf(MotionEvent.ACTION_DOWN, MotionEvent.ACTION_CANCEL)) {
                val event = MotionEvent.obtain(now, now, action, 1, arrayOf(MotionEvent.PointerProperties()), arrayOf(MotionEvent.PointerCoords().apply { x = 5f; y = 5f; pressure = 1f }), 0, 0, 1f, 1f, 0, 0, 0, MotionEvent.FLAG_WINDOW_IS_OBSCURED)
                card.dispatchTouchEvent(event)
                event.recycle()
            }
            settle()
        }

        /** The app that the bubble lies over. */
        fun front(pack: String) = Bubble::class.java.getDeclaredField("front").apply { isAccessible = true }.set(bubble, pack)

        /** The question was read out to its end. */
        fun readOut() {
            val said = PhoneVoice::class.java.getDeclaredField("last").apply { isAccessible = true }.get(app.voice)
            @Suppress("UNCHECKED_CAST") (said as MutableStateFlow<PhoneVoice.Said?>).value = display.value.question?.let(PhoneVoice::Said)
            settle()
        }

        fun lock() {
            shadowOf(app.getSystemService(KeyguardManager::class.java)).setKeyguardLocked(true)
            app.sendBroadcast(Intent(Intent.ACTION_SCREEN_OFF)); settle()
        }
        fun unlock() {
            shadowOf(app.getSystemService(KeyguardManager::class.java)).setKeyguardLocked(false)
            app.sendBroadcast(Intent(Intent.ACTION_USER_PRESENT)); settle()
        }

        private fun Bubble.words() = Bubble::class.java.getDeclaredField("words").apply { isAccessible = true }.get(this) as Context

        /** Where a window stands. The lower ones count from the bottom. */
        fun place(root: View): Point {
            val at = root.layoutParams as WindowManager.LayoutParams
            return Point(at.x, if (at.gravity and Gravity.BOTTOM == Gravity.BOTTOM) app.resources.displayMetrics.heightPixels - at.y - root.height else at.y)
        }
    }

    /** Let the app do what is due, and a second more for what it does a little later. */
    fun settle(slow: Boolean = false) {
        ShadowLooper.idleMainLooper()
        repeat(if (slow) 5 else 1) {
            if (slow) Thread.sleep(20)      // files and keys are read on other threads
            repeat(4) { shadowOf(android.os.Looper.getMainLooper()).idleFor(Duration.ofMillis(150)) }
        }
    }

    fun shot(root: View): Bitmap = Bitmap.createBitmap(root.width, root.height, Bitmap.Config.ARGB_8888).also { root.draw(Canvas(it)) }

    // The session has no way in for made-up content, and the app should not get one for this.
    @Suppress("UNCHECKED_CAST")
    fun now(view: terp.core.View) { display.value = view }
    fun connected(on: Boolean) { connection.value = on }
    /** Android's own switch for the microphone. An allowed app is only told by what Android has noted for it. */
    fun switchedOff(on: Boolean) {
        shadowOf(app.getSystemService(AppOpsManager::class.java)).setMode(AppOpsManager.OPSTR_RECORD_AUDIO, android.os.Process.myUid(), app.packageName, if (on) AppOpsManager.MODE_IGNORED else AppOpsManager.MODE_ALLOWED)
        settle()
    }
    private val display get() = Session::class.java.getDeclaredField("display").apply { isAccessible = true }.get(app.session) as MutableStateFlow<terp.core.View>
    @Suppress("UNCHECKED_CAST")
    private val connection get() = Hands::class.java.getDeclaredField("connection").apply { isAccessible = true }.get(null) as MutableStateFlow<Boolean>
    private fun Any.replace(field: String, value: Any) = javaClass.getDeclaredField(field).apply { isAccessible = true }.set(this, value)

    private fun lightBars(root: View) = root.windowInsetsController?.let {
        it.systemBarsAppearance and WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS != 0
    } ?: false

    // Android draws these two itself. They are here to show how much room they take.
    private fun bars(picture: Bitmap, look: Look, dark: Boolean) {
        val unit = look.dpi / 160f
        val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = if (dark) Color.WHITE else Color.BLACK; textSize = 13 * unit; typeface = Typeface.create(Typeface.DEFAULT, 500, false) }
        val canvas = Canvas(picture)
        canvas.drawText("9:41", 20 * unit, 17 * unit, paint)
        val right = picture.width - 20 * unit
        paint.style = Paint.Style.STROKE; paint.strokeWidth = 1.2f * unit
        canvas.drawRoundRect(right - 20 * unit, 7.5f * unit, right, 17 * unit, 3 * unit, 3 * unit, paint)
        paint.style = Paint.Style.FILL
        canvas.drawRoundRect(right - 18 * unit, 9.5f * unit, right - 6 * unit, 15 * unit, unit, unit, paint)
        val half = minOf(54 * unit, picture.width / 6f)
        val y = picture.height - 11 * unit
        canvas.drawRoundRect(picture.width / 2 - half, y - 2 * unit, picture.width / 2 + half, y + 2 * unit, 2 * unit, 2 * unit, paint)
    }

    // What the phone draws around a window that floats.
    private fun shadow(canvas: Canvas, root: View, at: Point, look: Look) {
        if (root.elevation == 0f) return
        val outline = Outline().also { root.outlineProvider.getOutline(root, it) }
        val box = Rect()
        if (!outline.getRect(box)) return
        val unit = look.dpi / 160f
        val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0x59000000; maskFilter = BlurMaskFilter(7 * unit, BlurMaskFilter.Blur.NORMAL) }
        val alpha = (root.layoutParams as WindowManager.LayoutParams).alpha
        paint.alpha = (paint.alpha * alpha * Color.alpha(root.outlineSpotShadowColor) / 255).toInt()
        val round = maxOf(outline.radius, 0f)
        canvas.drawRoundRect(at.x + box.left - unit, at.y + box.top + unit, at.x + box.right + unit, at.y + box.bottom + 5 * unit, round, round, paint)
    }

    // A keyboard, to show how much room it leaves.
    private fun keyboard(canvas: Canvas, look: Look) {
        val unit = look.dpi / 160f
        val top = canvas.height - keys.toFloat()
        val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = if (look.dark) 0xff1b1d20.toInt() else 0xffe3e6ea.toInt() }
        canvas.drawRect(0f, top, canvas.width.toFloat(), canvas.height.toFloat(), paint)
        val rows = listOf("qwertyuiop", "asdfghjkl", "zxcvbnm", " ")
        val high = (keys - BAR * unit) / 4.4f
        val words = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = if (look.dark) Color.WHITE else 0xff1c2024.toInt(); textAlign = Paint.Align.CENTER; textSize = minOf(20 * unit, high * .5f) }
        paint.color = if (look.dark) 0xff34383d.toInt() else Color.WHITE
        val wide = canvas.width / 10f
        rows.forEachIndexed { row, keys ->
            val from = (canvas.width - keys.length * wide * (if (row == 3) 5 else 1)) / 2
            keys.forEachIndexed { i, key ->
                val key2 = if (row == 3) 5 * wide else wide
                val y = top + high * (.2f + row)
                canvas.drawRoundRect(from + i * key2 + 2 * unit, y + 3 * unit, from + (i + 1) * key2 - 2 * unit, y + high - 3 * unit, 6 * unit, 6 * unit, paint)
                canvas.drawText(key.toString(), from + (i + .5f) * key2, y + high / 2 + words.textSize * .35f, words)
            }
        }
    }

    private fun title(canvas: Canvas, look: Look, title: String): Paint {
        val unit = look.dpi / 160f
        canvas.drawColor(if (look.dark) 0xff101316.toInt() else 0xfff7f8fa.toInt())
        return Paint(Paint.ANTI_ALIAS_FLAG).apply { color = if (look.dark) 0xffe3e6ea.toInt() else 0xff1c2024.toInt(); textSize = 22 * unit; typeface = Typeface.create(Typeface.DEFAULT, 600, false)
            canvas.drawText(title, 20 * unit, 66 * unit, this); textSize = 16 * unit; typeface = Typeface.DEFAULT }
    }

    private fun shop(canvas: Canvas, look: Look) {
        val unit = look.dpi / 160f
        val words = title(canvas, look, "Green Street Market")
        listOf("2 × Tea" to "$12.00", "1 × Bread" to "$4.00", "Total" to "$16.00").forEachIndexed { i, (thing, price) ->
            canvas.drawText(thing, 20 * unit, (110 + 40 * i) * unit, words)
            canvas.drawText(price, canvas.width - 20 * unit - words.measureText(price), (110 + 40 * i) * unit, words)
        }
    }

    private fun list(canvas: Canvas, look: Look) {
        val unit = look.dpi / 160f
        val words = title(canvas, look, "Shopping list")
        val box = Paint(words).apply { style = Paint.Style.STROKE; strokeWidth = 2 * unit }
        listOf("Tea", "Bread", "Apples").forEachIndexed { i, thing ->
            canvas.drawRoundRect(20 * unit, (92 + 38 * i) * unit, 38 * unit, (110 + 38 * i) * unit, 4 * unit, 4 * unit, box)
            canvas.drawText(thing, 52 * unit, (107 + 38 * i) * unit, words)
        }
    }

    // Something for the bubble to float over. Not a real app.
    private fun chat(canvas: Canvas, look: Look) {
        val unit = look.dpi / 160f
        canvas.drawColor(if (look.dark) 0xff101316.toInt() else 0xfff7f8fa.toInt())
        val ink = if (look.dark) 0xffe3e6ea.toInt() else 0xff1c2024.toInt()
        val words = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = ink; textSize = 20 * unit; typeface = Typeface.create(Typeface.DEFAULT, 500, false) }
        val box = Paint(Paint.ANTI_ALIAS_FLAG)
        val wide = canvas.width.toFloat()
        canvas.drawText("Priya", 24 * unit, 62 * unit, words)
        words.textSize = 15 * unit
        words.typeface = Typeface.DEFAULT
        var y = 92 * unit
        for ((mine, line) in listOf(false to "Are you on your way?", true to "Nearly there", false to "Tom is here already", false to "Mia found a table outside")) {
            val w = words.measureText(line) + 28 * unit
            val x = if (mine) wide - w - 16 * unit else 16 * unit
            box.color = if (mine) (if (look.dark) 0xff274b7a.toInt() else 0xffcfe1fb.toInt()) else if (look.dark) 0xff23282d.toInt() else 0xffe6e9ee.toInt()
            canvas.drawRoundRect(x, y, x + w, y + 42 * unit, 20 * unit, 20 * unit, box)
            canvas.drawText(line, x + 14 * unit, y + 26 * unit, words)
            y += 54 * unit
        }
        val low = canvas.height - 84 * unit
        box.color = if (look.dark) 0xff23282d.toInt() else 0xffe6e9ee.toInt()
        canvas.drawRoundRect(16 * unit, low, wide - 16 * unit, low + 48 * unit, 24 * unit, 24 * unit, box)
        words.alpha = 150
        canvas.drawText("Text message", 34 * unit, low + 29 * unit, words)
    }
}

internal fun View.all(): Sequence<View> = sequence {
    yield(this@all)
    if (this@all is android.view.ViewGroup) for (i in 0 until childCount) yieldAll(getChildAt(i).all())
}

private inline fun Canvas.withOffset(at: Point, draw: () -> Unit) {
    save(); translate(at.x.toFloat(), at.y.toFloat()); draw(); restore()
}
