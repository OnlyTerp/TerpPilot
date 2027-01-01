package terp.core

import org.junit.Assert.*
import org.junit.Test

class MailSecretsTest {
    private fun listed(vararg rows: Row, title: String = "Inbox", url: String = "", selection: String? = null, dialog: List<String>? = null): Describe.Listing {
        val phone = FakePhone(rows.toList(), "Mail")
        phone.title = title
        phone.dialog = dialog
        return Describe.list(Seen.read(phone, 1080, 1920).copy(url = url, selection = selection), "what does it say", 20_000)
    }
    private fun told(text: String) = listed(Row(1, Kind.TEXT, text))
    private fun becomes(expected: String, text: String) {
        val list = told(text)
        assertTrue(list.text, "\n[1] text " + expected.json in list.text)
        assertEquals(text, expected != text, list.masked)
    }

    @Test fun `a password in a mail loses its value and keeps its words`() {
        becomes("Your temporary password is (hidden)", "Your temporary password is Hunter2!x")
        becomes("Temporary password: (hidden)", "Temporary password: Xy7-kP29")
        becomes("Your password is: (hidden) Change it soon.", "Your password is: \"Hunter2!x\". Change it soon.")
        becomes("Password:\u00a0(hidden)", "Password:\u00a0Xy7-kP29")
        becomes("Your password is (hidden)", "Your pass\u200bword is Hun\u00adter2!x")
        // Digits at the start are not taken for a code that leaves the rest.
        becomes("One-time password: (hidden)", "One-time password: 4829-Xy7k")
    }

    @Test fun `words about a password stay`() {
        for (text in listOf("Password required", "Forgot password?", "Password is required.", "Your password is incorrect!", "Password: (optional)",
            "Your password is case-sensitive", "Password: 8-20 characters", "The password isn't right", "Password is: abc12"))
            becomes(text, text)
    }

    @Test fun `a link keeps its host and loses what signs somebody in`() {
        becomes("Open https://example.com/reset?token=(hidden)", "Open https://example.com/reset?token=abc123DEF456")
        becomes("(example.com/in?lang=en&code=(hidden)&page=2).", "(example.com/in?lang=en&code=abc123DEF456&page=2).")
        for (name in listOf("key", "password")) becomes("https://example.com/?$name=(hidden)", "https://example.com/?$name=abc123")
        val token = "a1b2c3d4e5f6g7h8i9j0"
        for (word in listOf("reset", "verify", "confirm", "magic", "reset-password", "verify/email"))
            becomes("Go to https://example.com/$word/(hidden).", "Go to https://example.com/$word/$token.")
        becomes("https://example.com/verify/(hidden)?page=2", "https://example.com/verify/123e4567-e89b-12d3-a456-426614174000?page=2")
        becomes("https://example.com/magic/(hidden)", "https://example.com/magic/aB3-dE5_gH7-jK9_mN1-pQ3_sT5")
        // The words before the link are about a password, but the link is not one.
        becomes("Reset your password: https://example.com/reset/(hidden)", "Reset your password: https://example.com/reset/$token")
    }

    @Test fun `an ordinary link stays`() {
        for (text in listOf("https://example.com/news/2027/how-to-reset-your-password?page=2",
            "https://example.com/confirm/what-the-senate-decided-this-week-2027", "https://magic.example.com/stories/a1b2c3d4e5f6g7h8i9j0",
            "https://example.com/verify/a1b2c3d4e5f6g7h8i9j", "https://example.com/search?keyword=token"))
            becomes(text, text)
    }

    @Test fun `each part of the screen hides them`() {
        val rows = arrayOf(Row(1, Kind.BUTTON, "Reply"))
        for ((text, value) in listOf("Your temporary password is Hunter2!x" to "Hunter2!x",
            "https://example.com/reset?token=abc123DEF456" to "abc123DEF456")) {
            for (list in listOf(listed(*rows, title = text), listed(*rows, dialog = listOf("New mail", text)), listed(*rows, selection = text),
                listed(Row(1, Kind.BUTTON, text)), listed(Row(1, Kind.FIELD, "Message", text)), listed(Row(1, Kind.FIELD, "", hint = text)))) {
                assertFalse(list.text, value in list.text)
                assertTrue(list.text, MailSecrets.HIDDEN in list.text)
                assertTrue(list.masked)
            }
        }
        val address = listed(*rows, url = "example.com/reset?token=abc123DEF456")
        assertTrue(address.text, "Address \"example.com/reset?token=(hidden)\"" in address.text)
        assertTrue(address.masked)
        assertFalse(listed(*rows).masked)
    }

    @Test fun `the same value stays hidden where nothing says what it is`() {
        for ((text, value) in listOf("Temporary password: Xy7-kP29." to "Xy7-kP29", "https://example.com/reset?token=abc123DEF456" to "abc123DEF456")) {
            val list = listed(Row(1, Kind.TEXT, text), Row(2, Kind.BUTTON, "Copy $value"), title = value, selection = value.take(5), dialog = listOf("Use $value?", "OK"))
            assertFalse(list.text, value in list.text || value.take(5) in list.text)
            assertTrue(list.text, "[2] button \"Copy (hidden)\"" in list.text && "Use (hidden)? OK" in list.text)
        }
        val code = listed(Row(1, Kind.TEXT, "Your one-time password is 482913"), Row(2, Kind.BUTTON, "Copy 482 913")).text
        assertFalse(code, "482913" in code || "482 913" in code)
    }

    @Test fun `a new dialog is told without the password`() {
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Reply")), "Mail")
        val before = Seen.read(phone, 1080, 1920)
        phone.dialog = listOf("Your temporary password is Hunter2!x", "OK")
        assertEquals("Your temporary password is (hidden) OK", Describe.complaint(before, Seen.read(phone, 1080, 1920)))
    }

    @Test fun `a page with a hidden value is sent whole`() {
        val rows = List(30) { Row(it + 1, Kind.TEXT, "An ordinary line of the mail number $it") }
        val old = listed(*rows.toTypedArray()).text
        assertNull(Describe.changes(old, listed(*rows.toTypedArray(), Row(31, Kind.TEXT, "Temporary password: Xy7-kP29")).text))
    }

    @Test(timeout = 20_000) fun `a very long text is read without delay`() {
        for (text in listOf("password is" + " ".repeat(200_000), "password ".repeat(20_000), "/reset".repeat(30_000), "/" + "reset".repeat(40_000),
            "?key=" + ".".repeat(200_000), "?key=.".repeat(30_000), "a".repeat(200_000), List(2000) { "password: secret$it" }.joinToString("\n")))
            told(text)
    }
}
