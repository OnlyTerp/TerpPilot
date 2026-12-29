package com.onlyterp.terppilot.ui

import android.Manifest
import android.app.NotificationManager
import android.annotation.SuppressLint
import android.app.StatusBarManager
import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.SharedPreferences
import android.graphics.drawable.Icon
import android.os.Build
import android.provider.Settings
import android.service.quicksettings.TileService
import android.speech.ModelDownloadListener
import android.speech.RecognitionSupport
import android.speech.RecognitionSupportCallback
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import androidx.activity.compose.LocalActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts.RequestPermission
import androidx.annotation.RequiresApi
import androidx.annotation.StringRes
import androidx.compose.animation.Crossfade
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.LineBreak
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.core.content.edit
import com.onlyterp.terppilot.Notices
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.widgets.Widget
import com.onlyterp.terppilot.widgets.Widgets
import com.onlyterp.terppilot.widgets.choices
import com.onlyterp.terppilot.widgets.ids
import com.onlyterp.terppilot.widgets.pin
import com.onlyterp.terppilot.voice.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import terp.core.Settings.All
import terp.core.Settings.BrainKind
import terp.core.brains.AddressProvider
import java.util.Locale

// ---- 1 ----

@Composable internal fun Setup.Welcome() = Step(null, gap = 20.dp, bottom = { Press(words(S.setup_start), Kind.MAIN, click = next) }, drawing = { Deed() }, after = {
    Column(Modifier.padding(top = 8.dp), Arrangement.spacedBy(24.dp)) {
        Promise(R.drawable.s_eye, words(S.setup_promise_reads))
        Promise(R.drawable.s_lock, words(S.setup_promise_never))
        Promise(R.drawable.s_shield, words(S.setup_promise_asks))
    }
}) {
    val welcome = words(S.setup_welcome)
    Text(if (large) welcome.replace('\u00a0', ' ') else welcome, Modifier.padding(top = 12.dp).semantics { heading() }, style = Type.big.undivided.copy(lineBreak = LineBreak.Heading), color = tones.ink)
}

/** What it does, in three frames on a dark ground, by day too. They come one after the other once, then all three stand there. */
@Composable private fun Deed() {
    val outside = tones
    val spoken = words(S.setup_deed)
    val moves = !still() && roomy
    var frame by rememberSaveable { mutableIntStateOf(if (moves) 0 else 3) }
    val ruler = rememberTextMeasurer()
    val widest = with(LocalDensity.current) {
        val all = listOf(S.setup_deed_said, S.setup_deed_taps, S.setup_deed_done).flatMap { words(it).split(' ') }.maxOf { ruler.measure(it, Type.small).size.width }
        maxOf(all.toDp() + 4.dp, ruler.measure(words(S.setup_deed_start), Type.small).size.width.toDp() + 47.dp)
    }
    LaunchedEffect(moves) { if (!moves) frame = 3; while (frame < 3) { delay(1600); frame++ } }
    CompositionLocalProvider(LocalTones provides if (outside.dark) outside else if (outside.strong) Tones.strong(Tones.night) else Tones.night) {
        BoxWithConstraints(Modifier.fillMaxWidth().clearAndSetSemantics { contentDescription = spoken }.clip(cardShape).background(Tones.deep)
            .border(1.dp, tones.hairline, cardShape), Alignment.Center) {
            // Side by side as long as no word has to be broken: three frames, two arrows and the room between them.
            if (!roomy || (maxWidth - 80.dp) / 3 < widest) Column(Modifier.fillMaxWidth().padding(16.dp), Arrangement.spacedBy(12.dp)) {
                for (part in 0..2) Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    when (part) { 0 -> Mark(32.dp); 1 -> Box(Modifier.size(32.dp), Alignment.Center) { Sign(R.drawable.s_timer) }; else -> Tick(32.dp) }
                    Text(words(when (part) { 0 -> S.setup_deed_said; 1 -> S.setup_deed_action; else -> S.setup_deed_done }), style = Type.body, color = tones.ink)
                }
            } else Crossfade(frame, Modifier.fillMaxWidth().heightIn(min = 176.dp).padding(12.dp), label = "deed") { now ->
                Row(Modifier.fillMaxWidth().heightIn(min = 152.dp), Arrangement.spacedBy(4.dp, Alignment.CenterHorizontally), Alignment.CenterVertically) {
                    if (now < 3) Frame(now, Modifier.weight(1f), alone = true)
                    else for (part in 0..2) {
                        if (part > 0) Under("", Modifier.width(20.dp)) { Sign(R.drawable.s_chevron, tones.second, 20.dp) }
                        Frame(part, Modifier.weight(1f))
                    }
                }
            }
        }
    }
}

