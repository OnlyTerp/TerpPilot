package com.onlyterp.terppilot.bubble

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import terp.core.Look

class BubbleVisibilityTest {
    private val usual = Look.All()

    @Test fun `it rests unless somebody hid it`() {
        assertTrue(mayRest(usual, "com.example.chat", 1000))
        assertFalse("off in the settings", mayRest(usual.copy(showBubble = false), "com.example.chat", 1000))
        assertFalse("hidden for an hour", mayRest(usual.copy(away = 2000), "com.example.chat", 1000))
        assertTrue("the hour is over", mayRest(usual.copy(away = 1000), "com.example.chat", 1000))
    }

    @Test fun `an app can be without it, and only that one`() {
        val look = usual.copy(hidden = setOf("com.example.film"))
        assertFalse(mayRest(look, "com.example.film", 1000))
        assertTrue(mayRest(look, "com.example.chat", 1000))
    }
}
