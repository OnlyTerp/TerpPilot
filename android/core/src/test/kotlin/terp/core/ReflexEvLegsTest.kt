package terp.core

import java.math.BigDecimal
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ReflexEvLegsTest {
    private val request = "Plan charging for 600 km with 400 km range, at 80 percent, keep 20 percent"

    private fun reply(text: String): String {
        assertEquals(listOf(text), Reflexes.split(text))
        val answer = Reflexes.read(text, null, emptyList()) as Move.Tell
        assertTrue(answer.words.endsWith("Check that there are chargers near those points."))
        return answer.words
    }

    private fun List<BigDecimal>.values() = map { it.stripTrailingZeros().toPlainString() }

    private fun trip(distance: Int = 600, now: Int = 80, target: Int = 80) = EvLegs.plan(
        distance.toBigDecimal(), 400.toBigDecimal(), now.toBigDecimal(), 20.toBigDecimal(), target.toBigDecimal()
    )

    @Test fun `last stop buys only enough to reach the reserve`() {
        val plan = requireNotNull(trip())
        assertEquals(listOf("240", "240", "120"), plan.legsKm.values())
        assertEquals(listOf("60", "30"), plan.addedPercent.values())
        assertNull(plan.chargingMinutes)
        assertNull(plan.drivingMinutes)
        assertNull(plan.totalMinutes)
        assertTrue(reply(request).contains("default charge target of 80%"))
    }

    @Test fun `charging and driving times use only the supplied inputs`() {
        val plan = requireNotNull(EvLegs.plan(
            600.toBigDecimal(), 400.toBigDecimal(), 80.toBigDecimal(), 20.toBigDecimal(), 80.toBigDecimal(),
            60.toBigDecimal(), 120.toBigDecimal(), 100.toBigDecimal()
        ))
        assertEquals(27, plan.chargingMinutes)
        assertEquals(360, plan.drivingMinutes)
        assertEquals(387, plan.totalMinutes)
        val timed = reply("$request, charge to 80%, 60 kWh, 120 kW, 100 km/h")
        assertTrue("default" !in timed)
        assertTrue("Charging time is 27 minutes." in timed)
        assertTrue("Total time is 6 hours 27 minutes." in timed)
        val driving = reply("$request, 60 kWh, 100 km/h")
        assertTrue("Driving time is 6 hours." in driving)
        assertTrue("Charging time" !in driving && "Total time" !in driving)
        val charging = reply("$request, 60 kWh, 119 kW")
        assertTrue("Charging time is 28 minutes." in charging)
        assertTrue("Driving time" !in charging && "Total time" !in charging)
    }

    @Test fun `a short trip needs no charging stop`() {
        val plan = requireNotNull(trip(distance = 200))
        assertEquals(listOf("200"), plan.legsKm.values())
        assertTrue(plan.addedPercent.isEmpty())
        assertTrue("No charging stop needed" in reply(request.replace("600", "200")))
    }

    @Test fun `reject unusable charge levels and excessive stops`() {
        assertNull(trip(now = 15))
        assertNull(trip(now = 20))
        assertNull(trip(target = 20))
        assertNull(trip(target = 81))
        assertNull(trip(target = 27))
        assertEquals(12, trip(target = 28)?.addedPercent?.size)
        assertNull(ReflexEvLegs.read("$request, charge to 90%"))
    }

    @Test fun `never guess the range current charge or reserve`() {
        assertNull(ReflexEvLegs.read("Plan charging for 600 km, at 80 percent, keep 20 percent"))
        assertNull(ReflexEvLegs.read("Plan charging for 600 km with 400 km range, keep 20%, charge to 80%"))
        assertNull(ReflexEvLegs.read("Plan charging for 600 km with 400 km range, at 80%"))
    }

    @Test fun `equivalent miles and kilometres give the same stops and charges`() {
        val miles = reply("Plan charging for 300 miles with 200 mi range, at 80%, keep 20%, 60 mph")
        val km = reply("Plan charging for 482.8032 km with 321.8688 km range, at 80%, keep 20%, 96.56064 km/h")
        assertTrue("Drive 120 miles, then add 60%" in miles)
        assertTrue("Drive 120 miles, then add 30%" in miles)
        assertTrue("Drive 60 miles." in miles)
        assertTrue("Driving time is 5 hours." in miles)
        assertEquals(km, miles.replace("120 miles", "193.12 km").replace("60 miles", "96.56 km"))
    }
}
