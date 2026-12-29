package com.onlyterp.terppilot.ui

import android.content.Intent
import androidx.compose.runtime.*
import androidx.compose.ui.unit.dp
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource as words
import androidx.core.net.toUri
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.*
import kotlinx.coroutines.*
import terp.core.Settings
import terp.core.addressKey
import terp.core.brains.AddressBrain
import terp.core.brains.ChatGptPlan

internal fun Settings.All.canPair() = model.isNotBlank() && when (brain) {
    Settings.BrainKind.ADDRESS -> AddressBrain.wrong(address) == null &&
        (localAddress(address) || terp.core.brains.AddressProvider.at(address) != null)
    Settings.BrainKind.CHATGPT, Settings.BrainKind.ANTHROPIC -> true
    Settings.BrainKind.NONE -> false
}

internal fun Settings.All.paired() = second?.takeIf {
    canPair() && it.model.isNotBlank() && when {
        it.chatGpt -> it.address.isEmpty() && (brain != Settings.BrainKind.CHATGPT || it.model != model)
        it.address.isEmpty() -> brain == Settings.BrainKind.ADDRESS && localAddress(address) && it.model != model
        else -> catalogAddress(it.address) == it.address && !ModelPick(it.address, it.model).selected(this)
    }
}

/** The secondary only answers questions. It never gets a picture or an action plan. */
internal fun Settings.All.brainFor(thinking: Boolean): Settings.All {
    val other = paired()?.takeIf { thinking } ?: return this
    if (other.chatGpt) return usePlan(other.model, other.planLevels).copy(
        address = "", planEffort = other.planEffort, planFast = other.planFast)
    return copy(brain = Settings.BrainKind.ADDRESS, address = other.address.ifEmpty { address },
        model = other.model, sees = false, pictures = false, second = null)
}

internal fun ChatGptPlan.Model.asSecond(previous: Settings.Second?): Settings.Second {
    val supported = levels()
    if (previous?.chatGpt != true || previous.model != id) return Settings.Second(id, true, planLevels = supported)
    return previous.copy(planLevels = supported,
        planEffort = previous.planEffort.takeIf { supported == null || it in supported }.orEmpty())
}

@Composable internal fun SecondChoice(ui: Pages, lost: Boolean, cloud: Boolean) {
    val choice = ui.settings
    val selected = choice.paired()
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val plan = ui.app.chatGpt
    var loading by remember { mutableStateOf<Job?>(null) }
    var options by remember { mutableStateOf(emptyList<Settings.Second>()) }
    var issue by remember { mutableIntStateOf(0) }

    val ready = !ui.writing && loading == null
    fun choose(second: Settings.Second?) {
        if (!ready) return
        options = emptyList()
        issue = 0
        ui.change {
            if (it != choice) it else {
                val next = it.copy(second = second)
                if (second != null && next.paired() == null) it else next
            }
        }
    }
    fun catalog(chatGpt: Boolean) {
        if (!ready) return
        issue = 0
        options = emptyList()

        loading = scope.launch {
            try {
                val models = withContext(Dispatchers.IO) {
                    if (chatGpt) {
                        if (!plan.status().connected) plan.signIn { link ->
                            withContext(Dispatchers.Main) {
                                context.startActivity(Intent(Intent.ACTION_VIEW, link.toUri()).addCategory(Intent.CATEGORY_BROWSABLE))
                            }
                        }
                        val all = plan.models().filterNot { choice.brain == Settings.BrainKind.CHATGPT && it.id == choice.model }
                        if (all.isEmpty()) emptyList() else (listOf(recommended(all)) + all).distinctBy { it.id }.map { it.asSecond(selected) }
                    } else {
                        AddressBrain.models(choice.address, ui.app.keys.get(choice.addressKey())).filter { it != choice.model }
                            .map { Settings.Second(it, false) }
                    }
                }
                if (models.isEmpty()) issue = S.second_missing
                else options = models
            } catch (_: TimeoutCancellationException) { issue = S.plan_failed }
            catch (cancel: CancellationException) { throw cancel }
            catch (_: Exception) { issue = if (chatGpt) S.plan_failed else connectionFailure(choice.address) }
            finally {
                loading = null
                ui.refresh++
            }
        }
    }
    if (cloud && selected?.chatGpt == true && options.isEmpty()) {
        Card(pad = 0.dp, gap = 0.dp) {
            PlanControls(ui, null, secondary = true, enabled = ready && !lost)
        }
    }
    if (selected != null) Press(words(S.second_off), Kind.PLAIN, enabled = ready) { choose(null) }
    if (cloud) {
        Body(words(S.second_cloud_info))
        Press(words(S.second_cloud), Kind.MAIN, enabled = ready && !lost) { catalog(true) }
    } else {
        LocalModels(ui, enabled = ready, secondary = true)
        if (choice.brain == Settings.BrainKind.ADDRESS && localAddress(choice.address)) {
            val hasKey by produceState(false, choice.address, ui.refresh) {
                value = withContext(Dispatchers.IO) { !ui.app.keys.get(choice.addressKey()).isNullOrBlank() }
            }
            if (hasKey) Press(words(S.second_server), enabled = ready && !lost) { catalog(false) }
        }
    }
    if (loading != null) {
        Body(words(S.plan_choose))
        Press(words(S.cancel), Kind.PLAIN) { loading?.cancel() }
    }
    if (issue != 0) Body(words(issue))
    if (options.isNotEmpty()) {
        Group(words(if (cloud) S.plan_name else S.brain_server))
        for (option in options) {
            val same = selected?.model == option.model && selected.chatGpt == option.chatGpt && selected.address == option.address
            ChoiceCard(option.model, words(if (cloud) S.plan_name else S.brain_server), same) {
                choose(option)
            }
        }
        Press(words(S.cancel), Kind.PLAIN) { options = emptyList() }
    }
}
