package com.onlyterp.terppilot.voice

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import com.onlyterp.terppilot.services.PhoneText
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import terp.core.Line
import terp.core.Down
import terp.core.Ears
import terp.core.Settings
import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.concurrent.atomic.AtomicReference
import kotlin.math.sqrt

private val cannotRecord = Line(PhoneText.RECORD_FAILED)
private val tooLong = Line(PhoneText.RECORD_TOO_LONG)

private val taken = Line(PhoneText.MIC_TAKEN)
internal const val frames = 25

/**
 * A single sentence, 16 kHz mono, in pieces of a 25th of a second. Wait through short pauses. Never submit a truncated request.
 * Even while somebody talks there are gaps, so the quietest moments of the last seconds are the room. Beside a fan the
 * end was never found before, and a quiet microphone heard nobody.
 */
internal class Pause {
    private val levels = mutableListOf<Float>()
    /** The loudest three pieces in a row, as a voice has and a bump on the table has not. */
    private var top = 0f
    private var clear = false
    /** Louder than its surroundings, so somebody spoke. */
    var heard = false
        private set
    var done = false
        private set
    /** Enough if the user says that it was all. A word right after the press leaves no quiet to compare with. */
    val loud get() = top >= 0.012f

    fun add(level: Float) {
        levels.add(level)
        if (levels.size > 2) top = maxOf(top, levels.takeLast(3).min())
        val lately = levels.takeLast(frames * 7 / 2).sorted()
        val room = lately[lately.size / 8]
        val voice = maxOf(0.006f, 2.5f * room)
        // Once it was that clear, a long stretch without a gap does not take it back.
        clear = clear || top >= maxOf(0.012f, 5 * room)
        heard = clear || top >= voice
        // Somebody who talks almost without a gap, and softer towards the end, is still talking.
        val least = if (heard) maxOf(0.006f, 0.2f * top, minOf(voice, 0.5f * top)) else voice
        val silence = levels.size - 1 - levels.indexOfLast { it >= least }
        done = silence >= if (heard) frames * 3 / 2 else frames * 8
    }
}

/** How loud, 0 to 1. Not from zero: some microphones have a constant offset, and that is no loudness. */
internal fun loudness(frame: ShortArray): Float {
    val middle = frame.average()
    return (sqrt(frame.sumOf { (it - middle) * (it - middle) } / frame.size) / 32768).toFloat()
}

class ServerEars(private val context: Context, private val settings: Settings) : Ears {
    private val end = AtomicReference<CompletableDeferred<Unit>>()

    override fun finish() { end.get()?.complete(Unit) }

    override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit): String {
        val finish = CompletableDeferred<Unit>()
        if (!end.compareAndSet(null, finish)) throw Down(Line(PhoneText.ALREADY_LISTENING))
        try {
            return hear(settings.all, finish, onLevel) { }
        } finally {
            end.compareAndSet(finish, null)
        }
    }

    internal suspend fun hear(choice: Settings.All, finish: CompletableDeferred<Unit>, level: (Float) -> Unit, wake: (suspend () -> Unit)? = null, open: () -> Unit): String {
        if (!useServer(choice)) throw Down(Line(PhoneText.CHOOSE_SPEECH))
        val address = endpoint(choice.earsAddress, "transcriptions")
        val samples = try {
            Listening.during(context, wake) {
                withContext(Dispatchers.IO) {
                    withTimeoutOrNull(62_000) { record(finish, level, open) } ?: throw Down(tooLong)
                }
            }
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (_: RuntimeException) {
            throw Down(cannotRecord)
        } finally {
            level(0f)
        }
        if (samples.isEmpty()) return ""
        val session = com.onlyterp.terppilot.Terp.here.session
        if ((wake != null || session.view.value.following) && !session.canContinue()) return ""
        val now = settings.all
        if (!useServer(now) || choice.earsAddress != now.earsAddress || choice.earsModel != now.earsModel)
            throw Down(Line(PhoneText.SPEECH_CHANGED))
        return withContext(Dispatchers.IO) { transcribe(address, samples, choice.language, choice.earsModel) }
    }

    private suspend fun record(finish: CompletableDeferred<Unit>, level: (Float) -> Unit, open: () -> Unit): ByteArray {
        if (context.checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED)
            throw Down(cannotRecord)
        val mono = AudioFormat.CHANNEL_IN_MONO
        val format = AudioFormat.ENCODING_PCM_16BIT
        val size = AudioRecord.getMinBufferSize(rate, mono, format)
        if (size <= 0) throw Down(cannotRecord)
        val mic = AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION, rate, mono, format, maxOf(size, 8192))
        try {
            currentCoroutineContext().ensureActive()
            if (finish.isCompleted) return byteArrayOf()
            if (mic.state != AudioRecord.STATE_INITIALIZED) throw Down(cannotRecord)
            mic.startRecording()
            if (mic.recordingState != AudioRecord.RECORDSTATE_RECORDING) throw Down(cannotRecord)
            open()
            val pause = Pause()
            val out = ByteArrayOutputStream()
            val frame = ShortArray(rate / frames)
            var filled = 0
            val bytes = ByteBuffer.allocate(frame.size * 2).order(ByteOrder.LITTLE_ENDIAN)
            while (!finish.isCompleted && !pause.done) {
                currentCoroutineContext().ensureActive()
                val count = mic.read(frame, filled, frame.size - filled, AudioRecord.READ_NON_BLOCKING)
                if (count < 0) throw Down(cannotRecord)
                if (count == 0) {
                    delay(20)
                    continue
                }
                filled += count
                if (filled < frame.size) continue
                filled = 0
                // Android gives nothing but zeros while a call or another app has the microphone. Half a request must not run.
                if (frame.all { it == 0.toShort() } && mic.activeRecordingConfiguration?.isClientSilenced == true) throw Down(taken)
                bytes.clear()
                frame.forEach(bytes::putShort)
                val loud = loudness(frame)
                level((loud * 8).coerceIn(0f, 1f))
                pause.add(loud)
                out.write(bytes.array())
                if (out.size() >= 60 * rate * 2) throw Down(tooLong)
            }
            return if (pause.heard || pause.loud && finish.isCompleted) out.toByteArray() else byteArrayOf()
        } finally {
            try {
                if (mic.recordingState == AudioRecord.RECORDSTATE_RECORDING) mic.stop()
            } finally {
                mic.release()
            }
        }
    }
}