/** A picture with a number above it and room for two lines under it, so that all the pictures stand at one height. */
@Composable private fun Under(number: String, modifier: Modifier, words: @Composable () -> Unit = {}, picture: @Composable BoxScope.() -> Unit) = Column(modifier, Arrangement.spacedBy(8.dp), Alignment.CenterHorizontally) {
    Text(number, style = Type.small, color = tones.second)
    Box(Modifier.fillMaxWidth().heightIn(min = 88.dp * LocalDensity.current.fontScale.coerceAtLeast(1f)).clipToBounds(), Alignment.Center, content = picture)
    Box { Text("\n", style = Type.small, modifier = Modifier.clearAndSetSemantics { }); Column(horizontalAlignment = Alignment.CenterHorizontally) { words() } }
}

@Composable private fun Frame(part: Int, modifier: Modifier, alone: Boolean = false) {
    @Composable fun Small(text: String, color: Color = tones.ink) = Text(text, style = Type.small, color = color, textAlign = TextAlign.Center)
    val time = words(S.setup_deed_time, 10, 0)
    Under(if (alone) "" else digits(part + 1), modifier, { if (part == 0) Small(words(S.setup_deed_said)); if (part == 1) Small(words(S.setup_deed_taps)); if (part == 2) { Small(words(S.setup_deed_done)); Small(time, tones.second) } }) {
        if (tall && (alone || part != 1)) LivingBars(Modifier.requiredWidth(if (alone) 360.dp else 128.dp).height(48.dp), if (alone) 11.dp else 6.dp)
        when (part) {
            0 -> Mark(52.dp)
            2 -> Tick(52.dp)
            else -> Column(Modifier.background(tones.neutral, RoundedCornerShape(12.dp)).border(1.dp, tones.hairline, RoundedCornerShape(12.dp)).padding(horizontal = 10.dp, vertical = 6.dp),
                Arrangement.spacedBy(4.dp), Alignment.CenterHorizontally) {
                Text(time, style = Type.group, color = tones.ink)
                // Around the button as the bubble marks it: lime with a dark line at both sides, so that it is seen on every ground.
                Box(Modifier.background(Tones.deep, CircleShape).padding(1.5.dp).background(Tones.lime, CircleShape).padding(3.dp).background(Tones.deep, CircleShape).padding(1.dp)
                    .background(tones.panel, CircleShape).padding(horizontal = 8.dp, vertical = 4.dp)) { Small(words(S.setup_deed_start)) }
            }
        }
    }
}

// ---- 3 ----

/** What is known about turning speech into text on this phone. THERE is certain, UNKNOWN is what Android does not say. */
/** ABSENT: it can turn speech into text, but not in this language, and there is nothing to download. */
internal enum class Speech { UNKNOWN, THERE, MISSING, LOADING, FAILED, ABSENT, CANNOT;
    val cannot get() = this == ABSENT || this == CANNOT
}
internal enum class Answer { NONE, YES, NO, BLOCKED, TYPE;
    fun shown(granted: Boolean) = when {
        this == TYPE -> NO
        granted -> YES
        this == YES -> NONE
        else -> this
    }
}

/** Only what Android says for certain counts. If it says nothing at all, nothing is claimed. */
internal fun speechOf(packs: SpeechPacks) = when (packs.state) {
    Pack.READY -> Speech.THERE
    Pack.PENDING -> Speech.LOADING
    Pack.DOWNLOAD -> Speech.MISSING
    Pack.UNAVAILABLE -> Speech.ABSENT
    else -> Speech.UNKNOWN
}

/** Null where something else than this phone listens. */
@Composable internal fun speechOfPhone(ui: Pages): SpeechOfPhone? {
    val choice = ui.settings
    val phone = remember(choice) { if (choice.nearEars) SpeechOfPhone(ui.app, ui.app.speechLocale(choice.language).toLanguageTag()) else null }
    DisposableEffect(phone) { onDispose { phone?.close() } }
    LaunchedEffect(phone, ui.refresh) { phone?.look() }
    return phone
}

