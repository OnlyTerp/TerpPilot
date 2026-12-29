package com.onlyterp.terppilot.voice

import android.Manifest
import android.app.Activity
import android.app.KeyguardManager
import android.app.Notification
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.os.Build
import android.os.PowerManager
import android.view.WindowManager
import android.view.accessibility.AccessibilityManager
import com.onlyterp.terppilot.Notices
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.spoken
import com.onlyterp.terppilot.services.PhoneText
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import terp.core.View
import terp.core.Line
import terp.core.Down
import java.lang.ref.WeakReference

private val denied = Line(PhoneText.LISTEN_DENIED)
private val permission = Line(PhoneText.MIC_PERMISSION)

private val Context.locked: Boolean
    get() = getSystemService(KeyguardManager::class.java).isKeyguardLocked ||
        !getSystemService(PowerManager::class.java).isInteractive

/** One press owns the service. A late start or a restored activity can never start recognition. */
class Listening : Service() {
    override fun onBind(intent: Intent?) = null

    private fun microphoneNotice(active: Boolean) {
        val view = Terp.here.session.view.value
        val words = spoken()
        Notices.channels(words)
        val notice = Notification.Builder(words, Notices.MICROPHONE)
            .setSmallIcon(R.drawable.terp_notice)
            .setColor(getColor(R.color.deep))
            .setContentTitle(words.getString(if (view.wake == View.Wake.ARMED) R.string.wake_wait else R.string.notice_listening))
            .setContentText(words.getString(if (view.wake == View.Wake.ARMED) R.string.wake_limit else R.string.notice_finish))
            .setOngoing(true)
            .setShowWhen(false)
        if (active && (view.following || view.wake != View.Wake.OFF)) {
            notice.addAction(Notification.Action.Builder(
                android.graphics.drawable.Icon.createWithResource(words, R.drawable.terp_notice),
                words.getString(R.string.notice_stop), Notices.stopping(words, view.run)).build())
        }
        if (Build.VERSION.SDK_INT >= 31) notice.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE)
        startForeground(2309, notice.build(), ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val current = pending?.takeIf { it.id == intent?.getIntExtra("press", 0) }
        // Android ends the whole app if a service it was asked to start stops before this, also when nobody wants it any more.
        try {
            microphoneNotice(current != null)
        } catch (_: RuntimeException) {
            stopSelf(startId)
            current?.ready?.complete(null)
            return START_NOT_STICKY
        }
        if (current != null) {
            current.service = this
            current.ready.complete(this)
        } else if (pending?.service == null) {
            stopForeground(STOP_FOREGROUND_REMOVE)
            stopSelf(startId)
        }
        return START_NOT_STICKY
    }

    companion object {
        private var serial = 0
        private var pending: Press<Activity, Listening>? = null

        private fun Press<Activity, Listening>.start(context: Context) {
            try {
                context.startForegroundService(Intent(context, Listening::class.java).putExtra("press", id))
            } catch (_: RuntimeException) {
                ready.complete(null)
            }
        }

        internal fun visible(activity: Activity) {
            val press = pending
            if (press == null || press.id != activity.intent.getIntExtra("press", 0) || activity.locked ||
                !press.shown(activity) { press.start(it) }) activity.finish()
        }

        private suspend fun start(context: Context, visible: Boolean): Listening? {
            val press = Press<Activity, Listening>(++serial)
            pending = press
            if (visible) {
                try {
                    context.startActivity(Intent(context, ListenHere::class.java)
                        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK).putExtra("press", press.id))
                } catch (_: RuntimeException) {
                    return null
                }
            } else press.start(context)
            return withTimeoutOrNull(4000) { press.ready.await() }
        }

        private fun AudioManager.signal() {
            try {
                if (!calling(mode) && Terp.here.look.all.sounds) playSoundEffect(AudioManager.FX_KEY_CLICK)
            } catch (_: RuntimeException) { /* A missing system sound must not interrupt hearing. */ }
        }

