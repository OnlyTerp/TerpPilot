package terp.core

/** Keep the user's words together, even when the fact contains "and" or "then". */
internal object MemoryRequests {
    private val fact = Regex("""(?i)^(?:please )?remember that (.+)$""")
    private val incomplete = Regex("""(?i)^(?:when I say\b.*|this|it|that|(?:to|as)(?: .*)?)$""")
    private val refusal = Regex("""(?i)\b(?:don['’]?t|do not|never|without|not to|must not|no)\b.*\b(?:sav(?:e|ing)|remember(?:ing)?|stor(?:e|ing)|keep(?:ing)?|record(?:ing)?|retain(?:ing)?|persist(?:ing)?)\b""")
    private val compound = Regex("""(?i)(?:\bthen |[,;] (?:and )?)(?:open|launch|play|set|call|send|text|delete|remind|start|turn|show|go|post|navigate)\b""")

    fun refuses(said: String) = fact.matches(said.flat) && refusal.containsMatchIn(said.flat)

    fun read(said: String): Step? {
        val text = said.flat.trimEnd('.', '!')
        if (text.length !in 1..2000 || text.last() in "?？؟") return null
        val note = fact.matchEntire(text)?.groupValues?.get(1)?.trim() ?: return null
        if (note.none { it.isLetterOrDigit() } || incomplete.matches(note) || compound.containsMatchIn(note) ||
            containsSecret(note) || refusal.containsMatchIn(note)) return null
        return Step("do" to "remember", "note" to note)
    }
}
