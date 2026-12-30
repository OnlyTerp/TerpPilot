package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class ReadNotificationsToMeTest {
    private val closed = Closed(MemoryStore())
    private val phone = FakePhone(app = "System UI", pack = "com.android.systemui").apply {
        title = "Notification shade"
        installed = listOf(AppInfo("Messages", "example.sms"), AppInfo("Weather", "example.weather"))
        rows = listOf(
            Row(1, Kind.TEXT, "Messages", code = "app_name_text"),
            Row(2, Kind.TEXT, "Tom", code = "title"),
            Row(3, Kind.TEXT, "Call me", code = "text"),
            Row(4, Kind.TEXT, "Weather", code = "app_name_text"),
            Row(5, Kind.TEXT, "Forecast", code = "title"),
            Row(6, Kind.TEXT, "Rain", code = "text"),
        )
    }

    @Test fun `read notifications to me keeps private apps out of local speech`() = runBlocking {
        closed.add(Closed.Shut("Messages", "example.sms"))
        val pilot = Pilot(phone, phone, { error("No planner") }, { error("No thinker") }, { false },
            { check(it !is Event.Said) }, closed = closed)
        val result = pilot.run("Could you read my notifications to me, please?")
        assertEquals("Forecast on Weather. Rain. 1 from a private app.", result.say)
        assertTrue(result.localOnly && result.speakHere)
        assertEquals("", result.aloud)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `do not read a negation or a compound request`() = runBlocking {
        for (goal in listOf("Don't read my notifications to me", "Read my notifications to me and reply",
            "Read my notifications to me except Weather", "Read my notifications to Mel",
            "Read my unread notifications to me")) {
            assertNull(goal, Shade.answer(goal, phone, closed))
        }
        assertEquals(0, phone.reads)
        assertTrue(phone.did.isEmpty())
    }
}
