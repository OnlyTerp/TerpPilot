package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*
import terp.core.Asked.Deed.*

class ChatVoiceVideoCallTest {
    private fun bar(id: Int, kind: Kind, label: String, left: Int, width: Int = 150) =
        Row(id, kind, label, box = Box(left, 80, left + width, 200))

    private fun button(label: String, id: Int = 1, top: Int = 1700) =
        Row(id, Kind.BUTTON, label, box = Box(100, top, 980, top + 100))

    private fun box(id: Int, label: String, value: String = "", top: Int = 1700) =
        Row(id, Kind.FIELD, label, value, box = Box(40, top, 880, top + 100))

    private fun page(vararg rows: Row, app: String, pack: String, title: String = app) =
        FakePhone(rows.toList(), app, pack).also { it.title = title }

    private fun read(phone: FakePhone, id: Int = 1): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to id), seen, seen.row(id))!!
    }

    @Test fun audioCallNamedContactExtractsCallDeedAndCallee() {
        val phone = page(
            button("Audio call Alex Rivera"),
            app = "Messenger",
            pack = "com.facebook.orca",
        )
        val asked = read(phone)
        assertEquals(CALL, asked.deed)
        assertEquals(listOf(Who("Alex Rivera")), asked.to)
        assertEquals(emptySet<Part>(), asked.unknown)
        assertTrue(asked.yes)
    }

    @Test fun startVideoCallWithNameExtractsCalleeFromLabel() {
        val phone = page(
            button("Start a video call with Priya"),
            app = "Messenger",
            pack = "com.facebook.orca",
        )
        val asked = read(phone)
        assertEquals(CALL, asked.deed)
        assertEquals(listOf(Who("Priya")), asked.to)
        assertEquals(emptySet<Part>(), asked.unknown)
        assertTrue(asked.yes)
    }

    @Test fun discordJoinVoiceAndMessengerJoinCallMapToCallWithGroupWho() {
        val discord = read(
            page(
                bar(90, Kind.BUTTON, "Back", 0),
                bar(91, Kind.TEXT, "Design Standup", 200, 500),
                bar(92, Kind.BUTTON, "More options", 900),
                button("Join Voice"),
                app = "Discord",
                pack = "com.discord",
            )
        )
        assertEquals(CALL, discord.deed)
        assertEquals(listOf(Who("Design Standup")), discord.to)
        assertEquals(emptySet<Part>(), discord.unknown)
        assertTrue(discord.yes)

        val messenger = read(
            page(
                bar(90, Kind.BUTTON, "Back", 0),
                bar(91, Kind.TEXT, "Weekend Trip", 200, 500),
                bar(92, Kind.BUTTON, "Info", 900),
                button("Join call", top = 260),
                box(3, "Message"),
                app = "Messenger",
                pack = "com.facebook.orca",
            )
        )
        assertEquals(CALL, messenger.deed)
        assertEquals(listOf(Who("Weekend Trip")), messenger.to)
        assertEquals(emptySet<Part>(), messenger.unknown)
        assertTrue(messenger.yes)
    }

    @Test fun messengerAudioAndVideoToolbarButtonsResolveCallDeedAndAction() = runBlocking {
        for ((label, command) in listOf("Audio" to "press audio", "Video" to "press video")) {
            val phone = page(
                bar(90, Kind.BUTTON, "Back", 0),
                bar(91, Kind.TEXT, "Priya", 200, 400),
                bar(1, Kind.BUTTON, label, 650),
                bar(92, Kind.BUTTON, "Info", 900),
                box(3, "Message"),
                app = "Messenger",
                pack = "com.facebook.orca",
            )
            val holds = mutableListOf<Event.Hold>()
            val result = Pilot(phone, phone, { null }, { null }, { holds += it; false }).run(command)
            assertEquals(label, Status.DECLINED, result.status)
            assertTrue(label, phone.did.isEmpty())
            val hold = holds.single()
            val asked = requireNotNull(hold.asked)
            assertEquals(label, CALL, asked.deed)
            assertEquals(label, listOf(Who("Priya")), asked.to)
            assertEquals(label, emptySet<Part>(), asked.unknown)
            assertTrue(label, asked.yes)
            assertEquals(label, Event.Hold.Action.CALL, hold.action)
        }
    }

    @Test fun callButtonWithNoVisiblePartnerStillFailsWithPartWho() {
        val video = read(
            page(
                bar(90, Kind.BUTTON, "Back", 0),
                bar(1, Kind.BUTTON, "Video", 750),
                bar(92, Kind.BUTTON, "Info", 900),
                box(3, "Message"),
                app = "Messenger",
                pack = "com.facebook.orca",
            )
        )
        assertEquals(CALL, video.deed)
        assertEquals(emptyList<Who>(), video.to)
        assertEquals(setOf(Part.WHO), video.unknown)
        assertFalse(video.yes)

        val joinCall = read(
            page(
                button("Join call", top = 260),
                box(3, "Message"),
                app = "Messenger",
                pack = "com.facebook.orca",
            )
        )
        assertEquals(CALL, joinCall.deed)
        assertEquals(emptyList<Who>(), joinCall.to)
        assertEquals(setOf(Part.WHO), joinCall.unknown)
        assertFalse(joinCall.yes)
    }
}
