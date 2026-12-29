package com.onlyterp.terppilot.ui

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.pluralStringResource as count
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.R.drawable as D
import com.onlyterp.terppilot.R.plurals as P
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

import android.Manifest
import android.content.Intent
import android.content.res.Configuration
import android.net.Uri
import android.os.Build
import android.speech.SpeechRecognizer
import androidx.activity.compose.BackHandler
import androidx.activity.compose.LocalActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalResources
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.core.content.edit
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.withStyle
import com.onlyterp.terppilot.BuildConfig
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.spoken
import com.onlyterp.terppilot.widgets.Widget
import com.onlyterp.terppilot.widgets.WidgetDisclosure
import com.onlyterp.terppilot.widgets.Widgets
import com.onlyterp.terppilot.widgets.ids
import com.onlyterp.terppilot.widgets.widgetDisclosure
import terp.core.Look
import terp.core.Settings.BrainKind.*
import terp.core.addressKey
import terp.core.brains.AddressBrain
import terp.core.brains.AddressProvider
import java.util.Locale

private data class Counts(
    val privateApps: Int,
    val routines: Int,
    val notes: Int,
    val widgets: List<String>,
    val statusWidgets: WidgetDisclosure = WidgetDisclosure(emptyList(), 0),
    val routinesWidgets: WidgetDisclosure = WidgetDisclosure(emptyList(), 0),
    val claudeKey: Boolean = false,
    val providerKey: Boolean = false,
    val serverKey: Boolean = false,
)

private fun counts(app: Terp, settings: terp.core.Settings.All): Counts {
    val spoken = app.spoken()
    val widgets = runCatching {
        Widget.entries.flatMap { widget -> List(app.ids(widget).size) { spoken.getString(widget.title) } }
    }.getOrDefault(emptyList())
    fun hasKey(slot: String) = runCatching { !app.keys.get(slot).isNullOrBlank() }.getOrDefault(false)
    val provider = AddressProvider.at(settings.address)
    val validAddress = settings.address.isNotBlank() && AddressBrain.wrong(settings.address) == null
    return Counts(
        privateCount(app.closed),
        if (app.routines.damaged) -1 else app.routines.all.size,
        if (app.notes.damaged) -1 else app.notes.all.size,
        widgets,
        app.widgetDisclosure(Widget.Status),
        app.widgetDisclosure(Widget.Routines),
        hasKey("anthropic"),
        provider != null && hasKey(settings.addressKey()),
        provider == null && validAddress && hasKey(settings.addressKey()),
    )
}

