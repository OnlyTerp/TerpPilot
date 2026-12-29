package terp.core.brains

import kotlinx.coroutines.*
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.serialization.json.*
import terp.core.*
import java.io.IOException
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URI
import java.util.UUID

private const val slot = "chatgpt-plan"
internal const val tokenPath = "/api/accounts/oauth/token"
internal const val revokePath = "/api/accounts/oauth/revoke"
private const val keysPath = "/.well-known/jwks.json"

/** [spent]: these tokens will never work again. Any other refusal keeps them. */
internal class Reauthorize(val spent: Boolean) : Exception()

private val spentCodes = setOf("invalid_grant", "invalid_refresh_token", "token_expired", "refresh_token_expired",
    "refresh_token_invalidated", "refresh_token_reused")

private val signInAgain get() = Down(Line(Line.Key.BRAIN_PLAN_SIGN_IN))

private fun bounded(input: InputStream, limit: Int): String = input.bufferedReader().use { reader ->
    val content = StringBuilder()
    val buffer = CharArray(4096)
    while (true) {
        val n = reader.read(buffer)
        if (n == -1) break
        if (content.length + n > limit) throw IOException()
        content.append(buffer, 0, n)
    }
    content.toString()
}

/** The only network destinations for a browser grant. Never pass a provider address here. */
private fun accountRequest(path: String, fields: Map<String, String>): JsonObject {
    require(path == tokenPath || path == revokePath || path == keysPath)
    return accountReply(URI(issuer + path).open(hasKey = true), path, fields)
}

internal fun accountReply(conn: HttpURLConnection, path: String, fields: Map<String, String>): JsonObject {
    try {
        conn.connectTimeout = 10000
        conn.readTimeout = 15000
        conn.useCaches = false
        if (fields.isNotEmpty()) {
            val body = form(fields).encodeToByteArray()
            conn.requestMethod = "POST"
            conn.doOutput = true
            conn.setFixedLengthStreamingMode(body.size)
            conn.setRequestProperty("Content-Type", "application/x-www-form-urlencoded")
            conn.outputStream.use { it.write(body) }
        }
        val status = conn.responseCode
        if (status != 200) {
            if (path == tokenPath && status in 400..499 && status != 408 && status != 429) {
                val why = try { conn.errorStream?.let { bounded(it, 16 * 1024) } } catch (_: IOException) { null }
                // Java hides the text of a 401 after a streamed request. Without one, the token counts as refused.
                throw Reauthorize(spent = if (why == null) status == 401 else planError(why).code in spentCodes)
            }
            throw IOException("HTTP $status")
        }
        if (path == revokePath) return JsonObject(emptyMap())
        return Json.parseToJsonElement(bounded(conn.inputStream, 256 * 1024)).jsonObject
    } finally { conn.disconnect() }
}