@Composable internal fun Setup.Talk() {
    val phone = speechOfPhone(ui)
    var said by rememberSaveable { mutableStateOf(Answer.NONE) }
    fun say(answer: Answer) { said = answer; ui.requests.edit { putBoolean(PREFERS, answer == Answer.TYPE) } }
    val activity = LocalActivity.current
    val microphone = Manifest.permission.RECORD_AUDIO
    var before by rememberSaveable { mutableStateOf(false) }
    val ask = ui.asking(microphone) { ui.microphone = it; say(answered(it, before, activity?.shouldShowRequestPermissionRationale(microphone) == true)) }
    // Allowed in Android's settings after all.
    LaunchedEffect(ui.microphone) { if (ui.microphone && (said == Answer.NO || said == Answer.BLOCKED)) say(Answer.YES) }
    TalkView(said.shown(ui.microphone),
        phone?.state ?: Speech.THERE, phone?.language ?: "", ui.settings.nearEars, !ui.requests.getBoolean(microphone, false) || activity?.shouldShowRequestPermissionRationale(microphone) == true,
        { say(Answer.NONE); before = ui.requests.getBoolean(microphone, false) || activity?.shouldShowRequestPermissionRationale(microphone) == true; ask() },
        { say(Answer.TYPE) }, { ui.appInfo() }) { phone?.download() }
}

/** What came of Android's question about the microphone. [before]: it was refused once already. Without a new reason to ask ([again]) Android shows it no more.
 * After the first time that says nothing yet: whoever only taps beside the question can be asked once more. */
internal fun answered(allowed: Boolean, before: Boolean, again: Boolean) = if (allowed) Answer.YES else if (before && !again) Answer.BLOCKED else Answer.NO

/** What was asked before and how it was answered. Settings reads it too: whoever chose to type is not told that the microphone is missing. */
/** When a page of Settings last found the brain that is set now. */
internal var Pages.brainThere: Long
    get() = requests.getLong("brain", 0)
    set(value) = requests.edit { putLong("brain", value) }
internal val Pages.requests: SharedPreferences get() = app.getSharedPreferences("permission_requests", Context.MODE_PRIVATE)
internal const val PREFERS = "prefer_typing"

/** Android's own question. The bubble steps aside for it, so that it never lies over a button there. */
@Composable private fun Pages.asking(permission: String, then: (Boolean) -> Unit): () -> Unit {
    val question = rememberLauncherForActivityResult(RequestPermission()) { requests.edit { putBoolean(permission, !it) }; then(it) }
    return { aside(); question.launch(permission) }
}