@Composable internal fun SettingsPage(ui: Pages) {
    val scroll = rememberScrollState()
    var searching by rotating("search") { mutableStateOf(false) }
    val look by ui.app.look.view.collectAsState()
    val widgetRevision by Widgets.revision.collectAsState()
    val context = LocalContext.current
    val counts by produceState<Counts?>(null, ui.refresh, ui.decided, widgetRevision, look, ui.settings) {
        value = withContext(Dispatchers.IO) { counts(ui.app, ui.settings) }
    }
    val muted = ui.muted()
    val local = remember(ui.refresh) { Build.VERSION.SDK_INT >= 31 && runCatching { SpeechRecognizer.isOnDeviceRecognitionAvailable(context) }.getOrDefault(false) }
    val rows = ui.permissionRows(LocalActivity.current ?: return)
    val typing = ui.prefersTyping()
    val repairs = repairsFor(rows, muted, typing, ui.place.what)
    val noKey = ui.lacksKey()
    val values = summaries(ui, look, counts, muted, local, typing, rows, repairs, noKey)
    val care = setOfNotNull(
        "thinking.now".takeIf { noKey },
        "leaves.requests".takeIf { noKey },
        "voice.hearing".takeIf { !typing && (!ui.microphone || muted || ui.settings.nearEars && !local) },
        "permissions.access".takeIf { repairs.isNotEmpty() },
        "help.setup".takeIf { !ui.settings.welcomed || look.step != 0 }
    )
    val broken = setOfNotNull(
        "asking.rules".takeIf { counts?.privateApps == -1 },
        "memory.notes".takeIf { counts?.notes == -1 },
        "routines.list".takeIf { counts?.routines == -1 }
    )
    val backToSearch = ui.searchReturn.takeIf { ui.place.page == Page.Settings }
    val back = returnToButton(searching || backToSearch != null)
    if (searching || backToSearch != null) {
        var query by rotating("query") { mutableStateOf(backToSearch?.query.orEmpty()) }
        SettingsSearch(ui, query, { query = it; searching = true; ui.searchReturn = null }, values, counts?.privateApps, look.hidden.size, backToSearch) {
            searching = false
            ui.searchReturn = null
        }
    } else BoxWithConstraints(Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal))) {
        val short = LocalConfiguration.current.screenHeightDp < 480
        val menu = LocalMenu.current
        val title = words(S.settings)
        val search = words(S.settings_search)
        @Composable fun SearchButton(modifier: Modifier) {
            Row(modifier.clip(searchShape).background(tones.panel).border(1.dp, tones.edge, searchShape)
                .then(back).keyFrame(searchShape).clickable(role = Role.Button) { searching = true }.heightIn(min = 56.dp).padding(horizontal = 16.dp, vertical = 12.dp),
                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                if (!large) Sign(D.s_search)
                Body(search)
            }
        }
        val ruler = rememberTextMeasurer()
        val together = if (short) with(LocalDensity.current) {
            val room = minOf(720.dp, maxWidth) - edge() * 2
            val label = ruler.measure(title, Type.page, softWrap = false).size.width.toDp()
            val field = ruler.measure(search, Type.body, softWrap = false).size.width.toDp() + if (large) 32.dp else if (roomy) 68.dp else 74.dp
            // Measured to the pixel, the title could lose its last letter to a rounding.
            (room - label - 26.dp - if (menu) 60.dp else 0.dp).coerceAtMost(400.dp).takeIf { it >= field }
        } else null
        Sheet(ui, title, scroll = scroll, end = {
            if (together != null) { Spacer(Modifier.width(24.dp)); SearchButton(Modifier.width(together)) }
            else if (menu) RoundPress(D.s_search, search, back.padding(start = 12.dp), fill = tones.panel, edge = tones.edge) { searching = true }
        }) {
            if (together == null && !menu) SearchButton(Modifier.fillMaxWidth())
            val urgent = repairs.firstOrNull()?.grant == Grant.Access
            val selected = if (LocalPane.current == Pane.LIST) generateSequence(ui.place.page) { it.up }.firstOrNull { it.up == Page.Settings } ?: Page.Thinking else null
            // Beside the page of permissions itself the same repair would stand there twice.
            val repair = selected != Page.Permissions
            if (urgent && repair) Repair(ui, repairs, muted)
            @Composable fun SettingRow(item: Setting) {
                val row = if (item.page == selected) Modifier.clip(cardShape).background(tones.chosen).border(if (tones.strong) 3.dp else 2.dp, tones.green, cardShape).semantics { this.selected = true } else Modifier
                Line(words(item.name), values[item.id], item.sign, item.id in care, modifier = row, broken = item.id in broken, valueGap = if (item.page == Page.Leaves) 4.dp else 0.dp) { ui.open(item.page) }
            }
            val leaves = settingsIndex.first { it.page == Page.Leaves }
            Rows({
                Line(words(S.access_name), words(S.access_hint), D.s_lock, broken = counts?.privateApps == -1) {
                    ui.open(Page.Private)
                }
            }, { SettingRow(leaves) })
            if (!urgent && repair) Repair(ui, repairs, muted)
            for ((name, group) in listOf(S.settings_does to 0..5, S.settings_looks to 6..7, S.settings_data to 8..11, S.settings_help to 12..12)) {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Group(words(name))
                    Rows(*settingsIndex.slice(group).filterNot { it == leaves }.map { item -> @Composable { SettingRow(item) } }.toTypedArray())
                }
            }
        }
    }
}

@Composable internal fun Pages.prefersTyping() = remember(refresh, microphone) { !microphone && requests.getBoolean(PREFERS, false) }

