package com.onlyterp.terppilot.services

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.SystemClock
import android.provider.AlarmClock
import android.provider.CalendarContract
import android.provider.MediaStore
import android.provider.Settings
import android.provider.Telephony
import com.onlyterp.terppilot.hands.Device
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.hands.Page
import com.onlyterp.terppilot.hands.appInfo
import com.onlyterp.terppilot.hands.awaitApp
import com.onlyterp.terppilot.hands.openBlocked
import com.onlyterp.terppilot.hands.phoneLabel
import com.onlyterp.terppilot.hands.staysInFront
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import terp.core.Line
import terp.core.Closed
import terp.core.Countdown
import terp.core.Row
import terp.core.Step
import terp.core.Trouble
import terp.core.Unsure
import terp.core.Words
import terp.core.containsSecret
import java.time.*
import java.time.format.DateTimeParseException
import kotlin.math.roundToInt

// A player can start music in place and Maps can update the route on its existing map.
// Only acknowledge sending the request or opening Maps. The foreground still has to settle.
internal fun inPlaceRequest(action: String?, pack: String, url: String?): Boolean =
    action == MediaStore.INTENT_ACTION_MEDIA_PLAY_FROM_SEARCH ||
        (action == Intent.ACTION_VIEW && pack == "com.google.android.apps.maps" &&
            url?.startsWith("https://www.google.com/maps/dir/?") == true)

// A successful startActivity alone does not mean the app made it to the front.
// What is handed over can be private too. So the list is asked before, for the app that Android chose.
// [proven]: the caller looks at the result itself. So a window that was there before will do, such as Clock when a timer is set.
internal suspend fun Context.open(intent: Intent, what: String, closed: Closed, proven: Boolean = false): String {
    val hands = Hands.live ?: throw Trouble(Line(PhoneText.NEED_ACCESS))
    val target = formHandler(intent, what)
    openBlocked(appInfo(target.packageName), closed)?.let { throw Trouble(it) }
    val old = hands.front()
    if (hands.locked) throw Trouble(Line(Line.Key.UNLOCK_FIRST))
    currentCoroutineContext().ensureActive()
    try {
        hands.startActivity(intent.setComponent(target).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    } catch (_: RuntimeException) {
        throw Trouble(openFailure(what))
    }
    val changedWindow = !proven && !inPlaceRequest(intent.action, target.packageName, intent.dataString)
    try { hands.awaitApp(target.packageName, old?.takeIf { changedWindow && it.pack == target.packageName }?.key) } catch (e: Unsure) {
        // Android can ask something about the app before it lets anybody see it.
        if (!hands.locked && hands.front()?.pack in askers) throw Unsure(Line(PhoneText.NEED_PERMISSIONS))
        throw e
    }
    return target.packageName
}

internal val askers = setOf("com.android.permissioncontroller", "com.google.android.permissioncontroller")

/** Opens one page of Android's settings, and gives the title that stands over it. */
internal suspend fun Context.openPage(intent: Intent, closed: Closed): String {
    val hands = Hands.live ?: throw Trouble(Line(PhoneText.NEED_ACCESS))
    val target = formHandler(intent, "Settings")
    openBlocked(appInfo(target.packageName), closed)?.let { throw Trouble(it) }
    val label = try { phoneLabel(packageManager.getActivityInfo(target, 0)).trim() }
        catch (_: android.content.pm.PackageManager.NameNotFoundException) { throw Trouble(Line(PhoneText.PAGE_MISSING)) }
    val device = Device(closed) { false }
    val old = hands.front()?.key
    if (hands.locked) throw Trouble(Line(Line.Key.UNLOCK_FIRST))
    currentCoroutineContext().ensureActive()
    // Without CLEAR_TOP Android only brings Settings forward if this page was opened first there, whatever page stands on top now.
    try { hands.startActivity(intent.setComponent(target).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP)) }
    catch (_: RuntimeException) { throw Trouble(openFailure("Settings")) }
    var page: Page? = null
    var heading = ""
    // A page that Settings hands to another app can take a few seconds.
    val settled = staysInFront(70) {
        if (hands.locked) throw Unsure(Line(PhoneText.LOCKED_WAIT))
        val front = hands.front()
        val now = front?.let(device::page)
        val same = now != null && now == page
        page = now
        heading = now?.title ?: hands.heading
        if (now == null) hidden(heading, label) else same && front.window.isFocused && opened(front.pack, now, front.key != old, target.packageName, label)
    }
    if (!settled) throw Unsure(Line(PhoneText.SETTINGS_UNSURE))
    return heading
}