/** [asks]: it is certain that Android still shows its question. */
@Composable internal fun Setup.TalkView(answer: Answer, speech: Speech, language: String, near: Boolean, asks: Boolean, allow: () -> Unit, type: () -> Unit, settings: () -> Unit, download: () -> Unit) {
    val cannot = speech.cannot
    val blocked = answer == Answer.BLOCKED && !cannot
    val missing = answer != Answer.NO && !blocked && (speech == Speech.MISSING || speech == Speech.FAILED)
    val byKeys = answer == Answer.NO || cannot
    val ended = !missing && !blocked && (answer != Answer.NONE || cannot)
    val news = when {
        speech == Speech.CANNOT -> words(S.setup_talk_cannot)
        speech == Speech.ABSENT -> words(S.setup_talk_absent, Locale.forLanguageTag(language).getDisplayLanguage(LocalConfiguration.current.locales[0]))
        // The bubble isn't there on this page. It gets its turn when they try it.
        answer == Answer.NO -> words(S.setup_talk_no_app)
        blocked -> words(S.setup_talk_blocked)
        speech == Speech.MISSING -> words(S.setup_talk_missing, Locale.forLanguageTag(language).getDisplayLanguage(LocalConfiguration.current.locales[0]))
        speech == Speech.FAILED -> words(S.setup_talk_load_failed)
        speech == Speech.LOADING -> words(S.setup_talk_loading, Locale.forLanguageTag(language).getDisplayLanguage(LocalConfiguration.current.locales[0])) + " " + words(if (answer == Answer.YES) S.setup_talk_wait else S.setup_talk_meanwhile)
        answer == Answer.YES -> words(S.setup_talk_yes_app)
        else -> null
    }
    val art = roomy && tall
    val allowed = answer == Answer.YES && !missing && speech != Speech.LOADING && !cannot
    // One card: the sign, what is new, and what is always true about the voice.
    Step(words(S.setup_talk), ended, aside = true, content = {
        Card(pad = 20.dp, gap = 16.dp) {
            if (art) { if (allowed) Tick(72.dp) else Box(Modifier.size(72.dp).background(Tones.deep, CircleShape).border(1.dp, if (tones.dark) tones.edge else Tones.deep, CircleShape), Alignment.Center) {
                Sign(if (byKeys) R.drawable.s_keyboard else if (missing || speech == Speech.LOADING) R.drawable.s_download else R.drawable.s_mic, Tones.lime, 32.dp)
            } }
            news?.let { Text(it, Modifier.fillMaxWidth().semantics { liveRegion = LiveRegionMode.Polite }, style = Type.said, color = tones.ink) }
            // It is only said where it is certain that this phone can do it by itself.
            if (!near) Promise(R.drawable.s_globe, words(S.setup_talk_other), strong = news == null)
            else if (speech == Speech.UNKNOWN) Promise(R.drawable.s_help, words(S.setup_talk_unknown), strong = news == null)
            else if (!cannot) Promise(R.drawable.s_lock, words(S.setup_talk_here), strong = news == null)
            if (!cannot) Promise(R.drawable.s_mic, words(S.setup_talk_only))
            // Of Android's three answers only this one lasts.
            if (asks && !ended && !blocked && !missing) Promise(R.drawable.s_look_info, words(S.setup_talk_next))
        }
    }, bottom = {
        if (ended) {
            if (answer == Answer.NO || answer == Answer.BLOCKED) Press(words(S.setup_talk_continue), Kind.MAIN) { type(); next() }
            else Press(words(S.setup_continue), Kind.MAIN, click = next)
            if (speech == Speech.ABSENT || speech == Speech.CANNOT) Press(words(S.brain_voice_page)) { ui.open(Page.Voice) }
        } else {
            if (blocked) Press(words(S.settings_open_settings), Kind.MAIN, click = settings)
            else if (missing) Press(words(if (speech == Speech.FAILED) S.setup_try_again else S.setup_talk_download), Kind.MAIN, sign = R.drawable.s_download, click = download)
            else Press(words(S.setup_talk_allow), Kind.MAIN, sign = R.drawable.s_mic, click = allow)
            if (blocked) Press(words(S.setup_talk_continue), sign = R.drawable.s_keyboard) { type(); next() }
            else Press(words(S.setup_talk_type), sign = R.drawable.s_keyboard, click = type)
        }
    })
}

/** Asks Android what it has for one language, and lets it fetch that. Android says little about it, so every answer may be missing. */
internal class SpeechOfPhone(private val app: Terp, val language: String) {
    var state by mutableStateOf(first())
        private set
    private fun first() = when {
        Build.VERSION.SDK_INT < 31 || !SpeechRecognizer.isOnDeviceRecognitionAvailable(app) -> Speech.CANNOT
        Build.VERSION.SDK_INT < 33 -> Speech.THERE      // It is on the phone, and there is no way to ask for more.
        else -> Speech.UNKNOWN
    }
    // As Android's own list writes the language, once it has shown one.
    private var tag = language
    private val wish get() = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
        .putExtra(RecognizerIntent.EXTRA_LANGUAGE, tag)
    private var phone: SpeechRecognizer? = null

    @SuppressLint("NewApi")    // From 33 on, and only when it can do it at all.
    private fun ask(what: (SpeechRecognizer) -> Unit): Boolean = Build.VERSION.SDK_INT >= 33 && state != Speech.CANNOT && try {
        what(phone ?: SpeechRecognizer.createOnDeviceSpeechRecognizer(app).also { phone = it }); true
    } catch (_: RuntimeException) { false }

    @SuppressLint("NewApi") fun look() {
        // It can be switched on or off in Android meanwhile.
        val now = first()
        if (now == Speech.CANNOT || state == Speech.CANNOT) state = now
        ask { it.checkRecognitionSupport(wish, app.mainExecutor, support()) }
    }

