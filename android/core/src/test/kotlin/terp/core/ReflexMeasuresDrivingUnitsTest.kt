package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ReflexMeasuresDrivingUnitsTest {
    @Test fun kilometresPerHourToMilesPerHour() {
        assertEquals(Line(Line.Key.ABOUT_NUMBER, "62.14 mph"), ReflexMeasures.read("100 km/hr to mph")?.line)
    }

    @Test fun dottedMilesPerHour() {
        assertEquals(Line(Line.Key.ABOUT_NUMBER, "96.56 km/h"), ReflexMeasures.read("60 m.p.h. to km/h")?.line)
    }

    @Test fun milesPerHourToDottedKilometresPerHour() {
        assertEquals(Line(Line.Key.ABOUT_NUMBER, "80.47 km/h"), ReflexMeasures.read("50 mi/hr in k.p.h.")?.line)
    }

    @Test fun centigradeToFahrenheit() {
        assertEquals(Move.Tell("68 °F"), ReflexMeasures.read("20 centigrade to fahrenheit"))
    }

    @Test fun metresPerSecondRequiresLowercase() {
        assertNull(ReflexMeasures.read("100 M/s to mph"))
    }

    @Test fun speedCannotConvertToMass() {
        assertNull(ReflexMeasures.read("100 km/hr to kg"))
    }
}
