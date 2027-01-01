package terp.core

/** A folder name can open a folder or file a message. Only the picker names a destination. */
internal object MailFolders {
    private val mail = Regex("""(?:^|\.)(?:gm|gmail|mail|email|email\.provider|outlook|protonmail|k9|thunderbird)$""")
    private val folders = setOf("Trash", "Bin", "Archive")
    private val destinations = folders + setOf("Spam", "Junk")
    private val siblings = setOf("Inbox", "Sent", "Drafts", "Starred", "Spam")
    private val headings = setOf("Move to", "Move to folder")

    private fun native(row: Row) = row.kind == Kind.ROW && !row.web && !row.secret && row.url.isBlank()

    fun destination(pack: String, title: String, dialog: List<String>?, row: Row): String? {
        if (!native(row) || row.label !in destinations || !mail.containsMatchIn(pack)) return null
        return dialog?.firstOrNull()?.takeIf { it in headings } ?: title.takeIf { it in headings }
    }

    fun opens(pack: String, title: String, dialog: List<String>?, rows: List<Row>, row: Row): Boolean {
        if (!native(row) || row.label !in folders || !mail.containsMatchIn(pack) || dialog != null || title in headings) return false
        return rows.asSequence().filter { it.id != row.id && native(it) && it.label in siblings }
            .map { it.label }.distinct().take(2).count() == 2
    }

    fun review(asked: Asked, page: Seen, row: Row): Asked? {
        if (row.label !in destinations || !native(row) || !row.enabled || row.holds || row.value.isNotBlank() ||
            row.hint.isNotBlank() && row.hint != row.label || page.partial || page.hidden != 0 ||
            page.url.isNotBlank() || page.app.isBlank() || asked.forever || asked.total != null ||
            asked.to.isNotEmpty() || asked.boxes.isNotEmpty() || asked.body.isNotEmpty() ||
            page.rows.any { it.secret || it.id != row.id && it.kind == Kind.ROW && it.label == row.label }) return null
        val heading = destination(page.pack, page.title, page.dialog, row)
        if (heading != null) return if (heading in asked.says) asked else asked.copy(says = listOf(heading) + asked.says)
        return asked.takeIf { opens(page.pack, page.title, page.dialog, page.rows, row) }
    }
}
