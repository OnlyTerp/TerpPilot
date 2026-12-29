package com.onlyterp.terppilot.ui

import android.content.Intent
import android.provider.Settings.ACTION_VOICE_INPUT_SETTINGS
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalResources
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.voice.*
import kotlinx.coroutines.*
import terp.core.Line.Key
import terp.core.Settings
import terp.core.brains.AddressBrain
import java.util.Locale

internal data class Voices(val installed: List<Offline> = emptyList(), val preferred: String? = null, val failed: Boolean = false) {
    val chosen get() = installed.firstOrNull { it.id == preferred }
}

@Composable internal fun VoicePage(ui: Pages) {
    val choice = ui.settings
    val locale = ui.app.speechLocale(choice.language)
    var tries by remember { mutableIntStateOf(0) }
    val service = remember(locale, choice.nearEars, choice.earsAddress, ui.refresh, tries) {
        SpeechPacksOnPhone(ui.app, choice.copy(language = locale.toLanguageTag()))
    }
    var packs by remember(service) { mutableStateOf(SpeechPacks(Pack.CHECKING)) }
    DisposableEffect(service) { onDispose { service.close() } }
    LaunchedEffect(service) {
        packs = try { service.check() } catch (cancel: CancellationException) { throw cancel }
            catch (_: RuntimeException) { SpeechPacks(Pack.FAILED) }
    }
    var voices by remember(locale, ui.refresh, tries) { mutableStateOf<Voices?>(null) }
    LaunchedEffect(locale, ui.refresh, tries) {
        voices = try {
            val chosen = withContext(Dispatchers.IO) { ui.app.store.read(voiceFile) }
            Voices(offlineVoices(ui.app, locale), chosen)
        } catch (cancel: CancellationException) { throw cancel }
          catch (_: Exception) { Voices(failed = true) }
    }
    val android = packs.state == Pack.UNAVAILABLE && choice.nearEars && androidSpeech(ui)
    VoiceChoices(ui, locale, packs.state, voices, android, { packs = packs.copy(state = service.download(packs.tag) { packs = packs.copy(state = it) }) }, { tries++ })
}

@Composable private fun androidSpeech(ui: Pages) = remember(ui.refresh) {
    try { SpeechRecognizer.isRecognitionAvailable(ui.app) } catch (_: RuntimeException) { false }
}

@Composable private fun VoiceHeading(name: Int, sign: Int, modifier: Modifier = Modifier, reading: Boolean = false) {
    Row(modifier.padding(top = 8.dp), horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
        if (!large) Sign(sign)
        Text(words(name), Modifier.semantics { heading() }, style = Type.group, color = tones.ink)
        if (reading) { Spacer(Modifier.weight(1f)); Reading() }
    }
}

