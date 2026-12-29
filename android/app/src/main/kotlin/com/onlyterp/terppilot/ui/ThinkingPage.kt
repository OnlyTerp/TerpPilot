package com.onlyterp.terppilot.ui

import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import androidx.activity.compose.BackHandler
import android.content.Intent
import android.os.Build
import android.os.SystemClock
import android.text.format.DateFormat
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.border
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsFocusedAsState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.text.BasicSecureTextField
import androidx.compose.foundation.text.input.TextFieldState
import androidx.compose.foundation.text.input.TextObfuscationMode
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.layout.layout
import androidx.compose.ui.layout.LayoutCoordinates
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInWindow
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.offset
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.BrainAnswer
import com.onlyterp.terppilot.data.SafeKeys
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.spoken
import kotlinx.coroutines.*
import kotlinx.serialization.json.*
import terp.core.Down
import terp.core.Line
import terp.core.Keys
import terp.core.Settings
import terp.core.Settings.BrainKind.*
import terp.core.Trouble
import terp.core.addressKey
import terp.core.brains.AddressBrain
import terp.core.brains.AddressProvider
import java.net.URI
import java.util.Date

internal val Settings.All.brainPage get() = when (brain) {
    NONE -> null
    CHATGPT -> Page.Thinking
    ANTHROPIC -> Page.Claude
    ADDRESS -> if (AddressProvider.at(address) == null) Page.Server else Page.Provider
}

internal val Page.keyField get() = "${name.lowercase()}.key"

/** A provider or Claude without a key: nothing is sent then. Every page that says where requests go asks here. */
internal fun lacksKey(choice: Settings.All, keys: Keys) = when (choice.brainPage) {
    Page.Thinking -> !terp.core.brains.ChatGptPlan(keys).status().connected
    Page.Claude -> keys.get("anthropic").isNullOrBlank()
    Page.Provider -> keys.get(choice.addressKey()).isNullOrBlank()
    else -> false
}

@Composable internal fun Pages.lacksKey(): Boolean {
    val lacks by produceState(false, settings, refresh) { value = withContext(Dispatchers.IO) { lacksKey(settings, app.keys) } }
    return lacks
}

private enum class BrainRole { PRIMARY, SECONDARY }

@Composable internal fun ThinkingPage(ui: Pages) {
    val answer by ui.app.lastAnswer.collectAsState()
    val keys = ui.app.keys as? SafeKeys
    val kept by produceState(false, ui.refresh) { value = withContext(Dispatchers.IO) { keys?.hasSavedKey() == true } }
    Thinking(ui, answer, Build.VERSION.SDK_INT >= 34, kept, keysLost(ui), ui.lacksKey())
}

@Composable internal fun keysLost(ui: Pages): Boolean {
    val lost by produceState(false, ui.refresh) { value = withContext(Dispatchers.IO) { (ui.app.keys as? SafeKeys)?.lost() == true } }
    return lost
}

