package com.onlyterp.terppilot.draw

import android.app.NotificationChannel
import android.app.NotificationManager
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProviderInfo
import android.content.ComponentName
import android.os.Bundle
import android.provider.Settings.Secure
import androidx.compose.runtime.*
import androidx.compose.ui.res.stringResource
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.kit.Dressed
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.ui.*
import com.onlyterp.terppilot.widgets.*
import org.robolectric.Shadows.shadowOf
import terp.core.Closed
import terp.core.Look as Choices
import terp.core.Routines
import terp.core.Settings

private val writing = Settings.All(welcomed = true, speaks = false)
private val places = Choices.All(fade = 20, hidden = setOf("example.camera", "example.maps"))
private val examples = listOf("Camera", "Maps", "Calculator", "Calendar", "Clock", "Files", "Diary").map { BubbleApp(it, "example." + it.lowercase(), locked = it == "Diary") }

private fun Terp.saved() {
    closed.add(Closed.Shut("Diary", "example.diary"))
    closed.add(Closed.Shut("Notebook", "example.notebook"))
    routines.save(Routines.Routine("Morning check", listOf("Check the battery", "What time is it?")))
    routines.save(Routines.Routine("Bedtime", listOf("Set an alarm for seven", "Mute the phone")))
    notes.add("I park on level 3")
    notes.add("My favourite colour is green")
    notes.add("I take the train on Fridays")
}

@Composable private fun Sample(page: Page, content: @Composable (Pages) -> Unit) {
    val scope = rememberCoroutineScope()
    val ui = remember { Pages(Terp.here, mutableStateOf(listOf(Place(page).toString())), scope) }
    Dressed(ui.app.look.all) { content(ui) }
}

@Composable private fun Search(query: String) = Sample(Page.Settings) { SettingsSearch(it, query, {}, emptyMap(), 2, 2) {} }
/** Back from a result. The word is the one that the app uses in this language. */
@Composable private fun Returned(id: String) = Sample(Page.Settings) { ui ->
    val word = stringResource(R.string.settings_bubble_preview)
    LaunchedEffect(ui) {
        ui.openResult(settingsIndex.single { it.id == id }, word, 1200)
        ui.back()
    }
    SettingsPage(ui)
}
@Composable private fun Apps(apps: List<BubbleApp>? = null, failed: Boolean = false) = Sample(Page.HideIn) { HideList(it, apps, failed, true) {} }

private val remote = writing.copy(brain = Settings.BrainKind.ANTHROPIC, nearEars = false, earsAddress = "https://speech.example.com", voiceAddress = "https://voice.example.com")

/** Use the real values in both the list and search. Restore the simulated phone before drawing another scene. */
@Composable private fun StatusList(typing: Boolean = false, disconnected: Boolean = false, blocked: Boolean = false, search: String? = null, undo: Boolean = false) = Sample(Page.Settings) { ui ->
    val app = ui.app
    val channel = "listening"
    val manager = app.getSystemService(NotificationManager::class.java)
    val key = Secure.ENABLED_ACCESSIBILITY_SERVICES
    remember(ui) {
        ui.access = !disconnected
        ui.microphone = !typing
        ui.notices = true
        if (typing) ui.requests.edit().putBoolean(PREFERS, true).commit()
        if (disconnected) Secure.putString(app.contentResolver, key, ComponentName(app, Hands::class.java).flattenToString())
        if (blocked) manager.createNotificationChannel(NotificationChannel(channel, channel, NotificationManager.IMPORTANCE_NONE))
        if (search != null) ui.searchReturn = SearchReturn(search, 0, "")
        if (undo) ui.show(app.getString(R.string.brain_pictures_off)) {}
        true
    }
    DisposableEffect(ui) {
        onDispose {
            if (typing) ui.requests.edit().remove(PREFERS).commit()
            if (disconnected) Secure.putString(app.contentResolver, key, null)
            if (blocked) manager.deleteNotificationChannel(channel)
        }
    }
    PagesView(ui) { if (it.page == Page.Thinking) ThinkingPage(ui) else SettingsPage(ui) }
}

@Composable private fun WidgetCopies(search: Boolean, pick: Boolean = false) = Sample(if (search) Page.Settings else Page.WidgetPrivacy) { ui ->
    val app = ui.app
    val query = stringResource(R.string.settings_widgets_answers)
    remember(ui) {
        val manager = AppWidgetManager.getInstance(app)
        val home = AppWidgetProviderInfo.WIDGET_CATEGORY_HOME_SCREEN
        for (id in listOf(7, 8)) {
            shadowOf(manager).addBoundWidget(id, AppWidgetProviderInfo().apply {
                provider = app.component(Widget.Status)
                widgetCategory = home or AppWidgetProviderInfo.WIDGET_CATEGORY_NOT_KEYGUARD
            })
            manager.updateAppWidgetOptions(id, Bundle().apply { putInt(AppWidgetManager.OPTION_APPWIDGET_HOST_CATEGORY, home) })
        }
        app.disclose(Widget.Status, 7, true)
        ui.access = true; ui.microphone = true; ui.notices = true
        if (search) ui.searchReturn = SearchReturn(query, 0, "")
        true
    }
    DisposableEffect(ui) {
        onDispose {
            val shadow = shadowOf(AppWidgetManager.getInstance(app))
            shadow.javaClass.getDeclaredField("widgetInfos").apply { isAccessible = true }.let { (it.get(shadow) as MutableMap<*, *>).clear() }
            app.choices.edit().clear().commit()
            app.look.change { it.copy(answers = false, names = false) }
        }
    }
    if (search) PagesView(ui) { if (it.page == Page.Thinking) ThinkingPage(ui) else SettingsPage(ui) }
    else WidgetPrivacyPage(ui, if (pick) "Status/pick" else "Status/7")
}

