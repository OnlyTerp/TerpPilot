package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import terp.core.brains.*
import java.net.URI

class DefaultPortRedirectTest {
    @Test fun theUsualPortIsTheSameWithAndWithoutItsNumber() {
        for ((from, to) in listOf(
            "http://192.168.1.20:80/v1/models" to "http://192.168.1.20/v1/models/",
            "http://192.168.1.20/v1/models" to "http://192.168.1.20:80/v1/models/",
            "https://server.example:443/v1/models" to "https://server.example/v1/models/",
            "https://server.example/v1/models" to "https://SERVER.example:443/v1/models/",
        )) assertEquals(URI(to), URI(from).redirect(to))
    }

    @Test fun anyOtherPortSchemeOrMachineIsStillRefused() {
        for ((from, to) in listOf(
            "http://192.168.1.20:80/v1" to "http://192.168.1.20:8080/v1",
            "http://192.168.1.20:8080/v1" to "http://192.168.1.20/v1",
            "http://192.168.1.20/v1" to "http://192.168.1.20:443/v1",
            "https://server.example/v1" to "https://server.example:80/v1",
            "https://server.example:8443/v1" to "https://server.example/v1",
            "https://server.example/v1" to "https://other.example:443/v1",
            "http://192.168.1.20/v1" to "https://192.168.1.20/v1",
            "https://192.168.1.20/v1" to "http://192.168.1.20/v1",
        )) assertThrows("$from -> $to", Down::class.java) { URI(from).redirect(to) }
    }

    @Test fun aServerThatLeavesThePortOutStillListsItsModels() = runBlocking {
        BrainServer {
            if (requestURI.path.endsWith('/')) send("ok") else {
                responseHeaders.add("Location", "http://192.168.1.20/v1/models/")
                sendResponseHeaders(301, -1)
            }
        }.use { server ->
            // Only the test replaces the address, after it was checked.
            val answer = call("http://192.168.1.20:80/v1", "/models", null, open = { url, keyed -> URI(server.base + url.rawPath).open(keyed) }) { input, _ -> input.readText() }
            assertEquals("ok", answer)
            assertEquals(listOf("/v1/models", "/v1/models/"), server.requests.map { it.path })
        }
    }
}