@Composable internal fun VoiceChoices(ui: Pages, locale: Locale, pack: Pack, voices: Voices?, android: Boolean, download: () -> Unit, again: () -> Unit) {
    val choice = ui.settings
    val resources = LocalResources.current
    val language = locale.getDisplayLanguage(LocalConfiguration.current.locales[0])
    val look by ui.app.look.view.collectAsState()
    val destination = if (choice.earsAddress.isBlank()) words(S.brain_android) else addressText(hostOf(choice.earsAddress))
    val local = choice.nearEars
    // Beside the heading it takes no room of its own, so nothing moves when it comes and goes. In large text there is no room beside it.
    val checking = pack == Pack.CHECKING
    // Nothing hears here, so nothing goes anywhere.
    val deaf = !local && choice.earsAddress.isBlank() && pack == Pack.UNAVAILABLE
    Sheet(ui, words(S.brain_voice_page), gap = 12.dp) {
        VoiceHeading(S.brain_hearing, R.drawable.s_mic, Modifier.found(ui, "voice.hearing"), checking && !large)
        val whenOff = when {
            !local -> null
            choice.earsAddress.isNotBlank() -> words(S.brain_stays_server, destination)
            else -> words(S.brain_stays)
        }
        Rows({
            // The switch below only says where speech is understood. Whoever wants no listening at all turns it off here.
            Line(words(S.settings_permissions_microphone), if (!ui.microphone) words(S.leaves_off) else if (ui.muted()) words(S.leaves_mic_shut) else words(S.leaves_permission_action, words(S.leaves_on), words(if (choice.handsFree) S.chat_listen else S.brain_after_tap))) {
                ui.open(Page.Permissions); ui.ring = "permissions.microphone"
            }
        }, {
            BrainSwitch(words(S.brain_local), local, text = whenOff, modifier = Modifier.found(ui, "voice.local")) { on ->
                ui.change(if (on) resources.getString(S.brain_local_on) else resources.getString(S.brain_local_off, destination)) { it.copy(nearEars = on) }
            }
            if (pack != Pack.READY && pack != Pack.SERVER) Column(Modifier.padding(horizontal = 16.dp).padding(bottom = if (checking && !large) 0.dp else 12.dp).semantics { liveRegion = LiveRegionMode.Polite }) {
                if (checking) { if (large) Reading() } else {
                    val message = when {
                        local && pack == Pack.UNAVAILABLE -> words(S.brain_cannot_hear, language)
                        pack == Pack.PENDING -> words(S.brain_pending, language)
                        pack == Pack.SCHEDULED -> words(S.brain_scheduled, language)
                        pack == Pack.FAILED || pack == Pack.SETTINGS -> words(S.brain_unknown, language)
                        !local -> words(S.brain_no_service)
                        else -> words(S.brain_speech_missing, language)
                    }
                    Notice(message, more = {
                        if (pack == Pack.UNAVAILABLE) {
                            if (local && android) {
                                AndroidSpeechButton(ui, S.brain_can_leave) {
                                    ui.change(resources.getString(S.brain_local_off, resources.getString(S.leaves_android))) {
                                        it.copy(nearEars = false, earsAddress = "")
                                    }
                                }
                            }
                        }
                        if (pack == Pack.SETTINGS) {
                            val context = LocalContext.current
                            Press(words(S.brain_voice_settings), high = 48.dp) {
                                try { context.startActivity(Intent(ACTION_VOICE_INPUT_SETTINGS)) }
                                catch (_: RuntimeException) { ui.show(resources.getString(S.look_speech_help), true) }
                            }
                        }
                        if (pack == Pack.DOWNLOAD) Press(words(S.brain_download), high = 48.dp, click = download)
                        if (pack == Pack.FAILED || pack == Pack.PENDING || pack == Pack.SCHEDULED) Press(words(S.brain_check_again), high = 48.dp, click = again)
                        Press(words(S.brain_type), Kind.PLAIN) { ui.type() }
                    })
                }
            }
        }, if (local) ({
            Line(words(S.brain_own_ears), if (choice.earsAddress.isBlank()) words(S.brain_none_server) else destination,
                modifier = Modifier.found(ui, "voice.destination")) { ui.open(Page.EarsServer) }
        }) else ({
            Line(words(S.brain_goes), if (deaf) words(S.brain_nowhere) else destination, modifier = Modifier.found(ui, "voice.destination")) { ui.open(Page.EarsServer) }
            if (!deaf) Body(words(S.brain_secrets), Modifier.padding(horizontal = 16.dp).padding(bottom = 12.dp))
        }), {
            Line(words(S.brain_speak), if (choice.language.isBlank()) words(S.brain_like, language) else locale.displayName,
                modifier = Modifier.found(ui, "voice.language")) { ui.open(Page.Language, "speak"); ui.ring = "language.speech" }
        }, signs = false)
        Card(Modifier.fillMaxWidth(), pad = 0.dp, gap = 0.dp) {
            val visible = com.onlyterp.terppilot.Microphone.visible(ui.app)
            BrainSwitch(words(S.chat_listen), choice.handsFree, text = words(S.chat_details),
                enabled = !ui.writing && (choice.handsFree || visible && ui.microphone && !ui.muted() && !reads())) { on ->
                ui.change { it.copy(handsFree = on) }
            }
            val session = ui.app.session
            val flow by session.view.collectAsState()
            val armed = flow.wake == terp.core.View.Wake.ARMED
            val offline = remember(ui.access, pack, choice.language) {
                runCatching { com.onlyterp.terppilot.voice.canHear(ui.app, choice.copy(nearEars = true)) }.getOrDefault(false)
            }
            val why = when {
                !ui.access -> S.phone_need_access
                !ui.microphone -> S.phone_mic_permission
                ui.muted() -> S.leaves_mic_shut
                !offline -> S.phone_offline_missing
                reads() -> S.brain_reader
                !visible -> S.settings_permissions_notifications
                else -> null
            }
            BrainSwitch(words(S.wake_wait), armed, text = words(why ?: S.wake_limit),
                enabled = armed || (why == null && !ui.writing && flow.mode in setOf(terp.core.View.Mode.IDLE, terp.core.View.Mode.DONE))) { on ->
                if (!on) session.stop(flow.run)
                else if (!session.armWake()) ui.show(resources.getString(S.phone_mic_busy), failed = true)
            }
            if (!visible) Line(words(S.settings_permissions_notifications), words(S.leaves_off)) {
                ui.open(Page.Permissions)
            }
        }
        VoiceHeading(S.brain_speaking, R.drawable.s_speaker)
        Rows({
            BrainSwitch(words(S.brain_aloud), choice.speaks, text = words(if (reads()) S.brain_reader else S.brain_read), modifier = Modifier.found(ui, "voice.answers")) { on ->
                ui.change(resources.getString(if (on) S.brain_read_on else S.brain_read_off)) { it.copy(speaks = on) }
            }
            if (!choice.speaks) {
                Body(words(if (ui.access) S.brain_tap else S.brain_access), Modifier.padding(horizontal = 16.dp).padding(bottom = 12.dp))
            }
        }, {
            OfflineChoices(ui, language, voices, again)
        }, {
            BrainSwitch(words(S.brain_sounds), look.sounds, text = words(S.brain_tone), modifier = Modifier.found(ui, "voice.sounds")) { on ->
                ui.look(resources.getString(if (on) S.brain_sounds_on else S.brain_sounds_off)) { it.copy(sounds = on) }
            }
        }, {
            Line(words(S.brain_voice_server), if (choice.voiceAddress.isBlank()) words(S.brain_none_server) else addressText(hostOf(choice.voiceAddress)),
                modifier = Modifier.found(ui, "voice.server")) { ui.open(Page.VoiceServer) }
            if (choice.voiceAddress.isNotBlank()) Body(words(if (choice.speaks) S.brain_voice_warn else S.brain_manual), Modifier.padding(horizontal = 16.dp).padding(bottom = 12.dp))
        }, signs = false)
    }
}

