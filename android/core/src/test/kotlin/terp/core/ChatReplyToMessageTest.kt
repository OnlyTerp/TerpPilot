package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*

class ChatReplyToMessageTest {
    private val clickReply = Step("do" to "click", "id" to 1)
    private val clickSend = Step("do" to "click", "id" to 3)

    private fun bar(id: Int, kind: Kind, label: String, left: Int) =
        Row(id, kind, label, box = Box(left, 80, left + 150, 200))

    private fun messenger(
        composerLabel: String = "Aa",
        composerValue: String = "",
        recipient: String? = "Alex",
        replyRow: Row = Row(1, Kind.BUTTON, "Reply", box = Box(60, 900, 280, 980)),
        app: String = "Messenger",
        pack: String = "com.facebook.orca",
        extra: List<Row> = emptyList(),
        dialog: List<String>? = null,
    ): FakePhone {
        val header = if (recipient == null) emptyList() else listOf(
            bar(90, Kind.BUTTON, "Back", 0),
            bar(91, Kind.TEXT, recipient, 200),
            bar(92, Kind.BUTTON, "Voice call", 750),
        )
        val rows = header + listOf(
            Row(10, Kind.TEXT, "Are we still on for 5?", box = Box(40, 420, 880, 500)),
            replyRow,
            Row(2, Kind.FIELD, composerLabel, composerValue, box = Box(40, 1700, 860, 1800)),
            Row(3, Kind.BUTTON, "Send", box = Box(880, 1700, 1040, 1800)),
        ) + extra
        return FakePhone(rows, app, pack).also { it.dialog = dialog }
    }

