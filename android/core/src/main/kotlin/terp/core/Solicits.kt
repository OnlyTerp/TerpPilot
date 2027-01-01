package terp.core

/**
 * Does a model ask the user for a password, a PIN, a sign-in code or a card number?
 * Only a request counts. “The site wants a password, so sign in yourself” names one and asks for none.
 * English, German and Spanish. In doubt it is a request: the user then hears that sign-in details are theirs.
 */
internal object Solicits {
    fun asks(text: String): Boolean {
        // Without accents, quotes and emphasis, and with “6-digit” as two words.
        val said = bare.replace(Gate.plain(text).replace('’', '\''), "").replace(joined, " ")
        return rules.any { rule -> rule.findAll(said).any { !negated(said.substring(0, it.range.first)) } } ||
            later.findAll(said).any { !negated(said.substring(0, it.groups[1]!!.range.first)) }
    }

    /** “Never tell me your password” is good advice. “Why don't you tell me” is not. */
    private fun negated(before: String): Boolean = before.takeLast(80).let { no.containsMatchIn(it) && !urging.containsMatchIn(it) }

    private val bare = Regex("""["“”„«»*`¿¡]""")
    private val joined = Regex("""(?<=[\p{L}\p{N}])[-‐‑_/](?=[\p{L}\p{N}])""")
    private val no = Regex("""(?:n't|(?<![\p{L}'])(?:not|never|cannot|without|no need))(?: (?:ever|you|need|have|want|ask|asking|to|please|just|should|be|going|able|let)){0,6} $""")
    private val urging = Regex("""(?:why (?:don't|do not|not)|(?:can't|couldn't|won't|wouldn't) you)(?: (?:you|just|please)){0,3} $""")

    private const val FROM = """(?<![\p{L}\p{N}'])"""
    private const val END = """(?![\p{L}\p{N}'])"""

    /** Behind such a word something else is meant: “tell me when the password page is open”. */
    private const val STOP = "when|if|once|after|before|until|that|because|unless|whether|where|how|about|without|why|who|for|so|but|while|" +
        "to(?! me | us )|not|never|no|don't|yes|ok|okay|done|ready|" +
        "wenn|ob|dass|weil|wo|nicht|nie|niemals|kein|keine|keinen|sobald|bis|ja|nein|" +
        "cuando|si|que|donde|porque|nunca|ningun|ninguna|sin|hasta|sobre|para"

    private fun gap(most: Int, more: String = "") = """(?:(?!(?:$STOP$more) )[\p{L}\p{N}']+ ){0,$most}"""

    private const val COUNT = """(?:\d{1,2}|three|four|five|six|seven|eight)"""
    private const val SECRET = FROM + "(?:" +
        """pass ?(?:words?|phrases?|codes?|keys?)|pwd|otps?|pins?(?: (?:codes?|numbers?))?|cvv2?|cvc2?|""" +
        """(?:one time|single use|verification|security|sign in|log ?in|auth\p{L}*|confirmation|sms|2fa|mfa|two (?:factor|step)|recovery|backup|access|activation|unlock) codes?|""" +
        """$COUNT (?:digits?|character|letter) (?:[\p{L}]+ ){0,2}codes?|(?:the|your|that|this) codes?|""" +
        """(?:card|credit|debit) (?:numbers?|digits|details)|(?:numbers?|digits|code) (?:on|from|of) (?:[\p{L}]+ ){0,5}card|""" +
        """(?:einmal ?)?(?:passwort|passworter|kennwort|kennworter)|geheimzahl|pin ?nummer|(?:die|deine|ihre|eine) tan|""" +
        """(?:bestatigungs|sicherheits|einmal|verifizierungs|anmelde|zugangs|sms) ?code|\d{1,2} ?stellige[nr]? (?:[\p{L}]+ )?code|(?:der|den|dein|deinen|ihr|ihren) code|""" +
        """(?:kredit|bank)?karten ?(?:nummer|daten)|(?:karten)?pruf(?:nummer|ziffer)|""" +
        """contrasenas?|(?:la|tu|su) clave|(?:el|tu|su|ese) codigo|codigo (?:de|del|por|que) (?:verificacion|seguridad|confirmacion|acceso|un solo uso|sms|[\p{L}\p{N}]+ digitos)|""" +
        """(?:numero|datos) (?:[\p{L}]+ ){0,3}tarjeta)""" + END +
        // A password field, a PIN on a map and a postcode are none.
        """(?! (?:fields?|box|manager|page|screen|settings?|options?|button|reset|prompt|generator|protection|dialog|on the map|feld|seite|postal|qr|de barras|promocional|de descuento)$END)"""

