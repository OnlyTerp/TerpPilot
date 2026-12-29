package com.onlyterp.terppilot.kit

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.compositeOver
import com.onlyterp.terppilot.kit.Tones.Companion.contrast
import org.junit.Assert.*
import org.junit.Test

class TonesTest {
    private val all = listOf(Tones.day, Tones.night).flatMap { listOf(it, Tones.strong(it)) }

    @Test fun `every word can be read`() = all.forEach { t ->
        val pairs = listOf(t.canvas, t.panel, t.chosen).flatMap { on -> listOf(t.ink to on, t.second to on, t.green to on) } +
            listOf(t.ink to t.neutral, t.second to t.neutral, t.onAction to t.action, t.ask to t.askFill, t.ink to t.askFill, t.failed to t.failedFill, t.ink to t.failedFill, t.ask to t.panel, t.failed to t.panel)
        pairs.forEach { (word, on) -> assertTrue("${if (t.dark) "night" else "day"} $word on $on: ${contrast(word, on)}", contrast(word, on) >= if (t.strong && on != t.askFill && on != t.failedFill && on != t.chosen && word != t.ask && word != t.failed) 7.0 else 4.5) }
    }

    @Test fun `words that are marked in a field can be read`() = all.forEach { t ->
        for (field in listOf(t.panel, t.chosen)) t.green.copy(.3f).compositeOver(field).let { assertTrue("$it ${contrast(t.ink, it)}", contrast(t.ink, it) >= 4.5) }
    }

    @Test fun `every edge and sign can be seen`() = all.forEach { t ->
        val pairs = listOf(t.edge to t.panel, t.edge to t.canvas, t.edge to t.neutral, t.green to t.panel, t.ask to t.canvas, t.failed to t.canvas) +
            if (t.dark) listOf(t.action to t.canvas) else listOf(t.actionEdge to t.canvas, t.actionEdge to t.panel, t.actionEdge to t.action)
        pairs.forEach { (edge, on) -> assertTrue("${if (t.dark) "night" else "day"} $edge on $on: ${contrast(edge, on)}", contrast(edge, on) >= 3) }
    }

    @Test fun `wallpaper keeps contrast for field edges switches warnings and keyboard focus`() {
        for (base in all) for (shade in 0..255) {
            val color = Color(shade, shade, shade)
            val t = Tones.tinted(base, color, color, color, color)
            for (on in listOf(t.canvas, t.panel, t.chosen, t.neutral)) {
                for (ink in listOf(t.second, t.ink, t.green, t.ask, t.failed)) assertTrue("$ink on $on", contrast(ink, on) >= 4.5)
                assertTrue("edge on $on", contrast(t.edge, on) >= 3)
            }
        }
    }

    @Test fun `a wallpaper that would hide the words is not taken`() {
        val bad = Tones.tinted(Tones.day, canvas = Color(0xFF777777), panel = Color(0xFFFFF7FF), neutral = Color(0xFF444444), chosen = Color(0xFFE0E0FF))
        assertEquals(Tones.day.canvas, bad.canvas)
        assertEquals(Color(0xFFFFF7FF), bad.panel)
        assertEquals(Tones.day.neutral, bad.neutral)
        assertEquals(Color(0xFFE0E0FF), bad.chosen)
    }
}