    @RequiresApi(33) private fun support() = object : RecognitionSupportCallback {
        override fun onSupportResult(found: RecognitionSupport) {
            val packs = speechPacks(language, true, found.installedOnDeviceLanguages, found.pendingOnDeviceLanguages, found.supportedOnDeviceLanguages, emptyList())
            tag = packs.tag
            val now = speechOf(packs)
            // Until the download shows up in Android's lists, it goes on.
            if (now != Speech.MISSING && now != Speech.ABSENT || state != Speech.LOADING && (state != Speech.FAILED || now == Speech.ABSENT)) state = now
        }
        override fun onError(error: Int) = Unit
    }

    @SuppressLint("NewApi") fun download() {
        val begun = ask { if (Build.VERSION.SDK_INT >= 34) it.triggerModelDownload(wish, app.mainExecutor, loading()) else it.triggerModelDownload(wish) }
        state = if (begun) Speech.LOADING else Speech.FAILED
    }

    @RequiresApi(34) private fun loading() = object : ModelDownloadListener {
        override fun onProgress(percent: Int) = Unit
        override fun onSuccess() { state = Speech.THERE }
        override fun onScheduled() { state = Speech.LOADING }
        override fun onError(error: Int) { state = Speech.FAILED }
    }

    fun close() { phone?.destroy(); phone = null }
}

// ---- 4 ----

internal enum class Pick(@StringRes val title: Int, @StringRes val more: Int, val page: Page? = null) {
    NONE(S.setup_think_none, S.setup_think_none_more), SERVER(S.setup_think_server, S.setup_think_server_more, Page.Server),
    CHATGPT(S.plan_name, S.plan_more, Page.Thinking),
    PROVIDER(S.setup_think_provider, S.setup_think_provider_more, Page.Provider), CLAUDE(S.setup_think_claude, S.setup_think_claude_more, Page.Claude);

    companion object {
        fun of(all: All) = when (all.brain) { BrainKind.NONE -> NONE; BrainKind.CHATGPT -> CHATGPT; BrainKind.ANTHROPIC -> CLAUDE; BrainKind.ADDRESS -> if (AddressProvider.at(all.address) == null) SERVER else PROVIDER }
    }
}

@Composable internal fun Setup.Think() {
    // Only what is really set up counts. Whoever comes back from one of the pages without it is where they were.
    var touched by rememberSaveable { mutableStateOf("") }
    val real = Pick.of(ui.settings)
    val pick = Pick.entries.find { it.name == touched } ?: real
    if (touched == Pick.CHATGPT.name) {
        Step(words(S.plan_name), bottom = {
            Press(words(S.back), Kind.PLAIN, enabled = !ui.writing) { touched = "" }
        }) {
            PlanChoice(ui, keysLost(ui), next)
        }
        return
    }
    ThinkView(pick, set = pick == real, { touched = it.name }) {
        touched = ""
        when {
            pick == real -> next()
            pick.page != null -> ui.open(pick.page)
            else -> ui.edit(after = next) { ui.app.settings.all = ui.app.settings.all.copy(brain = BrainKind.NONE, model = "", sees = false, pictures = false) }
        }
    }
}

@Composable internal fun Setup.ThinkView(pick: Pick, set: Boolean, choose: (Pick) -> Unit, go: () -> Unit) =
    Step(words(S.setup_think), gap = 12.dp, bottom = { Press(words(if (pick == Pick.NONE) S.setup_think_without else if (set) S.setup_continue else S.setup_think_set_up), Kind.MAIN, click = go) }) {
        Body(words(if (ui.access) S.setup_think_why else S.setup_think_off))
        Column(Modifier.selectableGroup(), Arrangement.spacedBy(12.dp)) {
            for (one in listOf(Pick.CHATGPT) + Pick.entries.filter { it != Pick.CHATGPT }) {
                // What it gets has to be read before the choice, not under the last card, where nobody scrolls to.
                if (one == Pick.CHATGPT) Column(verticalArrangement = Arrangement.spacedBy(4.dp)) { Group(words(S.setup_think_these)); Body(words(S.setup_think_also)) }
                ChoiceCard(words(one.title), words(one.more), one == pick) { choose(one) }
            }
        }
    }

