package terp.core

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class N20AsksMaybeTrailingOrderTest {
    @Test fun `trailing orders after a hypothetical question are not read-only`() {
        for (order in listOf(
            "what does pressing buy do can you do it",
            "what does pressing save do save the change",
            "what does pressing ok do send it to mia",
            "what does pressing buy do buy it",
            "what does clicking confirm do delete it",
            "soll ich auf ja klicken kannst du das bestätigen",
            "was passiert wenn ich auf senden drücke schick es mia",
            "muss ich hier zustimmen drück auf ja"
        )) {
            assertFalse(order, Asks.only(order))
        }
    }

    @Test fun `pure hypothetical questions remain read-only`() {
        for (question in listOf(
            "What does pressing Send do?",
            "What does pressing Save changes do?",
            "What does pressing Do Not Disturb do?",
            "What does clicking Accept cost?",
            "What does pressing Send do to my drafts?",
            "What happens if I tap Delete account?",
            "Was passiert, wenn ich auf Senden drücke?",
            "Was passiert wenn du auf Senden drückst",
            "Muss ich hier zustimmen?",
            "Soll ich auf Senden drücken oder abbrechen?"
        )) {
            assertTrue(question, Asks.only(question))
        }
    }
}
