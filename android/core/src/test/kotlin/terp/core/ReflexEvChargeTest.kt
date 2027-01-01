package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ReflexEvChargeTest {
    private fun read(words: String) = Reflexes.read(words, null, emptyList())

    @Test fun dcRunsAtFullPowerUpToEightyPercent() {
        assertEquals(Move.Tell("About 18 minutes."),
            read("How long does it take to charge a 60 kWh battery from 20 to 80% at 120 kW?"))
    }

    @Test fun dcSlowsOnlyForThePartAboveEightyPercent() {
        assertEquals(Move.Tell("About 30 minutes. This assumes half speed above 80%. Your car may be slower."),
            read("How long to charge my 60kWh from 20% to 100% at 120kW"))
    }

    @Test fun acKeepsFullPowerToOneHundredPercent() {
        assertEquals(Move.Tell("About 4 hours 48 minutes."),
            read("How long to charge 60 kWh from 20 percent to 100 percent at 10 kW."))
    }

    @Test fun rejectsInvalidRangesAndMissingCapacity() {
        for (words in listOf(
            "How long to charge 60 kWh from 80 to 20% at 120 kW",
            "How long to charge 60 kWh from 20 to 110% at 120 kW",
            "How long to charge 60 kWh from 20 to 80% at 0 kW",
            "How long to charge my battery from 20 to 80% at 120 kW"
        )) assertNull(words, read(words))
    }

    @Test fun explainsHalfSpeedWhenStartingAboveEightyPercent() {
        assertEquals(Move.Tell("About 1 minute. This assumes half speed above 80%. Your car may be slower."),
            read("How long to charge 60.5 kWh from 85.5% to 86.5% at 120.5 kW?"))
    }

    @Test fun ignoresPhoneCharging() {
        assertNull(read("How long to charge my phone"))
    }
}
