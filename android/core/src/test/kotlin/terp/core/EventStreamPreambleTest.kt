package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Test
import terp.core.brains.call
import terp.core.brains.planReply
import terp.core.brains.reply
import java.io.ByteArrayOutputStream
import java.net.HttpURLConnection

class EventStreamPreambleTest {
    private suspend fun answer(stream: String, plan: Boolean, emit: (String) -> Unit): String {
        val path = if (plan) "/responses" else "/chat/completions"
        return call("http://127.0.0.1", path, null, "{}".encodeToByteArray(), plan = plan, open = { uri, _ ->
            object : HttpURLConnection(uri.toURL()) {
                override fun connect() = Unit
                override fun disconnect() = Unit
                override fun usingProxy() = false
                override fun getResponseCode() = 200
                override fun getContentType() = "text/event-stream"
                override fun getInputStream() = stream.byteInputStream()
                override fun getOutputStream() = ByteArrayOutputStream()
            }
        }) { input, check ->
            if (plan) planReply(input, check, emit) else reply(input, false, check, emit)
        }
    }

    @Test fun `a chat stream can start with a byte order mark and keep marks inside text`() = runBlocking {
        val stream = "\uFEFFdata: {\"choices\":[{\"delta\":{\"content\":\"Hi\uFEFF!\"}}]}\r\n\r\ndata: [DONE]\r\n"
        val pieces = mutableListOf<String>()
        assertEquals("Hi\uFEFF!", answer(stream, false) { pieces.add(it) })
        assertEquals(listOf("Hi\uFEFF!"), pieces)
    }

    @Test fun aSingleMarkIsRemovedOnTheFirstLineOnly() = runBlocking {
        val event = """data: {"type":"response.output_text.delta","delta":"Skip"}"""
        val text = "\uFEFF\uFEFF$event\n\n\uFEFF$event\n\n" +
            """data: {"type":"response.output_text.delta","delta":"Keep"}""" + "\n\n" +
            """data: {"type":"response.completed","response":{"status":"completed"}}""" + "\n\n"
        assertEquals("Keep", answer(text, true) {})
    }

    @Test fun aLeadingRefusalIsNeverDiscarded() = runBlocking {
        val stream = "\uFEFF" + """data: {"type":"response.refusal.done"}""" + "\n\n" +
            """data: {"type":"response.completed","response":{"status":"completed"}}""" + "\n\n"
        val failure = runCatching { answer(stream, true) { error("Unexpected output") } }.exceptionOrNull()
        assertEquals(Line.Key.BRAIN_REFUSED, (failure as? Down)?.line?.key)
    }

    @Test fun `a plan stream keeps the first word after the byte order mark`() = runBlocking {
        val stream = "\uFEFFdata: {\"type\":\"response.output_text.delta\",\"delta\":\"Never\"}\n\n" +
            "data: {\"type\":\"response.output_text.delta\",\"delta\":\" skip it\"}\n\n" +
            "data: {\"type\":\"response.completed\",\"response\":{\"status\":\"completed\"}}\n\n"
        val pieces = mutableListOf<String>()
        assertEquals("Never skip it", answer(stream, true) { pieces.add(it) })
        assertEquals(listOf("Never", " skip it"), pieces)
    }
}
