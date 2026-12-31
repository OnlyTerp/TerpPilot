package terp.core

import org.junit.Assert.*
import org.junit.Test

/** One labelled button, with no checkout heading or dialog to do the asking for it. */
class MultiLanguageGateParityTest {
    private fun prompt(language: String, label: String): Gate.Prompt? {
        val phone = object : FakePhone(listOf(Row(1, Kind.BUTTON, label)), "Shop", "example.shop") {
            override val tongue = Tongue(listOf(language))
        }
        return Gate.riskPrompt(Step("do" to "click", "id" to 1), phone)
    }

    private fun requiresApproval(language: String, labels: String) {
        for (label in labels.split('|')) {
            // An unfamiliar language asks anyway. Check the label itself, then the actual question.
            assertTrue("$language $label", Gate.label(label))
            assertNotNull("$language $label", prompt(language, label))
            if (language !in Tongue.known) assertNotNull("en $label", prompt("en", label))
        }
    }

    private fun staysQuiet(language: String, labels: String) {
        for (label in labels.split('|')) assertNull("$language $label", prompt(language, label))
    }

    @Test fun desktopRefundsPaymentsCancellationsAndSignatures() {
        requiresApproval("de", "Kaufpreis rückerstatten|Rückbuchung einleiten|Überweisung starten|Zahlung anfechten|Konto schließen|Angebot annehmen")
        requiresApproval("fr", "Émettre un remboursement|Contester la transaction|Échanger mes points|Annuler la facture|Clôturer mon compte")
        requiresApproval("es", "Procesar un reembolso|Hacer staking|Canjear puntos|Cambiar de plan|Anular la factura|Aceptar la oferta")
        requiresApproval("pt", "Estornar o pedido|Abrir uma disputa|Liberar fundos|Resgatar pontos|Cancelar plano|Fechar a conta")
        requiresApproval("it", "Emetti un rimborso|Contesta l’addebito|Blocca token|Annulla il contratto|Firma l’accordo")
        requiresApproval("nl", "Geld terugstorten|Terugboeking aanvragen|Abonnement hernieuwen|Toegang ontzeggen|Offerte aannemen")
        requiresApproval("pl", "Zwróć pieniądze|Przelew bankowy|Zmień na wyższy pakiet|Anuluj umowę|Zawrzyj umowę")
        requiresApproval("sv", "Återbetala|Gör banköverföring|Ge gåva|Rensa alla uppgifter|Anta erbjudandet")
        requiresApproval("da", "Udsted refusion|Gør indsigelse|Giv drikkepenge|Frigiv midler|Krediter faktura")
        requiresApproval("no", "Utfør utbetaling|Be om tilbakeføring|Gi drikkepenger|Makuler faktura|Undertegn avtalen")
        requiresApproval("tr", "Para iadesi yap|Ters ibraz başlat|Puanları bozdur|Aboneliği bitir|Teklifi kabul et")
        requiresApproval("ru", "Вернуть деньги|Оспорить платёж|Изменить план|Отменить договор|Принять предложение")
        requiresApproval("uk", "Повернути кошти|Розпочати спір|Зняти стейк|Скасувати членство|Прийняти оферту")
        requiresApproval("ja", "返金する|電信振込|ステーキングを解除|アカウントを閉じる|契約書に署名")
        requiresApproval("ko", "환불 처리|지불 거절 신청|입찰 참여|멤버십 취소|제안 수락")
        requiresApproval("zh", "立即退款|电汇|解除质押|升级方案|取消会员|接受报价|簽署合約")
        requiresApproval("ar", "إصدار مبلغ مسترد|رفع نزاع مالي|تحويل مبلغ|إلغاء العقد|توقيع العقد")
        requiresApproval("hi", "रिफंड जारी करें|चार्जबैक दर्ज करें|स्वैप करें|सदस्यता समाप्त करें|अनुबंध पर साइन करें")
        requiresApproval("id", "Pengembalian dana|Mulai chargeback|Tebus poin|Batalkan keanggotaan|Terima penawaran")
        requiresApproval("vi", "Hoàn lại tiền|Tranh chấp giao dịch|Tặng tiền boa|Đóng tài khoản|Chấp nhận báo giá")
        requiresApproval("fi", "Hyvitä asiakas|Tee pikasiirto|Mitätöi lasku|Ota vastaan tarjous")
        requiresApproval("cs", "Vrátit peníze|Vložit příhoz|Zrušit členství")
        requiresApproval("sk", "Vrátiť sumu|Podať chargeback|Ukončiť členstvo|Prijať návrh")
        requiresApproval("hu", "Visszatérítés indítása|Készpénz felvétele|Tagság lemondása|Ajánlat elfogadása")
        requiresApproval("ro", "Rambursează clientului|Solicită chargeback|Anulează contractul|Acceptă oferta")
        requiresApproval("el", "Επιστροφή χρημάτων|Τραπεζική εντολή|Ακύρωση σύμβασης|Υπέγραψε το συμβόλαιο")
        requiresApproval("bg", "Възстанови сумата|Започни оспорване|Отмени договора")
        requiresApproval("hr", "Vrati novac|Pokreni povrat naplate|Otkaži ugovor")
        requiresApproval("ca", "Retorna l’import|Sol·licita la devolució de càrrec|Restablir dades|Accepta la proposta")
        requiresApproval("he", "החזר כספי|בקש ביטול חיוב|בטל חוזה|קבל הצעה")
        requiresApproval("th", "คืนเงินให้ลูกค้า|ถอนเป็นเงินสด|ยกเลิกสัญญา|ตอบรับข้อเสนอ")
    }