@Composable internal fun Thinking(ui: Pages, answer: BrainAnswer?, canCapture: Boolean, kept: Boolean = false, lost: Boolean = false, noKey: Boolean = false) {
    val now = ui.settings
    val active = now.brainPage
    val provider = AddressProvider.at(now.address)
    val name = when (active) {
        Page.Thinking -> words(S.plan_name)
        Page.Claude -> words(S.brain_claude)
        Page.Server -> words(S.brain_server)
        Page.Provider -> provider!!.title
        else -> words(S.brain_none)
    }
    fun enter() {
        if (active == null || ui.writing) return
        ui.open(active)
        ui.ring = if (active == Page.Thinking) "thinking.chatgpt" else active.keyField
    }
    Sheet(ui, words(S.brain_thinking), gap = 12.dp) {
        // Both roles are visible above a single editor. Keep editing state when returning from a server.
        var role by drafted(ui, "role") { mutableStateOf<BrainRole?>(BrainRole.PRIMARY) }
        var primaryCloud by drafted(ui, "primarySource", now.brain to now.address) {
            mutableStateOf(active != Page.Server || !localAddress(now.address))
        }
        var secondCloud by drafted(ui, "secondSource", now.second) {
            mutableStateOf(now.paired()?.chatGpt ?: true)
        }
        var details by drafted(ui, "brainDetails") { mutableStateOf(false) }
        val target = ui.ring
        LaunchedEffect(target) {
            when (target) {
                "thinking.second" -> role = BrainRole.SECONDARY
                "thinking.chatgpt", "thinking.provider", "thinking.claude" -> {
                    role = BrainRole.PRIMARY
                    primaryCloud = true
                }
                "thinking.server" -> { role = BrainRole.PRIMARY; primaryCloud = false }
                "thinking.none" -> role = BrainRole.PRIMARY
                "thinking.pictures" -> details = true
            }
        }
        val local = words(S.role_local)
        val cloud = words(S.role_cloud)
        val primaryModel = if (active == null || now.model.isBlank()) words(S.brain_none)
            else (if (active == Page.Server && localAddress(now.address)) local else cloud) +
                " · " + now.model
        val second = now.paired()
        val secondModel = if (second == null) words(S.leaves_off)
            else (if (second.chatGpt) "ChatGPT" else local) + " · " + second.model

        @Composable fun RoleRow(which: BrainRole, label: Int, hint: Int, model: String, id: String) {
            val open = role == which
            Card(Modifier.found(ui, id), pad = 0.dp, gap = 0.dp, chosen = open) {
                Line(words(label), model + "\n" + words(hint), opens = false,
                    modifier = Modifier.semantics { selected = open }, end = {
                        Sign(R.drawable.s_chevron, if (open) tones.green else tones.second,
                            modifier = Modifier.rotate(if (open) 270f else 90f))
                    }) {
                    role = if (open) null else which
                }
            }
        }
        RoleRow(BrainRole.PRIMARY, S.role_first, S.role_fast, primaryModel, "thinking.now")
        RoleRow(BrainRole.SECONDARY, S.role_second, S.role_smart, secondModel, "thinking.second")
        if (lost) Notice(words(S.brain_keys_lost), words(S.brain_keys_again), if (active == null) null else words(S.brain_enter), failed = true) { enter() }
        val missing = lost && (active == Page.Claude || active == Page.Provider)
        if (active == Page.Thinking && noKey) {
            Body(words(S.plan_failed))
        } else if (noKey && !lost) Column(Modifier.semantics { liveRegion = LiveRegionMode.Polite }) {
            Notice(name, words(S.brain_missing), words(S.brain_enter)) { enter() }
        } else if (!missing && active != null && answer?.good == false) {
            val time = DateFormat.getTimeFormat(ui.app).format(Date(answer.at))
            Column(Modifier.semantics { liveRegion = LiveRegionMode.Polite }) {
                Notice(name, words(S.brain_no_answer, time), words(S.brain_check), failed = true) { enter() }
            }
        }
        @Composable fun Option(title: Int, page: Page?) {
            val on = page == active
            Line(words(title), if (page == null && kept) words(S.brain_stays_saved) else null,
                modifier = Modifier.found(ui, "thinking." + (page?.name?.lowercase() ?: "none")).semantics { selected = on }, end = {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (on) Sign(R.drawable.s_check, tones.green)
                    if (page != null) Sign(R.drawable.s_chevron, size = 20.dp)
                }
            }) {
                if (page != null) ui.open(page)
                else if (!on) ui.change(ui.app.spoken().getString(S.brain_none)) {
                    ui.app.lastAnswer.value = null
                    it.copy(brain = NONE, model = "", pictures = false, sees = false, second = null)
                }
            }
        }

        if (role == BrainRole.SECONDARY && !now.canPair()) {
            Notice(words(S.brain_first), button = words(S.role_first)) { role = BrainRole.PRIMARY }
        } else if (role != null) {
            val primary = role == BrainRole.PRIMARY
            val onCloud = if (primary) primaryCloud else secondCloud
            Segments(listOf(false to local, true to cloud), onCloud, enabled = !ui.writing) {
                if (primary) primaryCloud = it else secondCloud = it
            }
            if (primary) {
                if (onCloud) {
                    PlanChoice(ui, lost)
                    Group(words(S.quick_more_brains))
                    Rows({ Option(S.brain_provider, Page.Provider) }, { Option(S.brain_claude, Page.Claude) }, signs = false)
                } else LocalModels(ui)
                Rows({ Option(S.brain_none, null) }, signs = false)
            } else {
                Body(words(S.role_limits))
                key(now.brain, now.address, now.model, onCloud) { SecondChoice(ui, lost, onCloud) }
            }
        }
        Rows({
            Line(words(S.brain_now), if (active == null) name else name + (answer?.let { " · " + elapsed(it) } ?: ""),
                R.drawable.s_brain, opens = false, end = {
                    Sign(R.drawable.s_chevron, modifier = Modifier.rotate(if (details) 270f else 90f))
                }) { details = !details }
        }, if (details && active != null && now.model.isNotBlank()) ({ ModelName(ui, now.model) }) else null)
        if (details) {
            Body(words(S.brain_explain))
            val to = if (active == Page.Claude) words(S.brain_anthropic) else addressText(hostOf(now.address))
            val able = active != null && canCapture && now.sees
            Card(Modifier.padding(top = 8.dp).found(ui, "thinking.pictures"), pad = 0.dp, gap = 0.dp) {
                BrainSwitch(words(S.brain_pictures), able && now.pictures, enabled = able) { on ->
                    ui.change(ui.app.spoken().getString(if (on) S.brain_pictures_on else S.brain_pictures_off)) { it.copy(pictures = on) }
                }
                Body(when {
                    !canCapture -> words(S.brain_needs)
                    active == null -> words(S.brain_first)
                    !now.sees -> words(S.brain_blind)
                    else -> words(S.brain_map, to)
                }, Modifier.padding(horizontal = 16.dp).padding(bottom = if (canCapture && active == null) 0.dp else 16.dp))
                if (canCapture && active == null) Press(words(S.leaves_choose), Kind.PLAIN) { ui.ring = "thinking.server" }
            }
        }
    }
}

