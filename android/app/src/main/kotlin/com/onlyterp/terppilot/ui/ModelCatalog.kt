package com.onlyterp.terppilot.ui

import java.net.URI
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.withTimeoutOrNull
import terp.core.Settings
import terp.core.Store
import terp.core.brains.AddressBrain

internal const val catalogFile = "model-servers"
internal const val maxSavedServers = 12

internal enum class Source { LOOPBACK, LAN, TAILSCALE }

internal fun modelSource(url: String): Source {
    val host = hostOf(url).lowercase().removeSurrounding("[", "]")
    return when {
        host == "localhost" || host.matches(Regex("""127(?:\.\d{1,3}){3}""")) ||
            // Only parse a numeric IPv6 literal here, never resolve a host name to label a row.
            ':' in host && host.all { it in "0123456789abcdef:." } &&
                runCatching { java.net.InetAddress.getByName(host).isLoopbackAddress }.getOrDefault(false) -> Source.LOOPBACK
        host.endsWith(".ts.net") || host.startsWith("fd7a:115c:a1e0:") ||
            host.startsWith("100.") && host.split('.').getOrNull(1)?.toIntOrNull() in 64..127 -> Source.TAILSCALE
        else -> Source.LAN
    }
}

// Store only a URL deliberately saved by the user. No arbitrary links, secrets or model replies.
internal fun catalogAddress(raw: String): String? {
    val url = raw.trim().trimEnd('/')
    if (url.isEmpty() || url.length > 480 || AddressBrain.wrong(url) != null || !localAddress(url)) return null
    val uri = URI(url)
    if (!uri.rawPath.matches(Regex("""(?:/[A-Za-z0-9_-]{1,64}){0,6}"""))) return null
    if (hostOf(url).startsWith("169.254.")) return null
    return if (uri.rawPath.isEmpty()) "$url/v1" else url
}

internal fun savedServers(store: Store): List<String> = store.read(catalogFile).orEmpty().lineSequence()
    .mapNotNull(::catalogAddress).distinct().take(maxSavedServers).toList()

// A fresh install has no assumed servers. Discovery supplies the other candidates.
internal fun catalogAddresses(settings: Settings.All, saved: List<String>): List<String> {
    val primary = settings.address.takeIf { settings.brain == Settings.BrainKind.ADDRESS }
    val secondary = settings.paired()?.address
    return (listOfNotNull(primary, secondary) + saved).mapNotNull(::catalogAddress).distinct()
}

internal fun pinServer(store: Store, url: String, pin: Boolean) = synchronized(store) {
    val valid = catalogAddress(url) ?: return@synchronized
    val saved = savedServers(store)
    val next = if (!pin) saved - valid else (saved + valid).distinct().take(maxSavedServers)
    if (next.isEmpty()) store.delete(catalogFile) else store.write(catalogFile, next.joinToString("\n"))
}

internal data class ModelPick(val url: String, val id: String) {
    fun selected(settings: Settings.All) = settings.brain == Settings.BrainKind.ADDRESS &&
        settings.model == id && catalogAddress(settings.address) == url
    fun isSecond(settings: Settings.All): Boolean {
        val second = settings.paired() ?: return false
        return !second.chatGpt && second.model == id &&
            catalogAddress(second.address.ifEmpty { settings.address }) == url
    }

    fun asSecond(before: Settings.All, models: List<String>): Settings.All? {
        if (verified(before, models) == null || selected(before) || !before.canPair()) return null
        return before.copy(second = Settings.Second(id, false, url)).takeIf { it.paired() != null }
    }

    fun verified(before: Settings.All, models: List<String>): Settings.All? =
        if (catalogAddress(url) != url || id !in models || id.isBlank()) null
        else if (selected(before)) before else before.candidate(false, url, id, false)
}

internal suspend fun catalogModels(raw: String,
    load: suspend (String) -> List<String> = { AddressBrain.discover(it) }
): List<String> {
    val url = catalogAddress(raw) ?: return emptyList()
    return try {
        // ADB can queue a live connection behind refused desktop forwards on Windows.
        withTimeoutOrNull(if (modelSource(url) == Source.LOOPBACK) 9_000L else 3_200L) {
            load(url).asSequence().filter { id ->
                id.isNotBlank() && id == id.trim() && id.length <= 200 &&
                    id.none { it.isISOControl() || it.category == CharCategory.FORMAT ||
                        it.category == CharCategory.LINE_SEPARATOR || it.category == CharCategory.PARAGRAPH_SEPARATOR }
            }.distinct().take(512).toList()
        }.orEmpty()
    } catch (e: CancellationException) { throw e }
    catch (_: Exception) { emptyList() }
}
