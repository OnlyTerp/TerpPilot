package com.onlyterp.terppilot.draw

import android.os.SystemClock
import androidx.compose.runtime.*
import androidx.compose.material3.LocalContentColor
import com.onlyterp.terppilot.kit.tones
import com.onlyterp.terppilot.BrainAnswer
import com.onlyterp.terppilot.Microphone
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.kit.Dressed
import com.onlyterp.terppilot.ui.*
import com.onlyterp.terppilot.voice.Offline
import com.onlyterp.terppilot.voice.Pack
import terp.core.Keys
import terp.core.Settings
import terp.core.brains.AddressProvider
import terp.core.Settings.BrainKind.*
import java.util.Calendar
import java.util.Locale

private val usualBrain = Settings.All(welcomed = true)
private val claudeBrain = usualBrain.copy(brain = ANTHROPIC, sees = true, model = "claude-sonnet-5-6")
private val ownBrain = usualBrain.copy(brain = ADDRESS, address = "https://example.com", model = "llama-3.3")
private val onWifi = ownBrain.copy(address = "http://192.168.1.20:8080/v1")
private val longBrain = ownBrain.copy(address = "https://language-models.living-room-computer.example.com:8443/openai/compatible/v1",
    model = "meta-llama/Llama-4-Maverick-17B-128E-Instruct-Original-FP8:q4_K_M")
private val remote = usualBrain.copy(nearEars = false, earsAddress = onWifi.address, voiceAddress = ownBrain.address)
private val english = Voices(listOf(Offline("en-AU", Locale.ENGLISH)))
internal val noKey: Terp.() -> Unit = {
    javaClass.getDeclaredField("keys").apply { isAccessible = true }.set(this, object : Keys {
        override fun get(name: String): String? = null
        override fun set(name: String, key: String?) = Unit
    })
}

private fun sample(page: Page, body: @Composable (Pages) -> Unit): @Composable () -> Unit = {
    val app = Terp.here
    val scope = rememberCoroutineScope()
    val ui = remember { Pages(app, mutableStateOf(listOf(Place(page).toString())), scope).apply { microphone = Microphone.allowed(app); notices = true } }
    Dressed(app.look.all) {
        CompositionLocalProvider(LocalContentColor provides tones.ink) {
            PagesView(ui) { place ->
                when (place.page) {
                    page -> body(ui)
                    Page.Claude -> ClaudePage(ui)
                    Page.EarsServer -> EarsServerPage(ui)
                    else -> SettingsPage(ui)
                }
            }
        }
    }
}

private fun server(state: ModelList.() -> Unit) =
    sample(Page.Server) { ui ->
        val list = remember { ModelList().apply(state) }
        if (list.checking) Late()
        Connection(ui, Page.Server) { list }
    }

private fun hearing(pack: Pack, voices: Voices? = english, locale: Locale = Locale.ENGLISH, android: Boolean = true) =
    sample(Page.Voice) { if (pack == Pack.CHECKING) Late(); VoiceChoices(it, locale, pack, voices, android, {}, {}) }

