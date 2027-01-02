package terp.core

import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class N38VolumeFieldGateTest {
    private val phoneVolume = Step("do" to "phone", "act" to "volume", "to" to 20)
    private val plainScreen = FakePhone(listOf(Row(1, Kind.TEXT, "Hello")))

    @Test fun putNumberInVolumeFieldNeverTargetsPhoneVolume() {
        for (goal in listOf(
            "put 20 in the volume field",
            "put 20 in the media volume field",
            "put 20 into the phone volume field",
            "put 20 in the sound field"
        )) {
            assertTrue(goal, Gate.needsField(phoneVolume, plainScreen, goal, emptyList(), false))
            assertNotNull(goal, Gate.risk(phoneVolume, plainScreen, spoken = goal))
        }
    }

    @Test fun nonGlobalVolumeAndRegularFieldsStillStripFieldSuffix() {
        val form = FakePhone(listOf(Row(1, Kind.FIELD, "Amount"), Row(2, Kind.FIELD, "Music volume")))
        val setAmount = Step("do" to "set", "id" to 1, "value" to "20")
        assertFalse(Gate.needsField(setAmount, form, "put 20 in the amount field", emptyList(), false))
        assertNull(Gate.risk(setAmount, form, spoken = "put 20 in the amount field"))

        val setMusic = Step("do" to "set", "id" to 2, "value" to "24")
        assertFalse(Gate.needsField(setMusic, form, "put 24 in the Music volume field", emptyList(), false))
        assertNull(Gate.risk(setMusic, form, spoken = "put 24 in the Music volume field"))
    }
}
