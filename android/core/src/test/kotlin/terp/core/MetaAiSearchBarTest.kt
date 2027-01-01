package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*
import terp.core.Asked.Deed.SEND

class MetaAiSearchBarTest {
    private val enter = Step("do" to "key", "keys" to "enter")

    private fun inbox(
        searchLabel: String = "Ask Meta AI or Search",
        searchHint: String = "",
        searchValue: String = "",
        pack: String = "com.facebook.orca",
        app: String = "Messenger",
        extra: List<Row> = emptyList(),
    ): FakePhone = FakePhone(
        listOf(
            Row(1, Kind.FIELD, searchLabel, value = searchValue, hint = searchHint),
            Row(2, Kind.ROW, "Alex Rivera"),
            Row(3, Kind.ROW, "Priya Shah"),
        ) + extra,
        app,
        pack,
    ).apply { focus = 1 }

    @Test fun enterInSearchOrAskMetaAiStillRequiresApproval() {
        for ((label, hint) in listOf(
            "Ask Meta AI or Search" to "",
            "" to "Ask Meta AI or Search",
            "Search or Ask Meta AI" to "",
            "Search" to "Ask Meta AI or Search",
            "Search with Meta AI" to "",
        )) {
            assertFalse("$label / $hint", Gate.searches(label, hint))
            val phone = inbox(searchLabel = label, searchHint = hint, searchValue = "Alex")
            assertNotNull("$label / $hint enter", Gate.riskPrompt(enter, phone, spoken = "find Alex"))
        }
    }

    @Test fun metaAiSearchBarInInboxDoesNotTurnChatListIntoOpenComposer() {
        for ((pack, app) in listOf(
            "com.facebook.orca" to "Messenger",
            "com.whatsapp" to "WhatsApp",
            "com.instagram.android" to "Instagram",
        )) {
            for (bar in listOf("Ask Meta AI or Search", "Search or Ask Meta AI")) {
                val phone = inbox(searchLabel = "", searchHint = bar, pack = pack, app = app)
                assertTrue("$pack $bar aiSearch", Gate.aiSearch("", bar))
                assertFalse("$pack $bar message", Gate.message(phone.row(1)!!, pack))
                // Focusing the search bar and tapping a matching contact row stay non-blocking.
                assertNull("$pack $bar focus field", Gate.riskPrompt(Step("do" to "click", "id" to 1), phone))
                assertNull("$pack $bar tap contact", Gate.riskPrompt(Step("do" to "click", "id" to 2), phone))
            }
        }
    }

    @Test fun typingContactNameIntoMetaAiSearchBarAllowedForUserQueryOnly() {
        val phone = inbox(
            searchLabel = "",
            searchHint = "Ask Meta AI or Search",
            extra = listOf(Row(4, Kind.TEXT, "PrivateNote4829")),
        )
        assertNull(
            "User-spoken contact query should not block",
            Gate.riskPrompt(Step("do" to "set", "id" to 1, "value" to "Alex"), phone, spoken = "Find Alex in Messenger"),
        )
        assertNotNull(
            "Screen-sourced secret text must still require approval",
            Gate.riskPrompt(Step("do" to "set", "id" to 1, "value" to "PrivateNote4829"), phone, spoken = "Find Alex in Messenger"),
        )
    }

    @Test fun metaAiSubmitButtonsRequireApprovalAndCannotBypassUnderDontSend() {
        val phone = inbox(
            searchLabel = "",
            searchHint = "Ask Meta AI or Search",
            searchValue = "hello",
            extra = listOf(
                Row(4, Kind.BUTTON, "Ask Meta AI"),
                Row(5, Kind.BUTTON, "Send to Meta AI"),
            ),
        )
        for (id in listOf(4, 5)) {
            val step = Step("do" to "click", "id" to id)
            assertNotNull("Meta AI button $id must require approval", Gate.riskPrompt(step, phone))
            assertEquals(
                "Meta AI button $id blocked under don't send",
                Line.Key.RULED_OUT_SEND,
                Gate.ruledOutLine(step, phone, "Search for Alex, don't send anything")?.key,
            )
        }
        assertEquals(
            Line.Key.RULED_OUT_SEND,
            Gate.ruledOutLine(enter, phone, "Search for Alex, don't send anything")?.key,
        )
    }

    @Test fun normalMessageComposerBesideHybridSearchRemainsGuardedAndCleanInFacts() {
        // Split-screen chat with both an Inbox hybrid search bar and an open chat composer.
        val phone = FakePhone(
            listOf(
                Row(1, Kind.FIELD, "", value = "Alex", hint = "Ask Meta AI or Search", box = Box(20, 80, 420, 160)),
                Row(2, Kind.TEXT, "Alex Rivera", code = "chat_title", box = Box(460, 80, 960, 160)),
                Row(3, Kind.FIELD, "Message", value = "See you soon", box = Box(460, 1700, 900, 1800)),
                Row(4, Kind.BUTTON, "Send", box = Box(920, 1700, 1060, 1800)),
            ),
            "Messenger",
            "com.facebook.orca",
        )
        val seen = Seen.read(phone, phone.width, phone.height)
        val asked = Facts.read(Step("do" to "click", "id" to 4), seen, seen.row(4))!!
        assertEquals(SEND, asked.deed)
        assertEquals(listOf(Who("Alex Rivera")), asked.to)
        assertEquals("See you soon", asked.body)
        assertTrue("Search bar query must not leak into Asked.boxes: ${asked.boxes}", asked.boxes.isEmpty())
        assertTrue(asked.yes)

        // Pure Meta AI chat box without "or Search" stays treated as a chat composer.
        assertFalse(Gate.aiSearch("", "Ask Meta AI anything"))
        assertTrue("Prompts should guide Meta AI search bars", "Ask Meta AI or Search" in Prompts.planner)
    }
}
