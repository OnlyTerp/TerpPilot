package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class AppActionQuestionsTest {
    private fun read(goal: String) = Reflexes.read(goal, null, emptyList())
    private fun spotify(query: String) = Move.Do(listOf(Step("do" to "app", "kind" to "play",
        "query" to query, "player" to "spotify")))

    @Test fun `a playback question neither answers unknown player nor starts playback`() = runBlocking {
        val goal = "play jazz on Spotify?"
        assertNull(read(goal))
        val phone = FakePhone()
        Pilot(phone, phone, { null }, { null }, { true }).run(goal)
        assertTrue(phone.served.isEmpty())
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `camera and media questions do not act`() {
        for (goal in listOf("take a photo?", "record a video?", "resume music?"))
            assertNull(goal, read(goal))
    }

    @Test fun `direct and polite app commands keep their steps`() {
        assertEquals(spotify("jazz"), read("Could you play jazz on Spotify?"))
        assertEquals(Move.Do(listOf(Step("do" to "app", "kind" to "photo"))), read("take a photo"))
        assertEquals(Move.Do(listOf(Step("do" to "app", "kind" to "video"))), read("record a video"))
    }

    @Test fun `only the question mark inside the title is literal`() {
        for (title in listOf("“Why?”", "\"Why?\"", "‘Why?’", "'Why?'")) {
            val goal = "play $title on Spotify"
            assertEquals(goal, spotify("Why?"), read(goal))
            assertNull("$goal?", read("$goal?"))
            assertEquals(spotify("Why?"), read("Could you $goal?"))
        }
        assertNull(read("play “Why?” “Now?” on Spotify"))
    }
}
