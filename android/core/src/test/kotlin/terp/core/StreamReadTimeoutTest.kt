package terp.core

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import terp.core.brains.call
import terp.core.brains.planReply
import terp.core.brains.reply
import java.io.BufferedReader
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.net.HttpURLConnection
import java.net.SocketTimeoutException

class StreamReadTimeoutTest {
    private val chat = """data: {"choices":[{"delta":{"content":"Hello"}}]}""" + "\n"

    private class FailingReader(
        private val failure: IOException,
        stream: String = "",
    ) : BufferedReader(stream.reader()) {
        var reads = 0
        override fun readLine(): String {
            reads++
            return super.readLine() ?: throw failure
        }
    }

    private fun expectDown(key: Line.Key, read: () -> Unit) {
        val failure = assertThrows(Down::class.java) { read() }
        assertEquals(Line(key), failure.line)
        assertEquals(Line(key).toString(), failure.message)
        assertNull(failure.cause)
    }

    @Test fun firstReadTimeoutEmitsNothingForChatOrAnthropic() {
        for (anthropic in listOf(false, true)) {
            val input = FailingReader(SocketTimeoutException("synthetic detail"))
            expectDown(Line.Key.BRAIN_TIMEOUT) {
                reply(input, anthropic, {}) { fail("Unexpected output") }
            }
            assertEquals(1, input.reads)
        }
    }

    @Test fun planTimeoutAfterOneDeltaEmitsItOnce() {
        val delta = """data: {"type":"response.output_text.delta","delta":"Hello"}""" + "\n"
        val input = FailingReader(SocketTimeoutException("synthetic detail"), delta)
        val pieces = mutableListOf<String>()
        expectDown(Line.Key.BRAIN_TIMEOUT) {
            planReply(input, {}) { pieces += it }
        }
        assertEquals(listOf("Hello"), pieces)
        assertEquals(2, input.reads)
    }

    @Test fun chatEofAfterOnePieceIsStillInterrupted() {
        val pieces = mutableListOf<String>()
        expectDown(Line.Key.BRAIN_INTERRUPTED) {
            reply(chat.reader().buffered(), false, {}) { pieces += it }
        }
        assertEquals(listOf("Hello"), pieces)
    }

    @Test fun otherReadFailuresAreInterruptedWithoutDetails() {
        fun input() = FailingReader(IOException("synthetic detail"))
        expectDown(Line.Key.BRAIN_INTERRUPTED) {
            reply(input(), false, {}) { fail("Unexpected output") }
        }
        expectDown(Line.Key.BRAIN_INTERRUPTED) {
            planReply(input(), {}) { fail("Unexpected output") }
        }
    }

    @Test fun timeoutDisconnectsWithoutReplayingAPartiallyStreamedPost() {
        var connections = 0
        var posts = 0
        var disconnects = 0
        val pieces = mutableListOf<String>()
        expectDown(Line.Key.BRAIN_TIMEOUT) {
            runBlocking {
                call("http://127.0.0.1", "/chat/completions", null, "{}".encodeToByteArray(), open = { uri, _ ->
                    connections++
                    object : HttpURLConnection(uri.toURL()) {
                        override fun connect() = Unit
                        override fun disconnect() { disconnects++ }
                        override fun usingProxy() = false
                        override fun getResponseCode() = 200
                        override fun getContentType() = "text/event-stream"
                        override fun getOutputStream(): ByteArrayOutputStream {
                            assertEquals("POST", requestMethod)
                            posts++
                            return ByteArrayOutputStream()
                        }
                        override fun getInputStream() = object : ByteArrayInputStream(chat.encodeToByteArray()) {
                            override fun read(buffer: ByteArray, offset: Int, length: Int): Int {
                                if (available() == 0) throw SocketTimeoutException("synthetic detail")
                                return super.read(buffer, offset, length)
                            }
                        }
                    }
                }) { input, check -> reply(input, false, check) { pieces += it } }
            }
        }
        assertEquals(listOf("Hello"), pieces)
        assertEquals(1, connections)
        assertEquals(1, posts)
        assertEquals(1, disconnects)
    }

    @Test fun cancellationDuringReadTakesPrecedenceOverTimeout() {
        for (plan in listOf(false, true)) {
            val input = FailingReader(SocketTimeoutException())
            val stopped = CancellationException("stopped")
            fun check() { if (input.reads > 0) throw stopped }
            val failure = assertThrows(CancellationException::class.java) {
                if (plan) planReply(input, ::check) { fail("Unexpected output") }
                else reply(input, false, ::check) { fail("Unexpected output") }
            }
            assertSame(stopped, failure)
            assertEquals(1, input.reads)
        }
    }
}
