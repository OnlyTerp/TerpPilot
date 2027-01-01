package terp.core

/** Finds the subject of the open mail, for the question before it is deleted. A subject can read like a button: "Update on your booking". */
internal object MailSubject {
    private val mail = Regex("""\.gm$|mail|outlook|fsck\.k9|thunderbird""")
    private val answers = ("reply|reply all|reply to all|forward|antworten|allen antworten|weiterleiten|répondre|répondre à tous|transférer|responder|responder a todos|reenviar|encaminhar|" +
        "rispondi|rispondi a tutti|inoltra|beantwoorden|allen beantwoorden|doorsturen|svara|svara alla|vidarebefordra|svar|svar alle|videresend|odpowiedz|odpowiedz wszystkim|przekaż|" +
        "yanıtla|tümünü yanıtla|yönlendir|ответить|ответить всем|переслать|відповісти|відповісти всім|переслати|trả lời|chuyển tiếp|返信|全員に返信|転送|답장|전체답장|전달|" +
        "回复|回覆|全部回复|全部回覆|转发|轉寄|الرد|رد|إعادة توجيه|जवाब दें|balas|teruskan").split('|').map(Gate::plain).toSet()
    private val answerCode = Regex("""\b(?:reply|forward)\b""")
    // The app's own name for the other lines above a message. One of them comes first when the subject has scrolled away.
    private val otherCode = Regex("""\b(?:sender|from|recipients?|to|date|body|snippet|address)\b""")

    /** A mail is open here, not a list of them: there is something to answer or forward it with. */
    fun open(page: Seen) = mail.containsMatchIn(page.pack.lowercase()) && page.rows.any(::answer)

    private fun answer(r: Row) = r.kind.pressable && !r.secret &&
        (Gate.plain(Gate.title(r)).trim(' ', '.', '…') in answers || answerCode.containsMatchIn(Gate.code(r)))

    /** The first text below the bar at the top, in full. Nothing if another line could be taken for it: no name is better than a wrong one. */
    fun of(page: Seen): String {
        // An icon can be without a name and still be the end of the bar, or "Reply".
        val placed = page.rows.filter { !it.secret && it.box.area > 0 && (it.kind.pressable || Gate.title(it).isNotBlank()) }
        val native = placed.filter { !it.web }
        val low = native.filter { it.box.height <= page.height / 6 }
        val top = low.minByOrNull { it.box.top }?.box ?: return ""
        if (top.top > page.height / 5) return ""
        // A bar begins and ends with a button. A subject with a star beside it does not.
        val bar = low.filter { it.box.y in top.top..top.bottom }.sortedBy { it.box.x }
        if (bar.first().kind != Kind.BUTTON || bar.last().kind != Kind.BUTTON) return ""
        val below = native.filter { it !in bar }
        val first = below.filter { it.kind == Kind.TEXT }.minWithOrNull(compareBy({ it.box.top }, { it.box.left })) ?: return ""
        val code = Gate.code(first)
        if (first.box.top < bar.maxOf { it.box.bottom } || "subject" !in code && otherCode.containsMatchIn(code)) return ""
        // What stands beside or under the message, or beside "Reply", is the sender or the message itself.
        val ends = placed.filter { it.web } + below.filter(::answer)
        // The subject itself can be something to press. Then the first text is not it.
        val before = below.filter { (it.kind == Kind.ROW || it.kind == Kind.LINK || it.kind == Kind.OTHER) && Gate.title(it).isNotBlank() }
        if (ends.any { it.box.top <= first.box.y } || before.any { it.box.y < first.box.top }) return ""
        return Gate.title(first)
    }
}
