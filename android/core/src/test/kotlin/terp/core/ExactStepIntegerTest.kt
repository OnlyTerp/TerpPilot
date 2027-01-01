package terp.core

import org.junit.Assert.*
import org.junit.Test

class ExactStepIntegerTest {
    @Test fun fractionalControlNumbersCannotRoundToAnId() {
        for (number in listOf("1.0000000000000001", "2.9999999999999999", "1e-400")) {
            assertNull(number, Step.parse("""{"do":"press","id":$number}""")!!.id)
            assertNull(number, Step("id" to number).id)
        }
    }

    @Test fun exactWholeNumbersKeepTheirExistingLimits() {
        assertEquals(3, Step("id" to "3.00").id)
        assertEquals(3, Step("id" to "30e-1").id)
        assertEquals(Int.MAX_VALUE, Step("id" to Int.MAX_VALUE).id)
        assertNull(Step("id" to "1e9").id)
        assertNull(Step("id" to "1e999999").id)
    }
}
