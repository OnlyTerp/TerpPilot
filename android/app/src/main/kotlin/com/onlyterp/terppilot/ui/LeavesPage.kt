package com.onlyterp.terppilot.ui

import android.content.ClipData
import android.content.ClipboardManager
import android.os.Build
import androidx.annotation.DrawableRes
import androidx.annotation.StringRes
import androidx.compose.foundation.background
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.foundation.layout.*
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.R.drawable as D
import com.onlyterp.terppilot.R.plurals as P
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.*
import androidx.compose.ui.platform.LocalContext
import com.onlyterp.terppilot.Microphone
import com.onlyterp.terppilot.data.SafeKeys
import com.onlyterp.terppilot.voice.canHear
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import com.onlyterp.terppilot.spoken
import terp.core.Settings
import terp.core.Settings.BrainKind.*
import terp.core.brains.AddressBrain
import terp.core.brains.AddressProvider
import java.net.URI

/** [address] is the full server address, when known. */
internal data class Recipient(val host: String = "", @StringRes val name: Int = 0, val plain: Boolean = false, val address: String = "",
    val destination: String = if (name != 0) name.toString() else host.lowercase()) {
    @Composable fun label(available: Dp? = null) = if (name != 0) words(name) else addressText(host, available, inline = true)
}

/** One of the four things that can leave, and the setting that decides it. */
internal data class Outgoing(@StringRes val subject: Int, @DrawableRes val sign: Int, val to: Recipient?, @StringRes val answer: Int,
    @StringRes val change: Int, val page: Page, val ring: String = "", val details: List<Int> = emptyList(),
    val after: Recipient? = null, val router: Boolean = false) {
    val target get() = to ?: after
    val trigger get() = when {
        subject == S.leaves_screen -> if (router) S.leaves_picture_router else S.leaves_with_request
        router -> S.leaves_via_router
        subject == S.leaves_voice -> S.leaves_listening_to
        manual -> S.leaves_manual
        subject == S.leaves_answers -> S.leaves_reading_to
        else -> S.leaves_yes
    }
    val manual get() = S.leaves_read_asked in details
}

internal data class PrivacyLines(val ways: List<Outgoing>, val saves: Boolean,
    @StringRes val memory: Int, val brain: Recipient?, @StringRes val pictures: Int, val days: Int,
    val check: Recipient?, val mutedServer: Recipient?, val keyless: Boolean = false, val muted: Boolean = false) {
    val recipients = ways.mapNotNull { it.to }.distinctBy { it.destination }
    val nothing get() = recipients.isEmpty() && check == null && mutedServer == null
    val waits get() = ways.any { it.after != null }
    val groups get() = ways.groupBy {
        when {
            it.to != null -> S.leaves_now
            it.after != null -> S.leaves_after
            first == null && !waits -> S.leaves_local
            else -> S.leaves_nothing
        }
    }
    /** For one line in Settings: the first thing that leaves, by the same facts as the page. */
    val first get() = ways.firstOrNull { it.to != null }
}

/** What a request brings along, one thing after the other. */
private val gets = listOf(S.leaves_gets_words, S.leaves_gets_screen, S.leaves_gets_steps, S.leaves_gets_notes, S.leaves_gets_phone)

// Never show user info or a query. A server in the house is still another recipient.
private fun server(address: String): Recipient? {
    if (address.isBlank() || AddressBrain.wrong(address) != null) return null
    val uri = URI(address.trim())
    return Recipient(host = uri.host, plain = uri.scheme.equals("http", true), address = address.trim())
}

