package com.onlyterp.terppilot.ui

import org.junit.Assert.*
import org.junit.Test
import com.onlyterp.terppilot.voice.speechPacks

class SetupPageTest {
    @Test fun arrowOnlyFitsBetweenTheTextAndTheFooter() {
        for (size in terp.core.Look.Size.entries) {
            assertNull(landingOffset(800f, size.dp, 0f, 300f))
            assertNull(landingOffset(800f, size.dp, .5f, 353f))
            assertEquals(100f, landingOffset(800f, size.dp, .5f, 300f)!!, .01f)
            assertNull(landingOffset(800f, size.dp, 1f, 300f))
        }
    }

    @Test fun lowBubbleDoesNotGetAnArrowOverTheFooter() {
        for (size in terp.core.Look.Size.entries) for (height in listOf(552f, 867f, 912f)) {
            assertTrue(nearButtons(height, size.dp, 1f))
            assertTrue(nearButtons(height, size.dp, .9f))
            assertFalse(nearButtons(height, size.dp, .65f))
        }
    }

    @Test fun `every place survives being saved`() {
        for (step in 0..READY) for (help in if (step == CONNECT) Help.entries else listOf(Help.NONE)) for (away in listOf(false, true)) for (again in listOf(false, step == CONNECT)) At(step, help, away, again).let { assertEquals(it, At.of(it.code)) }
    }

    @Test fun `a number from somewhere else is still a step`() {
        assertEquals(At(READY), At.of(9))
        assertEquals(At(CONNECT), At.of(91))
        assertEquals("only step 2 has help", At(3), At.of(223))
    }

    @Test fun `nothing left to do is 0, and every other place is not`() {
        assertEquals(0, At().code)
        for (step in 1..READY) for (help in Help.entries) assertTrue(At(step, help).code > 0)
    }

    @Test fun `back from Android and connected`() {
        for (help in Help.entries) assertEquals(At(CONNECT), At(CONNECT, help, away = true).returned(on = true))
    }

    @Test fun `back and still off asks what was seen, and never says that it was blocked`() {
        assertEquals(At(CONNECT, Help.OFF), At(CONNECT, Help.NONE, true).returned(false))
        assertEquals(At(CONNECT, Help.OFF), At(CONNECT, Help.OFF, true).returned(false))
    }

    @Test fun `past the block only the person leads on, a trip alone does not`() {
        for (help in listOf(Help.TRY, Help.INFO)) assertEquals(At(CONNECT, help), At(CONNECT, help, true).returned(false))
        assertEquals(At(CONNECT, Help.INFO), At(CONNECT, Help.TRY).seen())
        assertEquals(At(CONNECT, Help.AGAIN), At(CONNECT, Help.INFO).seen())
        assertEquals(At(CONNECT, Help.OFF, again = true), At(CONNECT, Help.AGAIN, true).returned(false))
    }

    @Test fun `still grey after all three starts over and says why`() {
        assertEquals("nothing was tried yet", At(CONNECT, Help.TRY), At(CONNECT).grey())
        assertEquals("the message was seen just now", At(CONNECT, Help.INFO), At(CONNECT, Help.OFF).grey())
        assertEquals(At(CONNECT, Help.TRY, again = true), At(CONNECT, Help.AGAIN).grey())
        assertEquals(At(CONNECT, Help.TRY, again = true), At(CONNECT, Help.AGAIN, true).returned(false).grey())
        assertTrue("it stays known on the way", At(CONNECT, Help.TRY, true, again = true).returned(false).seen().seen().again)
    }

    @Test fun missingMenuReturnsToTheGreyRowEvenAfterRestart() {
        val again = At(CONNECT, Help.INFO).missingMenu()
        assertEquals(At(CONNECT, Help.TRY, again = true), At.of(again.code))
        assertEquals(Help.INFO, again.seen().help)
    }

    @Test fun onlyTheLauncherOrTileServiceConfirmsAnAddition() {
        assertEquals(Extra.ASK, offer(false, true))
        assertEquals(Extra.CONFIRM, offer(false, true, asked = true))
        assertEquals(Extra.BY_HAND, offer(false, false))
        assertEquals(Extra.MANUAL, offer(false, true, failed = true))
        assertEquals(Extra.THERE, offer(true, false, asked = true, failed = true))
    }

    @Test fun `a trip from another step changes nothing there`() = assertEquals(At(READY), At(READY, away = true).returned(false))

    @Test fun `back goes one page back`() {
        assertNull(At().before())
        assertEquals(At(), At(CONNECT).before())
        assertEquals(At(CONNECT), At(CONNECT, Help.AGAIN).before())
        assertEquals(At(CONNECT), At(2).before())
    }

    @Test fun `Android's question about the microphone`() {
        assertEquals(Answer.YES, answered(true, before = false, again = false))
        assertEquals("refused once, it can be asked again", Answer.NO, answered(false, before = false, again = true))
        assertEquals("a tap beside the question says nothing yet", Answer.NO, answered(false, before = false, again = false))
        assertEquals("refused twice", Answer.BLOCKED, answered(false, before = true, again = false))
        assertEquals(Answer.YES, answered(true, before = true, again = false))
    }

    @Test fun `a grant in Settings replaces either refusal but not a choice to type`() {
        for (before in listOf(false, true)) {
            val refusal = answered(false, before, again = false)
            assertEquals(refusal, refusal.shown(false))
            assertEquals(Answer.YES, refusal.shown(true))
        }
        assertEquals(Answer.NO, Answer.TYPE.shown(true))
        assertEquals(Answer.NONE, Answer.YES.shown(false))
    }

    @Test fun `speech is only missing when Android says so`() {
        fun speechOf(tag: String, installed: List<String>, pending: List<String>, supported: List<String>) = speechOf(speechPacks(tag, true, installed, pending, supported, emptyList()))
        assertEquals("the one for another country is another one", Speech.MISSING, speechOf("en-AU", listOf("en-US"), emptyList(), listOf("en-AU")))
        assertEquals(Speech.THERE, speechOf("en-AU", listOf("en-US", "en_AU"), emptyList(), listOf("en-AU")))
        assertEquals(Speech.THERE, speechOf("en", listOf("en-US"), emptyList(), listOf("en-AU")))
        assertEquals(Speech.LOADING, speechOf("de-DE", listOf("en-US"), listOf("de_DE"), listOf("de-DE")))
        assertEquals(Speech.MISSING, speechOf("de-DE", listOf("en-US"), emptyList(), listOf("de-DE", "fr-FR")))
        assertEquals("nothing to download where it is not listed", Speech.ABSENT, speechOf("cy-GB", listOf("en-US"), emptyList(), listOf("de-DE")))
        assertEquals("not a word from Android", Speech.UNKNOWN, speechOf("en-AU", emptyList(), emptyList(), emptyList()))
        assertEquals(Speech.THERE, speechOf("zh-CN", listOf("cmn-Hans-CN"), emptyList(), emptyList()))
    }

    @Test fun `the card for the brain is the one that is set up`() {
        val none = terp.core.Settings.All()
        val address = none.copy(brain = terp.core.Settings.BrainKind.ADDRESS, address = "http://192.168.1.20:8080/v1")
        assertEquals(Pick.NONE, Pick.of(none))
        assertEquals(Pick.SERVER, Pick.of(address))
        assertEquals(Pick.PROVIDER, Pick.of(address.copy(address = terp.core.brains.AddressProvider.OPENAI.address)))
        assertEquals(Pick.CLAUDE, Pick.of(none.copy(brain = terp.core.Settings.BrainKind.ANTHROPIC)))
    }
}
