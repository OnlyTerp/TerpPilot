package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*
import terp.core.Asked.Deed.*

class ChannelAndHandleHintTest {
    private fun button(label: String, id: Int = 1) =
        Row(id, Kind.BUTTON, label, box = Box(900, 1700, 1060, 1800))

    private fun text(id: Int, label: String, top: Int = 1580) =
        Row(id, Kind.TEXT, label, box = Box(40, top, 1000, top + 70))

    private fun box(id: Int, label: String, value: String, hint: String = "", top: Int = 1700) =
        Row(id, Kind.FIELD, label, value, hint = hint, box = Box(40, top, 880, top + 100))

    private fun page(vararg rows: Row, app: String, pack: String, title: String = app) =
        FakePhone(rows.toList(), app, pack).also { it.title = title }

    private fun read(phone: FakePhone, id: Int = 1): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to id), seen, seen.row(id))!!
    }

    @Test fun discordLowercaseChannelHintExtractsChannelTarget() {
        val asked = read(
            page(
                box(3, "", "Build is green", hint = "Message #general"),
                button("Send"),
                app = "Discord",
                pack = "com.discord",
            )
        )
        assertEquals(SEND, asked.deed)
        assertEquals(listOf(Who("#general")), asked.to)
        assertEquals(emptySet<Part>(), asked.unknown)
        assertTrue(asked.yes)
    }

    @Test fun slackAndInstagramLowercaseHandleHintExtractsHandle() {
        val slack = read(
            page(
                box(3, "", "Can you review this?", hint = "Message @alex_dev"),
                button("Send"),
                app = "Slack",
                pack = "com.slack",
            )
        )
        assertEquals(listOf(Who("@alex_dev")), slack.to)
        assertEquals(emptySet<Part>(), slack.unknown)
        assertTrue(slack.yes)

        val instagram = read(
            page(
                box(3, "", "Thanks!", hint = "Reply to @priya"),
                button("Send"),
                app = "Instagram",
                pack = "com.instagram.android",
            )
        )
        assertEquals(listOf(Who("@priya")), instagram.to)
        assertEquals(emptySet<Part>(), instagram.unknown)
        assertTrue(instagram.yes)
    }

    @Test fun lowercasePlainHintWithoutSigilStillRejected() {
        for (hint in listOf("Message here", "Message everyone")) {
            val asked = read(
                page(
                    box(3, "", "Hello", hint = hint),
                    button("Send"),
                    app = "Discord",
                    pack = "com.discord",
                )
            )
            assertEquals(hint, emptyList<Who>(), asked.to)
            assertEquals(hint, setOf(Part.WHO), asked.unknown)
            assertFalse(hint, asked.yes)
        }
    }

    @Test fun facebookReplyingToBannerStripsCancelSuffix() {
        for (banner in listOf(
            "Replying to Alex Rivera · Cancel",
            "Replying to Alex Rivera • Cancel",
            "Replying to Alex Rivera's comment",
            "Replying to Alex Rivera’s comment",
            "Replying to Alex Rivera's comment · Cancel",
        )) {
            val asked = read(
                page(
                    text(2, banner),
                    box(3, "Write a reply...", "Sounds good!"),
                    button("Send"),
                    app = "Facebook",
                    pack = "com.facebook.katana",
                )
            )
            assertEquals(banner, SEND, asked.deed)
            assertEquals(banner, listOf(Who("Alex Rivera")), asked.to)
            assertEquals(banner, emptySet<Part>(), asked.unknown)
            assertTrue(banner, asked.yes)
        }
    }

    @Test fun capitalizedNameHintContinuesToWork() {
        val asked = read(
            page(
                box(3, "", "See you soon", hint = "Message Priya"),
                button("Send"),
                app = "Messages",
                pack = "com.google.android.apps.messaging",
            )
        )
        assertEquals(listOf(Who("Priya")), asked.to)
        assertEquals(emptySet<Part>(), asked.unknown)
        assertTrue(asked.yes)
    }
}
