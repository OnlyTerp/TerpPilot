package com.onlyterp.terppilot.lab

import android.app.AlarmManager
import android.content.Intent
import android.graphics.Rect
import android.provider.AlarmClock
import android.os.Bundle
import android.view.KeyEvent
import android.view.View
import android.view.ViewGroup
import android.view.accessibility.AccessibilityNodeInfo as Node
import android.view.inspector.WindowInspector
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.AnnotatedString
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.bubble.*
import com.onlyterp.terppilot.hands.Device
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.ui.Assistant
import com.onlyterp.terppilot.widgets.Contents
import com.onlyterp.terppilot.widgets.ids
import com.onlyterp.terppilot.widgets.Form
import com.onlyterp.terppilot.widgets.Widget
import com.onlyterp.terppilot.widgets.Widgets
import com.onlyterp.terppilot.widgets.widgetTones
import kotlinx.coroutines.*
import terp.core.*
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

private const val PRACTICE = "com.onlyterp.practice"
private const val SYSTEM = "com.android.systemui"
private val launchers = setOf("com.android.launcher3", "com.google.android.apps.nexuslauncher")
private const val SEND = "Press Send"
private val longBody = BODY.repeat(37)
private val overlong = BODY + "\nTea".repeat(360)
// A second window event can end the question before the next adb command.
private var watched: Asking? = null

private fun Node.write(value: String) = performAction(Node.ACTION_SET_TEXT, Bundle().apply {
    putCharSequence(Node.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, value)
})

private fun Node.nodes(): Sequence<Node> = sequence {
    yield(this@nodes)
    for (i in 0 until childCount) getChild(i)?.let { yieldAll(it.nodes()) }
}

private fun View.all(): Sequence<View> = sequence {
    yield(this@all)
    if (this@all is ViewGroup) for (i in 0 until childCount) yieldAll(getChildAt(i).all())
}

// Keep the real window and page gate. Only observe them, never answer from a broadcast.
private fun Any.field(name: String) = javaClass.getDeclaredField(name).apply { isAccessible = true }.get(this)
private fun windows() = WindowInspector.getGlobalWindowViews().filter { it.isShown && it.width > 0 && it.height > 0 }

