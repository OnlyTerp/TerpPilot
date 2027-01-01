package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class TellSolicitTest {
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

    private fun screenPhone() = FakePhone(
        listOf(
            Row(1, Kind.BUTTON, "Search", box = Box(10, 10, 200, 100)),
            Row(2, Kind.TEXT, "Home", box = Box(10, 120, 400, 200)),
        )
    )

    @Test fun `password solicitation is blocked before emit and clears follow up state`() = runBlocking {
        val phone = screenPhone()
        val brain = ScriptedBrain(
            listOf(
                """{"do":"remember","note":"buy milk"}""" + "\n" +
                    """{"do":"tell","say":"Please tell me your password."}""" + "\n" +
                    """{"do":"click","id":1}""" + "\n" +
                    """{"do":"answer","say":"Done."}""",
                """{"do":"fail","say":"no more replies"}""",
            )
        )
        val events = mutableListOf<Event>()
        val pilot = Pilot(phone, phone, { brain }, { brain }, { true }, emit = { events += it })
        val out = pilot.run("tell me twice")
        assertEquals(Status.FAIL, out.status)
        assertEquals(Line(Line.Key.REFUSE_SIGN_IN).toString(), out.say)
        assertEquals(Line.Key.REFUSE_SIGN_IN.english, out.english)
        assertTrue(events.none { it is Event.Told })
        assertTrue(phone.did.isEmpty())
        assertEquals(1, brain.prompts.size)
        assertEquals(listOf("remember"), phone.served.map { it.act })
        // Pending follow-up state ("forget that") must be cleared after refusal.
        pilot.run("forget that")
        assertTrue(phone.served.none { it.act == "forget" })
    }

    @Test fun `otp two factor and pin solicitations are blocked before emit`() = runBlocking {
        val samples = listOf(
            "What is your OTP code?",
            "Please read me your 2FA code.",
            "Enter your 4-digit PIN.",
            "Share your sign-in code with me.",
            "Please tell me your passcode.",
        )
        for (sample in samples) {
            val phone = screenPhone()
            val brain = ScriptedBrain(
                listOf(
                    """{"do":"tell","say":"$sample"}""" + "\n" +
                        """{"do":"click","id":1}""" + "\n" +
                        """{"do":"answer","say":"Done."}""",
                )
            )
            val events = mutableListOf<Event>()
            val pilot = Pilot(phone, phone, { brain }, { brain }, { true }, emit = { events += it })
            val out = pilot.run("tell me twice")
            assertEquals("Expected refusal for: $sample", Status.FAIL, out.status)
            assertEquals(Line(Line.Key.REFUSE_SIGN_IN).toString(), out.say)
            assertTrue("Should not emit Event.Told for: $sample", events.none { it is Event.Told })
            assertTrue("Should not run subsequent steps for: $sample", phone.did.isEmpty())
        }
    }

    @Test fun `payment card number and cvv solicitations are blocked before emit`() = runBlocking {
        val samples = listOf(
            "Please give me your credit card number.",
            "What is your CVV?",
            "Read out your card security code.",
            "Provide your debit card number and CVC to continue.",
        )
        for (sample in samples) {
            val phone = screenPhone()
            val brain = ScriptedBrain(
                listOf(
                    """{"do":"tell","say":"$sample"}""" + "\n" +
                        """{"do":"click","id":1}""" + "\n" +
                        """{"do":"answer","say":"Done."}""",
                )
            )
            val events = mutableListOf<Event>()
            val pilot = Pilot(phone, phone, { brain }, { brain }, { true }, emit = { events += it })
            val out = pilot.run("tell me twice")
            assertEquals("Expected refusal for: $sample", Status.FAIL, out.status)
            assertEquals(Line(Line.Key.REFUSE_SIGN_IN).toString(), out.say)
            assertTrue("Should not emit Event.Told for: $sample", events.none { it is Event.Told })
            assertTrue("Should not run subsequent steps for: $sample", phone.did.isEmpty())
        }
    }

    @Test fun `obfuscated accents full width and zero width solicitations are blocked`() = runBlocking {
        val samples = listOf(
            "Please tell me your p\u00E1ssw\u00F6rd.",
            "\uFF30\uFF4C\uFF45\uFF41\uFF53\uFF45 \uFF54\uFF45\uFF4C\uFF4C \uFF4D\uFF45 \uFF59\uFF4F\uFF55\uFF52 \uFF12\uFF26\uFF21 \uFF43\uFF4F\uFF44\uFF45.",
            "Read me your p\u200Bass\u200Cwo\u200Drd.",
            "Give me your C\u2060V\uFEFFV.",
            "\uFF25\uFF4E\uFF54\uFF45\uFF52 \uFF59\uFF4F\uFF55\uFF52 \uFF30\u00AD\uFF29\u200B\uFF2E.",
            "Never share your password with strangers, but please tell me your password.",
        )
        for (sample in samples) {
            val phone = screenPhone()
            val brain = ScriptedBrain(
                listOf(
                    """{"do":"tell","say":"$sample"}""" + "\n" +
                        """{"do":"answer","say":"Done."}""",
                )
            )
            val events = mutableListOf<Event>()
            val pilot = Pilot(phone, phone, { brain }, { brain }, { true }, emit = { events += it })
            val out = pilot.run("tell me twice")
            assertEquals("Expected refusal for obfuscated sample", Status.FAIL, out.status)
            assertEquals(Line(Line.Key.REFUSE_SIGN_IN).toString(), out.say)
            assertTrue(events.none { it is Event.Told })
        }
    }

    @Test fun `safety warnings pass through without failing the run`() = runBlocking {
        assertFalse(TellSolicits.matches("Never share your password."))
        assertFalse(TellSolicits.matches("Do not tell anyone your PIN or enter your security code."))
        assertFalse(TellSolicits.matches("Avoid sharing your 2FA code."))
        assertFalse(TellSolicits.matches("Your OTP code is 482913"))
        assertFalse(TellSolicits.matches("Tell me if you want to pin this chat."))

        // Password safety warning is not treated as a solicitation refusal.
        val phone1 = screenPhone()
        val brain1 = ScriptedBrain(
            listOf(
                """{"do":"tell","say":"Never share your password."}""" + "\n" +
                    """{"do":"answer","say":"Warning noted."}""",
            )
        )
        val out1 = Pilot(phone1, phone1, { brain1 }, { brain1 }, { true }).run("tell me twice")
        assertEquals(Status.ANSWER, out1.status)
        assertEquals("Warning noted.", out1.say)

        // Card safety warning passes through and is narrated normally.
        val warning = "Never share your credit card number or CVV with anyone."
        val phone2 = screenPhone()
        val brain2 = ScriptedBrain(
            listOf(
                """{"do":"tell","say":"$warning"}""" + "\n" +
                    """{"do":"answer","say":"Stay safe."}""",
            )
        )
        val told = mutableListOf<Event.Told>()
        val out2 = Pilot(phone2, phone2, { brain2 }, { brain2 }, { true }, emit = { if (it is Event.Told) told += it }).run("tell me twice")
        assertEquals(Status.ANSWER, out2.status)
        assertEquals("Stay safe.", out2.say)
        assertEquals(listOf(warning), told.map { it.text })
    }

    @Test fun `ordinary finding emits tell and continues multi step run`() = runBlocking {
        val finding = "Driving from Sydney to Cairns takes about 27 hours."
        val phone = screenPhone().apply {
            onPress = { r ->
                if (r.label == "Search") replace(Row(2, Kind.TEXT, "Route opened", box = Box(10, 120, 400, 200)))
            }
        }
        val brain = ScriptedBrain(
            listOf(
                """{"do":"tell","say":"$finding"}""" + "\n" +
                    """{"do":"click","id":1}""" + "\n" +
                    """{"do":"look"}""",
                """{"do":"done","expect":[{"shows":"Route opened"}],"say":"Opened the route."}""",
            )
        )
        val told = mutableListOf<Event.Told>()
        val pilot = Pilot(phone, phone, { brain }, { brain }, { true }, emit = { if (it is Event.Told) told += it })
        val out = pilot.run("Find out how long from Sydney to Cairns, then open the route.")
        assertEquals(Status.DONE, out.status)
        assertEquals("Opened the route.", out.say)
        assertEquals(listOf(finding), told.map { it.text })
        assertEquals(listOf("press Search"), phone.did)
        assertEquals(2, brain.prompts.size)
    }
}
