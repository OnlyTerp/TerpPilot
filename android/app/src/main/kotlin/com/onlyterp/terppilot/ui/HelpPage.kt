package com.onlyterp.terppilot.ui

import android.accessibilityservice.AccessibilityServiceInfo
import android.app.LocaleManager
import android.app.NotificationManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.LocaleList
import android.provider.Settings
import android.text.BidiFormatter
import android.view.accessibility.AccessibilityManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.LocalActivity
import androidx.compose.foundation.layout.*
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringArrayResource
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.withResumed
import com.onlyterp.terppilot.BuildConfig
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.data.SafeKeys
import com.onlyterp.terppilot.voice.voiceFile
import com.onlyterp.terppilot.widgets.Widgets
import com.onlyterp.terppilot.widgets.choices
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.R.array as A
import com.onlyterp.terppilot.R.drawable as D
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.withContext
import terp.core.Closed
import terp.core.History
import terp.core.Look
import terp.core.Store
import terp.core.Settings.BrainKind
import terp.core.Status

@Composable internal fun HelpPage(ui: Pages) {
    if (ui.place.what == "delete") DeleteEverything(ui)
    else HelpLinks(ui)
}

@Composable private fun HelpLinks(ui: Pages) = Sheet(ui, words(S.look_help)) {
    val context = LocalContext.current
    val unavailable = words(S.look_github_failed)
    Rows({
        Line(words(if (ui.settings.welcomed) S.look_setup else S.look_continue), sign = D.s_look_replay, modifier = Modifier.found(ui, "help.setup")) { ui.open(Page.Setup) }
    }, {
        Line(words(S.look_install), sign = D.s_download, modifier = Modifier.found(ui, "help.install")) { ui.open(Page.Installing) }
    }, {
        Line(words(S.look_new_version), words(S.look_github), D.s_search, modifier = Modifier.found(ui, "help.update")) {
            try { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://github.com/OnlyTerp/TerpPilot/releases"))) }
            catch (_: RuntimeException) { ui.show(unavailable, failed = true) }
        }
    }, {
        Line(words(S.look_sayings), sign = D.s_look_speech, modifier = Modifier.found(ui, "help.sayings")) { ui.open(Page.Sayings) }
    }, {
        Line(words(S.look_leaves), sign = D.s_out, modifier = Modifier.found(ui, "help.leaves")) { ui.open(Page.Leaves) }
    }, {
        Line(words(S.look_report), words(S.look_review), D.s_help, modifier = Modifier.found(ui, "help.report")) { ui.open(Page.Report) }
    })
    var returning by rememberSaveable { mutableStateOf(false) }
    val delete = landing()
    LaunchedEffect(Unit) {
        if (returning) { delete.take(); returning = false }
    }
    Rows({ Line(words(S.look_delete_all), sign = D.s_bin, modifier = Modifier.found(ui, "help.delete").then(delete.here)) {
        if (!ui.writing) { returning = true; ui.open(Page.Help, "delete") }
    } })
    BoxWithConstraints(Modifier.fillMaxWidth()) { Text(facts(words(S.look_version, BuildConfig.VERSION_NAME)), Modifier.fillMaxWidth(), style = Type.body, color = tones.second, textAlign = TextAlign.Center) }
}

/** Stop at the first failure. Nothing can drop a private app until all other stores are clear. */
internal fun eraseSaved(store: Store, keys: () -> Unit, preferences: () -> Unit) = synchronized(store) {
    store.delete("history")
    store.delete("notes")
    store.delete("routines")
    keys()
    store.delete("settings")
    store.delete(voiceFile)
    store.delete(catalogFile)
    preferences()
    store.delete("look")
    store.delete(Closed.DRAFT)
    store.delete("closed")
}

private fun Terp.erase() = eraseSaved(store, { SafeKeys(this).clear() }) {
    session.bubbleDraft.value = ""
    session.bubbleBefore = emptyList()
    Hands.live?.forget()
    unfinished.seen()
    for (name in listOf("bubble", "permission_requests"))
        check(getSharedPreferences(name, Context.MODE_PRIVATE).edit().clear().commit())
    // Android says only once that the tile was added.
    val tile = choices.getBoolean("tile", false)
    check(choices.edit().clear().apply { if (tile) putBoolean("tile", true) }.commit())
    Widgets.changed()
    look.change { Look.All() }
    if (Build.VERSION.SDK_INT >= 33) getSystemService(LocaleManager::class.java).applicationLocales = LocaleList.getEmptyLocaleList()
}

internal data class Deletion(val done: Boolean, val menusChanged: Boolean)

/** Only the activity still on screen can put setup in place of the old trail. */
private fun Rotation.delete(app: Terp) {
    if (deletion != null) return
    deletion = viewModelScope.async {
        val menus = app.look.all.menus
        val done = withContext(Dispatchers.IO) {
            try {
                app.reset()
                app.erase()
                app.lastAnswer.value = null
                true
            } catch (_: Exception) { false } finally { app.reset() }
        }
        // Clear even while Android has no activity ready to show setup.
        if (done) clear()
        Deletion(done, menus != app.look.all.menus)
    }
}

@Composable private fun DeleteEverything(ui: Pages) {
    val activity = LocalActivity.current as ComponentActivity
    val rotation = rotation()
    var failed by rememberSaveable { mutableStateOf(false) }
    val deletion = rotation.deletion
    val deleted = words(S.look_deleted)
    if (deletion != null) {
        SideEffect { ui.deleting(true) }
        LaunchedEffect(deletion) {
            val result = deletion.await()
            activity.lifecycle.withResumed {
                ui.deleting(false)
                if (result.done) { ui.startAgain(); ui.show(deleted) } else failed = true
                rotation.deletion = null
                if (result.menusChanged && Build.VERSION.SDK_INT < 33) activity.recreate()
            }
        }
        Sheet(ui, words(S.look_delete_all)) { Body(words(S.look_deleting), Modifier.semantics { liveRegion = LiveRegionMode.Polite }) }
        return
    }
    Sheet(ui, words(S.look_delete_all)) {
        Card {
            Body(words(S.look_delete_list), color = tones.ink)
            // Who turned it off should know that a fresh start turns it on.
            if (ui.settings.historyDays == 0) Body(words(S.look_delete_history), color = tones.ink)
            Body(words(S.look_delete_warning))
        }
        if (failed) Box(Modifier.semantics { liveRegion = LiveRegionMode.Polite }) {
            Notice(words(S.look_delete_failed), words(S.look_delete_some), failed = true)
        }
        Group(words(S.look_delete_question))
        Column(verticalArrangement = Arrangement.spacedBy(24.dp)) {
            Press(words(S.look_keep), enabled = !ui.writing) { ui.back() }
            Press(words(if (ui.writing) S.look_deleting else S.look_delete), Kind.ASK, sign = D.s_bin, busy = ui.writing) {
                if (ui.writing) return@Press
                failed = false
                ui.deleting(true)
                rotation.delete(ui.app)
            }
        }
    }
}

@Composable internal fun InstallingPage(ui: Pages, initial: Int = 0) {
    val context = LocalContext.current
    val help = words(S.look_app_info_help)
    var opened by rememberSaveable { mutableIntStateOf(initial) }
    fun issue(name: Int, help: Int): @Composable () -> Unit = { Answer(words(name), words(help), opened == name) { opened = if (opened == name) 0 else name } }
    Sheet(ui, words(S.look_install)) {
        Body(words(S.look_installed, BuildConfig.VERSION_NAME))
        Group(words(S.look_update))
        val unavailable = words(S.look_github_failed)
        Card {
            Body(words(S.setup_update_file), color = tones.ink)
            Press(words(S.look_new_version), high = 48.dp) {
                try { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://github.com/OnlyTerp/TerpPilot/releases"))) }
                catch (_: RuntimeException) { ui.show(unavailable, failed = true) }
            }
        }
        Group(words(S.look_blocked))
        Rows(issue(S.setup_install_source, S.setup_install_source_help), issue(S.setup_install_play, S.setup_install_play_help),
            issue(S.setup_install_galaxy, S.setup_install_galaxy_help), signs = false)
        Body(words(S.look_samsung))
        if (Build.VERSION.SDK_INT >= 33) {
            Group(words(S.look_access))
            Card {
                Body(words(S.look_restricted), color = tones.ink)
                Body(words(S.look_restricted_help))
                Body(words(S.look_after))
                Press(words(S.look_app_info), high = 48.dp) {
                    try { context.startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", context.packageName, null))) }
                    catch (_: RuntimeException) { ui.show(help, failed = true) }
                }
            }
        }
    }
}

private val groups = listOf(
    S.look_group_screen to A.look_say_screen,
    S.look_group_apps to A.look_say_apps,
    S.look_group_sound to A.look_say_sound,
    S.look_group_media to A.look_say_media,
    S.look_group_phone to A.look_say_phone,
    S.look_group_clock to A.look_say_clock,
    S.look_group_search to A.look_say_search,
    S.look_group_writing to A.look_say_writing,
    S.look_group_settings to A.look_say_settings,
)

/** Before Android 14 a picture would show every other app as well. Only English understands it without a brain. */
private const val SHOT = "Take a screenshot"

/** These only open an app. No translation has them, because only English understands them without a brain. */
private val onlyOpens = mapOf("Take a photo" to S.look_camera_note, "Open stopwatch" to S.look_clock_note)

@Composable private fun Saying(ui: Pages, text: String) {
    val shown = BidiFormatter.getInstance(LocalConfiguration.current.locales[0]).unicodeWrap(text)
    Line(shown, does = words(S.home_put), end = { Sign(D.s_put) }) { ui.open(Page.Home, text) }
}

@Composable internal fun SayingsPage(ui: Pages, initial: Int = 0) = Sheet(ui, words(S.look_sayings)) {
    Body(words(S.look_examples))
    Column(Modifier.found(ui, "sayings.stop"), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Group(words(S.look_stop_title))
        Body(words(S.look_stop_help))
        Rows({ Saying(ui, words(S.look_stop)) }, signs = false)
    }
    // A translation only lists what TerpPilot understands without a brain in that language.
    val basics = stringArrayResource(A.look_say_basics)
    if (basics.isNotEmpty()) Group(words(S.look_group_basics))
    if (basics.isNotEmpty()) Rows(*basics.map { @Composable { Saying(ui, it) } }.toTypedArray(), signs = false)
    val more = groups.map { (title, examples) -> title to stringArrayResource(examples).filterNot { Build.VERSION.SDK_INT < 34 && it == SHOT } }.filter { it.second.isNotEmpty() }
    if (more.isEmpty()) return@Sheet
    Group(words(S.look_more))
    Body(words(S.look_apps_needed))
    var open by rememberSaveable { mutableIntStateOf(initial) }
    Rows(*more.map { (title, examples) ->
        @Composable {
            val expanded = open == title
            val state = words(if (expanded) S.look_expanded else S.look_collapsed)
            Line(words(title), modifier = Modifier.semantics { stateDescription = state }, end = { Sign(D.s_down, size = 20.dp, modifier = Modifier.rotate(if (expanded) 180f else 0f)) }) {
                open = if (expanded) 0 else title
            }
            if (expanded) Column(Modifier.padding(start = 16.dp)) {
                for (text in examples) Saying(ui, text)
                for (note in examples.mapNotNull(onlyOpens::get)) Body(words(note), Modifier.padding(start = 16.dp, end = 16.dp, top = 4.dp, bottom = 16.dp))
            }
        }
    }.toTypedArray(), signs = false)
}

internal data class Report(val version: String, val android: String, val brand: String, val model: String, val access: Boolean, val mic: Boolean,
    val notifications: Boolean, val write: Boolean, val quiet: Boolean, val brain: BrainKind, val codes: List<Status>) {
    /** Exactly this text goes into the share sheet. No user-entered text or error messages. */
    fun text(format: String, on: String, off: String, none: String, server: String, claude: String): String {
        fun state(has: Boolean) = if (has) on else off
        val kind = when (brain) { BrainKind.NONE -> none; BrainKind.CHATGPT -> "ChatGPT"; BrainKind.ADDRESS -> server; BrainKind.ANTHROPIC -> claude }
        return format.format(version, android, brand, model, state(access), state(mic), state(notifications), state(write), state(quiet),
            kind, codes.joinToString { it.name }.ifEmpty { none })
    }
}

internal fun troubleCodes(history: List<History.Entry>) = history.asSequence().map { it.status }
    .filter { it == Status.ERROR || it == Status.FAIL || it == Status.UNPROVEN }.take(5).toList()

@Composable internal fun ReportPage(ui: Pages) {
    val context = LocalContext.current
    val failed = words(S.look_share_failed)
    val codes by produceState<List<Status>?>(null, ui.refresh) {
        value = withContext(Dispatchers.IO) { troubleCodes(ui.app.history.all) }
    }
    val report = remember(codes, ui.refresh, ui.decided, ui.access, ui.microphone, ui.notices, ui.settings.brain) {
        codes?.let {
            val enabled = ui.access || context.getSystemService(AccessibilityManager::class.java)
                .getEnabledAccessibilityServiceList(AccessibilityServiceInfo.FEEDBACK_ALL_MASK).any { service ->
                    val info = service.resolveInfo.serviceInfo
                    info.packageName == context.packageName && info.name == Hands::class.java.name
                }
            Report(BuildConfig.VERSION_NAME, Build.VERSION.RELEASE, Build.BRAND, Build.MODEL, enabled, ui.microphone, ui.notices,
                Settings.System.canWrite(context), context.getSystemService(NotificationManager::class.java).isNotificationPolicyAccessGranted, ui.settings.brain, it)
        }
    }
    Sheet(ui, words(S.look_report)) {
        Body(words(S.look_review))
        Group(words(S.look_report_title))
        if (report == null) Body(words(S.look_report_loading), Modifier.semantics { liveRegion = LiveRegionMode.Polite })
        else {
            val text = report.text(words(S.look_report_text), words(S.on), words(S.off), words(S.look_none), words(S.look_server), words(S.look_claude))
            // What is sent has every fact on one line. Here a line that is too long is divided behind its name.
            Card { BoxWithConstraints { Body(facts(text), Modifier.semantics { liveRegion = LiveRegionMode.Polite }, tones.ink) } }
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Press(words(S.look_share), Kind.MAIN, sign = D.s_share) {
                    val send = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text)
                    try { context.startActivity(Intent.createChooser(send, null)) }
                    catch (_: RuntimeException) { ui.show(failed, failed = true) }
                }
                Press(words(S.cancel)) { ui.back() }
            }
        }
    }
}
