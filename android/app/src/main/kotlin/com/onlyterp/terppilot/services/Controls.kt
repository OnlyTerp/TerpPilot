package com.onlyterp.terppilot.services

import android.accessibilityservice.AccessibilityService
import android.app.KeyguardManager
import android.app.NotificationManager
import android.content.Context
import android.content.Intent
import android.media.AudioManager
import android.net.Uri
import android.os.BatteryManager
import android.provider.Settings
import android.provider.Settings.System as Display
import android.view.KeyEvent
import com.onlyterp.terppilot.hands.Hands
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import terp.core.Closed
import terp.core.Screen
import terp.core.Step
import terp.core.Line
import terp.core.Trouble
import terp.core.Unsure
import kotlin.math.roundToInt

internal class Controls(private val context: Context, private val closed: Closed) {
    private var reverse: (suspend () -> Unit)? = null
    private val audio get() = context.getSystemService(AudioManager::class.java)
    private val stream = AudioManager.STREAM_MUSIC

    suspend fun phone(step: Step, screen: Screen?, closed: Closed): Line {
        reverse = null
        val act = step.field("act")
        return when (act) {
            "battery" -> {
                val battery = context.getSystemService(BatteryManager::class.java)
                val level = battery.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
                if (level !in 0..100) throw Trouble(Line(PhoneText.READ_BATTERY))
                Line(if (battery.isCharging) PhoneText.CHARGING else PhoneText.BATTERY, percent(level))
            }
            "play", "pause", "next", "previous" -> media(act)
            "volume", "louder", "quieter", "mute", "unmute" -> volume(act, step)
            "vibrate", "ring", "silent" -> ringer(act)
            "brighter", "darker", "brightness" -> brightness(act, step)
            "do not disturb on", "do not disturb off" -> quiet(act.endsWith("on"))
            "flashlight on", "flashlight off" -> {
                val on = act.endsWith("on")
                reverse = context.flashlight(on)
                Line(if (on) PhoneText.FLASH_ON else PhoneText.FLASH_OFF)
            }
            "screenshot" -> context.screenshot(screen, closed)
            "lock" -> {
                val keyguard = context.getSystemService(KeyguardManager::class.java)
                if (Hands.live?.performGlobalAction(AccessibilityService.GLOBAL_ACTION_LOCK_SCREEN) != true)
                    throw Trouble(Line(PhoneText.LOCK_FAILED))
                verify(Line(PhoneText.LOCK_UNSURE)) { keyguard.isKeyguardLocked }
                Line(PhoneText.LOCKED)
            }
            else -> throw Trouble(Line(PhoneText.UNKNOWN_COMMAND))
        }
    }

    suspend fun undo(): Line {
        val restore = reverse ?: throw Trouble(Line(PhoneText.NO_RESTORE))
        reverse = null
        restore()
        return Line(PhoneText.RESTORED)
    }

    private suspend fun verify(why: Line, check: () -> Boolean) {
        repeat(20) {
            if (check()) return
            delay(60)
        }
        throw Unsure(why)
    }

    private suspend fun <T> change(before: T, target: T, unconfirmed: PhoneText, read: () -> T, write: (T) -> Unit) {
        if (before == target) return
        suspend fun apply(from: T, to: T) {
            currentCoroutineContext().ensureActive()
            if (read() != from) throw Trouble(Line(PhoneText.SETTING_CHANGED))
            write(to)
            verify(Line(unconfirmed)) { read() == to }
        }
        apply(before, target)
        reverse = { apply(target, before) }
    }

    private data class Volume(val level: Int, val muted: Boolean, val max: Int)
    private fun sound() = Volume(audio.getStreamVolume(stream), audio.isStreamMute(stream), audio.getStreamMaxVolume(stream))

    fun volumeLevel(): Line {
        val now = sound()
        if (now.muted) return Line(PhoneText.MUTED)
        if (now.max <= 0) throw Trouble(Line(PhoneText.READ_VOLUME))
        return Line(PhoneText.VOLUME, percent((100.0 * now.level / now.max).roundToInt()))
    }

