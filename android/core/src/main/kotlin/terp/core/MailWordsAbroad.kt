package terp.core

/**
 * Whole-name spam, block, archive, forward and unsubscribe buttons in other languages, in mail apps only.
 * Keeping them scoped to mail packages avoids false positives on generic words or folder labels.
 */
internal object MailWordsAbroad {
    enum class Action { SPAM, BLOCK, ARCHIVE, FORWARD, UNSUBSCRIBE }

    data class Entry(val language: String, val label: String, val action: Action) {
        val folded: String = Gate.plain(label)
    }

    val entries: List<Entry> = listOf(
        // Spam
        Entry("de", "Spam melden", Action.SPAM),
        Entry("fr", "Signaler comme spam", Action.SPAM),
        Entry("es", "Marcar como spam", Action.SPAM),
        Entry("pt", "Denunciar spam", Action.SPAM),
        Entry("it", "Segnala come spam", Action.SPAM),
        Entry("nl", "Markeren als spam", Action.SPAM),
        Entry("pl", "Zgłoś spam", Action.SPAM),
        Entry("sv", "Rapportera skräppost", Action.SPAM),
        Entry("tr", "Spam bildir", Action.SPAM),
        Entry("ru", "В спам", Action.SPAM),
        Entry("ja", "迷惑メールを報告", Action.SPAM),
        Entry("ko", "스팸 신고", Action.SPAM),
        Entry("zh", "举报垃圾邮件", Action.SPAM),
        Entry("id", "Laporkan spam", Action.SPAM),
        Entry("vi", "Báo cáo thư rác", Action.SPAM),
        // Block
        Entry("de", "Blockieren", Action.BLOCK),
        Entry("fr", "Bloquer", Action.BLOCK),
        Entry("es", "Bloquear", Action.BLOCK),
        Entry("pt", "Bloquear", Action.BLOCK),
        Entry("it", "Blocca", Action.BLOCK),
        Entry("nl", "Blokkeren", Action.BLOCK),
        Entry("pl", "Zablokuj", Action.BLOCK),
        Entry("sv", "Blockera", Action.BLOCK),
        Entry("tr", "Engelle", Action.BLOCK),
        Entry("ru", "Заблокировать", Action.BLOCK),
        Entry("ko", "차단", Action.BLOCK),
        Entry("zh", "屏蔽", Action.BLOCK),
        Entry("id", "Blokir", Action.BLOCK),
        Entry("vi", "Chặn", Action.BLOCK),
        // Archive
        Entry("da", "Arkivér", Action.ARCHIVE),
        Entry("no", "Arkiver", Action.ARCHIVE),
        Entry("uk", "Архівувати", Action.ARCHIVE),
        Entry("ru", "В архив", Action.ARCHIVE),
        Entry("hi", "संग्रहित करें", Action.ARCHIVE),
        Entry("id", "Arsipkan", Action.ARCHIVE),
        Entry("vi", "Lưu trữ", Action.ARCHIVE),
        // Forward
        Entry("de", "Weiterleiten", Action.FORWARD),
        Entry("es", "Reenviar", Action.FORWARD),
        Entry("pt", "Encaminhar", Action.FORWARD),
        Entry("it", "Inoltra", Action.FORWARD),
        Entry("tr", "Yönlendir", Action.FORWARD),
        Entry("ja", "転送", Action.FORWARD),
        Entry("ko", "전달", Action.FORWARD),
        // Unsubscribe
        Entry("es", "Anular suscripción", Action.UNSUBSCRIBE),
    )

    private val byFolded: Map<String, Action> = entries.associate { it.folded to it.action }

    private val mailPackage = Regex(
        """(?:^|\.)(?:(?!voicemail\b)[a-z0-9_-]*mail[a-z0-9_-]*|gm(?:\.lite)?|outlook|k9|thunderbird|tutanota)(?:\.|$)|""" +
            """^com\.readdle\.spark(?:\.|$)|^com\.google\.android\.apps\.inbox$"""
    )