        internal suspend fun <T> during(context: Context, wake: (suspend () -> Unit)? = null, record: suspend () -> T): T =
            withContext(Dispatchers.Main.immediate) {
                if (context.checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED)
                    throw Down(permission)
                if (pending != null) throw Down(Line(PhoneText.MIC_BUSY))
                if (context.locked) throw Down(Line(Line.Key.UNLOCK_FIRST))
                val connected = Hands.live != null
                val audio = context.getSystemService(AudioManager::class.java)
                val following = Terp.here.session.view.value.following
                val music = audio.isMusicActive && !following
                val before = audio.mode
                val guarded = following || wake != null
                if (guarded && calling(before)) throw Down(Line(PhoneText.CALL_INTERRUPTED))
                val focus = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_EXCLUSIVE)
                    .setAudioAttributes(assistant).build()
                // Older Android can allow the service to start but silence background capture.
                var active: Listening? = null
                val result = try {
                    if (guarded || Build.VERSION.SDK_INT >= 34) active = start(context, false)
                    // The activity belongs to an explicit tap. Never launch one just to keep listening.
                    if (active == null && guarded) throw Down(denied)
                    if (active == null) active = start(context, true) ?: throw Down(denied)
                    pending?.window?.get()?.finish()
                    if (context.locked) throw Down(Line(Line.Key.UNLOCK_FIRST))
                    val watch = launch {
                        while (isActive) {
                            delay(200)
                            if (context.locked) throw Down(Line(Line.Key.UNLOCK_FIRST))
                            if (connected && Hands.live == null) throw Down(Line(PhoneText.SWITCHED_OFF))
                            if (rang(before, audio.mode)) throw Down(Line(PhoneText.CALL_INTERRUPTED))
                            if (guarded && !withContext(Dispatchers.IO) { Terp.here.session.canContinue() })
                                throw Down(Line(PhoneText.SWITCHED_OFF))
                        }
                    }
                    if (wake != null) {
                        suspend fun permitted() = !context.locked && !calling(audio.mode) &&
                            withContext(Dispatchers.IO) { Terp.here.session.canContinue() }
                        try {
                            if (!permitted()) throw Down(denied)
                            wake()
                            if (!permitted()) throw Down(denied)
                            active.microphoneNotice(true)
                        } catch (error: Throwable) {
                            watch.cancel()
                            throw error
                        }
                    }
                    try {
                        // Quiet for the recogniser. A call that is already there would be put on hold, so not then.
                        // An on-device follow-up can overlap the reply without muting it or beeping over it.
                        if (!following && !calling(before)) audio.requestAudioFocus(focus)
                        if (!following) audio.signal()
                        record().also { if (context.locked) throw Down(Line(Line.Key.UNLOCK_FIRST)) }
                    } finally {
                        watch.cancel()
                        if (!following) {
                            audio.signal()
                            audio.abandonAudioFocusRequest(focus)
                        }
                    }
                } finally {
                    active = pending?.service
                    pending?.window?.get()?.finish()
                    pending = null
                    active?.stopForeground(STOP_FOREGROUND_REMOVE)
                    active?.stopSelf()
                }
                // "Pause the music" has to find it playing again.
                if (music) withTimeoutOrNull(1000) { while (!audio.isMusicActive) delay(50) }
                result
            }
    }
}

/**
 * TalkBack still speaks when the finger has left the button, and it reads out that the phone listens. The microphone must not hear that.
 * Without a screen reader nobody waits. False: [finish] came first. If it goes on for too long the microphone stays shut, and the person tries again or types.
 */
internal suspend fun readerQuiet(context: Context, finish: Deferred<Unit>): Boolean {
    if (!context.getSystemService(AccessibilityManager::class.java).isTouchExplorationEnabled) return true
    val audio = context.getSystemService(AudioManager::class.java)
    val before = audio.mode
    var quiet = 0
    // Half a second until it has begun, then until it was quiet four times in a row. Whoever still speaks after 8.5 seconds would be heard instead of the person.
    for (i in 1..Int.MAX_VALUE) {
        delay(100)
        if (finish.isCompleted) return false
        if (rang(before, audio.mode)) throw Down(Line(PhoneText.CALL_INTERRUPTED))
        if (i > 5) quiet = if (audio.activePlaybackConfigurations.any { it.audioAttributes.usage == AudioAttributes.USAGE_ASSISTANCE_ACCESSIBILITY }) 0 else quiet + 1
        if (quiet == 4) break
        if (i >= 85 && quiet == 0) throw Down(Line(PhoneText.READER_SPEAKS))
    }
    return true
}

/**
 * A phone call that comes in while somebody talks: half a request must not run, and the call is not ours to hear.
 * A call in another app is left out, because a recogniser may use that mode itself for a headset.
 */
internal fun rang(before: Int, now: Int) = now != before && !calling(before) &&
    now in setOf(AudioManager.MODE_RINGTONE, AudioManager.MODE_IN_CALL, AudioManager.MODE_CALL_SCREENING)

/** One press of the bubble, with the window [W] that Android may want and the service [S]. */
internal class Press<W : Any, S : Any>(val id: Int) {
    val ready = CompletableDeferred<S?>()
    var window: WeakReference<W>? = null
        private set
    var service: S? = null

    /** The window is made anew when the screen turns. It starts the service once, and the newest one is closed later. False: not needed any more. */
    fun shown(window: W, start: (W) -> Unit): Boolean {
        if (ready.isCompleted) return false
        val first = this.window == null
        this.window = WeakReference(window)
        if (first) start(window)
        return true
    }
}

/** Supply a visible window for a user press when Android requires one to start the service. */
class ListenHere : Activity() {
    override fun onResume() {
        super.onResume()
        window.addFlags(WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE)
        Listening.visible(this)
    }
}
