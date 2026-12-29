package com.onlyterp.terppilot.bubble

import terp.core.Box

/** Where a card may stand: at the [low] or the upper end of [free]. [over]: it covers what it talks about, or the keyboard. */
internal data class Slot(val free: Box, val low: Boolean, val over: Boolean = false)

/** All of it in pixels of the screen. Nothing here asks Android. */
internal object Places {
    /**
     * The places for a card, the best one first: under what it talks about ([keep]), above it, over it.
     * [keys] is the upper edge of the keyboard. Only a question may lie over that.
     */
    fun slots(area: Box, keys: Int, keep: Box?, gap: Int, question: Boolean): List<Slot> {
        val free = area.copy(bottom = minOf(area.bottom, keys - gap)).takeIf { it.height > 0 } ?: area
        return listOfNotNull(
            keep?.let { Slot(free.copy(top = maxOf(free.top, it.bottom + gap)), true) },
            keep?.let { Slot(free.copy(bottom = minOf(free.bottom, it.top - gap)), false) },
            Slot(free, true, keep != null),
            Slot(area, true, true).takeIf { question && free != area },
        ).filter { it.free.height > 0 }
    }

    /** The first with room for all of it. While [now] still is one, the card stays where it is: it doesn't jump about while something is being done. */
    fun choose(slots: List<Slot>, high: Int, now: Slot? = null): Slot {
        val good = slots.filter { it.free.height >= high }
        return good.firstOrNull { !it.over && it.low == now?.low } ?: good.firstOrNull() ?: slots.maxBy { it.free.height }
    }

    /** Where it can rest while the keyboard is open. The same for showing it and for keeping where it was let go. */
    fun above(area: Box, keys: Int, gap: Int) = area.copy(bottom = minOf(area.bottom, keys - gap).coerceAtLeast(area.top + 1))

    /** The upper left corner of the bubble when nothing is open. */
    fun rest(area: Box, size: Int, right: Boolean, height: Float) =
        Box(if (right) area.right - size else area.left, area.top + ((area.height - size).coerceAtLeast(0) * height).toInt(), 0, 0).let { it.copy(right = it.left + size, bottom = it.top + size) }

    /** The other way round: where it was let go. */
    fun height(area: Box, size: Int, top: Int) = ((top - area.top).toFloat() / maxOf(1, area.height - size)).coerceIn(0f, 1f)

    /** Is [x], [y] on [box] or closer to it than [room]? */
    fun near(box: Box, x: Int, y: Int, room: Int) = x in box.left - room..box.right + room && y in box.top - room..box.bottom + room
}
