package io.github.gibilator.terppilot

import android.Manifest
import android.app.KeyguardManager
import android.content.res.Configuration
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

/** A list, a question and a literal review. No external intents, approvals or editable destination. */
internal class AgentPage(
    private val host: MainActivity, private val scope: CoroutineScope, private var connection: Deferred<FirstBoard>?
) {
    private val dark = host.resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK == Configuration.UI_MODE_NIGHT_YES
    private val ink = Color.parseColor(if (dark) "#F5F7F1" else "#151A10")
    private val quiet = Color.parseColor(if (dark) "#BCC5B5" else "#495343")
    private val green = Color.parseColor(if (dark) "#C4FF50" else "#396000")
    private val tint = Color.parseColor(if (dark) "#293125" else "#E3EADA")
    private val alert = Color.parseColor(if (dark) "#FFB599" else "#952F10")
    private val prefs = AgentLink.prefs(host)
    private val page = host.findViewById<ScrollView>(R.id.agents_page)
    private val body = host.findViewById<LinearLayout>(R.id.agents_body)
    private var link: AgentLink? = null
    private var task: Job? = null
    private var current = ""
    private var sending = false
    private var lastBoard = ""
    private val visible get() = page.visibility == View.VISIBLE
    private val front get() = visible && host.inFront && !host.getSystemService(KeyguardManager::class.java).isDeviceLocked
    private fun dp(n: Int) = (n * host.resources.displayMetrics.density).toInt()

    init {
        page.setBackgroundColor(Color.parseColor(if (dark) "#0B0D0A" else "#F7FAF3"))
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
        current = screen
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

    private fun pairOfButtons() = LinearLayout(host).also { body.addView(it, -1, -2) }

    private fun button(title: String, primary: Boolean = false, row: LinearLayout = body, action: () -> Unit) = Button(host).apply {
        text = title; textSize = 17f; isAllCaps = false; minHeight = dp(60)
        filterTouchesWhenObscured = true
        setTextColor(if (primary) Color.parseColor("#151A10") else ink)
        backgroundTintList = android.content.res.ColorStateList.valueOf(if (primary) Color.parseColor("#C4FF50") else tint)
        setOnClickListener { if (front && !sending && isShown) action() }
        if (row === body) body.addView(this, -1, -2)
        else row.addView(this, LinearLayout.LayoutParams(0, -2, 1f))
    }

    private fun field(hint: String, limit: Int, secret: Boolean = false): EditText {
        val caption = label(hint, 15, quiet)
        return EditText(host).apply {
            id = View.generateViewId(); caption.labelFor = id
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS or
                (if (secret) InputType.TYPE_TEXT_VARIATION_PASSWORD else 0)
            imeOptions = EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING or EditorInfo.IME_ACTION_DONE
            filters = arrayOf(InputFilter.LengthFilter(limit)); isSaveEnabled = false
            setTextColor(ink); setBackgroundColor(tint); minHeight = dp(56); textSize = 19f
            setPadding(dp(12), dp(10), dp(12), dp(10)); filterTouchesWhenObscured = true
            body.addView(this, -1, -2)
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

    private fun run(work: suspend () -> Unit) {
        task?.cancel()
        task = scope.launch {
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

    private fun home(message: String = "") {
        clear("list"); label("Checking your agents…", 21, quiet)
        if (!front) return
        run {
            while (front) {
                val result = fetch("list")
                if (!front) return@run
                val signature = result.toString()
                if (lastBoard != signature) {
                    val y = if (lastBoard.isEmpty()) 0 else page.scrollY
                    clear("list"); lastBoard = signature
                    val rows = result.getJSONArray("rows")
                    val all = (0 until rows.length()).map { rows.getJSONObject(it) }
                    val stops = all.filter { it.optBoolean("stop") }
                    val counts = all.groupingBy { it.getString("state") }.eachCount()
                    label("${counts["waiting"] ?: 0} waiting for you", 24, green, true)
                    label("${counts["failed"] ?: 0} failed   ·   ${counts["done"] ?: 0} done   ·   ${counts["working"] ?: 0} working", 16, quiet)
                    if (message.isNotBlank()) label(message)
                    if (result.optBoolean("partial")) label("Some agents couldn’t be checked.", 15, alert)
                    if (all.isEmpty()) label("Start a chat on your PC. Open agents will appear here.")
                    for (row in all) {
                        val state = row.getString("state")
                        val name = "${row.getString("name")} · ${row.getString("app")}"
                        when {
                            state == "waiting" && row.has("of") -> button("$name\nRead question") { read(row) }.apply {
                                setTextColor(green)
                            }
                            row.optBoolean("stop") -> button("$name\nWorking · Stop…") { stop(listOf(row)) }
                            else -> label("$name\n" + when (state) {
                                "waiting" -> "Waiting for you at the PC"
                                "working" -> "Working · Stop on PC"
                                else -> state.replaceFirstChar { it.uppercase() }
                            }, 17, if (state == "failed") alert else ink)
                        }
                    }
                    if (stops.size > 1) button("Stop all · review ${stops.size} one by one") { stop(stops) }
                    val options = pairOfButtons()
                    options.setPadding(0, dp(16), 0, 0)
                    button("Connection settings", row = options) { settings() }
                    button("On this phone", row = options) { local() }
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

    private fun read(row: JSONObject) {
        clear("read"); label("Checking the question…")
        run {
            val q = fetch("read", row.getString("of"))
            clear("read"); label("${q.getString("name")} · ${q.getString("app")}", 19, green, true)
            label(q.getString("question"), 20)
            if (q.getBoolean("reply")) {
                val answer = field("Your answer", 2000)
                button("Review reply", true) {
                    val text = answer.text.toString()
                    if (text.isBlank()) answer.requestFocus() else run { review(fetch("review", q.getString("of"), text)) }
                }
            } else label("Waiting for you at the PC", 18, alert)
            button("Back to agents") { home() }
        }
    }

    private fun stop(rows: List<JSONObject>) {
        clear("read"); label("Checking this turn…")
        run { review(fetch("stop", rows.first().getString("of")), rows.drop(1)) }
    }

    private fun review(card: JSONObject, rest: List<JSONObject> = emptyList()) {
        clear("review")
        val stop = card.getBoolean("stop")
        label(if (stop) "Request a stop" else "Review your reply", 17, green)
        label("${card.getString("name")} · ${card.getString("app")}", 22, ink, true)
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
                if (rest.isEmpty()) home(result.getString("message")) else stop(rest)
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
        if (!active && current in listOf("read", "review", "list", "pairing")) {
            task?.cancel()
            if (sending) error("Check the reply on the PC.")
            else { clear(if (AgentLink.paired(host)) "list" else "pair"); if (current == "pair") pair() }
        } else if (active && current == "list" && task?.isActive != true) home()
    }
}
