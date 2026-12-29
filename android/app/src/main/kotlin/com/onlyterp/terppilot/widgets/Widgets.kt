package com.onlyterp.terppilot.widgets

import android.app.AlarmManager
import android.app.KeyguardManager
import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.appwidget.AppWidgetProviderInfo
import android.content.*
import android.os.Build
import android.os.Bundle
import android.os.PowerManager
import android.os.SystemClock
import android.os.UserManager
import android.text.format.DateFormat
import android.text.format.DateUtils
import android.util.SizeF
import android.widget.RemoteViews
import androidx.annotation.RequiresApi
import androidx.core.content.ContextCompat
import com.onlyterp.terppilot.Microphone
import com.onlyterp.terppilot.BuildConfig
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.kit.Tones
import com.onlyterp.terppilot.services.PhoneText
import com.onlyterp.terppilot.spoken
import com.onlyterp.terppilot.ui.lacksKey
import com.onlyterp.terppilot.voice.canHear
import java.security.MessageDigest
import java.util.Date
import java.util.UUID
import kotlinx.coroutines.*
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.*
import terp.core.Settings.BrainKind
import terp.core.Line
import terp.core.Look
import terp.core.Routines.Routine
import terp.core.Status
import terp.core.Trouble
import terp.core.View

internal fun Context.component(widget: Widget) = ComponentName(this, widget.provider)
internal fun Context.ids(widget: Widget) = AppWidgetManager.getInstance(this).getAppWidgetIds(component(widget)).sorted()
internal val Context.choices get() = getSharedPreferences("widgets", Context.MODE_PRIVATE)
internal fun Context.unlocked() = getSystemService(UserManager::class.java).isUserUnlocked && !getSystemService(KeyguardManager::class.java).isKeyguardLocked

internal fun Context.routineSalt(): String = synchronized(choices) {
    choices.getString("routine_salt", null) ?: UUID.randomUUID().toString().also { choices.edit().putString("routine_salt", it).apply() }
}

/** Opaque fingerprint of a routine's name and steps so nothing private enters a launcher intent. */
internal fun routineKey(routine: Routine, salt: String): String {
    val digest = MessageDigest.getInstance("SHA-256")
    digest.update(salt.toByteArray(Charsets.UTF_8))
    digest.update(0)
    digest.update(routine.name.toByteArray(Charsets.UTF_8))
    for (goal in routine.goals) {
        digest.update(0)
        digest.update(goal.toByteArray(Charsets.UTF_8))
    }
    return digest.digest().take(16).joinToString("") { "%02x".format(it) }
}

internal fun findRoutine(key: String?, routines: List<Routine>, salt: String): String? =
    if (key.isNullOrEmpty()) null else routines.firstOrNull { routineKey(it, salt) == key }?.name

internal sealed interface WidgetBounds {
    data class Sized(val sizes: List<SizeF>) : WidgetBounds
    data class Orientations(val landscape: Pair<Int, Int>, val portrait: Pair<Int, Int>) : WidgetBounds
    data class Single(val width: Int, val height: Int) : WidgetBounds
}

internal fun widgetBounds(options: Bundle, fallbackW: Int, fallbackH: Int, sdk: Int = Build.VERSION.SDK_INT): WidgetBounds {
    if (sdk >= 31) {
        @Suppress("DEPRECATION")
        val sizes = options.getParcelableArrayList<SizeF>(AppWidgetManager.OPTION_APPWIDGET_SIZES)
            ?.filter { it.width >= 1f && it.height >= 1f }
            ?.distinctBy { it.width.toInt() to it.height.toInt() }
            ?.take(16).orEmpty()
        if (sizes.isNotEmpty()) return WidgetBounds.Sized(sizes)
    }
    fun dim(key: String, fallback: Int) = options.getInt(key, 0).takeIf { it > 0 } ?: fallback
    val minW = dim(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH, fallbackW)
    val maxW = dim(AppWidgetManager.OPTION_APPWIDGET_MAX_WIDTH, minW)
    val minH = dim(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT, fallbackH)
    val maxH = dim(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT, minH)
    val portrait = minOf(minW, maxW) to maxOf(minH, maxH)
    val landscape = maxOf(minW, maxW) to minOf(minH, maxH)
    return if (portrait == landscape) WidgetBounds.Single(portrait.first, portrait.second)
    else WidgetBounds.Orientations(landscape, portrait)
}

