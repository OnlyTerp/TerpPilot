package terp.core

/** The same Undo button can also cancel a send. Keep the notice with the button. */
internal data class MailUndo(val button: Row, val notice: Row) {
    companion object {
        private val mail = Regex("""(?:^|\.)(?:mail|email|gmail|outlook|protonmail)(?:\.|$)""")
        private val packages = setOf("com.google.android.gm", "com.fsck.k9", "net.thunderbird.android")
        private val change = Regex("""(?i)\b(?:archived|deleted|moved|muted|snoozed|marked)\b""")
        private val sent = Regex("""(?i)\bsent\b""")

        fun inMail(pack: String) = pack in packages || mail.containsMatchIn(pack)

        fun find(page: Seen): MailUndo? {
            if (page.partial || !inMail(page.pack)) return null
            val button = page.rows.singleOrNull {
                it.kind == Kind.BUTTON && it.enabled && !it.web && !it.secret && it.name.equals("Undo", true)
            } ?: return null
            val index = page.rows.indexOf(button)
            val beside = listOfNotNull(page.rows.getOrNull(index - 1), page.rows.getOrNull(index + 1)).filter {
                it.kind == Kind.TEXT && !it.web && !it.secret &&
                    (it.box.area == 0L || button.box.area == 0L ||
                        it.box.top < button.box.bottom && button.box.top < it.box.bottom)
            }
            if (beside.any { sent.containsMatchIn(it.name) }) return null
            val notice = beside.singleOrNull { it.name.length <= 40 && change.containsMatchIn(it.name) } ?: return null
            return MailUndo(button, notice)
        }
    }
}
