package terp.core

/**
 * Which mail “Report spam” and its like are about. It is known only where the page itself shows it: the mails that are selected, the one that is open,
 * or the app's own dialog that asks about the same action. What a mail says in its text counts for nothing.
 * The question stays. This only decides whether it can name what is reported, and so whether it can be answered with yes.
 */
internal object MailReports {
    private val mailApp = Regex("""\.gm$|mail|outlook|fsck\.k9|thunderbird""")
    private val names = setOf("report spam", "report phishing", "mark as spam", "mark as junk", "report junk", "report not spam",
        "report spam and unsubscribe", "report & unsubscribe")
    private val answers = setOf("reply", "reply all", "reply to all", "forward")

    fun known(asked: Asked, page: Seen, target: Row, act: String): Boolean {
        if (act != "click" || asked.deed != Asked.Deed.PRESS || asked.how != Asked.How.TAP || !button(page, target) || !whole(page)) return false
        if (page.dialog != null) return confirms(page, target)
        val mails = selected(page, target)
        val subject = subject(page, target)
        if (mails.isEmpty()) return subject != null
        val called = mails.map { it.name }
        // Two mails that read alike would be one line in the question.
        if (called.distinct().size != called.size || !asked.things.containsAll(called) || !counted(page, target, mails.size)) return false
        // Beside a list, an open mail has to be one of those selected. Otherwise nobody knows which of them is reported.
        return !open(page) || subject != null && called.any { Gate.plain(subject) in Gate.plain(it) }
    }

    /** What is reported, for a button that is [known]. */
    fun things(asked: Asked, page: Seen, target: Row): List<String> =
        if (page.dialog != null || selected(page, target).isNotEmpty()) asked.things else (asked.things + listOfNotNull(subject(page, target))).distinct()

    /** The question with every mail in it. A subject is no selected row, so nothing else would put it there. */
    fun named(prompt: Gate.Prompt, asked: Asked): Gate.Prompt {
        if (!asked.yes || asked.deed != Asked.Deed.PRESS || asked.how != Asked.How.TAP || !called(asked.word) || !mails(asked.app.pack)) return prompt
        val shown = prompt.parts.filterIsInstance<Gate.Prompt.Part.Raw>().map { it.text }
        val missing = asked.things.filter { thing -> shown.none { it == thing || it.startsWith("$thing ") } }
        return if (missing.isEmpty()) prompt else prompt.copy(parts = prompt.parts.take(1) + missing.map { Gate.Prompt.Part.Raw(it) } + prompt.parts.drop(1))
    }

    private fun mails(pack: String) = pack.lowercase().let { "voicemail" !in it && mailApp.containsMatchIn(it) }
    private fun called(name: String) = name.trim().lowercase() in names

    private fun button(page: Seen, target: Row): Boolean {
        if (target.kind !in setOf(Kind.BUTTON, Kind.MENU, Kind.ROW) || !target.enabled || target.web || target.secret || target.url.isNotBlank() ||
            target.selected == true || target.value.isNotBlank() || target.hint.isNotBlank() && !target.hint.trim().equals(target.label.trim(), true) ||
            !called(target.label)) return false
        // A row that takes a long press is a mail with such a name, and no entry of a menu.
        if (target.kind == Kind.ROW && target.holds) return false
        // A button of its own on every mail of a list does not follow the selection.
        return page.rows.none { it.id != target.id && (it.kind in setOf(Kind.BUTTON, Kind.MENU, Kind.ROW) && it.label.trim().equals(target.label.trim(), true) ||
            it.kind == Kind.ROW && target.box.area > 0 && it.box.has(target.box.x, target.box.y)) }
    }

    private fun whole(page: Seen) = mails(page.pack) && page.app.isNotBlank() && page.url.isBlank() && !page.partial && page.hidden == 0 &&
        page.rows.none { it.secret || it.kind.holdsText && it.value.isNotBlank() && !Gate.searches(it.label, it.hint) }

    /**
     * The dialog asks about exactly what the button does: “Report spam?” over “Report spam”. Every line of it is in the question.
     * A mail can be open in a window that counts as a dialog, and then its text is among the lines. So neither an open mail nor a web page confirms anything.
     */
    private fun confirms(page: Seen, target: Row): Boolean {
        if (open(page) || page.rows.any { it.web || it.kind == Kind.CHECKBOX && it.selected == null }) return false
        val action = action(target.label)
        return page.dialog.orEmpty().any { line ->
            val rows = page.rows.filter { it.label == line }
            // The button's own name is among the lines as well. It says nothing about itself.
            action(line) == action && (rows.isEmpty() && line.trim().endsWith('?') || rows.any { it.kind == Kind.TEXT })
        }
    }
    private fun action(text: String) = Gate.plain(text).trimEnd(' ', '?').replace(" & ", " and ")

    private fun selected(page: Seen, target: Row) = page.rows.filter {
        it.id != target.id && it.kind == Kind.ROW && it.selected == true && !it.web && readable(it.name) && !place(it.name)
    }

    private val count = Regex("""(\d+) (?:(?:conversations?|messages?|mails?|e-?mails?|items?) )?selected""")
    private val everything = Regex("""(?:select all|all .*selected)\b.*""")
    private val digits = Regex("""\d{1,6}""")

