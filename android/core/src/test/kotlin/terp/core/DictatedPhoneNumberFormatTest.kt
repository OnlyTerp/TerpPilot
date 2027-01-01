package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class DictatedPhoneNumberFormatTest {
    @Test fun `dialer accepts dots between digit groups`() {
        val step = ReflexForms.read("enter 415.555.0199 in the dialer", null)
        assertEquals(Step("do" to "dial", "number" to "4155550199"), step)
    }

    @Test fun `draft keeps the leading zero and quoted text`() {
        val step = ReflexForms.read("draft a text to 06 12 34 56 78 saying \"On my way\"", null)
        assertEquals(Step("do" to "message", "to" to "0612345678", "text" to "On my way"), step)
    }

    @Test fun `dialer accepts nonbreaking spaces and other dictated separators`() {
        val dial = Step("do" to "dial", "number" to "07700900123")
        for (separator in listOf("\u00A0", "\u2009", "\u202F", "–")) {
            assertEquals(dial, ReflexForms.read("open dialer with 07700${separator}900123", null))
        }
    }

    @Test fun `dialpad keeps the international prefix`() {
        val step = ReflexForms.read("enter +49 30 123456 in dialpad", null)
        assertEquals(Step("do" to "dial", "number" to "+4930123456"), step)
    }

    @Test fun `contact review uses the normalized phone number`() {
        val step = ReflexApps.read("new contact Sam with phone number +1 (415) 555-0199")
        assertEquals(Step("do" to "app", "kind" to "contact", "name" to "Sam", "number" to "+14155550199"), step)
        assertTrue(ReflexApps.question(requireNotNull(step))!!.contains("Sam +14155550199"))
    }

    @Test fun `malformed numbers are rejected across all three requests`() {
        for (raw in listOf(
            "12-34", "+1 234 567 890 123 4567", "+0 123 4567",
            "(415 555-0199", "415) 555-0199", "415..555.0199", "415  555 0199", "415- 555-0199"
        )) {
            assertNull(raw, ReflexForms.read("enter $raw in the dialer", null))
            assertNull(raw, ReflexForms.read("draft a text to $raw saying \"Hi\"", null))
            assertNull(raw, ReflexApps.read("new contact Sam with phone number $raw"))
        }
    }
}