// Settings hands some pages to other apps of the phone.
private val settingsHelpers = setOf("com.google.android.permissioncontroller", "com.android.permissioncontroller", "com.samsung.accessibility",
    "com.samsung.android.lool", "com.samsung.android.sm", "com.samsung.android.sm_cn", "com.google.android.settings.intelligence")

/** Android keeps some of its pages from services like this one, such as "Security & privacy". Then only the words over it can say that it is the one. */
internal fun hidden(heading: String, label: String): Boolean =
    label.isNotBlank() && !containsSecret(heading) && " ${Words.joined(label)} " in " ${Words.joined(heading)} "

/** Android's own name for the page is the best proof. But "Wi-Fi" can be headed "Internet", and then only a window counts that was not there before.
 * Some pages close by themselves again: what stood there before proves nothing. */
internal fun opened(pack: String, page: Page, fresh: Boolean, target: String, label: String): Boolean =
    (pack == target || pack in settingsHelpers) && page.closed == null && !page.browser && page.title.isNotBlank() && !page.title.equals(page.name, ignoreCase = true) &&
        (fresh || page.title.trim().equals(label, ignoreCase = true))

internal fun settingsActions(page: String?): List<String> = when (page) {
    "" -> listOf(Settings.ACTION_SETTINGS)
    "wifi" -> listOf(Settings.ACTION_WIFI_SETTINGS)
    "bluetooth" -> listOf(Settings.ACTION_BLUETOOTH_SETTINGS)
    // The page of the battery saver can close again at once.
    "battery" -> listOf(Intent.ACTION_POWER_USAGE_SUMMARY, Settings.ACTION_BATTERY_SAVER_SETTINGS)
    "display" -> listOf(Settings.ACTION_DISPLAY_SETTINGS)
    "sound" -> listOf(Settings.ACTION_SOUND_SETTINGS)
    "apps" -> listOf(Settings.ACTION_MANAGE_APPLICATIONS_SETTINGS)
    "location" -> listOf(Settings.ACTION_LOCATION_SOURCE_SETTINGS)
    "accessibility" -> listOf(Settings.ACTION_ACCESSIBILITY_SETTINGS)
    "notifications" -> listOf("android.settings.NOTIFICATION_SETTINGS")
    "storage" -> listOf(Settings.ACTION_INTERNAL_STORAGE_SETTINGS)
    "security" -> listOf(Settings.ACTION_SECURITY_SETTINGS)
    "default apps" -> listOf(Settings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS)
    "about phone" -> listOf(Settings.ACTION_DEVICE_INFO_SETTINGS)
    "date and time" -> listOf(Settings.ACTION_DATE_SETTINGS)
    "language" -> listOf(Settings.ACTION_LOCALE_SETTINGS)
    "keyboard" -> listOf(Settings.ACTION_INPUT_METHOD_SETTINGS)
    "privacy" -> listOf(Settings.ACTION_PRIVACY_SETTINGS)
    "network" -> listOf(Settings.ACTION_WIRELESS_SETTINGS)
    "data usage" -> listOf(Settings.ACTION_DATA_USAGE_SETTINGS)
    "accounts" -> listOf(Settings.ACTION_SYNC_SETTINGS)
    else -> throw Trouble(Line(PhoneText.UNKNOWN_PAGE))
}

