package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class RadioMixTest {
    private val phone = FakePhone(emptyList(), "Spotify", "com.spotify.music")
    private val pilot = Pilot(phone, phone, { null }, { null }, { false }, {})
    private val mix = Step("do" to "app", "kind" to "play", "query" to "Daily Mix 1", "player" to "spotify")

    @Test fun aGenericRadioRequestIsNotATitle() = runBlocking {
        for (words in listOf("Play just a radio", "Just play any radio station", "Play a music mix", "Play some radio on Spotify.")) {
            phone.served.clear()
            pilot.run(words)
            assertEquals(words, listOf(mix), phone.served)
            assertTrue(phone.did.isEmpty())
        }
    }

    @Test fun aNamedOrQuotedStationStaysLiteral() = runBlocking {
        for (title in listOf("Morning Radio", "Just a Radio Song", "\"Just a Radio\"", "Radio Station Blues")) {
            phone.served.clear()
            pilot.run("Play $title on Spotify")
            assertEquals(title, title.trim('"'), phone.served.single().string("query"))
        }
    }

    @Test fun noPlayerSwitchOrDroppedQualifier() = runBlocking {
        phone.pack = "example.other"
        for (words in listOf("Play any mix", "Play a radio on Apple Music", "Play any radio on my speaker",
            "Don't play any mix on Spotify", "Play any mix on Spotify then pause", "Should I play any mix on Spotify?")) {
            pilot.run(words)
            assertFalse(words, mix in phone.served)
        }
        phone.served.clear()
        pilot.run("Play any mix on Spotify")
        assertEquals(listOf(mix), phone.served)
    }

    @Test fun itIsDoneOnlyWhenThePlayerShowsThatMix() = runBlocking {
        for ((source, status) in listOf("Daily Mix 1" to Status.DONE, "Daily Mix 2" to Status.UNPROVEN)) {
            val rows = listOf(Row(1, Kind.TEXT, "Playing from playlist $source"), Row(2, Kind.BUTTON, "Pause"))
            val phone = object : FakePhone(rows, "Spotify", "com.spotify.music") { override fun musicActive() = true }
            assertEquals(source, status, Pilot(phone, phone, { null }, { null }, { false }, {}).run("Play any mix").status)
            assertEquals(source, listOf(mix), phone.served)
        }
    }

    @Test fun noSecondTryWhenThePlayerOnlyShowsResults() = runBlocking {
        phone.onServe = { throw Unsure("Only search results.") }
        assertEquals(Status.UNPROVEN, pilot.run("Play just a radio").status)
        assertEquals(listOf(mix), phone.served)
        assertTrue(phone.did.isEmpty())
    }
}
