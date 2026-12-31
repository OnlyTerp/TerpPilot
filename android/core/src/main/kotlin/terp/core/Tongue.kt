package terp.core

import java.text.Normalizer

/**
 * The phone's own languages for the approval rules, with the words Android itself uses in them.
 * [Gate] knows what a button does in the languages of [known]. In any other it asks before a press it does not understand.
 */
class Tongue(languages: List<String> = listOf("en"), refuses: Collection<String> = emptyList(),
             safe: Collection<String> = emptyList(), grave: Collection<String> = emptyList(), leads: Collection<String> = emptyList(),
             devices: Collection<String> = emptyList()) {
    /** "fi" for "fi-FI", the first choice first. */
    val languages = languages.map { it.trim().lowercase().substringBefore('-').substringBefore('_') }.filter { it.isNotEmpty() }
    /** An app may show any of the phone's languages, so one that is not known is enough. */
    val unfamiliar = this.languages.isEmpty() || this.languages.any { it !in known }

    private fun folded(words: Collection<String>) = words.map(Gate::plain).filter { it.isNotEmpty() }.toSet()
    /** Send, Delete, Call: never without a yes. They win over the other two. */
    val grave = folded(grave)
    val refuses = folded(refuses) - this.grave
    val safe = folded(safe) - this.grave
    /** What the phone's settings call their own pages. */
    val leads = folded(leads) - this.grave
    /** Those of them that list devices nearby. A headset there can have any name. */
    val devices = folded(devices)
    private val inside = if (this.grave.isEmpty()) null else
        Regex("""(?<![\p{L}\p{N}])(?:""" + this.grave.joinToString("|") { Regex.escape(it) } + """)(?![\p{L}\p{N}])""")

    /** In a language the rules know, only the whole name counts: "Share" is a button, "Share price" is a heading. */
    fun serious(name: String) = name in grave || unfamiliar && inside?.containsMatchIn(name) == true

    companion object {
        val known = setOf("en", "de", "fr", "es", "pt", "it", "nl", "pl", "sv", "da", "nb", "no", "nn", "tr", "ru", "uk",
            "ja", "ko", "zh", "ar", "hi", "id", "in", "vi")
        private val scripts = setOf(Character.UnicodeScript.LATIN, Character.UnicodeScript.CYRILLIC, Character.UnicodeScript.HAN,
            Character.UnicodeScript.HIRAGANA, Character.UnicodeScript.KATAKANA, Character.UnicodeScript.HANGUL,
            Character.UnicodeScript.ARABIC, Character.UnicodeScript.DEVANAGARI, Character.UnicodeScript.COMMON,
            Character.UnicodeScript.INHERITED)

        val ENGLISH = Tongue()

        /** Greek, Hebrew, Thai and others: no known language is written like this, whatever the phone is set to. */
        fun strange(name: String) = name.codePoints().anyMatch { Character.isLetter(it) && Character.UnicodeScript.of(it) !in scripts }
    }
}

/** More names for what needs a yes, by the word: one tap, and it is sent, bought, gone or ringing. */
internal object Verbs {
    private fun any(vararg words: String): Regex = Regex("""(?<![\p{L}\p{N}])(?:""" +
        words.flatMap { it.split('|') }.map(Gate::plain).distinct().sortedByDescending { it.length }.joinToString("|") { Regex.escape(it) } +
        """)(?![\p{L}\p{N}])""")

    private val spaced = any(
        // Calls, and other gaps in the languages that Gate already knows.
        "videoanruf|sprachanruf|anruf starten|anruf annehmen|bestätigen|jetzt kaufen|zurückrufen|rückruf",
        "appel vidéo|appel vocal|appel audio|rejoindre l'appel|décrocher|confirmer|passer commande|commander maintenant|valider la commande",
        "videollamada|llamada de voz|llamada de audio|contestar|confirmar|pedir ahora|unirse a la llamada",
        "chamada de voz|chamada de vídeo|videochamada|ligação de voz|ligação de vídeo|atender|partilhar|postar|pedir agora",
        "videochiamata|chiamata vocale|chiamata audio|conferma|ordina ora",
        "bellen|videogesprek|spraakoproep|video-oproep|opnemen|stuur|beantwoorden|antwoorden|bevestigen|publiceren|installeer|koop",
        "zadzwoń|dzwoń|połączenie głosowe|połączenie wideo|rozmowa wideo|odbierz|odpowiedz|potwierdź|zainstaluj|opublikuj|usuń|zamów",
        "ring upp|röstsamtal|videosamtal|svara|dela med|publicera|bekräfta|godkänn|ta emot samtal|installera",
        "ring op|ring til|taleopkald|videoopkald|besvar|svar på|udgiv|del med|bekræft|godkend|tillad|installer|log af|bestil|betal|fjern|afinstaller",
        "ring opp|taleanrop|videoanrop|besvar|publiser|del med|bekreft|godkjenn|tillat|installer|logg av|bestill|betal|fjern|avinstaller|avslutt abonnement",
        "sesli arama|görüntülü arama|hemen ara|şimdi ara|geri ara|aramayı yanıtla|yanıtla|cevapla|onayla|sipariş ver|siparişi tamamla|oturumu kapat|satın al|yükle",
        "позвонить|перезвонить|набрать номер|аудиозвонок|видеозвонок|голосовой вызов|видеовызов|принять вызов|ответить|подтвердить|" +
            "оформить заказ|сделать заказ|убрать|выйти|переслать",
        "зателефонувати|подзвонити|передзвонити|набрати номер|аудіовиклик|відеовиклик|прийняти виклик|відповісти|підтвердити|" +
            "оформити замовлення|замовити|купити|оплатити|сплатити|вилучити|поділитися|надати доступ|опублікувати|установити|встановити|" +
            "дозволити|вийти|переслати",
        "panggil|telepon|telepon balik|hubungi|panggilan video|panggilan suara|jawab|balas|bagikan|instal|pasang|konfirmasi|pesan sekarang|" +
            "buat pesanan|izinkan|keluar|kirim|publikasikan|bayar sekarang",
        "gọi|gọi điện|gọi lại|gọi video|gọi thoại|trả lời|chia sẻ|xác nhận|đặt hàng|đăng xuất|xoá|gỡ cài đặt|chuyển tiếp",
        "कॉल|कॉल करें|वीडियो कॉल|वॉइस कॉल|जवाब दें|उत्तर दें|मिटाएं|मिटाएँ|मिटा दें|भुगतान करें|पे करें|ऑर्डर करें|शेयर करें|साझा करें|पोस्ट करें|" +
            "प्रकाशित करें|इंस्टॉल करें|अनुमति दें|साइन आउट करें|लॉग आउट करें|पुष्टि करें",
        "مكالمة فيديو|مكالمة صوتية|مكالمة|اتصل|الرد|رد|تأكيد|تأكيد الطلب|إتمام الطلب|اطلب الآن|مشاركة|موافقة|قبول",
        // Languages that Gate does not know well. An app may use one on a phone set to another.
        "lähetä|poista|osta|osta nyt|maksa|tilaa|tilaa nyt|soita|jaa|julkaise|asenna|salli|hyväksy|vahvista|kirjaudu ulos|videopuhelu|äänipuhelu|vastaa",
        "odeslat|poslat|odešli|smazat|vymazat|odstranit|odebrat|koupit|zaplatit|objednat|zavolat|volat|videohovor|hlasový hovor|sdílet|zveřejnit|" +
            "publikovat|nainstalovat|instalovat|povolit|potvrdit|odhlásit|odhlásit se|odpovědět|přijmout hovor",
        "odoslať|poslať|odstrániť|vymazať|zmazať|kúpiť|zaplatiť|objednať|zavolať|volať|videohovor|hlasový hovor|zdieľať|zverejniť|uverejniť|" +
            "inštalovať|nainštalovať|povoliť|potvrdiť|odhlásiť|odhlásiť sa|odpovedať",
        "küldés|elküldés|küld|törlés|eltávolítás|vásárlás|megvásárlás|megveszem|vétel|fizetés|fizetek|megrendelés|megrendelem|rendelés leadása|" +
            "hívás|felhívás|hívás indítása|videohívás|hanghívás|megosztás|közzététel|telepítés|engedélyezés|megerősítés|kijelentkezés|válasz|elfogadás",
        "trimite|trimiteți|trimitere|șterge|ștergeți|ștergere|elimină|eliminați|cumpără|cumpărați|plătește|plătiți|comandă|comandați|" +
            "apelează|apelați|apel video|apel vocal|distribuie|distribuiți|publică|publicați|postează|instalează|instalați|permite|permiteți|" +
            "confirmă|confirmați|deconectare|deconectează|răspunde|răspundeți",
        "αποστολή|στείλε|στείλτε|διαγραφή|κατάργηση|αγορά|αγόρασε|αγοράστε|πληρωμή|πληρώστε|παραγγελία|κλήση|κάλεσε|κλήση βίντεο|βιντεοκλήση|" +
            "φωνητική κλήση|κοινοποίηση|κοινή χρήση|δημοσίευση|εγκατάσταση|να επιτρέπεται|επιτρέπεται|επιβεβαίωση|αποσύνδεση|έξοδος|απάντηση|αποδοχή",
        "pošalji|izbriši|obriši|ukloni|kupi|kupi odmah|plati|naruči|nazovi|pozovi|poziv|videopoziv|video poziv|glasovni poziv|podijeli|podeli|" +
            "objavi|instaliraj|dopusti|dozvoli|potvrdi|odjava|odjavi se|odgovori|prihvati",
        "pošlji|odstrani|kupite|plačaj|naroči|pokliči|klic|videoklic|glasovni klic|deli z drugimi|namesti|dovoli|odjavi|sprejmi",
        "изпращане|изпрати|изтриване|изтрий|премахване|премахни|купуване|купи|купете|плащане|плати|поръчай|поръчка|обаждане|обади се|видеообаждане|" +
            "споделяне|сподели|публикуване|публикувай|инсталиране|инсталирай|разрешаване|потвърждаване|потвърди|изход|отговор|отговори|приемане",
        "пошаљи|избриши|обриши|уклони|наручи|позови|видео позив|гласовни позив|подели|објави|инсталирај|дозволи|потврди|одјави ме|одјава|прихвати",
        "saada|kustuta|eemalda|telli|helista|videokõne|häälkõne|jaga|postita|avalda|installi|luba|kinnita|logi välja|vasta",
        "sūtīt|nosūtīt|dzēst|noņemt|pirkt|maksāt|pasūtīt|zvanīt|videozvans|balss zvans|kopīgot|publicēt|instalēt|atļaut|apstiprināt|izrakstīties|atbildēt",
        "siųsti|ištrinti|pašalinti|pirkti|mokėti|užsakyti|skambinti|vaizdo skambutis|balso skambutis|bendrinti|skelbti|paskelbti|įdiegti|leisti|" +
            "patvirtinti|atsijungti|atsakyti",
        "envia|suprimeix|esborra|compra|comanda|truca|trucar|videotrucada|trucada de veu|comparteix|instal·la|tanca la sessió|respon",
        "שליחה|שלח|שלחי|מחיקה|מחק|הסרה|הסר|קנייה|קנה|לרכישה|רכישה|תשלום|לתשלום|שלם|הזמנה|הזמן|התקשר|חיוג|חייג|שיחה|שיחת וידאו|שיתוף|שתף|" +
            "פרסום|פרסם|התקנה|התקן|אישור|אשר|יציאה|התנתק|השב|תשובה|מענה|אפשר",
        "ارسال|پاک کردن|خرید|پرداخت|سفارش|ثبت سفارش|تماس|تماس تصویری|اشتراک گذاری|اشتراک‌گذاری|هم‌رسانی|انتشار|نصب|اجازه دادن|تأیید|تایید|خروج|پاسخ|پذیرفتن",
        "بھیجیں|حذف کریں|خریدیں|ادائیگی کریں|کال کریں|اشتراک کریں|انسٹال کریں|اجازت دیں|جواب دیں",
        "hantar|padam|alih keluar|buang|kongsi|siarkan|benarkan|sahkan|log keluar|panggilan",
        "ipadala|magpadala|isend|i-send|i-delete|tanggalin|alisin|burahin|bumili|bilhin|magbayad|mag-order|tawagan|tumawag|ibahagi|i-share|i-post|" +
            "i-publish|i-install|payagan|kumpirmahin|mag-sign out|mag-log out|sagutin|tumugon",
    )

    // Without their accents these are everyday words: “esta” is “this” in Spanish.
    private val accented = Regex("""(?<![\p{L}\p{N}])(?:estä|gỡ|plată|sună)(?![\p{L}\p{N}])""")

    // Written without spaces, or with signs that fall away in the folded form.
    private val joined = Regex("ส่ง|ลบ|นำออก|ซื้อ|ชำระเงิน|จ่ายเงิน|สั่งซื้อ|โทร|รับสาย|แชร์|โพสต์|เผยแพร่|ติดตั้ง|อนุญาต|ยืนยัน|ออกจากระบบ|ตอบกลับ|" +
        "পাঠান|পাঠাও|মুছুন|মুছে|সরান|কিনুন|পেমেন্ট|অর্ডার|কল কর|শেয়ার|পোস্ট কর|ইনস্টল|অনুমতি দিন|নিশ্চিত কর|সাইন আউট|উত্তর দিন|" +
        "அனுப்பு|நீக்கு|அகற்று|வாங்கு|செலுத்து|ஆர்டர்|அழை|பகிர்|இடுகையிடு|வெளியிடு|நிறுவு|அனுமதி|உறுதிப்படுத்து|வெளியேறு|பதிலளி|" +
        "電話をかける|ビデオ通話|音声通話|通話に参加|応答|购买|呼叫|语音通话|视频通话|語音通話|視訊通話|打电话|接听|接聽|提交订单|提交訂單|确认订单|確認訂單|回覆|張貼|訂購|전화 걸기|답장")

    // One word that commits only where people speak that language. Norwegian “by” means Bid, Finnish “tue” means Support.
    private val vietnamese = setOf("rút", "tặng") // Without accents, Rut and Tang can be names.
    private val local = mapOf(
        "fr" to setOf("commander", "miser"), "nl" to setOf("bel", "deel"), "sv" to setOf("ring", "dela"), "da" to setOf("ring", "del"),
        "nb" to setOf("ring", "del", "svar", "sats", "by"), "no" to setOf("ring", "del", "svar", "sats", "by"), "nn" to setOf("ring", "del", "svar", "sats", "by"),
        "tr" to setOf("cek"), "vi" to setOf("boa"), "fi" to setOf("tue"), "ca" to setOf("cobra", "dona"),
        "hr" to setOf("povrat"), "hu" to setOf("kivetel", "tamogatas"), "ro" to setOf("ofera"), "sk" to setOf("vyber"),
        "ja" to setOf("電話", "通話"), "ko" to setOf("전화"), "zh" to setOf("通话", "通話", "电话", "電話", "提交")
    )

    // “Missed call” and “End call” start nothing.
    private val calls = Regex("""\b(?:start|join|place|make|return|answer|accept|resume|begin) (?:a |an |the |this |my )?(?:\w+ )?(?:calls?|meeting|huddle|video chat|conference)\b|""" +
        """\b(?:audio|group|conference|whatsapp|facetime|internet) call\b|^\W*(?:redial|join)\b|""" +
        """(?<!\b(?:missed|incoming|outgoing|recent|last|first|next|end|decline|reject|ignore|dismiss|declined|rejected|this|every|each|a|the|per|your|no) )\bcall\W*$""")

    /** [name] as the app wrote it, [folded] without accents and capitals. */
    fun serious(name: String, folded: String, tongue: Tongue) =
        calls.containsMatchIn(folded) || spaced.containsMatchIn(folded) || joined.containsMatchIn(name.lowercase()) || accented.containsMatchIn(name.lowercase()) ||
        tongue.serious(folded) || tongue.languages.any { local[it]?.contains(folded) == true } ||
        "vi" in tongue.languages && Normalizer.normalize(name.lowercase(), Normalizer.Form.NFC) in vietnamese ||
        Orders.serious(name, tongue.languages)

    // “Next” in the languages that Gate knows. It counts where the page is about money or something that cannot be undone.
    private val onward = any("fortfahren|fortsetzen|weiter|abschließen|continuer|suivant|terminer|finaliser|continuar|siguiente|finalizar|seguinte|próximo|continua|avanti|doorgaan|verder|volgende|" +
        "kontynuuj|dalej|fortsätt|nästa|fortsæt|næste|fortsett|neste|devam|devam et|ileri|sonraki|tamamla|bitir|продолжить|далее|продовжити|далі|متابعة|التالي|إنهاء|" +
        "जारी रखें|आगे|आगे बढ़ें|lanjutkan|lanjut|berikutnya|tiếp tục|tiếp theo")
    private val onwardJoined = Regex("続行|続ける|次へ|계속|다음|继续|繼續|下一步")
    fun goesOn(name: String, folded: String) = onward.containsMatchIn(folded) || onwardJoined.containsMatchIn(name)