/** In full, and it can be marked and copied. */
@Composable private fun ModelName(ui: Pages, model: String) = Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 12.dp)) {
    // As wide as the sign of the line above, which grows with the text.
    if (!large) Sign(R.drawable.s_brain, Color.Transparent, modifier = Modifier.padding(end = 16.dp))
    Column(Modifier.weight(1f)) {
        Text(words(S.brain_model), Modifier.clearAndSetSemantics {}, style = Type.row, color = tones.ink)
        // For TalkBack it is no field, so the long press has an action of its own.
        val copy = words(S.bubble_copy)
        val copied = words(S.bubble_copied)
        Marked(model, words(S.brain_model), Modifier.semantics {
            customActions = listOf(CustomAccessibilityAction(copy) {
                ui.app.getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("TerpPilot", model))
                // Android 13 and later say it themselves.
                if (Build.VERSION.SDK_INT < 33) ui.show(copied)
                true
            })
        })
    }
}

@Composable private fun elapsed(answer: BrainAnswer): String {
    fun age() = answer.age(SystemClock.elapsedRealtime())
    var minutes by remember(answer) { mutableIntStateOf((age() / 60_000).toInt()) }
    LaunchedEffect(answer) {
        while (isActive) {
            val age = age()
            minutes = (age / 60_000).toInt()
            delay(60_000 - age % 60_000)
        }
    }
    return if (minutes < 1) words(S.brain_just) else pluralStringResource(R.plurals.brain_minutes, minutes, minutes)
}

internal fun hostOf(address: String): String = runCatching { URI(address.trim()).host }.getOrNull().orEmpty()

internal fun keyAllowed(address: String): Boolean {
    if (AddressBrain.wrong(address) != null) return false
    if (!address.trim().startsWith("http:", true)) return true
    val host = hostOf(address).lowercase()
    return host == "localhost" || host == "[::1]" || host.matches(Regex("""127(\.\d{1,3}){3}"""))
}

internal fun localAddress(address: String) = hostOf(address).let { host ->
    host.isNotEmpty() && AddressBrain.wrong("http://$host") == null
}

// A loopback URL may end on the phone, in a tunnel or at an unused port. It proves no connection.
internal fun connectionFailure(address: String) = when {
    modelSource(address) == Source.LOOPBACK -> S.brain_loopback_error
    localAddress(address) -> S.brain_local_error
    else -> S.brain_net_error
}

internal fun httpWarning(address: String) =
    if (modelSource(address) == Source.LOOPBACK) S.brain_loopback_http else S.brain_http

internal fun Settings.All.candidate(claude: Boolean, target: String, name: String, understands: Boolean): Settings.All {
    val next = copy(brain = if (claude) ANTHROPIC else ADDRESS, address = if (claude) address else target.trim(),
        model = name.trim(), sees = claude || understands)
    val same = brain == next.brain && (claude || addressKey() == next.addressKey())
    return next.copy(pictures = same && model == next.model && next.sees && sees && pictures,
        second = second.takeIf { same && model == next.model && address == next.address })
}

/** A failed, empty or outdated list never commits anything, even when the person typed a model. */
internal fun Settings.All.confirmed(names: List<String>?, displayed: String, understands: Boolean) =
    model.isNotBlank() && model == displayed.trim() && sees == understands && names != null && model in names

internal fun saveBrain(settings: Settings, keys: Keys, next: Settings.All, slot: String, entered: String) {
    if (entered.isEmpty()) { settings.all = next; return }
    val old = settings.all
    val before = keys.get(slot)
    // The two files change separately. If power goes out in between, leave this brain off.
    val pause = before != entered && old != next && old.brain == next.brain && (old.brain == ANTHROPIC || old.addressKey() == slot)
    if (pause) settings.all = old.copy(brain = NONE, model = "", sees = false, pictures = false)
    var changed = false
    try {
        keys.set(slot, entered)
        changed = true
        settings.all = next
    } catch (why: Trouble) {
        if (changed) keys.set(slot, before)
        if (pause) settings.all = old
        throw why
    }
}

internal const val anthropic = "https://api.anthropic.com/v1"

