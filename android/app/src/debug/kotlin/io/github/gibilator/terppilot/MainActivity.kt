package io.github.gibilator.terppilot

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.speech.RecognizerIntent
import android.view.KeyEvent
import android.view.View
import android.view.ViewConfiguration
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
    private lateinit var field: EditText
    private lateinit var result: TextView
    @Volatile internal var inFront = false
        private set
    internal var handedOff = false
    private var draft = SpeechDraft()
    private var resumed = false

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        if (Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(false)
        setContentView(R.layout.request)
        field = findViewById(R.id.request)
        result = findViewById(R.id.result)
        (lastNonConfigurationInstance as? SpeechDraft)?.let {
            draft = it
            field.setText(it.text)
            field.setSelection(it.start, it.end)
        }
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
            if (draft.pending || !inFront) return@setOnClickListener
            val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                .putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true)
            try {
                startActivityForResult(intent, SPEECH)
                draft.begin(field.text.toString(), selectionStart, selectionEnd)
            } catch (_: ActivityNotFoundException) {
                result.setText(R.string.no_speech)
            } catch (_: SecurityException) {
                result.setText(R.string.no_speech)
            }
        }
        // Show the first state now, or it would replace the hint of a speech result that arrives right after a rotation.
        scope.launch(start = CoroutineStart.UNDISPATCHED) {
            session.view.collect { view ->
                val prompt = view.question
                val working = view.mode == State.Mode.WORKING
                field.isEnabled = !working
                speak.isEnabled = !working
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
        if (!inFront || draft.pending || session.view.value.mode !in setOf(State.Mode.IDLE, State.Mode.DONE)) return
        if (field.text.isBlank()) { field.requestFocus(); return }
        getSystemService(InputMethodManager::class.java).hideSoftInputFromWindow(field.windowToken, 0)
        handedOff = false
        session.say(field.text.toString())
    }

    @Deprecated("Android delivers the speech activity result here")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != SPEECH) return
        val words = data?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)?.firstOrNull()
        val edited = draft.finish(field.text.toString(), words.takeIf { resultCode == RESULT_OK }) ?: return
        field.setText(edited)
        field.setSelection(draft.start)
        result.setText(R.string.check_speech)
    }

    // Android gives -1 when there is no cursor yet.
    private val selectionStart get() = field.selectionStart.coerceAtLeast(0)
    private val selectionEnd get() = field.selectionEnd.coerceAtLeast(0)

    private fun loseFocus() {
        inFront = false
        if (!handedOff && session.view.value.mode in setOf(State.Mode.ASKING, State.Mode.WORKING)) session.stop()
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) inFront = resumed else loseFocus()
    }

    override fun onResume() {
        super.onResume()
        resumed = true
        inFront = hasWindowFocus()
    }

    override fun onPause() {
        resumed = false
        loseFocus()
        super.onPause()
    }

    /** Only the draft outlives a rotation, and only in memory. The session and any question end with this activity. */
    override fun onRetainNonConfigurationInstance(): SpeechDraft {
        val text = field.text.toString()
        return if (draft.pending && draft.text == text) draft else SpeechDraft(text, selectionStart, selectionEnd)
    }

    override fun onDestroy() {
        session.stop()
        scope.cancel()
        super.onDestroy()
    }

    private companion object { const val SPEECH = 1 }
}
