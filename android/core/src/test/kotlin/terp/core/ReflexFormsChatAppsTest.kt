package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class ReflexFormsChatAppsTest {
    private fun chatPhone(app: String, pack: String, vararg rows: Row, change: FakePhone.() -> Unit = {}) =
        FakePhone(rows.toList(), app = app, pack = pack).apply(change)

    @Test fun draftInThisChatWorksOnMessengerAaComposerWithoutSendButton() = runBlocking {
        val hintPhone = chatPhone(
            "Messenger",
            "com.facebook.orca",
            Row(1, Kind.TEXT, "Alex"),
            Row(2, Kind.FIELD, "", hint = "Aa"),
            Row(3, Kind.BUTTON, "Like"),
        )
        val phrase = "Draft “On my way” in this chat."
        val expected = Move.Do(listOf(Step("do" to "set", "id" to 2, "value" to "On my way")))
        assertEquals(expected, Reflexes.read(phrase, hintPhone, hintPhone.apps()))

        val questions = mutableListOf<Event.Hold>()
        val result = Pilot(hintPhone, hintPhone, { null }, { null }, { questions.add(it); false }).run(phrase)
        assertEquals(Status.DONE, result.status)
        assertFalse(result.usedModel)
        assertTrue(questions.isEmpty())
        assertEquals("On my way", hintPhone.row(2)?.value)
        assertEquals(1, hintPhone.did.size)

        val labelPhone = chatPhone(
            "Messenger",
            "com.facebook.orca",
            Row(1, Kind.TEXT, "Alex"),
            Row(2, Kind.AREA, "Aa"),
            Row(3, Kind.BUTTON, "Voice message"),
        )
        assertEquals(expected, Reflexes.read(phrase, labelPhone, labelPhone.apps()))
    }

    @Test fun draftInThisChatWorksOnWhatsAppGoogleMessagesAndDiscord() {
        val phrase = "Draft \"See you at six\" in this chat"
        val cases = listOf(
            chatPhone(
                "WhatsApp",
                "com.whatsapp",
                Row(1, Kind.AREA, "Message"),
                Row(2, Kind.BUTTON, "Voice message"),
            ),
            chatPhone(
                "Messages",
                "com.google.android.apps.messaging",
                Row(1, Kind.FIELD, "", hint = "Text message"),
                Row(2, Kind.BUTTON, "Send SMS"),
            ),
            chatPhone(
                "Messages",
                "com.google.android.apps.messaging",
                Row(1, Kind.FIELD, "", hint = "RCS message"),
                Row(2, Kind.BUTTON, "Send RCS"),
            ),
            chatPhone(
                "Discord",
                "com.discord",
                Row(1, Kind.AREA, "", hint = "Message #general"),
                Row(2, Kind.BUTTON, "Record voice message"),
            ),
            chatPhone(
                "Discord",
                "com.discord",
                Row(1, Kind.AREA, "Message @Alex"),
                Row(2, Kind.BUTTON, "Voice message"),
            ),
            chatPhone(
                "Slack",
                "com.Slack",
                Row(1, Kind.FIELD, "", hint = "Message Alex"),
                Row(2, Kind.BUTTON, "Voice message"),
            ),
        )
        val expected = Move.Do(listOf(Step("do" to "set", "id" to 1, "value" to "See you at six")))
        for (phone in cases) {
            assertEquals(phone.pack, expected, Reflexes.read(phrase, phone, phone.apps()))
        }
    }

    @Test fun draftInThisChatRefusesInboxWithOnlyMetaAiSearchBar() {
        val phrase = "Draft “On my way” in this chat."
        val inboxScreens = listOf(
            chatPhone("Messenger", "com.facebook.orca", Row(1, Kind.FIELD, "Ask Meta AI or Search")),
            chatPhone("Messenger", "com.facebook.orca", Row(1, Kind.FIELD, "", hint = "Ask Meta AI or Search")),
            chatPhone("Messenger", "com.facebook.orca", Row(1, Kind.FIELD, "Ask Meta AI")),
            chatPhone("Messenger", "com.facebook.orca", Row(1, Kind.FIELD, "Search")),
            chatPhone("WhatsApp", "com.whatsapp", Row(1, Kind.FIELD, "", hint = "Ask Meta AI or Search")),
            chatPhone("WhatsApp", "com.whatsapp", Row(1, Kind.FIELD, "Search...")),
            chatPhone("Messenger", "com.facebook.orca", Row(1, Kind.FIELD, "Group name")),
            chatPhone("WhatsApp", "com.whatsapp", Row(1, Kind.FIELD, "Aa")),
        )
        for (phone in inboxScreens) {
            assertNull(phone.rows.first().name, Reflexes.read(phrase, phone, phone.apps()))
        }
    }

    @Test fun draftInThisChatRefusesNonEmptyComposerOrMultipleBoxes() {
        val phrase = "Draft “On my way” in this chat."
        val rejected = listOf(
            chatPhone("Messenger", "com.facebook.orca", Row(1, Kind.FIELD, "Aa", value = "Already typing")),
            chatPhone("WhatsApp", "com.whatsapp", Row(1, Kind.AREA, "Message", value = "Existing draft")),
            chatPhone(
                "Messenger",
                "com.facebook.orca",
                Row(1, Kind.FIELD, "Search"),
                Row(2, Kind.FIELD, "Aa"),
            ),
            chatPhone(
                "Messages",
                "com.google.android.apps.messaging",
                Row(1, Kind.FIELD, "To"),
                Row(2, Kind.FIELD, "Text message"),
            ),
            chatPhone("Messenger", "com.facebook.orca", Row(1, Kind.FIELD, "Aa", enabled = false)),
            chatPhone("Messenger", "com.facebook.orca", Row(1, Kind.FIELD, "Aa", secret = true)),
            chatPhone("Messenger", "com.facebook.orca", Row(1, Kind.FIELD, "Aa", web = true)),
            chatPhone("Messenger", "com.facebook.orca", Row(1, Kind.FIELD, "Aa")) { partial = true },
            chatPhone("Messenger", "com.facebook.orca", Row(1, Kind.FIELD, "Aa")) { dialog = listOf("Discard draft?") },
            chatPhone("Messenger", "com.facebook.orca", Row(1, Kind.FIELD, "Aa")) { closed = "Private" },
        )
        for (phone in rejected) {
            assertNull(Reflexes.read(phrase, phone, phone.apps()))
        }
    }

    @Test fun draftInThisChatNeverEmitsSendStep() = runBlocking {
        val phrase = "Draft \"Hello there\" in this conversation"
        val phones = listOf(
            chatPhone(
                "Messenger",
                "com.facebook.orca",
                Row(1, Kind.FIELD, "", hint = "Aa"),
                Row(2, Kind.BUTTON, "Send"),
            ),
            chatPhone(
                "Messages",
                "com.google.android.apps.messaging",
                Row(1, Kind.FIELD, "RCS message"),
                Row(2, Kind.BUTTON, "Send RCS"),
            ),
            chatPhone(
                "Discord",
                "com.discord",
                Row(1, Kind.AREA, "Message #general"),
                Row(2, Kind.BUTTON, "Send"),
            ),
        )
        for (phone in phones) {
            val move = Reflexes.read(phrase, phone, phone.apps()) as? Move.Do
            assertNotNull(phone.pack, move)
            val step = move!!.steps.single()
            assertEquals("set", step.act)
            assertEquals(1, step.id)
            assertEquals("Hello there", step.string("value"))

            val questions = mutableListOf<Event.Hold>()
            val result = Pilot(phone, phone, { null }, { null }, { questions.add(it); false }).run(phrase)
            assertEquals(Status.DONE, result.status)
            assertTrue(questions.isEmpty())
            assertEquals(1, phone.did.size)
            assertTrue(phone.did.none { it.startsWith("press ") || it.startsWith("key ") })
            assertTrue(phone.served.isEmpty())

            assertNull(Reflexes.read("Draft \"Hello there\" in this chat and send", phone, phone.apps()))
        }
    }
}