/** One account at a time. The app shares this object between settings and the two conversations. */
class ChatGptPlan internal constructor(
    private val keys: Keys,
    private val request: (String, Map<String, String>) -> JsonObject,
    private val now: () -> Long,
) {
    constructor(keys: Keys) : this(keys, ::accountRequest, { System.currentTimeMillis() / 1000 })
    /** Of the saved record. Never held while a browser is open. */
    private val lock = Mutex()
    private val signing = Mutex()
    private var signOuts = 0
    // A stop must not wait for the network, and must not lose the replacement of a token that is already used up.
    private val renewals = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    // A parser quotes what it could not read, and here that would be the tokens. A damaged record counts as none.
    private fun read(): JsonObject = keys.get(slot)?.let {
        try { Json.parseToJsonElement(it) as? JsonObject } catch (_: IllegalArgumentException) { null }
    } ?: JsonObject(emptyMap())
    private fun save(record: JsonObject) = keys.set(slot, record.toString())
    private fun registration(record: JsonObject) = JsonObject(record.filterKeys { it in listOf("host", "client", "subject", "welcomed") })

    class Status(val registered: Boolean, val connected: Boolean, val welcome: Boolean)
    class Model(val id: String, val title: String, val suggested: Boolean = false,
        val efforts: Set<String> = emptySet())
    fun status(): Status {
        val saved = read()
        val connected = saved.field("refresh").isNotBlank()
        return Status("client" in saved, connected, connected && "welcomed" !in saved)
    }

    suspend fun welcomed() = withContext(Dispatchers.IO) {
        lock.withLock {
            val old = read()
            if ("refresh" in old) save(JsonObject(old + ("welcomed" to JsonPrimitive(true))))
        }
    }

    /**
     * Open the system browser, never a WebView. No secret leaves the encrypted key store for the UI.
     * Throws [Down] without a cause: a cause could quote a token or the address of the sign-in page.
     */
    suspend fun signIn(another: Boolean = false, open: suspend (String) -> Unit) = withContext(Dispatchers.IO) {
        signing.withLock {
            val (before, signOutsBefore) = lock.withLock {
                val saved = read()
                require(!another || "refresh" !in saved)
                val named = if ("host" in saved) saved else JsonObject(saved + ("host" to JsonPrimitive("urn:uuid:" + UUID.randomUUID())))
                if (named !== saved) save(named)
                named to signOuts
            }
            val host = before.field("host")
            val returning = before.field("client").takeIf { !another && it.isNotEmpty() }
            val login = PlanLogin(host, returning)
            try {
                val fields = withTimeoutOrNull(300_000) { login.receive(open) } ?: throw IOException()
                lock.withLock {
                    if (signOuts != signOutsBefore) throw IOException()
                    val client = fields.getValue("client_id")
                    // Registered from here on. If the rest fails, the next try must not register TerpPilot a second time.
                    if ("client" !in before) save(JsonObject(before + ("client" to JsonPrimitive(client))))
                    val response = request(tokenPath, fields)
                    val subject = identity(response.field("id_token"), request(keysPath, emptyMap()), client, login.nonce, now())
                    if (returning != null && "subject" in before && subject != before.field("subject"))
                        throw Down(Line(Line.Key.BRAIN_PLAN_ACCOUNT))
                    val info = buildJsonObject {
                        put("client", client)
                        put("subject", subject)
                        put("host", host)
                        if ("welcomed" in before) put("welcomed", true)
                    }
                    ensureActive()
                    save(tokens(info, response))
                }
            } catch (e: CancellationException) { throw e }
            catch (e: Down) { throw e }
            catch (_: Exception) { throw Down(Line(Line.Key.BRAIN_PLAN_SIGN_IN_FAILED)) }
        }
    }

    private fun tokens(previous: JsonObject, received: JsonObject): JsonObject {
        val scope = if ("scope" in received) received.field("scope") else previous.field("scope")
        if (grant !in scope.split(' ')) throw Down(Line(Line.Key.BRAIN_PLAN_NOT_ALLOWED))
        require(received.field("token_type").equals("Bearer", true))
        val expires = received.getValue("expires_in").jsonPrimitive.long
        require(expires in 1..Int.MAX_VALUE.toLong())
        return buildJsonObject {
            registration(previous).forEach { (k, v) -> put(k, v) }
            put("scope", scope)
            put("expires", now() + expires)
            put("access", received.field("access_token").also { require(it.isNotBlank()) })
            put("refresh", received.field("refresh_token").also { require(it.isNotBlank()) })
        }
    }

    /** Serialize rotating refresh tokens. Keep no usable credentials in the settings file. */
    internal suspend fun access(): String = renewals.async { lock.withLock { usable() } }.await()

    private fun usable(): String {
        val old = try { read() } catch (_: Exception) { throw signInAgain }
        if ("refresh" !in old) throw signInAgain
        val until = (old["expires"] as? JsonPrimitive)?.longOrNull ?: 0
        if (until > now() + 90) return old.field("access")
        val renewed = try {
            request(tokenPath, mapOf("grant_type" to "refresh_token", "resource" to resource,
                "client_id" to old.field("client"), "refresh_token" to old.field("refresh")))
        } catch (e: Reauthorize) {
            if (e.spent) save(registration(old))
            throw signInAgain
        } catch (_: Exception) {
            if (until > now()) return old.field("access")
            throw Down(Line(Line.Key.BRAIN_TIMEOUT))
        }
        return try {
            tokens(old, renewed).also(::save).field("access")
        } catch (e: Down) {
            // The plan was switched off for TerpPilot. The old refresh token is used up either way.
            save(registration(old))
            throw e
        } catch (_: Exception) { throw Down(Line(Line.Key.BRAIN_SERVER_PROBLEM)) }
    }

    suspend fun models(): List<Model> = call(resource, "/models", access(), plan = true) { reader, _ ->
        catalog(Json.parseToJsonElement(reader.readText()).jsonObject)
    }

    /** The caller stops active requests first. A network failure must not keep a signed-in session. */
    suspend fun signOut(): Boolean = withContext(Dispatchers.IO) {
        lock.withLock {
            signOuts++
            val old = read()
            if ("refresh" !in old) return@withLock true
            save(registration(old))
            val fields = mapOf("client_id" to old.field("client"), "token" to old.field("refresh"),
                "token_type_hint" to "refresh_token")
            repeat(2) { attempt ->
                try {
                    request(revokePath, fields)
                    return@withLock true
                } catch (e: CancellationException) { throw e }
                catch (_: Exception) { if (attempt == 0) delay(750) }
            }
            false
        }
    }

    internal companion object {
        fun catalog(reply: JsonObject): List<Model> {
            val models = reply["models"] as? JsonArray ?: throw Down(Line(Line.Key.BRAIN_LOAD_MODEL))
            return models.mapNotNull { item ->
                val entry = item as? JsonObject ?: return@mapNotNull null
                val id = entry.field("slug")
                if (entry.field("visibility") != "list" || id.isBlank()) return@mapNotNull null
                val efforts = (entry["supported_reasoning_levels"] as? JsonArray).orEmpty().mapNotNull {
                    when (it) {
                        is JsonObject -> it.field("effort")
                        is JsonPrimitive -> it.takeIf { level -> level.isString }?.content
                        else -> null
                    }
                }.filter { it.isNotBlank() }.toSet()
                val suggested = entry["is_default"] == JsonPrimitive(true) || id == reply.field("default_model")
                Model(id, entry.field("display_name").ifBlank { id }, suggested, efforts)
            }.distinctBy { it.id }.ifEmpty { throw Down(Line(Line.Key.BRAIN_LOAD_MODEL)) }
        }
    }
}

/** Only text is accepted. Screen images remain disabled when this provider is chosen. */
class ChatGptBrain(override val name: String, rules: String, plan: ChatGptPlan,
    effort: String = "", fast: Boolean = false) : Brain {
    override val room = 24_000
    private val talk = Conversation(resource, name, rules, { null }, anthropic = false, plan = plan, effort = effort, fast = fast)
    override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit) =
        talk.ask(text, null, onText)
    override fun fresh() = talk.fresh()
    override fun close() = talk.close()
}
