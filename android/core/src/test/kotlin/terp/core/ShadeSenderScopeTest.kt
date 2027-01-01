package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class ShadeSenderScopeTest {
    private val closed = Closed(MemoryStore())
    private val panel = FakePhone(app = "System UI", pack = "com.android.systemui").apply {
        title = "Notification shade"
        installed = listOf(AppInfo("Messages", "example.sms"), AppInfo("Weather", "example.weather"))
    }

    private fun card(app: String, title: String, body: String) = listOf(
        Row(1, Kind.TEXT, app, code = "app_name_text"),
        Row(2, Kind.TEXT, title, code = "title"),
        Row(3, Kind.TEXT, body, code = "text"),
    )

    @Test fun `only the message answers when weather has the same title`() = runBlocking {
        panel.rows = card("Weather", "Mia", "Rain") + card("Messages", "Mia", "Lunch")
        assertEquals("Mia on Messages. Lunch.", Shade.answer("What did Mia text?", panel, closed)?.say)
    }

    @Test fun `a weather title alone cannot identify a sender`() = runBlocking {
        panel.rows = card("Weather", "Mia", "Rain")
        assertEquals("I see no matching messages.", Shade.answer("What did Mia text?", panel, closed)?.say)
    }

    @Test fun `just before the verb still finds Mia and keeps the answer local`() = runBlocking {
        panel.rows = card("Messages", "Mia", "Lunch")
        val answer = checkNotNull(Shade.answer("What did Mia just say?", panel, closed))
        assertEquals("Mia on Messages. Lunch.", answer.say)
        assertTrue(answer.localOnly)
        assertTrue(answer.speakHere)
        assertEquals("", answer.aloud)
    }

    @Test fun `a pronoun followed by just never reads the panel`() = runBlocking {
        assertNull(Shade.answer("What did you just say?", panel, closed))
        assertEquals(0, panel.reads)
        assertTrue(panel.did.isEmpty())
    }

    @Test fun `a private title and a public body mention cannot identify a sender`() = runBlocking {
        closed.add(Closed.Shut("Mia"))
        panel.rows = card("Messages", "Mia", "Lunch") + card("Messages", "Tom", "Mia called")
        assertEquals("I see no matching messages.", Shade.answer("What did Mia text?", panel, closed)?.say)
        assertTrue(panel.did.isEmpty())
        assertTrue(panel.served.isEmpty())
    }

    @Test fun `Mia and Mia Just together leave the sender ambiguous`() = runBlocking {
        panel.rows = card("Messages", "Mia", "Lunch") + card("Messages", "Mia Just", "Dinner")
        assertEquals("I see no matching messages.", Shade.answer("What did Mia just say?", panel, closed)?.say)
    }
}
