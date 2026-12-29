package com.onlyterp.terppilot.ui

import org.junit.Assert.*
import org.junit.Test
import terp.core.Look
import terp.core.Settings

class UndoTest {
    private val look = Look.All(Look.Theme.DARK, true, true, "de", false, .2f, Look.Size.LARGE, 20, true, 5, false, true, true, setOf("a"), 3, false)
    private val settings = Settings.All(Settings.BrainKind.ADDRESS, "https://example.com", "m", true, true, false, "https://e.example.com", "https://v.example.com", false, "de", 7, true, planEffort = "medium", planFast = true, planLevels = setOf("low", "medium"), second = Settings.Second("stronger", false), handsFree = true, earsModel = "tiny.en")

    /** So that a setting that is added later can't be forgotten here. "readFailed" is none: it only marks a copy that could not be read. */
    private fun allDiffer(a: Any, b: Any) = a.javaClass.declaredFields.filter { !it.isSynthetic && it.name != "readFailed" && !java.lang.reflect.Modifier.isStatic(it.modifiers) }
        .onEach { it.isAccessible = true; assertNotEquals(it.name, it.get(a), it.get(b)) }.size

    @Test fun `every setting is taken back`() {
        assertEquals(16, allDiffer(Look.All(), look))
        assertEquals(18, allDiffer(Settings.All(), settings))
        assertEquals(Look.All(), look.back(Look.All(), look))
        assertEquals(Settings.All(), settings.back(Settings.All(), settings))
    }

    @Test fun `what was changed since then stays`() {
        val dark = Look.All(theme = Look.Theme.DARK)
        assertEquals(Look.All(right = false, height = .1f), dark.copy(right = false, height = .1f).back(Look.All(), dark))
        assertEquals(look.copy(theme = Look.Theme.PHONE), look.back(Look.All(), dark))
        // Two apps hidden one after the other: only the first of them comes back.
        val one = Look.All(hidden = setOf("a", "b"))
        assertEquals(setOf("a", "c"), one.copy(hidden = setOf("a", "b", "c")).back(Look.All(hidden = setOf("a")), one).hidden)
        assertEquals(setOf("a", "b", "c"), Look.All(hidden = setOf("b", "c")).back(one, Look.All(hidden = setOf("b"))).hidden)
        val quiet = Settings.All(speaks = false)
        assertEquals(settings.copy(speaks = true), settings.back(Settings.All(), quiet))
    }
}
