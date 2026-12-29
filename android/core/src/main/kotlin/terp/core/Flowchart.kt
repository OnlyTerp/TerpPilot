package terp.core

/** Build a draft exclusively from spoken or typed steps. Existing notes never supply content or a destination. */
internal object Flowchart {
    private const val notes = "(?:samsung )?notes"
    private val command = Regex("""(?i)(?:(?:please|can you|could you|would you)[, ]+)*(?:(?:open|launch) $notes[, ]+(?:and )?(?:then )?)?(?:scribble(?: down)?|jot down|draw|sketch|make|create|write(?: down)?|draft) (?:me )?(?:a |the )?flow ?chart(?: (?:in|on) $notes)?(?:[ ,:]+(?:(?:of|for|with|showing) )?(.+?))?(?: (?:in|on) $notes)?[.!?]?""")
    private val noteHeading = Regex("""(?i)^note(?: (?:in|on) [^:]{1,60})?:""")
    private val correction = Regex("""(?i)^not (?:a |the )?flow ?chart\b[,.! ]*""")
    private val separator = Regex("""(?i)\s*(?:→|->|,\s*(?:(?:and )?then )?|\s+(?:and )?then\s+)\s*""")
    private val interrupt = Regex("""(?i)^(?:cancel|never mind|nevermind|stop listening|forget it|don['’]?t|no)(?:\b.*)?$""")
    private const val question = "What steps should the flowchart show? Say them in order, separated by “then”."

    fun draft(said: String, previous: String?): Outcome? {
        val words = said.flat
        if (words.length > 900 || words.isBlank()) return null
        val request = command.matchEntire(words)
        if (request != null && noteHeading.containsMatchIn(request.groupValues[1])) return null
        val reply = request == null && previous != null && previous.length <= 900 && command.matches(previous.flat)
        if (request == null && !reply) return null
        val text = request?.groupValues?.get(1) ?: words
        if (reply && correction.containsMatchIn(text))
            return if (correction.matches(text)) Outcome(Status.STOPPED, "", "") else null
        if (reply && interrupt.matches(text)) return Outcome(Status.STOPPED, "", "")
        val steps = separator.split(text).map { it.trim().trimEnd('.', '!', '?') }
        if (reply && steps.size == 1) return null
        if (steps.size !in 2..12 || steps.any { it.length !in 1..100 || it.none(Char::isLetterOrDigit) })
            return Outcome(Status.ASK, question)
        if (steps.any(::containsSecret)) return Outcome(Status.FAIL, "Leave private details out of the flowchart.", "", localOnly = true)
        val draft = steps.joinToString("\n  ↓\n") { "[ $it ]" }
        return Outcome(Status.ANSWER, draft, "Your flowchart draft is ready. You can copy it or open it in Samsung Notes.", flowchart = true)
    }
}
