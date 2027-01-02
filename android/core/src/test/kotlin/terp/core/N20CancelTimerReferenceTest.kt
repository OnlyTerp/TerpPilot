package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class N20CancelTimerReferenceTest {
    private fun read(text: String) = Reflexes.read(text, null, emptyList())

    @Test fun `demonstrative ordinal and positional timer references are not literal labels`() {
        for (phrase in listOf(
            "cancel this timer",
            "stop this timer",
            "cancel that timer",
            "stop that timer",
            "cancel the first timer",
            "stop the third timer",
            "cancel the last timer",
            "cancel the next timer",
            "cancel the other timer",
            "stop the current timer",
            "stop the active timer",
            "cancel the running timer",
            "cancel the previous timer",
            "stop the remaining timer",
            "cancel the oldest timer",
            "cancel the latest timer"
        )) {
            assertNull(phrase, read(phrase))
        }
    }

    @Test fun `genuine named timer cancellations still work`() {
        assertEquals(Move.Do(listOf(Step("do" to "timer", "cancel" to "pasta"))), read("cancel my pasta timer"))
        assertEquals(Move.Do(listOf(Step("do" to "timer", "cancel" to "laundry"))), read("stop the laundry timer"))
        assertEquals(Move.Do(listOf(Step("do" to "timer", "cancel" to "tea"))), read("cancel the tea timer"))
    }
}
