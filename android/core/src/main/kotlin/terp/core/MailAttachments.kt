package terp.core

/** The files on the page where a mail is written. Most mail apps show no more than the name and the size, without a word such as "Attached". */
internal object MailAttachments {
    /** The page has a box for who gets the mail and one for its subject. An open chat does not, so an old file in it never counts. */
    fun composes(rows: List<Row>, receives: (Row) -> Boolean): Boolean {
        // Around a mail on a web page the browser can show files of its own.
        val boxes = rows.filter { it.kind.holdsText && !it.secret && !it.web }
        return boxes.any(receives) && boxes.any { !receives(it) && subject(it) }
    }

    /** All that this row says is the name of a file, perhaps with its size. A sentence that goes on after the name is none. */
    fun file(r: Row): Boolean {
        // A checkbox only offers a file. One that is on is listed as chosen.
        if (r.web || r.secret || r.kind.holdsText || r.kind == Kind.CHECKBOX) return false
        // The size can stand on a line of its own.
        val label = r.label.lines().map { it.flat }.filter { it.isNotEmpty() }.joinToString("\n")
        return !remove.containsMatchIn(label) && named.matches(label)
    }

    private fun subject(r: Row) = listOf(r.label, r.hint).any { subject.containsMatchIn(Gate.plain(it)) } || subjectCode.containsMatchIn(Gate.code(r))

    private val subject = Regex("^(?:" + "subject|betreff|objet|asunto|assunto|oggetto|onderwerp|temat|ämne|emne|konu|тема|件名|제목|主题|主題|主旨|الموضوع|विषय|subjek|chủ đề|tiêu đề"
        .split('|').joinToString("|", transform = Gate::plain) + """)(?![\p{L}\p{N}])""")
    private val subjectCode = Regex("""\bsubject\b""")
    private val remove = Regex("""^remove(?:\s|$)""", RegexOption.IGNORE_CASE)
    private const val TYPES = Facts.FILE_TYPES + "|ics|vcf|7z|odt|eml"
    // Signs that no name of a file can have keep addresses and lines such as "From: Mia" out.
    private const val SIGN = """[^\\/:*?"<>|\n]"""
    private const val SIZE = """\d[\d.,\s]*(?:bytes?|octets?|[kmgt]i?[bo]?|[кмгт]?б)"""
    private val named = Regex("""$SIGN*(?!\s)$SIGN\.(?:$TYPES)\b(?:[\s,;:·•|(\[–—-]*$SIZE\s*[)\]]?)?""", RegexOption.IGNORE_CASE)
}