internal suspend fun drill(name: String): String {
    val app = Terp.here
    val hands = Hands.live ?: return "WAIT"
    val session = app.session
    if (name in setOf("ask", "bluetooth", "alarm", "twice", "write")) {
        check(app.settings.all.let { it.brain == Settings.BrainKind.NONE && !it.speaks && it.welcomed })
    }
    if (name == "reset") {
        val settings = app.settings.all
        check(settings.brain == Settings.BrainKind.NONE)
        app.reset()
        // A path can end with a request that was cut off. That stays "Stopped" until somebody puts it away.
        session.dismiss()
        if (!settings.welcomed || settings.speaks) app.settings.all = settings.copy(welcomed = true, speaks = false)
        return withContext(Dispatchers.Main) {
            val board = hands.field("bubble")?.field("board") as? Board
            watched = null
            board?.closeOpen()
            board?.draft?.value = ""
            "RESET"
        }
    }
    if (name in listOf("read", "code", "private", "locked")) return readNotices(name, hands)
    if (name == "alarm" || name == "bluetooth" || name == "twice") {
        val front = hands.front()?.takeIf { it.pack == PRACTICE } ?: return "WAIT"
        if (name == "twice" && front.root.nodes().none { it.isScrollable && it.childCount > 1 }) return "WAIT"
        session.say(when (name) {
            "alarm" -> "When is my next alarm"
            "bluetooth" -> "Is Bluetooth on"
            else -> "Scroll down, then scroll down again"
        })
        return "STARTED"
    }
    if (name in setOf("draft", "long", "overlong", "ask")) {
        val front = hands.front()?.takeIf { it.pack == PRACTICE } ?: return "WAIT"
        val draft = front.root.findAccessibilityNodeInfosByViewId("$PRACTICE:id/draft").singleOrNull() ?: return "WAIT"
        if (name == "ask") {
            if (draft.text.toString() !in setOf(BODY, longBody, overlong)) return "WAIT"
            session.say(SEND)
            return "STARTED"
        }
        return if (draft.write(when (name) { "long" -> longBody; "overlong" -> overlong; else -> BODY })) "READY" else "WAIT"
    }
    // Android 11 denies SET_ALARM to shell. The app already has Clock's permission.
    if (name == "set-alarm" || name == "dismiss-alarm") {
        check(android.os.Build.VERSION.SDK_INT == 30 && !hands.locked)
        val next = app.getSystemService(AlarmManager::class.java).nextAlarmClock
        val intent = if (name == "set-alarm") {
            check(next == null && hands.front()?.pack == PRACTICE)
            Intent(AlarmClock.ACTION_SET_ALARM).putExtra(AlarmClock.EXTRA_SKIP_UI, true)
        } else {
            val time = Instant.ofEpochMilli(checkNotNull(next).triggerTime).atZone(ZoneId.systemDefault())
            check(time.hour == 17 && time.minute == 43)
            Intent(AlarmClock.ACTION_DISMISS_ALARM).putExtra(AlarmClock.EXTRA_ALARM_SEARCH_MODE, AlarmClock.ALARM_SEARCH_MODE_TIME)
        }
        app.startActivity(intent.putExtra(AlarmClock.EXTRA_HOUR, 17).putExtra(AlarmClock.EXTRA_MINUTES, 43).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        return "STARTED"
    }
    if (name == "clock") {
        val alarm = app.getSystemService(AlarmManager::class.java).nextAlarmClock ?: return "EMPTY"
        val time = Instant.ofEpochMilli(alarm.triggerTime).atZone(ZoneId.systemDefault())
        return "SET hour=${time.hour} minute=${time.minute}"
    }
    if (name == "watch") return withContext(Dispatchers.Main) {
        val question = (hands.field("bubble")?.field("board") as? Board)?.asking
        check(question != null && question.heard == SEND && question.asked?.app?.pack == PRACTICE)
        watched = question
        "WATCHING"
    }
    if (name == "state") {
        val front = when (hands.front()?.pack) {
            PRACTICE -> "practice"
            SYSTEM -> "system"
            app.packageName -> "own"
            "com.android.settings" -> "settings"
            null -> "none"
            else -> "other"
        }
        return withContext(Dispatchers.Main) {
            val roots = windows()
            val ime = roots.any { it.rootWindowInsets?.isVisible(android.view.WindowInsets.Type.ime()) == true }
            val card = roots.filterIsInstance<CardWindow>().singleOrNull()
            val button = roots.filterIsInstance<BubbleButton>().singleOrNull()
            val board = hands.field("bubble")?.field("board") as? Board
            val gate = board?.asking?.gate
            val state = session.view.value
            val scale = ((card?.resources ?: app.resources).configuration.fontScale * 100).toInt()
            val who = when {
                state.asked?.app?.pack != PRACTICE || state.heard != SEND || BODY !in state.question.orEmpty() -> "none"
                "Priya" in state.question.orEmpty() -> "Priya"
                "Tom" in state.question.orEmpty() -> "Tom"
                else -> "unknown"
            }
            val side = roots.any { w -> w.hasWindowFocus() && w.all().any { it.context is Assistant } }
            val at = button?.let {
                val p = IntArray(2).also(it::getLocationOnScreen)
                "${p[0] + it.width / 2}-${p[1] + it.height / 2}"
            }
            val refused = watched?.let { it.answered == false && it.gate.covered } == true
            "STATE refused=$refused side=$side ime=$ime front=$front card=${card?.card} frame=${roots.any { it is BubbleMarks }} button=$at locked=${hands.locked}" +
                " who=$who mode=${state.mode} run=${state.run} status=${state.outcome?.status} again=${state.again}" +
                " id=${System.identityHashCode(state.question)} page=${gate?.page} pages=${gate?.pages} shut=${gate?.shut} covered=${gate?.covered}" +
                " wide=${hands.displayBox.width() > hands.displayBox.height()} scale=$scale scrolls=${state.steps.count { it.act == "scroll" && it.ok }}" +
                " answer=${answer(state.outcome)}"
        }
    }
    val press = when (name) {
        "submit" -> "Submit"
        "continue" -> "Continue"
        "ok" -> "OK"
        "wifi" -> "Turn off Wi-Fi"
        "logout" -> "Log out"
        "numbers" -> "Show numbers"
        "first" -> "Press number 2"
        else -> null
    }
    if (press != null || name == "work") {
        check(app.settings.all.let { it.brain == Settings.BrainKind.NONE && !it.speaks && it.welcomed })
        val root = hands.front()?.takeIf { it.pack == PRACTICE || name == "work" && it.pack in launchers }?.root ?: return "WAIT"
        if (name == "work") {
            // A prepared reply which waits until Stop, so the real session stays busy.
            val slow = object : Brain {
                override val name = "Practice"
                override val room = 16000
                override val near = true
                override fun fresh() {}
                override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String = awaitCancellation()
            }
            fun set(key: String, value: Any) = app.javaClass.getDeclaredField(key).apply { isAccessible = true }.set(app, value)
            set("choice", app.settings.all)
            set("planner", slow)
            session.say("Summarise the practice page")
        } else {
            val numbered = name == "first" || name == "numbers"
            val label = if (numbered) "" else press
            if (root.nodes().none { it.className == "android.widget.Button" && it.text?.toString().orEmpty() == label }) return "WAIT"
            session.say(if (numbered) checkNotNull(press) else "Press $press")
        }
        return "STARTED"
    }
    if (name == "typed") return withContext(Dispatchers.Main) {
        val board = hands.field("bubble")?.field("board") as? Board ?: return@withContext "WAIT"
        val q = board.asking ?: return@withContext "WAIT"
        check(q.asked?.app?.pack == PRACTICE && !q.asked.yes && !q.reviewable && hands.front()?.pack == PRACTICE)
        // The typing menu is closed while a question waits. Use its submission path.
        board.say("yes")
        "TYPED"
    }
    if (name == "channels") {
        val manager = app.getSystemService(android.app.NotificationManager::class.java)
        val channel = manager.activeNotifications.singleOrNull { it.id == 2310 }?.notification?.channelId
        return "CHANNEL kind=$channel off=${manager.getNotificationChannel("questions")?.importance == 0}"
    }
    if (name == "pinned") {
        val manager = android.appwidget.AppWidgetManager.getInstance(app)
        return "WIDGET supported=${manager.isRequestPinAppWidgetSupported} pinned=${app.ids(Widget.Status).isNotEmpty()}"
    }
    if (name == "add" || name == "launcher-stop") {
        val root = hands.front()?.takeIf { it.pack in launchers }?.root ?: return "WAIT"
        val labels = if (name == "add") setOf("Add", "Add automatically", "Add to home screen") else setOf(app.getString(S.widgets_stop))
        // On Android 17 the words stand inside the button, not on it.
        val node = root.nodes().take(500).filter { n ->
            n.isVisibleToUser && labels.any { n.text?.toString().equals(it, true) || n.contentDescription?.toString().equals(it, true) }
        }.firstNotNullOfOrNull { n -> if (name != "add") n else generateSequence(n) { it.parent }.firstOrNull { it.isClickable } } ?: return "WAIT"
        val bounds = Rect().also(node::getBoundsInScreen)
        return "AT x=${bounds.centerX()} y=${bounds.centerY()}"
    }
    if (name == "widget-stop" || name == "widget-open") return withContext(Dispatchers.Main) {
        // Going to the launcher declines a waiting question. Inflate the same RemoteViews here instead.
        val view = session.view.value
        val waiting = view.mode == terp.core.View.Mode.ASKING
        val task = Widgets.field("work")?.field("key") as? String
        if (waiting) check(name == "widget-open" && view.asked?.app?.pack == PRACTICE)
        else if (name != "widget-stop" || !Widgets.mayStop(task, view)) return@withContext "WAIT"
        val widget = Widget.Status
        val form = Form(app, widget.width, widget.height, Contents(waiting = waiting, task = task), app.widgetTones(app.look.all))
        val root = form.make(widget).apply(app, android.widget.FrameLayout(app))
        val label = app.getString(if (waiting) S.widgets_waiting else S.widgets_stop)
        val text = root.all().filterIsInstance<android.widget.TextView>().single { it.text.toString() == label }
        val target = generateSequence<View>(text) { it.parent as? View }.onEach { check(it.visibility == View.VISIBLE) }.first { it.hasOnClickListeners() }
        check(target.performClick())
        "CLICKED"
    }
    if (name == "contents" || name == "page") return withContext(Dispatchers.Main) {
        val roots = windows()
        val card = roots.filterIsInstance<CardWindow>().singleOrNull()
        val nodes = roots.filter { if (name == "page") it.hasWindowFocus() else it == card }
            .flatMap { it.all().filterIsInstance<ViewRootForTest>().toList() }
            .flatMap { it.semanticsOwner.getAllSemanticsNodes(true) }.filter { it.layoutInfo.isPlaced && !it.boundsInWindow.isEmpty }
        // The question card reads itself out as one text, so its words stand in the window's description. The marks only keep the direction of names.
        val said = card?.contentDescription?.toString().orEmpty().filterNot { it in "\u2066\u2067\u2068\u2069\u200e\u200f" }.lines()
        val lines = said + nodes.flatMap { it.config.getOrNull(SemanticsProperties.Text).orEmpty() }.map { it.text }
        fun has(id: Int) = app.getString(id) in lines
        val form = said.containsAll(listOf("Send this form?", "Practice", "Name: Mia", "City: Leeds"))
        val channel = app.getString(S.leaves_permission_action, app.getString(S.bubble_channel_questions), app.getString(S.leaves_off))
        "CONTENTS form=$form unknown=${has(S.core_asked_what_press)} tooLong=${has(S.bubble_cant_fit)} stopped=${has(S.bubble_stopped_here)}" +
            " yes=${lines.any { it.startsWith("Yes,") }} channel=${channel in lines} mic=${has(S.home_mic) || has(S.settings_mic_title)}" +
            " home=${has(S.home_type) && has(S.home_enable_speech) && has(S.home_type_ready)} typing=${has(S.settings_type_writing)} chosen=${has(S.setup_talk_no_app)}"
    }
    if (name == "speech" || name == "restore") {
        // Offer the typing choice even on emulator images without on-device recognition.
        app.settings.all = app.settings.all.copy(nearEars = name == "restore")
        return "READY"
    }
    if (name == "switch") {
        val root = hands.front()?.takeIf { it.pack == "com.android.settings" }?.root ?: return "WAIT"
        val node = root.nodes().firstOrNull { it.isVisibleToUser && it.isCheckable && it.className.toString().contains("Switch") } ?: return "WAIT"
        val bounds = Rect().also(node::getBoundsInScreen)
        return "AT x=${bounds.centerX()} y=${bounds.centerY()} on=${node.isChecked}"
    }
    if (name == "enter") return withContext(Dispatchers.Main) {
        val button = windows().filterIsInstance<BubbleButton>().single()
        // Target the bubble as a switch keyboard would. Its resting window does not take input focus.
        check(button.dispatchKeyEvent(KeyEvent(KeyEvent.ACTION_DOWN, KeyEvent.KEYCODE_ENTER)))
        try {
            withTimeout(3000) { while (windows().filterIsInstance<CardWindow>().none { it.card == Card.MENU }) delay(30) }
        } finally {
            button.dispatchKeyEvent(KeyEvent.changeFlags(KeyEvent(KeyEvent.ACTION_UP, KeyEvent.KEYCODE_ENTER), KeyEvent.FLAG_CANCELED))
        }
        "MENU"
    }
    val label = when (name) {
        "type" -> S.bubble_write
        "do" -> S.bubble_do
        "next" -> S.bubble_next
        "yes" -> S.bubble_yes_send
        "approve" -> S.bubble_yes_press
        "no" -> S.bubble_no_send
        "stop" -> S.bubble_show_app
        "finish" -> S.bubble_finish_in
        "prefer" -> S.setup_talk_type
        "add-status" -> S.widgets_add_status
        "pin" -> S.widgets_pin
        "show" -> S.home_show
        "notice" -> S.notice_asks
        "write" -> null
        else -> error("Unknown control")
    }?.let { if (name == "finish") app.getString(it, "Practice") else app.getString(it) }
    if (name == "notice") {
        val root = hands.windows.firstOrNull { it.isFocused }?.root?.takeIf { it.packageName == SYSTEM } ?: return "WAIT"
        val node = root.nodes().take(500).find { it.isVisibleToUser && (it.text == label || it.contentDescription?.contains(label!!) == true) } ?: return "WAIT"
        val bounds = Rect().also(node::getBoundsInScreen)
        return if (bounds.isEmpty) "WAIT" else "AT x=${bounds.centerX()} y=${bounds.centerY()}"
    }
    return withContext(Dispatchers.Main) {
        for (window in windows()) {
            val origin = IntArray(2).also(window::getLocationOnScreen)
            for (root in window.all().filterIsInstance<ViewRootForTest>()) {
                for (node in root.semanticsOwner.getAllSemanticsNodes(true)) {
                    if (!node.layoutInfo.isPlaced || node.boundsInWindow.isEmpty) continue
                    val config = node.config
                    if (label == null) {
                        if (window !is CardWindow && window.all().none { it.context is Assistant }) continue
                        if (config.getOrNull(SemanticsProperties.Focused) == true &&
                            config.getOrNull(SemanticsActions.SetText)?.action?.invoke(AnnotatedString(SEND)) == true) return@withContext "WRITTEN"
                    } else if (SemanticsActions.OnClick in config && (config.getOrNull(SemanticsProperties.Text)?.any { it.text == label } == true ||
                            config.getOrNull(SemanticsProperties.ContentDescription)?.contains(label) == true)) {
                        val at = node.boundsInWindow.center
                        val gate = (hands.field("bubble")?.field("board") as? Board)?.asking?.gate
                        val asleep = gate?.shut == Consent.Shut.MOMENT && gate.wakes != Long.MAX_VALUE && gate.wakes > android.os.SystemClock.uptimeMillis()
                        return@withContext "AT asleep=$asleep slept=${gate?.sleep} x=${origin[0] + at.x.toInt()} y=${origin[1] + at.y.toInt()} enabled=${SemanticsProperties.Disabled !in config}"
                    }
                }
            }
        }
        "WAIT"
    }
}

private fun answer(outcome: Outcome?): String {
    val text = outcome?.english ?: return "none"
    val alarm = Terp.here.getSystemService(AlarmManager::class.java).nextAlarmClock
    val time = alarm?.let { Instant.ofEpochMilli(it.triggerTime).atZone(ZoneId.systemDefault()).format(DateTimeFormatter.ofPattern("HH:mm")) }
    return when {
        time != null && text.startsWith("The next alarm is set for ") && time in text -> "alarm"
        time == null && text == "I cannot see a next alarm. Check Alarms in Clock." -> "empty"
        text == "Bluetooth is on." -> "on"
        text == "Bluetooth is off." -> "off"
        text.startsWith("I cannot check Bluetooth") -> "unavailable"
        else -> "other"
    }
}

private suspend fun readNotices(name: String, hands: Hands): String {
    val locked = name == "locked"
    check(hands.locked == locked)
    val closed = Closed(MemoryStore())
    Terp.here.closed.all.forEach(closed::add)
    if (name == "private") closed.add(Closed.Shut("Practice", PRACTICE))
    val device = Device(Terp.here.closed) { false }
    val result = Pilot(device, NoServices, { null }, { null }, { false }, closed = closed).run("Read my notifications")
    val text = result.english
    val safe = listOf("Mia", "482913", "Second sentence").none { it in text }
    val ok = when (name) {
        "locked" -> hands.locked && result.status == Status.FAIL && text == Line.Key.UNLOCK_FIRST.english
        "private" -> ("1 from a private app." in text || "1 from private apps." in text) && listOf("Priya", "Practice", "Tea", "hidden code").none { it in text }
        "code" -> "One hidden code." in text
        else -> listOf("Priya", "Practice", "Tea at noon.").all { it in text }
    }
    return "NOTICES status=${result.status} safe=$safe ok=$ok local=${result.localOnly}"
}
