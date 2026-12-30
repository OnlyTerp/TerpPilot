package io.github.gibilator.terppilot

import android.app.Activity
import android.app.KeyguardManager
import android.content.ActivityNotFoundException
import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.speech.RecognizerIntent
import android.view.KeyEvent
import android.view.View
import android.view.ViewConfiguration
import android.view.ViewStub
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputMethodManager
import android.widget.Button
import android.widget.EditText
import android.widget.ScrollView
import android.widget.TextView
import kotlinx.coroutines.*
import terp.core.*
import terp.core.View as State

/** No request or approval is accepted from an Intent. Speech only edits the draft. */
class MainActivity : Activity() {
    private val main by lazy { mainExecutor.asCoroutineDispatcher() }
    private val scope by lazy { CoroutineScope(SupervisorJob() + main) }
    private lateinit var session: Session
    private lateinit var agents: AgentPage
    private lateinit var field: EditText
    private lateinit var result: TextView
    @Volatile internal var inFront = false
        private set
    internal var handedOff = false
    private var recognizing = false
    private var resumed = false

    override fun onCreate(state: Bundle?) {
        val start = android.os.Process.getStartElapsedRealtime()
        fun mark(stage: String) = android.util.Log.i("PhoneStart", "$stage ${android.os.SystemClock.elapsedRealtime() - start} ms since process start")
        mark("onCreate")
        super.onCreate(state)
        if (Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(false)
        val paired = AgentLink.paired(this)
        mark("Preferences ready")
        // Overlap the read-only, pinned handshake with layout. Never display a
        // response until the activity has focus and the phone is unlocked.
        val connection = if (paired && !getSystemService(KeyguardManager::class.java).isDeviceLocked) {
            scope.async(Dispatchers.IO) {
                mark("Load link")
                val pc = AgentLink.load(this@MainActivity)
                mark("Keystore ready")
                FirstBoard(pc, pc.crew("list")).also { mark("List received") }
            }
        } else null
        setContentView(R.layout.preview)
        agents = AgentPage(this, scope, connection)
        if (paired) agents.open() else localRequests()
        mark("Layout ready")
    }

    internal fun localRequests() {
        if (::session.isInitialized) {
            findViewById<View>(R.id.page).visibility = View.VISIBLE
            return
        }
        findViewById<ViewStub>(R.id.local_requests).inflate()
        findViewById<Button>(R.id.agents).setOnClickListener { if (inFront) agents.open() }
        field = findViewById(R.id.request)
        result = findViewById(R.id.result)
        field.setText(lastNonConfigurationInstance as? String)
        val phone = IntentPhone(this, main)
        val memory = MemoryStore()
        val settings = Settings(memory).apply { all = all.copy(speaks = false, historyDays = 0) }
        session = Session(scope, null, null, History(memory), settings, says = ::say) { ask, emit ->
            Pilot(phone, phone, { null }, { null }, ask, emit, says = ::say)
        }
        val scroll = findViewById<ScrollView>(R.id.page)
        val compose = findViewById<View>(R.id.compose)
        val review = findViewById<View>(R.id.review)
        val question = findViewById<TextView>(R.id.question)
        val yes = findViewById<Button>(R.id.approve)
        val no = findViewById<Button>(R.id.decline)
        val submit = findViewById<Button>(R.id.submit)
        val speak = findViewById<Button>(R.id.speak)
        submit.setOnClickListener {
            if (session.view.value.mode == State.Mode.WORKING) session.stop() else submitRequest()
        }
        field.setOnEditorActionListener { _, action, event ->
            if (action == EditorInfo.IME_ACTION_GO || event?.keyCode == KeyEvent.KEYCODE_ENTER) {
                if (event == null || event.action == KeyEvent.ACTION_UP) submitRequest()
                true
            } else false
        }
        speak.setOnClickListener {
            if (!recognizing && inFront && !speakDraft()) result.setText(R.string.no_speech)
        }
        scope.launch {
            session.view.collect { view ->
                val prompt = view.question
                val working = view.mode == State.Mode.WORKING
                field.isEnabled = !working
                speak.isEnabled = !working
                findViewById<Button>(R.id.agents).isEnabled = !working
                submit.setText(if (working) R.string.stop else R.string.submit)
                compose.visibility = if (prompt == null) View.VISIBLE else View.GONE
                review.visibility = if (prompt == null) View.GONE else View.VISIBLE
                if (prompt != null) {
                    question.text = prompt
                    yes.visibility = if (view.asked?.yes == false) View.GONE else View.VISIBLE
                    yes.setText(when (view.action) {
                        Event.Hold.Action.DRAFT -> R.string.open_draft
                        Event.Hold.Action.FORGET -> R.string.forget
                        Event.Hold.Action.SHARE -> R.string.share
                        else -> R.string.approve
                    })
                    // A double tap on Ask must not land on the newly displayed approval.
                    yes.isEnabled = false
                    yes.postDelayed({
                        if (session.view.value.question === prompt) yes.isEnabled = true
                    }, ViewConfiguration.getDoubleTapTimeout().toLong())
                    yes.setOnClickListener { if (yes.isEnabled && inFront) session.answer(prompt, true) }
                    no.setOnClickListener { session.answer(prompt, false) }
                    no.requestFocus()
                } else {
                    yes.setOnClickListener(null)
                    no.setOnClickListener(null)
                    result.text = when {
                        working -> getString(R.string.working)
                        view.outcome != null -> view.outcome?.say.orEmpty().ifBlank { getString(R.string.stopped) }
                        else -> getString(R.string.examples)
                    }
                    if (view.mode == State.Mode.DONE) field.selectAll()
                }
                scroll.scrollTo(0, 0)
            }
        }
    }

    private fun say(line: Line): String = when (line.key) {
        Line.Key.SHADE_FAILED -> getString(R.string.no_notifications)
        Line.Key.CHOOSE_BRAIN, Line.Key.CANNOT_USE_SCREEN -> getString(R.string.not_yet)
        else -> line.render(::say)
    }

    private fun submitRequest() {
        if (!inFront || recognizing || session.view.value.mode !in setOf(State.Mode.IDLE, State.Mode.DONE)) return
        if (field.text.isBlank()) { field.requestFocus(); return }
        getSystemService(InputMethodManager::class.java).hideSoftInputFromWindow(field.windowToken, 0)
        handedOff = false
        session.say(field.text.toString())
    }

    internal fun speakDraft(forAgent: Boolean = false): Boolean {
        if (recognizing || !inFront) return false
        // No question, project, or draft is sent to the Android speech activity.
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
            .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            .putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true)
        try {
            startActivityForResult(intent, if (forAgent) AGENT_SPEECH else SPEECH)
            recognizing = true
            return true
        } catch (_: ActivityNotFoundException) {
            return false
        } catch (_: SecurityException) {
            return false
        }
    }

