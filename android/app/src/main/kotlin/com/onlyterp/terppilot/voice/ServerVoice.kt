package com.onlyterp.terppilot.voice

import android.media.AudioFormat
import android.media.AudioTrack
import com.onlyterp.terppilot.services.PhoneText
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import terp.core.Line
import terp.core.Down
import java.nio.ByteBuffer
import java.nio.ByteOrder

private val badSound = Line(PhoneText.BAD_AUDIO)

internal data class Sound(val rate: Int, val channels: Int, val start: Int, val size: Int)

/** Only 16-bit PCM. Some servers stream a WAV header before the data size is known. */
internal fun recording(bytes: ByteArray): Sound {
    val buffer = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN)
    fun tag(at: Int) = bytes.decodeToString(at, at + 4)
    if (bytes.size < 44 || tag(0) != "RIFF" || tag(8) != "WAVE") throw Down(badSound)
    var at = 12
    var channels = 0
    var rate = 0
    while (at <= bytes.size - 8) {
        val name = tag(at)
        val size = buffer.getInt(at + 4)
        at += 8
        val left = bytes.size - at
        if (name == "data") {
            val count = if (size == -1 || size == 0) left else size
            if (channels !in 1..2 || count !in 1..left || count % (channels * 2) != 0) throw Down(badSound)
            return Sound(rate, channels, at, count)
        }
        if (size !in 0..left) throw Down(badSound)
        if (name == "fmt ") {
            if (size < 16 || buffer.getShort(at).toInt() != 1 || buffer.getShort(at + 14).toInt() != 16)
                throw Down(badSound)
            channels = buffer.getShort(at + 2).toInt()
            rate = buffer.getInt(at + 4)
            if (rate !in 8000..96000) throw Down(badSound)
        }
        at += size + (size and 1)
    }
    throw Down(badSound)
}

internal suspend fun play(bytes: ByteArray) = withContext(Dispatchers.IO) {
    val clip = recording(bytes)
    val track = AudioTrack.Builder()
        .setAudioAttributes(assistant)
        .setAudioFormat(AudioFormat.Builder().setSampleRate(clip.rate).setEncoding(AudioFormat.ENCODING_PCM_16BIT)
            .setChannelMask(if (clip.channels == 1) AudioFormat.CHANNEL_OUT_MONO else AudioFormat.CHANNEL_OUT_STEREO)
            .build())
        .build()
    try {
        currentCoroutineContext().ensureActive()
        track.play()
        var offset = clip.start
        val end = offset + clip.size
        var full = 0
        while (offset < end) {
            currentCoroutineContext().ensureActive()
            val sent = track.write(bytes, offset, end - offset, AudioTrack.WRITE_NON_BLOCKING)
            if (sent < 0) throw Down(badSound)
            full = if (sent == 0) full + 1 else 0
            if (full > 300) throw Down(badSound)
            if (sent == 0) delay(10)
            offset += sent
        }
        // A short reply can fit entirely inside the startup buffer without starting playback.
        val frames = clip.size / (2 * clip.channels)
        if (frames < track.bufferSizeInFrames) {
            val silence = ByteArray((track.bufferSizeInFrames - frames) * 2 * clip.channels)
            track.write(silence, 0, silence.size, AudioTrack.WRITE_NON_BLOCKING)
        }
        drain(frames) { track.playbackHeadPosition }
    } finally {
        try {
            track.pause()
            track.flush()
        } finally {
            track.release()
        }
    }
}