internal suspend fun Context.openForm(step: Step, closed: Closed, guidance: Boolean = false): Line = when (step.act) {
    "timer", "alarm" -> clock(step, closed)
    "settings" -> {
        val actions = settingsActions(step.string("page"))
        val action = actions.firstOrNull { Intent(it).resolveActivity(packageManager) != null } ?: actions.first()
        if (action == Settings.ACTION_SETTINGS) { open(Intent(action), "Settings", closed); Line(PhoneText.SETTINGS_OPEN) }
        else Line(PhoneText.SETTINGS_PAGE_OPEN, openPage(Intent(action), closed))
    }
    "navigate" -> {
        open(directions(step, guidance), "Maps", closed)
        Line(PhoneText.MAPS_OPEN)
    }
    "dial" -> {
        val number = phoneNumber(step.field("number")) ?: throw Trouble(Line(PhoneText.ONE_NUMBER))
        val pack = open(Intent(Intent.ACTION_DIAL, Uri.fromParts("tel", number, null)), "the dialler", closed, proven = true)
        if (!formVisible(pack, closed) { rows, _ -> showsNumber(rows, number) })
            throw Unsure(Line(PhoneText.NUMBER_UNSURE))
        Line(PhoneText.DIALLER_OPEN)
    }
    "message" -> {
        val number = phoneNumber(step.field("to"))
        // A name can be mistaken for digits. Let the user choose it inside Messages.
        val address = if (number == null) Uri.parse("smsto:") else Uri.fromParts("smsto", number, null)
        val sms = Telephony.Sms.getDefaultSmsPackage(this) ?: throw Trouble(Line(PhoneText.DEFAULT_MESSAGES))
        val intent = Intent(Intent.ACTION_SENDTO, address).setPackage(sms).putExtra("sms_body", step.field("text"))
        val pack = open(intent, "Messages", closed, proven = number != null)
        if (number == null) throw Unsure(Line(PhoneText.PICK_RECIPIENT))
        if (!formVisible(pack, closed) { rows, last -> verifyDraft(rows, number, step.field("text"), last) })
            throw Unsure(Line(PhoneText.DRAFT_UNSURE))
        Line(PhoneText.MESSAGES_OPEN)
    }
    "event" -> {
        val pack = open(event(step), "Calendar", closed, proven = true)
        if (!formVisible(pack, closed) { rows, _ -> showsEvent(rows, step) })
            throw Unsure(Line(PhoneText.EVENT_UNSURE))
        Line(PhoneText.CALENDAR_OPEN)
    }
    else -> throw Trouble(Line(PhoneText.UNKNOWN_COMMAND))
}

// A successful handoff can leave an empty form, an old conversation or a welcome page.
private suspend fun formVisible(pack: String, closed: Closed, matches: (List<Row>, Boolean) -> Boolean): Boolean {
    val device = Device(closed) { false }
    repeat(6) {
        if (it > 0) delay(150)
        val screen = device.current() ?: return false
        if (screen.pack != pack || screen.closed != null || screen.isBrowser) return false
        try {
            screen.readAll()
            if (screen.closed != null || screen.dialog != null || screen.rows.any { row -> row.secret }) return false
            // An editor's listed value may end in a truncation mark.
            if (screen.partial) return@repeat
            val rows = screen.rows.map { row ->
                if (row.kind.holdsText) row.copy(value = screen.whole(row)) else row
            }
            if (matches(rows, it == 5)) return true
        } catch (_: Trouble) {
            return false
        }
    }
    return false
}

/** The timers that already run with about this much time left. Nothing if Clock's page can't be read: then nobody knows which one is new. */
private suspend fun Context.timersBefore(length: Int, closed: Closed): List<Countdown.Other>? {
    // This is only a look beforehand. Whatever comes of it, the timer itself is still asked for.
    val pack = try { open(Intent(AlarmClock.ACTION_SHOW_TIMERS), "the timers in Clock", closed, proven = true) } catch (_: Trouble) { return null } catch (_: Unsure) { return null }
    val device = Device(closed) { false }
    fun look(): List<Row>? {
        val screen = device.current()?.takeIf { it.pack == pack && it.closed == null && !it.isBrowser } ?: return null
        try { screen.readAll() } catch (_: Trouble) { return null }
        return screen.rows.takeIf { screen.closed == null && screen.dialog == null }
    }
    // The page of the alarms can still stand there for a moment.
    var rows: List<Row>? = null
    val start = SystemClock.elapsedRealtime()
    while (true) {
        val now = look()
        if (now != null && now.map { it.name } == rows?.map { it.name } && SystemClock.elapsedRealtime() - start >= 350) break
        if (SystemClock.elapsedRealtime() - start > 2500) return null
        rows = now
        delay(120)
    }
    val at = SystemClock.elapsedRealtime()
    val times = Countdown.times(rows ?: return null)
    if (!Countdown.near(times, length)) return emptyList()
    delay(1000)
    val others = Countdown.others(times, Countdown.times(look() ?: return null), at, SystemClock.elapsedRealtime() - at)
    // After a few seconds the two are apart, and the new one can be told from it.
    while (others.any { it.like(length, SystemClock.elapsedRealtime()) }) delay(250)
    return others
}

