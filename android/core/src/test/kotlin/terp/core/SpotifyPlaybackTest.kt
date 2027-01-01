package terp.core

import org.junit.Assert.*
import org.junit.Test
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeoutOrNull

class SpotifyPlaybackTest {
    private val query = "Example radio"
    private val pause = Row(6, Kind.BUTTON, "Pause")
    private val search = listOf(
        Row(1, Kind.FIELD, "Search", value = query),
        Row(2, Kind.ROW, "Example Radio, Playlist", selected = true),
        Row(3, Kind.ROW, "Example, Song, Playing"),
        Row(4, Kind.ROW, "Example Radio, Playlist"),
        Row(5, Kind.ROW, "Example Radio Live, Playlist")
    )

    @Test fun theExactPlayingPlaylistCanShareItsNameWithAnotherResult() {
        val current = search.toMutableList()
        current[1] = current[1].copy(label = "Example Radio, Playlist, Playing")
        assertEquals(SpotifyPlayback.PLAYING, spotifyMatch(query, current, true))
        assertNotEquals(SpotifyPlayback.PLAYING, spotifyMatch(query, current, false))
    }

    @Test fun aGreenSavedCheckAnActiveSongAndAGenericPauseAreNotProof() {
        assertEquals(SpotifyPlayback.DUPLICATE, spotifyMatch(query, search + pause, true))
        assertEquals(SpotifyPlayback.UNKNOWN, spotifyMatch(query, listOf(search.first(), search.last(), pause), true))
        assertEquals(SpotifyPlayback.FOUND, spotifyMatch(query, listOf(search[1], pause), true))
    }

    @Test fun sourceMustMatchAndPlaybackMustBeActive() {
        val source = Row(7, Kind.TEXT, "Playing from playlist, Example Radio")
        assertEquals(SpotifyPlayback.PLAYING, spotifyMatch(query, search + source + pause, true))
        assertNotEquals(SpotifyPlayback.PLAYING, spotifyMatch(query, search + source, true))
        assertNotEquals(SpotifyPlayback.PLAYING, spotifyMatch(query, search + source + pause, false))
        assertNotEquals(SpotifyPlayback.PLAYING, spotifyMatch(query, search + source.copy(label = "Playing from playlist Other") + pause, true))
        assertNotEquals(SpotifyPlayback.PLAYING, spotifyMatch(query, search + source + pause + source, true))
    }

    @Test fun rejectWebPrivateDisabledAndConflictingLabels() {
        val named = pause.copy(label = "Pause playlist Example Radio")
        assertEquals(SpotifyPlayback.PLAYING, spotifyMatch(query, listOf(named), true))
        for (row in listOf(named.copy(web = true), named.copy(secret = true), named.copy(enabled = false),
            named.copy(label = "Pause playlist Example Radio Plus"), named.copy(kind = Kind.FIELD)))
            assertNotEquals(SpotifyPlayback.PLAYING, spotifyMatch(query, listOf(row), true))
        assertNotEquals(SpotifyPlayback.PLAYING, spotifyMatch(query, listOf(named, Row(7, Kind.TEXT, "Paused")), true))
    }

    @Test fun spotifyPlayerButtonsAreSeparateFromPlaylistButtons() {
        val title = Row(8, Kind.ROW, "Example", code = "track_info_view_title")
        val player = Row(9, Kind.ROW, "Play", code = "play_pause_button")
        val similar = Row(10, Kind.TEXT, "Exampleton Radio")
        val view = listOf(title, player, similar, Row(11, Kind.ROW, "Play playlist"))
        assertEquals(SpotifyPlayback.PAUSED, spotifyMatch(query, view, true))
        assertEquals(SpotifyPlayback.PAUSED, spotifyMatch(query, view + search[1].copy(value = "Playing"), true))
        val playing = player.copy(label = "Pause")
        assertEquals(SpotifyPlayback.UNKNOWN, spotifyMatch(query, listOf(playing, similar, title), true))
        assertEquals(SpotifyPlayback.PLAYING, spotifyMatch("example", listOf(playing, title), true))
        assertNotEquals(SpotifyPlayback.PLAYING, spotifyMatch("example", listOf(playing, title), false))
        assertNotEquals(SpotifyPlayback.PLAYING, spotifyMatch("example", listOf(pause, title), true))
    }

