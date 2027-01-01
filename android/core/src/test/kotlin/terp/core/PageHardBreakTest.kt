package terp.core

import org.junit.Assert.*
import org.junit.Test

class PageHardBreakTest {
    @Test fun aFinalJoinerCannotBindTheNextLineToThePreviousSign() {
        // An explicit Devanagari half form ends with a zero-width joiner.
        val half = "\u0915\u094d\u200d"
        for (separator in listOf("\n", "\r\n", "\u2028")) {
            val text = half + separator + "x"
            val pages = Pages.cut(text) { it.length <= half.length }
            assertNotNull(pages)
            assertEquals(half, pages!!.first())
            assertEquals(text, pages.joinToString(""))
        }
        assertNull(Pages.cut("\r\n") { it.length <= 1 })
        assertNull(Pages.cut("👩‍💻") { it.length <= 3 })
    }
}
