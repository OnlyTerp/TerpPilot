package terp.core

import org.junit.Assert.*
import org.junit.Test

class LetterCodesTest {
    private fun listed(vararg rows: Row, title: String = "Mail", selection: String? = null, dialog: List<String>? = null): String {
        val phone = FakePhone(rows.toList(), "Mail")
        phone.title = title
        phone.dialog = dialog
        return Describe.list(Seen.read(phone, phone.width, phone.height).copy(selection = selection), "what does it say", 20_000).text
    }

    private fun texts(vararg lines: String) = lines.mapIndexed { i, line -> Row(i + 1, Kind.TEXT, line) }.toTypedArray()

    @Test fun `a code with letters is hidden where the line says what it is`() {
        for ((text, hidden) in listOf(
            "Your sign-in code: K7QF2" to "Your sign-in code: (hidden code)",
            "Your access code is F4K2P" to "Your access code is (hidden code)",
            "Your device verification code: AB12-CD34" to "Your device verification code: (hidden code)",
            "Your verification code is AB3D9X" to "Your verification code is (hidden code)",
            "K7QF2 is your one-time code." to "(hidden code) is your one-time code.",
            "Your verification code is ABCDE12345" to "Your verification code is (hidden code)",
            "您的验证码是K7QF2" to "您的验证码是(hidden code)",
            "Your sign-in code: K7\u200bQF2" to "Your sign-in code: (hidden code)")) {
            assertEquals(hidden, Describe.hideCodes(text))
            val list = listed(Row(1, Kind.TEXT, text))
            assertTrue(list, hidden in list)
        }
    }

    @Test fun `a code with letters on a row of its own is hidden near its explanation only`() {
        for (code in listOf("K7QF2", "AB12-CD34", "\u2068K7QF2\u2069", "K7QF2.")) {
            val bare = code.filter { it.isLetterOrDigit() || it == '-' }
            val under = listed(*texts("Your sign-in code", code))
            assertFalse(under, bare in under)
            assertTrue(under, "[2] text \"(hidden code)\"" in under)
            val above = listed(*texts(code, "Today", "Your sign-in code"))
            assertFalse(above, bare in above)
            val dialog = listed(dialog = listOf("Your sign-in code", code, "Copy"))
            assertFalse(dialog, bare in dialog)
        }
        val far = listed(*texts("Your sign-in code", "Today", "Seat", "QF432"))
        assertTrue(far, "QF432" in far)
    }

    @Test fun `a code with letters stays hidden wherever the page shows it again`() {
        val text = listed(Row(1, Kind.TEXT, "Your sign-in code: K7QF2"), Row(2, Kind.TEXT, "Hello"), Row(3, Kind.TEXT, "Today"),
            Row(4, Kind.TEXT, "Regards"), Row(5, Kind.BUTTON, "Copy K7QF2"), Row(6, Kind.TEXT, "Flight QF432"), title = "K7QF2")
        assertFalse(text, "K7QF2" in text)
        assertTrue(text, "Copy (hidden code)" in text && "Flight QF432" in text)

        val alone = listed(*texts("Your sign-in code", "K7QF2", "Hello", "Today", "Regards", "Copy K7QF2"))
        assertFalse(alone, "K7QF2" in alone)
        assertTrue(alone, "Copy (hidden code)" in alone)

        // Its digits are not a code of their own.
        val pair = listed(*texts("Your device verification code: AB12-CD34", "Hello", "Today", "Regards", "Copy AB12-CD34", "Copy AB12CD34", "Room 1234"))
        assertFalse(pair, "AB12" in pair || "CD34" in pair)
        assertTrue(pair, "Room 1234" in pair)
    }

    @Test fun `a code with letters in a box or marked by somebody is hidden`() {
        val box = Row(1, Kind.FIELD, "Verification code", "K7QF2")
        listed(box).let { assertFalse(it, "K7QF2" in it) }
        for (mark in listOf("K7QF2", "K7QF", " K7QF2 ", "Code K7QF2"))
            listed(box, selection = mark).let { assertFalse(it, "K7QF" in it) }
        listed(box, selection = "Flight QF432").let { assertTrue(it, "Flight QF432" in it) }
        // This can just as well be a voucher.
        listed(Row(1, Kind.FIELD, "Code", "SAVE20")).let { assertTrue(it, "SAVE20" in it) }
    }

    @Test fun `other codes and ordinary words stay as they are`() {
        for (text in listOf("Booking code AB12CD", "Error code E4040", "Flight QF432", "Copy K7QF2", "Promo code SAVE20",
            "Your verification code is on its way", "YOUR VERIFICATION CODE EXPIRED", "Your verification code for Galaxy24")) {
            assertEquals(text, Describe.hideCodes(text))
            val list = listed(Row(1, Kind.TEXT, text))
            assertTrue(list, text in list)
        }
    }

    @Test fun `codes of digits read as before`() {
        for ((text, hidden) in listOf(
            "Your verification code is 482913" to "Your verification code is (hidden code)",
            "G-482913 is your Google verification code" to "(hidden code) is your Google verification code",
            "482 913 is your one-time code. Do not share it." to "(hidden code) is your one-time code. Do not share it.",
            "Your login code is 482913, 10:42" to "Your login code is (hidden code), 10:42",
            "Your verification code is 1234-5678" to "Your verification code is (hidden code)-5678",
            "Order 482913 is on its way" to "Order 482913 is on its way",
            "Error code 40412" to "Error code 40412"))
            assertEquals(hidden, Describe.hideCodes(text))
        val text = listed(*texts("Your verification code", "4829 1376", "Hello", "Today", "Copy 482913", "Order 771204"))
        assertFalse(text, "4829 1376" in text)
        assertTrue(text, "Copy 482913" in text && "Order 771204" in text)
    }
}
