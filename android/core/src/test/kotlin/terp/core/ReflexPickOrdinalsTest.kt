package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ReflexPickOrdinalsTest {
    @Test fun `the second option picks two`() {
        assertEquals(2, Reflexes.pick("the second option", 4))
    }

    @Test fun `third result picks three`() {
        assertEquals(3, Reflexes.pick("third result", 5))
    }

    @Test fun `middle needs a unique choice between two others`() {
        assertEquals(2, Reflexes.pick("the middle one", 3))
        assertNull(Reflexes.pick("middle", 4))
    }

    @Test fun `ordinals beyond twelfth work in digits and words`() {
        assertEquals(14, Reflexes.pick("14th", 15))
        assertEquals(13, Reflexes.pick("thirteenth", 15))
    }

    @Test fun `twentieth must be in range`() {
        assertEquals(20, Reflexes.pick("20th", 20))
        assertNull(Reflexes.pick("20th", 12))
    }

    @Test fun `last choice picks the final number`() {
        assertEquals(6, Reflexes.pick("last choice", 6))
    }
}
