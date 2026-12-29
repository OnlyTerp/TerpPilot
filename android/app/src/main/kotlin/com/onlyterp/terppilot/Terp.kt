package com.onlyterp.terppilot

import android.app.Application
import com.onlyterp.terppilot.ui.brainFor
import com.onlyterp.terppilot.ui.paired
import android.app.UiModeManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.Build
import android.os.SystemClock
import androidx.core.content.ContextCompat
import com.onlyterp.terppilot.bubble.Away
import com.onlyterp.terppilot.data.FileStore
import com.onlyterp.terppilot.data.SafeKeys
import com.onlyterp.terppilot.hands.Device
import com.onlyterp.terppilot.services.PhoneServices
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.ui.OneOnly
import com.onlyterp.terppilot.voice.PhoneEars
import com.onlyterp.terppilot.voice.PhoneVoice
import com.onlyterp.terppilot.widgets.Widgets
import com.onlyterp.terppilot.services.PhoneText
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch
import com.onlyterp.terppilot.ui.UNREACHED
import kotlinx.coroutines.flow.MutableStateFlow
import terp.core.*
import terp.core.brains.AddressBrain
import terp.core.brains.ChatGptBrain
import terp.core.brains.ChatGptPlan
import terp.core.brains.AnthropicBrain

internal data class BrainAnswer(val at: Long, val good: Boolean, val since: Long) {
    fun age(now: Long) = (now - since).coerceAtLeast(0)
}

internal class RememberAnswer(private val brain: Brain, private val answered: (Boolean) -> Unit) : Brain by brain {
    override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
        return try {
            brain.ask(text, picture, onText).also { answered(true) }
        } catch (why: Down) {
            // A refusal, or too little room for the answer, came from the brain as well.
            answered(why.line != null && UNREACHED.none { it.key == why.line?.key })
            throw why
        }
    }
}

/** Puts the parts together. There is one of it as long as the app runs. */
class Terp : Application() {
    lateinit var store: Store private set
    lateinit var keys: Keys private set
    internal val chatGpt by lazy { ChatGptPlan(keys) }
    lateinit var settings: Settings private set
    lateinit var look: Look private set
    lateinit var history: History private set
    lateinit var routines: Routines private set
    lateinit var notes: Notes private set
    lateinit var closed: Closed private set
    lateinit var says: Says private set
    lateinit var session: Session private set
    lateinit var ears: PhoneEars private set
    lateinit var voice: PhoneVoice private set

    internal val unfinished by lazy { Unfinished(java.io.File(noBackupFilesDir, "unfinished")) }

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private var choice: Settings.All? = null
    internal val lastAnswer = MutableStateFlow<BrainAnswer?>(null)
    private var planner: Brain? = null
    private var thinker: Brain? = null

