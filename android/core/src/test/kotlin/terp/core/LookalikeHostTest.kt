package terp.core

import org.junit.Assert.*
import org.junit.Test

class LookalikeHostTest {
    @Test fun `a Cyrillic a in a familiar name requires approval with the ASCII host`() {
        val url = "https://p\u0430ypal.com"
        val card = requireNotNull(Gate.address(url, "open $url"))
        assertTrue(url in card)
        assertEquals("xn--pypal-4ve.com", card.lines().last())
    }

    @Test fun `an already encoded name still requires approval in ASCII`() {
        val url = "https://xn--mnchen-3ya.de"
        val card = requireNotNull(Gate.address(url, "open $url"))
        assertTrue(url in card)
    }

    @Test fun `an ordinary international name stays readable beside its ASCII form`() {
        val url = "münchen.de"
        val card = requireNotNull(Gate.address(url, "open $url"))
        assertTrue(url in card)
        assertEquals("xn--mnchen-3ya.de", card.lines().last())
    }

    @Test fun `an ASCII host keeps the original question and ordinary navigation`() {
        val url = "https://example.org/delete?q=münchen.de"
        assertEquals(Line(Line.Key.GATE_OPEN_URL, url).toString(), Gate.address(url, "open example"))
        assertNull(Gate.address("https://example.org", "open example"))
    }

    @Test fun `link cards isolate the host from the port path and query`() {
        val url = "https://münchen.de:8443/café?next=example.org"
        val phone = FakePhone(listOf(Row(1, Kind.LINK, "Read more", url = url, web = true)))
        val click = Step("do" to "click", "id" to 1)
        val set = Step("do" to "set", "id" to 1, "value" to "on")
        for (step in listOf(click, set)) {
            val card = requireNotNull(Gate.risk(step, phone))
            assertTrue(url in card)
            assertTrue("xn--mnchen-3ya.de" in card.lines())
        }
    }

    @Test fun `malformed names still require approval even when conversion fails`() {
        for (url in listOf("https://münchen..de", "https://bad host.de")) {
            assertNotNull(Gate.address(url, "open $url"))
        }
    }
}
