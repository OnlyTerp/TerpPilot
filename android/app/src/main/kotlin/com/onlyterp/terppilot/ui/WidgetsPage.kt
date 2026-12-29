package com.onlyterp.terppilot.ui

import android.app.StatusBarManager
import android.content.ComponentName
import android.graphics.drawable.Icon
import android.os.Build
import android.widget.FrameLayout
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.pluralStringResource as count
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.res.colorResource
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import com.onlyterp.terppilot.R.drawable as D
import com.onlyterp.terppilot.R.plurals as P
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.widgets.*
import com.onlyterp.terppilot.spoken
import android.icu.text.ListFormatter
import com.onlyterp.terppilot.voice.canHear
import terp.core.Look
import terp.core.Settings

@Composable internal fun WidgetWallpaper(modifier: Modifier, content: @Composable BoxScope.() -> Unit) {
    val dark = tones.dark
    val blue = colorResource(android.R.color.holo_blue_dark)
    val sky = colorResource(android.R.color.holo_blue_light)
    val light = if (dark) lerp(Tones.deep, blue, .42f) else lerp(sky, Color.White, .66f)
    val deep = if (dark) Tones.deep else lerp(blue, Color.White, .26f)
    Box(modifier) {
        Canvas(Modifier.matchParentSize()) {
            val w = size.width
            val h = size.height
            drawRect(Brush.linearGradient(listOf(light, deep), Offset.Zero, Offset(w, h)))
            for (i in 0..2) {
                val y = h * (.42f + i * .28f)
                val wave = Path().apply {
                    moveTo(0f, y)
                    cubicTo(.45f * w, y + .26f * h, .74f * w, y - .78f * h, w, y - .65f * h)
                    lineTo(w, h); lineTo(0f, h); close()
                }
                drawPath(wave, Brush.linearGradient(listOf(light, if (dark) blue else Color.White, deep, light),
                    Offset(0f, y - .48f * h), Offset(.46f * w, y + .42f * h)), alpha = .56f)
            }
        }
        content()
    }
}

/** Inflate the very same views the launcher will receive, without live actions or personal data. */
@Composable internal fun WidgetPicture(widget: Widget, data: Contents, width: Int, height: Int, look: Look.All, modifier: Modifier = Modifier) {
    val context = LocalContext.current
    val configuration = LocalConfiguration.current
    val views = remember(context, configuration, widget, data, width, height, look) {
        Form(context, width, height, data, context.widgetTones(look), preview = true).make(widget)
    }
    key(views) {
        AndroidView(factory = { host ->
            FrameLayout(host).apply {
                importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
                addView(views.apply(host, this))
            }
        }, modifier = modifier.size(width.dp, height.dp))
    }
}

/** What a new widget would show on this phone now, with made-up answers and names. */
@Composable internal fun now(app: Terp, look: Look.All, access: Boolean, microphone: Boolean, choice: Settings.All, keyless: Boolean): Contents {
    val context = LocalContext.current
    return with(Widgets) { context.common(look, !choice.welcomed, microphone, canHear(app, choice)) }.copy(connected = access, keyless = keyless, limited = choice.brain == Settings.BrainKind.NONE)
}
@Composable private fun Pages.now(look: Look.All) = now(app, look, access, microphone, settings, lacksKey())

@Composable private fun Preview(widget: Widget, now: Contents, look: Look.All, history: Boolean, show: Boolean = false) {
    val data = now.example(LocalContext.current, show, history)
    val name = words(S.widgets_preview, words(when (widget) { Widget.Status -> S.widgets_status_title; Widget.Routines -> S.widgets_routines_title; else -> widget.title }))
    val told = if (!show) null else if (widget == Widget.Status) data.answer else data.rows.first().label
    val spoken = if (told == null) name else words(S.widgets_read, name, told)
    val small = widget == Widget.Talk
    WidgetWallpaper((if (small) Modifier.width((widget.width + 32).dp) else Modifier.fillMaxWidth()).clip(RoundedCornerShape(16.dp)).clearAndSetSemantics { contentDescription = spoken }) {
        BoxWithConstraints(Modifier.fillMaxWidth().padding(horizontal = if (small) 16.dp else 12.dp, vertical = 16.dp), Alignment.Center) {
            // As large as the one that is added, so that it promises nothing else.
            WidgetPicture(widget, data, minOf(widget.width, maxWidth.value.toInt()), widget.height, look)
        }
    }
}

