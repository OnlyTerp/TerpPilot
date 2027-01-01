package terp.core

import org.junit.Assert.*
import org.junit.Test

class WidgetVisibilityTypeTest {
    @Test fun quotedValuesCannotOptInToShowingPersonalContent() {
        val store = MemoryStore()
        store.write("look", """{"answers":"true","names":"true","right":false}""")
        assertEquals(Look.All(right = false), Look(store).all)
        store.write("look", """{"answers":true,"names":true}""")
        assertEquals(Look.All(answers = true, names = true), Look(store).all)
    }
}
