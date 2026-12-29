package com.onlyterp.terppilot.draw

import android.Manifest
import android.app.Application
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProviderInfo
import android.content.ComponentName
import android.view.View
import android.widget.FrameLayout
import android.widget.RemoteViews
import android.widget.TextView
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.widgets.*
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.annotation.Implementation
import org.robolectric.annotation.Implements
import org.robolectric.shadows.ShadowAppWidgetManager
import org.robolectric.shadows.ShadowSpeechRecognizer
import terp.core.Settings

/** Robolectric keeps one picture for all widgets together. */
@Implements(AppWidgetManager::class)
class Pictures : ShadowAppWidgetManager() {
    @Implementation public override fun setWidgetPreview(provider: ComponentName, category: Int, preview: RemoteViews): Boolean { told++; all[provider] = preview; return true }
    companion object { val all = java.util.concurrent.ConcurrentHashMap<ComponentName, RemoteViews>(); @Volatile var told = 0 }
}

/** The launcher's own list of widgets, before one of them is added. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36], shadows = [Pictures::class])
class WidgetPickerTest {
    private val app get() = Terp.here
    private val manager get() = AppWidgetManager.getInstance(app)
    private val home = AppWidgetProviderInfo.WIDGET_CATEGORY_HOME_SCREEN
    private fun picture(widget: Widget) = Pictures.all[app.component(widget)]
    private fun says(widget: Widget) = picture(widget)?.apply(app, FrameLayout(app))?.all().orEmpty().filterIsInstance<TextView>().filter { it.visibility == View.VISIBLE && it.text.isNotBlank() }.map { it.text.toString() }.toList()
    private fun until(what: String, test: () -> Boolean) { repeat(60) { if (test()) return; Stage.settle(); Thread.sleep(30) }; fail("$what ${Widget.entries.associateWith(::says)}") }

    @Test fun theListShowsWhatThisPhoneCanDoAndIsOnlyToldAfterAChange() {
        Stage.set(Look(dpi = 160)); Stage.clock()
        shadowOf(app as Application).grantPermissions(Manifest.permission.RECORD_AUDIO)
        ShadowSpeechRecognizer.setIsOnDeviceRecognitionAvailable(true)
        Stage.connected(true)
        val infos = Widget.entries.map { widget -> AppWidgetProviderInfo().apply { provider = app.component(widget); widgetCategory = home } }
        infos.forEach { shadowOf(manager).addInstalledProvidersForProfile(null, it) }
        // Before the first start is done there is nothing to promise.
        app.settings.all = Settings.All(welcomed = false)
        Widgets.changed(); repeat(5) { Stage.settle(); Thread.sleep(30) }
        assertTrue(Widget.entries.all { picture(it) == null })
        app.settings.all = Settings.All(welcomed = true)
        Widgets.changed()
        until("all four have a picture") { Widget.entries.all { picture(it) != null } }
        val talk = app.getString(S.widgets_talk)
        assertTrue("${says(Widget.Status)}", talk in says(Widget.Status))
        assertTrue("without a brain: ${says(Widget.Status)}", app.getString(S.home_ready_limited) in says(Widget.Status))
        assertTrue("no name of a routine: ${says(Widget.Routines)}", app.getString(S.widgets_number, 1) in says(Widget.Routines))
        // Android counts these calls and refuses them after a few.
        infos.forEach { it.generatedPreviewCategories = home }
        assertEquals("once for each", 4, Pictures.told)
        Widgets.changed(); repeat(5) { Stage.settle(); Thread.sleep(30) }
        assertEquals("told again although nothing changed", 4, Pictures.told)
        // Somebody who can only type is not promised a microphone.
        Stage.switchedOff(true)
        until("the microphone is off") { Widget.entries.none { talk in says(it) } }
        assertEquals("once for each", 8, Pictures.told)
        assertTrue("${says(Widget.Status)}", app.getString(S.widgets_type) in says(Widget.Status))
        Stage.switchedOff(false)
        until("and on again") { talk in says(Widget.Status) }
    }
}
