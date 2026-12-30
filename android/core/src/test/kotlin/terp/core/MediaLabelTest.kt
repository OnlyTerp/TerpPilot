package terp.core

import org.junit.Assert.*
import org.junit.Test

class MediaLabelTest {
    @Test fun aLabelIsNotPermissionToChangeThePhoneVolume() {
        val screen = FakePhone(listOf(Row(1, Kind.ROW, "Audio 2"), Row(2, Kind.ROW, "Music 40")))
        for (words in listOf("Audio 2", "Music 40", "Sound two", "Media full", "My audio 1")) {
            assertNull(words, Reflexes.read(words, null, emptyList()))
            assertNull(words, Reflexes.read(words, screen, emptyList()))
            val request = "Open Files and $words"
            assertEquals(request, listOf(request), Reflexes.split(request))
        }
    }

    @Test fun keepLevelRequestsAndRelativeCommands() {
        val volume = Move.Do(listOf(Step("do" to "phone", "act" to "volume", "to" to 40)))
        for (words in listOf("volume 40", "media volume 40", "sound 40%", "music to 40", "set audio to 40",
            "turn the sound down to 40", "media forty percent"))
            assertEquals(words, volume, Reflexes.read(words, null, emptyList()))
        assertEquals(Move.Do(listOf(Step("do" to "phone", "act" to "louder"))),
            Reflexes.read("turn up my music", null, emptyList()))
        assertEquals(listOf("go home", "set the sound to 40"), Reflexes.split("go home and set the sound to 40"))
    }
}
