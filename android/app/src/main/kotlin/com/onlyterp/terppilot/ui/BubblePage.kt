package com.onlyterp.terppilot.ui

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.AbsoluteAlignment
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.pluralStringResource as count
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import com.onlyterp.terppilot.R.drawable as D
import com.onlyterp.terppilot.R.plurals as P
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.bubble.HOUR
import com.onlyterp.terppilot.hands.phoneLabel
import com.onlyterp.terppilot.kit.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

import android.app.role.RoleManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.os.Build
import android.provider.Settings
import android.text.format.DateFormat
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalResources
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextAlign
import androidx.core.graphics.drawable.toBitmap
import kotlinx.coroutines.delay
import terp.core.Closed
import terp.core.Look
import java.text.Collator
import java.text.NumberFormat
import java.util.Date

@Composable internal fun bubbleSize(size: Look.Size) = words(when (size) {
    Look.Size.SMALL -> S.settings_small
    Look.Size.MEDIUM -> S.settings_medium
    Look.Size.LARGE -> S.settings_large
})

@Composable internal fun bubbleAway(until: Long, now: () -> Long = System::currentTimeMillis): Boolean {
    var away by remember(until) { mutableStateOf(until > now()) }
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { away = until > now() }
    LaunchedEffect(until, away) {
        while (away) {
            delay((until - now()).coerceIn(1L, 60000L))
            away = until > now()
        }
    }
    return away
}

/** Neither switched off nor hidden for an hour. */
@Composable internal fun bubbleThere(ui: Pages): Boolean {
    val look by ui.app.look.view.collectAsState()
    return look.showBubble && !bubbleAway(look.away)
}

@Composable internal fun fadeName(fade: Int): String = if (fade == 0) words(S.off)
    else NumberFormat.getPercentInstance(LocalConfiguration.current.locales[0]).format(fade / 100.0)

@Composable internal fun BubblePage(ui: Pages) {
    val look by ui.app.look.view.collectAsState()
    val context = LocalContext.current
    val resources = LocalResources.current
    val away = bubbleAway(look.away)
    val strong = tones.strong
    Sheet(ui, words(S.settings_bubble_preview)) {
        Rows({
            Toggle(words(S.settings_bubble_show), look.showBubble, words(S.settings_show_help), D.s_bubble, modifier = Modifier.found(ui, "bubble.show")) { on ->
                ui.look(resources.getString(if (on) S.settings_shown else S.settings_switched_off)) { it.copy(showBubble = on, away = 0L) }
            }
        })
        Box(Modifier.found(ui, "bubble.preview").fillMaxWidth().height(160.dp).clip(cardShape).border(1.dp, tones.hairline, cardShape)) {
            Column {
                for (t in listOf(Tones.day, Tones.night)) {
                    Column(Modifier.fillMaxWidth().weight(1f).background(t.canvas).padding(horizontal = 20.dp, vertical = 8.dp), verticalArrangement = Arrangement.SpaceEvenly) {
                        for (fraction in listOf(.92f, .56f, .74f)) {
                            Box(Modifier.fillMaxWidth(fraction).height(10.dp).background(t.hairline, CircleShape))
                        }
                    }
                }
            }
            val size = look.size.dp.dp
            if (look.showBubble) Box(Modifier.align(if (look.right) AbsoluteAlignment.CenterRight else AbsoluteAlignment.CenterLeft).padding(horizontal = 8.dp).size(size).background(Tones.deep.copy(alpha = if (strong) 1f else 1f - look.fade / 100f), CircleShape)
                .border(if (strong) 2.dp else 1.dp, Tones.night.edge, CircleShape), Alignment.Center) {
                Bars(Tones.lime, Modifier.size(size * .58f))
            }
        }
        BubbleGroup(ui, "bubble.side", words(S.settings_bubble_side)) {
            Segments(listOf(false to words(S.settings_left), true to words(S.settings_right)), look.right, enabled = look.showBubble, sides = true) { right ->
                if (right != look.right) ui.look(resources.getString(if (right) S.settings_moved_right else S.settings_moved_left)) { it.copy(right = right) }
            }
        }
        BubbleGroup(ui, "bubble.size", words(S.settings_size)) {
            Sizes(look.size, look.showBubble) { size, name -> if (size != look.size) ui.look(resources.getString(S.settings_sized, name)) { it.copy(size = size) } }
        }
        BubbleGroup(ui, "bubble.fade", words(S.settings_bubble_fade)) {
            if (strong) Body(words(S.settings_solid))
            else {
                val choices = (0..40 step 10).map { it to fadeName(it) }
                Segments(choices, look.fade, enabled = look.showBubble) { fade ->
                    if (fade != look.fade) ui.look(resources.getString(S.settings_faded, choices.first { it.first == fade }.second)) { it.copy(fade = fade) }
                }
                Body(words(S.settings_fade_help))
            }
        }
        Rows({
            Toggle(words(S.settings_bubble_tuck), look.tuck, words(S.settings_tuck_help), D.s_tuck, modifier = Modifier.found(ui, "bubble.tuck")) { on ->
                ui.look(resources.getString(if (on) S.settings_tucked else S.settings_untucked)) { it.copy(tuck = on) }
            }
        }, {
            Line(words(S.settings_bubble_hide), hiddenApps(look.hidden.size), D.s_hide, modifier = Modifier.found(ui, "bubble.hide")) { ui.open(Page.HideIn) }
        }, {
            val title = if (away) words(S.settings_until, DateFormat.getTimeFormat(context).format(Date(look.away))) else words(S.settings_bubble_hour)
            if (!look.showBubble) Line(words(S.settings_bubble_hour), words(S.settings_show_first), D.s_timer, modifier = Modifier.found(ui, "bubble.hour").semantics { disabled() })
            else Line(title, if (away) words(S.settings_now) else null, D.s_timer, opens = false, modifier = Modifier.found(ui, "bubble.hour")) {
                ui.look(resources.getString(if (away) S.settings_shown else S.settings_hidden)) { it.copy(away = if (away) 0L else System.currentTimeMillis() + HOUR) }
            }
        })
        if (look.showBubble) Body(words(S.settings_drag))
        val held = remember(ui.refresh, ui.decided) { context.assistantHeld() }
        val failed = words(S.assist_failed)
        val button = remember(ui.refresh, ui.decided) { context.buttonOpensAssistant() }
        AssistantSetting(held, button, Build.MANUFACTURER.equals("samsung", true), Modifier.found(ui, "bubble.assistant")) {
            if (!context.openAssistantSettings()) ui.show(failed, failed = true)
        }
    }
}

