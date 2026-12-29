package com.onlyterp.terppilot.draw

import android.app.Activity
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProviderInfo
import android.content.Intent
import android.os.Looper
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.ui.*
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

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class InterruptedTest {
    private val app get() = Terp.here
    @Before fun ready() {
        Stage.clock()
        Stage.set(Look(412, 1600, dpi = 160))
        app.settings.all = Settings.All(welcomed = true)
    }

    @Test fun aWidgetOpensHomeWhileAnAddressIsBeingTyped() {
        val page = Acting.page(Page.EarsServer)
        fun open(to: Page) { page.control.newIntent(Intent().putExtra(MainActivity.PAGE, to.name)); page.settle() }
        try {
            page.type("https://example.org")
            open(Page.Home)
            open(Page.EarsServer)
            assertEquals("https://example.org", page.typed().first())
            page.back()
            open(Page.EarsServer)
            assertEquals("looking elsewhere throws nothing away", "https://example.org", page.typed().first())
        } finally { page.close() }
    }

    @Test fun theWidgetWaitsForTheFileAndCanTryAgain() {
        val manager = AppWidgetManager.getInstance(app)
        shadowOf(manager).addBoundWidget(7, AppWidgetProviderInfo().apply { provider = app.component(Widget.Routines) })
        app.look.change { it.copy(names = true) }
        var fail = true
        var main = false
        val files = object : Store by app.store {
            override fun write(name: String, text: String) {
                main = Looper.myLooper() == Looper.getMainLooper()
                if (fail) throw Trouble("Busy")
                app.store.write(name, text)
            }
        }
        app.javaClass.getDeclaredField("look").apply { isAccessible = true }.set(app, terp.core.Look(files))
        val page = Acting(ConfigureWidget::class.java, Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, 7))
        try {
            page.tap(S.widgets_pin)
            page.wait(S.failed)
            assertFalse(main)
            assertFalse(page.control.get().isFinishing)
            fail = false
            page.tap(S.widgets_pin)
            page.settle()
            assertTrue(page.control.get().isFinishing)
            assertEquals(Activity.RESULT_OK, shadowOf(page.control.get()).resultCode)
        } finally { page.close() }
    }

    @Test fun theVolumeIsSaidOnce() {
        val at = System.currentTimeMillis()
        val answer = app.getString(S.phone_volume, "40%")
        app.history.add(History.Entry(at, "Turn it up", Status.DONE, answer, listOf(answer)))
        val page = Acting.page(Page.Request, at.toString())
        try {
            page.wait(answer)
            assertEquals(1, page.texts().count { it == answer })
        } finally { page.close() }
    }

    @Test fun savingAnUnchangedRoutineOffersNoUndo() {
        app.routines.save(Routines.Routine("Morning check", listOf("Check my battery")))
        val page = Acting.page(Page.RoutineEdit, "Morning check")
        try {
            page.tap(S.lists_save)
            page.wait(S.done)
            assertNull(page.says(S.undo))
        } finally { page.close() }
    }
}
