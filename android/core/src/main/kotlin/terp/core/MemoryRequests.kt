package terp.core

/** Only requests to keep the user's own words. Never turn screen or model text into a saved instruction. */
internal object MemoryRequests {
    data class Save(val step: Step, val reply: Boolean = false)

    private val fact = Regex("""(?i)^(?:please )?(?:remember (?:that |this[: ,]+)|keep in mind (?:that )?|make a note that )(.+)$""")
    private val makeNote = Regex("""(?i)^(?:please )?make a note that """)
    private val intoNotes = Regex("""(?i)\b(?:in|into|using|on|to) (?:[\p{L}\p{N}'’-]+ ){0,4}notes(?: app)?\b""")
    private val refuseSave = Regex("""(?i)\b(?:don['’]?t|do not|never|without) (?:save|saving|remember|remembering|store|storing)\b""")

    fun makingNote(said: String) = said.contains("note", true) && makeNote.containsMatchIn(said.flat)
    fun noSave(said: String) = makingNote(said) && refuseSave.containsMatchIn(said.flat)

    private val trigger = Regex("""(?i)^(?:please )?remember (?:that )?when I say [“"]?(.{1,80}?)[”"]?(?:[,;:] | (?:then |do )?(?=open |launch |turn |set |start |press |play |show |go |tell |read |check |what ))(.+)$""")
    private val named = Regex("""(?i)^(?:please )?(?:remember|save|create) (?:a )?routine (?:called |named )?(.{1,80}?)[:;,] (.+)$""")
    private val reuse = Regex("""(?i)^(?:please )?(?:remember (?:this|that|it) as (?:a routine called |a routine named )?|save (?:this|that|it) as a routine (?:called |named ))(.{1,80})$""")
    private val empty = Regex("""(?i)^(?:please )?(?:remember (?:this|that|it)|keep in mind that)$""")
    private val incomplete = Regex("""(?i)^(?:when I say\b.*|this|it|that|to .+)$""")
    private val speaker = Regex("""(?i)\b(?:on|over|to|through|using) (?:the |my )?([\p{L}\p{N}'’-]+(?: [\p{L}\p{N}'’-]+){0,3}) speakers?[.?!]*$""")
    private val correction = Regex("""(?i)^(?:go back[, .]+)?(?:it['’]?s|it is|that['’]?s|that is|I mean) (?:actually )?(?:called |named )?(?:the )?([\p{L}\p{N}+'’-]+(?: [\p{L}\p{N}+'’-]+){0,3}?)(?: speakers?)?[, .]+(?:please )?remember (?:this|that|it)$""")

    fun read(said: String, replyTo: String?, completed: String? = null, apps: () -> List<AppInfo>): Save? {
        val text = said.flat.trimEnd('.', '!')
        if (text.length !in 1..2000 || text.last() in "?？؟" || containsSecret(text)) return null
        reuse.matchEntire(text)?.let { match ->
            if (completed == null || containsSecret(completed) || completed.length > 400 ||
                fact.matches(completed) || reuse.matches(completed) || trigger.matches(completed) || named.matches(completed))
                throw Trouble(Line(Line.Key.ROUTINE_NEEDS_BOTH))
            return Save(Step("do" to "routine", "name" to match.groupValues[1], "goals" to Reflexes.split(completed, apps())))
        }
        if (empty.matches(text)) throw Trouble(Line(Line.Key.NOTHING_TO_REMEMBER))
        if (replyTo != null && !containsSecret(replyTo)) {
            val alias = speaker.find(replyTo.flat)?.groupValues?.get(1)
            val name = correction.matchEntire(text)?.groupValues?.get(1)
            if (alias != null && name != null && alias.lowercase() !in setOf("my", "the", "a", "this", "that") &&
                !Regex("""(?i)\b(?:no|not|or|never|don['’]?t|cancel|instead)\b""").containsMatchIn(name)) {
                return Save(Step("do" to "remember", "note" to "My $alias speaker is called $name"), reply = true)
            }
        }
        val sequence = trigger.matchEntire(text) ?: named.matchEntire(text)
        if (sequence != null) {
            val (name, instructions) = sequence.destructured
            if (name.isBlank() || instructions.isBlank()) return null
            return Save(Step("do" to "routine", "name" to name, "goals" to Reflexes.split(instructions, apps())))
        }
        if (makingNote(text) && (intoNotes.containsMatchIn(text) || refuseSave.containsMatchIn(text))) return null
        val note = fact.matchEntire(text)?.groupValues?.get(1)?.trim() ?: return null
        if (note.none { it.isLetterOrDigit() } || incomplete.matches(note)) return null
        return Save(Step("do" to "remember", "note" to note))
    }
}
