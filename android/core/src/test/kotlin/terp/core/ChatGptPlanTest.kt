package terp.core

import kotlinx.coroutines.*
import kotlinx.serialization.json.*
import org.junit.Assert.*
import org.junit.Test
import terp.core.brains.*
import java.net.HttpURLConnection
import java.net.URI
import java.net.URLDecoder
import java.security.KeyPairGenerator
import java.security.MessageDigest
import java.security.Signature
import java.security.interfaces.RSAPublicKey
import java.util.Base64

class ChatGptPlanTest {
    @Test fun usesOnlyCatalogMetadataForTheSuggestedModelAndEffort() {
        val models = ChatGptPlan.catalog(Json.parseToJsonElement("""{"default_model":"future","models":[
            {"slug":"hidden","visibility":"hidden","is_default":true},
            {"slug":"other","visibility":"list"},
            {"slug":"future","visibility":"list","supported_reasoning_levels":["low",{"effort":"high"},null,{}]}
        ]}""").jsonObject)
        assertEquals(listOf("other", "future"), models.map { it.id })
        assertEquals(listOf(false, true), models.map { it.suggested })
        assertEquals(setOf("low", "high"), models.last().efforts)
        assertEquals(emptySet<String>(), models.first().efforts)
    }

    private fun fields(url: String) = URI(url).rawQuery.split("&").associate {
        it.substringBefore('=') to URLDecoder.decode(it.substringAfter('='), "UTF-8")
    }

    @Test fun publicClient() {
        val login = PlanLogin("urn:uuid:test", null)
        val url = login.url(12345)
        assertTrue(url.startsWith("https://auth.openai.com/api/accounts/authorize?"))
        val p = fields(url)
        assertEquals("dynamic_agent_client", p["client_id"])
        assertEquals("TerpPilot", p["agent_name_hint"])
        assertEquals("S256", p["code_challenge_method"])
        assertEquals("http://127.0.0.1:12345/auth/callback", p["redirect_uri"])
        assertTrue(grant in p.getValue("scope").split(' '))
        val callback = "/auth/callback?state=" + p["state"] + "&code=test&client_id=issued"
        val exchange = login.exchange(callback, 12345)!!
        assertEquals("issued", exchange["client_id"])
        assertEquals(p["redirect_uri"], exchange["redirect_uri"])
        val challenge = MessageDigest.getInstance("SHA-256").digest(exchange.getValue("code_verifier").encodeToByteArray())
        assertEquals(p["code_challenge"], Base64.getUrlEncoder().withoutPadding().encodeToString(challenge))
        assertNull(login.exchange(callback + "&state=other", 12345))
        assertNull(login.exchange(callback.replace("state=", "state=other"), 12345))
        assertNull(login.exchange(callback.replace("/auth/", "/"), 12345))
        assertThrows(IllegalArgumentException::class.java) { login.exchange(callback + "&error=access_denied", 12345) }
        assertThrows(IllegalArgumentException::class.java) { login.exchange(callback.substringBefore("&client"), 12345) }
    }

    @Test fun returningAccount() {
        val login = PlanLogin("urn:uuid:test", "old")
        val p = fields(login.url(50001))
        assertEquals("old", p["client_id"])
        assertFalse("agent_name_hint" in p)
        val callback = "/auth/callback?state=" + p["state"] + "&code=test"
        assertEquals("old", login.exchange(callback, 50001)!!["client_id"])
        assertThrows(IllegalArgumentException::class.java) { login.exchange(callback + "&client_id=different", 50001) }
    }

    private val pair by lazy { KeyPairGenerator.getInstance("RSA").apply { initialize(2048) }.generateKeyPair() }
    private fun encode(data: ByteArray) = Base64.getUrlEncoder().withoutPadding().encodeToString(data)
    private fun signed(nonce: String): String {
        val header = encode("""{"alg":"RS256","kid":"unit"}""".encodeToByteArray())
        val payload = encode("""{"iss":"$issuer","aud":"registered","sub":"test","exp":5000,"nonce":"$nonce"}""".encodeToByteArray())
        val sig = Signature.getInstance("SHA256withRSA")
        sig.initSign(pair.private)
        sig.update("$header.$payload".encodeToByteArray())
        return "$header.$payload." + encode(sig.sign())
    }

    private fun jwks(): JsonObject {
        val rsa = pair.public as RSAPublicKey
        return buildJsonObject {
            putJsonArray("keys") {
                addJsonObject {
                    put("kty", "RSA")
                    put("kid", "unit")
                    put("n", encode(rsa.modulus.toByteArray()))
                    put("e", encode(rsa.publicExponent.toByteArray()))
                }
            }
        }
    }

    @Test fun verifyIdentity() {
        val token = signed("one")
        assertEquals("test", identity(token, jwks(), "registered", "one", 4000))
        assertThrows(IllegalArgumentException::class.java) { identity(token, jwks(), "registered", "two", 4000) }
        assertThrows(IllegalArgumentException::class.java) { identity(token, jwks(), "other", "one", 4000) }
        assertThrows(IllegalArgumentException::class.java) { identity(token, jwks(), "registered", "one", 5000) }
    }

    private class Memory : Keys {
        var record: String? = null
        override fun get(name: String) = record
        override fun set(name: String, key: String?) { record = key }
    }