internal val brainScenes = listOf(
    // The phone clock went back by an hour after the answer.
    Scene("MindThinking", Page.Thinking, settings = claudeBrain, alone = sample(Page.Thinking) { Thinking(it, BrainAnswer(System.currentTimeMillis() + 3_300_000, true, SystemClock.elapsedRealtime() - 300_000), true, kept = true) }),
    Scene("MindFailed", Page.Thinking, settings = claudeBrain, alone = sample(Page.Thinking) {
        val at = Calendar.getInstance().apply { set(Calendar.HOUR_OF_DAY, 9); set(Calendar.MINUTE, 38) }.timeInMillis
        Thinking(it, BrainAnswer(at, false, SystemClock.elapsedRealtime()), true)
    }),
    Scene("MindOldPhone", Page.Thinking, settings = claudeBrain, alone = sample(Page.Thinking) { Thinking(it, null, false) }),
    Scene("MindNone", Page.Thinking, fill = noKey),
    Scene("MindSecondPlan", Page.Thinking, settings = onWifi.copy(model = "local-model"), fill = {
        noKey()
        settings.all = settings.all.copy(second = Settings.Second("answer-model", true, planEffort = "medium"))
    }, alone = sample(Page.Thinking) { ui ->
        remember(ui) { ui.ring = "thinking.second" }
        Thinking(ui, null, false)
    }),
    Scene("MindKeyKept", Page.Thinking, alone = sample(Page.Thinking) { Thinking(it, null, true, kept = true) }),
    Scene("MindKeysLost", Page.Thinking, settings = claudeBrain, fill = noKey, alone = sample(Page.Thinking) { Thinking(it, null, true, lost = true) }),
    Scene("MindKeyMissing", Page.Thinking, settings = claudeBrain, fill = noKey),
    Scene("MindRejected", Page.Provider, alone = sample(Page.Provider) { ui ->
        Connection(ui, Page.Provider) { remember { ModelList().apply { keyError = com.onlyterp.terppilot.R.string.brain_rejected } } }
    }),
    Scene("MindServerEmpty", Page.Server, fill = noKey),
    Scene("MindServer", Page.Server, settings = ownBrain, fill = noKey, alone = server { failed = true }),
    Scene("MindWebPage", Page.Server, settings = ownBrain, fill = noKey, alone = server { problem = terp.core.Line(terp.core.Line.Key.BRAIN_WEB_PAGE); failed = true }),
    Scene("MindLocalError", Page.Server, settings = onWifi, fill = noKey, alone = server { failed = true }),
    Scene("MindPhoneError", Page.Server, settings = onWifi.copy(address = "http://127.0.0.1:45678/v1"), fill = noKey, alone = server { failed = true }),
    Scene("MindNoModels", Page.Server, settings = ownBrain, fill = noKey, alone = server { names = emptyList() }),
    Scene("MindLoading", Page.Server, settings = ownBrain, fill = noKey, alone = server { checking = true }),
    Scene("MindModels", Page.Server, settings = onWifi, fill = noKey, alone = server { names = listOf("llama-3.3", "qwen4-27b", "a-model-with-a-very-long-name") }),
    Scene("MindLongServer", Page.Server, settings = longBrain, fill = noKey, alone = server { names = listOf(longBrain.model, "qwen4-27b") }),
    Scene("MindLongModel", Page.Thinking, settings = longBrain, alone = sample(Page.Thinking) { Thinking(it, BrainAnswer(System.currentTimeMillis() - 300000, true, SystemClock.elapsedRealtime() - 300000), true) }),
    Scene("MindProvider", Page.Provider, fill = noKey),
    Scene("MindGemini", Page.Provider, settings = usualBrain.copy(address = AddressProvider.GOOGLE.address), fill = noKey),
    Scene("MindRouter", Page.Provider, settings = usualBrain.copy(address = AddressProvider.OPENROUTER.address), fill = noKey),
    Scene("MindClaude", Page.Claude, settings = claudeBrain),
    Scene("MindSaved", Page.Provider),
    Scene("MindVoice", Page.Voice, alone = hearing(Pack.READY)),
    Scene("MindVoiceMicOff", Page.Voice, microphone = false, alone = hearing(Pack.READY)),
    Scene("MindDownload", Page.Voice, alone = hearing(Pack.DOWNLOAD)),
    Scene("MindPending", Page.Voice, alone = hearing(Pack.PENDING)),
    Scene("MindScheduled", Page.Voice, alone = hearing(Pack.SCHEDULED)),
    Scene("MindVoiceMissing", Page.Voice, alone = hearing(Pack.UNAVAILABLE, Voices(), Locale.forLanguageTag("da"))),
    Scene("MindVoiceNoService", Page.Voice, alone = hearing(Pack.UNAVAILABLE, android = false)),
    Scene("MindVoiceNoOnline", Page.Voice, settings = usualBrain.copy(nearEars = false), alone = hearing(Pack.UNAVAILABLE, android = false)),
    Scene("MindVoiceSavedServer", Page.Voice, settings = remote.copy(nearEars = true), alone = hearing(Pack.UNAVAILABLE)),
    Scene("MindVoiceUnknown", Page.Voice, alone = hearing(Pack.SETTINGS)),
    Scene("MindVoiceFailed", Page.Voice, alone = hearing(Pack.FAILED, Voices(failed = true))),
    Scene("MindVoiceLoading", Page.Voice, alone = hearing(Pack.CHECKING, null)),
    Scene("MindVoiceOff", Page.Voice, settings = usualBrain.copy(speaks = false), alone = hearing(Pack.READY)),
    Scene("MindOnline", Page.Voice, settings = usualBrain.copy(nearEars = false), alone = hearing(Pack.READY)),
    Scene("MindRemote", Page.Voice, settings = remote, alone = hearing(Pack.SERVER)),
    Scene("MindEarsLocal", Page.EarsServer, settings = remote.copy(nearEars = true)),
    Scene("MindEarsEmpty", Page.EarsServer),
    Scene("MindEarsServer", Page.EarsServer, settings = remote),
    Scene("MindManual", Page.Voice, settings = remote.copy(speaks = false), alone = hearing(Pack.SERVER)),
    Scene("MindManualServer", Page.VoiceServer, settings = remote.copy(speaks = false)),
    Scene("MindVoiceServer", Page.VoiceServer, settings = remote),
    Scene("MindVoiceEmpty", Page.VoiceServer),
)
