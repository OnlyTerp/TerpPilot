package com.onlyterp.terppilot.voice

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import kotlinx.coroutines.yield
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.*
import org.junit.Test
import terp.core.Down
import terp.core.Settings
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.net.HttpURLConnection
import java.net.URL

class VoiceTest {
    @Test fun `only a fresh request on the phone can use names`() {
        val local = Settings.All(nearEars = true)
        assertTrue(canUseHints(local, 33) { true })
        assertFalse(canUseHints(local, 36) { false })
        assertFalse(canUseHints(local, 32) { true })
        assertFalse(canUseHints(local.copy(nearEars = false), 36) { true })
        assertFalse(canUseHints(local.copy(nearEars = false, earsAddress = "https://voice.test"), 36) { true })
    }

    @Test fun `only an explicit server with local only off can hear`() {
        val local = Settings.All(earsAddress = "https://voice.test")
        assertFalse(useServer(local))
        assertTrue(useServer(local.copy(nearEars = false)))
        assertFalse(useServer(local.copy(nearEars = false, earsAddress = " ")))
    }

    @Test fun `a second tap waits for the correction and never returns the partial`() = runBlocking {
        val partials = mutableListOf<String>()
        val levels = mutableListOf<Float>()
        val sentence = Sentence({ partials.add(it) }, { levels.add(it) })
        val finish = CompletableDeferred<Unit>()
        val result = async(start = CoroutineStart.UNDISPATCHED) {
            sentence.await(finish) { sentence.end() }
        }
        sentence.loud(Float.NaN)
        sentence.loud(14f)
        sentence.partial("yes")
        finish.complete(Unit)
        yield()
        assertFalse(result.isCompleted)
        sentence.heard("no")
        sentence.heard("yes")
        assertEquals("no", result.await())
        sentence.partial("late")
        assertEquals(listOf("yes"), partials)
        assertEquals(listOf(1f, 0f), levels)
    }

    @Test fun `cancelling a turn ignores late callbacks`() = runBlocking {
        val sentence = Sentence({ fail() }, { assertEquals(0f, it) })
        val turn = async(start = CoroutineStart.UNDISPATCHED) { sentence.await(CompletableDeferred()) {} }
        turn.cancelAndJoin()
        sentence.loud(5f)
        sentence.partial("late")
        sentence.heard("yes")
        assertTrue(turn.isCancelled)
    }

    @Test fun `hush cuts a waiting request and the next one can speak`() = runBlocking {
        withTimeout(3000) {
            val voice = Utterance()
            val started = CompletableDeferred<Unit>()
            val turn = async { voice.speak { started.complete(Unit); awaitCancellation() } }
            started.await()
            voice.hush()
            assertFalse(turn.await())
            var said = false
            assertTrue(voice.speak { said = true })
            assertTrue(said)
        }
    }

    @Test fun `the address may include the base path or the whole endpoint`() {
        val base = "https://voice.test"
        val full = "$base/v1/audio/speech"
        for (address in listOf(base, "$base/v1/", full)) assertEquals(full, endpoint(address, "speech"))
        assertEquals("$base/custom/audio/transcriptions", endpoint("$base/custom", "transcriptions"))
        for (address in listOf("http://voice.test", "$base?key=example", "https://me@voice.test", ""))
            assertThrows(Down::class.java) { endpoint(address, "speech") }
    }

    @Test fun `the transcript has to be text and no errors or partial approvals are promoted`() {
        fun read(value: String) = words(value.toByteArray())
        assertEquals("do not send", read("""{"text":"do\nnot send"}"""))
        assertEquals("", read("""{"text":"[BLANK_AUDIO]"}"""))
        assertEquals("[Music] yes", read("""{"text":"[Music] yes"}"""))
        for (made in listOf("Thank you.", "you", "Thanks for watching!", "(music playing)", "*sighs*", "♪♪", "...",
                "Subtitles by the Amara.org community", "yes ".repeat(40)))
            assertEquals(made, "", words("""{"text":"$made"}""".toByteArray(), 2))
        for (said in listOf("(stop)", "[Delete it]", "yes yes", "thank you note to Priya", "mute the music", "no"))
            assertEquals(said, words("""{"text":"$said"}""".toByteArray(), 1))
        for (bad in listOf("{}", """{"text":true}""", """{"text":"yes","error":"private"}""", "{"))
            assertThrows(Down::class.java) { read(bad) }
    }

