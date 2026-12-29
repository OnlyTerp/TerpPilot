package com.onlyterp.terppilot

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.graphics.drawable.Icon
import android.os.SystemClock
import androidx.annotation.StringRes
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.ui.MainActivity
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch
import terp.core.View

/**
 * The notification while something runs, with a Stop that is in reach from everywhere, also on the lock screen.
 * It can be read over somebody's shoulder and is kept by some phones. So it says one of a few fixed sentences,
 * never what was asked, who it is about, which app is open or what came out. It cannot answer a question.
 */
internal class Notices(private val app: Context) {
    /** Always in the language chosen now. */
    private val context get() = app.spoken()
    /** All that a notification depends on. */
    data class Now(val run: Int, val asks: Boolean, @param:StringRes val step: Int)

    private val manager = context.getSystemService(NotificationManager::class.java)

    fun follow(scope: CoroutineScope, view: StateFlow<View>) = scope.launch {
        var run: Int? = null
        var due = 0L
        view.map(::now).distinctUntilChanged().collectLatest { now ->
            if (now == null) manager.cancel(ID).also { run = null }
            else {
                // A new subtitle does not postpone Stop. A question shows at once.
                if (run != now.run) {
                    run = now.run
                    due = SystemClock.elapsedRealtime() + 1200
                }
                if (now.asks) due = 0L else delay(due - SystemClock.elapsedRealtime())
                try { manager.notify(ID, build(now)) } catch (_: RuntimeException) { }
            }
        }
    }

    fun build(now: Now): Notification {
        channels(context)
        val open = PendingIntent.getActivity(context, 0, Intent(context, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        // A question stands over the app it is about. Opening TerpPilot would only push that app away.
        val show = if (now.asks) PendingIntent.getBroadcast(context, 0, Intent(context, Show::class.java), PendingIntent.FLAG_IMMUTABLE) else open
        fun frame() = Notification.Builder(context, if (now.asks) QUESTIONS else WORK).setSmallIcon(R.drawable.terp_notice).setColor(context.getColor(R.color.deep))
            .setContentIntent(open).setOngoing(true).setShowWhen(false).setOnlyAlertOnce(true).setLocalOnly(true).setCategory(Notification.CATEGORY_PROGRESS)
        fun Notification.Builder.stop() = apply { if (!now.asks) addAction(button(S.notice_stop, stopping(context, now.run))) }
        // What a locked phone shows.
        val locked = frame().setContentTitle(context.getString(S.app_name)).setContentText(context.getString(S.notice_unlock)).stop().build()
        return frame().setContentTitle(context.getString(if (now.asks) S.notice_asks else S.notice_working))
            .setContentText(if (now.step == 0) null else context.getString(now.step))
            .setVisibility(Notification.VISIBILITY_PRIVATE).setPublicVersion(locked)
            .setContentIntent(show).apply { if (now.asks) addAction(button(S.notice_open, show)) }.stop().build()
    }

    private fun button(@StringRes text: Int, press: PendingIntent) =
        Notification.Action.Builder(Icon.createWithResource(context, R.drawable.terp_notice), context.getString(text), press).build()

    /** Stops the request it was made for. If that one is over, nothing happens. */
    class Stop : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) = Terp.here.session.stop(intent.getIntExtra(RUN, 0))
    }

    /** Puts the notifications away and the question to the front. It answers nothing. */
    class Show : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) { Hands.live?.leadToQuestion() }
    }

    companion object {
        const val QUESTIONS = "questions"
        const val WORK = "working"
        const val MICROPHONE = "listening"
        /** With the names that people see for them in Android's settings. */
        val CHANNELS = listOf(MICROPHONE to S.notice_channel_microphone, WORK to S.notice_channel, QUESTIONS to S.bubble_channel_questions)
        private const val ID = 2310
        private const val RUN = "run"

        fun now(view: View): Now? = when (view.mode) {
            View.Mode.WORKING -> Now(view.run, false, step(view.steps.lastOrNull()?.act))
            View.Mode.ASKING -> Now(view.run, true, 0)
            else -> null
        }

        /** In general words, and nothing for what is not one of them. */
        @StringRes fun step(act: String?) = when (act) {
            "look", "see", "mark", "wait" -> S.notice_reading
            "open", "go", "message", "dial", "event", "navigate", "settings" -> S.notice_opening
            "type", "set", "key" -> S.notice_typing
            "click", "hold", "point", "swipe", "scroll" -> S.notice_using
            else -> 0
        }

        fun stopping(context: Context, run: Int): PendingIntent = PendingIntent.getBroadcast(context, run,
            Intent(context, Stop::class.java).putExtra(RUN, run), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)

        fun channels(context: Context) = context.getSystemService(NotificationManager::class.java).createNotificationChannels(listOf(
            NotificationChannel(QUESTIONS, context.getString(S.bubble_channel_questions), NotificationManager.IMPORTANCE_DEFAULT).apply { setSound(null, null); setShowBadge(false) },
            NotificationChannel(WORK, context.getString(S.notice_channel), NotificationManager.IMPORTANCE_LOW).apply { setShowBadge(false) },
            NotificationChannel(MICROPHONE, context.getString(S.notice_channel_microphone), NotificationManager.IMPORTANCE_LOW).apply { setShowBadge(false) }))
    }
}