    @Test fun aPlayingStateMustBelongToTheRequestedTitle() {
        val target = search[1].copy(label = "Example Radio, Playlist • Spotify • Made for you")
        assertEquals(SpotifyPlayback.PLAYING, spotifyMatch(query, search + target.copy(value = "Currently playing"), true))
        for (state in listOf("Added", "Checked", "Selected", "Saved", "Playing sample"))
            assertNotEquals(SpotifyPlayback.PLAYING, spotifyMatch(query, search + target.copy(value = state), true))
        assertEquals(SpotifyPlayback.PLAYING, spotifyMatch(query, search + pause +
            Row(10, Kind.TEXT, "Playing from playlist: Example Radio"), true))
    }

    private fun trackPlayer(title: String, control: String = "Pause") = listOf(
        Row(8, Kind.TEXT, title, code = "track_info_view_title"),
        Row(9, Kind.BUTTON, control, code = "play_pause_button")
    )

    @Test fun adAstraCanBeThePlayingTrack() = runBlocking {
        val rows = trackPlayer("Ad Astra")
        assertEquals(SpotifyPlayback.PLAYING, spotifyMatch("Ad Astra", rows, true))
        val phone = FakePhone(rows, "Spotify", "com.spotify.music").apply { title = "Ad Astra • Spotify" }
        assertEquals(SpotifyPlayback.PLAYING, phone.spotifyPlayback("Ad Astra") { true })
    }

    @Test fun anUnrelatedAdAstraResultDoesNotHideThePlayingTrack() {
        val result = Row(10, Kind.ROW, "Ad Astra")
        assertEquals(SpotifyPlayback.PLAYING, spotifyMatch(query, trackPlayer(query) + result, true))
    }

    @Test fun anIndependentAdBadgeOverridesTheMatchingTrack() {
        for (badge in listOf(
            Row(10, Kind.TEXT, "Ad"),
            Row(10, Kind.ROW, "", hint = "Sponsored · Example"),
            Row(10, Kind.TEXT, "Sponsored by Example")
        ))
            assertEquals(SpotifyPlayback.UNKNOWN, spotifyMatch("Ad Astra", trackPlayer("Ad Astra") + badge, true))
    }

    @Test fun anAdResourceIdOverridesTheMatchingTrackEvenWithoutABadge() {
        val ad = Row(10, Kind.ROW, "", code = "ad_label")
        assertEquals(SpotifyPlayback.UNKNOWN, spotifyMatch("Ad Astra", trackPlayer("Ad Astra") + ad, true))
    }

    @Test fun adAstraStillRequiresActiveAudio() {
        assertNotEquals(SpotifyPlayback.PLAYING, spotifyMatch("Ad Astra", trackPlayer("Ad Astra"), false))
    }

    @Test fun thePlayControlMeansAdAstraIsPaused() {
        assertEquals(SpotifyPlayback.PAUSED, spotifyMatch("Ad Astra", trackPlayer("Ad Astra", "Play"), true))
    }

    private fun player() = FakePhone(listOf(pause.copy(label = "Pause playlist Example Radio")), "Spotify", "com.spotify.music")

    @Test fun anAdvertInterruptsThePlaylistEvenWithMatchingPlaybackControls() {
        val source = Row(7, Kind.TEXT, "Playing from playlist, Example Radio")
        for (advert in listOf(
            Row(8, Kind.TEXT, "Advertisement", code = "track_info_view_title"),
            Row(9, Kind.ROW, "Ad • 0:15", enabled = false),
            Row(10, Kind.TEXT, "Sponsored", code = "ad_label"),
            Row(11, Kind.TEXT, "Advert"),
            Row(12, Kind.ROW, "", value = "Ad 1 of 2")
        )) {
            assertEquals(advert.label, SpotifyPlayback.UNKNOWN, spotifyMatch(query, listOf(source, pause, advert), true))
        }
    }

