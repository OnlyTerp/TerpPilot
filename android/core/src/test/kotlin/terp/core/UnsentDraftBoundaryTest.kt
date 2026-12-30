package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class UnsentDraftBoundaryTest {
    @Test fun `spacing in the unsent instruction leaves the quoted words alone`() {
        val body = "Please  leave it unsent."
        val goal = "Draft a text to +1 (202) 555-0111 saying “$body”. Leave  it  unsent."
        val message = Step("do" to "message", "to" to "+12025550111", "text" to body)
        assertEquals(listOf(goal), Reflexes.split(goal))
        assertEquals(Move.Do(listOf(message)), Reflexes.read(goal, null, emptyList()))
    }

    @Test fun `a second instruction after leave it unsent prevents a local draft`() {
        val goal = "Draft a text to +1 (202) 555-0111 saying “Hi”. Leave  it  unsent, then send it."
        assertNull(Reflexes.read(goal, null, emptyList()))
    }
}
