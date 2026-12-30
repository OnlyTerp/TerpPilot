package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Test

class FragmentedSpeechTest {
    private class Pieces(vararg val chunks: String) : Brain {
        override val name = "Pieces"
        override val room = 9000
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            chunks.forEach(onText)
            return chunks.joinToString("")
        }
        override fun fresh() {}
    }

    @Test fun paragraphBreaksSplitAcrossChunksStartTheNextSentence() = runBlocking {
        val phone = FakePhone()
        val planner = Pieces("""{"do":"think","needs":"nothing"}""")
        val thinker = Pieces("First.", "\u2029", "Second.", "\u3000", "Last.")
        val spoken = mutableListOf<String>()
        val pilot = Pilot(phone, phone, { planner }, { thinker }, { false }, {
            if (it is Event.Said) spoken += it.sentence
        })
        val result = pilot.run("What is an example?")
        assertEquals(listOf("First.", "Second."), spoken)
        assertEquals("Last.", result.aloud)
        assertEquals("First.\u2029Second.\u3000Last.", result.say)
    }

    @Test fun `a split decimal and closing quote leave only the last sentence to speak`() = runBlocking {
        val phone = FakePhone()
        val planner = Pieces("""{"do":"think","needs":"nothing"}""")
        val thinker = Pieces("The sign says \"2", ".", "5 km", ".", "\"", "\r", "\n", "Really", "?", " ", "Yes.", "  ")
        val spoken = mutableListOf<String>()
        val pilot = Pilot(phone, phone, { planner }, { thinker }, { false }, {
            if (it is Event.Said) spoken += it.sentence
        })

        val result = pilot.run("What is an example?")
        assertEquals(Status.ANSWER, result.status)
        assertEquals(listOf("The sign says \"2.5 km.\"", "Really?"), spoken)
        assertEquals("Yes.", result.aloud)
        assertEquals("The sign says \"2.5 km.\"\r\nReally? Yes.", result.say)
    }
}
