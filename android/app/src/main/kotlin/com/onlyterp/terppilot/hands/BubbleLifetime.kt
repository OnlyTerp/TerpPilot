package com.onlyterp.terppilot.hands

import android.content.Context
import com.onlyterp.terppilot.Terp

// An accessibility service may be restarted by Android even after the app task has gone away.
// This choice is separate from the user's permanent bubble setting and the one-hour timer.
private val Terp.bubbleState get() = getSharedPreferences("bubble_lifetime", Context.MODE_PRIVATE)
internal fun Terp.bubbleClosed() = bubbleState.getBoolean("closed", false)
internal fun Terp.setBubbleClosed(closed: Boolean) = bubbleState.edit().putBoolean("closed", closed).apply()

internal fun Terp.reopenBubble() {
    if (!bubbleClosed()) return
    setBubbleClosed(false)
    Hands.live?.attach(this)
}
