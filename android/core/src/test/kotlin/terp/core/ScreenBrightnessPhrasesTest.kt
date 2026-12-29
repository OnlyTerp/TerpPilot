package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class ScreenBrightnessPhrasesTest {
    private fun read(words: String) = Reflexes.read(words, null, emptyList())
    private fun phone(act: String) = Move.Do(listOf(Step("do" to "phone", "act" to act)))

    @Test fun naturalBrightnessPhrasesUseOneLocalStep() {
        for (words in listOf("Dim it a bit.", "darken it a little", "dim it down a notch",
            "bring the brightness down", "a bit dimmer", "a little bit darker", "dim the screen"))
            assertEquals(words, phone("darker"), read(words))
        for (words in listOf("brighten it a bit", "brighten it up", "bring my brightness up",
            "a little brighter", "brighten the display"))
            assertEquals(words, phone("brighter"), read(words))
    }

    @Test fun brightnessIsSeparateFromMediaVolumeAndAutomaticBrightness() {
        assertEquals(phone("quieter"), read("turn down the volume"))
        for (words in listOf("don't dim it", "dim it at sunset", "dim the lights", "dim it by 40 percent",
            "turn on adaptive brightness", "make the music a bit louder", "brighten it and send a message"))
            assertTrue(words, read(words) !in listOf(phone("darker"), phone("brighter")))
    }

    @Test fun noPlannerOrScreenTapIsNeeded() = runBlocking {
        val device = FakePhone().apply { onServe = { "Brightness is 40%." } }
        val result = Pilot(device, device, { error("Unexpected planner") }, { null }, { false }).run("Dim it a bit")
        assertEquals(Status.DONE, result.status)
        assertFalse(result.usedModel)
        assertEquals(listOf(Step("do" to "phone", "act" to "darker")), device.served)
        assertTrue(device.did.isEmpty())
    }
}
