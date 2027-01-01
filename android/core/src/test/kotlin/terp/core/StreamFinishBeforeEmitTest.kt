package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import terp.core.brains.reply

class StreamFinishBeforeEmitTest {
    private val pieces = mutableListOf<String>()

    private fun chat(text: String, finish: String? = null) =
        """data: {"choices":[{"delta":{"content":${text.json}},"finish_reason":${finish?.json}}]}""" + "\n\n"

    private fun read(stream: String, anthropic: Boolean = false) =
        reply(stream.reader().buffered(), anthropic, {}) { pieces += it }

    private fun rejected(stream: String, key: Line.Key, anthropic: Boolean = false, expected: List<String> = emptyList()) {
        val failure = assertThrows(Down::class.java) { read(stream, anthropic) }
        assertEquals(key, failure.line?.key)
        assertEquals(expected, pieces)
    }

    @Test fun `filtered content never reaches the listener`() {
        rejected(chat("X", "content_filter"), Line.Key.BRAIN_REFUSED)
    }

    @Test fun `a length limit discards the final piece`() {
        rejected(chat("X", "length"), Line.Key.BRAIN_OUT_OF_ROOM)
    }

    @Test fun `an unsupported finish reason discards the final piece`() {
        rejected(chat("X", "tool_calls"), Line.Key.BRAIN_STOPPED_EARLY)
    }

    @Test fun `only the earlier valid piece reaches the listener`() {
        rejected(chat("A") + chat("B", "content_filter"), Line.Key.BRAIN_REFUSED, expected = listOf("A"))
    }

    @Test fun `a successful stop delivers its text once and ignores trailing data`() {
        assertEquals("A", read(chat("A", "stop") + chat("B", "stop")))
        assertEquals(listOf("A"), pieces)
    }

    @Test fun `an Anthropic token limit discards the accompanying text delta`() {
        val event = """data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"X","stop_reason":"max_tokens"}}"""
        rejected(event, Line.Key.BRAIN_OUT_OF_ROOM, anthropic = true)
    }
}