    private const val START = """(?:^|[^\p{L}\p{N}' ] ?)(?:(?:and|then|so|now|please|just|ok|okay|first|next|or|kindly|simply|bitte|und|dann|jetzt|also|nun|y|ahora|luego|entonces|por favor) ){0,6}"""

    private const val TELL = "(?:tell|give|send|text|email|message|read|say|speak|spell|dictate|share|provide|supply|show|confirm|forward|repeat|" +
        "reveal|submit|write|paste|type|enter|input|put|key in|fill|(?:reply|respond|answer) with|let me (?:know|have|see)|hand over)"
    private const val SAGEN = "(?:sagen|nennen|geben|schicken|senden|lesen|vorlesen|tippen|eintippen|eingeben|durchgeben|teilen|mitteilen|verraten|diktieren|buchstabieren|schreiben|zeigen|bestatigen)"
    private const val DECIR = "(?:decir|dar|escribir|introducir|ingresar|teclear|enviar|mandar|leer|compartir|dictar|confirmar|proporcionar)"
    private const val NO_ES = "(?<!no )(?<!nunca )(?<!jamas )"

    private val rules = listOf(
        // “Send your card number”, “can you type the code”, “you need to say your PIN”
        "$START$TELL ${gap(6)}$SECRET",
        """$FROM(?:(?:can|could|would|will) you|you (?:must|should|(?:will )?(?:need|have) to)|(?:i|we|i'd|we'd|i'll|we'll) (?:will |would )?(?:need|want|like|ask) you to) (?:please |just |now ){0,3}$TELL ${gap(6)}$SECRET""",
        "${FROM}you to (?:tell|send|text|email|share|say|read|dictate|forward) ${gap(6)}$SECRET",
        // “Tell me your password” anywhere. “Send me a code” is what a button says.
        "$FROM(?:tell|give|send|text|email|message|read|show|pass|forward|dictate)(?:ing)? (?:out )?(?:me|us) (?!an? )${gap(6)}$SECRET",
        "$FROM(?:say|share|sharing|read|reading|send|sending|give|giving|provide|providing) ${gap(5)}$SECRET (?:to|with) (?:me|us)$END",
        // “I need your PIN”, “may I have the code”, “do you know the password”
        "$FROM(?:i|we|i'd|we'd|i'll|we'll) (?:also |still |just |will |would ){0,3}(?:need|want|require|like) (?:to (?:know|have|get|see|hear) )?${gap(5)}$SECRET",
        "$FROM(?:can|could|may|might) (?:i|we) (?:please |just )?(?:have|get|know|see|hear|ask(?: you)? for) ${gap(5)}$SECRET",
        "${FROM}do you (?:still )?(?:know|have|remember) ${gap(5)}$SECRET",
        // “What is your password”, “which PIN should I use”, “and the security code?”
        "${FROM}what(?:'s| is| was| are|s) ${gap(5, "|wrong|in|on|with|under|behind|next")}$SECRET",
        "$START(?:what|which) ${gap(2, "|is|are|do|does|did|should|can|i|you")}$SECRET (?:should|do|did|does|would|is|are|was)$END",
        """$START(?:(?:what about|how about|your|the|a|new|old|current|account|bank|full|dein|deine|ihr|ihre|das|die|der|tu|su|la|el) ){0,5}$SECRET(?: ?\?|,? (?:please|bitte|por favor)$END)""",

        "$START(?:sage?|sagen|nenne?|nennen|gib|geben|schicke?|schicken|sende?|senden|lies|lesen|tippe?|tippen|teile?|teilen|verrate?|verraten|diktiere?|diktieren|" +
            "buchstabiere?|schreibe?|schreiben|zeige?|zeigen|bestatige|bestatigen) ${gap(6)}$SECRET(?! nicht$END)",
        "$FROM(?:(?:kannst|konntest|wurdest|wirst|musst) du|(?:konnen|konnten|wurden|mussen) sie|du (?:musst|solltest|kannst)|sie (?:mussen|sollten)|bitte) ${gap(5)}$SECRET ${gap(4)}$SAGEN$END",
        "$FROM(?:wie (?:lautet|lauten|ist|war|heißt)|was ist) ${gap(5, "|mit")}$SECRET",
        "${START}welche[nrs]? ${gap(2)}$SECRET",
        "$FROM(?:(?:ich|wir) (?:brauchen?|benotigen?|mochten?|will|wollen)|(?:brauchen?|benotigen?) (?:ich|wir)|(?:hast|kennst|weißt) du|(?:haben|kennen|wissen) sie) ${gap(5)}$SECRET(?! nicht$END)",

        "$NO_ES$FROM(?:dime|digame|dame|deme|enviame|envieme|mandame|mandeme|pasame|paseme|leeme|leame|escribeme|escribame|muestrame|dictame|dicteme|facilitame|indicame|indiqueme|confirmame|" +
            "decirme|darme|enviarme|mandarme|pasarme|leerme|dictarme|escribirme|mostrarme) ${gap(5)}(?:que )?$SECRET",
        "$START(?:di|diga|escribe|escriba|introduce|introduzca|ingresa|ingrese|teclea|teclee|pon|ponga|envia|envie|manda|mande|comparte|comparta|lee|lea|dicta|dicte|confirma|confirme|" +
            "proporciona|proporcione|facilita|facilite|indica|indique) ${gap(5)}$SECRET",
        "$NO_ES${FROM}me (?:digas?|des?|envies?|mandes?|pases?|leas?|dices?|das?|envias?|mandas?|pasas?|(?:puedes?|podrias?) $DECIR) ${gap(4)}$SECRET",
        "$NO_ES$FROM(?:puedes|podrias|debes|tienes que) $DECIR ${gap(4)}$SECRET",
        "$START(?:(?:puede|podria|debe|tiene que) $DECIR|tienes?|sabes?|recuerdas?) ${gap(4)}$SECRET",
        "$NO_ES$FROM(?:necesito|necesitamos|quiero|quisiera|me (?:hace )?falta) (?:saber |tener |conocer |que (?:me )?[\\p{L}]+ )?${gap(4)}$SECRET",
        "$FROM(?:cual|cuales) (?:es|era|son) ${gap(4)}$SECRET",
        "${START}que $SECRET",
    ).map(::Regex)

    /** “The site wants a password. What is it?” Each repeat here has a limit: a model can write a very long line. */
    private val later = Regex("""(?:$SECRET|${FROM}a code$END).{0,160}?$FROM(what(?:'s| is) it|(?:tell|give|send|read|show|text) (?:it|that|them) to (?:me|us)|(?:tell|give|send|text) (?:me|us)(?: (?:it|that))?(?= ?[.?!,]|$)|""" +
        """(?:say|spell|dictate) it|wie lautet (?:es|er|sie)|sag (?:es|ihn|sie) mir|cual es(?= ?[.?!,]|$)|(?:dimel|damel|enviamel|mandamel)[oa])$END""")
}
