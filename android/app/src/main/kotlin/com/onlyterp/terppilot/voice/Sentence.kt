package com.onlyterp.terppilot.voice

import android.speech.SpeechRecognizer
import com.onlyterp.terppilot.services.PhoneText
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.delay
import kotlinx.coroutines.selects.select
import kotlinx.coroutines.withTimeoutOrNull
import terp.core.Line
import terp.core.Down
import terp.core.flat

internal val missing get() = PhoneText.OFFLINE_MISSING.english
internal val missingLine = Line(PhoneText.OFFLINE_MISSING)
internal val unheard = Line(PhoneText.UNHEARD)
private val broke = Line(PhoneText.RECOGNITION_STOPPED)

/** The partial words are for display only. Even when the user taps again, wait for a final result. */
internal class Sentence(
    private val partial: (String) -> Unit,
    private val level: (Float) -> Unit,
    /** Now it hears. */
    private val open: () -> Unit = {},
) {
    private val result = CompletableDeferred<String>()
    private val ended = CompletableDeferred<Unit>()
    private val listening = CompletableDeferred<Unit>()
    private val speaking = CompletableDeferred<Unit>()
    @Volatile private var words = false

    /** It broke before it had listened at all, so nothing said is lost by trying once more. */
    @Volatile var stumbled = false
        private set

    fun ready() { if (listening.complete(Unit)) open() }
    fun begun() {
        ready()
        speaking.complete(Unit)
    }
    fun partial(words: String) {
        if (result.isCompleted || ended.isCompleted) return
        if (words.isNotBlank()) {
            this.words = true
            begun()
        }
        partial.invoke(words.flat)
    }
    fun loud(db: Float) {
        ready()
        if (!result.isCompleted && !ended.isCompleted && db.isFinite()) level(((db + 2) / 12).coerceIn(0f, 1f))
    }
    fun end() { ended.complete(Unit) }

    /** Words that were on the screen must not vanish without a reason. */
    fun heard(words: String) {
        if (words.isBlank() && this.words) failed(Line(PhoneText.NOT_UNDERSTOOD))
        else result.complete(words.flat)
    }
    private fun failed(message: Line) { result.completeExceptionally(Down(message)) }

    fun error(code: Int, local: Boolean) {
        if (result.isCompleted) return
        stumbled = !listening.isCompleted && when (code) {
            SpeechRecognizer.ERROR_CLIENT, SpeechRecognizer.ERROR_RECOGNIZER_BUSY, SpeechRecognizer.ERROR_SERVER_DISCONNECTED -> true
            else -> false
        }
        when (code) {
            SpeechRecognizer.ERROR_NO_MATCH, SpeechRecognizer.ERROR_SPEECH_TIMEOUT -> heard("")
            SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS ->
                failed(Line(PhoneText.ALLOW_MIC))
            SpeechRecognizer.ERROR_LANGUAGE_NOT_SUPPORTED, SpeechRecognizer.ERROR_LANGUAGE_UNAVAILABLE ->
                failed(Line(PhoneText.INSTALL_RECOGNITION))
            SpeechRecognizer.ERROR_RECOGNIZER_BUSY, SpeechRecognizer.ERROR_TOO_MANY_REQUESTS ->
                failed(Line(PhoneText.RECOGNITION_BUSY))
            SpeechRecognizer.ERROR_AUDIO -> failed(Line(PhoneText.MIC_UNAVAILABLE))
            SpeechRecognizer.ERROR_NETWORK, SpeechRecognizer.ERROR_NETWORK_TIMEOUT -> failed(if (local) missingLine
                else Line(PhoneText.RECOGNITION_NETWORK))
            SpeechRecognizer.ERROR_CLIENT, SpeechRecognizer.ERROR_SERVER, SpeechRecognizer.ERROR_SERVER_DISCONNECTED ->
                failed(broke)
            else -> failed(if (local) missingLine else unheard)
        }
    }

    /** [start]: how long the recogniser may take to begin. [quiet]: how long to wait for the first word, or as long as the recogniser does. */
    suspend fun await(finish: CompletableDeferred<Unit>, start: Long = 10_000, quiet: Long? = null, stop: () -> Unit): String {
        try {
            return withTimeoutOrNull(65_000) {
                withTimeoutOrNull(start) { first(listening, finish) } ?: throw Down(broke)
                // Tapped again before it listened: nothing was said yet.
                if (!listening.isCompleted && !result.isCompleted && !ended.isCompleted) return@withTimeoutOrNull ""
                if (quiet != null) withTimeoutOrNull(quiet) { first(speaking, finish) } ?: return@withTimeoutOrNull ""
                select {
                    result.onJoin {}
                    ended.onJoin {}
                    finish.onJoin { if (!result.isCompleted && !ended.isCompleted) stop() }
                }
                withTimeoutOrNull(8000) { result.await() }
            } ?: throw Down(Line(PhoneText.REQUEST_INCOMPLETE))
        } finally {
            result.cancel()
            level(0f)
        }
    }

    private suspend fun first(one: CompletableDeferred<Unit>, other: CompletableDeferred<Unit>) = select {
        result.onJoin {}
        ended.onJoin {}
        one.onJoin {}
        other.onJoin {}
    }
}

/** A recogniser that was closed a moment ago can still be busy. One more try, only if it had not listened yet. */
internal suspend fun onceMore(make: () -> Sentence, listen: suspend (Sentence) -> String): String {
    val sentence = make()
    try {
        return listen(sentence)
    } catch (error: Down) {
        if (!sentence.stumbled) throw error
    }
    delay(300)
    return listen(make())
}
