package terp.core.brains

import java.net.URI
import java.net.URISyntaxException

/** The key name is a label. The phone still keeps keys by full address, including the path. */
enum class AddressProvider(val title: String, val address: String, val keyName: String) {
    OPENAI("OpenAI", "https://api.openai.com/v1", "OPENAI_API_KEY"),
    OPENROUTER("OpenRouter", "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    GOOGLE("Google Gemini", "https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY");

    companion object {
        fun at(address: String): AddressProvider? {
            val base = try { URI(address.trim()) } catch (_: URISyntaxException) { return null }
            if (!base.scheme.equals("https", true) || base.rawQuery != null || base.rawFragment != null ||
                base.rawUserInfo != null || base.port !in listOf(-1, 443) || base.rawAuthority?.endsWith(':') != false) return null
            return entries.firstOrNull {
                val preset = URI(it.address)
                preset.host.equals(base.host, true) && preset.rawPath == base.rawPath.trimEnd('/')
            }
        }
    }
}
