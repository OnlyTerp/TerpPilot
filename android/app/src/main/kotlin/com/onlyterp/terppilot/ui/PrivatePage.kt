package com.onlyterp.terppilot.ui

import android.content.Context
import android.content.Intent
import android.content.pm.LauncherApps
import android.graphics.drawable.Drawable
import android.os.Process
import android.os.UserManager
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.core.graphics.drawable.toBitmap
import com.onlyterp.terppilot.R.drawable as D
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.hands.phoneLabel
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.spoken
import java.net.IDN
import java.net.URI
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import terp.core.Closed
import terp.core.Closed.Shut
import terp.core.MemoryStore
import terp.core.Trouble
import terp.core.flat

/** Never keep a pasted login, path, query, fragment or port. */
internal fun website(input: String): Shut? = runCatching {
    val text = input.trim()
    val url = URI(if ("://" in text) text else "https://" + text.removePrefix("//"))
    require(url.scheme.lowercase() in setOf("http", "https"))
    val authority = url.rawAuthority.substringAfterLast('@')
    if (':' in authority) require(authority.substringAfter(':').toIntOrNull() in 1..65535)
    val raw = authority.substringBefore(':')
    val name = IDN.toASCII(raw, IDN.USE_STD3_ASCII_RULES).lowercase()
    val host = URI("https://" + name).host.trimEnd('.').removePrefix("www.")
    require('.' in host && host.length <= 253)
    Shut(host)
}.getOrNull()

internal data class App(val item: Shut, val work: Boolean, val icon: () -> Drawable)

/** TerpPilot knows an app by its package, so one that is in two profiles counts once, with its personal name. */
internal fun List<App>.once() = sortedBy { it.work }.distinctBy { it.item.pack }

/** What can still be added. It is found by the name in either profile. */
internal fun choices(apps: List<App>, saved: List<Shut>, query: String): List<App> {
    val taken = saved.mapNotNull { it.pack }.toSet()
    val meant = apps.filter { it.item.name.contains(query.trim(), true) || it.item.pack.orEmpty().contains(query.trim(), true) }.map { it.item.pack }.toSet()
    return apps.once().filter { it.item.pack !in taken && it.item.pack in meant }.sortedBy { it.item.name.lowercase() }
}

private fun Context.installed(): List<App> {
    val launcher = getSystemService(LauncherApps::class.java)
    val users = getSystemService(UserManager::class.java)
    val mine = Process.myUserHandle()
    val always = Closed(MemoryStore())
    val intent = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
    val pm = packageManager
    val managed = users.isManagedProfile
    val here = pm.queryIntentActivities(intent, 0).filter { it.activityInfo.exported }.distinctBy { it.activityInfo.packageName }.map { info ->
        val pack = info.activityInfo.packageName
        App(Shut(phoneLabel(info.activityInfo).flat.ifBlank { pack }, pack), managed) { info.loadIcon(pm) }
    }
    val profiles = try { launcher.profiles } catch (_: SecurityException) { emptyList() }
    val others = profiles.filter { it != mine }.flatMap { user ->
        val activities = try { launcher.getActivityList(null, user) } catch (_: SecurityException) { emptyList() }
        activities.distinctBy { it.componentName.packageName }.map { info ->
            val pack = info.componentName.packageName
            App(Shut(info.label.toString().flat.ifBlank { pack }, pack), true) { info.getBadgedIcon(0) }
        }
    }
    return (here + others).filter { app ->
        val pack = app.item.pack.orEmpty()
        pack != packageName && always.cover(app.item.name, pack, "") == null
    }.sortedBy { it.item.name.lowercase() }
}

@Composable private fun AppIcon(app: App?, site: Boolean = false) {
    val size = with(LocalDensity.current) { 24.dp.roundToPx() }
    val image by produceState<androidx.compose.ui.graphics.ImageBitmap?>(null, app, size) {
        value = withContext(Dispatchers.IO) {
            runCatching { app?.icon?.invoke()?.toBitmap(size, size)?.asImageBitmap() }.getOrNull()
        }
    }
    // A lock says that an app is private. Until the picture of an app is read there is only its place, and not an empty box: that would be something to tick.
    if (site) Sign(D.s_globe) else if (app == null) Sign(D.s_lock)
    else image?.let { Image(it, null, Modifier.size(24.dp)) } ?: Spacer(Modifier.size(24.dp).background(tones.neutral, CircleShape))
}