    private val opens = Regex("""(?:open|show|view|see|hide|expand|collapse|jump to|scroll|zoom|navigate|go (?:back|home|up)) .{1,60}|""" +
        """(?:choose|pick|select|change) (?:a |the |your |start |end |due )?(?:dates?|time|day|month|year)""")
    private val names = setOf(
        "back|go back|go home|go up|navigate up|expand|collapse|close|cancel|dismiss|decline|reject|ignore|silence|hang up|end call|minimi[sz]e|maximi[sz]e|menu|main menu|navigation menu|more|" +
            "more options|options|overview|home|recents|recent|recent calls|favorites|favourites|contacts|keypad|dial ?pad|calls|call history|call log|" +
            "history|details|info|contact info|edit|settings|notification settings|help|about|filters?|sort|sort by|refresh|reload|mute|unmute|speaker|" +
            "keyboard|emojis?|emoji keyboard|stickers|gifs|attach|attach files?|attachments?|add attachment|camera|take photo|gallery|photos?|albums?|" +
            "files|documents|bold|italic|underline|strikethrough|text style|formatting|undo|redo|copy|copy text|copy link|cut|paste|select|select all|" +
            "star|unstar|pin|unpin|mark as (?:un)?read|snooze|play|pause|stop|previous|skip|full screen|new chat|new message|new conversation|start chat|" +
            "compose|new contact|add contact|create contact|create new contact|message|messages|chats|groups|channels|people|updates|profile|inbox|sent|" +
            "drafts|archived|all|all mail|starred|unread|cc|bcc|cc/bcc|add cc/bcc|text|email|search|find",
        "zurück|schließen|abbrechen|ablehnen|auflegen|menü|mehr|weitere optionen|kontakte|favoriten|letzte|anrufliste|wähltasten|wählfeld|ziffernblock|" +
            "einstellungen|bearbeiten|kamera|galerie|anhängen|kopieren|einfügen|alles auswählen|suchen|suche|stummschalten|lautsprecher",
        "retour|fermer|annuler|refuser|raccrocher|menu|plus|plus d'options|contacts|favoris|récents|clavier|paramètres|modifier|appareil photo|galerie|" +
            "joindre|copier|coller|tout sélectionner|rechercher|recherche|muet|haut-parleur",
        "atrás|volver|cerrar|cancelar|rechazar|colgar|menú|más|más opciones|contactos|favoritos|recientes|teclado|ajustes|configuración|editar|cámara|" +
            "galería|adjuntar|copiar|pegar|seleccionar todo|buscar|silenciar|altavoz",
        "voltar|fechar|recusar|mais|mais opções|contatos|contactos|recentes|teclado|configurações|definições|câmera|câmara|galeria|anexar|colar|" +
            "selecionar tudo|pesquisar|silenciar|alto-falante",
        "indietro|chiudi|annulla|rifiuta|riaggancia|altro|altre opzioni|contatti|preferiti|recenti|tastierino|impostazioni|modifica|fotocamera|galleria|" +
            "allega|copia|incolla|seleziona tutto|cerca|muto|vivavoce",
        "terug|sluiten|annuleren|weigeren|ophangen|meer|meer opties|contacten|favorieten|recent|toetsenblok|instellingen|bewerken|camera|galerij|" +
            "bijvoegen|kopiëren|plakken|alles selecteren|zoeken|dempen|luidspreker",
        "wstecz|zamknij|anuluj|odrzuć|rozłącz|więcej|więcej opcji|kontakty|ulubione|ostatnie|klawiatura|ustawienia|edytuj|aparat|galeria|załącz|kopiuj|" +
            "wklej|zaznacz wszystko|szukaj|wyszukaj|wycisz|głośnik",
        "tillbaka|stäng|avbryt|avvisa|lägg på|mer|fler alternativ|kontakter|favoriter|senaste|knappsats|inställningar|redigera|kamera|galleri|bifoga|" +
            "kopiera|klistra in|markera alla|sök|högtalare",
        "tilbage|luk|annuller|afvis|læg på|mere|flere muligheder|kontakter|favoritter|seneste|numerisk tastatur|indstillinger|rediger|vedhæft|kopiér|" +
            "indsæt|vælg alt|søg|højttaler",
        "tilbake|lukk|avbryt|avvis|legg på|mer|flere alternativer|favoritter|nylige|talltastatur|innstillinger|legg ved|kopier|lim inn|velg alt|søk|høyttaler",
        "geri|kapat|iptal|reddet|aramayı sonlandır|menü|diğer|diğer seçenekler|kişiler|favoriler|son aramalar|tuş takımı|ayarlar|düzenle|kamera|galeri|" +
            "ekle|kopyala|yapıştır|tümünü seç|ara|hoparlör",
        "назад|закрыть|отмена|отклонить|завершить вызов|меню|ещё|еще|другие параметры|контакты|избранное|недавние|клавиатура|настройки|изменить|камера|" +
            "галерея|прикрепить|копировать|вставить|выбрать все|поиск|динамик",
        "назад|закрити|скасувати|відхилити|завершити виклик|меню|більше|інші опції|контакти|вибране|останні|клавіатура|налаштування|редагувати|камера|" +
            "галерея|прикріпити|копіювати|вставити|вибрати все|пошук|динамік",
        "戻る|閉じる|キャンセル|拒否|通話を終了|メニュー|その他|その他のオプション|連絡先|お気に入り|履歴|最近|キーパッド|ダイヤルパッド|設定|編集|カメラ|ギャラリー|添付|" +
            "コピー|貼り付け|すべて選択|検索|ミュート|スピーカー|絵文字",
        "뒤로|닫기|취소|거절|통화 종료|메뉴|더보기|옵션 더보기|연락처|즐겨찾기|최근|최근 기록|키패드|설정|수정|카메라|갤러리|첨부|복사|붙여넣기|전체 선택|검색|음소거|스피커|이모티콘",
        "返回|关闭|關閉|取消|拒绝|拒絕|挂断|掛斷|菜单|選單|更多|更多选项|更多選項|联系人|通讯录|聯絡人|收藏|最近|拨号键盘|撥號鍵盤|设置|設定|编辑|編輯|相机|相機|图库|相簿|附件|" +
            "复制|複製|粘贴|貼上|全选|全選|搜索|搜尋|静音|靜音|扬声器|表情",
        "رجوع|إغلاق|إلغاء|رفض|إنهاء المكالمة|القائمة|المزيد|خيارات أخرى|جهات الاتصال|المفضلة|الأخيرة|لوحة المفاتيح|لوحة الاتصال|الإعدادات|تعديل|الكاميرا|" +
            "المعرض|إرفاق|نسخ|لصق|تحديد الكل|بحث|كتم الصوت|مكبر الصوت",
        "वापस|बंद करें|रद्द करें|अस्वीकार करें|कॉल काटें|मेन्यू|ज़्यादा|ज़्यादा विकल्प|संपर्क|पसंदीदा|हाल ही के|कीपैड|सेटिंग|बदलाव करें|कैमरा|गैलरी|अटैच करें|कॉपी करें|" +
            "चिपकाएं|सभी चुनें|खोजें|म्यूट करें|स्पीकर",
        "kembali|tutup|batal|tolak|akhiri panggilan|lainnya|opsi lainnya|kontak|favorit|terbaru|tombol angka|setelan|edit|kamera|galeri|lampirkan|salin|" +
            "tempel|pilih semua|cari|telusuri|bisukan|speaker",
        "quay lại|đóng|huỷ|hủy|từ chối|kết thúc cuộc gọi|thêm|tùy chọn khác|danh bạ|yêu thích|gần đây|bàn phím|cài đặt|chỉnh sửa|máy ảnh|thư viện|" +
            "đính kèm|sao chép|dán|chọn tất cả|tìm kiếm|tắt tiếng|loa",
        "haku|etsi|hae|takaisin|sulje|peru|valikko|lisää|asetukset|yhteystiedot|suosikit",
        "hledat|vyhledat|zpět|zavřít|zrušit|nabídka|více|nastavení|kontakty|oblíbené|hľadať|vyhľadať|späť|zavrieť|zrušiť|ponuka|viac|nastavenia|obľúbené",
        "keresés|vissza|bezárás|mégse|menü|továbbiak|beállítások|névjegyek|kedvencek|căutare|caută|înapoi|închide|anulează|meniu|mai multe|setări|persoane de contact",
        "αναζήτηση|πίσω|κλείσιμο|ακύρωση|μενού|περισσότερα|ρυθμίσεις|επαφές|αγαπημένα|търсене|назад|затваряне|отказ|меню|още|настройки|контакти|любими",
        "traži|pretraži|natrag|nazad|zatvori|odustani|otkaži|izbornik|meni|više|postavke|podešavanja|kontakti|išči|iskanje|zapri|prekliči|več|nastavitve|stiki",
        "тражи|претражи|затвори|откажи|мени|више|подешавања|otsi|otsing|tagasi|sule|tühista|menüü|rohkem|seaded|kontaktid|meklēt|atpakaļ|aizvērt|atcelt|izvēlne|vairāk|iestatījumi",
        "ieškoti|paieška|atgal|uždaryti|atšaukti|meniu|daugiau|nustatymai|kontaktai|cerca|enrere|tanca|cancel·la|més|configuració|contactes|preferits",
        "חיפוש|חזרה|הקודם|סגירה|סגור|ביטול|תפריט|עוד|אפשרויות נוספות|הגדרות|אנשי קשר|מועדפים|جستجو|بازگشت|بستن|لغو|منو|بیشتر|تنظیمات|مخاطبین|تلاش کریں|واپس|بند کریں",
        "ค้นหา|ย้อนกลับ|กลับ|ปิด|ยกเลิก|เมนู|เพิ่มเติม|การตั้งค่า|รายชื่อติดต่อ|kembali|tutup|batal|tetapan|kenalan|hanapin|bumalik|isara|kanselahin|higit pa|mga setting",
        "অনুসন্ধান|ফিরে যান|বন্ধ করুন|বাতিল করুন|মেনু|আরও|সেটিংস|পরিচিতি|தேடு|தேடல்|பின்செல்|மூடு|ரத்துசெய்|மெனு|மேலும்|அமைப்புகள்|தொடர்புகள்",
    )
    // The English ones are small patterns. The others are plain words.
    private val calm = Regex(names.first())
    private val calmAbroad = names.drop(1).flatMap { it.split('|') }.map(Gate::plain).toSet()
    // Whose words each line after the first holds.
    private val whose = listOf("de", "fr", "es", "pt", "it", "nl", "pl", "sv", "da", "nb no nn da", "tr", "ru", "uk", "ja", "ko", "zh", "ar", "hi", "id in",
        "vi", "fi", "cs sk", "hu ro", "el bg", "hr sr bs sl mk", "sr mk et lv", "lt ca", "he iw fa ur", "th ms fil tl", "bn ta")
    private val calmIn: Map<String, Set<String>> = names.drop(1).zip(whose)
        .flatMap { (words, languages) -> languages.split(' ').map { it to words.split('|').map(Gate::plain) } }
        .groupBy({ it.first }, { it.second }).mapValues { it.value.flatten().toSet() }

    // A page in one language, somebody's name or a kind of telephone number in another. Turkish “Ara” is Search and Call.
    private val people = setOf("home", "star", "edit", "skip", "dan", "cari", "geri", "sule", "luk", "hae", "haku", "mer", "meer", "ara", "peru", "loa",
        "them", "mas", "mais", "altro", "tanca", "meni", "mora")
    // Vietnamese “cài đặt” is Settings and Install.
    private val settle = Gate.plain("cài đặt")
    private val parts = Regex("""(?:open|show|view|see|hide|expand|collapse|go to) (.+)""")
    private val part = Regex("""(?:(?:the|all|more|less|full|your|new|older|earlier|other|\d{1,3})(?: |$))*(?:(?:notifications?|conversations?|messages?|threads?|images?|pictures?|""" +
        """profiles?|pages?|apps?|lists?|contacts|recents|favou?rites|call log|call history|panel|drawer|results?|replies|comments?|updates|settings|details|menu|navigation menu|keyboard|keypad|dial ?pad|options|history)(?: |$))*""")
    // What Android and chat apps offer as a finished answer under a message.
    private val replies = Regex("""(?:no|nope|no thanks?|no thank you|not now|not yet|(?:maybe |see you )?later|stop|help|home|keep|skip|cancel(?:led)?|see (?:you|ya|u)\b.*|show me.*|go (?:home|back)\b.*|""" +
        """nein|non|nao|nee|nie|nej|nei|ei|hayir|hayır|нет|ні|いいえ|いや|아니요|아니오|아니|不|不是|不了|لا|नहीं|tidak|khong|ne|οχι|לא|ไม่|spater|plus tard|mas tarde|luego|depois|mais tarde|""" +
        """piu tardi|dopo|pozniej|senare|senere|sonra|позже|пізніше|後で|あとで|나중에|稍后|以后|以後|لاحقا|बाद में|nanti|de sau)\W*""")
    fun reply(folded: String) = replies.matches(folded)

    /** “Hang up” is not a call, and “Contacts” is not one either where both words begin alike. Only the whole name, in the phone's own language. */
    fun quiet(folded: String, tongue: Tongue) = folded !in people && folded != settle && tongue.languages.any { calmIn[it]?.contains(folded) == true }

    /**
     * The same as [harmless] where one tap calls or sends: only names that cannot be a person, a telephone number or an answer,
     * and only in English and the phone's own languages. “Dan” is a friend, and only in Vietnamese the word for Paste.
     */
    fun page(folded: String, tongue: Tongue): Boolean {
        if (folded.count(Char::isDigit) > 3 || reply(folded)) return false
        val name = counts.replace(folded, " ").flat.trim(' ', '…', '.')
        if (name.isEmpty() || name in people) return false
        val rest = parts.matchEntire(name)?.groupValues?.get(1)
        return calm.matches(name) || rest != null && (calm.matches(rest) && rest !in people || part.matches(rest)) ||
            tongue.languages.any { calmIn[it]?.contains(name) == true } || name in tongue.safe || name in tongue.refuses
    }
    private val counts = Regex("""[\d.,()]+(?: (?:new|unread|notifications?|items?|missed))*""")

    /** For the test that none of these asks in its own language. */
    internal fun quiet(): Map<String, List<String>> = names.drop(1).zip(whose).flatMap { (words, languages) -> languages.split(' ').map { it to words.split('|') } }
        .groupBy({ it.first }, { it.second }).mapValues { it.value.flatten().distinct() }

    /** A name that only moves around in an app. For the places where everything else needs a yes. */
    fun harmless(folded: String, tongue: Tongue): Boolean {
        val name = counts.replace(folded, " ").flat.trim(' ', '…', '.')
        return name.isNotEmpty() && (calm.matches(name) || opens.matches(name) || name in calmAbroad || name in tongue.safe || name in tongue.refuses)
    }
}

/**
 * Buttons that move money, cancel something or give consent. Based on the desktop's [xx.presses] refunds,
 * pays, cancels and signs (src/languages.toml and src/languages/), plus the account and consent actions in
 * src/effects.py. [Orders] already covers risky and first. Here the whole label must match, apart from a
 * number or amount. A word like “remboursement” in the name of a policy must not count on its own.
 */
internal object Settlements {
    private val separators = Regex("""[^\p{L}]+""")
    private fun key(folded: String) = separators.replace(folded.replace('ı', 'i'), " ").trim()

    fun matches(folded: String) = key(folded) in buttons

