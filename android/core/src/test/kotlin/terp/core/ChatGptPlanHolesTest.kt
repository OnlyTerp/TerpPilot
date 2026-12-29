package terp.core

import kotlinx.coroutines.*
import kotlinx.serialization.json.*
import org.junit.Assert.*
import org.junit.Test
import terp.core.brains.*
import java.net.HttpURLConnection
import java.net.Socket
import java.net.URI
import java.net.URLDecoder
import java.security.KeyPairGenerator
import java.security.Signature
import java.security.interfaces.RSAPublicKey
import java.util.Base64
import java.util.concurrent.CountDownLatch
import java.util.concurrent.atomic.AtomicInteger
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

/** What a hostile page, another app on the phone, a broken server or bad timing can do to a ChatGPT plan. */
class ChatGptPlanHolesTest {
    private class Saved(@Volatile var record: String? = null) : Keys {
        override fun get(name: String) = record
        override fun set(name: String, key: String?) { record = key }
    }

    private fun signedIn(expires: Long) = Saved("""{"host":"urn:uuid:1","client":"issued","subject":"me","scope":"$grant",
        "expires":$expires,"access":"access0","refresh":"refresh0"}""")

    private fun params(url: String) = URI(url).rawQuery.split("&").associate {
        it.substringBefore('=') to URLDecoder.decode(it.substringAfter('='), "UTF-8")
    }

    private fun reply(access: String = "access1", refresh: String = "refresh1", scope: String? = grant, id: String? = null) =
        buildJsonObject {
            put("access_token", access); put("refresh_token", refresh); put("token_type", "Bearer"); put("expires_in", 3600)
            scope?.let { put("scope", it) }
            id?.let { put("id_token", it) }
        }

    private suspend fun trouble(action: suspend () -> Unit): Down {
        try { action() } catch (e: Down) { return e }
        throw AssertionError("Expected a message for the user.")
    }
    private val Down.name get() = line?.key?.name

    // A raw request, as any app on the phone can send it.
    private fun raw(port: Int, target: String, host: String = "127.0.0.1:$port"): String = Socket("127.0.0.1", port).use {
        it.soTimeout = 8000
        it.getOutputStream().write("GET $target HTTP/1.1\r\nHost: $host\r\n\r\n".encodeToByteArray())
        it.getInputStream().bufferedReader().readLine().orEmpty()
    }

    private fun port(url: String) = URI(params(url).getValue("redirect_uri")).port
    private fun answer(url: String, more: String = "&client_id=issued") = "/auth/callback?code=c&state=" + params(url)["state"] + more

    @Test fun `nobody without the state can end or finish a sign in`() = runBlocking {
        val login = PlanLogin("urn:uuid:1", null)
        val seen = CompletableDeferred<List<String>>()
        val fields = withTimeout(20_000) {
            login.receive { url ->
                launch(Dispatchers.IO) {
                    val p = port(url)
                    val state = params(url)["state"]
                    val bad = listOf("/auth/callback?%zz", "/auth/callback?state=%", "/auth/callback?error=access_denied",
                        "/auth/callback?code=evil&client_id=evil&state=guess", "/auth/callback?code=evil&state=$state&state=$state", "/favicon.ico")
                        .map { raw(p, it) } + runCatching { raw(p, answer(url), "evil.example:$p") }.getOrDefault("closed")
                    seen.complete(bad + raw(p, answer(url)))
                }
            }
        }
        assertEquals("c", fields["code"])
        assertEquals("issued", fields["client_id"])
        assertEquals("HTTP/1.1 200 OK", seen.await().last())
        assertTrue(seen.await().dropLast(1).none { "200" in it })
    }

    @Test fun `a caller that sends a byte now and then does not keep the browser out`() = runBlocking {
        val login = PlanLogin("urn:uuid:1", null)
        val drip = Socket()
        val work = launch(Dispatchers.IO) {
            val fields = withTimeout(9_000) {
                login.receive { url ->
                    drip.connect(java.net.InetSocketAddress("127.0.0.1", port(url)))
                    this@runBlocking.launch(Dispatchers.IO) {
                        runCatching { repeat(60) { drip.getOutputStream().write('a'.code); delay(200) } }
                    }
                    this@runBlocking.launch(Dispatchers.IO) { delay(300); runCatching { raw(port(url), answer(url)) } }
                }
            }
            assertEquals("c", fields["code"])
        }
        try { work.join() } finally { drip.close() }
        assertFalse(work.isCancelled)
    }

