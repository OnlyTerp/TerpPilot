package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*
import terp.core.Asked.Deed.SEND

class MessengerQuickLikeGateTest {
    private val click = Step("do" to "click", "id" to 1)

    private fun bar(id: Int, kind: Kind, label: String, left: Int, code: String = "") =
        Row(id, kind, label, box = Box(left, 80, left + 150, 200), code = code)

    private fun messengerChat(
        button: Row,
        partner: String? = "Alex",
        pack: String = "com.facebook.orca",
        app: String = "Messenger",
        composerHint: String = "Aa",
        composerValue: String = "",
    ): FakePhone {
        val rows = buildList {
            if (partner != null) {
                add(bar(90, Kind.BUTTON, "Back", 0))
                add(bar(91, Kind.TEXT, partner, 200))
                add(bar(92, Kind.BUTTON, "Video call", 700))
            }
            add(Row(2, Kind.FIELD, "", value = composerValue, hint = composerHint, box = Box(40, 1700, 880, 1800)))
            add(button)
        }
        return FakePhone(rows, app, pack)
    }

    private fun read(phone: FakePhone, id: Int = 1, act: String = "click"): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to act, "id" to id), seen, seen.row(id))!!
    }

    @Test fun messengerLiteAndOrcaQuickLikeButtonsRequireApprovalWithEmptyAaBox() {
        val buttons = listOf(
            Row(1, Kind.BUTTON, "Like"),
            Row(1, Kind.BUTTON, "Thumbs up"),
            Row(1, Kind.BUTTON, "Send a like"),
            Row(1, Kind.BUTTON, "Send thumbs up"),
            Row(1, Kind.BUTTON, "👍"),
            Row(1, Kind.BUTTON, "👍🏽"),
            Row(1, Kind.IMAGE, "", code = "composer_like_button"),
            Row(1, Kind.BUTTON, "", code = "hot_like_btn"),
        )
        for ((pack, app) in listOf(
            "com.facebook.orca" to "Messenger",
            "com.facebook.mlite" to "Messenger Lite",
            "com.facebook.talk" to "Messenger Kids",
            "com.facebook.katana" to "Facebook",
        )) {
            for (btn in buttons) {
                val phone = messengerChat(btn, pack = pack, app = app)
                assertNotNull("$pack ${btn.label} ${btn.code}", Gate.riskPrompt(click, phone))
            }
        }
    }

    @Test fun feedAndCommentLikeButtonsOutsideChatRemainNonBlocking() {
        val feed = FakePhone(
            listOf(
                Row(1, Kind.BUTTON, "Like"),
                Row(2, Kind.BUTTON, "Like Priya's post"),
                Row(3, Kind.BUTTON, "Like this post"),
                Row(4, Kind.FIELD, "Search Facebook"),
            ),
            "Facebook",
            "com.facebook.katana",
        )
        for (id in 1..3) {
            assertNull("Feed button $id", Gate.riskPrompt(Step("do" to "click", "id" to id), feed))
        }

        val commentSheet = FakePhone(
            listOf(
                Row(1, Kind.BUTTON, "Like"),
                Row(2, Kind.FIELD, "", hint = "Write a comment..."),
            ),
            "Facebook",
            "com.facebook.katana",
        )
        assertNull("Comment sheet Like", Gate.riskPrompt(click, commentSheet))
    }

    @Test fun dontSendAndDraftRefusalsBlockMessengerQuickLikeButton() {
        for ((pack, app) in listOf("com.facebook.orca" to "Messenger", "com.facebook.mlite" to "Messenger Lite")) {
            for (btn in listOf(
                Row(1, Kind.BUTTON, "Like"),
                Row(1, Kind.BUTTON, "Thumbs up"),
                Row(1, Kind.BUTTON, "👍"),
                Row(1, Kind.BUTTON, "Send a like"),
                Row(1, Kind.BUTTON, "", code = "composer_like_button"),
            )) {
                val phone = messengerChat(btn, pack = pack, app = app)
                assertEquals(
                    "$pack ${btn.label} ${btn.code} under don't send",
                    Line.Key.RULED_OUT_SEND,
                    Gate.ruledOutLine(click, phone, "Open Alex's chat, don't send anything")?.key,
                )
                assertEquals(
                    "$pack ${btn.label} ${btn.code} under draft",
                    Line.Key.RULED_OUT_SEND,
                    Gate.ruledOutLine(click, phone, "Draft a message to Alex")?.key,
                )
            }
        }

        // Feed Like outside an active chat composer stays unaffected by "don't send".
        val feed = FakePhone(listOf(Row(1, Kind.BUTTON, "Like")), "Facebook", "com.facebook.katana")
        assertNull(Gate.ruledOutLine(click, feed, "Read the post, don't send anything"))
    }

    @Test fun approvedQuickLikeShowsRecipientAndEmojiThing() = runBlocking {
        for ((pack, app) in listOf(
            "com.facebook.orca" to "Messenger",
            "com.facebook.mlite" to "Messenger Lite",
            "com.facebook.katana" to "Facebook",
        )) {
            for ((btn, expectedThing) in listOf(
                Row(1, Kind.BUTTON, "Like") to "Like",
                Row(1, Kind.BUTTON, "Thumbs up") to "Thumbs up",
                Row(1, Kind.BUTTON, "👍") to "👍",
                Row(1, Kind.BUTTON, "", code = "composer_like_button") to "👍",
            )) {
                val phone = messengerChat(btn, partner = "Alex", pack = pack, app = app)
                val asked = read(phone)
                assertEquals("$pack $expectedThing deed", SEND, asked.deed)
                assertEquals("$pack $expectedThing to", listOf(Who("Alex")), asked.to)
                assertTrue("$pack $expectedThing things=${asked.things}", expectedThing in asked.things)
                assertTrue("$pack $expectedThing yes", asked.yes)
            }
        }

        // End-to-end Pilot hold uses Action.SEND and executes only on yes.
        val phone = messengerChat(Row(1, Kind.BUTTON, "Thumbs up"), partner = "Alex", pack = "com.facebook.mlite", app = "Messenger Lite")
        val holds = mutableListOf<Event.Hold>()
        val result = Pilot(phone, phone, { null }, { null }, { holds += it; true }).run("press thumbs up")
        assertEquals(Status.DONE, result.status)
        assertEquals(1, holds.size)
        assertEquals(Event.Hold.Action.SEND, holds.single().action)
        assertEquals(listOf(Who("Alex")), holds.single().asked?.to)
        assertEquals(listOf("press Thumbs up"), phone.did)
    }

    @Test fun quickLikeWithoutVisibleRecipientForcesManualReview() = runBlocking {
        val phone = messengerChat(Row(1, Kind.BUTTON, "Thumbs up"), partner = null, pack = "com.facebook.mlite", app = "Messenger Lite")
        val asked = read(phone)
        assertEquals(SEND, asked.deed)
        assertEquals(setOf(Part.WHO), asked.unknown)
        assertFalse(asked.yes)

        val holds = mutableListOf<Event.Hold>()
        val result = Pilot(phone, phone, { null }, { null }, { holds += it; true }).run("press thumbs up")
        assertEquals(Status.FAIL, result.status)
        assertEquals(Event.Hold.Action.NONE, holds.single().action)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun messengerLiteRecognizedAsChatForDraftAndEnterSend() {
        val phone = messengerChat(
            button = Row(1, Kind.BUTTON, "Send"),
            partner = "Priya",
            pack = "com.facebook.mlite",
            app = "Messenger Lite",
            composerHint = "Aa",
            composerValue = "On my way",
        )
        val asked = read(phone)
        assertEquals(SEND, asked.deed)
        assertEquals(listOf(Who("Priya")), asked.to)
        assertEquals("On my way", asked.body)
        assertTrue(asked.yes)

        val enter = Facts.read(
            Step("do" to "key", "keys" to "enter"),
            Seen.read(phone, phone.width, phone.height),
            Seen.read(phone, phone.width, phone.height).row(2),
        )!!
        assertEquals(SEND, enter.deed)
        assertEquals(How.ENTER, enter.how)
        assertEquals(listOf(Who("Priya")), enter.to)
        assertEquals("On my way", enter.body)
        assertTrue(enter.yes)
    }
}
