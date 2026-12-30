package terp.core

import org.junit.Assert.*
import org.junit.Test

class ClockQuestionTest {
    private val clocks = listOf(AppInfo("Clock", "example.clock"), AppInfo("Clock", "example.other"))

    @Test fun aQuestionAboutAClockPageDoesNotLaunchIt() {
        for (words in listOf("Open the stopwatch?", "List my alarms?", "Show my timers？", "Alarms❓"))
            assertNull(words, Reflexes.read(words, null, clocks))
    }

    @Test fun aQuestionCannotForceAnAppChooserOrMissingAppError() {
        for (words in listOf("Open Clock?", "Launch Clock?", "Open the Clock app？")) {
            assertFalse(words, Reflexes.launchOnly(words))
            assertNull(words, Reflexes.appChoice(words, clocks))
        }
    }

    @Test fun directAndPoliteRequestsStillWork() {
        assertTrue(Reflexes.launchOnly("Open Clock"))
        assertNotNull(Reflexes.appChoice("Open Clock", clocks))
        val alarms = Move.Do(listOf(Step("do" to "app", "kind" to "alarms")))
        assertEquals(alarms, Reflexes.read("Show my alarms", null, clocks))
        assertEquals(alarms, Reflexes.read("Could you show my alarms?", null, clocks))
    }
}
