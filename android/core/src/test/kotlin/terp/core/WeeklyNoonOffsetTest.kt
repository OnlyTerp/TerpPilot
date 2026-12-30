package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class WeeklyNoonOffsetTest {
    @Test fun `a named lunch alarm keeps its weekday and label`() {
        val alarm = Step("do" to "alarm", "time" to "11:59", "for" to "lunch", "days" to listOf("fri"))
        val phrase = "set an alarm for one minute before noon every Friday named lunch"
        assertEquals(Move.Do(listOf(alarm)), Reflexes.read(phrase, null, emptyList()))
    }

    @Test fun `a single Friday cannot be represented by a repeating alarm`() {
        val phrase = "set an alarm for one minute before noon on Friday named lunch"
        assertNull(Reflexes.read(phrase, null, emptyList()))
    }
}
