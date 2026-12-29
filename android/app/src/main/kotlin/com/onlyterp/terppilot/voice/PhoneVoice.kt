package com.onlyterp.terppilot.voice

import android.content.Context
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.menuLocale
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import com.onlyterp.terppilot.services.PhoneText
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.async
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.supervisorScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import terp.core.Line
import terp.core.Down
import terp.core.Settings
import com.onlyterp.terppilot.Terp
import terp.core.Voice
import java.util.Locale
import java.util.concurrent.atomic.AtomicReference

private val noVoice = Line(PhoneText.NO_VOICE)

/** An engine that dies says nothing any more, not even that. */
internal suspend fun finished(done: CompletableDeferred<Unit>, look: Long = 500, speaking: () -> Boolean) {
    var silent = 0
    while (withTimeoutOrNull(look) { done.await() } == null) {
        silent = if (speaking()) 0 else silent + 1
        if (silent > 6) throw Down(noVoice)
    }
}

/** Hushing cancels even a pending server request, without cancelling the caller's session. */
internal class Utterance {
    private val current = AtomicReference<Job>()
    fun hush() { current.get()?.cancel() }
    /** True only if this utterance reached its last word. Hushing a child leaves the caller alive. */
    suspend fun speak(block: suspend () -> Unit): Boolean = supervisorScope {
        val next = async(start = CoroutineStart.LAZY) {
            withTimeoutOrNull(180_000) { block() } ?: throw Down(Line(PhoneText.SPEAK_INCOMPLETE))
        }
        val previous = current.getAndSet(next)
        try {
            previous?.cancelAndJoin()
            next.await()
            true
        } catch (_: CancellationException) {
            currentCoroutineContext().ensureActive()
            false
        } catch (_: RuntimeException) {
            throw Down(noVoice)
        } finally {
            current.compareAndSet(next, null)
        }
    }
}

internal const val voiceFile = "offline-voice"

internal data class Offline(val id: String, val locale: Locale)

internal fun Context.speechLocale(language: String): Locale = if (language.isBlank()) menuLocale() else Locale.forLanguageTag(language)

private fun TextToSpeech.installed(locale: Locale) = voices.orEmpty().filter {
    it.locale.language == locale.language && !it.isNetworkConnectionRequired && TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED !in it.features.orEmpty()
}.sortedWith(compareBy({ it.locale != locale }, { it.name }))

internal suspend fun offlineVoices(context: Context, locale: Locale): List<Offline> = withContext(Dispatchers.Main.immediate) {
    val ready = CompletableDeferred<Int>()
    val engine = TextToSpeech(context) { ready.complete(it) }
    try {
        if (withTimeoutOrNull(8000) { ready.await() } != TextToSpeech.SUCCESS) throw Down(noVoice)
        engine.installed(locale).map { Offline(it.name, it.locale) }
    } finally { engine.shutdown() }
}

class PhoneVoice(private val context: Context, private val settings: Settings) : Voice {
    /** One text. Not equal to another one with the same words, so that each is told apart. */
    class Said(val text: String)
    private val saying = Utterance()
    private val now = MutableStateFlow<Said?>(null)
    private val last = MutableStateFlow<Said?>(null)
    /** What is being said, and what was said to its end last. */
    val current = now.asStateFlow()
    val finished = last.asStateFlow()

    override fun hush() = saying.hush()

    /** Not over a screen reader: it says the same, because the answer stands in a live region. */
    override suspend fun speak(text: String) { if (settings.all.speaks && automaticQuestions) read(text) }
    /** No speech server or replay buffer for notifications. */
    override suspend fun speakHere(text: String) {
        saying.speak {
            val choice = settings.all
            if (choice.speaks && Hands.live?.locked == false) local(text, choice, privateAnswer = true)
        }
    }
    /** A question before a yes. Only this phone reads it, no server hears of it. */
    override val automaticQuestions get() = !context.getSystemService(android.view.accessibility.AccessibilityManager::class.java).isTouchExplorationEnabled
    override suspend fun ask(text: String) = text.isNotBlank() && settings.all.speaks && say(text, "")
    /** The person asked to hear this, also if answers are not read out otherwise. */
    suspend fun read(text: String) { say(text, settings.all.voiceAddress) }

    private suspend fun say(text: String, server: String) = saying.speak {
        if (text.isBlank()) return@speak
        val said = Said(text)
        now.value = said
        try {
            if (server.isNotBlank()) {
                context.checkCall()
                val clip = sound(server, text)
                aloud(context) { play(clip) }
            } else local(text, settings.all)
            last.value = said
        } finally { now.compareAndSet(said, null) }
    }

    internal suspend fun sample(text: String) { saying.speak { local(text, settings.all) } }

    private suspend fun local(text: String, choice: Settings.All, privateAnswer: Boolean = false) {
        withContext(Dispatchers.Main.immediate) {
            val ready = CompletableDeferred<Int>()
            val voice = TextToSpeech(context) { ready.complete(it) }
            try {
                if (withTimeoutOrNull(8000) { ready.await() } != TextToSpeech.SUCCESS) throw Down(noVoice)
                val installed = voice.installed(context.speechLocale(choice.language))
                val wanted = withContext(Dispatchers.IO) { runCatching { Terp.here.store.read(voiceFile) }.getOrNull() }
                val selected = installed.firstOrNull { it.name == wanted } ?: installed.firstOrNull()
                    ?: throw Down(Line(PhoneText.INSTALL_VOICE))
                if (voice.setVoice(selected) != TextToSpeech.SUCCESS) throw Down(noVoice)
                voice.setAudioAttributes(assistant)
                val done = CompletableDeferred<Unit>()
                voice.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
                    override fun onStart(utteranceId: String?) {}
                    override fun onDone(utteranceId: String?) {
                        if (utteranceId == "last") done.complete(Unit)
                    }
                    @Deprecated("Also used by older engines")
                    override fun onError(utteranceId: String?) { done.completeExceptionally(Down(noVoice)) }
                    override fun onError(utteranceId: String?, errorCode: Int) { done.completeExceptionally(Down(noVoice)) }
                    override fun onStop(utteranceId: String?, interrupted: Boolean) {
                        done.completeExceptionally(Down(noVoice))
                    }
                })
                aloud(context) {
                    val chunks = text.chunked(TextToSpeech.getMaxSpeechInputLength() - 1)
                    chunks.forEachIndexed { index, part ->
                        currentCoroutineContext().ensureActive()
                        if (privateAnswer && (Hands.live?.locked != false || !settings.all.speaks)) return@aloud
                        val id = if (index == chunks.lastIndex) "last" else index.toString()
                        if (voice.speak(part, TextToSpeech.QUEUE_ADD, null, id) != TextToSpeech.SUCCESS) throw Down(noVoice)
                    }
                    finished(done) { voice.isSpeaking }
                }
            } finally {
                try { voice.stop() } finally { voice.shutdown() }
            }
        }
    }
}
