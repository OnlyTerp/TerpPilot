package com.onlyterp.terppilot.bubble

import android.os.SystemClock
import terp.core.Look
import terp.core.Trouble

/** "Hide for an hour". */
internal const val HOUR = 3_600_000L

/** The end of that hour is kept as a time of day, so it moves along when the clock is set. Nobody knows what happened to the clock before the app started: then it is an hour at most. */
internal class Away(private val look: Look, private val clock: () -> Long = System::currentTimeMillis, private val passed: () -> Long = SystemClock::elapsedRealtime) {
    private var ahead = clock() - passed()
    init { move(0) }

    fun clockSet() {
        val before = ahead
        ahead = clock() - passed()
        move(ahead - before)
    }

    private fun move(by: Long) = try {
        look.change(anyway = true) { if (it.away == 0L) it else it.copy(away = minOf(it.away + by, clock() + HOUR)) }
    } catch (_: Trouble) { }
}
