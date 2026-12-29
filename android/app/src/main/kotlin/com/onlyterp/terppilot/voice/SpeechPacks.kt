package com.onlyterp.terppilot.voice

import android.content.Context
import android.os.Build
import android.speech.*
import androidx.annotation.RequiresApi
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.withTimeoutOrNull
import terp.core.Settings
import java.util.Locale

internal enum class Pack { CHECKING, READY, DOWNLOAD, PENDING, SCHEDULED, SETTINGS, UNAVAILABLE, FAILED, SERVER }

internal data class SpeechPacks(val state: Pack, val tag: String = "", val languages: List<String> = emptyList())

/** A provider may list only regional tags. Never promise a different region or an online model for a local request. */
internal fun speechPacks(tag: String, local: Boolean, installed: List<String>, pending: List<String>, supported: List<String>, online: List<String>): SpeechPacks {
    // Some lists write "de_DE", and some call Chinese "cmn", its own name among the Chinese languages.
    fun plain(tag: String) = Locale.forLanguageTag(tag.replace('_', '-').replace(Regex("^cmn\\b"), "zh"))
    val want = plain(tag)
    fun List<String>.match() = firstOrNull { it.equals(tag, true) } ?: firstOrNull {
        val candidate = plain(it)
        candidate.language == want.language && (want.country.isEmpty() || candidate.country.isEmpty() || want.country == candidate.country) &&
            (want.script.isEmpty() || candidate.script.isEmpty() || want.script == candidate.script)
    }
    val available = (installed + pending + supported + if (local) emptyList() else online).distinct()
    val download = supported.match()
    val state = when {
        installed.match() != null || !local && online.match() != null -> Pack.READY
        pending.match() != null -> Pack.PENDING
        download != null -> Pack.DOWNLOAD
        available.isEmpty() -> Pack.SETTINGS
        else -> Pack.UNAVAILABLE
    }
    return SpeechPacks(state, download ?: tag, available)
}

/** Only asks about support, with no audio or hints. The recogniser lives until the page closes or the choice changes. */
internal class SpeechPacksOnPhone(private val context: Context, private val choice: Settings.All) {
    private var phone: SpeechRecognizer? = null

    suspend fun check(): SpeechPacks = try {
        when {
            useServer(choice) -> SpeechPacks(Pack.SERVER)
            choice.nearEars && (Build.VERSION.SDK_INT < 31 || !SpeechRecognizer.isOnDeviceRecognitionAvailable(context)) -> SpeechPacks(Pack.UNAVAILABLE)
            !choice.nearEars && !SpeechRecognizer.isRecognitionAvailable(context) -> SpeechPacks(Pack.UNAVAILABLE)
            Build.VERSION.SDK_INT < 33 -> SpeechPacks(Pack.SETTINGS)
            else -> query()
        }
    } catch (cancel: CancellationException) { throw cancel }
      catch (_: SecurityException) { SpeechPacks(Pack.SETTINGS) }
      catch (_: UnsupportedOperationException) { SpeechPacks(Pack.SETTINGS) }
      catch (_: RuntimeException) { SpeechPacks(Pack.FAILED) }

    @RequiresApi(33)
    private suspend fun query(): SpeechPacks {
        val reply = CompletableDeferred<SpeechPacks>()
        val listener = object : RecognitionSupportCallback {
            override fun onSupportResult(support: RecognitionSupport) {
                reply.complete(speechPacks(choice.language, choice.nearEars, support.installedOnDeviceLanguages, support.pendingOnDeviceLanguages,
                    support.supportedOnDeviceLanguages, support.onlineLanguages))
            }
            override fun onError(error: Int) {
                reply.complete(SpeechPacks(when (error) {
                    SpeechRecognizer.ERROR_LANGUAGE_NOT_SUPPORTED -> Pack.UNAVAILABLE
                    SpeechRecognizer.ERROR_CANNOT_CHECK_SUPPORT, SpeechRecognizer.ERROR_LANGUAGE_UNAVAILABLE -> Pack.SETTINGS
                    else -> Pack.FAILED
                }))
            }
        }
        val recogniser = if (choice.nearEars) SpeechRecognizer.createOnDeviceSpeechRecognizer(context) else SpeechRecognizer.createSpeechRecognizer(context)
        phone = recogniser
        recogniser.checkRecognitionSupport(request(choice, emptyList()), context.mainExecutor, listener)
        return withTimeoutOrNull(5000) { reply.await() } ?: SpeechPacks(Pack.FAILED)
    }

    /** From Android 14 on [told] gets what became of it. Before that only asking again tells. */
    fun download(tag: String, told: (Pack) -> Unit = {}): Pack {
        val recogniser = phone ?: return Pack.SETTINGS
        if (Build.VERSION.SDK_INT < 33) return Pack.SETTINGS
        return try {
            val wish = request(choice.copy(language = tag), emptyList())
            if (Build.VERSION.SDK_INT < 34) recogniser.triggerModelDownload(wish)
            else recogniser.triggerModelDownload(wish, context.mainExecutor, telling(told))
            Pack.PENDING
        } catch (_: RuntimeException) { Pack.SETTINGS }
    }

    @RequiresApi(34) private fun telling(told: (Pack) -> Unit) = object : ModelDownloadListener {
        override fun onProgress(completedPercent: Int) = told(Pack.PENDING)
        override fun onSuccess() = told(Pack.READY)
        override fun onScheduled() = told(Pack.SCHEDULED)
        override fun onError(error: Int) = told(Pack.FAILED)
    }

    fun close() { phone?.destroy(); phone = null }
}
