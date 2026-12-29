package com.onlyterp.terppilot.draw

import android.content.Context
import android.content.Intent
import android.content.pm.ActivityInfo
import android.content.pm.ResolveInfo
import android.graphics.Insets
import android.net.ConnectivityManager
import android.os.Handler
import android.provider.AlarmClock
import android.provider.Settings.Global
import android.view.WindowInsets
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.kit.Dressed
import com.onlyterp.terppilot.kit.tones
import com.onlyterp.terppilot.ui.HomePage
import com.onlyterp.terppilot.ui.NEEDS_BRAIN
import com.onlyterp.terppilot.ui.Page
import com.onlyterp.terppilot.ui.Pages
import com.onlyterp.terppilot.ui.PagesView
import com.onlyterp.terppilot.ui.requests
import com.onlyterp.terppilot.ui.PREFERS
import org.robolectric.Robolectric
import org.robolectric.Shadows.shadowOf
import org.robolectric.shadows.ShadowChoreographer
import org.robolectric.shadows.ShadowSpeechRecognizer
import terp.core.*
import terp.core.Routines.Routine
import terp.core.View.Mode
import java.time.Duration
import java.util.Calendar

private val none = Settings.All(welcomed = true)
private val claude = none.copy(brain = Settings.BrainKind.ANTHROPIC, model = "claude-sonnet-5-6", sees = true, pictures = true)
private val server = none.copy(brain = Settings.BrainKind.ADDRESS, address = "http://192.168.1.20:8080/v1", model = "qwen4-27b")

private const val LATE = "Text Priya that I’m ten minutes late"
private const val SEND = "Press “Send” in Messages (“Priya”)?\nTo: Priya\nText message — “I’m ten minutes late.”"
private const val SENT = "Sent to Priya: “I’m ten minutes late.”"
private val steps = listOf(Event.Did("Opened Messages"), Event.Did("Pressed “Priya”"), Event.Did("Wrote text in “Text message”"))

/** Its steps, in the language of the page as the app writes them: by its words Home knows what failed. That language is only set when a scene is drawn, so they come right after it. */
private fun Scene.took(steps: Terp.() -> List<Event.Did> = { taken() }) = Scene(name, page, connected, microphone, settings, view, fill = {
    val now = view.copy(steps = steps())
    Handler(mainLooper).post { Stage.now(now) }
})
private fun Terp.opened(app: String, ok: Boolean = true) = Event.Did(says(Line(Line.Key.STEP_OPENED, app)), ok)
private fun Terp.pressed(name: String, ok: Boolean = true) = Event.Did(says(Line(Line.Key.STEP_PRESSED, "“$name”")), ok)
private fun Terp.taken() = listOf(opened("Messages"), pressed("Priya"), Event.Did(says(Line(Line.Key.STEP_WROTE_TEXT_IN, "“Text message”"))))

private fun at(hour: Int, minute: Int, day: Int = 0) = Calendar.getInstance().apply { add(Calendar.DAY_OF_YEAR, -day); set(Calendar.HOUR_OF_DAY, hour); set(Calendar.MINUTE, minute) }.timeInMillis
private fun Terp.kept(status: Status = Status.DONE, told: String = SENT, said: String = LATE, at: Long = at(9, 38), brain: String = claude.model) =
    history.add(History.Entry(at, said, status, told, steps.map { it.what }, brain))
private fun Terp.routine(vararg names: String) = names.forEach { routines.save(Routine(it, listOf("Turn on do not disturb", "Set a timer for ten minutes"))) }
private fun Terp.usual() { kept(); routine("Morning check", "Bedtime") }

/** On a phone with a clock and a calculator that can hear. Robolectric's has no app at all, and can't turn speech into text. */
private fun Scene.onPhone() = Scene(name, page, connected, microphone, settings, view, look = look, alone = alone, fill = {
    ShadowSpeechRecognizer.setIsOnDeviceRecognitionAvailable(true)
    for (intent in listOf(Intent(AlarmClock.ACTION_SET_TIMER), Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_APP_CALCULATOR)))
        shadowOf(packageManager).addResolveInfoForIntent(intent, ResolveInfo().apply { activityInfo = ActivityInfo().apply { packageName = "com.example.tools"; name = "Tool" } })
    fill(this)
})