    private val pair by lazy { KeyPairGenerator.getInstance("RSA").apply { initialize(2048) }.generateKeyPair() }
    private fun code(data: ByteArray) = Base64.getUrlEncoder().withoutPadding().encodeToString(data)
    private fun code(text: String) = code(text.encodeToByteArray())
    private val published by lazy {
        val rsa = pair.public as RSAPublicKey
        buildJsonObject {
            putJsonArray("keys") {
                addJsonObject {
                    put("kty", "RSA"); put("kid", "unit"); put("use", "sig"); put("alg", "RS256")
                    put("n", code(rsa.modulus.toByteArray())); put("e", code(rsa.publicExponent.toByteArray()))
                }
            }
        }
    }

    private fun token(nonce: String = "n", sub: String = "me", header: String = """{"alg":"RS256","kid":"unit"}""", claims: String = "",
        aud: String = "\"issued\"", iss: String = issuer, exp: String = ""","exp":9000"""): String {
        val body = code(header) + "." + code("""{"iss":"$iss","aud":$aud,"sub":"$sub","nonce":"$nonce"$exp$claims}""")
        val sig = Signature.getInstance("SHA256withRSA").apply { initSign(pair.private); update(body.encodeToByteArray()) }
        return body + "." + code(sig.sign())
    }

