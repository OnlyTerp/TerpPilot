package terp.core

/**
 * Whom “Unsubscribe”, “Block sender” and “Unblock sender” in a mail app are about. Only where the app itself says it: on the control,
 * in its own question or in the head of the open mail. What stands in a mail was written by somebody else and names nobody.
 */
internal object MailSenders {
    private enum class Verb { UNSUBSCRIBE, BLOCK, UNBLOCK }

    private val apps = Regex("""\.gm$|mail|outlook|fsck\.k9|thunderbird""")
    internal fun mails(pack: String) = pack.lowercase().let { apps.containsMatchIn(it) && "voicemail" !in it }

    private val word = Regex("""[\p{L}\p{N}]+""")
    private val address = Regex("""[\p{L}\p{N}._%+-]+@[\p{L}\p{N}-]+(?:\.[\p{L}\p{N}-]+)+""")
    private const val OPEN = """["“”„«‘']"""
    private const val CLOSE = """["“”»’']"""
    private val quoted = Regex("""$OPEN(.+)$CLOSE""")

    private val blocks = Regex("""block\s+(\S.*)""", RegexOption.IGNORE_CASE)
    private fun verb(name: String): Verb? = when (Gate.plain(name)) {
        "unsubscribe" -> Verb.UNSUBSCRIBE
        "block sender" -> Verb.BLOCK
        "unblock sender" -> Verb.UNBLOCK
        else -> if (onControl(name) != null) Verb.BLOCK else null
    }

    // “Block images” and “Block this sender” name nobody.
    private val general = ("a an the this that these those all any every everyone everybody it them him her me you my your from and or as of in to for s " +
        "sender senders user users person people contact contacts company number numbers domain domains address addresses account accounts " +
        "email emails mail mails e message messages conversation conversations thread threads chat group list lists mailing newsletter newsletters " +
        "subscription subscriptions image images picture pictures remote external content link links attachment attachments tracker trackers tracking " +
        "pixel pixels ad ads notification notifications pop ups popups cookies spam junk report option options setting settings more now unknown selected quote").split(' ').toSet()
    private val pointing = setOf("this", "that", "these", "those")
    private fun words(text: String) = word.findAll(Gate.plain(text)).map { it.value }.toList()

    /** A name or an address, without its quotation marks. Nothing for “this sender”, or if the words go on to do something else. */
    private fun person(text: String): String? {
        val marked = quoted.matchEntire(text.trim())?.groupValues?.get(1)
        val name = (marked ?: text).flat
        val words = words(name)
        if (words.isEmpty() || name.length > 120 || words.all { it in general }) return null
        return name.takeIf { marked != null || address.matches(name) || words.first() !in pointing && !Gate.label(address.replace(name, " ")) }
    }

    /** “Tom” in “Block Tom”. Without quotation marks it has to look like a name. */
    private fun onControl(name: String): String? {
        val rest = blocks.matchEntire(name.flat)?.groupValues?.get(1)?.trim() ?: return null
        val person = person(rest) ?: return null
        if (quoted.matches(rest) || address.matches(rest)) return person
        val words = words(rest)
        return person.takeIf { !rest.first().isLowerCase() && words.size <= 6 && words.none { it in general } && rest.none { it in ",;:?!" } }
    }

    private val sentences = Regex("""(?<=[.!?])\s+""")
    private val asks = Regex("""(?:(?:are you sure (?:that )?you want to|do you (?:really )?want to|would you like to) )?(unsubscribe from|block|unblock) """ +
        """(?:(?:all )?(?:e-?mails?|messages?) from |(?:the )?sender )?(.+?) ?([.?!]?)""", RegexOption.IGNORE_CASE)

    /** “Example News” in the app's own “Unsubscribe from Example News?” */
    private fun inQuestion(verb: Verb, line: String): List<String> = line.flat.split(sentences).mapNotNull { sentence ->
        val (said, name, end) = asks.matchEntire(sentence)?.destructured ?: return@mapNotNull null
        val same = said.substringBefore(' ').equals(verb.name, ignoreCase = true)
        // Without a question mark nobody knows where a name without quotation marks ends.
        if (same && (end == "?" || quoted.matches(name))) person(name) else null
    }