@Composable private fun App.description(available: Dp? = null) = words(if (work) S.lists_work else S.lists_personal, addressText(item.pack.orEmpty(), available)).replace(" · ", "\n")

@Composable private fun AskToRemove(ui: Pages, item: Shut, apps: List<App>, dismiss: () -> Unit) {
    val changed = words(S.lists_changed)
    val name = if (item.pack == null) item.name else words(S.lists_app_detail, item.name, item.pack.orEmpty())
    // It counts for the app in every profile, also when the list of the apps isn't there yet or a profile didn't say what it has.
    val users = LocalContext.current.getSystemService(UserManager::class.java)
    val both = item.pack != null && (apps.count { it.item.pack == item.pack } > 1 || remember { runCatching { users.userProfiles.size > 1 }.getOrDefault(true) })
    ListQuestion(words(if (both) S.lists_allow_both else S.lists_allow_question, name), words(S.lists_keep_private), words(S.lists_allow), dismiss) {
        dismiss()
        ui.note = null
        val allowed = ui.app.spoken().getString(S.lists_allowed, item.name)
        ui.edit(after = {
            ui.show(allowed, current = { closed.read()?.none { it.sameAs(item) } == true }, gone = true) {
                edit(after = { done() }) {
                    synchronized(app.store) {
                        if (app.closed.all.any { it.sameAs(item) }) throw Trouble(changed)
                        app.closed.add(item)
                    }
                }
            }
        }) { if (!ui.app.closed.remove(item)) throw Trouble(changed) }
    }
}

/** What somebody may want to take off the list. "Undo" holds on to it, so it stays the same one when the list changes. */
@Composable private fun removal(ui: Pages, saved: List<Shut>, apps: List<App>): MutableState<Shut?> {
    val removing = rotating("allow") { mutableStateOf<Shut?>(null) }
    LaunchedEffect(saved) { if (removing.value !in saved) removing.value = null }
    removing.value?.takeIf { it in saved }?.let { AskToRemove(ui, it, apps) { removing.value = null } }
    return removing
}

private fun Shut.sameAs(item: Shut) = pack == item.pack && (pack != null || name.equals(item.name, true))

private fun Pages.protect(item: Shut, removing: MutableState<Shut?>, gone: Boolean = false, added: () -> Unit = {}) {
    val exists = app.spoken().getString(S.lists_exists)
    val failed = app.spoken().getString(S.lists_failed_list)
    edit(after = {
        added()
        show(app.spoken().getString(S.lists_added, item.name), current = { item in closed.all }, gone = gone) { removing.value = item }
    }) {
        synchronized(app.store) {
            if (app.closed.all.any { it.sameAs(item) }) throw Trouble(exists)
            app.closed.add(item)
            if (item !in app.closed.all) throw Trouble(failed)
        }
    }
}

@Composable private fun Sites(input: String, change: (String) -> Unit, saved: List<Shut>, title: Modifier = Modifier, add: (Shut) -> Unit) {
    var error by remember(input) { mutableIntStateOf(0) }
    Group(words(S.lists_sites), title.padding(bottom = 8.dp))
    Card {
        @Composable fun Field(modifier: Modifier) = Entry(words(S.lists_address), input, { change(it.oneLine()) }, modifier, wrong = if (error == 0) null else words(error),
            secret = Punctuated, keys = addressKeys, multiline = true, most = 20)
        @Composable fun Add(modifier: Modifier) = Press(words(S.lists_add), modifier = modifier, high = 48.dp) {
            val item = website(input)
            when {
                item == null -> error = S.lists_invalid
                item in saved -> error = S.lists_exists
                else -> add(item)
            }
        }
        BoxWithConstraints {
            if (roomy && maxWidth >= 288.dp && error == 0) {
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.Bottom) {
                    Field(Modifier.weight(1f))
                    Add(Modifier.padding(bottom = 4.dp))
                }
            } else Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Field(Modifier.fillMaxWidth())
                Add(Modifier.fillMaxWidth())
            }
        }
        Body(words(S.lists_example))
        Body(words(S.lists_site_help))
    }
}

private fun Shut.site() = pack == null && website(name) != null

