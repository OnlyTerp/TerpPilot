package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Deed
import terp.core.Asked.Part
import terp.core.Asked.Who

class MessengerForwardSheetTest {
    private fun bar(id: Int, kind: Kind, label: String, left: Int, code: String = "") =
        Row(id, kind, label, box = Box(left, 80, left + 200, 200), code = code)

    private fun contact(id: Int, name: String, top: Int) =
        Row(id, Kind.TEXT, name, box = Box(40, top, 700, top + 100))

    private fun sendBtn(id: Int, top: Int, label: String = "Send") =
        Row(id, Kind.BUTTON, label, box = Box(800, top, 1020, top + 100))

    private fun sheet(
        vararg rows: Row,
        app: String = "Messenger",
        pack: String = "com.facebook.orca",
        title: String = "Forward",
    ) = FakePhone(rows.toList(), app, pack).also { it.title = title }

    private fun read(phone: FakePhone, id: Int): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to id), seen, seen.row(id))!!
    }

    @Test fun twinSendButtonOnMessengerForwardSheetExtractsAdjacentContactOnly() {
        val phone = sheet(
            bar(90, Kind.BUTTON, "Back", 0),
            bar(91, Kind.TEXT, "Family Group", 220, code = "toolbar_title"),
            Row(10, Kind.TEXT, "Meet at the north gate at 6pm", box = Box(40, 260, 1000, 340), code = "forwarded_message"),
            contact(2, "Priya Shah", 600),
            sendBtn(1, 600),
            contact(4, "Tom Becker", 760),
            sendBtn(3, 760),
        )

        val priya = read(phone, id = 1)
        assertEquals(Deed.SEND, priya.deed)
        assertEquals(listOf(Who("Priya Shah")), priya.to)
        assertEquals(listOf("Meet at the north gate at 6pm"), priya.things)
        assertTrue(priya.yes)

        val tom = read(phone, id = 3)
        assertEquals(Deed.SEND, tom.deed)
        assertEquals(listOf(Who("Tom Becker")), tom.to)
        assertEquals(listOf("Meet at the north gate at 6pm"), tom.things)
        assertTrue(tom.yes)
    }

    @Test fun twinSendWithOptionalMessageIncludesBothRecipientAndText() {
        val phone = sheet(
            bar(90, Kind.BUTTON, "Back", 0),
            bar(91, Kind.TEXT, "Send in Messenger", 220),
            Row(10, Kind.TEXT, "Local Bakery: Free croissants until noon", box = Box(40, 240, 1000, 320), code = "content_preview_text"),
            Row(11, Kind.FIELD, "", value = "Want to grab one?", hint = "Write a message...", box = Box(40, 360, 1000, 460)),
            contact(2, "Priya Shah", 600),
            sendBtn(1, 600),
            contact(4, "Tom Becker", 760),
            sendBtn(3, 760),
            app = "Facebook",
            pack = "com.facebook.katana",
            title = "Send in Messenger",
        )

        val asked = read(phone, id = 3)
        assertEquals(Deed.SEND, asked.deed)
        assertEquals(listOf(Who("Tom Becker")), asked.to)
        assertEquals("Want to grab one?", asked.body)
        assertEquals(listOf("Local Bakery: Free croissants until noon"), asked.things)
        assertTrue(asked.yes)
    }

    @Test fun twinSendWithSharedPostPreviewAndEmptyNoteIsApprovable() {
        val withTextPreview = sheet(
            Row(10, Kind.TEXT, "Priya: Weekend hike photos", box = Box(40, 240, 1000, 320), code = "content_preview_text"),
            Row(11, Kind.FIELD, "", value = "", hint = "Write a message...", box = Box(40, 360, 1000, 460)),
            contact(2, "Mia Chen", 600),
            sendBtn(1, 600),
            contact(4, "Alex Kim", 760),
            sendBtn(3, 760),
            app = "Instagram",
            pack = "com.instagram.android",
            title = "Send to",
        )
        val textPreviewed = read(withTextPreview, id = 1)
        assertEquals(Deed.SEND, textPreviewed.deed)
        assertEquals(listOf(Who("Mia Chen")), textPreviewed.to)
        assertEquals(listOf("Priya: Weekend hike photos"), textPreviewed.things)
        assertTrue(textPreviewed.yes)

        val withPhotoPreview = sheet(
            Row(10, Kind.IMAGE, "Photo", box = Box(40, 240, 300, 360)),
            Row(11, Kind.FIELD, "", value = "", hint = "Write a message...", box = Box(40, 380, 1000, 480)),
            contact(2, "Mia Chen", 600),
            sendBtn(1, 600),
            contact(4, "Alex Kim", 760),
            sendBtn(3, 760),
            app = "Instagram",
            pack = "com.instagram.android",
            title = "Send to",
        )
        val photoPreviewed = read(withPhotoPreview, id = 3)
        assertEquals(Deed.SEND, photoPreviewed.deed)
        assertEquals(listOf(Who("Alex Kim")), photoPreviewed.to)
        assertEquals(listOf("Photo"), photoPreviewed.things)
        assertTrue(photoPreviewed.yes)
    }

    @Test fun forwardToNamedContactExtractsWhoAndSendDeed() {
        val phone = sheet(
            Row(10, Kind.TEXT, "Forwarded: Dinner at 7pm", box = Box(40, 240, 1000, 320)),
            Row(1, Kind.BUTTON, "Forward to Priya", box = Box(100, 1600, 980, 1720)),
        )
        assertNotNull(Gate.risk(Step("do" to "click", "id" to 1), phone))

        val asked = read(phone, id = 1)
        assertEquals(Deed.SEND, asked.deed)
        assertEquals(listOf(Who("Priya")), asked.to)
        assertEquals(listOf("Forwarded: Dinner at 7pm"), asked.things)
        assertTrue(asked.yes)

        for (label in listOf("Forward", "Forward now", "Forward message", "Forward it")) {
            val btn = Row(1, Kind.BUTTON, label, box = Box(100, 1600, 980, 1720))
            val forwardPage = sheet(
                Row(2, Kind.TEXT, "Priya", box = Box(40, 200, 800, 280), code = "recipient_name"),
                Row(10, Kind.TEXT, "Dinner at 7pm", box = Box(40, 300, 1000, 380), code = "forwarded_message"),
                btn,
            )
            val f = read(forwardPage, id = 1)
            assertEquals(label, Deed.SEND, f.deed)
            assertEquals(label, listOf(Who("Priya")), f.to)
            assertEquals(label, listOf("Dinner at 7pm"), f.things)
            assertTrue(label, f.yes)
        }
    }

    @Test fun twinSendWithBlankAdjacentRowForcesManualReview() {
        val blankBesideWithPreview = sheet(
            bar(90, Kind.BUTTON, "Back", 0),
            bar(91, Kind.TEXT, "Family Group", 220, code = "toolbar_title"),
            Row(10, Kind.TEXT, "Meet at the north gate at 6pm", box = Box(40, 260, 1000, 340), code = "forwarded_message"),
            contact(2, "", 600),
            sendBtn(1, 600),
            contact(4, "Tom Becker", 760),
            sendBtn(3, 760),
        )
        val missingWho = read(blankBesideWithPreview, id = 1)
        assertEquals(Deed.SEND, missingWho.deed)
        assertEquals(emptyList<Who>(), missingWho.to)
        assertEquals(setOf(Part.WHO), missingWho.unknown)
        assertFalse(missingWho.yes)

        val blankBesideAndNoPreview = sheet(
            bar(90, Kind.BUTTON, "Back", 0),
            bar(91, Kind.TEXT, "Family Group", 220, code = "toolbar_title"),
            Row(11, Kind.FIELD, "", value = "", hint = "Write a message...", box = Box(40, 360, 1000, 460)),
            contact(2, "", 600),
            sendBtn(1, 600),
            contact(4, "Tom Becker", 760),
            sendBtn(3, 760),
        )
        val missingBoth = read(blankBesideAndNoPreview, id = 1)
        assertEquals(Deed.SEND, missingBoth.deed)
        assertEquals(emptyList<Who>(), missingBoth.to)
        assertEquals(setOf(Part.WHO, Part.WHAT), missingBoth.unknown)
        assertFalse(missingBoth.yes)
    }
}
