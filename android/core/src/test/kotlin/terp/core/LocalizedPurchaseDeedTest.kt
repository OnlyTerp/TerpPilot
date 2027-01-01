package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Deed.BUY
import terp.core.Asked.Part.TOTAL
import terp.core.Event.Hold.Action

class LocalizedPurchaseDeedTest {
    private fun orderScreen(
        button: String,
        totals: List<String> = listOf("Total 12 €"),
        selectedItem: Boolean = true,
    ): FakePhone {
        val rows = buildList {
            add(Row(1, Kind.ROW, "Tea × 1", selected = if (selectedItem) true else null))
            totals.forEachIndexed { i, line -> add(Row(2 + i, Kind.TEXT, line)) }
            add(Row(10, Kind.BUTTON, button))
        }
        return FakePhone(rows, "Shop", "example.shop")
    }

    private fun review(phone: FakePhone, id: Int = 10): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to id), seen, seen.row(id))!!
    }

    @Test fun firstElevenLanguagesRecognizeFinalOrderReviewAsBuy() {
        val buttons = listOf(
            "en" to "Place order",
            "de" to "Jetzt bestellen",
            "fr" to "Valider la commande",
            "es" to "Tramitar pedido",
            "pt" to "Fechar pedido",
            "it" to "Acquista",
            "nl" to "Bestelling plaatsen",
            "pl" to "Złóż zamówienie",
            "sv" to "Slutför köp",
            "da" to "Gennemfør køb",
            "nb" to "Fullfør kjøp",
        )
        for ((lang, label) in buttons) {
            val phone = orderScreen(label)
            val step = Step("do" to "click", "id" to 10)
            assertNotNull("$lang / $label", Gate.riskPrompt(step, phone))
            val a = review(phone)
            assertEquals("$lang / $label", BUY, a.deed)
            assertEquals("$lang / $label", "12 EUR", a.total.toString())
            assertTrue("$lang / $label", a.yes)
        }
    }

    @Test fun nextTenLanguagesRecognizeFinalOrderReviewAsBuy() {
        val buttons = listOf(
            "tr" to "Sipariş ver",
            "ru" to "Оформить заказ",
            "uk" to "Оформити замовлення",
            "ja" to "注文を確定する",
            "ko" to "주문하기",
            "zh" to "立即购买",
            "ar" to "إتمام الشراء",
            "hi" to "ऑर्डर दें",
            "id" to "Buat pesanan",
            "vi" to "Đặt hàng",
        )
        for ((lang, label) in buttons) {
            val phone = orderScreen(label)
            val step = Step("do" to "click", "id" to 10)
            assertNotNull("$lang / $label", Gate.riskPrompt(step, phone))
            val a = review(phone)
            assertEquals("$lang / $label", BUY, a.deed)
            assertEquals("$lang / $label", "12 EUR", a.total.toString())
            assertTrue("$lang / $label", a.yes)
        }
    }

    @Test fun missingOrConflictingTotalsLeavePurchaseUnapprovable() {
        val missing = review(orderScreen("Valider la commande", totals = emptyList()))
        assertEquals(BUY, missing.deed)
        assertFalse(missing.yes)
        assertTrue(TOTAL in missing.unknown)

        val conflicting = review(orderScreen("Valider la commande", totals = listOf("Total 12 €", "Total 15 €")))
        assertEquals(BUY, conflicting.deed)
        assertFalse(conflicting.yes)
        assertTrue(TOTAL in conflicting.unknown)
    }

    @Test fun frenchOrderReviewPreservesOriginalSpellingAndUsesOrderAction() = runBlocking {
        val phone = orderScreen("Valider la commande")
        val holds = mutableListOf<Event.Hold>()
        val pilot = Pilot(phone, phone, { null }, { null }, { holds += it; true })
        assertEquals(Status.DONE, pilot.run("press Valider la commande").status)
        val h = holds.single()
        val a = requireNotNull(h.asked)
        assertEquals("Valider la commande", a.word)
        assertEquals(BUY, a.deed)
        assertEquals("12 EUR", a.total.toString())
        assertEquals(Action.ORDER, h.action)
        assertEquals(listOf("press Valider la commande"), phone.did)
    }

    @Test fun checkoutNavigationAndOrderHistoryNeverBecomeBuy() {
        for (label in listOf("Zur Kasse", "去结算", "Order history")) {
            val a = review(orderScreen(label))
            assertNotEquals(label, BUY, a.deed)
        }
    }
}