@Composable private fun Saved(item: Shut, apps: List<App>, asking: Boolean = false, button: Modifier = Modifier, remove: () -> Unit) {
    val app = apps.firstOrNull { it.item.pack == item.pack }
    val detail = when {
        app == null -> item.pack
        apps.count { it.item.pack == item.pack } > 1 -> words(S.lists_profiles, item.pack.orEmpty())
        apps.count { it.item.name.equals(app.item.name, true) } > 1 -> app.description()
        else -> null
    }
    val label = words(S.lists_allow) + " · " + if (detail != null) words(S.lists_app_detail, item.name, detail) else item.name
    BoxWithConstraints(Modifier.padding(horizontal = 16.dp, vertical = 8.dp)) {
        val stack = !roomy || maxWidth < 280.dp || detail != null
        @Composable fun Name() = Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            if (!large) AppIcon(app, item.site())
            Column {
                Text(item.name, Modifier.semantics { heading() }, style = Type.row, color = tones.ink)
                if (detail != null) Body(detail)
            }
        }
        @Composable fun Remove(modifier: Modifier) =
            Press(words(S.lists_allow), modifier = modifier.then(returnToButton(asking)).then(button).semantics { contentDescription = label }, high = 48.dp, click = remove)
        if (stack) Column(verticalArrangement = Arrangement.spacedBy(8.dp)) { Name(); Remove(Modifier.fillMaxWidth()) }
        else Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.weight(1f)) { Name() }
            Remove(Modifier)
        }
    }
}

@Composable private fun Damage(ui: Pages) = Sheet(ui, words(S.lists_private)) {
    Notice(words(S.lists_blocked), words(S.lists_damaged), words(S.lists_retry), failed = true, sign = D.s_lock) { ui.refresh++ }
    Press(words(S.lists_start), Kind.PLAIN) { ui.open(Page.NewPrivate) }
}

