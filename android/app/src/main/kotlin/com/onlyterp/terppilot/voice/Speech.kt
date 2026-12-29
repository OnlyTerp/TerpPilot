package com.onlyterp.terppilot.voice

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.menuLocale
import com.onlyterp.terppilot.hands.Device
import com.onlyterp.terppilot.services.PhoneText
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.runInterruptible
import kotlinx.coroutines.delay
import kotlinx.coroutines.withTimeoutOrNull
import terp.core.Line
import terp.core.Down
import terp.core.Ears
import terp.core.Settings
import terp.core.flat
import java.util.concurrent.atomic.AtomicReference

/** Android's recogniser or the server the user chose. Local only always wins. */
class PhoneEars(
    private val context: Context,
    private val settings: Settings,
    /** Only a fresh request may read names. Never bias a reply to a question. */
    private val canSuggest: () -> Boolean = { false },
) : Ears {
    private val end = AtomicReference<CompletableDeferred<Unit>>()
    private val asked = MutableStateFlow(false)
    /** Does the phone listen, for a request or for an answer? A screen reader says so before the microphone opens. */
    val listening = asked.asStateFlow()
    private val open = MutableStateFlow(false)
    /** Now somebody can talk. The sound for it belongs here. */
    val opened = open.asStateFlow()
    private val waits = MutableStateFlow(false)
    /** The screen reader still speaks, so the microphone is not open yet. There is nothing to be done with, only to cancel. */
    val waiting = waits.asStateFlow()

    override fun finish() { end.get()?.complete(Unit) }

    override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit) =
        listen(null, onPartial, onLevel)

    override suspend fun listenAfterWake(ready: () -> Boolean, onPartial: (String) -> Unit, onLevel: (Float) -> Unit) =
        listen(ready, onPartial, onLevel)

    private suspend fun listen(ready: (() -> Boolean)?, onPartial: (String) -> Unit, onLevel: (Float) -> Unit): String {
        val finish = CompletableDeferred<Unit>()
        if (!end.compareAndSet(null, finish)) throw Down(Line(PhoneText.ALREADY_LISTENING))
        asked.value = true
        try {
            waits.value = true
            try { if (!readerQuiet(context, finish)) return "" } finally { waits.value = false }
            val saved = settings.all
            val choice = if (saved.language.isBlank()) saved.copy(language = context.menuLocale().toLanguageTag()) else saved
            val wake: (suspend () -> Unit)? = if (ready == null) null else suspend {
                // The trigger never uses the configured command service, screen hints or a partial result.
                val local = Settings.All(nearEars = true, language = choice.language.takeIf { it.startsWith("en", true) } ?: "en-US")
                val matched = awaitWake({ !finish.isCompleted }) {
                    hear(local, listOf("Hey Terp"), Sentence({}, {}), finish, false)
                }
                if (!matched || settings.all != saved || finish.isCompleted || !ready()) throw WakeEnded()
            }
            if (useServer(choice)) return ServerEars(context, settings).hear(choice, finish, onLevel, wake) { open.value = true }
            if (choice.nearEars && Build.VERSION.SDK_INT < 31) throw Down(missingLine)
            val suggest = ready == null && canUseHints(choice, Build.VERSION.SDK_INT, canSuggest) &&
                context.checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
            val hints = if (suggest) hints() else emptyList()
            if (finish.isCompleted) return ""
            return Listening.during(context, wake) {
                whole(choice.language, { canSuggest() && !finish.isCompleted }, onPartial) { partial, more ->
                    onceMore({ Sentence(partial, onLevel) { open.value = true } }) { sentence ->
                        hear(choice, if (suggest && canSuggest()) hints else emptyList(), sentence, finish, more)
                    }
                }
            }
        } catch (_: WakeEnded) {
            return ""
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (_: RuntimeException) {
            throw Down(unheard)
        } finally {
            open.value = false
            asked.value = false
            end.compareAndSet(finish, null)
        }
    }

    private suspend fun hear(choice: Settings.All, hints: List<String>, sentence: Sentence, finish: CompletableDeferred<Unit>, more: Boolean): String {
        if (finish.isCompleted) return ""
        val phone = if (choice.nearEars) {
            if (Build.VERSION.SDK_INT < 31 || !SpeechRecognizer.isOnDeviceRecognitionAvailable(context))
                throw Down(missingLine)
            SpeechRecognizer.createOnDeviceSpeechRecognizer(context)
        } else {
            if (!SpeechRecognizer.isRecognitionAvailable(context)) throw Down(unheard)
            SpeechRecognizer.createSpeechRecognizer(context)
        }
        try {
            phone.setRecognitionListener(Listener(sentence, choice.nearEars))
            phone.startListening(request(choice, hints))
            return sentence.await(finish, quiet = if (more) 3500 else null) { phone.stopListening() }
        } finally {
            try { phone.cancel() } finally { phone.destroy() }
        }
    }

    private suspend fun hints(): List<String> = runInterruptible(Dispatchers.IO) {
        try {
            val device = Device(Terp.here.closed) { false }
            val screen = device.current()?.takeIf { it.closed == null }
            screen?.read()
            val labels = screen?.takeIf { it.closed == null }?.rows.orEmpty().asSequence()
                .filter { !it.secret && !it.kind.holdsText }.map { it.label.flat }
            val apps = device.apps().asSequence().map { it.name.flat }
            (labels.filter(::shortName).take(32) + apps.filter(::shortName)).distinct().take(80).toList()
        } catch (_: Exception) {
            emptyList()
        }
    }
}

