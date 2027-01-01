package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

/** A charging or fuelling session can be billed, and ending one can leave a car short. Both ask, and a yes is offered only where it is clear what it is for. */
class ChargingSessionApprovalTest {
    private val click = Step("do" to "click", "id" to 1)
    private val start = Row(1, Kind.BUTTON, "Start charging")
    private val price = Row(2, Kind.TEXT, "Bay 2, CCS2 350 kW, $0.60 per kWh")

    private fun phone(vararg rows: Row) = FakePhone(rows.toList(), "Chargers", "example.chargers")
    private fun page(vararg rows: Row) = phone(*rows).let { Seen.read(it, it.width, it.height) }
    private fun review(screen: Seen, act: String = "click") = Facts.read(Step("do" to act, "id" to 1), screen, screen.row(1))!!
    private fun prompt(vararg rows: Row) = Gate.riskPrompt(click, phone(*rows))

    /** Presses it by name, and returns every question that came. */
    private fun press(phone: FakePhone, yes: Boolean) = runBlocking {
        val holds = mutableListOf<Event.Hold>()
        Pilot(phone, phone, { null }, { null }, { holds += it; yes }, {}).run("press " + phone.rows.first { it.id == 1 }.label)
        holds
    }

    private fun approvable(name: String, screen: Seen) {
        val asked = review(screen)
        assertTrue(name, asked.chargingSession && asked.yes && Gate.knownPress(asked))
        assertEquals(name, Asked.Deed.PRESS, asked.deed)
    }
    private fun byHand(name: String, screen: Seen, act: String = "click") {
        val asked = review(screen, act)
        assertFalse(name, asked.chargingSession)
        assertFalse(name, asked.yes)
    }

    @Test fun startingAsksWithThePriceAndANoLeavesThePhoneAlone() {
        val phone = phone(price, start)
        assertNotNull(Gate.riskPrompt(click, phone))
        val hold = press(phone, yes = false).single()
        assertTrue(hold.question, "Start charging" in hold.question && "$0.60 per kWh" in hold.question)
        assertTrue(hold.asked!!.yes)
        assertEquals(Event.Hold.Action.PRESS, hold.action)
        assertTrue(phone.did.toString(), phone.did.isEmpty())
    }

    @Test fun aYesPressesItExactlyOnce() {
        for (name in listOf("Start charging", "Stop charging")) {
            val phone = phone(price, start.copy(label = name))
            assertEquals(name, 1, press(phone, yes = true).size)
            assertEquals(listOf("press $name"), phone.did)
        }
    }

    @Test fun everyWordingAsksOnAnyPage() {
        for (name in listOf("Start charging", "STOP CHARGING", "Begin charging", "End charging", "Resume charging", "Start charge", "Start my charging session",
            "Stop the charging session", "Start charging now", "Start fuelling", "Stop fueling", "Begin refuelling", "End refueling", "End fuelling session",
            "⚡ Start charging", "Stop charging…", "Plug and Charge", "Plug & Charge")) {
            assertTrue(name, Gate.label(name))
            assertNotNull(name, prompt(start.copy(label = name)))
            approvable(name, page(start.copy(label = name)))
        }
    }

    @Test fun aBareSessionCountsOnlyBesideACharger() {
        for (name in listOf("Start session", "End session", "Stop my session")) {
            val button = start.copy(label = name)
            for (cue in listOf("CCS2 150 kW", "350kW", "12.4 kWh", "CHAdeMO", "Type 2", "Connector 4")) {
                assertNotNull("$name, $cue", prompt(Row(2, Kind.TEXT, cue), button))
                approvable("$name, $cue", page(Row(2, Kind.TEXT, cue), button))
            }
            for (other in listOf("Heart rate 120", "240 kcal", "Type 20 workout")) {
                assertNull("$name, $other", prompt(Row(2, Kind.TEXT, other), button))
                byHand("$name, $other", page(Row(2, Kind.TEXT, other), button))
            }
            assertFalse(name, Gate.label(name))
        }
    }

    @Test fun pagesAboutChargingAndOtherStartsStayFree() {
        for (name in listOf("Charging history", "Charging stations", "Charging", "Start charging guide", "How to start charging", "Fuelling tips")) {
            assertFalse(name, Gate.label(name))
            assertNull(name, prompt(Row(2, Kind.TEXT, "CCS2 150 kW"), start.copy(label = name)))
        }
        assertNull(prompt(Row(2, Kind.TEXT, "25 min, 18 km"), start.copy(label = "Start")))
    }

    @Test fun aQuestionOfTheAppAndAChosenConnectorCanBeApproved() {
        val stop = page(start.copy(label = "Stop charging"), Row(2, Kind.BUTTON, "Keep charging"))
            .copy(dialog = listOf("Stop charging?", "Your car is at 62 %.", "Stop charging", "Keep charging"))
        approvable("dialog", stop)
        assertTrue("Stop charging?" in review(stop).says)
        val chosen = page(Row(2, Kind.RADIO, "CCS2", selected = true), start)
        approvable("connector", chosen)
        assertEquals(listOf("CCS2"), review(chosen).things)
        approvable("the other one is off", page(price, start, Row(3, Kind.BUTTON, "Stop charging", enabled = false)))
    }

    @Test fun noYesWhereItIsUnclearWhichSession() {
        val two = arrayOf(price, start, start.copy(id = 3))
        assertNotNull(prompt(*two))
        byHand("two alike", page(*two))
        byHand("start and stop", page(price, start, Row(3, Kind.BUTTON, "Stop charging")))
        val clear = page(price, start)
        approvable("clear", clear)
        byHand("partial", clear.copy(partial = true))
        byHand("hidden", clear.copy(hidden = 1))
        byHand("web page", clear.copy(url = "https://example.org"))
        byHand("web row", page(price, start, Row(3, Kind.LINK, "Offer", web = true)))
        byHand("password", page(price, start, Row(3, Kind.FIELD, "Password", secret = true)))
        byHand("written text", page(price, start, Row(3, Kind.FIELD, "Vehicle", "Van")))
        val half = phone(price, start)
        half.partial = true
        assertNotNull(Gate.riskPrompt(click, half))
        press(half, yes = true)
        assertTrue(half.did.isEmpty())
    }

    @Test fun onlyAPlainTapOnAnEnabledNativeButton() {
        for (other in listOf(start.copy(kind = Kind.ROW), start.copy(enabled = false), start.copy(selected = true), start.copy(holds = true), start.copy(web = true),
            start.copy(url = "https://example.org"), start.copy(value = "Bay 1"), start.copy(hint = "Opens bay 1"), start.copy(code = "confirm_button")))
            byHand(other.toString(), page(price, other))
        for (act in listOf("hold", "point", "swipe")) byHand(act, page(price, start), act)
    }

    @Test fun aPageThatTakesAPaymentStaysByHand() {
        for (rows in listOf(listOf(Row(3, Kind.FIELD, "Card number")), listOf(Row(3, Kind.TEXT, "Payment method")),
            listOf(Row(3, Kind.TEXT, "Visa"), Row(4, Kind.TEXT, "•••• 4242")), listOf(Row(3, Kind.TEXT, "Member price, $9.99/month")))) {
            val phone = phone(price, start, *rows.toTypedArray())
            assertNotNull(rows.toString(), Gate.riskPrompt(click, phone))
            byHand(rows.toString(), Seen.read(phone, phone.width, phone.height))
            press(phone, yes = true)
            assertTrue(rows.toString(), phone.did.isEmpty())
        }
        byHand("dialog", page(price, start).copy(dialog = listOf("You agree to pay a deposit.")))
    }
}
