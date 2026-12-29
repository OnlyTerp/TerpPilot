package com.onlyterp.terppilot.draw

import android.Manifest
import android.app.Application
import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProviderInfo
import android.content.Intent
import android.content.pm.ShortcutManager
import android.view.View
import android.view.ViewGroup
import android.widget.TextView
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.ui.MainActivity
import com.onlyterp.terppilot.ui.Page
import com.onlyterp.terppilot.widgets.*
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowSpeechRecognizer
import terp.core.*

/** Something is missing: the real widgets say so, and a tap leads to where it is put right. One test only: the app of a test before it would still take what the widgets are told. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class WidgetLeadsTest {
    private val app get() = Terp.here
    private val manager get() = AppWidgetManager.getInstance(app)
    private val kinds = Widget.entries.associateBy { it.ordinal + 7 }
    private var key: String? = null

    /** What somebody sees of it, or hears. */
    private fun shown(view: View): Sequence<View> = if (view.visibility != View.VISIBLE) emptySequence() else sequenceOf(view) + if (view is ViewGroup) (0 until view.childCount).asSequence().flatMap { shown(view.getChildAt(it)) } else emptySequence()
    private fun parts(id: Int) = shadowOf(manager).getViewFor(id)?.let(::shown).orEmpty()
    private fun says(widget: Widget) = parts(widget.ordinal + 7).flatMap { listOf(it.contentDescription, (it as? TextView)?.text) }.mapNotNull { it?.toString()?.ifBlank { null } }.toList()
    private fun until(what: String, test: () -> Boolean) { repeat(60) { if (test()) return; Stage.settle(); Thread.sleep(30) }; fail("$what ${Widget.entries.associateWith(::says)}") }
    /** Where a tap on the part of a widget that says this leads. */
    private fun opens(widget: Widget, said: String): Pair<String?, String?> {
        val part = parts(widget.ordinal + 7).first { it.contentDescription?.toString() == said }
        val sent = shadowOf(part.getTag(app.resources.getIdentifier("pending_intent_tag", "id", "android")) as PendingIntent).savedIntent
        val before = app.session.view.value.mode
        val door = Acting(OpenWidget::class.java, sent).control.get()
        assertTrue(door.isFinishing)
        assertEquals("a tap leaves the microphone alone", before, app.session.view.value.mode)
        return shadowOf(door).nextStartedActivity.let { it.getStringExtra(MainActivity.PAGE) to it.component?.className }
    }

    @Before fun start() {
        Stage.set(Look(dpi = 160)); Stage.clock()
        app.javaClass.getDeclaredField("keys").apply { isAccessible = true }.set(app, object : Keys {
            override fun get(name: String) = key
            override fun set(name: String, key: String?) = Unit
        })
        shadowOf(app as Application).grantPermissions(Manifest.permission.RECORD_AUDIO)
        ShadowSpeechRecognizer.setIsOnDeviceRecognitionAvailable(true)
        Stage.connected(true)
        app.settings.all = Settings.All(welcomed = true, brain = Settings.BrainKind.ANTHROPIC, model = "claude-sonnet-5-6")
        for ((id, widget) in kinds) shadowOf(manager).addBoundWidget(id, AppWidgetProviderInfo().apply { provider = app.component(widget) })
    }

    @Test fun whatIsMissingLeadsToItsRepair() { key(); speech(); switch() }

    private fun key() {
        val missing = app.getString(S.widgets_key)
        Widgets.changed()
        until("the key is missing") { missing in says(Widget.Status) }
        assertFalse(app.getString(S.widgets_ready) in says(Widget.Status))
        assertTrue("not whose key", Widget.entries.none { widget -> says(widget).any { "Claude" in it || "Anthropic" in it } })
        assertEquals(Page.Claude.name to MainActivity::class.java.name, opens(Widget.Status, missing))
        Acting.page(Page.Claude).run { assertEquals("its field is there", 1, fields().take(1).size); close() }
        // Saving a key says so by itself, whatever else is saved with it.
        key = "made-up"
        app.store.write("keys", "sealed")
        until("the key is there") { app.getString(S.widgets_ready) in says(Widget.Status) }
        key = null
        app.store.delete("keys")
        until("it was removed") { missing in says(Widget.Status) }
        // Another provider, and then no brain at all: that one needs no key.
        app.settings.all = app.settings.all.copy(brain = Settings.BrainKind.ADDRESS, address = terp.core.brains.AddressProvider.entries.first().address)
        until("still") { missing in says(Widget.Status) }
        assertEquals(Page.Provider.name, opens(Widget.Status, missing).first)
        app.settings.all = app.settings.all.copy(brain = Settings.BrainKind.NONE)
        until("no brain") { app.getString(S.home_ready_limited) in says(Widget.Status) }
        assertFalse("not all of it", app.getString(S.widgets_ready) in says(Widget.Status))
    }

    /** Android's own switch for the microphone: nobody has to open the app before the widgets and the launcher's menu know it. */
    private fun switch() {
        val type = app.getString(S.widgets_type)
        val talk = app.getString(S.widgets_talk)
        val three = listOf(Widget.Talk, Widget.Ask, Widget.Status)
        val aloud = app.getString(S.widgets_talk_to)
        fun menu() = app.getSystemService(ShortcutManager::class.java).dynamicShortcuts.sortedBy { it.rank }.map { it.shortLabel.toString() }
        until("it can hear") { three.all { aloud in says(it) } && talk in menu() }
        Stage.switchedOff(true)
        until("the switch is off") { three.none { widget -> says(widget).any { it == aloud || it == talk } } && talk !in menu() && menu().first() == type }
        // A shortcut, or a widget from before.
        Acting(OpenWidget::class.java, Intent().setAction("Talk")).run { assertEquals("it types", 1, fields().size); assertEquals(terp.core.View.Mode.IDLE, app.session.view.value.mode); close() }
        Stage.switchedOff(false)
        until("it is on again") { three.all { aloud in says(it) } && menu().first() == talk }
    }

    private fun speech() {
        val speech = app.getString(S.home_talk_setup)
        val talk = app.getString(S.widgets_talk_to)
        val three = listOf(Widget.Talk, Widget.Ask, Widget.Status)
        fun menu() = app.getSystemService(ShortcutManager::class.java).dynamicShortcuts.sortedBy { it.rank }.map { it.shortLabel.toString() }
        Widgets.changed()
        until("it can hear") { three.all { talk in says(it) } && menu().first() == app.getString(S.widgets_talk) }
        ShadowSpeechRecognizer.setIsOnDeviceRecognitionAvailable(false)
        // The person comes back from Android's settings.
        val page = Acting.page(Page.Settings)
        until("it can't") { three.all { speech in says(it) && talk !in says(it) } && menu().first() == speech }
        for (widget in three) assertEquals("$widget", Page.Voice.name, opens(widget, speech).first)
        assertEquals("a shortcut, or a widget from before", Page.Voice.name, shadowOf(Acting(OpenWidget::class.java, Intent().setAction("Talk")).control.get()).nextStartedActivity.getStringExtra(MainActivity.PAGE))
        ShadowSpeechRecognizer.setIsOnDeviceRecognitionAvailable(true)
        page.control.pause().resume(); page.settle()
        until("it can again") { three.all { talk in says(it) } && menu().first() == app.getString(S.widgets_talk) }
        page.close()

        Stage.now(terp.core.View(terp.core.View.Mode.LISTENING))
        val listening = app.getString(S.widgets_listening)
        val open = app.getString(S.widgets_read, listening, app.getString(S.widgets_open))
        until("while listening") { three.all { open in says(it) } }
        for (widget in three) {
            val words = says(widget)
            assertTrue("$widget $words", listening in words)
            assertFalse(app.getString(S.widgets_type) in words || app.getString(S.widgets_ready) in words)
            assertEquals("$widget", Page.Home.name, opens(widget, open).first)
        }
        Stage.now(terp.core.View())
        until("ready again") { three.all { talk in says(it) } }
    }
}