private class WakeEnded : Exception()

private val trigger = Regex("""(?i)hey[ ,]+t(?:e|u)rp[.!?]?""")
internal fun wakePhrase(final: String) = final.length <= 32 && trigger.matches(final.flat)

/** Consume final transcripts only on this device. The command must be a new utterance. */
internal suspend fun awaitWake(active: () -> Boolean, timeout: Long = 180_000L, local: suspend () -> String): Boolean =
    withTimeoutOrNull(timeout) {
        while (active()) {
            if (wakePhrase(local())) return@withTimeoutOrNull active()
            delay(350)
        }
        false
    } ?: false

private fun shortName(name: String) = name.length in 2..40 && name.any(Char::isLetter) &&
    name.all { it.isLetter() || it in " .-'’" } && name.count { it == ' ' } <= 4

internal fun useServer(choice: Settings.All) = !choice.nearEars && choice.earsAddress.isNotBlank()

/** Is there anything on this phone, or a server, that can turn speech into text? The microphone's permission is another question. */
internal fun canHear(context: Context, choice: Settings.All) = useServer(choice) ||
    if (choice.nearEars) Build.VERSION.SDK_INT >= 31 && SpeechRecognizer.isOnDeviceRecognitionAvailable(context) else SpeechRecognizer.isRecognitionAvailable(context)

internal fun canUseHints(choice: Settings.All, api: Int, fresh: () -> Boolean) =
    choice.nearEars && api >= 33 && fresh()

internal fun request(choice: Settings.All, hints: List<String>) =
    Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
        putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
        putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
        putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 1600L)
        putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, 1200L)
        if (choice.language.isNotBlank()) putExtra(RecognizerIntent.EXTRA_LANGUAGE, choice.language)
        if (choice.nearEars) {
            putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true)
            if (Build.VERSION.SDK_INT >= 33 && hints.isNotEmpty())
                putStringArrayListExtra(RecognizerIntent.EXTRA_BIASING_STRINGS, ArrayList(hints))
        }
    }

private class Listener(private val sentence: Sentence, private val local: Boolean) : RecognitionListener {
    private fun Bundle?.words() = this?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull().orEmpty()

    override fun onPartialResults(partialResults: Bundle?) = sentence.partial(partialResults.words())
    override fun onRmsChanged(rmsdB: Float) = sentence.loud(rmsdB)
    override fun onResults(results: Bundle?) = sentence.heard(results.words())
    override fun onEndOfSpeech() = sentence.end()
    override fun onError(error: Int) = sentence.error(error, local)
    override fun onReadyForSpeech(params: Bundle?) = sentence.ready()
    override fun onBeginningOfSpeech() = sentence.begun()
    override fun onBufferReceived(buffer: ByteArray?) {}
    override fun onEvent(eventType: Int, params: Bundle?) {}
}