@Suppress("DEPRECATION")
internal fun buildRemoteViews(bounds: WidgetBounds, make: (Int, Int) -> RemoteViews): RemoteViews = when (bounds) {
    is WidgetBounds.Sized -> if (Build.VERSION.SDK_INT >= 31) RemoteViews(bounds.sizes.associateWith { make(it.width.toInt(), it.height.toInt()) })
        else make(bounds.sizes.first().width.toInt(), bounds.sizes.first().height.toInt())
    is WidgetBounds.Orientations -> RemoteViews(make(bounds.landscape.first, bounds.landscape.second), make(bounds.portrait.first, bounds.portrait.second))
    is WidgetBounds.Single -> make(bounds.width, bounds.height)
}

internal fun homeOnly(sdk: Int, unlocked: Boolean, host: Int, provider: Int) =
    sdk >= 36 && unlocked && host == AppWidgetProviderInfo.WIDGET_CATEGORY_HOME_SCREEN &&
        provider == (AppWidgetProviderInfo.WIDGET_CATEGORY_HOME_SCREEN or AppWidgetProviderInfo.WIDGET_CATEGORY_NOT_KEYGUARD)

internal fun Context.mayShow(widget: Widget, id: Int): Boolean = runCatching {
    if (id == 0) return Build.VERSION.SDK_INT >= 36 && unlocked() // Preview only. Verify the actual ID before saving.
    val manager = AppWidgetManager.getInstance(this)
    val info = manager.getAppWidgetInfo(id)
    val host = manager.getAppWidgetOptions(id).getInt(AppWidgetManager.OPTION_APPWIDGET_HOST_CATEGORY)
    info?.provider == component(widget) && homeOnly(Build.VERSION.SDK_INT, unlocked(), host, info.widgetCategory)
}.getOrDefault(false)

internal fun Terp.disclosed(widget: Widget, id: Int) =
    choices.getBoolean("$widget/$id", false) && (if (widget == Widget.Status) look.all.answers else look.all.names) && mayShow(widget, id)

internal data class WidgetDisclosure(val ids: List<Int>, val shown: Int) {
    val total get() = ids.size
}

/** What really shows private content on Home right now: existing copies that opted in and pass [mayShow]. */
internal fun Terp.widgetDisclosure(widget: Widget): WidgetDisclosure {
    val copies = runCatching { ids(widget) }.getOrDefault(emptyList())
    return WidgetDisclosure(copies, copies.count { disclosed(widget, it) })
}

/** What is private again is so on the widget first, and then saved. If that fails it throws, and no widget of this kind shows anything after the next start either, if at least one of the two could be saved. */
internal fun Terp.disclose(widget: Widget, id: Int, on: Boolean) = synchronized(choices) {
    if (id !in ids(widget) || !widget.privacy) return@synchronized
    val show = on && mayShow(widget, id)
    val key = "$widget/$id"
    val global = if (widget == Widget.Status) look.all.answers else look.all.names
    val edit = choices.edit().putBoolean("set/$widget/$id", true)
    if (!global) ids(widget).forEach { edit.remove("$widget/$it") }
    if (!show) {
        edit.remove(key)
        Widgets.scrub(this, widget, id)
    }
    try {
        val saved = edit.commit()
        val any = saved && (show || ids(widget).any { it != id && choices.getBoolean("$widget/$it", false) })
        look.change { if (widget == Widget.Status) it.copy(answers = any) else it.copy(names = any) }
        val shown = !show || saved && choices.edit().putBoolean(key, true).commit()
        if (!shown) choices.edit().remove(key).apply()
        if (!saved || !shown) throw Trouble(Line(PhoneText.SAVE_FAILED))
    } finally {
        if (!show) Widgets.scrub(this, widget, id)
        Widgets.changed()
    }
}

/** [now] is the state of this phone. The launcher shows the new widget like that before it adds it, instead of the fixed picture of the picker. */
internal fun Terp.pin(widget: Widget, on: Boolean, now: Contents): Boolean = runCatching {
    val manager = AppWidgetManager.getInstance(this)
    if (!manager.isRequestPinAppWidgetSupported) return false
    // Only Android fills in the new ID. This one-shot callback has no way to open the app or listen.
    val result = Intent(this, Pinned::class.java).setAction(UUID.randomUUID().toString())
        .putExtra("kind", widget.name).putExtra("show", on).putExtra("before", ids(widget).toIntArray())
    val mutable = if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0
    val callback = PendingIntent.getBroadcast(this, 0, result, PendingIntent.FLAG_ONE_SHOT or mutable)
    val context = spoken()
    val picture = Form(context, widget.width, widget.height, now.example(context, on, settings.all.historyDays > 0), context.widgetTones(look.all), preview = true).make(widget)
    val extras = Bundle().apply { putParcelable(AppWidgetManager.EXTRA_APPWIDGET_PREVIEW, picture) }
    manager.requestPinAppWidget(component(widget), extras, callback).also { if (!it) callback.cancel() }
}.getOrDefault(false)

