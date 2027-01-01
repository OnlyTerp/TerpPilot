package terp.core

import org.junit.Assert.*
import org.junit.Test

/** A suggestion over the keyboard or under a box can hand a saved card or password to the app with one tap. */
class AutofillSuggestionTest {
    private val click = Step("do" to "click", "id" to 1)
    private val hold = Step("do" to "hold", "id" to 1)
    private val card = "Visa •••• 1234"
    private val login = "ana@example.com ••••••••"

    /** The suggestion is row 1. The cursor is in the box with this name. */
    private fun under(box: String, suggestion: String) =
        FakePhone(listOf(Row(1, Kind.ROW, suggestion), Row(2, Kind.FIELD, box)), "Shop", "example.shop").apply { focus = 2 }

    private fun asks(phone: FakePhone, step: Step, vararg shown: String) {
        val question = Gate.risk(step, phone)
        assertNotNull(phone.rows.first().label, question)
        for (text in shown) assertTrue(question, text in question!!)
    }

    @Test fun `a saved card under a card box asks and names the card and the app or site`() {
        val phone = under("Card number", card)
        asks(phone, click, "Press “$card” in Shop?")
        phone.url = "https://pay.example.com/checkout"
        asks(phone, click, card, "pay.example.com")
        // Chrome puts thin spaces and invisible marks between the dots.
        val dots = List(4) { "\u2022\u2060\u2006\u2060" }.joinToString("")
        for (name in listOf("•••• 1234", "**** 1234", "Visa 1234", "Mastercard ending in 1234", "Visa \u202a${dots}1234\u202c"))
            asks(under("Card number", name), click, "Shop")
    }

    @Test fun `a saved password asks and names the account and the app`() {
        asks(under("Email", login), click, "Press “$login” in Shop?")
        // The dots can be the row's value, and the box with the cursor can be the password.
        val split = under("Password", "ana@example.com")
        split.rows = listOf(Row(1, Kind.ROW, "ana@example.com", "••••••••"), Row(2, Kind.FIELD, "Password", secret = true))
        asks(split, click, login, "Shop")
        // The list of suggestions can be a window of its own, without a cursor.
        asks(FakePhone(listOf(Row(1, Kind.ROW, login, code = "android:id/autofill_dataset")), "Google Play services", "com.google.android.gms"), click, login)
    }

    @Test fun `an email suggestion without dots adds no question`() {
        assertNull(Gate.risk(click, under("Email", "ana@example.com")))
        assertNull(Gate.risk(hold, under("Email", "ana@example.com")))
    }

    @Test fun `a payment in the history of a bank adds no question`() {
        for (name in listOf("Visa 1234, \$12", card)) {
            val bank = FakePhone(listOf(Row(1, Kind.ROW, name), Row(2, Kind.FIELD, "Search")), "Bank", "example.bank")
            assertNull(name, Gate.risk(click, bank))
        }
    }

    @Test fun `an address suggestion adds no question`() {
        for (name in listOf("12 Main Street, Springfield", "Home · 12 Main Street · Springfield 1234"))
            assertNull(name, Gate.risk(click, under("Address", name)))
    }

    @Test fun `a long press on a saved card or password asks too`() {
        asks(under("Card number", card), hold, "Long press “$card” in Shop?")
        asks(under("Email", login), hold, "Long press “$login” in Shop?")
    }
}
