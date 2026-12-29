package terp.core

import java.util.zip.CRC32
import kotlinx.serialization.json.*
import terp.core.brains.AddressBrain

/** What the user chose. A key is never in here: only [Keys] has it. */
class Settings(private val store: Store) {
    enum class BrainKind { NONE, ADDRESS, ANTHROPIC, CHATGPT }
    /** One optional, answer-only model. A change to the primary removes this pairing. */
    data class Second(
        val model: String, val chatGpt: Boolean, val address: String = "",
        val planEffort: String = "", val planFast: Boolean = false, val planLevels: Set<String>? = null,
    )
    companion object {
        val planEfforts = listOf("none", "minimal", "low", "medium", "high", "xhigh")
    }
    data class All(
        val brain: BrainKind = BrainKind.NONE,
        /** Of a server that speaks like OpenAI's: "http://192.168.1.20:8080/v1". */
        val address: String = "",
        val model: String = "",
        val sees: Boolean = false,
        /** A picture of the screen may go to the brain. */
        val pictures: Boolean = false,
        /** Hearing only on this phone, never through the internet. */
        val nearEars: Boolean = true,
        /** Own servers for hearing and speaking, if there are any. */
        val earsAddress: String = "",
        val voiceAddress: String = "",
        val speaks: Boolean = true,
        /** A language tag, or "" for the phone's own. */
        val language: String = "",
        val historyDays: Int = 30,
        val welcomed: Boolean = false,
        val planEffort: String = "",
        val planFast: Boolean = false,
        val planLevels: Set<String>? = null,
        val second: Second? = null,
        val handsFree: Boolean = false,
        val earsModel: String = "whisper-1",
        // A copy of the quiet defaults must not replace the real settings when the file becomes readable again.
        internal val readFailed: Boolean = false,
    )
    class Unavailable : Trouble("That could not be saved.")

    var all: All
        // Unreadable: nothing is switched on, not the voice either.
        get() = synchronized(store) {
            val saved = try { read() } catch (_: Unavailable) { return All(speaks = false, historyDays = History(store).reach(), readFailed = true) }
            saved ?: All(speaks = false, historyDays = History(store).reach())
        }
        // A page that saves these again must neither throw away the history that is still there nor keep it longer. Only a limit that somebody chose does that: see History.days.
        set(value) = save(value, History(store), keepLimit = true)
    val damaged: Boolean get() = kept() == null

    /** Nothing if they cannot be read. A setting that a newer version adds is not in the file yet: it has its usual value. */
    internal fun kept(): All? = synchronized(store) { try { read() } catch (_: Unavailable) { null } }

    private fun read(): All? {
        val text = try { store.read("settings") } catch (_: Exception) { throw Unavailable() }
        return decodeSaved(text, All(), null, checked = true) { saved ->
            val row = saved.jsonObject
            val usual = All()
            fun text(name: String, other: String) = row[name]?.keptText() ?: other
            fun flag(name: String, other: Boolean) = row[name]?.let { it.jsonPrimitive.also { value -> require(!value.isString) }.boolean } ?: other
            // Missing capability data means an older choice or a model with no published levels.
            fun levels(name: String) = row[name]?.keptText()?.split(' ')?.filter { it in planEfforts }?.toSet()
            fun effort(name: String, supported: Set<String>?) =
                text(name, "").takeIf { it in planEfforts && (supported == null || it in supported) }.orEmpty()
            val primaryLevels = levels("planLevels")
            All(
                brain = BrainKind.valueOf(text("brain", usual.brain.name)), address = text("address", usual.address),
                model = text("model", usual.model), sees = flag("sees", usual.sees), pictures = flag("pictures", usual.pictures),
                nearEars = flag("nearEars", usual.nearEars), earsAddress = text("earsAddress", usual.earsAddress),
                voiceAddress = text("voiceAddress", usual.voiceAddress), speaks = flag("speaks", usual.speaks),
                language = text("language", usual.language),
                historyDays = row["historyDays"]?.jsonPrimitive?.int?.coerceAtLeast(0) ?: usual.historyDays,
                welcomed = flag("welcomed", usual.welcomed),
                planLevels = primaryLevels,
                planEffort = effort("planEffort", primaryLevels),
                planFast = flag("planFast", false),
                handsFree = flag("handsFree", false),
                earsModel = text("earsModel", usual.earsModel),
                second = text("secondModel", "").takeIf { it.isNotBlank() }?.let { id ->
                    val address = text("secondAddress", "")
                    if (!flag("secondChatGpt", false)) Second(id, false, address)
                    else {
                        val supported = levels("secondLevels")
                        Second(id, true, address, effort("secondEffort", supported), flag("secondFast", false), supported)
                    }
                },
            ).also(::validate)
        }
    }

