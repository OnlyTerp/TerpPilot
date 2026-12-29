package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class TimerShorthandTest {
    @Test fun spokenAndCompactDurationUseTheNextSmallerUnit() {
        for ((phrase, seconds) in listOf(
            "one minute thirty" to 90, "1m30" to 90, "a minute thirty" to 90,
            "two minutes forty-five" to 165, "one minute oh five" to 65, "1 minute 05" to 65,
            "an hour thirty" to 5400, "1h30" to 5400, "1 hour 30 minutes 15" to 5415,
            "one minute and a half" to 90, "one minute thirty seconds" to 90, "1h30m" to 5400
        )) {
            assertEquals(phrase, seconds, ReflexTimes.read("set a timer for $phrase")?.int("seconds"))
        }
    }

    @Test fun shorthandCannotGiveAnotherMeaningToUnclearInput() {
        for (phrase in listOf("one minute zero", "1 minute 60", "1 minute 120", "1 minute 0005",
            "one minute oh ten", "one minute oh zero", "1 minute 30.5", "0 minutes 30", "24 hours 1",
            "one minute, 5", "one minute and 5", "1.5 minutes 30", "half an hour 20", "a minute and a half 30",
            "1 hour 2 3", "one second thirty", "10 minutes 10 minutes", "1 minute 2 hours", "one minute thirty tomorrow",
            "one minute thirty and call Alex", "one minute thirty?", "30", "1m30m")) {
            assertNull(phrase, ReflexTimes.read("set a timer for $phrase"))
        }
    }

    @Test fun spokenTimerPreservesTheLabelAndBypassesThePlanner() = runBlocking {
        val phone = FakePhone().apply { onServe = { "The timer is running." } }
        val pilot = Pilot(phone, phone, { error("Unexpected planner") }, { null }, { error("Unexpected hold") })
        val result = pilot.run("Set a timer for one minute thirty for pasta")
        assertEquals(Status.DONE, result.status)
        assertFalse(result.usedModel)
        assertEquals(listOf(Step("do" to "timer", "seconds" to 90, "for" to "pasta")), phone.served)
    }
}