// ---- 6 ----

/** How far one of the three is. BY_HAND: this phone has no question for it, so the page shows the way. */
internal enum class Extra { AWAY, ASK, CONFIRM, BY_HAND, MANUAL, THERE }

internal fun offer(added: Boolean, supported: Boolean, asked: Boolean = false, failed: Boolean = false) = when {
    added -> Extra.THERE
    failed -> Extra.MANUAL
    !supported -> Extra.BY_HAND
    asked -> Extra.CONFIRM
    else -> Extra.ASK
}

/** Android's own installer put it here, from a file, and no store. Somebody allowed that, and perhaps turned off Samsung's Auto Blocker for it. */
internal fun byHand(installer: String?) = installer != null && "packageinstaller" in installer

@Composable internal fun Setup.Ready() {
    val app = ui.app
    val widgets = remember { AppWidgetManager.getInstance(app) }
    val tile = remember { app.packageManager.queryIntentServices(Intent(TileService.ACTION_QS_TILE).setPackage(app.packageName), 0).firstOrNull()?.serviceInfo?.let { ComponentName(it.packageName, it.name) } }
    val revision by Widgets.revision.collectAsState()
    val added = remember(ui.refresh, revision) { app.ids(Widget.Ask).isNotEmpty() }
    val tiled = remember(ui.refresh, revision) { app.choices.getBoolean("tile", false) }
    var asked by rememberSaveable { mutableIntStateOf(0) }
    var barFailed by rememberSaveable { mutableStateOf(false) }
    var tileFailed by rememberSaveable { mutableStateOf(false) }
    // The launcher never reports a refusal. Leave Add available while waiting for onUpdate.
    LaunchedEffect(asked, added) { if (asked > 0) { if (!added) delay(15000); asked = 0 } }
    val activity = LocalActivity.current
    val ask = if (Build.VERSION.SDK_INT < 33) null else ui.asking(Manifest.permission.POST_NOTIFICATIONS) { ui.notices = it }
    val canPin = remember(ui.refresh) { runCatching { widgets.isRequestPinAppWidgetSupported }.getOrDefault(false) }

    val typing = remember(ui.refresh) { ui.requests.getBoolean(PREFERS, false) }
    // Stop is on one kind of notification, which can be off by itself.
    val blocked = remember(ui.refresh, ui.decided, ui.notices) { app.getSystemService(NotificationManager::class.java).off(Notices.WORK) }
    val missing = listOfNotNull(CONNECT.takeIf { !ui.access }, 2.takeIf { !ui.microphone && !typing }, 3.takeIf { ui.settings.brain == BrainKind.NONE })
    val own by produceState<Int?>(null, ui.refresh) { value = withContext(Dispatchers.IO) { privateCount(app.closed) } }
    val ears = remember(ui.refresh, ui.settings) { canHear(app, ui.settings) }
    val byHand = remember { runCatching { byHand(app.packageManager.getInstallSourceInfo(app.packageName).initiatingPackageName) }.getOrDefault(false) }
    ReadyView(missing, own ?: 0, number != null && byHand, ui.microphone && !ui.muted() && ears, offer(added, canPin, asked > 0, barFailed || !canPin),
        if (tile == null) Extra.AWAY else offer(tiled, Build.VERSION.SDK_INT >= 33, failed = tileFailed),
        if (Build.VERSION.SDK_INT < 33) Extra.AWAY else if (ui.notices && !blocked) Extra.THERE else Extra.ASK,
        addBar = {
            ui.aside()
            // It is added now and used after the first start.
            val now = with(Widgets) { app.common(app.look.all, setup = false, ui.microphone, canHear(app, ui.settings)) }
            if (app.pin(Widget.Ask, false, now)) asked++ else barFailed = true
        },
        addTile = {
            ui.aside()
            if (Build.VERSION.SDK_INT >= 33) try {
                app.getSystemService(StatusBarManager::class.java).requestAddTileService(tile!!, app.getString(S.app_name), Icon.createWithResource(app, R.drawable.terp_mark), app.mainExecutor) {
                    when (it) {
                        StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_ADDED, StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_ALREADY_ADDED -> {
                            app.choices.edit { putBoolean("tile", true) }; Widgets.changed()
                        }
                        StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_NOT_ADDED -> Unit
                        else -> tileFailed = true
                    }
                }
            } catch (_: RuntimeException) { tileFailed = true }
        },
        allow = {
            // After the last no Android asks no more. Then only its own page is left.
            val asks = Manifest.permission.POST_NOTIFICATIONS.let { !ui.requests.getBoolean(it, false) || activity?.shouldShowRequestPermissionRationale(it) == true }
            if (ui.notices) ui.toAndroid(S.setup_no_info, app.kind(Notices.WORK))
            else if (asks && ask != null) ask() else ui.toAndroid(S.setup_no_info, Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, app.packageName))
        })
}

