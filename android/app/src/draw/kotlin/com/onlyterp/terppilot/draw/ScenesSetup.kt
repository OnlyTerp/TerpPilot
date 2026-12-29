package com.onlyterp.terppilot.draw

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.testTag
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.bubble.WayBackCard
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.ui.*
import org.robolectric.shadows.ShadowBuild
import org.robolectric.shadows.ShadowSpeechRecognizer
import terp.core.Settings
import terp.core.brains.AddressProvider

private val first = Settings.All(welcomed = false)
private fun at(step: Int, help: Help = Help.NONE, again: Boolean = false) = terp.core.Look.All(step = At(step, help, again = again).code)

private fun phone(brand: String): Terp.() -> Unit = { ShadowBuild.setManufacturer(brand); ShadowSpeechRecognizer.setIsOnDeviceRecognitionAvailable(true) }
private val samsung = phone("samsung")
private val pixel = phone("Google")

internal const val BUBBLE = "bubble"

/** The real page. With [bubble] the bubble stands over it as on a phone: there it is a window of its own. */
private fun page(bubble: Boolean = true, place: Page = Page.Setup, draw: @Composable (Pages) -> Unit = { SetupPage(it) }): @Composable () -> Unit = {
    val look by Terp.here.look.view.collectAsState()
    Dressed(look) {
        val scope = rememberCoroutineScope()
        val way = remember { mutableStateOf(listOf(Place(place).toString())) }
        val ui = remember { Pages(Terp.here, way, scope).apply { microphone = true } }
        PagesView(ui) { if (it.page == Page.Settings) SettingsPage(ui) else draw(ui) }
        if (bubble && look.showBubble) CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Ltr) {
            BoxWithConstraints(Modifier.fillMaxSize().safeDrawingPadding().padding(12.dp)) {
                val size = look.size.dp.dp
                Box(Modifier.align(if (look.right) Alignment.TopEnd else Alignment.TopStart).offset(y = (maxHeight - size) * look.height).clearAndSetSemantics { testTag = BUBBLE }) { Mark(size) }
            }
        }
    }
}
private fun install(issue: Int) = page(false, Page.Installing) { InstallingPage(it, issue) }

/** One state of a step that only comes out of something that happens on a phone. */
private fun state(number: Int, bubble: Boolean = false, draw: @Composable Setup.() -> Unit) = page(bubble) { ui -> Setup(ui, number, { }, S.setup_skip, { }, { }, { }).draw() }

private fun talk(answer: Answer, speech: Speech = Speech.THERE) = state(3) { TalkView(answer, speech, "en-AU", true, true, { }, { }, { }) { } }
private fun tried(tried: Tried, said: String = "", timer: Boolean = true, hold: Boolean = false, bubble: Boolean = true, here: Boolean = false, reader: Boolean = false, notes: String = "") = state(5, bubble && tried.practice && !here) { TryView(timer, tried, said, here, hold, reader, false, { }, { }, { }, notes = notes) { } }
private fun ready(bar: Extra, tile: Extra, stop: Extra, vararg missing: Int, own: Int = 0, byHand: Boolean = true) = state(6) { ReadyView(missing.toList(), own, byHand, 2 !in missing, bar, tile, stop, { }, { }) { } }

/** Android's page for one app, made up, with the card over it. */
@Composable private fun Behind(strong: Boolean = false) = Dressed(Terp.here.look.all) {
    val t = tones
    Box(Modifier.fillMaxSize().background(t.canvas).safeDrawingPadding()) {
        Column(Modifier.fillMaxWidth().padding(24.dp).clearAndSetSemantics { }, Arrangement.spacedBy(20.dp)) {
            Text("TerpPilot", Modifier.padding(top = 48.dp), style = Type.big, color = t.ink)
            Row(Modifier.fillMaxWidth().background(t.neutral, RoundedCornerShape(24.dp)).padding(20.dp), Arrangement.SpaceBetween, Alignment.CenterVertically) { Text("Use TerpPilot", Modifier.weight(1f), style = Type.row, color = t.ink)
                Box(Modifier.size(48.dp, 28.dp).background(Color(0xFF6B7FC4), RoundedCornerShape(14.dp)).padding(4.dp), Alignment.CenterEnd) { Box(Modifier.size(20.dp).background(Color.White, RoundedCornerShape(10.dp))) } }
        }
        AndroidView({ WayBackCard(it, strong) { } }, Modifier.align(Alignment.BottomCenter).padding(12.dp).widthIn(max = 400.dp).fillMaxWidth())
    }
}

