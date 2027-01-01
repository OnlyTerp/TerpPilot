package terp.core

import java.text.Normalizer

/** What the user answers when something waits for a yes. Decided by code. */
object Trust {
    // Whole replies only. Without the question we cannot tell if "send it" fits.
    // "tak" can also mean no in Indonesian. Korean "네" can mean "I'm listening".
    // A Spanish "ya" or "fallo" can mean enough or error. Neither can approve.
    private val replies = mapOf(
        "en" to setOf(
            "yes", "yeah", "yep", "yup", "sure", "absolutely", "definitely", "of course", "affirmative",
            "confirm", "confirmed", "approved", "do it", "go ahead", "go for it", "yes do it", "yes go ahead",
            "yes please", "yes i confirm", "yes i'm sure", "ok yes", "okay yes", "ok do it", "okay do it",
            "please do it", "please go ahead", "go ahead please", "yes terp", "yes thank you"
        ),
        "es" to setOf(
            "sí", "sí claro", "claro que sí", "por supuesto", "hazlo", "adelante", "confirmo", "confirmado"
        ),
        "de" to setOf(
            "ja", "ja klar", "jawohl", "mach das", "mach es", "ich bestätige", "auf jeden fall"
        ),
        "fr" to setOf(
            "oui", "oui bien sûr", "ouais", "vas-y", "fais-le", "confirmé", "je confirme", "absolument"
        ),
        "pt" to setOf(
            "sim", "sim claro", "claro que sim", "com certeza", "pode fazer", "faça isso", "vai em frente"
        ),
        "it" to setOf(
            "sì", "sì certo", "certo che sì", "procedi", "confermo", "confermato"
        ),
        "nl" to setOf("ja hoor", "doe maar", "doe het", "ga je gang"),
        "pl" to setOf("tak zrób to", "potwierdzam", "zrób to"),
        "sv" to setOf("japp", "ja visst", "ja absolut"),
        "da" to setOf("ja tak", "ja gerne"),
        "no" to setOf("ja takk", "gjør det"),
        "tr" to setOf("evet", "evet yap", "onaylıyorum"),
        "ru" to setOf("да", "да конечно", "подтверждаю"),
        "uk" to setOf("так", "так звісно", "підтверджую"),
        "ja" to setOf("はい", "はいお願いします", "はいそうしてください"),
        "ko" to setOf("해 줘", "해줘", "해 주세요", "해주세요", "진행해", "승인합니다"),
        "zh" to setOf("是的", "确认", "確認", "我确认", "我確認", "确定", "確定", "执行", "執行", "就这么做", "就這麼做"),
        "ar" to setOf("نعم", "نعم بالتأكيد", "أؤكد"),
        "hi" to setOf("हाँ", "हां", "जी हाँ", "जी हां", "कर दो"),
        "id" to setOf("iya", "ya tentu", "iya tentu"),
        "vi" to setOf("có", "đồng ý", "xác nhận"),
    )
    private val yes = replies.values.flatten().toSet() + setOf(
        "fes-ho", "kyllä", "kyllä vain", "tee se", "vahvistan", "ano", "áno", "udělej to", "potvrzuji",
        "da", "da sigur", "da može", "igen", "ναι", "да разбира се", "כן", "כן בהחלט", "ใช่", "ใช่แล้ว", "ทำเลย"
    )
    private val no = setOf(
        "no", "nope", "nah", "don't", "dont", "never", "stop", "cancel", "abort", "wait", "hold on",
        "never mind", "nevermind", "not now", "forget it", "don't do it", "do not do it", "no thanks",
        "no thank you", "please stop", "please cancel", "cancel it", "stop it", "leave it", "undo",
        "nein", "nö", "non", "não", "nao", "nee", "nej", "nei", "ei", "nie", "ne", "nem", "nu",
        "niemals", "warte", "noch nicht", "abbrechen", "stopp", "hör auf", "auf keinen fall",
        "nunca", "jamás", "espera", "cancela", "cancelar", "detente", "todavía no", "ni hablar",
        "jamais", "attends", "attendez", "annule", "arrête", "pas encore", "hors de question",
        "espere", "cancele", "pare", "ainda não", "nem pensar", "de jeito nenhum",
        "mai", "aspetta", "annulla", "fermati", "basta", "non ancora", "niente da fare",
        "όχι", "οχι", "hayır", "нет", "ні", "не", "לא", "لا", "نہیں", "नहीं", "नही", "ना",
        "tidak", "nggak", "ไม่", "không", "不", "不要", "取消", "否", "いいえ", "いや", "아니", "아니요"
    )
    private val refusals = setOf("no", "don't", "cancel", "nein", "non", "não", "nao")
    private val punctuation = Regex("""[.!。！।]+$""")
    private val spaces = Regex("""[\s,，、]+""")

    /** Recognize replies even on the wrong card so they cannot become follow-on commands. */
    internal fun reviewAction(said: String): Event.Hold.Action? {
        if (said.length > 64 || ".." in said) return null
        val words = said.trim().lowercase().replace(punctuation, "").replace(spaces, " ")
        return when (words.removePrefix("yes ")) {
            "send it" -> Event.Hold.Action.SEND
            "draft it" -> Event.Hold.Action.DRAFT
            "open it" -> Event.Hold.Action.OPEN
            else -> null
        }
    }

    private fun languageGroup(language: String) = when (val tag = language.trim().lowercase().substringBefore('-').substringBefore('_')) {
        "nb", "nn" -> "no"
        "in" -> "id"
        else -> tag
    }

    internal fun confirmation(said: String, language: String, hold: Event.Hold): Boolean? {
        answer(said, language)?.let { return it }
        if (said.length > 64 || ".." in said || hold.asked?.yes == false) return null
        val primary = languageGroup(language)
        if (primary.isNotEmpty() && primary != "en") return null
        val words = said.trim().lowercase().replace(punctuation, "").replace(spaces, " ")
        val reply = words.removePrefix("yes ")
        if (hold.action == Event.Hold.Action.OPEN && hold.asked?.shareSheet == true &&
            reply in setOf("press it", "tap it", "open share")) return true
        if (reviewAction(said) != hold.action) return null
        if (hold.action == Event.Hold.Action.SEND && hold.asked?.deed != Asked.Deed.SEND) return null
        return true
    }

    /** true: a clear yes. false: a clear no. null: neither, so nothing happens and it goes on waiting. */
    fun answer(said: String, language: String = ""): Boolean? {
        if (said.length > 64) return null
        val reply = Normalizer.normalize(said.trim().lowercase(), Normalizer.Form.NFC).replace('’', '\'')
        val words = reply.replace(punctuation, "").replace(spaces, " ")
        val affirmative = replies[languageGroup(language)] ?: yes
        return when {
            words in no || words.substringBefore(' ') in refusals -> false
            words in affirmative && ".." !in reply -> true
            else -> null
        }
    }

}
