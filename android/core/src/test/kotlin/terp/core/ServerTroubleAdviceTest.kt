package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import terp.core.brains.AddressBrain

class ServerTroubleAdviceTest {
    private val busy = Line(Line.Key.BRAIN_BUSY).toString()
    private val trouble = Line(Line.Key.BRAIN_SERVER_PROBLEM).toString()
    private val page = Line(Line.Key.BRAIN_WEB_PAGE).toString()
    private val choose = Line(Line.Key.BRAIN_CHOOSE_AVAILABLE).toString()
    private val address = Line(Line.Key.BRAIN_CHECK_ADDRESS).toString()

    @Test fun aWebPageFromAServerInTroubleDoesNotBlameTheAddress() = runBlocking {
        BrainServer { }.use { server ->
            for ((code, advice) in listOf(429 to busy, 500 to trouble, 502 to trouble, 503 to busy, 504 to trouble, 520 to trouble)) {
                for (typed in listOf(true, false)) {
                    server.answer = {
                        if (typed) responseHeaders.add("Content-Type", "text/html; charset=UTF-8")
                        send("<html><head><title>$code</title></head><body>private context</body></html>", code)
                    }
                    assertEquals("$code $typed", advice, down { AddressBrain(server.base, "chat", "").ask("hello") })
                    assertEquals("$code $typed", advice, down { AddressBrain.models(server.base) })
                }
            }
        }
    }

    @Test fun aWebPageInPlaceOfAnAnswerStillPointsToTheAddress() = runBlocking {
        BrainServer { }.use { server ->
            for (code in listOf(200, 404)) {
                server.answer = { responseHeaders.add("Content-Type", "text/html"); send("<html>Welcome</html>", code) }
                assertEquals(page, down { AddressBrain(server.base, "chat", "").ask("hello") })
                assertEquals(page, down { AddressBrain.models(server.base) })
            }
        }
    }

    @Test fun aMissingModelIsNotAWrongAddress() = runBlocking {
        BrainServer { }.use { server ->
            for (why in listOf("No endpoints found for example/chat:free.", "model 'openrouter-small' not found",
                "The model `router-7b` does not exist or you do not have access to it.",
                "This is not a chat model and thus not supported in the v1/chat/completions endpoint.")) {
                server.answer = { send("""{"error":{"message":${why.json},"code":404}}""", 404) }
                assertEquals(why, choose, down { AddressBrain(server.base, "chat", "").ask("hello") })
            }
            for (why in listOf("Unexpected endpoint or method. (POST /chat/completions)", "Route POST:/v1/chat/completions not found")) {
                server.answer = { send("""{"error":${why.json}}""", 404) }
                assertEquals(why, address, down { AddressBrain(server.base, "chat", "").ask("hello") })
            }
            server.answer = { send("""{"error":"model list not found"}""", 404) }
            assertEquals(address, down { AddressBrain.models(server.base) })
        }
    }
}
