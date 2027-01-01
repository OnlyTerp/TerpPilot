package terp.core

import org.junit.Assert.*
import org.junit.Test

class PrivateSiteWithoutDotTest {
    private val closed = Closed(MemoryStore())
    private fun page(url: String, title: String = "Overview") = closed.coverLine("Browser", "example.browser", title, url, true)

    @Test fun aPrivateMachineAtHomeStaysPrivateWhateverItsPagesAreCalled() {
        closed.add(Closed.Shut("http://homeassistant:8123/lovelace"))
        closed.add(Closed.Shut("http://localhost:3000"))
        assertEquals(listOf("homeassistant", "localhost"), closed.all.map { it.name })
        for (url in listOf("http://homeassistant:8123/", "homeassistant:8123/config", "http://HOMEASSISTANT/", "http://localhost:3000/a?b=1")) {
            assertEquals(url, Closed.PRIVATE_LINE, page(url))
        }
    }

    @Test fun otherMachinesAndSitesStayOpen() {
        closed.add(Closed.Shut("http://homeassistant:8123/"))
        closed.add(Closed.Shut("http://nas/"))
        for (url in listOf("http://printer/", "http://homeassistant2:8123/", "https://example.com/nas", "")) assertNull(url, page(url))
        // The name of a machine still covers its longer address.
        assertEquals(Closed.PRIVATE_LINE, page("https://nas.example.com/"))
    }

    @Test fun sitesWithADotKeepTheirRules() {
        closed.add(Closed.Shut("https://example.com/"))
        assertEquals(Closed.PRIVATE_LINE, page("https://example.com/a"))
        assertEquals(Closed.PRIVATE_LINE, page("https://shop.example.com/a"))
        assertNull(page("https://notexample.com/"))
        assertNull(page("http://example/"))
    }
}
