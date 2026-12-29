package com.onlyterp.terppilot.hands

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.AccessibilityServiceInfo.FLAG_INCLUDE_NOT_IMPORTANT_VIEWS
import android.os.Build
import android.os.Bundle
import android.os.Looper
import android.os.SystemClock
import android.view.accessibility.AccessibilityNodeInfo as Node
import android.view.accessibility.AccessibilityNodeInfo.AccessibilityAction as Action
import com.onlyterp.terppilot.services.PhoneText
import terp.core.*

internal class Glass(
    private val hands: Hands,
    private val phone: Device,
    private val pictures: () -> Boolean,
    override val key: Int,
    override val pack: String,
    private var page: Page,
    private val numbers: Numbers,
) : Screen {
    private var tree: Tree? = null
    private var loaded = 0L
    private val own = pack == hands.packageName
    override val app get() = page.name
    override val title get() = page.title
    override val url get() = page.address
    override val isBrowser get() = page.browser
    override val closed get() = page.closed
    override fun closedLine(reason: String) = when (reason) {
        PhoneText.CHECK_WEB_PAGE.english -> Line(PhoneText.CHECK_WEB_PAGE)
        PhoneText.SHOW_ADDRESS.english -> Line(PhoneText.SHOW_ADDRESS)
        PhoneText.CHECK_ADDRESS.english -> Line(PhoneText.CHECK_ADDRESS)
        else -> super.closedLine(reason)
    }

    private fun checkOpen() {
        closed?.let { throw closedLine(it)?.let(::Trouble) ?: Trouble(it) }
    }

    override val partial get() = tree?.partial == true
    override var rows = emptyList<Row>()
        private set
    override val selection get() = tree?.selection
    override val tongue get() = AndroidWords.of(hands)
    override val dialog get() = if (tree?.dialog == true) rows.map { it.label }.filter { it.isNotBlank() } else null
    override fun focused() = tree?.targets?.firstOrNull { it.node.isFocused }?.row

    private fun front(): Front {
        if (Thread.currentThread().isInterrupted) throw Halt()
        return hands.front()?.takeIf { it.key == key && it.pack == pack }
            ?: throw Trouble(Line(PhoneText.WINDOW_GONE))
    }

    private fun clear() {
        tree = null
        rows = emptyList()
    }

    private fun checked(): Front {
        val front = front()
        val now = phone.page(front, app)
        if (now != page) {
            clear()
            page = now
            checkOpen()
            throw Trouble(Line(PhoneText.PAGE_CHANGED))
        }
        checkOpen()
        if (hands.locked) throw Trouble(Line(Line.Key.UNLOCK_FIRST))
        return front
    }

    override fun read() = load(false)
    override fun readAll() = load(true)

    private var route = false
    override fun readRoute() {
        route = pack == "com.google.android.apps.maps" && !isBrowser
        readAll()
    }

    // Maps may have hundreds of decorative views. For a route use Android's normal accessibility
    // hierarchy, including the final reread before a press. The flag belongs to the service, so
    // serialize reads and restore it even on interruption or when the window changes.
    private fun load(deep: Boolean) = synchronized(hands.treeLock) {
        val info = if (route && deep) hands.serviceInfo else null
        if (info == null || info.flags and FLAG_INCLUDE_NOT_IMPORTANT_VIEWS == 0) return@synchronized readTree(deep)
        val original = info.flags
        try {
            info.flags = original and FLAG_INCLUDE_NOT_IMPORTANT_VIEWS.inv()
            hands.serviceInfo = info
            readTree(deep)
        } finally {
            info.flags = original
            hands.serviceInfo = info
        }
    }

    private fun readTree(deep: Boolean) {
        clear()
        if (own) return
        if (deep && Build.VERSION.SDK_INT >= 33) hands.clearCache()
        val front = front()
        page = phone.page(front, app)
        if (closed != null) return
        val fresh = Tree(numbers, deep)
        fresh.read(front, page)?.let { reason ->
            page = page.copy(title = Closed.TITLE, address = "", closed = reason)
            return
        }
        checked()
        tree = fresh
        loaded = SystemClock.uptimeMillis()
        if (fresh.partial) {
            page = page.copy(title = Closed.TITLE, address = "")
            return
        }
        rows = fresh.targets.map { it.row }
    }

    private fun target(row: Row): Target = tree?.targets?.firstOrNull { it.row == row }
        ?: throw Trouble(Line(PhoneText.CONTROL_CHANGED))

    private fun prepare(unchanged: Boolean = true) {
        if (own) throw Trouble(Line(PhoneText.OWN_SETTINGS))
        if (Looper.myLooper() == Looper.getMainLooper()) throw Trouble(Line(PhoneText.WAIT_FOR_PHONE))
        val before = page
        val old = tree
        val seen = loaded
        readAll()
        checkOpen()
        if (partial || page != before) throw Trouble(Line(PhoneText.CHECK_WHOLE_WINDOW))
        if (unchanged && old != null) {
            // The Send button may be unchanged while the recipient or message has changed.
            val now = tree ?: throw Trouble(Line(PhoneText.CHECK_WINDOW))
            if (old.partial || old.dialog != now.dialog || old.secret != now.secret ||
                old.selection != now.selection || old.targets.size != now.targets.size ||
                old.targets.zip(now.targets).any { (a, b) ->
                    // A countdown on the page goes on between two looks.
                    a.node != b.node || !Countdown.same(a.row, b.row, SystemClock.uptimeMillis() - seen) || a.node.isFocused != b.node.isFocused || a.row.kind.holdsText &&
                        (a.node.value() != b.node.value() || a.node.textSelectionStart != b.node.textSelectionStart ||
                            a.node.textSelectionEnd != b.node.textSelectionEnd)
                }) throw Trouble(Line(PhoneText.WINDOW_CHANGED))
        }
    }

    private fun ready() {
        if (hands.locked) throw Trouble(Line(Line.Key.UNLOCK_FIRST))
        if (Thread.currentThread().isInterrupted) throw Halt()
    }

    private fun prepare(row: Row): Node {
        val old = target(row)
        prepare()
        val node = target(row).node
        if (old.node != node || !row.enabled) throw Trouble(Line(PhoneText.CONTROL_GONE))
        if (row.secret || node.hidden) throw Trouble(Line(PhoneText.PASSWORD_FIELDS))
        return node
    }

    override fun whole(row: Row): String {
        if (row.secret) return ""
        if (!row.kind.holdsText) return row.value
        checked()
        return target(row).node.value()
    }

    private fun pause(ms: Long) {
        try { Thread.sleep(ms) } catch (_: InterruptedException) { throw Halt() }
    }

    // Only a new window or a visible change counts. Events alone include our own overlay.
    private fun changed(wait: Long): Boolean {
        val before = rows
        val focus = focused()
        val original = page
        val end = SystemClock.uptimeMillis() + wait
        do {
            pause(50)
            try {
                val now = hands.front() ?: continue
                if (now.key != key || now.pack != pack) { clear(); return true }
                readAll()
                if (closed != null || partial) continue
                if (page != original || before != rows || focus != focused()) return true
            } catch (_: Trouble) {
                // Between windows. Do not repeat an action while the next one loads.
            }
        } while (SystemClock.uptimeMillis() < end)
        return false
    }

    /** A page that takes its time is no failed press. It goes on at the first change, so this waits only where nothing changes. */
    private fun confirm() {
        if (changed(3000)) return
        // Something new came up and can't be read, such as a web page inside another app: then that is said.
        throw Unsure(closed?.let(::closedLine) ?: Line(PhoneText.ACTION_UNSURE))
    }

    override fun press(row: Row) = press(row, false)
    override fun hold(row: Row) = press(row, true)

    private fun press(row: Row, long: Boolean) {
        val node = prepare(row)
        val action = if (long) Action.ACTION_LONG_CLICK else Action.ACTION_CLICK
        // The tree folds non-interactive descendants into their nearest pressable parent.
        val offers = node.actionList.contains(action) || if (long) node.isLongClickable else node.isClickable
        if (offers) {
            checked()
            val count = hands.changes
            ready()
            if (node.performAction(action.id)) return confirm()
            // Some apps refuse a click even after handling it.
            if (changed(350) || hands.changes != count)
                throw Unsure(Line(PhoneText.PRESS_CHANGED))
        } else if (!row.kind.pressable && !row.kind.holdsText && !row.holds) {
            throw Trouble(Line(PhoneText.NOT_BUTTON))
        }
        val box = row.box
        gesture(hands, box.x, box.y, box.x, box.y, duration(long)) {
            val current = prepare(row)
            if (node != current || rows.any { it.id != row.id && (it.kind.pressable || it.kind.holdsText) &&
                    it.box.area <= box.area && it.box.has(box.x, box.y) })
                throw Trouble(Line(PhoneText.BUTTON_BLOCKED))
            checked()
        }
        confirm()
    }

    override fun set(row: Row, value: String, add: Boolean) {
        if (row.kind == Kind.CHECKBOX || row.kind == Kind.RADIO) {
            val desired = switchedOn(value) ?: throw Trouble(Line(PhoneText.SWITCH_DIRECTION))
            if (row.selected != desired) press(row) else prepare(row)
            if (row(row.id)?.selected != desired) throw Unsure(Line(PhoneText.SWITCH_UNSURE))
            return
        }
        val node = prepare(row)
        if (!row.kind.holdsText) throw Trouble(Line(PhoneText.NO_TEXT))
        write(node, if (add) node.value() + value else value)
    }

    override fun type(text: String) {
        val field = focused() ?: throw Trouble(Line(PhoneText.TAP_BOX))
        val node = prepare(field)
        if (!node.isFocused || !field.kind.holdsText) throw Trouble(Line(PhoneText.TAP_BOX))
        val was = node.value()
        val a = node.textSelectionStart
        val b = node.textSelectionEnd
        if (a !in 0..was.length || b !in 0..was.length) throw Trouble(Line(PhoneText.CURSOR_MISSING))
        write(node, was.replaceRange(minOf(a, b), maxOf(a, b), text))
    }

    private fun write(node: Node, text: String) {
        if (node.value() == text) return
        val args = Bundle().apply { putCharSequence(Node.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, text) }
        checked()
        ready()
        val accepted = node.performAction(Node.ACTION_SET_TEXT, args)
        repeat(8) {
            pause(40)
            try {
                checked()
                if (node.refresh() && !node.hidden && Words.stands(node.value(), text)) {
                    readAll()
                    return
                }
            } catch (_: Trouble) { throw Unsure(Line(Line.Key.CHECK_WHAT_WRITTEN)) }
        }
        if (!accepted) throw Trouble(Line(PhoneText.WRITE_DENIED))
        throw Unsure(Line(Line.Key.CHECK_WHAT_WRITTEN))
    }

    override fun key(key: PhoneKey) {
        if (key == PhoneKey.ENTER) {
            val field = focused() ?: throw Trouble(Line(PhoneText.TAP_BOX))
            val node = prepare(field)
            if (!node.isFocused || !field.kind.holdsText || !node.actionList.contains(Action.ACTION_IME_ENTER))
                throw Trouble(Line(PhoneText.NO_ENTER))
            checked()
            ready()
            if (!node.performAction(Action.ACTION_IME_ENTER.id)) throw Unsure(Line(PhoneText.ENTER_UNSURE))
            return confirm()
        }
        if (own && key == PhoneKey.HOME) {
            // It touches nothing in this window. It only leaves it.
            front()
            ready()
            if (!hands.performGlobalAction(AccessibilityService.GLOBAL_ACTION_HOME)) throw Trouble(Line(PhoneText.KEY_DENIED))
            return confirm()
        }
        prepare()
        val action = when (key) {
            PhoneKey.HOME -> AccessibilityService.GLOBAL_ACTION_HOME
            PhoneKey.RECENTS -> AccessibilityService.GLOBAL_ACTION_RECENTS
            PhoneKey.NOTIFICATIONS -> AccessibilityService.GLOBAL_ACTION_NOTIFICATIONS
            PhoneKey.QUICK_SETTINGS -> AccessibilityService.GLOBAL_ACTION_QUICK_SETTINGS
            else -> AccessibilityService.GLOBAL_ACTION_BACK
        }
        val front = checked()
        if (key == PhoneKey.CLOSE_KEYBOARD && !front.keyboard) return
        ready()
        if (!hands.performGlobalAction(action)) throw Trouble(Line(PhoneText.KEY_DENIED))
        if (key == PhoneKey.CLOSE_KEYBOARD) {
            repeat(12) {
                pause(50)
                if (hands.front()?.let { it.key == this.key && !it.keyboard } == true) return
            }
            throw Unsure(Line(PhoneText.KEYBOARD_UNSURE))
        }
        confirm()
    }

    private fun lists() = tree?.targets.orEmpty().filter { it.node.isScrollable }

    override fun scroll(way: Way, row: Row?) {
        if (own) throw Trouble(Line(PhoneText.OWN_WINDOW))
        prepare()
        val about = { it: Target -> it.node.scrolls(it.row.box) }
        val list = if (row != null) target(row) else meant(lists(), way, about)
        if (list == null || !list.node.isScrollable) throw Trouble(Line(PhoneText.LIST_MISSING))
        val edge = way == Way.TOP || way == Way.BOTTOM
        repeat(if (edge) 30 else 1) {
            val same = tree?.targets?.firstOrNull { it.node == list.node } ?: throw Unsure(Line(PhoneText.LIST_LOST))
            val current = onward(lists(), same, way, about)?.node
            val action = current?.scrolls()?.action(way) ?: if (edge) return else throw Trouble(Line(PhoneText.SCROLL_DIRECTION))
            checked()
            ready()
            if (!current.performAction(action)) throw Trouble(Line(PhoneText.SCROLL_DENIED))
            confirm()
            if (edge) { pause(130); prepare(unchanged = false) }
        }
        if (edge) throw Unsure(Line(PhoneText.LIST_END_UNSURE))
    }

    override fun tap(x: Int, y: Int, long: Boolean) = swipe(x, y, x, y, duration(long))

    override fun swipe(fromX: Int, fromY: Int, toX: Int, toY: Int, ms: Long) {
        if (own) throw Trouble(Line(PhoneText.OWN_WINDOW))
        val before = rows
        gesture(hands, fromX, fromY, toX, toY, ms) {
            prepare()
            if (rows != before || tree?.secret != false) throw Trouble(Line(PhoneText.CHECK_SPOT))
            checked()
        }
        confirm()
    }

    override suspend fun picture(keep: Boolean): ByteArray? {
        if (own || !keep && !pictures() || hands.locked || closed != null) return null
        return capture(hands, key) {
            val previous = page
            readAll()
            if (!keep && !pictures() || page != previous || closed != null || partial || tree?.secret != false) null else checked()
        }
    }
}
