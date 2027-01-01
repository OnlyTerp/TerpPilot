package terp.core

/**
 * A mail in a list of mails, such as "GitHub, Approve the update, 9:12". What stands in it is its sender and its subject and no command:
 * a tap opens it and a long press selects it. A serious word in the subject still asks. This only says that the question can have a yes.
 */
internal object MailRows {
    private val mail = Regex("""(?<!voice)mail|\.gm(?:\.lite)?$|outlook""")
    private val forward = Regex("""\bforward\b""")

    fun known(page: Seen, row: Row, act: String): Boolean {
        if (act != "click" && act != "hold" || !mail.containsMatchIn(page.pack.lowercase())) return false
        if (row.kind != Kind.ROW || !row.enabled || row.web || row.secret || row.selected != null || row.url.isNotBlank()) return false
        // What could not be read may be a box for a message.
        if (page.partial || page.dialog != null || page.url.isNotBlank()) return false
        // “Forward to” and “Share with” show the same rows, and there a tap sends.
        if (Gate.plain(page.title).let { it.isNotEmpty() && it != Gate.plain(page.app) }) return false
        if (page.rows.any { it.kind.holdsText && !Gate.searches(it.label, it.hint) ||
                it.kind == Kind.TEXT && (forward.containsMatchIn(Gate.plain(it.label)) || Gate.grave(it.label, Tongue.ENGLISH)) }) return false
        val parts = Gate.title(row).split(",").filter { it.isNotBlank() }
        return parts.size >= 3 && Gate.dated(parts.last())
    }
}
