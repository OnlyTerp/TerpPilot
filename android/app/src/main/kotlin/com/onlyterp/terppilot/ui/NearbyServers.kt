package com.onlyterp.terppilot.ui

import android.net.nsd.NsdManager
import android.net.nsd.NsdServiceInfo
import android.os.Build
import android.os.Handler
import android.os.Looper
import androidx.compose.runtime.*
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource as words
import androidx.lifecycle.compose.LifecycleResumeEffect
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.*
import java.net.InetAddress
import terp.core.brains.AddressBrain

// Keep Android's simultaneous discovery registrations bounded, even on API 30.
internal val serviceGroups = listOf(
    listOf("_terppilot._tcp", "_ollama._tcp", "_lmstudio._tcp", "_openai._tcp", "_http._tcp", "_https._tcp"),
    listOf("_llamacpp._tcp", "_llama-cpp._tcp", "_llama-server._tcp", "_localai._tcp", "_vllm._tcp", "_lm-studio._tcp"),
    listOf("_llm._tcp", "_litellm._tcp", "_openwebui._tcp", "_koboldcpp._tcp", "_mlx._tcp", "_sglang._tcp")
)

private val knownModelService = Regex(
    """(?:^|[^a-z0-9])(?:ollama|lm[ ._-]?studio|open[ ._-]?ai|open[ ._-]?webui|llama[ ._-]?(?:cpp|server)|llamafile|localai|vllm|litellm|koboldcpp|mlx[ ._-]?lm|sglang|terppilot|text[ ._-]?generation[ ._-]?webui)(?:$|[^a-z0-9])""",
    RegexOption.IGNORE_CASE
)
private val apiPath = Regex("""(?:/[a-zA-Z0-9_-]{1,48}){0,5}/(?:v1|api)""")

/** Never take a host, credential or complete URL from an announcement. The choice stays a draft. */
internal fun suggestedServer(ip: InetAddress?, port: Int, type: String = "_terppilot._tcp",
    name: String = "", attributes: Map<String, String> = emptyMap()): String? {
    val service = type.lowercase().trimEnd('.')
    if (serviceGroups.none { service in it }) return null
    val txt = attributes.mapKeys { it.key.lowercase() }
    val generic = service == "_http._tcp" || service == "_https._tcp"
    val hints = listOfNotNull(name, txt["api"], txt["type"], txt["product"], txt["server"], txt["protocol"])
    if (listOfNotNull(txt["capability"], txt["capabilities"]).any { speechHints.containsMatchIn(it) } &&
        hints.none { knownModelService.containsMatchIn(it) && it != txt["api"] }) return null
    // Generic HTTP announcements need a model protocol, a chat capability or an explicit catalog path.
    val capabilities = listOfNotNull(txt["capability"], txt["capabilities"])
        .flatMap { it.lowercase().split(',', ' ') }
    val catalog = (txt["api_path"] ?: txt["path"])?.trimEnd('/')
    if (generic && hints.none { knownModelService.containsMatchIn(it) } &&
        capabilities.none { it in setOf("chat", "llm", "chat-completions") } &&
        (catalog == null || !catalog.endsWith("/models") || !apiPath.matches(catalog.removeSuffix("/models")))) return null
    val webUi = service == "_openwebui._tcp" || hints.any { it.contains("open webui", true) || it.contains("openwebui", true) }
    val explicit = (txt["api_path"] ?: txt["path"])?.trimEnd('/')?.removeSuffix("/models")
    val path = explicit?.takeIf { apiPath.matches(it) } ?: if (webUi) "/api" else "/v1"
    return localUrl(ip, port, service, txt, path)
}

private fun localUrl(ip: InetAddress?, port: Int, service: String, txt: Map<String, String>, path: String): String? {
    if (ip == null || port !in 1..65535) return null
    val bytes = ip.address
    if (bytes.size == 4 && !ip.isSiteLocalAddress || bytes.size == 16 && (bytes[0].toInt() and 0xfe) != 0xfc) return null
    val tls = service == "_https._tcp" || txt["scheme"].equals("https", true) ||
        txt["tls"]?.lowercase() in setOf("true", "1", "yes") || port == 443
    val scheme = if (tls) "https" else "http"
    val host = ip.hostAddress ?: return null
    val url = "$scheme://" + (if (bytes.size == 4) host else "[$host]") + ":$port$path"
    return url.takeIf { AddressBrain.wrong(it) == null }
}