/** Keep optional permissions out of the alert. A chosen input method needs no repair. */
internal fun repairsFor(rows: List<PermissionRow>, muted: Boolean, typing: Boolean, last: String) = rows.filter {
    when (it.grant) {
        Grant.Mic -> !typing && (muted || it.route != null)
        Grant.Access, Grant.Notices -> it.route != null
        else -> false
    }
}.sortedWith(compareBy({ it.grant != Grant.Access }, { it.grant.id != last }))

@Composable private fun PermissionRow.problem() = when (grant) {
    Grant.Access -> words(if (state == S.leaves_unconnected) S.settings_disconnected else S.settings_access_off)
    Grant.Notices -> when {
        route != Route.Channel -> words(S.settings_notifications_off)
        listening -> words(S.settings_listening_blocked)
        else -> words(S.leaves_permission_action, words(S.leaves_notifications), now())
    }
    else -> words(S.settings_mic_off)
}

@Composable private fun Repair(ui: Pages, repairs: List<PermissionRow>, muted: Boolean) {
    val repair = repairs.firstOrNull() ?: return
    val context = LocalContext.current
    val noSettings = words(S.no_settings)
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {
        ui.microphone = it
        ui.requests.edit { putBoolean(Manifest.permission.RECORD_AUDIO, !it); putBoolean(PREFERS, false) }
        ui.refresh++
    }
    when {
        repair.grant == Grant.Mic -> Card(gap = 8.dp) {
            Text(words(S.settings_mic_title), style = Type.row, color = tones.ink)
            Body(words(if (muted) S.settings_blocked else S.settings_type))
            val settings = repair.route == Route.App
            if (!muted) Press(words(if (settings) S.settings_open_settings else S.settings_turn_on), modifier = Modifier.fillMaxWidth(), high = 48.dp) {
                try {
                    if (settings) context.startActivity(Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", context.packageName, null)))
                    else { ui.aside(); permission.launch(Manifest.permission.RECORD_AUDIO) }
                } catch (_: RuntimeException) { ui.show(noSettings, failed = true) }
            }
        }
        else -> {
            val one = repair.grant == Grant.Notices && repair.route == Route.Channel && !repair.listening     // questions or answers alone
            val title = if (one) words(S.settings_notifications_some) else if (repair.grant == Grant.Access && repair.state == S.leaves_off) words(S.settings_access_title) else repair.problem()
            val more = repairs.drop(1).firstOrNull { it.grant == Grant.Notices || it.grant == Grant.Access }
            val hint = more?.problem() ?: if (one) repair.now() else words(if (repair.grant == Grant.Access) S.settings_access_text else S.leaves_notice_hint)
            Notice(title, hint, words(S.settings_permissions_button)) {
                if (!ui.writing) { ui.open(Page.Permissions); ui.ring = repair.grant.id }
            }
        }
    }
}

/** The person's own server that listens. It is set up even while the microphone is off: once that is on, speech goes there. */
internal fun savedEars(settings: terp.core.Settings.All) = settings.earsAddress.takeIf { !settings.nearEars && it.isNotBlank() && AddressBrain.wrong(it) == null }?.let(::hostOf)

/** A blank in front of a new line counts for the width of the text. */
private val spaced = Regex(" ?\n")

@Composable private fun PrivacyLines.summary(ears: String?): String {
    val pane = if (LocalPane.current == Pane.LIST) 360.dp else minOf(LocalConfiguration.current.screenWidthDp.dp, broad())
    val row = (pane - edge() * 2 - if (large) 32.dp else if (roomy) 104.dp else 118.dp).coerceAtLeast(1.dp)
    val model = brain?.let {
        val name = if (it.name == S.leaves_anthropic) words(S.claude) else it.label(row)
        if (keyless) words(S.leaves_permission_action, name, words(S.brain_missing)) else words(if (waits) S.settings_waits else S.settings_sent, name)
    }
    val speech = if (ears != null) words(S.settings_speech_off, addressText(ears, row, inline = true))
        else ways.first { it.subject == S.leaves_voice }.to?.let { words(S.settings_speech_to, it.label(row)) }
    val reading = ways.first { it.subject == S.leaves_answers }
    val answers = reading.to?.let {
        val room = if (reading.manual) (row - 28.dp).coerceAtLeast(1.dp) else row
        words(if (reading.manual) S.settings_manual else S.settings_answers_to, it.label(room))
    }
    return listOfNotNull(model, speech, answers).joinToString("\n") { it.pointed().replace(spaced, WITHIN.toString()) }.ifEmpty { words(S.settings_nothing) }
}

@Composable private fun summaries(ui: Pages, look: Look.All, lists: Counts?, muted: Boolean, local: Boolean, typing: Boolean,
    rows: List<PermissionRow>, repairs: List<PermissionRow>, noKey: Boolean): Map<String, String> {
    val s = ui.settings
    val locale = LocalConfiguration.current.locales[0]
    val menu = locale.getDisplayLanguage(locale).replaceFirstChar { it.titlecase(locale) }
    val speech = if (s.language.isEmpty()) menu else Locale.forLanguageTag(s.language).getDisplayLanguage(locale).replaceFirstChar { it.titlecase(locale) }
    val on = words(S.on)
    val off = words(S.off)
    fun state(enabled: Boolean) = if (enabled) on else off
    val provider = AddressProvider.at(s.address)?.title
    // An address stays saved after another brain was chosen. Only the one in use has a model.
    val own = s.brain == ADDRESS && provider == null
    val used = provider.takeIf { s.brain == ADDRESS }
    val size = bubbleSize(look.size)
    val away = bubbleAway(look.away)
    val reading = words(S.settings_reading)
    val appCount = lists?.privateApps
    val voice = words(when {
        typing -> if (s.speaks) S.settings_type_loud else S.settings_type_writing
        !ui.microphone || muted -> if (s.speaks) S.settings_mic_loud else S.settings_mic_writing
        s.nearEars && !local -> S.settings_missing_speech
        s.nearEars -> if (s.speaks) S.settings_local_loud else S.settings_local_writing
        else -> if (s.speaks) S.settings_online_loud else S.settings_online_writing
    })
    val history = if (s.historyDays == 0) off else count(P.settings_days, s.historyDays, s.historyDays)
    val theme = words(when (look.theme) { Look.Theme.PHONE -> S.settings_phone; Look.Theme.LIGHT -> S.settings_light; Look.Theme.DARK -> S.settings_dark })
    val model = s.model.takeUnless { terp.core.containsSecret(it) }.orEmpty()
    val brain = if (s.brain == CHATGPT && noKey) words(S.plan_failed)
    else if (noKey) words(S.leaves_permission_action, provider.takeIf { s.brain == ADDRESS } ?: words(S.claude), words(S.brain_missing))
    else when (s.brain) {
        NONE -> words(S.settings_no_brain)
        CHATGPT -> words(S.settings_model, words(S.plan_name), model)
        ANTHROPIC -> words(if (s.pictures && Build.VERSION.SDK_INT >= 34) S.settings_claude_on else S.settings_claude_off)
        ADDRESS -> {
            val name = provider ?: words(S.settings_server)
            if (model.isBlank()) name else words(S.settings_model, name, model)
        }
    }
    val missing = repairs.map { it.problem() }.joinToString("\n").ifEmpty { words(if (typing) S.settings_mic_off else S.settings_all_set) }
    val permissions = rows.groupBy { it.grant.id }.mapValues { (_, matches) ->
        val row = matches.first()
        when {
            row.route == Route.Channel -> matches.map { it.problem() }.joinToString("\n")
            row.state == S.leaves_unconnected -> row.problem()
            row.grant == Grant.Mic && muted -> off
            else -> words(row.state)
        }
    }
    val none = words(S.settings_none)
    val damaged = words(S.settings_unreadable)
    val server = words(S.settings_server_name)
    val unsaved = words(S.settings_not_set)
    val destination = when {
        s.nearEars -> words(if (local) S.settings_on_phone else S.settings_missing_speech)
        savedEars(s) != null -> words(S.settings_server_voice)
        else -> words(S.settings_phone_voice)
    }
    val pictures = when {
        Build.VERSION.SDK_INT < 34 -> words(S.settings_pictures_old)
        s.brain == NONE -> words(S.brain_first)
        s.brain != ANTHROPIC && !s.sees -> words(S.brain_blind)
        !s.pictures -> off
        noKey -> words(S.leaves_permission_action, on, words(S.brain_missing))
        !ui.access -> words(S.leaves_picture_wait)
        else -> on
    }
    @Composable fun widgetState(disclosure: WidgetDisclosure?) = when {
        disclosure == null -> reading
        disclosure.total == 0 -> words(S.settings_widget_none)
        disclosure.total == 1 -> state(disclosure.shown == 1)
        disclosure.shown == 0 -> words(S.settings_widget_all_off)
        else -> count(P.settings_widget_shown, disclosure.total, disclosure.shown, disclosure.total)
    }
    return mapOf(
        "thinking.now" to brain, "voice.hearing" to voice,
        "bubble.preview" to when {
            !look.showBubble -> words(S.settings_bubble_hidden)
            !ui.access -> words(S.settings_bubble_waits)
            away -> words(S.settings_hidden)
            else -> words(if (look.right) S.settings_right_side else S.settings_left_side, size)
        },
        "bubble.show" to when {
            !look.showBubble -> off
            !ui.access -> words(S.leaves_permission_action, on, words(S.settings_bubble_waits))
            else -> on
        },
        "asking.rules" to when (appCount) { null -> reading; -1 -> words(S.settings_private_damaged); 0 -> words(S.settings_always_asks); else -> count(P.settings_always, appCount, appCount).replace(Regex("""(?<=\p{Nd}) """), "\u00A0") },
        "routines.list" to when (val n = lists?.routines) { null -> reading; -1 -> damaged; 0 -> none; else -> count(P.settings_routines, n, n) },
        "appearance.theme" to theme, "language.menus" to if (menu == speech) menu else words(S.settings_speaks, menu, speech),
        "widgets.overview" to when (val n = lists?.widgets?.size) {
            null -> reading; 0 -> words(S.settings_no_widgets); 1 -> words(S.settings_placed, lists.widgets.first()); else -> count(P.settings_widget_count, n, n)
        },
        "memory.notes" to when (val n = lists?.notes) { null -> reading; -1 -> damaged; 0 -> words(S.settings_nothing_yet); else -> count(P.settings_notes, n, n) },
        "storage.keep" to history,
        "leaves.requests" to ui.privacy(noKey).summary(if (!ui.microphone || muted) savedEars(s) else null),
        "permissions.access" to missing, "help.setup" to if (s.welcomed && look.step == 0) words(S.settings_setup_done, BuildConfig.VERSION_NAME) else words(S.settings_incomplete),
        "asking.private" to (appCount?.let { privateApps(it) } ?: reading),
        "bubble.hide" to hiddenApps(look.hidden.size),
        "bubble.size" to size, "bubble.side" to words(if (look.right) S.settings_right else S.settings_left),
        "bubble.fade" to if (tones.strong) words(S.settings_solid) else fadeName(look.fade), "bubble.tuck" to state(look.tuck),
        "bubble.hour" to when { !look.showBubble -> words(S.settings_show_first); away -> words(S.settings_hidden); else -> words(S.settings_off_hour) },
        "voice.answers" to state(s.speaks), "voice.sounds" to state(look.sounds),
        "voice.local" to if (s.nearEars && !local) words(S.leaves_permission_action, on, words(S.settings_missing_speech)) else state(s.nearEars),
        "voice.destination" to if (!ui.microphone || muted) words(S.leaves_permission_action, words(S.settings_mic_off), destination) else destination,
        "voice.language" to speech, "language.speech" to speech, "voice.voice" to if (s.speaks) speech else off,
        "voice.server" to if (s.voiceAddress.isBlank() || AddressBrain.wrong(s.voiceAddress) != null) none else server,
        "earsserver.address" to if (s.earsAddress.isBlank()) unsaved else server, "voiceserver.address" to if (s.voiceAddress.isBlank()) unsaved else server,
        "appearance.wallpaper" to when { Build.VERSION.SDK_INT < 31 -> words(S.settings_wallpaper_old); tones.strong -> words(S.look_wallpaper_paused); else -> state(look.wallpaper) },
        "widgets.answers" to widgetState(lists?.statusWidgets), "widgets.names" to widgetState(lists?.routinesWidgets),
        "provider.pictures" to state(used != null && s.sees),
        "appearance.contrast" to state(tones.strong), "thinking.pictures" to pictures, "thinking.none" to state(s.brain == NONE),
        "thinking.server" to state(own),
        "thinking.provider" to when { used == null -> off; noKey -> words(S.leaves_permission_action, used, words(S.brain_missing)); else -> used },
        "thinking.claude" to when { s.brain != ANTHROPIC -> off; noKey -> words(S.brain_missing); else -> on },
        "server.pictures" to state(own && s.sees),
        "server.address" to if (s.address.isBlank() || provider != null) unsaved else server,
        "server.key" to if (lists == null) reading else if (lists.serverKey) words(S.brain_saved) else unsaved,
        "server.model" to if (own && model.isNotBlank()) model else unsaved,
        "provider.provider" to (used ?: unsaved),
        "provider.key" to if (lists == null) reading else if (lists.providerKey) words(S.brain_saved) else if (used != null) words(S.brain_missing) else unsaved,
        "provider.model" to if (used != null && model.isNotBlank()) model else unsaved,
        "claude.key" to if (lists == null) reading else if (lists.claudeKey) words(S.brain_saved) else if (s.brain == ANTHROPIC) words(S.brain_missing) else unsaved,
        "claude.model" to if (s.brain == ANTHROPIC && model.isNotBlank()) model else unsaved, "history.clear" to history,
        "sayings.stop" to words(S.settings_stop_explain), "memory.forget" to when (val n = lists?.notes) {
            null -> reading; -1 -> damaged; 0 -> words(S.settings_nothing_yet); else -> count(P.settings_notes, n, n)
        }
    ) + permissions
}

@OptIn(ExperimentalLayoutApi::class)
@Composable internal fun SettingsSearch(ui: Pages, query: String, change: (String) -> Unit, values: Map<String, String>, privateApps: Int?, hidden: Int,
    returning: SearchReturn? = null, close: () -> Unit) {
    val focus = remember { FocusRequester() }
    val rowFocus = remember { FocusRequester() }
    val row = remember { BringIntoViewRequester() }
    val manager = LocalFocusManager.current
    val keyboard = LocalSoftwareKeyboardController.current
    val scroll = rememberScrollState(returning?.position ?: 0)
    val short = large && WindowInsets.isImeVisible || with(LocalDensity.current) { LocalWindowInfo.current.containerSize.height.toDp() < 480.dp }
    fun back() { keyboard?.hide(); close() }
    BackHandler { back() }
    LaunchedEffect(Unit) { if (returning == null) focus.requestFocus() }
    LaunchedEffect(query) { if (returning == null) scroll.scrollTo(0) }
    val context = LocalContext.current
    val configuration = LocalConfiguration.current
    val english = remember(context, configuration) {
        if (configuration.locales[0].language == "en") null else context.createConfigurationContext(Configuration(configuration).apply { setLocale(Locale.ENGLISH) }).resources
    }
    val resources = LocalResources.current
    val entries = remember(values, resources, configuration) { settingsIndex.map { settingResult(it, values[it.id].orEmpty(), { id -> resources.getString(id) }, english?.let { english -> { id -> english.getString(id) } }) } }
    val fillers = remember(resources, configuration) {
        searchFillers(resources.getString(S.settings_search_fillers)) +
            english?.let { searchFillers(it.getString(S.settings_search_fillers)) }.orEmpty()
    }
    val matches = remember(query, entries, fillers) { findSettings(query, entries, fillers) }
    var marked by remember(returning) { mutableStateOf(false) }
    var gone by remember(returning) { mutableStateOf(false) }
    LaunchedEffect(returning, privateApps != null) {
        if (returning != null && returning.id.isNotEmpty() && privateApps != null) {
            withFrameNanos { }
            val there = matches.any { it.setting.id == returning.id }
            scroll.scrollTo(if (there) returning.position else 0)
            // After a touch a row takes no focus by itself. TalkBack and the eye still have to find it again.
            if (there && !rowFocus.requestFocus()) {
                marked = true
                withFrameNanos { }
                rowFocus.requestFocus()
            }
            // The old place may no longer be right, such as after the phone was turned.
            if (there) { withFrameNanos { }; row.bringIntoView() }
            else {
                gone = true
                // The words are where one goes on. A field that gets the focus calls the keyboard, and nobody asked for it.
                focus.requestFocus()
                keyboard?.hide()
                withFrameNanos { }
                keyboard?.hide()
            }
        }
    }
    val bank = searchWords(query) == searchWords(words(S.settings_bank))
    Sheet(ui, scroll = scroll, gap = if (short) 4.dp else 12.dp, above = {
        val title = words(S.settings_search)
        Row(Modifier.fillMaxWidth().semantics { paneTitle = title }.padding(top = if (short) 0.dp else 8.dp, bottom = if (short) 8.dp else 12.dp), verticalAlignment = Alignment.CenterVertically) {
            RoundPress(D.s_back, words(S.back), Modifier.offset(x = (-8).dp)) { back() }
            Entry(words(S.settings_search), query, change, Modifier.weight(1f).focusRequester(focus), named = false, title = true, shape = searchShape, sign = if (large) null else D.s_search,
                keys = KeyboardOptions(imeAction = ImeAction.Search), actions = KeyboardActions(onSearch = {
                    keyboard?.hide()
                    manager.clearFocus()
                }))
            if (LocalMenu.current && LocalConfiguration.current.screenWidthDp >= 600) MenuPress(ui, false, Modifier.padding(start = 12.dp))
        }
    }) {
        when {
            query.isBlank() -> Chips {
                for (id in listOf(S.settings_bigger, S.settings_quiet, S.settings_asking_private)) {
                    val phrase = words(id)
                    Chip(phrase) { change(phrase) }
                }
            }
            matches.isEmpty() -> {
                Column(Modifier.semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }) {
                    Group(words(S.settings_no_results, query))
                    if (gone) Body(words(S.settings_result_gone))
                }
                Body(words(S.settings_try))
                Press(words(S.settings_show)) { back() }
            }
            else -> {
                val total = count(P.settings_results, matches.size, matches.size)
                Column(Modifier.semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }) {
                    if (short) Text(total, Modifier.semantics { heading() }, style = Type.small, color = tones.second) else Group(total)
                    if (gone) Body(words(S.settings_hit_changed))
                }
                val texts = matches.map { result ->
                    val item = result.setting
                    val value = when {
                        bank && item.id == "asking.private" && privateApps != null && privateApps > 0 -> count(P.settings_bank_private, privateApps, privateApps)
                        bank && item.id == "bubble.hide" && hidden > 0 -> count(P.settings_bank_hidden, hidden, hidden)
                        else -> result.explained(query)
                    }
                    val parent = settingsIndex.take(13).firstOrNull { it.page == item.page || it.page == item.page.up }
                    value to words(if (item in settingsIndex.take(13)) S.settings else parent?.name ?: item.page.title)
                }
                val beside = short && roomy && with(LocalDensity.current) { LocalWindowInfo.current.containerSize.width.toDp() >= 600.dp } && LocalPane.current != Pane.LIST
                // How wide the longest words of each result are. The signs stand in front of all of them or of none, so that the names begin on one line.
                val most = matches.mapIndexed { at, result -> maxOf(longest(result.name, Type.row), longest(texts[at].first, Type.body), if (beside) 0.dp else longest(texts[at].second, Type.small)) }.max()
                Rows(*matches.mapIndexed { at, result -> @Composable {
                    val item = result.setting
                    val (value, location) = texts[at]
                    val target = if (returning?.id == item.id) Modifier.bringIntoViewRequester(row).focusRequester(rowFocus).then(if (marked) Modifier.border(3.dp, tones.green, cardShape).focusable() else Modifier) else Modifier
                    SearchResult(result, value, query, fillers, location, beside, most, target) {
                        if (!ui.writing) {
                            val position = scroll.value
                            back()
                            ui.openResult(item, query, position)
                        }
                    }
                } }.toTypedArray())
            }
        }
    }
}

