package com.onlyterp.terppilot.ui

import android.appwidget.AppWidgetManager
import android.content.Intent
import android.os.Build
import android.os.Process
import android.provider.Settings
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalResources
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.R.drawable as D
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.*
import terp.core.Look
import terp.core.Look.Theme

@Composable internal fun AppearancePage(ui: Pages) {
    val look by ui.app.look.view.collectAsState()
    val context = LocalContext.current
    val widgets = remember(context, ui.refresh) {
        runCatching {
            val manager = AppWidgetManager.getInstance(context)
            manager.getInstalledProvidersForPackage(context.packageName, Process.myUserHandle()).any { manager.getAppWidgetIds(it.provider).isNotEmpty() }
        }.getOrDefault(false)
    }
    Appearance(ui, look, Build.VERSION.SDK_INT >= 31, remember(context, ui.refresh) { wantsContrast(context) }, widgets)
}

@Composable internal fun Appearance(ui: Pages, look: Look.All, wallpaper: Boolean, forced: Boolean, widgets: Boolean = false) {
    val context = LocalContext.current
    val text = LocalResources.current
    Sheet(ui, words(S.look_title), gap = 24.dp) {
        Column(Modifier.found(ui, "appearance.theme"), verticalArrangement = Arrangement.spacedBy(16.dp)) {
            Group(words(S.look_theme))
            val choices = listOf(Theme.PHONE to words(S.look_phone), Theme.LIGHT to words(S.look_light), Theme.DARK to words(S.look_dark))
            val choose = { value: Theme, name: String ->
                if (look.theme != value) ui.look(text.getString(S.look_theme_changed, name)) { it.copy(theme = value) }
            }
            BoxWithConstraints(Modifier.fillMaxWidth().selectableGroup()) {
                val ruler = rememberTextMeasurer()
                val widest = with(LocalDensity.current) { choices.maxOf { ruler.measure(it.second, Type.body, softWrap = false).size.width }.toDp() }
                if (!roomy || maxWidth < 320.dp || widest > (maxWidth - 16.dp) / 3) Rows(*choices.map { (value, name) ->
                    @Composable { ChoiceLine(name, look.theme == value) { choose(value, name) } }
                }.toTypedArray(), signs = false)
                else Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    for ((value, name) in choices) {
                        val on = look.theme == value
                        Column(Modifier.weight(1f).clip(cardShape).keyFrame(cardShape).selectable(on, role = Role.RadioButton) { choose(value, name) },
                            Arrangement.spacedBy(8.dp), Alignment.CenterHorizontally) {
                            Miniature(value, on)
                            Text(name, style = Type.body, color = tones.ink, textAlign = TextAlign.Center)
                        }
                    }
                }
            }
        }
        val strong = forced || look.strong
        Rows({
            Toggle(words(S.look_wallpaper), wallpaper && look.wallpaper && !strong, when { !wallpaper -> words(S.look_android12); strong -> words(S.look_wallpaper_paused); widgets -> words(S.look_also_widgets); else -> null },
                D.s_look_palette, wallpaper && !strong, Modifier.found(ui, "appearance.wallpaper")) { on ->
                ui.look(text.getString(if (on) S.look_wallpaper_on else S.look_wallpaper_off)) { it.copy(wallpaper = on) }
            }
        }, {
            Toggle(words(S.look_contrast), strong, words(if (forced) S.look_forced else S.look_contrast_help),
                D.s_look_contrast, !forced, Modifier.found(ui, "appearance.contrast")) { on ->
                ui.look(text.getString(if (on) S.look_contrast_on else S.look_contrast_off)) { it.copy(strong = on) }
            }
        })
        Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            if (!large) Sign(D.s_look_info)
            Body(words(S.look_text_help))
        }
        Rows({
            Line(words(S.look_text_size), modifier = Modifier.found(ui, "appearance.text")) {
                try { context.startActivity(Intent(Settings.ACTION_DISPLAY_SETTINGS)) }
                catch (_: RuntimeException) { ui.show(text.getString(S.look_display_help), failed = true) }
            }
        }, signs = false)
    }
}

@Composable private fun Miniature(theme: Theme, on: Boolean) {
    val t = tones
    Box(Modifier.size(96.dp)) {
        Canvas(Modifier.fillMaxSize().clip(cardShape).border(if (!on) 1.dp else if (t.strong) 3.dp else 2.dp, if (on) t.green else t.edge, cardShape)) {
            val middle = when (theme) { Theme.PHONE -> center.x; Theme.LIGHT -> size.width; Theme.DARK -> 0f }
            drawRect(Tones.night.panel)
            drawRect(Tones.day.panel, size = Size(middle, size.height))
            for (i in -1..1) {
                val y = center.y + i * 20.dp.toPx()
                drawCircle(Tones.day.edge, 5.dp.toPx(), Offset(18.dp.toPx(), y))
                drawLine(Tones.day.edge, Offset(34.dp.toPx(), y), Offset(size.width - 16.dp.toPx(), y), 6.dp.toPx(), StrokeCap.Round)
            }
        }
        if (on) Box(Modifier.align(Alignment.TopEnd).size(28.dp).background(t.panel, CircleShape).border(2.dp, t.green, CircleShape), Alignment.Center) {
            Sign(D.s_check, t.green, 20.dp)
        }
    }
}
