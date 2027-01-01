package terp.core

/**
 * "Reply" and "Forward" in an open mail only open a draft, so a yes to them can be given. [Gate] asks all the same, and sending asks once more.
 * Beside a box for a message the same button could be the one that sends, and then nothing here counts.
 */
internal object MailReplies {
    private val mail = Regex("""\.gm$|mail|outlook|fsck\.k9|thunderbird""")
    private val names = setOf("reply", "reply all", "reply to all", "forward")

    private fun mails(pack: String) = pack.lowercase().let { mail.containsMatchIn(it) && "voicemail" !in it }

    fun opens(page: Seen, target: Row, act: String): Boolean {
        if (act != "click" || !mails(page.pack) || page.partial || page.hidden != 0 || page.dialog != null || page.url.isNotBlank()) return false
        if (target.kind != Kind.BUTTON || !target.enabled || target.web || target.url.isNotBlank() || target.label.trim().lowercase() !in names) return false
        // A second text on the button could say that it does something else.
        if (target.value.isNotBlank() || target.hint.isNotBlank() && !target.hint.trim().equals(target.label.trim(), true)) return false
        return page.rows.none { it.secret || it.kind.holdsText && !Gate.searches(it.label, it.hint) }
    }
}
