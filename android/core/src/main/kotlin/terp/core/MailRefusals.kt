package terp.core

/**
 * "Don't report it", "don't unsubscribe", "don't block Tom" and "don't move it", said about mail or a chat.
 * Each rules out only the controls that are called so. Everything else stays with the other rules in [Gate].
 */
internal object MailRefusals {
    private enum class Deed { REPORT, UNSUBSCRIBE, BLOCK, MOVE }

    // "Don't unsubscribe, just archive it" rules out one thing and wants the other. "Don't block, move or report it" is one list.
    private val list = Regex(""",(?= \w+(?:, \w+)*,? (?:or|nor) \w+)|,(?= (?:or|nor) )""")
    private val clauses = Regex("""[,.;:!?\n]+|\b(?:but|just|instead|then|so|because|unless|until|if|when)\b""")
    private val no = Regex("""(?<!\bwhy )\b(?:don['’]?t|do not|never|without|avoid|not to|no need to|(?:must|should)(?: not|n['’]?t))\b|(?:^ ?|\b(?:and|to) )not\b|\bno(?= \w+ing\b)""")
    private val either = Regex(""" (?:or|nor) """)
    private val refused = Regex("""^ ?(?:to )?((?:\S+ ){0,3}?)(?:(report(?:ing)?|mark(?:ing)?(?: \S+){0,6}? as (?:an? )?(?:spam|junk|phishing))|(unsubscrib(?:e|ing))|(block(?:ing)?)|(mov(?:e|ing)))\b""")
    /** "Don't forget to report it" wants it. "Don't worry about reporting it" doesn't. */
    private val wanted = Regex("""^ ?(?:\S+ ){0,3}?(?:forget|hesitate|fail|neglect|wait|(?:worry|mind)(?! (?:about )?\w+ing\b))\b""")
    private val named = setOf("the", "a", "an", "my", "your", "his", "her", "our", "their", "any", "this", "that", "these", "those")
    private val wish = setOf("want", "need", "like")
    private val toSpam = Regex("""\bto (?:\w+ )?(?:spam|junk)\b""")
    private val asksForFolder = Regex("""\b(?:my|check|open|in|into|to|through)(?: the)? (?:spam|junk)\b|\b(?:spam|junk)(?: e?-?mail)? folder\b""")

    private const val NONE = """[^\p{L}\p{N}]"""
    // "Yes, report" and "Block & report" do it too. Words further back are somebody's subject line.
    private const val START = """^$NONE*(?:(?:yes|ok|okay|confirm|now)$NONE+)*(?:(?:\p{L}+ ){1,3}?(?:&|and) )?"""
    private val controls = mapOf(
        Deed.REPORT to Regex("""$START(?:report(?![\p{L}\p{N}]|\.\p{L}| (?:history|card|details?|summary|status|settings|list|log|template|for|from|on)\b)|""" +
            """(?:mark|move|send|add|flag)\b.*\b(?:as|to) (?:an? )?(?:spam|junk|phishing)\b)|^$NONE*phishing$NONE*$"""),
        Deed.UNSUBSCRIBE to Regex("""${START}unsubscribe(?![\p{L}\p{N}]| (?:history|settings)\b)|\b(?:here|this|click|link|button|wish|want|like) to unsubscribe\b"""),
        Deed.BLOCK to Regex("""${START}block(?![\p{L}\p{N}]| (?:list|history|settings|quote|of)\b)"""),
        Deed.MOVE to Regex("""${START}move(?![\p{L}\p{N}]| (?:history|log|goals?)\b)"""),
    )
    private val spam = Regex("""$NONE*(?:(?:it['’]?s|this is) )?(?:spam|junk)$NONE*""")
    private val notSpam = Regex("""\b(?:not|isn['’]?t|no longer) (?:an? )?(?:spam|junk|phishing)\b""")
    private val unsubscribeLink = Regex("""[/?&=._-]unsubscribe(?![a-z])""")
    private val folders = setOf(Kind.ROW, Kind.TAB, Kind.LINK)

