package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Test
import terp.core.brains.call
import terp.core.brains.reply
import java.io.ByteArrayOutputStream
import java.net.HttpURLConnection

class StreamByteOrderMarkTest {
    @Test fun leadingMarkBeforeKeepaliveDoesNotChangeTheAnswer() = runBlocking {
        val expected = "A\uFEFFB"
        val stream = "\uFEFF: ready\r\n\r\n" +
            """data: {"choices":[{"delta":{"content":"$expected"}}]}""" +
            "\r\n\r\ndata: [DONE]\r\n\r\n"
        val emitted = StringBuilder()
        val answer = call("http://127.0.0.1", "/chat/completions", null, "{}".encodeToByteArray(), open = { uri, _ ->
            object : HttpURLConnection(uri.toURL()) {
                override fun connect() = Unit
                override fun disconnect() = Unit
                override fun usingProxy() = false
                override fun getResponseCode() = 200
                override fun getContentType() = "text/event-stream"
                override fun getOutputStream() = ByteArrayOutputStream()
                override fun getInputStream() = stream.byteInputStream()
            }
        }) { input, check ->
            reply(input, false, check) { emitted.append(it) }
        }
        assertEquals(expected, emitted.toString())
        assertEquals(expected, answer)
    }
}
