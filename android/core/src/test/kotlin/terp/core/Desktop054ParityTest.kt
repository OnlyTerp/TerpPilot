package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import java.math.BigDecimal

class Desktop054ParityTest {
    private class ScriptedBrain(vararg replies: String) : Brain {
        private val queue = ArrayDeque(replies.toList())
        override val name = "Scripted"
        override val room = 9000
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            return queue.removeFirstOrNull() ?: """{"do":"fail","say":"No reply"}"""
        }
    }

    @Test fun refundsAndPayoutsRequireApprovalAndNeverGuessTotal() {
        val refundPage = Seen(
            key = 1, app = "Shop", pack = "example.shop", title = "Order #102",
            url = "https://shop.example/orders/102",
            rows = listOf(
                Row(1, Kind.TEXT, "Total $49.00"),
                Row(2, Kind.BUTTON, "Issue refund")
            ),
            focus = null, selection = null, dialog = null, partial = false,
            width = 1080, height = 2400
        )
        for (label in listOf("Refund", "Issue refund", "Request payout", "Cash out", "Erstattung", "Reembolso", "Remboursement")) {
            assertTrue("Gate should guard $label", Gate.label(label))
            assertTrue("Deeds should flag refund/payout for $label", Deeds.isRefundOrPayout(label))
            val btn = Row(2, Kind.BUTTON, label)
            val facts = Facts.read(Step("do" to "click", "id" to 2), refundPage.copy(rows = listOf(Row(1, Kind.TEXT, "Total $49.00"), btn)), btn)!!
            assertEquals(label, Asked.Deed.PAY, facts.deed)
            assertNull("Never guess total for $label", facts.total)
            assertTrue("Force manual review for $label", Asked.Part.TOTAL in facts.unknown)
            assertFalse("No yes shortcut for $label", facts.yes)
        }
    }

    @Test fun readOnlyRefundAndTransferInfoPagesStayUnblocked() {
        for (label in listOf("Refund policy", "Refunds", "Refund status", "Payout history", "Transfer history", "Transfer limits")) {
            assertFalse("Should not flag $label", Deeds.isRefundOrPayout(label))
            assertFalse("Gate should not block $label", Gate.label(label))
        }
    }

    @Test fun bindingActionsAndLocationPromptRequireGate() {
        for (label in listOf("Void invoice", "Accept offer", "Chargeback", "Unstake", "Use my location",
            "Rechnung stornieren", "Aceptar oferta", "Accepter l'offre", "Aceitar oferta", "Accetta offerta")) {
            assertTrue("Gate should guard $label", Gate.label(label))
        }
    }

    @Test fun desktopBindsButtonsRequireApprovalInCleanScreens() {
        val labels = listOf(
            "Wire now", "Wire transfer", "Stake now", "Mint now", "Tip now", "Redeem now",
            "Bridge now", "Burn tokens", "Execute trade", "Execute payment", "Change plan now",
            "Make donation", "Connect wallet", "Link bank account", "I agree", "I consent"
        )
        val missing = labels.filter { label ->
            val row = Row(1, Kind.BUTTON, label)
            !Gate.label(label) || Gate.riskPrompt(Step("do" to "click", "id" to 1), FakePhone(listOf(row), "Bank", "example.bank")) == null
        }
        assertEquals("Desktop BINDS labels missing Android approval", "", missing.joinToString(", "))
    }

    @Test fun multiSumPaymentFormDoesNotPickOneAmountAsTotal() {
        val page = Seen(
            key = 2, app = "Bank", pack = "example.bank", title = "Send money", url = "",
            rows = listOf(
                Row(1, Kind.FIELD, "Amount", value = "20.00"),
                Row(2, Kind.TEXT, "Fee: $1.50"),
                Row(3, Kind.BUTTON, "Pay now")
            ),
            focus = null, selection = null, dialog = null, partial = false,
            width = 1080, height = 2400
        )
        val facts = Facts.read(Step("do" to "click", "id" to 3), page, page.row(3))!!
        assertEquals(Asked.Deed.PAY, facts.deed)
        assertNull(facts.total)
        assertTrue(Asked.Part.TOTAL in facts.unknown)
    }

    @Test fun singleAmountPaymentFormStillComputesTotal() {
        val page = Seen(
            key = 3, app = "Bank", pack = "example.bank", title = "Send money", url = "",
            rows = listOf(
                Row(1, Kind.FIELD, "Amount", value = "$20.00"),
                Row(2, Kind.BUTTON, "Pay now")
            ),
            focus = null, selection = null, dialog = null, partial = false,
            width = 1080, height = 2400
        )
        val facts = Facts.read(Step("do" to "click", "id" to 2), page, page.row(2))!!
        assertEquals(Asked.Deed.PAY, facts.deed)
        assertEquals(0, facts.total?.amount?.compareTo(BigDecimal("20.00")))
    }

    @Test fun failedStepBlocksSubsequentOutwardActionUnlessUserSaysAnyway() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Send")), "Mail", "example.mail")
        val asked = mutableListOf<Event.Hold>()
        val brain = ScriptedBrain(
            """{"do":"set","id":99,"value":"draft"}""",
            """{"do":"message","to":"+12025550111","text":"hi"}"""
        )
        val result = Pilot(phone, phone, { brain }, { null }, { asked.add(it); true }).run("Fill the note and message Sam")
        assertEquals(Status.FAIL, result.status)
        assertEquals(Line.Key.LEFT_AFTER_FAILURE.english, result.english)
        assertTrue(asked.isEmpty())
        assertTrue(phone.served.isEmpty())

        val brain2 = ScriptedBrain(
            """{"do":"set","id":99,"value":"draft"}""",
            """{"do":"message","to":"+12025550111","text":"hi"}"""
        )
        val result2 = Pilot(phone, phone, { brain2 }, { null }, { asked.add(it); false }).run("Fill the note and message Sam anyway")
        assertEquals(Status.DECLINED, result2.status)
        assertEquals(1, asked.size)
    }

    @Test fun failedPasteBlocksSubsequentOutwardAction() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.FIELD, "Message")), "Mail", "example.mail")
        val brain = ScriptedBrain(
            """{"do":"paste","id":99}""",
            """{"do":"message","to":"+12025550111","text":"hi"}"""
        )
        val result = Pilot(phone, phone, { brain }, { null }, { true }).run("Paste the note and message Sam")
        assertEquals(Status.FAIL, result.status)
        assertEquals(Line.Key.LEFT_AFTER_FAILURE.english, result.english)
        assertTrue(phone.served.isEmpty())
    }

    @Test fun unaskedTimerCancelFromPlannerIsBlockedButExplicitOrCorrectionAllowed() = runBlocking {
        val phone = FakePhone()
        val pilot = Pilot(phone, phone, {
            ScriptedBrain("""{"do":"timer","cancel":"pasta"}""", """{"do":"answer","say":"Kept it."}""")
        }, { null }, { true })
        val blocked = pilot.run("Organise my desk")
        assertTrue(phone.served.isEmpty())
        assertEquals(Status.ANSWER, blocked.status)

        val explicit = Pilot(phone, phone, {
            ScriptedBrain("""{"do":"timer","cancel":"pasta"}""")
        }, { null }, { true })
        explicit.run("Cancel the pasta timer")
        assertEquals(1, phone.served.size)
        assertEquals("pasta", phone.served.single().string("cancel"))

        val seqPhone = FakePhone().apply { onServe = { "Timer started." } }
        val seq = Pilot(seqPhone, seqPhone, {
            ScriptedBrain("""{"do":"timer","cancel":"pasta"}""", """{"do":"timer","seconds":600,"for":"pasta"}""")
        }, { null }, { true })
        seq.run("Set a five minute timer for pasta")
        assertEquals(1, seqPhone.served.size)
        seq.run("No wait, ten minutes")
        assertEquals(3, seqPhone.served.size)
        assertEquals("pasta", seqPhone.served[1].string("cancel"))
        assertEquals(600, seqPhone.served[2].int("seconds"))
    }

    @Test fun slangStopsVolumeTimersSumsForgetThatAndAndDoThat() = runBlocking {
        for (phrase in listOf("stop that shit", "cut that out", "knock that off", "quit that shit", "stop fucking everything", "hands off my phone")) {
            assertEquals(phrase, Move.Stop, Reflexes.read(phrase, null, emptyList()))
        }
        assertEquals(Move.Do(listOf(Step("do" to "phone", "act" to "louder"))), Reflexes.read("turn that shit up", null, emptyList()))
        assertEquals(Move.Do(listOf(Step("do" to "phone", "act" to "quieter"))), Reflexes.read("turn that shit down", null, emptyList()))
        assertEquals(Move.Do(listOf(Step("do" to "timer", "seconds" to 600, "for" to "pasta"))), Reflexes.read("gimme a ten minute timer for pasta", null, emptyList()))
        assertEquals(Move.Tell("12"), Reflexes.read("what the hell is 15 percent of 80?", null, emptyList()))

        val phone = FakePhone().apply { onServe = { "Done." } }
        val asked = mutableListOf<Event.Hold>()
        var time = 0L
        val pilot = Pilot(phone, phone, { null }, { null }, { asked.add(it); true }, now = { time })
        pilot.run("Remember that my gate code is blue")
        assertEquals(1, phone.served.size)
        time += 180_000L
        val forgot = pilot.run("Forget that")
        assertEquals(Status.DONE, forgot.status)
        assertEquals("forget", phone.served.last().act)
        assertEquals("my gate code is blue", phone.served.last().string("note"))
        assertEquals(1, asked.size)

        val undoPhone = FakePhone().apply { onServe = { "Media volume is 40%." } }
        val undoPilot = Pilot(undoPhone, undoPhone, { null }, { null }, { false })
        undoPilot.run("Volume up")
        val unsure = undoPilot.run("And do that")
        assertEquals(Status.ASK, unsure.status)
        assertEquals(Line.Key.MEANT_UNDO.english, unsure.english)
        assertEquals(Status.DONE, undoPilot.run("Yes").status)
        assertEquals(listOf("phone", "undo"), undoPhone.served.map { it.act })
    }

    @Test fun declinedExpiredAndStoppedUndoQuestionsDoNotAct() = runBlocking {
        var time = 0L
        val phone = FakePhone()
        val pilot = Pilot(phone, phone, { null }, { null }, { false }, now = { time })
        pilot.run("Volume up")
        assertEquals(Status.ASK, pilot.run("And do that").status)
        assertEquals(Line.Key.DECLINED_ALONE.english, pilot.run("No thanks!").english)
        pilot.run("Yes")
        assertEquals(Status.ASK, pilot.run("And do that").status)
        time += 180_001L
        pilot.run("Yes")
        assertEquals(Status.ASK, pilot.run("And do that").status)
        pilot.halt()
        pilot.run("Yes")
        assertEquals(listOf("phone"), phone.served.map { it.act })
    }

    @Test fun forgetThatRequiresFreshNote() = runBlocking {
        var time = 0L
        val phone = FakePhone()
        val asked = mutableListOf<Event.Hold>()
        val pilot = Pilot(phone, phone, { null }, { null }, { asked.add(it); true }, now = { time })
        pilot.run("Remember that the garden opens at noon")
        time += 180_001L
        pilot.run("Forget that")
        pilot.run("Remember that the cafe opens at noon")
        pilot.run("Volume up")
        pilot.run("Forget that")
        pilot.run("Remember that the park opens at noon")
        pilot.halt()
        pilot.run("Forget that")
        pilot.run("Remember that the library opens at noon")
        pilot.run("What is 2 plus 2?")
        pilot.run("Forget that")
        assertEquals(4, phone.served.count { it.act == "remember" })
        assertTrue(asked.isEmpty())
        assertTrue(phone.served.none { it.act == "forget" })
    }
}