/** [noKey]: a provider is chosen and its key is not there. Then a request stops before anything is sent. [able]: something here turns speech into text. */
internal fun privacyLines(choice: Settings.All, connected: Boolean, microphone: Boolean, api: Int, noKey: Boolean = false, muted: Boolean = false, able: Boolean = true): PrivacyLines = with(choice) {
    val provider = if (brain == ADDRESS) AddressProvider.at(address) else null
    val model = when (brain) {
        NONE -> null
        CHATGPT -> Recipient(name = S.plan_name, address = AddressProvider.OPENAI.address, destination = "api.openai.com")
        ANTHROPIC -> Recipient(name = S.leaves_anthropic, address = anthropic, destination = "api.anthropic.com")
        ADDRESS -> if (this.model.isBlank()) null else provider?.let { Recipient(host = it.title, address = it.address, destination = hostOf(it.address)) } ?: server(address)
    }
    val keyless = noKey && model != null
    val active = model.takeIf { connected && !keyless }
    val capture = api >= 34 && pictures
    val waiting = model.takeIf { !connected && !keyless }
    val forPictures = capture && brain != CHATGPT && (brain == ANTHROPIC || sees)
    val shares = forPictures && active != null
    val hears = microphone && !muted && able && (!nearEars || api >= 31)
    val hearing = when {
        !hears || nearEars -> null
        earsAddress.isBlank() -> Recipient(name = S.leaves_android)
        else -> server(earsAddress)
    }
    // "Read it aloud" on an answer uses this server even while answers are not read out by themselves.
    val voice = server(voiceAddress)
    fun way(subject: Int, sign: Int, to: Recipient?, off: Boolean, change: Int, page: Page, ring: String = "", after: Recipient? = null, details: MutableList<Int>.() -> Unit = {}) =
        Outgoing(subject, sign, to, if (to != null) S.leaves_yes else if (off) S.leaves_off else S.leaves_nothing, change, page, ring, buildList(details), after,
            provider == AddressProvider.OPENROUTER && (subject == S.leaves_requests || subject == S.leaves_screen))
    val asks = choice.brainPage.takeIf { keyless }
    val ways = listOf(
        way(S.leaves_requests, D.s_brain, active, false, if (asks != null) S.brain_enter else S.leaves_change_requests, asks ?: Page.Thinking, asks?.keyField.orEmpty(), waiting) {
            when {
                brain == NONE || keyless -> Unit
                model == null -> add(if (this@with.model.isBlank()) S.leaves_no_model else S.leaves_no_address)
                else -> {
                    addAll(gets)
                    add(S.leaves_never)
                    if (brain == ANTHROPIC || provider != null) add(S.leaves_key)
                    if (provider == AddressProvider.OPENROUTER) add(S.leaves_router)
                    if (model.plain) add(S.leaves_http)
                    if (brain == ADDRESS && provider == null) add(if (keyAllowed(address)) S.leaves_server_key else S.leaves_network)
                }
            }
        },
        way(S.leaves_screen, D.s_picture, active.takeIf { shares }, !capture, S.leaves_change_screen, Page.Thinking, if (model == null) "" else "thinking.pictures", waiting.takeIf { forPictures }) {
            if (forPictures && (active != null || waiting != null)) {
                add(S.leaves_photo)
                if (model?.plain == true) add(S.leaves_http)
            }
        },
        way(S.leaves_voice, D.s_mic, hearing, !hears || !nearEars, S.leaves_change_voice, if (microphone) Page.Voice else Page.Permissions,
            if (!microphone) "permissions.microphone" else if (nearEars) "voice.local" else "voice.destination") {
            when {
                !hears -> Unit
                nearEars -> if (api >= 33 && connected) add(S.leaves_hints)
                hearing == null -> add(S.leaves_no_address)
                else -> {
                    add(if (earsAddress.isBlank()) S.leaves_android_speech else S.leaves_recording_language)
                    if (handsFree) add(S.chat_details)
                    if (hearing.plain) add(S.leaves_http)
                }
            }
        },
        way(S.leaves_answers, D.s_speaker, voice, !speaks, S.leaves_change_answers, Page.Voice, if (voice != null && !speaks) "voice.server" else "voice.answers") {
            if (voice != null) {
                add(if (speaks) S.leaves_read else S.leaves_read_asked)
                if (voice.plain) add(S.leaves_http)
            } else if (speaks && voiceAddress.isNotBlank()) add(S.leaves_no_address)
        })
    val second = choice.paired()
    val extra = if (second != null && model != null && !keyless) {
        val recipient = if (second.chatGpt) Recipient(name = S.plan_name, address = AddressProvider.OPENAI.address,
            destination = "api.openai.com")
        else if (second.address.isNotEmpty()) requireNotNull(server(second.address)) else model
        listOf(way(S.second_title, D.s_brain, recipient.takeIf { connected }, false, S.leaves_change_requests,
            Page.Thinking, "thinking.second", recipient.takeUnless { connected }) {
            add(if (second.chatGpt) S.second_cloud_info else S.second_local_info)
            addAll(gets)
            if (recipient.plain) add(S.leaves_http)
        })
    } else emptyList()
    val memory = when {
        model == null || keyless -> S.leaves_later
        !connected -> S.leaves_notes_off
        else -> S.leaves_notes_on
    }
    val state = when {
        api < 34 -> S.leaves_needs_14
        !pictures -> S.leaves_off
        !connected -> S.leaves_picture_wait
        shares -> S.leaves_on
        else -> S.leaves_gallery_only
    }
    val mutedServer = if (!hears && !nearEars) server(earsAddress) else null
    // A screenshot that was asked for needs no switch.
    PrivacyLines(ways + extra, api >= 34, memory, model, state, historyDays, if (keyless) null else model ?: server(address), mutedServer, keyless, microphone && muted)
}

