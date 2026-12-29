package com.onlyterp.terppilot.ui

import android.content.Intent
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource as words
import androidx.core.net.toUri
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.*
import kotlinx.coroutines.*
import terp.core.Down
import terp.core.Line.Key
import terp.core.Settings
import terp.core.Settings.BrainKind
import terp.core.brains.ChatGptPlan

// Follow the account's catalog. A new model needs no app update or guessed reasoning settings.
internal fun recommended(models: List<ChatGptPlan.Model>) = models.firstOrNull { it.suggested } ?: models.first()

internal fun ChatGptPlan.Model.levels(): Set<String>? =
    efforts.takeIf { it.isNotEmpty() }?.intersect(Settings.planEfforts.toSet())

internal fun Settings.All.usePlan(id: String, levels: Set<String>? = null) = copy(
    brain = BrainKind.CHATGPT, model = id, sees = false, pictures = false, second = null,
    planEffort = "", planFast = false, planLevels = levels
)

internal fun Settings.All.afterLogin(models: List<ChatGptPlan.Model>): Settings.All {
    val previous = models.firstOrNull { it.id == model && brain == BrainKind.CHATGPT }
    val selected = previous ?: recommended(models)
    val levels = selected.levels()
    if (previous == null) return usePlan(selected.id, levels)
    return copy(planLevels = levels, planEffort = planEffort.takeIf { levels == null || it in levels }.orEmpty())
}

internal fun effortChoices(model: ChatGptPlan.Model?, saved: Set<String>? = null): List<String> {
    val levels = model?.levels() ?: saved ?: setOf("low", "medium")
    return listOf("") + Settings.planEfforts.filter { it in levels }
}

@Composable private fun effortLabel(level: String) = words(when (level) {
    "none" -> S.look_none
    "minimal" -> S.quick_minimal
    "low" -> S.quick_low
    "medium" -> S.quick_medium
    "high" -> S.quick_high
    "xhigh" -> S.quick_xhigh
    else -> S.quick_default
})

/** Both roles offer the same controls. Only the active role is changed, never the other model. */
@Composable internal fun PlanControls(ui: Pages, model: ChatGptPlan.Model?, secondary: Boolean = false, enabled: Boolean = true) {
    val before = ui.settings
    if (secondary && before.paired()?.chatGpt != true) return
    val current = before.brainFor(secondary)
    val ready = enabled && !ui.writing
    val efforts = effortChoices(model, current.planLevels)
    var opened by remember(secondary, current.model) { mutableStateOf(false) }
    fun save(level: String, fast: Boolean) {
        if (!ready) return
        ui.change { value ->
            if (value != before) value
            else if (secondary) value.copy(second = value.second?.copy(planEffort = level, planFast = fast))
            else value.copy(planEffort = level, planFast = fast)
        }
    }
    if (efforts.size > 1 || current.planEffort.isNotEmpty()) {
        Line(words(S.quick_effort), effortLabel(current.planEffort)) { if (ready) opened = true }
        if (opened) AlertDialog(onDismissRequest = { opened = false },
            title = { Group(words(S.quick_effort)) },
            text = {
                Column(Modifier.verticalScroll(rememberScrollState()).selectableGroup()) {
                    for (level in efforts) ChoiceLine(effortLabel(level), current.planEffort == level, enabled = ready) {
                        opened = false
                        if (level != current.planEffort) save(level, current.planFast)
                    }
                }
            },
            confirmButton = { Press(words(S.cancel), Kind.PLAIN) { opened = false } })
    }
    BrainSwitch(words(S.quick_fast), current.planFast, text = words(S.quick_cost), enabled = ready) { fast ->
        save(current.planEffort, fast)
    }
}

