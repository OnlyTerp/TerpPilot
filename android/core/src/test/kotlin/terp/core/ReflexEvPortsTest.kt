package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ReflexEvPortsTest {
    private fun read(text: String) = Reflexes.read(text, null, emptyList())

    @Test fun `Type 2 fits CCS2 for AC only and not in reverse`() {
        assertEquals(Move.Tell("Yes, a Type 2 plug fits a CCS2 port for AC charging only."),
            read("Does a Type 2 plug fit my CCS2 port?"))
        assertEquals(Move.Tell("No, a CCS2 plug does not fit a Type 2 port without an adapter."),
            read("Can I use a CCS 2 connector in a type2 inlet?"))
    }

    @Test fun `J1772 fits CCS1 for AC only and CCS1 does not fit CCS2`() {
        assertEquals(Move.Tell("Yes, a J1772 plug fits a CCS1 port for AC charging only."),
            read("Will a J 1772 charger work with a CCS 1 car."))
        assertEquals(Move.Tell("No, a CCS1 plug does not fit a CCS2 port without an adapter."),
            read("Can I use CCS1 on my CCS2 port"))
        assertEquals(Move.Tell("No, a CCS1 plug does not fit a J1772 port without an adapter."),
            read("Does CCS1 fit a J1772 inlet?"))
    }

    @Test fun `CHAdeMO fits its own port but not CCS2`() {
        assertEquals(Move.Tell("Yes, a CHAdeMO plug fits a CHAdeMO port."),
            read("Can a chademo plug charge my CHAdeMO car?"))
        assertEquals(Move.Tell("No, a CHAdeMO plug does not fit a CCS2 port without an adapter."),
            read("Can I use a CHAdeMO charger with a CCS2 port?"))
    }

    @Test fun `mixed NACS pairs need the car manual in either direction`() {
        val depends = Move.Tell("That depends on the car and adapter. Check the car's manual.")
        assertEquals(depends, read("Does a NACS plug fit a CCS2 port?"))
        assertEquals(depends, read("Will CCS2 work with a NACS inlet?"))
        assertEquals(depends, read("Does CHAdeMO fit a NACS port?"))
        assertEquals(Move.Tell("Yes, a NACS plug fits a NACS port."), read("Does NACS fit my NACS port?"))
    }

    @Test fun `leave ambiguous names brands and adapters unanswered`() {
        for (question in listOf(
            "Does CCS fit my car", "Does CCS fit a CCS2 port?", "Does Type 1 fit a CCS1 port?",
            "Does a Type 2 charger fit my Tesla CCS2 car",
            "Does a Type 2 plug fit a CCS2 port with an adapter?",
            "Can I use a Type 2 adapter with a CCS2 inlet?"
        )) assertNull(question, read(question))
    }

    @Test fun `a charger destination stays navigation`() {
        val step = Step("do" to "navigate", "to" to "a Type 2 charger", "how" to "drive")
        assertEquals(Move.Do(listOf(step)), read("Navigate to a Type 2 charger"))
    }
}
