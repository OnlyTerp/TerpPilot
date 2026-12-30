package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class UnnamedSpotifyPlaylistTest {
    @Test fun `an indefinite playlist is not a title unless explicitly quoted`() {
        val request = "play a playlist on Spotify"
        assertFalse(request, Reflexes.read(request, null, emptyList()) is Move.Do)

        val play = Step("do" to "app", "kind" to "play", "query" to "A Playlist", "player" to "spotify")
        assertEquals(Move.Do(listOf(play)), Reflexes.read("play \"A Playlist\" on Spotify", null, emptyList()))
    }
}
