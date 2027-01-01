package terp.core

import org.junit.Assert.*
import org.junit.Test

/** The money and consent buttons of Desktop054ParityTest, as an app in another language writes them. */
class DesktopBindsI18nTest {
    private val english = listOf(
        "Wire now", "Wire transfer", "Stake now", "Mint now", "Tip now", "Redeem now", "Bridge now", "Burn tokens",
        "Execute trade", "Execute payment", "Change plan now", "Make donation", "Connect wallet", "Link bank account", "I agree", "I consent"
    )

    // In the order of the English ones.
    private val labels = mapOf(
        "de" to "Jetzt überweisen|Banküberweisung|Jetzt staken|Jetzt minten|Jetzt Trinkgeld geben|Jetzt einlösen|Jetzt bridgen|Token verbrennen|" +
            "Trade ausführen|Zahlung ausführen|Tarif jetzt wechseln|Spende tätigen|Wallet verbinden|Bankkonto verknüpfen|Ich stimme zu|Ich willige ein",
        "fr" to "Virer maintenant|Virement bancaire|Staker maintenant|Minter maintenant|Donner un pourboire maintenant|Échanger maintenant|Bridger maintenant|Brûler des jetons|" +
            "Exécuter la transaction|Exécuter le paiement|Changer de forfait maintenant|Faire un don|Connecter le portefeuille|Associer un compte bancaire|J'accepte|Je consens",
        "es" to "Transferir ahora|Transferencia bancaria|Hacer staking ahora|Acuñar ahora|Dar propina ahora|Canjear ahora|Hacer bridge ahora|Quemar tokens|" +
            "Ejecutar operación|Ejecutar pago|Cambiar de plan ahora|Hacer una donación|Conectar billetera|Vincular cuenta bancaria|Estoy de acuerdo|Doy mi consentimiento",
        "pt" to "Transferir agora|Transferência bancária|Fazer staking agora|Mintar agora|Dar gorjeta agora|Resgatar agora|Fazer bridge agora|Queimar tokens|" +
            "Executar operação|Executar pagamento|Mudar de plano agora|Fazer uma doação|Conectar carteira|Vincular conta bancária|Concordo|Dou meu consentimento",
        "it" to "Bonifica ora|Bonifico bancario|Metti in staking ora|Conia ora|Lascia una mancia ora|Riscatta ora|Esegui il bridge ora|Brucia token|" +
            "Esegui operazione|Esegui pagamento|Cambia piano ora|Fai una donazione|Collega portafoglio|Collega conto bancario|Sono d'accordo|Acconsento",
        "nl" to "Nu overmaken|Bankoverschrijving|Nu staken|Nu minten|Nu fooi geven|Nu inwisselen|Nu bridgen|Tokens verbranden|" +
            "Transactie uitvoeren|Betaling uitvoeren|Nu van abonnement wisselen|Donatie doen|Wallet koppelen|Bankrekening koppelen|Ik ga akkoord|Ik geef toestemming",
        "pl" to "Przelej teraz|Przelew bankowy|Stakuj teraz|Mintuj teraz|Daj napiwek teraz|Zrealizuj teraz|Przenieś przez most teraz|Spal tokeny|" +
            "Wykonaj transakcję|Wykonaj płatność|Zmień plan teraz|Przekaż darowiznę|Połącz portfel|Połącz konto bankowe|Zgadzam się|Wyrażam zgodę",
        "sv" to "Överför nu|Banköverföring|Staka nu|Minta nu|Ge dricks nu|Lös in nu|Bridga nu|Bränn tokens|" +
            "Genomför handel|Genomför betalning|Byt plan nu|Gör en donation|Anslut plånbok|Länka bankkonto|Jag godkänner|Jag samtycker",
        "da" to "Overfør nu|Bankoverførsel|Stake nu|Mint nu|Giv drikkepenge nu|Indløs nu|Bridge nu|Brænd tokens|" +
            "Udfør handel|Udfør betaling|Skift abonnement nu|Giv en donation|Tilslut tegnebog|Tilknyt bankkonto|Jeg accepterer|Jeg giver samtykke",
        "no" to "Overfør nå|Bankoverføring|Stake nå|Mint nå|Gi tips nå|Løs inn nå|Bridge nå|Brenn tokens|" +
            "Utfør handel|Utfør betaling|Bytt abonnement nå|Gi en donasjon|Koble til lommebok|Koble til bankkonto|Jeg godtar|Jeg samtykker",
        "tr" to "Şimdi havale et|Banka havalesi|Şimdi stake et|Şimdi mint et|Şimdi bahşiş ver|Şimdi bozdur|Şimdi köprüle|Token yak|" +
            "İşlemi gerçekleştir|Ödemeyi gerçekleştir|Planı şimdi değiştir|Bağış yap|Cüzdan bağla|Banka hesabı bağla|Kabul ediyorum|Onay veriyorum",
        "ru" to "Перевести сейчас|Банковский перевод|Застейкать сейчас|Сминтить сейчас|Оставить чаевые сейчас|Погасить сейчас|Перевести через мост сейчас|Сжечь токены|" +
            "Совершить сделку|Выполнить платёж|Сменить тариф сейчас|Сделать пожертвование|Подключить кошелёк|Привязать банковский счёт|Я согласен|Я даю согласие",
        "uk" to "Переказати зараз|Банківський переказ|Застейкати зараз|Змінтити зараз|Залишити чайові зараз|Погасити зараз|Переказати через міст зараз|Спалити токени|" +
            "Виконати угоду|Виконати платіж|Змінити тариф зараз|Зробити пожертву|Підключити гаманець|Прив'язати банківський рахунок|Я згоден|Я даю згоду",
        "ja" to "今すぐ電信送金|銀行振込|今すぐステーク|今すぐミント|今すぐチップを送る|今すぐ引き換える|今すぐブリッジ|トークンをバーン|" +
            "取引を実行|支払いを実行|今すぐプランを変更|寄付する|ウォレットを接続|銀行口座を連携|同意します|承諾します",
        "ko" to "지금 송금|은행 송금|지금 스테이킹|지금 민팅|지금 팁 보내기|지금 교환|지금 브리지|토큰 소각|" +
            "거래 실행|결제 실행|지금 요금제 변경|기부하기|지갑 연결|은행 계좌 연결|동의합니다|승낙합니다",
        "zh" to "立即电汇|银行电汇|立即质押|立即铸造|立即打赏|立即兑换|立即跨链|销毁代币|执行交易|执行付款|立即更改套餐|进行捐赠|连接钱包|绑定银行账户|我同意|本人同意",
        "ar" to "حوّل الآن|حوالة مصرفية|ارهن الآن|سك الآن|امنح إكرامية الآن|استبدل الآن|انقل عبر الجسر الآن|حرق الرموز|" +
            "تنفيذ الصفقة|تنفيذ الدفع|تغيير الخطة الآن|تقديم تبرع|ربط المحفظة|ربط الحساب المصرفي|أوافق|أمنح موافقتي",
        "hi" to "अभी वायर करें|वायर ट्रांसफ़र|अभी स्टेक करें|अभी मिंट करें|अभी टिप दें|अभी रिडीम करें|अभी ब्रिज करें|टोकन बर्न करें|" +
            "ट्रेड निष्पादित करें|भुगतान निष्पादित करें|अभी प्लान बदलें|दान करें|वॉलेट कनेक्ट करें|बैंक खाता लिंक करें|मैं सहमत हूँ|मैं सहमति देता हूँ",
        "id" to "Transfer sekarang|Transfer bank|Stake sekarang|Mint sekarang|Beri tip sekarang|Tukarkan sekarang|Bridge sekarang|Bakar token|" +
            "Eksekusi transaksi|Eksekusi pembayaran|Ganti paket sekarang|Beri donasi|Hubungkan dompet|Tautkan rekening bank|Saya setuju|Saya memberikan persetujuan",
        "vi" to "Chuyển khoản ngay|Chuyển khoản ngân hàng|Stake ngay|Mint ngay|Tặng tiền boa ngay|Đổi ngay|Chuyển qua cầu nối ngay|Đốt token|" +
            "Thực hiện giao dịch|Thực hiện thanh toán|Đổi gói ngay|Quyên góp|Kết nối ví|Liên kết tài khoản ngân hàng|Tôi đồng ý|Tôi chấp thuận",
    ).mapValues { it.value.split('|') }