/** [missing] are the steps that are not done, [own] how many apps were made private. [talks]: the Ask bar has a microphone that hears. */
@Composable internal fun Setup.ReadyView(missing: List<Int>, own: Int, byHand: Boolean, talks: Boolean, bar: Extra, tile: Extra, stop: Extra, addBar: () -> Unit, addTile: () -> Unit, allow: () -> Unit) =
    Step(words(when { CONNECT in missing -> S.setup_ready_disconnected; missing.isEmpty() -> S.setup_ready; else -> S.setup_ready_short }), ended = true, gap = 12.dp, bottom = { Press(words(S.setup_ready_go), Kind.MAIN, click = next) }) {
        val off = missing.filter { it != 3 }
        if (off.isNotEmpty()) Column(Modifier.padding(bottom = 4.dp), Arrangement.spacedBy(8.dp)) {
            Body(words(S.setup_ready_off))
            Chips { for (step in off) Chip(words(if (step == CONNECT) S.setup_ready_connect else S.setup_ready_microphone)) { this@ReadyView.to(step) } }
        }
        if (3 in missing) Rows({ Line(words(S.setup_ready_add_brain), words(S.setup_ready_longer), R.drawable.s_brain.takeIf { roomy }) { this@ReadyView.to(3) } })
        Offer(bar, S.setup_ready_bar, if (talks) S.setup_ready_bar_more else S.widgets_ask_about, S.setup_ready_add, S.setup_ready_add_bar, S.setup_ready_added,
            S.setup_ready_how_bar, S.setup_ready_bar_how, { BarShape(talks) }, addBar)
        Offer(tile, S.setup_ready_tile, if (tile == Extra.THERE && !samsungPhone) S.setup_ready_tile_more else S.widgets_tile_about, S.setup_ready_add, S.setup_ready_add_tile, S.setup_ready_added,
            S.setup_ready_how_tile, if (samsungPhone) S.setup_ready_tile_galaxy else S.setup_ready_tile_how, { TileShape() }, addTile)
        Offer(stop, S.setup_ready_stop, S.setup_ready_stop_more, S.setup_ready_allow, S.setup_ready_allow_stop, S.setup_ready_allowed, 0, 0, { NoteShape() }, allow)
        Rows({ Line(words(S.settings_asking_private), if (own == 0) words(S.setup_ready_private) else privateApps(own), R.drawable.s_lock.takeIf { roomy }, broken = own < 0) { ui.open(Page.Private) } },
            if (byHand) ({ Line(words(S.setup_ready_protect), words(S.setup_ready_protect_more), R.drawable.s_shield.takeIf { roomy }) { ui.open(Page.Installing) } }) else null, signs = roomy)
        // Whoever comes here again may have chosen another time.
        if (ui.settings.historyDays == 30) Text(words(S.setup_ready_keeps), style = Type.small, color = tones.second)
    }