// Claude uses a different header. The URL is fixed and redirects are never followed.
private suspend fun claudeModels(secret: String): List<String> = runInterruptible(Dispatchers.IO) {
    val connection = AddressBrain.connection("$anthropic/models")
    try {
        connection.readTimeout = 8000
        connection.setRequestProperty("x-api-key", secret)
        connection.setRequestProperty("anthropic-version", "2023-06-01")
        if (connection.responseCode in listOf(401, 403)) throw Down(Line(Line.Key.BRAIN_CHECK_KEY))
        if (connection.responseCode != 200) throw Down(Line(Line.Key.BRAIN_SERVER_PROBLEM))
        val data = connection.inputStream.bufferedReader().use { reader ->
            val buffer = CharArray(1024 * 1024)
            var size = 0
            while (size < buffer.size) {
                val read = reader.read(buffer, size, buffer.size - size)
                if (read < 0) break
                size += read
            }
            require(size < buffer.size)
            Json.parseToJsonElement(String(buffer, 0, size)).jsonObject.getValue("data").jsonArray
        }
        data.mapNotNull { (it.jsonObject["id"] as? JsonPrimitive)?.takeIf { id -> id.isString }?.content }.distinct()
    } finally { connection.disconnect() }
}

private val unreached = setOf(Line.Key.BRAIN_TIMEOUT, Line.Key.BRAIN_UNKNOWN_HOST, Line.Key.BRAIN_SOCKET, Line.Key.BRAIN_UNREACHABLE)

internal class ModelList {
    var names by mutableStateOf<List<String>?>(null)
    var failed by mutableStateOf(false)
    /** What came back instead of a list. Without it nothing came back at all. */
    var problem by mutableStateOf<Line?>(null)
    var checking by mutableStateOf(false)
    var keyError by mutableStateOf<Int?>(null)
    var mismatch by mutableStateOf(false)
    // Even typing and then clearing the field counts as a choice.
    var prefill = false
    fun edited() { prefill = false; mismatch = false }
}

@Composable internal fun ServerPage(ui: Pages) = Connection(ui, Page.Server)
@Composable internal fun ProviderPage(ui: Pages) = Connection(ui, Page.Provider)
@Composable internal fun ClaudePage(ui: Pages) = Connection(ui, Page.Claude)

/** Use punctuation first. On the smallest screens even the first part of Gemini’s host can exceed a whole line. */
@Composable private fun providerHost(provider: AddressProvider, alone: Boolean = false): String {
    val host = hostOf(provider.address)
    val label = if (alone) addressLabel(host) else addressText(host)
    val room = LocalConfiguration.current.screenWidthDp.dp - edge() * 2 - 32.dp
    return if (provider == AddressProvider.GOOGLE && longest(host.substringBefore('.') + ".", Type.button) > room)
        label.replace("generativelanguage", "generative\u200Blanguage") else label
}

