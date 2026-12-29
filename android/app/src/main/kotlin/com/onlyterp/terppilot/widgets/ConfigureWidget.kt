package com.onlyterp.terppilot.widgets

import android.appwidget.AppWidgetManager
import android.content.Context
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.*
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.R.drawable as D
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.spoken
import com.onlyterp.terppilot.ui.OwnWindow
import com.onlyterp.terppilot.ui.WidgetChoice
import com.onlyterp.terppilot.ui.edge
import com.onlyterp.terppilot.ui.lacksKey
import com.onlyterp.terppilot.ui.now
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** Launcher configuration has only a local choice. Leaving without confirming discards it. */
class ConfigureWidget : ComponentActivity() {
    override fun attachBaseContext(newBase: Context) = super.attachBaseContext(newBase.spoken())

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val id = intent.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, 0)
        val result = Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, id)
        setResult(RESULT_CANCELED, result)
        val widget = Widget.entries.find { it.privacy && id in ids(it) }
        if (widget == null || !unlocked()) { finish(); return }
        window.decorView.filterTouchesWhenObscured = true
        val app = Terp.here
        val changes = app.choices.contains("set/$widget/$id")
        dress(app.look.all)
        setContent {
            val look by app.look.view.collectAsState()
            var choice by rememberSaveable { mutableStateOf(app.disclosed(widget, id)) }
            var failed by remember { mutableStateOf(false) }
            var saving by remember { mutableStateOf(false) }
            val scope = rememberCoroutineScope()
            val connected by Hands.connected.collectAsState()
            val keyless by produceState(false) { value = withContext(Dispatchers.IO) { lacksKey(app.settings.all, app.keys) } }
            BackHandler(saving) {}
            Dressed(look) {
                val t = tones
                DisposableEffect(t) { dress(t); onDispose {} }
                OwnWindow()
                Box(Modifier.fillMaxSize().background(tones.canvas).safeDrawingPadding().verticalScroll(rememberScrollState()), Alignment.TopCenter) {
                    Column(Modifier.widthIn(max = 600.dp).fillMaxWidth().padding(edge()), Arrangement.spacedBy(24.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            RoundPress(D.s_back, words(S.back)) { if (!saving) finish() }
                            val title = words(if (widget == Widget.Status) S.widgets_status_title else S.widgets_routines_title)
                            Text(title, Modifier.semantics { heading(); traversalIndex = -1f; paneTitle = title }, style = Type.page, color = tones.ink)
                        }
                        WidgetChoice(widget, now(app, look, connected, app.microphone, app.settings.all, keyless), look, mayShow(widget, id), choice, app.settings.all.historyDays > 0) { if (!saving) choice = it }
                        if (failed) Body(words(S.failed), Modifier.semantics { liveRegion = LiveRegionMode.Polite }, color = tones.failed)
                        Press(words(if (changes) S.widgets_save else S.widgets_pin), Kind.MAIN, busy = saving) {
                            if (saving) return@Press
                            saving = true
                            failed = false
                            val show = choice
                            scope.launch {
                                try {
                                    if (!unlocked() || id !in ids(widget)) { finish(); return@launch }
                                    withContext(Dispatchers.IO) { app.disclose(widget, id, show) }
                                    setResult(RESULT_OK, result)
                                    finish()
                                } catch (_: terp.core.Trouble) { failed = true; saving = false }
                            }
                        }
                    }
                }
            }
        }
    }
}