@Composable private fun AndroidSpeechButton(ui: Pages, warning: Int, choose: () -> Unit) {
    val label = words(S.brain_service)
    val risk = words(warning)
    val description = words(S.lists_app_detail, label, risk)
    Body(risk, Modifier.semantics { hideFromAccessibility() }, color = tones.ink)
    Press(label.soft(), modifier = Modifier.fillMaxWidth().semantics { contentDescription = description }, high = 48.dp, enabled = !ui.writing, click = choose)
}

/** Measure the usual choice and preview at this text size. Only the loading row is placed. */
@Composable private fun LoadingVoice(language: String) = Layout(content = {
    Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 12.dp)) {
        Text(words(S.brain_voice), style = Type.row, color = tones.ink)
        Reading()
    }
    Line(words(S.brain_voice), words(S.brain_offline, language), end = { Sign(R.drawable.s_down, size = 20.dp) })
    Press(words(S.brain_preview), modifier = Modifier.padding(horizontal = 16.dp), high = 48.dp, sign = R.drawable.s_play, enabled = false) {}
}) { children, room ->
    val (loading, choice, preview) = children.map { it.measure(room) }
    layout(loading.width, maxOf(loading.height, choice.height + preview.height)) { loading.place(0, 0) }
}

@Composable private fun OfflineChoices(ui: Pages, language: String, voices: Voices?, again: () -> Unit) {
    val context = LocalContext.current
    val resources = LocalResources.current
    val scope = rememberCoroutineScope()
    var expanded by remember { mutableStateOf(false) }
    var playing by remember { mutableStateOf(false) }
    var chosen by remember { mutableStateOf(false) }
    fun choose(id: String?) {
        val old = voices?.preferred
        expanded = false
        ui.edit(after = {
            chosen = true
            ui.show(resources.getString(S.brain_voices_changed), current = { store.read(voiceFile) == id }) {
                edit {
                    synchronized(app.store) {
                        if (app.store.read(voiceFile) == id) {
                            if (old == null) app.store.delete(voiceFile) else app.store.write(voiceFile, old)
                        }
                    }
                }
            }
        }) { if (id == null) ui.app.store.delete(voiceFile) else ui.app.store.write(voiceFile, id) }
    }
    Column(Modifier.fillMaxWidth().found(ui, "voice.voice").padding(bottom = 12.dp)) {
        if (voices == null) LoadingVoice(language)
        else if (voices.failed || voices.installed.isEmpty()) Column(Modifier.padding(horizontal = 16.dp).padding(top = 12.dp), Arrangement.spacedBy(8.dp)) {
            Text(words(S.brain_voice), style = Type.row, color = tones.ink)
            Column(Modifier.semantics { liveRegion = LiveRegionMode.Polite }) {
                // The engine may be switched off or removed. Only Android's own page can change that.
                if (voices.failed) Notice(words(S.brain_voice_error), button = words(S.brain_again), failed = true, more = {
                    Press(words(S.brain_voice_settings), modifier = Modifier.fillMaxWidth().padding(bottom = 10.dp), high = 48.dp) {
                        try { context.startActivity(Intent("com.android.settings.TTS_SETTINGS")) }
                        catch (_: RuntimeException) { ui.show(resources.getString(S.brain_unavailable), true) }
                    }
                }, click = again)
                else Notice(words(if (ui.settings.voiceAddress.isEmpty()) S.brain_no_voice else S.brain_no_question_voice, language).soft(), button = words(S.brain_get_voices)) {
                    try { context.startActivity(Intent(TextToSpeech.Engine.ACTION_INSTALL_TTS_DATA)) }
                    catch (_: RuntimeException) { ui.show(resources.getString(S.brain_unavailable), true) }
                }
            }
        } else {
            val selected = voices.chosen
            val label = if (selected == null) words(S.brain_offline, language) else words(S.brain_chosen, language, selected.id)
            val state = words(if (expanded) S.look_expanded else S.look_collapsed)
            Line(words(S.brain_voice), label, modifier = landsHere(chosen) { chosen = false }.semantics {
                stateDescription = state
                if (expanded) collapse { expanded = false; true } else expand { expanded = true; true }
            }, end = { Sign(R.drawable.s_down, size = 20.dp, modifier = Modifier.rotate(if (expanded) 180f else 0f)) }) { expanded = !expanded }
            if (expanded) Column(Modifier.selectableGroup()) {
                ChoiceLine(words(S.brain_auto), selected == null) { choose(null) }
                for (voice in voices.installed) ChoiceLine(voice.locale.displayName, voice == selected, voice.id) { choose(voice.id) }
            }
            Press(words(S.brain_preview), modifier = Modifier.padding(horizontal = 16.dp), high = 48.dp, sign = R.drawable.s_play, busy = playing) {
                playing = true
                scope.launch {
                    try { PhoneVoice(ui.app, ui.app.settings).sample(resources.getString(S.brain_example_voice)) }
                    catch (cancel: CancellationException) { throw cancel }
                    catch (_: Exception) { ui.show(resources.getString(S.brain_silent), true) }
                    finally { playing = false }
                }
            }
        }
    }
}