// Android does not say whether Clock took the timer. Its page does: the time that is left goes down.
private suspend fun timerRuns(pack: String, closed: Closed, length: Int, since: Long, others: List<Countdown.Other>): Boolean {
    val device = Device(closed) { false }
    val seen = mutableListOf<Pair<Long, Set<Int>>>()
    while (SystemClock.elapsedRealtime() - since < 5000) {
        // While Clock brings the new timer in, there can be a moment without a page to read.
        val screen = device.current()?.takeIf { it.pack == pack && !it.isBrowser }
        val read = screen != null && screen.closed == null && try { screen.readAll(); true } catch (_: Trouble) { false }
        if (screen?.closed != null) return false
        if (!read || screen!!.dialog != null) { delay(200); continue }
        val now = SystemClock.elapsedRealtime()
        val times = Countdown.times(screen.rows)
        if (seen.any { (at, before) -> Countdown.runs(before, times, now - at, length, now - since, at, others) }) return true
        seen += now to times
        delay(200)
    }
    return false
}

internal fun showsNumber(rows: List<Row>, number: String): Boolean {
    val field = rows.singleOrNull { it.kind.holdsText && !it.secret } ?: return false
    return phoneNumber(field.value) == number
}

private val recipientIds = setOf("recipient", "recipient_name", "contact_number", "conversation_title",
    "conversation_name", "action_bar_title", "toolbar_title", "recipients_editor")

internal fun verifyDraft(rows: List<Row>, number: String, text: String, last: Boolean = true): Boolean {
    if (showsDraft(rows, number, text)) return true
    if (!last) return false
    val editor = rows.singleOrNull { it.kind.holdsText && it.code !in recipientIds }
    if (editor != null && !editor.secret && editor.enabled && text.isNotBlank() && editor.value == text)
        throw Unsure(Line(PhoneText.DRAFT_RECIPIENT))
    throw Unsure(Line(PhoneText.DRAFT_UNSURE))
}

internal fun showsDraft(rows: List<Row>, number: String, text: String): Boolean {
    val recipient = rows.singleOrNull { !it.secret && it.code in recipientIds } ?: return false
    val editor = rows.singleOrNull { it != recipient && it.kind.holdsText && !it.secret } ?: return false
    return editor.enabled && editor.value == text &&
        phoneNumber(if (recipient.kind.holdsText) recipient.value else recipient.label) == number
}

private fun phoneNumber(input: String): String? {
    if (!input.matches(Regex("""\+?[0-9(). -]+"""))) return null
    return input.filter { it in "+0123456789" }.takeIf { it.count(Char::isDigit) in 1..15 }
}

internal fun directions(step: Step, guidance: Boolean = false): Intent {
    val mode = when (step.string("how") ?: "drive") {
        "drive" -> "driving"
        "walk" -> "walking"
        "bike" -> "bicycling"
        "transit" -> "transit"
        else -> throw Trouble(Line(PhoneText.DIRECTIONS))
    }
    val uri = Uri.parse("https://www.google.com/maps/dir/").buildUpon().appendQueryParameter("api", "1")
        .appendQueryParameter("destination", step.field("to")).appendQueryParameter("travelmode", mode)
        .apply { if (guidance) appendQueryParameter("dir_action", "navigate") }.build()
    return Intent(Intent.ACTION_VIEW, uri).setPackage("com.google.android.apps.maps")
}

