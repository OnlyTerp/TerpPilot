package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import terp.core.brains.AddressBrain

class BareModelListTest {
    @Test fun aListWithoutAnEnvelopeIsReadLikeAnyOther() = runBlocking {
        BrainServer { send("""[{"id":"example/chat-70b","object":"model","type":"chat"},{"id":"example/paint","type":"image"},
            {"id":"example/vectors","type":"embedding"},{"id":"example/chat-8b","type":"chat"},{"id":"example/chat-8b"}]""") }.use { server ->
            assertEquals(listOf("example/chat-70b", "example/chat-8b"), AddressBrain.models(server.base))
        }
    }

    @Test fun anEmptyErrorBesideTheListIsNoError() = runBlocking {
        BrainServer { send("""{"object":"list","error":null,"data":[{"id":"chat"}]}""") }.use { server ->
            assertEquals(listOf("chat"), AddressBrain.models(server.base))
        }
    }

    @Test fun whatIsNoListStillSaysWhatToDo() = runBlocking {
        BrainServer { }.use { server ->
            for ((body, hint) in listOf("[]" to "Load", "[1,null]" to "Load", "{}" to "address", "7" to "address", "null" to "address",
                """{"error":{"code":"invalid_api_key"},"data":[{"id":"chat"}]}""" to "key")) {
                server.answer = { send(body) }
                val why = down { AddressBrain.models(server.base) }
                assertTrue("$body: $why", why.contains(hint))
            }
        }
    }
}