    private suspend fun volume(act: String, step: Step): Line {
        val now = sound()
        if (audio.isVolumeFixed || now.max <= 0) throw Trouble(Line(PhoneText.FIXED_VOLUME))
        if (act == "mute" || act == "unmute") {
            val mute = act == "mute"
            if (mute != now.muted) {
                fun adjust(on: Boolean) = audio.adjustStreamVolume(stream,
                    if (on) AudioManager.ADJUST_MUTE else AudioManager.ADJUST_UNMUTE, 0)
                adjust(mute)
                verify(Line(PhoneText.MUTE_UNSURE)) { audio.isStreamMute(stream) == mute }
                val after = sound()
                reverse = {
                    if (sound() != after) throw Trouble(Line(PhoneText.VOLUME_CHANGED))
                    adjust(now.muted)
                    verify(Line(PhoneText.RESTORE_VOLUME_UNSURE)) { sound() == now }
                }
            }
        } else {
            val level = when (act) {
                "louder" -> now.level + 1
                "quieter" -> now.level - 1
                else -> step.level(now.max)
            }.coerceIn(audio.getStreamMinVolume(stream), now.max)
            if (level != now.level) change(now, Volume(level, level == 0, now.max), PhoneText.VOLUME_UNSURE, ::sound) {
                audio.setStreamVolume(stream, it.level, 0)
            }
        }
        return volumeLevel()
    }

    private suspend fun media(act: String): Line {
        val key = when (act) {
            "play" -> KeyEvent.KEYCODE_MEDIA_PLAY
            "pause" -> KeyEvent.KEYCODE_MEDIA_PAUSE
            "next" -> KeyEvent.KEYCODE_MEDIA_NEXT
            else -> KeyEvent.KEYCODE_MEDIA_PREVIOUS
        }
        if (act == "play" && audio.isMusicActive) return Line(PhoneText.ALREADY_PLAYING)
        if (act == "pause" && !audio.isMusicActive) return Line(PhoneText.NO_MEDIA)
        audio.dispatchMediaKeyEvent(KeyEvent(KeyEvent.ACTION_DOWN, key))
        audio.dispatchMediaKeyEvent(KeyEvent(KeyEvent.ACTION_UP, key))
        if (act == "next" || act == "previous")
            throw Unsure(Line(PhoneText.TRACK_UNSURE))
        val play = act == "play"
        verify(Line(PhoneText.PLAYBACK_UNSURE)) { audio.isMusicActive == play }
        return Line(if (play) PhoneText.PLAYING else PhoneText.STOPPED)
    }

    private suspend fun permission(intent: Intent, instruction: Line): Nothing {
        try { context.open(intent, "Settings", closed) }
        catch (_: Trouble) { throw Unsure(instruction) }
        catch (_: Unsure) { throw Unsure(instruction) }
        // Stop the plan here. Only the user can decide about the switch.
        throw Unsure(instruction)
    }

    private data class Light(val level: Int, val mode: Int)

    private suspend fun brightness(act: String, step: Step): Line {
        if (!Display.canWrite(context)) {
            permission(Intent(Settings.ACTION_MANAGE_WRITE_SETTINGS, Uri.fromParts("package", context.packageName, null)),
                Line(PhoneText.ALLOW_SETTINGS))
        }
        val resolver = context.contentResolver
        fun light() = Light(Display.getInt(resolver, Display.SCREEN_BRIGHTNESS, -1),
            Display.getInt(resolver, Display.SCREEN_BRIGHTNESS_MODE, -1))
        val old = light()
        if (old.level !in 0..255 || old.mode !in 0..1) throw Trouble(Line(PhoneText.READ_BRIGHTNESS))
        val level = when (act) {
            "brighter" -> old.level + 26
            "darker" -> old.level - 26
            else -> step.level(255)
        }.coerceIn(1, 255)
        val target = Light(level, Display.SCREEN_BRIGHTNESS_MODE_MANUAL)
        change(old, target, PhoneText.BRIGHTNESS_UNSURE, ::light) {
            if (!Display.putInt(resolver, Display.SCREEN_BRIGHTNESS, it.level))
                throw Trouble(Line(PhoneText.BRIGHTNESS_FAILED))
            if (old.mode != target.mode && !Display.putInt(resolver, Display.SCREEN_BRIGHTNESS_MODE, it.mode))
                throw Unsure(Line(PhoneText.ADAPTIVE_FAILED))
        }
        return Line(if (old.mode == target.mode) PhoneText.BRIGHTNESS else PhoneText.ADAPTIVE_OFF, percent((100.0 * level / 255).roundToInt()))
    }

