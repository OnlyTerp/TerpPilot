package terp.core

private val abbreviations = setOf(
    "mr", "mrs", "ms", "dr", "prof", "st", "ave", "rd", "blvd", "ln", "ct", "pl",
    "mt", "ft", "no", "vs", "e.g", "i.e", "a.m", "p.m", "u.s", "u.k", "etc"
)
private val longestAbbreviation = abbreviations.maxOf { it.length }

/** Speak a completed sentence only once the next non-space character arrives. Keep state across chunks. */
internal class SpokenAnswer {
    private val text = StringBuilder()
    private var start = 0
    private var ending = false
    private var gap = false

    fun add(chunk: String, say: (String) -> Unit) {
        for (c in chunk) {
            if (ending && c.isWhitespace()) {
                gap = true
            } else {
                if (gap) {
                    val part = text.substring(start).trim()
                    if (part.isNotEmpty()) say(part)
                    start = text.length
                    gap = false
                    ending = false
                }
                ending = when (c) {
                    '.' -> !afterAbbreviation()
                    '!', '?', '…' -> true
                    else -> ending && c in "\"”’)"
                }
            }
            text.append(c)
        }
    }

    private fun afterAbbreviation(): Boolean {
        var from = text.length
        while (from > start) {
            val c = text[from - 1]
            if (!c.isLetterOrDigit() && c != '_' && c != '.') break
            from--
            if (text.length - from > longestAbbreviation) return false
        }
        val token = text.substring(from)
        return token.singleOrNull()?.isUpperCase() == true || token.lowercase() in abbreviations
    }

    fun answer() = text.toString().trim()
    fun remaining() = text.substring(start).trim()
}