@Composable internal fun hiddenApps(size: Int) = if (size == 0) words(S.settings_none) else count(P.settings_apps, size, size)

private fun Context.assistantHeld(): Boolean? {
    val role = runCatching {
        val roles = getSystemService(RoleManager::class.java)
        if (roles.isRoleAvailable(RoleManager.ROLE_ASSISTANT)) roles.isRoleHeld(RoleManager.ROLE_ASSISTANT) else null
    }.getOrNull()
    if (role != null) return role
    return runCatching {
        val name = Settings.Secure.getString(contentResolver, "assistant") ?: return null
        ComponentName.unflattenFromString(name)?.packageName == packageName
    }.getOrNull()
}

/** What holding the power button does, or null if this phone does not tell. Samsung keeps its own setting for that. */
private fun Context.buttonOpensAssistant(): Boolean? = if (Build.MANUFACTURER.equals("samsung", true)) null
    else runCatching { Settings.Global.getString(contentResolver, "power_button_long_press")?.toInt() }.getOrNull()?.let { it == 5 }

private fun Context.openAssistantSettings() = listOf(Settings.ACTION_VOICE_INPUT_SETTINGS, Settings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS).any {
    try { startActivity(Intent(it)); true } catch (_: RuntimeException) { false }
}

/** Two things have to be set in Android: the assistant, and what the button does. It only says what opens TerpPilot once the first of them is known.
 * [button]: does holding it open the assistant? */
@Composable internal fun AssistantSetting(held: Boolean?, button: Boolean?, samsung: Boolean, modifier: Modifier = Modifier, open: () -> Unit) {
    Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Group(words(S.assist_title))
        Card {
            Column(Modifier.semantics { liveRegion = LiveRegionMode.Polite }, Arrangement.spacedBy(12.dp)) {
                Set(held, words(when (held) { true -> S.assist_on; false -> S.assist_off; null -> S.assist_unknown }))
                if (held != false) button?.let { Set(it, words(if (it) S.assist_button_on else S.assist_button_off)) }
            }
            // What the line above says is off is no way in yet.
            if (held != true) Body(words(S.assist_first))
            if (held != false) {
                if (!samsung && button == false) Body(words(S.assist_button_where))
                if (button != false) Body(words(if (button == true) S.assist_about else S.assist_if_button))
                Body(words(S.assist_corner))
            }
            if (held != true) Body(words(S.assist_cost), color = tones.ink)
            Press(words(if (held == true) S.assist_change else S.assist_choose), high = 48.dp, click = open)
            if (samsung && held != false) Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                for (line in words(S.assist_samsung).lines()) counted.matchEntire(line)?.destructured?.let { (n, text) -> Numbered(n.toInt()) { Body(text, color = tones.ink) } } ?: Body(line)
            }
        }
    }
}

/** "1. Open Settings": the steps of a text, each on a line of its own. */
private val counted = Regex("""(\p{Nd})[.)．、]\s*(.+)""")

