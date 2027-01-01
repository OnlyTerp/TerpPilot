package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class ShadeFoldedAgeTest {
    private val closed = Closed(MemoryStore())
    private val panel = FakePhone(app = "System UI", pack = "com.android.systemui").apply {
        title = "Notification shade"
        installed = listOf(
            AppInfo("Messages", "example.sms"), AppInfo("WhatsApp", "example.whatsapp"),
            AppInfo("Gmail", "example.gmail"), AppInfo("Slack", "example.slack"),
        )
    }

    private fun read(vararg labels: String): Outcome = runBlocking {
        panel.rows = labels.mapIndexed { index, label ->
            Row(index + 1, Kind.ROW, label, code = "expandableNotificationRow", holds = true)
        }
        requireNotNull(Shade.answer("Read my notifications", panel, closed))
    }

    @Test fun `a minute ago is read aloud on the device`() {
        val answer = read("Messages, •, a minute ago, Sam, Running 5 min late")
        assertTrue(answer.localOnly && answer.speakHere)
        assertEquals("Sam on Messages. Running 5 min late.", answer.say)
        assertEquals(60, Shade.age("a minute ago"))
        assertEquals(1, Shade.age("a second"))
        assertEquals(86400, Shade.age("a day"))
    }

    @Test fun `minutes with a period sort ahead of an hour`() {
        assertEquals(300, Shade.age("5 min. ago"))
        assertEquals(3600, Shade.age("an hour ago"))
        val answer = read(
            "Messages, •, an hour ago, Sam, See you soon",
            "WhatsApp, •, 5 min. ago, Maya, Gate is open",
        )
        assertEquals("Maya on WhatsApp. Gate is open. Sam on Messages. See you soon.", answer.say)
    }

    @Test fun `hours with a period keep the preview`() {
        assertEquals(7200, Shade.age("2 hr. ago"))
        assertEquals("Alex on Gmail. Lunch tomorrow.", read("Gmail, •, 2 hr. ago, Alex, Lunch tomorrow").say)
    }

    @Test fun `week labels count seven days`() {
        for (label in listOf("1w", "1 w.", "1 wk", "1 wk. ago", "1 week", "a week ago")) {
            assertEquals(label, 604800, Shade.age(label))
        }
        assertEquals(1209600, Shade.age("2 wks"))
        assertEquals(1209600, Shade.age("2 weeks ago"))
        assertEquals("Ops on Slack. Status green.", read("Slack, •, 1w, Ops, Status green").say)
    }

    @Test fun `unknown and oversized ages reject the folded row`() {
        for (label in listOf("yesterday", "99999m", "1000w", "a minutes ago", "5 min.. ago")) {
            assertNull(label, Shade.age(label))
            assertEquals(label, Status.FAIL, read("Messages, •, $label, Sam, Lunch").status)
        }
    }

    @Test fun `a minute ago keeps hidden text masked and private cards veiled`() {
        val answer = read("Messages, •, a minute ago, Sam, Content hidden")
        assertEquals(Line.Key.SHADE_HIDDEN.english, answer.say)
        closed.add(Closed.Shut("Messages", "example.sms"))
        val page = Seen.read(panel, panel.width, panel.height)
        val veiled = Shade.veiled(page, closed, panel::apps)
        assertEquals(1, veiled.hidden)
        assertTrue(veiled.rows.isEmpty())
    }
}