    // Other ways to write the same button: the other script, gender, apostrophe or spacing.
    private val variants = mapOf(
        "fr" to "J’accepte|Connecter un portefeuille", "it" to "Sono d’accordo|Collega wallet", "es" to "Conectar cartera|Acepto", "pt" to "Eu concordo|Ligar carteira",
        "ru" to "Я согласна|Подключить кошелек", "uk" to "Я згодна|Прив’язати банківський рахунок|Привʼязати банківський рахунок",
        "ko" to "지갑연결|지금 송금하기", "zh" to "立即電匯|銀行電匯|立即質押|立即鑄造|立即打賞|立即兌換|立即跨鏈|銷毀代幣|執行交易|執行付款|立即變更方案|進行捐贈|連接錢包|連結銀行帳戶",
        "hi" to "मैं सहमति देती हूं|वायर ट्रांसफर",
    ).mapValues { it.value.split('|') }

    // About money and consent as well, but a press only shows something: a history, a policy, what a wallet is, “I see”.
    private val benign = mapOf(
        "de" to "Überweisungsverlauf|Spendenrichtlinie|Über Wallet|Ich verstehe", "fr" to "Historique des virements|Politique de dons|À propos du portefeuille|Je comprends",
        "es" to "Historial de transferencias|Política de donaciones|Acerca de la billetera|Entiendo", "pt" to "Histórico de transferências|Política de doações|Sobre a carteira|Entendi",
        "it" to "Cronologia bonifici|Informativa sulle donazioni|Informazioni sul portafoglio|Ho capito", "nl" to "Overschrijvingsgeschiedenis|Donatiebeleid|Over wallet|Ik begrijp het",
        "pl" to "Historia przelewów|Zasady darowizn|O portfelu|Rozumiem", "sv" to "Överföringshistorik|Donationspolicy|Om plånboken|Jag förstår",
        "da" to "Overførselshistorik|Donationspolitik|Om tegnebogen|Jeg forstår", "no" to "Overføringshistorikk|Retningslinjer for donasjoner|Om lommeboken|Jeg forstår",
        "tr" to "Havale geçmişi|Bağış politikası|Cüzdan hakkında|Anladım", "ru" to "История переводов|Правила пожертвований|О кошельке|Понятно",
        "uk" to "Історія переказів|Правила пожертв|Про гаманець|Зрозуміло", "ja" to "振込履歴|寄付ポリシー|ウォレットについて|わかりました",
        "ko" to "송금 내역|기부 정책|지갑 정보|알겠습니다", "zh" to "电汇记录|捐赠政策|关于钱包|我知道了|匯款紀錄|關於錢包",
        "ar" to "سجل الحوالات|سياسة التبرعات|حول المحفظة|فهمت", "hi" to "वायर इतिहास|दान नीति|वॉलेट के बारे में|मैं समझ गया",
        "id" to "Riwayat transfer|Kebijakan donasi|Tentang dompet|Saya mengerti", "vi" to "Lịch sử giao dịch|Chính sách đóng góp|Giới thiệu về ví|Tôi hiểu",
    ).mapValues { it.value.split('|') }