class Pinned : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val widget = Widget.entries.find { it.name == intent.getStringExtra("kind") } ?: return
        val id = intent.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, 0)
        val before = intent.getIntArrayExtra("before") ?: return
        if (id in before || id !in context.ids(widget)) return
        val saved = try { Terp.here.disclose(widget, id, intent.getBooleanExtra("show", false)); true } catch (_: terp.core.Trouble) { false /* It stays private. */ }
        Widgets.additions.tryEmit(saved)
        Widgets.refresh(this)
    }
}

abstract class HomeWidget : AppWidgetProvider() {
    override fun onUpdate(context: Context, manager: AppWidgetManager, ids: IntArray) = Widgets.refresh(this)
    override fun onAppWidgetOptionsChanged(context: Context, manager: AppWidgetManager, id: Int, options: Bundle) = Widgets.refresh(this)
    override fun onDeleted(context: Context, ids: IntArray) {
        synchronized(context.choices) {
            val edit = context.choices.edit()
            for (widget in Widget.entries) for (id in ids) edit.remove("$widget/$id").remove("set/$widget/$id")
            edit.apply()
            runCatching {
                val app = Terp.here
                val answers = app.ids(Widget.Status).any { app.choices.getBoolean("${Widget.Status}/$it", false) }
                val names = app.ids(Widget.Routines).any { app.choices.getBoolean("${Widget.Routines}/$it", false) }
                if (app.look.all.answers != answers || app.look.all.names != names)
                    app.look.change { it.copy(answers = answers, names = names) }
            }.let { }
        }
        Widgets.changed()
    }
    override fun onRestored(context: Context, old: IntArray, new: IntArray) {
        onDeleted(context, old + new)
        runCatching {
            val app = Terp.here
            for (widget in Widget.entries.filter { it.privacy }) for (id in new) if (id in app.ids(widget)) Widgets.scrub(app, widget, id)
        }.let { }
        Widgets.refresh(this)
    }
}
class AskWidget : HomeWidget()
class StatusWidget : HomeWidget()
class TalkWidget : HomeWidget()
class RoutinesWidget : HomeWidget()

/** Hidden for a while, and until when. Somebody who switched the bubble off for good has no such time. */
internal fun hiddenUntil(look: Look.All, now: Long) = look.away.takeIf { look.showBubble && it > now }

internal const val ANSWER_LIFETIME = 3 * 60_000L
internal fun freshAnswer(at: Long, now: Long, lastOff: Long) = at > lastOff && at <= now && now - at < ANSWER_LIFETIME

internal object Widgets {
    private val queue = Channel<Unit>(Channel.CONFLATED)
    private val waiting = mutableListOf<BroadcastReceiver.PendingResult>()
    val revision = MutableStateFlow(0)
    /** A widget was added. False: what it may show could not be saved. */
    val additions = MutableSharedFlow<Boolean>(extraBufferCapacity = 1)

    @Volatile private var lastOff = System.currentTimeMillis()
    private var expiry: Job? = null
    private var scheduled: Long? = null

