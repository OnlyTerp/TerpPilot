package terp.core

import org.junit.Assert.*
import org.junit.Test

class WeatherRoutingTest {
    @Test fun currentConditionsNeedALookupEvenWhenTheCityIsACommonNoun() {
        for (question in listOf("How cold is it in Bath?", "Is it cloudy in Reading?", "Will it hail in Nice?")) {
            assertFalse(question, Asks.only(question))
            assertNull(question, Asks.steps(listOf(question)))
        }
        assertTrue(Asks.only("What does it say on the screen?"))
        assertNotNull(ReflexMeasures.read("Convert 20 degrees Celsius to Fahrenheit"))
    }
}