@Composable internal fun Pages.privacy(noKey: Boolean = lacksKey()): PrivacyLines =
    muted().let { muted -> remember(settings, access, microphone, muted, noKey, refresh) { privacyLines(settings, access, microphone, Build.VERSION.SDK_INT, noKey, muted, canHear(app, settings)) } }

/** Whether Android's own switch closes the microphone to every app. */
@Composable internal fun Pages.muted(): Boolean {
    val context = LocalContext.current
    val turns by Microphone.changed.collectAsState()
    return remember(refresh, decided, microphone, turns) { microphone && Microphone.shut(context) }
}

@Composable internal fun LeavesPage(ui: Pages) {
    val lines = ui.privacy()
    // Choosing No brain can leave a key even without a server address.
    val keys = ui.app.keys as? SafeKeys
    val saved = if (lines.check != null || keys == null) false else key(ui.refresh) {
        produceState<Boolean?>(null) { value = withContext(Dispatchers.IO) { keys.hasSavedKey() } }.value
    }
    PrivacySheet(ui, lines, saved)
}

@Composable internal fun PrivacySheet(ui: Pages, lines: PrivacyLines, saved: Boolean? = false,
    expanded: MutableState<Int> = rememberSaveable { mutableIntStateOf(0) }) = Sheet(ui, words(S.leaves_title), gap = 12.dp) {
    val groups = lines.groups
    for (title in listOf(S.leaves_now, S.leaves_after, S.leaves_nothing, S.leaves_local)) {
        val ways = groups[title] ?: continue
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Group(words(title))
            Rows(*ways.map<Outgoing, @Composable () -> Unit> { way -> {
                val open = expanded.value == way.subject
                OutgoingLine(ui, way, lines, open) { expanded.value = if (open) 0 else way.subject }
            } }.toTypedArray())
        }
    }
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Group(words(S.leaves_other))
        val check = lines.check
        if (check != null) Body(words(if (check.plain && !keyAllowed(check.address)) S.leaves_check_server else S.leaves_check_key, check.label()))
        else if (saved == true) Body(words(S.leaves_check))
        Body(words(S.leaves_other_apps))
        if (lines.saves) Body(words(S.leaves_gallery))
    }
    Rows({ Line(words(S.leaves_private_apps), words(S.lists_privacy), D.s_lock) { ui.open(Page.Private) } },
        { Line(words(S.leaves_bubble), words(S.leaves_hide), D.s_hide) { ui.open(Page.HideIn) } },
        { Line(words(S.leaves_history), if (lines.days == 0) words(S.leaves_off) else pluralStringResource(P.leaves_kept, lines.days, lines.days),
            D.s_history) { ui.open(Page.Storage) } })
}

