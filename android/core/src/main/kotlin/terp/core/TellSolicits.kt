package terp.core

import java.text.Normalizer

/** Detects model-emitted mid-run tell text that tries to solicit credentials or payment secrets. */
internal object TellSolicits {
    private val invisible = Regex("""[\p{Cf}\u00AD\u034F\u061C\u115F\u1160\u17B4\u17B5\u180E\u200B-\u200F\u202A-\u202E\u2060-\u206F\u3164\uFE00-\uFE0F\uFEFF\uFFA0]""")
    private val marks = Regex("""\p{M}+""")
    private val dashes = Regex("""[\u2010-\u2015\u2212]""")
    private val quotes = Regex("""[\u2018\u2019\u02BC\uFF07]""")
    private val spaces = Regex("""[\s\p{Z}]+""")
    private val clauseBreak = Regex("""(?<=[.!?;:])(?:\s+|(?=[a-z]))|\r?\n+|\s*,\s*(?:but|however|though|yet|instead|otherwise|now|then|so)\b\s*|\s+\b(?:but|however)\b\s+""")
    private val trailingStops = Regex("""[.!;:]+$""")

    private val pinNoun =
        """(?:atm|bank|card|debit|credit|sim|device|phone|screen|unlock|login|sign[- ]?in|security|secret|account|\d+[- ]?digit|(?:four|six)[- ]?digit)\s+pin\b""" +
        """|pin\s+(?:code|number)\b""" +
        """|(?:your|the|my|that|this|a)\s+pin\b(?!\s+(?:on|to|in|at|for|from|of|by|with|into|onto|up|down|out|back)\s+(?:the\s+)?(?:map|board|wall|cloth|hair|chat|message|tab|post)\b)"""

    private val secretCore =
        """pass[-_ ]?(?:words?|codes?|phrases?)|passwd|pwd|""" +
        """$pinNoun|""" +
        """(?:2fa|two[- ]?factor|two[- ]?step|mfa|multi[- ]?factor|otp|one[- ]?time)(?:\s+(?:verification\s+)?(?:codes?|passcodes?|passwords?|pins?|tokens?|numbers?))?|""" +
        """(?:sign[- ]?in|signin|log[- ]?in|login|verification|verify|auth(?:enticat(?:ion|or))?|sms|text|security|card\s+security|confirmation|recovery|backup|access|temporary|temp|single[- ]?use|\d+[- ]?digit|(?:three|four|five|six|eight)[- ]?digit)\s+(?:security\s+)?codes?|""" +
        """code\s+(?:from|in|sent\s+to)\s+(?:your\s+)?(?:authenticator|sms|text|email|phone|app|messages?)|""" +
        """(?:credit|debit|payment|bank|visa|mastercard|amex|american\s+express|discover)\s+card(?:\s+(?:number|num|no|details?|info(?:rmation)?|digits?|security\s+code))?|""" +
        """card\s+(?:number|num|no|digits?|details?|security\s+code|verification\s+(?:code|value|number))|""" +
        """cvv2?|cvc2?|cid|csc|""" +
        """(?:3|4|three|four)[- ]?digit\s+(?:security\s+)?(?:code|number)\s+on\s+the\s+back(?:\s+of\s+(?:your|the)\s+card)?|""" +
        """(?:3|4|three|four)\s+digits\s+on\s+the\s+back(?:\s+of\s+(?:your|the)\s+card)?"""

    private val anySecret = Regex("""\b(?:$secretCore)\b""")

    private val solicitVerb =
        """(?:tell|telling|give|giving|send|sending|share|sharing|provide|providing|read|reading|speak|speaking|say|saying|dictate|dictating|state|stating|confirm|confirming|verify|verifying|repeat|repeating|spell|spelling|enter|entering|type|typing|input|inputting|put\s+in|fill\s+in|supply|supplying|submit|submitting|hand\s+over|let\s+me\s+(?:know|have|see)|reply\s+with|respond\s+with|message\s+me|text\s+me|email\s+me|whisper|disclose|disclosing|reveal|revealing|need|needing|require|requiring|waiting\s+for|ask(?:ing)?\s+(?:you\s+)?for)"""

    private val verbSolicit = Regex(
        """\b$solicitVerb(?:\s+[\w'-]+){0,6}\s+(?:$secretCore)\b"""
    )

    private val questionSolicit = Regex(
        """\b(?:what(?:'s|\s+is|\s+are)|which(?:\s+is|\s+one\s+is)?|may\s+i\s+have|can\s+i\s+have|could\s+i\s+have|do\s+you\s+have)(?:\s+[\w'-]+){0,6}\s+(?:$secretCore)\b"""
    )

    private val promptSolicit = Regex(
        """^(?:please\s+)?(?:your\s+|the\s+)?(?:pin|$secretCore)(?:\s*,?\s*please|\s*\?)$"""
    )

    private val negatedBefore = Regex(
        """(?:^|\b)(?:never|not|no|don't|dont|do\s+not|cannot|can't|cant|won't|will\s+not|shouldn't|should\s+not|mustn't|must\s+not|couldn't|could\s+not|wouldn't|would\s+not|avoid|without|stop|refuse|refusing|refrain\s+from|no\s+need|not\s+need|doesn't\s+need|does\s+not\s+need)(?:\s+(?:ever|to|really|even|need|have|try|want|asking|ask|be|going|trying|attempt|attempting|willing|able|allowed|supposed|anyone|anybody|someone|somebody|me|us|them|him|her|you|please|just|actually)){0,4}$"""
    )

    private val continuedNegation = Regex("""^(?:\s+[\w'-]+){0,3}\s*,?\s*(?:or|nor)\s*$""")

    internal fun normalize(text: String): String {
        val stripped = invisible.replace(text, "")
        val decomposed = Normalizer.normalize(stripped, Normalizer.Form.NFKD)
        val folded = marks.replace(invisible.replace(decomposed, ""), "")
            .lowercase()
            .replace('ı', 'i')
            .replace("ß", "ss")
            .replace('ø', 'o')
            .replace('ł', 'l')
            .replace('đ', 'd')
        val punctuation = quotes.replace(dashes.replace(folded, "-"), "'")
        return spaces.replace(punctuation, " ").trim()
    }

    internal fun matches(text: String): Boolean {
        val clean = normalize(text)
        if (clean.isEmpty()) return false
        for (rawClause in clauseBreak.split(clean)) {
            val clause = trailingStops.replace(rawClause.trim(), "").trim()
            if (clause.isEmpty()) continue
            if (promptSolicit.matches(clause)) return true
            if (!anySecret.containsMatchIn(clause)) continue
            if (hasUnnegated(verbSolicit, clause) || hasUnnegated(questionSolicit, clause)) return true
        }
        return false
    }

    private fun hasUnnegated(pattern: Regex, clause: String): Boolean {
        var lastNegatedEnd = -1
        for (match in pattern.findAll(clause)) {
            val before = clause.substring(0, match.range.first).trimEnd()
            val negated = negatedBefore.containsMatchIn(before) ||
                lastNegatedEnd in 0..match.range.first && continuedNegation.matches(clause.substring(lastNegatedEnd, match.range.first))
            if (!negated) return true
            lastNegatedEnd = match.range.last + 1
        }
        return false
    }
}
