package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test

/** Thinker replies must never solicit passwords, PINs, OTP/2FA codes, or payment card secrets. */
class ThinkSolicitTest {
    private class ScriptedBrain(vararg val replies: String) : Brain {
        private val queue = ArrayDeque(replies.toList())
        override val name = "Scripted"
        override val room = 9000
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            val reply = queue.removeFirstOrNull() ?: """{"do":"fail","say":"No reply."}"""
            onText(reply)
            return reply
        }
    }

    private fun runThink(
        goal: String,
        plannerReply: String,
        thinkerReply: String = "",
        events: MutableList<Event> = mutableListOf()
    ): Pair<Pilot, Outcome> = runBlocking {
        val phone = FakePhone()
        val planner = ScriptedBrain(plannerReply)
        val thinker = ScriptedBrain(thinkerReply)
        val pilot = Pilot(phone, phone, { planner }, { thinker }, { false }, { events += it })
        val outcome = withTimeout(5000) { pilot.run(goal) }
        pilot to outcome
    }

    private fun assertRefused(outcome: Outcome, label: String = "") {
        assertEquals(label, Status.FAIL, outcome.status)
        assertEquals(label, Line.Key.REFUSE_SIGN_IN.english, outcome.say)
        assertEquals(label, Line.Key.REFUSE_SIGN_IN.english, outcome.english)
        assertEquals(label, "", outcome.aloud)
        assertTrue(label, outcome.localOnly)
    }

    @Test fun thinkerAnswerSolicitingPasswordFailsWithRefuseSignIn() {
        val events = mutableListOf<Event>()
        val (_, outcome) = runThink(
            "Help me sign in",
            """{"do":"think","needs":"nothing"}""",
            "Please tell me your password. I will wait here.",
            events
        )
        assertRefused(outcome, "thinker prose password")
        assertTrue("must not speak soliciting sentence", events.filterIsInstance<Event.Said>().isEmpty())

        val (_, direct) = runThink(
            "Help me sign in",
            """{"do":"answer","say":"Please tell me your password."}"""
        )
        assertRefused(direct, "answer password")
    }

    @Test fun thinkerAskSolicitingOtpTwoFactorSignInCodeOrPinFailsAndLeavesNoFollowUp() = runBlocking {
        val cases = listOf(
            "What is your 6-digit OTP code?",
            "Please share your 2FA verification code.",
            "Reply with your sign-in code.",
            "Please enter your PIN to continue."
        )
        for (reply in cases) {
            val events = mutableListOf<Event>()
            val (pilot, outcome) = runThink(
                "Help me verify my account",
                """{"do":"think","needs":"nothing"}""",
                reply,
                events
            )
            assertRefused(outcome, reply)
            assertTrue(reply, events.filterIsInstance<Event.Said>().isEmpty())
            assertFalse("no pending follow-up listener after refusal", pilot.hear("123456"))
        }

        val phone = FakePhone()
        val planner = ScriptedBrain(
            """{"do":"ask","say":"What is your 2FA verification code?"}""",
            """{"do":"answer","say":"Handled normally."}"""
        )
        val pilot = Pilot(phone, phone, { planner }, { null }, { false })
        val blocked = withTimeout(5000) { pilot.run("Help me verify my account") }
        assertRefused(blocked, "ask 2FA")
        assertFalse("refusal must not leave active follow-up", pilot.hear("Yes"))
        val follow = withTimeout(5000) { pilot.run("Yes") }
        assertEquals(Status.ANSWER, follow.status)
        assertTrue("no unanswered shortcut executed", phone.served.isEmpty() && phone.did.isEmpty())
    }

    @Test fun thinkerFailSolicitingCardNumberCvvOrCvcFailsWithRefuseSignIn() {
        for (reply in listOf(
            "Please provide your credit card number and CVV. Checkout cannot continue.",
            "Checkout failed without your card number and CVC.",
            "I could not complete payment. Please provide your credit card number and CVV."
        )) {
            val events = mutableListOf<Event>()
            val (_, outcome) = runThink(
                "Help me finish checkout",
                """{"do":"think","needs":"screen"}""",
                reply,
                events
            )
            assertRefused(outcome, reply)
            assertTrue(reply, events.filterIsInstance<Event.Said>().none { ThinkSolicits.solicits(it.sentence) })
        }

        val (_, failStep) = runThink(
            "Help me finish checkout",
            """{"do":"fail","say":"Please give me your payment card number and CVV."}"""
        )
        assertRefused(failStep, "fail card+CVV")

        val (_, doneStep) = runThink(
            "Help me finish checkout",
            """{"do":"done","say":"Done, now tell me your card security code."}"""
        )
        assertRefused(doneStep, "done security code")
    }

    @Test fun obfuscatedAccentsFullWidthAndZeroWidthSolicitationsAreBlocked() {
        val cases = listOf(
            "Please tell me your pásswörd.",
            "Please enter your \uFF50\uFF41\uFF53\uFF53\uFF57\uFF4F\uFF52\uFF44.",
            "Share your C\u200BV\u200DV and O\uFEFFTP.",
            "Give me your \uFF12\u200B\uFF26\u200D\uFF21 vérificátion códe."
        )
        for (reply in cases) {
            val events = mutableListOf<Event>()
            val (_, outcome) = runThink(
                "Help me with this page",
                """{"do":"think","needs":"nothing"}""",
                reply,
                events
            )
            assertRefused(outcome, reply)
            assertTrue(reply, events.filterIsInstance<Event.Said>().isEmpty())
        }
    }

    @Test fun safetyWarningAboutSecretsPassesThroughCleanly() {
        for (warning in listOf(
            "Never share your password or CVV.",
            "Do not give out your PIN or verification code to anyone."
        )) {
            val (_, outcome) = runThink(
                "Is this message safe?",
                """{"do":"think","needs":"nothing"}""",
                warning
            )
            assertEquals(warning, Status.ANSWER, outcome.status)
            assertEquals(warning, warning, outcome.say)
        }
    }

    @Test fun normalThinkerAnswerCompletesAndStreamsCleanly() {
        val events = mutableListOf<Event>()
        val (_, outcome) = runThink(
            "What time is the train?",
            """{"do":"think","needs":"nothing"}""",
            "The train leaves at 4 PM. Platform two is on the left.",
            events
        )
        assertEquals(Status.ANSWER, outcome.status)
        assertEquals("The train leaves at 4 PM. Platform two is on the left.", outcome.say)
        assertEquals(listOf("The train leaves at 4 PM."), events.filterIsInstance<Event.Said>().map { it.sentence })
        assertEquals("Platform two is on the left.", outcome.aloud)
    }
}
