package com.onlyterp.terppilot.services

import org.junit.Assert.*
import org.junit.Test
import terp.core.Kind
import terp.core.Row

class FormsTest {
    @Test fun `a visible draft with an unverified recipient remains uncertain`() {
        fun problem(vararg rows: Row): String? = try {
            verifyDraft(rows.toList(), number, draft.value)
            null
        } catch (e: terp.core.Unsure) { e.message }
        val textOnly = "Messages is open with your text. Check who it is for. I did not send anything."
        assertNull(problem(recipient, draft))
        assertEquals(textOnly, problem(recipient.copy(label = "Priya"), draft))
        assertEquals(textOnly, problem(recipient.copy(label = "+1 202 555 0111"), draft))
        for (bad in listOf(draft.copy(value = "Hello"), draft.copy(secret = true), draft.copy(enabled = false))) {
            assertTrue(problem(recipient, bad)!!.contains("could not check"))
        }
        assertTrue(problem(recipient, draft, draft.copy(id = 9))!!.contains("could not check"))
    }

    private val number = "2025550111"
    private val field = Row(1, Kind.FIELD, "Number", "(202) 555-0111")
    private val recipient = Row(2, Kind.TEXT, "202 555 0111", code = "conversation_title")
    private val draft = Row(3, Kind.AREA, "Message", "Hello Tom")

    @Test fun `only the full number in a single readable field proves the dial pad`() {
        assertTrue(showsNumber(listOf(field, recipient), number))
        for (other in listOf(field.copy(value = ""), field.copy(value = "12025550111"),
            field.copy(value = "2025550111#"), field.copy(secret = true), recipient)) {
            assertFalse(showsNumber(listOf(other), number))
        }
        assertFalse(showsNumber(listOf(field, draft), number))
    }

    @Test fun `the exact unsent text needs a separate unambiguous recipient`() {
        fun visible(vararg rows: Row) = showsDraft(rows.toList(), number, draft.value)
        assertTrue(visible(recipient, draft))
        assertTrue(visible(field.copy(code = "recipients_editor"), draft))
        assertFalse(visible(recipient.copy(code = "history"), draft))
        assertFalse(visible(recipient.copy(label = "Priya"), draft))
        assertFalse(visible(recipient.copy(label = "202 555 0112"), draft))
        assertFalse(visible(recipient, recipient.copy(id = 5), draft))
        assertFalse(visible(recipient, draft.copy(value = "Hello Tom.")))
        assertFalse(visible(recipient, draft.copy(secret = true)))
        assertFalse(visible(recipient, draft.copy(enabled = false)))
        assertFalse(visible(recipient, draft.copy(kind = Kind.TEXT)))
    }
}
