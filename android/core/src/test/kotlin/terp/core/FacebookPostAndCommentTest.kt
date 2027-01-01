package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*

class FacebookPostAndCommentTest {
    private val click = Step("do" to "click", "id" to 1)
    private val enter = Step("do" to "key", "keys" to "enter")

    private fun facebook(title: String = "Facebook", vararg rows: Row) =
        FakePhone(rows.toList(), "Facebook", "com.facebook.katana").also { it.title = title }

    private fun read(phone: FakePhone, step: Step = click): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(step, seen, seen.row(if (step.act == "key") seen.focus else step.id))!!
    }

    @Test fun whatsOnYourMindRecognizedAsComposerForEnterAndOnwardChecks() {
        for (label in listOf("What's on your mind?", "What’s on your mind?", "Start a discussion", "Share your thoughts")) {
            val composer = Row(2, Kind.AREA, label, "Weekend hike photos", box = Box(40, 300, 1000, 700))
            assertTrue(label, Gate.message(composer, "com.facebook.katana"))
            assertFalse(label, Gate.searches(label, ""))

            val phone = facebook("Create post", composer, Row(1, Kind.BUTTON, "Next", box = Box(880, 80, 1040, 180)))
            assertNotNull("Next after writing in $label must ask", Gate.riskPrompt(click, phone))

            phone.focus = 2
            val entered = read(phone, enter)
            assertEquals(label, Deed.SEND, entered.deed)
            assertEquals(label, How.ENTER, entered.how)
            assertEquals(label, "Weekend hike photos", entered.body)
        }
    }

    @Test fun facebookCommentSendButtonMapsToPostAndIsApprovable() {
        val topLevel = facebook(
            "Comments",
            Row(2, Kind.FIELD, "Write a comment...", "Congrats!", box = Box(40, 1600, 860, 1700)),
            Row(1, Kind.BUTTON, "Send", box = Box(880, 1600, 1040, 1700)),
        )
        assertNotNull(Gate.riskPrompt(click, topLevel))
        val topAsked = read(topLevel)
        assertEquals(Deed.POST, topAsked.deed)
        assertEquals("Congrats!", topAsked.body)
        assertTrue(topAsked.unknown.isEmpty())
        assertTrue(topAsked.yes)

        val replyComment = facebook(
            "Comments",
            Row(3, Kind.TEXT, "Replying to Alex", box = Box(40, 1500, 880, 1560)),
            Row(2, Kind.FIELD, "Write a comment...", "Count me in!", box = Box(40, 1600, 860, 1700)),
            Row(1, Kind.BUTTON, "Send", box = Box(880, 1600, 1040, 1700)),
        )
        val replyPrompt = Gate.riskPrompt(click, replyComment)!!.render(Line::toString)
        assertTrue(replyPrompt, "Replying to Alex" in replyPrompt)
        assertTrue(replyPrompt, "Count me in!" in replyPrompt)
        val replyAsked = read(replyComment)
        assertEquals(Deed.POST, replyAsked.deed)
        assertEquals(listOf(Who("Alex")), replyAsked.to)
        assertEquals("Count me in!", replyAsked.body)
        assertTrue(replyAsked.yes)

        val ytComment = FakePhone(
            listOf(
                Row(2, Kind.FIELD, "Add a comment...", "Great breakdown", box = Box(40, 1600, 860, 1700)),
                Row(1, Kind.BUTTON, "Send comment", box = Box(880, 1600, 1040, 1700)),
            ),
            "YouTube",
            "com.google.android.youtube",
        )
        val ytAsked = read(ytComment)
        assertEquals(Deed.POST, ytAsked.deed)
        assertEquals("Great breakdown", ytAsked.body)
        assertTrue(ytAsked.yes)

        // Empty comment box must never be approvable.
        val emptyComment = facebook(
            "Comments",
            Row(2, Kind.FIELD, "Write a comment...", "", box = Box(40, 1600, 860, 1700)),
            Row(1, Kind.BUTTON, "Send", box = Box(880, 1600, 1040, 1700)),
        )
        val emptyAsked = read(emptyComment)
        assertFalse(emptyAsked.yes)
        assertTrue(Part.WHAT in emptyAsked.unknown)
    }

    @Test fun createPostIncludesVisibleAudienceInAskedAndPrompt() {
        val cases = listOf(
            Row(3, Kind.BUTTON, "Public", box = Box(40, 200, 240, 260)) to "Public",
            Row(3, Kind.BUTTON, "Friends", box = Box(40, 200, 240, 260)) to "Friends",
            Row(3, Kind.BUTTON, "Only me", box = Box(40, 200, 240, 260)) to "Only me",
            Row(3, Kind.BUTTON, "Friends except...", box = Box(40, 200, 360, 260)) to "Friends except...",
            Row(3, Kind.BUTTON, "Custom", box = Box(40, 200, 240, 260)) to "Custom",
            Row(3, Kind.TEXT, "Audience: Public", box = Box(40, 200, 360, 260)) to "Audience: Public",
            Row(3, Kind.POPUP, "Audience", "Friends", box = Box(40, 200, 360, 260)) to "Friends",
        )
        for ((chip, expected) in cases) {
            val phone = facebook(
                "Create post",
                chip,
                Row(2, Kind.AREA, "What's on your mind?", "Hello everyone", box = Box(40, 300, 1000, 700)),
                Row(1, Kind.BUTTON, "Post", box = Box(880, 80, 1040, 180)),
            )
            val prompt = Gate.riskPrompt(click, phone)!!.render(Line::toString)
            assertTrue("$expected missing from prompt: $prompt", expected in prompt)

            val asked = read(phone)
            assertEquals(Deed.POST, asked.deed)
            assertEquals("Hello everyone", asked.body)
            assertTrue("$expected missing from things: ${asked.things}", asked.things.any { expected in it })
            assertTrue(asked.yes)
        }

        // An audience chip alone does not satisfy Part.WHAT when the post box is empty.
        val emptyPost = facebook(
            "Create post",
            Row(3, Kind.BUTTON, "Public", box = Box(40, 200, 240, 260)),
            Row(2, Kind.AREA, "What's on your mind?", "", box = Box(40, 300, 1000, 700)),
            Row(1, Kind.BUTTON, "Post", box = Box(880, 80, 1040, 180)),
        )
        val emptyAsked = read(emptyPost)
        assertEquals(Deed.POST, emptyAsked.deed)
        assertEquals(setOf(Part.WHAT), emptyAsked.unknown)
        assertFalse(emptyAsked.yes)
    }

    @Test fun audienceFlipFromOnlyMeToPublicProducesDistinctAsked() = runBlocking {
        val phone = facebook(
            "Create post",
            Row(3, Kind.BUTTON, "Only me", box = Box(40, 200, 240, 260)),
            Row(2, Kind.AREA, "What's on your mind?", "Family dinner photos", box = Box(40, 300, 1000, 700)),
            Row(1, Kind.BUTTON, "Post", box = Box(880, 80, 1040, 180)),
        )
        val before = read(phone)
        assertEquals(listOf("Only me"), before.things)
        assertTrue(before.yes)

        phone.replace(Row(3, Kind.BUTTON, "Public", box = Box(40, 200, 240, 260)))
        val after = read(phone)
        assertEquals(listOf("Public"), after.things)
        assertTrue(after.yes)
        assertNotEquals(before, after)

        // End-to-end: an audience flip during approval invalidates the first yes and re-asks.
        phone.replace(Row(3, Kind.BUTTON, "Only me", box = Box(40, 200, 240, 260)))
        val holds = mutableListOf<Event.Hold>()
        val result = withTimeout(5000) {
            Pilot(phone, phone, { null }, { null }, { hold ->
                holds += hold
                if (holds.size == 1) {
                    phone.replace(Row(3, Kind.BUTTON, "Public", box = Box(40, 200, 240, 260)))
                    true
                } else {
                    false
                }
            }).run("press Post")
        }
        assertEquals(Status.DECLINED, result.status)
        assertTrue(phone.did.isEmpty())
        assertEquals(listOf(listOf("Only me"), listOf("Public")), holds.map { it.asked!!.things })
        assertEquals(listOf(false, true), holds.map { it.again })
        assertTrue(holds[1].question, "Public" in holds[1].question && "Only me" !in holds[1].question)
    }

    @Test fun regularChatSendStillRequiresPartWho() {
        for (pack in listOf("com.whatsapp", "com.facebook.orca", "org.telegram.messenger", "com.google.android.apps.messaging")) {
            for (boxLabel in listOf("Message", "Write a comment...")) {
                val chat = FakePhone(
                    listOf(
                        Row(2, Kind.FIELD, boxLabel, "Hello", box = Box(40, 1600, 860, 1700)),
                        Row(1, Kind.BUTTON, "Send", box = Box(880, 1600, 1040, 1700)),
                    ),
                    "Chats",
                    pack,
                )
                val asked = read(chat)
                assertEquals("$pack/$boxLabel", Deed.SEND, asked.deed)
                assertEquals("$pack/$boxLabel", setOf(Part.WHO), asked.unknown)
                assertFalse("$pack/$boxLabel", asked.yes)
            }
        }

        // A receiver box present on a non-chat screen also keeps Send requiring Part.WHO.
        val withReceiver = facebook(
            "Compose",
            Row(3, Kind.FIELD, "To", "", box = Box(40, 200, 860, 300)),
            Row(2, Kind.FIELD, "Write a comment...", "Hello", box = Box(40, 400, 860, 500)),
            Row(1, Kind.BUTTON, "Send", box = Box(880, 1600, 1040, 1700)),
        )
        val receiverAsked = read(withReceiver)
        assertEquals(Deed.SEND, receiverAsked.deed)
        assertEquals(setOf(Part.WHO), receiverAsked.unknown)
        assertFalse(receiverAsked.yes)
    }
}
