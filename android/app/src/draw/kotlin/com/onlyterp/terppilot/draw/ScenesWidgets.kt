package com.onlyterp.terppilot.draw

import android.view.LayoutInflater
import android.widget.FrameLayout
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.ui.*
import com.onlyterp.terppilot.widgets.*
import com.onlyterp.terppilot.widgets.Row as RoutineRow
import com.onlyterp.terppilot.widgets.Widget.*
import terp.core.Look as Appearance
import terp.core.View.Mode

internal val widgetsScenes = listOf(
    Scene("WidgetsF1", Page.Home, alone = { Phone { Picture(Ask); Picture(Status) } }),
    Scene("WidgetsF2", Page.Home, alone = { Phone { Picture(Ask); Picture(Status, sample(true)); Picture(Routines, sample(true)) } }),
    Scene("WidgetsF3", Page.Home, alone = { Phone {
        BoxWithConstraints(Modifier.fillMaxWidth()) {
            if (maxWidth >= 352.dp) Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(20.dp)) {
                Picture(Talk); Mark(56.dp); Picture(Talk, w = 176)
            } else Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(20.dp)) {
                    Picture(Talk); Mark(56.dp)
                }
                Picture(Talk, w = 176)
            }
        }
    } }),
    Scene("WidgetsF4", Page.Widgets),
    Scene("WidgetsPageNoMic", Page.Widgets, microphone = false),
    Scene("WidgetsPageOff", Page.Widgets, connected = false),
    Scene("WidgetsF5", Page.WidgetPrivacy, what = "Status"),
    Scene("WidgetsNames", Page.WidgetPrivacy, what = "Routines"),
    Scene("WidgetsAnswerOn", Page.Home, alone = { Choice(Status, true) }),
    Scene("WidgetsNamesOn", Page.Home, alone = { Choice(Routines, true) }),
    Scene("WidgetsRestricted", Page.Home, alone = { Choice(Status, false) }),
    Scene("WidgetsNamesRestricted", Page.Home, alone = { Choice(Routines, false) }),
    Scene("WidgetsNoHistory", Page.Home, alone = { Choice(Status, true, history = false) }),
    Scene("WidgetsAnswers", Page.Home, alone = { Phone {
        val long = "The museum opens at ten tomorrow and the last tour starts at four."
        val told = sample(true)
        Picture(Status, told.copy(answer = long)); Picture(Status, told, h = 118); Picture(Status, told.copy(answer = "$long $long $long"), h = 118)
        Picture(Status, told.copy(answer = "$long $long $long")); Picture(Status, told.copy(off = true)); Picture(Status, told, w = 188)
    } }),
    Scene("WidgetsF6", Page.Home, alone = { Phone {
        Picture(Routines, Contents(rows = listOf("Morning", "Evening", "Focus", "Unwind", "Walk", "Read", "Travel", "Rest", "Lunch", "Sleep").map { RoutineRow(it) }),
            369, 372, Appearance.All(wallpaper = true))
    } }),
    Scene("WidgetsF7", Page.Home, alone = { Phone { val start = Contents(setup = true); Picture(Talk, start); Picture(Ask, start); Picture(Status, start) } }),
    Scene("WidgetsF8", Page.Home, alone = { Phone { ShortcutPicture(false); ShortcutPicture(true) } }),
    Scene("WidgetsF9", Page.Home, alone = { Phone {
        val states = listOf(
            Triple(false, Mode.IDLE, Destination.Talk),
            Triple(true, Mode.IDLE, Destination.Talk),
            Triple(true, Mode.IDLE, Destination.Connect),
            Triple(true, Mode.IDLE, Destination.Type),
            Triple(true, Mode.IDLE, Destination.Speech),
            Triple(true, Mode.LISTENING, Destination.Talk),
            Triple(true, Mode.WORKING, Destination.Talk),
            Triple(true, Mode.ASKING, Destination.Talk),
        )
        for ((ready, mode, action) in states) {
            val active = ready && (mode == Mode.LISTENING || mode == Mode.WORKING)
            Row(Modifier.background(if (active) tones.chosen else tones.panel, RoundedCornerShape(22.dp)).padding(16.dp),
                horizontalArrangement = Arrangement.spacedBy(16.dp), verticalAlignment = Alignment.CenterVertically) {
                Bars(tones.ink, Modifier.size(32.dp))
                Column { Text("TerpPilot", color = tones.ink, style = Type.group); BoxWithConstraints { Body(facts(stringResource(subtitle(ready, mode, action)))) } }
            }
        }
    } }),
    Scene("WidgetsF10", Page.Home, alone = { Phone {
        Group("TerpPilot"); Picture(Ask); Picture(Status)
        BoxWithConstraints(Modifier.fillMaxWidth()) {
            if (maxWidth >= 280.dp) Row(horizontalArrangement = Arrangement.spacedBy(24.dp)) { Picture(Talk); Picture(Routines) }
            else Column(verticalArrangement = Arrangement.spacedBy(24.dp)) { Picture(Talk); Picture(Routines) }
        }
    } }),
    Scene("WidgetsPicker", Page.Home, alone = { Phone {
        Group("TerpPilot")
        PickerLayout(R.layout.widgets_preview_ask, Ask.width, Ask.height)
        PickerLayout(R.layout.widgets_preview_status, Status.width, Status.height)
        BoxWithConstraints(Modifier.fillMaxWidth()) {
            if (maxWidth >= 280.dp) Row(horizontalArrangement = Arrangement.spacedBy(24.dp)) {
                PickerLayout(R.layout.widgets_preview_talk, Talk.width, Talk.height)
                PickerLayout(R.layout.widgets_preview_routines, Routines.width, Routines.height)
            } else Column(verticalArrangement = Arrangement.spacedBy(24.dp)) {
                PickerLayout(R.layout.widgets_preview_talk, Talk.width, Talk.height)
                PickerLayout(R.layout.widgets_preview_routines, Routines.width, Routines.height)
            }
        }
    } }),
    Scene("WidgetsWorking", Page.Home, alone = { Phone { Active(Contents(task = "sample")) } }),
    Scene("WidgetsListening", Page.Home, alone = { Phone { Active(Contents(listening = true)) } }),
    Scene("WidgetsQuestion", Page.Home, alone = { Phone { Active(Contents(waiting = true)) } }),
    Scene("WidgetsSizes", Page.Home, alone = { Phone {
        Picture(Ask, w = 250, h = 64); Picture(Ask, w = 180, h = 64); Picture(Ask, w = 124, h = 64)
        Picture(Ask, w = 258, h = 48); Picture(Ask, w = 124, h = 48); Picture(Status, w = 258, h = 118)
        Picture(Ask, w = 120, h = 60); Picture(Status, w = 128, h = 112)
        Picture(Routines, w = 176, h = 152); Picture(Routines, w = 176, h = 144)
    } }),
    Scene("WidgetsEmpty", Page.Home, alone = { Phone { Picture(Status, Contents()); Picture(Routines, Contents()); Picture(Routines, Contents(damaged = true)) } }),
    Scene("WidgetsWrite", Page.Home, alone = { Dressed { WriteCard("Text Tom that I’m running late", true, {}, {}) {} } }),
    Scene("WidgetsWriteAnswer", Page.Home, alone = { Dressed { WriteCard("Tom Reed", true, {}, {}, "Which Tom do you mean, Tom Reed or Tom from the football club?") {} } }),
    Scene("WidgetsWriteWaits", Page.Home, alone = { Dressed { WriteCard("Text Tom that I’m running late", false, {}, {}) {} } }),
    Scene("WidgetsLimited", Page.Home, alone = { Phone {
        val limited = Contents(limited = true)
        Picture(Status, limited); Picture(Status, limited, h = 118); Picture(Status, limited, w = 128, h = 112); Picture(Status, sample().copy(limited = true)); Picture(Status, sample(true).copy(limited = true))
    } }),
    Scene("WidgetsOff", Page.Home, alone = { Phone {
        val disconnected = Contents(connected = false)
        Picture(Talk, disconnected); Picture(Ask, disconnected); Picture(Status, disconnected)
        Picture(Status, Contents(off = true))
    } }),
    Scene("WidgetsHidden", Page.Home, alone = { Phone {
        val hidden = sample().copy(until = "10:11")
        Picture(Status, hidden); Picture(Status, hidden, h = 118); Picture(Status, sample().copy(off = true), h = 118)
    } }),
    Scene("WidgetsTall", Page.Home, alone = { Phone {
        for (data in listOf(sample(), Contents(task = "sample"), Contents(waiting = true))) Picture(Ask, data, h = 108)
        Picture(Status, sample(true), h = 196)
    } }),
    Scene("WidgetsLow", Page.Home, alone = { Phone {
        for (data in listOf(sample(), Contents(microphone = false), Contents(setup = true), Contents(task = "sample"), Contents(waiting = true))) Picture(Ask, data, w = 258, h = 48)
        Picture(Status, Contents(task = "sample"), h = 118); Picture(Status, Contents(waiting = true), h = 118)
    } }),
    Scene("WidgetsNoMic", Page.Home, alone = { Phone {
        val noMic = sample().copy(microphone = false)
        Picture(Talk, noMic); Picture(Talk, noMic, w = 176); Picture(Ask, noMic); Picture(Status, noMic)
    } }),
    Scene("WidgetsNoSpeech", Page.Home, alone = { Phone {
        val deaf = sample().copy(ears = false)
        Picture(Talk, deaf); Picture(Talk, deaf, w = 176); Picture(Ask, deaf); Picture(Status, deaf); ShortcutPicture(false, Destination.Speech)
    } }),
    Scene("WidgetsNoKey", Page.Home, alone = { Phone {
        val keyless = sample().copy(keyless = true)
        Picture(Status, keyless); Picture(Status, sample(true).copy(keyless = true)); Picture(Status, keyless.copy(microphone = false), h = 118); Picture(Status, keyless, w = 188)
    } }),
    Scene("WidgetsLong", Page.Home, alone = { Phone {
        Picture(Status, sample(true).copy(answer = "The museum opens at ten tomorrow and the last tour starts at four."))
        Picture(Routines, Contents(rows = listOf(RoutineRow("Aufgabenverwaltungseinstellungen"))))
        Picture(Ask, w = 124, h = 64); Picture(Talk, w = 48, h = 48)
    } }),
    Scene("WidgetsStrong", Page.Home, alone = { Phone {
        val look = Appearance.All(strong = true)
        Picture(Ask, look = look); Picture(Status, sample(true), look = look); Picture(Routines, sample(), h = 152, look = look)
    } }),
)

