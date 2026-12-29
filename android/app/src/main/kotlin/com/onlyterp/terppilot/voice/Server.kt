package com.onlyterp.terppilot.voice

import com.onlyterp.terppilot.services.PhoneText
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.asExecutor
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withTimeoutOrNull
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import terp.core.Line
import terp.core.Down
import terp.core.brains.AddressBrain
import terp.core.flat
import terp.core.json
import java.io.ByteArrayOutputStream
import java.net.HttpURLConnection
import java.net.URI
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.Locale
import java.util.UUID
import java.util.concurrent.atomic.AtomicReference

internal const val rate = 16_000
private val badReply = Line(PhoneText.BAD_SPEECH_REPLY)
private val unreachable = Line(PhoneText.SPEECH_UNREACHABLE)

internal fun endpoint(address: String, action: String): String {
    val base = address.trim().trimEnd('/')
    AddressBrain.wrongLine(base)?.let { throw Down(it) }
    return when (val path = URI(base).rawPath) {
        "" -> "$base/v1/audio/$action"
        else -> when {
            path.endsWith("/audio/$action") || action == "transcriptions" && path.endsWith("/inference") -> base
            path.endsWith("/audio") -> "$base/$action"
            else -> "$base/audio/$action"
        }
    }
}

internal fun wav(samples: ByteArray): ByteArray =
    ByteBuffer.allocate(44 + samples.size).order(ByteOrder.LITTLE_ENDIAN).apply {
        put("RIFF".toByteArray()).putInt(samples.size + 36).put("WAVEfmt ".toByteArray())
        putInt(16).putShort(1).putShort(1).putInt(rate).putInt(rate * 2).putShort(2).putShort(16)
        put("data".toByteArray()).putInt(samples.size).put(samples)
    }.array()

internal fun transcription(samples: ByteArray, language: String, boundary: String, model: String? = "whisper-1"): ByteArray {
    require(model == null || terp.core.validSpeechModel(model))
    val header = buildString {
        fun field(name: String, value: String) {
            append("--$boundary\r\nContent-Disposition: form-data; name=\"$name\"\r\n\r\n$value\r\n")
        }
        if (model != null) field("model", model)
        field("response_format", "json")
        val tag = Locale.forLanguageTag(language).language
        if (tag.matches(Regex("[a-z]{2,3}"))) field("language", tag)
        append("--$boundary\r\nContent-Disposition: form-data; name=\"file\"; filename=\"said.wav\"\r\n")
        append("Content-Type: audio/wav\r\n\r\n")
    }
    return header.toByteArray() + wav(samples) + "\r\n--$boundary--\r\n".toByteArray()
}

/** What speech models write down when nobody spoke. "(stop)" and "[Delete it]" are words. */
private val nothing = Regex("""\W*|[\[(*♪\s]*(?:blank_audio|silence|music(?: playing)?|applause|laughter|laughs|noise|inaudible|sighs?|coughs?|breathing|typing|beep|♪)[\])*♪\s]*|""" +
    """(?:you|thank you(?: (?:so|very) much)?|(?:thank you|thanks) for watching|(?:subtitles|captions) by .*amara\.org.*)[.!]*""", RegexOption.IGNORE_CASE)

internal fun words(bytes: ByteArray, seconds: Int = 60): String {
    val text = try {
        val reply = Json.parseToJsonElement(bytes.decodeToString(throwOnInvalidSequence = true)) as? JsonObject
        val value = reply?.get("text") as? JsonPrimitive
        if (reply == null || "error" in reply || value?.isString != true) throw Down(badReply)
        value.content.flat
    } catch (_: Exception) {
        throw Down(badReply)
    }
    if (text.length > 8000) throw Down(badReply)
    // Out of noise they can also write the same word over and over: more than anybody can say in that time.
    if (nothing.matches(text) || text.split(' ').size > 10 + 8 * seconds) return ""
    return text
}

internal suspend fun transcribe(address: String, samples: ByteArray, language: String, model: String): String {
    val boundary = UUID.randomUUID().toString()
    val data = transcription(samples, language, boundary, model.takeUnless { address.endsWith("/inference") })
    return words(post(address, "multipart/form-data; boundary=$boundary", data, 128_000), samples.size / (rate * 2))
}

internal fun speech(text: String) =
    """{"model":"tts-1","voice":"alloy","response_format":"wav","input":${text.json}}""".toByteArray()

internal suspend fun sound(address: String, text: String): ByteArray =
    post(endpoint(address, "speech"), "application/json", speech(text), 12_000_000)

private suspend fun post(address: String, type: String, data: ByteArray, limit: Int): ByteArray =
    withTimeoutOrNull(45_000) {
        suspendCancellableCoroutine { waiting ->
            val socket = AtomicReference<HttpURLConnection>()
            val io = Dispatchers.IO.asExecutor()
            waiting.invokeOnCancellation {
                socket.get()?.let { io.execute { it.closeQuietly() } }
            }
            io.execute {
                if (!waiting.isActive) return@execute
                try {
                    val connection = AddressBrain.connection(address)
                    socket.set(connection)
                    val bytes = exchange(connection, type, data, limit) { waiting.isActive }
                    waiting.resumeWith(Result.success(bytes))
                } catch (error: Exception) {
                    waiting.resumeWith(Result.failure(error as? Down ?: Down(unreachable)))
                } finally {
                    socket.getAndSet(null)?.closeQuietly()
                }
            }
        }
    } ?: throw Down(unreachable)

private fun HttpURLConnection.closeQuietly() {
    try { disconnect() } catch (_: RuntimeException) {}
}

internal fun exchange(connection: HttpURLConnection, type: String, data: ByteArray, limit: Int,
                      active: () -> Boolean): ByteArray {
    connection.requestMethod = "POST"
    connection.doOutput = true
    connection.instanceFollowRedirects = false
    connection.readTimeout = 30_000
    connection.setFixedLengthStreamingMode(data.size)
    connection.setRequestProperty("Content-Type", type)
    if (!active()) throw Down(unreachable)
    connection.outputStream.use { output ->
        if (!active()) throw Down(unreachable)
        output.write(data)
    }
    when (connection.responseCode) {
        200 -> Unit
        in 300..399 -> throw Down(Line(PhoneText.SPEECH_MOVED))
        else -> throw Down(Line(PhoneText.SPEECH_FAILED))
    }
    val expected = connection.contentLengthLong
    if (expected > limit) throw Down(badReply)
    val result = ByteArrayOutputStream()
    connection.inputStream.use { input ->
        val buffer = ByteArray(8192)
        while (active()) {
            val count = input.read(buffer)
            if (count == -1) break
            if (result.size() + count > limit) throw Down(badReply)
            result.write(buffer, 0, count)
        }
    }
    if (result.size() == 0 || expected >= 0 && result.size().toLong() != expected) throw Down(badReply)
    return result.toByteArray()
}
