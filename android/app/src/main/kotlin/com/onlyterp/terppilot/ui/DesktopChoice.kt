package com.onlyterp.terppilot.ui

import android.net.nsd.NsdManager
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleResumeEffect
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.spoken
import kotlinx.coroutines.*
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import terp.core.Settings
import terp.core.Trouble
import terp.core.addressKey

@Composable internal fun SavedCatalog(ui: Pages): List<String> {
    val urls by produceState(emptyList<String>(), ui.refresh) {
        value = withContext(Dispatchers.IO) {
            try { savedServers(ui.app.store) } catch (_: Trouble) { emptyList() }
        }
    }
    return urls
}

@Composable internal fun PinAddress(ui: Pages, url: String, saved: List<String>) {
    val valid = catalogAddress(url) ?: return
    val pinned = valid in saved
    if (!pinned && saved.size >= maxSavedServers) return
    Press(words(if (pinned) S.leaves_forget else S.catalog_pin), Kind.PLAIN, enabled = !ui.writing) {
        ui.edit(stops = false) { pinServer(ui.app.store, valid, !pinned) }
    }
}

private class CatalogSession(private val scope: CoroutineScope) {
    private val limit = Semaphore(3)
    private val requested = mutableSetOf<String>()
    val results = mutableStateMapOf<String, List<String>>()
    var announced by mutableStateOf(emptyList<Advertised>())
    var searching by mutableStateOf(true)
    var pending by mutableIntStateOf(0)

    fun request(raw: String) {
        val url = catalogAddress(raw) ?: return
        if (requested.size >= 32 || !requested.add(url)) return
        pending++
        scope.launch {
            try {
                val ids = limit.withPermit { catalogModels(url) }
                ensureActive()
                results[url] = ids
            } finally { pending-- }
        }
    }
}

/** One foreground session, shared layout for the Brain picker and the manual connection screen. */
@Composable internal fun LocalModels(ui: Pages, enabled: Boolean = !ui.writing,
    secondary: Boolean = false, heading: Modifier = Modifier, fill: ((String, String) -> Unit)? = null) {
    val context = LocalContext.current
    val saved = SavedCatalog(ui)
    val current = ui.settings.takeIf { it.brain == Settings.BrainKind.ADDRESS }?.address?.let(::catalogAddress)
    val paired = ui.settings.paired()
    val extra = paired?.address?.takeIf { it.isNotEmpty() }
    val known = catalogAddresses(ui.settings, saved)
    val scope = rememberCoroutineScope()
    var session by remember { mutableStateOf<CatalogSession?>(null) }
    var retry by remember { mutableIntStateOf(0) }
    var choice by remember { mutableStateOf<ModelPick?>(null) }
    LifecycleResumeEffect(retry) {
        val child = CoroutineScope(scope.coroutineContext + SupervisorJob(scope.coroutineContext[Job]))
        val run = CatalogSession(child)
        session = run
        val scan = context.getSystemService(NsdManager::class.java)?.let { manager ->
            Nearby(manager, false) { found ->
                run.announced = found
                found.forEach { run.request(it.url) }
            }
        }
        scan?.start()
        child.launch { delay(12_000); scan?.stop(); run.searching = false }
        onPauseOrDispose { child.cancel(); scan?.stop(); session = null; choice = null }
    }
    LaunchedEffect(session, known) { known.forEach { session?.request(it) } }

    val run = session ?: return
    val advertised = run.announced.associate { it.url to it.name }
    val urls = (known + advertised.keys).distinct().sortedWith(compareBy({ run.results[it].isNullOrEmpty() }, { modelSource(it) }))
    Row(heading.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        val title = if (fill != null) words(S.catalog_title) else
            words(if (secondary) S.role_second else S.role_first) + " · " + words(S.catalog_title)
        Group(title, Modifier.weight(1f))
        RoundPress(R.drawable.s_repeat, words(S.brain_check_again), tint = tones.green, enabled = enabled) { retry++ }
    }
    for (url in urls) key(url) {
        val group = when (modelSource(url)) {
            Source.LOOPBACK -> words(S.catalog_pc)
            Source.TAILSCALE -> "Tailscale"
            Source.LAN -> words(S.catalog_lan)
        }
        val full = run.results[url]
        val ids = full?.filterNot { secondary && ModelPick(url, it).selected(ui.settings) }
        val label = advertised[url].orEmpty()
        Card(pad = 0.dp, gap = 0.dp) {
            Column(Modifier.padding(horizontal = 16.dp, vertical = 8.dp)) {
                Group(if (label.isEmpty()) group else "$group · $label")
                Body(addressLabel(url))
            }
            if (ids == null) Body(words(S.nearby_looking), Modifier.padding(16.dp))
            else if (ids.isEmpty() && !full.isNullOrEmpty()) {
                Body(words(S.second_missing), Modifier.padding(16.dp))
            } else if (ids.isEmpty()) {
                val model = if (url == current) ui.settings.model else if (url == extra) paired?.model else null
                Line(model?.let { words(S.brain_offline, it) } ?: words(S.brain_not_checked),
                    words(if (modelSource(url) == Source.LOOPBACK) S.brain_loopback_error else S.brain_server), opens = fill == null) {
                    if (enabled) {
                        if (fill == null) ui.open(Page.Server, url + if (secondary) " second" else "") else fill(url, "")
                    }
                }
            } else {
                var count by remember { mutableIntStateOf(4) }
                for (id in ids.take(count)) key(id) {
                    val pick = ModelPick(url, id)
                    val selected = if (secondary) pick.isSecond(ui.settings) else pick.selected(ui.settings)
                    Line(pick.id, null, modifier = Modifier.semantics { this.selected = selected },
                        end = {
                            if (selected) Sign(R.drawable.s_check, tones.green)
                            else Sign(R.drawable.s_chevron, size = 20.dp)
                        }) {
                        if (enabled) {
                            if (fill == null) choice = pick else fill(url, id)
                        }
                    }
                }
                if (ids.size > count) Press(words(S.brain_more), Kind.PLAIN) { count += 12 }
            }
            if (url in saved) PinAddress(ui, url, saved)
        }
    }
    if (run.searching || run.pending > 0) Body(words(S.nearby_looking))
    else if (urls.isEmpty()) Body(words(S.nearby_none))
    if (fill == null) {
        Press(words(S.catalog_add), sign = R.drawable.s_plus, enabled = enabled,
            modifier = Modifier.fillMaxWidth().found(ui, "thinking.server")) {
            ui.open(Page.Server, if (secondary) "second" else "")
        }
        Body(words(S.catalog_hint))
    }
    choice?.let { pick -> key(pick) { ConfirmModel(ui, pick, secondary) { choice = null } } }
}