@Composable internal fun PrivatePage(ui: Pages) {
    val title = words(S.access_name)
    val saved = readList(ui, title, { Damage(ui) }) { ui.app.closed.read() } ?: return
    val installed by produceState(emptyList<App>(), ui.refresh) {
        value = withContext(Dispatchers.IO) { runCatching { ui.app.installed() }.getOrDefault(emptyList()) }
    }
    val (sites, apps) = saved.partition { it.site() }
    var input by waiting(ui, "site", "")
    Typed(ui, input.isNotBlank())
    val question = removal(ui, saved, installed)
    var removing by question
    @Composable fun Always() = Card(pad = 0.dp) { Line(words(S.lists_always), words(S.lists_always_detail), D.s_lock) }
    // In large text that card alone fills the screen. What somebody can do here comes first then.
    val after = large
    ListSheet(ui, title, state = lead(ui, "private.websites", 2 + apps.size + if (after) 1 else 0)) {
        item {
            Column(Modifier.padding(bottom = 16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                Body(words(S.lists_privacy))
                if (!after) Always()
                Press(words(S.access_block), Kind.MAIN, Modifier.fillMaxWidth().found(ui, "private.add"), sign = D.s_plus) { ui.open(Page.AddPrivate) }
                if (apps.isEmpty()) Body(words(S.lists_private_empty)) else Group(words(S.lists_private))
            }
        }
        itemsIndexed(apps) { i, item -> ListRow(i, apps.size, signs = true, inset = 56.dp) { Saved(item, installed, removing == item) { removing = item } } }
        if (after) item { Box(Modifier.padding(top = if (apps.isEmpty()) 0.dp else 16.dp)) { Always() } }
        item("sites") {
            Column(Modifier.padding(vertical = 16.dp).found(ui, "private.websites")) {
                Sites(input, { input = it }, saved) { item ->
                    val entered = input
                    ui.protect(item, question) { if (input == entered) input = "" }
                }
            }
        }
        itemsIndexed(sites) { i, item -> ListRow(i, sites.size, signs = true) { Saved(item, installed, removing == item) { removing = item } } }
    }
}

private fun LazyListScope.chooser(apps: List<App>, saved: List<Shut>, query: String, change: (String) -> Unit, select: (Shut) -> Unit) {
    val hits = choices(apps, saved, query)
    val names = apps.once().groupingBy { it.item.name.lowercase() }.eachCount()
    val packs = apps.groupingBy { it.item.pack }.eachCount()
    item("find") {
        Column(Modifier.padding(bottom = 16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            val keyboard = LocalSoftwareKeyboardController.current
            Entry(words(S.lists_find), query, change, sign = D.s_search, shape = searchShape,
                keys = KeyboardOptions(imeAction = ImeAction.Search), actions = KeyboardActions(onSearch = { keyboard?.hide() }))
            Body(words(S.lists_tap))
            Results(hits.size, query.isNotBlank())
            if (hits.isEmpty()) Body(words(S.lists_none), Modifier.semantics { liveRegion = LiveRegionMode.Polite })
        }
    }
    itemsIndexed(hits) { i, app ->
        val item = app.item
        ListRow(i, hits.size, signs = true, inset = 56.dp) {
            val duplicate = names.getValue(item.name.lowercase()) > 1
            val both = packs.getValue(item.pack) > 1
            Column(Modifier.fillMaxWidth().keyFrame().clickable(role = Role.Button) { select(item) }.heightIn(min = 56.dp)
                .padding(horizontal = 16.dp, vertical = 8.dp), verticalArrangement = Arrangement.Center) {
                Row(horizontalArrangement = Arrangement.spacedBy(16.dp), verticalAlignment = Alignment.CenterVertically) {
                    if (!large) AppIcon(app)
                    Column(Modifier.weight(1f)) {
                        Text(item.name, style = Type.row, color = tones.ink)
                        if (duplicate) BoxWithConstraints {
                            Body(if (both) words(S.lists_profiles, addressText(item.pack.orEmpty(), maxWidth)) else app.description(maxWidth))
                        } else if (both) Body(words(S.lists_both))
                    }
                    Sign(D.s_plus, tones.green)
                }
            }
        }
    }
}

@Composable internal fun AddPrivatePage(ui: Pages) {
    val title = words(S.lists_add_app)
    val saved = readList(ui, title, { Damage(ui) }) { ui.app.closed.read() } ?: return
    val apps = readList(ui, title) { ui.app.installed() } ?: return
    AddPrivate(ui, saved, apps)
}

@Composable internal fun AddPrivate(ui: Pages, saved: List<Shut>, apps: List<App>) {
    var query by drafted(ui, "apps") { mutableStateOf("") }
    Typed(ui, query.isNotBlank())
    val removing = removal(ui, saved, apps)
    ListSheet(ui, words(S.lists_add_app)) {
        chooser(apps, saved, query, { query = it }) { item -> ui.protect(item, removing, gone = true) }
    }
}

@Composable internal fun NewPrivatePage(ui: Pages, start: List<Shut> = emptyList()) {
    val title = words(S.lists_start)
    val draft = drafted(ui, "private") { start.toMutableStateList() }
    var query by drafted(ui, "apps") { mutableStateOf("") }
    var input by drafted(ui, "site") { mutableStateOf("") }
    Typed(ui, draft != start || query.isNotBlank() || input.isNotBlank())
    val apps = readList(ui, title) { ui.app.installed() } ?: return
    val failed = words(S.lists_failed_list)
    val pending = words(S.lists_pending)
    val added = words(S.lists_draft)
    val removed = words(S.lists_undraft)
    // Where TalkBack goes on after "Remove": the next one, or what comes below the list once it is empty.
    var next by remember { mutableStateOf<Shut?>(null) }
    var empty by remember { mutableStateOf(false) }
    val state = rememberLazyListState()
    val scope = rememberCoroutineScope()
    ListSheet(ui, title, state = state) {
        item { Body(words(S.lists_replace), Modifier.padding(bottom = 16.dp), color = tones.ink) }
        itemsIndexed(draft) { i, item -> ListRow(i, draft.size, signs = true, inset = 56.dp) {
            Saved(item, apps, button = landsHere(next == item) { next = null }) {
                draft.remove(item)
                next = draft.getOrNull(i.coerceAtMost(draft.lastIndex))
                empty = draft.isEmpty()
                ui.show(removed)
            }
        } }
        // They come with the first entry, below what they are about. Before that, "back" is the way out.
        if (draft.isNotEmpty()) item {
            Column(Modifier.padding(top = 16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Press(words(S.lists_use_new), Kind.MAIN, enabled = !ui.writing) {
                    val next = draft.toList()
                    if (input.isNotBlank()) ui.show(pending, failed = true)
                    else ui.edit(after = { ui.back(); ui.done() }) { if (!ui.app.closed.replaceDamaged(next)) throw Trouble(failed) }
                }
                Press(words(S.lists_cancel)) { ui.back() }
            }
        }
        item("sites") {
            Column(Modifier.padding(vertical = 16.dp)) {
                Sites(input, { input = it }, draft, landsHere(empty) { empty = false }) { draft.add(it); input = ""; ui.show(added) }
            }
        }
        chooser(apps, draft, query, { query = it }) { item ->
            if (draft.none { it.pack == item.pack }) draft.add(item)
            query = ""
            ui.show(added)
            scope.launch { state.scrollToItem(0) }
        }
    }
}