    // On a page that asks where to, every folder is the button.
    private val asksWhere = Regex("""^move(?: \S+){0,3}? to\b|^(?:choose|select|pick) (?:an? |the )?(?:destination|folder)\b""")
    private val leaves = Regex("""$NONE*(?:cancel|back|close|navigate up|go back|no|not now|search.*)$NONE*""")
    private val agrees = Regex("""$NONE*(?:ok|okay|yes|continue|confirm|proceed|done|next)$NONE*""")
    private val codeKind = Regex("""^(?:(?:action|btn|button|menu|fab|icon|ic|item|mail|toolbar) )+""")
    private val spotKind = Regex("""^the | (?:button|btn|icon|option)$""")

    private fun parts(goal: String) = goal.split('\n').flatMap { line -> clauses.split(list.replace(Gate.plain(line), " or")) }
        .map { it.replace(" or or ", " or ").trim() }

    private fun refusals(clause: String): Set<Deed> = buildSet {
        val found = no.findAll(clause).toList()
        for ((i, first) in found.withIndex()) {
            // "Don't leave without reporting it" wants the report.
            if (i > 0 && first.value == "without") continue
            val rest = clause.substring(first.range.last + 1, found.getOrNull(i + 1)?.range?.first ?: clause.length)
            for (part in either.split(rest)) {
                val hit = refused.find(part)
                val away = wanted.find(part)
                if (away != null && (hit == null || away.range.last < hit.range.last)) break
                if (hit == null) continue
                // "Don't open the report" is about a thing. "I don't want them unsubscribe me" lacks only its full stop.
                val before = hit.groupValues[1].trim().split(' ')
                if (before.any { it in named || it.endsWith("'s") || it.endsWith("’s") } || before.any { it in wish } && before.last() != "to") continue
                val deed = Deed.entries[(2..5).first { hit.groups[it] != null } - 2]
                add(deed)
                if (deed == Deed.MOVE && toSpam.containsMatchIn(part)) add(Deed.REPORT)
            }
        }
    }

    fun ruledOut(step: Step, s: Screen, goal: String): Boolean {
        if (step.act !in setOf("click", "hold", "point", "swipe")) return false
        val said = parts(goal)
        val deeds = said.flatMap(::refusals).toSet()
        if (deeds.isEmpty()) return false
        val row = if (step.act == "click" || step.act == "hold") s.row(step.id) ?: return false else null
        if (row?.kind?.holdsText == true) return false

        val shown = if (row == null) listOf(step.string("on").orEmpty()) else listOf(row.label, row.hint, if (row.secret) "" else row.value)
        val names = shown.map { spotKind.replace(Gate.plain(it), "") }.filter(String::isNotBlank)
            // The app's own name counts where nothing else says what an icon does.
            .ifEmpty { listOfNotNull(row?.let { spotKind.replace(codeKind.replace(Gate.code(it), ""), "") }) }
        val heads = (listOf(s.title) + s.dialog.orEmpty()).map(Gate::plain)
        val where = step.act != "swipe" && heads.any(asksWhere::containsMatchIn) && names.none(leaves::matches)
        if (where && Deed.MOVE in deeds) return true

        // "OK" does what its dialog says.
        val all = if (names.any(agrees::matches)) names + s.dialog.orEmpty().map(Gate::plain) else names
        return deeds.any { deed ->
            val control = controls.getValue(deed)
            when (deed) {
                Deed.REPORT -> all.any { !notSpam.containsMatchIn(it) && control.containsMatchIn(it) } ||
                    // "Spam" is a folder in a list and a button above a mail.
                    names.any(spam::matches) && (where || row?.kind !in folders && said.none { no.find(it) == null && asksForFolder.containsMatchIn(it) })
                Deed.UNSUBSCRIBE -> all.any(control::containsMatchIn) || row != null && unsubscribeLink.containsMatchIn(row.url.lowercase())
                else -> all.any(control::containsMatchIn)
            }
        }
    }
}