// A discovery result is a suggestion. Only a deliberate choice fills the address field.
// Discovery itself never uploads a recording or contacts an advertised HTTP endpoint.
internal val speechGroups = listOf(
    listOf("_whisper._tcp", "_speaches._tcp", "_whisper-cpp._tcp", "_stt._tcp", "_http._tcp", "_https._tcp"),
    listOf("_whispercpp._tcp", "_asr._tcp", "_faster-whisper._tcp", "_openai._tcp", "_terppilot._tcp", "_transcription._tcp")
)
private val speechHints = Regex(
    """(?:^|[^a-z0-9])(?:whisper(?:cpp)?|speaches|parakeet|stt|asr|transcriptions?|speech[ ._-]?to[ ._-]?text)(?:$|[^a-z0-9])""",
    RegexOption.IGNORE_CASE
)
private val speechPath = Regex("""(?:/[a-zA-Z0-9_-]{1,48}){0,5}/(?:v1|api|audio/transcriptions|inference)""")
private val speechLabel = Regex("""[\p{L}\p{M}\p{N} _+().-]{1,48}""")

internal data class Advertised(val name: String, val url: String)

internal fun suggestedSpeech(ip: InetAddress?, port: Int, type: String,
    name: String, attributes: Map<String, String>): Advertised? {
    val service = type.lowercase().trimEnd('.')
    if (speechGroups.none { service in it }) return null
    val txt = attributes.mapKeys { it.key.lowercase() }
    val hints = listOfNotNull(name, txt["type"], txt["server"], txt["product"], txt["capability"],
        txt["capabilities"], txt["api"], txt["model"], txt["protocol"])
    val declared = (txt["api_path"] ?: txt["path"])?.trimEnd('/')?.takeIf { it.isNotEmpty() }
    if (declared != null && !speechPath.matches(declared)) return null
    val whisperCpp = service == "_whisper-cpp._tcp" || service == "_whispercpp._tcp"
    val dedicated = service in listOf("_whisper._tcp", "_speaches._tcp", "_stt._tcp", "_asr._tcp",
        "_faster-whisper._tcp", "_transcription._tcp") || whisperCpp
    if (!dedicated && declared?.endsWith("/audio/transcriptions") != true && hints.none { speechHints.containsMatchIn(it) }) return null
    if (txt["protocol"]?.lowercase() in setOf("wyoming", "grpc", "ws", "wss") || txt["capability"]?.lowercase() == "tts") return null
    val path = declared ?: if (whisperCpp) "/inference" else "/v1"
    val url = localUrl(ip, port, service, txt, path) ?: return null
    val label = name.trim().takeIf { speechLabel.matches(it) && !it.contains("..") }.orEmpty()
    return Advertised(label, url)
}

private val localPresets = listOf(
    "Ollama" to "11434/v1", "LM Studio" to "1234/v1", "llama.cpp · LocalAI" to "8080/v1",
    "vLLM · SGLang" to "8000/v1", "LiteLLM" to "4000/v1", "Jan" to "1337/v1",
    "KoboldCpp" to "5001/v1", "Open WebUI" to "3000/api", "text-generation-webui" to "5000/v1"
)

// A host typed without a port can use one of the common presets. No request until the user chooses.
private fun presetBase(raw: String): String? {
    val host = raw.trim().removePrefix("http://").removeSuffix("/")
    if (host.isEmpty() || host.any { it in "/@?#%" } || ':' in host && !host.startsWith('[')) return null
    val base = "http://$host"
    return base.takeIf { AddressBrain.wrong(base) == null && java.net.URI(base).port == -1 }
}

internal fun hostPresets(raw: String): List<Pair<String, String>> {
    val base = presetBase(raw) ?: return emptyList()
    return localPresets.map { (name, path) -> name to "$base:$path" }
}

internal fun speechPresets(raw: String): List<Pair<String, String>> {
    val base = presetBase(raw) ?: return emptyList()
    return listOf("Speaches" to "$base:8000/v1",
        "whisper.cpp" to "$base:8080/inference")
}

