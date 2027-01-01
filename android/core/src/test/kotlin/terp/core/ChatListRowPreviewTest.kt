package terp.core

import org.junit.Assert.*
import org.junit.Test

class ChatListRowPreviewTest {
    private val click = Step("do" to "click", "id" to 1)

    private fun inbox(
        row: Row,
        app: String = "Messenger",
        pack: String = "com.facebook.orca",
        title: String = "Chats",
        extra: List<Row> = emptyList(),
        dialog: List<String>? = null,
    ): FakePhone = FakePhone(listOf(row) + extra, app, pack).also {
        it.title = title
        it.dialog = dialog
    }

    @Test fun chatListRowWithRiskyPreviewWordsOpensWithoutDeadEnd() {
        val rows = listOf(
            "Alex Rivera, Can you send me the link?, 10:42",
            "Unread, Mia, Did you buy groceries?, 2m",
            "Priya Shah, You: Did you delete the old draft? · 10:42",
            "Sam Lee, Please pay for tickets tomorrow, 10:42, Unread",
            "Jordan, Order confirmed for Friday, Yesterday",
        )
        for ((app, pack, title) in listOf(
            Triple("Messenger", "com.facebook.orca", "Chats"),
            Triple("WhatsApp", "com.whatsapp", "Chats"),
            Triple("Discord", "com.discord", "Direct Messages"),
        )) {
            for (label in rows) {
                val phone = inbox(Row(1, Kind.ROW, label), app = app, pack = pack, title = title)
                assertNull("$app: $label", Gate.riskPrompt(click, phone))
            }
        }
    }

    @Test fun forwardToAndShareWithSheetsStillRequireApproval() {
        val preview = Row(1, Kind.ROW, "Alex Rivera, Can you send me the link?, 10:42")
        for (title in listOf("Forward to", "Share with", "Send to")) {
            val byTitle = inbox(preview, title = title)
            assertNotNull("Title $title must stay gated", Gate.riskPrompt(click, byTitle))
        }
        val byHeading = inbox(preview, title = "Chats", extra = listOf(Row(2, Kind.TEXT, "Forward to")))
        assertNotNull("Forward heading must stay gated", Gate.riskPrompt(click, byHeading))

        val byShareHeading = inbox(preview, title = "Chats", extra = listOf(Row(2, Kind.TEXT, "Share with")))
        assertNotNull("Share heading must stay gated", Gate.riskPrompt(click, byShareHeading))
    }

    @Test fun chatRowInsideOpenComposerOrDialogStillRequiresApproval() {
        val preview = Row(1, Kind.ROW, "Alex Rivera, Can you send me the link?, 10:42")
        val withComposer = inbox(preview, extra = listOf(Row(2, Kind.FIELD, "Message")))
        assertNotNull("Open composer must stay gated", Gate.riskPrompt(click, withComposer))

        val withDialog = inbox(preview, dialog = listOf("Delete conversation?"))
        assertNotNull("Open dialog must stay gated", Gate.riskPrompt(click, withDialog))
    }

    @Test fun dontSendRefusalStillAllowsOpeningNamedMessengerChat() {
        val mia = Row(1, Kind.ROW, "Mia, Can you send me the file? · 10:42")
        val phone = inbox(mia, app = "Messenger", pack = "com.facebook.orca", title = "Chats")
        assertNull(
            "Opening Mia's chat should not be blocked by send in her preview",
            Gate.ruledOutLine(click, phone, "Read Mia's chat in Messenger, don't send anything"),
        )

        val miaUnread = Row(1, Kind.ROW, "Mia, Please send the address, 10:42, Unread")
        assertNull(
            "Trailing Unread status should still allow opening Mia's chat",
            Gate.ruledOutLine(click, inbox(miaUnread, title = "Chats"), "Read Mia's chat, don't send anything"),
        )

        // Another person's row that wasn't requested remains blocked under "don't send".
        val tom = Row(1, Kind.ROW, "Tom, Can you send me the file?, 10:42")
        assertEquals(
            Line.Key.RULED_OUT_SEND,
            Gate.ruledOutLine(click, inbox(tom, title = "Chats"), "Read Mia's chat, don't send anything")?.key,
        )
    }

    @Test fun shortCommandActionCodeSecondaryUrlHoldAndRiskySenderStayGated() {
        val traps = listOf(
            Row(1, Kind.ROW, "Delete"),
            Row(1, Kind.ROW, "Delete, Alex Rivera, 10:42"),
            Row(1, Kind.ROW, "Alex Rivera, Can you send me the link?, 10:42", code = "btn_delete"),
            Row(1, Kind.ROW, "Alex Rivera, Can you send me the link?, 10:42", hint = "Delete chat"),
            Row(1, Kind.ROW, "Alex Rivera, Can you send me the link?, 10:42", url = "https://example.org/delete"),
            Row(1, Kind.ROW, "Alex Rivera, Can you send me the link?, 10:42", selected = true),
            Row(1, Kind.ROW, "Alex Rivera, Can you send me the link?, 10:42", web = true),
        )
        for (row in traps) {
            assertNotNull("Must stay gated: $row", Gate.riskPrompt(click, inbox(row)))
        }
        val normal = Row(1, Kind.ROW, "Alex Rivera, Can you send me the link?, 10:42")
        assertNotNull("Long press must stay gated", Gate.riskPrompt(Step("do" to "hold", "id" to 1), inbox(normal)))
    }
}