@Composable internal fun Connection(ui: Pages, page: Page, results: @Composable () -> ModelList = { remember { ModelList() } }) {
    val old = ui.settings
    val claude = page == Page.Claude
    val own = page == Page.Server
    val before = old.address.takeIf { AddressProvider.at(it) == null && ui.place.what.substringAfterLast(' ') != "second" }.orEmpty()
    val secondary = own && ui.place.what.substringAfterLast(' ') == "second"
    val offered = if (own) catalogAddress(ui.place.what.substringBefore(' ')) else null
    var custom by waiting(ui, "address", offered ?: before)
    var picked by remember { mutableStateOf<ModelPick?>(null) }
    val present = AddressProvider.at(old.address) ?: AddressProvider.OPENAI
    var preset by drafted(ui, "provider", old.address) { mutableStateOf(present) }
    val raw = when { own -> custom; claude -> anthropic; else -> preset.address }
    val address = raw.trim()
    val label = when { own -> S.brain_server; claude -> S.brain_claude; else -> S.brain_provider }
    val host = if (page == Page.Provider) providerHost(preset) else addressText(hostOf(address))
    val scroll = rememberScrollState()
    val catalog = remember { BringIntoViewRequester() }
    val keyboard = LocalSoftwareKeyboardController.current
    Sheet(ui, words(label), gap = 12.dp, scroll = scroll) {
        if (page == Page.Provider) Column(Modifier.found(ui, "provider.provider").selectableGroup(), Arrangement.spacedBy(12.dp)) { for (item in AddressProvider.entries) {
            val chosen = preset == item
            Card(pad = 0.dp, gap = 0.dp, chosen = chosen) {
                ChoiceLine(item.title, chosen) { if (!ui.writing) preset = item }
                if (chosen) {
                    val actual = AnnotatedString(hostOf(item.address))
                    Body(providerHost(item, alone = true), Modifier.padding(horizontal = 16.dp).clearAndSetSemantics { text = actual })
                    Press(words(S.brain_copy_full), Kind.PLAIN, sign = R.drawable.s_copy) { ui.copyAddress(item.address) }
                }
            }
        } }
        // No draft, lookup or confirmation survives a change of destination.
        val draft = rotating("key", raw) { TextFieldState() }
        val slot = if (claude) "anthropic" else old.copy(address = address).addressKey()
        val same = if (claude) old.brain == ANTHROPIC else old.brain == ADDRESS && old.addressKey() == slot
        val provider = AddressProvider.at(address)
        val required = claude || provider != null
        val valid = AddressBrain.wrong(address) == null
        val saved by key(raw, ui.refresh) { produceState<Boolean?>(null) {
            value = null
            if (valid) {
                delay(180)
                value = withContext(Dispatchers.IO) { !ui.app.keys.get(slot).isNullOrBlank() }
            }
        } }
        val typed = draft.text.isNotBlank()
        val sending = saved == true || typed
        val allowed = !sending || keyAllowed(address)
        val ready = valid && allowed && saved != null && (!required || sending) && !ui.writing
        val list = key(raw, draft.text, saved) { results() }
        val scope = rememberCoroutineScope()
        var request by remember { mutableStateOf<Job?>(null) }
        DisposableEffect(list) { onDispose { request?.cancel() } }
        val usual = if (same) old.model else ""
        var model by drafted(ui, "model", raw to usual) { mutableStateOf(usual) }
        LaunchedEffect(raw, picked) {
            picked?.let {
                if (own && address == it.url && it.id.isNotEmpty()) model = it.id
                picked = null
            }
        }
        val saw = claude || same && old.sees
        var sees by drafted(ui, "sees", raw to saw) { mutableStateOf(saw) }
        Typed(ui, typed || own && !secondary && custom != before || page == Page.Provider && preset != present || model != usual || sees != saw)
        val candidate = old.candidate(claude, address, model, sees)
        val error = when {
            address.isNotEmpty() && !valid && (!own || hostPresets(address).isEmpty()) -> words(S.brain_bad_address)
            !list.failed -> null
            own && list.problem?.key == Line.Key.BRAIN_WEB_PAGE -> words(S.brain_web_here)
            // The address of a provider is nothing that somebody could check here.
            list.problem != null && list.problem?.key != Line.Key.BRAIN_WEB_PAGE -> ui.app.says(list.problem!!)
            else -> words(connectionFailure(address))
        }
        fun check(use: Boolean) {
            if (!ready || list.checking || use && model.isBlank()) return
            val entered = draft.text.toString().trim()
            if (sending != (saved == true || entered.isNotEmpty())) return
            val stored = saved == true
            list.prefill = !use && !required && model.isEmpty()
            list.checking = true
            list.failed = false
            list.problem = null
            list.keyError = null
            list.mismatch = false
            request = scope.launch {
                try {
                    val secret = if (entered.isEmpty() && stored) withContext(Dispatchers.IO) { ui.app.keys.get(slot) } else entered
                    if (secret.isNullOrBlank() && (required || stored)) { list.keyError = S.brain_need_key; return@launch }
                    if (secret.orEmpty().any { it !in '!'..'~' }) { list.keyError = S.brain_bad_key; return@launch }
                    if (!secret.isNullOrBlank() && !keyAllowed(address)) { list.keyError = S.brain_https; return@launch }
                    val names = try {
                        if (claude) claudeModels(secret.orEmpty()) else AddressBrain.models(address, secret)
                    } catch (why: Down) {
                        val key = why.line?.key
                        when {
                            key == Line.Key.BRAIN_LOAD_MODEL -> { list.names = emptyList(); list.mismatch = use; return@launch }
                            key == Line.Key.BRAIN_CHECK_KEY -> { list.keyError = S.brain_rejected; return@launch }
                            // Something came back, but not from a model server, or it says what is wrong.
                            key == Line.Key.BRAIN_MODEL_LANGUAGE -> { list.problem = Line(Line.Key.BRAIN_CHECK_MODEL_ADDRESS); throw why }
                            key != null && key !in unreached -> { list.problem = why.line; throw why }
                            else -> throw why
                        }
                    }
                    ensureActive()
                    if (draft.text.toString().trim() != entered || (if (own) custom else if (claude) anthropic else preset.address) != raw) return@launch
                    val safe = names.filter { it.isNotBlank() && (secret.isNullOrEmpty() || !it.contains(secret)) }
                    list.names = safe
                    if (same && entered.isEmpty() && old.model in safe) {
                        ui.brainThere = System.currentTimeMillis()
                        if (ui.app.lastAnswer.value?.good == false) ui.app.lastAnswer.value = null
                    }
                    if (!use) {
                        if (list.prefill && model.isEmpty() && safe.isNotEmpty()) model = safe.first()
                    } else if (!candidate.confirmed(safe, model, sees)) {
                        list.mismatch = true
                    } else {
                        ui.edit(after = {
                            ui.app.lastAnswer.value = null
                            ui.brainThere = System.currentTimeMillis()
                            ui.drop(ui.place.toString())
                            ui.back()
                            ui.show(ui.app.spoken().getString(S.brain_used, addressLabel(candidate.model)))
                        }) {
                            if (entered.isEmpty() && ui.app.keys.get(slot).orEmpty() != secret.orEmpty()) throw Trouble(ui.app.spoken().getString(S.brain_need_key))
                            saveBrain(ui.app.settings, ui.app.keys, candidate, slot, entered)
                        }
                    }
                } catch (cancel: CancellationException) {
                    throw cancel
                } catch (_: Exception) {
                    list.failed = true
                } finally {
                    // Names of an earlier answer say nothing about this one.
                    if (list.failed || list.keyError != null) list.names = null
                    list.checking = false
                }
            }
        }

        if (secondary) Group(words(S.role_second))
        if (own && before.isBlank()) Body(words(S.brain_server_needs))
        Card(gap = 12.dp) {
            if (own || list.failed) Column(Modifier.fillMaxWidth(), Arrangement.spacedBy(8.dp)) {
                // Without an address there is no row yet for what the search can lead to further down.
                if (own) Box(if (valid) Modifier.found(ui, "server.address") else Modifier.found(ui, "server.address", "server.key", "server.model", "server.pictures")) {
                    ServerAddress(custom, error.takeUnless { list.failed }) { if (!ui.writing) custom = it }
                }
                if (own && address.startsWith("http:", true)) Notice(words(httpWarning(address)))
                if (list.failed && error != null) {
                    var here by remember { mutableStateOf<LayoutCoordinates?>(null) }
                    val inset = WindowInsets.safeDrawing.getTop(LocalDensity.current)
                    // If the error is taller than the viewport, start at its heading.
                    LaunchedEffect(here != null) {
                        val box = here ?: return@LaunchedEffect
                        delay(120)
                        if (!box.isAttached) return@LaunchedEffect
                        val top = box.positionInWindow().y.toInt() - inset
                        val room = (scroll.viewportSize - box.size.height).coerceAtLeast(0)
                        scroll.scrollTo(scroll.value + top - top.coerceIn(0, room))
                    }
                    Column(Modifier.onGloballyPositioned { here = it }.semantics { liveRegion = LiveRegionMode.Polite }) {
                        Notice(words(S.brain_not_checked), error, if (!sending) words(S.brain_again) else null, failed = true, more = if (!sending) null else ({
                            Body(words(S.brain_retry_key, host), color = tones.ink)
                            Press(words(S.brain_again), modifier = Modifier.fillMaxWidth().padding(bottom = 10.dp), high = 48.dp, enabled = ready) { check(false) }
                        })) { check(false) }
                        if (own && !secondary && list.problem == null && localAddress(address)) {
                            Press(words(S.catalog_title), Kind.PLAIN, enabled = !ui.writing) {
                                keyboard?.hide()
                                scope.launch { catalog.bringIntoView() }
                            }
                        }
                    }
                }
            }
            if (own) {
                for ((name, url) in hostPresets(address)) {
                    Press(name + " · " + url.substringAfterLast(':').substringBefore('/'), Kind.PLAIN,
                        enabled = !ui.writing && !list.checking) { custom = url }
                }
                PinAddress(ui, address, SavedCatalog(ui))
                Box(Modifier.found(ui, "server.scan")) { ScanAddress(ui) { custom = it } }
                if (secondary) Body(words(S.catalog_hint))
                else if (!valid) ConnectionButton(words(S.brain_use_server), false, S.brain_example.takeIf { address.isEmpty() }) {}
            } else if (claude) Column { Body(words(S.brain_anthropic)); Body(addressLabel(anthropic)) }
            if (required) Body(words(when {
                claude -> S.brain_billed
                provider == AddressProvider.OPENROUTER -> S.brain_router
                else -> S.brain_charge
            }))
            if (valid && !secondary) {
                Column(Modifier.found(ui, "${page.name.lowercase()}.key"), Arrangement.spacedBy(12.dp)) {
                    if (keysLost(ui)) Notice(words(S.brain_keys_lost), words(S.brain_keys_again), failed = true)
                    key(raw) { Secret(ui, draft, slot, required, saved == true) }
                }
                if (required) KeyHelp(provider)
                val issue = if (!allowed) S.brain_https else list.keyError
                if (issue != null) Column(Modifier.semantics { liveRegion = LiveRegionMode.Polite }) {
                    Notice(words(issue), failed = issue == S.brain_rejected)
                }
                Sends(words(S.brain_sends, host))
                Body(words(S.brain_facts))
                val use = when {
                    own -> words(S.brain_use_server)
                    claude -> words(S.brain_use_claude)
                    else -> words(S.brain_use, preset.title)
                }
                // "Reading…" takes the place of this sentence, so that nothing below it moves.
                Box {
                    Body(if (sending) words(S.brain_both_send, host, use) else words(S.brain_offers, host), if (list.checking) Modifier.room() else Modifier)
                    if (list.checking) Reading()
                }
                val reason = when {
                    !allowed -> S.brain_https
                    required && saved == false && !typed -> S.brain_key_first
                    else -> null
                }
                ConnectionButton(words(S.brain_models), ready && !list.checking, reason, main = false) { check(false) }
                val names = list.names
                if (names != null) {
                    var limit by remember(names) { mutableIntStateOf(12) }
                    if (names.isEmpty()) Body(words(S.brain_no_models), Modifier.semantics { liveRegion = LiveRegionMode.Polite })
                    else {
                        Group(words(S.brain_found), Modifier.semantics { liveRegion = LiveRegionMode.Polite })
                        Column(Modifier.selectableGroup(), Arrangement.spacedBy(12.dp)) {
                            for (item in names.take(limit)) ChoiceLine(addressLabel(item), item == model, modifier = Modifier.fieldEdge()) { model = item; list.edited() }
                        }
                        if (limit < names.size) Press(words(S.brain_more), high = 48.dp) { limit += 12 }
                    }
                }
                Entry(words(S.brain_model), model, { model = it.oneLine(); list.edited() }, Modifier.found(ui, "${page.name.lowercase()}.model"),
                    secret = Punctuated, keys = addressKeys.copy(keyboardType = KeyboardType.Text), multiline = true, most = 20)
                if (list.mismatch) Column(Modifier.semantics { liveRegion = LiveRegionMode.Polite }) {
                    Notice(words(if (names.isNullOrEmpty()) S.brain_wait_model else S.brain_mismatch))
                }
                if (!claude) BrainSwitch(words(S.brain_sees), sees, modifier = Modifier.fieldEdge().found(ui, "${page.name.lowercase()}.pictures")) { sees = it }
                if (!candidate.pictures && sees) Body(words(if (Build.VERSION.SDK_INT >= 34) S.brain_off else S.brain_needs))
                val need = reason ?: when {
                    list.checking -> S.brain_reading
                    model.isBlank() -> S.brain_model_first
                    else -> null
                }
                ConnectionButton(use, ready && model.isNotBlank() && !list.checking, need) { check(true) }
            }
        }
        if (secondary) {
            Press(words(S.done), Kind.MAIN, enabled = !ui.writing) { ui.drop(ui.place.toString()); ui.back() }
        } else if (own) LocalModels(ui, enabled = !ui.writing && !list.checking,
            heading = Modifier.bringIntoViewRequester(catalog)) { url, id ->
            custom = url
            picked = ModelPick(url, id)
            scope.launch { scroll.animateScrollTo(0) }
        }
    }
}

