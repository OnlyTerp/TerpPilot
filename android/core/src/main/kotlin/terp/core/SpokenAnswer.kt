package terp.core

/** Speak a completed sentence only once the next non-space character arrives. Keep state across chunks. */
internal class SpokenAnswer {
    private val space = Regex("""\s""")
    private val text = StringBuilder()
    private var start = 0
    private var ending = false
    private var gap = false

    fun add(chunk: String, say: (String) -> Unit) {
        for (c in chunk) {
            if (ending && (c in " \t\n\u000B\u000C\r" || c > '\u007f' && space.matches(c.toString()))) {
                gap = true
            } else {
                if (gap) {
                    val part = text.substring(start).trim()
                    if (part.isNotEmpty()) say(part)
                    start = text.length
                    gap = false
                    ending = false
                }
                ending = c in ".!?…" || ending && c in "\"”’)"
            }
            text.append(c)
        }
    }

    fun answer() = text.toString().trim()
    fun remaining() = text.substring(start).trim()
}
