package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class PrivateNotificationReadbackTest {
    private val closed = Closed(MemoryStore())
    private val panel = FakePhone(app = "System UI", pack = "com.android.systemui").apply {
        title = "Notification shade"
        installed = listOf(AppInfo("Weather", "example.weather"), AppInfo("Messages", "example.sms"))
    }

    @Test fun `a polite read to me request keeps private previews out of the local answer`() = runBlocking {
        closed.add(Closed.Shut("Messages", "example.sms"))
        panel.rows = listOf(
            Row(1, Kind.TEXT, "Messages", code = "app_name_text"),
            Row(2, Kind.TEXT, "Mia", code = "title"),
            Row(3, Kind.TEXT, "Meet at noon", code = "text"),
            Row(4, Kind.TEXT, "Weather", code = "app_name_text"),
            Row(5, Kind.TEXT, "Forecast", code = "title"),
            Row(6, Kind.TEXT, "Rain", code = "text"),
        )
        val result = requireNotNull(Shade.answer("Could you please read my notifications to me?", panel, closed))
        assertEquals(Status.ANSWER, result.status)
        assertEquals("Forecast on Weather. Rain. 1 from a private app.", result.say)
        assertTrue(result.localOnly)
        assertTrue(result.speakHere)
        assertEquals("", result.aloud)
        assertTrue(panel.did.isEmpty())
    }

    @Test fun `a denial or a second action never starts a read`() = runBlocking {
        for (goal in listOf("Don't read my notifications to me", "Read my notifications to me and clear them")) {
            assertNull(goal, Shade.answer(goal, panel, closed))
        }
        assertEquals(0, panel.reads)
        assertTrue(panel.did.isEmpty())
    }
}
