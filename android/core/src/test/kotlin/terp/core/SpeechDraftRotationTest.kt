package terp.core

import org.junit.Assert.*
import org.junit.Test

class SpeechDraftRotationTest {
    private fun pending(text: String, start: Int, end: Int = start) = SpeechDraft().apply { begin(text, start, end) }

    private fun SpeechDraft.holds(text: String, start: Int, end: Int = start, pending: Boolean = false) {
        assertEquals(text, this.text)
        assertEquals(start, this.start)
        assertEquals(end, this.end)
        assertEquals(pending, this.pending)
    }

    @Test fun `a pending edit with a backwards selection survives rotation`() {
        val retained: Any = pending("Tea at six", 10, 7)
        val draft = retained as SpeechDraft
        draft.holds("Tea at six", 7, 10, pending = true)
        assertEquals("Tea at noon", draft.finish("Tea at six", "noon"))
        draft.holds("Tea at noon", 11)
    }

    @Test fun `words go in at the cursor`() {
        val draft = pending("tea", 0)
        assertEquals("hot tea", draft.finish("tea", "hot "))
        draft.holds("hot tea", 4)
    }

    @Test fun `an empty or cancelled result only ends the request`() {
        for (words in listOf(null, "", " ")) {
            val draft = pending("tea", 0, 3)
            assertNull(draft.finish("tea", words))
            draft.holds("tea", 0, 3)
        }
    }

    @Test fun `changed text or a range outside it is left alone`() {
        val changed = pending("tea", 0, 3)
        assertNull(changed.finish("coffee", "milk"))
        changed.holds("tea", 0, 3)
        for ((start, end) in listOf(0 to 4, 4 to 4, -1 to 2)) {
            val draft = pending("tea", start, end)
            assertNull(draft.finish("tea", "milk"))
            draft.holds("tea", start, end)
        }
    }

    @Test fun `a result counts once and only after a request`() {
        val idle = SpeechDraft("tea", 3)
        assertNull(idle.finish("tea", " please"))
        idle.holds("tea", 3)
        val draft = pending("tea", 3)
        assertEquals("tea please", draft.finish("tea", " please"))
        assertNull(draft.finish("tea please", " please"))
        draft.holds("tea please", 10)
    }

    @Test fun `a spoken yes is only text in the draft`() {
        val draft = pending("tea", 0, 3)
        assertEquals("yes", draft.finish("tea", "yes"))
        draft.holds("yes", 3)
    }
}
