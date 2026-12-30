package io.github.gibilator.terppilot

import android.content.res.Configuration
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.text.TextUtils
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONObject

/** Same order, words and colours as the PC agent board. Nothing here can dispatch an action. */
internal class AgentRows(private val body: LinearLayout) {
    private val host = body.context
    private val dark = host.resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK == Configuration.UI_MODE_NIGHT_YES
    private fun colour(night: String, day: String) = Color.parseColor(if (dark) night else day)
    val ground = colour("#0E0F0C", "#FBFBF7")
    val ink = colour("#F4F6F0", "#161812")
    val quiet = colour("#A6AC9F", "#585D51")
    val green = colour("#B6FF3B", "#3C7300")
    val tint = colour("#293125", "#E3EADA")
    val alert = colour("#FF7A6B", "#B92D1C")
    private val wait = colour("#FFB545", "#A35C00")
    private val amberInk = Color.parseColor("#1C1200")
    private val rule = colour("#34372F", "#D6D9CF")
    private val expanded = mutableSetOf<String>()
    private val large = host.resources.configuration.fontScale > 1.2f
    private val feedback = TypedValue().also { host.theme.resolveAttribute(android.R.attr.selectableItemBackground, it, true) }.resourceId
    private fun dp(n: Int) = (n * host.resources.displayMetrics.density).toInt()

    fun name(row: JSONObject) = "${row.getString("name")} · ${row.getString("app")}"

    fun pcCue(row: JSONObject) = if (row.optBoolean("permission")) "Allow it at the PC" else "Waiting for you at the PC"

    fun status(row: JSONObject): String = when (row.getString("state")) {
        "waiting" -> when {
            row.optBoolean("sent") -> "Reply attempted · Check the PC"
            row.optBoolean("reply") -> "Waits for you"
            else -> pcCue(row)
        }
        "working" -> "At work"
        "starting" -> "Starting"
        "done" -> "Done"
        "stopped" -> "Stopped"
        "next" -> "Has not started"
        "failed" -> "Failed"
        else -> "I lost sight of it"
    }

    fun age(row: JSONObject): String {
        val since = row.optLong("since")
        val minutes = (System.currentTimeMillis() / 1000 - since) / 60
        return when {
            since <= 0 || minutes < 0 -> ""
            minutes == 0L -> "just now"
            minutes < 60 -> "$minutes min"
            minutes < 1440 -> "${minutes / 60} h"
            else -> "${minutes / 1440} d"
        }
    }

    private fun LinearLayout.box(horizontal: Boolean = false) = LinearLayout(host).also {
        it.orientation = if (horizontal) LinearLayout.HORIZONTAL else LinearLayout.VERTICAL
        it.gravity = Gravity.CENTER_VERTICAL
        addView(it, -1, -2)
    }

    private fun LinearLayout.word(value: String, sp: Int, color: Int = ink, strong: Boolean = false, fill: Boolean = false) = TextView(host).also {
        it.text = value
        it.textSize = sp.toFloat()
        it.setTextColor(color)
        it.includeFontPadding = false
        if (strong) it.setTypeface(it.typeface, Typeface.BOLD)
        if (fill) addView(it, LinearLayout.LayoutParams(0, -2, 1f)) else addView(it, -2, -2)
    }

    private fun LinearLayout.tap(description: String, click: () -> Unit) {
        minimumHeight = dp(56)
        filterTouchesWhenObscured = true
        isFocusable = true
        contentDescription = description
        foreground = host.getDrawable(feedback)
        setOnClickListener { if (isShown) click() }
    }

    private fun LinearLayout.divider() = addView(View(host).apply { setBackgroundColor(rule) }, -1, dp(1))

    private fun LinearLayout.agent(row: JSONObject, first: Boolean, open: (JSONObject) -> Unit) {
        val waiting = row.getString("state") == "waiting" && !row.optBoolean("sent")
        val failed = row.getString("state") == "failed"
        val caption = status(row)
        val time = age(row)
        val text = row.optString(if (waiting) "ask" else "note")
        val title = name(row)
        val cell = box()
        cell.tap(listOf(title, caption, time, text).filter { it.isNotBlank() }.joinToString(". ")) { open(row) }
        if (first) {
            cell.background = GradientDrawable().apply {
                setColor(Color.parseColor("#FFB545")); cornerRadius = dp(18).toFloat()
            }
            cell.setPadding(dp(18), dp(16), dp(18), dp(16))
        } else cell.setPadding(0, dp(if (waiting) 18 else 12), 0, dp(16))
        val line = if (large || time.isBlank()) cell else cell.box(true)
        line.word(title, 18, if (first) amberInk else if (waiting) wait else ink, true, line !== cell)
        if (time.isNotBlank()) line.word(time, 15, if (first) amberInk else quiet).apply {
            fontFeatureSettings = "tnum"; setPadding(if (large) 0 else dp(10), 0, 0, 0)
        }
        if (text.isNotBlank()) cell.word(text, if (first) 24 else if (waiting) 20 else 17, if (first) amberInk else ink).apply {
            setPadding(0, dp(if (first) 10 else 5), 0, 0)
            maxLines = if (failed) 1 else if (large) 5 else 3
            ellipsize = TextUtils.TruncateAt.END
        }
        if (!failed) {
            val cue = if (waiting && row.optBoolean("reply")) "Answer  →" else caption
            cell.word(cue, if (first) 17 else 15, if (first) amberInk else if (waiting && row.optBoolean("reply")) wait else quiet, first)
                .setPadding(0, dp(if (first) 12 else 5), 0, 0)
        }
    }