    @Test fun acceptsNativeWhisperAndAnAudioBaseWithoutDuplicatingThePath() {
        val root = "http://127.0.0.1:8080"
        assertEquals("$root/inference", endpoint("$root/inference/", "transcriptions"))
        assertEquals("$root/v1/audio/transcriptions", endpoint("$root/v1/audio/", "transcriptions"))
        assertEquals("$root/v1/audio/speech", endpoint("$root/v1/audio", "speech"))
        val body = transcription(byteArrayOf(0, 0), "en", "part", null).decodeToString()
        assertFalse(body.contains("name=\"model\""))
        assertTrue(body.contains("name=\"file\""))
        assertTrue(body.contains("audio/wav"))
    }

    @Test fun onlyAModelIdentifierGoesInTheModelField() {
        for (id in listOf("tiny.en", "org/faster-whisper-large-v3", "local:turbo", "gpt-4o-mini-transcribe")) {
            val sent = transcription(byteArrayOf(1, 2), "", "part", id).decodeToString()
            assertTrue(sent.contains("name=\"model\"\r\n\r\n$id\r\n"))
            assertFalse(sent.contains("whisper-1"))
        }
        for (id in listOf("", "a\r\n--part", "../x", "https://test.invalid", "a".repeat(129), "sk-example"))
            assertThrows(IllegalArgumentException::class.java) { transcription(byteArrayOf(), "", "part", id) }
    }

    @Test fun `multipart sends only language model format and a wav`() {
        val bytes = transcription(byteArrayOf(1, 2), "en-AU", "boundary")
        val request = bytes.decodeToString()
        assertTrue(request.contains("name=\"language\"\r\n\r\nen\r\n"))
        assertTrue(request.contains("name=\"model\"\r\n\r\nwhisper-1"))
        assertFalse(request.contains("prompt"))
        assertEquals(4, request.split("Content-Disposition:").size - 1)
        assertTrue(request.contains("audio/wav\r\n\r\nRIFF"))
        assertTrue(request.endsWith("\r\n--boundary--\r\n"))
        val typed = "Priya says \"hello\"\nagain"
        val body = Json.parseToJsonElement(speech(typed).decodeToString()).jsonObject
        assertEquals(typed, body.getValue("input").jsonPrimitive.content)
        assertEquals("wav", body.getValue("response_format").jsonPrimitive.content)
    }

    @Test fun `a broken or misaligned wav cannot play`() {
        val bytes = wav(byteArrayOf(1, 2, 3, 4))
        assertEquals(Sound(rate, 1, 44, 4), recording(bytes))
        assertThrows(Down::class.java) { recording(bytes.copyOf(46)) }
        assertThrows(Down::class.java) { recording(wav(byteArrayOf(1))) }
        assertThrows(Down::class.java) { recording(bytes.apply { this[16] = -1 }) }
    }

    private class Reply(val code: Int, val reply: String, val length: Long = -1) :
        HttpURLConnection(URL("https://voice.test")) {
        val written = ByteArrayOutputStream()
        override fun connect() = error("No network")
        override fun disconnect() {}
        override fun usingProxy() = false
        override fun getResponseCode() = code
        override fun getContentLengthLong() = length
        override fun getInputStream() = ByteArrayInputStream(reply.toByteArray())
        override fun getOutputStream() = written
    }

    @Test fun `one post never follows a redirect and refuses missing or excessive bytes`() {
        fun send(reply: Reply, active: Boolean = true) = exchange(reply, "audio/wav", byteArrayOf(1), 5) { active }
        val ok = Reply(200, "words", 5)
        assertEquals("words", send(ok).decodeToString())
        assertEquals("POST", ok.requestMethod)
        assertNull(ok.getRequestProperty("Authorization"))
        assertFalse(ok.instanceFollowRedirects)
        for (bad in listOf(Reply(307, "secret"), Reply(403, "secret"), Reply(200, "short", 8),
                Reply(200, "yes", 5), Reply(200, "secret"))) {
            val error = assertThrows(Down::class.java) { send(bad) }
            assertFalse(error.message.orEmpty().contains("secret"))
        }
        val cancelled = Reply(200, "yes")
        assertThrows(Down::class.java) { send(cancelled, false) }
        assertEquals(0, cancelled.written.size())
    }
}
