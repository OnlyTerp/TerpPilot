package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Deed.*
import terp.core.Asked.Part.TOTAL
import terp.core.Event.Hold.Action

class LocalizedRenewalEvidenceTest {
    private val step = Step("do" to "click", "id" to 1)

    private fun checkout(button: String, today: String, later: Row) = FakePhone(
        listOf(Row(2, Kind.TEXT, today), later, Row(1, Kind.BUTTON, button)), "Shop", "example.shop"
    )

    private fun read(phone: FakePhone): Asked {
        val page = Seen.read(phone, phone.width, phone.height)
        return Facts.read(step, page, page.row(1))!!
    }

    @Test fun `equal and lower renewals are separate charges`() {
        fun manual(button: String, today: String, renewal: String, deed: Asked.Deed) {
            val asked = read(checkout(button, today, Row(3, Kind.TEXT, renewal)))
            assertEquals(renewal, deed, asked.deed)
            assertNull(renewal, asked.total)
            assertEquals(renewal, setOf(TOTAL), asked.unknown)
            assertFalse(renewal, asked.yes)
        }
        manual("Kaufen", "Gesamt 45 €", "Verlängert sich für 45 €/Monat", BUY)
        manual("Payer", "Total 45 €", "Renouvellement automatique à 15 €/mois", PAY)
        manual("Reservar", "Total 45 €", "Se renueva por 15 €/mes", BOOK)
        manual("Kaufen", "Gesamt 45 €", "VERLA\u0308NGERT SICH FU\u0308R 15,50 EUR/Monat", BUY)
    }

    @Test fun `only an explicit applicable recurring charge changes the total`() {
        for (other in listOf(
            Row(3, Kind.RADIO, "Se renueva por 15 €/año", selected = false),
            Row(3, Kind.TEXT, "No se renueva por 15 €/mes"),
            Row(3, Kind.TEXT, "Se renueva por 15 €/mes (opcional)"),
            Row(3, Kind.TEXT, "Se renueva por 15/mes"),
            Row(3, Kind.TEXT, "Renouvellement automatique à 15 €"),
            Row(3, Kind.TEXT, "Verlängert sich für 15 €/kg"),
            Row(3, Kind.TEXT, "Se renueva por 15 €/mes", secret = true),
            Row(3, Kind.FIELD, "Notes", "Se renueva por 15 €/mes")
        )) {
            val asked = read(checkout("Comprar", "Total 45 €", other))
            assertEquals(other.kind.toString(), "45 EUR", asked.total.toString())
            assertTrue(asked.yes)
        }
    }

    @Test fun `a renewal alone does not count twice`() {
        val asked = read(checkout("Payer", "TVA 1 €", Row(3, Kind.TEXT, "Renouvellement automatique à 15 €/mois")))
        assertEquals("15 EUR / mois", asked.total.toString())
        assertTrue(asked.yes)
    }

    @Test fun `a localized rate cannot hide a second renewal in another sentence`() {
        val phone = checkout("Payer", "Renouvellement automatique à 45 €/mois", Row(3, Kind.TEXT, "Tax included. Renews at 15 €/month"))
        val asked = read(phone)
        assertNull(asked.total)
        assertTrue(TOTAL in asked.unknown)
        assertFalse(asked.yes)
    }

    @Test fun `accepting a manual French purchase card cannot dispatch the click`() = runBlocking {
        val phone = checkout("Acheter", "Total 45 €", Row(3, Kind.TEXT, "Renouvellement automatique à 15 €/mois"))
        assertNotNull(Gate.riskPrompt(step, phone))
        val brain = object : Brain {
            override val name = "Stub"
            override val room = 9000
            override fun fresh() {}
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit) = step.toString().also(onText)
        }
        val holds = mutableListOf<Event.Hold>()
        val result = withTimeout(4000) {
            Pilot(phone, phone, { brain }, { null }, { holds += it; true }).run("do it")
        }
        assertEquals(Status.FAIL, result.status)
        val hold = holds.single()
        assertFalse(hold.asked!!.yes)
        assertEquals(Action.NONE, hold.action)
        assertTrue(phone.did.isEmpty())
    }
}
