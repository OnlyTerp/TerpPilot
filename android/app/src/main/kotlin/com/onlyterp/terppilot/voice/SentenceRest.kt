package com.onlyterp.terppilot.voice

import terp.core.Move
import terp.core.Reflexes

/** Words that no request ends with, from the lists of the Windows version. "Schalte es ein" and "più su" are whole. */
private val open = mapOf(
    "en" to "a an the to and or but because if my your our their with of for called named um uh",
    "de" to "der den dem eine einen einem einer zum zur im für und oder aber dass weil wenn mein meine namens äh ähm",
    "es" to "el la los las un una unos unas de del al en con para por y o que mi mis tu su pero porque llamado eh",
    "fr" to "le la les un une de du des au aux dans pour et ou que mon ma mes mais parce euh",
    "pt" to "o a os as um uma de do da dos das em no na com para pra por e ou que meu minha mas porque chamado",
    "it" to "il lo la i gli le un una di del della dei al alla nel nella con per da e o che mio mia ma chiamato ehm",
).mapValues { it.value.split(' ').toSet() }

private val begun = Regex("""(?:please )?(?:open|launch|search|search for|type|text|tell|message|remind me)|(?:.* )?(?:text|tell|message|remind) .+ that""")
private val question = Regex("""(?:what|who|where|which)\b.*""")

/** "Text Priya that", and then a pause for thought. */
internal fun unfinished(said: String, language: String): Boolean {
    val text = said.trim().lowercase()
    if (text.endsWith("…") || text.endsWith("..")) return true
    if (text.endsWith("?")) return false
    val words = text.trimEnd('.', ',', '!').split(' ')
    val primary = language.lowercase().substringBefore('-').substringBefore('_')
    if (primary == "en") {
        val plain = words.joinToString(" ")
        if (question.matches(plain)) return false
        if (begun.matches(plain)) return true
    }
    // One word is a command of its own, such as the Spanish “para”.
    return words.size > 1 && words.last() in open[primary].orEmpty()
}

/**
 * Listens again after half a request, up to twice, and joins the parts. Only for a [fresh] request: an answer to a question stays as it was said.
 * "Stop" counts by itself, whatever came before it.
 */
internal suspend fun whole(language: String, fresh: () -> Boolean, partial: (String) -> Unit,
                           listen: suspend (partial: (String) -> Unit, more: Boolean) -> String): String {
    var said = listen(partial, false)
    repeat(2) {
        if (!fresh() || !unfinished(said, language)) return said
        val before = said.trimEnd('.', '…', ' ')
        fun join(words: String) =
            if (Reflexes.read(words, null, emptyList()) == Move.Stop) words else "$before $words"
        val more = listen({ if (it.isNotBlank()) partial(join(it)) }, true)
        if (more.isBlank()) return said
        said = join(more)
    }
    return said
}