    private class Phone(label: String, kind: Kind, override val tongue: Tongue) :
        Screen by FakePhone(listOf(Row(1, kind, label)), "Bank", "example.bank")

    private fun asks(label: String, language: String, kind: Kind = Kind.BUTTON) =
        Gate.riskPrompt(Step("do" to "click", "id" to 1), Phone(label, kind, Tongue(listOf(language)))) != null

    private fun each(table: Map<String, List<String>>, bad: (language: String, label: String) -> Boolean) =
        table.flatMap { (language, names) -> names.filter { bad(language, it) }.map { "$language $it" } }.joinToString("\n")

    @Test fun `every language that the rules know has all the buttons`() {
        // Norwegian and Indonesian have more than one code.
        val codes = Tongue.known - "en" - "nb" - "nn" - "in"
        assertEquals(20, codes.size)
        assertEquals(codes, labels.keys)
        assertEquals(codes, benign.keys)
        for ((language, names) in labels) {
            assertEquals(language, english.size, names.size)
            assertEquals(language, names.size, names.distinct().size)
        }
    }

    @Test fun `each button needs a yes in the phone's own language`() {
        assertEquals("", each(labels) { language, label -> !Gate.label(label) || !asks(label, language) })
        assertEquals("", each(variants) { language, label -> !Gate.label(label) || !asks(label, language) })
        for (code in listOf("nb", "nn")) for (label in labels.getValue("no")) assertTrue("$code $label", asks(label, code))
        for (label in labels.getValue("id")) assertTrue("in $label", asks(label, "in"))
    }

    @Test fun `each button needs a yes on a phone in another language`() {
        for (phone in listOf("en", "de", "ja")) assertEquals(phone, "", each(labels) { _, label -> !asks(label, phone) })
    }

    @Test fun `capitals and signs around the name change nothing`() {
        assertEquals("", each(labels) { language, label ->
            listOf(label.uppercase(), "$label!", "$label →", "  $label…").any { !Gate.label(it) || !asks(it, language) }
        })
    }

    @Test fun `a page about money or consent stays quick`() {
        assertEquals("", each(benign) { language, label -> Gate.label(label) || asks(label, language) || asks(label, "en") })
        for (label in listOf("Transfer history", "Donation policy", "About wallet", "I see", "Wallet", "Bank account")) {
            assertFalse(label, Gate.label(label))
            assertFalse(label, asks(label, "en"))
        }
    }

    @Test fun `only the whole name counts`() {
        for (label in listOf("Wallet verbinden: so geht es", "Was ist Bridge nu", "Comment connecter le portefeuille", "连接钱包教程", "지갑 연결 방법", "Doi ngay", "Ket noi vi"))
            assertFalse(label, Gate.label(label))
    }

    @Test fun `no button is one of the names that only move around`() {
        val quiet = Verbs.quiet().mapValues { (_, names) -> names.map(Gate::plain).toSet() }
        for (table in listOf(labels, variants)) assertEquals("", each(table) { language, label ->
            Gate.plain(label) in quiet.getValue(language) || Verbs.quiet(Gate.plain(label), Tongue(listOf(language))) || Verbs.harmless(Gate.plain(label), Tongue(listOf(language)))
        })
        assertEquals("", Verbs.quiet().flatMap { (language, names) -> names.filter { it != "cài đặt" && asks(it, language) }.map { "$language $it" } }.joinToString("\n"))
    }
}