    @Test fun `only an identity from OpenAI for this sign in counts`() {
        fun check(token: String) = identity(token, published, "issued", "n", 4000)
        assertEquals("me", check(token()))
        assertEquals("me", check(token(aud = """["issued"]""")))
        assertEquals("me", check(token(aud = """["issued","other"]""", claims = ""","azp":"issued"""")))
        // A phone whose clock is half a minute slow can still sign in.
        assertEquals("me", check(token(claims = ""","nbf":4030""")))
        val good = token()
        val none = code("""{"alg":"none","kid":"unit"}""") + "." + good.split('.')[1] + "."
        val shared = (code("""{"alg":"HS256","kid":"unit"}""") + "." + good.split('.')[1]).let {
            val mac = Mac.getInstance("HmacSHA256").apply { init(SecretKeySpec(pair.public.encoded, "HmacSHA256")) }
            it + "." + code(mac.doFinal(it.encodeToByteArray()))
        }
        val changed = good.split('.').let { it[0] + "." + code("""{"iss":"$issuer","aud":"issued","sub":"you","nonce":"n","exp":9000}""") + "." + it[2] }
        for ((name, bad) in mapOf(
            "no signature" to none, "shared secret" to shared, "changed" to changed, "cut" to good.substringBeforeLast('.'),
            "unknown key" to token(header = """{"alg":"RS256","kid":"other"}"""), "no key name" to token(header = """{"alg":"RS256"}"""),
            "critical" to token(header = """{"alg":"RS256","kid":"unit","crit":["x"]}"""),
            "issuer" to token(iss = "https://auth.openai.com.example"), "audience" to token(aud = "\"dynamic_agent_client\""),
            "several" to token(aud = """["issued","other"]"""), "other party" to token(claims = ""","azp":"other""""),
            "expired" to token(exp = ""","exp":4000"""), "endless" to token(exp = ""), "later" to token(claims = ""","nbf":4500"""),
            "nonce" to token(nonce = "old"), "nobody" to token(sub = ""),
        )) assertTrue(name, runCatching { check(bad) }.isFailure)
    }

    /** One sign-in with a browser that says yes at once. */
    private suspend fun ChatGptPlan.connect(another: Boolean = false, look: (Map<String, String>) -> Unit = {}) = coroutineScope {
        signIn(another) { url ->
            look(params(url))
            launch(Dispatchers.IO) { raw(port(url), answer(url, if (params(url)["client_id"] == "dynamic_agent_client") "&client_id=issued" else "")) }
        }
    }

    @Test fun `an answer that cannot be read never quotes a token`() = runBlocking {
        BrainServer { send("""{"access_token":"SECRET-A","refresh_token":"SECRET-R" oops""") }.use { server ->
            val saved = Saved()
            val plan = ChatGptPlan(saved, { path, fields -> accountReply(URI(server.base + path).open(true), path, fields) }) { 4000 }
            val e = trouble { plan.connect() }
            assertFalse(e.stackTraceToString(), "SECRET" in e.stackTraceToString())
            assertFalse(plan.status().connected)
        }
        // The same for a damaged record. It must not lock the user out either.
        val saved = Saved("""{"access":"SECRET-A","refresh":"SECRET-R" oops""")
        val plan = ChatGptPlan(saved, { _, _ -> throw AssertionError() }) { 4000 }
        assertFalse(plan.status().connected)
        val e = trouble { plan.access() }
        assertFalse(e.stackTraceToString(), "SECRET" in e.stackTraceToString())
        assertTrue(plan.signOut())
    }

    @Test fun `only a refused token signs out and a server problem does not`() = runBlocking {
        BrainServer { }.use { server ->
            BrainServer { send("{}") }.use { elsewhere ->
                suspend fun renew(expires: Long, answer: com.sun.net.httpserver.HttpExchange.() -> Unit): Pair<String?, Boolean> {
                    server.answer = answer
                    val saved = signedIn(expires)
                    val plan = ChatGptPlan(saved, { path, fields -> accountReply(URI(server.base + path).open(true), path, fields) }) { 4000 }
                    val got = try { plan.access() } catch (e: Down) { e.name }
                    return got to plan.status().connected
                }
                val gone = "BRAIN_PLAN_SIGN_IN" to false
                assertEquals(gone, renew(3000) { send("""{"error":"invalid_grant"}""", 400) })
                assertEquals(gone, renew(3000) { send("""{"error":{"code":"refresh_token_reused","message":"used"}}""", 401) })
                assertEquals(gone, renew(3000) { send("""{"error":{"code":"refresh_token_expired"}}""", 403) })
                // Our mistake or theirs, but not the end of this token.
                assertEquals("BRAIN_PLAN_SIGN_IN" to true, renew(3000) { send("""{"error":"invalid_client"}""", 400) })
                assertEquals("BRAIN_PLAN_SIGN_IN" to true, renew(3000) { send("""{"error":"invalid_request"}""", 400) })
                for (code in listOf(429, 500, 503)) assertEquals("BRAIN_TIMEOUT" to true, renew(3000) { send("""{"error":"invalid_grant"}""", code) })
                assertEquals("BRAIN_TIMEOUT" to true, renew(3000) { send("""{"access_token":"${"a".repeat(300_000)}"}""") })
                assertEquals("BRAIN_TIMEOUT" to true, renew(3000) { responseHeaders.add("Location", elsewhere.base); sendResponseHeaders(307, -1) })
                assertTrue(elsewhere.requests.isEmpty())
                // The old one still works for a minute.
                assertEquals("access0" to true, renew(4060) { send("", 503) })
            }
        }
    }

    @Test fun `a stop does not wait for a renewal and does not lose it`() = runBlocking {
        val asked = CountDownLatch(1)
        val go = CountDownLatch(1)
        val renewals = AtomicInteger()
        val plan = ChatGptPlan(signedIn(3000), { _, fields ->
            assertEquals("refresh0", fields["refresh_token"])
            renewals.incrementAndGet(); asked.countDown(); go.await()
            reply()
        }) { 4000 }
        val request = launch(Dispatchers.IO) { plan.access() }
        withContext(Dispatchers.IO) { asked.await() }
        try { assertNotNull("still waiting", withTimeoutOrNull(2_000) { request.cancelAndJoin() }) } finally { go.countDown() }
        assertEquals("access1", plan.access())
        assertEquals(1, renewals.get())
    }

    @Test fun `an open browser page blocks no request and a sign out beats it`() = runBlocking {
        val saved = signedIn(9000)
        val plan = ChatGptPlan(saved, { path, _ -> if (path == revokePath) JsonObject(emptyMap()) else throw AssertionError("exchanged") }) { 4000 }
        val page = CompletableDeferred<String>()
        val result = async(Dispatchers.IO) { runCatching { plan.signIn { page.complete(it) } } }
        val url = page.await()
        assertEquals("access0", withTimeoutOrNull(2_000) { plan.access() })
        assertEquals(true, withTimeoutOrNull(2_000) { plan.signOut() })
        withContext(Dispatchers.IO) { raw(port(url), answer(url, "")) }
        assertEquals("BRAIN_PLAN_SIGN_IN_FAILED", (result.await().exceptionOrNull() as Down).name)
        assertFalse(plan.status().connected)
    }

    @Test fun `a failed first sign in does not register the app twice`() = runBlocking {
        val saved = Saved()
        var nonce = ""
        var broken = true
        val plan = ChatGptPlan(saved, { path, _ ->
            if (path == tokenPath && broken) throw java.io.IOException("away")
            if (path == tokenPath) reply(id = token(nonce)) else published
        }) { 4000 }
        assertEquals("BRAIN_PLAN_SIGN_IN_FAILED", trouble { plan.connect() }.name)
        assertFalse(plan.status().connected)
        broken = false
        plan.connect { assertEquals("issued", it["client_id"]); assertFalse("agent_name_hint" in it); nonce = it.getValue("nonce") }
        assertTrue(plan.status().connected)
        assertEquals("access1", plan.access())
    }

    @Test fun `without the permission or with another account nothing is replaced`() = runBlocking {
        var nonce = ""
        var scope: String? = "openid profile email"
        var who = "me"
        val saved = signedIn(9000)
        val plan = ChatGptPlan(saved, { path, _ -> if (path == tokenPath) reply(scope = scope, id = token(nonce, who)) else published }) { 4000 }
        assertEquals("BRAIN_PLAN_NOT_ALLOWED", trouble { plan.connect { nonce = it.getValue("nonce") } }.name)
        assertEquals("access0", plan.access())
        scope = grant
        who = "you"
        assertEquals("BRAIN_PLAN_ACCOUNT", trouble { plan.connect { nonce = it.getValue("nonce") } }.name)
        assertEquals("access0", plan.access())
        // Switched off in ChatGPT's settings later on.
        val later = signedIn(3000)
        val renewed = ChatGptPlan(later, { _, _ -> reply(scope = "openid") }) { 4000 }
        assertEquals("BRAIN_PLAN_NOT_ALLOWED", trouble { renewed.access() }.name)
        assertFalse(renewed.status().connected)
        assertFalse("access" in later.record!!)
    }

    @Test fun `signed out it says so and asks for no key`() = runBlocking {
        val brain = ChatGptBrain("model", "", ChatGptPlan(Saved(), { _, _ -> throw AssertionError() }) { 4000 })
        assertFalse(brain.sees)
        assertFalse(brain.near)
        assertEquals("BRAIN_PLAN_SIGN_IN", trouble { brain.ask("hello", byteArrayOf(1)) }.name)
    }

    @Test fun `a failed response is not judged by the request it repeats`() {
        fun end(data: String) = runCatching { planReply(("data:\n\ndata: $data\n\n").reader().buffered(), {}) {} }.exceptionOrNull() as Down
        fun failed(code: String) = """{"type":"response.failed","response":{"status":"failed","error":{"code":"$code","message":"No."},
            "instructions":"The context of the screen. If the key is out of credits or the model does not exist, say so."}}""".replace("\n", " ")
        assertEquals("BRAIN_SERVER_PROBLEM", end(failed("server_error")).name)
        assertEquals("BRAIN_PLAN_LIMIT", end(failed("subscription_sharing_usage_limit_exceeded")).name)
        assertEquals("BRAIN_OUT_OF_ROOM", end(failed("context_length_exceeded")).name)
        assertEquals("BRAIN_BUSY", end("""{"type":"error","code":"rate_limit_exceeded","message":"Slow down."}""").name)
        assertEquals("BRAIN_INTERRUPTED", end("""{"type":"response.output_text.delta","del""").name)
    }

    @Test fun `a refused plan request says what to do about the plan`() = runBlocking {
        BrainServer { }.use { server ->
            for ((status, code, wanted) in listOf(
                Triple(429, "subscription_sharing_usage_limit_exceeded", "BRAIN_PLAN_LIMIT"),
                Triple(403, "subscription_sharing_user_not_eligible", "BRAIN_PLAN_NOT_ALLOWED"),
                Triple(503, "subscription_sharing_usage_unavailable", "BRAIN_BUSY"),
                Triple(401, "subscription_sharing_invalid_user", "BRAIN_PLAN_SIGN_IN"),
                Triple(400, "subscription_sharing_unsupported_capability", "BRAIN_CANNOT_HANDLE"),
                Triple(403, "", "BRAIN_PLAN_NOT_ALLOWED"),
            )) {
                server.answer = { send(if (code.isEmpty()) """{"detail":"Not in this region."}""" else """{"error":{"code":"$code","message":"x"}}""", status) }
                val open: (URI, Boolean) -> HttpURLConnection = { _, _ -> URI(server.base).toURL().openConnection() as HttpURLConnection }
                assertEquals(code, wanted, trouble { call(resource, "/responses", "t", "{}".encodeToByteArray(), plan = true, open = open) { _, _ -> } }.name)
            }
        }
    }
}
