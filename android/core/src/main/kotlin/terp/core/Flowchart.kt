package terp.core

/** A copyable text draft. Labels are data, even when they sound like phone commands. */
internal object Flowchart {
    private val command = Regex(
        """(?i)(?:draw|sketch|make|create|draft|scribble(?: down)?) (?:me )?(?:a |the )?flow ?chart(?: (?:of|for|showing|with) |: ?)(.+)"""
    )
    // Only arrows explicitly delimit labels. Prose can describe a topic or a separate instruction.
    private val separator = Regex(""" *(?:→|->) *""")
    private val clause = Regex("""(?i)\b(?:then|and|also|but|with)\b|[,.;](?!\d)|[?!]""")
    private val notes = Regex("""(?i)\b(?:in|on|using|into|to) (?:my |the )?(?:(?:samsung |google |apple )?notes|(?:google )?keep|onenote|notion|evernote)\b""")
    private val editorDestination = Regex(
        """(?i) (?:in|on|using|into|to) (?:my |the |an? )?(?:google (?:docs|slides)|microsoft word)(?: app)?$"""
    )

    private val quoted = Regex("""(?:^|\s)['‘]|['’](?:$|\s)""")

    fun draft(text: String): Move.Tell? {
        val labels = command.matchEntire(text)?.groupValues?.get(1) ?: return null
        if (clause.containsMatchIn(labels) || containsSecret(labels) || notes.containsMatchIn(labels) ||
            editorDestination.containsMatchIn(labels) || quoted.containsMatchIn(labels) || '"' in labels || '“' in labels) return null
        val steps = separator.split(labels)
        if (steps.size !in 2..12 || steps.any { it.length !in 1..100 || it.none(Char::isLetterOrDigit) }) return null
        return Move.Tell(steps.joinToString("\n  ↓\n") { "[ $it ]" })
    }
}