private fun Terp.offline() = shadowOf(getSystemService(ConnectivityManager::class.java)).setActiveNetworkInfo(null)

private fun done(status: Status, say: String, said: String = LATE) = View(Mode.DONE, said, outcome = Outcome(status, say))

/** What one can choose from ends with the last word of it. */
internal const val FOUR_TOMS = "Which Tom do you mean: Tom Reed from work, Tom from the football club, Tom Baker the plumber, or Tom Hughes next door?"

/** Home with its field open. Android draws the keyboard, so here is only a grey field as high as one. */
private fun typing(words: String, whole: Boolean = false, cleared: Boolean = false, answer: String? = null): @Composable () -> Unit = {
    Dressed(Terp.here.look.all) {
        val scope = rememberCoroutineScope()
        val way = remember { mutableStateOf(listOf("Home ")) }
        val ui = remember { Pages(Terp.here, way, scope).apply { microphone = true; draft = words } }
        val view = LocalView.current
        val high = LocalConfiguration.current.screenHeightDp.let { if (it < 480) 170.dp else 300.dp }
        val pixels = with(LocalDensity.current) { high.roundToPx() }
        fun keyboard(there: Boolean) = view.rootView.dispatchApplyWindowInsets(WindowInsets.Builder(view.rootWindowInsets)
            .setInsets(WindowInsets.Type.ime(), Insets.of(0, 0, 0, if (there) pixels else 0)).setVisible(WindowInsets.Type.ime(), there).build())
        LaunchedEffect(Unit) {
            if (cleared) {
                ui.show(view.context.getString(R.string.home_cleared)) {}
                return@LaunchedEffect
            }
            keyboard(true)
            if (answer != null) {
                withFrameMillis { it }.let { from -> while (withFrameMillis { it } < from + 300) Unit }
                (view as ViewRootForTest).semanticsOwner.getAllSemanticsNodes(true).first { SemanticsActions.SetText in it.config }.config[SemanticsActions.SetText].action!!(androidx.compose.ui.text.AnnotatedString(answer))
            }
            if (!whole) return@LaunchedEffect
            withFrameMillis { it }.let { from -> while (withFrameMillis { it } < from + 300) Unit }
            val all = (view as ViewRootForTest).semanticsOwner.getAllSemanticsNodes(true).find { it.named(view.context.getString(R.string.home_show_all)) || it.named(view.context.getString(R.string.home_show)) } ?: return@LaunchedEffect
            all.config[SemanticsActions.OnClick].action!!()
            keyboard(false)
        }
        Box {
            PagesView(ui) { HomePage(ui) }
            Box(Modifier.align(Alignment.BottomCenter).fillMaxWidth().windowInsetsBottomHeight(androidx.compose.foundation.layout.WindowInsets.ime).background(tones.neutral))
        }
    }
}

internal fun SemanticsNode.named(name: String) = SemanticsActions.OnClick in config &&
    (config.getOrNull(SemanticsProperties.Text)?.any { it.text == name } == true || config.getOrNull(SemanticsProperties.ContentDescription)?.contains(name) == true)

private const val LONG = "Text Tom that I’m running ten minutes late.\nAsk Mia for the tickets, the blue umbrella and the book that she left in the car.\nThen find the way to the lake and tell Priya when I will be there."
private const val LONGER = "$LONG\nIf Priya is not at the lake yet, ask her whether I should bring something to eat, and look up which shops on the way are still open.\nPut whatever she wants on my shopping list.\n" +
    "Then set a timer for forty minutes, so that I do not forget the parking ticket.\nAnd tell Mia and Tom where we will meet, that the boat leaves at four, and that they need warm jackets."

/** The living bars are only there with movement. Robolectric draws the next frame at once, for ever, so here the frames come with some time between them. */
private fun moves(yes: Boolean) {
    ShadowChoreographer.setFrameDelay(Duration.ofMillis(50))
    ShadowChoreographer.setPaused(yes)
    Global.putFloat(Terp.here.contentResolver, Global.ANIMATOR_DURATION_SCALE, if (yes) 1f else 0f)
}

