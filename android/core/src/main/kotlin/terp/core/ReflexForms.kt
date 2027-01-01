package terp.core

/** Fill a draft or a box only when both the destination and the literal text are explicit. */
internal object ReflexForms {
    private const val SEP = """[ \u00A0\u2009\u202F.–-]"""
    private const val AREA = """(?:\+?[1-9][0-9]{0,2}$SEP?)?\([0-9]{2,4}\)$SEP?"""
    const val NUMBER = """((?:$AREA|\+?)[0-9]{1,15}(?:$SEP[0-9]{1,15}){0,14})"""
    private val formattedNumber = Regex(NUMBER)
    private const val PAD = "(?:the |my )?(?:dialler|dialer|dial ?pad)"
    private const val QUOTED = """("[^"“”]+"|“[^"“”]+”)"""
    private val enter = Regex("(?:put|enter|type) $NUMBER (?:in|into) $PAD", RegexOption.IGNORE_CASE)
    private val open = Regex("(?:open|bring up) $PAD with $NUMBER", RegexOption.IGNORE_CASE)
    private val draft = Regex(
        "(?:draft|compose) +(?:a +(?:text(?: +message)?|message)|an +sms) +to +$NUMBER +saying[:,]? +$QUOTED(?:[.,]? +leave +it +unsent)?",
        RegexOption.IGNORE_CASE
    )
    private val chat = Regex("draft $QUOTED in this (?:chat|conversation)", RegexOption.IGNORE_CASE)
    private val box = Regex(
        "(?:put|type|enter) $QUOTED (?:in|into) (?:the )?(name|first name|last name|subject|message|title|city) (?:box|field)",
        RegexOption.IGNORE_CASE
    )
    private val name = Regex("(?i:put|type|enter) ([A-Z][a-z]{1,39}) (?i:(?:in|into) (?:the )?name (?:box|field))")
    private val reference = setOf(
        "It", "This", "That", "Me", "Mine", "Him", "Her", "Them", "There", "Here", "Nothing", "Something",
        "Myself", "Yourself", "You", "Yours", "His", "Hers", "Theirs", "Us", "Ours", "Someone", "Everyone",
        "Anything", "Whatever", "Whoever", "Somebody", "Anyone", "Anybody", "Everybody", "Nobody", "Blank", "Empty", "None", "Name", "First", "Last", "Same", "Instead", "Not", "No"
    )
    private const val LABEL = """[a-z0-9]+(?:[ -][a-z0-9]+){0,3}"""
    private val switch = Regex("(?:turn|switch) (on|off) ($LABEL)", RegexOption.IGNORE_CASE)
    private val switchAfter = Regex("(?:turn|switch) ($LABEL) (on|off)", RegexOption.IGNORE_CASE)
    private val excludedSwitch = setOf("phone", "device", "my phone", "my device", "this phone", "this device", "it", "this", "that", "on", "off")
    private val unclear = Regex("""\b(?:and|or|then|but|unless|if|not|never|when|after|before|until|later|tomorrow|instead|without)\b""", RegexOption.IGNORE_CASE)
    private val hidden = Regex("""[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]""")

    fun number(raw: String): String? {
        if (!formattedNumber.matches(raw) || raw.startsWith("+0")) return null
        val digits = raw.filter(Char::isDigit)
        if (digits.length !in 7..15) return null
        return if (raw.startsWith('+')) "+$digits" else digits
    }

    private fun literal(raw: String) = raw.drop(1).dropLast(1).takeUnless { it.isBlank() || hidden.containsMatchIn(it) }

    fun read(text: String, screen: Screen?): Step? {
        (enter.matchEntire(text) ?: open.matchEntire(text))?.let {
            return Step("do" to "dial", "number" to (number(it.groupValues[1]) ?: return null))
        }
        draft.matchEntire(text)?.let {
            val (to, body) = it.destructured
            return Step("do" to "message", "to" to (number(to) ?: return null), "text" to (literal(body) ?: return null))
        }
        if (screen == null || screen.closed != null || screen.partial || screen.dialog != null || screen.isBrowser) return null
        fun target(label: String, alternative: String = label) = screen.rows.singleOrNull {
            val name = it.label.ifBlank { it.hint }
            name.equals(label, true) || name.equals(alternative, true)
        }?.takeIf { it.enabled && !it.secret && !it.web }

        fun write(label: String, value: String): Step? {
            val field = target(label) ?: return null
            if (!field.kind.holdsText || field.value.isNotEmpty()) return null
            return Step("do" to "set", "id" to field.id, "value" to value)
        }

        chat.matchEntire(text)?.let {
            if (screen.rows.count { row -> row.kind.holdsText } != 1 || target("Send")?.kind != Kind.BUTTON) return null
            return write("Message", literal(it.groupValues[1]) ?: return null)
        }
        box.matchEntire(text)?.let {
            return write(it.groupValues[2], literal(it.groupValues[1]) ?: return null)
        }
        name.matchEntire(text)?.let {
            val value = it.groupValues[1]
            if (value in reference) return null
            return write("Name", value)
        }
        val toggle = switch.matchEntire(text)?.let { it.groupValues[1] to it.groupValues[2] }
            ?: switchAfter.matchEntire(text)?.let { it.groupValues[2] to it.groupValues[1] }
        toggle?.let { (state, label) ->
            // “Turn off phone” means the phone, not a switch of that name.
            val bare = label.lowercase().removePrefix("the ")
            if (unclear.containsMatchIn(label) || bare in excludedSwitch) return null
            val row = target(label, bare) ?: return null
            // Pilot checks this exact row, including its state, again before the press.
            val desired = state.equals("on", ignoreCase = true)
            if (row.kind != Kind.CHECKBOX || row.selected == null || row.selected == desired) return null
            return Step("do" to "click", "id" to row.id)
        }
        return null
    }
}