    private fun fold(group: String, title: String, rows: List<JSONObject>, open: (JSONObject) -> Unit,
                     actions: (LinearLayout.() -> Unit)? = null) {
        if (rows.isEmpty()) return
        body.divider()
        val line = body.box(true)
        val active = group == "working"
        val heading = line.word(title, if (active && dark) 18 else 17, if (active) green else ink, true, true)
        if (active && dark) heading.typeface = Typeface.create(heading.typeface, 800, false)
        val toggle = line.word("", 16, quiet)
        val agents = body.box()
        fun show() {
            val visible = group in expanded
            toggle.text = if (visible) "Hide  −" else "Show  +"
            line.contentDescription = "$title. ${toggle.text}"
            agents.removeAllViews()
            if (visible) {
                rows.forEach { agents.agent(it, false, open) }
                actions?.invoke(agents)
            }
        }
        line.tap(title) {
            if (!expanded.add(group)) expanded.remove(group)
            show()
        }
        show()
    }

    fun show(all: List<JSONObject>, message: String, partial: Boolean,
             workingActions: (LinearLayout, List<JSONObject>) -> Unit, open: (JSONObject) -> Unit) {
        val groups = all.groupBy {
            val state = it.getString("state")
            when {
                it.optBoolean("sent") || state !in known -> "other"
                state == "starting" -> "working"
                else -> state
            }
        }
        val waits = groups["waiting"].orEmpty()
        val failed = groups["failed"].orEmpty()
        val working = groups["working"].orEmpty()
        val done = groups["done"].orEmpty()
        val next = groups["next"].orEmpty()
        val stopped = groups["stopped"].orEmpty()
        val headline = when {
            waits.size == 1 -> "One waits for you"
            waits.isNotEmpty() -> "${waits.size} wait for you"
            failed.isNotEmpty() -> "${failed.size} failed"
            working.isNotEmpty() -> "${working.size} at work"
            done.isNotEmpty() -> "${done.size} done"
            else -> "PC agents"
        }
        val header = body.box(true)
        header.addView(ImageView(host).apply { setImageResource(R.drawable.voice) }, dp(36), dp(36))
        header.word(headline, 30, if (waits.isEmpty() && failed.isNotEmpty()) alert else ink, true, true).apply {
            isAccessibilityHeading = true; setPadding(dp(10), 0, 0, 0)
        }
        val counts = listOf(working.size to "at work", failed.size to "failed", next.size to "not started", done.size to "done", stopped.size to "stopped")
            .filter { it.first > 0 }.map { "${it.first} ${it.second}" }.filterNot { it == headline }
        if (counts.isNotEmpty()) body.word(counts.joinToString(", "), 16, quiet).setPadding(0, dp(8), 0, 0)
        if (message.isNotBlank()) body.word(message, 17, green).setPadding(0, dp(10), 0, 0)
        if (partial) body.word("Some agents couldn’t be checked.", 16, alert).setPadding(0, dp(10), 0, 0)
        if (all.isEmpty()) body.word("Start a chat on your PC. Open agents will appear here.", 18).setPadding(0, dp(20), 0, dp(20))
        body.addView(View(host), -1, dp(18))
        waits.forEachIndexed { i, row -> body.agent(row, i == 0, open) }
        if (failed.isNotEmpty() && waits.isNotEmpty()) {
            if (waits.size > 1) body.divider()
            body.word("${failed.size} failed", 23, alert, true).apply {
                isAccessibilityHeading = true; setPadding(0, dp(18), 0, dp(4))
            }
        }
        failed.forEach { body.agent(it, false, open) }
        fold("working", "${working.size} at work", working, open) { workingActions(this, working) }
        groups["other"]?.forEach { body.agent(it, false, open) }
        fold("next", "${next.size} not started", next, open)
        fold("done", "${done.size} done", done, open)
        fold("stopped", "${stopped.size} stopped", stopped, open)
    }

    private val known = setOf("waiting", "failed", "working", "starting", "next", "done", "stopped")
}
