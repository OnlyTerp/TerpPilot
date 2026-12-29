package com.onlyterp.terppilot.ui

import android.Manifest
import android.app.NotificationManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Bundle
import android.view.KeyEvent
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.compose.material3.LocalContentColor
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.res.stringResource as words
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.spoken
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.hands.reopenBubble
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.voice.canHear
import com.onlyterp.terppilot.widgets.Widgets

class MainActivity : ComponentActivity() {
    override fun attachBaseContext(newBase: Context) = super.attachBaseContext(newBase.spoken())

    private var resumed by mutableIntStateOf(0)
    private var focused by mutableIntStateOf(0)
    private var asked by mutableStateOf<Place?>(null)

    override fun onResume() {
        super.onResume()
        resumed++
    }

    /** Beside Android's settings on a split screen it is never paused, and only the focus comes back. */
    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) focused++
    }

    override fun onKeyDown(keyCode: Int, event: KeyEvent): Boolean =
        keyCode == KeyEvent.KEYCODE_ESCAPE || super.onKeyDown(keyCode, event)

    override fun onKeyUp(keyCode: Int, event: KeyEvent): Boolean {
        if (keyCode != KeyEvent.KEYCODE_ESCAPE) return super.onKeyUp(keyCode, event)
        if (!event.isCanceled) onBackPressedDispatcher.onBackPressed()
        return true
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        Terp.here.reopenBubble()
        asked = placeOf(intent)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val app = Terp.here
        if (savedInstanceState == null) app.reopenBubble()
        dress(app.look.all)
        val first = placeOf(intent)?.takeIf { savedInstanceState == null }
        setContent {
            val look by app.look.view.collectAsState()
            Dressed(look, remember(resumed) { wantsContrast(this) }) {
                val scope = rememberCoroutineScope()
                val start = if (!app.settings.all.welcomed) listOf(Place(Page.Setup)) else listOfNotNull(Place(Page.Home), first?.takeIf { it.page != Page.Home })
                val way = rememberSaveable { mutableStateOf(start.map { it.toString() }) }
                val found = rotating("found") { mutableStateOf<SearchReturn?>(null) }
                val notice = rotating("notice") { mutableStateOf<Note?>(null) }
                val ui = remember { Pages(app, way, scope, found, notice) }
                ui.aside = rememberAside()
                LaunchedEffect(resumed) { ui.refresh++ }
                LaunchedEffect(resumed, focused) {
                    ui.microphone = checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
                    ui.notices = getSystemService(NotificationManager::class.java).areNotificationsEnabled()
                    ui.decided++
                }
                // Then the first start is there again. Whoever had it behind them hears why.
                LaunchedEffect(ui) { if (savedInstanceState == null && app.settings.damaged) ui.show(getString(S.phone_read_failed), failed = true) }
                // Talk on a widget is Type without the microphone, however it was allowed, and leads to speech recognition until there is one.
                LaunchedEffect(ui.microphone, remember(resumed, ui.settings) { canHear(app, ui.settings) }) { Widgets.changed() }
                LaunchedEffect(ui) { Hands.connected.collect { ui.access = it } }
                val drafts = rotation()
                LaunchedEffect(asked, ui.writing) {
                    if (!ui.writing) asked?.let {
                        if (ui.settings.welcomed) { drafts.interrupt(); ui.open(it.page, it.what) }
                        asked = null
                    }
                }
                val t = tones
                DisposableEffect(t) { dress(t); onDispose {} }
                BackHandler(ui.canGoBack || ui.writing) { ui.back() }
                OwnPage(ui.place.page, ui.access, ui.menu)
                CompositionLocalProvider(LocalContentColor provides tones.ink) { PagesView(ui) { Show(ui, it) } }
            }
        }
    }

    /** A widget, the tile and the bubble open a page this way. It only shows it: nothing is done or changed by it.
     * Any app can send this, so it puts no words into the field of Home. */
    private fun placeOf(intent: Intent?) = intent?.getStringExtra(PAGE)?.let { name -> Page.entries.find { it.name == name } }
        ?.let { page -> Place(page, intent.getStringExtra(WHAT).orEmpty().let { if (page == Page.Home) "" else if (page == Page.Routine) it else it.take(200) }) }

    companion object { const val PAGE = "page"; const val WHAT = "what" }
}

@Composable private fun Show(ui: Pages, place: Place) = when (place.page) {
    Page.Home -> HomePage(ui)
    Page.Setup -> SetupPage(ui)
    Page.Routines -> RoutinesPage(ui)
    Page.Routine -> RoutinePage(ui, place.what)
    Page.RoutineEdit -> RoutineEditPage(ui, place.what)
    Page.History -> HistoryPage(ui)
    Page.Request -> RequestPage(ui, place.what)
    Page.Settings -> SettingsPage(ui)
    Page.Thinking -> ThinkingPage(ui)
    Page.Server -> ServerPage(ui)
    Page.Provider -> ProviderPage(ui)
    Page.Claude -> ClaudePage(ui)
    Page.Voice -> VoicePage(ui)
    Page.EarsServer -> EarsServerPage(ui)
    Page.VoiceServer -> VoiceServerPage(ui)
    Page.Bubble -> BubblePage(ui)
    Page.HideIn -> HideInPage(ui)
    Page.Asking -> AskingPage(ui)
    Page.Private -> PrivatePage(ui)
    Page.AddPrivate -> AddPrivatePage(ui)
    Page.NewPrivate -> NewPrivatePage(ui)
    Page.Appearance -> AppearancePage(ui)
    Page.Language -> LanguagePage(ui)
    Page.Widgets -> WidgetsPage(ui)
    Page.WidgetPrivacy -> WidgetPrivacyPage(ui, place.what)
    Page.Memory -> MemoryPage(ui)
    Page.Storage -> StoragePage(ui)
    Page.Leaves -> LeavesPage(ui)
    Page.Permissions -> PermissionsPage(ui)
    Page.Help -> HelpPage(ui)
    Page.Sayings -> SayingsPage(ui)
    Page.Installing -> InstallingPage(ui)
    Page.Report -> ReportPage(ui)
}
