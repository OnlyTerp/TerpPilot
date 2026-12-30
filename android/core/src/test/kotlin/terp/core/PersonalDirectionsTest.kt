package terp.core

import org.junit.Assert.*
import org.junit.Test

class PersonalDirectionsTest {
    private fun read(phrase: String) = (Reflexes.read(phrase, null, emptyList()) as? Move.Do)?.steps?.single()

    @Test fun getMeKeepsTheTravelModeAndDestination() {
        for ((mode, how) in listOf("walking" to "walk", "cycling" to "bike", "transit" to "transit", "driving" to "drive")) {
            val phrase = "Get me $mode directions to \"North  Station\" in Google Maps"
            assertEquals(phrase, Step("do" to "navigate", "to" to "North  Station", "how" to how), read(phrase))
        }
    }

    @Test fun defaultDirectionsUseTheExistingRouteStep() {
        for (phrase in listOf("navigate me to North Station", "get me directions to North Station")) {
            assertEquals(phrase, Step("do" to "navigate", "to" to "North Station", "how" to "drive"), read(phrase))
        }
    }

    @Test fun leaveUnresolvedOrQualifiedRequestsForThePlanner() {
        for (phrase in listOf("navigate me to it", "navigate me to the previous tab", "navigate me to North Station?",
            "get me walking directions to North Station via West Park", "navigate me to North Station then call Mia",
            "get me directions to North Station by bus")) {
            assertNull(phrase, read(phrase))
        }
    }
}
