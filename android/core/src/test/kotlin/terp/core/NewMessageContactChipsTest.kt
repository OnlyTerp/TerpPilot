package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Deed
import terp.core.Asked.Part
import terp.core.Asked.Who

class NewMessageContactChipsTest {
    private fun bar(id: Int, kind: Kind, label: String, left: Int) =
        Row(id, kind, label, box = Box(left, 80, left + 180, 200))

    private fun screen(
        vararg rows: Row,
        app: String,
        pack: String,
        title: String = "New message",
    ) = FakePhone(rows.toList(), app, pack).also { it.title = title }

    private fun read(phone: FakePhone, id: Int = 1): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to id), seen, seen.row(id))!!
    }

    @Test fun messengerNewMessageContactChipBesideEmptyToFieldExtractsWho() {
        val phone = screen(
            Row(2, Kind.TEXT, "To:", box = Box(20, 300, 100, 400)),
            Row(3, Kind.BUTTON, "Priya Shah", box = Box(120, 310, 420, 390)),
            Row(4, Kind.FIELD, "To", "", box = Box(440, 300, 1020, 400)),
            Row(5, Kind.FIELD, "Message", "On my way", box = Box(40, 1700, 860, 1800)),
            Row(1, Kind.BUTTON, "Send", box = Box(880, 1700, 1040, 1800)),
            app = "Messenger",
            pack = "com.facebook.orca",
        )
        val asked = read(phone)
        assertEquals(Deed.SEND, asked.deed)
        assertEquals(listOf(Who("Priya Shah")), asked.to)
        assertEquals("On my way", asked.body)
        assertTrue(asked.yes)
    }

    @Test fun multipleChatChipsExtractMultipleDistinctRecipients() {
        for ((app, pack) in listOf(
            "Messenger" to "com.facebook.orca",
            "WhatsApp" to "com.whatsapp",
            "Telegram" to "org.telegram.messenger",
            "Messages" to "com.samsung.android.messaging",
        )) {
            val phone = screen(
                Row(3, Kind.BUTTON, "Priya Shah", box = Box(40, 310, 320, 390)),
                Row(4, Kind.ROW, "Tom Becker", box = Box(340, 310, 620, 390)),
                Row(5, Kind.FIELD, "To", "", box = Box(640, 300, 1020, 400)),
                Row(6, Kind.FIELD, "Message", "Dinner at 7?", box = Box(40, 1700, 860, 1800)),
                Row(1, Kind.BUTTON, "Send", box = Box(880, 1700, 1040, 1800)),
                app = app,
                pack = pack,
            )
            val asked = read(phone)
            assertEquals(pack, Deed.SEND, asked.deed)
            assertEquals(pack, listOf(Who("Priya Shah"), Who("Tom Becker")), asked.to)
            assertTrue(pack, asked.yes)
        }
    }

    @Test fun googleMessagesPhoneNumberChipExtractsNumber() {
        val phone = screen(
            Row(3, Kind.BUTTON, "+1 415 555 0199", box = Box(40, 310, 420, 390)),
            Row(4, Kind.FIELD, "To", "", box = Box(440, 300, 1020, 400)),
            Row(5, Kind.FIELD, "Text message", "Running 5 mins late", box = Box(40, 1700, 860, 1800)),
            Row(1, Kind.BUTTON, "Send", box = Box(880, 1700, 1040, 1800)),
            app = "Messages",
            pack = "com.google.android.apps.messaging",
        )
        val asked = read(phone)
        assertEquals(Deed.SEND, asked.deed)
        assertEquals(listOf(Who("", "+1 415 555 0199")), asked.to)
        assertEquals("Running 5 mins late", asked.body)
        assertTrue(asked.yes)
    }

    @Test fun chipWithRemoveSuffixStripsAccessibilityTail() {
        val phone = screen(
            Row(3, Kind.BUTTON, "Priya Shah, remove", box = Box(40, 310, 360, 390)),
            Row(4, Kind.ROW, "Remove Tom Becker", box = Box(380, 310, 700, 390)),
            Row(5, Kind.BUTTON, "Remove", box = Box(710, 310, 790, 390)),
            Row(6, Kind.FIELD, "To", "", box = Box(800, 300, 1020, 400)),
            Row(7, Kind.FIELD, "Message", "See you soon", box = Box(40, 1700, 860, 1800)),
            Row(1, Kind.BUTTON, "Send", box = Box(880, 1700, 1040, 1800)),
            app = "Messenger",
            pack = "com.facebook.orca",
        )
        val asked = read(phone)
        assertEquals(Deed.SEND, asked.deed)
        assertEquals(listOf(Who("Priya Shah"), Who("Tom Becker")), asked.to)
        assertTrue(asked.yes)

        val phoneChip = screen(
            Row(3, Kind.BUTTON, "(415) 555-0199, remove", box = Box(40, 310, 420, 390)),
            Row(4, Kind.FIELD, "To", "", box = Box(440, 300, 1020, 400)),
            Row(5, Kind.FIELD, "Text message", "Here now", box = Box(40, 1700, 860, 1800)),
            Row(1, Kind.BUTTON, "Send", box = Box(880, 1700, 1040, 1800)),
            app = "Messages",
            pack = "com.google.android.apps.messaging",
        )
        val phoneAsked = read(phoneChip)
        assertEquals(listOf(Who("", "(415) 555-0199")), phoneAsked.to)
        assertTrue(phoneAsked.yes)
    }

    @Test fun gmailEmptyToWithNoEmailChipStillRequiresManualReview() {
        fun gmail(vararg extra: Row) = screen(
            bar(90, Kind.BUTTON, "Navigate up", 0),
            bar(91, Kind.TEXT, "Compose", 200),
            bar(92, Kind.BUTTON, "Attach file", 700),
            bar(1, Kind.BUTTON, "Send", 880),
            Row(2, Kind.FIELD, "To", "", box = Box(40, 300, 880, 400)),
            *extra,
            Row(4, Kind.AREA, "Compose email", "Hello", box = Box(40, 560, 880, 800)),
            app = "Gmail",
            pack = "com.google.android.gm",
            title = "Compose",
        )

        for (bad in listOf(
            gmail(),
            gmail(Row(5, Kind.TEXT, "To: Mum", box = Box(40, 1200, 880, 1280))),
            gmail(Row(5, Kind.BUTTON, "Dropdown", box = Box(900, 310, 1020, 390))),
            gmail(Row(5, Kind.BUTTON, "Priya", box = Box(200, 310, 500, 390))),
        )) {
            val asked = read(bad)
            assertEquals(Deed.SEND, asked.deed)
            assertEquals(setOf(Part.WHO), asked.unknown)
            assertFalse(asked.yes)
        }

        val withEmailChip = read(gmail(Row(5, Kind.BUTTON, "priya@example.com, remove", box = Box(200, 310, 700, 390))))
        assertEquals(listOf(Who("", "priya@example.com")), withEmailChip.to)
        assertTrue(withEmailChip.yes)
    }
}