internal val setupScenes = listOf(
    Scene("SetupWelcome", Page.Setup, connected = false, microphone = false, settings = first, fill = pixel),
    Scene("SetupConnectSamsung", Page.Setup, connected = false, microphone = false, settings = first, look = at(CONNECT), fill = samsung),
    Scene("SetupConnectPixel", Page.Setup, connected = false, microphone = false, settings = first, look = at(CONNECT), fill = pixel),
    Scene("SetupConnectWhy", Page.Setup, connected = false, microphone = false, settings = first, fill = pixel, alone = state(2) { See({ }, S.setup_why) { } }),
    Scene("SetupConnectExample", Page.Setup, connected = false, microphone = false, settings = first, fill = pixel, alone = state(2) { See({ }, S.setup_see_example) { } }),
    Scene("SetupConnectSamsungExample", Page.Setup, connected = false, microphone = false, settings = first, fill = samsung, alone = state(2) { See({ }, S.setup_see_example) { } }),
    Scene("SetupWayBack", Page.Setup, settings = first, alone = { Behind() }),
    Scene("SetupWayBackStrong", Page.Setup, settings = first, alone = { Behind(true) }),
    Scene("SetupStillOff", Page.Setup, connected = false, microphone = false, settings = first, look = at(CONNECT, Help.OFF), fill = samsung),
    Scene("SetupBlockedOne", Page.Setup, connected = false, microphone = false, settings = first, look = at(CONNECT, Help.TRY), fill = pixel),
    Scene("SetupBlockedTwo", Page.Setup, connected = false, microphone = false, settings = first, look = at(CONNECT, Help.INFO), fill = pixel),
    Scene("SetupBlockedThree", Page.Setup, connected = false, microphone = false, settings = first, look = at(CONNECT, Help.AGAIN), fill = pixel),
    Scene("SetupBlockedGalaxyPath", Page.Setup, connected = false, microphone = false, settings = first, look = at(CONNECT, Help.AGAIN), fill = samsung),
    Scene("SetupBlockedAgain", Page.Setup, connected = false, microphone = false, settings = first, look = at(CONNECT, Help.TRY, again = true), fill = pixel),
    Scene("SetupBlockedExample", Page.Setup, connected = false, microphone = false, settings = first, fill = pixel, alone = state(2) { Blocked(At(CONNECT, Help.INFO), { }, S.setup_see_example) { } }),
    Scene("SetupBlockedOneBack", Page.Setup, connected = false, microphone = false, settings = first, fill = pixel, alone = state(2) { Blocked(At(CONNECT, Help.TRY), { }, returned = true) { } }),
    Scene("SetupBlockedTwoBack", Page.Setup, connected = false, microphone = false, settings = first, fill = pixel, alone = state(2) { Blocked(At(CONNECT, Help.INFO), { }, returned = true) { } }),
    Scene("SetupBlockedSamsung", Page.Setup, connected = false, microphone = false, settings = first, look = at(CONNECT, Help.TRY), fill = samsung),
    Scene("SetupConnected", Page.Setup, microphone = false, settings = first, look = at(CONNECT), fill = pixel, alone = page()),
    Scene("SetupConnectedLeft", Page.Setup, settings = first, look = at(CONNECT).copy(right = false, height = 1f, size = terp.core.Look.Size.LARGE), alone = page()),
    Scene("SetupTalk", Page.Setup, settings = first, alone = talk(Answer.NONE)),
    Scene("SetupTalkYes", Page.Setup, settings = first, alone = talk(Answer.YES)),
    Scene("SetupTalkUnknown", Page.Setup, microphone = false, settings = first, look = at(2), fill = pixel),
    Scene("SetupTalkNo", Page.Setup, settings = first, alone = talk(Answer.NO)),
    Scene("SetupTalkBlocked", Page.Setup, microphone = false, settings = first, alone = talk(Answer.BLOCKED)),
    Scene("SetupTalkMissing", Page.Setup, settings = first, alone = talk(Answer.NONE, Speech.MISSING)),
    Scene("SetupTalkLoading", Page.Setup, settings = first, alone = talk(Answer.NONE, Speech.LOADING)),
    Scene("SetupTalkFailed", Page.Setup, settings = first, alone = talk(Answer.NONE, Speech.FAILED)),
    Scene("SetupTalkAbsent", Page.Setup, settings = first, alone = talk(Answer.NONE, Speech.ABSENT)),
    Scene("SetupTalkCannot", Page.Setup, settings = first, alone = talk(Answer.NONE, Speech.CANNOT)),
    Scene("SetupThink", Page.Setup, settings = first, look = at(3), fill = pixel),
    Scene("SetupThinkOff", Page.Setup, connected = false, settings = first, look = at(3), fill = pixel),
    Scene("SetupThinkOther", Page.Setup, settings = first, alone = state(4) { ThinkView(Pick.PROVIDER, false, { }) { } }),
    Scene("SetupThinkSet", Page.Setup, settings = first.copy(brain = Settings.BrainKind.ADDRESS, address = AddressProvider.GOOGLE.address, model = "gemini-4-flash"), look = at(3), fill = pixel),
    Scene("SetupTry", Page.Setup, settings = first, look = at(4), fill = pixel, alone = page()),
    Scene("SetupTryType", Page.Setup, connected = false, microphone = false, settings = first, look = at(4), fill = pixel),
    Scene("SetupTryHold", Page.Setup, settings = first, alone = tried(Tried.NOT, hold = true)),
    Scene("SetupTryActions", Page.Setup, settings = first, alone = tried(Tried.NOT, hold = true, reader = true)),
    Scene("SetupTryHere", Page.Setup, settings = first, alone = tried(Tried.NOT, hold = true, here = true)),
    Scene("SetupTryLeft", Page.Setup, settings = first, look = at(4).copy(right = false, height = .8f, size = terp.core.Look.Size.LARGE), alone = tried(Tried.SILENT)),
    Scene("SetupTryTop", Page.Setup, settings = first, look = at(4).copy(height = 0f, size = terp.core.Look.Size.LARGE), fill = pixel, alone = page()),
    Scene("SetupTryFailed", Page.Setup, settings = first, alone = state(5) { TryView(true, Tried.FAILED, words(S.phone_default_app, "Clock"), false, false, false, false, { }, { }, { }) { } }),
    Scene("SetupTryCut", Page.Setup, settings = first, alone = tried(Tried.CUT)),
    Scene("SetupTrySilent", Page.Setup, settings = first, alone = tried(Tried.SILENT)),
    Scene("SetupTryOther", Page.Setup, settings = first, alone = tried(Tried.TROUBLE)),
    Scene("SetupTrySumOther", Page.Setup, connected = false, settings = first, alone = tried(Tried.TROUBLE, timer = false, bubble = false)),
    Scene("SetupTryDone", Page.Setup, settings = first, alone = tried(Tried.DONE)),
    Scene("SetupTryAsked", Page.Setup, settings = first, alone = tried(Tried.ASKED)),
    Scene("SetupTrySum", Page.Setup, connected = false, settings = first, alone = tried(Tried.DONE, "391", timer = false, bubble = false)),
    Scene("SetupTrySumVoice", Page.Setup, connected = false, settings = first, alone = tried(Tried.DONE, "391", timer = false, bubble = false, notes = VOICE)),
    Scene("SetupReady", Page.Setup, settings = first, alone = ready(Extra.ASK, Extra.ASK, Extra.ASK)),
    Scene("SetupReadyBrain", Page.Setup, settings = first, alone = ready(Extra.ASK, Extra.ASK, Extra.ASK, 3)),
    Scene("SetupReadyShort", Page.Setup, connected = false, microphone = false, settings = first, alone = ready(Extra.ASK, Extra.ASK, Extra.ASK, 1, 2, 3)),
    Scene("SetupReadyDone", Page.Setup, settings = first, alone = ready(Extra.THERE, Extra.THERE, Extra.THERE, own = 2, byHand = false)),
    Scene("SetupReadyConfirm", Page.Setup, settings = first, alone = ready(Extra.CONFIRM, Extra.THERE, Extra.ASK)),
    Scene("SetupReadyManual", Page.Setup, settings = first, fill = samsung, alone = ready(Extra.MANUAL, Extra.MANUAL, Extra.ASK)),
    Scene("SetupInstallSource", Page.Installing, alone = install(S.setup_install_source)),
    Scene("SetupInstallPlay", Page.Installing, alone = install(S.setup_install_play)),
    Scene("SetupInstallGalaxy", Page.Installing, alone = install(S.setup_install_galaxy)),
    Scene("SetupReadyHand", Page.Setup, settings = first, alone = ready(Extra.MANUAL, Extra.BY_HAND, Extra.AWAY)),
    Scene("SetupAlone", Page.Setup, connected = false, settings = Settings.All(welcomed = true), what = "2", fill = samsung),
)
