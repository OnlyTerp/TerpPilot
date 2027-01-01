package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Deed
import terp.core.Asked.Who

class SocialMultilingualAndRefusalTest {
    private fun bar(id: Int, kind: Kind, label: String, left: Int) =
        Row(id, kind, label, box = Box(left, 80, left + 150, 200))

    private fun button(label: String, id: Int = 1) =
        Row(id, Kind.BUTTON, label, box = Box(900, 1700, 1060, 1800))

    @Test fun multilingualReplyButtonsWithDraftResolveSendDeed() {
        val replyLabels = listOf(
            "Antworten", "Répondre", "Responder", "Rispondi",
            "Ответить", "返信", "답장", "回复",
        )
        for (label in replyLabels) {
            val phone = FakePhone(
                listOf(
                    bar(90, Kind.BUTTON, "Navigate up", 0),
                    bar(91, Kind.TEXT, "Priya", 200),
                    bar(92, Kind.BUTTON, "Video call", 700),
                    bar(93, Kind.BUTTON, "More options", 900),
                    Row(3, Kind.AREA, "Message", "On my way", box = Box(40, 1700, 880, 1800)),
                    button(label, id = 1),
                ),
                app = "Chats",
                pack = "com.whatsapp",
            )
            val seen = Seen.read(phone, phone.width, phone.height)
            val target = seen.row(1)!!
            val asked = Gate.effect(
                Facts.read(Step("do" to "click", "id" to 1), seen, target, "")!!,
                seen,
                target,
                "click",
            )
            assertEquals(label, Deed.SEND, asked.deed)
            assertTrue(label, asked.yes)
            assertEquals(label, listOf(Who("Priya")), asked.to)
            assertEquals(label, "On my way", asked.body)
        }

        val allLocalizedReplies = listOf(
            "Antworten", "Répondre", "Responder", "Rispondi", "Beantwoorden", "Odpowiedz",
            "Svara", "Yanıtla", "Ответить", "Відповісти", "返信", "답장", "回复", "回覆",
            "رد", "Trả lời", "Balas",
        )
        for (label in allLocalizedReplies) {
            assertEquals(label, Deed.SEND, Deeds.of(Gate.plain(label), writing = true))
            assertNull(label, Deeds.of(Gate.plain(label), writing = false))
        }
    }

    @Test fun dontCommentOrReactBlocksFacebookCommentAndReactionButtons() {
        val click = Step("do" to "click", "id" to 1)
        for (label in listOf("Post", "Comment", "Like", "Love")) {
            val phone = FakePhone(listOf(button(label)), app = "Facebook", pack = "com.facebook.katana")
            assertNotNull(label, Gate.ruledOutLine(click, phone, "don't comment or react"))
        }
        for (label in listOf("Like", "Love")) {
            val phone = FakePhone(listOf(button(label)), app = "Facebook", pack = "com.facebook.katana")
            assertNotNull(label, Gate.ruledOutLine(click, phone, "don't like the post"))
        }
        for (label in listOf("Back", "Cancel")) {
            val phone = FakePhone(listOf(button(label)), app = "Facebook", pack = "com.facebook.katana")
            assertNull(label, Gate.ruledOutLine(click, phone, "don't comment or react"))
        }
    }

    @Test fun dontBlockUnfriendOrLeaveGroupBlocksMatchingControls() {
        val click = Step("do" to "click", "id" to 1)
        val cases = listOf(
            "Block Alex" to "don't block Alex",
            "Unfriend" to "don't unfriend Alex",
            "Leave group" to "don't leave the group",
            "Report" to "don't report them",
            "Follow" to "don't follow them",
        )
        for ((label, refusal) in cases) {
            val blocked = FakePhone(listOf(button(label)), app = "Messenger", pack = "com.facebook.orca")
            assertNotNull("$label / $refusal", Gate.ruledOutLine(click, blocked, refusal))
            for (safe in listOf("Back", "Cancel")) {
                val allowed = FakePhone(listOf(button(safe)), app = "Messenger", pack = "com.facebook.orca")
                assertNull("$safe / $refusal", Gate.ruledOutLine(click, allowed, refusal))
            }
        }
    }

    @Test fun wordsFindMatchesMessengerAndFacebookBadgesAndActiveStatus() {
        val cases = listOf(
            "chats" to Row(1, Kind.TAB, "Chats (3 unread)"),
            "comment" to Row(1, Kind.BUTTON, "Comment 14"),
            "friends" to Row(1, Kind.TAB, "Friends (2)"),
            "groups" to Row(1, Kind.TAB, "Groups (5 new)"),
            "stories" to Row(1, Kind.TAB, "Stories 3"),
            "requests" to Row(1, Kind.TAB, "Requests (4)"),
            "Alex Rivera" to Row(1, Kind.ROW, "Alex Rivera, Active now"),
            "Alex Rivera" to Row(1, Kind.ROW, "Alex Rivera, Active 5m ago"),
        )
        for ((said, row) in cases) {
            assertEquals(row.label, listOf(row), Words.find(said, listOf(row)))
        }
    }

    @Test fun wordsFindStillRejectsUnsafeTrailingActions() {
        val rejected = listOf(
            "save" to Row(1, Kind.BUTTON, "Save, then publish"),
            "delete" to Row(1, Kind.BUTTON, "Delete, 3 items"),
            "next" to Row(1, Kind.BUTTON, "Next (subscribe)"),
            "account" to Row(1, Kind.BUTTON, "Account (2)"),
        )
        for ((said, row) in rejected) {
            assertTrue(row.label, Words.find(said, listOf(row)).isEmpty())
        }
    }
}
