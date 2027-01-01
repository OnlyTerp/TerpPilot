package terp.core.brains

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import terp.core.Brain
import terp.core.Down
import terp.core.Line
import java.net.HttpURLConnection

/** A model behind an address that speaks like OpenAI's: a PC in the user's own network, or a service with a key. */
class AddressBrain(
    /** "http://192.168.1.20:8080/v1". Without encryption only inside the user's own network. */
    val address: String,
    val model: String,
    private val rules: String,
    private val key: () -> String? = { null },
    override val sees: Boolean = false,
    override val room: Int = 24_000,
) : Brain {
    private val talk = Conversation(address, model, rules, key, anthropic = false)
    override val name: String get() = model
    override val near: Boolean get() = runCatching { checked(address).local && key().isNullOrBlank() }.getOrDefault(false)
    override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String =
        talk.ask(text, picture.takeIf { sees }, onText)
    override fun fresh() = talk.fresh()
    override fun close() = talk.close()

    companion object {
        /** The models a server has. Throws [Down] with what to do about it. */
        suspend fun models(address: String, key: String? = null): List<String> =
            call(address, "/models", key) { input, _ ->
                val text = input.readText()
                if (text.trimStart().startsWith('<')) throw Down(webPage)
                val reply = Json.parseToJsonElement(text)
                val response = reply as? JsonObject
                if (response?.get("error").let { it != null && it !is JsonNull }) throw problem(0, text, models = true)
                // Some services send the list by itself, without "data" around it.
                val data = reply as? JsonArray ?: response?.get("data") as? JsonArray
                    ?: throw Down(Line(Line.Key.BRAIN_CHECK_MODEL_ADDRESS))
                val names = data.mapNotNull { (it as? JsonObject)?.let(::chatId) }
                if (names.isEmpty()) throw Down(Line(Line.Key.BRAIN_LOAD_MODEL))
                names.distinct()
            }

        // Most compatible servers publish only an id. Keep unfamiliar models available.
        private val nonChat = setOf("embed", "embedding", "embeddings", "rerank", "reranker",
            "image", "image-generation", "image-generations", "video", "audio", "speech",
            "tts", "text-to-speech", "transcription", "speech-to-text", "moderation")
        private val serviceId = Regex("""(?:text-embedding-.+|nomic-embed-text|bge-m3|all-minilm|bge-reranker-.+|whisper-1|tts-1(?:-hd)?|dall-e-[23]|gpt-image-1|gpt-4o(?:-mini)?-(?:transcribe|tts)|omni-moderation-latest)""")

        private val hidden = Regex("""[\p{Cf}\p{Cc}\p{Zl}\p{Zp}]""")
        private fun label(text: String) = text.trim().lowercase().replace('_', '-')

        private fun chatId(item: JsonObject): String? {
            val raw = (item["id"] as? JsonPrimitive)?.takeIf { it.isString }?.content ?: return null
            val id = raw.trim()
            if (id.isEmpty() || hidden.containsMatchIn(raw) || id.equals("koboldcpp/inactive", true)) return null
            val type = (item["type"] as? JsonPrimitive)?.takeIf { it.isString }?.content?.substringAfterLast('/')
            if (!type.isNullOrBlank() && label(type) in nonChat) return null

            // A service can produce text without supporting chat. Otherwise prefer declared outputs to a name guess.
            val architecture = item["architecture"] as? JsonObject
            val outputs = architecture?.get("output_modalities") as? JsonArray ?: item["output_modalities"] as? JsonArray
            if (!outputs.isNullOrEmpty()) {
                return if (outputs.all { it is JsonPrimitive && label(it.content) in nonChat }) null else id
            }
            val modality = (architecture?.get("modality") as? JsonPrimitive)?.content?.substringAfter("->", "")
            if (!modality.isNullOrBlank()) {
                return if (modality.splitToSequence('+').all { label(it) in nonChat }) null else id
            }
            if (type.isNullOrBlank() && serviceId.matches(id.substringAfterLast('/').substringBefore(':').lowercase())) return null
            return id
        }

        /** Why this address cannot be used, as a translatable [Line], or nothing. Does not look up names. */
        fun wrongLine(address: String): Line? = try {
            checked(address)
            null
        } catch (why: Down) {
            why.line
        }

        /** Why this address cannot be used, or nothing. Does not look up names. */
        fun wrong(address: String): String? = wrongLine(address)?.toString()

        /** Open on an IO thread. Plain HTTP stays local. Refuse redirects in the caller. */
        fun connection(address: String): HttpURLConnection = checked(address).open(hasKey = false)
    }
}