@Composable private fun ConfirmModel(ui: Pages, pick: ModelPick, secondary: Boolean, dismiss: () -> Unit) {
    val scope = rememberCoroutineScope()
    var checking by remember { mutableStateOf(false) }
    var issue by remember { mutableIntStateOf(0) }
    val active = if (secondary) pick.isSecond(ui.settings) else pick.selected(ui.settings)
    val before = ui.settings
    AlertDialog(onDismissRequest = { if (!ui.writing) dismiss() },
        title = { Group(words(if (secondary) S.role_second else S.role_first) + " · " + pick.id) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Body(addressLabel(pick.url))
                if (issue != 0) Notice(words(S.brain_not_checked), words(issue), failed = true)
                if (pick.url.startsWith("http:", true)) Notice(words(httpWarning(pick.url)))
                Sends(words(S.brain_sends, addressLabel(hostOf(pick.url))))
                Body(words(S.brain_facts))
            }
        },
        confirmButton = {
            Press(if (active) words(S.brain_check_again) else words(S.brain_use, pick.id), Kind.MAIN,
                enabled = !checking && !ui.writing, busy = checking) {
                checking = true
                scope.launch {
                    try {
                        val ids = catalogModels(pick.url)
                        val next = if (secondary) pick.asSecond(before, ids) else pick.verified(before, ids)
                        if (next == null || ui.settings != before) {
                            issue = if (ids.isEmpty()) connectionFailure(pick.url) else S.brain_mismatch
                            return@launch
                        }
                        val slot = before.copy(address = pick.url).addressKey()
                        val keyed = withContext(Dispatchers.IO) { !ui.app.keys.get(slot).isNullOrBlank() }
                        if (keyed) { issue = S.brain_saved; return@launch }
                        if (active) {
                            dismiss()
                            ui.show(pick.id)
                            return@launch
                        }
                        ui.edit(after = {
                            if (!secondary) {
                                ui.app.lastAnswer.value = null
                                ui.brainThere = System.currentTimeMillis()
                            }
                            dismiss()
                            ui.show(ui.app.spoken().getString(if (secondary) S.role_second else S.role_first) + " · " + pick.id)
                        }) {
                            if (ui.app.settings.all != before || !ui.app.keys.get(slot).isNullOrBlank())
                                throw Trouble(ui.app.spoken().getString(S.brain_not_checked))
                            ui.app.settings.all = next
                        }
                    } catch (_: Trouble) { issue = S.brain_keys_lost }
                    finally { checking = false }
                }
            }
        },
        dismissButton = {
            if (issue == S.brain_saved && !secondary) Press(words(S.brain_server), Kind.PLAIN) {
                dismiss()
                ui.open(Page.Server, pick.url)
            } else Press(words(S.cancel), Kind.PLAIN, enabled = !ui.writing) { dismiss() }
        })
}
