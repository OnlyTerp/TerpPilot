package com.onlyterp.terppilot.bubble

import terp.core.Shown

/**
 * The one gate for every way of saying yes: finger, TalkBack, switch, keyboard and voice. There is one for each question, and it answers once.
 * It opens only while the last page is on the screen, nothing lies over it, and the card has stood still for a moment.
 * The session hears of each change through [tell], so a spoken yes counts at the same time as a pressed one and never earlier.
 */
internal class Consent(
    /** false: core can't tell what this would do. Then there is no yes, only "I do it myself". */
    private val possible: Boolean,
    private val now: () -> Long,
    private val tell: (Shown) -> Unit,
    private val answer: (Boolean) -> Unit,
    /** Is this question still the one that waits, on a phone that is unlocked? */
    private val here: () -> Boolean,
) {
    /** Why there is no yes just now, the most important reason first. */
    enum class Shut { OVER, HAND, COVERED, PAGES, MOMENT }

    /** The page that is on the screen. Nothing: it doesn't fit on this one, or nobody has measured yet. */
    var shown: Shown? = null
        private set
    var covered = false
        private set
    /** When yes wakes up, and how long it sleeps. */
    var wakes = Long.MAX_VALUE
        private set
    var sleep = MOMENT
        private set
    private var over = false
    private var told: Shown? = null

    init { pass() }

    val shut: Shut? get() = when {
        over -> Shut.OVER
        !possible || shown == null -> Shut.HAND
        covered -> Shut.COVERED
        shown?.all != true -> Shut.PAGES
        now() < wakes -> Shut.MOMENT
        else -> null
    }

    /** It was measured, for the first time or again: [pages] of them, or nothing if there is no room for it. It starts on the first page. */
    fun cut(pages: Int?) { shown = pages?.let(::Shown); restart() }
    fun next() { shown = shown?.next(); restart() }
    fun back() { shown = shown?.back(); restart() }

    /** The card came to rest. [near]: the last finger was where yes is, or nobody knows where it was. */
    fun still(near: Boolean) {
        sleep = if (near) LONG else MOMENT
        wakes = now() + sleep
        pass()
    }

    /** Something lies over the card, or no longer. Then all of it has to be seen again. */
    fun cover(on: Boolean) {
        if (on == covered) return
        covered = on
        shown = shown?.let { Shown(it.pages) }
        restart()
    }

    private fun restart() { wakes = Long.MAX_VALUE; pass() }

    /** Tells the session how far the user is. Call it when yes wakes up, too. */
    fun pass() {
        val open = if (shut == null) shown!! else CLOSED
        if (told == open) return
        told = open
        tell(open)
    }

    /** [since]: when the finger came down. A press that began while yes was asleep doesn't count. */
    fun yes(since: Long = now()): Boolean {
        if (shut != null || since < wakes || !here()) return false
        pass()
        return finish(true)
    }

    fun no() = finish(false)

    /** "Show app" and "Finish it in Messages": the person goes on in the app, and the question is over. It presses nothing.
     * Core takes a yes as "I do it myself" only where there is none to give. Everywhere else this is a no. */
    fun leave() = finish(!possible)

    private fun finish(yes: Boolean): Boolean {
        if (over) return false
        over = true
        if (!yes) pass()
        answer(yes)
        return true
    }

    companion object {
        const val MOMENT = 500L
        const val LONG = 1500L
        /** What the session is told while the gate is shut: there is more to see. */
        internal val CLOSED = Shown(2)
    }
}
