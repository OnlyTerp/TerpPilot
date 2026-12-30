package terp.core

import org.junit.Assert.*
import org.junit.Test

class YouTubeVideoTest {
    private fun read(text: String) = Reflexes.read(text, null, emptyList())

    @Test fun aVideoRequestIsNotAnUnknownMusicPlayer() {
        for (request in listOf("Play Paper Folding Basics on YouTube", "Play Jazz in the YouTube app",
            "Play Jazz using You Tube", "Play \"Here and Now\" on YouTube", "Play Jazz inside YouTube"))
            assertNull(request, read(request))
    }

    @Test fun keepTheMusicPlayerAndTheLiteralTitle() {
        val music = Step("do" to "app", "kind" to "play", "query" to "Jazz", "player" to "youtube music")
        assertEquals(Move.Do(listOf(music)), read("Play Jazz on YouTube Music"))
        val title = Step("do" to "app", "kind" to "play", "query" to "Live on YouTube", "player" to "spotify")
        assertEquals(Move.Do(listOf(title)), read("Play \"Live on YouTube\" on Spotify"))
        assertTrue(read("Play Jazz on Unknown") is Move.Tell)
    }
}
