package com.onlyterp.terppilot.services

import android.content.Context
import android.content.Intent
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.hands.appInfo
import com.onlyterp.terppilot.hands.openBlocked
import terp.core.Closed
import terp.core.Outcome
import terp.core.Status
import terp.core.containsSecret

/** Only a tap on the displayed draft can hand it to Notes. Never click, paste into or replace a live document. */
internal fun openChart(context: Context, draft: Outcome, closed: Closed): Boolean {
    if (!draft.flowchart || draft.localOnly || draft.status != Status.ANSWER ||
        draft.answer.isBlank() || containsSecret(draft.answer) || closed.damaged) return false
    val pack = "com.samsung.android.app.notes"
    return try {
        val share = Intent(Intent.ACTION_SEND).setType("text/plain").setPackage(pack)
            .putExtra(Intent.EXTRA_TEXT, draft.answer).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        val chosen = share.resolveActivity(context.packageManager) ?: return false
        if (chosen.packageName != pack || openBlocked(context.appInfo(pack), closed) != null) return false
        val hands = Hands.live ?: return false
        if (hands.locked) return false
        hands.startActivity(share.setComponent(chosen))
        true
    } catch (_: RuntimeException) { false }
}
