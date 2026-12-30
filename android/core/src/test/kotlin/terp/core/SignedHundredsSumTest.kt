package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SignedHundredsSumTest {
    @Test fun `keep the internal and in each signed or unsigned hundred`() {
        val request = "What is the sum of negative one hundred and twenty-five and two hundred and ten?"
        assertEquals(Move.Tell("85"), Reflexes.read(request, null, emptyList()))
    }

    @Test fun `a signed hundred with a remainder is still one number`() {
        val request = "What is the sum of negative one hundred and twenty-five?"
        assertNull(Reflexes.read(request, null, emptyList()))
    }
}
