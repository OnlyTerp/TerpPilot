package terp.core

import kotlin.math.max
import kotlin.math.min

/**
 * How many mails are selected, as the bar at the top of a mail app says it: "12" or "12 selected".
 * A list shows only some of them, so the names on the screen can be fewer than what a press takes along.
 * It can only add a reason for no yes. In every other app there is no count.
 */
internal class SelectionCount(private val page: Seen) {
    private val applies = mail.containsMatchIn(page.pack.lowercase())
    private val placed = if (applies) page.rows.filter { !it.secret && !it.web && !it.kind.holdsText && it.box.area > 0 && Gate.title(it).isNotBlank() } else emptyList()
    private val top = placed.filter { it.box.height <= page.height / 4 }.minByOrNull { it.box.top }?.box

    /** The rows that are the count. None of them is a name. */
    private val counts = placed.filter { of(Gate.title(it)) != null && inBar(it) }
    private val titled = if (applies) of(page.title) else null
    /** If there are several, the highest: too high only means that there is no yes. */
    private val number = (counts.mapNotNull { of(Gate.title(it)) } + listOfNotNull(titled)).maxOrNull()

    /** Something is being selected, so the first text on the page is not what a press is about. */
    val shown get() = number != null
    val inTitle get() = titled != null
    fun isCount(r: Row) = counts.any { it.id == r.id }

    /** More are selected than the screen names. [target] is what will be pressed. */
    fun hides(target: Row) = number != null && number > named(target)

    // A tall heading can stand a little below the first line. There only the word makes clear what the number is.
    private fun inBar(r: Row) = top != null && (beside(r.box, top) || "selected" in Gate.plain(Gate.title(r)) && r.box.y < top.top + page.height / 3)
    private fun beside(a: Box, b: Box) = a.y in b.top..b.bottom || b.y in a.top..a.bottom

    private fun named(target: Row): Int {
        val chosen = placed.filter { r -> r.selected == true && r.id != target.id && r.kind in listed && r.name.isNotBlank() &&
            counts.none { beside(r.box, it.box) } && !all.matches(Gate.plain(r.name)) }
        // On a tablet the folder that is open is selected too, in a list of its own.
        return chosen.maxOfOrNull { one -> lines(chosen.map { it.box }.filter { it.left < one.box.right && it.right > one.box.left }) } ?: 0
    }

    /** A mail and the checkbox in it stand on the same line and count once. */
    private fun lines(boxes: List<Box>): Int {
        var count = 0
        var last: Box? = null
        for (box in boxes.sortedBy { it.top }) {
            val before = last
            if (before != null && (min(before.bottom, box.bottom) - box.top) * 2 > min(before.height, box.height)) last = before.copy(bottom = max(before.bottom, box.bottom))
            else { count++; last = box }
        }
        return count
    }

    private companion object {
        val mail = Regex("""\.gm$|mail|outlook|fsck\.k9|thunderbird""")
        val count = Regex("""(\p{Nd}{1,4})(?: selected)?""")
        val all = Regex("""(?:select )?all""")
        // A filter above the list is a selected button and no mail.
        val listed = setOf(Kind.ROW, Kind.CHECKBOX, Kind.TEXT)
        fun of(text: String) = count.matchEntire(Gate.plain(text))?.groupValues?.get(1)?.toInt()
    }
}