    private fun read(phone: FakePhone, step: Step = clickReply): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(step, seen, seen.row(step.id))!!
    }

    @Test fun replyWithEmptyComposerInMessengerIsApprovableToOpenQuoteBar() = runBlocking {
        for (composer in listOf("Aa", "Message")) {
            val phone = messenger(composerLabel = composer, composerValue = "")
            val prompt = Gate.riskPrompt(clickReply, phone)
            assertNotNull("Reply must stay approval-gated for $composer", prompt)
            assertEquals(Event.Hold.Action.OPEN, prompt!!.action)

            val asked = read(phone)
            assertEquals(Deed.PRESS, asked.deed)
            assertTrue(composer, asked.chatReply)
            assertTrue(composer, asked.yes)
            assertTrue(composer, asked.unknown.isEmpty())
            assertTrue(composer, Gate.knownPress(asked))
            assertEquals(Event.Hold.Action.OPEN, prompt.checked(asked).action)
        }

        // Works across major chat apps and long-press menu row/menu kinds, including Pilot end-to-end.
        for ((app, pack, kind) in listOf(
            Triple("Messenger", "com.facebook.orca", Kind.BUTTON),
            Triple("WhatsApp", "com.whatsapp", Kind.ROW),
            Triple("Telegram", "org.telegram.messenger", Kind.MENU),
            Triple("Discord", "com.discord", Kind.ROW),
            Triple("Slack", "com.Slack", Kind.BUTTON),
        )) {
            val phone = messenger(
                app = app,
                pack = pack,
                replyRow = Row(1, kind, "Reply", box = Box(60, 900, 280, 980)),
                dialog = listOf("Message actions", "Reply", "Copy", "Forward"),
            )
            val asked = read(phone)
            assertTrue("$app/$pack should be approvable", asked.chatReply && asked.yes)
        }

        val phone = messenger(composerLabel = "Aa", composerValue = "")
        val holds = mutableListOf<Event.Hold>()
        var approve = true
        val pilot = Pilot(phone, phone, { null }, { null }, { holds += it; approve })
        assertEquals(Status.DONE, pilot.run("press Reply").status)
        assertEquals(1, holds.size)
        assertTrue(holds.single().asked!!.chatReply)
        assertTrue(holds.single().asked!!.yes)
        assertEquals(Event.Hold.Action.OPEN, holds.single().action)
        assertEquals(listOf("press Reply"), phone.did)

        approve = false
        assertEquals(Status.DECLINED, pilot.run("press Reply").status)
        assertEquals(1, phone.did.size)
    }

    @Test fun replyWithTypedTextRemainsSendDeedWithBodyAndRecipient() {
        val phone = messenger(composerLabel = "Message", composerValue = "On my way")
        val asked = read(phone)
        assertEquals(Deed.SEND, asked.deed)
        assertFalse(asked.chatReply)
        assertEquals(listOf(Who("Alex")), asked.to)
        assertEquals("On my way", asked.body)
        assertTrue(asked.unknown.isEmpty())
        assertTrue(asked.yes)

        val prompt = Gate.riskPrompt(clickReply, phone)
        assertNotNull(prompt)
        assertNotEquals(Event.Hold.Action.OPEN, prompt!!.action)
    }

    @Test fun replyWithTypedTextAndNoRecipientStillFailsPartWho() {
        val phone = messenger(composerLabel = "Message", composerValue = "On my way", recipient = null)
        val asked = read(phone)
        assertEquals(Deed.SEND, asked.deed)
        assertFalse(asked.chatReply)
        assertEquals("On my way", asked.body)
        assertTrue(asked.to.isEmpty())
        assertEquals(setOf(Part.WHO), asked.unknown)
        assertFalse(asked.yes)
    }

    @Test fun replyWithoutSendingRefusalAllowsOpeningEmptyReplyBarButBlocksSend() {
        for (goal in listOf("Reply to Alex's message, don't send it", "Reply to Alex's message, don't send it yet")) {
            val phone = messenger(composerLabel = "Aa", composerValue = "")
            assertNull(goal, Gate.ruledOutLine(clickReply, phone, goal))
            val prompt = Gate.riskPrompt(clickReply, phone)
            assertNotNull(goal, prompt)
            assertEquals(Event.Hold.Action.OPEN, prompt!!.action)
            assertTrue(goal, read(phone).let { it.chatReply && it.yes })
            assertEquals(Line.Key.RULED_OUT_SEND, Gate.ruledOutLine(clickSend, phone, goal)?.key)

            phone.replace(Row(2, Kind.FIELD, "Aa", "See you at 5", box = Box(40, 1700, 860, 1800)))
            assertEquals(Line.Key.RULED_OUT_SEND, Gate.ruledOutLine(clickSend, phone, goal)?.key)
            assertEquals(Line.Key.RULED_OUT_SEND, Gate.ruledOutLine(clickReply, phone, goal)?.key)
        }

        // Refusing to send a reply when the user did not ask to reply still blocks Reply.
        val empty = messenger(composerLabel = "Aa", composerValue = "")
        assertEquals(Line.Key.RULED_OUT_SEND, Gate.ruledOutLine(clickReply, empty, "Read Alex's message, don't send a reply")?.key)
    }

    @Test fun replyOnPartialOrPaymentScreenStillDeniedYes() {
        val base = Seen.read(messenger(composerLabel = "Aa", composerValue = ""), 1080, 1920)
        assertTrue(Facts.read(clickReply, base, base.row(1))!!.let { it.chatReply && it.yes })

        val rejected = listOf(
            base.copy(partial = true),
            base.copy(title = "Checkout"),
            base.copy(rows = base.rows + Row(5, Kind.TEXT, "Payment")),
            base.copy(rows = base.rows + Row(5, Kind.TEXT, "Total $25.00")),
            base.copy(rows = base.rows + Row(5, Kind.FIELD, "Password", secret = true)),
            base.copy(dialog = listOf("Error", "Could not load message")),
            base.copy(dialog = listOf("Delete conversation?", "This cannot be undone.")),
            base.copy(pack = "example.notes", app = "Notes"),
            base.copy(url = "https://messenger.example.com"),
        )
        for (screen in rejected) {
            val asked = Facts.read(clickReply, screen, screen.row(1))!!
            assertFalse("Rejected screen should deny chatReply: $screen", asked.chatReply)
            assertFalse("Rejected screen should deny yes: $screen", asked.yes)
            assertTrue("Rejected screen should report Part.WHAT: $screen", Part.WHAT in asked.unknown)
        }

        val held = Facts.read(Step("do" to "hold", "id" to 1), base, base.row(1))!!
        assertFalse(held.chatReply)
        assertFalse(held.yes)
    }
}
