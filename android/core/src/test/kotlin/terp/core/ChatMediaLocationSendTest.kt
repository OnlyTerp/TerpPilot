package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*
import terp.core.Asked.Deed.*

class ChatMediaLocationSendTest {
    private fun bar(id: Int, kind: Kind, label: String, left: Int, width: Int = 150) =
        Row(id, kind, label, box = Box(left, 80, left + width, 200))

    private fun button(label: String, id: Int = 1) =
        Row(id, Kind.BUTTON, label, box = Box(700, 1700, 1060, 1800))

    private fun box(id: Int, label: String, value: String = "", top: Int = 1700) =
        Row(id, Kind.FIELD, label, value, box = Box(40, top, 680, top + 100))

    private fun page(vararg rows: Row, app: String, pack: String, title: String = app) =
        FakePhone(rows.toList(), app, pack).also { it.title = title }

    private fun chat(name: String, vararg rows: Row, app: String = "Messenger", pack: String = "com.facebook.orca") =
        page(
            bar(90, Kind.BUTTON, "Back", 0),
            bar(91, Kind.TEXT, name, 200, 400),
            bar(92, Kind.BUTTON, "Info", 900),
            *rows,
            app = app,
            pack = pack,
        )

    private fun read(phone: FakePhone, id: Int = 1): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to id), seen, seen.row(id))!!
    }

    @Test fun messengerGallerySendCountButtonsExtractItemsAndRecipient() {
        for ((label, expectedThing) in listOf(
            "Send 1" to "1 item",
            "Send (2)" to "2 items",
            "Send 2 photos" to "2 photos",
        )) {
            val asked = read(chat("Alex", button(label)))
            assertEquals(label, SEND, asked.deed)
            assertEquals(label, listOf(Who("Alex")), asked.to)
            assertEquals(label, listOf(expectedThing), asked.things)
            assertEquals(label, emptySet<Part>(), asked.unknown)
            assertTrue(label, asked.yes)
        }
    }

    @Test fun whatsappAndMessengerLocationSendButtonsExtractLocationThing() {
        val whatsapp = read(chat("Priya", button("Send your current location"), app = "WhatsApp", pack = "com.whatsapp"))
        assertEquals(SEND, whatsapp.deed)
        assertEquals(listOf(Who("Priya")), whatsapp.to)
        assertEquals(listOf("current location"), whatsapp.things)
        assertEquals(emptySet<Part>(), whatsapp.unknown)
        assertTrue(whatsapp.yes)

        val messenger = read(chat("Alex", button("Share live location"), app = "Messenger", pack = "com.facebook.orca"))
        assertEquals(SEND, messenger.deed)
        assertEquals(listOf(Who("Alex")), messenger.to)
        assertEquals(listOf("live location"), messenger.things)
        assertEquals(emptySet<Part>(), messenger.unknown)
        assertTrue(messenger.yes)
    }

    @Test fun sendVoiceMessageWithEmptyTextBoxIsApprovable() {
        val asked = read(chat("Alex", box(3, "Message", ""), button("Send voice message")))
        assertEquals(SEND, asked.deed)
        assertEquals(listOf(Who("Alex")), asked.to)
        assertEquals(listOf("voice message"), asked.things)
        assertEquals(emptySet<Part>(), asked.unknown)
        assertTrue(asked.yes)
    }

    @Test fun mediaOrLocationSendWithoutRecipientStillBlocked() {
        for (label in listOf("Send 2 photos", "Send (2)", "Send your current location", "Share live location", "Send voice message")) {
            val asked = read(page(button(label), app = "Messenger", pack = "com.facebook.orca"))
            assertEquals(label, SEND, asked.deed)
            assertEquals(label, emptyList<Who>(), asked.to)
            assertEquals(label, setOf(Part.WHO), asked.unknown)
            assertFalse(label, asked.yes)
        }
    }

    @Test fun dontSendRefusalBlocksHoldOnVoiceMessage() {
        val step = Step("do" to "hold", "id" to 1)
        for ((app, pack) in listOf("WhatsApp" to "com.whatsapp", "Messenger" to "com.facebook.orca")) {
            for (label in listOf("Voice message", "Record voice message")) {
                val phone = chat("Alex", box(3, "Message", ""), button(label), app = app, pack = pack)
                val ruled = Gate.ruledOutLine(step, phone, "don't send")
                assertEquals("$app / $label", Line(Line.Key.RULED_OUT_SEND), ruled)
            }
        }
    }
}
