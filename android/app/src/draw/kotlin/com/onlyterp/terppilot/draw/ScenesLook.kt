package com.onlyterp.terppilot.draw

import androidx.compose.material3.LocalContentColor
import androidx.compose.runtime.*
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.kit.Dressed
import com.onlyterp.terppilot.kit.tones
import com.onlyterp.terppilot.ui.*
import com.onlyterp.terppilot.voice.Pack
import com.onlyterp.terppilot.voice.SpeechPacks
import terp.core.History
import terp.core.Look as Style
import terp.core.Settings
import terp.core.Status

private val speaking = Settings.All(welcomed = true, language = "de")

@Composable private fun Example(page: Page, what: String = "", show: @Composable (Pages) -> Unit) {
    val app = Terp.here
    val scope = rememberCoroutineScope()
    val ui = remember { Pages(app, mutableStateOf(listOf(Place(page, what).toString())), scope) }
    Dressed(app.look.all) {
        CompositionLocalProvider(LocalContentColor provides tones.ink) {
            PagesView(ui) { if (it.page == Page.Settings) SettingsPage(ui) else show(ui) }
        }
    }
}

@Composable private fun Language(state: Pack) = Example(Page.Language, "speak") { Languages(it, SpeechPacks(state), {}, {}) }

internal val lookScenes = listOf(
    Scene("LookTheme", Page.Appearance, alone = { Example(Page.Appearance) { Appearance(it, Style.All(), true, false) } }),
    Scene("LookWallpaper", Page.Appearance, look = Style.All(wallpaper = true), alone = { Example(Page.Appearance) { Appearance(it, it.app.look.all, true, false, widgets = true) } }),
    Scene("LookStrong", Page.Appearance, look = Style.All(strong = true), alone = { Example(Page.Appearance) { Appearance(it, it.app.look.all, true, true) } }),
    Scene("LookPaused", Page.Appearance, look = Style.All(strong = true, wallpaper = true), alone = { Example(Page.Appearance) { Appearance(it, it.app.look.all, true, false) } }),
    Scene("LookOlder", Page.Appearance, alone = { Example(Page.Appearance) { Appearance(it, it.app.look.all, false, false) } }),
    Scene("LookLanguage", Page.Language, settings = speaking, alone = { Example(Page.Language) { Languages(it, SpeechPacks(Pack.DOWNLOAD), {}, {}) } }),
    Scene("LookDownload", Page.Language, settings = speaking, alone = { Language(Pack.DOWNLOAD) }),
    Scene("LookSpoken", Page.Language, alone = { Language(Pack.READY) }),
    Scene("LookChecking", Page.Language, alone = { Language(Pack.CHECKING) }),
    Scene("LookScheduled", Page.Language, settings = speaking, alone = { Language(Pack.SCHEDULED) }),
    Scene("LookPending", Page.Language, settings = speaking, alone = { Language(Pack.PENDING) }),
    Scene("LookSpeechSettings", Page.Language, settings = speaking, alone = { Language(Pack.SETTINGS) }),
    Scene("LookSpeechFailed", Page.Language, settings = speaking, alone = { Language(Pack.FAILED) }),
    Scene("LookNoSpeech", Page.Language, settings = speaking, alone = { Language(Pack.UNAVAILABLE) }),
    Scene("LookMenus", Page.Language, what = "menus"),
    Scene("LookHelp", Page.Help),
    Scene("LookDelete", Page.Help, what = "delete"),
    Scene("LookDeleteNoHistory", Page.Help, what = "delete", settings = Settings.All(welcomed = true, historyDays = 0)),
    Scene("LookContinue", Page.Help, settings = Settings.All(), alone = { Example(Page.Help) { HelpPage(it) } }),
    Scene("LookSayings", Page.Sayings),
    Scene("LookSayingsApps", Page.Sayings, alone = { Example(Page.Sayings) { SayingsPage(it, R.string.look_group_apps) } }),
    Scene("LookSayingsClock", Page.Sayings, alone = { Example(Page.Sayings) { SayingsPage(it, R.string.look_group_clock) } }),
    Scene("LookInstall", Page.Installing),
    Scene("LookReport", Page.Report, settings = speaking.copy(brain = Settings.BrainKind.ADDRESS, address = "https://example.com"), fill = {
        history.add(History.Entry(System.currentTimeMillis(), "Ask Priya", Status.FAIL, "Private", listOf("Tom"), "Mia"))
    }),
    Scene("LookEmptyReport", Page.Report, connected = false, microphone = false),
)