    /** The timer runs while the phone is awake. An alarm can also wake the provider after process death. */
    private fun arm(app: Terp, at: Long, scope: CoroutineScope): Boolean {
        if (scheduled == at) return true
        val left = at + ANSWER_LIFETIME - System.currentTimeMillis()
        if (left <= 0) return false
        val intent = Intent(app, StatusWidget::class.java).setAction(AppWidgetManager.ACTION_APPWIDGET_UPDATE)
            .putExtra(AppWidgetManager.EXTRA_APPWIDGET_IDS, app.ids(Widget.Status).toIntArray())
        val refresh = PendingIntent.getBroadcast(app, 0, intent, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        app.getSystemService(AlarmManager::class.java).setAndAllowWhileIdle(AlarmManager.ELAPSED_REALTIME, SystemClock.elapsedRealtime() + left, refresh)
        expiry?.cancel()
        scheduled = at
        expiry = scope.launch {
            delay(left)
            lastOff = maxOf(lastOff, at)
            changed()
        }
        return true
    }

    // The words change between steps. Only the run stays the same, even across a question.
    private class Work(val run: Int) {
        val key = UUID.randomUUID().toString()
        fun matches(view: View) = view.mode == View.Mode.WORKING && view.question == null && run == view.run
    }
    @Volatile private var work: Work? = null
    fun task(view: View): String? {
        if (work?.run != view.run) work = null
        if (view.mode != View.Mode.WORKING || view.question != null) return null
        return (work ?: Work(view.run).also { work = it }).key
    }
    fun mayStop(key: String?, view: View) = work?.let { key == it.key && it.matches(view) } == true

    fun changed() { queue.trySend(Unit) }
    fun refresh(receiver: BroadcastReceiver) {
        synchronized(waiting) { receiver.goAsync()?.let { waiting.add(it) } }
        changed()
    }

    /** Replace any launcher-cached answer or routine name immediately without waiting for the debounce queue, or for a file. The queue then adds what may stay: when the answer came, and the numbers of the routines. */
    fun scrub(app: Terp, widget: Widget, id: Int) = runCatching {
        if (!widget.privacy) return@runCatching
        val context = app.spoken()
        val tones = context.widgetTones(app.look.all)
        val manager = AppWidgetManager.getInstance(app)
        val data = context.common(app.look.all, setup = false, app.microphone).copy(damaged = widget == Widget.Routines)
        val bounds = widgetBounds(manager.getAppWidgetOptions(id), widget.width, widget.height)
        manager.updateAppWidget(id, buildRemoteViews(bounds) { w, h -> Form(context, w, h, data, tones).make(widget) })
    }.let { }

    fun Context.common(look: Look.All, setup: Boolean, microphone: Boolean, ears: Boolean = true) = Contents(setup, Hands.connected.value, off = !look.showBubble,
        until = hiddenUntil(look, System.currentTimeMillis())?.let { DateFormat.getTimeFormat(this).format(Date(it)) }, microphone = microphone, ears = ears)

    private fun scrubAll(app: Terp) {
        for (widget in Widget.entries.filter { it.privacy }) for (id in app.ids(widget)) scrub(app, widget, id)
    }

    fun watch(app: Terp, scope: CoroutineScope) {
        scope.launch {
            combine(app.look.view, Hands.connected, app.session.view.distinctUntilChanged { old, new ->
                old.mode == new.mode && old.run == new.run && (old.question == null) == (new.question == null)
            }, Microphone.changed) { _, _, _, _ -> Unit }
                .collect { changed() }
        }
        // When the time is over, the widget says so too. In steps, because the clock of a delay stands still while the phone sleeps.
        scope.launch {
            app.look.view.map { hiddenUntil(it, System.currentTimeMillis()) }.distinctUntilChanged().collectLatest { until ->
                if (until == null) return@collectLatest
                while (until > System.currentTimeMillis()) delay((until - System.currentTimeMillis()).coerceIn(1, 60_000))
                changed()
            }
        }
        ContextCompat.registerReceiver(app, object : BroadcastReceiver() {
            override fun onReceive(context: Context, intent: Intent) {
                if (intent.action == Intent.ACTION_SCREEN_OFF) {
                    lastOff = System.currentTimeMillis()
                    scrubAll(app)
                }
                refresh(this)
            }
        }, IntentFilter().apply {
            addAction(Intent.ACTION_SCREEN_OFF)
            addAction(Intent.ACTION_USER_PRESENT)
            addAction(Intent.ACTION_DATE_CHANGED)
            addAction(Intent.ACTION_TIMEZONE_CHANGED)
            addAction(Intent.ACTION_LOCALE_CHANGED)
        }, ContextCompat.RECEIVER_NOT_EXPORTED)
        scope.launch {
            for (event in queue) {
                delay(60) // A save, a session reset and the new settings often arrive together.
                queue.tryReceive()
                val receivers = synchronized(waiting) { waiting.toList().also { waiting.clear() } }
                try {
                    try { update(app, scope) } catch (_: RuntimeException) { /* The launcher may be changing. */ }
                    revision.value++
                } finally { receivers.forEach { it.finish() } }
            }
        }
    }

    private fun update(app: Terp, scope: CoroutineScope) = with(app) {
        val look = look.all
        val context = spoken()
        val choice = settings.all
        val setup = !choice.welcomed
        val ears = canHear(app, choice)
        try { context.shortcuts(setup, talkLeads(Hands.connected.value, microphone, ears)) } catch (_: RuntimeException) { /* Shortcuts may be unavailable in this profile. */ }
        val manager = AppWidgetManager.getInstance(app)
        val tones = context.widgetTones(look)
        val view = session.view.value
        val task = task(view)
        val listening = view.mode == View.Mode.LISTENING
        val waiting = view.mode == View.Mode.ASKING || view.question != null
        val interactive = getSystemService(PowerManager::class.java).isInteractive
        val last by lazy { history.all.firstOrNull { it.status == Status.ANSWER } }
        val items by lazy { routines.read() }
        val salt by lazy { routineSalt() }
        val keyless by lazy { lacksKey(choice, keys) }
        if (Build.VERSION.SDK_INT >= 35 && !setup) try { advertise(manager, context, tones, Contents(microphone = microphone, ears = ears, limited = choice.brain == BrainKind.NONE)) } catch (_: RuntimeException) { /* The fixed pictures stay. */ }
        for (widget in Widget.entries) for (id in ids(widget)) runCatching {
            val options = manager.getAppWidgetOptions(id)
            val common = context.common(look, setup, microphone, ears).copy(task = task, waiting = waiting, listening = listening)
            val shared = !setup && interactive && widget.privacy && disclosed(widget, id)
            val data = when {
                setup || !widget.privacy || widget == Widget.Status && (listening || waiting || task != null) -> common
                widget == Widget.Status -> {
                    val result = last
                    val show = shared && result != null && freshAnswer(result.at, System.currentTimeMillis(), lastOff) && arm(app, result.at, scope)
                    common.copy(limited = choice.brain == BrainKind.NONE, time = result?.let { context.whenAnswered(it.at) }, at = result?.at, answer = result?.told?.takeIf { show }, keyless = keyless)
                }
                else -> common.copy(rows = items.orEmpty().mapIndexed { i, routine ->
                    Row(if (shared) routine.name else context.getString(S.widgets_number, i + 1), routineKey(routine, salt))
                }, damaged = items == null)
            }
            val bounds = widgetBounds(options, widget.width, widget.height)
            val views = buildRemoteViews(bounds) { w, h -> Form(context, w, h, data, tones).make(widget) }
            // A switch or the host may have changed during measurement. Never publish a stale disclosure.
            val expired = data.answer != null && !freshAnswer(data.at ?: 0, System.currentTimeMillis(), lastOff)
            if (expired || widget.privacy && (look != app.look.all || shared && (!disclosed(widget, id) || !getSystemService(PowerManager::class.java).isInteractive))) {
                scrub(app, widget, id)
                changed()
            } else manager.updateAppWidget(id, views)
        }.onFailure {
            try { manager.updateAppWidget(id, Form(context, 48, 48, Contents(), tones).make(widget)) } catch (_: RuntimeException) { /* Already removed. */ }
        }
    }

    /** From Android 15 on the launcher's list of widgets shows them as this phone gets them, so nobody who only types is promised a microphone. Android allows few such calls, so there is one only after a change. */
    @RequiresApi(35) private fun Terp.advertise(manager: AppWidgetManager, context: Context, tones: Tones, now: Contents) {
        val here = context.resources.configuration
        val key = listOf(BuildConfig.VERSION_CODE, here.locales.toLanguageTags(), here.fontScale, tones.hashCode(), talkLeads(true, now.microphone, now.ears), now.limited, settings.all.historyDays > 0).joinToString("/")
        val home = AppWidgetProviderInfo.WIDGET_CATEGORY_HOME_SCREEN
        val provided = manager.getInstalledProvidersForPackage(packageName, null)
        for (widget in Widget.entries) {
            // A restart of the phone may have dropped the picture.
            val there = provided.find { it.provider == component(widget) }?.let { it.generatedPreviewCategories and home != 0 } ?: continue
            if (there && choices.getString("picker/$widget", null) == key) continue
            val picture = Form(context, widget.width, widget.height, now.example(context, false, settings.all.historyDays > 0), tones, preview = true).make(widget)
            if (manager.setWidgetPreview(component(widget), home, picture)) choices.edit().putString("picker/$widget", key).apply()
        }
    }

    private fun Context.whenAnswered(at: Long): String = if (DateUtils.isToday(at)) DateFormat.getTimeFormat(this).format(Date(at))
        else DateUtils.formatDateTime(this, at, DateUtils.FORMAT_SHOW_DATE or DateUtils.FORMAT_SHOW_TIME or DateUtils.FORMAT_ABBREV_MONTH)
}
