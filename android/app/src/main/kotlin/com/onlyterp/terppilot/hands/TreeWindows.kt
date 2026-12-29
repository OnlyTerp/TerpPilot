package com.onlyterp.terppilot.hands

import android.graphics.Rect
import android.view.accessibility.AccessibilityWindowInfo as Window
import terp.core.Box

/** A window as plain values: where it lies and what sort it is, nothing of what stands in it. */
internal class Pane(
    val id: Int,
    val type: Int,
    val layer: Int,
    val box: Box,
    val focused: Boolean = false,
    val active: Boolean = false,
    val inPicture: Boolean = false,
)

internal fun Rect.box() = Box(left, top, right, bottom)

internal fun Window.pane() = Pane(id, type, layer, Rect().also(::getBoundsInScreen).box(), isFocused, isActive, isInPictureInPictureMode)

/** The part of it inside [other], or nothing. */
internal fun Box.inside(other: Box): Box? =
    Box(maxOf(left, other.left), maxOf(top, other.top), minOf(right, other.right), minOf(bottom, other.bottom))
        .takeIf { it.left < it.right && it.top < it.bottom }

/**
 * The window the user works in: the one with the cursor or the last touch, whether it fills the screen, half of it or a small part.
 * An open panel of the phone counts too. The keyboard never does.
 */
internal fun inFront(all: List<Pane>): Pane? =
    inUse(all)?.takeIf { (it.type == Window.TYPE_APPLICATION || it.type == Window.TYPE_SYSTEM) && !it.inPicture }

private fun inUse(all: List<Pane>): Pane? {
    val windows = all.filter { it.type != Window.TYPE_INPUT_METHOD }.sortedByDescending { it.layer }
    return windows.firstOrNull { it.focused } ?: windows.firstOrNull { it.active }
}

/** Why there is no window to read: [WRITING] our typing card has the focus, [FOCUS] Android is still giving it back to an app, [STAYS] waiting would not help. */
internal enum class Gap { WRITING, FOCUS, STAYS }

internal fun gap(all: List<Pane>, ours: (Pane) -> Boolean): Gap {
    val top = inUse(all) ?: return Gap.FOCUS
    return if (top.type != Window.TYPE_ACCESSIBILITY_OVERLAY) Gap.STAYS else if (ours(top)) Gap.WRITING else Gap.FOCUS
}

/**
 * The part of a window that a keyboard does not cover. A floating, split or one-handed keyboard leaves something beside it,
 * and hides nothing for certain. [bars]: the phone's own bars may fill what is beside or below the keys.
 */
internal fun clear(front: Pane, all: List<Pane>, bars: Boolean): Box {
    val box = front.box
    val above = all.filter { it.layer > front.layer }
    fun covered(left: Int, top: Int, right: Int, bottom: Int) = left >= right || top >= bottom || bars && above.any {
        it.type == Window.TYPE_SYSTEM && it.box.left <= left && it.box.top <= top && it.box.right >= right && it.box.bottom >= bottom
    }
    val top = above.filter { it.type == Window.TYPE_INPUT_METHOD }.map { it.box }.filter { keys ->
        keys.area > 0 && keys.top < box.bottom && covered(box.left, maxOf(box.top, keys.top), keys.left, box.bottom) &&
            covered(keys.right, maxOf(box.top, keys.top), box.right, box.bottom) &&
            covered(box.left, maxOf(box.top, keys.bottom), box.right, box.bottom)
    }.minOfOrNull { it.top } ?: return box
    return box.copy(bottom = maxOf(box.top, top))
}