// API 30 through 33 support just one resolve at a time. Serialize callbacks on the main thread.
@Suppress("DEPRECATION")
internal class Nearby(
    private val nsd: NsdManager,
    private val speech: Boolean,
    private val show: (List<Advertised>) -> Unit
) {
    private val main = Handler(Looper.getMainLooper())
    private val listeners = mutableListOf<NsdManager.DiscoveryListener>()
    private val known = mutableMapOf<Pair<String, String>, NsdServiceInfo>()
    private val found = mutableMapOf<Pair<String, String>, List<Advertised>>()
    private val queue = ArrayDeque<Pair<Pair<String, String>, NsdServiceInfo>>()
    private var resolving = false
    private var stopped = false

    private fun publish() = show(found.values.flatten().distinctBy { it.url }.sortedBy { it.url }.take(16))

    private fun resolveNext() {
        if (stopped || resolving) return
        while (queue.isNotEmpty()) {
            val (key, info) = queue.removeFirst()
            if (known[key] !== info) continue
            resolving = true
            val callback = object : NsdManager.ResolveListener {
                override fun onResolveFailed(serviceInfo: NsdServiceInfo, errorCode: Int) = finish(null)
                override fun onServiceResolved(serviceInfo: NsdServiceInfo) = finish(serviceInfo)
                private fun finish(service: NsdServiceInfo?) {
                    main.post {
                        if (stopped) return@post
                        if (known[key] === info && service != null) {
                            val ips = if (Build.VERSION.SDK_INT >= 34) service.hostAddresses else listOfNotNull(service.host)
                            val txt = service.attributes.mapValues { it.value?.toString(Charsets.UTF_8).orEmpty() }
                            val urls = ips.mapNotNull { ip ->
                                if (speech) suggestedSpeech(ip, service.port, key.first, key.second, txt)
                                else suggestedServer(ip, service.port, key.first, key.second, txt)?.let {
                                    Advertised(key.second.takeIf { label -> speechLabel.matches(label) }.orEmpty(), it)
                                }
                            }
                            if (urls.isNotEmpty()) { found[key] = urls; publish() }
                        }
                        resolving = false
                        resolveNext()
                    }
                }
            }
            try { nsd.resolveService(info, callback); return }
            catch (_: RuntimeException) { resolving = false }
        }
    }

    private val batches = mutableListOf<Runnable>()

    fun start() {
        (if (speech) speechGroups else serviceGroups).forEachIndexed { index, types ->
            val batch = Runnable { if (!stopped) { stopListeners(); listen(types) } }
            batches.add(batch)
            main.postDelayed(batch, index * 4000L)
        }
    }

    private fun listen(types: List<String>) {
        for (type in types) {
            val listener = object : NsdManager.DiscoveryListener {
                override fun onServiceFound(info: NsdServiceInfo) {
                    main.post {
                        val key = type to info.serviceName
                        // A network full of HTTP devices must not crowd out dedicated speech services.
                        val generic = type == "_http._tcp" || type == "_https._tcp"
                        if (stopped || key in known || known.size >= 32 || queue.size >= 32 ||
                            generic && known.keys.count { it.first == type } >= 8) return@post
                        known[key] = info
                        queue.addLast(key to info)
                        resolveNext()
                    }
                }
                override fun onServiceLost(info: NsdServiceInfo) {
                    main.post {
                        if (stopped) return@post
                        val key = type to info.serviceName
                        known.remove(key)
                        if (found.remove(key) != null) publish()
                    }
                }
                override fun onDiscoveryStarted(serviceType: String) {}
                override fun onDiscoveryStopped(serviceType: String) {}
                override fun onStartDiscoveryFailed(serviceType: String, errorCode: Int) {}
                override fun onStopDiscoveryFailed(serviceType: String, errorCode: Int) {}
            }
            try {
                nsd.discoverServices(type, NsdManager.PROTOCOL_DNS_SD, listener)
                listeners.add(listener)
            } catch (_: RuntimeException) { /* Manual entry still works if local access is unavailable. */ }
        }
    }

    fun stop() {
        stopped = true
        for (batch in batches) main.removeCallbacks(batch)
        stopListeners()
    }

    private fun stopListeners() {
        for (listener in listeners) try { nsd.stopServiceDiscovery(listener) } catch (_: RuntimeException) {}
        listeners.clear()
    }
}

@Composable internal fun NearbySpeech(address: String, enabled: Boolean, fill: (String) -> Unit) {
    val context = LocalContext.current
    var addresses by remember { mutableStateOf(emptyList<Advertised>()) }
    var running by remember { mutableStateOf(true) }
    var retry by remember { mutableIntStateOf(0) }
    LifecycleResumeEffect(retry) {
        addresses = emptyList()
        running = true
        val scan = context.getSystemService(NsdManager::class.java)?.let { Nearby(it, true) { list -> addresses = list } }
        val main = Handler(Looper.getMainLooper())
        val end = Runnable { scan?.stop(); running = false }
        scan?.start()
        main.postDelayed(end, 12000L)
        onPauseOrDispose { main.removeCallbacks(end); scan?.stop() }
    }
    Group(words(S.nearby_speech))
    for (item in addresses) {
        val label = if (item.name.isEmpty()) item.url else item.name + "\n" + item.url
        Press(label, Kind.PLAIN, enabled = enabled) { fill(item.url) }
    }
    if (running) Body(words(S.nearby_looking))
    else {
        if (addresses.isEmpty()) Body(words(S.nearby_none))
        Press(words(S.brain_again), Kind.PLAIN, enabled = enabled) { retry++ }
    }
    for ((name, url) in speechPresets(address)) Press(name + " · " + url.substringAfterLast(':').substringBefore('/'),
        Kind.PLAIN, enabled = enabled) { fill(url) }
}