internal val settingsScenes = listOf(
    Scene("SettingsFindWidgets", Page.Settings, settings = writing, alone = { WidgetCopies(search = true) }),
    Scene("SettingsWidgetPick", Page.WidgetPrivacy, settings = writing, alone = { WidgetCopies(search = false, pick = true) }),
    Scene("SettingsWidgetOne", Page.WidgetPrivacy, settings = writing, alone = { WidgetCopies(search = false, pick = false) }),
    Scene("SettingsFindNoKey", Page.Settings, settings = writing.copy(brain = Settings.BrainKind.ANTHROPIC, sees = true, pictures = true), fill = noKey, alone = { StatusList(search = "Claude") }),
    Scene("SettingsTypist", Page.Settings, microphone = false, settings = writing.copy(speaks = true), alone = { StatusList(typing = true) }),
    Scene("SettingsTypistQuiet", Page.Settings, microphone = false, settings = writing, alone = { StatusList(typing = true) }),
    Scene("SettingsDisconnected", Page.Settings, connected = false, alone = { StatusList(disconnected = true) }),
    Scene("SettingsListeningBlocked", Page.Settings, alone = { StatusList(blocked = true) }),
    Scene("SettingsBoth", Page.Settings, connected = false, alone = { StatusList(disconnected = true, blocked = true) }),
    Scene("SettingsFindBlocked", Page.Settings, connected = false, alone = { StatusList(disconnected = true, blocked = true, search = "blocked") }),
    Scene("SettingsUndo", Page.Settings, settings = writing.copy(brain = Settings.BrainKind.ANTHROPIC, sees = true), alone = { StatusList(undo = true) }),
    Scene("SettingsFindMicOff", Page.Settings, settings = remote, microphone = false, alone = { StatusList(typing = true, search = "leaves") }),
    Scene("SettingsRoutes", Page.Settings, settings = remote),
    Scene("SettingsFindRoutes", Page.Settings, settings = remote, connected = false, alone = { StatusList(disconnected = true, search = "leaves") }),
    Scene("SettingsReadAloud", Page.Settings, settings = writing.copy(voiceAddress = remote.voiceAddress)),

    Scene("SettingsMic", Page.Settings, microphone = false, settings = writing, fill = { saved() }),
    Scene("SettingsMicServer", Page.Settings, microphone = false, settings = writing.copy(nearEars = false, earsAddress = remote.earsAddress)),
    Scene("SettingsReady", Page.Settings, settings = writing, fill = { saved() }),
    Scene("SettingsOff", Page.Settings, connected = false, settings = writing.copy(historyDays = 0, nearEars = false, language = "de")),
    Scene("SettingsWaits", Page.Settings, connected = false, settings = writing.copy(brain = Settings.BrainKind.ANTHROPIC, language = "de"), fill = { saved() }),
    Scene("SettingsClaude", Page.Settings, settings = writing.copy(brain = Settings.BrainKind.ANTHROPIC, speaks = true), fill = { saved() }),
    Scene("SettingsNoKey", Page.Settings, settings = writing.copy(brain = Settings.BrainKind.ANTHROPIC), fill = noKey),
    Scene("SettingsDamaged", Page.Settings, fill = { for (file in listOf("notes", "routines", "closed")) store.write(file, "broken") }),
    Scene("SettingsBank", Page.Settings, alone = { Search("bank") }),
    Scene("SettingsReturned", Page.Settings, alone = { Returned("bubble.hour") }),
    Scene("SettingsReturnedGone", Page.Settings, alone = { Returned("history.clear") }),
    Scene("SettingsEnglish", Page.Settings, alone = { Search("bubble") }),
    Scene("SettingsMatched", Page.Bubble, look = places, alone = {
        Sample(Page.Bubble) { ui ->
            LaunchedEffect(ui) { ui.ring = "bubble.tuck" }
            BubblePage(ui)
        }
    }),
    Scene("SettingsSuggestions", Page.Settings, alone = { Search("") }),
    Scene("SettingsMiss", Page.Settings, alone = { Search("xyz") }),
    Scene("SettingsBubble", Page.Bubble, look = places, settings = writing, fill = { saved() }),
    Scene("SettingsHidden", Page.Settings, look = places.copy(showBubble = false), settings = writing),
    Scene("SettingsBubbleOff", Page.Bubble, look = places.copy(showBubble = false), settings = writing),
    Scene("SettingsSolid", Page.Bubble, look = places.copy(strong = true, size = Choices.Size.LARGE, tuck = true, right = false, away = System.currentTimeMillis() + 3600000L)),
    Scene("SettingsHide", Page.HideIn, look = places, alone = { Apps(examples) }),
    Scene("SettingsLoading", Page.HideIn, alone = { Apps() }),
    Scene("SettingsEmpty", Page.HideIn, alone = { Apps(emptyList()) }),
    Scene("SettingsBroken", Page.HideIn, alone = { Apps(failed = true) }),
    Scene("SettingsPrivateDamage", Page.HideIn, fill = { store.write("closed", "broken") }),
    Scene("SettingsAsking", Page.Asking, fill = { saved() }),
    Scene("SettingsAskingNew", Page.Asking),
)
