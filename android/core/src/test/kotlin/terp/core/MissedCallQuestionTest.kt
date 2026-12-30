package terp.core

import org.junit.Assert.*
import org.junit.Test

class MissedCallQuestionTest {
    @Test fun sayingNotToCallBackKeepsTheQuestionReadOnly() {
        for (words in listOf(
            "Read out this missed call, don't call back",
            "Who is this missed call from? Don't call her back.",
            "Read this incoming call, do not answer",
            "Read this missed call without calling them back",
            "Read this missed call, without calling them back"
        )) {
            val steps = Asks.steps(listOf(words))
            assertNotNull(words, steps)
            assertFalse(words, "click" in steps!!)
        }
    }

    @Test fun anActualOrderIsStillAnOrder() {
        for (words in listOf("Call back", "Read this missed call and call back",
            "Read this missed call, don't call back, then open Clock", "Don't call back"))
            assertFalse(words, Asks.only(words))
    }
}