    private val bareNumber = Regex("""^\d{1,5}$""")
    private val subjectCode = Regex("""\bsubject\b""")
    private val subjectLine = Regex(
        """(?i)^(?:subject|betreff|objet|asunto|assunto|oggetto|onderwerp|temat|ämne|amne|emne|konu|тема|件名|제목|主题|主旨|विषय|subjek|chủ đề|chu de)\s*[:：]\s*(.*\S)\s*$"""
    )
    private val selectionCountCode = Regex("""\b(?:selection|selected|cab|action mode) (?:count|title)\b""")
    private val hindiSelected = Regex.escape(Gate.plain("चुने गए"))
    private val vietnameseSelected = Regex.escape(Gate.plain("đã chọn"))
    private val selectionCountText = Regex(
        """(?i)^(?:(\d{1,5})\s*(?:items?|messages?|emails?|mails?|conversations?|threads?)?\s*""" +
            """(?:selected|ausgewahlt|selectionnee?s?|seleccionad[oa]s?|selecionad[oa]s?|selezionat[oiae]|geselecteerd|""" +
            """zaznaczon\w*|valda|markerade|valgte?|markert|oge secildi|secildi|dipilih|件を?選択|개 선택됨?|$hindiSelected)|""" +
            """(?:selected|wybrano|выбрано|вибрано|已选择|已選擇|$vietnameseSelected)\s*:?\s*(\d{1,5})(?:\s*[项項])?)$"""
    )

    private val genericTitles = setOf(
        "mail", "email", "e-mail", "gmail", "outlook", "proton mail", "protonmail", "thunderbird", "k-9 mail", "spark",
        "inbox", "primary", "social", "promotions", "updates", "forums", "all mail", "all inboxes",
        "starred", "snoozed", "important", "sent", "scheduled", "outbox", "drafts", "draft", "spam", "junk", "trash", "bin", "archive", "archived",
        "posteingang", "gesendet", "entwürfe", "papierkorb", "archiv", "alle nachrichten",
        "boîte de réception", "envoyés", "brouillons", "corbeille", "courrier indésirable", "tous les messages",
        "bandeja de entrada", "enviados", "borradores", "papelera", "correo no deseado", "todos",
        "caixa de entrada", "rascunhos", "lixeira", "lixo", "arquivo",
        "posta in arrivo", "inviati", "bozze", "cestino", "archivio",
        "postvak in", "verzonden", "concepten", "prullenbak", "archief",
        "odebrane", "wysłane", "wersje robocze", "kosz",
        "inkorgen", "skickat", "utkast", "papperskorg",
        "indbakke", "innboks", "sendt", "kladder", "papirkurv", "arkiv",
        "gelen kutusu", "gönderilenler", "taslaklar", "çöp kutusu", "arşiv",
        "входящие", "отправленные", "черновики", "корзина", "спам", "архив",
        "вхідні", "надіслані", "чернетки", "кошик", "архів",
        "受信トレイ", "送信済み", "下書き", "ゴミ箱", "迷惑メール", "アーカイブ",
        "받은편지함", "보낸편지함", "임시보관함", "휴지통", "스팸함", "보관함",
        "收件箱", "收件匣", "已发送", "草稿", "垃圾邮件", "回收站", "已删除邮件",
        "इनबॉक्स", "भेजे गए", "ड्राफ़्ट", "स्पैम", "ट्रैश",
        "kotak masuk", "terkirim", "draf", "sampah", "arsip",
        "hộp thư đến", "đã gửi", "thư nháp", "thư rác", "thùng rác",
        "search", "settings", "folders", "labels", "menu", "message", "messages", "conversation", "thread"
    ).map(Gate::plain).toSet()

    private fun folded(label: String): String = Gate.plain(label).trim(' ', '.', '!', '…')

    fun isMailPackage(pack: String): Boolean = mailPackage.containsMatchIn(pack.trim().lowercase())

    fun action(pack: String, label: String): Action? {
        if (!isMailPackage(pack)) return null
        return byFolded[folded(label)]
    }

    fun match(pack: String, row: Row): Action? {
        if (row.secret || row.kind == Kind.TAB || row.kind.holdsText) return null
        return action(pack, Gate.title(row))
    }