@Composable internal fun ShortcutPicture(setup: Boolean, talk: Destination = Destination.Talk) {
    val names = menu(setup, talk).map { words(it.name) }
    val description = ListFormatter.getInstance(LocalConfiguration.current.locales[0]).format(names)
    Column(Modifier.clearAndSetSemantics { contentDescription = description }, verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Card(Modifier.widthIn(max = 260.dp), pad = 0.dp, gap = 0.dp) {
            menu(setup, talk).forEach { item ->
                Row(Modifier.heightIn(min = 48.dp).padding(horizontal = if (large) 8.dp else 16.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                    if (!large) Sign(item.sign)
                    Text(words(item.name), style = Type.button, color = tones.ink)
                }
            }
        }
        Mark(48.dp)
    }
}

@Composable private fun Header(title: String, about: String, label: String, spoken: String, click: () -> Unit) = BoxWithConstraints(Modifier.fillMaxWidth()) {
    @Composable fun Heading() = Column {
        Text(title, Modifier.semantics { heading() }, color = tones.ink, style = Type.group)
        Body(about)
    }
    @Composable fun Button(modifier: Modifier) = Press(label, modifier = modifier.semantics { contentDescription = spoken }, high = 48.dp, click = click)
    if (!roomy || maxWidth < 320.dp) Column(verticalArrangement = Arrangement.spacedBy(8.dp)) { Heading(); Button(Modifier.fillMaxWidth()) }
    else Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Box(Modifier.weight(1f)) { Heading() }
        Button(Modifier.widthIn(min = 88.dp, max = this@BoxWithConstraints.maxWidth * .45f))
    }
}

@Composable private fun Confirmed(text: String) = Row(Modifier.semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite },
    horizontalArrangement = Arrangement.spacedBy(8.dp)) {
    Sign(D.s_check, tones.green)
    Body(text)
}

@Composable internal fun WidgetsPage(ui: Pages) {
    val app = ui.app
    val revision by Widgets.revision.collectAsState()
    val look by app.look.view.collectAsState()
    val manual = words(S.widgets_manual)
    val confirm = words(S.widgets_confirm)
    val added = words(S.widgets_arrived)
    val unsaved = words(S.phone_save_failed)
    LaunchedEffect(ui) { Widgets.additions.collect { saved -> if (saved) ui.show(added) else ui.show(unsaved, true) } }
    val now = ui.now(look)
    Sheet(ui, words(S.widgets_title), gap = 24.dp) {
        Body(words(S.widgets_examples))
        Widget.entries.forEach { widget ->
            val ids = remember(widget, revision, ui.refresh) { app.ids(widget) }
            val title = words(widget.title)
            val change = ids.isNotEmpty() && widget.privacy
            val label = words(when { change -> S.widgets_change; ids.isNotEmpty() -> S.widgets_another; else -> S.widgets_add })
            fun add() {
                if (widget.privacy) ui.open(Page.WidgetPrivacy, widget.name)
                else { ui.aside(); ui.show(if (app.pin(widget, false, now)) confirm else manual) }
            }
            Column(Modifier.found(ui, "widgets.${widget.name.lowercase()}", when (widget) { Widget.Status -> "widgets.answers"; Widget.Routines -> "widgets.names"; else -> "" }), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Header(title, words(widget.about), label, if (change) words(S.widgets_change_which, title) else if (ids.isNotEmpty()) words(S.lists_app_detail, label, title) else words(widget.add)) {
                    if (change) ui.open(Page.WidgetPrivacy, "${widget.name}/${ids.singleOrNull() ?: "pick"}") else add()
                }
                Preview(widget, now, look, ui.settings.historyDays > 0)
                if (ids.isNotEmpty()) {
                    Confirmed(words(S.widgets_present))
                    if (change) Press(words(S.widgets_another), Kind.PLAIN, Modifier.fillMaxWidth().namedFor(words(S.widgets_another), title)) { add() }
                    if (widget == Widget.Talk) Body(words(S.widgets_resize))
                }
            }
        }
        Body(words(S.widgets_place))
        TileChoice(ui, revision)
        Column(Modifier.found(ui, "widgets.shortcuts"), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Group(words(S.widgets_hold))
            WidgetWallpaper(Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp))) {
                Box(Modifier.padding(if (large) 8.dp else 16.dp)) { ShortcutPicture(!ui.settings.welcomed, talkLeads(ui.access, ui.microphone, canHear(app, ui.settings))) }
            }
        }
    }
}