    override fun onCreate() {
        super.onCreate()
        here = this
        store = FileStore(this).also { it.tidy() }
        keys = SafeKeys(this)
        settings = Settings(store)
        look = Look(store)
        handOverMenus()
        history = History(store)
        routines = Routines(store)
        notes = Notes(store)
        closed = Closed(store)

        val phone = Device(closed) { session.preferences.pictures && settings.all.pictures }
        val services = PhoneServices(this, notes, routines, closed)
        says = Says(this) { menuTag() }
        val fresh = { session.view.value.mode == View.Mode.LISTENING && !session.view.value.following }
        ears = PhoneEars(this, settings, fresh)
        voice = PhoneVoice(this, settings)
        session = Session(scope, OneOnly(ears, fresh) { spoken().getString(R.string.setup_try_only, it) }, voice, history, settings, says = says, passed = SystemClock::elapsedRealtime) { ask, emit ->
            Pilot(phone, services, { brain(false) }, { brain(true) }, ask, emit, says = says, closed = closed, byEar = { !voice.automaticQuestions },
                secondAnswer = { session.preferences.paired() != null })
        }
        session.canContinue = {
            OneOnly.allowed == null && Hands.live?.locked == false && !closed.damaged && runCatching {
                if (!Microphone.open(this) || !Microphone.visible(this) || !voice.automaticQuestions ||
                    settings.all != session.preferences) return@runCatching false
                phone.current()?.let { it.closed == null } == true
            }.getOrDefault(false)
        }
        session.routines = routines
        session.closed = closed
        Microphone.watch(this)
        Widgets.watch(this, scope)
        session.phoneLanguage = { menuLocale().language }
        updateCleanup()
        Notices(this).follow(scope, session.view)
        scope.launch { unfinished.follow(session.view) }
        // Android 12 and later keep it for the start screen, which is there before the app is.
        if (Build.VERSION.SDK_INT >= 31) scope.launch {
            look.view.map { it.theme }.distinctUntilChanged().collect { theme ->
                getSystemService(UiModeManager::class.java).setApplicationNightMode(when (theme) {
                    Look.Theme.PHONE -> UiModeManager.MODE_NIGHT_AUTO
                    Look.Theme.LIGHT -> UiModeManager.MODE_NIGHT_NO
                    Look.Theme.DARK -> UiModeManager.MODE_NIGHT_YES
                })
            }
        }

        // A question hidden by the lock screen cannot survive until the next unlock.
        ContextCompat.registerReceiver(this, object : BroadcastReceiver() {
            override fun onReceive(context: Context, intent: Intent) = reset()
        }, IntentFilter(Intent.ACTION_SCREEN_OFF), ContextCompat.RECEIVER_NOT_EXPORTED)
        val away = Away(look)
        ContextCompat.registerReceiver(this, object : BroadcastReceiver() {
            override fun onReceive(context: Context, intent: Intent) = away.clockSet()
        }, IntentFilter(Intent.ACTION_TIME_CHANGED), ContextCompat.RECEIVER_NOT_EXPORTED)
    }

    override fun onConfigurationChanged(newConfig: android.content.res.Configuration) {
        super.onConfigurationChanged(newConfig)
        Widgets.changed()
    }

    /** Apply after changing settings, keys, privacy or clearing history. */
    @Synchronized fun reset() {
        session.reset()
        closeBrains()
        updateCleanup()
    }

    private fun updateCleanup() {
        scope.launch { HistoryCleanup.schedule(this@Terp) }
    }

    private fun closeBrains() {
        planner?.close()
        thinker?.close()
        planner = null
        thinker = null
        choice = null
    }

    @Synchronized private fun brain(thinking: Boolean): Brain? {
        val use = session.preferences
        if (choice != use) {
            closeBrains()
            choice = use
        }
        if (settings.all != use) throw Down(Line(PhoneText.SETTINGS_CHANGED))
        if (closed.damaged) throw Down(Closed.BROKEN_LINE)
        (if (thinking) thinker else planner)?.let { return it }

        val rules = if (thinking) Prompts.thinker else Prompts.planner + if (use.paired() == null) "" else
            "\nA second model can answer hard questions. For complex explanations or uncertain reasoning, end with think, needs nothing unless screen text is essential. It cannot perform actions. Never delegate a refusal or guess a device."
        val selected = use.brainFor(thinking)
        val made = when (selected.brain) {
            Settings.BrainKind.NONE -> return null
            Settings.BrainKind.ADDRESS -> {
                if (selected.address.isBlank()) throw Down(Line(PhoneText.NEED_SERVER))
                AddressBrain.wrongLine(selected.address)?.let { throw Down(it) }
                // A separately chosen local secondary is always keyless, even if a key was later stored.
                val separate = thinking && use.paired()?.address?.isNotEmpty() == true
                AddressBrain(selected.address, selected.model, rules,
                    { if (separate) null else keys.get(selected.addressKey()) }, selected.sees && selected.pictures)
            }
            Settings.BrainKind.CHATGPT -> ChatGptBrain(selected.model, rules, chatGpt, selected.planEffort, selected.planFast)
            Settings.BrainKind.ANTHROPIC -> AnthropicBrain(
                selected.model.ifBlank { throw Down(Line(Line.Key.BRAIN_CHOOSE_MODEL)) },
                rules, { keys.get("anthropic") }, selected.pictures
            )
        }
        val watched = RememberAnswer(made) { good ->
            synchronized(this) {
                if (choice === use) lastAnswer.value = BrainAnswer(System.currentTimeMillis(), good, SystemClock.elapsedRealtime())
            }
        }
        if (thinking) thinker = watched else planner = watched
        return watched
    }

    companion object { lateinit var here: Terp private set }
}