    @Test fun roundTripAndRotation() = runBlocking {
        val memory = Memory()
        var nonce = ""
        var now = 100L
        var rotations = 0
        val exchange: (String, Map<String, String>) -> JsonObject = { path, args ->
            when {
                path.endsWith("/jwks.json") -> jwks()
                path.endsWith("/revoke") -> {
                    assertEquals("renew1", args["token"])
                    JsonObject(emptyMap())
                }
                else -> buildJsonObject {
                    assertEquals("registered", args["client_id"])
                    if (args["grant_type"] == "refresh_token") {
                        assertEquals("renew0", args["refresh_token"])
                        rotations++
                    } else {
                        put("id_token", signed(nonce))
                        put("scope", grant)
                    }
                    put("access_token", "unit$rotations")
                    put("refresh_token", "renew$rotations")
                    put("token_type", "Bearer")
                    put("expires_in", 3600)
                }
            }
        }
        val plan = ChatGptPlan(memory, exchange) { now }
        val browser = CompletableDeferred<Int>()
        plan.signIn { url ->
            val p = fields(url)
            nonce = p.getValue("nonce")
            val target = p.getValue("redirect_uri") + "?state=" + p["state"] + "&code=test&client_id=registered"
            launch(Dispatchers.IO) {
                val conn = URI(target).toURL().openConnection() as HttpURLConnection
                try { browser.complete(conn.responseCode) } finally { conn.disconnect() }
            }
        }
        assertEquals(200, browser.await())
        assertTrue(plan.status().welcome)
        plan.welcomed()
        assertEquals("unit0", plan.access())
        now += 3550
        val restarted = ChatGptPlan(memory, exchange) { now }
        assertFalse(restarted.status().welcome)
        val results = List(4) { async { restarted.access() } }.awaitAll()
        assertEquals(List(4) { "unit1" }, results)
        assertEquals(1, rotations)
        assertTrue(restarted.signOut())
        assertFalse(restarted.status().connected)
        assertTrue(restarted.status().registered)
        assertFalse(memory.record!!.contains("renew"))
        assertFalse(memory.record!!.contains("unit1"))
    }

    @Test fun modelCatalog() {
        val json = Json.parseToJsonElement("""{"models":[{"slug":"hide","visibility":"hidden"},
            {"slug":"a","visibility":"list","display_name":"First"},{"slug":"b","visibility":"list"}]}""").jsonObject
        val list = ChatGptPlan.catalog(json)
        assertEquals(listOf("a", "b"), list.map { it.id })
        assertEquals(listOf("First", "b"), list.map { it.title })
    }

    @Test fun requestBody() {
        val old = buildJsonObject { put("role", "assistant"); put("content", "prior") }
        val body = planInput("chosen", "rules", listOf(old), "next")
        assertEquals(setOf("input", "model", "instructions", "stream", "store"), body.keys)
        assertEquals(JsonPrimitive(false), body["store"])
        assertEquals(JsonPrimitive(true), body["stream"])
        assertEquals(JsonPrimitive("rules"), body["instructions"])
        assertEquals(old, body.getValue("input").jsonArray.first())
        assertEquals("next", body.getValue("input").jsonArray.last().jsonObject.field("content"))
    }

    @Test fun supportedEffortIsSentIndependentlyOfPriority() {
        for (level in listOf("none", "minimal", "low", "medium", "high", "xhigh")) {
            val request = planInput("chosen", "rules", emptyList(), "query", level, false)
            assertEquals(level, request.getValue("reasoning").jsonObject.field("effort"))
            assertFalse("service_tier" in request)
        }
        val fast = planInput("chosen", "rules", emptyList(), "query", "", true)
        assertEquals("priority", fast.field("service_tier"))
        assertFalse("reasoning" in fast)
        assertFalse("reasoning" in planInput("chosen", "rules", emptyList(), "query", "unknown", false))
    }

    @Test fun fasterRepliesAreOptIn() {
        val tuned = planInput("gpt-6.2-sol", "rules", emptyList(), "example", "medium", true)
        assertEquals("medium", tuned.getValue("reasoning").jsonObject.field("effort"))
        assertEquals("priority", tuned.field("service_tier"))
        val usual = planInput("gpt-6.2-sol", "rules", emptyList(), "example", "medium", false)
        assertFalse("service_tier" in usual)
        assertFalse("reasoning" in planInput("other", "rules", emptyList(), "example", "", false))
    }

    @Test fun onlyCompletedText() {
        val start = """event: response.output_text.delta
            |data: {"type":"response.output_text.delta","delta":"hello"}
            |data: {"type":"response.reasoning_summary_text.delta","delta":"internal"}
            |data: {"type":"response.output_text.delta","delta":" world"}
            |""".trimMargin()
        val chunks = mutableListOf<String>()
        val response = start + """data: {"type":"response.completed","response":{"status":"completed"}}"""
        assertEquals("hello world", planReply(response.reader().buffered(), {}) { chunks.add(it) })
        assertEquals(listOf("hello", " world"), chunks)
        for (end in listOf("", "[DONE]", """{"type":"response.incomplete"}""", """{"type":"response.failed"}""",
            """{"type":"response.refusal.delta"}""", """{"type":"response.completed","response":{"status":"incomplete"}}""")) {
            assertThrows(Down::class.java) { planReply((start + "data: " + end).reader().buffered(), {}) {} }
        }
    }
}
