package terp.core

import org.junit.Assert.*
import org.junit.Test

class LinkMismatchTest {
    private val click = Step("do" to "click", "id" to 1)

    private fun press(label: String, url: String, hint: String = "") =
        Gate.risk(click, FakePhone(listOf(Row(1, Kind.LINK, label, hint = hint, url = url, web = true))))

    private fun both(named: String, leads: String) =
        Line(Line.Key.CONTROL_LINK, Line(Line.Key.QUOTED, named), leads).toString()

    private fun asksWithBoth(named: String, leads: String, question: String?) {
        assertNotNull("$named leads to $leads", question)
        assertTrue(question, both(named, leads) in question!!.lines())
    }

    @Test fun `a link that names another site asks and shows both`() {
        asksWithBoth("paypal.com", "example.net", press("paypal.com", "https://example.net/x"))
        asksWithBoth("paypal.com", "example.net", press("Log in at https://www.PayPal.com/login.", "https://example.net/x"))
        asksWithBoth("paypal.com", "example.net", press("Read more", "https://example.net/x", hint = "paypal.com"))
    }

    @Test fun `a link to the site it names does not ask`() {
        assertNull(press("paypal.com", "https://www.paypal.com/login"))
        assertNull(press("www.paypal.com", "https://paypal.com/login"))
    }

    @Test fun `a site that only begins with the name of another asks`() {
        asksWithBoth("paypal.com", "paypal.com.example.net", press("paypal.com", "https://paypal.com.example.net"))
        asksWithBoth("paypal.com", "notpaypal.com", press("paypal.com", "https://notpaypal.com"))
    }

    @Test fun `words that name no site do not ask`() {
        for (label in listOf("Read more", "Node.js", "index.html", "Version 2.10"))
            assertNull(label, press(label, "https://example.net/x"))
        assertNull(press("README.md", "https://example.net/docs/README.md"))
    }

    @Test fun `a subdomain and its site are the same site`() {
        assertNull(press("my.bank.example", "https://bank.example"))
        assertNull(press("bank.example", "https://my.bank.example"))
        asksWithBoth("my.bank.example", "example.net", press("my.bank.example", "https://example.net"))
    }

    @Test fun `an email address in a label names no site`() {
        assertNull(press("Email support@example.com", "https://example.net/contact"))
        assertNull(press("first.me@mail.example.com", "https://example.net/contact"))
    }
}
