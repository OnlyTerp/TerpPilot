package com.onlyterp.terppilot.services

import android.app.AlarmManager
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothManager
import android.content.Context
import android.net.Uri
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.hands.Device
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import terp.core.*
import java.time.Instant
import java.time.ZoneId
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import java.util.Locale

/** One instance follows the pilot, including its most recent reversible change. */
class PhoneServices(
    private val context: Context,
    private val notes: Notes,
    private val routines: Routines,
    private val closed: Closed,
) : Services, TurnByTurn {
    private val controls = Controls(context, closed)
    private val requests = Mutex()
    private val date = DateTimeFormatter.ofPattern("EEEE d MMMM yyyy, HH:mm z", Locale.ENGLISH)

    override fun savedNotes() = if (Hands.live?.locked == false) notes.all else emptyList()

    override fun facts(): String = buildString {
        if (Hands.live?.locked != false) return@buildString
        append("Now: ").append(date.format(ZonedDateTime.now())).append(".")
        runCatching { controls.volumeLevel() }.getOrNull()?.let { append(" ").append(it) }
        // Clock exposes the next alarm, never its full schedule or a reliable timer list.
        context.nextAlarm()?.let { append("\nNext alarm: ").append(date.format(it)).append(".") }
        val saved = notes.all.takeLast(20)
        if (saved.isNotEmpty()) append("\nNotes: ").append(saved.joinToString { it.cut(400).json })
        val names = routines.all.takeLast(30)
        if (names.isNotEmpty()) append("\nRoutines: ").append(names.joinToString { it.name.cut(100).json })
    }

    override suspend fun serve(step: Step, screen: Screen?) = reply(step, screen).english

    override suspend fun reply(step: Step, screen: Screen?) = respond(step, screen, false)

    override suspend fun startNavigation(step: Step, screen: Screen?) = respond(step, screen, true)

    private suspend fun respond(step: Step, screen: Screen?, guidance: Boolean): Services.Reply = requests.withLock {
        currentCoroutineContext().ensureActive()
        if (Hands.live?.locked != false) throw Trouble(Line(PhoneText.UNLOCK_ACCESS))
        try {
            val answer = when (step.act) {
                "app", "go" -> context.openApp(step, closed, screen?.pack)
                "state" -> state(Move.State.valueOf(step.field("kind")))
                "phone" -> controls.phone(step, screen, closed)
                "undo" -> controls.undo()
                "remember", "forget" -> note(step)
                "routine" -> {
                    val routine = Routines.Routine(step.field("name").flat, step.strings("goals").map { it.flat })
                    routines.save(routine)
                    if (routine !in routines.all) throw Unsure(Line(PhoneText.ROUTINE_UNSURE))
                    Line(PhoneText.ROUTINE_SAVED)
                }
                "private" -> privacy(step, screen)
                else -> context.openForm(step, closed, guidance)
            }
            Services.Reply(answer)
        } catch (e: CancellationException) {
            throw e
        } catch (_: SecurityException) {
            throw Unsure(Line(PhoneText.DENIED))
        } catch (_: RuntimeException) {
            throw Unsure(Line(PhoneText.ACTION_UNKNOWN))
        }
    }

    private fun state(kind: Move.State): Line = when (kind) {
        Move.State.NEXT_ALARM -> context.nextAlarm()?.let {
            val day = PhoneValue(date.format(it)) { local ->
                DateTimeFormatter.ofLocalizedDateTime(java.time.format.FormatStyle.MEDIUM, java.time.format.FormatStyle.SHORT)
                    .withLocale(local.resources.configuration.locales[0]).format(it)
            }
            Line(PhoneText.ALARM_WHEN, day)
        } ?: Line(PhoneText.ALARM_CHECK)
        Move.State.BLUETOOTH -> {
            val status = try { context.getSystemService(BluetoothManager::class.java)?.adapter?.state }
                catch (_: SecurityException) { null }
            Line(when (status) {
                BluetoothAdapter.STATE_ON -> PhoneText.BLUETOOTH_ON
                BluetoothAdapter.STATE_OFF -> PhoneText.BLUETOOTH_OFF
                else -> PhoneText.BLUETOOTH_CHECK
            })
        }
        Move.State.TIMER_LEFT -> Line(PhoneText.TIMER_CHECK)
    }

    private fun note(step: Step): Line {
        val note = step.field("note").flat
        val remember = step.act == "remember"
        if (remember) notes.add(note)
        else if (!notes.remove(note)) throw Trouble(Line(PhoneText.NOTE_MISSING))
        if (notes.all.any { it.equals(note, true) } != remember) throw Unsure(Line(PhoneText.NOTES_UNSURE))
        return Line(if (remember) PhoneText.REMEMBERED else PhoneText.FORGOTTEN)
    }

    private fun privacy(step: Step, screen: Screen?): Line {
        if (closed.damaged) throw Trouble(Line(Line.Key.PRIVATE_LIST_BROKEN))
        if (step.bool("list")) {
            val names = closed.all.map { it.name }.distinct().map { it.takeUnless(::containsSecret) }
            return if (names.isEmpty()) Line(PhoneText.PRIVATE_EMPTY) else Line(PhoneText.PRIVATE_LIST, privateNames(names))
        }
        val name = step.field("name").flat
        if (step.bool("off")) {
            // The user approved this exact name. Never widen it to a similar app or a parent domain.
            if (closed.all.none { it.name.equals(name, true) } || !closed.remove(name))
                throw Trouble(Line(PhoneText.PRIVATE_MISSING))
            if (closed.damaged || closed.all.any { it.name.equals(name, true) })
                throw Unsure(Line(PhoneText.PRIVATE_UNSURE))
            return Line(PhoneText.PRIVATE_REMOVED)
        }
        val item = when (name.lowercase()) {
            "this", "this app", "this site" -> {
                val front = screen ?: throw Trouble(Line(PhoneText.NAME_APP_SITE))
                if (name.equals("this app", true) || !front.isBrowser && name.equals("this", true))
                    Closed.Shut(front.app, front.pack)
                else {
                    val site = front.url.takeIf { front.isBrowser && it.isNotBlank() }
                        ?: throw Trouble(Line(PhoneText.NAME_SITE))
                    Closed.Shut(siteHost(site))
                }
            }
            else -> {
                if (name.contains("://") || name.startsWith("//") ||
                    '.' in name && ' ' !in name && name.any { it in "/@?#" }) Closed.Shut(siteHost(name))
                else {
                    val app = Device(closed) { false }.apps().singleOrNull { it.name.equals(name, true) || it.pack == name }
                    Closed.Shut(name, app?.pack)
                }
            }
        }
        closed.add(item)
        if (closed.damaged || closed.all.none { it.name.equals(item.name, true) && it.pack == item.pack })
            throw Unsure(Line(PhoneText.PRIVATE_UNSURE))
        return Line(PhoneText.PRIVATE_ADDED)
    }

    private fun siteHost(site: String): String {
        val address = if (site.contains("://")) site else "https://" + site.removePrefix("//")
        return Uri.parse(address).host?.lowercase()?.removePrefix("www.")?.trimEnd('.')
            ?.takeIf { it.isNotBlank() && it.none { c -> c.isWhitespace() || c in "/@?#" } }
            ?: throw Trouble(Line(PhoneText.NAME_SITE))
    }
}

internal fun Step.field(key: String) = string(key)?.takeUnless { it.isBlank() }
    ?: throw Trouble(Line(PhoneText.FIELD_REQUIRED, key))

internal fun Context.nextAlarm(clock: String? = null): ZonedDateTime? = runCatching {
    val alarm = getSystemService(AlarmManager::class.java).nextAlarmClock ?: return@runCatching null
    if (clock != null && alarm.showIntent?.creatorPackage != clock) return@runCatching null
    Instant.ofEpochMilli(alarm.triggerTime).atZone(ZoneId.systemDefault())
}.getOrNull()
