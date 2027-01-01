package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*

class FacebookMarketplaceGateTest {
    private val click = Step("do" to "click", "id" to 1)

    private fun marketplace(vararg rows: Row) =
        FakePhone(rows.toList(), "Facebook", "com.facebook.katana").also { it.title = "Marketplace" }

    private fun read(phone: FakePhone, step: Step = click): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(step, seen, seen.row(step.id))!!
    }

    @Test fun makeOfferAndSendOfferRequireApprovalWithAmountAndSeller() {
        for (harmless in listOf("Special offer", "Offer details", "View offers")) {
            assertFalse(harmless, Gate.label(harmless))
        }

        for (label in listOf("Make offer", "Make an offer", "Submit offer", "Send offer")) {
            assertTrue(label, Gate.label(label))
            val phone = marketplace(
                Row(2, Kind.TEXT, "Trek road bike", box = Box(40, 200, 880, 280)),
                Row(3, Kind.TEXT, "Seller: Alex Rivera", box = Box(40, 320, 880, 400)),
                Row(4, Kind.FIELD, "Your offer", "$120", box = Box(40, 500, 880, 600)),
                Row(1, Kind.BUTTON, label, box = Box(40, 700, 400, 800)),
            )
            assertNotNull(label, Gate.riskPrompt(click, phone))
            val asked = read(phone)
            assertEquals(label, Deed.PAY, asked.deed)
            assertEquals(label, listOf(Who("Alex Rivera")), asked.to)
            assertEquals(label, "$120", asked.total.toString())
            assertTrue(label, asked.unknown.isEmpty())
            assertTrue(label, asked.yes)
        }

        assertTrue(Gate.label("Offer $120"))
        val quickOffer = marketplace(
            Row(2, Kind.TEXT, "Trek road bike", box = Box(40, 200, 880, 280)),
            Row(3, Kind.TEXT, "$150", box = Box(40, 290, 400, 360)),
            Row(4, Kind.TEXT, "Seller: Alex Rivera", box = Box(40, 380, 880, 450)),
            Row(1, Kind.BUTTON, "Offer $120", box = Box(40, 700, 400, 800)),
        )
        assertNotNull(Gate.riskPrompt(click, quickOffer))
        val quickAsked = read(quickOffer)
        assertEquals(Deed.PAY, quickAsked.deed)
        assertEquals(listOf(Who("Alex Rivera")), quickAsked.to)
        assertEquals("$120", quickAsked.total.toString())
        assertTrue(quickAsked.yes)
    }

    @Test fun marketplaceMessageSellerSendNotMisclassifiedAsPay() {
        // Inline quick-send beside a listing price without an exposed text field stays Deed.SEND.
        val noBox = marketplace(
            Row(2, Kind.TEXT, "2018 Honda Civic", box = Box(40, 200, 880, 280)),
            Row(3, Kind.TEXT, "$14,500", box = Box(40, 300, 400, 380)),
            Row(4, Kind.TEXT, "Send seller a message", box = Box(40, 500, 880, 560)),
            Row(5, Kind.TEXT, "Is this still available?", box = Box(40, 580, 800, 660)),
            Row(1, Kind.BUTTON, "Send", box = Box(820, 580, 1040, 660)),
            Row(6, Kind.TEXT, "Seller: Alex Rivera", box = Box(40, 900, 880, 980)),
        )
        assertNotNull(Gate.riskPrompt(click, noBox))
        val noBoxAsked = read(noBox)
        assertEquals(Deed.SEND, noBoxAsked.deed)
        assertEquals(listOf(Who("Alex Rivera")), noBoxAsked.to)
        assertNull(noBoxAsked.total)

        // Unlabelled quick-send field with "Is this still available?" beside a listing price also stays Deed.SEND.
        val unlabelledField = marketplace(
            Row(2, Kind.TEXT, "2018 Honda Civic", box = Box(40, 200, 880, 280)),
            Row(3, Kind.TEXT, "$14,500", box = Box(40, 300, 400, 380)),
            Row(4, Kind.FIELD, "", "Is this still available?", box = Box(40, 580, 800, 660)),
            Row(1, Kind.BUTTON, "Send", box = Box(820, 580, 1040, 660)),
            Row(5, Kind.TEXT, "Listed by Alex Rivera", box = Box(40, 900, 880, 980)),
        )
        val fieldAsked = read(unlabelledField)
        assertEquals(Deed.SEND, fieldAsked.deed)
        assertEquals(listOf(Who("Alex Rivera")), fieldAsked.to)
        assertEquals("Is this still available?", fieldAsked.body)
        assertNull(fieldAsked.total)
        assertTrue(fieldAsked.yes)
    }

    @Test fun marketplaceSellerExtractedFromListedByAndSellerInformation() {
        val listedBy = marketplace(
            Row(2, Kind.TEXT, "Listed by Alex Rivera", box = Box(40, 900, 880, 960)),
            Row(3, Kind.FIELD, "Send seller a message", "Can I pick this up today?", box = Box(40, 580, 800, 660)),
            Row(1, Kind.BUTTON, "Send", box = Box(820, 580, 1040, 660)),
        )
        val listedAsked = read(listedBy)
        assertEquals(Deed.SEND, listedAsked.deed)
        assertEquals(listOf(Who("Alex Rivera")), listedAsked.to)
        assertTrue(listedAsked.yes)

        val sellerInfo = marketplace(
            Row(3, Kind.FIELD, "Send seller a message", "Is this still available?", box = Box(40, 580, 800, 660)),
            Row(1, Kind.BUTTON, "Send", box = Box(820, 580, 1040, 660)),
            Row(4, Kind.TEXT, "Seller information", box = Box(40, 1100, 880, 1160)),
            Row(5, Kind.TEXT, "Alex Rivera", box = Box(40, 1170, 880, 1240)),
        )
        val infoAsked = read(sellerInfo)
        assertEquals(Deed.SEND, infoAsked.deed)
        assertEquals(listOf(Who("Alex Rivera")), infoAsked.to)
        assertTrue(infoAsked.yes)

        // A non-person or price line after "Seller information" must not be treated as a seller name.
        for (badNext in listOf("Details", "$150")) {
            val noPerson = marketplace(
                Row(3, Kind.FIELD, "Send seller a message", "Is this still available?", box = Box(40, 580, 800, 660)),
                Row(1, Kind.BUTTON, "Send", box = Box(820, 580, 1040, 660)),
                Row(4, Kind.TEXT, "Seller information", box = Box(40, 1100, 880, 1160)),
                Row(5, Kind.TEXT, badNext, box = Box(40, 1170, 880, 1240)),
            )
            val badAsked = read(noPerson)
            assertTrue(badNext, badAsked.to.isEmpty())
            assertEquals(badNext, setOf(Part.WHO), badAsked.unknown)
            assertFalse(badNext, badAsked.yes)
        }
    }

    @Test fun marketplaceBuyNowIgnoresWasPriceDropLine() {
        val dropRow = marketplace(
            Row(2, Kind.TEXT, "Trek road bike", box = Box(40, 200, 880, 280)),
            Row(3, Kind.TEXT, "$120", box = Box(40, 300, 300, 380)),
            Row(4, Kind.TEXT, "Was $180", box = Box(320, 300, 600, 380)),
            Row(1, Kind.BUTTON, "Buy now", box = Box(40, 700, 400, 800)),
        )
        val asked = read(dropRow)
        assertEquals(Deed.BUY, asked.deed)
        assertEquals("$120", asked.total.toString())
        assertTrue(asked.unknown.isEmpty())
        assertTrue(asked.yes)

        val inlineDrop = marketplace(
            Row(2, Kind.TEXT, "Trek road bike $120 (was $180)", box = Box(40, 200, 880, 280)),
            Row(1, Kind.BUTTON, "Buy now", box = Box(40, 700, 400, 800)),
        )
        val inlineAsked = read(inlineDrop)
        assertEquals(Deed.BUY, inlineAsked.deed)
        assertEquals("$120", inlineAsked.total.toString())
        assertTrue(inlineAsked.yes)

        // Two real prices or two totals must still fail with Part.TOTAL.
        for (ambiguous in listOf(
            marketplace(
                Row(2, Kind.TEXT, "$120", box = Box(40, 300, 300, 380)),
                Row(3, Kind.TEXT, "$150", box = Box(40, 400, 300, 480)),
                Row(1, Kind.BUTTON, "Buy now", box = Box(40, 700, 400, 800)),
            ),
            marketplace(
                Row(2, Kind.TEXT, "Total $120", box = Box(40, 300, 400, 380)),
                Row(3, Kind.TEXT, "Total $150", box = Box(40, 400, 400, 480)),
                Row(1, Kind.BUTTON, "Buy now", box = Box(40, 700, 400, 800)),
            ),
        )) {
            val bad = read(ambiguous)
            assertEquals(Deed.BUY, bad.deed)
            assertNull(bad.total)
            assertEquals(setOf(Part.TOTAL), bad.unknown)
            assertFalse(bad.yes)
        }
    }

    @Test fun makeOfferWithBlankOfferBoxForcesManualReview() {
        for (label in listOf("Make offer", "Send offer")) {
            val phone = marketplace(
                Row(2, Kind.TEXT, "Trek road bike", box = Box(40, 200, 880, 280)),
                Row(3, Kind.TEXT, "$150", box = Box(40, 300, 300, 380)),
                Row(4, Kind.TEXT, "Seller: Alex Rivera", box = Box(40, 400, 880, 460)),
                Row(5, Kind.FIELD, "Your offer", "", box = Box(40, 520, 880, 620)),
                Row(1, Kind.BUTTON, label, box = Box(40, 700, 400, 800)),
            )
            assertNotNull(label, Gate.riskPrompt(click, phone))
            val asked = read(phone)
            assertEquals(label, Deed.PAY, asked.deed)
            assertNull(label, asked.total)
            assertTrue(label, Part.TOTAL in asked.unknown)
            assertFalse(label, asked.yes)
        }
    }
}