    @Test fun aPrivatePlayerIsNotReadAfterHandoff() = runBlocking {
        val phone = FakePhone()
        val spotify = player()
        val closed = Closed(MemoryStore())
        phone.onServe = {
            closed.add(Closed.Shut("Spotify", spotify.pack))
            front = spotify
            "Launched."
        }
        val pilot = Pilot(phone, phone, { null }, { null }, { false }, closed = closed)
        assertEquals(Status.UNPROVEN, pilot.run("Play Example Radio on Spotify").status)
        assertEquals(1, phone.served.size)
        assertEquals(0, spotify.reads)
    }

    @Test fun anAdInTheWindowTitleAlsoBlocksConfirmation() = runBlocking {
        val phone = player().apply { title = "Advertisement • Spotify" }
        assertEquals(SpotifyPlayback.UNKNOWN, phone.spotifyPlayback(query) { true })
    }

    @Test fun aServiceClaimAloneCannotProveSpotifyPlayedTheTitle() = runBlocking {
        val phone = player()
        phone.onServe = { "Playing." }
        val outcome = Pilot(phone, phone, { null }, { null }, { false }).run("Play Example Radio on Spotify")
        assertEquals(Status.UNPROVEN, outcome.status)
        assertEquals(1, phone.served.size)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun anAndroidServiceCanConfirmOneHandoffWithoutRepeatingIt() = runBlocking {
        val phone = player()
        var requests = 0
        val service = object : Services {
            override suspend fun serve(step: Step, screen: Screen?): String {
                requests++
                assertEquals("app", step.act)
                assertEquals("play", step.string("kind"))
                assertEquals("spotify", step.string("player"))
                assertEquals("Example Radio", step.string("query"))
                return "Launched."
            }
            override fun musicActive() = true
        }
        val pilot = Pilot(phone, service, { null }, { null }, { false }, {})
        assertEquals(Status.DONE, pilot.run("Play Example Radio on Spotify").status)
        assertEquals(1, requests)
        phone.rows = search
        assertEquals(Status.UNPROVEN, pilot.run("Play Example Radio on Spotify").status)
        assertEquals(2, requests)
        phone.rows = listOf(pause, Row(7, Kind.TEXT, "Playing from playlist, Example Radio"),
            Row(8, Kind.TEXT, "Advertisement", code = "track_info_view_title"))
        assertEquals(Status.UNPROVEN, pilot.run("Play Example Radio on Spotify").status)
        assertEquals(3, requests)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun requireTwoStableReadsWithAudioAndNoInterveningChange() = runBlocking {
        val phone = player()
        assertEquals(SpotifyPlayback.PLAYING, phone.spotifyPlayback(query) { true })
        assertEquals(2, phone.reads)
        phone.onRead = { key++ }
        assertEquals(SpotifyPlayback.UNKNOWN, phone.spotifyPlayback(query) { true })
        phone.onRead = { if (reads == 5) locked = true }
        assertEquals(SpotifyPlayback.UNKNOWN, phone.spotifyPlayback(query) { true })
        assertTrue(phone.did.isEmpty())
    }

    @Test fun blockedAndCoveredScreensAreNotReadAndCancellationIsHonoured() = runBlocking {
        for (phone in listOf(player().apply { locked = true }, player().apply { closed = "Private" },
            player().apply { pack = "example.other" }, player().apply { partial = true },
            player().apply { isBrowser = true }, player().apply { dialog = listOf("Allow?") })) {
            assertEquals(SpotifyPlayback.UNKNOWN, phone.spotifyPlayback(query) { true })
            assertEquals(0, phone.reads)
        }
        val phone = player()
        assertNull(withTimeoutOrNull(70) { phone.spotifyPlayback(query) { false } })
        assertTrue(phone.reads <= 1)
    }
}