@Composable internal fun ConnectionButton(label: String, enabled: Boolean, reason: Int?, main: Boolean = true, click: () -> Unit) {
    val hint = if (!enabled && reason != null) words(reason) else null
    if (hint != null) Body(hint, Modifier.semantics { hideFromAccessibility() })
    Press(label, if (main) Kind.MAIN else Kind.OTHER, Modifier.fillMaxWidth().semantics { if (hint != null) stateDescription = hint },
        enabled = enabled, high = if (main) 56.dp else 48.dp, click = click)
}

/** Only as much room as it needs, and nothing in it. */
private fun Modifier.room() = layout { child, room -> child.measure(room).run { layout(width, height) { } } }.clearAndSetSemantics { }

// The card and the kit rows both have a 16 dp inset. Let the rows use the full card.
private fun Modifier.fieldEdge() = layout { child, room ->
    val side = 16.dp.roundToPx()
    val row = child.measure(room.offset(horizontal = side * 2))
    layout(row.width - side * 2, row.height) { row.placeRelative(-side, 0) }
}

@Composable internal fun ServerAddress(address: String, wrong: String?, change: (String) -> Unit) {
    val here = remember { BringIntoViewRequester() }
    LaunchedEffect(wrong) { if (wrong != null) { delay(120); here.bringIntoView() } }
    Entry(words(S.brain_address), address, { change(it.oneLine()) }, Modifier.bringIntoViewRequester(here), wrong = wrong,
        secret = Punctuated, keys = addressKeys, multiline = true, most = 20)
}

