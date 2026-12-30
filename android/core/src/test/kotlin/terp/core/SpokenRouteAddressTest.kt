package terp.core

import org.junit.Assert.*
import org.junit.Test

class SpokenRouteAddressTest {
    @Test fun `get me cycling directions keeps the unit number tied to this request`() {
        val phone = FakePhone()
        val request = "Please get me cycling directions to 18 Cedar Street Unit 42 using Maps"
        val step = (Reflexes.read(request, phone, emptyList()) as Move.Do).steps.single()
        assertEquals(Step("do" to "navigate", "to" to "18 Cedar Street Unit 42", "how" to "bike"), step)
        assertNull(Gate.risk(step, phone, spoken = request))
        assertNotNull(Gate.risk(step, phone, spoken = "Get me cycling directions to 18 Cedar Street Unit 24"))
    }
}
