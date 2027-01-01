package terp.core

/** A long list of receivers is often folded up: "Tom, Ann +2". The page then does not say who the others are, so nobody can agree to them. */
internal object HiddenRecipients {
    private const val COUNT = """(?:\+\s?\p{Nd}{1,3}|(?<![\p{L}\p{N}])\p{Nd}{1,4}\s(?:more|others?))(?:\s(?:people|persons?|recipients?|contacts?))?"""
    // At the end of the list or of one entry in it. In "tom+2@example.com" and "+61 412 555 010" something else follows.
    private val ending = Regex("""$COUNT[\s)\].…]*(?:[,;،、]|$)""")
    private val whole = Regex("""[^\p{L}\p{N}+]*(?:and\s)?$COUNT[^\p{L}\p{N}]*""")
    private val mail = Regex("""\.gm$|mail|outlook|fsck\.k9|thunderbird""")

    /** Do these receivers end in a number of others? */
    fun among(people: String) = ending.containsMatchIn(Gate.plain(people))

    /** Is this only the number of others, such as the chip "+2"? */
    fun count(label: String) = whole.matches(Gate.plain(label))

    /** In a mail app a line "Cc: Mia +2" is the app's own. In a chat anybody can write one. */
    fun mail(pack: String) = mail.containsMatchIn(pack)
}
