@file:Suppress("DEPRECATION")

package com.onlyterp.terppilot.hands

import android.graphics.Rect
import android.os.Build
import android.os.SystemClock
import android.text.InputType
import android.text.Spanned
import android.text.style.URLSpan
import android.view.accessibility.AccessibilityNodeInfo as Node
import com.onlyterp.terppilot.services.PhoneText
import androidx.annotation.RequiresApi
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.asExecutor
import terp.core.*
import java.util.concurrent.CompletableFuture
import java.util.concurrent.ExecutionException
import java.util.concurrent.TimeUnit
import java.util.concurrent.TimeoutException

internal val Node.hidden: Boolean get() {
    if (isPassword) return true
    val variation = inputType and InputType.TYPE_MASK_VARIATION
    return when (inputType and InputType.TYPE_MASK_CLASS) {
        InputType.TYPE_CLASS_NUMBER -> variation == InputType.TYPE_NUMBER_VARIATION_PASSWORD
        InputType.TYPE_CLASS_TEXT -> variation == InputType.TYPE_TEXT_VARIATION_PASSWORD ||
            variation == InputType.TYPE_TEXT_VARIATION_WEB_PASSWORD || variation == InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
        else -> false
    }
}

internal fun Node.value() = if (hidden || isShowingHintText) "" else text?.toString().orEmpty().let { all -> glued().let { if (it.isEmpty()) all else all.dropLast(it.length + 2) } }

/** Google's Contacts says “Mira, First name” twice for a box with “Mira” in it. What it is called there, or nothing. */
private fun Node.glued(): String {
    if (!isEditable || packageName?.toString() != "com.google.android.contacts") return ""
    val all = text?.toString().orEmpty()
    return if (contentDescription?.toString() == all) all.substringAfterLast(", ", "") else ""
}

internal class Numbers {
    private val ids = mutableMapOf<Pair<Int, Int>, Int>()
    private var next = 1

    @Synchronized fun id(node: Node, occurrence: Int): Int {
        if (ids.size > 16000) ids.clear()
        return ids.getOrPut(node.hashCode() to occurrence) { next++ }
    }
}

private fun Node.kind(web: Boolean, link: Boolean): Kind {
    val role = className?.toString().orEmpty().substringAfterLast('.')
    return when {
        hidden || isEditable || role.endsWith("EditText") -> if (isMultiLine) Kind.AREA else Kind.FIELD
        role.contains("RadioButton") -> Kind.RADIO
        role.contains("Tab") && !role.contains("Table") && isClickable -> Kind.TAB
        isCheckable || role.endsWith("Switch") || role.endsWith("CheckBox") -> Kind.CHECKBOX
        role.endsWith("SeekBar") -> Kind.SLIDER
        role.endsWith("ProgressBar") -> Kind.PROGRESS
        role.endsWith("Spinner") -> Kind.POPUP
        role.contains("MenuItem") -> Kind.MENU
        role.endsWith("Button") -> Kind.BUTTON
        link || web && isClickable && role.endsWith("TextView") -> Kind.LINK
        isClickable || isLongClickable -> if (childCount > 0) Kind.ROW else Kind.BUTTON
        isScrollable -> Kind.OTHER
        role.endsWith("ImageView") -> Kind.IMAGE
        else -> Kind.TEXT
    }
}

private fun CharSequence?.words() = this?.toString().orEmpty().flat

internal data class Target(val row: Row, val node: Node)

private const val BATCH = 6
private val lookups = Dispatchers.IO.limitedParallelism(BATCH).asExecutor()

// A Binder call already in progress may finish late. Its result is discarded.
internal fun awaitSiblings(batch: Array<out CompletableFuture<*>>, remaining: () -> Long): Boolean {
    val all = CompletableFuture.allOf(*batch)
    try {
        while (true) {
            if (Thread.currentThread().isInterrupted) throw Halt()
            val left = remaining()
            if (left <= 0) return false
            try {
                all.get(minOf(left, 50L), TimeUnit.MILLISECONDS)
                return remaining() > 0
            } catch (_: TimeoutException) {
                // Recheck the service and deadline between waits.
            }
        }
    } catch (_: InterruptedException) {
        Thread.currentThread().interrupt()
        throw Halt()
    } catch (_: ExecutionException) {
        return false
    } finally {
        batch.forEach { if (!it.isDone) it.cancel(false) }
    }
}

