package terp.core

/** More ways in which a message says that it holds a sign-in code. Each one is plain enough to count beside a word such as "promo code" too. */
internal object CodeWords {
    private const val GAP = """[\s\u00a0-]"""

    // Languages that write it as one word. Something can stand in front of it, as in "sms-verificatiecode".
    private const val JOINED =
        """(?:verificatie|bevestigings|beveiligings|inlog)$GAP?codes?|""" +
            // Swedish, Danish and Norwegian.
            """(?:verifi(?:erings|serings|kations|kasjons)|bekr(?:ä|æ|ae|e)ftelses?|s(?:ä|ik)kerhe[dt]s|eng[åa]ngs|(?:inn?|på)loggn?ings)$GAP?kod(?:e[nrs]?|erna|erne|ene|s)?"""

    // Many text messages leave the accents out.
    private const val APART =
        """kod(?:u|em|zie|y|ów|om|ami|ach)?$GAP+(?:weryfikacyjn\p{L}+|autoryzacyjn\p{L}+|potwierdzaj[aą]c\p{L}+|bezpiecze[nń]stwa)|""" +
            """(?:do[gğ]rulama|onay|g[uü]venl[iİ]k|g[iİ]r[iİ][sş])$GAP+kod\p{L}*|""" +
            """код(?:у|ом|и|ів|ами|ах|і)?$GAP+(?:підтвердження|перевірки|верифікації|безпеки)|""" +
            """kode$GAP+(?:verifikasi|konfirmasi|keamanan|otentikasi|autentikasi)\p{L}*|""" +
            """m[aã]$GAP+(?:x[aá]c$GAP+(?:minh|th[uự]c|nh[aậ]n)|b[aả]o$GAP+m[aậ]t)"""

    // Turkish "your code", unless the word before it says that it is a postcode, a discount or the like.
    private const val YOURS = """(?<!(?:posta|alan|[uü]lke|promosyon|[iİ]nd[iİ]r[iİ]m|kampanya|kupon|hed[iİ]ye|rezervasyon|hata|[uü]r[uü]n)$GAP)kodunuz\p{L}*"""

    private const val ENGLISH = """(?:use|enter)$GAP+(?:(?:the$GAP+)?code$GAP+)?(?:\d{3}[ \u00a0-]\d{3}|\d{4,10}|[A-Z]-\d{4,8})$GAP+to$GAP+(?:sign$GAP?in(?:to)?|log$GAP?in(?:to)?|verify)"""

    // Hindi joins its endings with marks that are no letters, so nothing is asked of what follows.
    private val words = Regex("""(?:$JOINED|(?<!\p{L})(?:$APART|$YOURS|$ENGLISH))(?!\p{L})|(?:सत्यापन|पुष्टिकरण|सुरक्षा)$GAP+कोड""", RegexOption.IGNORE_CASE)

    fun about(text: String) = words.containsMatchIn(text)
}
