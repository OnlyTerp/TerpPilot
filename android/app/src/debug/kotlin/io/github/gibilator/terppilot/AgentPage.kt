package io.github.gibilator.terppilot

import android.Manifest
import android.app.KeyguardManager
import android.graphics.Color
import android.graphics.Typeface
import android.os.Build
import android.os.SystemClock
import android.text.InputFilter
import android.text.InputType
import android.text.format.DateUtils
import android.view.View
import android.view.ViewConfiguration
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputMethodManager
import android.widget.*
import kotlinx.coroutines.*
import org.json.JSONException
import org.json.JSONObject
import java.io.IOException
import java.security.GeneralSecurityException
import javax.net.ssl.SSLException

internal class FirstBoard(val pc: AgentLink, val board: JSONObject) {
    val received = SystemClock.elapsedRealtime()
}

/** A list, a question and a literal review. Speech edits only a draft. No approvals or editable destination. */
internal class AgentPage(
    private val host: MainActivity, private val scope: CoroutineScope, private var connection: Deferred<FirstBoard>?
) {
    private val prefs = AgentLink.prefs(host)
    private val page = host.findViewById<ScrollView>(R.id.agents_page)
    private val body = host.findViewById<LinearLayout>(R.id.agents_body)
    private val roster = AgentRows(body)
    private val ink = roster.ink
    private val green = roster.green
    private val alert = roster.alert
    private val quiet = roster.quiet
    private val tint = roster.tint
    private val large = host.resources.configuration.fontScale > 1.2f
    private data class Speech(val question: JSONObject, val before: String, val selected: String, val after: String)
    private var speech: Speech? = null
    private var link: AgentLink? = null
    private var task: Job? = null
    private var current = ""
    private var sending = false
    private var lastBoard = ""
    private val visible get() = page.visibility == View.VISIBLE
    private val front get() = visible && host.inFront && !host.getSystemService(KeyguardManager::class.java).isDeviceLocked
    private fun dp(n: Int) = (n * host.resources.displayMetrics.density).toInt()

    init {
        page.setBackgroundColor(roster.ground)
    }

    fun open() {
        host.findViewById<View>(R.id.page)?.visibility = View.GONE
        if (Build.VERSION.SDK_INT < 33) host.window.addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE)
        page.visibility = View.VISIBLE
        if (AgentLink.paired(host)) home() else pair()
    }

    private fun local() {
        task?.cancel()
        page.visibility = View.GONE
        body.removeAllViews()
        if (Build.VERSION.SDK_INT < 33) host.window.clearFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE)
        host.localRequests()
    }

    private fun clear(screen: String) {
        if (page.findFocus() is EditText) host.getSystemService(InputMethodManager::class.java).hideSoftInputFromWindow(page.windowToken, 0)
        current = screen
        host.findViewById<View>(R.id.agents_header).visibility =
            if (screen == "list" || screen == "read" || screen == "review") View.GONE else View.VISIBLE
        body.removeAllViews()
        page.scrollTo(0, 0)
        sending = false
        lastBoard = ""
    }

    private fun label(value: String, size: Int = 17, color: Int = ink, bold: Boolean = false) = TextView(host).apply {
        text = value; textSize = size.toFloat(); setTextColor(color); setPadding(0, dp(8), 0, dp(8))
        if (bold) { setTypeface(typeface, Typeface.BOLD); isAccessibilityHeading = true }
        body.addView(this, -1, -2)
    }

    private fun pairOfButtons() = LinearLayout(host).also {
        if (large) it.orientation = LinearLayout.VERTICAL
        body.addView(it, -1, -2)
    }

    private fun button(title: String, primary: Boolean = false, row: LinearLayout = body, action: () -> Unit) = Button(host).apply {
        text = title; textSize = 17f; isAllCaps = false; minHeight = dp(60)
        filterTouchesWhenObscured = true
        setTextColor(if (primary) Color.parseColor("#151A10") else ink)
        backgroundTintList = android.content.res.ColorStateList.valueOf(if (primary) Color.parseColor("#C4FF50") else tint)
        setOnClickListener { if (front && !sending && isShown) action() }
        if (row === body || row.orientation == LinearLayout.VERTICAL) row.addView(this, -1, -2)
        else row.addView(this, LinearLayout.LayoutParams(0, -2, 1f))
    }

    private fun field(hint: String, limit: Int, secret: Boolean = false, microphone: Boolean = false): EditText {
        val caption = label(hint, 15, quiet)
        val parent = if (microphone) LinearLayout(host).also { body.addView(it, -1, -2) } else body
        return EditText(host).apply {
            id = View.generateViewId(); caption.labelFor = id
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS or
                (if (secret) InputType.TYPE_TEXT_VARIATION_PASSWORD else 0)
            imeOptions = EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING or EditorInfo.IME_ACTION_DONE
            filters = arrayOf(InputFilter.LengthFilter(limit)); isSaveEnabled = false
            setTextColor(ink); setBackgroundColor(tint); minHeight = dp(56); textSize = 19f
            setPadding(dp(12), dp(10), dp(12), dp(10)); filterTouchesWhenObscured = true
            if (microphone) parent.addView(this, LinearLayout.LayoutParams(0, -2, 1f))
            else parent.addView(this, -1, -2)
        }
    }

    private fun last(): String {
        val at = prefs.getLong("last", 0)
        return if (at == 0L) "No contact yet." else "Last heard " + DateUtils.formatDateTime(host, at,
            DateUtils.FORMAT_SHOW_DATE or DateUtils.FORMAT_SHOW_TIME)
    }

    private fun error(reason: String) {
        val uncertain = sending
        clear("error")
        label(reason, 22, alert, true)
        if (AgentLink.paired(host)) label(last(), 16, quiet)
        if (uncertain) label("Check the agent on the PC. I won’t send again.")
        button(if (AgentLink.paired(host)) "Check again" else "Pair with your PC", true) { open() }
        if (AgentLink.paired(host)) button("Connection settings") { settings() }
        button("On this phone") { local() }
    }

    private fun run(start: CoroutineStart = CoroutineStart.DEFAULT, work: suspend () -> Unit) {
        task?.cancel()
        task = scope.launch(start = start) {
            try { work() }
            catch (e: CancellationException) { throw e }
            catch (e: PcError) {
                if (isActive) {
                    if (e.status == 401) forget()
                    error(e.message ?: "Check the PC.")
                }
            } catch (_: SSLException) { if (isActive) error("PC cannot be reached securely. Check the fingerprint on your PC.") }
            catch (_: IOException) { if (isActive) error("PC cannot be reached") }
            catch (_: GeneralSecurityException) { if (isActive) error("Pair this phone again in Connection settings.") }
            catch (_: JSONException) { if (isActive) error("Update TerpPilot on the PC.") }
        }
    }

    private fun pair() {
        clear("pair")
        label("Pair with your PC", 24, ink, true)
        label("On the PC, turn on Use it from your phone. Choose Pair a phone. Find the fingerprint under More.", 16, quiet)
        val ip = field("PC address · numbers and dots only", 15)
        val pin = field("First 32 fingerprint digits · skip colons", 95)
        val code = field("10-character code", 10, true)
        val tip = label("Only the agent list, replies and stop requests. No PC approvals.", 15, quiet)
        button("Compare numbers", true) {
            val pc = try { AgentLink(ip.text.toString().trim(), pin.text.toString().replace(Regex("[:\\s]"), "").uppercase()) }
                catch (_: IllegalArgumentException) { tip.text = "Check the private address and fingerprint."; return@button }
            val secret = code.text.toString()
            if (secret.length != 10) { tip.text = "Enter all ten characters."; return@button }
            clear("pairing"); label("Checking your PC…", 21)
            run {
                val ask = withContext(Dispatchers.IO) { pc.post("/pair-agents", JSONObject().put("code", secret).put("name", "Android")) }
                clear("pairing"); label("Match this number on the PC", 20); label(ask.getString("number"), 42, green, true)
                label("Only press Allow on your PC if the numbers match.")
                button("Cancel") { task?.cancel(); pair() }
                val ticket = JSONObject().put("ticket", ask.getString("ticket"))
                while (true) {
                    val answer = withContext(Dispatchers.IO) { pc.post("/paired", ticket) }
                    when (answer.getString("state")) {
                        "waiting" -> continue
                        "yes" -> { withContext(Dispatchers.IO) { pc.remember(host) }; link = pc; home() }
                        else -> error(answer.optString("why", "Not paired."))
                    }
                    break
                }
            }
        }
        button("On this phone") { local() }
    }

    private suspend fun fetch(action: String, of: String? = null, text: String? = null): JSONObject {
        val first = connection?.also { connection = null }?.await()
        val pc = link ?: (first?.pc ?: withContext(Dispatchers.IO) { AgentLink.load(host) }).also { link = it }
        val response = if (action == "list" && first != null && SystemClock.elapsedRealtime() - first.received < 500)
            first.board else withContext(Dispatchers.IO) { pc.crew(action, of, text) }
        prefs.edit().putLong("last", System.currentTimeMillis()).apply()
        return response
    }

    private fun home(message: String = "", next: Boolean = false) {
        if (current != "list" || body.childCount == 0 || lastBoard.isNotEmpty()) {
            clear("list"); label("Checking your agents…", 21, quiet)
        }
        if (!front) return
        // On the first focus callback the pinned request is usually complete. Build the
        // rows now, without queuing an extra main-thread dispatch or another placeholder.
        val first = connection != null
        if (first) android.util.Log.i("PhoneStart", "Focus ${SystemClock.elapsedRealtime() - android.os.Process.getStartElapsedRealtime()} ms since process start")
        run(if (first) CoroutineStart.UNDISPATCHED else CoroutineStart.DEFAULT) {
            var advance = next
            while (front) {
                val result = fetch("list")
                if (!front) return@run
                // Refresh displayed ages even when all PC revisions stay the same.
                val signature = "${System.currentTimeMillis() / 60000}:$result"
                if (lastBoard != signature) {
                    val y = if (lastBoard.isEmpty()) 0 else page.scrollY
                    clear("list"); lastBoard = signature
                    val rows = result.getJSONArray("rows")
                    val all = (0 until rows.length()).map { rows.getJSONObject(it) }
                    if (advance) {
                        advance = false
                        val waiting = all.filter { it.getString("state") == "waiting" && it.has("of") && !it.optBoolean("sent") }
                        val upcoming = waiting.firstOrNull { it.optBoolean("reply") } ?: waiting.firstOrNull()
                        if (upcoming != null) {
                            AgentNotice.update(host, result)
                            read(upcoming, message)
                            return@run
                        }
                    }
                    roster.show(all, message, result.optBoolean("partial"), ::workingActions) { row ->
                        if (front && current == "list") {
                            if (row.getString("state") == "waiting" && row.has("of") && !row.optBoolean("sent")) read(row)
                            else detail(row)
                        }
                    }
                    val options = pairOfButtons()
                    fun option(text: String, action: () -> Unit) {
                        val link = TextView(host).apply {
                            this.text = text; textSize = 15f; setTextColor(quiet)
                            gravity = android.view.Gravity.CENTER; minimumHeight = dp(56)
                            isFocusable = true; filterTouchesWhenObscured = true
                            setBackgroundResource(android.R.drawable.list_selector_background)
                            setOnClickListener { if (front && isShown) action() }
                        }
                        if (large) options.addView(link, -1, -2)
                        else options.addView(link, LinearLayout.LayoutParams(0, -2, 1f))
                    }
                    option("Connection settings") { settings() }
                    option("On this phone") { local() }
                    android.util.Log.i("PhoneStart", "Rows ready ${SystemClock.elapsedRealtime() - android.os.Process.getStartElapsedRealtime()} ms since process start")
                    body.viewTreeObserver.registerFrameCommitCallback {
                        if (front && current == "list") {
                            android.util.Log.i("PhoneReady", "Agent list drawn")
                            host.reportFullyDrawn()
                        }
                    }
                    if (y > 0) page.post { if (current == "list") page.scrollTo(0, y) }
                }
                AgentNotice.update(host, result)
                delay(3500)
            }
        }
    }

    private fun identity(row: JSONObject) {
        label(roster.name(row), 20, ink, true)
        val project = row.optString("place")
        if (project.isNotBlank()) label(project, 16, quiet).setPadding(0, 0, 0, dp(8))
    }

    private fun workingActions(group: LinearLayout, working: List<JSONObject>) {
        val stops = working.filter { it.optBoolean("stop") }
        if (stops.size > 1) button("Stop all · review ${stops.size} one by one", row = group) { stop(stops) }
    }

    private fun detail(row: JSONObject) {
        task?.cancel()
        clear("read")
        identity(row)
        val failed = row.getString("state") == "failed"
        label(listOf(roster.status(row), roster.age(row)).filter { it.isNotEmpty() }.joinToString(" · "),
            26, if (failed) alert else ink, true)
        if (row.optString("note").isNotBlank()) label(row.getString("note"), 19)
        if (row.optBoolean("stop")) {
            button("Stop this agent") { stop(listOf(row)) }
        } else if (row.getString("state") == "working") label("Check this turn on the PC.", 17, quiet)
        button("Back to agents") { home() }
    }

    private fun read(row: JSONObject, message: String = "", draft: Speech? = null) {
        clear("read"); label("Checking the question…")
        run {
            val q = fetch("read", row.getString("of"))
            if (draft != null && (q.getString("question") != draft.question.getString("question") || !q.getBoolean("reply"))) {
                error("That question changed. Check the list again.")
                return@run
            }
            clear("read")
            if (message.isNotBlank()) label(message, 16, green)
            identity(q)
            label(q.getString("question"), 26, ink, true)
            if (q.getBoolean("reply")) compose(q, draft)
            else label(roster.pcCue(q), 19, alert, true)
            button("Back to agents") { home() }
        }
    }

    private fun compose(q: JSONObject, draft: Speech?) {
        val answer = field("Your answer", 2000, microphone = true)
        if (draft != null) {
            answer.setText(draft.before + draft.selected + draft.after)
            answer.setSelection((draft.before.length + draft.selected.length).coerceAtMost(answer.length()))
        }
        val review = button("Review reply", true) {
            val text = answer.text.toString()
            if (text.isBlank()) answer.requestFocus() else run { review(fetch("review", q.getString("of"), text)) }
        }
        val tip = label("Android speech input may go online. Check the words before sending.", 14, quiet)
        (answer.parent as LinearLayout).addView(ImageButton(host).apply {
            setImageResource(R.drawable.agent_mic)
            contentDescription = "Dictate answer"
            filterTouchesWhenObscured = true
            backgroundTintList = android.content.res.ColorStateList.valueOf(tint)
            setOnClickListener {
                if (!front || !isShown) return@setOnClickListener
                if (host.speakDraft(forAgent = true)) {
                    val start = minOf(answer.selectionStart, answer.selectionEnd).coerceAtLeast(0)
                    val end = maxOf(answer.selectionStart, answer.selectionEnd).coerceAtLeast(start)
                    val text = answer.text.toString()
                    speech = Speech(q, text.take(start), text.substring(start, end), text.drop(end))
                    task?.cancel()
                    clear("speech")
                } else tip.text = "Speech input isn’t available. Type your answer instead."
            }
        }, dp(60), dp(60))
        answer.setOnEditorActionListener { _, action, _ ->
            action == EditorInfo.IME_ACTION_DONE && review.performClick()
        }
        answer.post {
            if (front && answer.isShown && answer.requestFocus())
                host.getSystemService(InputMethodManager::class.java).showSoftInput(answer, InputMethodManager.SHOW_IMPLICIT)
        }
    }

    fun dictated(words: String?) {
        val saved = speech ?: return
        speech = null
        if (current != "speech") return
        val replacement = words?.takeIf { it.isNotBlank() && it.length + saved.before.length + saved.after.length <= 2000 }
        val draft = if (replacement != null) saved.copy(selected = replacement) else saved
        val message = if (replacement != null) "Check the words before you send." else "No words added."
        // Activity results normally arrive before window focus returns.
        afterSpeech = { read(saved.question, message, draft) }
        focus(host.inFront)
    }

    private var afterSpeech: (() -> Unit)? = null

    private fun stop(rows: List<JSONObject>) {
        clear("read"); label("Checking this turn…")
        run { review(fetch("stop", rows.first().getString("of")), rows.drop(1)) }
    }

    private fun review(card: JSONObject, rest: List<JSONObject> = emptyList()) {
        clear("review")
        val stop = card.getBoolean("stop")
        label(if (stop) "Request a stop" else "Review your reply", 17, green)
        identity(card)
        if (!stop) label(card.getString("question"), 17, quiet)
        label(card.getString("text"), 21)
        if (rest.isNotEmpty()) label("${rest.size} more to review after this one", 15, quiet)
        val actions = pairOfButtons()
        actions.setPadding(0, dp(12), 0, 0)
        button("Cancel", row = actions) { home() }
        val confirm = button(if (stop) "Request stop" else "Send reply", true, actions) {
            sending = true
            run {
                val result = fetch("send", card.getString("of"))
                if (rest.isEmpty()) home(result.getString("message"), next = !stop) else stop(rest)
            }
        }
        confirm.isEnabled = false
        confirm.postDelayed({ if (actions.parent === body) confirm.isEnabled = true }, ViewConfiguration.getDoubleTapTimeout().toLong())
        run {
            while (front && !sending && actions.parent === body) {
                delay(4000)
                fetch("check", card.getString("of"))
            }
        }
    }

    private fun forget() {
        AgentNotice.enable(host, false)
        prefs.edit().clear().apply(); link = null; connection = null
    }

    private fun settings() {
        task?.cancel(); clear("settings")
        label("Your PC", 24, ink, true); label(last(), 16, quiet)
        label("One quiet notice for everyone waiting. Android checks about every 15 minutes, sometimes later. Turn it back on after restarting your phone.", 16)
        val on = AgentNotice.enabled(host)
        button(if (on) "Turn notices off" else "Turn notices on") {
            if (!on && Build.VERSION.SDK_INT >= 33) host.requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 25)
            else notices(!on)
        }
        button("Back to agents", true) { home() }
        button("Forget this PC") {
            forget(); error("Forgotten here. Remove this phone in the PC’s settings too.")
        }
        button("On this phone") { local() }
    }

    fun notices(on: Boolean) { AgentNotice.enable(host, on); settings() }

    fun focus(active: Boolean) {
        if (!visible) return
        if (current == "speech" && front) {
            val resume = afterSpeech ?: return
            afterSpeech = null
            resume()
        } else if (!active && current in listOf("read", "review", "list", "pairing")) {
            task?.cancel()
            if (sending) error("Check the reply on the PC.")
            else { clear(if (AgentLink.paired(host)) "list" else "pair"); if (current == "pair") pair() }
        } else if (active && current == "list" && task?.isActive != true) home()
    }
}