// Beyond Android's prefetch limit each sibling can cost a separate round trip.
@RequiresApi(33)
private fun Node.siblings(first: Int, count: Int, end: Long): List<Node?>? {
    val owner = Hands.live ?: throw Halt()
    val reader = Thread.currentThread()
    val batch = Array(count) { offset ->
        CompletableFuture.supplyAsync({
            if (reader.isInterrupted || Hands.live !== owner || SystemClock.uptimeMillis() >= end) null
            else getChild(first + offset, 0)
        }, lookups)
    }
    val ready = awaitSiblings(batch) {
        if (Hands.live !== owner) throw Halt()
        end - SystemClock.uptimeMillis()
    }
    return if (ready) batch.map { it.join() } else null
}

// Every child counts at least once, so the limit would stop the read before the last one.
internal fun tooMany(children: Int, seen: Int, limit: Int) = children > limit - seen

internal class Tree(private val numbers: Numbers, private val deep: Boolean, private val clock: () -> Long = SystemClock::uptimeMillis) {
    private val limit = if (deep) 5000 else 1000
    private val began = clock()
    private var end = began + if (deep) 2400 else 95
    private val children = mutableMapOf<Node, MutableList<Node>>()
    private var sawAddress = false
    private val used = mutableMapOf<Int, Int>()
    private val found = mutableListOf<Target>()
    val targets: List<Target> get() = found
    var partial = false
        private set
    var dialog = false
        private set
    var secret = false
        private set
    var selection: String? = null
        private set

    fun read(front: Front, page: Page): String? {
        val all = front.all.map { it.pane() }
        val here = all.first { it.id == front.key }
        return read(front.root, here, all, front.bounds.box(), front.dialog, page)
    }

    /** [part]: how much of the window is on the display. [over]: it lies over another window, as a dialog does. */
    internal fun read(root: Node, here: Pane, all: List<Pane>, part: Box, over: Boolean, page: Page): String? {
        dialog = over
        val wide = clear(here, all, false).inside(part) ?: Box.NONE
        val bounds = clear(here, all, true).inside(part) ?: Box.NONE
        try {
            // Do not collect even native labels until the whole window is accounted for.
            if (!inspect(root, page, false, 0) || page.browser && !sawAddress && !partial)
                return PhoneText.CHECK_WEB_PAGE.english
            if (!partial) {
                walk(root, bounds, false)
                // The approval rules need every word of a dialog, and only the walk may have shown that it is one.
                if (dialog && bounds != wide) {
                    found.clear()
                    used.clear()
                    walk(root, wide, false)
                }
                found.sortWith(compareBy<Target> { it.row.box.top }.thenBy { it.row.box.left })
            }
            return null
        } finally { children.clear() }
    }

    private fun exhausted(): Boolean {
        if (Thread.currentThread().isInterrupted) throw Halt()
        if (children.size >= limit || clock() >= end) {
            partial = true
            return true
        }
        return false
    }

    private fun inspect(node: Node, page: Page, inPage: Boolean, depth: Int): Boolean {
        if (depth > 60 || node in children) { partial = true; return true }
        val web = inPage || node.className?.toString().orEmpty().contains("WebView", ignoreCase = true)
        if (web && (!page.browser || page.address.isBlank())) return false
        if (node.addressBar && node.isVisibleToUser) {
            if (web || !page.browser || sawAddress || node.address() != page.address) return false
            sawAddress = true
        }
        val group = mutableListOf<Node>()
        children[node] = group
        if (node.hidden) { secret = true; return true }
        if (tooMany(node.childCount, children.size, limit)) { partial = true; return true }
        if (!deep && node.childCount > 50) end = began + 750
        var siblings = emptyList<Node?>().iterator()
        for (i in 0 until node.childCount) {
            if (exhausted()) break
            // Siblings only. Descendant prefetch could cross an unidentified WebView.
            val child = when {
                Build.VERSION.SDK_INT < 33 -> node.getChild(i)
                i == 0 && node.childCount > 1 ->
                    node.getChild(i, Node.FLAG_PREFETCH_SIBLINGS or Node.FLAG_PREFETCH_UNINTERRUPTIBLE)
                i < Node.MAX_NUMBER_OF_PREFETCHED_NODES -> node.getChild(i, 0)
                else -> {
                    if (!siblings.hasNext()) {
                        val count = minOf(BATCH, node.childCount - i, limit - children.size)
                        val next = node.siblings(i, count, end)
                        if (next == null) { partial = true; return true }
                        siblings = next.iterator()
                    }
                    siblings.next()
                }
            }
            if (child == null) { partial = true; continue }
            if (!inspect(child, page, web, depth + 1)) return false
            group.add(child)
        }
        return true
    }

