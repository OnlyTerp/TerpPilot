package terp.core.brains

import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.serialization.json.*
import java.io.IOException
import java.math.BigInteger
import java.net.*
import java.security.KeyFactory
import java.security.MessageDigest
import java.security.SecureRandom
import java.security.Signature
import java.security.spec.RSAPublicKeySpec
import java.util.Base64

internal const val issuer = "https://auth.openai.com"
internal const val resource = "https://api.openai.com/v1"
internal const val grant = "chatgpt.tokens.use.direct"
internal const val firstClient = "dynamic_agent_client"

internal fun JsonObject.field(name: String) =
    (get(name) as? JsonPrimitive)?.takeIf { it.isString }?.content.orEmpty()

internal fun form(fields: Map<String, String>) = fields.entries.joinToString("&") {
    it.key + "=" + URLEncoder.encode(it.value, "UTF-8")
}

private fun random() = Base64.getUrlEncoder().withoutPadding()
    .encodeToString(ByteArray(32).also { SecureRandom().nextBytes(it) })

/** One browser trip. Only a code and state cross the loopback socket. */
internal class PlanLogin(private val host: String, private val client: String?) {
    private val verifier = random()
    private val state = random()
    val nonce = random()
    private val path = "/auth/callback"
    private fun callback(port: Int) = "http://127.0.0.1:$port$path"

    fun url(port: Int): String {
        val challenge = MessageDigest.getInstance("SHA-256").digest(verifier.encodeToByteArray())
        val fields = mutableMapOf(
            "client_id" to (client ?: firstClient), "response_type" to "code",
            "ext_agent_host_id" to host, "redirect_uri" to callback(port), "resource" to resource,
            "scope" to "openid profile email offline_access resource.invoke $grant",
            "state" to state, "nonce" to nonce, "code_challenge_method" to "S256",
            "code_challenge" to Base64.getUrlEncoder().withoutPadding().encodeToString(challenge)
        )
        if (client == null) fields["agent_name_hint"] = "TerpPilot"
        return "$issuer/api/accounts/authorize?" + form(fields)
    }

    fun exchange(target: String, port: Int): Map<String, String>? {
        if (target.substringBefore('?') != path || '#' in target) return null
        val args = mutableMapOf<String, String>()
        fun decode(s: String) = URLDecoder.decode(s, "UTF-8")
        // Any page or app on this phone can call here. Before the state is right, nothing may end the sign-in.
        try {
            for (pair in target.substringAfter('?', "").split('&')) {
                val name = decode(pair.substringBefore('='))
                if (args.put(name, decode(pair.substringAfter('=', ""))) != null) return null
            }
        } catch (_: IllegalArgumentException) { return null }
        if (args["state"] != state) return null
        require("error" !in args && (args["iss"] ?: issuer) == issuer)
        val id = requireNotNull(args["client_id"] ?: client)
        require(id.isNotBlank() && id != firstClient && (client == null || client == id))
        val code = requireNotNull(args["code"]).also { require(it.isNotBlank()) }
        return mapOf("grant_type" to "authorization_code", "client_id" to id, "code" to code,
            "code_verifier" to verifier, "redirect_uri" to callback(port), "resource" to resource)
    }

    suspend fun receive(open: suspend (String) -> Unit): Map<String, String> {
        ServerSocket(0, 4, InetAddress.getByName("127.0.0.1")).use { listener ->
            listener.soTimeout = 400
            val port = listener.localPort
            open(url(port))
            while (true) {
                currentCoroutineContext().ensureActive()
                val incoming = try { listener.accept() } catch (_: SocketTimeoutException) { continue }
                incoming.use { socket ->
                    socket.soTimeout = 1500
                    val target = try { request(socket, port) } catch (_: IOException) { null }
                    if (target != null) {
                        val result = runCatching { exchange(target, port) }
                        val done = result.isFailure || result.getOrNull() != null
                        val status = if (done) "200 OK" else "400 Bad Request"
                        val body = if (done) "Return to TerpPilot." else "Invalid request."
                        try {
                            socket.getOutputStream().write(("HTTP/1.1 $status\r\nConnection: close\r\n" +
                                "Content-Type: text/plain; charset=utf-8\r\nCache-Control: no-store\r\n" +
                                "Referrer-Policy: no-referrer\r\nContent-Length: "+body.length+"\r\n\r\n"+body).encodeToByteArray())
                        } catch (_: IOException) { /* the browser may already be closed */ }
                        result.getOrThrow()?.let { return it }
                    }
                }
            }
        }
    }

    private suspend fun request(socket: Socket, port: Int): String? {
        val input = socket.getInputStream().buffered()
        val header = StringBuilder()
        // One connection at a time: a caller that sends a byte now and then must not keep the browser out.
        val end = System.nanoTime() + 2_000_000_000
        while (header.length < 16384 && System.nanoTime() < end) {
            currentCoroutineContext().ensureActive()
            val b = input.read()
            if (b < 0) return null
            header.append(b.toChar())
            if (b == 10 && header.endsWith("\r\n\r\n")) {
                val lines = header.toString().split("\r\n")
                val host = lines.singleOrNull { it.startsWith("Host:", true) } ?: return null
                if (host.substringAfter(':').trim() != "127.0.0.1:$port") return null
                val start = lines.first().split(" ")
                return start.getOrNull(1)?.takeIf { start.size == 3 && start[0] == "GET" && start[2].startsWith("HTTP/1.") }
            }
        }
        return null
    }
}

/** OpenAI publishes RS256 signing keys. Never follow a URL supplied by a token. */
internal fun identity(token: String, keys: JsonObject, client: String, nonce: String, now: Long): String {
    val pieces = token.split('.')
    require(pieces.size == 3)
    fun bytes(s: String) = Base64.getUrlDecoder().decode(s)
    fun json(s: String) = Json.parseToJsonElement(bytes(s).decodeToString()).jsonObject
    val header = json(pieces[0])
    val kid = header.field("kid")
    require(header.field("alg") == "RS256" && kid.isNotEmpty() && "crit" !in header)
    val jwk = keys.getValue("keys").jsonArray.map { it.jsonObject }.single { it.field("kid") == kid }
    require(jwk.field("kty") == "RSA" && jwk.field("use") in listOf("", "sig") && jwk.field("alg") in listOf("", "RS256"))
    val spec = RSAPublicKeySpec(BigInteger(1, bytes(jwk.field("n"))), BigInteger(1, bytes(jwk.field("e"))))
    val signature = Signature.getInstance("SHA256withRSA")
    signature.initVerify(KeyFactory.getInstance("RSA").generatePublic(spec))
    signature.update((pieces[0] + "." + pieces[1]).encodeToByteArray())
    require(signature.verify(bytes(pieces[2])))
    val claims = json(pieces[1])
    val audience = claims["aud"]
    require(audience == JsonPrimitive(client) || audience is JsonArray && JsonPrimitive(client) in audience &&
        (audience.size == 1 || claims.field("azp") == client))
    require("azp" !in claims || claims.field("azp") == client)
    require(claims.field("iss") == issuer && claims.field("nonce") == nonce)
    require(claims.getValue("exp").jsonPrimitive.long > now)
    // The clock of a phone can be a little slow.
    if ("nbf" in claims) require(claims.getValue("nbf").jsonPrimitive.long <= now + 60)
    return claims.field("sub").also { require(it.isNotBlank()) }
}
