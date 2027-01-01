package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import terp.core.brains.AddressBrain
import terp.core.brains.planReply
import terp.core.brains.reply

class MalformedTextDeltaTest {
    private fun stream(vararg events: String) = events.joinToString("") { "data: $it\n\n" }

    private val completed = """{"type":"response.completed","response":{"status":"completed"}}"""
    private val malformedChat = stream(
        """{"choices":[{"delta":{"content":"Meet "}}]}""",
        """{"choices":[{"delta":{"content":{"text":"later"}}}]}""",
        """{"choices":[{"delta":{"content":"now"}}]}""",
        "[DONE]",
    )
    private val greeting = stream(
        """{"choices":[{"delta":{"role":"assistant"}}]}""",
        """{"choices":[{"delta":{"reasoning_content":"thinking","content":null}}]}""",
        """{"choices":[{"delta":{"content":"Hi"}}]}""",
        "[DONE]",
    )

    @Test fun `a numeric plan delta interrupts the answer before the next word`() {
        val input = stream(
            """{"type":"response.output_text.delta","delta":"Meet "}""",
            """{"type":"response.output_text.delta","delta":7}""",
            """{"type":"response.output_text.delta","delta":"now"}""",
            completed,
        ).reader().buffered()
        val pieces = mutableListOf<String>()
        val failure = assertThrows(Down::class.java) { planReply(input, {}) { pieces += it } }
        assertEquals(Line.Key.BRAIN_INTERRUPTED, failure.line?.key)
        assertEquals(listOf("Meet "), pieces)
    }

    @Test fun `a plan text event must include its delta`() {
        val input = stream("""{"type":"response.output_text.delta"}""", completed).reader().buffered()
        val failure = assertThrows(Down::class.java) { planReply(input, {}) { error("Unexpected text") } }
        assertEquals(Line.Key.BRAIN_INTERRUPTED, failure.line?.key)
    }

    @Test fun `an object in chat content interrupts the answer before the next word`() {
        val pieces = mutableListOf<String>()
        val failure = assertThrows(Down::class.java) {
            reply(malformedChat.reader().buffered(), false, {}) { pieces += it }
        }
        assertEquals(Line.Key.BRAIN_INTERRUPTED, failure.line?.key)
        assertEquals(listOf("Meet "), pieces)
    }

    @Test fun `an Anthropic text delta cannot contain an array`() {
        val input = stream(
            """{"type":"content_block_delta","delta":{"type":"text_delta","text":["Hi"]}}""",
            """{"type":"message_stop"}""",
        ).reader().buffered()
        val failure = assertThrows(Down::class.java) { reply(input, true, {}) { error("Unexpected text") } }
        assertEquals(Line.Key.BRAIN_INTERRUPTED, failure.line?.key)
    }

    @Test fun `chat role and reasoning events can omit content or send null`() {
        val pieces = mutableListOf<String>()
        val answer = reply(greeting.reader().buffered(), false, {}) { pieces += it }
        assertEquals("Hi", answer)
        assertEquals(listOf("Hi"), pieces)
    }

    @Test fun `a malformed chat is neither retried nor remembered on the next request`() = runBlocking {
        BrainServer { send(malformedChat) }.use { server ->
            val brain = AddressBrain(server.base, "model", "rules")
            val failure = runCatching { brain.ask("first") }.exceptionOrNull()
            assertEquals(Line.Key.BRAIN_INTERRUPTED, (failure as? Down)?.line?.key)
            assertEquals(1, server.requests.size)

            server.answer = { send(greeting) }
            assertEquals("Hi", brain.ask("next"))
            assertEquals(2, server.requests.size)
            val expected = Json.parseToJsonElement(
                """[{"role":"system","content":"rules"},{"role":"user","content":"next"}]"""
            )
            assertEquals(expected, server.requests.last().messages)
        }
    }
}
