package com.onlyterp.terppilot.draw

import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.ui.Page
import com.onlyterp.terppilot.ui.brainFor
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.Settings

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class SecondPlanTest {
    @Test fun effortAndFastBelongToSecondaryOnly() {
        Stage.clock()
        Stage.set(Look(412, 1400, dpi = 160))
        val store = Terp.here.settings
        val primary = Settings.All(welcomed = true, brain = Settings.BrainKind.ANTHROPIC, model = "daily")
        store.all = primary
        store.all = primary.copy(second = Settings.Second("answers", true, planLevels = setOf("low", "high")))
        val screen = Acting.page(Page.Thinking)
        try {
            with(screen) {
                tap(S.role_second)
                wait(S.quick_default)
                tap(S.quick_effort)
                wait(S.quick_high)
                assertNull(says(S.quick_medium))
                tap(S.quick_high)
                wait(S.quick_high)
                tap(S.quick_fast)
                settle()
                assertEquals("high", store.all.brainFor(true).planEffort)
                assertTrue(store.all.brainFor(true).planFast)
                assertEquals(primary, store.all.copy(second = null))
                tap(S.quick_fast)
                tap(S.quick_effort)
                tap(S.quick_default)
                assertFalse(store.all.brainFor(true).planFast)
                assertEquals("", store.all.brainFor(true).planEffort)
            }
        } finally { screen.close() }
    }
}
