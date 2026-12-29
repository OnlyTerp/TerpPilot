package terp.core.brains

import kotlinx.coroutines.*
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.serialization.json.*
import terp.core.*
import java.net.HttpURLConnection
import java.net.URI
import java.util.UUID

private const val slot = "chatgpt-plan"
internal const val tokenPath = "/api/accounts/oauth/token"
internal const val revokePath = "/api/accounts/oauth/revoke"
private const val keysPath = "/.well-known/jwks.json"

internal class Reauthorize : Exception()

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
        if (conn.responseCode == 400 && path == tokenPath) throw Reauthorize()
        require(conn.responseCode == 200)
        if (path == revokePath) return JsonObject(emptyMap())
        return conn.inputStream.bufferedReader().use { input ->
            val content = StringBuilder()
            val buffer = CharArray(4096)
            while (true) {
                val n = input.read(buffer)
                if (n == -1) break
                require(content.length + n <= 256 * 1024)
                content.append(buffer, 0, n)
            }
            Json.parseToJsonElement(content.toString()).jsonObject
        }
    } finally { conn.disconnect() }
}

/** One account at a time. The app shares this object between settings and the two conversations. */
class ChatGptPlan internal constructor(
    private val keys: Keys,
    private val request: (String, Map<String, String>) -> JsonObject,
    private val now: () -> Long,
) {
    constructor(keys: Keys) : this(keys, ::accountRequest, { System.currentTimeMillis() / 1000 })
    private val lock = Mutex()
    private fun read() = keys.get(slot)?.let { Json.parseToJsonElement(it).jsonObject } ?: JsonObject(emptyMap())
    private fun save(record: JsonObject) = keys.set(slot, record.toString())
    private fun registration(record: JsonObject) = JsonObject(record.filterKeys { it in listOf("host", "client", "subject", "welcomed") })

    class Status(val registered: Boolean, val connected: Boolean, val welcome: Boolean)
    class Model(val id: String, val title: String)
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

    /** Open the system browser, never a WebView. No secret leaves the encrypted key store for the UI. */
    suspend fun signIn(another: Boolean = false, open: suspend (String) -> Unit) = withContext(Dispatchers.IO) {
        lock.withLock {
            val before = read()
            require(!another || "refresh" !in before)
            val host = before.field("host").ifEmpty { "urn:uuid:" + UUID.randomUUID() }
            if ("host" !in before) save(buildJsonObject { put("host", host) })
            val returning = before.field("client").takeIf { !another && it.isNotEmpty() }
            val login = PlanLogin(host, returning)
            val fields = withTimeout(300_000) { login.receive(open) }
            val client = fields.getValue("client_id")
            val response = request(tokenPath, fields)
            val subject = identity(response.field("id_token"), request(keysPath, emptyMap()), client, login.nonce, now())
            if (returning != null) require(subject == before.field("subject"))
            val info = buildJsonObject {
                put("client", client)
                put("subject", subject)
                put("host", host)
                if ("welcomed" in before) put("welcomed", true)
            }
            ensureActive()
            save(tokens(info, response))
        }
    }

    private fun tokens(previous: JsonObject, received: JsonObject): JsonObject {
        require(received.field("token_type").equals("Bearer", true))
        val scope = if ("scope" in received) received.field("scope") else previous.field("scope")
        require(grant in scope.split(' '))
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
    internal suspend fun access() = withContext(Dispatchers.IO) {
        lock.withLock {
            val old = read()
            if ("refresh" !in old) throw Down(Line(Line.Key.BRAIN_CHECK_KEY))
            if (old.getValue("expires").jsonPrimitive.long > now() + 90) return@withLock old.field("access")
            try {
                val renewed = request(tokenPath, mapOf("grant_type" to "refresh_token", "resource" to resource,
                    "client_id" to old.field("client"), "refresh_token" to old.field("refresh")))
                val next = tokens(old, renewed)
                save(next)
                next.field("access")
            } catch (_: Reauthorize) {
                save(registration(old))
                throw Down(Line(Line.Key.BRAIN_CHECK_KEY))
            } catch (e: CancellationException) { throw e }
            catch (_: Exception) { throw Down(Line(Line.Key.BRAIN_TIMEOUT)) }
        }
    }

    suspend fun models(): List<Model> = call(resource, "/models", access()) { reader, _ ->
        catalog(Json.parseToJsonElement(reader.readText()).jsonObject)
    }

    /** The caller stops active requests first. A network failure must not keep a signed-in session. */
    suspend fun signOut(): Boolean = withContext(Dispatchers.IO) {
        lock.withLock {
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
                Model(id, entry.field("display_name").ifBlank { id })
            }.distinctBy { it.id }.ifEmpty { throw Down(Line(Line.Key.BRAIN_LOAD_MODEL)) }
        }
    }
}

/** Only text is accepted. Screen images remain disabled when this provider is chosen. */
class ChatGptBrain(override val name: String, rules: String, plan: ChatGptPlan) : Brain {
    override val room = 24_000
    private val talk = Conversation(resource, name, rules, { null }, anthropic = false, plan = plan)
    override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit) =
        talk.ask(text, null, onText)
    override fun fresh() = talk.fresh()
    override fun close() = talk.close()
}
