package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SpotifySelectionTest {
    private fun read(goal: String) = Reflexes.read(goal, null, emptyList())

    @Test fun scopedRequestsNeedMoreThanATitleSearch() {
        for (goal in listOf("play a playlist on Spotify", "play the first playlist",
            "play the most played Spotify playlist", "play playlist called Dawn on Spotify",
            "play jazz over the kitchen speaker", "play jazz over the Kitchen group on Spotify", "play jazz on the kitchen speaker",
            "play “Blue Moon” through the bedroom speakers", "play jazz on Spotify over the office speaker")) {
            assertNull(goal, read(goal))
        }
    }

    @Test fun quotedTitlesAndOrdinarySearchesStayLiteral() {
        for ((goal, query) in listOf("play jazz on Spotify" to "jazz", "play chill playlist on Spotify" to "chill playlist", "play Discover Weekly playlist on Spotify" to "Discover Weekly playlist",
            "play ‘The Playlist’ on Spotify" to "The Playlist",
            "play “On the Speaker” on Spotify" to "On the Speaker")) {
            assertEquals(goal, Move.Do(listOf(Step("do" to "app", "kind" to "play",
                "query" to query, "player" to "spotify"))), read(goal))
        }
    }
}
