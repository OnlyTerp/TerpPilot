package com.onlyterp.terppilot.draw

import android.Manifest
import android.app.Application
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.core.view.WindowInsetsControllerCompat
import com.onlyterp.terppilot.widgets.*
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.ui.*
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.*
import org.robolectric.Robolectric
import org.robolectric.Shadows.shadowOf
import org.robolectric.shadows.ShadowSpeechRecognizer
import org.robolectric.util.ReflectionHelpers

/** Type on a widget, and what a widget is told. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class WidgetTypeTest {
    private val app get() = Terp.here
    private fun type() = Acting(OpenWidget::class.java, Intent().setAction("Type"))

    @Test fun wordsWaitForTheirTurn() {
        Stage.set(Look(dpi = 160))
        app.settings.all = Settings.All()
        type().run {
            assertEquals("setup comes first", MainActivity::class.java.name, shadowOf(control.get()).nextStartedActivity.component?.className)
            assertTrue(control.get().isFinishing)
            assertTrue(fields().isEmpty())
        }
        app.settings.all = Settings.All(welcomed = true)
        type().run {
            type("What time is it?")
            Acting.run()
            settle()
            wait(S.widgets_wait)
            assertTrue(SemanticsProperties.Disabled in button(app.getString(S.bubble_do)).config)
            control.pause().resume(); settle()
            assertEquals("looked at another app meanwhile", listOf("What time is it?"), typed())
            ended()
            assertEquals(listOf("What time is it?"), typed())
            Acting.run(false)
            settle()
            assertNull(says(S.widgets_wait))
            tap(S.bubble_do)
            assertEquals("What time is it?", app.session.view.value.heard)
            assertEquals(MainActivity::class.java.name, shadowOf(control.get()).nextStartedActivity.component?.className)
            app.session.stop(); app.session.dismiss()
            close()
        }

        // "Talk" without the microphone opens the field. Allowed meanwhile, it changes nothing for the words, and nobody listens by itself.
        shadowOf(app as Application).denyPermissions(Manifest.permission.RECORD_AUDIO)
        ShadowSpeechRecognizer.setIsOnDeviceRecognitionAvailable(true)
        Stage.connected(true)
        Acting(OpenWidget::class.java, Intent().setAction("Talk")).run {
            type("What time is it?")
            shadowOf(app as Application).grantPermissions(Manifest.permission.RECORD_AUDIO)
            for ((way, back) in listOf<Pair<String, () -> Unit>>("another app" to { control.pause().resume(); settle() }, "turned" to ::turn, "ended by Android" to ::ended)) {
                back()
                assertFalse(way, control.get().isFinishing)
                assertEquals(way, listOf("What time is it?"), typed())
                assertEquals(way, View.Mode.IDLE, app.session.view.value.mode)
            }
            close()
        }

        // Looking is allowed while something runs, talking and typing are not. A long name is a name, too.
        val long = "Early check " + "of all that is on today ".repeat(12).trim()
        app.routines.save(Routines.Routine(long, listOf("Check my battery")))
        val key = routineKey(app.routines.all.single(), app.routineSalt())
        Acting.run()
        for ((action, page) in mapOf("Review" to Page.Routine, "All" to Page.Routines, "Create" to Page.RoutineEdit, "Settings" to Page.Settings, "Answer" to Page.History, "Bubble" to Page.Bubble, "Talk" to Page.Home, "Type" to Page.Home)) {
            val opened = Acting(OpenWidget::class.java, Intent().setAction(action).setIdentifier(if (action == "Review") key else null)).control.get()
            val next = shadowOf(opened).nextStartedActivity
            assertEquals(action, page.name, next.getStringExtra(MainActivity.PAGE))
            assertTrue(action, opened.isFinishing)
            assertEquals("$action leaves it alone", View.Mode.WORKING, app.session.view.value.mode)
            if (action == "Review") Acting(MainActivity::class.java, next).run { wait(long); wait(S.lists_change); close() }
        }
        Acting.run(false)
        Stage.connected(false)

        // The microphone was allowed while the app was in the background.
        shadowOf(app as Application).denyPermissions(Manifest.permission.RECORD_AUDIO)
        Acting.page(Page.Settings).run {
            val before = Widgets.revision.value
            shadowOf(app as Application).grantPermissions(Manifest.permission.RECORD_AUDIO)
            control.pause().resume(); settle()
            assertNotEquals("the widgets hear of it", before, Widgets.revision.value)
            close()
        }

        // Behind the clock a window draws its own ground, or Android puts a black bar there. The signs on it are dark by day.
        for (each in app.packageManager.getPackageInfo(app.packageName, PackageManager.GET_ACTIVITIES).activities!!.filter { it.name.startsWith(app.packageName) }) {
            val theme = app.resources.newTheme().apply { applyStyle(each.themeResource, true) }
            val draws = theme.obtainStyledAttributes(intArrayOf(android.R.attr.windowDrawsSystemBarBackgrounds))
            assertTrue(each.name, draws.getBoolean(0, false))
            draws.recycle()
        }
        app.look.change { it.copy(theme = terp.core.Look.Theme.LIGHT) }
        type().run {
            assertTrue(WindowInsetsControllerCompat(control.get().window, control.get().window.decorView).isAppearanceLightStatusBars)
            close()
        }

        // Before Android 13 a window finds the chosen language only this way.
        app.look.change { it.copy(menus = "de") }
        val now = Build.VERSION.SDK_INT
        ReflectionHelpers.setStaticField(Build.VERSION::class.java, "SDK_INT", 32)
        try {
            for (kind in listOf(OpenWidget::class.java, ConfigureWidget::class.java))
                assertEquals(kind.simpleName, "Abbrechen", Robolectric.buildActivity(kind).get().getString(S.cancel))
        } finally { ReflectionHelpers.setStaticField(Build.VERSION::class.java, "SDK_INT", now) }
    }
}
