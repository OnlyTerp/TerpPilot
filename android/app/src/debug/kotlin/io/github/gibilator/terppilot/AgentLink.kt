package io.github.gibilator.terppilot

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import org.json.JSONObject
import java.io.IOException
import java.net.InetAddress
import java.net.Proxy
import java.net.URL
import java.security.KeyStore
import java.security.MessageDigest
import java.security.cert.CertificateException
import java.security.cert.X509Certificate
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLContext
import javax.net.ssl.X509TrustManager

internal class PcError(val status: Int, message: String) : IOException(message)

/** The fingerprint comes from the PC's settings, not the network. Check before sending even the pairing code. */
internal class AgentLink(val address: String, private val pin: String, private var cookie: String = "") {
    init {
        require(address.matches(Regex("[0-9]{1,3}(\\.[0-9]{1,3}){3}")) &&
            address.split('.').all { it.toInt() in 0..255 && it.toInt().toString() == it } &&
            InetAddress.getByName(address).let { it.isSiteLocalAddress || it.isLoopbackAddress })
        require(pin.matches(Regex("[0-9A-F]{32}([0-9A-F]{32})?")))
    }

    private val tls by lazy {
        val trust = object : X509TrustManager {
            override fun getAcceptedIssuers() = emptyArray<X509Certificate>()
            override fun checkClientTrusted(chain: Array<X509Certificate>, type: String) = throw CertificateException()
            override fun checkServerTrusted(chain: Array<X509Certificate>, type: String) {
                val cert = chain.singleOrNull() ?: throw CertificateException()
                cert.checkValidity()
                val digest = MessageDigest.getInstance("SHA-256").digest(cert.encoded)
                if (!digest.joinToString("") { "%02X".format(it) }.startsWith(pin)) throw CertificateException()
            }
        }
        SSLContext.getInstance("TLS").apply { init(null, arrayOf(trust), null) }.socketFactory
    }

    fun post(path: String, body: JSONObject): JSONObject {
        val origin = "https://$address:47625"
        val c = URL(origin + path).openConnection(Proxy.NO_PROXY) as HttpsURLConnection
        val measure = path == "/crew" && body.optString("action") == "list" && !requested
        requested = true
        fun mark(stage: String) {
            if (measure) android.util.Log.i("PhoneStart", "$stage ${android.os.SystemClock.elapsedRealtime() - android.os.Process.getStartElapsedRealtime()} ms since process start")
        }
        try {
            c.sslSocketFactory = tls
            c.instanceFollowRedirects = false
            c.useCaches = false
            c.connectTimeout = 2500
            c.readTimeout = when (path) { "/paired" -> 24000; else -> 8000 }
            c.requestMethod = "POST"
            c.doOutput = true
            c.setRequestProperty("Origin", origin)
            c.setRequestProperty("X-TerpPilot", "1")
            c.setRequestProperty("Content-Type", "application/json")
            if (cookie.isNotEmpty()) c.setRequestProperty("Cookie", cookie)
            val bytes = body.toString().toByteArray()
            c.setFixedLengthStreamingMode(bytes.size)
            mark("TLS configured")
            c.outputStream.use { it.write(bytes) }
            mark("Request written")
            val code = c.responseCode
            val response = (if (code == 200) c.inputStream else c.errorStream)?.bufferedReader()?.use { JSONObject(it.readText()) }
                ?: throw IOException()
            if (code != 200) throw PcError(code, response.optString("why", "Check the PC."))
            if (path == "/paired" && response.optString("state") == "yes") {
                cookie = c.getHeaderField("Set-Cookie")?.substringBefore(';')?.takeIf {
                    it.matches(Regex("__Host-phone=[a-zA-Z0-9_-]{43}"))
                } ?: throw IOException()
            }
            return response
        } finally { c.disconnect() }
    }

    private var requested = false

    // A foreground action and Android's quiet periodic check share one phone at the PC.
    suspend fun crew(action: String, of: String? = null, text: String? = null) = requests.withLock {
        post("/crew", JSONObject().put("action", action).put("of", of).put("text", text))
    }

    fun remember(context: Context) {
        val generator = KeyGenerator.getInstance("AES", "AndroidKeyStore")
        generator.init(KeyGenParameterSpec.Builder(KEY, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build())
        val box = Cipher.getInstance("AES/GCM/NoPadding")
        box.init(Cipher.ENCRYPT_MODE, generator.generateKey())
        val data = box.iv + box.doFinal("$address\n$pin\n$cookie".toByteArray())
        if (!prefs(context).edit().clear().putString(KEY, Base64.encodeToString(data, Base64.NO_WRAP)).commit()) throw IOException()
    }

    companion object {
        private const val KEY = "agent-link"
        private val requests = Mutex()
        fun prefs(context: Context) = context.getSharedPreferences(KEY, Context.MODE_PRIVATE)
        fun paired(context: Context) = prefs(context).contains(KEY)
        fun load(context: Context): AgentLink {
            val data = Base64.decode(prefs(context).getString(KEY, ""), Base64.NO_WRAP)
            val key = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }.getKey(KEY, null) as? SecretKey ?: throw IOException()
            val box = Cipher.getInstance("AES/GCM/NoPadding")
            box.init(Cipher.DECRYPT_MODE, key, GCMParameterSpec(128, data, 0, 12))
            val (address, pin, cookie) = String(box.doFinal(data, 12, data.size - 12)).split('\n')
            return AgentLink(address, pin, cookie)
        }
    }
}
