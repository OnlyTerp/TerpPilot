package com.onlyterp.terppilot.voice

import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Reads the source: what a notification says must not have a way to a speech server. */
class PhoneVoiceTest {
    @Test fun `the Android notification voice bypasses remote speech and replay even with a server configured`() {
        val file = File("src/main/kotlin/com/onlyterp/terppilot/voice/PhoneVoice.kt").readText()
        val here = file.substringAfter("override suspend fun speakHere(").substringBefore("override suspend fun ask(")
        assertTrue("local(text, choice, privateAnswer = true)" in here)
        assertTrue("choice.speaks" in here && "Hands.live?.locked == false" in here)
        assertTrue("!it.isNetworkConnectionRequired" in file)
        assertTrue("privateAnswer && (Hands.live?.locked != false || !settings.all.speaks)" in file)
        for (route in listOf("sound(", "read(", "say(", "voiceAddress", "now.value", "last.value")) assertFalse(route, route in here)
    }
}
