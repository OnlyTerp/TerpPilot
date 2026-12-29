package com.onlyterp.terppilot.draw

import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.ui.*
import com.onlyterp.terppilot.widgets.choices
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.Shadows.shadowOf
import org.robolectric.shadows.ShadowBuild
import terp.core.Settings

/** The way to the tile is another one on a Galaxy. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class GalaxyTileTest {
    private val app get() = Terp.here

    /** One test: Compose has one dispatcher for the whole process. */
    @Test fun everyPageSaysTheWayOfThisPhone() {
        Stage.set(Look(dpi = 160))
        for ((brand, galaxy) in listOf("samsung" to true, "Google" to false)) {
            ShadowBuild.setManufacturer(brand)
            app.settings.all = Settings.All(welcomed = true)
            app.choices.edit().clear().commit()
            val widgets = Acting.page(Page.Widgets)
            shadowOf(widgets.control.get()).removeSystemService("statusbar")     // so that asking for the tile fails
            widgets.tap(app.getString(S.lists_app_detail, app.getString(S.widgets_add), app.getString(S.widgets_tile)))
            assertEquals(brand, galaxy, widgets.says(S.setup_ready_tile_galaxy) != null)
            assertEquals(brand, !galaxy, widgets.says(S.widgets_drag) != null)
            widgets.close()

            app.choices.edit().putBoolean("tile", true).commit()
            val setup = Acting.page(Page.Setup, "6")
            assertEquals("$brand: ${setup.texts()}", !galaxy, setup.says(S.setup_ready_tile_more) != null)
            assertEquals("$brand: ${setup.texts()}", galaxy, setup.says(S.widgets_tile_about) != null)
            setup.close()
        }
    }
}