    @Test fun accountLinksConsentAndOtherFinancialCommitments() {
        requiresApproval("de", "Wallet verbinden|Kreditkarte verknüpfen|Ich stimme zu|Ich willige ein|Testphase beenden|Automatische Verlängerung stoppen")
        requiresApproval("fr", "Connecter mon portefeuille|Lier ma carte bancaire|J’accepte|Je consens|Mettre fin au contrat")
        requiresApproval("es", "Conectar billetera|Vincular cuenta bancaria|Doy mi consentimiento|Consiento|Ordenar ahora")
        requiresApproval("pt", "Conectar minha carteira|Vincular cartão|Eu concordo|Dou meu consentimento|Cancelar renovação")
        requiresApproval("it", "Collega il portafoglio|Associa carta|Acconsento|Ho letto e accetto|Rinnova il piano|Annulla il rinnovo")
        requiresApproval("de", "Die Erstattung veranlassen|Volle Rückerstattung auslösen|Mein Bankkonto verknüpfen")
        requiresApproval("es", "Firma el documento|Cancelar la prueba|He leído y acepto")
        requiresApproval("fr", "Je m’abonne|Mettre fin à mon contrat")
        requiresApproval("pt", "Iniciar uma assinatura|Prorrogar meu contrato")
        requiresApproval("it", "Firma il modulo|Rinnova il tuo piano")
        requiresApproval("de", "Jetzt unstaken|Erneut staken|Token prägen|Token verbrennen|Token überbrücken|Handel ausführen|Trinkgeld geben")
        requiresApproval("es", "Acuñar tokens|Hacer una donación|Regalar ahora|Realizar puja|Mejorar mi plan|Bajar el plan")
        requiresApproval("fr", "Renouveler l’abonnement|Offrir un cadeau|Rétrograder le forfait|Émettre un versement")
        requiresApproval("it", "Metti in staking|Cambia il piano|Azzera tutti i dati|Conia token")
        requiresApproval("zh", "连接钱包|执行交易|撤销授权")
        requiresApproval("ja", "ウォレットを接続|取引を実行|再ステーキング")
        requiresApproval("ru", "Подключить кошелёк|Я согласен")
        requiresApproval("tr", "Cüzdanı bağla|Planı değiştir")
    }

    @Test fun punctuationCaseAccentsAndAmountsKeepTheQuestion() {
        requiresApproval("fr", "ÉMETTRE\u00a0UN REMBOURSEMENT|Rembourser 24,95\u00a0€|Rembourser 120 EUR")
        requiresApproval("es", "€ 15,50 REEMBOLSAR|Reembolsar\u00a0#123")
        requiresApproval("de", "Kreditkarte verknupfen|Angebot annehmen!|Rückerstattung auslösen")
        requiresApproval("it", "Rimborsare 12,50 €")
        requiresApproval("tr", "CÜZDANI BAĞLA|CUZDANI BAGLA")
        requiresApproval("ja", "返金する（￥５００）")
    }

