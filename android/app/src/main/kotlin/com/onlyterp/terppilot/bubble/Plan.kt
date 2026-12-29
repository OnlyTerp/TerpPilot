package com.onlyterp.terppilot.bubble

import terp.core.Pages

/** How a question is shown here. Measured, never guessed: nothing of it may be cut off, and no button may move from page to page. */
internal data class Plan(
    /** The text of each page. One page: everything at once. Nothing: there is no room, so no yes either. */
    val pages: List<String>?,
    /** The first head with the large name. Otherwise name and app stand in one line. */
    val full: Boolean = true,
    /** The bubble has no room above the card. */
    val inside: Boolean = false,
) {
    /** Heights in pixels, with the gaps between them. */
    class Sizes(
        /** For the card, if the bubble stands above it, and if it doesn't. */
        val above: Int, val inside: Int,
        /** The head: with the bubble above; with the bubble in it; the same on the first of several pages; with name and app in one line; on the pages after the first one. */
        val head: Int, val full: Int, val first: Int, val short: Int, val later: Int,
        /** The paper of a card that shows everything. */
        val paper: Int,
        /** The buttons under everything, under a page and under the last page. */
        val foot: Int, val turn: Int, val last: Int,
        /** The paper with two lines, and one line. Less than two on a page is no reading. */
        val least: Int, val line: Int,
        /** Short identity on a single page, without the counter. */
        val single: Int = short,
        val finalHead: Int = later,
    )

    companion object {
        /** [fits]: does so much text have room on a paper that is so high? */
        fun of(text: String, s: Sizes, fits: (String, Int) -> Boolean): Plan {
            if (s.head + s.paper + s.foot <= s.above) return Plan(listOf(text))
            if (s.full + s.paper + s.foot <= s.inside) return Plan(listOf(text), inside = true)
            if (s.single + s.paper + s.foot <= s.inside) return Plan(listOf(text), false, true)
            val last = s.inside - s.finalHead - s.last
            val later = s.inside - s.later - s.turn
            val large = s.inside - s.first - s.turn
            val full = large >= s.least
            val first = if (full) large else s.inside - s.short - s.turn
            if (minOf(first, later, last) < s.least) return Plan(null, inside = true)
            val pages = cut(text, first, later, last, s.line, fits)
            if (pages == null || pages.size > 12) return Plan(null, inside = true)
            // Leave at least three lines with Yes when both pages have room. Cut again at real word boundaries.
            if (pages.size > 1 && s.line > 0 && fits(pages.last(), s.least)) {
                val pair = pages.takeLast(2).joinToString("")
                val height = if (pages.size == 2) first else later
                val target = minOf(last, s.least + s.line)
                for (high in height - s.line downTo s.least step s.line) {
                    val before = Pages.cut(pair) { fits(it, high) }?.first() ?: break
                    val tail = pair.substring(before.length)
                    if (!fits(tail, last)) break
                    if (!fits(tail, target - s.line)) return Plan(pages.dropLast(2) + listOf(before, tail), full, true)
                }
            }
            return Plan(pages, full, true)
        }

        private fun cut(text: String, first: Int, later: Int, last: Int, line: Int, fits: (String, Int) -> Boolean): List<String>? {
            val start = Pages.cut(text) { fits(it, first) }?.first() ?: return null
            val rest = text.substring(start.length)
            // It has room on the first page already. Something has to be left for the last one, where yes stands.
            if (rest.isBlank()) return generateSequence(minOf(first, last)) { it - line }.takeWhile { it > 0 }.map { high -> Pages.cut(text) { fits(it, high) } }.takeWhile { it != null }.firstOrNull { it!!.size > 1 }
            val pages = Pages.cut(rest) { fits(it, later) } ?: return null
            if (fits(pages.last(), last)) return listOf(start) + pages
            return listOf(start) + pages.dropLast(1) + (Pages.cut(pages.last()) { fits(it, last) } ?: return null)
        }
    }
}
