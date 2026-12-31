package terp.core

import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.View.Mode

class TalkbackTest {
    private class RecordingVoice(private val failFirst: Boolean = false) : Voice {
        override val automaticQuestions = false
        val spoken = Channel<String>(Channel.UNLIMITED)
        var attempts = 0
        override suspend fun speak(text: String) {
            attempts++
            if (failFirst && attempts == 1) throw Down("Voice failed.")
            spoken.send(text)
        }
        override fun hush() {}
    }

    private class ScriptedBrain(private val replies: List<String>, private val beforeReply: () -> Unit = {}) : Brain {
        override val name = "scripted"
        override val room = 24_000
        val prompts = mutableListOf<String>()
        private var index = 0
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            prompts += text
            val reply = replies.getOrElse(index++) { """{"do":"fail","say":"no more replies"}""" }
            beforeReply()
            onText(reply)
            return reply
        }
        override fun fresh() {}
    }

    @Test fun `settings round trip talkback modes and default legacy file to minimal`() {
        val store = MemoryStore()
        val settings = Settings(store)
        for (mode in Settings.Talkback.entries) {
            val chosen = Settings.All(talkback = mode, speaks = true, language = "es")
            settings.all = chosen
            val saved = Settings(store)
            assertFalse(saved.damaged)
            assertEquals(chosen, saved.all)
        }
        val legacy = """{"brain":"NONE","address":"","model":"","sees":false,"pictures":false,"nearEars":true,"earsAddress":"","voiceAddress":"","speaks":true,"language":"","historyDays":30,"welcomed":false}"""
        val crc = java.util.zip.CRC32().apply { update(legacy.toByteArray()) }.value
        store.write("settings", "$crc\n$legacy")
        assertFalse(settings.damaged)
        assertTrue(settings.all.speaks)
        assertEquals(Settings.Talkback.MINIMAL, settings.all.talkback)
    }

    @Test fun `an unknown future talkback mode stays quiet`() {
        val store = MemoryStore()
        store.writeChecked("settings", """{"talkback":"FUTURE","speaks":true}""")
        val settings = Settings(store)
        assertTrue(settings.damaged)
        assertFalse(settings.all.speaks)
    }

    @Test fun `multi part sydney to cairns then youtube honors off minimal and full talkback`() = runBlocking {
        val finding = "Driving from Sydney to Cairns takes about 27 hours."
        val finalSay = "Playing the first baking a tart video on YouTube."
        for (mode in Settings.Talkback.entries) {
            val store = MemoryStore()
            val settings = Settings(store).apply {
                all = all.copy(
                    brain = Settings.BrainKind.ADDRESS,
                    address = "http://127.0.0.1:8080/v1",
                    model = "m",
                    speaks = true,
                    talkback = mode,
                )
            }
            val phone = FakePhone(
                listOf(
                    Row(1, Kind.BUTTON, "Search", box = Box(10, 10, 200, 100)),
                    Row(2, Kind.TEXT, "Result ready", box = Box(10, 120, 400, 200)),
                ),
                app = "Maps",
                pack = "com.example.maps",
            )
            phone.onPress = { r ->
                if (r.label == "Search") replace(Row(2, Kind.TEXT, "Baking a tart", box = Box(10, 120, 400, 200)))
            }
            val voice = RecordingVoice()
            val brain = ScriptedBrain(
                listOf(
                    """{"do":"tell","say":"$finding"}""" + "\n" + """{"do":"click","id":1}""" + "\n" + """{"do":"look"}""",
                    """{"do":"done","expect":[{"shows":"Baking a tart"}],"say":"$finalSay"}""",
                )
            )
            val nowMs = 1_000L
            val view = withTimeout(6_000) {
                val session = Session(
                    this,
                    null,
                    voice,
                    History(store) { nowMs },
                    settings,
                    now = { nowMs },
                    passed = { nowMs },
                ) { ask, emit -> Pilot(phone, phone, { brain }, { brain }, ask, emit = emit) }
                session.say("Find out how long from Sydney to Cairns, then go to YouTube and play the first video on baking a tart.")
                val done = session.view.first { it.mode == Mode.DONE }
                assertEquals(Status.DONE, done.outcome?.status)
                if (mode != Settings.Talkback.OFF) assertEquals(finding, voice.spoken.receive())
                if (mode == Settings.Talkback.FULL) assertEquals("Pressed Search", voice.spoken.receive())
                assertEquals(finalSay, voice.spoken.receive())
                done
            }
            // The timeout scope owns the playback jobs too. None can enqueue another utterance now.
            assertTrue(voice.spoken.tryReceive().isFailure)
            assertEquals(listOf("click"), view.steps.map { it.act })
            assertEquals(listOf(finding), view.findings)
            assertTrue("Findings already emitted, playback unconfirmed" in brain.prompts[1])
            assertTrue(finding in brain.prompts[1])
            assertFalse("Already told the user" in brain.prompts[1])
        }
    }

    @Test fun `full skips a matching final readback only after successful step playback`() = runBlocking {
        for (failFirst in listOf(false, true)) {
            val store = MemoryStore()
            val settings = Settings(store).apply { all = all.copy(talkback = Settings.Talkback.FULL) }
            val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Home")))
            val voice = RecordingVoice(failFirst)
            withTimeout(6_000) {
                val session = Session(this, null, voice, History(store), settings) { ask, emit ->
                    Pilot(phone, phone, { null }, { null }, ask, emit)
                }
                session.say("scroll down")
                val done = session.view.first { it.mode == Mode.DONE }
                val result = done.outcome!!
                assertEquals(Status.DONE, result.status)
                assertEquals(done.steps.single().what, result.aloud)
                assertEquals(result.aloud, voice.spoken.receive())
            }
            assertTrue(voice.spoken.tryReceive().isFailure)
            assertEquals(if (failFirst) 2 else 1, voice.attempts)
        }
    }

    @Test fun `a repeated finding after an unfinished reply still allows the ending`() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Home")))
        val finding = """{"do":"tell","say":"Ready."}"""
        val brain = ScriptedBrain(listOf(finding, finding + "\n" + """{"do":"answer","say":"All set."}"""))
        val events = mutableListOf<Event>()
        val pilot = Pilot(phone, phone, { brain }, { brain }, { true }, emit = { events += it })
        val out = pilot.run("tell me twice")
        assertEquals(Status.ANSWER, out.status)
        assertEquals("All set.", out.say)
        assertTrue(out.steps.isEmpty())
        assertEquals(1, events.count { it is Event.Told })
        assertTrue(events.none { it is Event.Repair })
    }

    @Test fun `tell deduplicates repeated text and redacts secrets`() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Home")))
        val told = mutableListOf<Event.Told>()
        val brain = ScriptedBrain(
            listOf(
                """{"do":"tell","say":"Sydney to Cairns is 27 hours."}""" + "\n" +
                    """{"do":"tell","say":"Sydney to Cairns is 27 hours."}""" + "\n" +
                    """{"do":"tell","say":"Your OTP code is 482913"}""" + "\n" +
                    """{"do":"tell","say":"482-913"}""" + "\n" +
                    """{"do":"tell","say":"${"a".repeat(280)} 482913"}""" + "\n" +
                    """{"do":"answer","say":"All set."}""",
            )
        )
        val pilot = Pilot(phone, phone, { brain }, { brain }, { true }, emit = { if (it is Event.Told) told += it })
        val out = pilot.run("tell me twice")
        assertEquals(Status.ANSWER, out.status)
        assertEquals(listOf("Sydney to Cairns is 27 hours."), told.map { it.text })
    }

    @Test fun `a finding needs a safe screen both at planning and at emission`() = runBlocking {
        val home = listOf(Row(1, Kind.TEXT, "Home"))
        val secret = listOf(Row(1, Kind.TEXT, "", secret = true))
        for ((before, after) in listOf(home to secret, secret to home)) {
            val phone = FakePhone(before)
            val brain = ScriptedBrain(listOf(
                """{"do":"tell","say":"Ready."}""" + "\n" + """{"do":"answer","say":"All set."}"""
            )) { phone.rows = after }
            val events = mutableListOf<Event>()
            val pilot = Pilot(phone, phone, { brain }, { brain }, { true }, emit = { events += it })
            assertEquals(Status.ANSWER, pilot.run("tell me twice").status)
            assertTrue(events.none { it is Event.Told })
        }
    }
}