    @Deprecated("Android delivers the speech activity result here")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if ((requestCode != SPEECH && requestCode != AGENT_SPEECH) || !recognizing) return
        recognizing = false
        val words = data?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)?.firstOrNull()
        if (requestCode == AGENT_SPEECH) {
            agents.dictated(if (resultCode == RESULT_OK) words else null)
            return
        }
        if (resultCode == RESULT_OK && !words.isNullOrBlank()) {
            val start = minOf(field.selectionStart, field.selectionEnd).coerceAtLeast(0)
            val end = maxOf(field.selectionStart, field.selectionEnd).coerceAtLeast(start)
            field.text.replace(start, end, words)
            field.setSelection(start + words.length)
            result.setText(R.string.check_speech)
        }
    }

    private fun loseFocus() {
        inFront = false
        if (::session.isInitialized && !handedOff && session.view.value.mode in setOf(State.Mode.ASKING, State.Mode.WORKING)) session.stop()
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) inFront = resumed else loseFocus()
        agents.focus(inFront)
    }

    override fun onResume() {
        super.onResume()
        resumed = true
        inFront = hasWindowFocus()
        agents.focus(inFront)
    }

    override fun onPause() {
        resumed = false
        agents.focus(false)
        loseFocus()
        super.onPause()
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == 25) agents.notices(grantResults.firstOrNull() == android.content.pm.PackageManager.PERMISSION_GRANTED)
    }

    override fun onRetainNonConfigurationInstance() = if (::field.isInitialized) field.text.toString() else lastNonConfigurationInstance

    override fun onDestroy() {
        if (::session.isInitialized) session.stop()
        scope.cancel()
        super.onDestroy()
    }

    private companion object {
        const val SPEECH = 1
        const val AGENT_SPEECH = 2
    }
}