/** In setup this replaces the picker. Successful sign-in never sends someone back through it. */
@Composable internal fun PlanChoice(ui: Pages, lost: Boolean, finishSetup: (() -> Unit)? = null) {
    val plan = ui.app.chatGpt
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val active = ui.settings.brain == BrainKind.CHATGPT
    val status by produceState<ChatGptPlan.Status?>(null, ui.refresh) {
        value = withContext(Dispatchers.IO) { plan.status() }
    }
    var work by remember { mutableStateOf<Job?>(null) }
    var signing by remember { mutableStateOf(false) }
    var available by remember { mutableStateOf(emptyList<ChatGptPlan.Model>()) }
    var message by remember { mutableIntStateOf(0) }
    var expanded by remember { mutableStateOf(false) }
    var started by remember { mutableStateOf(false) }
    var welcome by remember { mutableStateOf(false) }
    val ready = work == null && !ui.writing && !lost && status != null
    val failed = words(S.plan_failed)
    fun browse(url: String) {
        context.startActivity(Intent(Intent.ACTION_VIEW, url.toUri()).addCategory(Intent.CATEGORY_BROWSABLE))
    }
    fun load(login: Boolean, another: Boolean = false, activate: Boolean = login) {
        if (!ready) return
        signing = login
        available = emptyList()
        message = 0
        work = scope.launch {
            try {
                if (login) {
                    plan.signIn(another) { link -> withContext(Dispatchers.Main) { browse(link) } }
                    signing = false
                }
                val models = plan.models()
                available = models
                expanded = !activate
                if (activate) {
                    val firstUse = withContext(Dispatchers.IO) { plan.status().welcome }
                    ui.edit(after = {
                        if (firstUse) welcome = true else finishSetup?.invoke()
                    }) {
                        ui.app.settings.all = ui.app.settings.all.afterLogin(models)
                        ui.app.lastAnswer.value = null
                    }
                }
            } catch (_: TimeoutCancellationException) { message = S.plan_failed }
            catch (e: CancellationException) { throw e }
            catch (e: Down) {
                message = if (e.line?.key in setOf(Key.BRAIN_BUSY, Key.BRAIN_CREDIT)) S.plan_limit else S.plan_failed
            } catch (_: Exception) { message = S.plan_failed }
            finally {
                signing = false
                work = null
                ui.refresh++
            }
        }
    }
    // The user already chose ChatGPT on this setup step. Don't ask them which provider a second time.
    LaunchedEffect(ready) {
        if (finishSetup != null && ready && !started) {
            started = true
            load(status?.connected != true, activate = true)
        }
    }
    fun signOut() {
        if (!ready) return
        var revoked = false
        ui.edit(after = {
            available = emptyList()
            message = if (revoked) 0 else S.plan_local_only
        }) {
            val old = ui.app.settings.all
            if (old.brain == BrainKind.CHATGPT) {
                ui.app.settings.all = old.copy(brain = BrainKind.NONE, model = "", sees = false, pictures = false,
                    planEffort = "", planFast = false, planLevels = null)
                ui.app.lastAnswer.value = null
            }
            if (old.second?.chatGpt == true && old.brain != BrainKind.CHATGPT) {
                ui.app.settings.all = old.copy(second = null)
            }
            revoked = runBlocking { plan.signOut() }
        }
    }
    if (welcome && active) {
        fun dismiss() {
            welcome = false
            scope.launch {
                try { plan.welcomed() }
                catch (e: CancellationException) { throw e }
                catch (_: Exception) { ui.show(failed, failed = true) }
                ui.refresh++
                finishSetup?.invoke()
            }
        }
        AlertDialog(onDismissRequest = { dismiss() }, title = { Group(words(S.plan_active)) },
            text = { Body(words(S.quick_ready) + "\n\n" + ui.settings.model) },
            confirmButton = { Press(words(S.done)) { dismiss() } })
    }
    Card(Modifier.fillMaxWidth().found(ui, "thinking.chatgpt"), chosen = active) {
        Group(words(if (active && status?.connected == true) S.plan_active else S.plan_name))
        if (!active) Body(words(S.plan_more))
        if (message != 0) Body(words(message))
        when {
            work != null -> {
                Body(words(if (signing) S.plan_wait else S.plan_choose))
                Press(words(S.cancel), Kind.PLAIN) { work?.cancel() }
            }
            status == null -> Reading()
            status?.connected != true -> {
                Press(words(S.plan_continue), Kind.MAIN, enabled = ready) { load(true) }
                if (status?.registered == true) Press(words(S.plan_another), Kind.PLAIN, enabled = ready) {
                    load(true, another = true)
                }
            }
            else -> {
                if (active) {
                    val selected = available.find { it.id == ui.settings.model }
                    Body(if (selected?.suggested == true) words(S.quick_pick, selected.title) else selected?.title ?: ui.settings.model)
                    PlanControls(ui, selected)
                    if (finishSetup != null) Press(words(S.setup_continue), Kind.MAIN, enabled = ready, click = finishSetup)
                } else Press(words(S.plan_open), Kind.MAIN, enabled = ready) { load(false, activate = true) }
                if (expanded && available.isNotEmpty()) {
                    val best = recommended(available)
                    for (model in listOf(best) + available.filterNot { it.id == best.id }) {
                        val selected = active && ui.settings.model == model.id
                        ChoiceCard(if (model.suggested) words(S.quick_pick, model.title) else model.title, model.id, selected) {
                            if (ready && !selected) {
                                ui.change {
                                    ui.app.lastAnswer.value = null
                                    it.usePlan(model.id, model.levels())
                                }
                            }
                            expanded = false
                        }
                    }
                }
                Press(words(if (message != 0) S.plan_retry else S.quick_more), Kind.PLAIN, enabled = ready) {
                    if (available.isEmpty() || message != 0) load(false, activate = !active)
                    else expanded = !expanded
                }
                if (message != 0) Press(words(S.plan_continue), enabled = ready) { load(true) }
                Press(words(S.plan_sign_out), Kind.PLAIN, enabled = ready) { signOut() }
            }
        }
        if (status?.connected == true || message == S.plan_local_only) Press(words(S.plan_manage), Kind.PLAIN) {
            try { browse("https://chatgpt.com/settings/usage") } catch (_: Exception) { message = S.plan_failed }
        }
    }
}