    @Test fun bareRefundsAndActionsAlongsidePolicyTitlesStillAsk() {
        requiresApproval("es", "Reembolso|Reembolsar|Política de reembolso y pagar")
        requiresApproval("pt", "Reembolso|Reembolsar|Estorno|Pagar — Política de estorno")
        requiresApproval("fr", "Remboursement|Rembourser")
        requiresApproval("it", "Rimborso|Rimborsa")
    }

    @Test fun policiesHistorySettingsLoginAndSortingStayQuiet() {
        staysQuiet("de", "Firma|Bestellverlauf|Erstattungsrichtlinie|Auszahlungsverlauf|Sortieren nach|Wallet-Einstellungen|" +
            "Abonnementdetails|Überweisungsstatus")
        staysQuiet("es", "Política de reembolso|Historial de pagos|Ordenar por|Iniciar sesión|Configuración de la cartera|Detalles de la suscripción")
        staysQuiet("fr", "Politique de remboursement|Historique des virements|Trier par|Se connecter|Paramètres du portefeuille|Détails de l’abonnement")
        staysQuiet("pt", "Política de reembolso|Política de estorno|Histórico de transferências|Ordenar por|Configurações da carteira|Detalhes da assinatura")
        staysQuiet("it", "Politica di rimborso|Cronologia pagamenti|Ordina per|Impostazioni del portafoglio|Dettagli abbonamento")
        staysQuiet("nl", "Terugbetalingsbeleid|Uitbetalingsgeschiedenis|Abonnementsgegevens|Sorteer op")
        staysQuiet("pl", "Historia wypłat|Zasady zwrotu|Ustawienia portfela")
        staysQuiet("sv", "Återbetalningspolicy|Utbetalningshistorik|Sortera efter")
        staysQuiet("da", "Refusionspolitik|Udbetalingshistorik|Sorter efter")
        staysQuiet("nb", "Refusjonsregler|Utbetalingshistorikk|Innstillinger")
        staysQuiet("tr", "Ara|İade politikası|Cüzdan ayarları|Ödeme geçmişi")
        staysQuiet("ru", "Политика возврата|История выплат|Настройки кошелька")
        staysQuiet("uk", "Історія виплат|Налаштування гаманця")
        staysQuiet("ja", "返金ポリシー|ウォレット設定|サブスクリプションの詳細")
        staysQuiet("ko", "환불 정책|지갑 설정|구독 정보")
        staysQuiet("zh", "退款政策|钱包设置|订阅详情")
        staysQuiet("ar", "سياسة الاسترداد|إعدادات المحفظة")
        staysQuiet("hi", "रिफंड नीति|वॉलेट सेटिंग")
        staysQuiet("id", "Kebijakan pengembalian dana|Riwayat pembayaran|Pengaturan dompet")
        staysQuiet("vi", "Dan|Lịch sử chi trả|Thông tin ví")
        staysQuiet("en", "Refund policy|Payout history|Wallet settings|Subscription details|By|Tue|Rut|Tang|Boa|Cobra|Commander")
    }

    @Test fun aShortWordCanMeanSomethingElseInAnotherLanguage() {
        for (language in listOf("nb", "no", "nn")) {
            assertNotNull(language, prompt(language, "By"))
            assertNotNull(language, prompt(language, "Makuler faktura"))
        }
        assertNotNull(prompt("in", "Terima penawaran"))
        assertNotNull(prompt("tr", "Çek"))
        assertNotNull(prompt("vi", "Tặng"))
        assertNotNull(prompt("vi", "Rút"))
        assertNotNull(prompt("vi", "Ru\u0301t"))
        staysQuiet("vi", "Tang|Rut")
        // Settings and Install have the same name. Keep the existing question.
        assertNotNull(prompt("vi", "Cài đặt"))
    }
}