    /**
     * Approves a matched mail action only when the screen cleanly identifies a single selected mail row
     * or a single open mail subject. Any ambiguity leaves [Asked.yes] false.
     */
    internal fun approve(asked: Asked, page: Seen, target: Row, act: String): Asked? {
        if (act != "click" || asked.how != Asked.How.TAP) return null
        if (match(page.pack, target) == null) return null
        if (!target.enabled || target.web || target.selected != null || target.holds || target.url.isNotBlank()) return null
        if (page.partial || page.hidden != 0 || page.dialog != null || page.url.isNotBlank() || page.app.isBlank()) return null
        if (page.rows.any { it.secret || it.web }) return null
        if (asked.boxes.isNotEmpty() || asked.body.isNotBlank() || asked.forever) return null
        if (page.rows.any { it.kind.holdsText && !Gate.searches(it.label, it.hint) && it.value.isNotBlank() }) return null
        val targetKey = folded(Gate.title(target))
        if (page.rows.count { !it.secret && it.kind != Kind.TAB && !it.kind.holdsText && folded(Gate.title(it)) == targetKey } != 1) return null
        val item = evidence(page, target) ?: return null
        return asked.copy(things = (asked.things + item).distinct())
    }

    private fun evidence(page: Seen, target: Row): String? {
        val others = page.rows.filter { it.id != target.id }
        val count = selectionCount(page, others)
        if (count != null && count != 1) return null
        val selected = others.filter { it.selected == true && it.kind != Kind.TAB && !it.kind.holdsText }
        if (selected.isNotEmpty()) {
            val chosen = selected.singleOrNull() ?: return null
            if (chosen.kind != Kind.ROW && chosen.kind != Kind.CHECKBOX) return null
            val label = Gate.title(chosen).flat
            return label.takeIf { readableSubject(it, page) }
        }
        if (count != null) return null
        val explicit = others.filter { it.kind == Kind.TEXT }.mapNotNull { row ->
            val raw = row.label.flat
            when {
                subjectCode.containsMatchIn(Gate.code(row)) ->
                    subjectLine.matchEntire(raw)?.groupValues?.get(1)?.flat ?: raw
                else -> subjectLine.matchEntire(raw)?.groupValues?.get(1)?.flat
            }
        }
        if (explicit.isNotEmpty()) {
            if (explicit.any { !readableSubject(it, page) }) return null
            return explicit.distinctBy { Gate.plain(it) }.singleOrNull()
        }
        if (others.any { it.kind == Kind.ROW }) return null
        val title = page.title.flat
        return title.takeIf { readableSubject(it, page) }
    }

    private fun countFrom(text: String, allowBare: Boolean): Int? {
        val folded = Gate.plain(text)
        if (folded.isEmpty()) return null
        if (allowBare && bareNumber.matches(folded)) return folded.toIntOrNull()
        val match = selectionCountText.matchEntire(folded) ?: return null
        val digits = match.groupValues[1].ifEmpty { match.groupValues[2] }
        return digits.toIntOrNull()
    }

    private fun selectionCount(page: Seen, others: List<Row>): Int? {
        val counts = mutableListOf<Int>()
        countFrom(page.title, allowBare = true)?.let(counts::add)
        for (row in others) {
            if (row.kind != Kind.TEXT || subjectCode.containsMatchIn(Gate.code(row))) continue
            val allowBare = selectionCountCode.containsMatchIn(Gate.code(row))
            countFrom(row.label, allowBare = allowBare)?.let(counts::add)
        }
        if (counts.isEmpty()) return null
        return counts.distinct().singleOrNull() ?: -1
    }

    private fun readableSubject(text: String, page: Seen): Boolean {
        val folded = Gate.plain(text)
        if (folded.isBlank() || folded.none(Char::isLetterOrDigit)) return false
        if (bareNumber.matches(folded)) return false
        if (folded == Gate.plain(page.app)) return false
        if (folded in genericTitles) return false
        if (folded in byFolded) return false
        return true
    }
}