    // Expand the finite lists once. For example, with “un” in between, “émettre” and “remboursement”
    // name both “émettre remboursement” and “émettre un remboursement”.
    private val buttons = buildSet<String> {
        fun parts(words: String) = words.split('|').map { key(Gate.plain(it)) }
        fun names(labels: String) { addAll(parts(labels)) }
        fun pairs(first: String, last: String, space: String = " ", via: String = "") {
            val middle = if (via.isEmpty()) emptyList() else parts(via)
            val endings = parts(last)
            for (start in parts(first)) for (end in endings) {
                add(start + space + end)
                for (word in middle) add(start + space + word + space + end)
            }
        }

        // de
        names("erstatten|gutschrift erstellen|gutschrift ausstellen|geld zurückgeben|rückerstattung veranlassen|rückerstattung ausführen|" +
            "rückerstattung durchführen|abheben|geld abheben|guthaben abheben|alles abheben|auszahlung anfordern|auszahlung beantragen|transferieren|" +
            "geld transferieren|überweisung starten|banküberweisung starten|staken|unstaken|jetzt staken|alles staken|staking starten|staking beenden|" +
            "stake auflösen|tauschen|jetzt tauschen|umtauschen|swappen|mitbieten|verlängern|jetzt verlängern|erneuern|jetzt erneuern|abo verlängern|" +
            "abo erneuern|abonnement verlängern|abonnement erneuern|upgrade durchführen|downgrade durchführen|upgraden|downgraden|herabstufen|" +
            "hochstufen|trinkgeld geben|trinkgeld hinterlassen|trinkgeld|verschenken|jetzt verschenken|einlösen|jetzt einlösen|punkte einlösen|" +
            "code einlösen|einsatz hinterlegen|entstaken|einsatz zurückziehen|rechnung annullieren|rechnung für ungültig erklären|entziehen|" +
            "daten zurücksetzen|alle daten zurücksetzen|alles zurücksetzen|datenbank zurücksetzen|app zurücksetzen|app-daten zurücksetzen|rückerstatten|" +
            "zurückzahlen|zurückerstatten|erstattung|rückerstattung|auszahlung|bestellung zurückzahlen|zahlung zurückzahlen|auszahlung veranlassen|" +
            "rückzahlung veranlassen|rückzahlung auslösen|ich stimme zu|ich willige ein|ich bin einverstanden|ich akzeptiere|ich erlaube|ich bestätige|" +
            "einverstanden|einwilligen|stimme zu|willige ein|ich stimme den agb zu|ich stimme den bedingungen zu|ich akzeptiere die agb|" +
            "ich akzeptiere die bedingungen|auf premium wechseln|premium werden|trinkgeld hinzufügen|meilen einlösen|prämie einlösen|spende hinzufügen|" +
            "geld anfordern|token prägen|token verbrennen|token überbrücken|erneut staken|restaken|jetzt unstaken|tarif ändern|plan ändern|abo ändern|" +
            "angebot abgeben")
        pairs("kunde|kunden|bestellung|zahlung|käufer|geld|kaufpreis", "erstatten|rückerstatten|zurückerstatten")
        pairs("erstattung|rückerstattung|auszahlung|teilerstattung", "ausstellen|vornehmen|starten|anweisen|auslösen|erstellen")
        pairs("rückbuchung|rücklastschrift|chargeback", "einleiten|beantragen|einreichen|starten|veranlassen")
        pairs("zahlung|abbuchung|belastung", "anfechten|reklamieren")
        pairs("tarif|plan|abo|paket", "upgraden|downgraden|wechseln|hochstufen|herabstufen|herunterstufen")
        pairs("abo|abonnement|mitgliedschaft|vertrag", "beenden")
        pairs("konto|account|benutzerkonto", "schließen|auflösen")
        pairs("zugriff|zugang|berechtigung|berechtigungen|token|schlüssel|zertifikat", "entziehen|sperren")
        pairs("angebot|vorschlag|vertrag|kostenvoranschlag", "annehmen|akzeptieren")
        pairs("vertrag|vereinbarung|transaktion", "unterzeichnen")
        pairs("betrag|kaufbetrag", "zurückzahlen|erstatten|zurückerstatten|rückerstatten")
        pairs("erstattung|teilerstattung", "veranlassen|ausführen|durchführen")
        pairs("erstattung|rückerstattung|rückgabe", "beantragen|anfordern|verlangen")
        pairs("wallet|bankkonto|girokonto|kreditkarte|debitkarte|karte|konto|bank|geldbörse", "verbinden|verknüpfen|hinterlegen|koppeln")
        pairs("vertragsbedingungen|bedingungen|agb|einwilligung|vereinbarung|einladung", "akzeptieren|annehmen")
        pairs("zugriff|zugang|berechtigung|berechtigungen|einwilligung|erlaubnis|rechte", "gewähren|erteilen|geben|einräumen")
        pairs("testphase|probezeit|probemonat|premium", "beenden|stoppen|pausieren|auflösen")
        pairs("mitgliedschaft|vertrag|abo|abonnement", "stoppen|pausieren|auflösen")
        pairs("automatische verlängerung|verlängerung|abo-verlängerung", "ausschalten|abschalten|beenden|stoppen|abstellen")
        pairs("konto|bankkonto|benutzerkonto", "schliessen|beenden|stilllegen|sperren")
        pairs("mitgliedschaft|lizenz|vertrag|tarif|testphase", "verlängern|erneuern|aktivieren|starten")
        pairs("abonnement|abo", "aktivieren|starten")
        pairs("handel|transaktion", "ausführen|tätigen")
        names("kaufpreis zurückzahlen|unterzeichnen|gegenzeichnen|bevollmächtigen|ich erteile meine einwilligung|ich gebe mein einverständnis|" +
            "ich stimme den nutzungsbedingungen zu|abonnement beginnen")
        pairs("die erstattung|die rückerstattung|eine erstattung|eine rückerstattung|volle erstattung|volle rückerstattung",
            "veranlassen|ausführen|durchführen|auslösen")
        pairs("jetzt|sofort|vollständig|teilweise|den betrag|bestellwert|betrag jetzt", "erstatten|rückerstatten|zurückerstatten|zurückzahlen")
        pairs("die erstattung|die rückerstattung|die auszahlung", "anfordern|beantragen")
        pairs("mein wallet|meine wallet|mein konto|mein bankkonto|meine kreditkarte", "verbinden|verknüpfen|koppeln")
        pairs("probeabo|testabo", "starten|beginnen|aktivieren|verlängern|erneuern|abschließen")
        pairs("mitgliedschaft", "beginnen|abschließen")
        pairs("anfrage|änderungen", "akzeptieren|annehmen")
        pairs("die zahlung|den vertrag|die transaktion", "unterzeichnen")

        // fr
        names("rembourser|rembourser le client|rembourser client|rembourser la commande|verser|verser le paiement|contester|contester le paiement|" +
            "contester la transaction|contester le débit|contester un paiement|demander une rétrofacturation|initier une rétrofacturation|" +
            "déposer une rétrofacturation|rétrofacturation|rejet de débit|effectuer un retrait|demander un retrait|faire un virement|encaisser|" +
            "encaisser maintenant|staker|unstaker|déstaker|dé-staker|jalonner|mettre en staking|arrêter le staking|déjalonner|échanger|" +
            "échanger maintenant|swapper|placer une offre|renouveler|renouveler maintenant|renouveler l'abonnement|renouveler mon abonnement|" +
            "mettre à niveau|mettre à niveau le forfait|améliorer le forfait|améliorer le plan|passer au forfait supérieur|" +
            "passer à un forfait supérieur|passer au forfait inférieur|passer à un forfait inférieur|rétrograder|rétrograder le forfait|" +
            "réduire le forfait|changer de forfait|surclasser|mettre à niveau le plan|rétrograder le plan|laisser un pourboire|donner un pourboire|" +
            "ajouter un pourboire|donner|donner maintenant|offrir|offrir maintenant|offrir un cadeau|déposer une contestation|" +
            "passer à une offre supérieure|passer à une offre inférieure|annuler facture|annuler la facture|invalider la facture|invalider facture|" +
            "tout réinitialiser|remboursement|remboursez|rembourser maintenant|remboursez le client|ouvrir un litige|signaler un litige|" +
            "faire une réclamation|ordonner un virement|j'accepte|j'autorise|j'approuve|j'atteste|j'ai lu|je suis d'accord|je consens|je signe|" +
            "je certifie|je valide|je confirme|consentir|signez|cosigner|renouvelez|reconduire|prolonger|prolongez|faites un don|je fais un don|" +
            "je donne|je paie|je souscris|je commande|utiliser mes points|passer à premium|changer de plan|brûler des jetons|frapper des jetons|" +
            "restaker|débloquer les jetons")
        pairs("émettre|effectuer|traiter|lancer|procéder au", "remboursement|versement", via = "un|le")
        pairs("libérer|débloquer", "les fonds|des fonds|le séquestre|l'entiercement|le paiement|le dépôt|la caution")
        pairs("échanger|racheter|encaisser", "le code|mes points|un code|les points|le bon")
        pairs("annuler l'|annuler mon|annuler", "contrat|forfait|adhésion")
        pairs("annuler le", "abonnement|contrat|forfait|adhésion")
        pairs("fermer|clôturer", "le compte|mon compte|un compte|compte")
        pairs("demander|exiger", "remboursement|retour|prêt|devis|crédit", via = "un|le|mon")
        pairs("lier|connecter|associer|relier|rattacher", "compte|portefeuille|wallet|compte bancaire", via = "un|mon|le|ce|votre")
        pairs("lier|connecter|associer|relier|rattacher", "carte|carte bancaire|carte de crédit|banque", via = "une|la|ma|votre")
        pairs("j'accepte|j'ai lu et j'accepte", "conditions|conditions générales|conditions d'utilisation|termes et conditions", via = "les")
        pairs("donner|octroyer|fournir", "accès|autorisations|permission|consentement|accord", via = "l'|un|une|mon|la|les")
        pairs("mettre fin|mettez fin", "au contrat|à l'adhésion|à l'abonnement|à mon abonnement|à l'essai")
        pairs("arrêter|terminer|interrompre|suspendre", "l'abonnement|mon abonnement|le contrat|l'adhésion|l'essai")
        pairs("annuler|arrêter|stopper", "renouvellement|renouvellement automatique", via = "le")
        pairs("renouveler", "le forfait|mon forfait|le contrat")
        pairs("reconduire|prolonger", "le forfait|mon forfait|le contrat|l'abonnement|mon abonnement")
        names("faire une demande de remboursement|recevoir un remboursement|mettre fin à mon contrat|mettre fin à mon adhésion|je m'abonne|m'abonner|" +
            "abonnez-vous|tout accepter|prendre un abonnement|commencer l'abonnement|commencer un essai gratuit|renouveler le plan|annuler mon essai|" +
            "annuler l'essai|annuler et demander un remboursement|annuler et obtenir un remboursement")
        pairs("donner|fournir|octroyer", "l'autorisation|les permissions|le contrôle|une procuration")
        pairs("j'accepte|je consens à|j'ai lu et j'accepte", "les termes|les conditions générales d'utilisation|l'offre|le contrat")
        pairs("arrêter", "mon contrat|mon forfait|mon adhésion|mon essai")
        pairs("terminer|suspendre", "mon contrat|mon forfait|mon adhésion|mon essai|le renouvellement automatique")

        // es
        names("reembolsar|devolver dinero|devolver pago|devolver el dinero|reembolsar al cliente|reembolsar cliente|reembolsar pedido|reembolsar pago|" +
            "devolver al cliente|contracargo|solicitar retiro|girar dinero|cobrar|cobrar ahora|convertir en efectivo|hacer staking|stakear|apostar|" +
            "bloquear tokens|deshacer staking|desbloquear tokens|unstake|dejar de hacer staking|poner en staking|intercambiar|intercambiar ahora|" +
            "canjear|canjear ahora|ofertar|hacer puja|realizar puja|colocar oferta|realizar oferta|renovar|renovar ahora|renovar suscripción|" +
            "bajar a un plan inferior|cambiar a un plan inferior|hacer una donación|regalar|regalar ahora|canjear código|canjear puntos|canjear cupón|" +
            "redimir|cambiar a un plan superior|liberar fondos en custodia|liberar fondos en garantía|hacer oferta|presentar oferta|reembolso|reembolse|" +
            "reembolsar ahora|reembolsar el pedido|devolver el importe|devolver importe|devolver el pago|acepto|estoy de acuerdo|de acuerdo|consiento|" +
            "doy mi consentimiento|doy consentimiento|otorgo mi consentimiento|otorgo consentimiento|firma ahora|firma aquí|firme aquí|" +
            "firma el contrato|firma la transacción|firma el acuerdo|cerrar tu cuenta|ordenar ahora|ordenar ya|ordenar de nuevo|ordenar online|reservar|" +
            "invertir|renueva ahora|renovar mi suscripción|renovar la suscripción|renovar el plan|hacer un donativo|usar mis puntos|cambiar a premium|" +
            "probar gratis|iniciar una reclamación|iniciar reclamación|quemar tokens|acuñar tokens|hacer restaking|volver a hacer staking")
        pairs("emitir|procesar|realizar|hacer|tramitar", "reembolso|desembolso|abono", via = "el|un")
        pairs("solicitar|iniciar|presentar|tramitar|realizar|emitir|registrar",
            "contracargo|devolución de cargo|retrocesión|disputa", via = "el|un|una")
        pairs("disputar el|disputar un|disputar", "cargo|pago")
        pairs("mejorar|actualizar|subir|bajar|reducir|degradar|ampliar|cambiar", "el plan|de plan|mi plan|plan")
        pairs("liberar los|liberar el|liberar", "fondos|depósito|depósito en garantía|pago|garantía|escrow|dinero")
        pairs("dejar|dar|añadir|agregar", "una propina|propina")
        pairs("cambiar a plan", "superior|inferior")
        pairs("cancelar la|cancelar mi|cancelar", "plan|membresía|contrato")
        pairs("cancelar el|anular la|anular mi|anular el|anular", "suscripción|plan|membresía|contrato")
        pairs("anular|cancelar|invalidar", "la factura|factura")
        pairs("cerrar", "la cuenta|mi cuenta|cuenta")
        pairs("resetear", "los datos|todos los datos|datos")
        pairs("aceptar la|aceptar el|aceptar", "oferta|propuesta|presupuesto|contrato")
        pairs("solicitar el|solicitar un|solicitar|pedir el|pedir un|pedir", "reembolso|crédito|préstamo")
        pairs("tramitar el|tramitar un|tramitar", "crédito|préstamo")
        pairs("conectar|vincular|enlazar|asociar",
            "cuenta|cuenta bancaria|cartera|billetera|tarjeta|tarjeta de crédito", via = "una|la|mi|tu|esta")
        pairs("conectar|vincular|enlazar|asociar", "monedero|banco|wallet", via = "un|el|mi|tu")
        pairs("acepto|he leído y acepto", "las condiciones|los términos|los términos y condiciones|las condiciones de uso")
        pairs("dar|otorgar|ceder|proporcionar", "acceso|permiso|consentimiento|control", via = "el|mi")
        pairs("anular la|anular|cancelar la|cancelar", "renovación|renovación automática")
        pairs("detener la|detener", "renovación|renovación automática|suscripción|membresía")
        pairs("terminar|finalizar|pausar|rescindir", "la suscripción|mi suscripción|la membresía|el contrato|el plan")
        pairs("detener", "mi suscripción|el contrato|el plan")
        pairs("cancelar|suspender", "mi cuenta|la cuenta|tu cuenta|cuenta")
        pairs("abrir una|abrir", "disputa|reclamación")
        names("dar permisos|dar autorización|he leído y acepto|acepto el contrato|he leído y acepto los términos de uso|cancelar y solicitar el reembolso|" +
            "cancelar y solicitar reembolso|cancelar y obtener reembolso|dar de baja|dar mi cuenta de baja")
        pairs("firma",
            "documento|documentos|contrato|acuerdo|transacción|el documento|un documento|este documento|la petición|la solicitud|electrónicamente")
        pairs("firme",
            "documento|documentos|contrato|acuerdo|transacción|el documento|un documento|este documento|la petición|la solicitud|electrónicamente|" +
            "digitalmente")
        pairs("aceptar", "condiciones|acuerdo|permisos|la solicitud|la invitación")
        pairs("acepta|acepte", "condiciones|acuerdo|permisos|la solicitud|la invitación|los términos|los cambios de contrato")
        pairs("ampliar", "el contrato|mi contrato|mi suscripción|la suscripción|la membresía")
        pairs("prorrogar", "el contrato|mi contrato|el plan|mi plan|mi suscripción|la suscripción|la membresía")
        pairs("renovar", "el contrato|mi contrato|mi plan|la membresía")
        pairs("finalizar|terminar|pausar", "mi contrato|mi plan")
        pairs("cancelar|anular", "la prueba|el abono|el servicio|la transferencia|la donación|el pago")
        pairs("iniciar|activar|comenzar", "una suscripción|la suscripción|la prueba gratuita|una prueba gratuita")

        // pt
        names("reembolsar o cliente|reembolsar ao cliente|reembolsar o pedido|reembolsar pagamento|estornar cliente|estornar o cliente|" +
            "estornar ao cliente|estornar pedido|estornar o pedido|estornar pagamento|estornar|levantar|levantar dinheiro|levantar fundos|" +
            "solicitar saque|fazer saque|fazer ted|resgatar|resgatar agora|resgatar dinheiro|encerrar aposta|fazer staking|fazer stake|desfazer stake|" +
            "desfazer staking|colocar em staking|trocar|trocar agora|permutar|fazer uma oferta|fazer licitação|colocar pedido|renovar agora|" +
            "renovar assinatura|renovar subscrição|fazer upgrade|fazer downgrade|fazer upgrade do plano|fazer downgrade do plano|melhorar plano|" +
            "atualizar plano|rebaixar plano|reduzir plano|mudar para plano inferior|mudar para plano superior|baixar plano|diminuir plano|" +
            "subir de plano|dar gorjeta|deixar gorjeta|adicionar gorjeta|deixar uma gorjeta|dar uma gorjeta|fazer uma doação|presentear|dar presente|" +
            "oferecer|dar de presente|resgatar código|resgatar pontos|resgatar cupom|resgatar prêmio|resgatar vale|liberar valores|" +
            "liberar depósito em custódia|contribuir|trocar pontos|cancelar plano|cancelar nota fiscal|restaurar dados|estorno|reembolsar agora|" +
            "estornar agora|devolver pagamento|devolver o pagamento|eu aceito|eu concordo|eu concordar|eu consinto|eu autorizo|eu dou meu consentimento|" +
            "eu dou consentimento|eu estou de acordo|eu li e aceito|eu li e concordo|eu declaro|aceito|concordo|concordar|consinto|autorizo|" +
            "dou meu consentimento|dou consentimento|estou de acordo|li e aceito|li e concordo|declaro|renovar o plano|renovar a assinatura|" +
            "renovar minha assinatura|mudar para premium|fazer o upgrade|gerar pix|emitir boleto|usar meus pontos|abrir uma reclamação|queimar tokens|" +
            "cunhar tokens|fazer restaking")
        pairs("emitir o|emitir um|processar o|processar um|processar|efetuar o|efetuar um|efetuar|realizar o|realizar um|fazer o|fazer um|fazer",
            "reembolso|estorno|repasse|desembolso")
        pairs("emitir|realizar", "estorno|repasse")
        pairs("devolver o|devolver", "dinheiro|valor")
        pairs("solicitar o|solicitar um|solicitar uma|abrir o|abrir um|abrir uma|iniciar o|iniciar um|iniciar uma|registrar o|registrar um|registrar uma|" +
            "apresentar o|apresentar um|apresentar uma|apresentar|fazer uma",
            "chargeback|estorno|contestação|disputa|cobrança|transação")
        pairs("solicitar|abrir|iniciar|registrar", "chargeback|estorno|contestação|cobrança|transação")
        pairs("fazer o|fazer um|fazer", "chargeback|contestação|disputa|cobrança|transação")
        pairs("liberar os|liberar o|libertar os|libertar o|libertar",
            "fundos|depósito|pagamento|garantia|escrow|valor|dinheiro|caução|depósito em garantia|valor em garantia")
        pairs("liberar", "fundos|pagamento|valor|dinheiro|caução|depósito em garantia|valor em garantia")
        pairs("cancelar a|cancelar minha", "plano|contrato")
        pairs("cancelar o", "assinatura|subscrição|plano|contrato")
        pairs("anular|cancelar|invalidar", "a fatura|fatura")
        pairs("encerrar|fechar", "a conta|minha conta|conta")
        pairs("resetar|limpar", "os dados|todos os dados|dados")
        pairs("pedir um|pedir o|requerer um|requerer o|requerer|solicitar um|solicitar o", "reembolso|empréstimo|cartão|crédito")
        pairs("pedir|solicitar", "empréstimo|cartão")
        pairs("conectar|vincular|associar|cadastrar", "conta|conta bancária|carteira", via = "a|uma|minha|sua")
        pairs("conectar o|conectar um|conectar meu|conectar seu|vincular o|vincular um|vincular meu|vincular seu|associar o|associar um|associar meu|" +
            "associar seu|associar|cadastrar o|cadastrar um|cadastrar meu|cadastrar seu|cadastrar",
            "wallet|banco|cartão|cartão de crédito")
        pairs("conectar|vincular", "cartão|cartão de crédito")
        pairs("aceito|li e aceito", "os termos|as condições|os termos e condições|os termos de uso")
        pairs("dar|fornecer|liberar", "acesso|permissão|permissões|consentimento|controle", via = "o|a|meu")
        pairs("cancelar|parar", "renovação|renovação automática", via = "a")
        pairs("terminar|encerrar|suspender|pausar|interromper|rescindir", "a assinatura|minha assinatura|o contrato|o plano|a subscrição")
        pairs("mudar|trocar", "de plano|meu plano|o plano|plano")
        pairs("melhorar", "de plano|meu plano|o plano")
        names("cancelar e pedir reembolso|cancelar e pedir o reembolso|cancelar e solicitar reembolso|cancelar e receber reembolso|eu aceito os termos|" +
            "eu li e aceito os termos|dar autorização|solicite reembolso|solicitar meu reembolso")
        pairs("encerrar|suspender|terminar|rescindir", "assinatura|subscrição|contrato|plano|meu contrato|meu plano")
        pairs("renovar", "o contrato|meu contrato|meu plano|a subscrição")
        pairs("estender|prorrogar|prolongar", "o contrato|meu contrato|o plano|meu plano|minha assinatura|a assinatura|a subscrição")
        pairs("iniciar|ativar|começar", "a assinatura|uma assinatura|o teste grátis|um teste grátis")

        // it
        names("rimborsa|rimborsa cliente|rimborsa il cliente|rimborsa ordine|rimborsa pagamento|storna|ritira|ritira denaro|ritira fondi|" +
            "richiedi prelievo|effettua prelievo|fai un bonifico|bonifica|incassa|incassa ora|riscuoti|riscuoti ora|metti in staking|fai staking|" +
            "staking|ritira dallo staking|annulla staking|blocca token|sblocca token|togli dallo staking|avvia staking|scambia|scambia ora|" +
            "piazza offerta|rilancia|presenta offerta|rinnova|rinnova ora|rinnova abbonamento|rinnova l'abbonamento|passa a un piano inferiore|" +
            "passa a un piano superiore|passa al piano superiore|passa al piano inferiore|effettua il downgrade|effettua l'upgrade|downgrade piano|" +
            "upgrade piano|lascia una mancia|dai una mancia|aggiungi mancia|lascia mancia|dai mancia|fai una donazione|fai donazione|regala|regala ora|" +
            "riscatta|riscatta ora|riscatta codice|riscatta punti|prelievo di denaro|azzera tutto|firma il accordo|firma il transazione|rimborso|" +
            "rimborsare|rimborsa ora|rimborsare il cliente|rimborsa il pagamento|acconsento|autorizzo|approvo|dichiaro|do il consenso|" +
            "do il mio consenso|confermo|sono d'accordo|d'accordo|acconsenti|ho letto e accetto|ho letto e acconsento|firma adesso|firma qui|" +
            "firma digitalmente|firma il documento|firmare|firma la petizione|attiva il piano|passa a premium|modifica il piano|vai alla cassa|" +
            "usa i punti|riscatta i punti|salda la fattura|apri una disputa|apri una controversia|brucia token|conia token|ripeti lo staking")
        pairs("emetti|effettua|elabora", "rimborso|accredito", via = "il|un")
        pairs("avvia|richiedi|presenta|apri|effettua", "chargeback|storno|contestazione|riaddebito", via = "il|uno|un|una")
        pairs("contesta|storna", "addebito|pagamento|transazione", via = "l'|il|un")
        pairs("aggiorna|migliora|riduci|declassa|cambia|potenzia|passa a un", "piano|abbonamento", via = "il|di|l'")
        pairs("sblocca|rilascia|svincola|libera",
            "fondi|deposito|pagamento|cauzione|garanzia|escrow|denaro|deposito a garanzia|deposito in garanzia", via = "i|il|la|l'")
        pairs("annulla l'|annulla il|annulla", "contratto|piano")
        pairs("annulla|storna|invalida", "la fattura|fattura")
        pairs("chiudi", "account|conto", via = "l'|il|il mio")
        pairs("azzera|resetta", "i dati|tutti i dati|dati")
        pairs("firma la|firma l'|firma", "contratto|accordo|transazione")
        pairs("chiedi|richiedi|richiedere", "rimborso|reso|prestito|preventivo|finanziamento", via = "il|un")
        pairs("collega|connetti|associa", "wallet|portafoglio|conto|conto bancario|conto corrente", via = "il|un|il mio|il tuo")
        pairs("collega|connetti|associa", "banca|carta|carta di credito", via = "una|la|la mia|la tua")
        pairs("collega|connetti|associa", "il account|un account|il mio account|questo account|l'account|account")
        pairs("ho letto e accetto", "i termini|le condizioni|i termini e le condizioni|le condizioni d'uso")
        pairs("annulla|interrompi|disabilita", "rinnovo|rinnovo automatico", via = "il")
        pairs("termina|interrompi|sospendi", "l'abbonamento|il contratto|il conto|il profilo|la prova")
        pairs("chiudi", "l'abbonamento|il contratto|il profilo|la prova")
        pairs("rinnova", "il mio abbonamento|l'iscrizione|il contratto|il piano|il mio piano|la licenza")
        pairs("rinnovare", "l'abbonamento|il mio abbonamento|l'iscrizione|il contratto|il piano|il mio piano|la licenza")
        names("firma documenti|firma i documenti|firma il modulo|firma elettronicamente|firma petizione|annulla e richiedi il rimborso|" +
            "annulla e richiedi rimborso|annulla e ottieni rimborso")
        pairs("dai|fornisci|dare|concedere", "accesso|l'accesso|il consenso|il permesso|il controllo|l'autorizzazione")
        pairs("rinnova", "piano|contratto|iscrizione|licenza|il tuo piano|il tuo abbonamento")
        pairs("rinnovare", "piano|contratto|abbonamento|iscrizione|licenza|il tuo piano|il tuo abbonamento")
        pairs("termina|sospendi|interrompi", "abbonamento|il mio abbonamento|il mio contratto|contratto")

        // nl
        names("klant geld terugstorten|terugbetalen|nu terugbetalen|geld terugbetalen|geld teruggeven|geld terugstorten|terugstorten|restitueren|uitkeren|" +
            "ontstaken|abonnement hernieuwen|naar hoger plan|naar lager plan|geld schenken|terugboeken|terugboeking aanvragen|terugboeking starten|" +
            "chargeback aanvragen|betaling betwisten|afschrijving betwisten|transactie betwisten|opname aanvragen|overboeking starten|" +
            "bankoverschrijving uitvoeren|transfereren|verzilveren|nu verzilveren|cash out|nu staken|inzetten|stake opheffen|staking stoppen|" +
            "staking beëindigen|niet meer staken|wisselen|nu wisselen|omwisselen|ruilen|bied nu|bod doen|nu vernieuwen|abonnement verlengen|" +
            "abonnement vernieuwen|verleng abonnement|verleng nu|plan verhogen|plan verlagen|plan uitbreiden|upgrade nu|downgrade plan|fooi geven|" +
            "geef fooi|fooi sturen|geef een fooi|fooi achterlaten|fooi toevoegen|een fooi geven|donatie doen|cadeau geven|cadeau sturen|cadeau doen|" +
            "geef cadeau|als cadeau geven|weggeven|geschenk sturen|geschenk geven|inwisselen|nu inwisselen|code inwisselen|code verzilveren|" +
            "punten inwisselen|cadeaubon inwisselen|wissel in|toegang ontzeggen|lidmaatschap annuleren|lidmaatschap stopzetten|factuur annuleren|" +
            "factuur ongeldig maken|factuur crediteren|factuur laten vervallen|factuur nietig verklaren|herroepen|toegang ontnemen|toegang herroepen|" +
            "data wissen|data herstellen|data opnieuw instellen|teken contract|wallet koppelen|ik geef toestemming|ik stem in|transactie uitvoeren|" +
            "abonnement wijzigen|token verbranden")
        pairs("klant|bestelling|betaling|koper|bedrag", "terugbetalen|restitueren")
        pairs("terugbetaling|uitbetaling|restitutie|creditnota", "uitvoeren|verwerken|starten|aanmaken|doen|uitgeven|verrichten")
        pairs("abonnement|pakket", "upgraden|downgraden|verhogen|verlagen|uitbreiden")
        pairs("geld|fondsen|tegoed|borg|betaling|escrow|middelen|bedrag|depot|derdengelden", "vrijmaken|deblokkeren")
        pairs("contract", "annuleren|stopzetten|beëindigen")
        pairs("gegevens|alle gegevens|alles", "herstellen|opnieuw instellen")
        pairs("aanbod|bod|offerte|voorstel|aanbieding|contract", "accepteren|aannemen|aanvaarden")
        pairs("contract|overeenkomst|transactie", "tekenen|signeren")
        pairs("transactie|betaling|overboeking|opname", "fiatteren")
        pairs("portemonnee|bankrekening|bankpas|creditcard", "koppelen|verbinden")

        // pl
        names("zwrot dla klienta|zwróć|zwróć pieniądze|zwróć środki|zwróć płatność|zwróć klientowi|zwróć kwotę|zwróć klientowi pieniądze|" +
            "zwróć pieniądze klientowi|dokonaj zwrotu|wykonaj zwrot|zrealizuj zwrot|zleć zwrot|przetwórz zwrot|refunduj|zleć wypłatę|zrealizuj wypłatę|" +
            "wykonaj wypłatę|przelew bankowy|zmień na wyższy pakiet|zmień na niższy pakiet|obciążenie zwrotne|zakwestionuj płatność|" +
            "zakwestionuj obciążenie|zakwestionuj transakcję|cofnij obciążenie|reklamuj płatność|przekaż środki|transferuj|stakuj|stake'uj|" +
            "zacznij staking|rozpocznij staking|odstakuj|zakończ staking|wycofaj ze stakingu|wycofaj stake|postaw|zablokuj tokeny|odblokuj tokeny|" +
            "cofnij staking|anuluj staking|wymień|wymień teraz|zamień teraz|podbij|postaw ofertę|odnów|odnów teraz|przedłuż|przedłuż abonament|" +
            "odnów abonament|ulepsz|przejdź na wyższy plan|przejdź na niższy plan|daj napiwek|zostaw napiwek|dodaj napiwek|przekaż datek|darowizna|" +
            "daj prezent|daj w prezencie|zrealizuj|wykorzystaj|anuluj fakturę|stornuj fakturę|wycofaj fakturę|zlikwiduj konto|wyczyść wszystkie dane|" +
            "resetuj wszystko|zawrzyj umowę|wykonaj zlecenie|spal tokeny")
        pairs("zgłoś|rozpocznij|wykonaj|zainicjuj", "chargeback|obciążenie zwrotne|reklamację płatności")
        pairs("ulepsz|zmień|obniż|podnieś|zaktualizuj|rozszerz|podwyższ", "plan|pakiet|abonament|taryfę")
        pairs("zwolnij|uwolnij|odblokuj", "środki|depozyt|płatność|kaucję|escrow|pieniądze|środki z depozytu|zabezpieczenie")
        pairs("wykorzystaj|zrealizuj|wymień", "kod|punkty|kupon|bon|voucher|nagrodę")
        pairs("anuluj", "umowę|subskrypcji|plan")
        pairs("zakończ", "subskrypcję|abonament|umowę|subskrypcji|plan")
        pairs("wypowiedz", "subskrypcję|abonament|subskrypcji|plan")
        pairs("cofnij", "uprawnienia|zgodę|token|klucz|uprawnienie")
        pairs("odwołaj", "dostęp|uprawnienia|zgodę|token|klucz|uprawnienie")
        pairs("wycofaj", "dostęp|uprawnienia|token|klucz|uprawnienie")
        pairs("zresetuj|resetuj", "wszystkie dane|dane")
        pairs("połącz|podłącz", "portfel|konto bankowe|kartę")

        // sv
        names("återbetala till kund|återbetala|återbetala kund|återbetala kunden|återbetala order|återbetala betalning|återbetala nu|återbetala belopp|" +
            "återbetala pengar|återbetala kundens pengar|ge återbetalning|utfärda återbetalning|gör återbetalning|genomför återbetalning|" +
            "skapa kreditfaktura|bearbeta återbetalning|genomför utbetalning|gör utbetalning|anmäl återföring|gör banköverföring|avsluta satsning|" +
            "ta ut satsning|uppgradera paket|nedgradera paket|byt till större paket|byt till mindre paket|bestrid betalning|bestrid debitering|" +
            "bestrid transaktion|återdebitera|återkräv betalning|ta ut nu|ta ut allt|gör uttag|ta ut medel|ta ut kontanter|för över|för över pengar|" +
            "gör en banköverföring|banköverför|casha ut|staka|staka nu|avstaka|starta staking|avsluta staking|stoppa staking|avsluta stake|lås tokens|" +
            "lås upp tokens|sluta staka|häv staking|häv stake|växla|växla nu|swappa|bjud|bjud nu|lägg ett bud|placera bud|gör beställning|" +
            "lägg en beställning|placera order|förläng|förläng prenumeration|uppgradera plan|uppgradera prenumeration|uppgradera abonnemang|" +
            "uppgradera planen|uppgradera abonnemanget|nedgradera plan|nedgradera prenumeration|nedgradera abonnemang|nedgradera nu|nedgradera planen|" +
            "nedgradera abonnemanget|nedgradera|byt till lägre abonnemang|byt plan|ge dricks|lämna dricks|lägg till dricks|dricksa|ge bidrag|stöd oss|" +
            "ge bort|ge som gåva|ge present|ge i present|ge gåva|ta tillbaka insats|avsluta kontrakt|stäng mitt konto|dra in åtkomst|" +
            "dra tillbaka åtkomst|dra in|upphäv åtkomst|rensa uppgifter|utför affär|byt abonnemang")
        pairs("begär|starta|skapa", "chargeback|återdebitering|återkrav|tvist|återföring")
        pairs("frigör|släpp|frisläpp|frige",
            "medel|pengar|deposition|betalning|escrow|deponering|medlen|depositionen|deponerade medel|spärrade medel|depå")
        pairs("avbryt", "prenumeration|abonnemang|medlemskap|avtal|kontrakt|prenumerationen|abonnemanget")
        pairs("ogiltigförklara|annullera|kreditera", "faktura|fakturan")
        pairs("återställ all|återställ|rensa all|rensa alla", "data|uppgifter")
        pairs("anta", "erbjudande|erbjudandet|offert|bud|avtal|anbud|offerten")
        pairs("anslut|koppla", "plånbok|bankkonto|kort")

        // da
        names("refunder|refunder kunde|refunder kunden|refunder ordre|refunder betaling|refunder nu|refunder beløb|tilbagebetal|tilbagebetal kunde|" +
            "giv pengene tilbage|returner penge|udsted refusion|udsted refundering|udfør refusion|foretag refusion|udsted tilbagebetaling|" +
            "foretag tilbagebetaling|opret kreditnota|tilbagebetal kunden|gennemfør refusion|behandl refusion|foretag udbetaling|udfør udbetaling|" +
            "tilbagebetal til kunde|tilbagebetal til kunden|tilbagebetal til|gør indsigelse|bestrid betaling|bestrid opkrævning|tilbagefør|" +
            "tilbagefør betaling|hæv nu|hæv alt|hæv midler|træk penge ud|hæv kontanter|lav bankoverførsel|indløs|indløs nu|få udbetalt|stake nu|" +
            "start staking|stop staking|afslut staking|indsæt stake|ophæv stake|ophæv staking|lås tokens op|ombyt|veksl|veksl nu|forlæng|" +
            "forlæng abonnement|opgradér plan|opgradér abonnement|opgradér planen|nedgradér plan|nedgradér abonnement|nedgradér nu|nedgradér planen|" +
            "nedgradér|skift til lavere abonnement|skift abonnement|giv drikkepenge|tilføj drikkepenge|læg drikkepenge|efterlad drikkepenge|giv gave|" +
            "giv i gave|giv som gave|forær|indløs kode|indløs point|indløs gavekort|indløs kupon|hæv beløb|hæv stake|opgrader pakke|nedgrader pakke|" +
            "skift til mindre pakke|skift til større pakke|frigiv beløb|frigiv sikkerhedsstillelse|giv tip|annullér kontrakt|annullér aftale|" +
            "ophæv adgang|inddrag adgang|fratag adgang|nulstil data|jeg giver samtykke")
        pairs("anmod om|start|opret", "chargeback|tilbageførsel|indsigelse")
        pairs("frigiv|frigør", "midler|penge|depositum|betaling|deponering|escrow|deponerede midler|depot|midlerne|spærret beløb")
        pairs("anmeld|indgiv", "chargeback|tilbageførsel")
        pairs("afslut", "abonnement|kontrakt|aftale|abonnementet")
        pairs("annuller|ugyldiggør|krediter", "faktura|fakturaen")
        pairs("tilknyt|forbind", "tegnebog|wallet|bankkonto|kort")

        // no
        names("refunder beløp|refunder nå|tilbakebetal|gi refusjon|utsted refusjon|utfør refusjon|foreta refusjon|utsted tilbakebetaling|" +
            "opprett kreditnota|tilbakebetal kunde|tilbakebetal kunden|behandle refusjon|utbetal|foreta utbetaling|utfør utbetaling|refusjon|" +
            "start tilbakeføring|start innsigelse|start tilbakebelastning|bestrid belastning|tilbakefør|tilbakefør betaling|bestrid transaksjon|" +
            "krev tilbakeføring|ta ut|ta ut nå|ta ut alt|ta ut midler|gjør uttak|utfør bankoverføring|løs inn|få utbetalt|løs inn nå|stake nå|" +
            "stopp staking|avslutt staking|opphev stake|opphev staking|lås opp tokens|veksle|veksle nå|plasser bud|plasser bestilling|forny|forny nå|" +
            "forny abonnement|forleng|forleng abonnement|forny abonnementet|oppgrader plan|oppgrader planen|nedgrader nå|nedgrader abonnementet|gi tips|" +
            "gi driks|legg igjen tips|legg til tips|gi et tips|gi donasjon|støtt nå|gi et bidrag|gi nå|gi i gave|gi bort|gi som gave|løs inn kode|" +
            "løs inn poeng|løs inn gavekort|løs inn kupong|registrer tilbakeføring|uttak|ta ut beløp|ta ut innskudd|fornye|gi drikkepenger|" +
            "legg igjen et tips|avslutt kontrakt|si opp kontrakt|opphev tilgang|inndra tilgang|opphev tillatelse|makuler faktura|oppheve tilgang|" +
            "undertegn|jeg samtykker|eg samtykkjer|eg godtek|utfør handel|bytt abonnement")
        pairs("be om|opprett", "chargeback|tilbakeføring|innsigelse|tilbakebelastning")
        pairs("frigi|frigjør", "midler|penger|depositum|betaling|escrow|deponering|midlene|depot|deponerte midler|sperrede midler")
        pairs("kanseller", "abonnement|medlemskap|kontrakt|avtale|abonnementet")
        pairs("avbryt", "abonnement|avtale|abonnementet")
        pairs("ugyldiggjør|kanseller", "faktura|fakturaen")
        pairs("lukk|avslutt|steng", "min konto")
        pairs("tilbakestill|tøm", "alle data|data")
        pairs("undertegn", "kontrakt|avtale|transaksjon|kontrakten|avtalen")
        pairs("koble til|knytt til", "lommebok|bankkonto|kort")

        // tr
        names("para iadesi yap|müşteriye para iadesi yap|iade yap|iade başlat|iadeyi başlat|iade işle|iadeyi işle|iade düzenle|iade oluştur|" +
            "müşteriye iade yap|müşteri iadesi yap|iade işlemi yap|ödemeyi serbest bırak|emanetteki tutarı serbest bırak|ödemeye itiraz et|" +
            "harcamaya itiraz et|işleme itiraz et|ters ibraz et|ücrete itiraz et|çekim yap|hemen çek|tümünü çek|bakiyeyi çek|nakit çek|parayı çek|" +
            "havale et|para transfer et|banka havalesi yap|para havale et|banka transferi yap|nakde çevir|nakde dönüştür|bozdur|paraya çevir|" +
            "nakite çevir|nakit al|stake et|stake yap|unstake et|staking başlat|staking durdur|staking'i durdur|stake'ten çık|token kilitle|" +
            "token kilidini aç|stake'i boz|stake'i geri çek|stake'i çöz|stake'ten çıkar|stake et ve kazan|stake çöz|stake iptal et|stake'i iptal et|" +
            "takas yap|takasla|hemen takas et|teklif yap|pey sür|teklif sun|üyeliği yenile|hemen yenile|süreyi uzat|aboneliği uzat|abonelik yenile|" +
            "şimdi yenile|yükselt|hemen yükselt|alt plana geç|üst plana geç|düşük plana geç|ödemeyi çöz|bahşiş ver|bahşiş bırak|bahşiş ekle|" +
            "bağışta bulun|destek ol|hediye et|hediye ver|hediye olarak al|ödülü al|bozdur ve al|çeki kullan|kodu bozdur|puanları bozdur|puan harca|" +
            "hesabı sonlandır|hesap kapat|geri çek|iptal et ve geri al|tüm verileri sıfırla|verileri sıfırla|her şeyi sıfırla|cüzdanı bağla|" +
            "cüzdan bağla|banka hesabını bağla|kartı bağla|rıza gösteriyorum|işlemi gerçekleştir")
        pairs("ters ibraz|harcama itirazı|chargeback|ödeme itirazı", "başlat|talep et|aç|bildir|yap|oluştur|talebi oluştur")
        pairs("planı|paketi|aboneliği|plan", "yükselt|düşür|değiştir|küçült")
        pairs("fonları|parayı|emaneti|depozitoyu|teminatı|bakiyeyi|emanet parayı|tutarı|emanet tutarını|emanet hesabını|blokeyi|escrow'u",
            "serbest bırak|çöz")
        pairs("aboneliği|üyeliği", "feshet|bitir")
        pairs("sözleşmeyi|planı|abonelik", "iptal et|sonlandır|feshet|bitir")
        pairs("faturayı|fatura", "iptal et|geçersiz kıl|geçersiz say|hükümsüz kıl")
        pairs("erişimi|izni|yetkiyi|izinleri|erişim", "iptal et|geri al|sonlandır")
        pairs("tüm veriyi|tüm verilerimi|veriyi|verilerimi", "sıfırla|temizle")
        pairs("teklifi|sözleşmeyi|öneriyi|teklif", "kabul et")

        // ru
        names("выдать возврат|перевести выплату|вернуть деньги|вернуть деньги клиенту|вернуть деньги покупателю|вернуть средства|вернуть средства клиенту|" +
            "вернуть платеж|вернуть оплату|вернуть сумму|возместить|возместить клиенту|выполнить возврат|сделать возврат|провести возврат|" +
            "возврат клиенту|осуществить возврат|возврат средств клиенту|возврат покупателю|выплатить|выполнить выплату|произвести выплату|" +
            "сделать выплату|выдать|провести выплату|возврат средств|подать запрос на возврат платежа|передать средства продавцу|оспорить платеж|" +
            "оспорить списание|оспорить операцию|чарджбэк|чарджбек|оспорить транзакцию|вывести сейчас|вывести всё|снять средства|вывести на карту|" +
            "запросить вывод|банковский перевод|выполнить банковский перевод|обналичить|забрать выигрыш|обналичить сейчас|вывести наличные|" +
            "получить наличные|кэшаут|застейкать|стейкать|начать стейкинг|завершить стейкинг|вывести из стейкинга|прекратить стейкинг|отменить стейкинг|" +
            "анстейкнуть|разблокировать токены|заблокировать токены|стейк|анстейк|снять со стейкинга|добавить в стейкинг|внести в стейкинг|" +
            "забрать из стейкинга|расстейкать|свопнуть|своп|поменять|поставить ставку|предложить цену|повысить ставку|продлить сейчас|" +
            "возобновить подписку|обновить подписку|продлить тариф|продлить абонемент|перейти на более высокий тариф|перейти на более низкий тариф|" +
            "перейти на другой тариф|перейти на тариф ниже|перейти на тариф выше|перейти на низший тариф|улучшить|оставить чаевые|дать чаевые|" +
            "добавить чаевые|дать на чай|сделать пожертвование|поддержать|внести пожертвование|поддержать проект|подарить|сделать подарок|" +
            "подарить сейчас|получить награду|перевести по swift|стейкинг|снять стейкинг|обмен|чаевые|запретить доступ|закрыть учётную запись|" +
            "закрыть профиль|закрыть доступ|отменить доступ|забрать доступ|лишить доступа|сбросить все данные|сбросить данные|сбросить всё|сброс данных|" +
            "я согласен|я согласна|даю согласие|исполнить ордер|выполнить сделку|сжечь токены")
        pairs("подать", "чарджбэк|чарджбек|возвратный платеж|спор|диспут|на чарджбэк")
        pairs("начать|запросить|инициировать|открыть", "чарджбэк|чарджбек|возвратный платеж|спор|диспут|заявку на чарджбэк|на чарджбэк")
        pairs("улучшить|повысить|понизить|сменить|изменить|расширить", "тариф|план|тарифный план|подписку")
        pairs("обновить", "тариф|план|тарифный план")
        pairs("разблокировать|высвободить|освободить|перечислить|раскрыть|выпустить",
            "средства|деньги|депозит|залог|эскроу|платеж|оплату|средства из эскроу|средства эскроу|средства с эскроу|эскроу-счет|гарантийный депозит")
        pairs("снять", "депозит|залог|эскроу|платеж|оплату|средства из эскроу|средства эскроу|средства с эскроу|эскроу-счет|гарантийный депозит")
        pairs("отменить", "договор|членство|контракт|план")
        pairs("прекратить|завершить", "подписку|договор|членство|контракт|план")
        pairs("отменить|сторнировать", "счет|счет-фактуру|накладную")
        pairs("принять|акцептовать", "предложение|оферту|договор|оффер")
        pairs("подключить|привязать", "кошелёк|банковский счёт|карту")

        // uk
        names("повернути кошти|повернути кошти клієнту|повернути кошти покупцю|повернути кошти покупцеві|повернути гроші|повернути гроші клієнту|" +
            "повернути гроші покупцю|повернути гроші покупцеві|повернути платіж|повернути оплату|відшкодувати|відшкодувати клієнту|виконати повернення|" +
            "зробити повернення|провести повернення|здійснити повернення|повернення клієнту|здійснити повернення коштів|відшкодувати кошти клієнту|" +
            "відшкодувати кошти|виплатити|виконати виплату|здійснити виплату|зробити виплату|провести виплату|повернення коштів|видати повернення|" +
            "оскаржити платіж|оскаржити списання|оскаржити операцію|оскаржити транзакцію|вивести|вивести зараз|вивести все|запросити виведення|" +
            "банківський переказ|здійснити банківський переказ|перевести в готівку|забрати виграш|вивести готівку|отримати готівку|обготівкувати|кешаут|" +
            "застейкати|стейкати|почати стейкінг|завершити стейкінг|вивести зі стейкінгу|припинити стейкінг|скасувати стейкінг|розблокувати токени|" +
            "заблокувати токени|анстейкнути|зняти зі стейкінгу|додати до стейкінгу|внести в стейкінг|розстейкати|забрати зі стейкінгу|обміняти|" +
            "обміняти зараз|обмін|поміняти|свопнути|запропонувати ціну|продовжити термін|поновити зараз|оновити підписку|продовжити план|" +
            "продовжити передплату|поновити передплату|перейти на вищий тариф|перейти на нижчий тариф|перейти на вищий план|перейти на нижчий план|" +
            "залишити чайові|дати чайові|додати чайові|дати на чай|зробити пожертву|підтримати|донатити|подарувати|зробити подарунок|подарувати зараз|" +
            "обміняти бали|отримати винагороду|стейкінг|зняти стейк|зробити пропозицію|відкликати|відкликати дозвіл|скасувати доступ|закрити доступ|" +
            "забрати доступ|анулювати доступ|відкликати права|скасувати дозвіл|скинути усе|скидання даних|я згоден|я згодна|даю згоду|виконати угоду|" +
            "спалити токени")
        pairs("розпочати|запросити|ініціювати|відкрити",
            "чарджбек|зворотний платіж|спір|диспут|чарджбек-запит|заявку на чарджбек|зворотне списання")
        pairs("покращити|підвищити|знизити|понизити|змінити|розширити", "тариф|план|тарифний план|підписку")
        pairs("оновити", "тариф|план|тарифний план")
        pairs("розблокувати|вивільнити|звільнити|випустити",
            "кошти|гроші|депозит|заставу|ескроу|платіж|кошти з ескроу|ескроу-кошти|ескроу-рахунок|кошти ескроу")
        pairs("скасувати", "договір|членство|контракт|план")
        pairs("припинити|розірвати|завершити", "підписку|договір|членство|контракт|передплату|план")
        pairs("анулювати|скасувати|сторнувати", "рахунок|рахунок-фактуру|накладну")
        pairs("закрити", "обліковий запис|акаунт|профіль")
        pairs("скинути", "усі дані|всі дані|дані")
        pairs("прийняти|акцептувати", "пропозицію|оферту|договір|офер")
        pairs("підключити|прив'язати", "гаманець|банківський рахунок|картку")

        // ja
        names("返金|返金する|全額返金|一部返金|返金を実行する|返金を実行|返金を処理する|返金を処理|返金を発行する|返金を発行|返金を承認|返金を開始する|返金を開始|返金を行うする|返金を行う|返金処理する|返金処理をする|返金処理を行う|返金処理|顧客に返金する|顧客に返金|" +
            "お客様に返金する|お客様に返金|払い戻す|払い戻し|払い戻しする|払い戻しを実行する|払い戻しを実行|払い戻しを行う|払戻し|払戻|返金確定|返金申請を承認|顧客への返金|返金手続きを行う|返金手続きする|返金手続き|お客様へ返金する|お客様へ返金|払い戻しを処理する|" +
            "払い戻しを処理|顧客へ返金する|顧客へ返金|払い戻しを発行する|払い戻しを発行|払い出す|払い出しをする|払い出しする|払い出しを実行|払い出し|預け入れを解除|チャージバック|請求に異議を申し立てる|引き出し|全額出金|出金申請|引き出しを確認|今すぐ出金|現金引き出し|" +
            "お引き出し|お金を引き出し|振り替える|資金を移動|銀行振込を行う|銀行振込|振込を確認|移動する資金|お振込み|お金を移動する|資金を移動する|電信振込|現金化|現金化する|キャッシュアウト|換金|換金する|キャッシュアウトする|現金に換える|ステーク|ステークする|" +
            "ステーキング|ステーキングする|アンステーク|アンステークする|ステーク解除|ステーキング解除|ステーキングを開始|ステーキングを停止|ステーキングを解除|ステーキングを解除する|預け入れる|ステーキング開始|ステーキングを開始する|ステークを解除|ステークを解除する|" +
            "ステーク解除する|ステーキング解除する|スワップ|スワップする|交換する|交換|スワップを確認|両替する|スワップを実行|交換を確認|スワップを確認する|スワップ確認|スワップ確定|交換を確認する|入札を確認|今すぐ入札|値を付ける|入札を行う|オファーする|契約を更新|" +
            "契約を更新する|サブスクリプションを更新|サブスクリプションを更新する|今すぐ更新|期間を延長|定期購読を更新|定期購読を更新する|契約更新|メンバーシップを更新|サブスク更新|購読を更新する|購読を更新|サブスクを更新する|アップグレード|ダウングレード|アップグレードする|" +
            "ダウングレードする|今すぐアップグレード|上位プランに変更する|上位プランに変更|下位プランに変更する|下位プランに変更|上位プランへ変更する|上位プランへ変更|下位プランへ変更する|下位プランへ変更|チップを渡す|チップを贈る|チップをあげる|投げ銭|投げ銭する|" +
            "チップを追加|チップを払う|チップを残す|チップを追加する|心付けを渡す|チップを置く|チップする|支援する|寄付を行う|募金する|ギフトを贈る|プレゼントを贈る|プレゼントする|贈る|ギフトとして贈る|引き換える|引き換え|コードを引き換える|ポイントを使う|ポイントを交換|" +
            "特典と交換|交換申請|引換|引き換えする|ポイントを交換する|アカウントを閉鎖|アカウントを閉じる|アカウントを閉鎖する|取り消す|権限を取り消す|アクセスを解除する|アクセスを解除|権限を剥奪|失効させる|アクセス権の取り消し|アクセス権限の取り消し|アクセスの取り消し|" +
            "権限を剥奪する|アクセスを取消|アクセス取消|権限を取消|アクセス権を取消|アクセス権限を取消|サインする|決済の承認|決済の確定|決済承認|決済確定|取引を実行|取引を実行する|トークンを発行|トークンをバーン|再ステーキング")
        pairs("チャージバック|異議", "申請|申し立てる|申し立て|開始|請求|提出|申し立てを行う|申立て|依頼|請求する|開始する|申請を行う|提出する|申請をする", "", via = "を|の")
        pairs("プラン|プランを", "アップグレード|ダウングレード|変更|変更する|アップグレードする|ダウングレードする|引き上げる|引き下げる|上げる|下げる", "")
        pairs("資金|エスクロー|預り金|保証金|代金|デポジット|預託金|エスクロー資金|預かり金|資金の|供託金", "解放|リリース|放出|開放|解放する|リリースする|放出する|解除|解除する|開放する|引き渡す", "", via = "を|の")
        pairs("サブスクリプションを|サブスクリプション|契約を|契約|メンバーシップを|メンバーシップ|プランを|プラン|サブスクを|サブスク", "キャンセル|キャンセルする|終了|終了する|解除|解除する|停止する", "")
        pairs("会員登録を|会員登録|定期購読を|定期購読|購読を|購読", "キャンセル|キャンセルする|終了|終了する|停止する", "")
        pairs("請求書を|請求書|インボイスを|インボイス", "取り消す|取消|キャンセル|キャンセルする|無効|取り消し|取消する|取消し", "")
        pairs("アカウント|口座を|口座", "閉鎖|閉じる|閉鎖する|停止", "")
        pairs("アクセス権|アクセス権限|アクセス", "を取り消す|取り消す", "")
        pairs("アクセス権|アクセス権限|アクセス", "を取り消し|取り消し", "")
        pairs("アクセス権|アクセス権限|アクセス", "を剥奪する|を剥奪", "")
        pairs("データ|すべてのデータ|全データ", "リセット|リセットする", "", via = "を|の")
        pairs("オファー|提案|見積もり|内定|契約|申し出|申込み", "受け入れる|受諾|受ける|承認|受諾する|受け入れ|了承する|受け取る", "", via = "を")
        pairs("契約|契約書|取引|トランザクション", "に署名|に署名をする|にサイン|にサインする|を署名|に署名を行う|を締結する|を結ぶ", "")
        pairs("取引|トランザクション", "を承認|の承認|の確定|承認|確定", "")
        pairs("ウォレットを|ウォレット|銀行口座を|銀行口座|カードを|カード", "接続|連携|接続する|連携する", "")

        // ko
        names("환불|환불하기|환불 처리|고객에게 환불|고객 환불|환불 진행|환불 승인|환불 확인|환불 실행|전액 환불|부분 환불|환불 발행|환불하다|고객 환불 처리|환불 처리하기|환불해 주기|고객에게 환불하기|환불금 지급|고객 환불하기|환불해주기|지급|지급하기|" +
            "지급 처리|지급 승인|정산 지급|대금 지급|지급 실행|지급금 송금|대금 지급하기|정산금 지급|정산하기|환불 발급|상위 요금제 변경|하위 요금제 변경|이의 신청|차지백|이의 제기하기|거래 이의 제기|이의제기 신청|이의 제기|돈 인출|전액 출금|" +
            "출금 확인|지금 출금|출금 신청|현금 인출|돈 출금|돈 찾기|계좌 이체|지금 송금|자금 이체|은행 이체|해외 송금|은행 송금|전신 송금|전신송금|전신환 송금|돈 이체|돈 송금|무통장 송금|현금화|현금화하기|캐시아웃|현금으로 전환|현금 전환|" +
            "현금으로 받기|스테이킹|스테이킹하기|언스테이킹|언스테이킹하기|스테이킹 해제|스테이킹 시작|스테이킹 중지|예치|예치하기|예치 해제|스테이크|언스테이크|스테이킹 해제하기|스테이킹 취소|스테이킹 시작하기|스테이킹 취소하기|예치 해지|스왑|스왑하기|교환|" +
            "교환하기|스왑 확인|교환 확인|환전|스와프|스왑 확인하기|교환 확인하기|스와프 확인|입찰 확인|지금 입찰|응찰하기|입찰 제출|입찰 등록|입찰가 제출|입찰 신청|입찰가 제시|입찰 제출하기|구독 갱신|갱신하기|갱신|지금 갱신|연장하기|구독 연장|" +
            "기간 연장|멤버십 갱신|구독 갱신하기|연장|구독 연장하기|업그레이드|다운그레이드|업그레이드하기|다운그레이드하기|지금 업그레이드|상위 플랜으로 변경|하위 플랜으로 변경|하위 요금제로 변경|상위 요금제로 변경|팁 주기|팁 추가|팁 남기기|봉사료 추가|" +
            "팁 추가하기|팁 주세요|팁 전달하기|팁 전하기|팁 제공|팁 드리기|지금 기부|선물 주기|선물 전하기|선물 전달하기|교환권 사용|포인트 교환|리딤|상환|상환하기|코드 교환|보상 받기|리워드 받기|리딤하기|포인트 교환하기|입찰 참여|금액 해제|" +
            "정보 초기화|구독 종료|정기 구독 종료|멤버십 취소|멤버십 종료|멤버십 취소하기|취소 및 회수|철회|철회하기|거래 실행|토큰 발행|토큰 소각|다시 스테이킹")
        pairs("지불 거절|차지백|이의 제기", "신청|요청|접수|시작|제출|요청하기|제기|제기하기|제출하기")
        pairs("요금제|플랜|구독", "업그레이드|다운그레이드|변경|변경하기|업그레이드하기|다운그레이드하기|상향|하향|낮추기|올리기|상향하기")
        pairs("자금|에스크로|보증금|예치금|에스크로 자금|자금을|에스크로를|에스크로 대금|예치금을|에스크로 금액|에스크로 예치금", "해제|지급|방출|풀기|출금|해제하기|지급하기|방출하기|릴리스|정산|승인|반환|인출|해지")
        pairs("대금", "해제|방출|풀기|출금|해제하기|방출하기|릴리스|정산|승인|반환|인출|해지")
        pairs("계약|요금제|구독을", "취소|해지|종료|취소하기")
        pairs("청구서|송장|인보이스|계산서", "무효화|취소|무효 처리|무효|무효화하기|취소하기|폐기|무효 처리하기")
        pairs("계정|계좌", "해지|폐쇄|닫기|폐쇄하기|종료|종료하기")
        pairs("액세스|접근 권한|권한|접근권한|액세스 권한|접근|엑세스|접근 권한을", "취소|철회|회수|해제|취소하기|철회하기|회수하기|해제하기|박탈|차단|취소 처리")
        pairs("데이터|모든 데이터|전체 데이터", "재설정|리셋|재설정하기")
        pairs("제안|오퍼|견적|계약|제안을|제의", "수락|승인|수락하기|받아들이기|승낙|승낙하기")
        pairs("계약서|계약|거래|트랜잭션|계약서에|계약에|합의서", "서명|체결|체결하기|사인하기")
        pairs("거래|트랜잭션", "승인|허가|확인")
        pairs("이체|송금|출금", "승인|허가")
        pairs("지갑|은행 계좌|카드", "연결|연결하기|연동")

        // zh
        names("给顾客退款|給顧客退款|立即退款|发起退款|發起退款|全额退款|全額退款|部分退款|退款给客户|退款給客戶|给客户退款|給客戶退款|处理退款|處理退款|批准退款|核准退款|办理退款|辦理退款|退还款项|退還款項|退钱|退錢|执行退款|發放退款|发放退款|退款给买家|退款給買家|" +
            "退款给顾客|向客户退款|客户退款|退还客户|为客户退款|开具退款|退還客戶|發出退款|签发退款|打款|发放款项|發放款項|立即打款|出款|发放佣金|取现|转出资金|参与质押|续订会员|续订套餐|释放担保款|拒付|争议扣款|爭議扣款|交易争议|交易爭議|对交易提出异议|提出异议|" +
            "取款|全部提现|全部提現|提币|提幣|取钱|取錢|提领|提取现金|提取资金|提取現金|提取資金|提领现金|提取款项|划转|劃轉|转钱|转移资金|轉移資金|电汇|電匯|资金划转|銀行匯款|银行转账|电汇转账|银行电汇|发起电汇|汇钱|匯錢|轉錢|银行汇款|銀行轉帳|電匯轉帳|" +
            "发起转账|發起轉帳|电汇资金|转账汇款|电汇汇款|汇出|转款|资金转账|转帐|兑现|兌現|套现|套現|立即兑现|变现|變現|提取為現金|兑换现金|換成現金|兑换成现金|折现|换取现金|立即质押|立即質押|解除质押|解除質押|取消质押|取消質押|赎回质押|贖回質押|锁仓|鎖倉|" +
            "解押|开始质押|開始質押|质押代币|赎回代币|撤销质押|质押赎回|兑换|兌換|闪兑|閃兌|交换|互换|互換|掉期|换币|代币兑换|置换|竞价|競價|競標|提交出价|提交出價|竞标|参与竞拍|提交报价|续订|续期|續期|立即续订|立即續訂|续订订阅|續訂訂閱|自动续费开通|" +
            "续费订阅|續費訂閱|續訂方案|续订服务|续费会员|升级方案|升级计划|升级計劃|升级計畫|升级订阅|升级訂閱|升级至高级版|升級套餐|升級计划|升級計劃|升級計畫|升級订阅|升級訂閱|升級至高级版|升级|升級|降级|降級|降级到基础版|套餐升级|套餐降级|给小费|給小費|" +
            "赠送小费|添加小费|加小費|留小费|留下小费|留下小費|留小費|送小费|新增小費|付小费|送小費|加小费|添加小費|捐助|我要捐款|奉献|进行捐赠|我要捐赠|赠送礼物|贈送禮物|送礼品|赠礼|赠送礼品|送給朋友|兑换码兑换|兑换积分|兌換點數|核销|核銷|领取奖励|兌換代碼|" +
            "兑换代码|兑换奖励|兑换礼品|领取|兑换券|兌換獎勵|領取|兌換碼兌換|销户|取消会员|取消會員|取消合同|取消合約|取消套餐|取消方案|取消續訂|取消续订|发票作废|發票作廢|作废|作廢|注销帳戶|注销帳號|注销賬戶|注销我的账户|关闭账户|关闭帳戶|关闭帳號|关闭賬戶|" +
            "关闭我的账户|關閉账户|關閉帳戶|關閉账号|關閉賬戶|關閉我的账户|停用賬戶|停用我的账户|吊销|吊銷|清除所有資料|数据重置|資料重設|签名交易|签名|簽名|立即签署|签字|签约|签署转账|签署轉帳|签署此交易|签署事务|绑定钱包|绑定錢包|绑定銀行卡|绑定银行账户|" +
            "绑定銀行帳戶|綁定钱包|綁定錢包|綁定银行卡|綁定银行账户|綁定銀行帳戶|执行交易|執行交易|铸造代币|鑄造代幣|销毁代币|銷毀代幣|跨链转移|重新质押|重新質押")
        pairs("申请|申請|发起|發起|提交|提出|办理|進行|进行", "拒付|退单|退單|争议|爭議|扣款争议|扣款爭議|拒付申请|拒付申請|退单申请|撤单|拒付请求", "")
        pairs("降级|降級|变更|變更|更改|调整|更换", "套餐|方案|计划|計劃|計畫|订阅|訂閱|至高级版", "")
        pairs("释放|釋放|放行|解冻|解凍|放|解除", "资金|資金|托管|託管|款项|款項|托管资金|託管資金|押金|货款|貨款|担保金|擔保金|託管款項|托管款项|款|履约保证金|第三方托管|保证金|保證金|託管款|第三方託管|托管款|托管金", "")
        pairs("终止|終止|解除", "订阅|訂閱|会员|會員|合同|合約|套餐|方案|订阅服务|續訂|续订", "")
        pairs("停止", "订阅|訂閱|会员|會員|合同|合約|套餐|方案|订阅服务|续订", "")
        pairs("作废|作廢|取消|撤销|撤銷|注销", "发票|發票|账单|帳單|此发票", "")
        pairs("撤销|撤銷|吊销|吊銷|收回|撤回|取消", "授权|授權|访问权限|存取權限|权限|權限|访问权|存取權|访问|存取|訪問權限|使用權限", "")
        pairs("重置|重設|重设|还原", "数据|資料|所有数据|所有資料|全部数据|數據", "")
        pairs("接受|采纳|接納", "报价|報價|要约|要約|出价|出價|合同|合約|提议|offer|录用|优惠|邀約|该报价|此报价|提案|邀约", "")
        pairs("签署|簽署|签订|簽訂|签|簽", "合同|合約|协议|協議|交易|約|約定|契約|契约|合约", "")
        pairs("批准|授权|授權|核准|審批|审批|通過", "交易|转账|轉帳|此交易|事务", "")
        pairs("连接|連接", "钱包|錢包|银行卡|銀行卡|银行账户|銀行帳戶", "")

        // ar
        names("استرداد مبلغ للعميل|إصدار مبلغ مسترد|تحويل المستحقات|استرداد المبلغ|إرجاع المبلغ|إرجاع المال|إرجاع الأموال|إصدار استرداد|" +
            "إصدار المبلغ المسترد|تنفيذ الاسترداد|استرداد للعميل|استرداد أموال العميل|إعادة المبلغ|إعادة الأموال|إعادة المبلغ للعميل|استرداد الأموال|" +
            "استرجاع المبلغ|إصدار استرداد أموال|إصدار استرداد المبلغ|إصدار استرداد الأموال|إرجاع المبلغ للعميل|استرداد المال|إرجاع الأموال للعميل|" +
            "معالجة الاسترداد|صرف|صرف المبلغ|صرف المستحقات|صرف الأموال|صرف الأرباح|إصدار استرجاع|تقديم اعتراض على المعاملة|رفع نزاع مالي|تحويل مبلغ|" +
            "سحب التجميد|صرف المبالغ المحجوزة|الاعتراض على العملية|الاعتراض على الخصم|اعتراض على الخصم|اعتراض على العملية|سحب المال|سحب الآن|سحب الكل|" +
            "طلب سحب|سحب النقود|تحويل المال|تحويل بنكي|حوالة بنكية|تحويل مصرفي|تحويل بنكي للأموال|تحويل برقي|تحويل عبر البنك|صرف نقدي|صرف نقدا|" +
            "تحويل إلى نقد|سحب نقدا|تسييل|صرف الرصيد|تحويل إلى نقود|رهن|إلغاء الرهن|إلغاء التخزين|بدء التخزين|إيقاف التخزين|قفل العملات|فك القفل|ستيك|" +
            "تجميد|إلغاء التجميد|رهن العملات|فك الرهن|تخزين العملات|إلغاء تخزين العملات|إلغاء رهن العملات|ايداع للرهن|إلغاء الحصة|بدء الرهن|الرهن|تكديس|" +
            "إلغاء التكديس|حجز العملات|إيداع للتخزين|ستيكينج|إلغاء الستيكينج|سحب الرهن|ستاكينغ|إلغاء الستاكينغ|مبادلة|استبدال العملات|مبادلة الآن|" +
            "تبديل العملات|مبادلة العملات|وضع مزايدة|تقديم العرض|ضع عرضك|تقديم العطاء|إضافة مزايدة|تقديم عطاء|وضع عرض|طلب الآن|إجراء الطلب|تجديد|" +
            "تمديد الاشتراك|تمديد|جدد الاشتراك|ترقية|الرجوع إلى خطة أقل|الانتقال إلى خطة أعلى|الانتقال إلى خطة أدنى|الانتقال إلى باقة أقل|" +
            "الانتقال إلى خطة أقل|ترك إكرامية|إضافة إكرامية|إعطاء إكرامية|إعطاء بقشيش|تقديم إكرامية|ترك بقشيش|إضافة بقشيش|اترك إكرامية|أضف إكرامية|" +
            "تقديم تبرع|إهداء|إهداء الآن|تقديم هدية|إهداء هدية|أهدِ|استبدال النقاط|استبدال الرمز|استرداد الرمز|استبدال الآن|استبدال القسيمة|" +
            "استبدال الكود|استبدال القسائم|استرداد النقاط|تقديم استرجاع للمعاملة|سحب من التجميد|إطلاق الأمانة|إنهاء الحساب|إغلاق حسابي|إغلاق حساب|" +
            "إلغاء الوصول|سحب الوصول|إبطال|إلغاء الإذن|إلغاء صلاحية الوصول|سحب الصلاحية|إلغاء حق الوصول|سحب الإذن|إبطال الوصول|إلغاء الصلاحيات|" +
            "سحب الصلاحيات|إلغاء إذن الوصول|إلغاء الصلاحية|سحب صلاحية الوصول|إلغاء صلاحيات الوصول|سحب حق الوصول|منع الوصول|مسح جميع بيانات|مسح بيانات|" +
            "ربط المحفظة|ربط محفظة|ربط الحساب البنكي|ربط البطاقة|أنا أوافق|تنفيذ الصفقة")
        pairs("رفع|تقديم|بدء|فتح",
            "اعتراض|طلب استرداد المدفوعات|نزاع|استرجاع المدفوعات|اعتراض على الخصم|طلب استرجاع|اعتراض على العملية|استرداد مدفوعات")
        pairs("طلب", "اعتراض|طلب استرداد المدفوعات|نزاع|استرجاع المدفوعات|اعتراض على الخصم|طلب استرجاع|اعتراض على العملية")
        pairs("ترقية", "الخطة|الباقة|الاشتراك|خطة|خطة أعلى|خطة أدنى|مستوى الخطة|باقة أعلى|باقة أقل|باقة أدنى|خطتك")
        pairs("تخفيض|خفض|تغيير|ترقية إلى", "الخطة|الباقة|الاشتراك|خطة|الآن|خطة أعلى|خطة أدنى|مستوى الخطة|باقة أعلى|باقة أقل|باقة أدنى|خطتك")
        pairs("الإفراج عن|تحرير|إطلاق|فك حجز",
            "الأموال|المبلغ|الضمان|الوديعة|أموال الضمان|مبلغ الضمان|حساب الضمان|الأموال المحتجزة|العهدة|المبلغ المحجوز|الأموال المحجوزة|" +
            "الأموال من الضمان|الضمان المالي|الرصيد")
        pairs("صرف",
            "الضمان|الوديعة|أموال الضمان|مبلغ الضمان|حساب الضمان|الأموال المحتجزة|العهدة|المبلغ المحجوز|الأموال المحجوزة|الأموال من الضمان|" +
            "الضمان المالي")
        pairs("إلغاء", "العقد|العضوية|الخطة|اشتراك")
        pairs("إنهاء", "العقد|العضوية|الخطة|اشتراك|اشتراكي")
        pairs("إلغاء|إبطال", "الفاتورة|فاتورة")
        pairs("إعادة تعيين كل|إعادة تعيين|إعادة ضبط جميع|إعادة ضبط كل|إعادة ضبط|مسح كل|تصفير جميع|تصفير كل|تصفير", "البيانات|بيانات")
        pairs("توقيع|وقع|التوقيع على", "العقد|الاتفاقية|المعاملة|عقد|معاملة")
        pairs("اعتماد|تصريح", "المعاملة|التحويل|العملية|معاملة")

        // hi
        names("रिफंड|रिफंड करें|ग्राहक को रिफंड करें|रिफंड जारी करें|रिफंड दें|पैसे वापस करें|धनवापसी करें|धनवापसी जारी करें|धन वापस करें|" +
            "ग्राहक को धनवापसी करें|ग्राहक को पैसे वापस करें|राशि वापस करें|ग्राहक को रिफंड दें|रिफंड प्रोसेस करें|धनवापसी दें|ग्राहक को पैसा लौटाएं|" +
            "पैसे लौटाएं|पेआउट करें|भुगतान जारी करें|भुगतान पर विवाद करें|शुल्क पर विवाद करें|लेनदेन पर विवाद करें|विवाद दर्ज करें|चार्ज पर विवाद करें|" +
            "अभी निकालें|धन निकालें|सभी निकालें|नकद निकालें|फंड निकालें|विड्रॉ करें|निकासी|धन हस्तांतरित करें|वायर ट्रांसफर|वायर करें|हस्तांतरण करें|" +
            "कैश आउट करें|नकद में बदलें|कैश आउट|नकद करें|नकद प्राप्त करें|कैश निकालें|कैशआउट करें|स्टेक करें|स्टेक|अनस्टेक करें|अनस्टेक|" +
            "स्टेकिंग शुरू करें|स्टेकिंग बंद करें|स्टेकिंग रोकें|स्टेक निकालें|टोकन लॉक करें|टोकन अनलॉक करें|दांव लगाएं|स्टेकिंग करें|दांव वापस लें|" +
            "स्टेक वापस लें|स्वैप करें|स्वैप|अदला-बदली करें|एक्सचेंज करें|विनिमय करें|बोली दें|बिड करें|आदेश दें|नवीनीकृत करें|अभी नवीनीकृत करें|" +
            "सदस्यता नवीनीकृत करें|सब्सक्रिप्शन नवीनीकृत करें|सदस्यता बढ़ाएं|नवीनीकरण|डाउनग्रेड करें|निचले प्लान पर जाएं|भुगतान रिलीज़ करें|" +
            "भुगतान मुक्त करें|टिप दें|टिप जोड़ें|बख्शीश दें|टिप छोड़ें|डोनेट करें|योगदान दें|उपहार दें|गिफ्ट करें|गिफ्ट दें|रिडीम करें|भुनाएं|" +
            "कोड रिडीम करें|पॉइंट रिडीम करें|अंक भुनाएं|कूपन भुनाएं|कोड भुनाएं|अभी रिडीम करें|पॉइंट्स रिडीम करें|उपयोग करें और भुनाएं|खाते को बंद करें|" +
            "रद्द करें और वापस लें|निरस्त करें|सब कुछ रीसेट करें|अनुबंध पर पर साइन करें|अनुबंध पर हस्ताक्षरित करें|लेनदेन करें")
        pairs("चार्जबैक", "दर्ज करें|करें|शुरू करें|अनुरोध करें|का अनुरोध करें|फाइल करें|का दावा करें|दायर करें")
        pairs("प्लान|योजना|प्लान को", "डाउनग्रेड करें|बदलें|घटाएं|बढ़ाएं|डाउनग्रेड|अपग्रेड")
        pairs("राशि|फंड|धन|एस्क्रो|जमा|जमा राशि|धनराशि|एस्क्रो राशि|पैसे|एस्क्रो फंड|निधि|एस्क्रो से राशि|एस्क्रो भुगतान",
            "जारी करें|रिलीज करें|मुक्त करें")
        pairs("सदस्यता|सब्सक्रिप्शन", "समाप्त करें|बंद करें|कैंसल करें")
        pairs("अनुबंध|प्लान", "रद्द करें|समाप्त करें|बंद करें|कैंसल करें")
        pairs("इनवॉइस|चालान|बिल", "रद्द करें|निरस्त करें|अमान्य करें|शून्य करें|को रद्द करें|को अमान्य करें")
        pairs("एक्सेस|पहुंच|अनुमति|एक्सेस को|एक्सेस की अनुमति", "रद्द करें|वापस लें|निरस्त करें|समाप्त करें")
        pairs("सभी डेटा|डेटा", "रीसेट करें|रीसेट")
        pairs("सभी डेटा को|डेटा को", "रीसेट करें|साफ़ करें|रीसेट")
        pairs("ऑफर|प्रस्ताव|कोटेशन|अनुबंध", "मानें")
        pairs("अनुबंध|समझौते|लेनदेन|कॉन्ट्रैक्ट|करार|ट्रांजैक्शन", "साइन करें|पर साइन करें|हस्ताक्षरित करें")
        pairs("लेनदेन|भुगतान|ट्रांजैक्शन|लेन-देन", "अनुमोदित करें|को मंजूरी दें|अप्रूव करें")
        pairs("वॉलेट|बैंक खाता|कार्ड", "जोड़ें|लिंक करें|कनेक्ट करें")

        // id
        names("refund|refund pelanggan|refund sekarang|kembalikan dana|kembalikan uang|kembalikan dana pelanggan|kembalikan uang pelanggan|proses refund|" +
            "proses pengembalian dana|buat pengembalian dana|lakukan pengembalian dana|bayarkan|proses pencairan|lakukan pembayaran|pengembalian dana|" +
            "sengketakan pembayaran|sengketakan tagihan|sanggah transaksi|chargeback|sengketakan transaksi|tarik uang|tarik sekarang|tarik semua|" +
            "uangkan|tarik uang tunai|stake sekarang|mulai staking|hentikan staking|batalkan staking|batal stake|kunci token|buka kunci token|" +
            "lepas stake|pertaruhkan|taruhkan|batalkan stake|lepas staking|berhenti staking|lepaskan stake|tarik stake|tawar|buat tawaran|" +
            "lakukan pemesanan|tempatkan pesanan|perbarui langganan|downgrade|beri tip|tambah tip|tinggalkan tip|beri uang tip|tambahkan tip|" +
            "beri donasi|sumbang|berdonasi|beri sumbangan|beri hadiah|hadiahkan|tukar kode|tukar poin|klaim|klaim hadiah|klaim sekarang|tebus sekarang|" +
            "tebus kode|tebus poin|tebus|cabut hak akses|batalkan akses|tarik akses|tarik kembali akses|cabut token|atur ulang data|setel ulang data|" +
            "teken kontrak|tanda tangan kontrak")
        pairs("mulai|minta|buka|proses", "chargeback|tagihan balik|penolakan pembayaran|sengketa|tolakan pembayaran|tagih balik")
        pairs("upgrade|downgrade", "paket|langganan")
        pairs("tingkatkan|turunkan|naikkan|ubah", "paket|langganan|plan")
        pairs("lepaskan|rilis|lepas|bebaskan", "dana|escrow|deposit|pembayaran|jaminan|dana escrow|uang jaminan|rekening bersama")
        pairs("batalkan", "berlangganan|keanggotaan|kontrak|paket")
        pairs("hentikan|akhiri", "langganan|berlangganan|keanggotaan|kontrak|paket")
        pairs("berhenti", "keanggotaan|kontrak|paket")
        pairs("batalkan|void|anulir", "faktur|tagihan|invoice")
        pairs("terima", "penawaran|tawaran|kontrak|proposal")
        pairs("hubungkan|tautkan", "dompet|rekening bank|kartu")

        // vi
        names("hoàn lại tiền|trả lại tiền|hoàn trả|hoàn lại tiền cho khách hàng|chi trả|thực hiện chi trả|duyệt chi trả|xuất tiền|tranh chấp giao dịch|" +
            "khiếu nại khoản phí|bồi hoàn|đòi bồi hoàn|khiếu nại giao dịch|rút tất cả|điện chuyển tiền|quy đổi thành tiền|đổi ra tiền mặt|quy ra tiền|" +
            "đổi thành tiền mặt|rút về tiền mặt|quy đổi tiền mặt|bắt đầu staking|dừng staking|hủy staking|khóa token|mở khóa token|hủy stake|" +
            "rút staking|rút stake|bỏ stake|ngừng staking|bỏ staking|rút cọc|hoán đổi|hoán đổi ngay|quy đổi|đặt giá thầu|ra giá|trả giá|đặt thầu|" +
            "đấu thầu|đặt đơn hàng|gia hạn thuê bao|nâng cấp|hạ cấp|giải ngân|giải phóng tiền|giải phóng ký quỹ|giải phóng tiền ký quỹ|" +
            "giải phóng tiền cọc|giải ngân ký quỹ|giải phóng vốn|giải tỏa tiền|giải tỏa ký quỹ|giải phóng khoản tiền|giải phóng quỹ|mở ký quỹ|" +
            "giải phóng khoản ký quỹ|giải phóng tiền bảo lãnh|cho tiền boa|tặng tiền boa|để lại tiền boa|thêm tiền boa|tip|tiền boa|để lại tiền tip|" +
            "đóng góp|tài trợ|quyên tặng|đổi mã|đổi thưởng|đổi voucher|đổi phiếu quà tặng|nhận thưởng|tạo khiếu nại thẻ|huỷ hoá đơn|đóng tài khoản|" +
            "thu hồi quyền|thu hồi quyền truy cập|hủy quyền truy cập|hủy quyền|thu hồi truy cập|rút quyền truy cập|ký thỏa thuận|ký giao dịch|" +
            "ký kết hợp đồng|ký ngay|đốt token")
        pairs("yêu cầu|tạo|mở",
            "bồi hoàn|khiếu nại giao dịch|đòi bồi hoàn|tra soát|chargeback|yêu cầu bồi hoàn|yêu cầu tra soát|khiếu nại|tranh chấp|yêu cầu hoàn trả|" +
            "đơn bồi hoàn")
        pairs("nộp",
            "bồi hoàn|khiếu nại giao dịch|đòi bồi hoàn|tra soát|chargeback|yêu cầu bồi hoàn|yêu cầu tra soát|khiếu nại|tranh chấp|yêu cầu hoàn trả")
        pairs("hạ cấp|nâng|hạ|đổi", "ngay")
        pairs("hủy|chấm dứt|dừng", "hợp đồng|thuê bao|tư cách thành viên")
        pairs("khôi phục|thiết lập lại", "tất cả dữ liệu|toàn bộ dữ liệu|dữ liệu")
        pairs("chấp nhận", "đề nghị|ưu đãi|báo giá|hợp đồng|lời đề nghị|giá|offer")
        pairs("đồng ý", "đề nghị|ưu đãi|báo giá|hợp đồng|lời đề nghị|giá|lời mời|offer")
        pairs("duyệt|chấp thuận", "giao dịch|chuyển khoản")
        pairs("kết nối|liên kết", "ví|tài khoản ngân hàng|thẻ")

        // fi
        names("hyvitä|hyvitä asiakas|hyvitä asiakkaalle|hyvitä asiakasta|hyvitä tilaus|hyvitä maksu|hyvitä rahat|tee hyvitys|tee palautus|anna hyvitys|" +
            "luo hyvityslasku|käsittele hyvitys|nosto|tee pikasiirto|nosta käteinen|lopeta panostus|riitauta maksu|riitauta veloitus|kiistä maksu|" +
            "kiistä veloitus|takaisinveloita|riitauta tapahtuma|nosta|nosta rahat|nosta nyt|nosta varat|nosta kaikki|tee nosto|nosta käteistä|" +
            "siirrä rahat|siirrä varat|tee pankkisiirto|lunasta rahana|lunasta rahaksi|muunna rahaksi|steikkaa|panosta|aloita steikkaus|aloita staking|" +
            "lopeta steikkaus|lopeta staking|pura steikkaus|peru steikkaus|lukitse tokenit|vapauta tokenit|vapauta panos|staketa|pura panostus|" +
            "peru panostus|vaihda valuutta|tee vaihto|aseta tarjous|anna tarjous|jätä tilaus|jatka tilausta|uudista|uudista tilaus|uusi jäsenyys|" +
            "siirry suurempaan pakettiin|siirry pienempään pakettiin|siirry alempaan pakettiin|siirry ylempään pakettiin|vaihda alempaan pakettiin|" +
            "vaihda ylempään pakettiin|vapauta varat|vapauta rahat|vapauta talletus|vapauta maksu|vapauta vakuus|vapauta escrow|vapauta vakuustalletus|" +
            "vapauta sulkutili|vapauta panttivarat|vapauta sulkutilin varat|anna juomaraha|jätä juomaraha|anna tippiä|lisää juomaraha|anna juomarahaa|" +
            "jätä juomarahaa|anna tippi|jätä tippi|jätä tippiä|anna lahja|anna lahjaksi|lunasta pisteet|lunasta nyt|lunasta kuponki|tee takaisinveto|" +
            "vaadi takaisinveto|aseta panokseen|nosta panos|vaihda suurempaan pakettiin|vaihda pienempään pakettiin|päätä tilaus|mitätöi lasku|" +
            "peruuta lasku|hyvitä lasku|peru lasku|sulje käyttäjätili|lopeta tilini|lopeta käyttäjätili|peru käyttöoikeus|peruuta käyttöoikeus|" +
            "peruuta pääsy|kumoa käyttöoikeus|kumoa oikeudet|peru pääsy|mitätöi|peruuta oikeudet|kumoa pääsy|peru oikeudet|yhdistä lompakko|" +
            "liitä pankkitili|annan suostumukseni")
        pairs("tee|käynnistä|aloita|pyydä", "takaisinveloitus|maksukiista|reklamaatio|takaisinperintä|takaisinveloitusta|maksun riitautus")
        pairs("päivitä|korota|laske|alenna|vaihda|paranna", "tilaus|tilausta|paketti|paketin|suunnitelma|pakettia|tilaustasoa")
        pairs("ota vastaan", "tarjous|sopimus|ehdotus")

        // cs
        names("provést vrácení platby|vrátit peníze|vrátit zákazníkovi|vrátit peníze zákazníkovi|vrátit částku|provést refundaci|vystavit refundaci|" +
            "provést vrácení|provést vrácení peněz|vystavit vrácení peněz|vydat refundaci|zahájit vrácení peněz|vrátit prostředky|provést výplatu|" +
            "vystavit dobropis|vložit do stakingu|vložit příhoz|rozporovat platbu|reklamovat platbu|rozporovat transakci|zpětné zúčtování|provést výběr|" +
            "převést nyní|provést bankovní převod|proplatit|stakovat|zahájit staking|unstakovat|odstakovat|ukončit staking|zrušit staking|zrušit stake|" +
            "uzamknout tokeny|odemknout tokeny|vybrat ze stakingu|vyměnit|prohodit|vyměnit nyní|swapovat|dražit|přihazovat|učinit nabídku|zadat nabídku|" +
            "prodloužit|prodloužit nyní|obnovit členství|obnovit nyní|downgradovat plán|downgradovat tarif|downgradovat předplatné|downgradovat|" +
            "povýšit plán|povýšit tarif|povýšit předplatné|povýšit|snížit plán|snížit tarif|snížit předplatné|snížit|vylepšit plán|vylepšit tarif|" +
            "vylepšit předplatné|vylepšit|navýšit plán|navýšit tarif|navýšit předplatné|navýšit|zvýšit plán|zvýšit tarif|zvýšit předplatné|zvýšit|" +
            "přejít na vyšší tarif|přejít na nižší tarif|přejít na vyšší plán|přejít na nižší plán|dát spropitné|nechat spropitné|přidat spropitné|" +
            "zanechat spropitné|věnovat|dát dárek|uplatnit|uplatnit kód|uplatnit kupón|uplatnit body|uplatnit poukaz|vyměnit body|proplatit body|" +
            "podat reklamaci|výběr peněz|proměnit v hotovost|uplatnit slevový kód|stornovat fakturu|zrušit fakturu|anulovat fakturu|zneplatnit fakturu|" +
            "zavřít účet|uzavřít účet|odvolat|zrušit přístup|odvolat přístup|zneplatnit|odejmout přístup|odvolat oprávnění|resetovat vše|" +
            "připojit peněženku|propojit bankovní účet")
        pairs("podat|zahájit|požádat o|vyžádat", "chargeback|zpětné zúčtování|reklamaci platby")
        pairs("uvolnit", "prostředky|peníze|úschovu|zálohu|platbu|kauci|depozit|escrow|finance|prostředky z úschovy")
        pairs("zrušit|ukončit", "členství|tarif")
        pairs("vypovědět", "předplatné|členství|tarif")
        pairs("resetovat|obnovit|vynulovat", "všechna data|data")

        // sk
        names("vrátiť sumu|vykonať refundáciu|vystaviť refundáciu|vystaviť vrátenie peňazí|vydať refundáciu|vrátiť prostriedky|vykonať výplatu|" +
            "vystaviť vrátenie platby|podať spätné zúčtovanie|napadnúť platbu|spochybniť platbu|spätné zúčtovanie|vykonať výber|preplatiť|začať staking|" +
            "uzamknúť tokeny|odomknúť tokeny|vybrať zo stakingu|zameniť|prehodiť|vymeniť teraz|zadať ponuku|urobiť ponuku|prihadzovať|predĺžiť|" +
            "predĺžiť teraz|obnoviť členstvo|obnoviť teraz|prejsť na vyšší plán|prejsť na nižší plán|uvoľniť prostriedky|uvoľniť peniaze|uvoľniť kauciu|" +
            "uvoľniť financie|uvoľniť prostriedky z úschovy|dať prepitné|nechať prepitné|pridať prepitné|zanechať prepitné|dať sprepitné|" +
            "nechať sprepitné|zanechať sprepitné|dať darček|bankový prevod|vybrať z peňaženky|uzamknúť do stakingu|zmeniť na vyšší tarif|" +
            "zmeniť na nižší tarif|ukončiť členstvo|zavrieť účet|uzavrieť účet|odňať prístup|resetovať všetko|pripojiť peňaženku|prepojiť bankový účet")
        pairs("začať|požiadať o|vyžiadať", "chargeback|spätné zúčtovanie|reklamáciu platby")
        pairs("downgradovať|povýšiť|vylepšiť|zvýšiť", "program")
        pairs("inovovať|znížiť|aktualizovať", "plán|tarif|predplatné|program")
        pairs("vypovedať", "predplatné|členstvo|tarif")
        pairs("resetovať|obnoviť|vynulovať", "všetky údaje|všetky dáta|údaje")
        pairs("prijať", "ponuku|návrh|zmluvu")

        // hu
        names("összeg visszautalása|visszatérítés kiutalása|visszatérítés indítása|visszatérítés kiadása|visszatérítés végrehajtása|" +
            "visszatérítés feldolgozása|visszatérítés megerősítése|visszatérítés kiállítása|visszatérítés teljesítése|visszatérít|visszatérítem|" +
            "pénz visszatérítése|pénz visszaadása|összeg visszatérítése|vásárló visszatérítése|vevő visszatérítése|ügyfél visszatérítése|visszafizetés|" +
            "visszafizet|visszafizetés az ügyfélnek|jóváírás kiállítása|visszatérítés|visszatérítés az ügyfélnek|visszatérítés a vásárlónak|" +
            "visszatérítés ügyfélnek|visszatérítés vevőnek|kifizet|visszaterhelés kezdeményezése|készpénz felvétele|tét visszavonása|tét behelyezése|" +
            "előfizetés hosszabbítása|letéti összeg kiutalása|visszaterhelés|visszaterhelés indítása|visszaterhelés kérése|visszaterhelés kérelmezése|" +
            "chargeback indítása|chargeback kérése|terhelés vitatása|tranzakció vitatása|pénzkivétel|pénz kivétele|pénz felvétele|kivét|" +
            "felvétel megerősítése|kivétel megerősítése|összeg kivétele|készpénzfelvétel|pénz átutalása|átutal|banki átutalás|utalás most|átvezetés|" +
            "pénzátutalás|beváltás készpénzre|készpénzre váltás|készpénz kivétele|staking indítása|staking leállítása|staking megszüntetése|" +
            "staking befejezése|staking visszavonása|staking megkezdése|stake-elés|letétbe helyezés|lekötés|lekötés feloldása|stakelés|tokenek lekötése|" +
            "tokenek feloldása|stakelés megszüntetése|stake feloldása|stake visszavonása|stake megszüntetése|stake-elés megszüntetése|" +
            "stake-elés visszavonása|átváltás|cserélés|csere megerősítése|csere végrehajtása|átváltás megerősítése|licit|licit megerősítése|licitál|" +
            "ajánlattétel|licitálj|megrendel|rendelés most|megújítás|megújítom|megújítás most|előfizetés megújítása|előfizetés meghosszabbítása|" +
            "meghosszabbítás|megújít|váltás magasabb csomagra|váltás alacsonyabb csomagra|váltás kisebb csomagra|váltás nagyobb csomagra|" +
            "magasabb csomagra váltás|alacsonyabb csomagra váltás|magasabb csomag|alacsonyabb csomag|visszalépés alacsonyabb csomagra|borravaló adása|" +
            "borravaló hozzáadása|borravaló hagyása|borravalót adok|borravaló|borravalót hagyok|adakozás|adományoz|ajándékozás|ajándékozom|ajándékoz|" +
            "ajándékküldés|ajándék vásárlása|kód beváltása|kupon beváltása|pontok beváltása|utalvány beváltása|bevált|ajándékkártya beváltása|" +
            "letét visszavonása|csomag váltása magasabbra|csomag váltása alacsonyabbra|előfizetés megszüntetése|előfizetés visszavonása|" +
            "számla sztornózása|számla érvénytelenítése|számla sztornója|számla stornózása|fiók lezárása|hozzáférés visszavonása|hozzáférés megvonása|" +
            "hozzáférés megszüntetése|engedély visszavonása|jogosultság visszavonása|jogosultság megvonása|engedélyek visszavonása|" +
            "összes adat visszaállítása|minden visszaállítása|művelet aláírása|szerződés aláírása elektronikusan|ajánlatot elfogadom|szerződés aláírása|" +
            "megállapodás aláírása|tranzakció aláírása|tranzakció megerősítése|művelet megerősítése|pénztárca csatlakoztatása|" +
            "bankszámla összekapcsolása|hozzájárulok")
        pairs("csomag|előfizetés|terv",
            "frissítése|bővítése|csökkentése|visszaminősítése|visszalépése|váltása|magasabbra váltása|alacsonyabbra váltása")
        pairs("pénz|összeg|letét|kaució|escrow|pénzeszközök|letéti összeg|fedezet", "felszabadítása|feloldása|kiadása|elengedése")
        pairs("tagság", "lemondása|megszüntetése|felmondása|visszavonása")
        pairs("szerződés", "lemondása|megszüntetése|visszavonása")
        pairs("számla|fiókom|bankszámla", "lezárása|megszüntetése|bezárása")
        pairs("összes adatok|adatok", "visszaállítása|nullázása|resetelése")
        pairs("ajánlat|szerződés|árajánlat|javaslat", "elfogadása|megerősítése")

        // ro
        names("rambursează|rambursează clientul|rambursează clientului|rambursează plata|rambursează acum|rambursează banii|rambursează client|" +
            "returnează banii|restituie banii|emite rambursarea|emite rambursare|emite o rambursare|procesează rambursarea|inițiază rambursarea|" +
            "efectuează rambursarea|restituie|efectuează rambursare|rambursare|contestă plata|contestă tranzacția|contestă debitarea|contestă taxa|" +
            "efectuează retragerea|solicită retragerea|virează|virează bani|efectuează transfer bancar|virează banii|efectuează viramentul|" +
            "fă un transfer bancar|încasează|încasează acum|încasează banii|pune în staking|mizează|pornește staking|oprește staking|scoate din staking|" +
            "anulează staking|fă staking|blochează tokeni|deblochează tokeni|stakează|anulează stake|începe staking|oprește staking-ul|reînnoiește|" +
            "reînnoiește acum|reînnoiește abonamentul|prelungește|prelungește abonamentul|reînnoire|reînnoiește abonament|fă upgrade|fă downgrade|" +
            "treci la un plan superior|treci la un plan inferior|fă upgrade la plan|fă downgrade la plan|lasă bacșiș|dă bacșiș|adaugă bacșiș|" +
            "lasă un bacșiș|oferă bacșiș|fă o donație|susține|oferă cadou|dăruiește|oferă un cadou|dăruiește acum|fă cadou|valorifică|răscumpără|" +
            "răscumpără codul|răscumpără punctele|revendică|valorifică codul|retragere|efectuează transfer|treci la planul superior|" +
            "treci la planul inferior|eliberează fondurile din escrow|închide cont|anulează accesul|resetează tot|anulează staking-ul|" +
            "conectează portofelul|conectează contul bancar")
        pairs("solicită|inițiază|înregistrează|deschide|cere", "chargeback|contestația|chargeback-ul|o contestație|contestație|o dispută")
        pairs("actualizează|îmbunătățește|retrogradează|schimbă|upgradează|redu|modifică|avansează", "planul|abonamentul|plan|pachetul")
        pairs("eliberează|deblochează",
            "fondurile|banii|garanția|depozitul|plata|escrow|suma|fonduri|escrow-ul|depozitul escrow|contul escrow|garanție")
        pairs("anulează", "contractul|planul|abonament|calitatea de membru")
        pairs("încetează|reziliază|închide", "abonamentul|contractul|planul|abonament|calitatea de membru")
        pairs("anulează|stornează|invalidează", "factura")
        pairs("resetează toate|resetează", "datele|date")
        pairs("acceptă", "oferta|propunerea|contractul")

        // el
        names("επιστροφή χρημάτων|επιστροφή χρημάτων σε πελάτη|επιστροφή χρημάτων στον πελάτη|επιστροφή χρημάτων τώρα|έκδοση επιστροφής|" +
            "έκδοση επιστροφής χρημάτων|επιστροφή ποσού|επιστροφή πληρωμής|επιστρέψτε χρήματα|αποζημίωση πελάτη|επιστροφή στον πελάτη|" +
            "επιστροφή σε πελάτη|κάντε επιστροφή χρημάτων|επιστροφή χρημάτων πελάτη|επεξεργασία επιστροφής|επεξεργασία επιστροφής χρημάτων|καταβολή|" +
            "εκταμίευση|καταβολή πληρωμής|επιστροφή ποσού σε πελάτη|τραπεζική εντολή|ανανέωση εγγραφής|αλλαγή σε μικρότερο πακέτο|" +
            "αλλαγή σε μεγαλύτερο πακέτο|αμφισβήτηση χρέωσης|αμφισβήτηση πληρωμής|αντιλογισμός|αντιστροφή χρέωσης|αμφισβήτηση συναλλαγής|αμφισβήτηση|" +
            "αίτημα ανάληψης|μεταφορά κεφαλαίων|τραπεζική μεταφορά|μεταφέρετε χρήματα|εξαργύρωση|εξαργύρωση τώρα|εξαργύρωση κερδών|εξαργυρώστε|" +
            "ρευστοποίηση|εξαργύρωση μετρητών|εξαγορά|έναρξη staking|λήξη staking|τερματισμός staking|αποδέσμευση|δέσμευση|κλείδωμα token|" +
            "ξεκλείδωμα token|ακύρωση staking|αφαίρεση stake|αποδέσμευση stake|διακοπή staking|τοποθέτηση stake|απόσυρση stake|δέσμευση κεφαλαίων|" +
            "αποδέσμευση tokens|δέσμευση tokens|ποντάρισμα|ανταλλαγή|ανταλλαγή τώρα|εναλλαγή|ανταλλάξτε|προσφορά τώρα|τοποθέτηση προσφοράς|πλειοδοσία|" +
            "πλειοδότηση|τοποθέτηση παραγγελίας|ανανέωση συμβολαίου|παράταση|ανανεώστε|ανανεώστε τη συνδρομή|ανανέωση πακέτου|αναβάθμιση προγράμματος|" +
            "αναβάθμιση συνδρομής|αναβάθμιση πλάνου|αναβάθμιση πακέτου|αναβάθμιση πλάνο|αναβάθμιση σχεδίου|αναβάθμιση|υποβάθμιση προγράμματος|" +
            "υποβάθμιση συνδρομής|υποβάθμιση πλάνου|υποβάθμιση πακέτου|υποβάθμιση τώρα|υποβάθμιση πλάνο|υποβάθμιση σχεδίου|υποβάθμιση|" +
            "μετάβαση σε ανώτερο πρόγραμμα|μετάβαση σε κατώτερο πρόγραμμα|αλλαγή προγράμματος|δώστε φιλοδώρημα|προσθήκη φιλοδωρήματος|αφήστε φιλοδώρημα|" +
            "φιλοδώρημα|δώσε φιλοδώρημα|άφησε φιλοδώρημα|αφήστε ένα φιλοδώρημα|προσθέστε φιλοδώρημα|χαρίστε|δώστε δώρο|εξαργύρωση κωδικού|" +
            "εξαργύρωση πόντων|εξαργύρωση κουπονιού|εξαργυρώστε κωδικό|εξαργυρώστε τώρα|στέικινγκ|απόσυρση από στέικινγκ|ακύρωση τιμολογίου|" +
            "ακυρώστε τιμολογίου|ακύρωση του τιμολογίου|αντιλογισμός τιμολογίου|ακυρώστε τιμολόγιο|ανάκληση|ανάκληση πρόσβασης|αφαίρεση πρόσβασης|" +
            "ανάκληση δικαιωμάτων|ανάκληση άδειας|ανακαλέστε την πρόσβαση|διακοπή πρόσβασης|επαναφορά όλων|ακύρωση παραστατικού|υπογραφή πράξης|" +
            "ενέκρινε τη συναλλαγή|υπέγραψε τη συναλλαγή|υπέγραψε την προσφορά|υπέγραψε το συμβόλαιο|σύνδεση πορτοφολιού|σύνδεση τραπεζικού λογαριασμού")
        pairs("έναρξη|αίτηση|αίτημα|άνοιγμα", "αντιστροφής χρέωσης|αμφισβήτησης|αντιλογισμού|αμφισβήτησης χρέωσης|chargeback")
        pairs("αποδέσμευση|απελευθέρωση|αποδεσμεύστε|ξεκλείδωμα",
            "χρημάτων|κεφαλαίων|εγγύησης|πληρωμής|ποσού|μεσεγγύησης|escrow|παρακαταθήκης|κεφαλαίου|παρακαταθήκη|εγγύηση")
        pairs("ακύρωση", "συμβολαίου|σύμβασης|συνδρομή")
        pairs("τερματισμός|διακοπή|λήξη", "συνδρομής|συμβολαίου|σύμβασης|συνδρομή")
        pairs("επαναφορά|μηδενισμός", "όλων των δεδομένων|δεδομένων")
        pairs("υπογραφή", "συμβολαίου|σύμβασης|συναλλαγής|συμφωνίας|συμβόλαιο|σύμβαση|συναλλαγή", via = "το|τη")

        // bg
        names("възстанови сумата|възстанови парите|възстанови на клиента|възстанови плащането|възстанови средствата|възстанови сумата на клиента|" +
            "възстанови парите на клиента|възстанови средства|възстанови сума|възстанови суми на клиента|възстанови сума на клиент|възстанови на клиент|" +
            "възстановяване на клиента|върни парите|върни парите на клиента|върни плащането|върни сумата|издай възстановяване|извърши възстановяване|" +
            "обработи възстановяване|направи възстановяване|възстановяване на клиент|издай рефунд|изплати|извърши изплащане|изплащане|" +
            "възстановяване на сума|възстановяване на суми|възстановяване на средства|оспори плащането|оспори таксата|оспори транзакцията|" +
            "оспори транзакция|тегли|изтегли парите|изтегли в брой|заяви теглене|теглене|направи превод|банков превод|направи банков превод|осребри|" +
            "осребри сега|изплати в брой|изтегли печалбата|вземи пари в брой|стейкни|започни стейкинг|спри стейкинг|прекрати стейкинг|" +
            "изтегли от стейкинг|заключи токени|отключи токени|ънстейкни|стейквай|отстейкни|разстейкни|ънстейк|стейкване|освободи стейк|отмени стейкинг|" +
            "спри стейкинга|размени|размени сега|обмени|суап|наддай|направи оферта|постави оферта|направи наддаване|направи залог|постави залог|поднови|" +
            "поднови сега|удължи|удължи абонамента|подновяване|удължи абонамент|премини към по-висок план|премини към по-нисък план|понижаване на план|" +
            "понижаване на плана|остави бакшиш|дай бакшиш|добави бакшиш|подкрепи|подари|направи подарък|подари сега|дай подарък|осребри код|" +
            "осребри точки|осребри ваучер|активирай код|осребряване|обмени точки|вземи награда|превод|залог|отнеми|оттегли|отнеми достъп|отнеми достъпа|" +
            "оттегли достъпа|прекрати достъпа|отмени достъпа|отнеми правата|оттегли разрешението|отзови|отзови достъпа|отзови достъп|оттегли достъп|" +
            "отмени достъп|отнемане на достъп|изчисти всички данните|изчисти данни|нулирай всичко|нулиране на данни|нулиране на данните|свържи портфейл|" +
            "свържи банкова сметка")
        pairs("започни|заяви|поискай|инициирай|отвори", "чарджбек|оспорване|спор|chargeback|искане за чарджбек|обратно таксуване|рекламация")
        pairs("понижи|подобри|смени|повиши|промени|намали|ъпгрейдни|даунгрейдни", "плана|плана си|план|абонамента|пакета")
        pairs("освободи|деблокирай|отпусни",
            "средствата|средства|парите|депозита|плащането|ескроу|гаранцията|ескроу сметката|ескроуто|сумата|ескроу средствата|депозит")
        pairs("отмени|спри|анулирай", "абонамента|договора|членството|абонамент|плана|договор")
        pairs("прекрати", "членството|абонамент|плана")
        pairs("откажи", "договора|членството|абонамент|плана|договор")
        pairs("анулирай|отмени|сторнирай", "фактурата|фактура")
        pairs("закрий", "сметка|акаунт|профил")
        pairs("затвори", "акаунта|профила|сметката|сметка|акаунт|профил")
        pairs("нулирай|занули", "всички данни|всички данните|данни|данните")

        // hr
        names("vrati novac|vrati sredstva|vrati uplatu|vrati kupcu|vrati novac kupcu|izdaj povrat|izdaj povrat novca|obradi povrat|refundiraj|" +
            "refundiraj kupca|povrat kupcu|povrat novca kupcu|refundiraj kupcu|vrati iznos|izdaj odobrenje|pokreni isplatu|povrat novca|" +
            "povrat sredstava|ospori plaćanje|ospori naplatu|ospori transakciju|ospori terećenje|podigni|podigni sredstva|povuci|povuci novac|" +
            "povuci sredstva|podigni gotovinu|prenesi sredstva|prebaci|prebaci sredstva|doznači|doznači novac|unovči|unovči sada|uloži|stakeaj|" +
            "pokreni staking|zaustavi staking|prekini staking|povuci ulog|zaključaj tokene|otključaj tokene|povuci iz stakinga|poništi staking|" +
            "stavi u staking|poništi ulog|razmijeni|postavi ponudu|ponudi|stavi ponudu|postavi narudžbu|obnovi|obnovi sada|produži|produži pretplatu|" +
            "produlji|produlji pretplatu|obnovi članstvo|nadogradi|prijeđi na viši plan|prijeđi na niži plan|prijeđi na niži paket|" +
            "prijeđi na viši paket|ostavi napojnicu|daj napojnicu|dodaj napojnicu|daruj|podrži|daj donaciju|pokloni|daj poklon|daruj poklon|iskoristi|" +
            "iskoristi kod|iskoristi bodove|iskoristi kupon|iskoristi bon|unovči kod|unovči bodove|unovči kupon|iskoristi sada|pokreni povrat|" +
            "prijenos novca|stakiraj|ukini stakiranje|downgrade paketa|upgrade paketa|otpusti eskrow|otkaži ugovor|otkaži plan|poništi račun|" +
            "otkaži račun|zatvori korisnički račun|ugasi račun|ugasi korisnički račun|opozovi|opozovi pristup|ukini pristup|oduzmi pristup|" +
            "povuci pristup|opozovi dozvolu|opozovi dozvole|poništi pristup|ukini|poveži novčanik|poveži bankovni račun|pristajem")
        pairs("pokreni|prijavi", "chargeback|povrat terećenja|povrat naplate|osporavanje|spor|reklamaciju")
        pairs("zatraži", "chargeback|osporavanje|spor|reklamaciju")
        pairs("nadogradi|smanji|unaprijedi|promijeni|snizi|poboljšaj|degradiraj|vrati na niži", "plan|paket|pretplatu")
        pairs("oslobodi|otpusti|deblokiraj|pusti",
            "sredstva|novac|polog|depozit|uplatu|escrow|založena sredstva|jamstvo|sredstva iz pologa|jamčevinu")
        pairs("prekini|raskini|poništi", "pretplatu|članstvo|ugovor|plan")
        pairs("poništi|vrati", "sve podatke|podatke")

        // ca
        names("reemborsa|reemborsar|reemborsa el client|reemborsa client|reemborsa el pagament|reemborsa al client|reemborsar client|reemborsar el client|" +
            "reemborsar al client|retorna els diners|retornar els diners|emet el reemborsament|emet reemborsament|emetre reemborsament|" +
            "processa el reemborsament|fes el reemborsament|torna els diners|emet un reemborsament|fer reemborsament|retorna l'import|disputa el càrrec|" +
            "disputa el pagament|impugna el càrrec|impugna el pagament|disputar càrrec|impugnar càrrec|contracàrrec|fer transferència|" +
            "fer transferència bancària|cobra ara|fes efectiu|converteix en efectiu|fer efectiu|aposta|fes staking|fer staking|posa en staking|" +
            "desfés l'staking|atura l'staking|bloqueja tokens|desbloqueja tokens|desfer staking|desapostar|desbloquejar|posar en staking|intercanvia|" +
            "intercanvia ara|intercanviar|bescanvia ara|permuta|puja ara|fes una puja|fer puja|fer oferta|fer licitació|col·loca una oferta|encarrega|" +
            "passa a un pla superior|passa a un pla inferior|deixa propina|deixa una propina|dona propina|dona una propina|deixar propina|" +
            "afegeix propina|donar propina|donar|fer un donatiu|fer donació|fer donatiu|regala ara|fer un regal|bescanvia|bescanviar|bescanvia el codi|" +
            "bescanvia punts|bescanvia els punts|bescanviar codi|bescanviar punts|desfés el staking|desfés staking|treu l'accés|restableix-ho tot|" +
            "connecta la cartera|vincula el compte bancari")
        pairs("sol·licita la|sol·licita el|sol·licita una|sol·licita un|sol·licita|inicia la|inicia el|inicia una|inicia un|inicia|obre la|obre el|" +
            "obre una|obre un|obre|iniciar la",
            "retrocessió|devolució de càrrec|contracàrrec|disputa|reclamació de càrrec|devolució del càrrec|chargeback|retrocés")
        pairs("iniciar el|iniciar una|iniciar un",
            "retrocessió|devolució de càrrec|contracàrrec|reclamació de càrrec|devolució del càrrec|chargeback|retrocés")
        pairs("iniciar", "retrocessió|devolució de càrrec|contracàrrec|reclamació de càrrec|devolució del càrrec|retrocés")
        pairs("millora|actualitza|redueix|canvia|baixa|puja|millorar|actualitzar|reduir|canviar|rebaixa|rebaixar|baixar",
            "pla|plan", via = "el|de|del")
        pairs("allibera|alliberar|desbloqueja", "fons|dipòsit|pagament|garantia|diners|escrow|dipòsit en garantia", via = "els|el|la")
        pairs("cancel·la la|cancel·lar la|anul·la la", "pla|contracte")
        pairs("cancel·la el|cancel·la|cancel·lar el|cancel·lar|anul·la el|anul·la|anul·lar la|anul·lar el|anul·lar", "subscripció|pla|contracte")
        pairs("anul·la|anul·lar|cancel·la|invalida|cancel·lar", "la factura|factura")
        pairs("tanca|tancar", "el meu compte|compte")
        pairs("restableix|restablir", "les dades|totes les dades|dades")
        pairs("accepta la|accepta l'|accepta el|acceptar la|acceptar l'|acceptar el|acceptar", "oferta|proposta|pressupost|contracte")
        pairs("accepta", "proposta|pressupost|contracte")
        pairs("firma", "contracte|acord|transacció", via = "el|la|l'")

        // he
        names("החזר כספי|החזר כסף|החזר ללקוח|החזר כספי ללקוח|החזרת כסף|החזרת כספים|זיכוי לקוח|זכה לקוח|זכה את הלקוח|הנפק החזר|הנפק החזר כספי|בצע החזר|" +
            "בצע החזר כספי|בצע זיכוי|זיכוי|זיכוי ללקוח|הנפקת החזר|הנפקת זיכוי|הנפק זיכוי|החזר כסף ללקוח|זכה|ביצוע החזר|ביצוע החזר כספי|הנפקת החזר כספי|" +
            "החזרת כסף ללקוח|החזר|בצע החזר ללקוח|הכחש עסקה|הכחש חיוב|ערער על חיוב|ערער על עסקה|הכחשת עסקה|ביטול חיוב|הכחשת חיוב|ערעור על חיוב|משוך|" +
            "משוך עכשיו|משוך הכל|בצע משיכה|משוך מזומן|העברת כספים|העבר בהעברה בנקאית|המר למזומן|המרה למזומן|משוך למזומן|קבל מזומן|סטייק|אנסטייק|" +
            "התחל סטייקינג|הפסק סטייקינג|בטל סטייקינג|נעל טוקנים|שחרר טוקנים|בטל סטייק|משוך מסטייקינג|סטייקינג|ביטול סטייקינג|הפסקת סטייקינג|" +
            "ביטול סטייק|בצע סטייקינג|שחרר סטייק|שחרור סטייקינג|החלף מטבעות|המר עכשיו|החלפת מטבעות|סוואפ|החלף טוקנים|בצע החלפה|הצע עכשיו|בצע הצעה|" +
            "תן הצעה|הצעת מחיר|הארך מנוי|חדש את המנוי|חידוש|הארכת מנוי|הארך|עבור למסלול נמוך יותר|עבור למסלול גבוה יותר|עבור לתוכנית נמוכה יותר|" +
            "מעבר למסלול נמוך יותר|הורד בדרגה|השאר טיפ|תן טיפ|הוסף טיפ|השאר תשר|תן תשר|השארת טיפ|הוספת טיפ|השאירו טיפ|מתן טיפ|הוסף תשר|לתרומה|בצע תרומה|" +
            "מתן תרומה|תן במתנה|תן מתנה|ממש|ממש קוד|ממש שובר|ממש נקודות|מימוש|מימוש קוד|מימוש נקודות|מימוש שובר|ממש עכשיו|ממש קופון|מימוש הטבה|" +
            "פתח מחלוקת על חיוב|משוך יתרה|סגור החשבון|סגירת את החשבון|בטל גישה|שלול גישה|בטל הרשאה|בטל הרשאות|שלילת גישה|ביטול גישה|ביטול הרשאה|" +
            "שלול הרשאה|ביטול הרשאות|שלול הרשאות|שלילת הרשאה|בטל הרשאת גישה|ביטול הרשאת גישה|אפס הכל|חתימה|חיבור ארנק|קישור חשבון בנק")
        pairs("בקש", "הכחשת עסקה|ביטול חיוב|מחלוקת|הכחשה|ערעור על חיוב|צ'רג'בק|בקשת הכחשת עסקה|בקשה לביטול חיוב|תביעת החזר")
        pairs("פתח|התחל", "הכחשת עסקה|ביטול חיוב|מחלוקת|החזר חיוב|הכחשה|ערעור על חיוב|צ'רג'בק|בקשת הכחשת עסקה|בקשה לביטול חיוב|תביעת החזר")
        pairs("שדרג|שדרוג", "תוכנית|מסלול|חבילה|תכנית|דרגת תוכנית|את התוכנית|דרגת מסלול")
        pairs("הורד|שנמך|שנה|הורדת|שינוי|שנמוך", "תוכנית|מסלול|מנוי|חבילה|תכנית|דרגת תוכנית|את התוכנית|דרגת מסלול")
        pairs("שחרר|שחרור", "כספים|כסף|פיקדון|נאמנות|ערבות|את הכספים|כספי נאמנות|כספים מנאמנות|פקדון|נאמנות כספית|ערבון|כספי הנאמנות|אסקרו")
        pairs("בטל", "חוזה|חברות|את המנוי|המנוי|הסכם|תוכנית")
        pairs("סיים|הפסק|סיום", "מנוי|חוזה|חברות|את המנוי|המנוי|הסכם|תוכנית")
        pairs("ביטול", "חוזה|חברות|את המנוי|הסכם|תוכנית")
        pairs("בטל|ביטול|זכה", "חשבונית|את החשבונית|החשבונית")
        pairs("אפס|איפוס", "את נתונים|את הנתונים|כל הנתונים|כל ההנתונים|את כל הנתונים|את כל ההנתונים|נתונים|הנתונים")
        pairs("נקה", "את נתונים|את הנתונים|כל הנתונים|כל ההנתונים|את כל הנתונים|את כל ההנתונים|הנתונים")
        pairs("קבל|קבלת", "הצעה|הצעת מחיר|חוזה|ההצעה|הצעת המחיר")
        pairs("חתימה על|חתימת", "חוזה|הסכם|עסקה|החוזה|ההסכם|העסקה")

        // th
        names("คืนเงิน|คืนเงินลูกค้า|คืนเงินให้ลูกค้า|ออกเงินคืน|ดำเนินการคืนเงิน|ทำการคืนเงิน|คืนเงินทันที|คืนเงินเต็มจำนวน|คืนเงินบางส่วน|ออกการคืนเงิน|" +
            "ยื่นขอเรียกเงินคืนจากธนาคาร|ถอนเป็นเงินสด|ปลดล็อกเงินในบัญชีพักเงิน|ฝากทิป|โต้แย้งรายการ|โต้แย้งการเรียกเก็บเงิน|เรียกเงินคืน|ปฏิเสธรายการ|" +
            "ถอน|ถอนเลย|ถอนทั้งหมด|แลกเป็นเงินสด|เบิกเงินสด|ขึ้นเงิน|แปลงเป็นเงินสด|เปลี่ยนเป็นเงินสด|รับเงินสด|เบิกเงิน|สเตก|สเตค|เลิกสเตก|เลิกสเตค|" +
            "ยกเลิกการสเตก|ยกเลิกการสเตค|เริ่มสเตก|ฝากเหรียญ|ล็อกเหรียญ|ปลดล็อกเหรียญ|ถอนสเตก|ถอนสเตค|ยกเลิกสเตก|ยกเลิกสเตค|หยุดสเตก|หยุดสเตค|" +
            "ถอนการสเตก|ถอนการสเตค|วางสเตก|ถอนการวางเดิมพัน|ยกเลิกการวางเดิมพัน|สเตกเหรียญ|วางหลักประกัน|ถอนหลักประกัน|สเตคกิ้ง|ยกเลิกสเตคกิ้ง|" +
            "ถอนเดิมพัน|แลกเปลี่ยน|สวอป|แลกเหรียญ|สวอปเลย|แลกเปลี่ยนเลย|วางประมูล|ลงประมูล|ยื่นประมูล|ใส่ราคาประมูล|ยื่นเสนอราคา|วางราคา|อัปเกรด|" +
            "ดาวน์เกรด|อัพเกรด|อัปเกรดเป็นแผนที่สูงกว่า|ปล่อยเงิน|ปล่อยเงินค้ำประกัน|ปล่อยเงินประกัน|ปล่อยเงินมัดจำ|ปล่อยเงินเอสโครว์|ปล่อยเอสโครว|" +
            "ปล่อยเงินทุน|ปล่อยเงินจากเอสโครว์|ปล่อยเงินพักไว้|ปล่อยเงินที่พักไว้|ปล่อยเงินในเอสโครว์|ปล่อยเงินฝากประกัน|ปล่อยเงินฝากกลาง|" +
            "ปล่อยเงินจากบัญชีเอสโครว์|ปล่อยกองทุน|ปล่อยเงินกองทุน|ปล่อยหลักประกัน|ปล่อยเงินดูแลผลประโยชน์|ปล่อยเงินจาก escrow|ปล่อย escrow|" +
            "ปล่อยเงินที่กันไว้|ปล่อยเงินฝาก|ปล่อยเงินคนกลาง|ปล่อยเงินที่ถือไว้|ปลดล็อกเงิน|ปลดล็อกเงินค้ำประกัน|ปลดล็อกเงินประกัน|ปลดล็อกเงินมัดจำ|" +
            "ปลดล็อกเงินเอสโครว์|ปลดล็อกเอสโครว|ปลดล็อกเงินทุน|ปลดล็อกเงินจากเอสโครว์|ปลดล็อกเงินพักไว้|ปลดล็อกเงินที่พักไว้|ปลดล็อกเงินในเอสโครว์|" +
            "ปลดล็อกเงินฝากประกัน|ปลดล็อกเงินฝากกลาง|ปลดล็อกเงินจากบัญชีเอสโครว์|ปลดล็อกกองทุน|ปลดล็อกเงินกองทุน|ปลดล็อกหลักประกัน|" +
            "ปลดล็อกเงินดูแลผลประโยชน์|ปลดล็อกเงินจาก escrow|ปลดล็อก escrow|ปลดล็อกเงินที่กันไว้|ปลดล็อกเงินฝาก|ปลดล็อกเงินคนกลาง|ปลดล็อกเงินที่ถือไว้|" +
            "ปลดเงิน|ปลดเงินค้ำประกัน|ปลดเงินประกัน|ปลดเงินมัดจำ|ปลดเงินเอสโครว์|ปลดเอสโครว|ปลดเงินทุน|ปลดเงินจากเอสโครว์|ปลดเงินพักไว้|" +
            "ปลดเงินที่พักไว้|ปลดเงินในเอสโครว์|ปลดเงินฝากประกัน|ปลดเงินฝากกลาง|ปลดเงินจากบัญชีเอสโครว์|ปลดกองทุน|ปลดเงินกองทุน|ปลดหลักประกัน|" +
            "ปลดเงินดูแลผลประโยชน์|ปลดเงินจาก escrow|ปลด escrow|ปลดเงินที่กันไว้|ปลดเงินฝาก|ปลดเงินคนกลาง|ปลดเงินที่ถือไว้|เบิกเงินค้ำประกัน|" +
            "เบิกเงินประกัน|เบิกเงินมัดจำ|เบิกเงินเอสโครว์|เบิกเอสโครว|เบิกเงินทุน|เบิกเงินจากเอสโครว์|เบิกเงินพักไว้|เบิกเงินที่พักไว้|" +
            "เบิกเงินในเอสโครว์|เบิกเงินฝากประกัน|เบิกเงินฝากกลาง|เบิกเงินจากบัญชีเอสโครว์|เบิกกองทุน|เบิกเงินกองทุน|เบิกหลักประกัน|" +
            "เบิกเงินดูแลผลประโยชน์|เบิกเงินจาก escrow|เบิก escrow|เบิกเงินที่กันไว้|เบิกเงินฝาก|เบิกเงินคนกลาง|เบิกเงินที่ถือไว้|คืนเงินค้ำประกัน|" +
            "คืนเงินประกัน|คืนเงินมัดจำ|คืนเงินเอสโครว์|คืนเอสโครว|คืนเงินทุน|คืนเงินจากเอสโครว์|คืนเงินพักไว้|คืนเงินที่พักไว้|คืนเงินในเอสโครว์|" +
            "คืนเงินฝากประกัน|คืนเงินฝากกลาง|คืนเงินจากบัญชีเอสโครว์|คืนกองทุน|คืนเงินกองทุน|คืนหลักประกัน|คืนเงินดูแลผลประโยชน์|คืนเงินจาก escrow|" +
            "คืน escrow|คืนเงินที่กันไว้|คืนเงินฝาก|คืนเงินคนกลาง|คืนเงินที่ถือไว้|เพิ่มทิป|ทิป|ทิ้งทิป|ใส่ทิป|มอบทิป|สนับสนุน|ร่วมบริจาค|ให้ของขวัญ|" +
            "มอบของขวัญ|มอบเป็นของขวัญ|แลกรับ|แลกโค้ด|แลกของรางวัล|แลกรางวัล|แลก|แลกสิทธิ์|แลกใช้|แลกรับสิทธิ์|แลกรับรางวัล|แลกแต้ม|ถอนเหรียญที่ฝาก|" +
            "ยกเลิกสัญญา|ยกเลิกการเป็นสมาชิก|ทำให้ใบแจ้งหนี้เป็นโมฆะ|เพิกถอน|เพิกถอนสิทธิ์|เพิกถอนการเข้าถึง|ยกเลิกสิทธิ์|ถอนสิทธิ์|ยกเลิกการเข้าถึง|" +
            "เพิกถอนสิทธิ์การเข้าถึง|เพิกถอนสิทธิ์เข้าถึง|ยกเลิกสิทธิ์เข้าถึง|ยกเลิกสิทธิ์การเข้าถึง|ถอนสิทธิ์การเข้าถึง|ถอนสิทธิ์เข้าถึง|ตอบรับข้อเสนอ|" +
            "เซ็นรายการ|ลงชื่อ|ลงลายมือชื่อ|เชื่อมต่อกระเป๋าเงิน|เชื่อมโยงบัญชีธนาคาร|ฉันยินยอม")
        pairs("ยื่น",
            "เรียกเงินคืน|ข้อพิพาท|chargeback|การเรียกเก็บเงินคืน|เรียกเก็บเงินคืน|การโต้แย้ง|ปฏิเสธรายการ|ปฏิเสธการเรียกเก็บเงิน|เรียกคืนเงิน", "")
        pairs("ขอ|เริ่ม|เปิด|แจ้ง|ทำ",
            "เรียกเงินคืน|ข้อพิพาท|chargeback|คำขอเรียกเงินคืน|การเรียกเก็บเงินคืน|เรียกเก็บเงินคืน|การโต้แย้ง|คำขอคืนเงินผ่านธนาคาร|ปฏิเสธรายการ|" +
            "ปฏิเสธการเรียกเก็บเงิน|คำขอเรียกคืนเงิน|เรียกคืนเงิน", "")
        pairs("อัปเกรด", "แพ็กเกจ|แผน|แพ็คเกจ|แพลน|แพ็กเกจลง|แผนบริการ|แผนการใช้งาน", "")
        pairs("ดาวน์เกรด|อัพเกรด|ลดระดับ|เปลี่ยน|ปรับลด|เพิ่มระดับ|ปรับเพิ่ม|ลด|ปรับ",
            "แพ็กเกจ|แผน|แพ็คเกจ|เลย|แพลน|แพ็กเกจลง|แผนบริการ|แผนการใช้งาน", "")
        pairs("สิ้นสุด|บอกเลิก", "การสมัครสมาชิก|สมาชิก|แพ็กเกจ|สัญญา|การสมัคร|การเป็นสมาชิก|การสมัครรับข้อมูล|สมาชิกภาพ|การสมัครใช้งาน|แผน", "")
        pairs("ยกเลิก|ทำให้เป็นโมฆะ|โมฆะ", "ใบแจ้งหนี้|ใบกำกับภาษี|ใบเรียกเก็บเงิน|บิล", "")
        pairs("ยอมรับ|รับ|ตกลงรับ", "ข้อเสนอ|ใบเสนอราคา|สัญญา|ข้อเสนอนี้", "")
        pairs("เซ็น|ลงชื่อใน|ลงลายมือชื่อใน", "สัญญา|ข้อตกลง|ธุรกรรม", "")
    }
}
