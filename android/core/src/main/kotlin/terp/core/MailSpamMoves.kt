package terp.core

/**
 * Moving a mail into or out of spam, and ignoring a conversation, in mail apps only.
 * The name of the button alone makes [Gate] ask. A yes also needs to know which mail it is about.
 */
internal object MailSpamMoves {
    private const val NONE = """[^\p{L}\p{N}]*"""
    private val apps = Regex("""(?:^|\.)gm(?:\.lite)?$|(?<!voice)mail|outlook|\.fsck\.k9|thunderbird|readdle\.spark|tutanota|basecamp\.hey""")
    // Whole names. "Spam" and "Junk" open a folder, "Ignore" declines, and "Move to inbox" stays as free as it was.
    private val moves = Regex("""$NONE(?:move to (?:spam|junk)|(?:mark as )?not (?:spam|junk)|ignore conversation)$NONE""")
    private val own = Regex("""\b(?:spam|junk|ignore)\b""")

    /** What can be selected beside a mail and is none: the folder that is open, and the marks on a mail. */
    private val folders = Regex("""$NONE(?:(?:all )?inbox(?:es)?|primary|promotions|social|updates|forums|focused|other|all mail|starred|snoozed|important|sent(?: items| mail)?|scheduled|outbox|""" +
        """drafts?|spam|junk(?: e-?mail)?|trash|bin|deleted(?: items)?|archived?|unread|flagged)(?:$NONE\d+\+?(?: (?:unread|new)(?: \p{L}+)?)?)?$NONE""")
    private val marks = Regex("""$NONE(?:(?:add |remove )?star(?:red)?|flag(?:ged)?|(?:mark as )?important|(?:un)?read)$NONE""")
    private val subject = Regex("""\bsubject\b""")
    private val nameless = Regex("""$NONE(?:no )?subject$NONE""")
    private val count = Regex("""$NONE(\d+)(?: \p{L}+)? selected$NONE|${NONE}selected$NONE(\d+)$NONE""")
    private val bareCount = Regex("""$NONE(\d+)$NONE""")
    private val countCode = Regex("""\b(?:selection|selected|action bar title|toolbar title)\b""")

    /** [name] as [Gate.plain] writes it. */
    fun asks(name: String, pack: String) = moves.matches(name) && apps.containsMatchIn(pack.lowercase())

    /** The code under the button speaks of the same thing as its name. */
    fun fits(code: String) = own.containsMatchIn(code)

    /**
     * The mails this would move: the selected ones, or else the open one by its subject.
     * Nothing where that is not certain, such as when more are selected than can be read here.
     */
    fun mails(target: Row, pack: String, title: String, rows: List<Row>, partial: Boolean, dialog: List<String>?): List<String> {
        val name = Gate.plain(Gate.title(target))
        if (partial || dialog != null || !asks(name, pack)) return emptyList()
        val others = rows.filter { it.id != target.id && !it.secret }
        // One such button for each mail in a list: nobody knows whose this is.
        if (others.any { it.kind.pressable && Gate.plain(Gate.title(it)) == name }) return emptyList()
        val selected = others.filter { it.selected == true && it.kind != Kind.TAB && !it.kind.holdsText }
        val chosen = selected.filter { it.kind == Kind.ROW && !folders.matches(Gate.plain(Gate.title(it))) }
        // Something else is selected, and it could be one more mail.
        if (selected.any { r -> r.kind != Kind.ROW && !marks.matches(Gate.plain(Gate.title(r))) && chosen.none { it.surrounds(r) } }) return emptyList()
        if (counts(title, others).any { it != chosen.size }) return emptyList()
        val names = chosen.map { r -> listOf(Gate.title(r), r.value).distinct().filter { it.isNotBlank() }.joinToString(" ").flat }
        if (names.any { !readable(it) }) return emptyList()
        // Only by the app's own mark for it. The text of a mail can say "Subject:" too.
        val open = others.filter { r -> r.kind == Kind.TEXT && !r.web && subject.containsMatchIn(Gate.code(r)) &&
            others.none { it.kind == Kind.ROW && it.surrounds(r) } }.map { it.label.flat }.distinct()
        if (names.isEmpty()) return open.filter { open.size == 1 && readable(it) && !nameless.matches(Gate.plain(it)) }
        // On a tablet the open mail stands beside the list. If it is not the selected one, either could be meant.
        return names.filter { open.all { shown -> names.any { shown in it } } }
    }

    /** The question with the mails it is about right under its first line. */
    fun show(prompt: Gate.Prompt, mails: List<String>): Gate.Prompt {
        val lines = mails.map { Gate.Prompt.Part.Raw(it) }.filter { it !in prompt.parts }
        return if (lines.isEmpty()) prompt else prompt.copy(parts = prompt.parts.take(1) + lines + prompt.parts.drop(1))
    }

    /** What a yes would stand for. Nothing if it must be done by hand. */
    fun known(asked: Asked, page: Seen, target: Row, act: String): Asked? {
        if (act != "click" || asked.how != Asked.How.TAP || page.hidden != 0 || page.app.isBlank() || page.url.isNotBlank() ||
            !target.enabled || target.web || target.url.isNotBlank() || target.selected != null || target.value.isNotBlank() ||
            target.hint.isNotBlank() && !target.hint.equals(target.label, true)) return null
        val mails = mails(target, page.pack, page.title, page.rows, page.partial, page.dialog).ifEmpty { return null }
        // Names and prices in the mail say nothing about the move: it goes to nobody and costs nothing.
        return asked.copy(things = mails, to = emptyList(), total = null)
    }

    private fun readable(text: String) = Gate.plain(text).any(Char::isLetterOrDigit)

    private fun Row.surrounds(other: Row) = box.area > 0 && other.box.area > 0 && box.has(other.box.x, other.box.y)

    /** How many the app says are selected. Some show only the number, in the bar at the top. */
    private fun counts(title: String, rows: List<Row>): List<Int> {
        fun of(text: String, bar: Boolean): Int? {
            val words = Gate.plain(text)
            val hit = count.matchEntire(words) ?: (if (bar) bareCount.matchEntire(words) else null) ?: return null
            return hit.groupValues.drop(1).first { it.isNotEmpty() }.toIntOrNull() ?: Int.MAX_VALUE
        }
        return listOfNotNull(of(title, true)) + rows.filter { !it.web && !it.kind.holdsText }.mapNotNull { of(Gate.title(it), countCode.containsMatchIn(Gate.code(it))) }
    }
}
