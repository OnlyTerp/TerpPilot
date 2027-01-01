package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class MapsRouteEditTest {
    private class ScriptedBrain(vararg turns: String) : Brain {
        private val queue = ArrayDeque(turns.toList())
        override val name = "Scripted"
        override val room = 9000
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String =
            (queue.removeFirstOrNull() ?: """{"do":"fail","say":"No reply left."}""").also(onText)
    }

    private val click = Step("do" to "click", "id" to 1)
    private val labels = listOf("Remove stop", "REMOVE STOP", "Remove stop 2", "Remove Central Station from route",
        "Swap start and destination", "Reverse start and destination", "Leave now")

    private fun route(target: Row, vararg more: Row, app: String = "Maps", pack: String = "com.google.android.apps.maps") =
        FakePhone(listOf(Row(10, Kind.BUTTON, "Your location"), Row(11, Kind.BUTTON, "Central Station"), target) + more, app, pack)
    private fun route(label: String) = route(Row(1, Kind.BUTTON, label))
    private fun seen(phone: FakePhone) = Seen.read(phone, phone.width, phone.height)
    private fun review(page: Seen) = Facts.read(click, page, page.row(1))!!

    private fun staysWithoutAYes(why: String, page: Seen) {
        val asked = review(page)
        assertFalse(why, asked.mapsRouteEdit)
        assertFalse(why, asked.yes)
    }

    @Test fun eachRouteEditAsksAndCanBeApproved() {
        for (label in labels) for (kind in listOf(Kind.BUTTON, Kind.ROW)) {
            val phone = route(Row(1, kind, label))
            assertNotNull("$kind $label", Gate.riskPrompt(click, phone))
            val asked = review(seen(phone))
            assertTrue("$kind $label", asked.mapsRouteEdit && asked.yes && Gate.knownPress(asked))
            assertEquals(label, asked.word)
            assertEquals(Asked.Deed.PRESS, asked.deed)
        }
    }

    @Test fun aNoPressesNothing() = runBlocking {
        for (label in labels) {
            val phone = route(label)
            val holds = mutableListOf<Event.Hold>()
            val brain = ScriptedBrain("""{"do":"click","id":1}{"do":"look"}""")
            val result = Pilot(phone, phone, { brain }, { null }, { holds += it; false }).run("Change this route")
            assertEquals(label, Status.DECLINED, result.status)
            assertEquals(label, true, holds.single().asked?.mapsRouteEdit)
            assertEquals(label, Event.Hold.Action.PRESS, holds.single().action)
            assertTrue(label, phone.did.isEmpty())
        }
    }

    @Test fun twoEqualRemoveStopButtonsStayWithoutAYes() {
        val phone = route(Row(1, Kind.BUTTON, "Remove stop"), Row(2, Kind.BUTTON, "Remove stop"))
        assertNotNull(Gate.riskPrompt(click, phone))
        staysWithoutAYes("two equal buttons", seen(phone))
    }

    @Test fun otherRemovalsStayWithoutAYes() {
        for (label in listOf("Remove", "Delete", "Remove from saved")) {
            val phone = route(label)
            assertNotNull(label, Gate.riskPrompt(click, phone))
            staysWithoutAYes(label, seen(phone))
        }
    }

    @Test fun leaveNowInAMeetingOrChatIsUnchanged() {
        for ((app, pack) in listOf("Zoom" to "us.zoom.videomeetings", "WhatsApp" to "com.whatsapp")) {
            val phone = route(Row(1, Kind.BUTTON, "Leave now"), app = app, pack = pack)
            assertNotNull(app, Gate.riskPrompt(click, phone))
            staysWithoutAYes(app, seen(phone))
        }
    }

    @Test fun anIncompleteOrCoveredPageStaysWithoutAYes() {
        for (label in labels) {
            val loading = route(label).apply { partial = true }
            val covered = route(label).apply { dialog = listOf("Route options") }
            for (phone in listOf(loading, covered)) {
                assertNotNull(label, Gate.riskPrompt(click, phone))
                staysWithoutAYes(label, seen(phone))
            }
            val page = seen(route(label))
            staysWithoutAYes(label, page.copy(hidden = 1))
            for (row in listOf(Row(2, Kind.FIELD, "Password", secret = true), Row(2, Kind.TEXT, "Toll $4.50"), Row(2, Kind.TEXT, "Payment")))
                staysWithoutAYes("$label beside ${row.label}", page.copy(rows = page.rows + row))
        }
    }
}