@Composable private fun TileChoice(ui: Pages, revision: Int) {
    val context = LocalContext.current
    val added = remember(revision, ui.refresh) { context.choices.getBoolean("tile", false) }
    var help by rememberSaveable { mutableStateOf(false) }
    val title = words(S.widgets_tile)
    val about = words(S.widgets_tile_about)
    val appName = words(S.app_name)
    Column(Modifier.found(ui, "widgets.tile"), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        if (added) {
            Group(title)
            Body(about)
            Confirmed(words(S.widgets_added))
        } else {
            val label = words(if (Build.VERSION.SDK_INT >= 33) S.widgets_add else S.widgets_how)
            Header(title, about, label, words(S.lists_app_detail, label, title)) {
                if (Build.VERSION.SDK_INT < 33) help = true
                else runCatching {
                    context.getSystemService(StatusBarManager::class.java).requestAddTileService(ComponentName(context, TalkTile::class.java),
                        appName, Icon.createWithResource(context, D.widgets_bars), context.mainExecutor) { code ->
                        if (code == StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_ADDED || code == StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_ALREADY_ADDED) {
                            context.choices.edit().putBoolean("tile", true).apply()
                            Widgets.changed()
                        } else if (code != StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_NOT_ADDED) help = true
                    }
                }.onFailure { help = true }
            }
            if (help) Body(words(if (samsungPhone) S.setup_ready_tile_galaxy else S.widgets_drag), Modifier.semantics { liveRegion = LiveRegionMode.Polite })
        }
    }
}

@Composable internal fun WidgetPrivacyPage(ui: Pages, which: String) {
    val widget = Widget.entries.find { it.name == which.substringBefore('/') && it.privacy } ?: Widget.Status
    val app = ui.app
    val revision by Widgets.revision.collectAsState()
    val ids = remember(widget, revision, ui.refresh) { app.ids(widget) }
    val part = which.substringAfter('/', "")
    val id = part.toIntOrNull() ?: 0
    val title = words(if (widget == Widget.Status) S.widgets_status_title else S.widgets_routines_title)
    val manual = words(S.widgets_manual)
    val changed = words(S.widgets_changed)
    val look by app.look.view.collectAsState()
    val privacyId = if (widget == Widget.Status) "widgets.answers" else "widgets.names"
    @Composable fun named(copy: Int) = if (ids.size > 1 && copy in ids) words(S.widgets_copy, title, ids.indexOf(copy) + 1) else title
    Sheet(ui, (if (part == "pick") words(S.widgets_pick) else named(id)).soft(), gap = 24.dp) {
        when {
            part == "pick" && ids.isNotEmpty() -> Column(Modifier.found(ui, privacyId), verticalArrangement = Arrangement.spacedBy(24.dp)) {
                // Android gives every new widget a higher number than all that are there.
                if (ids.size > 1) Body(words(S.widgets_first, 1))
                ids.forEach { copy ->
                    Card(pad = 0.dp) {
                        Line(named(copy), if (app.disclosed(widget, copy)) words(if (widget == Widget.Status) S.widgets_answer else S.widgets_names)
                            else words(widget.kept)) { ui.open(Page.WidgetPrivacy, "${widget.name}/$copy") }
                    }
                }
            }
            part.isNotEmpty() && id !in ids -> Body(words(S.widgets_missing))
            else -> {
                var choice by waiting(ui, "widget", false)
                val allowed = app.mayShow(widget, id)
                val on = if (id == 0) choice else app.disclosed(widget, id)
                fun save(value: Boolean) {
                    fun current() = id in app.ids(widget) && app.mayShow(widget, id) && app.disclosed(widget, id) == value
                    ui.edit(stops = false, after = {
                        ui.show(changed, current = { current() }) {
                            edit(stops = false) { if (current()) app.disclose(widget, id, !value) }
                        }
                    }) { app.disclose(widget, id, value) }
                }
                val now = ui.now(look)
                WidgetChoice(widget, now, look, allowed, on, ui.settings.historyDays > 0, if (id == 0) Modifier else Modifier.found(ui, privacyId)) { if (id == 0) choice = it else save(it) }
                if (id == 0) Press(words(S.widgets_pin), Kind.MAIN) {
                    ui.aside()
                    if (app.pin(widget, choice && allowed, now)) {
                        ui.drop(ui.place.toString())
                        ui.back()
                        ui.show(app.spoken().getString(S.widgets_confirm))
                    } else ui.show(manual)
                }
            }
        }
    }
}

private val Widget.kept get() = if (this == Widget.Status) S.widgets_kept_answers else S.widgets_kept_names

@Composable internal fun WidgetChoice(widget: Widget, now: Contents, look: Look.All, allowed: Boolean, on: Boolean, history: Boolean, modifier: Modifier = Modifier, change: (Boolean) -> Unit) {
    val status = widget == Widget.Status
    Preview(widget, now, look, history, allowed && on && (history || !status))
    if (!allowed) Column(modifier, verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Group(words(widget.kept))
        Body(words(S.widgets_needs_home))
    } else Card(modifier, pad = 0.dp) {
        Toggle(words(if (status) S.widgets_answer else S.widgets_names), on,
            when {
                status && !history -> words(S.widgets_no_history)
                status -> (ANSWER_LIFETIME / 60_000).toInt().let { count(P.widgets_minutes, it, it) }
                else -> (1..2).map { words(S.widgets_number, it).replace(' ', '\u00A0') }.let { (one, two) -> words(S.widgets_own, one, two) }
            }, change = change)
    }
}
