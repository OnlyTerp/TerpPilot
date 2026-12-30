package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Test

class SpokenAnswerChunksTest {
    private class Reply(private val pieces: List<String>) : Brain {
        override val name = "Reply"
        override val room = 9000
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            pieces.forEach(onText)
            return pieces.joinToString("")
        }
        override fun fresh() {}
    }

    @Test fun `each streamed sentence is spoken once and the final one is left for readback`() = runBlocking {
        val phone = FakePhone()
        val plan = Reply(listOf("""{"do":"think","needs":"nothing"}"""))
        val text = "  It was 3.5.\n(“Really?”)  Yes…  "
        val thought = Reply(text.chunked(1))
        val said = mutableListOf<String>()
        val pilot = Pilot(phone, phone, { plan }, { thought }, { false }, { if (it is Event.Said) said += it.sentence })

        val result = pilot.run("What is an example?")
        assertEquals(Status.ANSWER, result.status)
        assertEquals(listOf("It was 3.5.", "(“Really?”)"), said)
        assertEquals(text.trim(), result.words)
        assertEquals("Yes…", result.aloud)
    }
}
