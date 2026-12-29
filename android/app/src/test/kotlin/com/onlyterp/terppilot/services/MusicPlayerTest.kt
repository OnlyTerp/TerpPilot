package com.onlyterp.terppilot.services

import org.junit.Assert.*
import org.junit.Test
import terp.core.Move
import terp.core.Reflexes

class MusicPlayerTest {
    @Test fun namedTitleInSpotifyDoesNotNeedAnAndroidDefault() {
        val step = (Reflexes.read("Play Morning Radio", null, emptyList()) as Move.Do).steps.single()
        assertEquals("Morning Radio", step.string("query"))
        assertEquals("spotify", musicPlayer(step.string("player"), "com.spotify.music"))
    }

    @Test fun sameWindowHandoffsDoNotRequireThePlayerOrMapToRestart() {
        val map = "com.google.android.apps.maps"
        val view = android.content.Intent.ACTION_VIEW
        val url = "https://www.google.com/maps/dir/?api=1&destination=City"
        assertTrue(inPlaceRequest(android.provider.MediaStore.INTENT_ACTION_MEDIA_PLAY_FROM_SEARCH, "com.spotify.music", null))
        assertTrue(inPlaceRequest(view, map, url))
        assertFalse(inPlaceRequest(view, "other.app", url))
        assertFalse(inPlaceRequest(view, map, "geo:0,0?q=City"))
        assertFalse(inPlaceRequest(android.content.Intent.ACTION_SEARCH, map, url))
        assertFalse(inPlaceRequest(android.content.Intent.ACTION_SENDTO, "messages", null))
    }

    @Test fun onlyKnownPackagesFillInAnOmittedPlayer() {
        assertEquals("youtube music", musicPlayer("", "com.google.android.apps.youtube.music"))
        assertEquals("apple music", musicPlayer("", "com.apple.android.music"))
        for (pack in listOf(null, "com.spotify.music.other", "Spotify", "com.android.launcher"))
            assertEquals("", musicPlayer("", pack))
        for (explicit in listOf("apple music", "the music app", "unknown", null))
            assertEquals(explicit, musicPlayer(explicit, "com.spotify.music"))
    }
}
