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
