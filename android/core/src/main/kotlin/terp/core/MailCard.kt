package terp.core

private val mailPackage = Regex("""(?:^|\.)(?:gm|gmail|mail|email|outlook|protonmail)(?:\.|$)""", RegexOption.IGNORE_CASE)

/** Only the selected mail's label and exact repeats of it on the card. Never edit a draft. */
internal class MailCard(pack: String, rows: List<Row>) {
    private val labels = if (!mailPackage.containsMatchIn(pack)) emptyMap() else rows
        .filter { it.selected == true && !it.secret && !it.kind.holdsText && it.kind != Kind.TAB && containsSecret(it.label) }
        .associate { row ->
            row.label to row.label.split(',').map { it.trim() }
                .filter { it.isNotEmpty() && !containsSecret(it) }.joinToString(", ")
        }

    val missing get() = labels.values.any { it.isEmpty() }
    fun label(text: String) = labels[text] ?: text
}
