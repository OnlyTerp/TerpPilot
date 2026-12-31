package terp.core

import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.View.Mode

class TalkbackTest {
    private class RecordingVoice : Voice {
        override val automaticQuestions = false
        val spoken = mutableListOf<String>()
        override suspend fun speak(text: String) { spoken += text }
        override suspend fun ask(text: String): Boolean { spoken += text; return true }
        override fun hush() {}
    }

    private class ScriptedBrain(private val replies: List<String>) : Brain {
        override val name = "scripted"
        override val room = 24_000
        val prompts = mutableListOf<String>()
        private var index = 0
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            prompts += text
            val reply = replies.getOrElse(index++) { """{"do":"fail","say":"no more replies"}""" }
            onText(reply)
            return reply
        }
        override fun fresh() {}
    }

    @Test fun `settings round trip talkback modes and default legacy file to minimal`() {
        val store = MemoryStore()
        val settings = Settings(store)
        for (mode in Settings.Talkback.entries) {
            settings.all = settings.all.copy(talkback = mode)
            assertEquals(mode, Settings(store).all.talkback)
        }
        val legacy = """{"brain":"NONE","address":"","model":"","sees":false,"pictures":false,"nearEars":true,"earsAddress":"","voiceAddress":"","speaks":true,"language":"","historyDays":30,"welcomed":false}"""
        val crc = java.util.zip.CRC32().apply { update(legacy.toByteArray()) }.value
        store.write("settings", "$crc\n$legacy")
        assertEquals(Settings.Talkback.MINIMAL, Settings(store).all.talkback)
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
            withTimeout(6_000) {
                val session = Session(
                    this,
                    null,
                    voice,
                    History(store) { nowMs },
                    settings,
                    now = { nowMs },
                    passed = { nowMs },
                ) { ask, emit -> Pilot(phone, phone, { brain }, { brain }, ask, emit = emit) }
                try {
                    session.say("Find out how long from Sydney to Cairns, then go to YouTube and play the first video on baking a tart.")
                    session.view.first { it.mode == Mode.DONE }
                    kotlinx.coroutines.delay(150)
                    assertTrue(
                        "Expected Already told the user in turn 2 prompt",
                        brain.prompts.size >= 2 && "Already told the user" in brain.prompts[1]
                    )
                    when (mode) {
                        Settings.Talkback.MINIMAL -> {
                            assertTrue("Expected finding spoken in MINIMAL: ${voice.spoken}", finding in voice.spoken)
                            assertFalse("Did not expect mechanical step spoken in MINIMAL: ${voice.spoken}", voice.spoken.any { it.contains("Pressed Search") })
                            assertTrue("Expected final answer spoken in MINIMAL: ${voice.spoken}", finalSay in voice.spoken)
                            assertTrue(voice.spoken.indexOf(finding) < voice.spoken.indexOf(finalSay))
                        }
                        Settings.Talkback.FULL -> {
                            assertTrue("Expected finding spoken in FULL: ${voice.spoken}", finding in voice.spoken)
                            assertTrue("Expected mechanical step spoken in FULL: ${voice.spoken}", voice.spoken.any { it.contains("Pressed Search") })
                            assertTrue("Expected final answer spoken in FULL: ${voice.spoken}", finalSay in voice.spoken)
                            assertTrue(voice.spoken.indexOf(finding) < voice.spoken.indexOf(finalSay))
                        }
                        Settings.Talkback.OFF -> {
                            assertFalse("Did not expect finding spoken in OFF: ${voice.spoken}", finding in voice.spoken)
                            assertFalse("Did not expect mechanical step spoken in OFF: ${voice.spoken}", voice.spoken.any { it.contains("Pressed Search") })
                            assertTrue("Expected final answer spoken in OFF: ${voice.spoken}", finalSay in voice.spoken)
                        }
                    }
                } finally {
                    session.stop()
                }
            }
        }
    }

    @Test fun `tell deduplicates repeated text and redacts secrets`() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Home")))
        val told = mutableListOf<Event.Told>()
        val brain = ScriptedBrain(
            listOf(
                """{"do":"tell","say":"Sydney to Cairns is 27 hours."}""" + "\n" +
                    """{"do":"tell","say":"Sydney to Cairns is 27 hours."}""" + "\n" +
                    """{"do":"tell","say":"Your OTP code is 482913"}""" + "\n" +
                    """{"do":"answer","say":"All set."}""",
            )
        )
        val pilot = Pilot(phone, phone, { brain }, { brain }, { true }, emit = { if (it is Event.Told) told += it })
        val out = pilot.run("tell me twice")
        assertEquals(Status.ANSWER, out.status)
        assertEquals(listOf("Sydney to Cairns is 27 hours."), told.map { it.text })
    }
}
