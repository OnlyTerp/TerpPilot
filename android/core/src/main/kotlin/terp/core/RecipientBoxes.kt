package terp.core

/** The boxes of a mail that say who gets it, and the people written into one of them. */
internal object RecipientBoxes {
    private const val MAIL = """[\p{L}\p{N}._%+-]+@[\p{L}\p{N}-]+(?:\.[\p{L}\p{N}-]+)+"""
    internal val mail = Regex(MAIL)

    // Short words, so only the whole name counts: "Account" and "Description" are other boxes.
    private val names = Regex("""(?:b?cc recipients|cci|cco|ccn|u?dw)\s*[:：]?""")

    /** Names for a copy that [Facts] does not find among its own. [label] comes from [Gate.plain]. */
    internal fun named(label: String) = names.matches(label.trim())

    // A comma also stands inside a name: "Lee, Sam <sam@example.com>". Behind an address it ends one person.
    private const val BETWEEN = ",;，；、،؛"
    private val ends = Regex("""(?:$MAIL|<[^<>]+>)\s*[$BETWEEN\n]""")

    /** Everybody in the [value] of one box, in the same order and each of them once. A filled box never comes back as nobody. */
    internal fun people(value: String): List<String> {
        val parts = mutableListOf<String>()
        var from = 0
        for (end in ends.findAll(value)) {
            val next = end.range.last + 1
            val part = value.substring(from, next)
            // An address in quotes is part of a name: "a@example.com, Tom" <tom@example.com>.
            if (part.count { it == '"' } % 2 != 0) continue
            parts += part
            from = next
        }
        parts += value.substring(from)
        return parts.map { part -> part.trim { it.isWhitespace() || it in BETWEEN } }.filter { it.isNotEmpty() }.distinct()
            .ifEmpty { listOf(value).filter { it.isNotBlank() } }
    }
}