private val bars: @Composable () -> Unit = {
    Dressed(Terp.here.look.all) {
        remember { moves(true) }
        DisposableEffect(Unit) { onDispose { moves(false) } }
        val scope = rememberCoroutineScope()
        val way = remember { mutableStateOf(listOf("Home ")) }
        val ui = remember { Pages(Terp.here, way, scope).apply { microphone = true } }
        PagesView(ui) { HomePage(ui) }
    }
}

/** The bubble was sent away for an hour. Only the running service knows that. */
private val hidden: @Composable () -> Unit = {
    Dressed(Terp.here.look.all) {
        val saved = remember { Terp.here.getSharedPreferences("bubble", Context.MODE_PRIVATE) }
        val service = remember {
            saved.edit().putLong("until", System.currentTimeMillis() + 1_800_000).commit()
            Robolectric.buildService(Hands::class.java).create().also { Hands::class.java.getDeclaredMethod("onServiceConnected").apply { isAccessible = true }.invoke(it.get()) }
        }
        DisposableEffect(Unit) { onDispose { service.destroy(); saved.edit().remove("until").commit() } }
        val scope = rememberCoroutineScope()
        val way = remember { mutableStateOf(listOf("Home ")) }
        val ui = remember { Pages(Terp.here, way, scope).apply { microphone = true; access = true } }
        PagesView(ui) { HomePage(ui) }
    }
}

/** Android won't ask for the microphone again. */
private fun refused(typing: Boolean): @Composable () -> Unit = {
    Dressed(Terp.here.look.all) {
        val scope = rememberCoroutineScope()
        val way = remember { mutableStateOf(listOf("Home ")) }
        val ui = remember { Pages(Terp.here, way, scope).apply { access = true; requests.edit().putBoolean(android.Manifest.permission.RECORD_AUDIO, true).putBoolean(PREFERS, typing).commit() } }
        DisposableEffect(Unit) { onDispose { ui.requests.edit().clear().commit() } }
        PagesView(ui) { HomePage(ui) }
    }
}

/** Somebody waited on Home, and now it is over. */
private fun ended(outcome: View): @Composable () -> Unit = {
    Dressed(Terp.here.look.all) {
        val scope = rememberCoroutineScope()
        val way = remember { mutableStateOf(listOf("Home ")) }
        val ui = remember { Pages(Terp.here, way, scope).apply { microphone = Terp.here.checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) == 0; access = true } }
        PagesView(ui) { HomePage(ui) }
        LaunchedEffect(Unit) {
            withFrameMillis { it }.let { from -> while (withFrameMillis { it } < from + 300) Unit }
            Stage.now(outcome)
        }
    }
}

