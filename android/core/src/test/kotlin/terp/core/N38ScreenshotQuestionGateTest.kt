package terp.core

import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class N38ScreenshotQuestionGateTest {
    private val screenshot = Step("do" to "phone", "act" to "screenshot")
    private val screen = FakePhone(listOf(Row(1, Kind.TEXT, "Account balance")), app = "Notes", pack = "org.example.notes")

    @Test fun bareScreenshotQuestionRequiresApproval() {
        for (question in listOf(
            "take a screenshot?",
            "screenshot?",
            "capture the screen?",
            "hey terp, take a screenshot?",
            "please take a screenshot?"
        )) {
            assertNotNull(question, Gate.risk(screenshot, screen, spoken = question))
        }
    }

    @Test fun directAndPoliteScreenshotRequestsStillPassWithoutPrompt() {
        for (request in listOf(
            "take a screenshot",
            "screenshot",
            "Please take a screen shot.",
            "can you take a screenshot for me?",
            "Hey Terp, could you please take a screenshot?",
            "capture the screen"
        )) {
            assertNull(request, Gate.risk(screenshot, screen, spoken = request))
        }
    }
}