@Composable private fun Set(done: Boolean?, text: String) = Row(Modifier.semantics(mergeDescendants = true) {}, Arrangement.spacedBy(12.dp)) {
    if (!large) FirstLine(Type.row) { Sign(when (done) { true -> D.s_check; false -> D.s_warn; null -> D.s_help }, when (done) { true -> tones.green; false -> tones.ask; null -> tones.second }) }
    Text(text.soft(), style = Type.row, color = if (done == true) tones.green else tones.ink)
}

@Composable private fun BubbleGroup(ui: Pages, id: String, title: String, content: @Composable () -> Unit) {
    Column(Modifier.fillMaxWidth().found(ui, id), verticalArrangement = Arrangement.spacedBy(8.dp)) { Group(title); content() }
}

@Composable private fun Sizes(now: Look.Size, enabled: Boolean, choose: (Look.Size, String) -> Unit) = BoxWithConstraints(Modifier.fillMaxWidth()) {
    val choices = Look.Size.entries.map { it to bubbleSize(it) }
    val ruler = rememberTextMeasurer()
    val widest = with(LocalDensity.current) { choices.maxOf { ruler.measure(it.second, Type.button, softWrap = false).size.width }.toDp() }
    if (large || maxWidth / 3 < maxOf(widest, 72.dp) + 12.dp) {
        Segments(choices, now, enabled = enabled) { choose(it, choices[it.ordinal].second) }
    } else {
        Row(Modifier.selectableGroup().clip(cardShape).background(tones.panel).border(1.dp, tones.edge, cardShape)) {
            for ((size, name) in choices) {
                val on = size == now
                val chosen = if (on && enabled) Modifier.clip(cardShape).background(tones.chosen).border(if (tones.strong) 3.dp else 2.dp, tones.green, cardShape) else Modifier
                Column(Modifier.weight(1f).then(chosen).keyFrame(cardShape).selectable(on, enabled, Role.RadioButton) { choose(size, name) }.padding(vertical = 12.dp),
                    horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Box(Modifier.height(72.dp), Alignment.Center) {
                        Box(Modifier.size(size.dp.dp).border(2.dp, if (on && enabled) tones.green else tones.edge, CircleShape), Alignment.Center) {
                            if (on) Sign(D.s_check, if (enabled) tones.green else tones.second)
                        }
                    }
                    Text(name, style = Type.button, color = if (enabled) tones.ink else tones.second, textAlign = TextAlign.Center)
                }
            }
        }
    }
}

internal data class BubbleApp(val name: String, val pack: String, val icon: ImageBitmap? = null, val locked: Boolean = false)

internal fun bubbleApps(apps: List<BubbleApp>, closed: Closed, chosen: Set<String>): List<BubbleApp> {
    val order = Collator.getInstance()
    return apps.distinctBy { it.pack }.map { it.copy(locked = closed.cover(it.name, it.pack, "") != null) }
        .sortedWith(compareByDescending<BubbleApp> { it.pack in chosen }.thenBy(order) { it.name })
}

/** With [chosen]: an app that was removed, or that only the work profile has, can still be switched off. */
private fun installed(context: Context, chosen: Set<String>): List<BubbleApp> {
    val pm = context.packageManager
    val intent = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
    val size = (36 * context.resources.displayMetrics.density).toInt()
    val here = pm.queryIntentActivities(intent, 0).asSequence().filter { it.activityInfo.exported && it.activityInfo.packageName != context.packageName }
        .distinctBy { it.activityInfo.packageName }.map { app ->
            val pack = app.activityInfo.packageName
            val name = runCatching { context.phoneLabel(app.activityInfo).trim() }.getOrNull()?.takeIf { it.isNotBlank() } ?: pack
            val icon = runCatching { app.loadIcon(pm).toBitmap(size, size).asImageBitmap() }.getOrNull()
            BubbleApp(name, pack, icon)
        }.toList()
    return withGone(here, chosen)
}

internal fun withGone(here: List<BubbleApp>, chosen: Set<String>) = here + (chosen - here.map { it.pack }.toSet()).map { BubbleApp(it, it) }

@Composable internal fun HideInPage(ui: Pages) {
    var attempt by remember { mutableIntStateOf(0) }
    val chosen = remember { ui.app.look.all.hidden }
    key(ui.refresh, attempt) {
        var apps by remember { mutableStateOf<List<BubbleApp>?>(null) }
        var failed by remember { mutableStateOf(false) }
        var damaged by remember { mutableStateOf(false) }
        var reading by remember { mutableStateOf(false) }
        LaunchedEffect(Unit) { delay(300); reading = true }
        LaunchedEffect(Unit) {
            try {
                val loaded = withContext(Dispatchers.IO) {
                    // Use one snapshot for all packages. Closed applies the same rules as it does before a tap.
                    val snapshot = terp.core.MemoryStore()
                    ui.app.store.read("closed")?.let { snapshot.write("closed", it) }
                    val closed = Closed(snapshot)
                    if (closed.damaged) null else bubbleApps(installed(ui.app, chosen), closed, chosen)
                }
                apps = loaded
                damaged = loaded == null
            } catch (cancel: kotlinx.coroutines.CancellationException) { throw cancel }
            catch (_: Exception) { failed = true }
        }
        HideList(ui, apps, failed, reading, damaged) { attempt++ }
    }
}