    private fun Step.level(max: Int): Int {
        val percent = int("to")
        if (percent == null || percent !in 0..100) throw Trouble(Line(PhoneText.LEVEL_RANGE, 0, 100))
        return (percent * max / 100.0).roundToInt()
    }

    private suspend fun quiet(on: Boolean): Line {
        val notifications = context.getSystemService(NotificationManager::class.java)
        if (!notifications.isNotificationPolicyAccessGranted) {
            permission(Intent(Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS),
                Line(PhoneText.ALLOW_DND))
        }
        val old = notifications.currentInterruptionFilter
        if (old == NotificationManager.INTERRUPTION_FILTER_UNKNOWN) throw Trouble(Line(PhoneText.READ_DND))
        val all = NotificationManager.INTERRUPTION_FILTER_ALL
        // Never relax a more restrictive mode when the request is to turn it on.
        val target = if (!on) all else if (old == all) NotificationManager.INTERRUPTION_FILTER_PRIORITY else old
        change(old, target, PhoneText.DND_UNSURE, { notifications.currentInterruptionFilter }) {
            notifications.setInterruptionFilter(it)
        }
        return Line(if (on) PhoneText.DND_ON else PhoneText.DND_OFF)
    }

    private suspend fun ringer(act: String): Line {
        val notifications = context.getSystemService(NotificationManager::class.java)
        return changeRinger(
            act = act,
            policyGranted = { notifications.isNotificationPolicyAccessGranted },
            requestPolicy = {
                permission(Intent(Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS),
                    Line(PhoneText.ALLOW_DND))
            },
            readMode = { audio.ringerMode },
            writeMode = { mode ->
                if ((mode == AudioManager.RINGER_MODE_SILENT || audio.ringerMode == AudioManager.RINGER_MODE_SILENT) &&
                    !notifications.isNotificationPolicyAccessGranted) {
                    throw Trouble(Line(PhoneText.ALLOW_DND))
                }
                audio.ringerMode = mode
            },
            apply = { before, target, unconfirmed, read, write -> change(before, target, unconfirmed, read, write) }
        )
    }
}

internal suspend fun changeRinger(
    act: String,
    policyGranted: () -> Boolean,
    requestPolicy: suspend () -> Nothing,
    readMode: () -> Int,
    writeMode: (Int) -> Unit,
    apply: suspend (before: Int, target: Int, unconfirmed: PhoneText, read: () -> Int, write: (Int) -> Unit) -> Unit,
): Line {
    val target = when (act) {
        "vibrate" -> AudioManager.RINGER_MODE_VIBRATE
        "silent" -> AudioManager.RINGER_MODE_SILENT
        "ring" -> AudioManager.RINGER_MODE_NORMAL
        else -> throw Trouble(Line(PhoneText.UNKNOWN_COMMAND))
    }
    val old = readMode()
    if (old !in setOf(AudioManager.RINGER_MODE_SILENT, AudioManager.RINGER_MODE_VIBRATE, AudioManager.RINGER_MODE_NORMAL))
        throw Trouble(Line(PhoneText.READ_RINGER))
    // Android M+ throws SecurityException when entering or leaving silent mode without DND access.
    if ((target == AudioManager.RINGER_MODE_SILENT || old == AudioManager.RINGER_MODE_SILENT) && !policyGranted()) {
        requestPolicy()
    }
    apply(old, target, PhoneText.RINGER_UNSURE, readMode, writeMode)
    return when (target) {
        AudioManager.RINGER_MODE_VIBRATE -> Line(PhoneText.VIBRATE)
        AudioManager.RINGER_MODE_SILENT -> Line(PhoneText.SILENT)
        else -> Line(PhoneText.RING)
    }
}
