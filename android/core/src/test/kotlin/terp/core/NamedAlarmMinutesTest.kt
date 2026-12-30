package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class NamedAlarmMinutesTest {
    @Test fun `minutes before and after a named time wrap at midnight`() {
        for ((phrase, time) in listOf(
            "wake me up five minutes before midnight" to "23:55",
            "set an alarm for one minute after midnight" to "00:01",
            "alarm at 15 minutes before midday" to "11:45",
            "wake me at twenty-five minutes after noon" to "12:25"
        )) {
            val alarm = Step("do" to "alarm", "time" to time, "for" to "")
            assertEquals(phrase, Move.Do(listOf(alarm)), Reflexes.read(phrase, null, emptyList()))
        }
    }

    @Test fun `the offset needs one complete and unambiguous clock time`() {
        for (phrase in listOf(
            "alarm five minutes before seven",
            "alarm one minutes after noon",
            "alarm 60 minutes before midnight",
            "alarm five minutes after noon pm",
            "alarm five minutes before noon or midnight"
        )) assertNull(phrase, Reflexes.read(phrase, null, emptyList()))
    }
}