    /** Mails that are selected further down the list are not on the page. Then the app's own number is another one. */
    private fun counted(page: Seen, target: Row, size: Int): Boolean {
        val others = page.rows.filter { it.id != target.id && it.kind != Kind.ROW && !it.web && !it.kind.holdsText }
        if (others.any { (it.selected == true || it.kind == Kind.TEXT) && everything.matches(Gate.plain(it.name)) }) return false
        val told = (others.map { it.name } + page.title).mapNotNull { count.matchEntire(Gate.plain(it))?.groupValues?.get(1) } +
            others.filter { beside(it, target) }.map { it.name.trim() }.filter(digits::matches) + listOf(page.title.trim()).filter(digits::matches)
        return told.all { it.toIntOrNull() == size }
    }

    private fun answer(r: Row) = !r.web && r.enabled && r.kind.pressable && r.kind != Kind.TAB && Gate.plain(r.label) in answers
    private fun open(page: Seen) = page.rows.any(::answer)

    private val subjectCode = Regex("""\bsubject\b""")
    private val otherCode = Regex("""\b(?:sender|senders|from|to|date|time|recipients?|snippet|body|preview|name|address|avatar|contact|folder|label|title)\b""")
    private val detail = Regex(
        """\S@\S+\.\S|\b\d{1,2}[:.]\d{2}\b|\b\d{1,4}[-./]\d{1,2}[-./]\d{1,4}\b|\b(?:today|yesterday)\b|\b\d+ ?(?:m|min|mins|minutes?|h|hrs?|hours?|d|days?|weeks?) ago\b|""" +
            """\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.? \d{1,2}\b|\b\d{1,2}\.? (?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)|^(?:to me\b|(?:to|from|cc|date|sent): ?)"""
    )
    private val person = Regex("""\b(?:from|sender|contact|profile|avatar|photo|picture)\b|@""")
    private val places = setOf("primary", "promotions", "social", "updates", "forums", "important", "external", "spam", "junk", "junk email", "trash", "bin",
        "deleted", "deleted items", "archive", "outbox", "scheduled", "snoozed", "focused", "other", "favorites", "vip", "mail", "chat", "meet", "calendar")
    private val numbers = Regex("""[\d.,()]+|\b(?:new|unread)\b""")

    /** A folder, a label or one of the app's own words, and no mail. */
    private fun place(text: String): Boolean {
        val name = numbers.replace(Gate.plain(text), " ").flat
        // “See you on Friday” begins like the name of a control. Those are short.
        return name in places || name.count { it == ' ' } < 2 && Verbs.harmless(name, Tongue.ENGLISH)
    }
    private fun readable(text: String) = text.any(Char::isLetterOrDigit)
    private fun beside(a: Row, b: Row) = a.box.area > 0 && b.box.area > 0 && a.box.top < b.box.bottom && a.box.bottom > b.box.top

    /**
     * The subject of the open mail. The app's own mark for it counts first. Without one it is the first text below the toolbar, and only if the line
     * under it is the one with the sender and the time. Anything that could be a sender, a date or a part of the text gives nothing.
     */
    private fun subject(page: Seen, target: Row): String? {
        if (!open(page) || target.box.area == 0L) return null
        val placed = page.rows.filter { !it.web && it.box.area > 0 }
        val buttons = placed.filter { it.kind == Kind.BUTTON || it.kind == Kind.MENU }
        val highest = buttons.minByOrNull { it.box.top } ?: return null
        val toolbar = buttons.filter { it.box.y in highest.box.top until highest.box.bottom }.maxOf { it.box.bottom }
        val end = placed.filter { answer(it) && it.box.top >= toolbar }.minOfOrNull { it.box.top } ?: Int.MAX_VALUE
        val below = placed.filter { it.id != target.id && it.box.top >= toolbar && readable(it.name) }
        val texts = below.filter { it.kind == Kind.TEXT && it.box.bottom <= end }
        val marked = texts.filter { subjectCode.containsMatchIn(Gate.code(it)) }.map { it.label }.distinct()
        if (marked.isNotEmpty()) return marked.singleOrNull()?.takeIf { Gate.plain(it).trim(' ', ':', '(', ')') !in setOf("subject", "no subject") }

        val first = texts.minByOrNull { it.box.top } ?: return null
        val name = Gate.plain(first.label)
        // One word such as “Unsubscribe” is a control without its mark. A longer text with such a word can well be a subject.
        if (first.label.length > 200 || place(name) || name == "(no subject)" || detail.containsMatchIn(name) || ' ' !in name && Gate.label(first.label) ||
            otherCode.containsMatchIn(Gate.code(first))) return null
        val rest = below.filter { it.id != first.id && !place(it.name) }
        if (rest.any { beside(it, first) && (it.kind == Kind.TEXT || detail.containsMatchIn(Gate.plain(it.name))) }) return null
        // “Show contact information for Tom” says that Tom is somebody.
        if (rest.any { r -> Gate.plain(r.name).let { it.length <= 160 && name in it && person.containsMatchIn(it) } }) return null
        val next = rest.filter { it.box.top >= first.box.bottom }.minByOrNull { it.box.top } ?: return null
        return first.label.takeIf { rest.any { beside(it, next) && detail.containsMatchIn(Gate.plain(it.name)) } }
    }
}