    private fun validate(value: All) {
        if (!validSpeechModel(value.earsModel)) throw Trouble(Line(Line.Key.BRAIN_CHECK_MODEL_ADDRESS))
        for (address in listOf(value.address, value.earsAddress, value.voiceAddress)) {
            if (address.isNotBlank()) AddressBrain.wrongLine(address)?.let { throw Trouble(it) }
        }
    }

    internal fun save(value: All, history: History, keepLimit: Boolean = false) = synchronized(store) {
        val before = read()
        if (value.readFailed) throw Unavailable()
        validate(value)
        val days = if (before == null && keepLimit) history.reach() else value.historyDays.coerceAtLeast(0)
        // After unreadable settings nobody knows the old limit. What is there then follows the new one, but not while the phone can't even read it: this throws.
        if (before == null) store.read("history")
        val old = before?.historyDays ?: days
        // Prune before increasing the limit as well. Old entries must not reappear.
        if (days != old || days == 0 || before == null) {
            // A failed read cannot establish that all entries past the old limit have gone.
            history.prune(minOf(days, old), strict = days > old)
        }
        val saved = with(value) {
            buildJsonObject {
                put("brain", brain.name)
                put("address", address)
                put("model", model)
                put("sees", sees)
                put("pictures", pictures)
                put("nearEars", nearEars)
                put("earsAddress", earsAddress)
                if (earsModel != "whisper-1") put("earsModel", earsModel)
                put("voiceAddress", voiceAddress)
                put("speaks", speaks)
                put("language", language)
                put("historyDays", days)
                put("welcomed", welcomed)
                if (planEffort.isNotEmpty()) put("planEffort", planEffort)
                if (planFast) put("planFast", true)
                planLevels?.let { put("planLevels", planEfforts.filter(it::contains).joinToString(" ")) }
                // A new microphone destination always requires a new opt-in.
                if (handsFree && (before == null || before.nearEars == nearEars && before.earsAddress == earsAddress && before.earsModel == earsModel))
                    put("handsFree", true)
                // Consent does not transfer to a different primary model or server.
                if (second != null && brain != BrainKind.NONE && before?.brain == brain &&
                    before.address == address && before.model == model && model.isNotBlank()) {
                    put("secondModel", second.model)
                    put("secondChatGpt", second.chatGpt)
                    if (second.chatGpt) {
                        if (second.planFast) put("secondFast", true)
                        if (second.planEffort in planEfforts) put("secondEffort", second.planEffort)
                        second.planLevels?.let { put("secondLevels", planEfforts.filter(it::contains).joinToString(" ")) }
                    } else if (second.address.isNotEmpty()) put("secondAddress", second.address)
                }
            }
        }
        store.writeChecked("settings", saved.toString())
    }
}

/** A different server must never inherit the previous server's key. */
fun Settings.All.addressKey(): String = "address:" + address.trim().trimEnd('/')

// Catch damage that still parses as JSON, such as a change to an app name or server.
private fun checksum(text: String) = CRC32().apply { update(text.toByteArray()) }.value

internal fun Store.writeChecked(name: String, text: String) = write(name, checksum(text).toString() + "\n" + text)

internal fun JsonElement.keptText() = jsonPrimitive.also { require(it.isString) }.content

internal fun <T> Store.load(name: String, missing: T, damaged: T, checked: Boolean = false, decode: (JsonElement) -> T): T {
    val saved = try { read(name) } catch (_: Exception) { return damaged }
    return decodeSaved(saved, missing, damaged, checked, decode)
}

private fun <T> decodeSaved(saved: String?, missing: T, damaged: T, checked: Boolean, decode: (JsonElement) -> T): T = try {
    if (saved == null) missing else {
        val body = if (checked) saved.substringAfter('\n') else saved
        if (checked) require(saved.substringBefore('\n').toLong() == checksum(body))
        decode(Json.parseToJsonElement(body))
    }
} catch (_: Exception) { damaged } catch (_: StackOverflowError) { damaged }

/** Where a key is kept. The app encrypts it with a key that never leaves the phone's own key store. */
interface Keys {
    fun get(name: String): String?
    fun set(name: String, key: String?)
}

/** One model ID, never a URL or another multipart field. */
private val speechModel = Regex("[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,127}")
fun validSpeechModel(id: String) = speechModel.matches(id) && "//" !in id && ".." !in id &&
    !id.startsWith("sk-", ignoreCase = true)
