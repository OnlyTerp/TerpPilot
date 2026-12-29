package terp.core

import org.junit.Assert.*
import org.junit.Test

class WeatherRoutingTest {
    @Test fun weatherWordsAloneDoNotPermitLeavingTheScreen() {
        for (question in listOf("Does this glass look cloudy?", "Why does it look cloudy?",
            "Is this the Windy logo?", "Is this one misty?", "Is it cloudy on this screen?")) {
            val allowed = checkNotNull(Asks.steps(listOf(question))) { question }
            assertFalse(question, "go" in allowed)
            assertFalse(question, "click" in allowed)
        }
    }
    @Test fun currentConditionsNeedALookupEvenWhenTheCityIsACommonNoun() {
        for (question in listOf("How cold is it in Bath?", "Is it cloudy in Reading?", "Will it hail in Nice?",
            "Is it still windy in Bath?", "Will it be humid in Nice?", "Will it sleet in Reading?")) {
            assertFalse(question, Asks.only(question))
            assertNull(question, Asks.steps(listOf(question)))
        }
        assertTrue(Asks.only("What does it say on the screen?"))
        assertNotNull(ReflexMeasures.read("Convert 20 degrees Celsius to Fahrenheit"))
    }
}
