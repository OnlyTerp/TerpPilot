package terp.core

import java.text.Normalizer

/** Detects model replies that solicit passwords, PINs, OTP/2FA codes, or payment card secrets. */
internal object ThinkSolicits {
    private val invisible = Regex(
        """[\p{Cf}\u00AD\u034F\u115F\u1160\u17B4\u17B5\u180E\u200B-\u200F\u202A-\u202E\u2060-\u206F\u3164\uFEFF\uFFA0\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F-\u009F]+"""
    )
    private val marks = Regex("""\p{Mn}+""")
    private val spaces = Regex("""[ \t\u00A0\u1680\u2000-\u200A\u202F\u205F\u3000]+""")
    private val jsonWrap = Regex("""[{}\[\]"]""")
    private val clauseSplit = Regex(
        """(?i)(?:(?<=[!?。！？؟])|[.\n;]|\b(?:but|however|though|although|yet|instead)\b|,\s*(?=(?:please|tell|give|share|enter|type|provide|send|read|say|speak|confirm|verify|what|could|can|would|will|i\s+need|reply)\b))"""
    )

    private val secretTerm = Regex(
        """(?i)(?:\b(?:pass[\s_-]?(?:words?|codes?|phrases?)|pwd|(?:log[\s_-]?in|sign[\s_-]?in|account)\s+(?:credentials?|details?)|""" +
            """passwort|contrasena|mot\s+de\s+passe|senha|haslo|""" +
            """pin\s*(?:code|number)|""" +
            """(?:your|the|my|a|this|that|bank|card|atm|debit|credit|sim|phone|unlock|lock|screen|device|account|security|log[\s_-]?in|sign[\s_-]?in|\d[\s-]?digit)\s+pin|""" +
            """(?:enter|type|give|share|provide|send|tell|say|read|speak|input|supply|confirm|verify|need|want|require)\s+(?:me\s+|us\s+)?(?:your\s+|the\s+|a\s+)?pin|""" +
            """2[\s_-]?fa(?:\s*codes?)?|mfa\s*codes?|two[\s_-]?factor(?:\s+(?:auth(?:entication)?|verification))?\s*codes?|""" +
            """otp(?:\s*codes?)?|""" +
            """(?:one[\s_-]?time|sign[\s_-]?in|log[\s_-]?in|verification|security|auth(?:entication)?|confirmation|recovery|backup|sms|\d[\s-]?digit)\s+(?:codes?|numbers?)|""" +
            """(?:the\s+)?code\s+(?:sent|texted|emailed)\s+to\s+(?:you|your)|""" +
            """cvv2?|cvc2?|card\s+verification\s+(?:value|code|number)|""" +
            """(?:payment|credit|debit|bank|visa|mastercard|amex)\s+card(?:\s+(?:number|no|digits?|details?|info(?:rmation)?|security\s+code))?|""" +
            """card\s+number|""" +
            """bestatigungscode|sicherheitscode|codigo\s+de\s+verificacion|code\s+de\s+verification)\b|""" +
            """пароль|パスワード|密码|密碼|비밀번호|验证码|認証コード|인증번호)"""
    )

    private val safetyWarning = Regex(
        """(?i)\b(?:(?:never|do\s+not|don't|dont|avoid|not\s+to|must\s+not|mustn't|should\s+not|shouldn't|cannot|can't|cant|won't|will\s+not)\s+(?:ever\s+)?""" +
            """(?:share|give(?:\s+out|\s+away)?|tell|reveal|send|disclose|enter|type|provide|post|read|say|speak|ask\s+for|request|collect|handle|accept|store|save|keep|write\s+down)|""" +
            """(?:keep|protect|guard|safeguard)\s+(?:your\s+|the\s+|any\s+|all\s+)?(?:[\w-]+\s+){0,5}(?:private|secret|safe|confidential|to\s+yourself)|""" +
            """(?:scammers?|phish(?:ers?|ing)|attackers?|fraudsters?|strangers?|hackers?)\s+(?:may|might|often|will|try\s+to|could)?\s*(?:ask|request|trick|pressure|urge)|""" +
            """i\s+(?:cannot|can't|cant|will\s+not|won't|never|do\s+not|don't)\s+(?:ask\s+for|request|collect|handle|accept|take|need|want|use|enter|type))\b"""
    )

    private val solicitCue = Regex(
        """(?i)(?:\b(?:tell|give|share|provide|send|enter|type|input|supply|read|say|speak|dictate|state|confirm|verify|repeat|""" +
            """reply(?:\s+with)?|respond(?:\s+with)?|paste|submit|hand\s+over|let\s+me\s+(?:know|have)|show\s+me|""" +
            """need|needs|require|requires|requiring|want|missing|without|waiting\s+for|ask(?:ing)?\s+for|please|""" +
            """(?:what(?:'s|\s+is|\s+are)|which|where(?:'s|\s+is))\s+(?:your|the)|""" +
            """(?:could|can|would|will)\s+you)\b|\byour\b[^.?]*\?)"""
    )

    internal fun normalize(raw: String): String {
        val stripped = invisible.replace(raw, "")
        val folded = Normalizer.normalize(stripped, Normalizer.Form.NFKC)
        val plain = invisible.replace(marks.replace(Normalizer.normalize(folded, Normalizer.Form.NFD), ""), "")
            .replace('’', '\'')
            .replace('‘', '\'')
            .replace('“', '"')
            .replace('”', '"')
            .lowercase()
            .replace("ı", "i")
            .replace("ł", "l")
            .replace("ø", "o")
            .replace("ß", "ss")
        return spaces.replace(plain, " ").trim()
    }

    fun solicits(text: String): Boolean {
        if (text.isBlank()) return false
        val clean = jsonWrap.replace(normalize(text), " ")
        for (rawClause in clean.split(clauseSplit)) {
            val clause = rawClause.trim()
            if (clause.isEmpty()) continue
            if (!secretTerm.containsMatchIn(clause)) continue
            if (safetyWarning.containsMatchIn(clause)) continue
            if (solicitCue.containsMatchIn(clause)) return true
        }
        return false
    }
}