private fun event(step: Step): Intent {
    fun instant(key: String): Long {
        val local = try { LocalDateTime.parse(step.field(key)) }
        catch (_: DateTimeParseException) { throw Trouble(Line(PhoneText.EVENT_TIME)) }
        val offset = ZoneId.systemDefault().rules.getValidOffsets(local).singleOrNull()
            ?: throw Trouble(Line(PhoneText.CLOCK_CHANGE))
        if (local.year !in 1..9999) throw Trouble(Line(PhoneText.EVENT_YEAR))
        return local.toInstant(offset).toEpochMilli()
    }
    val start = instant("start")
    return Intent(Intent.ACTION_INSERT, CalendarContract.Events.CONTENT_URI).apply {
        putExtra(CalendarContract.Events.TITLE, step.field("title"))
        putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, start)
        if ("end" in step.raw) {
            val end = instant("end")
            if (end <= start) throw Trouble(Line(PhoneText.EVENT_ORDER))
            putExtra(CalendarContract.EXTRA_EVENT_END_TIME, end)
        }
        step.string("place")?.let { putExtra(CalendarContract.Events.EVENT_LOCATION, it) }
    }
}

private suspend fun Context.clock(step: Step, closed: Closed): Line {
    val label = clockLabel(step)
    fun request(action: String) = Intent(action).apply {
        putExtra(AlarmClock.EXTRA_SKIP_UI, false)
        if (label.isNotBlank()) putExtra(AlarmClock.EXTRA_MESSAGE, label)
    }
    if (step.act == "timer") {
        if ("cancel" in step.raw) {
            // DISMISS_TIMER without a Clock-owned timer URI dismisses every expired timer.
            open(Intent(AlarmClock.ACTION_SHOW_TIMERS), "the timers in Clock", closed, proven = true)
            throw Unsure(Line(PhoneText.CANCEL_TIMER))
        }
        val seconds = when {
            "seconds" in step.raw && "minutes" !in step.raw -> step.int("seconds")
            "minutes" in step.raw && "seconds" !in step.raw -> step.double("minutes")?.let { (it * 60).roundToInt() }
            else -> null
        }
        if (seconds == null || seconds !in 1..86400) throw Trouble(Line(PhoneText.TIMER_RANGE, integer(24)))
        val others = timersBefore(seconds, closed)
        val since = SystemClock.elapsedRealtime()
        val clock = open(request(AlarmClock.ACTION_SET_TIMER).putExtra(AlarmClock.EXTRA_LENGTH, seconds), "Clock", closed, proven = true)
        if (others != null && timerRuns(clock, closed, seconds, since, others)) return Line(PhoneText.TIMER_RUNNING, Line.Length(seconds))
        throw Unsure(Line(PhoneText.TIMER_UNSURE))
    }
    val time = step.field("time")
    if (!time.matches(Regex("""(?:[01][0-9]|2[0-3]):[0-5][0-9]"""))) throw Trouble(Line(PhoneText.TIME_EXAMPLE, Line.Time(LocalTime.of(7, 30))))
    val target = LocalTime.parse(time)
    val days = step.days.orEmpty()
    val previous = nextAlarm()
    val clock = open(request(AlarmClock.ACTION_SET_ALARM)
        .putExtra(AlarmClock.EXTRA_HOUR, target.hour).putExtra(AlarmClock.EXTRA_MINUTES, target.minute).apply {
            // Calendar counts from Sunday, which is 1.
            if (days.isNotEmpty()) putExtra(AlarmClock.EXTRA_DAYS, ArrayList(days.sorted().map { it.value % 7 + 1 }))
        }, "Clock", closed, proven = true)
    repeat(10) {
        val next = nextAlarm(clock)
        if (next != null && next != previous && next.toLocalTime() == target && (days.isEmpty() || next.dayOfWeek in days))
            // Android tells when it rings next, and not that it repeats.
            return if (days.isEmpty()) Line(PhoneText.NEXT_ALARM, Line.Time(target)) else Line(PhoneText.ALARM_DAYS, Line.Time(target), Line.Days(days))
        delay(100)
    }
    throw Unsure(Line(PhoneText.ALARM_UNSURE))
}
