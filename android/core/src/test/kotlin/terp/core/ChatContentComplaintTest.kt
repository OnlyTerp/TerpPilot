package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class ChatContentComplaintTest {
    private fun FakePhone.page() = Seen.read(this, width, height)

    private fun screen(app: String, pack: String, vararg rows: Row, change: FakePhone.() -> Unit = {}) =
        FakePhone(rows.toList(), app = app, pack = pack).apply(change).page()

    @Test fun sentMessageEchoContainingCouldntOrMissingDoesNotTriggerComplaint() {
        val messengerBefore = screen(
            "Messenger",
            "com.facebook.orca",
            Row(1, Kind.TEXT, "Alex: Are you coming?"),
            Row(2, Kind.FIELD, "", hint = "Aa", value = "Sorry I couldn't make it"),
            Row(3, Kind.BUTTON, "Send"),
        )
        val messengerAfter = messengerBefore.copy(
            rows = listOf(
                Row(1, Kind.TEXT, "Alex: Are you coming?"),
                Row(2, Kind.TEXT, "You: Sorry I couldn't make it, Sent"),
                Row(3, Kind.FIELD, "", hint = "Aa", value = ""),
                Row(4, Kind.BUTTON, "Like"),
            ),
        )
        assertNull(Describe.complaint(messengerBefore, messengerAfter))

        val curlyAfter = messengerBefore.copy(
            rows = listOf(
                Row(1, Kind.TEXT, "Alex: Are you coming?"),
                Row(2, Kind.FIELD, "", hint = "Aa", value = ""),
                Row(3, Kind.TEXT, "You: Sorry I couldn’t make it, Sent"),
            ),
        )
        assertNull(Describe.complaint(messengerBefore, curlyAfter))

        val whatsappBefore = screen(
            "WhatsApp",
            "com.whatsapp",
            Row(1, Kind.TEXT, "Sam: Did you find it?"),
            Row(2, Kind.AREA, "Message", value = "My package is missing"),
            Row(3, Kind.BUTTON, "Send"),
        )
        val whatsappAfter = whatsappBefore.copy(
            rows = listOf(
                Row(1, Kind.TEXT, "Sam: Did you find it?"),
                Row(2, Kind.TEXT, "You: My package is missing, Sent 10:15 AM"),
                Row(3, Kind.AREA, "Message", value = ""),
                Row(4, Kind.BUTTON, "Voice message"),
            ),
        )
        assertNull(Describe.complaint(whatsappBefore, whatsappAfter))
    }

    @Test fun realDeliveryFailureAfterSendStillTriggersComplaint() {
        val before = screen(
            "Messenger",
            "com.facebook.orca",
            Row(1, Kind.TEXT, "Alex: Are you coming?"),
            Row(2, Kind.FIELD, "", hint = "Aa", value = "Sorry I couldn't make it"),
            Row(3, Kind.BUTTON, "Send"),
        )
        val failures = listOf(
            "You: Sorry I couldn't make it, Not sent",
            "You: Sorry I couldn't make it, Failed to send",
            "You: Sorry I couldn't make it, Couldn't send",
            "You: Sorry I couldn't make it, Couldn’t send",
            "You: Sorry I couldn't make it, Message failed",
            "You: Sorry I couldn't make it, Not delivered",
        )
        for (line in failures) {
            val after = before.copy(
                rows = listOf(
                    Row(1, Kind.TEXT, "Alex: Are you coming?"),
                    Row(2, Kind.FIELD, "", hint = "Aa", value = ""),
                    Row(3, Kind.TEXT, line),
                ),
            )
            assertEquals(line, line, Describe.complaint(before, after))
        }

        val separateBanner = before.copy(
            rows = listOf(
                Row(1, Kind.TEXT, "Alex: Are you coming?"),
                Row(2, Kind.TEXT, "You: Sorry I couldn't make it, Sent"),
                Row(3, Kind.TEXT, "Failed to send"),
                Row(4, Kind.FIELD, "", hint = "Aa", value = ""),
            ),
        )
        assertEquals("Failed to send", Describe.complaint(before, separateBanner))
    }

    @Test fun scrollingPastChatBubblesAndFacebookPostsWithWrongWordsDoesNotAbort() = runBlocking {
        val cases = listOf(
            Triple("Messenger", "com.facebook.orca", "Alex: Sorry I couldn't make it"),
            Triple("WhatsApp", "com.whatsapp", "Sam: My card was declined at dinner"),
            Triple("Telegram", "org.telegram.messenger", "Missing the attachment, please check"),
            Triple("Facebook", "com.facebook.katana", "Post: This item is unavailable and required extra time"),
            Triple("Facebook Lite", "com.facebook.lite", "Comment: Cannot believe the bake failed"),
        )
        for ((app, pack, bubble) in cases) {
            val before = screen(app, pack, Row(1, Kind.TEXT, "Earlier message"))
            val after = before.copy(rows = before.rows + Row(2, Kind.TEXT, bubble))
            assertNull(pack, Describe.complaint(before, after, scrolled = true))
        }

        val scrollingPhone = object : FakePhone(
            listOf(
                Row(1, Kind.TEXT, "Alex: Hey"),
                Row(2, Kind.FIELD, "", hint = "Aa"),
            ),
            app = "Messenger",
            pack = "com.facebook.orca",
        ) {
            override fun scroll(way: Way, row: Row?) {
                super.scroll(way, row)
                rows = rows + Row(3, Kind.TEXT, "Alex: Sorry I couldn't make it, my card was declined")
            }
        }
        val result = Pilot(scrollingPhone, scrollingPhone, { null }, { null }, { false }).run("Scroll down")
        assertEquals(Status.DONE, result.status)
        assertEquals(listOf("scroll down"), scrollingPhone.did)
    }

    @Test fun scrollingIntoNetworkErrorBannerStillReportsComplaint() = runBlocking {
        val banners = listOf(
            Triple("Messenger", "com.facebook.orca", "No internet connection"),
            Triple("Messenger", "com.facebook.orca", "Couldn't send"),
            Triple("Messenger", "com.facebook.orca", "Couldn’t send"),
            Triple("WhatsApp", "com.whatsapp", "Not sent"),
            Triple("WhatsApp", "com.whatsapp", "Failed to send"),
            Triple("Facebook", "com.facebook.katana", "Unable to load posts"),
            Triple("Facebook", "com.facebook.katana", "Connection error"),
            Triple("Facebook Lite", "com.facebook.lite", "Something went wrong"),
            Triple("Facebook Lite", "com.facebook.lite", "Try again later"),
        )
        for ((app, pack, banner) in banners) {
            val before = screen(app, pack, Row(1, Kind.TEXT, "Earlier item"))
            val after = before.copy(rows = before.rows + Row(2, Kind.TEXT, banner))
            assertEquals(banner, banner, Describe.complaint(before, after, scrolled = true))
        }

        val offlinePhone = object : FakePhone(
            listOf(Row(1, Kind.TEXT, "Alex: Hey")),
            app = "Messenger",
            pack = "com.facebook.orca",
        ) {
            override fun scroll(way: Way, row: Row?) {
                super.scroll(way, row)
                rows = rows + Row(2, Kind.TEXT, "No internet connection")
            }
        }
        val result = Pilot(offlinePhone, offlinePhone, { null }, { null }, { false }).run("Scroll down")
        assertEquals(Status.UNPROVEN, result.status)
        assertTrue(result.say, "No internet connection" in result.say)
    }

    @Test fun dialogOrFormValidationErrorsRemainStrictlyDetected() {
        val chatBefore = screen("Messenger", "com.facebook.orca", Row(1, Kind.TEXT, "Alex: Hey"))
        val dialogAfter = chatBefore.copy(dialog = listOf("Session expired"))
        assertEquals("Session expired", Describe.complaint(chatBefore, dialogAfter, scrolled = true))

        val openDialog = screen("Facebook", "com.facebook.katana", Row(1, Kind.TEXT, "Edit profile")) {
            dialog = listOf("Confirm changes", "OK")
        }
        val openDialogError = openDialog.copy(dialog = openDialog.dialog!! + "Please check your details")
        assertEquals("Please check your details", Describe.complaint(openDialog, openDialogError, scrolled = true))

        val formBefore = screen(
            "Shop",
            "com.example.shop",
            Row(1, Kind.FIELD, "Email", value = "bad"),
            Row(2, Kind.BUTTON, "Continue"),
        )
        for (error in listOf("Required field", "Invalid email", "My card was declined", "Please check your zip code")) {
            val formAfter = formBefore.copy(rows = formBefore.rows + Row(3, Kind.TEXT, error))
            assertEquals(error, error, Describe.complaint(formBefore, formAfter))
            assertEquals(error, error, Describe.complaint(formBefore, formAfter, scrolled = true))
        }

        val nonScrollChatError = chatBefore.copy(rows = chatBefore.rows + Row(2, Kind.TEXT, "Required field"))
        assertEquals("Required field", Describe.complaint(chatBefore, nonScrollChatError, scrolled = false))
    }
}
