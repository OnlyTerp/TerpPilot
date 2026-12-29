package com.onlyterp.terppilot.voice

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.os.Handler
import android.os.Looper
import androidx.core.content.ContextCompat
import com.onlyterp.terppilot.services.PhoneText
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import terp.core.Line
import terp.core.Down

private val onCall = Line(PhoneText.ON_CALL)
private val taken = Line(PhoneText.AUDIO_LOST)
private val unplugged = Line(PhoneText.UNPLUGGED)

internal val assistant: AudioAttributes
    get() = AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANT)
        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build()

/** Why to go quiet. Music that starts because the user asked for it takes the sound for good, and is no reason. A short ping is none either. */
internal fun quietFor(change: Int): Line? = if (change == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT) taken else null

/** Ringing, a phone call, or a call in another app. */
internal fun calling(mode: Int) = mode > AudioManager.MODE_NORMAL

/** Before anything is fetched: during a call it wouldn't be heard, so the text needn't leave the phone. */
internal fun Context.checkCall() { if (calling(getSystemService(AudioManager::class.java).mode)) throw Down(onCall) }

/** Runs [play] until there is a reason to stop. It throws then: a question that was cut off does not count as read. */
internal suspend fun until(reason: CompletableDeferred<Line>, call: () -> Boolean, play: suspend () -> Unit) {
    if (call()) throw Down(onCall)
    coroutineScope {
        val watch = launch {
            while (true) {
                withTimeoutOrNull(200) { reason.await() }?.let { throw Down(it) }
                if (call()) throw Down(onCall)
            }
        }
        try { play() } finally { watch.cancel() }
    }
}

/** Waits until all of it was played. Without this a player that died would keep the next request waiting for minutes. */
internal suspend fun drain(frames: Int, patience: Long = 3000, played: () -> Int) {
    var last = -1
    var still = 0L
    while (true) {
        val now = played()
        if (now >= frames) return
        still = if (now == last) still + 10 else 0
        if (still > patience) throw Down(Line(PhoneText.SPEAK_INCOMPLETE))
        last = now
        delay(10)
    }
}

/** Speaks over quieter music, and gives the sound back. Silent during calls, and as soon as headphones are gone: an answer can be private. */
internal suspend fun aloud(context: Context, play: suspend () -> Unit) {
    val audio = context.getSystemService(AudioManager::class.java)
    val main = Handler(Looper.getMainLooper())
    val reason = CompletableDeferred<Line>()
    val focus = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK)
        .setAudioAttributes(assistant)
        .setOnAudioFocusChangeListener({ change -> quietFor(change)?.let(reason::complete) }, main)
        .build()
    val headphones = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) { reason.complete(unplugged) }
    }
    until(reason, { calling(audio.mode) }) {
        if (audio.requestAudioFocus(focus) != AudioManager.AUDIOFOCUS_REQUEST_GRANTED) throw Down(taken)
        try {
            ContextCompat.registerReceiver(context, headphones, IntentFilter(AudioManager.ACTION_AUDIO_BECOMING_NOISY),
                ContextCompat.RECEIVER_NOT_EXPORTED)
            try { play() } finally { context.unregisterReceiver(headphones) }
        } finally {
            // The next sentence often follows at once. Music should not swell up in between.
            main.postDelayed({ audio.abandonAudioFocusRequest(focus) }, 600)
        }
    }
}