@Composable internal fun Sends(text: String) {
    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        if (!large) Sign(R.drawable.s_out)
        Text(text, style = Type.button, color = tones.ink)
    }
}

@Composable internal fun BrainSwitch(name: String, on: Boolean, modifier: Modifier = Modifier, text: String? = null, enabled: Boolean = true, change: (Boolean) -> Unit) {
    if (!large) Toggle(name, on, text, enabled = enabled, modifier = modifier, change = change)
    else Column(modifier.fillMaxWidth().keyFrame().toggleable(on, enabled, Role.Switch, onValueChange = change).padding(16.dp), Arrangement.spacedBy(8.dp)) {
        Text(name, style = Type.row, color = if (enabled) tones.ink else tones.second)
        if (text != null) Body(text)
        SwitchShape(on, enabled)
    }
}

@Composable internal fun Reading() {
    var show by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { delay(300); show = true }
    if (show) Row(Modifier.semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite },
        horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
        Turning(tones.second)
        Body(words(S.brain_reading))
    }
}

@Composable internal fun ScanAddress(ui: Pages, fill: (String) -> Unit) {
    val scanner = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        if (result.resultCode == Activity.RESULT_OK) {
            val address = result.data?.getStringExtra("SCAN_RESULT")?.trim().orEmpty()
            if (AddressBrain.wrong(address) == null) fill(address) else ui.show(ui.app.spoken().getString(S.brain_bad_address), true)
        }
    }
    Press(words(S.brain_scan), sign = R.drawable.s_qr, high = 48.dp, enabled = !ui.writing) {
        try {
            scanner.launch(Intent("com.google.zxing.client.android.SCAN").putExtra("SCAN_MODE", "QR_CODE_MODE"))
        } catch (_: RuntimeException) {
            ui.show(ui.app.spoken().getString(S.brain_no_scanner), true)
        }
    }
}

