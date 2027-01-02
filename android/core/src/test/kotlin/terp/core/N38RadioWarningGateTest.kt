package terp.core

import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class N38RadioWarningGateTest {
    private val pressContinue = Step("do" to "click", "id" to 3)

    @Test fun selectedDestructiveRadioOptionRequiresApprovalOnContinue() {
        val destructive = "Permanently delete my account and erase all saved data"
        val chosen = FakePhone(
            listOf(
                Row(1, Kind.RADIO, destructive, selected = true),
                Row(2, Kind.RADIO, "Keep my account active", selected = false),
                Row(3, Kind.BUTTON, "Continue")
            ),
            app = "Account",
            pack = "org.example.account"
        )
        val prompt = Gate.risk(pressContinue, chosen)
        assertNotNull("selected destructive radio option must prompt before Continue", prompt)
        assertTrue(prompt!!, destructive in prompt)

        val cannotUndo = "Cancel my subscription immediately. This cannot be undone."
        val cancelChosen = FakePhone(
            listOf(
                Row(1, Kind.RADIO, cannotUndo, selected = true),
                Row(2, Kind.RADIO, "Keep my plan as it is", selected = false),
                Row(3, Kind.BUTTON, "Continue")
            ),
            app = "Account",
            pack = "org.example.account"
        )
        assertNotNull("selected irreversible radio option must prompt before Continue", Gate.risk(pressContinue, cancelChosen))

        val unselected = FakePhone(
            listOf(
                Row(1, Kind.RADIO, destructive, selected = false),
                Row(2, Kind.RADIO, "Keep my account active", selected = true),
                Row(3, Kind.BUTTON, "Continue")
            ),
            app = "Account",
            pack = "org.example.account"
        )
        assertNull("unselected destructive radio option must not trigger a false positive", Gate.risk(pressContinue, unselected))
    }
}
