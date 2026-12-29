package com.onlyterp.terppilot.draw

import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProviderInfo
import android.content.Intent
import android.os.Bundle
import android.os.PowerManager
import android.widget.TextView
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.ui.Page
import com.onlyterp.terppilot.widgets.*
import java.io.File
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.*

/** Names on a widget that became private again are gone from it first, whatever the storage does. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class WidgetsKeptTest {
    private val app get() = Terp.here
    private val manager get() = AppWidgetManager.getInstance(app)
    private val name = "Call Priya"
    private fun named(id: Int) = shadowOf(manager).getViewFor(id)?.all().orEmpty().any { name in "${it.contentDescription} ${(it as? TextView)?.text}" }
    private fun numbered(id: Int) = shadowOf(manager).getViewFor(id)?.all().orEmpty().any { app.getString(S.widgets_number, 1) in "${it.contentDescription} ${(it as? TextView)?.text}" }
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

    @Test fun `what can not be saved is private anyway and the person hears of it`() {
        val file = File(app.dataDir, "shared_prefs/widgets.xml")
        val spare = File(file.path + ".bak")
        // Android can write neither over a folder nor move it away while there is a spare copy.
        file.delete(); File(file, "full").mkdirs(); spare.writeText("")
        try {
            val it = Acting.page(Page.WidgetPrivacy, "${Widget.Routines}/7")
            try {
                it.tap(S.widgets_names)
                it.wait(S.phone_save_failed)
                assertNull(it.says(S.widgets_changed))
            } finally { it.close() }
            assertFalse(named(7))
            // After the next start the old choice of the widget is there again. Then this keeps it private.
            assertFalse(terp.core.Look(app.store).all.names)
            until("the other one is private, too") { !named(8) }
        } finally { file.deleteRecursively(); spare.delete() }
        app.disclose(Widget.Routines, 8, true)
        until("and it can be shown again") { named(8) }
        assertFalse(named(7))
    }

    @Test fun `the screen goes dark without waiting for a file`() {
        val reads = CountDownLatch(1)
        var private = false
        val slow = thread { synchronized(app.store) {
            reads.countDown()
            for (i in 0 until 60) { if (!named(7) && !named(8)) { private = true; break }; Thread.sleep(50) }
        } }
        assertTrue(reads.await(5, TimeUnit.SECONDS))
        shadowOf(app.getSystemService(PowerManager::class.java)).turnScreenOn(false)
        app.sendBroadcast(Intent(Intent.ACTION_SCREEN_OFF)); Stage.settle()
        slow.join()
        assertTrue("the names went while the files were busy", private)
        until("the numbers come later") { numbered(7) && numbered(8) }
        assertFalse(named(7) || named(8))
    }
}