@Composable private fun Offer(state: Extra, @StringRes name: Int, @StringRes more: Int, @StringRes ask: Int, @StringRes askSpoken: Int, @StringRes there: Int,
    @StringRes howSpoken: Int, @StringRes way: Int, picture: @Composable () -> Unit, click: () -> Unit) {
    if (state == Extra.AWAY) return
    var open by rememberSaveable { mutableStateOf(false) }
    val shown = state == Extra.MANUAL || state == Extra.BY_HAND && open
    val canAsk = state == Extra.ASK || state == Extra.CONFIRM
    BoxWithConstraints {
        val ruler = rememberTextMeasurer()
        val density = LocalDensity.current
        val word = with(density) { words(name).split(' ').maxOf { ruler.measure(it, Type.row, softWrap = false).size.width }.toDp() }
        val action = with(density) { ruler.measure(words(if (canAsk) ask else there), Type.button, softWrap = false).size.width.toDp() }
        val preview = roomy && word + 108.dp <= maxWidth
        val beside = preview && maxWidth >= maxOf(344.dp, word + action + 160.dp) && state != Extra.BY_HAND && state != Extra.MANUAL
        @Composable fun End(modifier: Modifier) = if (state == Extra.THERE) Row(modifier.semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite },
            Arrangement.spacedBy(6.dp), Alignment.CenterVertically) {
            Sign(R.drawable.s_check, tones.green, 20.dp); Text(words(there), style = Type.button, color = tones.green)
        } else {
            val spoken = words(if (canAsk) askSpoken else howSpoken)
            val name = Modifier.semantics { contentDescription = spoken; if (shown) collapse { open = false; true } else if (state == Extra.BY_HAND) expand { open = true; true } }
            Press(words(if (canAsk) ask else S.setup_ready_how), modifier = modifier.then(name), high = 48.dp) { if (canAsk) click() else open = !open }
        }
        Card {
            Row(Modifier.fillMaxWidth().heightIn(min = 56.dp), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
                if (preview) Box(Modifier.width(64.dp).clearAndSetSemantics { }, Alignment.Center) { picture() }
                Column(Modifier.weight(1f).semantics(mergeDescendants = true) { }) {
                    Text(words(name), style = Type.row, color = tones.ink)
                    Body(words(more))
                }
                if (beside) End(Modifier)
            }
            if (!beside && state != Extra.MANUAL) End(if (state == Extra.THERE) Modifier else Modifier.fillMaxWidth())
            if (state == Extra.CONFIRM) Body(words(S.widgets_confirm), Modifier.semantics { liveRegion = LiveRegionMode.Polite }, tones.green)
            if (shown) Body(words(way), Modifier.semantics { liveRegion = LiveRegionMode.Polite }, tones.ink)
            // What to do now comes first, then where it is found later.
            if (state != Extra.THERE) Text(words(if (name == S.setup_ready_stop) S.setup_ready_permissions else S.setup_ready_later), style = Type.small, color = tones.second)
        }
    }
}

// The three as they look on the phone, small. All of it is shape, nothing is to read.
@Composable private fun Written(width: Int, strong: Boolean = false) = Box(Modifier.size(width.dp, 4.dp).background(if (strong) tones.ink else tones.edge, CircleShape))

/** With the button that the widget would have now. */
@Composable private fun BarShape(talks: Boolean) = Row(Modifier.size(64.dp, 28.dp).background(tones.canvas, CircleShape).border(1.dp, tones.edge, CircleShape)
    .padding(start = 7.dp, end = 4.dp), Arrangement.SpaceBetween, Alignment.CenterVertically) {
    Bars(tones.green, Modifier.size(14.dp)); Written(14, strong = true)
    Box(Modifier.size(20.dp).background(tones.action, CircleShape).border(1.dp, tones.actionEdge, CircleShape), Alignment.Center) { Sign(if (talks) R.drawable.s_mic else R.drawable.s_keyboard, tones.onAction, 12.dp) }
}

@Composable private fun TileShape() = Row(Modifier.size(64.dp, 36.dp).background(tones.neutral, RoundedCornerShape(12.dp)).border(1.dp, tones.edge, RoundedCornerShape(12.dp))
    .padding(horizontal = 8.dp), Arrangement.spacedBy(7.dp), Alignment.CenterVertically) {
    Bars(tones.green, Modifier.size(18.dp))
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) { Written(22, strong = true); Written(14) }
}

@Composable private fun NoteShape() = Row(Modifier.size(64.dp, 40.dp).background(tones.canvas, RoundedCornerShape(10.dp)).border(1.dp, tones.edge, RoundedCornerShape(10.dp))
    .padding(horizontal = 8.dp), Arrangement.SpaceBetween, Alignment.CenterVertically) {
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) { Written(20, strong = true); Written(14) }
    Box(Modifier.size(20.dp).background(tones.neutral, CircleShape).border(1.dp, tones.edge, CircleShape), Alignment.Center) { Box(Modifier.size(8.dp).background(tones.ink, RoundedCornerShape(2.dp))) }
}
