package terp.core

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class N38ClarifyAppendTest {
    private val history = listOf("user: Set volume to 40", "terp: " + Line.Key.CLARIFY_VOLUME.english)

    @Test fun clarifiedFieldEditMustNotAppendToExistingValue() {
        val filled = FakePhone(listOf(Row(1, Kind.FIELD, "Music volume", "7"), Row(2, Kind.FIELD, "Voice volume", "8"))).apply {
            focus = 2
        }
        val typeStep = Step("do" to "type", "text" to "40")
        val addStep = Step("do" to "set", "id" to 2, "value" to "40", "add" to true)
        val replaceStep = Step("do" to "set", "id" to 2, "value" to "40")

        assertTrue("type into non-empty clarified field", Gate.needsField(typeStep, filled, "Voice volume", history, false))
        assertTrue("set with add=true on non-empty clarified field", Gate.needsField(addStep, filled, "Voice volume", history, false))
        assertFalse("plain replacement on clarified field", Gate.needsField(replaceStep, filled, "Voice volume", history, false))

        val empty = FakePhone(listOf(Row(1, Kind.FIELD, "Music volume", "7"), Row(2, Kind.FIELD, "Voice volume", ""))).apply {
            focus = 2
        }
        assertFalse("type into empty clarified field", Gate.needsField(typeStep, empty, "Voice volume", history, false))
    }
}