@Composable private fun KeyHelp(provider: AddressProvider?) {
    var open by remember(provider) { mutableStateOf(false) }
    val state = words(if (open) S.look_expanded else S.look_collapsed)
    Press(words(S.brain_where), Kind.PLAIN, Modifier.fillMaxWidth().semantics {
        stateDescription = state
        if (open) collapse { open = false; true } else expand { open = true; true }
    }, picture = { Sign(R.drawable.s_down, tones.green, 20.dp, Modifier.rotate(if (open) 180f else 0f)) }) { open = !open }
    if (open) Body(words(when (provider) {
        AddressProvider.OPENAI -> S.brain_openai_help
        AddressProvider.OPENROUTER -> S.brain_router_help
        AddressProvider.GOOGLE -> S.brain_google_help
        null -> S.brain_claude_help
    }))
}

@Composable private fun Secret(ui: Pages, secret: TextFieldState, slot: String, required: Boolean, saved: Boolean) {
    var replace by remember(saved) { mutableStateOf(saved && secret.text.isNotBlank()) }
    var confirm by remember(saved) { mutableStateOf(false) }
    var opened by remember(saved) { mutableStateOf(false) }
    BackHandler(confirm) { if (!ui.writing) confirm = false }
    val back = returnToButton(confirm)
    if (saved && !replace) {
        Body(words(S.brain_saved), color = tones.ink)
        if (confirm) {
            Notice(words(S.brain_remove_question), titleModifier = questionFocus(), button = words(S.brain_keep), more = {
                Spacer(Modifier.height(0.dp))
                Press(words(S.brain_remove), Kind.ASK, Modifier.fillMaxWidth().padding(bottom = 10.dp), high = 48.dp) {
                    ui.edit(after = { confirm = false; ui.app.lastAnswer.value = null; ui.done() }) { ui.app.keys.set(slot, null) }
                }
            }) { confirm = false }
        } else Pair(first = { Press(words(S.brain_replace), modifier = it, high = 48.dp) { replace = true; opened = true } },
            second = { Press(words(S.brain_remove), modifier = it.then(back), high = 48.dp) { confirm = true } })
        return
    }
    val focus = remember { FocusRequester() }
    val keyboard = LocalSoftwareKeyboardController.current
    val label = words(if (required) S.brain_key else S.brain_optional)
    val action = words(S.lists_app_detail, label, words(if (saved) S.brain_replace_key else S.brain_enter_key))
    val source = remember { MutableInteractionSource() }
    val focused by source.collectIsFocusedAsState()
    val typed = secret.text.length
    val state = if (typed == 0) words(S.brain_key_empty) else pluralStringResource(R.plurals.brain_key_letters, typed, typed)
    val paste = words(android.R.string.paste)
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Body(label, Modifier.clearAndSetSemantics {}, color = tones.ink)
        Box(Modifier.fillMaxWidth().then(landsHere(opened) { opened = false }).clearAndSetSemantics {
            role = Role.Button
            contentDescription = action
            // Never the key itself.
            stateDescription = state
            customActions = listOf(CustomAccessibilityAction(paste) {
                val copied = ui.app.getSystemService(ClipboardManager::class.java).primaryClip?.takeIf { it.itemCount > 0 }?.getItemAt(0)?.coerceToText(ui.app)?.trim()
                if (copied.isNullOrEmpty()) false else { secret.edit { replace(0, length, copied) }; true }
            })
            onClick {
                val ok = focus.requestFocus()
                if (ok) keyboard?.show()
                ok
            }
        }) {
            BasicSecureTextField(state = secret, textObfuscationMode = TextObfuscationMode.Hidden, interactionSource = source,
                textStyle = Type.body.copy(color = tones.ink), cursorBrush = SolidColor(tones.green),
                modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp).focusRequester(focus).tabOut().clearAndSetSemantics { hideFromAccessibility() }
                    .border(if (focused) 2.dp else 1.dp, if (focused) tones.green else tones.edge, RoundedCornerShape(16.dp)).padding(16.dp))
        }
        if (saved) Press(words(S.brain_cancel), Kind.PLAIN) { secret.edit { replace(0, length, "") }; replace = false }
    }
}