@Composable internal fun HideList(ui: Pages, apps: List<BubbleApp>?, failed: Boolean, reading: Boolean, damaged: Boolean = false, retry: () -> Unit) {
    val look by ui.app.look.view.collectAsState()
    val keyboard = LocalSoftwareKeyboardController.current
    var query by drafted(ui, "hide") { mutableStateOf("") }
    Typed(ui, query.isNotBlank())
    val resources = LocalResources.current
    val matches = remember(apps, query) {
        val parts = searchWords(query).split(' ')
        apps?.filter { app -> parts.all { it in searchWords(app.name) || it in searchWords(app.pack) } }.orEmpty()
    }
    val counts = remember(apps) { apps.orEmpty().groupingBy { it.name }.eachCount() }
    Sheet(ui, words(S.settings_bubble_hide)) {
        Body(words(S.settings_hide_intro), color = tones.ink)
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            if (!large) Sign(D.s_hide)
            Body(words(S.settings_hide_explain))
        }
        Row(Modifier.fillMaxWidth().keyFrame().clickable(role = Role.Button) { ui.open(Page.Private) }.heightIn(min = 48.dp).padding(vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            if (!large) Sign(D.s_lock, tones.green)
            Text(words(S.settings_private_link), Modifier.weight(1f), style = Type.button, color = tones.green)
            Sign(D.s_chevron, size = 20.dp)
        }
        Entry(words(S.settings_search_apps), query, { query = it }, named = false, shape = searchShape, sign = if (!large) D.s_search else null,
            keys = KeyboardOptions(imeAction = ImeAction.Search), actions = KeyboardActions(onSearch = { keyboard?.hide() }))
        Results(matches.size, query.isNotBlank())
        when {
            damaged -> Notice(words(S.settings_private_damaged), words(S.settings_privacy_off), words(S.settings_retry), failed = true, click = retry)
            failed -> Notice(words(S.settings_unreadable), button = words(S.settings_retry), failed = true, click = retry)
            apps == null -> if (reading) Body(words(S.settings_reading), Modifier.semantics { liveRegion = LiveRegionMode.Polite })
            matches.isEmpty() -> {
                Body(words(S.settings_empty_apps), Modifier.semantics { liveRegion = LiveRegionMode.Polite })
                if (query.isEmpty()) Press(words(S.settings_retry), click = retry)
            }
            else -> Card(pad = 0.dp, gap = 0.dp) {
                matches.forEachIndexed { i, app -> key(app.pack) {
                    if (i > 0) Box(Modifier.padding(start = if (large) 16.dp else 64.dp).fillMaxWidth().height(1.dp).background(tones.hairline))
                    val on = app.pack in look.hidden
                    val label = words(S.settings_hide_app, if (counts[app.name] == 1) app.name else words(S.lists_app_detail, app.name, app.pack))
                    // The description stands for all words in the row, so what stands below the name goes with the state.
                    val state = if (app.locked) words(if (on) S.leaves_on else S.leaves_off) + "\n" + words(S.settings_private_hidden) else null
                    val action = Modifier.semantics { contentDescription = label; state?.let { stateDescription = it } }.keyFrame(rowShape(i, matches.size)).toggleable(on, role = Role.Switch) { hide ->
                        ui.look(resources.getString(if (hide) S.settings_app_hidden else S.settings_app_shown, app.name)) {
                            it.copy(hidden = if (hide) it.hidden + app.pack else it.hidden - app.pack)
                        }
                    }
                    Column(Modifier.fillMaxWidth().then(action).heightIn(min = 64.dp).padding(horizontal = 16.dp, vertical = 12.dp), Arrangement.Center) {
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                            if (!large) {
                                if (app.icon != null) Image(app.icon, null, Modifier.size(36.dp))
                                else Sign(D.s_grid, modifier = Modifier.padding(6.dp))
                            }
                            Column(Modifier.weight(1f)) {
                                Text(app.name, Modifier.clearAndSetSemantics {}, style = Type.row, color = tones.ink)
                                if (counts[app.name] != 1) Body(app.pack)
                                if (app.locked && roomy) Body(words(S.settings_private_hidden))
                            }
                            SwitchShape(on)
                        }
                        // Beside the switch there is no room for long words then.
                        if (app.locked && !roomy) Body(words(S.settings_private_hidden))
                    }
                } }
            }
        }
        Body(words(S.settings_missing_app))
    }
}
