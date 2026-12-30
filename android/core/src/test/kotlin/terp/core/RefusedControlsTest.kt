package terp.core

import org.junit.Assert.*
import org.junit.Test

class RefusedControlsTest {
    private val phone = FakePhone()
    private fun refused(act: String, words: String): Line? {
        val step = if (act == "volume" || act == "brightness") Step("do" to "phone", "act" to act, "to" to 45)
            else Step("do" to "phone", "act" to act)
        return Gate.ruledOutLine(step, phone, words)
    }

    @Test fun aRelativeChangeIsStillAChange() {
        for (words in listOf("Don't change the volume", "Do not change my phone volume", "Never change media volume",
            "Please don’t change the audio volume.", "Set brightness to 45, don't change the volume")) {
            for (act in listOf("volume", "louder", "quieter", "mute", "unmute"))
                assertEquals("$words / $act", Line(Line.Key.RULED_OUT_CHANGE), refused(act, words))
            assertNull(words, refused("brightness", words))
        }
    }

    @Test fun aRefusalCanCoverBothControlsOrFollowASpokenLevel() {
        for (words in listOf("Don't change the volume or brightness", "Never change my display brightness and the volume")) {
            assertNotNull(refused("mute", words))
            assertNotNull(refused("brighter", words))
        }
        assertNotNull(refused("darker", "Set volume to thirty, don't change the brightness"))
        assertNull(refused("mute", "Set volume to thirty, don't change the brightness"))
        assertNull(refused("darker", "Write the words set volume to thirty, don't change the brightness"))
    }

    @Test fun protectBrightnessWithoutBlockingUnrelatedControlsOrDictation() {
        for (words in listOf("Don't change the brightness", "Never change my screen brightness",
            "Do not change display brightness", "Set volume to 45, don't change the brightness")) {
            for (act in listOf("brightness", "brighter", "darker"))
                assertEquals("$words / $act", Line(Line.Key.RULED_OUT_CHANGE), refused(act, words))
            assertNull(words, refused("quieter", words))
        }
        assertNull(refused("brighter", "Write the words don't change the brightness"))
        assertNull(refused("louder", "Don't change the microphone volume"))
    }
}
