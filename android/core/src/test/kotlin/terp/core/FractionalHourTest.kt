package terp.core

import org.junit.Assert.*
import org.junit.Test

class FractionalHourTest {
    private fun read(words: String) = Reflexes.read("Set a timer for $words", null, emptyList())
    private fun timer(seconds: Int) = Move.Do(listOf(Step("do" to "timer", "seconds" to seconds, "for" to "")))

    @Test fun threeQuartersRetainsTheHourUnit() {
        assertEquals(timer(2700), read("three quarters of an hour"))
        assertEquals(timer(3000), read("three quarters of an hour and five minutes"))
        assertEquals(timer(2715), read("three quarters of an hour and fifteen seconds"))
        assertEquals(timer(6300), read("one and three quarter hours"))
    }

    @Test fun anotherFractionDoesNotBecomeHalfAMinute() {
        assertNull(read("three quarters of an hour and a half"))
        assertNull(read("half an hour and three quarters of an hour"))
        assertNull(read("one hour and three quarters of an hour"))
    }
}
