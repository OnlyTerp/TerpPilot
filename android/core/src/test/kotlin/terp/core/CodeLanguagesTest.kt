package terp.core

import org.junit.Assert.*
import org.junit.Test

/** Sign-in codes in more languages, and in English sentences that never say "code". */
class CodeLanguagesTest {
    private fun hidden(text: String) = assertEquals(text, text.replace("482913", "(hidden code)"), Describe.hideCodes(text))
    private fun unchanged(text: String) = assertEquals(text, text, Describe.hideCodes(text))

    private fun listed(vararg rows: Row): String =
        Describe.list(Seen.read(FakePhone(rows.toList(), "Messages"), 1080, 1920), "what does it say", 20_000).text

    @Test fun `a code is hidden in each language`() {
        for (text in listOf(
            "Je verificatiecode is 482913", "482913 is je Example-verificatiecode",
            "Twój kod weryfikacyjny to 482913", "Nie podawaj nikomu kodu weryfikacyjnego 482913", "Kod bezpieczenstwa: 482913",
            "Din verifieringskod är 482913", "Verifieringskoden är 482913", "Din säkerhetskod är 482913", "Din inloggningskod är 482913",
            "Din bekræftelseskode er 482913", "Bekræftelseskoden er 482913", "Din bekraeftelseskode er 482913", "Din sikkerhedskode er 482913",
            "Din bekreftelseskode er 482913", "Verifiseringskoden er 482913", "Din påloggingskode er 482913",
            "Doğrulama kodu: 482913", "Doğrulama kodunuz 482913", "DOĞRULAMA KODUNUZ: 482913", "Dogrulama kodunuz: 482913",
            "Example kodunuz: 482913", "Kodunuz 482913", "GİRİŞ KODU 482913",
            "Ваш код підтвердження: 482913", "КОД ПІДТВЕРДЖЕННЯ 482913", "Не повідомляйте нікому коду підтвердження 482913",
            "Kode verifikasi Anda adalah 482913", "482913 adalah kode verifikasinya",
            "Mã xác minh của bạn là 482913", "MÃ XÁC MINH: 482913", "Ma xac minh cua ban la 482913",
            "आपका सत्यापन कोड 482913 है", "482913 आपका सत्यापन कोड है",
        )) hidden(text)
    }

    @Test fun `a code is hidden in English that only says what to do with it`() {
        for (text in listOf("Use 482913 to sign in", "Enter 482913 to log in to Example", "Enter 482913 to log into Example",
            "Use 482913 to verify your number", "Use code 482913 to sign in"))
            hidden(text)
        assertEquals("Use (hidden code) to sign in", Describe.hideCodes("Use 482 913 to sign in"))
        assertEquals("Use (hidden code) to sign in", Describe.hideCodes("Use G-482913 to sign in"))
    }

    @Test fun `a code alone in the row after its label is hidden`() {
        for (label in listOf("Verificatiecode", "Kod weryfikacyjny")) {
            val text = listed(Row(1, Kind.TEXT, label), Row(2, Kind.TEXT, "482913"))
            assertFalse(text, "482913" in text)
            assertTrue(text, label in text && "[2] text \"(hidden code)\"" in text)
        }
    }

    @Test fun `a promo code in the same message does not show the sign-in code`() {
        hidden("Promo code inside! Je verificatiecode is 482913")
    }

    @Test fun `other numbers after use and enter stay`() {
        for (text in listOf("Use 2026 templates", "Enter 4000 as your postcode", "Use 2026 templates to sign in faster", "Enter 4000 to see shops near you"))
            unchanged(text)
    }

    @Test fun `numbers that are no sign-in codes stay`() {
        for (text in listOf("Order 482913 is on its way", "Posta kodunuz 34000", "İndirim kodunuz 20262027", "Kod pocztowy 00950", "Kode pos 10110",
            "Поштовий код 01001", "Mã giảm giá 20262027"))
            unchanged(text)
    }
}
