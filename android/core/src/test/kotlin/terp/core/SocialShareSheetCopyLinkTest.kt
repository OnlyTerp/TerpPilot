package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class SocialShareSheetCopyLinkTest {
    private class ScriptedBrain(vararg turns: String) : Brain {
        private val queue = ArrayDeque(turns.toList())
        val asked = mutableListOf<String>()
        override val name = "Scripted"
        override val room = 12000
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return (queue.removeFirstOrNull() ?: """{"do":"fail","say":"No scripted turn left."}""").also(onText)
        }
    }

    private fun screenOf(
        rows: List<Row>,
        app: String,
        pack: String,
        title: String = app,
        dialog: List<String>? = null,
        url: String = "",
        partial: Boolean = false,
        hidden: Int = 0,
    ) = Seen(
        key = 10, pack = pack, app = app, title = title, url = url, rows = rows,
        focus = null, selection = null, dialog = dialog, partial = partial, hidden = hidden, width = 1080, height = 2400
    )

    @Test fun facebookAndInstagramNativeShareButtonsOpenCleanShareSheet() = runBlocking {
        val cases = listOf(
            Triple("Facebook", "com.facebook.katana", "Share"),
            Triple("Facebook", "com.facebook.katana", "Share post"),
            Triple("Facebook Lite", "com.facebook.lite", "Share"),
            Triple("Instagram", "com.instagram.android", "Share"),
            Triple("Instagram", "com.instagram.android", "Share post"),
            Triple("Instagram", "com.instagram.android", "Share reel"),
        )
        for ((app, pack, label) in cases) {
            val shareBtn = Row(1, Kind.BUTTON, label)
            val page = screenOf(listOf(Row(2, Kind.TEXT, "Priya shared a photo"), shareBtn), app, pack)
            val facts = Facts.read(Step("do" to "click", "id" to 1), page, shareBtn)!!
            assertTrue("$pack / $label shareSheet", facts.shareSheet)
            assertTrue("$pack / $label yes", facts.yes)

            val phone = FakePhone(listOf(Row(2, Kind.TEXT, "Priya shared a photo"), shareBtn), app, pack)
            val holds = mutableListOf<Event.Hold>()
            val brain = ScriptedBrain("""{"do":"click","id":1}{"do":"look"}""")
            Pilot(phone, phone, { brain }, { null }, { holds += it; false }).run("Use the share sheet on this post")
            assertEquals("$pack / $label hold count", 1, holds.size)
            assertEquals("$pack / $label action", Event.Hold.Action.OPEN, holds.single().action)
            assertTrue("$pack / $label hold shareSheet", holds.single().asked?.shareSheet == true)
            assertTrue("$pack / $label hold yes", holds.single().asked?.yes == true)
        }
    }

    @Test fun facebookShareSheetCopyLinkRequiresApprovalAndIsApprovable() {
        for ((app, pack) in listOf("Facebook" to "com.facebook.katana", "Facebook Lite" to "com.facebook.lite", "Instagram" to "com.instagram.android")) {
            val copyRow = Row(1, Kind.ROW, "Copy link")
            val phone = FakePhone(
                listOf(Row(2, Kind.TEXT, "Share"), copyRow, Row(3, Kind.ROW, "Quick Share")),
                app,
                pack
            ).apply { dialog = listOf("Share", "Copy link", "Quick Share") }

            val click = Step("do" to "click", "id" to 1)
            assertNotNull("$pack riskPrompt", Gate.riskPrompt(click, phone))

            val seen = Seen.read(phone, phone.width, phone.height)
            val facts = Facts.read(click, seen, seen.row(1))!!
            assertTrue("$pack copyLink", facts.copyLink)
            assertTrue("$pack yes", facts.yes)
        }
    }

    @Test fun shareNowAndShareToStoryNeverMatchShareSheetOpener() {
        for ((app, pack) in listOf("Facebook" to "com.facebook.katana", "Instagram" to "com.instagram.android")) {
            for (label in listOf("Share now", "Share to story", "Share to feed", "Share with Priya")) {
                val btn = Row(1, Kind.BUTTON, label)
                val page = screenOf(listOf(Row(2, Kind.TEXT, "Post"), btn), app, pack)
                val facts = Facts.read(Step("do" to "click", "id" to 1), page, btn)!!
                assertFalse("$pack / $label must not match shareSheet", facts.shareSheet)
            }
        }
    }

    @Test fun browserUnknownAppMoneyDraftOrErrorDialogRejected() {
        val shareBtn = Row(1, Kind.BUTTON, "Share")
        val cleanShare = screenOf(listOf(Row(2, Kind.TEXT, "Post"), shareBtn), "Facebook", "com.facebook.katana")
        val badSharePages = listOf(
            cleanShare.copy(pack = "com.android.chrome"),
            cleanShare.copy(pack = "example.social"),
            cleanShare.copy(partial = true),
            cleanShare.copy(hidden = 1),
            cleanShare.copy(url = "https://facebook.com/post/1"),
            cleanShare.copy(rows = cleanShare.rows + Row(3, Kind.FIELD, "Comment", value = "great post")),
            cleanShare.copy(rows = cleanShare.rows + Row(3, Kind.TEXT, "$9.99")),
            cleanShare.copy(rows = cleanShare.rows + Row(3, Kind.TEXT, "Payment")),
            cleanShare.copy(rows = cleanShare.rows + Row(3, Kind.FIELD, "PW", secret = true)),
            cleanShare.copy(rows = cleanShare.rows + Row(3, Kind.LINK, "Ad", web = true)),
            cleanShare.copy(dialog = listOf("Could not share")),
        )
        for (bad in badSharePages) {
            val f = Facts.read(Step("do" to "click", "id" to 1), bad, shareBtn)!!
            assertFalse("shareSheet should reject ${bad.pack} ${bad.dialog} ${bad.rows.last().label}", f.shareSheet)
            assertFalse("shareSheet yes should be false for ${bad.pack}", f.yes)
        }

        val copyBtn = Row(1, Kind.ROW, "Copy link")
        val cleanCopy = screenOf(
            listOf(Row(2, Kind.TEXT, "Share"), copyBtn),
            "Facebook",
            "com.facebook.katana",
            dialog = listOf("Share", "Copy link")
        )
        val badCopyPages = listOf(
            cleanCopy.copy(pack = "com.android.chrome"),
            cleanCopy.copy(pack = "example.social"),
            cleanCopy.copy(partial = true),
            cleanCopy.copy(hidden = 1),
            cleanCopy.copy(url = "https://facebook.com/post/1"),
            cleanCopy.copy(rows = cleanCopy.rows + Row(3, Kind.FIELD, "Comment", value = "great post")),
            cleanCopy.copy(rows = cleanCopy.rows + Row(3, Kind.TEXT, "$9.99")),
            cleanCopy.copy(rows = cleanCopy.rows + Row(3, Kind.TEXT, "Payment")),
            cleanCopy.copy(rows = cleanCopy.rows + Row(3, Kind.FIELD, "PW", secret = true)),
            cleanCopy.copy(rows = cleanCopy.rows + Row(3, Kind.LINK, "Ad", web = true)),
            cleanCopy.copy(dialog = listOf("Could not share")),
        )
        for (bad in badCopyPages) {
            val f = Facts.read(Step("do" to "click", "id" to 1), bad, copyBtn)!!
            assertFalse("copyLink should reject ${bad.pack} ${bad.dialog} ${bad.rows.last().label}", f.copyLink)
            assertFalse("copyLink yes should be false for ${bad.pack}", f.yes)
        }
    }

    @Test fun pilotCompletesFacebookShareCopyLinkEndToEnd() = runBlocking {
        val postUrl = "https://www.facebook.com/share/p/abc123"
        val phone = FakePhone(
            listOf(
                Row(1, Kind.TEXT, "Priya: Weekend hike photos"),
                Row(2, Kind.BUTTON, "Share"),
            ),
            "Facebook",
            "com.facebook.katana",
        )
        phone.title = "Facebook"
        phone.height = 2400
        phone.onPress = { r ->
            when (r.label) {
                "Share" -> {
                    dialog = listOf("Share", "Copy link", "Quick Share")
                    rows = listOf(
                        Row(10, Kind.TEXT, "Share"),
                        Row(11, Kind.ROW, "Copy link"),
                        Row(12, Kind.ROW, "Quick Share"),
                    )
                }
                "Copy link" -> {
                    clipboard = postUrl
                    dialog = null
                    rows = listOf(
                        Row(1, Kind.TEXT, "Priya: Weekend hike photos"),
                        Row(13, Kind.TEXT, "Link copied"),
                    )
                }
            }
        }

        val brain = ScriptedBrain(
            """{"do":"click","id":2}{"do":"look"}""",
            """{"do":"click","id":11}{"do":"look"}""",
            """{"do":"done","expect":[{"shows":"Link copied"}],"say":"Copied the link."}"""
        )

        val holds = mutableListOf<Event.Hold>()
        val result = Pilot(phone, phone, { brain }, { null }, { holds += it; true }).run("Copy the link to this Facebook post")

        assertEquals("${result.say} | holds=${holds.map { it.question }} | did=${phone.did}", Status.DONE, result.status)
        assertEquals(2, holds.size)
        assertEquals(Event.Hold.Action.OPEN, holds[0].action)
        assertTrue(holds[0].asked?.shareSheet == true)
        assertTrue(holds[0].asked?.yes == true)
        assertTrue(holds[1].asked?.copyLink == true)
        assertTrue(holds[1].asked?.yes == true)
        assertEquals(listOf("press Share", "press Copy link"), phone.did)
        assertEquals(postUrl, phone.clipboard)
    }
}
