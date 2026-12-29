package com.onlyterp.terppilot.draw

import android.view.View
import android.widget.Button
import android.widget.FrameLayout
import android.widget.TextView
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.bubble.WayBackCard
import com.onlyterp.terppilot.kit.Tones
import com.onlyterp.terppilot.kit.Tones.Companion.contrast
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** The card over Android's own settings, once TerpPilot is switched on there. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class WayBackTest {
    @Test fun strongContrastCountsHereToo() {
        for (look in listOf(Look(dpi = 160), Look(280, 653, 160, 2f, bold = true), Look(360, 780, 160, 2f, "ar"))) for (strong in listOf(false, true)) {
            Stage.set(look)
            var pressed = 0
            val card = WayBackCard(Terp.here, strong) { pressed++ }
            FrameLayout(Terp.here).addView(card)
            card.measure(View.MeasureSpec.makeMeasureSpec(look.width - 24, View.MeasureSpec.EXACTLY), View.MeasureSpec.UNSPECIFIED)
            card.layout(0, 0, card.measuredWidth, card.measuredHeight)
            val shot = Stage.shot(card)
            val tones = if (strong) Tones.strong(Tones.night) else Tones.night
            val ground = Color(shot.getPixel(card.width / 2, 8))
            assertEquals("$look $strong", tones.canvas.toArgb(), ground.toArgb())
            // On the frame, half way down at the side.
            val edge = Color(shot.getPixel(0, card.height / 2))
            assertTrue("$look $strong: the frame ${contrast(edge, ground)}", contrast(edge, ground) >= if (strong) 7.0 else 3.0)
            val title = card.all().filterIsInstance<TextView>().first { it !is Button }
            assertEquals(Terp.here.getString(S.setup_back_connected), title.text.toString())
            assertTrue("$look $strong", contrast(Color(title.currentTextColor), ground) >= if (strong) 18.0 else 7.0)
            val button = card.all().filterIsInstance<Button>().single()
            assertEquals(Terp.here.getString(S.setup_back), button.text.toString())
            for (text in listOf(title, button)) assertTrue("$look “${text.text}” is whole", (0 until text.lineCount).sumOf { text.layout.getEllipsisCount(it) } == 0 && text.layout.height <= text.height - text.paddingTop - text.paddingBottom + 1)
            assertTrue("$look $strong", button.height >= 56)
            button.performClick()
            assertEquals(1, pressed)
            shot.recycle()
        }
    }
}
