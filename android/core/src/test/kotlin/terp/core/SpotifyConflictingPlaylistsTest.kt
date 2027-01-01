package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class SpotifyConflictingPlaylistsTest {
    private val dawn = Row(1, Kind.BUTTON, "Pause playlist Dawn")
    private val dusk = Row(2, Kind.BUTTON, "Pause playlist Dusk")

    @Test fun twoDifferentPlaylistPauseButtonsCannotConfirmDawn() {
        assertEquals(SpotifyPlayback.UNKNOWN, spotifyMatch("Dawn", listOf(dawn, dusk), true))
    }

    @Test fun aPlaylistSourceMustAgreeWithTheNamedPauseButton() {
        val pause = Row(3, Kind.BUTTON, "Pause")
        for (separator in listOf(" ", ", ", ": ")) {
            val source = Row(4, Kind.TEXT, "Playing from playlist${separator}Dawn")
            assertEquals(SpotifyPlayback.UNKNOWN, spotifyMatch("Dawn", listOf(source, pause, dusk), true))
        }
    }

    @Test fun oneNamedPauseButtonConfirmsThePlayingPlaylist() {
        assertEquals(SpotifyPlayback.PLAYING, spotifyMatch("Dawn", listOf(dawn), true))
        val source = Row(3, Kind.TEXT, "Playing from playlist:  DAWN")
        assertEquals(SpotifyPlayback.PLAYING, spotifyMatch("Dawn", listOf(dawn, source), true))
    }

    @Test fun anOrdinaryDuplicateResultDoesNotConflictWithThePlayingResult() {
        val rows = listOf(Row(1, Kind.ROW, "Dawn, Playlist"), Row(2, Kind.ROW, "Dawn, Playlist, Playing"))
        assertEquals(SpotifyPlayback.PLAYING, spotifyMatch("Dawn", rows, true))
        assertNotEquals(SpotifyPlayback.PLAYING, spotifyMatch("Dawn", rows, false))
    }

    @Test fun persistentConflictsLeaveOneHandoffUnprovenWithoutPressingAnything() = runBlocking {
        val phone = object : FakePhone(listOf(dawn, dusk), "Spotify", "com.spotify.music") {
            override fun musicActive() = true
        }
        val pilot = Pilot(phone, phone, { null }, { null }, { false }, {})
        assertEquals(Status.UNPROVEN, pilot.run("Play Dawn on Spotify").status)
        assertEquals(1, phone.served.size)
        assertTrue(phone.did.isEmpty())
    }
}