@Composable private fun Active(data: Contents) {
    Picture(Talk, data)
    Picture(Talk, data, w = 176)
    Picture(Ask, data)
    Picture(Status, data)
}

@Composable private fun Choice(widget: Widget, allowed: Boolean, history: Boolean = true) = Dressed {
    Column(Modifier.fillMaxSize().background(tones.canvas).safeDrawingPadding().verticalScroll(rememberScrollState()).padding(edge()),
        verticalArrangement = Arrangement.spacedBy(24.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RoundPress(R.drawable.s_back, stringResource(R.string.back)) {}
            Text(stringResource(if (widget == Status) R.string.widgets_status_title else R.string.widgets_routines_title), Modifier.semantics { heading() }, style = Type.page, color = tones.ink)
        }
        WidgetChoice(widget, Contents(), Appearance.All(), allowed, allowed, history) {}
        Press(stringResource(R.string.widgets_pin), Kind.MAIN) {}
    }
}

@Composable private fun sample(show: Boolean = false) = LocalContext.current.sample(show)

@Composable private fun Picture(widget: Widget, data: Contents = sample(), w: Int = widget.width, h: Int = widget.height, look: Appearance.All = Appearance.All()) =
    BoxWithConstraints {
        val width = if (maxWidth.value.isFinite()) minOf(w, maxWidth.value.toInt()) else w
        val height = if (maxHeight.value.isFinite()) minOf(h, maxHeight.value.toInt()) else h
        WidgetPicture(widget, data, width, height, look)
    }

@Composable private fun PickerLayout(layoutId: Int, w: Int, h: Int) = BoxWithConstraints {
    val width = if (maxWidth.value.isFinite()) minOf(w, maxWidth.value.toInt()) else w
    val height = if (maxHeight.value.isFinite()) minOf(h, maxHeight.value.toInt()) else h
    AndroidView(factory = { host ->
        FrameLayout(host).apply {
            importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
            LayoutInflater.from(host).inflate(layoutId, this, true)
        }
    }, modifier = Modifier.size(width.dp, height.dp))
}

@Composable private fun Phone(children: @Composable ColumnScope.() -> Unit) = Dressed {
    WidgetWallpaper(Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxSize().safeDrawingPadding().verticalScroll(rememberScrollState()).padding(horizontal = edge(), vertical = 36.dp),
            verticalArrangement = Arrangement.spacedBy(24.dp)) {
            children()
            Spacer(Modifier.weight(1f))
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                for (icon in listOf(R.drawable.s_timer, R.drawable.s_notes, R.drawable.s_picture, R.drawable.s_sun)) {
                    Box(Modifier.size(56.dp).background(tones.panel, CircleShape), Alignment.Center) { Sign(icon, tones.green) }
                }
            }
        }
    }
}