    private fun Node.label(): String {
        val label = labeledBy ?: return ""
        if (label !in children || label.addressBar || label.hidden || !label.isVisibleToUser) return ""
        return label.value().flat.ifEmpty { label.contentDescription.words() }
    }

    /** Many newer apps write the name of a box inside it. Where it only stands while the box is empty, it is gone later, so it is a hint and no name. */
    private fun Node.inside(): String {
        if (!isEditable || hidden) return ""
        val value = value()
        return children[this].orEmpty().filter { it.className?.toString().orEmpty().endsWith("TextView") && !it.isEditable && !it.hidden && !it.isClickable && it.isVisibleToUser }
            .map { it.text.words() }.filter { it.isNotEmpty() && it != value }.distinct().take(2).joinToString(", ")
    }

    private fun walk(node: Node, clip: Box, inPage: Boolean) {
        if (Thread.currentThread().isInterrupted) throw Halt()
        // The checked address already appears once in the page header.
        if (node.addressBar) return
        val box = Rect().also(node::getBoundsInScreen).box().inside(clip)
        val visible = node.isVisibleToUser && box != null
        val hidden = node.hidden
        if (hidden) secret = true
        val role = node.className?.toString().orEmpty()
        val web = inPage || role.contains("WebView", ignoreCase = true)
        val code = node.viewIdResourceName?.substringAfterLast('/').orEmpty()
        if (role.contains("Dialog") || role.contains("PopupWindow") || code == "design_bottom_sheet" ||
            code == "parentPanel" || code == "alertTitle") dialog = true

        val start = found.size
        // Some containers have no bounds or visibility of their own.
        if (!hidden && !node.isEditable) {
            val childClip = if (box != null && visible && (node.isScrollable || role.endsWith("WebView"))) box else clip
            for (child in children[node].orEmpty()) walk(child, childClip, web)
        }
        if (!visible || box == null) return
        val text = if (hidden || node.isShowingHintText) null else node.text
        val link = (text as? Spanned)?.getSpans(0, text.length, URLSpan::class.java)?.singleOrNull()?.url.orEmpty()
        var kind = node.kind(web, link.isNotEmpty())
        val shown = if (hidden) "" else node.hintText.words()
        val hint = shown.ifEmpty { if (web) "" else node.inside() }
        val description = if (hidden) "" else node.glued().ifEmpty { node.contentDescription.words() }
        val labels = linkedSetOf<String>()
        if (kind.holdsText) {
            if (!hidden) labels.add(node.label())
        } else labels.add(text.words())
        labels.add(description)
        if (kind.pressable && !node.isScrollable) {
            // A row owns the words of its contents, never a nested button or field.
            val children = found.listIterator(start)
            while (children.hasNext()) {
                val child = children.next().row
                if (child.kind == Kind.TEXT || child.kind == Kind.IMAGE) {
                    labels.add(child.label)
                    // The bar at the bottom of most apps does not say that its buttons are tabs. The names inside them do.
                    if (kind == Kind.ROW && child.code.startsWith("navigation_bar_item_")) kind = Kind.TAB
                    children.remove()
                }
            }
        }
        labels.remove("")
        val label = labels.joinToString(", ").ifEmpty { shown }
        if (label.isEmpty() && (kind == Kind.TEXT || kind == Kind.IMAGE)) return
        if (kind == Kind.TEXT && found.subList(start, found.size).any { it.row.label == label }) return
        val value = when {
            hidden -> ""
            kind.holdsText -> node.value().cut(4096)
            kind == Kind.SLIDER || kind == Kind.PROGRESS -> node.rangeInfo?.current?.toString().orEmpty()
            else -> node.stateDescription.words().takeUnless { it == label }.orEmpty()
        }
        if (node.isFocused && text != null) {
            val a = node.textSelectionStart
            val b = node.textSelectionEnd
            if (a in 0..text.length && b in 0..text.length && a != b)
                selection = text.subSequence(minOf(a, b), maxOf(a, b)).toString()
        }
        val selected = when {
            node.isCheckable -> node.isChecked
            node.isSelected || kind == Kind.TAB -> node.isSelected
            else -> null
        }
        val id = numbers.id(node, used.merge(node.hashCode(), 1, Int::plus)!!)
        val row = Row(id, kind, label, value, hint, selected, node.isEnabled, box, link, web, code, hidden, node.isLongClickable)
        found.add(Target(row, node))
    }
}
