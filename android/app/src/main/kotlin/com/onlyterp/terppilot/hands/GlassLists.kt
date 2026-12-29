package com.onlyterp.terppilot.hands

import android.view.accessibility.AccessibilityNodeInfo as Node
import terp.core.Box
import terp.core.Way

private const val UP = android.R.id.accessibilityActionScrollUp
private const val DOWN = android.R.id.accessibilityActionScrollDown
private const val LEFT = android.R.id.accessibilityActionScrollLeft
private const val RIGHT = android.R.id.accessibilityActionScrollRight
private const val PAGE_UP = android.R.id.accessibilityActionPageUp
private const val PAGE_DOWN = android.R.id.accessibilityActionPageDown
private const val PAGE_LEFT = android.R.id.accessibilityActionPageLeft
private const val PAGE_RIGHT = android.R.id.accessibilityActionPageRight

private val upright = setOf(UP, DOWN, PAGE_UP, PAGE_DOWN)
private val sideways = setOf(LEFT, RIGHT, PAGE_LEFT, PAGE_RIGHT)

/** Something that scrolls: what it offers, what it is and where. */
internal class Scrolls(val offers: Set<Int>, val role: String, val box: Box) {
    val goesAcross get() = offers.any { it in sideways } || turnsPages
    // An app drawer in pages offers only that. Other pages say what they are.
    val turnsPages: Boolean get() = offers.none { it in upright } &&
        (offers.any { it in sideways } || role.contains("ViewPager") || role.contains("HorizontalScrollView"))
    val goesDown get() = offers.any { it in upright } && offers.none { it in sideways }
}

internal fun Node.scrolls(box: Box = Box.NONE) = Scrolls(actionList.map { it.id }.toSet(), className?.toString().orEmpty(), box)

internal fun Scrolls.action(way: Way): Int? {
    val order = when (way) {
        Way.DOWN, Way.BOTTOM -> listOf(DOWN, PAGE_DOWN, Node.ACTION_SCROLL_FORWARD)
        Way.UP, Way.TOP -> listOf(UP, PAGE_UP, Node.ACTION_SCROLL_BACKWARD)
        Way.LEFT -> if (goesDown) emptyList() else listOf(LEFT, PAGE_LEFT, Node.ACTION_SCROLL_BACKWARD)
        Way.RIGHT -> if (goesDown) emptyList() else listOf(RIGHT, PAGE_RIGHT, Node.ACTION_SCROLL_FORWARD)
    }
    return order.firstOrNull { it in offers }
}

/**
 * The list that is meant by "scroll down" or "scroll right". Pages that hold a list are bigger than the list, and must not turn when it is
 * the list that should move. Where there are only pages, "down" is the next one. A heading that folds away scrolls too and holds the whole
 * list: then the list is meant.
 */
internal fun <T> meant(lists: List<T>, way: Way, about: (T) -> Scrolls): T? {
    val known = lists.map { it to about(it) }
    val across = way == Way.LEFT || way == Way.RIGHT
    val fitting = if (across) known.filter { (_, list) -> list.goesAcross }.ifEmpty { known.filter { (_, list) -> !list.goesDown } }
        else known.filter { (_, list) -> !list.turnsPages }
    // At its end a list no longer offers that way. It is still the one that is meant.
    val left = fitting.ifEmpty { known }.toMutableList()
    var most = left.maxByOrNull { it.second.box.area } ?: return null
    while (!across) {
        left.remove(most)
        most = left.filter { it.second.box in most.second.box && it.second.box.area * 2 >= most.second.box.area }.maxByOrNull { it.second.box.area } ?: break
    }
    return most.first
}

/** The list itself while it can go that way, and at its end what it lies in or what lies in it. Never pages: those would turn. */
internal fun <T> onward(lists: List<T>, list: T, way: Way, about: (T) -> Scrolls): T? {
    val own = about(list)
    if (own.action(way) != null) return list
    if (way == Way.LEFT || way == Way.RIGHT || own.turnsPages) return null
    return lists.map { it to about(it) }
        .filter { (_, other) -> !other.turnsPages && (other.box in own.box || own.box in other.box) && other.action(way) != null }
        .maxByOrNull { it.second.box.area }?.first
}

private operator fun Box.contains(other: Box) =
    other.area > 0 && other.left >= left && other.top >= top && other.right <= right && other.bottom <= bottom
