package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class UnwrittenMemoryTest {
    @Test fun aDirectionNotToWriteTheFactDownStopsTheRequest() = runBlocking {
        val phone = FakePhone()
        val pilot = Pilot(phone, phone, { null }, { null }, { false })
        for (tail in listOf("without writing it down", "but don't write this down")) {
            val request = "Remember that I park on level three $tail"
            assertNull(request, MemoryRequests.read(request))
            val result = pilot.run(request)
            assertEquals(request, Status.FAIL, result.status)
            assertFalse(result.usedModel)
            assertTrue(phone.served.isEmpty())
        }
        assertFalse(MemoryRequests.refuses("Remember that I write down my appointments"))
    }
}
