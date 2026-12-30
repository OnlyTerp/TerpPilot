package io.github.gibilator.terppilot

import android.app.AlarmManager
import android.app.KeyguardManager
import android.app.SearchManager
import android.content.ActivityNotFoundException
import android.content.Intent
import android.media.AudioManager
import android.net.Uri
import android.os.BatteryManager
import android.provider.AlarmClock
import android.provider.MediaStore
import android.provider.Settings
import android.util.AtomicFile
import android.view.KeyEvent
import java.io.File
import java.io.IOException
import java.text.DateFormat
import java.time.LocalTime
import java.util.Date
import kotlin.math.roundToInt
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.withContext
import terp.core.*

/** The only window we can vouch for is our own. Never describe another app as read or verified. */
internal class IntentPhone(private val host: MainActivity, private val main: CoroutineDispatcher) : Phone, Screen, Services {
    override val singleAction = true
    private val guard = host.getSystemService(KeyguardManager::class.java)
    private val audio = host.getSystemService(AudioManager::class.java)
    private val notes = Notes(NoteStore(host.noBackupFilesDir))
    override val locked get() = guard.isKeyguardLocked
    override val pack = host.packageName
    override val app = host.getString(R.string.app_name)
    override val title = app
    override val width get() = host.resources.displayMetrics.widthPixels
    override val height get() = host.resources.displayMetrics.heightPixels
    override val key = host.taskId
    override val rows = emptyList<Row>()
    override fun current(): Screen = apply { read() }
    override fun read() {
        if (locked || !host.inFront) throw Trouble("TerpPilot is no longer in front. Ask again.")
    }

    private fun unsupported(): Nothing = throw Trouble("Not yet. This preview cannot read or control other apps.")
    override fun press(row: Row) = unsupported()
    override fun hold(row: Row) = unsupported()
    override fun set(row: Row, value: String, add: Boolean) = unsupported()
    override fun type(text: String) = unsupported()
    override fun scroll(way: Way, row: Row?) = unsupported()
    override fun key(key: PhoneKey) = unsupported()
    override fun tap(x: Int, y: Int, long: Boolean) = unsupported()
    override fun swipe(fromX: Int, fromY: Int, toX: Int, toY: Int, ms: Long) = unsupported()

    override fun apps(): List<AppInfo> {
        val launcher = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
        val manager = host.packageManager
        return manager.queryIntentActivities(launcher, 0).filter { it.activityInfo.exported && it.activityInfo.packageName != pack }
            .map { AppInfo(it.loadLabel(manager).toString(), it.activityInfo.packageName) }.distinctBy { it.pack }
    }

    private suspend fun launch(intent: Intent, target: String) = withContext(main) {
        read()
        try {
            host.startActivity(intent)
            host.handedOff = true
        } catch (_: ActivityNotFoundException) {
            throw Trouble("No app can open $target here.")
        } catch (_: SecurityException) {
            throw Trouble("Android did not allow me to open $target.")
        }
    }

    override suspend fun open(app: String): Screen {
        val installed = apps()
        Words.vaultLine(app, installed)?.let { throw Trouble(it) }
        val target = Words.app(app, installed) ?: throw Trouble("I could not identify that app.")
        val intent = host.packageManager.getLaunchIntentForPackage(target.pack) ?: throw Trouble("That app is not available.")
        launch(intent, target.name)
        throw Unsure("I asked Android to open ${target.name}.")
    }

    override suspend fun go(url: String): Screen {
        launch(Intent(Intent.ACTION_VIEW, Uri.parse(url)), "that web page")
        throw Unsure("I passed the link to Android.")
    }

    private fun maps(url: Uri): Intent {
        val intent = Intent(Intent.ACTION_VIEW, url)
        val maps = "com.google.android.apps.maps"
        if (host.packageManager.getLaunchIntentForPackage(maps) != null) intent.setPackage(maps)
        return intent
    }

    private fun Step.required(field: String) = string(field)?.takeIf(String::isNotBlank) ?: throw Trouble("Missing $field.")