@Composable private fun SearchResult(result: SettingResult, value: String, query: String, fillers: Set<String>, location: String, beside: Boolean, most: Dp, modifier: Modifier, open: () -> Unit) {
    val fill = tones.chosen
    val literal = remember(query, fillers) {
        val raw = query.trim().split(Regex("\\s+")).filter { it.isNotEmpty() }.distinct()
        val kept = raw.filterNot { searchWords(it) in fillers }.ifEmpty { raw }
        Regex(kept.sortedByDescending { it.length }.joinToString("|") { Regex.escape(it) }, RegexOption.IGNORE_CASE)
    }
    fun marked(text: String) = buildAnnotatedString {
        var next = 0
        for (match in literal.findAll(text)) {
            append(text.substring(next, match.range.first))
            withStyle(SpanStyle(background = fill)) { append(match.value) }
            next = match.range.last + 1
        }
        append(text.substring(next))
    }
    BoxWithConstraints {
        val room = maxWidth - 32.dp
        Row(modifier.fillMaxWidth().keyFrame().clickable(role = Role.Button, onClick = open).heightIn(min = 72.dp).padding(horizontal = 16.dp, vertical = 12.dp),
        verticalAlignment = besideFirst(Type.row), horizontalArrangement = Arrangement.spacedBy(16.dp)) {
        val signed = !large && most + (if (roomy) 76 else 87).dp <= room
        val below = LocalBelow.current
        SideEffect { below?.set(result.setting.id, !signed) }
        if (signed) Sign(result.setting.sign)
        Opening(result.name, !beside, gap = 0.dp, marked = marked(result.name)) {
            if (result.setting.page == Page.Leaves && '\n' in value) Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                for (line in value.lines()) BoxWithConstraints { Text(marked(facts(line)), style = Type.body, color = tones.second) }
            } else if (value.isNotEmpty()) FactLines(value, marked = ::marked)
            // Its sign tells the page from the value above it.
            if (!beside) Row(Modifier.padding(top = 4.dp), Arrangement.spacedBy(4.dp)) {
                FirstLine(Type.small) { Sign(D.s_chevron, size = 14.dp) }
                Text(marked(location), style = Type.small, color = tones.second)
            }
        }
        if (beside) {
            Text(marked(location), Modifier.widthIn(max = 140.dp), style = Type.small, color = tones.second)
            Sign(D.s_chevron, size = 20.dp)
        }
    } }
}

@Composable private fun SettingResult.explained(query: String): String {
    val phrase = searchWords(query)
    if (phrase in searchWords(name) || phrase in searchWords(value)) return value
    val example = when (setting.id) {
        "voice.answers" -> S.settings_ask_explain
        "voice.sounds" -> S.settings_sounds_explain
        "voice.local" -> S.settings_local_explain
        "permissions.microphone" -> S.settings_voice_example
        "permissions.access" -> S.settings_permissions_example
        "bubble.preview" -> S.settings_bubble_example
        "bubble.size" -> S.settings_size_example
        "bubble.side" -> S.settings_side_help
        "bubble.hide" -> S.settings_hidden_help
        "thinking.now" -> S.settings_thinking_example
        "memory.notes" -> S.settings_memory_example
        "history.clear" -> S.settings_delete_example
        "asking.private" -> S.settings_private_help
        "appearance.theme" -> S.settings_look_example
        else -> return value
    }
    return if (value.isEmpty()) words(example) else words(S.settings_answer_change, value, words(example))
}