@Composable internal fun EarsServerPage(ui: Pages) = SpeechServer(ui, true)
@Composable internal fun VoiceServerPage(ui: Pages) = SpeechServer(ui, false)

internal fun Settings.All.speechServer(ears: Boolean, address: String) =
    if (ears) copy(earsAddress = address.trim(), nearEars = nearEars && address.isBlank()) else copy(voiceAddress = address.trim())

@Composable private fun SpeechServer(ui: Pages, ears: Boolean) {
    val old = ui.settings
    val useAndroid = ears && !old.nearEars && androidSpeech(ui)
    val initial = if (ears) old.earsAddress else old.voiceAddress
    var address by waiting(ui, "speech", initial)
    var model by waiting(ui, "speechModel", old.earsModel)
    val nativeWhisper = ears && address.trim().trimEnd('/').endsWith("/inference")
    val modelOk = !ears || nativeWhisper || terp.core.validSpeechModel(model.trim())
    Typed(ui, address != initial || ears && model != old.earsModel)
    val why = AddressBrain.wrongLine(address)
    val valid = why == null
    val outside = why?.key == Key.BRAIN_HTTPS_OUTSIDE
    val host = addressText(hostOf(address))
    val resources = LocalResources.current
    fun save(value: String) {
        val next = if (ears && value.isBlank() && !useAndroid) old.copy(earsAddress = "", nearEars = true, earsModel = "whisper-1")
            else old.speechServer(ears, value).let {
                if (ears) it.copy(earsModel = if (value.isBlank() || nativeWhisper) "whisper-1" else model.trim()) else it
            }
        ui.edit(after = {
            ui.back()
            ui.offer(if (value.isBlank()) resources.getString(S.brain_stopped) else resources.getString(S.brain_server_changed, host), old, next)
        }) { ui.app.settings.all = next }
    }
    Sheet(ui, words(if (ears) S.brain_ears_server else S.brain_voice_server)) {
        Card(Modifier.found(ui, if (ears) "earsserver.address" else "voiceserver.address")) {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                ServerAddress(address, if (address.isNotBlank() && !valid) words(if (outside) S.core_brain_https_outside else S.brain_bad_address) else null) { address = it }
                if (valid && address.trim().startsWith("http:", true)) Notice(words(httpWarning(address)))
            }
            if (ears) NearbySpeech(address, enabled = !ui.writing) { address = it }
            ScanAddress(ui) { address = it }
            if (ears && !nativeWhisper) Entry(words(S.voice_model), model, { model = it.oneLine() },
                secret = Punctuated, keys = addressKeys.copy(keyboardType = androidx.compose.ui.text.input.KeyboardType.Text))
            if (!nativeWhisper) Body(words(S.brain_audio))
            if (valid) {
                Sends(words(if (ears) S.brain_ears_warn else if (old.speaks) S.brain_voice_gets else S.brain_voice_asked, host))
            }
            if (ears) Body(words(S.brain_secrets))
            if (ears && old.nearEars) Body(words(S.brain_off_on_use))
            ConnectionButton(words(S.brain_use_server), valid && modelOk && !ui.writing, if (!modelOk) S.voice_model_hint else if (valid) null else if (outside) S.core_brain_https_outside else S.core_brain_bad_address) { save(address) }
        }
        if (initial.isNotEmpty()) {
            if (useAndroid) AndroidSpeechButton(ui, S.brain_ask_online) { save("") }
            else Press(words(if (ears && old.nearEars) S.brain_remove_address else S.brain_disable).soft(), enabled = !ui.writing) { save("") }
        }
    }
}