    private fun clock(step: Step): Intent {
        val intent = if (step.act == "alarm") {
            val time = LocalTime.parse(step.required("time"))
            Intent(AlarmClock.ACTION_SET_ALARM).apply {
                putExtra(AlarmClock.EXTRA_HOUR, time.hour)
                putExtra(AlarmClock.EXTRA_MINUTES, time.minute)
                val days = step.days ?: throw Trouble("I could not read those days.")
                if (days.isNotEmpty()) putIntegerArrayListExtra(AlarmClock.EXTRA_DAYS, ArrayList(days.map { it.value % 7 + 1 }))
            }
        } else {
            val seconds = step.int("seconds") ?: throw Trouble("Not yet. Manage existing timers in Clock.")
            Intent(AlarmClock.ACTION_SET_TIMER).putExtra(AlarmClock.EXTRA_LENGTH, seconds)
        }
        step.string("for")?.takeIf { it.isNotBlank() }?.let { intent.putExtra(AlarmClock.EXTRA_MESSAGE, it) }
        return intent.putExtra(AlarmClock.EXTRA_SKIP_UI, false)
    }

    private suspend fun application(step: Step): String {
        when (step.string("kind")) {
            "notes" -> {
                read()
                if (notes.damaged) throw Trouble(Line(Line.Key.NOTES_UNREADABLE))
                return notes.all.joinToString("\n").ifBlank { "No saved notes. Try “Remember that I parked on level 4”." }
            }
            "alarms", "timers" -> {
                val alarm = step.string("kind") == "alarms"
                launch(Intent(if (alarm) AlarmClock.ACTION_SHOW_ALARMS else AlarmClock.ACTION_SHOW_TIMERS), "Clock")
                return "I asked Android to show Clock."
            }
            "play" -> {
                val player = when (step.string("player")) {
                    "spotify" -> "com.spotify.music"
                    "apple music" -> "com.apple.android.music"
                    "youtube music" -> "com.google.android.apps.youtube.music"
                    "", "the music app" -> null
                    else -> throw Trouble("I don’t know that music app.")
                }
                val query = step.required("query")
                val intent = Intent(MediaStore.INTENT_ACTION_MEDIA_PLAY_FROM_SEARCH).setPackage(player)
                    .putExtra(SearchManager.QUERY, query).putExtra(MediaStore.EXTRA_MEDIA_FOCUS, "vnd.android.cursor.item/*")
                launch(intent, player?.let { step.required("player") } ?: "a music search")
                throw Unsure("I asked for “$query”. I cannot check playback.")
            }
            "email" -> {
                val address = Uri.encode(step.required("to"), "@")
                val subject = Uri.encode(step.required("subject"))
                val body = Uri.encode(step.required("text"))
                launch(Intent(Intent.ACTION_SENDTO, Uri.parse("mailto:$address?subject=$subject&body=$body")), "an email draft")
                return "I handed the draft to your email app. Check it there before sending."
            }
            "share" -> {
                val send = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, step.required("text"))
                launch(Intent.createChooser(send, null), "the share sheet")
                return "Choose where to share in Android."
            }
            else -> unsupported()
        }
    }

    private var previousVolume: Pair<Int, Int>? = null
    private fun sound(step: Step): String {
        val stream = AudioManager.STREAM_MUSIC
        val before = audio.getStreamVolume(stream)
        val max = audio.getStreamMaxVolume(stream)
        val action = step.string("act")
        val media = when (action) {
            "play" -> KeyEvent.KEYCODE_MEDIA_PLAY
            "pause" -> KeyEvent.KEYCODE_MEDIA_PAUSE
            "next" -> KeyEvent.KEYCODE_MEDIA_NEXT
            "previous" -> KeyEvent.KEYCODE_MEDIA_PREVIOUS
            else -> null
        }
        if (media != null) {
            audio.dispatchMediaKeyEvent(KeyEvent(KeyEvent.ACTION_DOWN, media))
            audio.dispatchMediaKeyEvent(KeyEvent(KeyEvent.ACTION_UP, media))
            throw Unsure("I sent the media key. I cannot check playback.")
        }
        if (audio.isVolumeFixed || max == 0) throw Trouble("Media volume is fixed here.")
        val level = if (step.act == "undo") {
            previousVolume?.takeIf { it.second == before }?.first ?: throw Trouble("Volume has changed since then.")
        } else when (action) {
            "volume" -> (max * step.int("to")!! / 100.0).roundToInt()
            "louder" -> before + 1
            "quieter" -> before - 1
            "mute" -> 0
            "unmute" -> if (before > 0) before else previousVolume?.takeIf { it.second == 0 && it.first > 0 }?.first ?: 1
            else -> unsupported()
        }.coerceIn(0, max)
        try {
            audio.setStreamVolume(stream, level, 0)
        } catch (_: SecurityException) {
            throw Trouble("Android would not change the media volume.")
        }
        val actual = audio.getStreamVolume(stream)
        if (actual != level) throw Unsure("Media volume is $actual of $max.")
        if (before != actual) previousVolume = before to actual
        return "Media volume: $actual of $max."
    }

    override suspend fun serve(step: Step, screen: Screen?): String {
        read()
        when (step.act) {
            "app" -> return application(step)
            "timer", "alarm" -> {
                launch(clock(step), "Clock")
                return "I asked Clock to set the ${step.act}. Check the time there."
            }
            "navigate" -> {
                val mode = when (step.string("how")) {
                    "walk" -> "walking"
                    "bike" -> "bicycling"
                    "transit" -> "transit"
                    "drive" -> "driving"
                    else -> unsupported()
                }
                val route = Uri.parse("https://www.google.com/maps/dir/?api=1").buildUpon()
                    .appendQueryParameter("destination", step.required("to")).appendQueryParameter("travelmode", mode).build()
                launch(maps(route), "directions")
                return "I asked for $mode directions."
            }
            "go" -> {
                val url = step.required("url")
                val target = ReflexApps.searchApp(url) ?: throw Trouble("I could not identify the search app.")
                val uri = Uri.parse(url)
                launch(if (target == "Maps") maps(uri) else Intent(Intent.ACTION_VIEW, uri), target)
                return "I passed the $target search to Android."
            }
            "dial" -> {
                launch(Intent(Intent.ACTION_DIAL, Uri.fromParts("tel", step.required("number"), null)), "the dialler")
                return "Check the number in Phone. I did not call."
            }
            "message" -> {
                val draft = Intent(Intent.ACTION_SENDTO, Uri.fromParts("smsto", step.required("to"), null))
                    .putExtra("sms_body", step.required("text"))
                launch(draft, "a message draft")
                return "I passed the draft to Messages. Check it there before sending."
            }
            "phone", "undo" -> {
                if (step.string("act") == "battery") {
                    val charge = host.getSystemService(BatteryManager::class.java).getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
                    if (charge !in 0..100) throw Trouble("Battery level is unavailable.")
                    return "Battery: $charge%."
                }
                return withContext(main) { read(); sound(step) }
            }
            "state" -> if (step.string("kind") == Move.State.NEXT_ALARM.name) {
                val alarm = host.getSystemService(AlarmManager::class.java).nextAlarmClock ?: return "No upcoming alarm."
                return "Next alarm: ${DateFormat.getDateTimeInstance().format(Date(alarm.triggerTime))}"
            } else unsupported()
            "remember" -> {
                val note = step.required("note")
                notes.add(note)
                if (notes.all.none { it.equals(note, true) }) throw Unsure("I could not verify the note.")
                return "Saved on this phone: $note"
            }
            "forget" -> {
                if (!notes.remove(step.required("note"))) throw Trouble("I don’t have that exact note.")
                return "Removed that note."
            }
            "settings" -> {
                val action = when (step.string("page")) {
                    "" -> Settings.ACTION_SETTINGS
                    "bluetooth" -> Settings.ACTION_BLUETOOTH_SETTINGS
                    "wifi" -> Settings.ACTION_WIFI_SETTINGS
                    "sound" -> Settings.ACTION_SOUND_SETTINGS
                    "display" -> Settings.ACTION_DISPLAY_SETTINGS
                    "apps" -> Settings.ACTION_APPLICATION_SETTINGS
                    else -> unsupported()
                }
                launch(Intent(action), "Settings")
                return "I asked Android to open Settings."
            }
            else -> unsupported()
        }
    }
}

/** Only explicit notes go to disk. Session settings and history never use this store. */
private class NoteStore(private val folder: File) : Store {
    private fun file(name: String) = AtomicFile(File(folder, name))
    override fun read(name: String): String? {
        val file = file(name)
        if (!file.baseFile.exists()) return null
        return try { file.readFully().decodeToString() } catch (_: IOException) { throw Trouble(Line(Line.Key.NOTES_UNREADABLE)) }
    }
    override fun write(name: String, text: String) {
        val file = file(name)
        try {
            val output = file.startWrite()
            try {
                output.write(text.encodeToByteArray())
                file.finishWrite(output)
            } catch (e: IOException) {
                file.failWrite(output)
                throw e
            }
        } catch (_: IOException) { throw Trouble("Not enough room to save the note.") }
        if (read(name) != text) throw Trouble("I could not verify the saved notes.")
    }
    override fun delete(name: String) = file(name).delete()
}
