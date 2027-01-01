package terp.core

/** A mail can show a new password, or a link that signs somebody in. The model gets the words around it and the host, never the value. */
internal object MailSecrets {
    const val HIDDEN = "(hidden)"

    /** The page without these values, and the values that may stand again elsewhere on it. */
    class Result(val page: Seen, val values: Set<String>)

    private val password = Regex("""(?i)(password[\s\p{Z}]*+(?::|is(?=[\s\p{Z}:])[\s\p{Z}]*+:?+)[\s\p{Z}]*+)([^\s\p{Z}]{6,})""")
    private val address = Regex("""(?i)^["'“”‘’«»(\[<]*(?:https?://|www\.)""")
    // "Password is incorrect!" says how it is, not what it is.
    private val state = Regex("""(?i)(?:required|incorrect|invalid|expired|wrong|missing|needed|correct|changed|updated|reset|saved|hidden|case-sensitive|up-to-date)!*""")
    private const val QUOTES = "\"'“”‘’«»"
    private const val AROUND = "$QUOTES()[]<>.,;:?…"

    private val parameter = Regex("""(?i)([?&#;](?:token|access_token|key|api_key|code|password)=)([^\s\p{Z}&#"<>]*[^\s\p{Z}&#"<>.,;:!?)\]}'])""")

    // The slashes before the host do not start a path.
    private val path = Regex("""(?i)(?<!:)(?<!:/)/[^\s\p{Z}/?#"<>]*(?:reset|verify|confirm|magic)[^\s\p{Z}?#"<>]*""")
    private val run = Regex("""[A-Za-z\d]{20}""")
    private val uuid = Regex("""(?i)[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}""")

    /** Long and random. The name of an article is long too, but it is words with hyphens between them. */
    private fun random(piece: String) = run.containsMatchIn(piece) || uuid.containsMatchIn(piece) ||
        piece.count { it in 'a'..'z' || it in 'A'..'Z' || it in '0'..'9' } >= 20 &&
        piece.any { it in 'a'..'z' } && piece.any { it in 'A'..'Z' } && piece.any { it in '0'..'9' }

    // Marks that nobody sees can stand inside a word or a value.
    private val unseen = Regex("""\p{Cf}+""")
    private fun plainly(text: String, hide: (String) -> String): String {
        val plain = unseen.replace(text, "")
        return hide(plain).let { if (it == plain) text else it }
    }

    private fun hide(text: String, found: MutableSet<String>) = plainly(text) { plain ->
        val words = password.replace(plain) { m ->
            val value = m.groupValues[2].trim { it in QUOTES }
            val core = value.trim { it in AROUND }
            if (value.length < 6 || core.all(Char::isLetter) || state.matches(core) || address.containsMatchIn(m.groupValues[2])) m.value
            else {
                found += listOf(value, core).filter { it.length >= 5 }
                m.groupValues[1] + HIDDEN
            }
        }
        // A short one, such as a country, is no secret where it stands again.
        fun keep(value: String) { if (value.length >= 8 && value.any(Char::isDigit)) found += value }
        val query = parameter.replace(words) { m ->
            keep(m.groupValues[2])
            m.groupValues[1] + HIDDEN
        }
        path.replace(query) { m ->
            val pieces = m.value.split('/')
            // The first is empty, and the second is the one with the word.
            (pieces.take(2) + pieces.drop(2).map { piece ->
                val value = piece.trimEnd { it in AROUND || it == '!' }
                if (random(value)) {
                    keep(value)
                    HIDDEN + piece.substring(value.length)
                } else piece
            }).joinToString("/")
        }
    }

    private fun Seen.each(change: (String) -> String) = copy(title = change(title), url = change(url), selection = selection?.let(change),
        dialog = dialog?.map(change), rows = rows.map { it.copy(label = change(it.label), value = change(it.value), hint = change(it.hint)) })

    fun hide(page: Seen): Result {
        val found = mutableSetOf<String>()
        val first = page.each { hide(it, found) }
        if (found.isEmpty()) return Result(first, found)
        // The same value can stand again where nothing says what it is, as on a button that copies it.
        val again = Regex(found.sortedByDescending { it.length }.joinToString("|", """(?<![\p{L}\p{N}])(?:""", """)(?![\p{L}\p{N}])""") { Regex.escape(it) })
        val all = first.each { text -> plainly(text) { again.replace(it) { HIDDEN } } }
        // Somebody can mark a part of it.
        val part = page.selection?.let { unseen.replace(it, "").trim() }
        return Result(if (part != null && part.length >= 4 && found.any { part in it }) all.copy(selection = HIDDEN) else all, found)
    }
}