    private val from = Regex("""\s*From\s*[:：]\s*(\S.*)""", RegexOption.IGNORE_CASE)
    private val another = Regex("""(?<![\p{L}\p{N}])(?:from|to|cc|bcc|date|sent|subject|reply-to)\s*[:：]""", RegexOption.IGNORE_CASE)
    private val headCode = Regex("""\b(?:from|sender|header)\b""")
    private val bodyCode = Regex("""\b(?:body|content|subject|snippet|preview|quoted?|summary|web ?view)\b""")
    private val folders = setOf("inbox", "promotions", "updates", "social", "forums", "spam", "junk")

    private fun sender(r: Row): String? {
        // A mail's text can hold such a line too, often with more lines around it.
        if (r.web || r.secret || r.kind != Kind.TEXT || r.value.isNotBlank() || '\n' in r.label.trim() || bodyCode.containsMatchIn(Gate.code(r))) return null
        val name = from.matchEntire(r.label)?.groupValues?.get(1)?.flat ?: return null
        return name.takeIf { it.length <= 200 && !another.containsMatchIn(it) && words(it).any { part -> part !in general } }
    }

    /**
     * The one line “From: …” in the head of the open mail. Where the app's code does not call it that, only the subject may stand above it:
     * further down it can be a line that the sender wrote. Two different ones: nobody knows which mail is meant.
     */
    private fun inHead(page: Seen, target: Row): String? {
        val lines = page.rows.withIndex().mapNotNull { (i, r) -> sender(r)?.let { Triple(i, r, it) } }
        val coded = lines.filter { headCode.containsMatchIn(Gate.code(it.second)) }
        if (coded.isNotEmpty()) return coded.map { it.third }.distinct().singleOrNull()
        val (at, line, name) = lines.singleOrNull() ?: return null
        val above = page.rows.filterIndexed { i, r ->
            r.id != target.id && i != at && if (r.box.area > 0 && line.box.area > 0 && r.box.top != line.box.top) r.box.top < line.box.top else i < at
        }
        if (above.any { it.web || '\n' in it.label.trim() || bodyCode.containsMatchIn(Gate.code(it)) && "subject" !in Gate.code(it) }) return null
        val titled = page.title.isNotBlank() && page.title != page.app
        val texts = above.filter { r ->
            val text = r.label.flat
            text.isNotEmpty() && !r.kind.holdsText && text != page.title.flat && text != page.app.flat && Gate.plain(text) !in folders &&
                // A text with links in it counts as a button.
                (r.kind !in setOf(Kind.BUTTON, Kind.IMAGE, Kind.TAB) || text.length > 40 || text.count { it == ' ' } > 3)
        }
        return name.takeIf { texts.size <= if (titled) 0 else 1 }
    }

    /** Whom a press on [target] is about, or nothing if that cannot be read for certain. [says]: the app's own question. */
    fun of(page: Seen, target: Row, act: String, says: List<String>): String? {
        if (act != "click" || !mails(page.pack) || page.partial || page.hidden != 0 || page.app.isBlank() || page.url.isNotBlank()) return null
        // A link goes wherever the sender of the mail wants it to.
        if (target.web || target.url.isNotBlank() || target.secret || !target.enabled || target.selected != null || target.kind !in setOf(Kind.BUTTON, Kind.ROW, Kind.MENU)) return null
        val title = Gate.title(target)
        if (listOf(target.hint, target.value).any { it.isNotBlank() && !it.equals(title, ignoreCase = true) }) return null
        val verb = verb(title) ?: return null
        if (page.rows.any { it.secret || it.kind.holdsText && it.value.isNotBlank() && !Gate.searches(it.label, it.hint) }) return null
        // The same button at another mail of the conversation.
        if (page.rows.any { it.id != target.id && !it.web && it.kind.pressable && Gate.plain(Gate.title(it)) == Gate.plain(title) }) return null
        val named = listOfNotNull(onControl(title)) + says.flatMap { inQuestion(verb, it) }
        if (named.isNotEmpty()) return named.distinctBy(Gate::plain).singleOrNull()
        return if (page.dialog == null) inHead(page, target) else null
    }

    /** The sender that [of] put into the facts, for the question. */
    fun named(asked: Asked): String? = asked.things.singleOrNull()?.takeIf {
        asked.yes && asked.deed == Asked.Deed.PRESS && asked.how == Asked.How.TAP && asked.app.site.isEmpty() && mails(asked.app.pack) && verb(asked.word) != null
    }
}