internal val homeScenes = listOf(
    Scene("HomeReady", Page.Home, settings = claude, fill = { usual() }),
    Scene("HomeNew", Page.Home),
    Scene("HomeServer", Page.Home, settings = server, fill = { kept(Status.ANSWER, "The museum opens at ten tomorrow. The last tour starts at four, and it is free on Sundays.", "When does the museum open?", at(16, 5, 1), server.model) }),
    Scene("HomeHidden", Page.Home, settings = claude, alone = hidden),
    Scene("HomeOffTold", Page.Home, connected = false, fill = { kept(Status.ANSWER, "17 × 23 = 391", "17 times 23", brain = "") }),
    Scene("HomeOffMute", Page.Home, connected = false, microphone = false),
    Scene("HomeMute", Page.Home, settings = claude, microphone = false, fill = { usual() }),
    Scene("HomeRefused", Page.Home, settings = claude, microphone = false, alone = refused(false)),
    Scene("HomePrefersTyping", Page.Home, microphone = false, alone = refused(true)),
    Scene("HomeMuted", Page.Home, alone = {
        val audio = Terp.here.getSystemService(android.media.AudioManager::class.java)
        DisposableEffect(audio) {
            val before = audio.isMicrophoneMute
            audio.isMicrophoneMute = true
            onDispose { audio.isMicrophoneMute = before }
        }
        Dressed(Terp.here.look.all) {
            val scope = rememberCoroutineScope()
            val ui = remember { Pages(Terp.here, mutableStateOf(listOf("Home ")), scope).apply { access = true; microphone = true } }
            LaunchedEffect(Unit) { ui.refresh++ }
            PagesView(ui) { HomePage(ui) }
        }
    }),
    Scene("HomeSilent", Page.Home, settings = server, fill = { kept(Status.ERROR, says(Line(Line.Key.BRAIN_TIMEOUT)), at = System.currentTimeMillis() - 60_000, brain = server.model) }),
    Scene("HomeNoKey", Page.Home, settings = claude, fill = { noKey(); usual() }),
    Scene("HomeCut", Page.Home, settings = claude, fill = { usual(); unfinished.cut.value = true }),
    Scene("HomeOffline", Page.Home, settings = claude, fill = { offline(); usual() }),
    Scene("HomeOffBrain", Page.Home, settings = server, connected = false, microphone = false, fill = { kept(Status.ERROR, says(Line(Line.Key.BRAIN_TIMEOUT)), at = System.currentTimeMillis() - 60_000, brain = server.model) }),
    Scene("HomeAllMissing", Page.Home, settings = server, connected = false, microphone = false, fill = { store.write("closed", "broken"); kept(Status.ERROR, says(Line(Line.Key.BRAIN_TIMEOUT)), at = System.currentTimeMillis() - 60_000, brain = server.model) }),
    Scene("HomeSetup", Page.Home, connected = false, microphone = false, look = terp.core.Look.All(step = 2)),
    Scene("HomeDamaged", Page.Home, settings = claude, fill = { store.write("closed", "broken") }),
    Scene("HomeDeaf", Page.Home, settings = claude, fill = { ShadowSpeechRecognizer.setIsOnDeviceRecognitionAvailable(false); usual() }),
    Scene("HomeFailed", Page.Home, fill = { kept(Status.FAIL, "I couldn’t find Spotify on this phone.", "Play the new album by Tom") }),
    Scene("HomeFailedNow", Page.Home, view = View(Mode.WORKING, "Play the new album by Tom"), alone = ended(done(Status.FAIL, "I couldn’t find Spotify on this phone.", "Play the new album by Tom"))),
    Scene("HomeFailedNowMute", Page.Home, settings = claude, microphone = false, view = View(Mode.WORKING, "Play the new album by Tom"), fill = { store.write("closed", "broken") }, alone = ended(done(Status.FAIL, "I couldn’t find Spotify on this phone.", "Play the new album by Tom"))),
    Scene("HomeNoBrain", Page.Home, view = done(Status.FAIL, NEEDS_BRAIN), fill = { kept(Status.FAIL, NEEDS_BRAIN, brain = "") }),
    Scene("HomeDeclined", Page.Home, settings = claude, fill = { kept(Status.DECLINED, "You said no, so I didn’t send it.") }),
    Scene("HomeStopped", Page.Home, settings = claude, fill = { kept(Status.STOPPED, "Stopped.") }),
    Scene("HomeUnproven", Page.Home, settings = claude, fill = { kept(Status.UNPROVEN, "I pressed “Send”, but I couldn’t see whether the message went out.") }),
    Scene("HomeVoice", Page.Home, settings = claude, view = done(Status.ANSWER, "The battery is at 100% and charging.", "How full is my battery?").noted(), fill = { usual(); kept(Status.ANSWER, "The battery is at 100% and charging.", "How full is my battery?", at(9, 40)) }),
    Scene("HomeKeepsNothing", Page.Home, settings = claude.copy(historyDays = 0), view = done(Status.DONE, SENT)),
    Scene("HomeLongNames", Page.Home, settings = claude, fill = { kept(); routine("Everything that has to be done before I leave the house in the morning", "Bedtime", "Tell Mia and Tom that I am on my way") }),
    Scene("HomeLongestNames", Page.Home, settings = claude, fill = { kept(); routine("Everything that has to be done before I leave the house in the morning, also when it is raining and the bus is late", "Bedtime", "Tell Mia and Tom that I am on my way") }),
    Scene("HomeTyping", Page.Home, settings = claude, alone = typing("Text Tom that I’m running ten minutes late")),
    Scene("HomeUndo", Page.Home, settings = claude, alone = typing("", cleared = true)),
    Scene("HomeTypingEmpty", Page.Home, settings = claude, alone = typing("")),
    Scene("HomeTypingAnswer", Page.Home, settings = claude, view = done(Status.ASK, "How long should the timer be?", "Set a timer").copy(finishedAt = System.currentTimeMillis()), alone = typing("")),
    Scene("HomeTypingChoice", Page.Home, settings = claude, view = done(Status.ASK, "Which Tom do you mean, Tom Reed or Tom from the football club?", "Text Tom that I’m running late").copy(finishedAt = System.currentTimeMillis()), alone = typing("", answer = "Tom Reed")),
    Scene("HomeTypingFour", Page.Home, settings = claude, view = done(Status.ASK, FOUR_TOMS, "Text Tom that I’m running late").copy(finishedAt = System.currentTimeMillis()), alone = typing("", answer = "Tom Hughes")),
    Scene("HomeTypingFourLong", Page.Home, settings = claude, view = done(Status.ASK, FOUR_TOMS, "Text Tom that I’m running late").copy(finishedAt = System.currentTimeMillis()),
        alone = typing("", answer = "Tom Hughes next door, and tell him that the bus has not come yet, so that it can take twenty minutes more")),
    Scene("HomeTypingChoiceWhole", Page.Home, settings = claude, view = done(Status.ASK, "Which Tom do you mean, Tom Reed or Tom from the football club?", "Text Tom that I’m running late").copy(finishedAt = System.currentTimeMillis()), alone = typing("", whole = true, answer = "Tom Reed")),
    Scene("HomeTypingLong", Page.Home, connected = false, alone = typing(LONG)),
    Scene("HomeTypingLonger", Page.Home, settings = claude, alone = typing(LONGER)),
    Scene("HomeTypingWhole", Page.Home, settings = claude, alone = typing(LONGER, whole = true)),
    Scene("HomeHears", Page.Home, settings = claude, view = View(Mode.LISTENING, "Text Priya that I’m ten minutes late", .7f), alone = bars),
    Scene("HomeHearsNothing", Page.Home, settings = claude, view = View(Mode.LISTENING, level = .2f), alone = bars),
    Scene("HomeHearsStill", Page.Home, settings = claude, view = View(Mode.LISTENING, "Text Priya that I’m ten minutes late", .7f)),
    Scene("HomeWorks", Page.Home, settings = claude, view = View(Mode.WORKING, LATE)).took(),
    Scene("HomeWorksFirst", Page.Home, settings = claude, view = View(Mode.WORKING, "Look up when the museum opens")),
    Scene("HomeWorksTrouble", Page.Home, settings = claude, connected = false, view = View(Mode.WORKING, "Text Priya, Tom and Mia that I’m ten minutes late, that they should start without me, and that I will bring the tickets and the blue umbrella"))
        .took { listOf(opened("Messages"), pressed("Weekend at the lake", false), Event.Did("Searched for “Weekend at the lake” in the list of all chats of the last two years")) },
    Scene("HomeWorksMissed", Page.Home, settings = claude, view = View(Mode.WORKING, LATE))
        .took { listOf(opened("Messages"), opened("the menu", false), Event.Did("Scrolled down", false, act = "scroll"), Event.Did("Went back", false, act = "back"), pressed("Priya", false)) },
    Scene("HomeAnswers", Page.Home, settings = claude, view = View(Mode.WORKING, "When does the museum open?", answer = "The museum opens at ten tomorrow. The last tour")).took { listOf(opened("Messages")) },
    Scene("HomeAsks", Page.Home, settings = claude, view = View(Mode.ASKING, LATE, question = SEND)).took(),
    Scene("HomeAsksOff", Page.Home, settings = claude, connected = false, view = View(Mode.ASKING, LATE, question = SEND)).took(),
).map { it.onPhone() }
