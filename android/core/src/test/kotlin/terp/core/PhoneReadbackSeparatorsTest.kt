package terp.core

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PhoneReadbackSeparatorsTest {
    @Test fun `dots can separate phone digits`() {
        assertTrue(Words.stands("415.555.0199", "4155550199"))
    }

    @Test fun `en dashes can replace parentheses and a hyphen`() {
        assertTrue(Words.stands("415\u2013555\u20130199", "(415) 555-0199"))
    }

    @Test fun `thin spaces can separate an international number`() {
        assertTrue(Words.stands("+1\u2009415\u2009555\u20090199", "+14155550199"))
    }

    @Test fun `a leading plus must match`() {
        assertFalse(Words.stands("+1 415 555 0199", "14155550199"))
    }

    @Test fun `a short decimal is not a phone number`() {
        assertFalse(Words.stands("12.34", "1234"))
    }

    @Test fun `an extra extension is rejected`() {
        assertFalse(Words.stands("415.555.0199 ext 2", "4155550199"))
    }
}
