package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class ShadePrivateTitleTest {
    private val closed = Closed(MemoryStore())
    private val panel = FakePhone(app = "System UI", pack = "com.android.systemui").apply {
        title = "Notification shade"
        installed = listOf(AppInfo("Messages", "example.sms"))
    }

    private fun folded(title: String) = listOf(
        Row(1, Kind.ROW, "Messages, •, now, $title, Agenda", code = "expandableNotificationRow",
            holds = true, box = Box(40, 100, 1040, 400)),
        Row(2, Kind.BUTTON, "Reply", code = "action0", box = Box(180, 300, 400, 360)),
    )

    private fun adjacent(start: Int, title: String, body: String) = listOf(
        Row(start, Kind.TEXT, "Messages", code = "app_name_text"),
        Row(start + 1, Kind.TEXT, "now", code = "time"),
        Row(start + 2, Kind.TEXT, title, code = "conversation_text"),
        Row(start + 3, Kind.TEXT, body, code = "message_text"),
        Row(start + 4, Kind.BUTTON, "Reply", code = "reply_icon_action"),
    )

    private fun veiled(): Seen = Shade.veiled(Seen.read(panel, panel.width, panel.height), closed, panel::apps)

    @Test fun `a folded private title hides the card and its reply once`() {
        closed.add(Closed.Shut("Project Amber"))
        panel.rows = folded("Project Amber")
        val page = veiled()
        assertTrue(page.rows.isEmpty())
        assertEquals(1, page.hidden)
    }

    @Test fun `a title inside a public frame also hides earlier rows and actions`() {
        closed.add(Closed.Shut("Project Amber"))
        panel.rows = folded("Updates") +
            Row(3, Kind.TEXT, "Re: Project Amber", code = "title", box = Box(80, 120, 900, 180))
        val page = veiled()
        assertTrue(page.rows.isEmpty())
        assertEquals(1, page.hidden)
    }

    @Test fun `an adjacent private conversation leaves no source time focus or selection`() {
        closed.add(Closed.Shut("Project Amber"))
        panel.rows = adjacent(1, "Project Amber", "Agenda")
        panel.focus = 5
        panel.selection = "Agenda"
        val page = veiled()
        assertTrue(page.rows.isEmpty())
        assertEquals(1, page.hidden)
        assertNull(page.focus)
        assertNull(page.selection)
    }

    @Test fun `the next public conversation keeps its body action and focus`() {
        closed.add(Closed.Shut("Project Amber"))
        val lunch = adjacent(6, "Lunch", "Meet at noon")
        panel.rows = adjacent(1, "Project Amber", "Agenda") + lunch
        panel.focus = 10
        val page = veiled()
        assertEquals(lunch, page.rows)
        assertEquals(1, page.hidden)
        assertEquals(panel.focus, page.focus)
    }

    @Test fun `a brain asking to see the shade gets neither private words nor a picture`() = runBlocking {
        closed.add(Closed.Shut("Project Amber"))
        panel.rows = folded("Project Amber") + adjacent(3, "Lunch", "Meet at noon")
        panel.photo = byteArrayOf(1)
        val asked = mutableListOf<String>()
        val brain = object : Brain {
            override val name = "Prepared"
            override val sees = true
            override val room = 9000
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
                asked += text
                assertNull(picture)
                return (if (asked.size == 1) """{"do":"see"}""" else """{"do":"fail","say":"I could not do that."}""").also(onText)
            }
            override fun fresh() {}
        }
        Pilot(panel, panel, { brain }, { null }, { false }, closed = closed).run("Look at the picture and tidy up what stands there")
        assertEquals(2, asked.size)
        assertTrue("Lunch" in asked.last())
        assertTrue(asked.none { "Amber" in it || "Agenda" in it })
        assertEquals(0, panel.pictures)
    }

    @Test fun `ordinary cards are unchanged with an empty private list`() {
        panel.rows = folded("Project Amber") + adjacent(3, "Lunch", "Meet at noon")
        val page = veiled()
        assertEquals(panel.rows, page.rows)
        assertEquals(0, page.hidden)
    }
}
