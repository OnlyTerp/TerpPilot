package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*
import terp.core.Asked.Deed.*

class MessengerHeaderAndDisambiguationTest {
    private fun bar(id: Int, kind: Kind, label: String, left: Int, width: Int = 150) =
        Row(id, kind, label, box = Box(left, 80, left + width, 200))

    private fun button(label: String, id: Int = 1) =
        Row(id, Kind.BUTTON, label, box = Box(900, 1700, 1060, 1800))

    private fun text(id: Int, label: String, top: Int = 400) =
        Row(id, Kind.TEXT, label, box = Box(40, top, 1000, top + 80))

    private fun box(id: Int, label: String, value: String, top: Int = 1700) =
        Row(id, Kind.FIELD, label, value, box = Box(40, top, 880, top + 100))

    private fun page(vararg rows: Row, app: String = "Messenger", pack: String = "com.facebook.orca", title: String = app) =
        FakePhone(rows.toList(), app, pack).also { it.title = title }

    private fun messengerChat(header: String, headerWidth: Int = 360, vararg extra: Row) = page(
        bar(90, Kind.BUTTON, "Back", 0, 150),
        bar(91, Kind.BUTTON, header, 150, headerWidth),
        bar(92, Kind.BUTTON, "Audio call", 600, 150),
        bar(93, Kind.BUTTON, "Video call", 750, 150),
        bar(94, Kind.BUTTON, "Info", 900, 150),
        *extra,
        box(3, "Message", "On my way"),
        button("Send"),
    )

    private fun read(phone: FakePhone, id: Int = 1, known: String = ""): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to id), seen, seen.row(id), known)!!
    }

    @Test fun shortNameClickableHeaderButtonInMessengerExtractsPartner() {
        val asked = read(messengerChat("Mia", headerWidth = 240))
        assertEquals(SEND, asked.deed)
        assertEquals(listOf(Who("Mia")), asked.to)
        assertEquals(emptySet<Part>(), asked.unknown)
        assertTrue(asked.yes)
    }

    @Test fun presenceSuffixesStrippedFromChatHeader() {
        val variants = listOf(
            "Alex Rivera, Active now",
            "Alex Rivera, Active 5m ago",
            "Alex Rivera, Online",
            "Alex Rivera · Active now",
            "Alex Rivera · Offline",
            "Alex Rivera, Typing…",
            "Alex Rivera, Last seen today at 2:15 PM",
        )
        val results = variants.map { header ->
            read(messengerChat(header), known = "Alex Rivera, Active now\nAlex Rivera, Active 5m ago\nAlex Rivera, Online")
        }
        for ((header, asked) in variants.zip(results)) {
            assertEquals(header, listOf(Who("Alex Rivera")), asked.to)
            assertEquals(header, "", asked.page)
            assertEquals(header, emptySet<Part>(), asked.unknown)
            assertTrue(header, asked.yes)
        }
        // Ticking from "Active now" to "Active 5m ago" keeps the exact same approval facts.
        assertEquals(results[0], results[1])
    }

    @Test fun duplicateContactsDistinguishedByAtHandlesFlagPartWhich() {
        val handlesKnown = "Alex Smith, @alex.smith.1\nAlex Smith, @alex.smith.2"
        val bare = read(messengerChat("Alex Smith"), known = handlesKnown)
        assertEquals(listOf(Who("Alex Smith")), bare.to)
        assertEquals(setOf(Part.WHICH), bare.unknown)
        assertFalse(bare.yes)

        val withPresence = read(messengerChat("Alex Smith, Active now"), known = handlesKnown)
        assertEquals(listOf(Who("Alex Smith")), withPresence.to)
        assertEquals(setOf(Part.WHICH), withPresence.unknown)
        assertFalse(withPresence.yes)

        for (subtitleKnown in listOf("Alex Smith · Austin\nAlex Smith · Seattle", "Alex Smith, Austin\nAlex Smith, Seattle")) {
            val subtitle = read(messengerChat("Alex Smith"), known = subtitleKnown)
            assertEquals(subtitleKnown, setOf(Part.WHICH), subtitle.unknown)
            assertFalse(subtitleKnown, subtitle.yes)
        }
    }

    @Test fun headerShowingSpecificHandleClearsAmbiguity() {
        val known = "Alex Smith, @alex.smith.1\nAlex Smith, @alex.smith.2"
        val asked = read(messengerChat("Alex Smith (@alex.smith.2)"), known = known)
        assertEquals(listOf(Who("Alex Smith", "@alex.smith.2")), asked.to)
        assertEquals(emptySet<Part>(), asked.unknown)
        assertTrue(asked.yes)
    }

    @Test fun nonPersonToolbarButtonsLikeStickersStillRejected() {
        val telegram = read(
            page(
                bar(90, Kind.BUTTON, "Back", 0),
                bar(91, Kind.BUTTON, "Stickers", 400),
                bar(92, Kind.BUTTON, "Video", 750),
                text(2, "To: Mum", 500),
                box(3, "Message", "Hello"),
                button("Send"),
                app = "Chats",
                pack = "org.telegram.messenger",
            )
        )
        assertEquals(emptyList<Who>(), telegram.to)
        assertEquals(setOf(Part.WHO), telegram.unknown)
        assertFalse(telegram.yes)

        val messengerIconsOnly = read(
            page(
                bar(90, Kind.BUTTON, "Back", 0),
                bar(92, Kind.BUTTON, "Audio call", 600),
                bar(93, Kind.BUTTON, "Video call", 750),
                bar(94, Kind.BUTTON, "Info", 900),
                box(3, "Message", "Hello"),
                button("Send"),
            )
        )
        assertEquals(emptyList<Who>(), messengerIconsOnly.to)
        assertEquals(setOf(Part.WHO), messengerIconsOnly.unknown)
        assertFalse(messengerIconsOnly.yes)
    }
}
