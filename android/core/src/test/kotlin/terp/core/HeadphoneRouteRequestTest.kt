package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class HeadphoneRouteRequestTest {
    private fun read(goal: String) = Reflexes.read(goal, null, emptyList())

    private fun spotify(query: String) = Move.Do(listOf(Step("do" to "app", "kind" to "play",
        "query" to query, "player" to "spotify")))

    @Test fun headphonesAreNotPartOfTheSpotifyQuery() {
        assertNull(read("play jazz over headphones on Spotify"))
    }

    @Test fun headphonesAreNotAnUnknownPlayer() {
        assertNull(read("play jazz through headphones"))
    }

    @Test fun outputRequestsAfterATitleOrPlayerNeedSelection() {
        for (goal in listOf(
            "play “Blue Moon” through the office headset",
            "play jazz on Spotify over earbuds",
            "play jazz through my earphones",
            "play jazz over a single earbud",
            "play jazz through an earphone",
            "play jazz over my left headphone",
            "play jazz through the wireless headsets"
        )) {
            assertNull(goal, read(goal))
        }
    }

    @Test fun quotedRouteWordsStayInTheTitle() {
        assertEquals(spotify("Over Headphones"), read("play “Over Headphones” on Spotify"))
    }

    @Test fun literalTitlesAndUnknownPlayersKeepTheirMeaning() {
        assertEquals(spotify("Headphones"), read("play Headphones on Spotify"))
        assertEquals(Line.Key.UNKNOWN_MUSIC_APP, (read("play jazz on Tidal") as? Move.Tell)?.line?.key)
    }
}
