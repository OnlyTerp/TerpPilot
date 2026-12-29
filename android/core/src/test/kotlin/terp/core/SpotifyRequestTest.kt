package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class SpotifyRequestTest {
    private val long = "Open Spotify, play the first playlist presented to me on the outside speaker called the Den."
    private val asked = "Play this on the Den speaker"
    private fun picker(name: String = "Den +1", active: Boolean = false) = listOf(
        Row(1, Kind.TEXT, "Connect"), Row(2, Kind.ROW, "This phone", selected = !active),
        Row(3, Kind.ROW, "Shield living room, Google Cast"), Row(4, Kind.ROW, name, selected = active),
        Row(5, Kind.BUTTON, "Pause"))
    private val phone = object : FakePhone(picker(), "Spotify", SpotifyRequest.PACKAGE) {
        var memories = listOf<String>()
        override fun savedNotes() = memories
    }
    private fun page() = Seen.read(phone, 1080, 1920)
    private class Model(vararg val turns: String) : Brain {
        override val name = "Local"
        override val room = 9000
        val requests = mutableListOf<String>()
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            requests += text
            return turns.getOrElse(requests.lastIndex) { turns.last() }.also(onText)
        }
    }
    private val finish = """{"do":"done","say":"Done","expect":[{"text":"Pause"}]}"""
    private fun pilot(model: Brain? = null, approve: suspend (Event.Hold) -> Boolean = { false }) =
        Pilot(phone, phone, { model }, { null }, approve)

    @Test fun askOnceForAnUnnamedPlaylistAndUseTheSpokenTitle() = runBlocking {
        val model = Model(finish)
        val driver = pilot(model)
        for (request in listOf("Play the playlist", "Please play my playlist on Spotify", "Play a playlist")) {
            val result = driver.run(request)
            assertEquals(request, Status.ASK, result.status)
            assertTrue(result.say.contains("playlist"))
            assertTrue(phone.served.isEmpty() && phone.did.isEmpty())
        }
        driver.run("It's called Morning Focus", replyTo = "Play a playlist")
        assertEquals(Step("do" to "app", "kind" to "play", "query" to "Morning Focus",
            "player" to "spotify"), phone.served.single())
        assertTrue(model.requests.isEmpty())
    }

    @Test fun cancellingPlaylistSelectionNeverStartsAudioAndQuotedTitlesStayLiteral() = runBlocking {
        val driver = pilot()
        val request = "Play the playlist on Spotify"
        assertEquals(Status.ASK, driver.run(request).status)
        driver.run("cancel", replyTo = request)
        assertTrue(phone.served.isEmpty() && phone.did.isEmpty())
        driver.run("Play “The Playlist” on Spotify")
        assertEquals("The Playlist", phone.served.single().string("query"))
    }

    @Test fun stopThePodcastUsesPauseAndPlainStopStillCancels() = runBlocking {
        val model = Model(finish)
        val driver = pilot(model)
        phone.onServe = { "Paused." }
        for (request in listOf("Stop the podcast", "Stop my podcast", "Stop this song")) {
            phone.served.clear()
            assertEquals(request, Status.DONE, driver.run(request).status)
            assertEquals(listOf(Step("do" to "phone", "act" to "pause")), phone.served)
        }
        phone.served.clear()
        assertEquals(Status.STOPPED, driver.run("Stop").status)
        assertTrue(phone.served.isEmpty() && phone.did.isEmpty() && model.requests.isEmpty())
        assertNull(Reflexes.read("Stop the video", null, emptyList()))
        assertNull(Reflexes.read("Stop this podcast?", null, emptyList()))
    }

    private val library = listOf(Row(1, Kind.ROW, "Morning Focus, Playlist"),
        Row(2, Kind.ROW, "Evening Mix, Playlist"), Row(3, Kind.BUTTON, "Play"))
    private val detail = listOf(Row(10, Kind.TEXT, "Morning Focus"), Row(11, Kind.TEXT, "Playlist · 12 songs"),
        Row(12, Kind.BUTTON, "Play"))
    private val running = listOf(Row(13, Kind.BUTTON, "Pause"), Row(14, Kind.TEXT, "Playing from playlist Morning Focus"))

    @Test fun namedPlaylistCanOpenAndPlayLocallyAndNeedsEvidence() = runBlocking {
        val model = Model("""{"do":"phone","act":"play"}""")
        phone.rows = library
        phone.title = "Your Library"
        phone.onPress = { row ->
            when (row.id) {
                1 -> { key++; title = "Morning Focus"; rows = detail }
                12 -> rows = running
                else -> error("Unexpected tap")
            }
        }
        val app = pilot(model)
        val result = app.run("Play the Morning Focus playlist")
        assertEquals(listOf("press Morning Focus, Playlist", "press Play"), phone.did)
        assertEquals(result.say, Status.DONE, result.status)
        assertTrue(phone.served.isEmpty() && model.requests.isEmpty())
        phone.did.clear()
        assertEquals(Status.DONE, app.run("Play playlist called Morning Focus on Spotify").status)
        assertTrue(phone.did.isEmpty() && phone.served.isEmpty())
    }

    @Test fun playlistDoesNotResumeAnotherTrackOrGuessBetweenDuplicateRows() = runBlocking {
        phone.title = "Your Library"
        val brain = Model("""{"do":"phone","act":"play"}""")
        val app = pilot(brain)
        phone.rows = library + library.first().copy(id = 4)
        assertEquals(Status.ASK, app.run("Play my Morning Focus playlist").status)
        phone.rows = library + Row(5, Kind.TEXT, "Paused: Evening Mix")
        phone.onPress = { row ->
            assertEquals(1, row.id)
            title = "Evening Mix"
            rows = listOf(Row(10, Kind.TEXT, "Evening Mix"), detail[1], detail[2])
        }
        assertEquals(Status.UNPROVEN, app.run("Play playlist Morning Focus").status)
        assertEquals(listOf("press Morning Focus, Playlist"), phone.did)
        assertTrue(phone.served.isEmpty() && brain.requests.isEmpty())
    }

    @Test fun genericPlayNeverProvesTheRequestedPlaylist() = runBlocking {
        phone.title = "Morning Focus"
        phone.rows = detail
        phone.onPress = { rows = listOf(Row(20, Kind.BUTTON, "Pause"), Row(21, Kind.TEXT, "Playing from playlist Evening Mix")) }
        val result = pilot().run("Play my Morning Focus playlist")
        assertEquals(listOf("press Play"), phone.did)
        assertEquals(Status.UNPROVEN, result.status)
        assertTrue(phone.served.isEmpty())
    }

    @Test fun playlistChecksTheFreshScreenAndLeavesAmbiguousPlayersAlone() = runBlocking {
        for (extra in listOf(Row(16, Kind.BUTTON, "Play"), Row(16, Kind.TEXT, "Paused: Morning News"),
            Row(16, Kind.TEXT, "Now playing, Evening Mix"), Row(16, Kind.TEXT, "Web page", web = true))) {
            phone.title = "Morning Focus"
            phone.rows = detail + extra
            assertNotEquals(Status.DONE, pilot().run("Play the Morning Focus playlist").status)
            assertTrue(phone.did.isEmpty() && phone.served.isEmpty())
        }
        phone.title = "Your Library"
        phone.rows = library
        val runner = Pilot(phone, phone, { null }, { null }, { false }, { event ->
            if (event is Event.Touch) phone.rows = library + library.first().copy(id = 9)
        })
        assertEquals(Status.UNPROVEN, runner.run("Play the Morning Focus playlist").status)
        assertTrue(phone.did.isEmpty() && phone.served.isEmpty())
    }

    @Test fun namedPlaylistKeepsCompoundCommandsAndOtherPlayersOut() {
        for (request in listOf(long, "play my most played playlist this year", "Play the first playlist",
            "Play a random playlist", "Play my playlist on the Den speaker", "Play playlist Morning Focus via the Den",
            "Play playlist Morning Focus then stop", "Play playlist Morning Focus and open Notes",
            "Play my Morning Focus playlist in Apple Music", "Play “The Playlist” on Spotify", "Don't play my Morning Focus playlist")) {
            assertNull(request, SpotifyRequest.namedPlaylist(request))
        }
        assertNotNull(SpotifyRequest.namedPlaylist("Open up Spotify, then play my Morning Focus playlist."))
    }

    @Test fun absentPlaylistSearchesSpotifyOnceAndDoesNotPressPlayTwice() = runBlocking {
        phone.title = "Spotify"
        phone.rows = listOf(Row(1, Kind.BUTTON, "Play"))
        phone.onServe = { step ->
            assertEquals(Step("do" to "go", "url" to "https://open.spotify.com/search/Morning%20Focus"), step)
            rows = listOf(Row(4, Kind.BUTTON, "Play playlist Morning Focus"))
            "Search opened"
        }
        phone.onPress = { row ->
            assertEquals(4, row.id)
            title = "Morning Focus"
            rows = detail
        }
        val request = "Play playlist named Morning Focus on Spotify"
        assertEquals(Status.DECLINED, pilot().run(request).status)
        assertTrue(phone.served.isEmpty() && phone.did.isEmpty())
        val approvals = mutableListOf<Event.Hold>()
        val result = pilot { approvals += it; true }.run(request)
        assertEquals(1, approvals.size)
        assertEquals(Status.UNPROVEN, result.status)
        assertEquals(1, phone.served.size)
        assertEquals(listOf("press Play playlist Morning Focus"), phone.did)
    }

    @Test fun anotherPlayerDoesNotHandOverToSpotify() = runBlocking {
        phone.pack = "com.google.android.apps.youtube.music"
        phone.app = "YouTube Music"
        phone.installed = listOf(AppInfo(phone.app, phone.pack), AppInfo("Spotify", SpotifyRequest.PACKAGE))
        phone.title = "Your Library"
        phone.rows = library
        val result = pilot { true }.run("Play the Morning Focus playlist")
        assertTrue(phone.did.isEmpty())
        assertEquals(result.say, 1, phone.served.size)
        val step = phone.served.single()
        assertEquals("play", step.string("kind"))
        assertEquals("", step.string("player"))
    }

    @Test fun noTitleGuessFromAPlayerOrAnIncompletePage() = runBlocking {
        phone.title = "Spotify"
        phone.rows = detail + Row(20, Kind.TEXT, "Evening Mix")
        assertEquals(Status.UNPROVEN, pilot().run("Play my Morning Focus playlist").status)
        phone.isBrowser = true
        phone.rows = running
        assertNotEquals(Status.DONE, pilot().run("Play my Morning Focus playlist").status)
        phone.isBrowser = false
        phone.partial = true
        phone.rows = library
        assertNotEquals(Status.DONE, pilot().run("Play my Morning Focus playlist").status)
        phone.partial = false
        phone.rows = listOf(Row(1, Kind.BUTTON, "Pause"), Row(2, Kind.ROW, "Playing from playlist Morning Focus"))
        assertNotEquals(Status.DONE, pilot().run("Play my Morning Focus playlist").status)
        assertTrue(phone.did.isEmpty() && phone.served.isEmpty())
    }

    @Test fun rankedPlaylistNeedsANameNotRepeatedScreenSteps() = runBlocking {
        val words = "Open Spotify and play my most played playlist this year"
        val model = Model(finish)
        val app = pilot(model)
        val asked = app.run(words)
        assertEquals(Status.ASK, asked.status)
        assertTrue(asked.say.contains("playlist"))
        assertTrue(model.requests.isEmpty())
        assertTrue(phone.served.isEmpty() && phone.did.isEmpty())
        app.run("It's called Morning Radio", replyTo = words)
        assertEquals(Step("do" to "app", "kind" to "play", "query" to "Morning Radio",
            "player" to "spotify"), phone.served.single())
    }

    @Test fun openSpotifyOnceAndAskForTheTitle() = runBlocking {
        phone.pack = "example.other"
        phone.app = "Notes"
        val result = pilot().run("Open up Spotify, then play my most listened to playlist this year.")
        assertEquals(Status.ASK, result.status)
        assertEquals(listOf("open Spotify"), phone.did)
        assertTrue(phone.served.isEmpty())
    }

    @Test fun titlePromptDoesNotTurnCancelIntoMusic() = runBlocking {
        val words = "Play my most played playlist on Spotify"
        val app = pilot()
        assertEquals(Status.ASK, app.run(words).status)
        app.run("cancel", replyTo = words)
        assertTrue(phone.served.isEmpty())
        assertTrue(phone.did.isEmpty())
    }

    @Test fun targetIsIndependentOfTheRequestLengthAndFiller() {
        for (words in listOf(long, asked, "Play it outside in the den speaker", "play it on the den",
            "play it outside at the den in the den speaker", "play it over the outside speaker named DEN", "Can you play the playlist on speaker called Den")) {
            assertEquals(words, "den", SpotifyRequest.read(words)?.target)
        }
        assertEquals("den +1", SpotifyRequest.read("play it on the Den plus one")?.target)
        for (words in listOf("type play it on the Den speaker", "don't play this on the den", "what is playing on the den speaker?",
                "play it on den or kitchen", "play it on Spotify", "remember that my patio speaker is called DEN")) {
            assertNull(words, SpotifyRequest.read(words))
        }
    }

    @Test fun openerAndCorrectionCanTransferWithoutAModel() = runBlocking {
        phone.rows = listOf(Row(1, Kind.BUTTON, "Devices available"), Row(5, Kind.BUTTON, "Pause"))
        phone.onPress = { row -> rows = if (row.id == 1) picker("Den +1, Speaker group") else picker("Den +1", active = true) }
        val request = pilot { true }
        val first = request.run("play it on my patio speaker")
        assertEquals(Status.ASK, first.status)
        val reply = request.run("It’s called the DEN speaker", replyTo = "play it on my patio speaker")
        assertEquals(reply.say, Status.DONE, reply.status)
        assertTrue("+1" in reply.say)
        assertEquals(listOf("press Devices available", "press Den +1, Speaker group"), phone.did)
    }

    @Test fun contradictoryAliasesDoNotSelectEitherSpeaker() = runBlocking {
        phone.memories = listOf("My patio speaker is called Den", "My patio speaker is called Kitchen")
        val result = pilot().run("play this on my patio speaker")
        assertEquals(Status.ASK, result.status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun activePhoneAndAvailableGroupAreNotSuccess() = runBlocking {
        val job = SpotifyRequest.read(asked)!!
        assertFalse(job.verified(page()))
        assertTrue(job.choose(page())!!.group)
        val result = pilot { q -> assertTrue(q.question, "Den +1" in q.question); false }.run(asked)
        assertEquals(Status.DECLINED, result.status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun offlineAliasPrefersAnExactSingleSpeakerAndVerifiesIt() = runBlocking {
        phone.memories = listOf("My patio speaker is called Den")
        phone.rows = picker() + Row(6, Kind.ROW, "Den")
        phone.onPress = { row -> rows = picker("Den", active = true); assertEquals(6, row.id) }
        val r = pilot().run("play this over the patio speaker")
        assertEquals(r.say, Status.DONE, r.status)
        assertEquals(listOf("press Den"), phone.did)
        assertFalse(r.usedModel)
    }

    @Test fun approvedGroupNeedsVisibleConfirmationAndNeverRepeats() = runBlocking {
        var approvals = 0
        val result = pilot { approvals++; true }.run(asked)
        assertEquals(Status.UNPROVEN, result.status)
        assertEquals(1, approvals)
        assertEquals(listOf("press Den +1"), phone.did)
    }

    @Test fun noGuessOnDuplicateOrStaleChoices() = runBlocking {
        phone.rows = picker("Den") + Row(18, Kind.ROW, "Den")
        assertEquals(Status.ASK, pilot().run(asked).status)
        phone.rows = picker()
        assertNotEquals(Status.DONE, pilot { phone.rows = picker("Elsewhere"); true }.run(asked).status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun playingOnThisPhoneDoesNotProveEitherPartOfALongerRequest() = runBlocking {
        phone.rows = listOf(Row(1, Kind.BUTTON, "Play"))
        phone.onPress = { rows = listOf(Row(1, Kind.BUTTON, "Pause"), Row(2, Kind.TEXT, "Playing on This phone")) }
        val local = Model("""{"do":"click","id":1}""" + "\n" + finish, finish)
        val result = pilot(local).run(long)
        assertEquals(result.say, Status.UNPROVEN, result.status)
        assertTrue(local.requests.all { "Spotify Connect" in it })
        assertTrue(phone.did.isEmpty())
    }

    @Test fun incompletePlannerCannotClaimSuccessFromTheWrongDevice() = runBlocking {
        phone.rows = listOf(Row(5, Kind.BUTTON, "Pause"), Row(6, Kind.TEXT, "Playing on This phone"))
        val result = pilot(Model(finish)).run(long)
        assertEquals(result.say, Status.UNPROVEN, result.status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun markedPrivatePhoneNeverReachesThePlannerOrPicker() = runBlocking {
        phone.closed = "private"
        val local = Model(finish)
        assertEquals(Status.FAIL, pilot(local).run(asked).status)
        assertTrue(local.requests.isEmpty())
        assertTrue(phone.did.isEmpty())
    }

    @Test fun firstPlaylistPlusApprovedActiveGroupCanFinish() = runBlocking {
        phone.rows = listOf(Row(1, Kind.ROW, "Morning, Playlist"), Row(2, Kind.ROW, "Evening, Playlist"))
        phone.onPress = { row ->
            rows = when (row.id) {
                1 -> listOf(Row(5, Kind.BUTTON, "Pause"), Row(6, Kind.TEXT, "Playing from playlist Morning"),
                    Row(7, Kind.BUTTON, "Connect to a device"))
                7 -> picker()
                4 -> picker(active = true)
                else -> error("Unexpected tap")
            }
        }
        val plan = Model("""{"do":"click","id":1}""" + "\n" + finish,
            """{"do":"click","id":7}""" + "\n" + """{"do":"look"}""")
        val result = pilot(plan) { true }.run(long)
        assertEquals(result.say, Status.DONE, result.status)
        assertEquals(listOf("press Morning, Playlist", "press Connect to a device", "press Den +1"), phone.did)
    }
}
