package com.onlyterp.terppilot.draw

import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProviderInfo
import android.content.Intent
import android.os.Bundle
import android.widget.TextView
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.widgets.*
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.*

/** The page that a launcher opens for one of its widgets. A class of its own: the app of the test before it would still take what the widgets are told. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class WidgetSavedTest {
    private val app get() = Terp.here
    private val manager get() = AppWidgetManager.getInstance(app)
    private val name = "Call Priya"
    private fun named(id: Int) = shadowOf(manager).getViewFor(id)?.all().orEmpty().any { name in "${it.contentDescription} ${(it as? TextView)?.text}" }
    private fun until(what: String, test: () -> Boolean) { repeat(60) { if (test()) return; Stage.settle(); Thread.sleep(30) }; fail(what) }

    @Before fun start() {
        Stage.set(Look(dpi = 160)); Stage.clock()
        app.settings.all = Settings.All(welcomed = true)
        app.routines.save(Routines.Routine(name, listOf("Open the phone")))
        val home = AppWidgetProviderInfo.WIDGET_CATEGORY_HOME_SCREEN
        for (id in listOf(7, 8)) {
            shadowOf(manager).addBoundWidget(id, AppWidgetProviderInfo().apply { provider = app.component(Widget.Routines); widgetCategory = home or AppWidgetProviderInfo.WIDGET_CATEGORY_NOT_KEYGUARD })
            manager.updateAppWidgetOptions(id, Bundle().apply { putInt(AppWidgetManager.OPTION_APPWIDGET_HOST_CATEGORY, home) })
            app.disclose(Widget.Routines, id, true)
        }
        until("both show it") { named(7) && named(8) }
    }

    @Test fun `a widget that is there already gets its changes saved, a new one is added`() {
        fun choose(id: Int) = Acting(ConfigureWidget::class.java, Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, id))
        shadowOf(manager).addBoundWidget(9, AppWidgetProviderInfo().apply { provider = app.component(Widget.Routines); widgetCategory = AppWidgetProviderInfo.WIDGET_CATEGORY_HOME_SCREEN })
        val new = choose(9)
        new.wait(S.widgets_pin)
        assertNull(new.says(S.widgets_save))
        new.close()
        val old = choose(7)
        old.wait(S.widgets_save)
        assertNull(old.says(S.widgets_pin))
        old.tap(S.widgets_names)
        assertTrue("not before it is saved", app.disclosed(Widget.Routines, 7))
        old.tap(S.widgets_save)
        repeat(30) { if (!old.control.get().isFinishing) { old.settle(1); Thread.sleep(20) } }
        assertEquals(android.app.Activity.RESULT_OK, shadowOf(old.control.get()).resultCode)
        old.close()
        assertFalse(app.disclosed(Widget.Routines, 7))
        until("the names went from it, and only from it") { !named(7) && named(8) }
    }
}