@Composable private fun OutgoingLine(ui: Pages, way: Outgoing, lines: PrivacyLines, open: Boolean, change: () -> Unit) {
    val subject = words(way.subject)
    val state = words(if (open) S.look_expanded else S.look_collapsed)
    val row = if (way.subject == S.leaves_requests) Modifier.found(ui, "leaves.requests") else Modifier
    val target = way.target
    val voice = way.subject == S.leaves_voice
    val screen = way.subject == S.leaves_screen
    Fold(subject, open, change, row.semantics { stateDescription = state }, way.sign, below = {
        BoxWithConstraints {
            val answer = when {
                // The arrow in front of an address takes room too.
                target != null -> words(way.trigger, target.label(maxWidth - longest("→\u00A0", Type.button)))
                voice && lines.mutedServer != null -> words(S.leaves_mic_off, lines.mutedServer.label(maxWidth))
                voice && way.page == Page.Permissions -> words(S.settings_mic_off)
                way.answer == S.leaves_off -> words(S.leaves_off)
                way.subject == S.leaves_requests && lines.keyless -> words(S.leaves_permission_action, lines.brain?.label(maxWidth).orEmpty(), words(S.brain_missing))
                screen && lines.keyless -> words(S.brain_missing)
                way.subject == S.leaves_requests -> words(way.details.firstOrNull() ?: S.brain_none)
                screen -> words(if (lines.brain == null) S.brain_none else S.brain_blind)
                else -> words(way.answer)
            }
            val style = if (target != null) Type.button else Type.body
            Text(if (target != null) pointed(answer, style) else facts(answer), style = style, color = if (target != null) tones.ink else tones.second)
        }
        if (voice && lines.muted) Body(words(S.settings_blocked))
    }) {
        Column(Modifier.padding(horizontal = 16.dp).padding(bottom = 16.dp), Arrangement.spacedBy(8.dp)) {
            val address = (target ?: lines.mutedServer.takeIf { voice } ?: lines.brain.takeIf { lines.keyless && way.subject == S.leaves_requests })?.address.orEmpty()
            if (address.isNotEmpty()) WholeAddress(ui, address, subject)
            for (line in way.details) {
                if (line in gets) Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FirstLine(Type.body) { Spacer(Modifier.size(4.dp).background(tones.second, CircleShape)) }
                    Body(words(line))
                } else Body(words(line), color = if (line == S.leaves_http) tones.ask else tones.second)
            }
            Press(words(way.change), modifier = Modifier.fillMaxWidth(), high = 48.dp) { ui.open(way.page); ui.ring = way.ring }
        }
    }
}

@Composable private fun WholeAddress(ui: Pages, address: String, subject: String) {
    @Composable fun Copy() = RoundPress(D.s_copy, words(S.lists_app_detail, words(S.leaves_copy), subject)) { ui.copyAddress(address) }
    BoxWithConstraints(Modifier.fillMaxWidth()) {
        if (longest(addressLabel(address), Type.body) + 56.dp <= maxWidth) Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Marked(address, words(S.brain_address), Modifier.weight(1f).padding(vertical = 12.dp), color = tones.ink)
            Copy()
        } else Column {
            Marked(address, words(S.brain_address), color = tones.ink)
            Copy()
        }
    }
}

internal fun Pages.copyAddress(address: String) {
    app.getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("TerpPilot", address))
    // Android 13 and later say it themselves.
    if (Build.VERSION.SDK_INT < 33) show(app.spoken().getString(S.leaves_copied))
}
