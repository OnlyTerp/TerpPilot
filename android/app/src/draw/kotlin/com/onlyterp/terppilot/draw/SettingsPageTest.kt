package com.onlyterp.terppilot.draw

import android.app.NotificationChannel
import android.app.NotificationManager
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProviderInfo
import android.content.ComponentName
import android.content.Intent
import android.media.AudioManager
import android.os.Bundle
import android.provider.Settings.Secure
import com.onlyterp.terppilot.hands.Hands
import android.graphics.drawable.ColorDrawable
import android.provider.Settings.Global
import android.view.WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS
import android.view.WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.runtime.*
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.platform.SoftwareKeyboardController
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.*
import androidx.compose.ui.state.ToggleableState
import androidx.compose.ui.text.AnnotatedString
import com.onlyterp.terppilot.Notices
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.ui.*
import com.onlyterp.terppilot.voice.Pack
import com.onlyterp.terppilot.voice.SpeechPacks
import com.onlyterp.terppilot.widgets.*
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowSpeechRecognizer
import terp.core.Look as Choices
import terp.core.Settings
import terp.core.brains.AddressProvider

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class SettingsPageTest {
    private lateinit var ui: Pages
    private val keyboard = object : SoftwareKeyboardController {
        val asked = mutableListOf<String>()
        override fun show() { asked += "show" }
        override fun hide() { asked += "hide" }
    }

    private fun page(look: Look, before: (Pages) -> Unit, ready: (List<SemanticsNode>) -> Boolean = { true }, show: @Composable (Pages) -> Unit = { SettingsPage(it) }, act: (() -> List<SemanticsNode>) -> Unit) {
        Stage.set(look)
        Stage.clock()
        val control = Robolectric.buildActivity(ComponentActivity::class.java).setup()
        try {
            control.get().setContent {
                val scope = rememberCoroutineScope()
                ui = remember { Pages(Terp.here, mutableStateOf(listOf(Place(Page.Settings).toString())), scope).also(before) }
                CompositionLocalProvider(LocalSoftwareKeyboardController provides keyboard) { Dressed { show(ui) } }
            }
            // The numbers beside the rows come from other threads, and a busy computer takes its time.
            fun nodes() = control.get().window.decorView.all().filterIsInstance<ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(true) }.toList()
            for (i in 1..50) { Stage.settle(true); if (i > 3 && ready(nodes())) break }
            // Only a drawn page has its rows where the scrolling put them.
            repeat(2) { Stage.shot(control.get().window.decorView); Stage.settle(true) }
            act(::nodes)
        } finally {
            control.pause().stop().destroy()
            Stage.settle()
        }
    }

    private fun result(id: String, query: String): (Pages) -> Unit = { it.openResult(settingsIndex.single { row -> row.id == id }, query, 700); it.back() }
    private fun List<SemanticsNode>.field() = single { SemanticsActions.SetText in it.config }
    private fun List<SemanticsNode>.scroll() = firstNotNullOf { it.config.getOrNull(SemanticsProperties.VerticalScrollAxisRange) }.value()
    private fun List<SemanticsNode>.focused() = filter { it.config.getOrNull(SemanticsProperties.Focused) == true }.flatMap { it.config.getOrNull(SemanticsProperties.Text).orEmpty() }.map { it.text }
    /** A row counts as one: its words can stand in nodes below it. */
    private fun SemanticsNode.told(id: Int): Boolean = Terp.here.getString(id) in (config.getOrNull(SemanticsProperties.Text)?.map { it.text.replace("\u200B", "") }.orEmpty()) || children.any { it.told(id) }
    private fun SemanticsNode.words() = config.getOrNull(SemanticsProperties.EditableText)?.text

    /** Without the places where an address may go on in the next line. */
    private fun List<SemanticsNode>.labels() = flatMap { it.config.getOrNull(SemanticsProperties.Text).orEmpty() }.map { it.text.replace("\u200B", "") }

    @Test fun theAlertOpensTheFirstRepairAndSearchShowsBoth() {
        val app = Terp.here
        val manager = app.getSystemService(NotificationManager::class.java)
        val key = Secure.ENABLED_ACCESSIBILITY_SERVICES
        Secure.putString(app.contentResolver, key, ComponentName(app, Hands::class.java).flattenToString())
        manager.createNotificationChannel(NotificationChannel("listening", "listening", NotificationManager.IMPORTANCE_NONE))
        val both = arrayOf("Accessibility on · Not connected", "Listening notifications blocked")
        fun missing(ui: Pages) { ui.access = false; ui.notices = true; ui.microphone = true }
        try {
            page(Look(dpi = 160), ::missing) { nodes ->
                assertTrue(nodes().labels().apart(*both))
                val repair = nodes().single { it.named(app.getString(R.string.settings_permissions_button)) }
                assertTrue(repair.boundsInWindow.height >= 48)
                assertTrue(repair.positionInRoot.y < nodes().first { it.told(R.string.settings_leaves_requests) && SemanticsActions.OnClick in it.config }.positionInRoot.y)
                repair.config[SemanticsActions.OnClick].action!!()
                assertEquals(Page.Permissions, ui.place.page)
                assertEquals(Grant.Access.id, ui.ring)
            }
            page(Look(dpi = 160), { missing(it); result("permissions.access", "blocked")(it) }) { nodes ->
                assertTrue(nodes().labels().apart(*both))
                assertTrue("Listening notifications blocked" in nodes().labels())
            }
            page(Look(dpi = 160), { missing(it); it.access = true }) { nodes ->
                nodes().single { it.named(app.getString(R.string.settings_permissions_button)) }.config[SemanticsActions.OnClick].action!!()
                assertEquals(Grant.Notices.id, ui.ring)
            }
            // Any one kind of notification can be off, not only the one for the microphone.
            manager.deleteNotificationChannel("listening")
            manager.createNotificationChannel(NotificationChannel(Notices.QUESTIONS, "questions", NotificationManager.IMPORTANCE_NONE))
            page(Look(dpi = 160), { missing(it); it.access = true }) { nodes ->
                for (it in listOf("Some notifications are off", "Questions · Off", "Notifications · Questions · Off")) assertTrue(it, it in nodes().labels())
            }
        } finally {
            Secure.putString(app.contentResolver, key, null)
            for ((id) in Notices.CHANNELS) manager.deleteNotificationChannel(id)
        }
    }

    @Test fun typingAndPrivacyFollowCurrentSettings() {
        val app = Terp.here
        app.settings.all = terp.core.Settings.All(welcomed = true, speaks = true)
        page(Look(dpi = 160), {
            it.access = true; it.notices = true; it.microphone = false
            it.requests.edit().putBoolean(PREFERS, true).commit()
        }) { nodes ->
            try {
                val labels = nodes().labels()
                assertTrue("Microphone off" in labels && "You type · Answers out loud" in labels && "The microphone is off" !in labels)
                assertTrue("No online service set up" in labels)
                ui.microphone = true
                Stage.settle(true)
                assertTrue("You type · Answers out loud" !in nodes().labels())
            } finally { ui.requests.edit().remove(PREFERS).commit() }
        }
        // With its key: only Accessibility is missing.
        app.javaClass.getDeclaredField("keys").apply { isAccessible = true }.set(app, object : terp.core.Keys { override fun get(name: String) = "made-up"; override fun set(name: String, key: String?) = Unit })
        app.settings.all = app.settings.all.copy(brain = terp.core.Settings.BrainKind.ANTHROPIC, nearEars = false, voiceAddress = "https://voice.example.com", speaks = false)
        app.ears()
        page(Look(dpi = 160), { it.access = false; it.microphone = true }) { nodes ->
            val value = listOf("Claude\nRequests wait for Accessibility", "Speech can go to Android’s speech service", "Only “Read it aloud” →\u00A0\u2066voice.example.com\u2069")
            assertTrue(nodes().labels().containsAll(value))
            result("leaves.requests", "leaves")(ui)
            Stage.settle(true)
            assertTrue(nodes().labels().containsAll(value))
        }
    }

    @Test fun backFromAResultIsAtItsRowWithTheFieldInSight() {
        for (look in listOf(Look(dpi = 160), Look(800, 330, 160, 2f, "de"), Look(280, 653, 160, 2f, "ar"))) {
            var word = ""
            page(look, { word = Terp.here.getString(R.string.settings_bubble_preview); result("bubble.hour", word)(it) }, { it.focused().isNotEmpty() }) { nodes ->
                val name = Terp.here.getString(R.string.settings_bubble_hour)
                assertTrue("$look ${nodes().focused()}", name in nodes().focused())
                val row = nodes().first { node -> node.config.getOrNull(SemanticsProperties.Text)?.any { it.text == name } == true }
                val field = nodes().field()
                assertEquals(word, field.words())
                assertTrue("$look field ${field.boundsInWindow}", field.boundsInWindow.height >= 48 && field.boundsInWindow.top >= BAR)
                assertTrue("$look row ${row.boundsInWindow} under ${field.boundsInWindow}", row.boundsInWindow.top >= field.boundsInWindow.bottom - 1 && row.boundsInWindow.height > 40)
            }
        }
    }

    @Test fun aLostResultSaysSoAndGoesOnInTheField() {
        page(Look(412, 330, 160), result("history.clear", "bubble"), { nodes -> nodes.any { it.told(R.string.settings_hit_changed) } }) { nodes ->
            assertEquals(0f, nodes().scroll())
            assertEquals("bubble", nodes().field().words())
            assertEquals(true, nodes().field().config[SemanticsProperties.Focused])
            // Robolectric has no keyboard. The field calls it with the focus, so the last word has to be "hide".
            assertEquals("hide", keyboard.asked.last())
            nodes().field().config[SemanticsActions.OnClick].action!!()
            Stage.settle(true)
            assertEquals("a tap still brings it", "show", keyboard.asked.last())
            // One announcement with the new count and the reason.
            val said = nodes().single { SemanticsProperties.LiveRegion in it.config }.config[SemanticsProperties.Text].map { it.text }
            assertEquals(2, said.size)
            assertTrue("$said", said.first().endsWith(" results"))
            assertEquals("That result changed.", said.last())
            nodes().field().config[SemanticsActions.SetText].action!!(AnnotatedString("bubble s"))
            Stage.settle(true)
            assertTrue("only for the words of the lost result", nodes().none { it.told(R.string.settings_hit_changed) })
        }
        page(Look(280, 653, 160, 2f, bold = true), result("history.clear", "bubble"), { nodes -> nodes.any { it.told(R.string.settings_hit_changed) } }) { nodes ->
            val notice = nodes().single { SemanticsProperties.LiveRegion in it.config }
            val hit = nodes().first { it.told(R.string.settings_bubble_preview) && SemanticsActions.OnClick in it.config }
            assertEquals("That result changed.", notice.config[SemanticsProperties.Text].last().text)
            assertTrue("hits stand directly below it", hit.boundsInWindow.top >= notice.boundsInWindow.bottom - 1 && hit.boundsInWindow.top - notice.boundsInWindow.bottom < 32)
        }
    }

    private fun clearWidgets(app: Terp) {
        val shadow = shadowOf(AppWidgetManager.getInstance(app))
        shadow.javaClass.getDeclaredField("widgetInfos").apply { isAccessible = true }.let { (it.get(shadow) as MutableMap<*, *>).clear() }
        app.choices.edit().clear().commit()
        app.look.change { Choices.All() }
        Widgets.changed()
    }

    private fun addWidget(app: Terp, widget: Widget, id: Int, home: Boolean = true) {
        val manager = AppWidgetManager.getInstance(app)
        val homeCategory = AppWidgetProviderInfo.WIDGET_CATEGORY_HOME_SCREEN
        val host = if (home) homeCategory else AppWidgetProviderInfo.WIDGET_CATEGORY_KEYGUARD
        shadowOf(manager).addBoundWidget(id, AppWidgetProviderInfo().apply {
            provider = app.component(widget)
            widgetCategory = homeCategory or AppWidgetProviderInfo.WIDGET_CATEGORY_NOT_KEYGUARD
        })
        manager.updateAppWidgetOptions(id, Bundle().apply { putInt(AppWidgetManager.OPTION_APPWIDGET_HOST_CATEGORY, host) })
    }

    @Test fun widgetDisclosureShowsRealCountAndOpensRightPage() {
        val app = Terp.here
        val reading = app.getString(R.string.settings_reading)
        fun ready(nodes: List<SemanticsNode>) = nodes.labels().let { reading !in it }
        @Composable fun show(ui: Pages) = when (ui.place.page) {
            Page.Widgets -> WidgetsPage(ui)
            Page.WidgetPrivacy -> WidgetPrivacyPage(ui, ui.place.what)
            else -> SettingsPage(ui)
        }
        try {
            for ((widget, query, settingId) in listOf(
                Triple(Widget.Status, app.getString(R.string.settings_widgets_answers), "widgets.answers"),
                Triple(Widget.Routines, app.getString(R.string.settings_widgets_names), "widgets.names"),
            )) {
                // Saved wish alone does not count when no widget exists.
                clearWidgets(app)
                app.look.change { it.copy(answers = true, names = true) }
                page(Look(dpi = 160), { it.searchReturn = SearchReturn(query, 0, "") }, ::ready, ::show) { nodes ->
                    val labels = nodes().labels()
                    assertTrue("$widget none: $labels", "No widget added" in labels && "On" !in labels)
                    nodes().first { it.told(if (widget == Widget.Status) R.string.settings_widgets_answers else R.string.settings_widgets_names) && SemanticsActions.OnClick in it.config }
                        .config[SemanticsActions.OnClick].action!!()
                    Stage.settle(true)
                    assertEquals(Page.Widgets, ui.place.page)
                    assertEquals(settingId, ui.ring)
                    ui.back(); Stage.settle(true)
                    assertEquals(Page.Settings, ui.place.page)
                    assertEquals(query, nodes().field().words())
                }

                // One widget: Off, then On, then blocked by lock screen (mayShow == false).
                clearWidgets(app)
                addWidget(app, widget, 7, home = true)
                page(Look(dpi = 160), { it.searchReturn = SearchReturn(query, 0, "") }, ::ready, ::show) { nodes ->
                    assertTrue("$widget one off: ${nodes().labels()}", "Off" in nodes().labels())
                    nodes().first { it.told(if (widget == Widget.Status) R.string.settings_widgets_answers else R.string.settings_widgets_names) && SemanticsActions.OnClick in it.config }
                        .config[SemanticsActions.OnClick].action!!()
                    Stage.settle(true)
                    assertEquals(Place(Page.WidgetPrivacy, "${widget.name}/7"), ui.place)
                    ui.back(); Stage.settle(true)
                    assertEquals(Page.Settings, ui.place.page)
                    assertEquals(query, nodes().field().words())
                }
                app.disclose(widget, 7, true)
                page(Look(dpi = 160), { it.searchReturn = SearchReturn(query, 0, "") }, ::ready, ::show) { nodes ->
                    assertTrue("$widget one on: ${nodes().labels()}", "On" in nodes().labels())
                }
                // Lock screen host: mayShow is false, so saved choice must still read Off.
                AppWidgetManager.getInstance(app).updateAppWidgetOptions(7, Bundle().apply {
                    putInt(AppWidgetManager.OPTION_APPWIDGET_HOST_CATEGORY, AppWidgetProviderInfo.WIDGET_CATEGORY_KEYGUARD)
                })
                page(Look(dpi = 160), { it.searchReturn = SearchReturn(query, 0, "") }, ::ready, ::show) { nodes ->
                    assertTrue("$widget lockscreen: ${nodes().labels()}", "Off" in nodes().labels() && "On" !in nodes().labels())
                }

                // Two widgets: 0 of 2 -> Off on all widgets; 1 of 2 -> On for 1 of 2 widgets; tap opens copy picker and Back returns to search.
                clearWidgets(app)
                addWidget(app, widget, 7, home = true)
                addWidget(app, widget, 8, home = true)
                page(Look(dpi = 160), { it.searchReturn = SearchReturn(query, 0, "") }, ::ready, ::show) { nodes ->
                    assertTrue("$widget two off: ${nodes().labels()}", "Off on all widgets" in nodes().labels())
                    nodes().first { it.told(if (widget == Widget.Status) R.string.settings_widgets_answers else R.string.settings_widgets_names) && SemanticsActions.OnClick in it.config }
                        .config[SemanticsActions.OnClick].action!!()
                    Stage.settle(true)
                    assertEquals(Place(Page.WidgetPrivacy, "${widget.name}/pick"), ui.place)
                    assertTrue("picker lists copies: ${nodes().labels()}", app.getString(R.string.widgets_pick) in nodes().labels())
                    ui.back(); Stage.settle(true)
                    assertEquals(Page.Settings, ui.place.page)
                    assertEquals(query, nodes().field().words())
                }
                app.disclose(widget, 7, true)
                page(Look(dpi = 160), { it.searchReturn = SearchReturn(query, 0, "") }, ::ready, ::show) { nodes ->
                    assertTrue("$widget 1 of 2: ${nodes().labels()}", "On for 1 of 2 widgets" in nodes().labels())
                }
                app.disclose(widget, 8, true)
                AppWidgetManager.getInstance(app).updateAppWidgetOptions(8, Bundle().apply {
                    putInt(AppWidgetManager.OPTION_APPWIDGET_HOST_CATEGORY, AppWidgetProviderInfo.WIDGET_CATEGORY_KEYGUARD)
                })
                page(Look(dpi = 160), { it.searchReturn = SearchReturn(query, 0, "") }, ::ready, ::show) { nodes ->
                    assertTrue("$widget 1 home 1 lockscreen: ${nodes().labels()}", "On for 1 of 2 widgets" in nodes().labels())
                }
                AppWidgetManager.getInstance(app).updateAppWidgetOptions(8, Bundle().apply {
                    putInt(AppWidgetManager.OPTION_APPWIDGET_HOST_CATEGORY, AppWidgetProviderInfo.WIDGET_CATEGORY_HOME_SCREEN)
                })
                page(Look(dpi = 160), { it.searchReturn = SearchReturn(query, 0, "") }, ::ready, ::show) { nodes ->
                    assertTrue("$widget 2 of 2: ${nodes().labels()}", "On for 2 of 2 widgets" in nodes().labels())
                }
            }
        } finally { clearWidgets(app) }
    }

    /** Every fact stands on a line of its own, one below the other. */
    // Each fact on a line of its own, in one text or in several.
    private fun List<String>.apart(vararg facts: String) = java.util.Collections.indexOfSubList(flatMap { it.split('\n') }, facts.toList()) >= 0

    @Test fun factsBreakDottedStatesAcrossListPaneAndResults() {
        val app = Terp.here
        app.settings.all = Settings.All(welcomed = true, nearEars = true, speaks = false)
        // 840 dp / 130 % two-pane Settings list: wrapped dotted states split onto separate lines.
        page(Look(840, 1000, 160, 1.3f), { it.access = true; it.microphone = true; it.notices = true },
            show = { ui -> PagesView(ui) { if (it.page == Page.Thinking) ThinkingPage(ui) else SettingsPage(ui) } }) { nodes ->
            val labels = nodes().labels()
            assertTrue("brain split in 840 pane: $labels", labels.apart("No brain", "Short requests still work"))
            assertTrue("voice split in 840 pane: $labels", labels.apart("Your voice stays on this phone", "Answers in writing"))
            assertTrue("short bubble stays one line: $labels", "Right side · Medium" in labels)
        }
        // 412 dp / 200 % disconnected notice: "Accessibility on · Not connected" splits cleanly.
        val key = Secure.ENABLED_ACCESSIBILITY_SERVICES
        Secure.putString(app.contentResolver, key, ComponentName(app, Hands::class.java).flattenToString())
        try {
            page(Look(412, 915, 160, 2f), { it.access = false; it.microphone = true; it.notices = true }) { nodes ->
                val labels = nodes().labels()
                assertTrue("notice title split: $labels", labels.apart("Accessibility on", "Not connected"))
                assertFalse("no mid-fact dot left: $labels", "Accessibility on · Not connected" in labels)
            }
        } finally { Secure.putString(app.contentResolver, key, null) }
        // Narrow search results: dotted value splits cleanly.
        page(Look(280, 653, 160, 2f, bold = true), { it.access = true; it.microphone = true; it.notices = true; it.searchReturn = SearchReturn("bank", 0, "") },
            show = { ui -> SettingsSearch(ui, "bank", {}, emptyMap(), 2, 2) {} }) { nodes ->
            val labels = nodes().labels()
            assertTrue("search result split: $labels", labels.apart("2 apps added by you", "Keep TerpPilot out of banking apps"))
        }
    }

    @Test fun searchValuesTellTruthAcrossStates() {
        val app = Terp.here
        val reading = app.getString(R.string.settings_reading)
        fun ready(nodes: List<SemanticsNode>) = nodes.labels().let { reading !in it }
        val audio = app.getSystemService(AudioManager::class.java)
        val permissions = shadowOf(app as android.app.Application)
        ShadowSpeechRecognizer.setIsOnDeviceRecognitionAvailable(true)
        try {
            // Muted microphone: Microphone off even with permission granted.
            permissions.grantPermissions(android.Manifest.permission.RECORD_AUDIO)
            audio.isMicrophoneMute = true
            app.settings.all = Settings.All(welcomed = true, nearEars = true, speaks = false)
            page(Look(dpi = 160), { it.access = true; it.microphone = true; it.notices = true; it.searchReturn = SearchReturn("speech", 0, "") }, ::ready) { nodes ->
                val labels = nodes().labels()
                assertTrue("muted speech destination: $labels", "Microphone off · On this phone" in labels || labels.apart("Microphone off", "On this phone"))
                assertTrue("muted voice hearing: $labels", "Microphone off · Answers in writing" in labels || labels.apart("Microphone off", "Answers in writing"))
            }
            audio.isMicrophoneMute = false

            // Missing Claude key: Claude, Claude key, and Screen pictures all reflect the missing key.
            app.javaClass.getDeclaredField("keys").apply { isAccessible = true }.set(app, object : terp.core.Keys {
                override fun get(name: String): String? = null
                override fun set(name: String, key: String?) = Unit
            })
            app.settings.all = Settings.All(welcomed = true, brain = Settings.BrainKind.ANTHROPIC, model = "claude-sonnet-5-6", sees = true, pictures = true)
            page(Look(dpi = 160), { it.access = true; it.microphone = true; it.notices = true; it.searchReturn = SearchReturn("claude", 0, "") }, ::ready) { nodes ->
                val labels = nodes().labels()
                assertTrue("claude missing key: $labels", "Claude · Key missing" in labels)
                assertTrue("claude entry says Key missing: $labels", "Key missing" in labels)
                assertFalse("claude must not say On without key: $labels", "On" in labels)
            }
            page(Look(dpi = 160), { it.access = true; it.microphone = true; it.notices = true; it.searchReturn = SearchReturn("screen pictures", 0, "") }, ::ready) { nodes ->
                val labels = nodes().labels()
                assertTrue("screen pictures with missing key: $labels", "On · Key missing" in labels)
            }

            // Missing provider key: Provider with a key & Provider key both say Key missing.
            app.settings.all = Settings.All(welcomed = true, brain = Settings.BrainKind.ADDRESS, address = AddressProvider.OPENROUTER.address, model = "m1", sees = true, pictures = true)
            page(Look(dpi = 160), { it.access = true; it.microphone = true; it.notices = true; it.searchReturn = SearchReturn("provider", 0, "") }, ::ready) { nodes ->
                val labels = nodes().labels()
                assertTrue("provider missing key: $labels", "OpenRouter · Key missing" in labels && "Key missing" in labels)
            }

            // Nothing connected (with key present): Show the bubble and Screen pictures both say waiting for Accessibility.
            app.javaClass.getDeclaredField("keys").apply { isAccessible = true }.set(app, object : terp.core.Keys {
                override fun get(name: String) = "made-up"
                override fun set(name: String, key: String?) = Unit
            })
            app.settings.all = Settings.All(welcomed = true, brain = Settings.BrainKind.ANTHROPIC, model = "claude-sonnet-5-6", sees = true, pictures = true)
            page(Look(dpi = 160), { it.access = false; it.microphone = true; it.notices = true; it.searchReturn = SearchReturn("show the bubble", 0, "") }, ::ready) { nodes ->
                val labels = nodes().labels()
                assertTrue("show bubble waits: $labels", "On · Waits for Accessibility" in labels || "On\nWaits for Accessibility" in labels)
            }
            page(Look(dpi = 160), { it.access = false; it.microphone = true; it.notices = true; it.searchReturn = SearchReturn("screen pictures", 0, "") }, ::ready) { nodes ->
                val labels = nodes().labels()
                assertTrue("pictures waits for access: $labels", "On · Needs Accessibility" in labels)
            }
        } finally {
            audio.isMicrophoneMute = false
            clearWidgets(app)
        }
    }

    @Test fun noMatchesLeftKeepsTheOriginalMessage() = page(Look(dpi = 160), result("history.clear", "zzzzzz"), { nodes -> nodes.any { it.told(R.string.settings_result_gone) } }) { nodes ->
        assertTrue(nodes().any { it.told(R.string.settings_result_gone) })
    }

    @Test fun shortMessageUsesTheWidthAndClosesWithoutUndoing() {
        var undone = false
        page(Look(800, 330, 160), { it.show("A change") { undone = true } }, show = { pages ->
            PagesView(pages) { Sheet(pages, bottom = { Press("Next") {} }) { Body("First"); Body("Second"); Body("Third"); Body("Fourth") } }
        }) { nodes ->
            fun button(label: String) = nodes().single { it.layoutInfo.isPlaced && SemanticsActions.OnClick in it.config && label in listOf(it).labels() }
            val message = button("A change")
            val undo = button(Terp.here.getString(R.string.undo))
            assertTrue("short notice still capped", undo.boundsInWindow.right - message.boundsInWindow.left > 600)
            assertTrue("dismiss height", message.size.height >= 48)
            val next = button("Next")
            assertTrue("overlapping Next", next.boundsInWindow.bottom <= message.boundsInWindow.top)
            message.config[SemanticsActions.OnClick].action!!()
            assertNull(ui.note)
            assertFalse(undone)
        }
    }

    @Test fun whatIsOffHasItsOwnName() = page(Look(dpi = 160), { it.access = false; it.microphone = true; it.notices = true }) { nodes ->
        val labels = nodes().labels()
        assertTrue("$labels", "Accessibility is off" in labels && "Waits for Accessibility" in labels)
        assertTrue("Always asks · No private apps added" in labels && "None added" in labels)
        ui.look { it.copy(showBubble = false) }
        Stage.settle(true)
        assertTrue("Hidden" in nodes().labels() && "Waits for Accessibility" !in nodes().labels())
        ui.look { Choices.All() }
    }

    @Test fun aSavedListeningServerCountsWhileTheMicrophoneIsOff() {
        Terp.here.settings.all = terp.core.Settings.All(welcomed = true, nearEars = false, earsAddress = "https://speech.example.com")
        val expected = arrayOf("Microphone off", "Speech would go to " + addressLabel("speech.example.com").replace("\u200B", ""))
        for (search in listOf(false, true)) page(Look(dpi = 160), {
            it.access = true; it.microphone = false; it.notices = true
            if (search) result("leaves.requests", "leaves")(it)
        }) { nodes ->
            assertTrue(nodes().labels().toString(), nodes().labels().apart(*expected))
            if (!search) {
                val row = nodes().single { it.told(R.string.settings_leaves_requests) && SemanticsActions.OnClick in it.config }
                assertTrue("row height", row.size.height >= 48)
                fun top(id: Int) = nodes().single { Terp.here.getString(id) in listOf(it).labels() }.positionInRoot.y
                assertTrue("before optional repair", row.positionInRoot.y < top(R.string.settings_mic_title))
                assertTrue("before groups", row.positionInRoot.y < top(R.string.settings_does))
                row.config[SemanticsActions.OnClick].action!!()
                assertEquals(Page.Leaves, ui.place.page)
            }
        }
    }

    @Test fun strongContrastPausesTheWallpaperAndKeepsTheChoice() {
        for (forced in listOf(false, true)) {
            page(Look(dpi = 160), { it.look { all -> all.copy(strong = !forced, wallpaper = true) } }, show = { Appearance(it, it.app.look.view.collectAsState().value, true, forced) }) { nodes ->
                fun switch(name: Int) = nodes().single { SemanticsProperties.ToggleableState in it.config && it.told(name) }
                val wallpaper = switch(R.string.look_wallpaper)
                assertTrue(SemanticsProperties.Disabled in wallpaper.config && wallpaper.told(R.string.look_wallpaper_paused))
                assertEquals(ToggleableState.Off, wallpaper.config[SemanticsProperties.ToggleableState])
                assertTrue(Terp.here.look.all.wallpaper)
                if (forced) return@page
                switch(R.string.look_contrast).config[SemanticsActions.OnClick].action!!()
                Stage.settle(true)
                assertEquals(ToggleableState.On, switch(R.string.look_wallpaper).config[SemanticsProperties.ToggleableState])
            }
            Terp.here.look.change { Choices.All() }
        }
    }

    @Test fun missingSpeechLeadsToTheOtherWays() = page(Look(dpi = 160), {}, show = { ui -> if (ui.place.page == Page.Settings) Languages(ui, SpeechPacks(Pack.UNAVAILABLE), {}, {}) }) { nodes ->
        nodes().single { it.told(R.string.look_other_ways) && SemanticsActions.OnClick in it.config }.config[SemanticsActions.OnClick].action!!()
        assertEquals(Page.Voice, ui.place.page)
    }

    @Test fun theSearchKeyKeepsTheWords() = page(Look(dpi = 160), result("bubble.tuck", "bubble")) { nodes ->
        nodes().field().config[SemanticsActions.OnClick].action!!()
        Stage.settle()
        assertEquals(true, nodes().field().config[SemanticsProperties.Focused])
        nodes().field().config[SemanticsActions.OnImeAction].action!!()
        Stage.settle()
        assertEquals("bubble", nodes().field().words())
        assertEquals(false, nodes().field().config[SemanticsProperties.Focused])
    }

    @Test fun searchSharesTheTitleRowOnlyWhenBothFit() {
        for (look in listOf(Look(dpi = 160), Look(280, 653, 160, 2f), Look(800, 330, 160, 2f, "de"))) page(look, {}) { nodes ->
            val search = Terp.here.getString(R.string.settings_search)
            val row = nodes().single { node -> node.config.getOrNull(SemanticsProperties.Text)?.any { it.text == search } == true }
            val title = nodes().single { node -> node.config.getOrNull(SemanticsProperties.Text)?.any { it.text == Terp.here.getString(R.string.settings) } == true }
            assertTrue(row.size.height >= 56)
            if (look.height == 330) {
                assertTrue(row.boundsInWindow.left >= title.boundsInWindow.right + 24)
                assertTrue(row.boundsInWindow.top < title.boundsInWindow.bottom)
                assertEquals(400, row.size.width)
            } else {
                assertTrue(row.boundsInWindow.top >= title.boundsInWindow.bottom)
                assertTrue(row.size.width >= minOf(look.width, 600) * .7f)
            }
        }
    }

    @Test fun theWindowHasTheChosenThemeBeforeTheFirstPage() {
        for (theme in listOf(Choices.Theme.DARK, Choices.Theme.LIGHT)) for (strong in listOf(false, true)) {
            val dark = theme == Choices.Theme.DARK
            Stage.set(Look(dark = !dark))
            Terp.here.look.change { it.copy(theme = theme, strong = strong) }
            // Only created: nothing has been drawn yet.
            val control = Robolectric.buildActivity(MainActivity::class.java, Intent()).create()
            try {
                val window = control.get().window
                val t = (if (dark) Tones.night else Tones.day).let { if (strong) Tones.strong(it) else it }
                assertEquals(t.canvas.toArgb(), (window.decorView.background as ColorDrawable).color)
                val light = APPEARANCE_LIGHT_STATUS_BARS or APPEARANCE_LIGHT_NAVIGATION_BARS
                assertEquals(if (dark) 0 else light, window.insetsController!!.systemBarsAppearance and light)
            } finally {
                control.destroy()
                Terp.here.look.change { Choices.All() }
            }
        }
    }

    @Test fun lessMovementCountsAtOnce() {
        Stage.set(Look(dpi = 160))
        Stage.clock()
        val control = Robolectric.buildActivity(ComponentActivity::class.java).setup()
        val resolver = control.get().contentResolver
        fun scale(to: Float) {
            Global.putFloat(resolver, Global.ANIMATOR_DURATION_SCALE, to)
            resolver.notifyChange(Global.getUriFor(Global.ANIMATOR_DURATION_SCALE), null)
            Stage.settle()
        }
        try {
            var quiet: Boolean? = null
            control.get().setContent { quiet = still() }
            Stage.settle()
            assertEquals(true, quiet)
            scale(1f); assertEquals(false, quiet)
            scale(0f); assertEquals(true, quiet)
        } finally {
            Global.putFloat(resolver, Global.ANIMATOR_DURATION_SCALE, 0f)
            control.pause().stop().destroy()
        }
    }
}
